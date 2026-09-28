# TASK-A17: a convolutional network re-ranks the classical detector's candidates

> **Status 2026-09-28: PRE-REGISTERED.** Nothing below the pre-registration has run on a held-out
> set yet. The result section is added after each held-out run has run once.

Lane A. Approved by Nilay on 2026-09-28. The submission freezes Wed 30 Sept 18:00 IST.

## The gap

The "learned" detector is a logistic regression on 21 x 21 patches (`core/ai_scorer.py`). On the
12 published scenarios it meets the four machine-independent targets on 10 against classical's 9:
it converts "random walk, lowlight" (10.842 px to 7.284 px, at 4.5% loss), and on "WORST CASE
all-max" it declines to lock, 76.795 px at 93.67% loss against classical's 53.252 px at 27.83%.
Held-out patch accuracy 0.9965 on 8,000 patches. The task: replace that modest AI with a real
neural network, NumPy only at run time and in training, that re-ranks the classical detector's
candidates and falls back to the classical choice when unsure; measure it against classical and
the logistic on held-out seeds; open a pull request, never merge.

**Nilay's decision rule, quoted:** "if the network is at least as good as classical on all 12
published scenarios AND better on low light or on the compound worst case, on held-out seeds, it
becomes the default detector. If it meets that rule, put the default switch in a SEPARATE final
commit of the PR, listing every published number it moves; if not, it replaces the logistic
scorer as the "learned" option only if it beats that scorer, and says plainly where it lost."

## Pre-registration, committed 2026-09-28 before any held-out run

### What the tuning seeds showed before the design was frozen

Tuning seeds are hard_conditions.py's 0 to 9 **without 0**: every published scenario runs at seed
0, and three of them are exactly a seed-0 cell of that grid, so the 12 stay held out for the
network. A peak within 5 px of the truth counts as the beacon.

1. **Where a re-ranker could help** (classical loop, seeds 1 to 6, every frame's three or six
   brightest peaks measured against the truth):

   | tuning cells | detections right | wrong, beacon on another peak | wrong, beacon on no peak | nothing detected, beacon in window |
   |---|---|---|---|---|
   | lowlight noise 10, random (6) | 3,399 | 1 | 0 | 0 |
   | lowlight noise 6, random (6) | 3,400 | 0 | 0 | 0 |
   | lowlight, straight, circular, figure 8 (36) | 20,628 | 0 | 0 | 0 |
   | salt and pepper 10%, 4 motions (24) | 13,714 | 0 | 12 | 0 |
   | worst case, random (6) | 2,751 | 1 | 21 | 0 |

   Classical holds only 1 of 6 low-light random cells at each noise level (mean errors 9.66 to
   13.01 px and 8.16 to 11.06 px) while its detection is right on 6,799 of 6,800 frames. The
   low-light failure is the tracker's, not the detector's; the worst case's is the beacon leaving
   the search window. **The ceiling for any re-ranker is 1 frame in 3,600 on low light and 1 in
   3,600 on the worst case.**
2. **Why the logistic converts low light** (lowlight random, seeds 1 to 6, both noise levels):
   the classical detector unchanged but reporting 6.5 times its SNR to the tracker holds 10 of 12
   cells (6.23 to 8.83 px); the logistic holds 10 of 12 (6.47 to 8.82 px, nearly the same numbers
   seed by seed). The tracker sets its measurement noise from the SNR, `r = 400 / snr`
   (`Tracker.step`), and the logistic's detector has no clip-aware correction (TASK-A12, L), so in
   a clipped low-light frame it reads the noise from the MAD, about a sixth of the true value, and
   reports a larger SNR. Its conversion comes from that, not from its scores. Turning the
   correction off in the classical detector instead holds 0 of 12 (13.03 to 169.08 px).

A network that only re-ranks cannot reach either failure. It was built and is measured anyway,
as briefed; the prediction below says so in numbers.

### The design, frozen

- **Network** (`core/cnn_detector.py`): a 21 x 21 patch standardised by its median and MAD (as
  ai_scorer's, clipped to -10..60, divided by 10); conv 3x3, 1 to 8 channels, ReLU; 2 x 2
  max-pool; conv 3x3, 8 to 16 channels, ReLU; global average pool; dense 16 to 1; sigmoid.
  1,265 parameters, float32, in `core/cnn_weights.npz`.
- **Input**: the image the classical detector centroids on (its impulse median applied when that
  fires, else the raw frame), cut around a peak of the classical detector's own smoothed map.
- **Candidates**: the 3 brightest peaks of that map inside a locked track's search window, the 6
  brightest on a full-frame search, each masked 8 px around before the next (ai_scorer's values).
  The first is the classical detector's own choice, bit for bit.
- **Decision**: take the network's best other peak only when its score beats the classical peak's
  by more than **MARGIN = 0.9**; the centroid and SNR are then `Detector.detect()`'s own,
  confined to the 3 x 3 around that peak, and if that returns nothing the classical answer stands.
  The network never adds a detection and never removes one.
- **Training data** (`core/cnn_train.py`, `scene()`): each patch rendered as
  `SceneFrameSource.frame()` renders a frame: 18-count sky, a 210-count Gaussian beacon with a
  log-normal flicker (sigma 0.3), an atmosphere from the table with gain x0.7 to x1.15, offset
  +/-6 and blur x0.8 to x1.4, spot 4 to 24 px, Gaussian noise 0 to 26, Poisson on 30%, salt and
  pepper 0 to 13% on 55% (the classical impulse median from 1%, where its trigger fires),
  clipped to 8 bits, then cut where the classical map peaks. Camera jitter and platform motion
  move the beacon between frames; inside one patch they are the beacon's offset from the peak,
  which the draws cover. Half the patches are beacons; the negatives are noise peaks (half),
  beacon tails 9 to 16 px off centre (a quarter, the next peak after a masked beacon) and 2 to 4
  px impulse blocks (a quarter).
- **Training**: 64,000 patches from seed 17017; He initialisation and batch order from the same
  seed; Adam, learning rate 0.003 cosine-decayed to 5%, batch 256, 12 epochs, L2 0.0001;
  float64, one BLAS thread, backward pass written out and checked against finite differences
  (worst relative difference 4.8e-08). `python core/cnn_train.py --check` rebuilds the weights and
  compares them bit for bit. Weights SHA-256 (the arrays' bytes): `f868bc69c598c560c83b79bb596b8437c4ab088fb38c0f9a001c629b9615c5ac`.
- **Seeds**: 17017 training; 17018 tuning patches (every training choice read there); 17019
  held-out patches and 17020 `ai_scorer.synth_patch` patches, both drawn once, after this commit;
  scenario tuning seeds 1 to 9; report seeds 10 to 19 and the 12 published scenarios, once.

### Trials, counted (all on tuning data)

Two measurements of other detectors, then one network, then its margin.

1. The headroom diagnostic and the mechanism check above: classical and logistic runs only, 78 and
   36 cells on tuning seeds 1 to 6. No network configuration.
2. **Network trial 1**, the brief's design as frozen above: training accuracy 0.9725; tuning
   patches (seed 17018, 8,000) **0.9742**, by kind beacon 0.9732, noise peak 0.9807, tail 0.9456,
   impulse block 0.9924; the logistic on the same tuning scenes, given the raw frame its detector
   gives it, 0.8876. On `synth_patch` at the tuning seed 17018: network 0.9929, logistic 0.9964.
   Before it trained, the gradient check caught a bug (the max-pool routed its gradient to every
   tied maximum, which a clipped frame's flat regions make common) and it was fixed; no trial ran
   on the buggy gradient. **No second trial**: the in-loop ceiling in finding 1 means patch
   accuracy cannot change the decision rule's outcome, so trial 1 froze.
3. **The margin, 10 configurations** (0.0 to 0.9 by 0.1), read open-loop off one classical run
   per tuning cell with every multi-peak frame's scores logged (`python core/cnn_train.py
   --tune`): 60 cells, every published condition but jitter (a tracker failure, not tuned for),
   seeds 1 to 9 for salt and pepper, low-light random and the worst case, 1 to 3 for the rest, and
   low light on the other three motions at seeds 1 to 3. 33,389 frames had a classical detection
   and two or more peaks; **on 0 of them was the beacon a peak other than the classical one.**

   | margin | 0.0 | 0.1 | 0.2 | 0.3 | 0.4 | 0.5 | 0.6 to 0.9 |
   |---|---|---|---|---|---|---|---|
   | overrides onto the beacon | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
   | overrides off the beacon | 36 | 6 | 5 | 4 | 4 | 1 | 0 |
   | overrides, neither peak the beacon | 34 | 5 | 5 | 3 | 2 | 0 | 0 |

   The rule, written into the notes before the run: the smallest margin with no override off the
   beacon, unless it gains no override onto it, then the grid's largest. 0.6 is the smallest safe
   margin and gains nothing, so **MARGIN = 0.9**.
4. **Closed-loop confirmation at 0.9**, the same 60 tuning cells run to the end by classical and
   by the network: classical holds 43 of 60, the network 43; **0 overrides; 0 cells moved** in mean
   error, loss, acquisition or re-acquisition. Network configurations evaluated in all: 1
   architecture and training, 10 margins, 1 closed-loop confirmation.

Deviation, disclosed: before this commit the window check (guard 3) ran the network on the first
45 frames of the window's default scenario, "baseline clear circular" at seed 0, a published
scenario. Nothing was read from it but the last frame's detection, 0.07 px from the truth.

### Evaluation sets, each run once, after this commit

- **(a)** The 12 published scenarios, classical, logistic and network: error (mean, p95, max),
  target loss, acquisition, re-acquisition, saturation, targets met, and the frames on which the
  network overrode classical. `python core/cnn_train.py --ab`, into `baseline/cnn_results.json`.
- **(b)** The held-out hard-conditions grid, report seeds 10 to 19, 161 cells:
  `python core/hard_conditions.py --seeds report --detector cnn` and `--detector learned`, against
  classical's published 104 of 161 (`baseline/hard_conditions.json`: low light 30 and 34 of 40,
  jitter 0 of 40, salt and pepper 40 of 40, IMP-1 not held).
- **(c)** Held-out patch accuracy: the network on 8,000 patches of its generator at seed 17019
  (4,000 beacons); the logistic on the same scenes with its own input, the raw frame; both on
  8,000 `synth_patch` patches at seed 17020, beside the logistic's published 0.9965 at seed 26169.
  `python core/cnn_train.py --heldout`.
- **(d)** The compound worst case on report seeds 10 to 19, all three detectors (part of `--ab`).

### Success criteria, as numbers

- *At least as good as classical on a published scenario*: meets every one of the four targets
  classical meets there, and its mean error and its target loss are each no more than classical's
  plus 0.5 (px, percentage points).
- *Better on low light*: holds more of (b)'s 80 low-light cells than classical's 64.
- *Better on the compound worst case*: on (d), a median mean error at least 1.0 px below
  classical's median and a median loss no higher.
- **Default** if at least as good on all 12 AND (better on low light OR better on the worst case).
  The switch would then be a separate final commit that regenerates every moved baseline through
  its own generator and lists every moved number.
- *Beats the logistic*: meets the four targets on at least as many of (a)'s 12 as the logistic,
  holds at least as many of (b)'s 161, and is strictly ahead on one of the two. Then it replaces
  the logistic as "learned". Otherwise the network ships as a third choice, `cnn`, the logistic
  stays "learned", classical stays the default, and the pull request says where the network lost.

### Predictions

1. (a) Bit-identical to classical, every field, with no override, on all 12 (tuning found no
   override at 0.9 in 33,389 frames); if one scenario differs, it is the worst case.
2. (a) "random walk, lowlight" stays at 10.84 px and fails: the network meets the four targets
   on 9 of 12, the logistic 10 of 12.
3. (b) The network holds 104 +/- 2 of 161 (point prediction: exactly classical's 104) and
   64 +/- 2 of the 80 low-light cells: not better on low light.
4. (d) The network identical to classical on at least 9 of the 10 seeds, its median error within
   1 px of classical's: not better on the worst case. No detector meets the four targets on any
   of the 10 seeds.
5. **Nilay's default rule is not met**, and the network **does not beat the logistic** (9 against
   10 on (a)), so it ships as the third choice and the logistic stays "learned".
6. (b) The logistic holds at least 70 of the 80 low-light cells, for the reason in finding 2.
7. (c) The network 0.974 +/- 0.006 on its own generator at seed 17019, the
   logistic 0.888 +/- 0.012 on the same scenes; on `synth_patch` at seed 17020 the logistic
   0.9965 +/- 0.002 and the network 0.993 +/- 0.003, so **the network loses to the logistic on the
   logistic's own patches**, by about 0.3 points, and wins by about 9 on the wider generator.
8. The network's detect() costs at most twice the classical detector's per frame (one classical
   pass, the map again over the search window, 3 to 6 patches through the network), measured on
   a loaded machine and not claimed as a speed.

### Guards

1. `python verify.py --lane a` prints RESULT: PASS, and "no measured value moved" holds: the
   default path is untouched. The edits to `core/fsoc_spike.py` (the detector list,
   `make_detector`'s dispatch) keep its line count, so no freeze-table citation moves.
2. `python core/ai_scorer.py --quick` runs; `python core/test_learned_in_loop.py`, the GUI tests
   and `python core/test_cnn_detector.py` pass; `python core/cnn_train.py --check` reproduces
   the weights bit for bit.
3. The network runs in the window: the Detector list reads `fs.DETECTORS`, so it offers `cnn`, and
   a session started with it runs `CNNDetector` (driven as `gui/test_gui.py` drives the window).
4. No new runtime dependency: `core/cnn_detector.py` imports NumPy and pathlib; training is NumPy.

## Result, 2026-09-28: each held-out set run once, at 7b88a4c

Run from the repository root after 996610c (the pre-registration, pushed at 14:08) and 7b88a4c
(the code), in this order, each once: `python core/cnn_train.py --heldout --ab --workers 4`
(14:08 to 14:25); `python core/hard_conditions.py --seeds report --detector cnn --workers 4
--out baseline/hard_conditions_cnn.json` (to 14:41); the same with `--detector learned` into
`baseline/hard_conditions_learned.json` (to 15:25, the file's write time; the A17 agent had stopped at about
15:15 and the run finished on its own). The records are those two files and
`baseline/cnn_results.json`. The status line at the top of this file is the pre-registration's own,
left as committed in 996610c.

### (a) The 12 published scenarios

| scenario | classical: error px / loss / re-acquisition / targets met | logistic | network | network overrides |
|---|---|---|---|---|
| baseline clear circular | 0.116 / 4.333% / 0.800 s / 4 | 0.116 / 4.333% / 0.800 s / 4 | 0.116 / 4.333% / 0.800 s / 4 | 0 |
| straight line, haze | 0.090 / 4.333% / 0.800 s / 4 | 0.090 / 4.333% / 0.800 s / 4 | 0.090 / 4.333% / 0.800 s / 4 | 0 |
| figure8, rain | 0.436 / 4.333% / 0.800 s / 4 | 0.436 / 4.333% / 0.800 s / 4 | 0.436 / 4.333% / 0.800 s / 4 | 0 |
| random walk, lowlight | 10.842 / 4.333% / 0.800 s / 3 | 7.284 / 4.500% / 0.833 s / 4 | 10.842 / 4.333% / 0.800 s / 3 | 0 |
| fog + poisson | 0.365 / 4.333% / 0.800 s / 4 | 0.365 / 4.333% / 0.800 s / 4 | 0.365 / 4.333% / 0.800 s / 4 | 0 |
| salt&pepper 10% (annexure max) | 0.143 / 4.333% / 0.800 s / 4 | 2.000 / 2.667% / 0.233 s / 4 | 0.143 / 4.333% / 0.800 s / 4 | 0 |
| jitter 20px/frame (max) | 14.062 / 6.667% / 0.033 s / 2 | 14.062 / 6.667% / 0.033 s / 2 | 14.062 / 6.667% / 0.033 s / 2 | 0 |
| platform wobble, 20 px amplitude | 3.415 / 4.333% / 0.800 s / 4 | 3.415 / 4.333% / 0.800 s / 4 | 3.415 / 4.333% / 0.800 s / 4 | 0 |
| small spot 5px | 0.158 / 4.333% / 0.800 s / 4 | 0.158 / 4.333% / 0.800 s / 4 | 0.158 / 4.333% / 0.800 s / 4 | 0 |
| large spot 20px | 0.208 / 4.333% / 0.800 s / 4 | 0.208 / 4.333% / 0.800 s / 4 | 0.208 / 4.333% / 0.800 s / 4 | 0 |
| WORST CASE all-max | 53.252 / 27.833% / 0.033 s / 2 | 76.795 / 93.667% / 0.667 s / 2 | 53.252 / 27.833% / 0.033 s / 2 | 0 |
| platform linear, 20 px/frame | 6.436 / 4.333% / 0.800 s / 4 | 6.436 / 4.333% / 0.800 s / 4 | 6.436 / 4.333% / 0.800 s / 4 | 0 |

**The network is bit-identical to classical on all 12, with 0 overrides.** Four targets met:
classical 9, logistic 10, network 9. The logistic reproduced its published arm to the last
decimal. The compound worst case stays where it was for classical and the network: 53.252 px,
27.833% target loss, 66.1% controller saturation (the logistic's
89.5%).

### (b) The held-out hard-conditions grid, report seeds 10 to 19

| condition, report seeds 10 to 19 | cells | classical (published, on main) | logistic | network |
|---|---|---|---|---|
| low light, noise 10 | 40 | 30 | 39 | 30 |
| of which random walk | 10 | 0 | 9 | 0 |
| low light, noise 6 | 40 | 34 | 40 | 34 |
| of which random walk | 10 | 4 | 10 | 4 |
| jitter 20 px/frame | 40 | 0 | 0 | 0 |
| salt and pepper 10% | 40 | 40 | 27 | 40 |
| of which random walk | 10 | 10 | 0 | 10 |
| IMP-1 (figure 8) | 1 | 0 | 0 | 0 |
| **all cells** | 161 | **104** | **106** | **104** |

Cell by cell (`python core/cnn_compare.py`, into `baseline/cnn_compare.json`): the network's 161
cells equal classical's published ones to 2.5e-14 px at most (a p95 error; mean error 1.8e-15 px;
maximum error, loss, acquisition and re-acquisition exactly), and no cell changes whether it holds.
The logistic gains 15 cells over classical, all low-light random walks (9 at noise 10, 6 at noise
6), and loses 13, all salt and pepper (the 10 random walks and 1 on each other motion).

### (c) Held-out patch accuracy

| patches, drawn once | network | logistic |
|---|---|---|
| its own generator, seed 17019, 8,000 (the logistic given the raw frame, as its detector gives it) | 0.9730 | 0.8916 |
| `ai_scorer.synth_patch`, seed 17020, 8,000 | 0.9931 | 0.9950 |

The logistic's published 0.9965 was on `synth_patch` at seed 26169. On its own patches it still
beats the network, by 0.19 points; on the wider generator the network beats it by 8.14.

### (d) The compound worst case, report seeds 10 to 19

| | classical | logistic | network |
|---|---|---|---|
| median mean error | 61.95 px | 73.54 px | 61.95 px |
| median target loss | 20.67% | 95.75% | 22.08% |
| seeds meeting the four targets | 0 of 10 | 0 of 10 | 0 of 10 |

The network matched classical on 9 of 10 seeds. On seed 19 it made its only held-out override,
and that run got worse: 62.95 px at 15.33% loss became 63.69 px at 35.67%. The override itself was right on its
frame (secondary analysis below, from a per-frame rerun of that seed that reproduces its record):
on frame 116 (3.867 s), with the track unlocked and searching the whole frame, classical's
brightest peak was 407.09 px from the truth and the network took the beacon, 0.11 px from it. The
run got worse after it: over the 484 frames from the override on, the network's track was
unlocked on 204, classical's on 82.

### Cost per frame

Median `detect()` time over the same 300 frames, alternating the two, on a loaded machine and not
a speed claim: classical 16.89, 26.86 and 21.21 ms, network 19.12, 34.55 and 24.82 ms (clear air,
salt and pepper 10%, worst case): 1.13 to 1.29 times the classical detector.

### Nilay's rule, applied as pre-registered

- At least as good as classical on all 12: **yes**, identical.
- Better on low light: **no**, 64 of the 80 low-light cells, the same as classical.
- Better on the compound worst case: **no**, median error 61.95 px against 61.95 px, median loss
  22.08% against 20.67%.
- **The default rule is not met.** Classical stays the default and there is no default-switch
  commit.
- Beats the logistic: **no**. The 12 published: 9 against 10. The grid: 104 against 106 of 161.
  So the network ships as a third choice, `cnn`; the logistic stays "learned".

**Where the network lost, plainly.** Against the logistic, on the pre-registered measures: the 12
published, 9 against 10 ("random walk, lowlight", 10.842 px and 3 targets against 7.284 px and 4);
the grid, 104 against 106 of 161, and 64 against 79 of the 80 low-light cells; `synth_patch`,
0.9931 against 0.9950. Against classical: the worst case at seed 19, its only held-out override,
where the network's run ended at 63.69 px and 35.67% loss against classical's 62.95 px and 15.33%,
which moves the median loss on (d) from 20.67% to 22.08%; and cost, 1.13 to 1.29 times per frame.

**Where it won**, against the logistic only (against classical it is the same detector in every
run but one): the compound worst case, 53.252 px at 27.833% loss against 76.795 px at 93.667%,
and on seeds 10 to 19 a median 61.95 px at 22.08% against 73.54 px at 95.75%; the wider patch
generator, 0.9730 against 0.8916; the grid's salt and pepper cells, 40 against 27 of 40.

### Predictions, right and wrong

1. Right: identical on 12 of 12, 0 overrides.
2. Right: "random walk, lowlight" stays at 10.842 px and fails; 9 against 10.
3. Right: 104 of 161, the point prediction, and 64 of 80 low-light cells.
4. Right: identical on 9 of 10 seeds, median error equal, 0 of 10 meet the four targets for every
   detector.
5. Right: the default rule is not met, and the network does not beat the logistic.
6. Right: the logistic holds 79 of the 80 low-light cells (39 and 40 of 40); classical and the network 64.
7. Right, all four inside their intervals: 0.9730, 0.8916, 0.9950 and 0.9931. The network lost
   on `synth_patch` by 0.19 points (predicted about 0.3) and won by 8.14 on its generator
   (predicted about 9).
8. Right: 1.13 to 1.29 times the classical detector's cost.

### What this measures, and what it does not

- The network classifies patches well and changes almost nothing in the loop, because the loop's
  failures are not choices between peaks. Tuning put the ceiling at 0 of 33,389 frames; the
  held-out sets agree: 1 override in 109,800 network frames ((a) 7,200, (b) 96,600, (d) 6,000).
  That one took the beacon over a peak 407 px off, and its run still ended worse.
- ROC AUC is not computed: the records keep accuracies, not per-patch scores, and the held-out
  patches are not drawn a second time.
- The lever for low light is the tracker's measurement noise (finding 2). That is a tracker
  change, not AI, and it is not made here; it needs its own pre-registered task.
- Not measured with the network: the annexure-default random-start search (TASK-A14), and video.
- For lane B: the window's source label says "Classical detector" for `cnn` (`gui/main.py` on
  main at 626e358, lines 320 to 321, name only "learned"; so does the legend at line 242); the
  detector itself runs.

## Secondary analysis, NOT pre-registered: is the network ever worse than classical?

Nilay asked for this on 2026-09-28 in a message lane A wrote at 13:59 that did not reach this task
before its held-out runs started at 14:09, so it is not part of the pre-registration and decides
nothing. It reads the held-out records above (`python core/cnn_compare.py`, into
`baseline/cnn_compare.json`). A run counts as worse when the network is worse than classical on
any of mean error, target loss, re-acquisition or targets met (the grid's "holds"), by more than
1e-9. The logistic is measured the same way, for context.

| held-out set | runs | network: better / equal / worse | logistic: better / equal / worse |
|---|---|---|---|
| (a) the 12 published | 12 | 0 / 12 / 0 | 0 / 9 / 3 |
| (b) the grid, report seeds 10 to 19 | 161 | 0 / 161 / 0 | 76 / 35 / 50 |
| (d) the worst case, seeds 10 to 19 | 10 | 0 / 9 / 1 | 0 / 0 / 10 |
| all | 183 | **0 / 182 / 1** | 76 / 44 / 63 |

**"Never worse than classical" holds on 182 of the 183 held-out runs, not on all of them.** The
worse run is the worst case at seed 19, on mean error and target loss. One logistic grid cell,
"lowlight, noise 10 | random | 17", has a re-acquisition time in one arm only and is judged on the
other three fields.

The network overrode classical once in 183 runs and 109,800 frames. The records keep no frames, so
that run alone was rerun, classical and network, frame by frame, on its own held-out seed (no new
seed); the rerun reproduced both arms' record to 3 decimals and the override list exactly. An
override counts as helped when the network's detection is nearer the truth than classical's on
that frame by more than 1 px, hurt when farther, else neutral: **1 helped, 0 neutral, 0 hurt.** On
frame 116 (3.867 s), with the track unlocked and searching the whole frame, classical's brightest
peak was 407.09 px from the truth and the network's choice 0.11 px from it. The two runs part
there: classical's track was next lost at frame 122 and the network's at 132, and over the 484
frames from the override on the network's track was unlocked on 204 against classical's 82. So the
override was right and the run still ended worse; why the later frames went that way is not
measured here.

Nilay's measures of the same day, loss on the visible frames after the first lock and
re-acquisition from the beacon's reappearance (TASK-A24 is adding them to the core), were read from
the same rerun, beside the published two. Every other held-out run had no override, so its frames
are classical's own and both measures are equal there.

| worst case, seed 19 | classical | network |
|---|---|---|
| target loss, all frames (published) | 15.33% | 35.67% |
| target loss, visible frames after the first lock | 11.73% | 32.40% |
| re-acquisition from the loss declaration (published) | 0.033 s | 0.033 s |
| re-acquisition from the beacon's reappearance | 0.067 s | 3.033 s |

On the new measures the network is worse on this run on both loss and re-acquisition.
