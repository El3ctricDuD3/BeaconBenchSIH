# TASK-A42 pre-registration

Lane A, branch `lane-a/a42-square-improve`. This is the first commit on the branch and is written before any tuning configuration is run. Keep the Gaussian as the published shape. Every study scenario sets `target_shape="square"` explicitly and `target_flux_match=True` unless the comparison is Gaussian.

## Question

Can one small, square-specific detector change improve ISRO PS 26169's default square beacon tracking at equal integrated light, without making any existing result worse?

## Metric and scenario set

Use the 12 fixed scenarios from `core.fsoc_spike.scenarios()` (the 11 source rows plus `platform linear, 20 px/frame`), each at its existing full 20 s duration. For each scenario report the mean tracking error in pixels, and whether all four machine-independent targets are met: acquisition <= 2.0 s, mean error <= 10.0 px, visible-frame loss < 5.0%, and re-acquisition <= 1.0 s. FPS is not part of these four targets. Report exact values from the run, not rounded values as the decision input.

The decision is based on 12 per-scenario means, not pooled frame counts. The baseline comparator is the current flux-matched square with all current settings. Gaussian runs are controls only.

## Seeds, all tuning only

- Fixed-grid candidate screening and diagnosis: seed 0, the seed used by `core/shape_motion_results.py` for its fixed 12-scenario comparison. `scorecard.py --quick` also identifies seed 0 as a tuning smoke-test seed. It is already exposed and is not held out.
- Candidate confirmation and decision table: `scorecard.py --seeds tune`, seeds 0 through 9. `core/scorecard.py` names these as tuning seeds. Use the same seeds for baseline and each candidate, and the same 12 scenarios, with `target_shape="square"` and `target_flux_match=True` explicitly set in the study harness.
- Gaussian bit-identity controls: the same 12 seed-0 fixed scenarios and the corresponding committed baseline records. Do not read, execute, or otherwise use seeds 5000 through 5099 or any other held-out range. Held-out confirmation is reserved for lane A's go and will not be run in this task.

## Candidate changes, at most three

Each candidate is evaluated separately against the unchanged square baseline; do not combine candidates during tuning.

1. **Lower-peak threshold calibration:** for square targets only, scale the detector's adaptive threshold multiplier `k` to the measured peak of the flux-matched flat top, while leaving the noise estimator, background estimate, smoothing, ROI and tracker unchanged. Purpose: test whether low-peak detection loss drives the all-max miss.
2. **Square-aware subpixel centroid:** for square targets only, estimate the center from the flat-top plateau's two edges (with subpixel interpolation) rather than its intensity centroid. Keep thresholding, candidate selection and tracking unchanged. Purpose: reduce shape-dependent centroid bias.
3. **Square-aware gate tolerance:** for square targets only, tune one multiplier on the existing innovation gate using tuning seeds 0 through 9; keep detections and state update otherwise unchanged. Purpose: test whether flat-top centroid variation causes gate rejection.

Any candidate must be isolated behind `target_shape == "square"`; do not alter the Gaussian path. If inspection shows a candidate cannot be isolated or implemented as stated, record that and do not silently substitute another change.

## Frozen decision rule

Keep a candidate only if, against the current flux-matched square on the same tuning seeds, it has a strictly lower mean error in at least 8 of the 12 scenarios, makes no scenario miss any one of the four targets that it met at baseline, and leaves every Gaussian number and every committed baseline record bit-identical when `target_shape="gaussian"`. A target that already failed at baseline may remain failed but may not gain a new failed target. A tie in mean error is not an improvement. Apply the rule independently to each candidate. If multiple pass, keep the candidate with the most improved scenarios; break a tie by lower average per-scenario mean error. If none pass, implement none and report that result plainly.

## Held-out confirmation gate

Only after the decision is frozen and lane A explicitly gives the go, run exactly one full 12-fixed-scenario confirmation and `scorecard.py --seeds report` on the selected square configuration. Do not run that confirmation in this task, and do not inspect held-out seeds or records before lane A's go.

## Required evidence

Record the failing baseline scenario, which of the four targets it misses, and per-frame error traces for its flux-matched square and Gaussian. Every trace value and tuning-table entry must come from an executed run and name the generating file or command. Commit the full candidate-by-scenario table in `docs/sources/square-improve-tuning.txt`; put the readable table in `.a42/RESULTS.md`.