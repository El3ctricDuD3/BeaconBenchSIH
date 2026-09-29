# TASK-A30b: guard A30's reversal restart against a decoy

Lane A. Branch `lane-a/a30b-decoy-guard` at 98b3e6e = origin/main (A30, `Tracker.REVERSAL_RESTART`, is on since #111).
**This file is the pre-registration: the first commit of this branch, pushed before any run of the mechanism, tuning
or held-out.** Everything below the line "RESULT" is written after the held-out runs, once each. Times come from
`date`. Written at 13:25 IST on 29 Sept.

## The ask

The blind review of #111 (`_r111/.review/REVIEW-111-codex.md`, line 40) found that after 30 accepted detections at
+20 px/frame, a single high-SNR decoy at the mirror point (660, 200) makes A30's restart fire: restarts 1, miss 0,
locked True, state [660, 200]. Decide, on the bars below, whether the restart can be made safe against that decoy
without losing what A30 published, and fix three small follow-ups from the #111 review. If all five bars are met the
guard ships on; if not, it stays off and the decoy case is disclosed as work in progress with its exact numbers.

## What the records show (read before any run; nothing here has been run for this task)

- A30 (`core/reversal.py`, `ReversalTracker`) restarts on the FIRST detection the gate rejects, when the track is armed
  (locked, last detection accepted, `hits >= 20`, not white jitter), the detection has SNR >= `REVERSAL_SNR` (15), the
  coasted track moves at least `REVERSAL_MIN_PX` (10) px/frame, and the detection lies within `REVERSAL_TOL_PX` (12) of
  the mirror image of the coasted track. One frame of evidence is enough, so one decoy is enough.
- A30's published numbers to keep: "platform linear, 20 px/frame" mean 1.00 px, p95 0.34 px
  (`baseline/scenario_baseline.json`); 159 of 161 report cells hold (`baseline/reversal_report.json`); worst case 3.88 px
  and 1.93% visible-frame loss.
- The decoy study `core/multi_target_run.py` builds its tracker as `fs.Tracker()` (function `run_with_identity`), not
  through `fs.make_tracker`. So it never runs `ReversalTracker`, and "identical with the switch on and off" holds by
  construction, not by measurement. This is a reading of the code; the Control run below tests it.

## The mechanism (frozen here)

New switch `fsoc_spike.Tracker.REVERSAL_CONFIRM`, default False, set in the block of A30's switches at the end of
`core/fsoc_spike.py`; it acts only through `ReversalTracker` (so only while `REVERSAL_RESTART` is True). No new tuned
parameter: it reuses `REVERSAL_MIN_PX`, `REVERSAL_TOL_PX` and `REVERSAL_SNR` unchanged, so there is no tuning.

Notation, per frame after the last accepted detection, `t` = 1, 2: the base `Tracker.step` has coasted the state to
`x_t`; `c_t = x_t[:2]` is the coasted position, `d_t = x_t[2:4] * dt` the displacement per frame it expects,
`y_t = z_t - c_t` the innovation of the detection `z_t`. Conditions read before the step: locked, `hits >= WARMUP` (20),
`_jit_on` False (A30's).

Frame 1 (A30's conditions, unchanged): the track was armed with `miss == 0`; `z_1` is not None, has SNR >=
`REVERSAL_SNR`, was rejected by the gate as the first outlier (`miss == 1`, one rejected detection); `|d_1| >=
REVERSAL_MIN_PX`; `|y_1 + 2 d_1| <= REVERSAL_TOL_PX`, that is `z_1` lies within the tolerance of the mirror point
`c_1 - 2 d_1` (with constant velocity, `p - d_1` where `p` is the last accepted position).
- A30 (`REVERSAL_CONFIRM` False): restart on `z_1` now. Bit-identical to origin/main.
- Guard (`REVERSAL_CONFIRM` True): no restart. The state stays at the coasted track; `z_1` stays in `_rejected` (the base
  step put it there, and `ego_shift` keeps it in the camera frame); a candidate flag is set for the next frame only.

Frame 2, only if a candidate was held, the tracker is locked and `_jit_on` is False before the step: after the base
step, `z_2` is not None, has SNR >= `REVERSAL_SNR`, was rejected by the gate as the second consecutive outlier (`miss ==
2`, `_rejected == [z_1, z_2]`), `|d_2| >= REVERSAL_MIN_PX`, and `|y_2 + 4 d_2| <= REVERSAL_TOL_PX`, that is `z_2` lies
within the tolerance of `c_2 - 4 d_2`, the mirrored track continued one more frame (with constant velocity, `p - 2 d`).
Then restart on the newer detection: state `[z_2, v, 0, 0]` with `v = (z_2 - z_1) / dt` (TASK-A11's velocity from two
consecutive rejected detections), the covariance the same diagonal as A30's and A11's, `miss` 0, `_rejected` emptied,
`restarts` + 1.

Anything else, at either frame: the candidate is dropped (the flag lives one frame) and the frame is left to the gate and
to TASK-A11's restart (`REINIT_AFTER` 3, on three rejected detections on a straight line), exactly as the base tracker
does today. Nothing but `ReversalTracker.step` changes; `make_tracker` and the base `Tracker` are untouched.

Worked geometry, 30 accepted detections at 100 + 20 k px (last accepted 680), y = 200:
- coasted position at frame 1: 700, `d_1` = 20, mirror point 700 - 40 = 660: the decoy at (660, 200) is a candidate.
- Case A, one decoy: frame 2 has the real target back at 720 (gate accepts, candidate dropped) or no detection (dropped).
  The reversal restart never fires; the state stays on the coasted track (700, 200) after the decoy frame.
- Case B, decoy held still at (660, 200) for 3 frames: at frame 2 `c_2` = 720, `y_2` = -60, `|y_2 + 80|` = 20 > 12: dropped.
  At frame 3 TASK-A11's ordinary restart sees three rejected detections on a straight line (second difference 0) and
  restarts on the decoy, state [660, 200], velocity 0, exactly as the stock tracker does today. That is not the reversal
  restart and is reported as it is; it is prior behaviour and not a change of this task.
- A genuine reversal (platform linear at 20 px/frame): `z_1 = p - d`, `z_2 = p - 2 d`: frame 1 is left coasting (error
  2 d = 40 px, as the stock tracker), frame 2 restarts (error about 0, against the stock tracker's 80 px). The guard's
  price is therefore one frame at about 40 px per restartable reversal, where A30 has about 0 px.

## Tuning

None: there is no tuned parameter. Implementation check on tuning seeds 1 to 5 only, before the held-out runs: "platform
linear, 20 px/frame" (the grid scenario at seeds 1 to 5), guard on against guard off, and every tuning cell with 0
restarts equal to A30's in every recorded field. It reports numbers and changes nothing; a difference from A30 with 0
restarts is a bug, and the run is discarded, fixed and counted. The held-out runs are made whatever it shows.

## Held-out, each run once, from a committed tree, `--workers 2` (`PYTHON_CPU_COUNT=2`), sequentially

- H1 the 12-scenario grid, guard on: `python core/hard_conditions.py --grid --set Tracker.REVERSAL_CONFIRM=True --out
  baseline/confirm_grid.json`.
- H2 the 161 report cells, guard on: `python core/hard_conditions.py --seeds report --workers 2 --set
  Tracker.REVERSAL_CONFIRM=True --out baseline/confirm_report.json`.
- H3 switch off, bit for bit (bar 5): the method of A30's H4 (`a9-measurements/a30-scratch/h4.py`, extended to hash the
  `ReversalTracker` state after each step): origin/main 98b3e6e (`git archive`) against this tree at its defaults
  (`REVERSAL_RESTART` True, `REVERSAL_CONFIRM` False), on "platform linear, 20 px/frame" seed 0, "lowlight, noise 10 |
  random | 10" and the report video `fullscreen-2000x2000-seed11-10s-crf23.mp4` through both loops; every detection,
  tracker state and controller output hashed, every result field compared. Plus the 161 report cells at the defaults
  compared with `baseline/reversal_report.json`, field by field.
- H4 control, not a bar: `core/multi_target_run.py` as committed, then the same study with the tracker built through
  `fs.make_tracker` (a scratch script, not committed) with A30 off, A30 on, and A30 on with the guard.

## The bars (the brief's, fixed; all five are required for the guard to ship on)

1. Constructed decoys, unit tests in `core/test_reversal.py`: 30 accepted detections at +20 px/frame then (A) one decoy
   at (660, 200), and (B) the decoy held still at (660, 200) for 3 frames: with the guard on, the reversal restart never
   fires (`restarts` 0) and the state does not end on the decoy through it. In case B, TASK-A11's restart on frame 3 and
   its result are reported as they are.
2. "platform linear, 20 px/frame" in H1: p95 error at most 35.46 px and mean at most 6.44 px (A30's bar 1). Reported
   beside A30's 0.34 and 1.00 px.
3. H1: no row goes from meeting a target to missing it against `baseline/scenario_baseline.json`, on the scored pair
   and the strict pair (acquisition, error, loss, re-acquisition, six readings); the compound worst case keeps its error
   at or under 10 px and its visible-frame loss at or under 1.93%.
4. H2: at least 159 of the 161 cells hold and no cell that holds in `baseline/reversal_report.json` fails.
5. H3: with the guard off, bit-identical to origin/main on the cells and the video path.

All five met: a separate LAST commit sets `REVERSAL_CONFIRM = True`, re-baselines only the values that moved (each
listed, old and new), updates any `docs/submission/FREEZE-TABLE.md` row whose value or line moved, and
`python docs/submission/check_freeze.py` must print RESULT: PASS. Any missed: the switch stays off, and the PR names the
bar and its numbers. A pass or fail is never adjusted after the fact; no threshold moves.

## Predictions (written before any run of the mechanism; each is scored right or wrong in the result)

1. Bar 1 unit tests: case A ends with `restarts` 0, `miss` 1, locked, state equal to the stock tracker's (the coasted
   track at 700, 200); case B ends after frame 3 with `restarts` 0 and the state on (660, 200) through TASK-A11, equal to
   the stock tracker's state. Probability 97%.
2. With the guard off, the same case A ends with `restarts` 1 and state [660, 200] (the reviewer's blocker reproduced).
   Probability 99%.
3. A genuine constant-speed reversal: with the guard on the restart fires at frame 2 with the state on `z_2` and a
   velocity of -20 px/frame within 5 px/s; error at frame 1 is 40 px. Probability 95%.
4. Bar 2, "platform linear, 20 px/frame": the 30 frames that sit at about 40 px (frame 1 after each of the 28 restartable
   reversals, plus the unguarded first reversal's 40 and 80 px) are about 5.2% of the 574 locked frames, on the line the
   95th percentile falls on. Prediction: p95 lands above the bar, between 38 and 42 px, so bar 2 is MISSED. Probability
   65%; p95 at or under 35.46 px, 30%; anything else, 5%. The mean rises from 1.00 px to between 2.0 and 3.5 px (at or
   under 6.44 px, probability 95%).
5. Bar 3: no row regresses and the worst case stays at 3.88 px and 1.93% (the jitter verdict disarms it, as in A30).
   Probability 85%.
6. Bar 4: 159 to 161 of 161 hold, none of the 159 lost, and at least 120 of the 161 cells identical to A30's record in
   error and loss. Probability 75% for the first two together.
7. Bar 5: identical on every hashed record and every result field. Probability 98%.
8. Control: the study as committed gives the same numbers as A30 off (it never builds a `ReversalTracker`); with the
   tracker through `make_tracker` the identity detector stays at 0.00% wrong-target frames under A30 off, A30 on and the
   guard, and the stock detector stays within 2 points of 44.28% under each. Probability 80%.
9. All five bars met: probability 25% (driven by prediction 4).

## Follow-ups (each its own commit, each with a test or a printed check; measured on tuning seeds only)

- a. CodeRabbit #111, `core/fsoc_spike.py` near line 1294: when `sc.searches` is true, the acquisition hand-over builds a
  base `Tracker`, so `REVERSAL_RESTART` does not apply after a random-start acquisition. Confirm by reading and one short
  run (the type of the tracker after the hand-over). New switch `Tracker.HANDOVER_USES_FACTORY`, default False, routing the
  tracking-field stage through `make_tracker(sc, dt)` (the tracking field's pixel scale is `sc.deg_per_px`, which is what
  `make_tracker` reads). One short random-start comparison, on and off, on tuning seeds. NOT turned on in this PR (it
  would move the 1,200-run scorecard, which cannot be rerun today).
- b. CodeRabbit #111, `core/feedforward_tune.py` near line 144: the harness builds its stage objects outside the measured
  factories. Route them through `make_tracker` / `make_controller`. Harness only; whether any committed record would
  change is stated (it should not).
- c. `core/test_target_shapes.py` line 146 fails on main since #98 (ALL_MOTIONS now includes USER_MOTIONS). Read #98's
  change first; fix the test to the intended behaviour, or, if the code is wrong, stop and say so.
  `python -m unittest core.test_target_shapes` must pass.

## Counted

Every run is a trial. Planned: unit tests (not counted as runs); implementation check on tuning seeds 1 to 5: 10 scenario
runs (5 on, 5 off) plus the cells at 0 restarts; held-out: H1 (13 lines), H2 (161 cells), H3 (3 hashed pairs of runs and
161 cells at defaults), H4 (control, 3 variants x 10 study runs, plus the committed one); follow-up a: 2 short runs. A run
that crashes without writing a result is rerun once and disclosed.

---

# ADDENDUM 1: the frame-2 geometry is restated (written before any tuning-seed or held-out run)

Written at 13:27 IST on 29 Sept. **What happened:** after implementing the mechanism as frozen above, the unit
tests of `core/test_reversal.py` and one 3 s smoke loop (the test scenario, seed 901, which is neither a tuning seed nor a
report seed; 2 trials, counted) were run. In the loop the guard confirmed 1 of the 3 reversals A30 restarts on (frames
30, 50, 70). At the reversal of frame 50 the frame-2 test read 12.2 px against the tolerance of 12. **Why:** the frozen
frame-2 test `|y_2 + 4 d_2|` measures the detection against `c_2 - 4 d_2`, so the tracker's estimate of the speed enters
with a lever of 4, twice A30's lever of 2. The tracker's speed at that turn was 17.3 px/frame against a true 20, so its
error moves the mirror point by 10.7 px at frame 2 (5.4 px at frame 1). The tolerance cannot simply be scaled: a decoy held
still at (660, 200) is only 20 px from the continued mirror point (640, 200) at 20 px/frame, so a tolerance of 24 would
confirm it and fail bar 1 case B.

**The restated frame-2 condition (replaces "Frame 2" above; frame 1, the switch, the restart state and everything else are
unchanged).** At frame 1 the candidate stores the displacement it shows from the last accepted position `p`: `u = z_1 - p`,
where `p` is the state position before the step (the last accepted, filtered position, in the frame-1 camera frame). `u`
is measured, not estimated, and a displacement does not change when `ego_shift` moves the frame. At frame 2, only if a
candidate was held, the tracker is locked and `_jit_on` is False before the step: after the base step, `z_2` is not None,
has SNR >= `REVERSAL_SNR`, was rejected as the second consecutive outlier (`miss == 2`, `_rejected == [z_1', z_2]`, `z_1'`
being `z_1` after `ego_shift`), `|u| >= REVERSAL_MIN_PX`, and `|z_2 - (z_1' + u)| <= REVERSAL_TOL_PX`: the detection
lies where the turned track, continued one more frame at the displacement it showed, would be. Then restart on `z_2` with
`v = (z_2 - z_1') / dt`, as before. The tolerance, the minimum speed and the SNR floor are the switch's own, not new
parameters; there is still no tuning.

Worked geometry with the same 30 detections: `p` = 680, `z_1` = 660, `u` = -20, the continued point is 640. Case A and
case B as above: case B's second decoy at 660 is 20 px from 640 (> 12), dropped; A11 restarts on frame 3. A genuine
reversal: `z_2` = 640 (plus noise), confirmed at frame 2 whatever the tracker's own speed estimate, because it uses no
estimate. **Known limit, disclosed in advance:** a decoy pair that itself moves like the reversed target for two frames
(660 then 640 here) is indistinguishable from a real reversal and gets through; the guard raises the evidence needed from
one detection to two, it does not identify the target.

**Predictions 3 and 4 stand unchanged in kind; added:** 10. In the 3 s smoke loop (seed 901) the guard restarts on at
least 2 of the 3 reversals (probability 85%; 3 of 3, 55%). Scored in the result.

**Counted, addendum 1:** the unit tests and 1 smoke loop (frozen geometry) and 1 smoke loop after the restatement are
trials; both are disclosed in the PR as a deviation: the frame-2 geometry changed after a smoke run, before any tuning
or held-out run.

---

# ADDENDUM 2: the control is made real (lane A's instruction, written before the control is run; the control is reported, not a bar)

Written at 13:28 IST on 29 Sept. Lane A (via the coordinator) asked that the decoy study exercise A30's restart, since
`run_with_identity` builds `fs.Tracker()` and so never ran it. **The change:** `core/multi_target_run.py` gains `--tracker
{stock,factory}` (default `stock`, the code path as committed, so no committed record moves), `--set Class.ATTR=VALUE` (the
switches, as `core/hard_conditions.py` takes them) and `--out FILE`. With `--tracker factory` the tracker is built by
`fs.make_tracker(sc, fs.DT)` at the scene's scale, and each row also records `reversal_restarts` (the tracker's `restarts`, 0 if it
has none). With `factory` the record goes to `--out` (default `multi_target_results_factory.json`, never
`multi_target_results.json`). The study itself, the separations, the detectors and the 20 s duration are unchanged.

**The runs (each once, from the committed tree, sequentially, one process):** (a) as committed, `--tracker stock` (reproduces the
record: identity 0.00% and stock 44.28% wrong-target frames); (b) `--tracker factory --set Tracker.REVERSAL_RESTART=False`;
(c) `--tracker factory` at the defaults (A30 on, `REVERSAL_CONFIRM` False); (d) `--tracker factory --set
Tracker.REVERSAL_CONFIRM=True` (both on). Reported: per variant and detector, the share of all locked frames on the wrong
target (the table's last lines), the transfers mid-track and the total `reversal_restarts`, beside 0.00% and 44.28%.

**Predictions (scored in the result):** 11. (a) reproduces 0.00% and 44.28%. Probability 95%. 12. (b), (c) and (d) equal (a) in
the wrong-frame shares of both detectors and `reversal_restarts` is 0 in (c) and (d), because the circular scene never moves at
10 px/frame, so the restart stays disarmed. Probability 70%; if the restart does arm in (c), the identity detector's share
stays at 0.00% (probability 80%) and the stock detector's within 2 points of 44.28% (probability 70%).

**Counted, addendum 2:** 4 variants x 10 study runs (5 separations x 2 detectors) + 1 single-target control per variant.

---

# RESULT (PARTIAL: stopped by lane A at 14:00 IST on 29 Sept, after H1, H2 and the hash part of H3; the guard stays OFF)

Held-out runs, each once, from a `git archive` snapshot of commit 3885fae (the guard, its tests, the decoy-study option and the
harness config; the follow-up commits after it change nothing while their switches are off), `--workers 2`. Records:
`baseline/confirm_grid.json` (H1), `baseline/confirm_report.json` (H2). Not run: H4 (the decoy-study control, one run was in
flight and was stopped without a result) and the 161 cells at the defaults for bar 5. No PR, no `verify.py`, no ship-on commit.

| bar | threshold | value | result | source |
|---|---|---|---|---|
| 1 constructed decoys | restarts 0, state not on the decoy through the reversal restart | case A: restarts 0, miss 1, state 700 (coasted); case B: restarts 0, TASK-A11 restarts on frame 3 onto (660, 200), velocity 0, equal to the stock tracker | met | `python -m unittest core.test_reversal`: Ran 18 tests, OK |
| 2 platform linear p95 / mean | 35.46 px / 6.44 px | 39.89 px / 2.83 px (A30: 0.34 / 1.00) | **MISSED** (p95), mean met | `baseline/confirm_grid.json` |
| 3 grid | 0 rows lose a target; worst case at most 10 px, 1.93% | 0 regressions; 12 of 12 rows 4 of 4; worst case 3.88 px, 1.93%, identical | met | `baseline/confirm_grid.json` |
| 4 161 report cells | at least 159 hold, none of A30's lost | 159 hold, 0 lost, 130 of 161 identical to A30's record | met | `baseline/confirm_report.json` against `baseline/reversal_report.json` |
| 5 switch off, bit for bit | identical to origin/main | 4 of 4 hashed records identical (platform linear seed 0 `0a17a989...ddd7`, lowlight random 10 `397a56da...c670`, report video `78ec7dde...aafd`, video through run() `cbd682d8...5666`); the 161 cells at the defaults NOT RUN | met on the hashed cells and the video path, 161-cell part open | `a9-measurements/a30b-scratch/h3_head.txt`, `h3_base.txt` |

Why bar 2 is missed: the guard leaves the first frame after each restartable reversal coasting, 2 v = 40 px off. 26 such
frames per run (tuning seeds 1 to 5: 26 restarts per cell) plus the unguarded first reversal's 40 and 80 px are about 5% of
574 locked frames, which is where the 95th percentile falls. The mean is fine (2.83 px), the p95 is 39.89 px. So the frozen
mechanism cannot protect against a one-frame decoy and keep A30's p95: all five bars are not met and the guard stays off. The
reviewer's case stays reproducible with A30 on: after 30 accepted detections at +20 px/frame, one decoy at (660, 200) gives
restarts 1, state [660, 200] (test `test_the_same_case_a_restarts_on_the_decoy_with_the_guard_off`). Untested idea, not run and
not pre-registered: report the candidate frame's position without letting it restart the filter, which trades the lock-on for a
one-frame blip of the estimate.

Implementation check on tuning seeds 1 to 5 (110 cells, `a9-measurements/a30b-scratch/impl_check.json`): 88 cells with 0
restarts in both A30 and the guard, 0 of them differ from A30 in any recorded field; guard restarts 137 against A30's 239 (130 of
them platform linear in both); no cell that holds under off or under A30 fails under the guard; platform linear mean 6.479 (off),
1.034 (A30), 2.858 (guard), mean p95 55.50, 0.33, 39.90.

Predictions scored: 1 right; 2 right; 3 right; 4 right (p95 39.89 is inside 38 to 42, mean 2.83 inside 2.0 to 3.5); 5 right;
6 right (159 hold, none lost, 130 of 161 identical, at least 120 predicted); 7 right on the 4 hashed records, its 161-cell part not
run; 8 not run; 9 wrong (I gave 25% that all five bars are met; bar 2 is missed); 10 right (the guard restarted 3 of 3 in the
seed 901 smoke loop; I gave at least 2 of 3 85% and 3 of 3 55%); 11 and 12 not run.

Deviations: addendum 1 (frame-2 geometry restated after a smoke loop, before any tuning or held-out run); addendum 2 (the
control made real, lane A's instruction); the held-out tree is 3885fae, the branch head is later; the run was stopped at
14:00 by lane A. Trials: unit tests; smoke loops on seed 901: 1 (frozen geometry) + 3 (stock, A30, guard); tuning seeds: 5 (smoke)
+ 110 (implementation check); follow-up a: 4 short runs (seeds 1 and 2, on and off) + 2 test runs; H1 13 lines; H2 161 cells; H3
4 hashed records on each of 2 trees; the control: 1 run started and stopped, no result.

---

# ADDENDUM 3: the decoy control and bar 5 (written after the runs, from their records)

Written at 15:19 IST on 29 Sept. Krishna's machine ran the five commands below once each from
c6ed75b, before that branch was merged, sequentially from 14:05 to 14:18 IST. None was rerun.
The seconds and exit codes are in the message of commit 840e572, which added the records; each
run's printed summary agrees with its record. The committed copies of the output are named
below.

| run | command and recorded output | seconds | exit |
|---|---|---:|---:|
| (a) stock | `python core/multi_target_run.py --tracker stock --out ../a30b-out/mt_a.json`; `baseline/a30b_mt_a.json` | 91 | 0 |
| (b) A30 off | `python core/multi_target_run.py --tracker factory --set Tracker.REVERSAL_RESTART=False --out ../a30b-out/mt_b.json`; `baseline/a30b_mt_b.json` | 98 | 0 |
| (c) A30 on, guard off | `python core/multi_target_run.py --tracker factory --out ../a30b-out/mt_c.json`; `baseline/a30b_mt_c.json` | 124 | 0 |
| (d) A30 on, guard on | `python core/multi_target_run.py --tracker factory --set Tracker.REVERSAL_CONFIRM=True --out ../a30b-out/mt_d.json`; `baseline/a30b_mt_d.json` | 99 | 0 |
| bar 5 defaults | `python core/hard_conditions.py --seeds report --workers 8 --out a30b-out/default_report.json`; `baseline/a30b_default_report.json` | 353 | 0 |

The percentage is `100 * sum(swap_frames) / sum(locked_frames)` across each detector's
five separation rows, not an average of the five row percentages. A swap is a locked frame
whose tracker position is closer to a distractor than to the designated target. Wrong at
acquisition and transferred mid-track count rows out of five. The published stock-study
reference is identity **0.00%**, stock **44.28%**.

| variant and record | detector | wrong-target locked frames | wrong at acquisition | transferred mid-track | reversal restarts |
|---|---|---:|---:|---:|---:|
| (a) `baseline/a30b_mt_a.json` | stock | 1269/2866 = 44.28% | 2/5 | 4/5 | 0 |
| (a) `baseline/a30b_mt_a.json` | identity | 0/2870 = 0.00% | 0/5 | 0/5 | 0 |
| (b) `baseline/a30b_mt_b.json` | stock | 1269/2866 = 44.28% | 2/5 | 4/5 | 0 |
| (b) `baseline/a30b_mt_b.json` | identity | 0/2870 = 0.00% | 0/5 | 0/5 | 0 |
| (c) `baseline/a30b_mt_c.json` | stock | 1269/2866 = 44.28% | 2/5 | 4/5 | 0 |
| (c) `baseline/a30b_mt_c.json` | identity | 0/2870 = 0.00% | 0/5 | 0/5 | 0 |
| (d) `baseline/a30b_mt_d.json` | stock | 1269/2866 = 44.28% | 2/5 | 4/5 | 0 |
| (d) `baseline/a30b_mt_d.json` | identity | 0/2870 = 0.00% | 0/5 | 0/5 | 0 |

For (a), the base tracker has no `reversal_restarts` field; 0 denotes that no reversal
restart mechanism is present. For (b) to (d), the field is present in every row and sums
to 0. The table was independently counted from the JSON rows and agrees with each run's
printed summary.

**Bar 5:** `baseline/a30b_default_report.json` and
`baseline/reversal_report.json` have the same 161 cell names; **161 of 161 cells are
identical field by field, with 0 differing cell fields**. The whole JSON objects differ
only in the `overrides` metadata: the older record names
`Tracker.REVERSAL_RESTART=True` explicitly, while the new run uses that default.
The four hashed H3 records in the partial RESULT are also identical. Thus the 161-cell
part is now complete and **bar 5 is met in full** for the specified cells and video path.
The defaults run prints 159 of 161 strict cells and 160 of 161 on the scored pair.

**Predictions scored from these records:** 7's remaining 161-cell part is **right**
(161/161 identical; `baseline/a30b_default_report.json` against
`baseline/reversal_report.json`), completing its earlier four-hash result. 8 is
**right**: identity is 0.00% for (b), (c) and (d), and stock is 44.28% in each,
0.00 points from the published 44.28% (`baseline/a30b_mt_b.json`,
`baseline/a30b_mt_c.json`, `baseline/a30b_mt_d.json`). 11 is **right**:
(a) is identity 0.00% and stock 44.28% (`baseline/a30b_mt_a.json`).
12 is **right**: (b), (c) and (d) have the same wrong-frame shares as (a),
and (c) and (d) each have 0 reversal restarts in both detectors
(`baseline/a30b_mt_a.json` through `baseline/a30b_mt_d.json`).

The control now actually exercises `make_tracker` in (b) to (d), instead of
assuming A30's effect from the stock study's base `Tracker`. It shows no change
to these two-detector circular-scene results because the reversal restart never
arms here; it does not resolve the constructed one-decoy failure. Bar 2 remains
**MISSED** at 39.89 px p95 against 35.46 px, so all five bars are not met and
the guard stays **OFF**.

**Counted, addendum 3:** five commands, each once: four decoy-study variants,
each with five separations by two detectors plus one single-target control
(44 scenario runs in total), and one defaults report of 161 cells. No reruns.
