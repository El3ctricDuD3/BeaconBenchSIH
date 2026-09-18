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


def rows(text):
    """Every claim row in the provenance section, as (id, claim, source, generator)."""
    body = text.split(START, 1)[1].split(END, 1)[0]
    for line in body.splitlines():
        m = ROW.match(line.strip())
        if m:
            yield tuple(g.strip() for g in m.groups())


def main():
    if not REPORT.exists():
        print(f"FAIL  {REPORT} does not exist")
        return 1
    text = REPORT.read_text(encoding="utf-8")
    if START not in text or END not in text:
        print(f"FAIL  {REPORT.name} is missing the provenance or dropped-claims heading")
        return 1

    claims = list(rows(text))
    problems, seen, traced = [], {}, 0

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
        traced += 1

    print(f"numeric claims planned:        {len(claims)}")
    print(f"claims with a traced source:   {traced}")
    print(f"distinct source files cited:   "
          f"{len({BACKTICKED.search(s).group(1) for _, _, s, _ in claims if BACKTICKED.search(s)})}")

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
