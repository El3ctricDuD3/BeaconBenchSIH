# TASK-C3: the technical report, complete

Lane C. Blocked by TASK-C2.

## Goal

The report from C2, written out in full, 10 to 15 pages.

## Why it matters

"The technical report (about 10-15 pages)" is one of the five mandatory deliverables, and it
carries the Technical Evaluation band.

## Definition of done

- Every section from C2 is written, in ISRO's order.
- Page count is between 10 and 15 inclusive when rendered.
- Every number matches the provenance table from C2 and matches `baseline/`.
- The performance analysis section reports what failed as well as what passed. Specifically
  it must state the full-screen acquisition result (30% of 500 random spawns reach the 2
  second target, median 2.37 s) and the compound worst case (420.07 px mean error, 92.0%
  controller saturation), both as findings rather than as omissions.
- The AI methods section states the classical baseline next to every improved number. The
  learned scorer takes salt and pepper at 10% from 11.68 px to 3.59 px; both numbers appear
  together or neither does.
- Future improvements names the two unimplemented annexure clauses honestly: multi-target
  support, and wiring the validated turbulence model into the scenario table.

## Verification checks the pull request must show

1. `python verify.py --lane c` ending in `RESULT: PASS`.
2. Rendered page count, as a number, inside 10 to 15.
3. A diff or a statement confirming every number still matches the C2 provenance table.
4. The paragraph containing the worst-case result, pasted, so the reviewer can confirm it
   was not softened.

## You own

`reporting/`, `docs/`.

## Do not touch

`core/`, `gui/`, `baseline/`.

## Notes

Judged competitions reward disclosed negative results more than polished claims. Write the
failures plainly; a number that collapses under one follow-up question is worse than a
number that was low to begin with.
