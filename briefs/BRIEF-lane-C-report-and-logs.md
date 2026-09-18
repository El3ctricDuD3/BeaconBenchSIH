# Lane C brief: performance log, technical report, user manual

Forward this whole file. It is self-contained. You do not need the strategy repo or any
prior conversation to execute it.

## Context you need, and nothing more

We are building a software testbed for ISRO's SIH 2026 problem statement 26169: a virtual
camera that automatically finds and tracks a moving optical beacon in a simulated scene,
under injected disturbances. The algorithm works and is measured. What it cannot yet do is
*report itself*, and that is your lane.

ISRO's published marking scheme has four bands. Yours is **Technical Evaluation, 20% of the
total**, plus the performance log, which the problem statement makes a mandatory deliverable
in its own right. The relevant clauses, quoted from the official problem statement:

> "Performance Log: The software should be capable of automatically generating a performance
> report containing simulation duration, FPS, acquisition time, average and maximum tracking
> error, lock retention rate, processing time, etc."

> "Technical Report: The technical report (about 10-15 pages) containing problem
> understanding, system architecture, description of software modules, tracking methods, AI
> methods (if used), test methodology, performance analysis and future improvements shall be
> submitted."

> "User Manual: The user manual with the description of installation of software, application
> operation, parameter configuration, GUI description, etc."

## End state

### Part 1: the performance log, first and most important

The application already writes JSON after a run. It does not yet emit every field the problem
statement names. Your job is to make the emitted log a superset of ISRO's list, with each
field named so an evaluator can find it without reading our code.

Required fields, verbatim from the problem statement, each present in every run record:
simulation duration, FPS, acquisition time, average tracking error, maximum tracking error,
lock retention rate, processing time.

Constraints on this part:

- Field names in the output must be self-describing and must carry units. `mean_tracking_error_px`, not `err`.
- Emit both machine-readable JSON and a human-readable one-page summary, because an evaluator
  opening the artefact should not have to parse JSON to see whether we passed.
- The summary states each of ISRO's five performance targets next to the measured value and a
  pass or fail: acquisition 2 s or less, tracking error 10 px or less, target loss under 5%,
  re-acquisition 1 s or less, 20 FPS or more.
- A failing run prints as failing. Do not round, do not omit, do not suppress a scenario
  because it looks bad. Our whole credibility argument rests on publishing the failure
  boundary, and a log that hides it is worse than no log.

### Part 2: the technical report, 10 to 15 pages

Follow ISRO's own section list as your section headings, in their order: problem
understanding, system architecture, description of software modules, tracking methods, AI
methods, test methodology, performance analysis, future improvements. An evaluator scoring
against a list finds evidence fastest when it sits under that list's own headings.

The single rule that matters: **every number in the report is regenerated from a committed
output file, not typed from memory or copied from a slide.** For each number, the report
states which script produced it and when. If a number cannot be traced to a file in the repo,
it does not go in the report.

### Part 3: the user manual

Installation, running the application, every configurable parameter with its units and valid
range, a description of each GUI element, and how to read the performance log. Lane B owns
the GUI, so this part follows their PRs; write the rest first and fill the GUI section last.

## Acceptance checks the PR must demonstrate

Put the evidence in the PR description. A PR without these is sent back without review.

- [ ] A pasted sample of the new log output, showing every one of ISRO's seven named fields
      present with units.
- [ ] The human-readable summary for one passing scenario and one failing scenario, both
      included, showing the failing one reported as failing.
- [ ] For the report: a table mapping each numeric claim to the source file and the script
      that produced it. Any claim without a source is removed before the PR, not explained in
      it.
- [ ] Page count of the report, stated as a number, inside the 10 to 15 range.
- [ ] Confirmation that the existing scenario script still runs and its output still parses
      after your schema change.

## Files

**Yours to create and own:** `reporting/`, `docs/`.

**Do not modify:** anything under `core/` or `gui/`. If the log needs
a value the core does not currently expose, open an issue naming the value instead of editing
core yourself.

**Read freely:** everything.

## Constraints

- No new runtime dependencies for the log itself. The report may be written in Markdown and
  converted to PDF by whatever you like, since that is a build-time tool, not a runtime one.
- Do not restate a measured result more favourably than its source file does. If the source
  says 7 of 11 scenarios pass, the report says 7 of 11.
- Where a result improved because of the learned scorer, state the classical baseline next to
  it. A number without its baseline is not evidence.

## How to submit

Branch from `main`, name it `lane-c/<short-description>`, open a pull request against `main`.
Nilay reviews and merges. Do not push to `main`; it is protected.

## First task, if you want the smallest possible start

Add the missing fields to the existing JSON log and emit the one-page human-readable summary
beside it. No report, no manual. Ship that as PR 1. A merged small PR beats an unmerged large
one, and this one unblocks the report because the report reads from it.
