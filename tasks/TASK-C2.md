# TASK-C2: technical report skeleton with number provenance

Lane C. Blocked by TASK-C1.

## Goal

A report skeleton in `docs/` with all eight of ISRO's sections as headings, each section
outlined, and a table mapping every number that will appear to the file and script that
produced it.

## Why it matters

Technical Evaluation is 20% of the total. An evaluator scoring against a stated list finds
evidence fastest when the document uses that list's own headings, in its own order.

## Definition of done

- `docs/technical-report.md` exists with these headings in this order, taken from the problem
  statement: problem understanding, system architecture, description of software modules,
  tracking methods, AI methods, test methodology, performance analysis, future improvements.
- Each section has an outline of what will go in it. Prose comes in TASK-C3.
- A provenance table lists every numeric claim the report will make, with the source file and
  the script that generates it.
- **Any claim with no traceable source is deleted from the plan, not marked TODO.**

## Verification checks the pull request must show

1. `python verify.py --lane c` ending in `RESULT: PASS`.
2. The provenance table, pasted in full.
3. A count: how many numeric claims are planned, and how many have a traced source. These
   two must be equal.

## You own

`reporting/`, `docs/`.

## Do not touch

`core/`, `gui/`, `baseline/`.

## Notes

Numbers you can trace today: the 11-scenario table and the external-frame-source path from
`core/fsoc_spike.py`, the turbulence validation from `core/test_finite_screen.py`, the
classical versus learned-scorer A/B from `core/ai_scorer.py`, and the 500-spawn acquisition
CDF from `core/acquisition_cdf.py`. `baseline/` holds committed outputs from all four.

Do not copy numbers from a slide deck. Regenerate them or read them from `baseline/`.
