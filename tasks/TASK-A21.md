# TASK-A21: operating-envelope maps and a 1,200-run scorecard

Pre-registered by lane A before any held-out run, per Nilay's decision on 28 Sept 2026. Two
evidence studies, built now as harnesses and run on the final code on Tue 29 Sept, after the
pending upgrades merge. This PR is opened today with the harnesses and this pre-registration;
results are added Tuesday on lane A's go. Never merged by this task; Nilay reviews and merges.

## 1. Operating-envelope maps

Three two-parameter planes, chosen for the disturbances most likely to interact:

- P1: Gaussian noise sigma {4, 8, 12, 16, 20, 24} x jitter {0, 5, 10, 15, 20, 25} px/frame, clear
  air. 6 x 6 = 36 cells. Annexure maxima: noise sigma 20, jitter 20 px/frame; both axes extend one
  step past them.
- P2: atmosphere {clear 1.00, haze 0.70, rain 0.60, fog 0.45, lowlight 0.35} (core/fsoc_spike.py's
  ATMOSPHERE contrast-gain values) x linear platform speed {0, 5, 10, 15, 20, 25} px/frame, noise
  sigma 8. 5 x 6 = 30 cells. Annexure maximum: platform speed 20 px/frame; that axis extends one
  step past it.
- P3: salt and pepper {0, 2.5, 5, 7.5, 10, 12.5}% x spot size {5, 8, 11, 14, 17, 20} px, noise
  sigma 8. 6 x 6 = 36 cells. Annexure maximum: salt and pepper 10%; the spot axis is the
  annexure's full 5 to 20 px range, so nothing on it lies past a stated maximum.

Total: 102 cells. Every cell: motion cycles straight, circular, figure8, random across its seeds
in that order (core/hard_conditions.py's MOTIONS); the target starts in view
(initial_target_location left at its default, "trajectory", every published scenario's own
choice, not the random-start search); 20 s duration, forced blackout at 10 s, max_slew_deg_s 5
deg/s (all three are core/fsoc_spike.py's Scenario field defaults, left untouched). Held-out
seeds: 6000..6023 (24 per cell if N = 24), checked unused below.

**N = 24 or 16, the one change to this design since it was drafted:** the choice is made from a
timing taken Tue 29 Sept on a quiet machine, immediately before the full run, never from
tonight's timing on this loaded, shared machine. Tonight's timing is informational only, labelled
loaded, and does not decide N. `core/envelope.py --time-cells` run Tuesday on an otherwise idle
machine gives the measured seconds per run per worker; if 102 cells x N seeds / 8 workers at that
rate projects at or under 60 minutes for N = 24, run N = 24; otherwise N = 16, the first 16 of the
24 seeds (6000..6015). Decided once, stated in the open, before `--write` runs.

Per cell: the fraction of the N runs meeting all four of ISRO's machine-independent targets
(acquisition <= 2 s, tracking error <= 10 px mean, loss < 5% of visible frames after the first
lock, re-acquisition <= 1 s from the beacon's reappearance), and each target's own pass rate,
using core/scorecard.py's measure() (the A24 core keys when present, else computed from
performance_log.trace() rows, every disagreement counted). Rendered as PNG heatmaps, NumPy and
Pillow only, no matplotlib, with the annexure's maxima marked, into baseline/figures/ (baseline/
is lane A's existing output directory; docs/ is lane C's and is not touched by this task). One
heatmap, likely P1 or P2, may go on slide 4 of the 6-slide deck; that edit is lane A's or
Krishna's, not this task's.

## 2. The 1,200-run scorecard

100 random starts (initial_target_location "random", the annexure's own default) in each of the
12 scenarios of core/fsoc_spike.scenarios(), found by the application's own search
(make_acquisition) and tracked. Held-out seeds 5000..5099, checked unused below. A seed draws the
start and every other random stream for that seed's 12 runs, so the twelve scenarios on one seed
share a start: the independence unit is the start. n = 100 independent starts per scenario, and
n = 100 (not 1,200) for a row pooled across scenarios.

Report per scenario: mean, p95, max and a 95% interval for acquisition time, tracking error, and
the loss-of-visible-frames and re-acquisition-from-reappearance measures; the fraction meeting
each of the four targets with a Wilson 95% interval; the three boundary scenarios last (random
walk, lowlight; jitter 20px/frame (max); WORST CASE all-max: the three that did not meet 4 of 4 in
baseline/scenario_baseline.json at 626e358, before this wave's A16 and A19 merged into main).
Pooled rows use a bootstrap over the 100 starts, not over the 1,200 runs, since runs sharing a
start are not independent.

## Metrics: which loss, which re-acquisition

Nilay's decision, 28 Sept: loss is counted on visible frames after the first lock, and
re-acquisition from the beacon's reappearance, not from run()'s own loss declaration. Both
harnesses read the core result for TASK-A24's loss_visible_pct and reacq_from_reappearance_s keys
when they exist; while A24 (PR #75) is unmerged, both compute the same two quantities from
reporting/performance_log.trace()'s per-frame rows, where a frame is occluded when
abs(t - sc.induce_loss_at_s) < 0.45 (core/fsoc_spike.py's SceneFrameSource.frame()). Every run
where both are computable has its two values compared, and every disagreement is counted and
listed in the record. run()'s own all-frames loss and from-declaration re-acquisition are
reported beside these as a secondary pair, never in place of them.

## Intervals

Wilson 95% for a fraction of independent runs (one run per start). A percentile bootstrap for a
mean (10,000 resamples, seed 2921). A fraction pooled over runs that share a start uses a
bootstrap over the starts (each start's runs resampled together), same seed and rep count.

## Seeds: chosen now, checked unused

Scorecard: 5000..5099 (100 seeds). Envelope: 6000..6023 (24 seeds, or the first 16 of them if N
drops to 16).

Checked this session, after merging origin/main (caea801) into this branch: every baseline/*.json
record was scanned for a `seed` or `seeds` field; 160 distinct integers appear, 0..319, none
5000 or above. `grep -rn "5000\|6000" core/ reporting/ --include=*.py`: the only hits are
atmosphere_scales.py's unrelated PATHS_M entry (5000.0, a path length in metres) and this task's
own uncommitted core/scorecard.py. `git log --all -S "range(5000" -- '*.py'`, the same for
"range(6000", "5000, 5100" and "6000, 6024": no commit in the repository's history, on any
branch, ever wrote either range.

## Predictions, with numbers, and what would be surprising

Grounded in what is already measured on this repository, cited by file:

- P1: at noise sigma <= 20 and jitter <= 20, predict at or near 100% of cells meet all four,
  since jitter 20 px/frame alone now holds 39 of 40 held-out cells at noise sigma 8
  (baseline/hard_conditions_a19.json's summary field) and the published jitter scenario's mean
  error fell to 0.92 px (baseline/scenario_baseline.json, "jitter 20px/frame (max)", det_met 4 of
  4, up from 2 of 4 before A19). Predict the plane's weakest cell is the (24, 25) corner, past
  both annexure maxima at once. Surprising: any cell with noise <= 16 and jitter <= 15 failing
  outright, well inside territory A19 and the twelve-scenario grid already cover.
- P2: predict the lowlight row degrades first and furthest, since "random walk, lowlight" is one
  of the two scenarios that still does not meet 4 of 4 (baseline/scenario_baseline.json, err
  10.84 px against the 10 px target, det_met 3 of 4) and lowlight at noise sigma 10 holds only 30
  of 40 held-out cells in the hard-conditions matrix (baseline/hard_conditions_a19.json). Predict
  clear, haze and rain stay at or near 100% through platform speed 20 px/frame, with fog between
  rain and lowlight. Surprising: fog failing worse than lowlight, or any row failing at platform
  speed 0 (no platform motion at all).
- P3: predict the plane holds broadly through salt and pepper <= 10% for spot >= 8 px, since the
  published "salt&pepper 10% (annexure max)" scenario meets 4 of 4 today. Predict the weakest
  cell is small spot (5 px) crossed with the highest salt and pepper (12.5%), since a smaller spot
  carries less detector signal to begin with. Surprising: spot size showing no visible effect on
  salt-and-pepper robustness, which would mean the two axes do not interact.
- Scorecard: predict acquisition, not tracking error or loss, is the binding constraint on the
  "all four" pass rate, since random starts require a search the twelve published scenarios skip;
  TASK-A14's own random-start grid found 52 of 80 acquiring within 2 s against 78 of 80 meeting
  error and 78 of 80 meeting re-acquisition (baseline/annexure_default.json, read via
  a9-measurements/a21-notes.md). Predict the two boundary scenarios (random walk, lowlight; WORST
  CASE all-max) show the lowest all-four pass rates of the twelve. Surprising: any of the nine
  non-boundary, non-jitter scenarios falling below either boundary scenario's rate.

## Runtime

Measured today on 2 cells on this loaded, shared machine (labelled loaded in the record and the
PR). Tuesday's quiet-machine timing decides N and is what the actual held-out run uses; see the
PR description for today's measured seconds per run and the projected total at 8 workers.

## Guards

`PYTHON_CPU_COUNT=4 python verify.py --lane a` must print RESULT: PASS. Both harnesses' --quick
mode must run and write nothing. `python docs/submission/check_freeze.py` must print RESULT:
PASS. This file's commit precedes any commit that runs on a held-out seed (5000..5099 or
6000..6023) in this branch's history. No held-out run happens before Tuesday, and this PR is
never merged by this task.

## Optional handover metric

If lane A sends a cited fine-pointing capture radius from a separate research task, both
harnesses report the percentage of frames inside it and the time to first entry
(core/scorecard.py's measure(), --capture-radius-px). Not run without a cited radius; left as a
hook until then.
