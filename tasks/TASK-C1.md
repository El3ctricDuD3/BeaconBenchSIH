# TASK-C1: performance log with every field ISRO names

Lane C. Blocked by nothing. This is the first task in the lane.

## Goal

Every run automatically writes a performance report containing all seven fields the problem
statement names, plus a one-page human-readable summary beside the machine-readable file.

## Why it matters

The performance log is one of ISRO's five mandatory deliverables in its own right. It is
also what the technical report reads its numbers from, so every later lane C task depends on
this one being right first.

## Definition of done

The log contains all seven fields, quoted from the problem statement: simulation duration,
FPS, acquisition time, average tracking error, maximum tracking error, lock retention rate,
processing time.

- Field names are self-describing and carry units: `mean_tracking_error_px`, not `err`.
- The log is written automatically at the end of a run, not by a separate manual step.
- A human-readable summary is written beside the JSON. An evaluator opening the artefact
  should see pass or fail without parsing JSON.
- The summary lists each of ISRO's five targets next to the measured value and a verdict:
  acquisition 2 s or less, tracking error 10 px or less, target loss under 5%,
  re-acquisition 1 s or less, 20 FPS or more.
- A failing run prints as failing.

## Verification checks the pull request must show

1. `python verify.py --lane c` ending in `RESULT: PASS`.
2. The generated log for one run, pasted, with all seven named fields visible and carrying
   units.
3. The human-readable summary for a **passing** scenario and for a **failing** one, both
   pasted. Use `WORST CASE all-max` as the failing one; it fails at 420.07 px with 92.0%
   controller saturation and it is published deliberately.
4. One sentence confirming the existing scenario table still parses after your schema change,
   which `verify.py` proves for you.

## You own

`reporting/`, `docs/`.

## Do not touch

`core/`, `gui/`, `baseline/`. If the log needs a value `core/` does not currently expose,
open an issue naming the exact value.

## Notes

Do not round, omit, or suppress a scenario because it looks bad. Two of our results miss
ISRO's targets and both are published on purpose; the credibility of the whole submission
rests on that. A log that hides a failure is worth less than no log.

Lane B will call whatever you expose here from the GUI. Give it one obvious entry point and
name it in the pull request so they can switch to it.
