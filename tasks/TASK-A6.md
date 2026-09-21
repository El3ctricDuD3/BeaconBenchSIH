# TASK-A6: load a scenario somebody else wrote

Lane A. Unblocked. Half a day.

## The gap

Benchmark Performance-1, verbatim: **"Each team will be given few scenarios."**

Our eleven live in `scenarios()` in `core/fsoc_spike.py` and the GUI selects among them by
index, `--scenario 0..10`. Nothing reads a scenario from a file. If an evaluator describes a
scenario at the finale, the honest description of what we would do is *edit Python in front
of them*.

## Goal

A scenario is data, not code. The eleven become a file, and any file in that format runs.

## Definition of done

- A scenario file format covering every field of `Scenario`, using the annexure's own
  parameter names where they exist, so an evaluator reading it recognises their own table:
  target size, target shape, motion, noise type and level, camera jitter, platform motion,
  atmospheric condition, camera FOV, pan and tilt rate, screen size.
- `core/` loads one and runs it, with validation that **names the offending field and its
  allowed range** rather than raising a `KeyError`. An evaluator typing a value at the finale
  should get "noise_sigma must be 0 to 20, got 35", not a traceback.
- The existing eleven are exported to that format and **the loaded versions reproduce the
  committed baseline exactly**. That is the check that proves the loader is faithful rather
  than approximately right.
- Every annexure parameter that is currently hardcoded becomes loadable: camera FOV, slew
  cap, screen size, target size, at minimum.
- Ranges enforced from the annexure: target size 5 to 20 px, noise standard deviation to 20,
  jitter to 20 px/frame, platform motion to 20 px/frame, pan and tilt 5 to 10 deg/s.

## Verification checks the pull request must show

1. `python verify.py --lane a` ending in `RESULT: PASS`, **no measured value moved**.
2. Proof the round trip is exact: the eleven exported to files, loaded back, and every
   per-scenario value byte-identical to `baseline/scenario_baseline.json`. If one differs,
   the loader is lying somewhere and the diff says where.
3. Three rejected files, showing the error messages: one out-of-range value, one unknown
   field, one missing required field.
4. One scenario that is **not** among the eleven, written by hand, loaded and run, to show
   the path works for something we did not author.

## You own

`core/`, `baseline/`.

## Notes

Keep the format boring. JSON that a human can type is better than anything clever; an
evaluator at a finale is not going to learn a schema.

Do not let loading become a second source of truth. The eleven exported here must be
generated from the existing `scenarios()` rather than retyped, or the two drift and
`verify.py` starts failing for reasons nobody can trace.
