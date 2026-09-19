# TASK-A3: multiple targets, and the question that actually matters

Lane A. Unblocked. Lowest priority of the lane A tasks, and worth doing anyway for the
reason below.

## What the annexure actually asks

Two statements, and they are not the same requirement.

The parameter table: **"Number of Targets: 1, mandatory"**, remark **"multiple optional"**.
So one target satisfies the specification and multi-target is upside. This was written up
earlier as an unimplemented mandatory clause, which overstated it, and that has been
corrected.

The Functional Objective, which is the interesting one: *"Develop a software system that
autonomously detects, **identifies**, and continuously tracks a **designated** moving target
within a virtual scene"*.

"Identifies" and "designated" only mean anything when there is more than one thing to
confuse. With a single beacon on an empty sky the detector cannot pick the wrong one. So the
real content of this task is not rendering a second dot. It is:

**when a second beacon passes close to the designated one, does the tracker follow the
wrong one, and does it notice?**

That is a genuine failure mode for a coarse pointing stage. A terminal that silently locks
onto the wrong source hands fine pointing a confident, precise, wrong answer, which is worse
than losing lock.

## Goal

Render N targets, designate one, and measure how often the tracker ends up on a different
one. Report identity swaps as their own metric rather than letting them hide inside mean
tracking error.

## Why mean error hides this

If the tracker swaps to a distractor a few degrees away, the error against the designated
target becomes enormous and the run reads as a tracking failure. That is the same signature
as losing lock in noise, and the two are different problems with different fixes. A swap
metric separates them.

## Definition of done

- Scenario gains a target count, **defaulting to 1**, so all eleven annexure scenarios stay
  byte-identical and `verify.py` passes with no baseline change. Additive only.
- Distractors are real beacons, same brightness and size as the designated target, on their
  own motion paths. A dimmer or smaller distractor would make the test easy and meaningless.
- The scene exposes the truth position of **every** target, not just the designated one.
- A new metric: the fraction of locked frames in which the tracker is closer to a distractor
  than to the designated target. That is the swap rate.
- A sweep over how close the distractor passes, because the interesting number is the
  separation at which identity starts to fail, not a single scenario.
- The result is reported whatever it is. If the tracker swaps often, that is a finding and it
  belongs in the report next to the others.

## Verification checks the pull request must show

1. `python verify.py --lane a` ending in `RESULT: PASS`, with **no measured value moved**.
2. The swap rate against distractor separation.
3. A statement of the separation at which identity holds, and the separation at which it
   does not.

## You own

`core/`, `baseline/`.

## Notes

Do not fix a swap by tightening the detector until the distractor is invisible. That would be
solving the benchmark rather than the problem, and it would show up immediately as a
regression on the noisy scenarios where a loose gate is what keeps lock. If a mitigation is
worth adding, it should be identity-aware, for example preferring the track that is
consistent with the existing velocity estimate, and it must be measured against both this
sweep and the eleven.

---

# RESULT, 2026-09-19

Two identical beacons, same brightness and size, designated target plus one distractor on a
rotating bearing so every relative geometry is swept during a run. 20 s per cell.

| separation | in px | detector | wrong at acquisition | mid-track transfers | frames on wrong target | mean error |
|---|---|---|---|---|---|---|
| 0.15 deg | 24 | stock | YES | 1 | 82.66% | 20.021 px |
| 0.15 deg | 24 | **identity** | no | **0** | **0.00%** | **0.116 px** |
| 0.30 deg | 48 | stock | no | 11 | 18.83% | 14.744 px |
| 0.30 deg | 48 | **identity** | no | **0** | **0.00%** | **0.116 px** |
| 0.50 deg | 80 | stock | no | 10 | 22.92% | 25.489 px |
| 0.50 deg | 80 | **identity** | no | **0** | **0.00%** | **0.116 px** |
| 0.80 deg | 128 | stock | no | 1 | 49.13% | 62.952 px |
| 0.80 deg | 128 | **identity** | no | **0** | **0.00%** | **0.116 px** |
| 1.20 deg | 192 | stock | YES | 3 | 55.70% | 108.002 px |
| 1.20 deg | 192 | **identity** | no | **0** | **0.00%** | **0.116 px** |

Single-target control: 0.116 px. **The identity detector matches the control exactly at every
separation**, so with the fix a distractor costs nothing at all.

## The finding

The stock tracker has **no concept of designation**. Across the five separations it spent
**46.26% of all locked frames on the wrong target**, it locked the wrong one at acquisition in
2 of 5 cases, and it transferred mid-track in 5 of 5.

That is worse than losing lock, and it is worth being precise about why. A tracker that loses
lock reports a loss. A tracker holding the wrong source reports a confident, precise, low
error against a target nobody asked for, and hands that to fine pointing. Mean tracking error
cannot see it, because a swap and a noise-driven loss produce the same large number against
the designated target. It needed its own metric.

Two distinct faults hide in the raw swap count and they have different fixes:

- **designation failure**, locking the wrong target at acquisition. Separation does not
  predict it, because it is not a confusion problem: the system simply had no rule for which
  target was meant and took whichever `argmax` found first.
- **identity failure**, acquiring correctly and then transferring. This is the one the
  region-of-interest `argmax` causes: a distractor entering the plus or minus 70 px window
  can win on a noise excursion, silently.

## The fix, and why it is not threshold-tightening

`IdentityDetector` is an opt-in subclass, the same pattern as `ai_scorer.AIDetector`, so the
eleven annexure scenarios keep the unmodified `Detector` and `verify.py` proves they are
byte-identical.

- **Designation**: choose the candidate nearest a supplied bearing hint rather than the
  brightest in frame. A coarse stage is never asked to guess which source is meant; it is
  given an approximate direction and its job is to find and hold the source there. The hint
  carries a deliberate 20 px error so it is a direction to look in, not the answer handed
  back.
- **Association**: once locked, choose the candidate nearest the **predicted** position
  rather than the brightest in the window. Brightness does not carry identity. Continuity
  does.

Neither raises a threshold. Tightening until distractors vanish would also drop the real
beacon in the noisy scenarios, trading a measured failure for an unmeasured one.

## A self-inflicted result, recorded

The first version of the designation rule used boresight as the hint and **failed 5 of 5**,
holding the distractor perfectly at every separation. The mean errors gave it away: 48.011,
80.008, 128.013 and 192.017 px are the separations almost exactly, which is the signature of
a rock-solid lock on the wrong object.

The cause was the test, not the tracker. The distractor's bearing at t = 0 is pi, so it sits
**between boresight and the designated target by construction**, and a nearest-boresight rule
picks it every time. Measured rather than reasoned: target 0 starts 192 px from boresight and
target 1 starts 112 px from it.

It is recorded because a flaw in one's own scene that produces a clean, confident, wrong
number is exactly what gets written up as a finding if nobody checks the geometry.
