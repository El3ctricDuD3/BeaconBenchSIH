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

## Chain

Next: `tasks/TASK-A13.md`. **If its research has not arrived, skip to `tasks/TASK-A15.md`,
and report A13 as blocked on research.**
