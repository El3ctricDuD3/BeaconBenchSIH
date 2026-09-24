"""Check that every numeric claim planned for the technical report has a real source.

    python docs/check_provenance.py

Reads the provenance tables in `docs/technical-report.md` and answers the two questions
TASK-C2's verification checks ask: how many numeric claims are planned, and how many have a
traced source. It fails if those two numbers differ, if a cited file does not exist, or if a
claim ID is duplicated.

The point is that the answer is generated rather than asserted. A hand-counted table drifts
the moment TASK-C3 adds a claim; this does not.

stdlib only.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "docs" / "technical-report.md"

# The provenance tables live between these two headings. Everything after the second one is
# the record of claims deliberately dropped, which must NOT be counted as planned.
# Both carry the "## " prefix so the contents list at the top of the report, which repeats
# the same wording as a link, is not mistaken for the heading itself.
START = "## Appendix A: provenance of every number"
END = "## Appendix B: claims dropped for want of a source"

ROW = re.compile(r"^\|\s*([A-Z][A-Z0-9]*-[A-Z0-9]+)\s*\|(.+?)\|(.+?)\|(.+?)\|\s*$")
BACKTICKED = re.compile(r"`([^`]+)`")
DECIMAL = re.compile(r"\d+\.\d+")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def rows(text):
    """Every claim row in the provenance section, as (id, claim, source, generator)."""
    body = text.split(START, 1)[1].split(END, 1)[0]
    for line in body.splitlines():
        m = ROW.match(line.strip())
        if m:
            yield tuple(g.strip() for g in m.groups())


def prose(text):
    """The written body of sections 1 to 8: no code fences, no table rows, no appendices."""
    out, in_code = [], False
    for line in text.split(START, 1)[0].splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or s.startswith("|"):
            continue
        out.append(s)
    return DATE.sub("", "\n".join(out))


def trace_prose_numbers(text, cited):
    """Classify every decimal in the prose by how strong its evidence is.

    Returns (untraced, weak). `untraced` is a failure: nothing accounts for the value.
    `weak` is a prompt, not a failure: the value is not in the provenance table but does
    appear somewhere in a cited file, which is how a figure covered by the table-level
    PERF-TABLE claim passes without a row of its own.

    Weak matches are printed because content matching cannot tell a real citation from a
    coincidence. A derived "1.8 points" once passed this check against the 1.8 in a rain
    scenario tuple in core/fsoc_spike.py, which is not a source for it in any sense. Listing
    them turns a silent spurious pass into one a reader can see and judge.

    The table check proves every *listed* claim has a real source file. On its own that is
    a weaker guarantee than it sounds, because it cannot prove the reverse: a number typed
    into the prose and never listed would leave the counts equal and the check green. This
    closes that direction.

    A prose value counts as traced if it appears in the provenance table, or in the
    contents of a file the table cites. The second case is what lets a figure quoted from
    the scenario table be covered by the table-level PERF-TABLE claim without needing a row
    of its own, rather than requiring an allowlist that would rot.

    Only decimals are checked. Integers are not, because section numbers, counts and
    ordinary prose ("nine frames in ten") would drown a real finding in false positives.
    That limit is real and is why this is a net rather than a proof.
    """
    # Appendix A only. The slice must stop at END: Appendix B is the record of claims
    # dropped *for having no source*, so counting its numbers as evidence would invert its
    # meaning and let exactly the untraceable figures it documents pass as traced.
    # Compare whole decimals, not substrings. Membership on the raw text would accept an
    # untraced 6.8 because some source contains 6.88, and an untraced 0.12 because another
    # contains 10.125.
    in_table = set(DECIMAL.findall(text.split(START, 1)[1].split(END, 1)[0]))
    in_files = set()
    for rel in sorted(cited):
        p = ROOT / rel
        try:
            if p.is_file() and p.stat().st_size <= 4_000_000:
                in_files |= set(DECIMAL.findall(
                    p.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue

    found = sorted(set(DECIMAL.findall(prose(text))))
    untraced = [n for n in found if n not in in_table and n not in in_files]
    weak = [n for n in found if n not in in_table and n in in_files]
    return untraced, weak


# A self-contained document exercising each regression self_test() pins, plus the case
# that must still pass. It is a fixture rather than the real report on purpose: injecting
# into the live text meant the probes depended on 6.88 and 113.95 staying where they are,
# so an unrelated edit could have left the asserts passing while testing nothing.
FIXTURE = f"""# Fixture

Prose states 6.8, and 113.95, and 6.88.

{START}

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| X-1 | the constant 6.88 | `core/turbulence.py` | `theoretical_D()` |
| A9-1 | a claim whose ID starts with a task name | `core/random_motion.py` | its docstring |

{END}

| Claim considered | Why it was dropped |
|---|---|
| error fell from 113.95 px | prose only, no committed output |
"""


def self_test():
    """Pin three ways this check has already been wrong.

    All three were found in review rather than by me, which is why they are pinned rather
    than fixed and forgotten. No file is read: the fixture carries its own evidence. That
    leaves out a fourth, which needs files on disk to show: main() used to check only the
    first file a row cites.
    """
    untraced, weak = trace_prose_numbers(FIXTURE, set())

    # 1. whole-token matching: 6.8 is not traced merely because the evidence holds 6.88
    assert "6.8" in untraced, \
        "substring regression: an untraced decimal passed because a longer one exists"

    # 2. Appendix B records claims with NO source, so it is never evidence of one
    assert "113.95" in untraced, \
        "Appendix B regression: a dropped claim's number counted as traced"

    # 3. and the check still clears a decimal that really is in Appendix A
    assert "6.88" not in untraced and "6.88" not in weak, \
        "false positive: a decimal present in the provenance table was reported untraced"

    # 4. a claim ID may start with a task name. A skipped row drops out of both counts, so
    #    they stay equal, the check stays green, and its cited file is never checked
    assert [cid for cid, *_ in rows(FIXTURE)] == ["X-1", "A9-1"], \
        "row ID regression: a claim ID with a digit before the dash was skipped"

    print("  ok  untraced decimals are matched whole, not as substrings")
    print("  ok  Appendix B does not count as evidence")
    print("  ok  a decimal listed in Appendix A still passes")
    print("  ok  a claim ID may start with a task name, as A9-1 does")
    return 0


def main():
    # runs on the fixture, so it stays meaningful even when the report is mid-edit
    if "--self-test" in sys.argv:
        return self_test()

    if not REPORT.exists():
        print(f"FAIL  {REPORT} does not exist")
        return 1
    text = REPORT.read_text(encoding="utf-8")
    if START not in text or END not in text:
        print(f"FAIL  {REPORT.name} is missing the provenance or dropped-claims heading")
        return 1

    claims = list(rows(text))
    problems, seen, traced, cited = [], {}, 0, set()

    for cid, claim, source, generator in claims:
        if cid in seen:
            problems.append(f"{cid}: duplicate ID, already used for {seen[cid]!r}")
        seen[cid] = claim

        paths = BACKTICKED.findall(source)
        if not paths:
            problems.append(f"{cid}: source cell names no file in backticks: {source!r}")
            continue
        missing = [path for path in paths if not (ROOT / path).exists()]
        if missing:
            problems.append(f"{cid}: cited source does not exist: {', '.join(missing)}")
            continue
        if not generator:
            problems.append(f"{cid}: no generating script named")
            continue
        cited.update(paths)
        traced += 1

    stray, weak = trace_prose_numbers(text, cited)
    for n in stray:
        problems.append(f"prose states {n}, which appears in no cited source. "
                        f"Give it a row, or remove it from the report.")

    print(f"numeric claims planned:        {len(claims)}")
    print(f"claims with a traced source:   {traced}")
    print(f"distinct source files cited:   {len(cited)}")
    print(f"decimals in prose, unaccounted:{len(stray):>3}")
    if weak:
        print(f"\n{len(weak)} decimal(s) traced to a cited file but not listed in the table.")
        print("Content matching cannot tell a real citation from a coincidence, so read "
              "these and confirm each one:")
        for n in weak:
            print(f"  {n}")

    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems:
            print(f"  {p}")
        print("\nRESULT: FAIL")
        return 1
    if traced != len(claims):
        print(f"\nRESULT: FAIL  ({len(claims) - traced} claim(s) untraced)")
        return 1
    if not claims:
        print("\nRESULT: FAIL  (no claims parsed, the table format probably changed)")
        return 1

    print("\nEvery planned numeric claim traces to a file that exists.")
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
