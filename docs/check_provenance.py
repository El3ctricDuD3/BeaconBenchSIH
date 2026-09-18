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

ROW = re.compile(r"^\|\s*([A-Z]+-[A-Z0-9]+)\s*\|(.+?)\|(.+?)\|(.+?)\|\s*$")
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


def untraced_prose_numbers(text, cited):
    """Decimal values written in the prose that no source accounts for.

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
    haystack = [text.split(START, 1)[1].split(END, 1)[0]]
    for rel in sorted(cited):
        p = ROOT / rel
        try:
            if p.is_file() and p.stat().st_size <= 4_000_000:
                haystack.append(p.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    # Compare whole decimals, not substrings. `n in blob` would accept an untraced 6.8
    # because some source happens to contain 6.88, and an untraced 0.12 because another
    # contains 10.125.
    traced = set(DECIMAL.findall("\n".join(haystack)))
    return [n for n in sorted(set(DECIMAL.findall(prose(text)))) if n not in traced]


def self_test(text):
    """Pin the two ways this check has already been wrong.

    Both were found in review rather than by me, which is the reason they are pinned here
    instead of being fixed and forgotten.
    """
    cited = {"baseline/scenario_baseline.json", "core/turbulence.py"}
    anchor = "boundary of the operating envelope"
    assert anchor in text, "self-test anchor text moved; update it"

    # 1. substring matching: 6.8 is not traced merely because some source contains 6.88
    probe = text.replace(anchor, "boundary of the 6.8 px envelope", 1)
    assert "6.8" in untraced_prose_numbers(probe, cited), \
        "substring match regression: an untraced decimal passed because a longer one exists"

    # 2. Appendix B is the record of claims with NO source, never evidence of one
    probe = text.replace(anchor, "boundary at 113.95 px", 1)
    assert "113.95" in untraced_prose_numbers(probe, cited), \
        "Appendix B regression: a dropped claim's number counted as traced"

    print("  ok  untraced decimals are matched whole, not as substrings")
    print("  ok  Appendix B does not count as evidence")
    return 0


def main():
    if not REPORT.exists():
        print(f"FAIL  {REPORT} does not exist")
        return 1
    text = REPORT.read_text(encoding="utf-8")
    if START not in text or END not in text:
        print(f"FAIL  {REPORT.name} is missing the provenance or dropped-claims heading")
        return 1
    if "--self-test" in sys.argv:
        return self_test(text)

    claims = list(rows(text))
    problems, seen, traced, cited = [], {}, 0, set()

    for cid, claim, source, generator in claims:
        if cid in seen:
            problems.append(f"{cid}: duplicate ID, already used for {seen[cid]!r}")
        seen[cid] = claim

        path = BACKTICKED.search(source)
        if not path:
            problems.append(f"{cid}: source cell names no file in backticks: {source!r}")
            continue
        p = ROOT / path.group(1)
        if not p.exists():
            problems.append(f"{cid}: cited source does not exist: {path.group(1)}")
            continue
        if not generator:
            problems.append(f"{cid}: no generating script named")
            continue
        cited.add(path.group(1))
        traced += 1

    stray = untraced_prose_numbers(text, cited)
    for n in stray:
        problems.append(f"prose states {n}, which appears in no cited source. "
                        f"Give it a row, or remove it from the report.")

    print(f"numeric claims planned:        {len(claims)}")
    print(f"claims with a traced source:   {traced}")
    print(f"distinct source files cited:   {len(cited)}")
    print(f"decimals in prose, unaccounted:{len(stray):>3}")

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
