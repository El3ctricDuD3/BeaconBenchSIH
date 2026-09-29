# TASK-A30: velocity feed-forward in the pan-tilt command

Lane A. Branch `lane-a/a30-feedforward` at 6047d87 = origin/main (the final code, low-light mode on). **This file is the
pre-registration: the first commit of this branch, pushed before any run of a feed-forward mechanism and before any
held-out run.** Everything below the line "RESULT" is written after the held-out runs, once each. Times come from
`date`. Pushed at 09:23 on 29 Sept.

## The ask

Every scenario meets ISRO's targets on the mean, but "platform linear, 20 px/frame" has a mean error of 6.44 px and a
p95 of 50.66 px (`baseline/scenario_baseline.json`, that row's `err` and `p95`), and the controller saturates on 35.2%
of its frames. Rivals publish feed-forward results (ASTRAQ 12.80 to 3.74 px, SAT 21.60 to 2.53 px,
`docs/research/rival-gap-analysis.md`, section 2, row 14). Build a velocity feed-forward in the pan-tilt command so the
camera leads a moving target, behind switches that are off by default, and ship it on only if the four bars below are
met on held-out data.

## What the records already show (diagnostic run before this file, feed-forward code absent)

A diagnostic on tuning seeds 1 to 5 only: the published "platform linear, 20 px/frame" scenario at seeds 1 to 5 under
three loop gains, kp 0.25, 0.55 (shipped) and 0.9, 15 runs, 09:15 to 09:16 on 29 Sept
(`a9-measurements/a30-scratch/diag.py`, `diag.log`, `diag.json`; not committed, its numbers are quoted here and the
harness of this task reproduces it with `--diag`). Mean over the five seeds, then the range in brackets:

| controller | estimate error mean px | estimate p95 px | estimate max px | pointing mean px | pointing p95 px | saturated frames % |
|---|---|---|---|---|---|---|
| kp 0.25 | 6.47 | 54.90 (50.46 to 71.97) | 86.38 | 70.44 | 93.81 | 2.4 |
| kp 0.55, shipped | 6.48 (6.44 to 6.64) | 55.50 (50.48 to 75.04) | 87.93 | 49.32 | 86.71 | 35.2 |
| kp 0.9 | 6.48 | 55.49 (50.45 to 74.98) | 87.94 | 50.13 | 98.13 | 56.6 |

Pointing (boresight) error is the distance from the image centre to the true beacon, on the frames where the tracker is
locked (the frames the estimate error uses). Estimate error is the distance from the tracker's position to the true
beacon (`run()`'s `err_mean_px`, `err_p95_px`, `err_max_px`).

1. **The estimate error does not follow the command.** Three controllers that give pointing means from 49.32 to 70.44 px and saturated shares from 2.4% to 56.6% leave the estimate error's mean, p95 and max unchanged to the
   decimal shown. The reason is in the code: `Tracker` filters in a camera-compensated frame (`ego_shift` removes the
   commanded pan and tilt from the state), so the innovation, the gate and the restart see the target's motion relative
   to the platform, not where the camera points.
2. **The tail is the tracker's latency at each platform reversal.** The linear platform turns back at u = 0.25 and 0.75
   of its path: at frames 10, 30, 50 and so on, 30 reversals in 600 frames, one of them (frame 310) inside the forced
   blackout. Mean estimate error at frames 0 to 6 after a reversal: 0.13, 40.03, 80.04, 0.06, 0.06, 0.09, 0.71 px. The
   filter keeps predicting the old direction, the gate rejects the first detections after the turn, and the restart of
   TASK-A11 (`REINIT_AFTER` = 3) fires on the third: errors of 2v and 4v (v = 20 px/frame), then 0.06 px. 61 frames
   have an estimate error over 30 px, 57 of them within 0 to 3 frames after a reversal; outside those windows the mean
   estimate error is 0.68 px.
3. **The p95 is a fragile statistic here.** 574 locked frames, 29 visible reversals: the 29 frames near 80 px are 5.05%
   of them, so the p95 sits at the edge between the 40 px group and the 80 px group (50.66 px at seed 0, 50.5 to 75.0
   across seeds 1 to 5). Reaching 35.46 px needs the 40 px group to shrink as well: the tracker would have to see the
   reversal at least one frame sooner. That is a change to the tracker's restart, not to the command.
4. **The pointing error is where feed-forward acts, and it is slew-limited on this row.** The shipped controller's
   pointing error on the row is 49.32 px mean, 40.95 px median, 86.71 px p95; after a reversal it peaks at 81.8 px three frames later and is still 68.2 px at frame 6; the slew limit (5 deg/s, 26.7 px/frame) leaves at most 6.7 px/frame of closing speed over the platform's 20 px/frame.

The bars below are the brief's, fixed before this diagnostic and not moved by it. What the diagnostic changes is the
predictions.

## The mechanism (frozen here)

`core/feedforward.py`, `FeedForwardController`, a subclass of `fsoc_spike.Controller`. It runs the shipped controller's
law and adds a term to the pan and tilt step before the existing slew clamp: G times the tracker's velocity state
(`Tracker.x[2]`, `x[3]`, px/s in the camera-compensated frame) times dt times deg per px. The sum goes through the
clamp the controller already has (`max_slew` x dt, 0.1667 deg/frame at 5 deg/s, direction kept), and the gimbal travel
clamp in `run()` is unchanged, so the slew and travel limits hold. The integrator, kp and ki are the shipped ones.

- **Candidate 1**, the briefed mechanism: the term is applied on every frame the controller runs (the track is locked).
  Switch `Controller.FEEDFORWARD`, False by default.
- **Candidate 2**: the same term, applied only when the velocity estimate is fresh and means something: the last
  detection was accepted (`trk.miss == 0`), the tracker does not judge the beacon's displacement to be white jitter
  (`not trk._jit_on`, TASK-A19), and the track has 20 consecutive accepted detections (`trk.hits >= 20`, the length of
  the jitter window, so the first jitter verdict exists before the term can act). Switch
  `Controller.FEEDFORWARD_GATED`, False by default; with both True, candidate 2 applies.
- **Gain** `Controller.FEEDFORWARD_GAIN`, from the set {0.5, 0.75, 1.0} by the rule below; the default is set to the
  frozen value only if the switch ships on.
- **Wiring**: `fsoc_spike.make_controller(sc, dt)` returns exactly today's `Controller` while both switches are False.
  Three lines of `core/fsoc_spike.py` are edited in place (the signature of `Controller.update`, which gains an unused
  `trk=None`, the construction of the controller in `run()`, and its call), and the switches and `make_controller` are
  added after every line the freeze table cites, so no cited line moves.
- The optional briefed extras are not built: no acceleration term, no predicted-position lead, no second tracker.

## Tuning, on tuning seeds only (1 to 5; seed 0 is the published scenarios' and 10 to 19 are the report seeds)

Cells, 110: `hard_conditions.CONDITIONS` (low light noise 10, low light noise 6, jitter 20 px/frame, salt and pepper
10%) x 4 motions x seeds 1 to 5 (80), the 12 published scenarios at seeds 1 and 2 (24), the compound worst case at
seeds 3, 4, 5 (3) and "platform linear, 20 px/frame" at seeds 3, 4, 5 (3). Configurations, 7: off, candidate 1 and
candidate 2 each at gain 0.5, 0.75 and 1.0 = 770 runs. Harness `core/feedforward_tune.py`, 4 workers. For each cell it
records the estimate error and the pointing error (mean, median, p95, max), loss, acquisition, re-acquisition, the
saturated share and the frames on which the term was applied. **The rule, fixed here before any run of a
configuration.** Each configuration c is scored against off on the same cells:

- L(c): cells that hold under off (`hard_conditions.holds`, strict) and not under c.
- W(c): worst-case seeds 1 to 5 on which the estimate error or the strict loss is higher than off's.
- P(c): pointing guards violated, of two: any of the 12 published rows (mean over seeds 1 and 2) whose pointing mean
  exceeds 1.05 x off's plus 0.5 px; the platform linear row (seeds 1 to 5) whose pointing p95 exceeds 1.10 x off's.
- E(c): 1 if the platform linear row's estimate mean (seeds 1 to 5) exceeds 1.05 x off's, else 0.
- J(c): the mean over the 12 published rows (seeds 1 and 2) of the pointing mean under c divided by off's. Lower is better.

The frozen configuration is the one with the lowest (L, W, P, E, floor(J / 0.02)), compared in that order; a remaining tie
goes to candidate 2, then to the lower gain. A configuration that fails a guard can still be frozen if it is the best
of its kind: the PR then says which guard failed. Implementation check: every cell in which the term was applied on 0
frames equals off in every recorded field; a failure is a bug, and the run is discarded, fixed and counted. The tuning
result and the frozen configuration are appended to this file and pushed before any held-out run.

## Held-out, each run once, at the frozen configuration, sequentially, 4 workers

- H0 today, for "passes today": the 161 report cells at this tree's default (switch off), from an untouched copy of
  6047d87, `python core/hard_conditions.py --seeds report --workers 4 --out baseline/hard_conditions_ff_off.json`,
  compared with `baseline/hard_conditions_lowlight.json` (159 of 161); any difference is reported. It runs no
  feed-forward code, so it may start before the tuning result is pushed.
- H1 the 12-scenario grid: `python core/hard_conditions.py --grid --set Controller.FEEDFORWARD=True [--set
  Controller.FEEDFORWARD_GATED=True] --set Controller.FEEDFORWARD_GAIN=G --out baseline/feedforward_grid.json` (the 13
  lines verify.py compares, against `baseline/scenario_baseline.json`).
- H2 the held-out cells, 161, report seeds 10 to 19: `python core/hard_conditions.py --seeds report --set ... --workers
  4 --out baseline/feedforward_report.json`.
- H3 pointing, secondary, not in the bars: `python core/feedforward_tune.py --points`, the 12 published rows at seed 0
  and "platform linear, 20 px/frame" at report seeds 10 to 19, off and at the frozen configuration, estimate error and
  pointing error side by side: `baseline/feedforward_points.json`.
- H4 switch off, bit for bit: the base commit 6047d87 (`core/` extracted with `git archive`) against this branch with
  both switches False, on one simulated cell ("platform linear, 20 px/frame", seed 0) and one of the 10 report videos of
  A18 (`a10-videos-report`, seed 11, no dropout): every detection, every tracker state and every controller output
  hashed, and every result field compared.

## The bars (the brief's, fixed; all four are required for the switch to ship on)

1. "platform linear, 20 px/frame" in H1: the p95 error falls by at least 30% (50.66 px to 35.46 px or less) and its mean
   does not rise (6.44 px).
2. In H1 no row goes from meeting a target to missing it (each of acquisition, error, loss and re-acquisition, compared field by field with `baseline/scenario_baseline.json` on the scored pair and on the strict pair; `hard_conditions.py --grid` itself tags only a fall from 4 of 4), and the compound worst case keeps its error at or under 10 px and its visible-frame
   loss at or under 1.93% (today 3.88 px and 1.93%; read at two decimals, as the baseline prints them).
3. In H2 at least 159 of the 161 cells hold, and no cell that holds today fails.
4. H4: with the switch off, the tracking is bit-identical on the video and on the cell.

Met on all four: the switch ships on, in a last commit that changes the default and re-baselines only the values that
moved, each disclosed; I do not merge it and lane A reviews it. Missed on any: it stays off, and the PR reports that
bar with its numbers. If it stays off, whether to ship feed-forward on a pointing-error bar instead is a decision for
Nilay and needs its own pre-registration; nothing here changes a published number.

## Predictions (written before any run of a feed-forward configuration; each is scored right or wrong in the result)

1. **Estimate error is invariant to the term.** On the platform linear cells every configuration's estimate mean (mean
   over seeds 1 to 5) is between 6.28 and 6.68 px; no configuration lowers the mean of the five p95s from 55.5 px to
   38.9 px or less; the estimate error at frames 1 and 2 after a reversal stays between 35 and 45 and between 70 and 90
   px.
2. **Pointing on the platform row moves modestly.** The best configuration lowers the pointing mean of the row (seeds 1
   to 5) from 49.3 px to between 38 and 47 px (5% to 23%), because the slew limit, not the lead, sets the recovery
   after a reversal. Candidate 1 raises that row's pointing p95 above off's 86.7 px (to between 90 and 105 px), since
   its term keeps pushing the old direction during the two blind frames; candidate 2 keeps it within 3 px of off's.
3. **Pointing elsewhere falls a lot.** For the frozen configuration J is between 0.30 and 0.55: on the smooth rows the
   pointing mean falls by more than half (a lag of v / kp, 4 to 8 px, to under 2 px), on the rows with jitter it does
   not move.
4. **Candidate 2 stays out of jitter.** In the 20 tuning cells with jitter 20 px/frame and in the worst case at seeds
   1 to 5, the term is applied on 0 frames in at least 22 of those 25 cells, and those cells equal off in every field.
   Candidate 1 fails W on at least 3 of the 5 worst-case seeds (a changed camera path re-draws a chaotic row: the
   worst case's strict loss at seeds 1 to 5 is 9.67 to 27.17% against seed 0's 5.83%); candidate 2 fails W on at most 1.
5. **The switch stays off.** Bar 1 is missed: in H1 the platform row's p95 is between 40 and 70 px and its mean between
   6.2 and 6.7 px (the mean does not rise, the p95 does not fall by 30%). The saturated share of that row rises, from
   35.2% to between 40 and 65%, because the term takes 20 of the 26.7 px/frame the clamp allows. The probability that
   bar 1 is met: under 3%.
6. Bar 2 in H1: if candidate 2 is frozen, no row regresses and the worst case stays at 3.88 px and 1.93% because it is
   not engaged (probability 70%); if candidate 1 is frozen, the worst case's visible-frame loss rises above 1.93%
   (probability 85%).
7. Bar 3 in H2: 157 to 160 of 161 cells hold; the probability that none of today's 159 fails is 55%. The 40 jitter cells
   are identical to off if candidate 2 is frozen.
8. H4 identical in every field, on the cell and on the video (probability 97%).
9. H3: on "platform linear, 20 px/frame" at seeds 10 to 19 the pointing mean goes from 49 (plus or minus 2) to between 38
   and 47 px, and the estimate p95 does not fall by 30% on any of the ten seeds.

## Counted

Diagnostic 1: 15 runs (tuning seeds 1 to 5, before this file). Tuning: 7 configurations x 110 cells = 770 runs, more
only to repair an implementation-check failure. Held-out executions, each once: H0 (161 cells), H1 (13 lines), H2 (161
cells), H3 (12 + 10 runs, off and on), H4 (the cell and the video, on 2 trees). Unit tests use scenario seed 901 only.


---

# ADDENDUM 1: a third candidate, a restart on the first outlier of a fast reversal

Written at 09:44 on 29 Sept, and pushed before any run of candidate 3 and before any held-out run of any candidate.
The only runs made so far: the diagnostic (15 runs), a smoke test of candidates 1 and 2 (9 runs, tuning seeds 1 to 3,
platform linear), the candidates 1 and 2 tuning run in progress (770 runs, started 09:36, tuning seeds only), unit tests
at scenario seed 901 (one of them a 3 s run with the restart on), and H0, the report cells at the default with the switch
off from an untouched copy of 6047d87 (09:23 to 09:36, before this addendum, no candidate code in it): 159 of 161 cells
hold, identical to `baseline/hard_conditions_lowlight.json` in error, p95, max, loss, acquisition and re-acquisition on
all 161 cells (`a9-measurements/a30-scratch/h0_ff_off.json`, `h0.log`).

## Why it is added

After the diagnostic this file's author sent lane A a checkpoint: the diagnostic above shows that the estimate error of "platform
linear, 20 px/frame" does not depend on the pan-tilt command, so candidates 1 and 2 are predicted to miss bar 1. Lane A
answered that a third candidate for the reversal latency is to be added, on these conditions, all kept: its own switch,
off by default; this addendum pushed before any held-out run; tuned on tuning seeds only; bar 1 applies to it (the p95
of "platform linear, 20 px/frame" from 50.66 px to 35.46 px or less, the mean not rising); bars 2 to 4 apply unchanged,
with bar 2 read strictly (no row of the grid goes from meeting a target to missing it) and bar 3 read strictly (at least
159 of 161 held-out cells, none lost); pointing (boresight) error reported per scenario for every candidate; the tool
budget raised from 110 to 150 calls; time: overnight if needed, the PR open by Wed 06:00 at the latest.

The tuning-seed evidence for its target is the diagnostic's reversal signature: the mean estimate error at frames 0 to 6
after each of the 30 platform reversals is 0.13, 40.03, 80.04, 0.06, 0.06, 0.09 and 0.71 px, 61 frames have an estimate
error over 30 px and 57 of them lie within 0 to 3 frames after a reversal. The mechanism behind it is in `Tracker.step`:
the filter keeps predicting the old direction, the gate rejects the first detections after the turn (the innovation is
2v, 40 px, far outside the gate), and TASK-A11's restart (`REINIT_AFTER` = 3) fires on the third, which leaves
errors of 2v and 4v at frames 1 and 2. This candidate is a change to the tracker, not to the pan-tilt command, and it is
outside the brief's mechanism (velocity feed-forward); it is here on lane A's instruction and judged by the same bars.

## Candidate 3 (frozen here; the thresholds are set by the rule below)

`core/reversal.py`, `ReversalTracker`, a subclass of `fsoc_spike.Tracker`. Every step is `Tracker.step`, bit for bit,
except one: on the first detection the gate rejects on a track that was accepting (`miss` was 0), the tracker restarts on
that detection at once instead of after the third rejection, when all of these hold:

- it is armed: the track was locked, the last detection was accepted, `hits >= 20` (the length of the jitter window, so the
  first jitter verdict exists) and the tracker does not judge the beacon's displacement to be white jitter (`not _jit_on`,
  TASK-A19), so a jitter scene, the compound worst case among them, is never touched once its verdict is in;
- the detection's SNR is at least `REVERSAL_SNR` = 15 (the tracker's own floor is 5);
- the coasted track is fast: the displacement per frame the filter expects, |v| dt, is at least `REVERSAL_MIN_PX`;
- the detection lies where a turned target would be: within `REVERSAL_TOL_PX` of the mirror image of the coasted track
  about the last accepted position, that is |y + 2 v dt| <= `REVERSAL_TOL_PX`, y being the detection minus the coasted
  position. An outlier that is not on the mirror point is left to the gate and the restart of TASK-A11.

The restart is TASK-A11's: state = the detection and the velocity it implies, (y + v dt) / dt, the same covariance
diagonal, `miss` 0, the rejected list emptied. Switch `Tracker.REVERSAL_RESTART`, False by default, with
`REVERSAL_MIN_PX`, `REVERSAL_TOL_PX`, `REVERSAL_SNR`. Wiring: `fsoc_spike.make_tracker(sc, dt)` returns exactly today's
`Tracker` while the switch is False; one line of `run()` is edited in place (the construction of the tracker) and the
switch and `make_tracker` are added after every line the freeze table cites. New files: `core/reversal.py`,
`core/test_reversal.py` (7 tests); the harness `core/feedforward_tune.py` gains configurations `c3a`, `c3b`, `c3c`, an
`--off FILE` option that reuses the off cells of the candidates 1 and 2 tuning run, and `--config` for several
configurations in `--points`. The frame the first reversal falls in (frame 10, before 20 accepted detections) stays
disarmed by design, and the reversal at frame 310 lies inside the forced blackout, so 28 of the 30 reversals of a run can
be restarted.

## Tuning rule for candidate 3, on tuning seeds only

The same 110 cells as for candidates 1 and 2 (tuning seeds 1 to 5), the off cells reused. Threshold sets, tried in this
order (`REVERSAL_MIN_PX`, `REVERSAL_TOL_PX`), fixed here: `c3a` (10, 12), `c3b` (12, 8), `c3c` (15, 6); `REVERSAL_SNR` 15 and
the warm-up of 20 are not tuned. The first set that meets all of T1 to T5 is frozen; if none does, candidate 3 ships off and
its held-out runs are not made.

- T1 (bar 1 on tuning seeds): on "platform linear, 20 px/frame" at seeds 1 to 5, the mean of the five p95 estimate errors
  falls by at least 30% against off's (55.5 px, so 38.9 px or less) and the mean of the five means does not rise.
- T2: no cell that holds under off (`hard_conditions.holds`, strict) fails.
- T3: the compound worst case at seeds 1 to 5: estimate error and strict loss no higher than off's on each seed.
- T4 (bar 2, strict): no one of the 12 published rows at seeds 1 and 2 goes from meeting a target to missing it, on any of
  six readings: acquisition, error, loss and re-acquisition on the strict pair, loss and re-acquisition on the pair
  `verdict()` scores.
- T5 (implementation): every cell with 0 restarts equals off in every recorded field; a failure is a bug, and the run is
  discarded, fixed and counted.

The tuning result and the frozen thresholds are appended to this file and pushed before any held-out run of candidate 3.

## Held-out for candidate 3, and pointing for every candidate

H1 and H2 are made once more at the frozen thresholds of candidate 3 (`--set Tracker.REVERSAL_RESTART=True` and, for
`c3b` or `c3c`, `--set Tracker.REVERSAL_MIN_PX=.. --set Tracker.REVERSAL_TOL_PX=..`), into `baseline/reversal_grid.json` and
`baseline/reversal_report.json`, against the same bars: bar 1 as above, bar 2 strict, bar 3 strict, bar 4 (H4 with both
feed-forward switches and `Tracker.REVERSAL_RESTART` False, on the same cell and video). H1 and H2 of the frozen
candidate 1 or 2 (the rule above) are made as before. H3 (pointing beside estimate error, `--points`) covers the frozen
configuration of candidates 1 and 2, the best configuration of the other of the two by the rule's own order, and
candidate 3, so that every candidate has its pointing error per published scenario at seed 0 and on platform linear at
report seeds 10 to 19; the tuning run adds the same per row at seeds 1 and 2 for every configuration. If more than one
candidate meets all four bars, which ships is a decision for Nilay and lane A; nothing is shipped on by this task's own
choice between them.

## Predictions for candidate 3 (written before any run of it; each is scored right or wrong in the result)

10. **It acts on the reversals.** On each platform linear tuning cell the restart fires between 24 and 28 times (28 are
    possible); it fires 0 times in at least 24 of the 25 cells with jitter 20 px/frame or the worst case, and in at least
    90% of the other cells that are not platform linear.
11. **The signature goes.** The mean estimate error at frames 1 and 2 after a reversal, over the five platform linear
    cells, falls from 40.03 and 80.04 px to between 0.5 and 4.0 px and between 0.5 and 6.0 px (the first reversal, frame 10,
    stays disarmed and keeps its 40 and 80 px, which alone account for about 1.4 and 2.8 px of those means).
12. **Platform linear, tuning seeds 1 to 5, T1 met.** Estimate mean 6.48 px to between 0.7 and 1.8 px; the mean of the five
    p95s 55.5 px to between 1 and 8 px (a fall of at least 30%, probability 90%); estimate max stays between 80 and 118 px,
    because the disarmed first reversal keeps its 80 px frame.
13. **Pointing improves modestly, because the slew limit still sets the recovery.** Pointing mean of the row 49.3 px to
    between 36 and 46 px, p95 86.7 px to between 55 and 80 px, saturated share 35.2% to between 28 and 40%.
14. **Elsewhere it is inert.** Every cell with 0 restarts equals off (T5); the 11 published rows other than platform linear
    have pointing means equal to off's at seeds 1 and 2, and the worst case is bit-identical at seeds 1 to 5 (probability
    75%, since it depends on the jitter verdict being in by the 20th accepted detection on every seed).
15. **Tuning.** `c3a` is frozen, T1 to T5 all met (probability 60%); if not, the likelier failures are T2 or T4 through a
    random-motion cell, and `c3b` is then frozen.
16. **Held-out, bars.** H1: the platform row's p95 between 1 and 8 px, its mean between 0.7 and 1.8 px and its max between
    80 and 90 px (bar 1 met, probability 85%); no row regresses on any target and the worst case stays at 3.88 px and
    1.93% visible-frame loss (bar 2, probability 75%). H2: 159 to 161 of 161 hold, none of today's 159 lost, and at least
    150 of the 161 cells identical to off in error and loss (bar 3, probability 70%). H4: identical in every field
    (probability 98%). All four bars met: probability 45%. H3: on "platform linear, 20 px/frame" at report seeds 10 to 19
    the estimate p95 falls by 30% or more on at least 9 of the 10 seeds.

## Counted, addendum 1

Candidate 3 tuning: 1 to 3 threshold sets x 110 cells = 110 to 330 runs (the off cells are reused, not rerun). Held-out
executions, each once: H1 and H2 for candidate 3, and H3 with the extra configurations; the others as listed above.
Diagnostic and smoke runs before this addendum: 24; H0: 1 execution (161 cells).


---

# ADDENDUM 2: TUNING RESULT AND FREEZE (pushed before any held-out run of a candidate)

Written at 10:44 on 29 Sept. Two tuning runs, tuning seeds 1 to 5 only, each from a snapshot of the commit it names
(`git archive`, so nothing edited in the working tree could reach a worker). The records are committed as
`baseline/feedforward_tuning.json` and `baseline/reversal_tuning.json`.

## Candidates 1 and 2 (the rule of this file, unchanged)

`python core/feedforward_tune.py --workers 4 --out a9-measurements/a30-scratch/tune1.json`, 09:36:52 to 10:29:09, at
2325e54 (the controller, the harness and the tests as committed). 110 cells, 7 configurations = 770 runs, 0 errors.

| configuration | cells held (of 110) | L | W | P | E | J | platform linear pointing mean / p95 px | saturated % |
|---|---|---|---|---|---|---|---|---|
| off | 101 | | | | | 1.000 | 49.32 / 86.71 | 35.2 |
| c1@0.5 | 102 | 0 | 3 | 2 | 0 | 0.799 | 50.46 / 102.32 | 56.6 |
| c1@0.75 | 102 | 0 | 3 | 2 | 0 | 0.722 | 51.42 / 110.70 | 61.4 |
| c1@1.0 | 101 | 0 | 2 | 2 | 0 | 0.707 | 53.42 / 118.58 | 66.0 |
| c2@0.5 | 101 | 0 | 1 | 0 | 0 | 0.797 | 45.49 / 89.54 | 50.0 |
| c2@0.75 | 101 | 0 | 1 | 0 | 0 | 0.717 | 44.20 / 91.09 | 55.2 |
| **c2@1.0** | 102 | 0 | 1 | 0 | 0 | **0.683** | 43.80 / 92.41 | 59.9 |

**Frozen, by the rule: candidate 2 at gain 1.0** (`Controller.FEEDFORWARD_GATED` True, `Controller.FEEDFORWARD_GAIN` 1.0);
key (L, W, P, E, floor(J / 0.02)) = (0, 1, 0, 0, 34), the lowest. Candidate 1 fails both pointing guards at every gain (the compound worst case's pointing mean rises from 48.99 to between 55.49 and 63.34 px, and the platform row's p95 from 86.71 to between 102.32 and 118.58 px, against a limit of 95.4) and fails W on 2 or 3 of the 5 worst-case seeds; its term also raises the platform row's pointing mean, 50.46 to 53.42 px against off's 49.32. The best configuration of candidate 1 by the same order is c1@1.0.

What the run shows:

- **The estimate error does not follow the term.** Platform linear (seeds 1 to 5), all six configurations: estimate mean
  6.476 to 6.478 px (off 6.479), the mean of the five p95s 55.31 to 55.51 px (off 55.50), the estimate error at frames 1
  and 2 after a reversal 40.0 and 80.0 px in every one. Per seed, c2@1.0 against off: mean 6.433, 6.436, 6.643, 6.440,
  6.435 against 6.439, 6.437, 6.642, 6.437, 6.441.
- **What moves is the pointing error**, and modestly on the platform row: c2@1.0 takes it from 49.32 to 43.80 px mean
  (11%) and from 86.71 to 92.41 px p95 (worse), the saturated share from 35.2% to 59.9%. The term takes 20 of the 26.7
  px/frame the slew clamp allows, and the two blind frames after each reversal are still blind.
- **Implementation check met**: the 19 cells in which c2 applied the term on 0 frames equal off in every recorded field.
  In the 5 jitter cells and 2 worst-case cells where it did apply (1 to 7 frames each), the estimate error moved by at most 0.001 px in the jitter cells; the worst case moved at seed 4 (6.475 to 6.682
  px) and at seed 5 (11.176 to 5.456 px, and it now holds), seeds 1 to 3 are identical.
- L = 0 for every configuration: no cell that holds under off fails. c2@1.0 gained 1 (the worst case at seed 5).

Pointing (boresight) error per published scenario, mean px over tuning seeds 1 and 2, every configuration run
(candidate 3 is in the last column and is described below):

| scenario | off | c1@0.5 | c1@0.75 | c1@1.0 | c2@0.5 | c2@0.75 | c2@1.0 | c3a |
|---|---|---|---|---|---|---|---|---|
| WORST CASE all-max | 48.99 | 55.49 | 58.70 | 63.34 | 48.99 | 48.99 | 48.99 | 48.99 |
| baseline clear circular | 6.96 | 4.55 | 3.46 | 2.98 | 4.70 | 3.67 | 3.21 | 6.96 |
| figure8, rain | 6.25 | 3.27 | 1.92 | 1.27 | 3.50 | 2.22 | 1.65 | 6.25 |
| fog + poisson | 6.95 | 4.56 | 3.49 | 3.08 | 4.69 | 3.98 | 3.29 | 6.95 |
| jitter 20px/frame (max) | 12.38 | 11.74 | 11.68 | 11.78 | 12.37 | 12.37 | 12.37 | 12.38 |
| large spot 20px | 6.96 | 4.55 | 3.46 | 2.99 | 4.69 | 3.66 | 3.21 | 6.96 |
| platform linear, 20 px/frame | 49.32 | 50.46 | 51.41 | 53.42 | 45.49 | 44.20 | 43.81 | 37.87 |
| platform wobble, 20 px amplitude | 9.47 | 8.06 | 8.37 | 9.29 | 8.08 | 8.39 | 9.31 | 9.47 |
| random walk, lowlight | 24.98 | 22.88 | 22.87 | 24.05 | 23.16 | 22.33 | 22.38 | 24.51 |
| salt&pepper 10% (annexure max) | 6.96 | 4.55 | 3.46 | 2.99 | 4.70 | 3.67 | 3.21 | 6.96 |
| small spot 5px | 6.96 | 4.55 | 3.46 | 2.99 | 4.69 | 3.67 | 3.22 | 6.96 |
| straight line, haze | 4.41 | 4.07 | 3.90 | 3.72 | 4.08 | 3.91 | 3.74 | 4.41 |

## Candidate 3 (the rule of addendum 1)

`python core/feedforward_tune.py --workers 4 --only c3a --off tune1.json --out tune_c3a.json`, 10:29:14 to 10:42:14, at
73537a9 (the reversal restart, its tests and the harness as committed), the off cells reused from the run above. 110 cells
x 1 threshold set = 110 runs, 0 errors. **`c3a` (`REVERSAL_MIN_PX` 10, `REVERSAL_TOL_PX` 12) meets T1 to T5, so it is
frozen**; `c3b` and `c3c` were not run.

- T1 met: platform linear (seeds 1 to 5), the mean of the five p95 estimate errors 55.50 to 0.33 px (a fall of 99.4%),
  the mean of the means 6.479 to 1.034 px; the estimate error at frames 1 and 2 after a reversal 40.03 and 80.04 to 4.24
  and 5.81 px; the restart fired 26 times in each of the five cells; the max stays 88.0 px (80.8, 80.8, 116.7, 80.7,
  80.8: the reversal at frame 10 is disarmed by the warm-up, as designed, and keeps its 80 px frame). Pointing mean 49.32
  to 37.86 px, p95 86.71 to 46.25 px, saturated share 35.2% to 3.5%.
- T2 met: 101 of 110 cells hold, the same as off, 0 lost, 0 gained. T3 met: the worst case at seeds 1 to 5 restarted
  0 times and is identical to off (14.75, 4.66, 5.29, 6.47, 11.18 px; strict loss 15.17, 9.67, 27.17, 9.83, 13.83%). T4
  met: no published row at seeds 1 and 2 goes from meeting a target to missing it, on any of the six readings. T5 met: the
  88 cells that never restarted equal off in every recorded field.
- Where else it acted: 17 of the 105 cells that are not platform linear restarted, 4 to 9 times each, all of them random
  motion (low light noise 10, low light noise 6 and salt and pepper 10%, seeds 1 to 5 each, and the published "random
  walk, lowlight" at seeds 1 and 2, which is the noise 10 cell at those seeds); their estimate mean fell in 15 of 15
  distinct cells, for example 9.253 to 8.610 px, and none changed whether it holds. The 20 jitter cells and the 5
  worst-case cells did not restart at all.

## Predictions scored (tuning)

1. Estimate error invariant to the term: **right** (6.476 to 6.478 px, p95s 55.31 to 55.51, 40.0 and 80.0 at frames 1 and 2
   after a reversal, for all six).
2. Pointing on the platform row: the best configuration 49.3 to 38 to 47 px: **right** (43.80). Candidate 1 raises the
   row's p95 to between 90 and 105 px: **half right** (it raises it at every gain, to 102.32, 110.70 and 118.58, so only
   gain 0.5 is in the range). Candidate 2 within 3 px of off's p95: **wrong** for the frozen one (92.41, 5.7 px above;
   89.54 at gain 0.5 is 2.8 px above).
3. J between 0.30 and 0.55: **wrong** (0.683 for the frozen configuration, the lowest of the six). The smooth rows do fall by more than half (6.96 to 3.21 px on clear circular, 6.25 to 1.65 px on figure8
   in rain, 6.95 to 3.29 on fog and Poisson, 6.96 to 3.21 on salt and pepper), but only figure8 is under 2 px, and the
   straight line (15%), the random walk (10%), the platform wobble (2%) and the platform row (11%) fall little.
4. Candidate 2 applies the term on 0 frames in at least 22 of the 25 jitter and worst-case cells: **wrong** (18 of 25; the
   cells that applied it changed by 0.001 px in jitter and by 0.21 and 5.72 px in the worst case at seeds 4 and 5).
   Candidate 1 fails W on at least 3 of 5 worst-case seeds: **half right** (3 at gains 0.5 and 0.75, 2 at gain 1.0).
   Candidate 2 fails W on at most 1: **right** (1 at every gain).
10. Candidate 3 fires between 24 and 28 times on each platform linear cell: **right** (26 on all five); 0 times in at least
    24 of the 25 jitter and worst-case cells: **right** (25 of 25); and in at least 90% of the other non-platform cells:
    **wrong** (88 of 105, 83.8%; the 17 that fired are all random motion).
11. The mean estimate error at frames 1 and 2 after a reversal, 0.5 to 4.0 and 0.5 to 6.0 px: **half right** (4.24, just
    above the range; 5.81, inside). The restart fired on 26 of the 29 visible reversals: the one at frame 10 is disarmed by design (it alone accounts for 1.4 and 2.8 px of those means), and the other two were not identified.
12. Estimate mean 0.7 to 1.8 px: **right** (1.034); p95 between 1 and 8 px: **wrong** (0.33, below the range, a fall of
    99.4%); max between 80 and 118 px: **right** (88.0).
13. Pointing mean 36 to 46 px: **right** (37.86); p95 55 to 80 px: **wrong** (46.25); saturated share 28 to 40%: **wrong**
    (3.5%: the controller no longer chases a stale estimate for 3 frames after every reversal).
14. Every cell with 0 restarts equals off: **right** (T5); the 11 other published rows have off's pointing means: **wrong**
    for "random walk, lowlight" (24.98 to 24.51 px), right for the other 10; the worst case identical at seeds 1 to 5:
    **right** (0 restarts).
15. `c3a` frozen with T1 to T5 all met: **right**.

## Held-out, from here

Every candidate held-out run (H1, H2, H3, H4) starts after this addendum is pushed. Nothing in `core/` changes between
this push and those runs, and they run from a snapshot of the pushed commit. Frozen: **candidate 2 at gain 1.0**
(`--set Controller.FEEDFORWARD_GATED=True --set Controller.FEEDFORWARD_GAIN=1.0`) and **candidate 3 at `c3a`**
(`--set Tracker.REVERSAL_RESTART=True`; 10 and 12 are the switch's defaults). H3 covers c2@1.0, c1@1.0 (the best
configuration of candidate 1 by the rule's order) and c3a. Order of the runs: H1 for candidate 2, H1 for candidate 3, H2 for
candidate 2, H2 for candidate 3, H3, H4, each once.

Counted, addendum 2: candidates 1 and 2 tuning, 770 runs, 1 execution; candidate 3 tuning, 110 runs, 1 execution (the
fallbacks were not needed); before this addendum 24 diagnostic and smoke runs and H0 (161 cells).


---

# RESULT (written after the held-out runs; nothing above this line was edited after 35c6cb7)

Written at 11:25 on 29 Sept. Held-out runs, each once, from a snapshot of 35c6cb7 (`git archive`, so nothing in the
working tree could reach a worker), `PYTHON_CPU_COUNT=4` or `--workers 4`, 29 Sept, in the order the addendum fixed
(`a9-measurements/a30-scratch/held.log`): H1 candidate 2 10:45 to 10:46, H1 candidate 3 to 10:47, H2 candidate 2 to 10:58, H2
candidate 3 to 11:10, H3 11:10 to 11:17, H4 to 11:18. H0 (the switch off, the untouched copy of 6047d87) ran at 09:23 to
09:36. Records, each committed as written: `baseline/hard_conditions_ff_off.json` (H0), `baseline/feedforward_grid.json`
(H1, candidate 2), `baseline/feedforward_report.json` (H2, candidate 2), `baseline/reversal_grid.json` (H1, candidate 3),
`baseline/reversal_report.json` (H2, candidate 3), `baseline/feedforward_points.json` (H3). Analysis script:
`a9-measurements/a30-scratch/analyze.py`.

## Verdict on the switches

| | bar 1 | bar 2 | bar 3 | bar 4 | switch |
|---|---|---|---|---|---|
| candidate 3, `Tracker.REVERSAL_RESTART` (c3a) | **met**: p95 50.66 to 0.34 px, mean 6.44 to 1.00 px | **met**, strict | **met**, strict: 159 of 161, 0 lost | **met** | **ships on** (last commit) |
| candidate 2, `Controller.FEEDFORWARD_GATED` (gain 1.0) | **missed**: p95 50.66 to 50.71 px, mean 6.44 to 6.44 px | met | met: 159 of 161, 0 lost | met | stays off |
| candidate 1, `Controller.FEEDFORWARD` | not run held-out: not frozen by the rule | | | | stays off |

## Candidate 3, the reversal restart: all four bars met

1. **Bar 1 met.** `baseline/reversal_grid.json`, row "platform linear, 20 px/frame": p95 error 50.66 to **0.34 px** (a fall
   of 99.3%, the bar needed 35.46 px or less), mean 6.44 to **1.00 px** (does not rise). The max is unchanged at 80.63 px:
   the first turn of a run, at frame 10, comes before 20 accepted detections and stays disarmed by design. Controller
   saturation 35.2% to 3.5%. On the ten report seeds 10 to 19 (H3): estimate mean 6.44 to 1.00 px, p95 50.01 to 0.33 px,
   a fall of 30% or more on 10 of 10 seeds.
2. **Bar 2 met, strictly.** 2 of 13 lines moved: the platform row above, and "random walk, lowlight" (err 7.73 to 7.30
   px, p95 29.98 to 28.74 px, saturation 5.2 to 5.6%). The other 11 lines are identical to
   `baseline/scenario_baseline.json` in every field verify.py reads. No row goes from meeting a target to missing it on any of
   six readings (acquisition, error, loss and re-acquisition on the strict pair, loss and re-acquisition on the pair
   `verdict()` scores). The compound worst case is identical: 3.88 px, strict loss 5.83%, loss on visible frames 1.93%
   (the bar: 10 px and 1.93%). The grid still meets all four targets in 12 of 12.
3. **Bar 3 met, strictly.** `baseline/reversal_report.json`: **159 of 161 cells hold, against 159 today; 0 lost, 0
   gained**; on the scored pair 160 to 160. H0 equals `baseline/hard_conditions_lowlight.json` in all 161 cells, so "today"
   is the same on either reading. 130 of 161 cells are identical to today in error, loss, acquisition and re-acquisition
   (IMP-1 1 of 1, jitter 39 of 40, low light noise 10 30 of 40, noise 6 30 of 40, salt and pepper 30 of 40); the 31 that
   differ are the random-motion cells (10 in each of three families) and 1 jitter cell. The error fell in 30 of those 31
   (largest fall 0.57 px, low light noise 6 | random | 15) and rose in 1 (0.16 px, low light noise 10 | random | 11); the loss
   rose in 1 cell and fell in 1, and the largest loss in every family is unchanged (4.67%, 4.67%, 4.67%, jitter 17.17%,
   IMP-1 14.44%). The 2 cells that miss are the ones that miss today (jitter 20 px/frame | random | 14, and IMP-1). Mean
   error by family, today to candidate 3: low light noise 10 2.352 to 2.288 px, noise 6 2.303 to 2.251, salt and pepper
   2.268 to 2.201, jitter 1.340 to 1.337, IMP-1 2.928 to 2.928.
4. **Bar 4 met** (H4, below).

## Candidate 2, feed-forward at gain 1.0: bar 1 missed, the switch stays off

1. **Bar 1 missed.** p95 50.66 to **50.71 px** and mean 6.44 to 6.44 px (`baseline/feedforward_grid.json`); the saturated share
   rises from 35.2% to 59.9%. On the ten report seeds (H3) the estimate p95 fell by 30% or more on 0 of 10, and the estimate
   mean and p95 moved by at most 0.01 and 0.03 px: as the diagnostic showed, the estimate error is set upstream of the
   command.
2. Bar 2 met: 0 rows regress on any of the six readings; the worst case reads 3.89 px (3.88 today), strict loss 5.83% and
   loss on visible frames 1.93%, so the term acted on a few frames of that run. 11 of 13 lines moved, the others by 0.09 px or less in every field except saturation; the largest is "random walk, lowlight": err 7.73 to 7.71, p95 29.98 to 30.64, max 46.44 to 59.14, saturation
   5.2 to 13.1%.
3. Bar 3 met: 159 of 161, 0 lost, 0 gained (`baseline/feedforward_report.json`), scored pair 160 to 160. Only 27 of 161 cells
   are identical to today (27 of the 40 jitter cells); the 134 others differ in error by -0.43 to +0.16 px because the
   camera path re-draws the noise under the beacon, and the loss is unchanged in 160 of 161 cells (higher in 1).
4. Bar 4 met (H4).

## Bar 4: the switches off, bit for bit (H4)

`a9-measurements/a30-scratch/h4.py`, run on the base commit 6047d87 (`core/` extracted with `git archive`) and on this
branch's `core/` (35c6cb7) with `Controller.FEEDFORWARD`, `Controller.FEEDFORWARD_GATED` and `Tracker.REVERSAL_RESTART`
False. Every detection, every tracker state and every controller output is hashed with SHA-256, with every result field
except FPS for the cells. Identical on both trees: "platform linear, 20 px/frame" (seed 0) `c289481f...37a7`, 1,774 records
(600 detections, 600 tracker states, 574 controller outputs), error 6.4359335662116655 px, p95 50.660511076508, loss
4.333333333333334%, saturation 35.19163763066202%; "lowlight, noise 10 | random | 10" `e0b8b97b...7b86`, 1,773 records; the
report video `fullscreen-2000x2000-seed11-10s-crf23.mp4` (300 frames, 298 locked) `78ec7dde...aafd` (the digest A28
recorded for it) through the loop of `fullscreen_video.measure()`, and `216e409a...3f94` through `fsoc_spike.run()`, which
builds its controller and tracker through `make_controller` and `make_tracker`.

## Pointing (boresight) error, before and after, per scenario (H3, seed 0, the published scenarios)

Mean and p95 in px over the locked frames (the frames the estimate error uses); 1 px is 109.08 urad. `off` is today.

| scenario | off | c1@1.0 | c2@1.0 | c3a |
|---|---|---|---|---|
| baseline clear circular | 6.96 / 7.12 | 2.98 / 2.60 | 3.21 / 4.19 | 6.96 / 7.12 |
| straight line, haze | 4.42 / 4.68 | 3.74 / 3.31 | 3.75 / 3.45 | 4.42 / 4.68 |
| figure8, rain | 6.26 / 8.82 | 1.27 / 4.21 | 1.63 / 5.74 | 6.26 / 8.82 |
| random walk, lowlight | 21.46 / 50.25 | 20.19 / 50.46 | 19.04 / 49.80 | 21.38 / 51.01 |
| fog + poisson | 6.95 / 7.11 | 3.09 / 3.69 | 3.30 / 5.13 | 6.95 / 7.11 |
| salt&pepper 10% | 6.96 / 7.13 | 2.98 / 2.74 | 3.21 / 4.26 | 6.96 / 7.13 |
| jitter 20px/frame | 12.85 / 23.62 | 12.85 / 23.23 | 12.85 / 23.62 | 12.85 / 23.62 |
| platform wobble, 20 px amplitude | 9.46 / 14.47 | 9.29 / 12.37 | 9.31 / 12.33 | 9.46 / 14.47 |
| small spot 5px | 6.96 / 7.10 | 2.98 / 2.88 | 3.21 / 4.35 | 6.96 / 7.10 |
| large spot 20px | 6.96 / 7.14 | 2.98 / 2.86 | 3.21 / 4.22 | 6.96 / 7.14 |
| WORST CASE all-max | 64.80 / 204.80 | 74.12 / 234.78 | 64.89 / 203.78 | 64.80 / 204.80 |
| **platform linear, 20 px/frame** | 49.33 / 86.71 | 53.42 / 118.68 | 43.81 / 92.45 | **37.86 / 46.23** |

The three platform scenarios, tracking (estimate) error beside pointing error, mean / p95 px, off to c1@1.0, c2@1.0, c3a:

| scenario | estimate error off | c1@1.0 | c2@1.0 | c3a | pointing error off | c1@1.0 | c2@1.0 | c3a |
|---|---|---|---|---|---|---|---|---|
| platform linear, 20 px/frame | 6.44 / 50.66 | 6.44 / 50.77 | 6.44 / 50.71 | **1.00 / 0.34** | 49.33 / 86.71 | 53.42 / 118.68 | 43.81 / 92.45 | **37.86 / 46.23** |
| platform wobble, 20 px amplitude | 3.41 / 5.02 | 3.41 / 5.02 | 3.41 / 5.01 | 3.41 / 5.02 | 9.46 / 14.47 | 9.29 / 12.37 | 9.31 / 12.33 | 9.46 / 14.47 |
| WORST CASE all-max | 3.88 / 8.97 | 5.20 / 12.94 | 3.89 / 8.97 | 3.88 / 8.97 | 64.80 / 204.80 | 74.12 / 234.78 | 64.89 / 203.78 | 64.80 / 204.80 |

Platform linear, 20 px/frame, at the ten report seeds 10 to 19 (mean of the ten, off to on): candidate 3 estimate mean 6.44
to 1.00 px and p95 50.01 to 0.33 px, pointing mean 49.34 to 37.88 px (5,382 to 4,132 urad) and p95 86.70 to 46.26 px,
saturation 35.2% to 3.5%; candidate 2 pointing mean 49.34 to 43.82 px and p95 86.70 to 92.41 px, saturation 35.2% to 59.9%;
candidate 1 pointing mean 49.34 to 53.42 px and p95 86.70 to 118.58 px, saturation 35.2% to 66.0%.

**Information only, not a candidate, not held out, not in the rule: the two together.** On the tuning seeds, platform linear
(seeds 1 to 5), candidate 3 with candidate 2 at gain 1.0 (`c3a+c2@1.0`, `baseline/feedforward_combination.json`, 30 runs, the
off cells reused): pointing mean 49.32 to **15.71 px** (a fall of 68%, against 37.86 for candidate 3 alone and 43.80 for
candidate 2 alone), p95 86.71 to 43.38 px, estimate mean 6.479 to 1.038 px, estimate p95 55.50 to 0.34 px, saturation 35.2% to
30.7%; on the smooth published rows it equals candidate 2 (6.96 to 3.21 px on clear circular, 6.25 to 1.65 px on figure8 in
rain). Once the reversal latency is gone the feed-forward has a good velocity to lead with, which is what the rivals' numbers
(row 14 of the rival analysis) describe. A combined switch needs its own pre-registration and its own held-out runs.

## Predictions 5 to 9 and 16, scored

5. Bar 1 missed by candidates 1 and 2, the platform row's p95 between 40 and 70 px (50.71), its mean between 6.2 and 6.7 px
   (6.44), the saturated share 35.2% to between 40 and 65% (59.9%), under 3% that bar 1 is met: **right**.
6. Candidate 2's bar 2: no row regresses **right**; the worst case stays at 3.88 px and 1.93% "because it is not engaged":
   **half right** (3.89 px and 1.93%; the term acted on a few frames).
7. Candidate 2's bar 3: 157 to 160 of 161 hold (159), none of today's 159 fails (55% predicted): **right**; the 40 jitter
   cells identical to off: **wrong** (27 of 40).
8. H4 identical in every field, on the cell and on the video: **right**, for both candidates (2 cells and the video, two ways).
9. H3, platform linear at seeds 10 to 19: pointing mean 49 (plus or minus 2) to between 38 and 47 px for the frozen feed-forward
   (43.82) and the estimate p95 not falling by 30% on any of the ten seeds (0 of 10): **right**.
16. Candidate 3, H1: the platform row's p95 between 1 and 8 px: **wrong** (0.34, below the range; bar 1 met, predicted at
    85%); its mean between 0.7 and 1.8 px: **right** (1.00); its max between 80 and 90 px: **right** (80.63); no row
    regresses and the worst case stays at 3.88 px and 1.93%: **right** (bar 2, 75%). H2: 159 to 161 hold **right** (159), none of
    today's 159 lost **right** (bar 3, 70%), at least 150 of 161 cells identical to off in error and loss: **wrong** (130).
    H4 identical: **right** (98%). All four bars met: **right** (45%). H3: the estimate p95 falls by 30% or more on at least 9
    of the 10 seeds: **right** (10 of 10).

What the pre-registration got wrong, for the record: how much feed-forward would move the pointing error (J 0.683, not 0.30
to 0.55), how idle candidate 2 would stay in jitter (18 of 25 cells, not 22), and how much candidate 3 would do to the
controller (saturation 3.5%, not 28 to 40%). What it got right, and what decided the outcome: no command-side change can move
the estimate error's tail (6.476 to 6.478 px mean and 40.0 and 80.0 px at the two frames after a reversal under all six
configurations), and a restart on the first outlier of a fast reversal can (0.33 px p95), without moving any of the other 159
held-out cells across a target.

## What is not shown, and open

- **Simulation only.** The restart was measured on the simulated linear platform (a triangle path, instantaneous turns, the
  hardest version of linear motion), on random motion and on the annexure's other conditions; no real footage. It is armed
  only for a fast track (10 px/frame or more), so a target that turns gradually is left to the tracker as it was; the
  circular, figure-8 and wobble platform rows are identical to today.
- **The first turn is not covered.** The restart needs 20 accepted detections, so the first turn of a run (frame 10) keeps its 40 and 80 px frames, and so do about two more turns (26 restarts at the tuning seeds against 29 visible turns): the row's max stays 80.63 px, and its p95 is 0.34 px because about 6 frames of 574 remain in the tail, fewer than the 29 the p95 counts, against 58 before.
- **It acts on random motion.** All 30 random-motion cells of the low-light and salt-and-pepper families (10 each) differ from today, as does 1 jitter cell; the error fell in 29 of the 30 and none changed whether it holds (hard_conditions.py does not log restarts; the tuning run logged 4 to 9 per random-motion cell). This is a change to the tracker in every scenario
  where a target is fast and turns, which is why bars 2 and 3 were strict.
- **Other consumers.** `gui/session.py` builds its own `Tracker` and `Controller`, and `reporting/performance_log.py` re-runs
  the loop with its own, so neither reads the switches; only `fsoc_spike.run()`, the grid, the hard-condition cells and
  everything built on them do. Lane B and lane C wire them if they want them.
- **Candidate 1 was not run held-out** (the rule froze candidate 2). H3 covers it: on the held-out worst case its estimate
  error rises from 3.88 to 5.20 px and its pointing mean from 64.80 to 74.12 px, and on the platform row its pointing error is
  worse than today's at every gain.
- **Feed-forward is not shipped.** Its p95 miss is by construction, and its pointing gain on the platform row is 11% alone.
  Whether the combination, 68% on the tuning seeds, is worth a pre-registration of its own is Nilay's and lane A's call.

## Counted

Before the tuning: the diagnostic, 15 runs, and a smoke test, 9 runs, all on tuning seeds 1 to 5; unit tests at scenario seed
901 only. Tuning, tuning seeds only: candidates 1 and 2, 770 runs (7 configurations x 110 cells, 1 execution); candidate 3,
110 runs (`c3a`; the fallbacks `c3b` and `c3c` were not needed); the information-only combination, 30 runs. Held-out, each
once: H0 161 cells; H1 13 lines x 2; H2 161 cells x 2; H3 88 runs (22 cells x off and 3 configurations); H4 4 runs of cells
and 4 passes of the video, on 2 trees. 934 runs on tuning seeds or earlier, 597 held-out simulated runs. The 9 smoke-test runs are the same cells and configurations as 9 of the 770 (identical results); no held-out run was repeated.
