# TASK-A10: a supplied video at full screen, and the tracker's false locks

> **Status 2026-09-24: split in two.** **Speed merged, #39 (`b293694`):** S1 (decimated background
> statistics above 640 x 480) and S2 (smoothing only near the prediction, bit-exact). A
> 2000 x 2000 video runs 5.29 -> 39.94 FPS end to end on the same file, and 39.00 FPS median
> on the held-out report set (35.92 with a dropout); every tracking number is unchanged. S3
> was measured and dropped under a rule written before its paired runs. Items 1, 2 and 6 of
> the definition of done are met. **The tracker half, items 3 to 5, is open** on
> `lane-a/a10-tracker`: as built, V alone takes salt and pepper 8.22 -> 31.42 px and out of
> the passing set, and L2 alone takes the worst case's loss 13.5% -> 96.17%
> (`sih-2026/a9-measurements/a10_guard.txt`), so both need redesign before their report set
> runs. Also found: `Tracker.SNR_FLOOR = 5.0` never binds; the detector's `k = 6` rejects
> first, so L1 must raise `k`, not the floor. On the report set the false-lock form the audit
> described does appear, on 1 of 5 videos: seed 14, locked on 11 of 27 beacon-absent frames.
> Carried from #39's review: `fullscreen_video.py` holds every frame of a video before
> encoding (about 1.2 GB at 2000 x 2000 for 10 s); stream it through `video_io`'s writer
> in the tracker-half PR.

Lane A. Round 3, task 4 of 8. About one day. **Benchmark Performance-2 is 30% of the marks**
and the annexure says the supplied videos "cover a complete screen", whose minimum size it
gives as 2000 x 2000 pixels.

## What the audit found (reproduce each before fixing it)

| finding | numbers | where the cost is |
|---|---|---|
| throughput at full screen | end to end **5.44 FPS** at 2000 x 2000 (detect and track 5.70), 9.24 at 1080p, 42.29 at 640 x 480, quiet machine. Target 20 | `Detector.detect` takes the median and MAD over the whole frame and runs nine full-frame `np.roll` passes, every frame |
| false lock through a dropout | a 1 s beacon absence: `locked=1` with a position on **23 of 30** absent frames, then up to **424.9 px** of error when the beacon returns | the coast rule is "unlock after more than 5 misses", so noise that clears the threshold inside the region of interest counts as a measurement and holds the lock |
| divergence after acquisition | on 2000 x 2000 video the track error grows 18.9 to 67.8 px over frames 3 to 7 while SNR is high | the filter starts with zero velocity |

The detector's raw centroid is fine: within 10 px on 99.3 to 99.7% of frames on the audit's
five continuous full-screen videos. The losses are in speed and in the tracker.

**The zero-velocity restart shows on the simulator's own baseline too, found 2026-09-24.**
Nilay saw the error jump near 11 s while watching `baseline clear circular` in the GUI. The
per-frame log (`reporting/performance_log.py --only baseline`) shows the scripted dropout
(9.55 to 10.45 s) working as designed: 5 frames of coasting, lock dropped at 9.733 s, lock back
at 10.533 s, 0.80 s re-acquisition. After more than 20 misses the track is discarded and
`Tracker.start()` restarts it with velocity and acceleration at zero, so on the circle it lags,
then overshoots: 2.70 px at 10.600 s, 0.23, back up to 0.84 at 10.967 s, settled by about 11.3 s.
That one transient is the scenario's published maximum, 2.70 px. A throwaway probe on main
(nothing edited; velocity set from the two detections on the second hit after `start()`):

| baseline clear circular | mean | max | p95 | loss | re-acquisition |
|---|---:|---:|---:|---:|---:|
| as shipped | 0.116 px | 2.702 px | 0.516 px | 4.33% | 0.80 s |
| probe, velocity from 2 detections | 0.056 px | 0.274 px | 0.121 px | 4.33% | 0.80 s |

That is a probe on one scenario and one seed, not item 5's result. Item 5 still states its
hypothesis and acceptance test first, then runs the whole grid and every study the report's
provenance table names, and re-baselines with a before-and-after table: the restart runs on
every scenario that loses lock, so `max` and `p95` should move on most of the twelve.

## Definition of done

1. **Reproduce and commit** the three findings on videos we generate: 640 x 480, 1920 x 1080
   and 2000 x 2000, with and without a 1 s dropout. Commit the generator command, never the
   videos. Record the machine.
2. **Speed: at least 20 FPS end to end at 2000 x 2000 on a quiet machine.** Candidates:
   background statistics from a decimated frame; smoothing and peak search only inside the
   region of interest once locked; a cold search on a block-averaged image refined at full
   resolution. Measure each candidate's contribution separately.
3. **A frame is "measured" only with an accepted detection.** Export `measured` beside
   `locked` in the per-frame data, and decide, in writing, how target loss counts coasting
   frames. Keep the published definition for continuity and report the measured fraction
   beside it.
4. **No lock sustained by noise.** During a coast, require more than the base threshold (for
   example a fraction of the pre-dropout SNR, or a shrinking gate), and require the full
   confirmation count again before reporting re-acquisition.
5. **Initialise velocity from the first two detections.**
6. **The 640 x 480 round trip stays 0.363 px at crf 18,** or the PR explains the change. Any
   published value that moves re-baselines in the same PR, with its table.

## Pre-registration, committed 2026-09-24 before any detector or tracker change

Written after step 1's measurement (`core/fullscreen_video.py`, branch `lane-a/a10-video`,
commit `d2fc1fc`) and before any code that could be tuned. Its commit time on `main` is the
proof of order; every fix commit on the branch comes after it.

**The before, on A9's tracker, crf 23, the published scene (figure 8, haze, noise 10):**

| video | end-to-end FPS, median of 3 | detect and track FPS | worst of first 10 locked frames | absent frames locked / with a detection | worst error, 2 s after return |
|---|---:|---:|---:|---|---:|
| 640 x 480 | 54.27 | 67.98 | 6.12 px | | |
| 640 x 480, dropout | 51.75 | 64.46 | 6.12 px | 5 of 27 / 2 | 5.61 px |
| 1920 x 1080 | 10.03 | 10.68 | 37.80 px | | |
| 1920 x 1080, dropout | 10.26 | 10.93 | 37.80 px | 5 of 27 / 5 | 177.48 px |
| 2000 x 2000 | **5.40** | 5.62 | **39.38 px** | | |
| 2000 x 2000, dropout | 5.39 | 5.61 | 39.38 px | 5 of 27 / 6 | **785.59 px** |

i7-1360P, three passes per video within 1.8% of each other. CPU was 21.6% when this run
started, over the 20% bar set below for every later timing run; the before and after
timing in the PR both come from runs that meet it. The audit's 5.44 FPS at 2000 x 2000 is
reproduced within 1%.

**Diagnosis, from a frame-by-frame trace of the 2000 x 2000 dropout (committed with the
PR):** the lock drops after the 5-frame coast, but the track state is kept. The full-frame
search then finds noise peaks at SNR 6.1 to 6.6, just over the 5.0 floor, and the unlocked
track takes them in with no gate, so its velocity reaches thousands of px/s. When the beacon
returns the track confirms on it in 3 frames while keeping that velocity, runs off, and the
error reaches 785.6 px before the lock drops; the A9 re-initialisation rule repairs it 15
frames later. **The audit's form, a lock held on noise for 23 of 30 absent frames, is not
reproduced on these videos:** only the designed coast is locked. Noise peaks above the floor
grow with frame size (2, 5 and 6 absent frames with a detection), as the largest of N
Gaussian samples does.

**Sets.** Tuning: the seed-7 videos above, all six. Report: seeds 11 to 15 at 2000 x 2000,
with and without the dropout (10 videos), generated once and run once, after every setting
below is frozen. Guards, run on every candidate: the 12-scenario grid (`verify.py`), random
motion report seeds 10 to 19 (must stay 10 of 10), and the 640 x 480 round trip at crf 18
(must stay 0.363 px, or the PR explains the change).

**Void rule for every timing number.** A pass is void if total CPU before it exceeds 20% or
its three passes spread by more than 25% of their median; void runs are repeated, never
averaged in. The ceiling is the decode alone (7.1 ms per frame at 2000 x 2000 in step 1, so
about 140 FPS): 20 FPS is not decode-bound, and a candidate cannot claim more than that.

| # | hypothesis | the change, measured alone first | prediction (recorded before running) | bar on the report set |
|---|---|---|---|---|
| S1 | full-frame background statistics dominate the frame cost | median and MAD from a decimated frame (every 4th pixel each way) | under 1.5x on its own | |
| S2 | once locked, full-frame smoothing and peak search are wasted | smoothing and peak search only inside the region of interest | the largest single gain, 3x or more, since most frames are locked | |
| S3 | the cold search costs most on the frames it runs | cold search on a 4 x 4 block-averaged frame, refined at full resolution | small in the median, large on acquisition frames | |
| S | all three together | | | **median end-to-end FPS of 20 or more at 2000 x 2000**, with and without the dropout |
| L1 | a fixed SNR floor of 5 sits below the noise maximum of a large frame | the floor rises with the pixel count searched (the expected maximum of that many noise samples plus a margin), unchanged at 640 x 480 | absent frames with a detection fall to 0 at every size | **0 absent frames with an accepted detection** |
| L2 | an unlocked track takes in any detection, however far, and its velocity absorbs the jump | a tentative track gates its measurements like a locked one; a detection outside the gate restarts the track there instead of pulling it | the worst error in the 2 s after return falls under 10 px | **every locked frame in the 2 s after return within 10 px; at most 5 absent frames locked (the designed coast)** |
| V | the divergence after acquisition is the zero initial velocity | velocity from the first two detections in `Tracker.start()` | worst of the first ten locked frames under 10 px at every size; baseline clear circular max 2.70 px to under 1 px (a probe gave 0.274) | **first-ten-frames worst under 10 px at 2000 x 2000** |

**Trivial alternatives each fix must beat.** For L1 and L2: `COAST_FRAMES = 0`, unlock on
the first miss, and a track discarded as soon as its lock drops; both are run and reported,
L1 with L2 must meet their bars at lower grid loss than that
alternative; if it meets the same bars at equal or lower loss, it is the better fix and the PR
says so. For S: none can be cheaper
than dropping processing frames, which is not allowed; the display may skip, the tracker may
not.

**Also decided now, per the brief.** A frame is `measured` only with an accepted detection;
the per-frame export gains a `measured` column beside `locked`. Target loss keeps its published
definition (coasting frames count as locked) for continuity, and the measured fraction is
reported beside it.

**Counting.** Every configuration run on the tuning set counts as a trial and the PR states the
number. A setting changed after the report set has been run voids that report and needs a new
report set.

**Predictions I expect to be wrong, stated so they can be checked:** that S1 alone gives under
1.5x, and that L1 and L2 cost the grid nothing measurable. The PR says which were wrong.

## Verification checks the PR must show

- The throughput table before and after at all three resolutions.
- The dropout case before and after: frames reported locked with no beacon, and the error
  after the beacon returns.
- `verify.py` PASS.

## Then, in the same session

1. Mark TASK-A10 **DONE**. That unblocks `TASK-B6` step 4's lock-with-a-measurement item.
2. Add to `TASK-B6.md`: the `measured` field, what the GUI shows for coasting, and the
   2000 x 2000 target for part 4's executable measurement.
3. Append to `TASK-C10.md` part 3: the throughput and dropout tables.

## Chain

Next: `tasks/TASK-A14.md`.
