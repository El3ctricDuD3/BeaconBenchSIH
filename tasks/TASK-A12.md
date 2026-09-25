# TASK-A12: low light, jitter at 20 px/frame, and impulse noise

Lane A. Round 3, task 6 of 8. One to two days. **After A9**, so the tracker is not tuned
twice against moving numbers.

## What fails, from the audit and our own runs

| condition | result |
|---|---|
| low light, noise 10, circular | 0 of 5 seeds pass (audit) |
| low light, noise 6 | 4 of 5 seeds fail, worst error 1031.65 px (audit) |
| jitter 20 px/frame | fails on 4 of 4 motions (audit) |
| salt and pepper 10% | fails on 3 of 4 motions (audit); the published scenario misses at 11.68 px |
| 2% salt and pepper in rain, noise 15, Poisson | 263.79 px, and 3.16 px without the impulse noise (ours, `core/test_scenario_io.py`) |

## Hypotheses, stated before any change

| | hypothesis | candidate |
|---|---|---|
| impulse noise | the 3 x 3 box smoothing spreads a 255-count spike into a blob that competes with the beacon | a 3 x 3 median prefilter before smoothing, which removes isolated impulses and barely moves a spot 5 px wide or more |
| low light | contrast gain 0.35 leaves the beacon about 73 counts above background against noise 10, too little for a box filter | a matched filter at the spot's size, and background statistics that clip the beacon out of the MAD |
| jitter 20 | a jump of up to 20 px a frame is gated out as an outlier by a filter whose measurement noise does not include jitter | measurement noise that includes the scenario's jitter, or an adaptive estimate of it |

## Definition of done

1. Reproduce each audit row on committed seeds first.
2. Test each hypothesis on its own before combining them, tuning on seeds 0 to 9 and
   reporting on 10 to 19.
3. **No regression is accepted silently:** every scenario that passes today must still pass,
   and every value that moves goes into the before-and-after table and the re-baseline.
4. The median prefilter touches the same detector every path uses; confirm through
   `make_detector` that `run()`, `trace()` and the GUI all get it.

## Then, in the same session

1. Mark TASK-A12 **DONE**.
2. Append to `TASK-C10.md` part 3: the before-and-after table.

## Pre-registration, committed 2026-09-25 before any detector or tracker change

Written after the reproduction and the diagnosis below and before any candidate code exists. Its
commit time on `main` is the proof of order.

**The before**, `core/hard_conditions.py` on branch `lane-a/a12-hard-conditions` at main
`8101726`, tuning seeds 0 to 9, each condition as its published scenario defines it, on the four
mandatory motions (`sih-2026/a9-measurements/a12_base_tune.*`). A cell holds when it meets the
four machine-independent targets.

| condition | straight | circular | figure 8 | random | holds |
|---|---:|---:|---:|---:|---:|
| low light, noise 10 | 3 | 4 | 4 | 0 | 11 of 40 |
| low light, noise 6 | 3 | 4 | 3 | 0 | 10 of 40 |
| jitter 20 px/frame | 0 | 0 | 0 | 0 | 0 of 40 |
| salt and pepper 10% | 7 | 8 | 7 | 0 | 22 of 40 |
| IMP-1 (2% impulse, rain, 800 x 600) | | | 25.36 px | | fails |

The audit's rows reproduce in kind: low light fails across motions, jitter fails on 4 of 4
motions, salt and pepper fails on random motion. Its "11.68 px" for the published salt and pepper
scenario predates A9 (8.22 px now, passing).

**Diagnosis**, frame by frame through `reporting.performance_log.trace` on tuning seed 0. The
brief's hypotheses were written before this; two of them change.
- **Low light: the noise estimate collapses under clipping.** The scene is 1.3 counts of
  background under noise 10, so 48.7% of pixels are clipped at 0. The MAD then under-reads the
  noise (median detection SNR 142), the threshold sits too low, and noise is detected: on
  circular motion the detector is right to 0.24 px median, but 49 frames land more than 50 px
  off, mostly while the beacon is hidden, and the track reaches 809.8 px. Not the matched-filter
  question the brief posed.
- **Jitter: the tracker, not the detector.** Detections are right to 0.06 px median and none is
  more than 10 px off, yet the track is more than 10 px off on 275 of 600 frames. Jitter is real
  motion of the beacon in the image, 13.19 px of innovation per frame median against 0.10 to
  0.53 px on clean scenes, which a constant-acceleration model cannot predict, so the gate
  rejects true detections. It belongs in the **process** noise, which makes the filter follow the
  detections; the brief's measurement-noise version would make it trust them less.
- **Impulse noise: impulses win the search while the beacon is unlocked.** On random motion 133
  frames lock onto noise more than 50 px from the beacon, track mean 116.31 px.

**The rule for every candidate: it acts only when its condition is measured in the frame**, so
the published scenes without that condition are untouched by construction. The triggers come from
scene statistics measured before any candidate ran (`a12_scene_stats.txt`): pixels clipped at 0,
48.7% in low light against at most 10.4% in any other published scene; pixels at 255 (salt),
4.6% at 10% salt and pepper and 1.0% in IMP-1 against 0.000% elsewhere; innovation median over
the last 15 locked frames, 13.19 px under jitter against at most 8.30 px in any other published
scene except the compound worst case.

| # | hypothesis | candidate, measured alone first | trigger | trivial alternative it must beat on the tuning seeds |
|---|---|---|---|---|
| **L** | clipping at 0 makes the MAD under-read the noise | noise from the upper half of the background, (P75 - P50) / 0.6745 | more than 25% of pixels at 0 | a fixed higher threshold, k = 9 instead of 6, on the same trigger |
| **J** | jitter is unpredicted motion the gate rejects | its variance, estimated from the innovations, added to the process noise of position | innovation median over the last 15 locked frames above 10 px | a wider gate, chi2 13.8 -> 100, on the same trigger; and the brief's version, the same variance added to the measurement noise |
| **I** | impulses win the search | a 3 x 3 median before the smoothing | more than 0.5% of pixels at 255 | a 5 x 5 box instead of the 3 x 3, on the same trigger |

**Bars, on the report seeds 10 to 19**, run once after every setting is frozen, 40 cells per
condition (four motions, ten seeds):
- L: low light noise 10 **and** noise 6 each hold on **25 of 40** or more.
- J: jitter 20 holds on **20 of 40** or more.
- I: salt and pepper 10% holds on **32 of 40** or more, **and IMP-1 is under 10 px**.

**Guards, on every candidate:** every scenario of the 12-scenario grid that meets its four
targets today still does (`verify.py`; a moved value only with a before-and-after table and a
`BASELINE CHANGE:` line); random motion report seeds 10 to 19 stay 10 of 10; the 640 x 480 round
trip stays 0.363 px at crf 18; the compound worst case still fails (it is the published failure
boundary). Each candidate is compared with its trivial alternative on the tuning seeds; if the
alternative does as well, it is the better fix and the PR says so.

**Counting.** Every configuration run on the tuning seeds is a trial and the PR states the number.
A setting changed after the report seeds have been run voids that report.

**Predictions, recorded to be checked:** L lifts low light more on random motion than on the
other three (its failures there are the largest); J lifts jitter on the three smooth motions more
than on random; I brings IMP-1 under 10 px. **Calendar:** Nilay's boundary is Mon 28 15:00;
any merge that moves a published number lands by Mon 10:00, or waits until after the submission.

## Addendum 1, 2026-09-25: the seven switches alone, two guard failures diagnosed, six revisions

Written after trials 1 to 7 and before any code of trials 8 to 13. The report seeds have not been
run. The bars, the guards, the triggers' thresholds and the counting rule above are unchanged.

**Trials 1 to 7**, each switch alone on the tuning seeds, then the grid guard
(`core/hard_conditions.py --grid`: the 12 scenarios and the external-source line against
`baseline/scenario_baseline.json`). The before is 43 of 161 cells: low light 21 of 80, jitter
0 of 40, salt and pepper 22 of 40, IMP-1 25.36 px.

| trial | switch | its own condition | all 161 cells | grid guard |
|---|---|---|---:|---|
| 1 | L, `CLIP_AWARE` | low light 64 of 80 (noise 10: 31, noise 6: 33) | 86 | clean; random walk, lowlight 13.14 -> 10.84 px, still fails |
| 2 | L's alternative, k = 9 | low light 21 of 80, every cell identical to the before | 43 | nothing moved |
| 3 | J, `JITTER_Q` | jitter 38 of 40 (smooth motions 30 of 30, random 8 of 10) | 53 | **REGRESSION**: salt and pepper 10% 8.22 -> 10.92 px |
| 4 | the brief's version, `JITTER_R` | jitter 13 of 40 | 14 | **REGRESSION**: salt and pepper 8.22 -> 310.25 px |
| 5 | J's alternative, `JITTER_GATE` | jitter 30 of 40 (random 0 of 10) | 45 | **REGRESSION**: salt and pepper 8.22 -> 25.06 px |
| 6 | I, `IMPULSE_MEDIAN` | salt and pepper 8 of 40, IMP-1 23.32 px | 29 | **REGRESSION**: salt and pepper 8.22 -> 10.90 px |
| 7 | I's alternative, `IMPULSE_BOX5` | salt and pepper 9 of 40, IMP-1 356.63 px | 30 | **REGRESSION**: salt and pepper 8.22 -> 10.64 px |

L beats its alternative and passes the guard: **kept**. k = 9 never binds: with the beacon
hidden (tuning seed 0, frame 300) the brightest smoothed noise pixel is 18.22 counts, against a
threshold of 3.97 at k = 6, 5.45 at k = 9 and 21.76 under L.

**J's failure, frame by frame** (the grid's salt and pepper scenario, J on). The trigger's window
takes every detection made while locked, including those the gate rejects. In the forced dropout
(frames 287 to 313, no beacon) every detection is an impulse: 6 are rejected, the lock drops at
frame 293, a full-frame search restarts on an impulse, and at frame 295 8 of the 15 innovations
are impulses, so the median goes 1.24 -> 42.47 px and J fires. Its variance then lets the gate
accept impulses, so the track stops missing, the search window stops widening, and the restart on
3 aligned detections that recovers the beacon without J never fires: 184 triggered frames, track
up to 424.00 px off. The three switches share the trigger and fail the same guard. Measured with J
on over all 161 tuning cells: when the trigger fires on the beacon under jitter, the median
innovation is 12.9 px at p50 and 28.1 px at p99 (19.72 px or less at p99 on the three smooth
motions, 34.36 px on random); when it fires on a detection that is not the beacon (low light,
salt and pepper, IMP-1), p5 43.0 to 47.6 px and p50 58.6 to 64.8 px.

**I's failure, frame by frame.** The error of the failing cells is the forced dropout, not the
beacon: on the grid's salt and pepper scenario with I, 23 frames more than 20 px off, all from
frame 293 to 316; on IMP-1, frames 83 to 107 with or without I. The lock drops, a full-frame
search finds noise, the track relocks and chases it until the beacon returns, and is back on it
within 3 frames. So the question is whether the detector finds anything when there is no beacon,
and it does, because of a unit error the median introduces. The threshold is med + 6 x MAD / 3,
and the division by 3 assumes the box averages 9 independent pixels. A median makes neighbours
correlated: on the median-filtered frame the box's output spreads 2.46 to 2.51 counts where the
rule assumes 0.99. With the beacon hidden, pixels over the threshold (salt and pepper 10%, seed 0,
frame 300; IMP-1, frame 90):

| detection map | threshold from | s&p 10%, hidden | IMP-1, hidden | beacon visible, SNR |
|---|---|---:|---:|---|
| 3 x 3 box, today | MAD of the frame / 3 | 107,146 | 6,357 | 65.9, IMP-1 22.4 |
| 3 x 3 median, box (I) | MAD of the median frame / 3 | 4,119 | 1,852 | 187.8, IMP-1 56.5 |
| 3 x 3 median, box | MAD of the map it thresholds | 78 | **0** | 75.3, IMP-1 26.0 |
| 3 x 3 median twice, box | MAD of the map it thresholds | **0** | **0** | 82.6, 5 px spot 68.2, IMP-1 27.7 |

At 10% the impulse density is 5% salt, and 5 or more of 9 neighbours are salt at a rate of
C(9,5) x 0.05^5 = 3.9e-5 a pixel, about 12 a frame. One median pass leaves those at 255 (a
smoothed 78.67 counts against a threshold of 32.27); a second removes any survivor with fewer
than 5 of 9 surviving neighbours. At 2% one pass leaves none.

**Revisions, trials 8 to 13**, each alone on the tuning seeds with the grid guard, then judged by
the same rules. All act only on their unchanged triggers.

| trial | revision of | change |
|---|---|---|
| 8 | J | the trigger also requires the median innovation to be **at most 40 px**: twice the annexure's 20 px/frame, the largest step jitter can put between two frames. A larger median means the window holds mostly something other than the beacon, where the gate must keep rejecting |
| 9 | the brief's version | the same bound, so it stays comparable |
| 10 | J's alternative | the same bound |
| 11 | I (I'a) | the threshold and the SNR from the median and MAD of the smoothed map itself, no division by the box's side |
| 12 | I (I'b) | I'a with the 3 x 3 median applied twice |
| 13 | I's alternative | the 5 x 5 box with the threshold from its own map, so it stays comparable |

The risk, stated: the 40 px bound sits in a gap seen on the tuning seeds (34.36 against 43.0 px),
and the second median pass was chosen after seeing that one pass leaves salt clusters. Both are
physical arguments made after looking, so only the report seeds judge them. If a revision still
fails a guard, it is not revised again: that hypothesis ships off and is published as negative.
Trials 1 to 7 ran on Python 3.11.15 with NumPy 2.4.6; from trial 8 on, Python 3.13.12 (CI's) with
NumPy 2.5.3. The grid with every switch off is identical on both.

## Addendum 2, 2026-09-25: J fails the random-motion guard and ships off

Written after trials 8 to 14 and the step-4 guards, before the final combination is run. The
report seeds have not been run.

**Trials 8 to 13**, each alone, tuning seeds, grid guard:

| trial | revision | its own condition | all 161 cells | grid guard |
|---|---|---|---:|---|
| 8 | J, bound 40 px | jitter 38 of 40 (30 of 30 smooth, 8 of 10 random); salt and pepper 20 of 40 | 87 | clean; jitter 14.06 -> 1.77 px and random walk, lowlight 13.14 -> 6.73 px now meet 4 of 4 |
| 9 | the brief's version, bound | jitter 13 of 40 | 53 | clean |
| 10 | J's alternative, bound | jitter 30 of 40 (random 0 of 10) | 72 | clean; jitter 14.06 -> 7.38 px, 4 of 4 |
| 11 | I'a | salt and pepper 21 of 40, IMP-1 2.97 px | 42 | clean; salt and pepper 8.22 -> 6.06 px |
| 12 | I'b | salt and pepper 38 of 40, IMP-1 2.93 px | 59 | clean; salt and pepper 8.22 -> 0.14 px; worst case 449.33 -> 53.25 px, still fails |
| 13 | I's alternative, own threshold | salt and pepper 30 of 40, IMP-1 125.04 px | 51 | clean |

J beats both alternatives (38 against 30 and 13) and I'b beats I'a and the 5 x 5 box (38 against
21 and 30; IMP-1 2.93 against 2.97 and 125.04 px). **Trial 14**, L + J + I'b together: 152 of
161 cells, each condition 38 of 40, IMP-1 2.93 px at 14.44% loss (its 27-frame forced dropout is
15% of a 6 s run); grid 11 of 12, no regression; worst case 11.16 px, 19.33% loss, still fails.

**The step-4 guards on trial 14.** The 640 x 480 round trip at crf 18 gives 0.365 px, and so does
main (5afcdf4) on this machine: the arrays row reproduces to the last digit (0.362, 0.882, 6.479
px) and the H.264 encode differs from the laptop's, so on and off are identical here and the
laptop confirms 0.363. **Random motion, report seeds 10 to 19: 9 of 10**, seed 14 at 23.67% loss
against 4.50% before. In clear air neither L's trigger (0 at 0 counts) nor I's (0 at 255) can
fire, so it is J. Frame by frame on seed 14: J fires on 216 frames with no jitter in the scene,
innovation median 21.58 to 23.65 px; detections are right to 0.1 px, but when the forced dropout
starts at frame 287 the track coasts off at about 35 px a frame and takes the camera with it, and
the beacon is found again at frame 431, 4.67 s later. With J off, random motion's own 15-frame
innovation median is above 10 px on 55 to 70% of windows (seeds 3, 8, 10, 14; p50 10.86 to 12.10
px, max 24.66 to 36.48 px). The trigger's premise, "at most 8.30 px in any other published scene",
was measured on one scene per condition; random motion in clear air crosses it by itself.

**Decision, by addendum 1's rule** (a revision that fails a guard is not revised again): **J ships
off and is published as a negative result**, with this diagnosis. Its alternatives lost to it on
its own condition and are not promoted. The combination is L + I'b, trial 15, run next with the
grid guard and the other guards. A jitter fix needs a trigger that separates jitter from random
motion, and its own pre-registration.

## Result, 2026-09-25: the report seeds, run once

**Trial 15**, L + I'b on the tuning seeds: 102 of 161 cells (low light 31 and 33, jitter 0, salt
and pepper 38, IMP-1 2.93 px); grid 9 of 12, no regression, worst case still fails; random
motion report seeds 10 of 10, every field identical to `baseline/random_motion.json`; the round
trip identical to main on this machine (0.365 px at crf 18 on both; the laptop's 0.363 to be
confirmed there). Frozen as the defaults (`CLIP_AWARE`, `IMPULSE_MEDIAN`), J off, the losers
deleted. **16 configurations on the tuning seeds in all**: the before and 15 trials (7 switches
alone, 6 revisions, 2 combinations). Trial 15's configuration ran twice more, after the freeze
and after the speed-up below, identical to the last digit both times.

**Report seeds 10 to 19, run once** with the frozen code and once with every switch off:

| condition | before | after | bar | verdict |
|---|---:|---:|---|---|
| low light, noise 10 | 8 of 40 | **30 of 40** (random 0 of 10) | 25 | **L meets it** |
| low light, noise 6 | 10 of 40 | **34 of 40** (random 4 of 10) | 25 | **L meets it** |
| jitter 20 px/frame | 0 of 40 | 0 of 40 | 20 | **J fails: not shipped** (addendum 2) |
| salt and pepper 10% | 10 of 40 | **40 of 40** | 32 | **I meets it** |
| IMP-1 | 25.36 px | **2.93 px**, 14.44% loss | under 10 px | **I meets it** |
| all 161 cells | 28 | 104 | | |

IMP-1's 14.44% loss is its forced dropout, 26 of its 180 frames, the loss it always had without
impulse noise; its 3.33% before was the track holding a lock on noise through the dropout.

**Predictions.** L lifts low light more on random motion than on the other three: **wrong**; the
three smooth motions went to 10 of 10 on every report seed, random to 0 and 4 of 10, because the
remaining failures there are random motion's thin margin (mean 10.20 to 11.84 px), not detection.
J lifts jitter on the smooth motions more than on random: consistent on the tuning seeds (30 of
30 against 8 of 10), not tested on the report seeds because J failed a guard first. I brings
IMP-1 under 10 px: **wrong as pre-registered** (one median pass, 23.32 px on the tuning run);
right only after addendum 1's revision (2.93 px).

**After the report run, bit-identical.** The frozen median cost 14.03 ms for two passes and took
salt and pepper from 120.5 to 30.7 FPS on the cloud VM, under CI's 60 FPS floor. It was rewritten
as the column-sort 3x3 median on the uint8 frame: 1.19 ms, 101.5 FPS against 116.9 off. It equals
np.median on 300 random frames with ties and 180 scene frames, and the grid and all 161 tuning
cells are identical to the frozen code, so no setting changed and the report stands.

## Chain

Next: `tasks/TASK-A13.md`. **If its research has not arrived, skip to `tasks/TASK-A15.md`,
and report A13 as blocked on research.**
