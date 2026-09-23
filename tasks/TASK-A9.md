# TASK-A9: random motion, a mandatory motion that fails at default settings

Lane A. Round 3, task 3 of 8. One to two days. **The measurement lands first and by Friday 25
September**, so lane C can quote it before the Saturday freeze; the fix follows.

## What is known, reproduced 2026-09-23

The annexure makes four motions mandatory: straight line, circular, figure of 8, random.
**Random fails in clear air at default noise**, which our published grid hides, because its
only random scenario is `random walk, lowlight` and reads as a low-light failure:

| seed | mean error | loss | saturation |
|---|---:|---:|---:|
| 0 | 26.25 px | 20.00% | 25.6% |
| 1 | 32.63 px | 23.67% | 37.3% |
| 2 | 33.88 px | 21.33% | 28.2% |

The audit found the same on 5 of 5 seeds: 26.2 to 37.3 px, 20.0 to 30.3% loss.

**What the generator does, measured over 600 frames of seed 1:** it clamps the beacon's
position at +/-1.6 x +/-1.1 deg but leaves its velocity running, so the beacon sits **pinned
at the clamp for 317 of 600 frames**, stopping dead whenever it arrives. Speed is median
1.49 deg/s, p95 4.30, max 6.59, and above the 5 deg/s slew cap on 18 of 599 frames.

## Hypotheses, stated before any tuning

| | hypothesis | the test that separates it |
|---|---|---|
| H1 | the generator's hard stops at the clamp, an instantaneous deceleration no real target makes, break a constant-acceleration filter | same seeds with velocity reflected (or a restoring force) at the bounds, tracker unchanged |
| H2 | the target sometimes outruns the gimbal | the annexure's permitted 10 deg/s slew cap, and a speed-capped walk |
| H3 | the filter's process noise, gate or coast length are wrong for a manoeuvring target | a grid over `q`, `gate_chi2`, `CONFIRM` and the coast length |
| H4 | the control loop drives the target out of view (the audit saw this on 11 frames of `random walk, lowlight`) | the controller disabled, estimation only |

## Definition of done

1. **Measurement first.** A study script and `baseline/random_motion.json`: random motion,
   clear air, default noise, seeds 0 to 19, every field `run()` reports. Commit it on its own,
   and tell lane C (below) the same day.
2. **Run the four tests.** Report each hypothesis as supported, refuted or mixed, with its
   numbers.
3. **Fix what the tests support, under two integrity rules:**
   - **Tune on seeds 0 to 9, report on seeds 10 to 19,** and say which is which.
   - **If the generator changes, the old one stays** as a named stress scenario ("random
     walk, hard stops") with its result published. A more physical generator is a legitimate
     correction; quietly deleting the hard case is not.
4. **Re-baseline in the same PR,** with a before-and-after table of every published value
   that moved, across all scenarios, not only the random ones.

## Verification checks the PR must show

- `verify.py` PASS after the re-baseline.
- The hypothesis table with results.
- Seeds 10 to 19 before and after, reported separately from the tuning seeds.

## Then, in the same session

1. After step 1 (measurement) merges, before the fix: mark TASK-A9 **MEASURED** on
   `TASKS.md` and append the 20-seed table to `TASK-C10.md` part 1 row 2. Lane C's chain
   waits on that status to correct the "low-light failure" attribution.
2. After the fix merges: mark TASK-A9 **DONE**.
3. After the fix: append the full before-and-after table to `TASK-C10.md` part 3.

## Chain

Next: `tasks/TASK-A10.md`.
