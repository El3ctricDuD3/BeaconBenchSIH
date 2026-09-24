# TASK-A10: a supplied video at full screen, and the tracker's false locks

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
