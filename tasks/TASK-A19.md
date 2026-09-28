# TASK-A19: jitter at 20 px/frame, with a trigger random motion cannot fire

Lane A. After TASK-A12, on main `d8579dc`. The brief: convert the "jitter 20px/frame (max)" failure,
0 of 40 held-out cells today, with a tracker change that regresses nothing else; pre-register, tune
on tuning seeds, run the held-out set once, open a pull request, never merge.

## Pre-registration, committed 2026-09-28 before any held-out run

This file is the branch's first commit. The report seeds of `core/hard_conditions.py` have not been
run by this task; its commit time on `lane-a/a19-jitter-tracker` is the proof of order.

**The before**, main `d8579dc`:

| what | value |
|---|---|
| held-out, `core/hard_conditions.py --seeds report`, 161 cells | 104 hold; jitter 20 px/frame 0 of 40 (A12's record, `baseline/hard_conditions.json`) |
| the twelve, `verify.py` | 9 of 12 meet the four machine-independent targets |
| "jitter 20px/frame (max)" | 14.06 px mean, 6.67% loss, meets 2 of 4 |
| compound worst case | 53.25 px, 27.83% loss, 66.1% saturation, meets 2 of 4 |
| random motion in clear air, `core/random_motion.py` | report seeds 10 of 10 |

**What A12 left** (its addendum 2). Under jitter the detector is right to 0.06 px and the gate rejects
the beacon. J, the innovations' variance added to the process noise of position, lifted jitter to 38
of 40 tuning cells, but its trigger, the median innovation over 15 locked frames above 10 px, also
fires on random motion in clear air, whose own median is above 10 px on 55 to 70% of windows. J
shipped off. The size of an innovation cannot tell jitter from random motion.

**The statistic.** Jitter is a displacement that returns: a detection is `z[t] = s[t] + j[t]` with `j`
white, sigma 20/3 = 6.67 px per axis in this simulator. The second difference of the detections,
`D[t] = z[t] - 2 z[t-1] + z[t-2]`, then has lag-1 autocovariance `E[D[t] D[t-1]] = -4 sigma^2` from `j`,
while a drift `s` whose acceleration is white or smooth, random or not, gives about 0 (random motion's
AR(1) velocity: -0.05 of the variance of `D`). So `sigma^2 = -mean(D[t] D[t-1]) / 4`, both axes pooled,
estimates the variance of the white part alone. Measured on the tuning run of main's tracker
(`sih-2026/a9-measurements/a19_diag_tune/`, 184 runs: the 160 tuning cells and IMP-1, random motion in
clear air seeds 0 to 9, the 12 scenarios and the prerendered handoff; its 13 grid lines equal
`baseline/scenario_baseline.json`), over every window of N consecutive detections at or above the SNR
floor, in the camera-compensated frame, sigma in px (`a19_analyse.py`):

| | N = 16 | N = 20 | N = 24 |
|---|---:|---:|---:|
| max, every window of the 141 runs without jitter | 2.61 | 2.47 | 2.24 |
| IMP-1 (jitter 6 px/frame, sigma 2 px), max | 2.80 | 2.57 | 2.54 |
| jitter 20 px/frame, smooth motions, p1 | 3.17 | 3.48 | 3.70 |
| jitter 20 px/frame, random motion, p1 | 3.01 | 3.37 | 3.54 |
| jitter 20 px/frame, p50 | 6.37 to 6.43 | 6.39 to 6.45 | 6.43 to 6.49 |
| compound worst case, p1 / p50 | 2.83 / 6.52 | 3.21 / 6.63 | 3.78 / 6.71 |

Every one of the non-jitter maxima comes from a random-motion cell (platform linear: 0.47 px at N = 16).
The forced dropout, frames 287 to 313, holds at most 1 valid detection in any jitter cell. The median
form, `median(-D[t] D[t-1]) / 1.4786` (its Gaussian consistency constant), was examined and rejected:
non-jitter max 3.39 px and IMP-1 3.58 px at N = 16, 2.97 and 3.34 px at N = 20, with jitter p5 as low
as 2.74 px.

**The design, frozen here** (`core/fsoc_spike.py`, `Tracker` only):
- Trigger `JITTER_WHITE`: the mean form over the last `JITTER_WINDOW = 20` consecutive valid
  detections, kept in the camera-compensated frame (shifted by `ego_shift` like the rejected list),
  on when `JITTER_MIN_PX = 3.0 <= sigma <= JITTER_MAX_PX = 20.0`. Re-decided at every full window; a
  frame without a valid detection restarts the window, and the last decision holds through the gap.
  3 px: below it the gate (radius about 10.5 px at S of about 8 px^2) already passes about 99% of true
  detections. 20 px: the annexure's maximum jitter per frame; a larger white displacement is impulses
  or noise. N = 20: the shortest of the three windows with more than 0.5 px between the non-jitter
  maximum (2.47) and the threshold, with the jitter p1 (3.37) above it.
- Mechanism: J's, unchanged. While on and locked, the process noise of position gains
  `(median |innovation| over the last 15 locked frames / 1.1774)^2`.
- Where it is off, `P` receives `+= 0.0` or nothing, so every non-jitter run is bit-identical to main.
- J's block is replaced line for line: the file keeps 1409 lines and line 1291 (`TARGETS`, which
  `docs/submission/FREEZE-TABLE.md` cites) does not move, so parallel edits of this file merge
  without re-pointing the freeze table. `--set Tracker.JITTER_WHITE=False` is main's behaviour; A12's
  J reproduces at `d8579dc` with `--set Tracker.JITTER_Q=True`.

**Configurations tried on the tuning data, counted** (every run in `sih-2026/a9-measurements/`):

| # | configuration | tuning result |
|---|---|---|
| 0 | main (the before), 184 runs | jitter 0 of 40; all 161 cells 102 |
| offline | 2 estimators x 3 windows x 3 lower bounds (2.5, 3, 4 px) read from run 0's logged detections: 18 views, no tracker run | the choice above |
| T1 | the trigger with `P_pos += 2 sigma^2`, the white step alone | trigger on 0 frames in all 142 non-jitter runs; jitter 36 of 40 (smooth 30 of 30, random 6 of 10); worst case 34.00 px but loss 27.83 -> 30.00% |
| T2 | the trigger with J's amount (the design above) | trigger on 0 frames in all 142 non-jitter runs; jitter 38 of 40 (smooth 30 of 30, random 8 of 10); grid jitter 14.06 -> 0.92 px at 4.33% loss, 4 of 4; worst case 53.25 -> 3.88 px, 5.83% loss, 36.5% saturation, still fails; all 161 cells 102 -> 140 |

T1's diagnosis (`a19_episodes.py`, jitter, random motion, tuning seed 3): adding only the white step to
the position variance crushes the velocity gain, so a random turn runs to 6 rejections and an unlock,
and at the forced dropout the camera coasts the wrong way and the beacon leaves the frame (157 frames
unlocked). J's amount follows the innovations' actual spread, turns included. T2's two random misses,
tuning seeds 3 and 8, fail at 11.00% and 12.33% loss, the same values as those seeds in clear air with
no jitter: a random-motion re-acquisition failure that this task does not address.

**The held-out set, run once** after this commit and the code commit, with the frozen code:

```
PYTHON_CPU_COUNT=4 python core/hard_conditions.py --seeds report --out a19_report_after.json
PYTHON_CPU_COUNT=4 python core/hard_conditions.py --seeds report --set Tracker.JITTER_WHITE=False --out a19_report_before.json
```

The second must reproduce A12's record, 104 of 161, as the check that the switch off is main. A
setting changed after the first voids it. `PYTHON_CPU_COUNT=4` because other agents share the laptop;
no FPS figure is claimed, and the four targets used are machine-independent.

**Bars, the brief's:**
1. Jitter 20 px/frame holds on **at least 30 of 40** held-out cells.
2. **No held-out cell that holds before fails after**, all 161 compared.
3. The twelve, `core/hard_conditions.py --grid`: no REGRESSION, and **not below 9 of 12**.
4. The compound worst case: mean error **not above 53.25 px**, and it still fails (`verify.py` [3/7]).

**Guards:** `python verify.py --lane a`, every moved value listed and each moved baseline regenerated
by its own generator; `core/random_motion.py`, report seeds 10 of 10 and all 20 seeds identical to
`baseline/random_motion.json`; the GUI and reporting tests (`python -m unittest gui.test_session
gui.test_gui gui.test_video`, `python reporting/test_performance_log.py`); `python core/test_scenario_io.py`.

**Predictions, to be checked:**
- P1. The trigger stays off in all 121 non-jitter held-out cells, so each is identical, field by
  field, to the before.
- P2. Jitter held-out: smooth motions 30 of 30; random motion at least 8 of 10; in total at least
  38 of 40.
- P3. Every jitter random-motion cell that fails after also fails, on loss, with the switch off in
  clear air: its miss is re-acquisition, not jitter.
- P4. `core/random_motion.py` is identical to `baseline/random_motion.json` on all 20 seeds.
- P5. Held-out total at least 104 + 38 = 142 of 161.

**What moves in the published record, stated now.** The grid's jitter line (T2: 0.92 px, 4.33% loss)
and worst case (3.88 px, 5.83% loss, 36.5% saturation) move, the twelve go from 9 to 10 of 12, and
`verify.py`'s `HEADLINE` must follow. The deck, the portal text and the freeze table cite 14.06 px,
6.67%, 53.25 px, 27.83%, 66.1% and "9 of 12". Regenerating `baseline/scenario_baseline.json` makes
`docs/submission/check_freeze.py` fail on the rows that cite its lines 73, 76, 117, 120 and 123 until
lane C updates the deck and the text, which this task does not edit. The pull request lists every such
row and file.
