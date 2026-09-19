# TASK-A1: make full-screen acquisition meet ISRO's 2 second target

Lane A. Unblocked 2026-09-19 (was held until 7 November; that hold was dropped when the
decision became to build to the best possible state now).

## Goal

Raise the fraction of random spawns acquired within 2 seconds from the measured 30%, and cut
the 34% that never acquire inside 25 seconds, without weakening any other number.

## Why this one first

It is the worst measured result in the package and it sits inside Benchmark Performance-1,
which is 30% of ISRO's marks. Baseline, measured 2026-09-02 over 500 seeded runs:

| quantity | measured | ISRO target |
|---|---|---|
| acquired within 2 s | **30%** (149 of 500) | 2 s |
| median | 2.37 s | |
| p90 / p95 | 5.10 s / 5.63 s | |
| never acquired within 25 s | **34%** (169 of 500) | |
| in-FOV spawns (53 runs) | 0.067 s median | |

Every other headline number already passes. This one does not, and it is the row a technical
juror goes to first.

## What is actually wrong, stated mechanically

The annexure's screen is 2000x2000 px, which at the spike's 0.00625 deg/px is 12.5 x 12.5
degrees. The sensor sees 4 x 3 degrees, so the screen is about 13 fields of view. The search
tiles it at 15% overlap, giving 20 waypoints, and slews between them at 5 deg/s. One full
sweep therefore costs roughly 16 seconds of travel, and 2 seconds buys about an eighth of the
screen. A uniformly random spawn is found early only by luck.

Two separate failures hide in that. **Speed**: the sweep is slower than it needs to be.
**Coverage**: the beacon drifts at 0.15 deg/s while the sweep runs, so a target can sit in a
region the raster has already passed and be missed on every subsequent identical pass. A
repeat of the same fixed pattern re-visits the same gaps forever, which is why 34% never
acquire rather than acquiring late.

## What to change

1. **Use the slew rate the annexure actually permits.** Its parameter table gives a pan/tilt
   rate up to 10 deg/s; the spike hard-codes 5. Doubling the cap roughly halves sweep time.
   This is a configuration change, not a trick, and the report must say the annexure permits
   it.
2. **Make the second pass cover the first pass's gaps.** Offset the tile grid by half a tile
   on alternate passes so a target sitting in a seam is not in the seam next time.
3. **Order the waypoints so consecutive tiles are adjacent.** A serpentine path spends its
   time looking, not travelling between distant tiles.

Do not change the detector, the tracker or the controller. If acquisition improves because
detection got looser, that is a different result and a worse one.

## Definition of done

- The search is parameterised, not hard-coded: slew cap, tile overlap, pattern and pass
  offset are arguments with the present behaviour as defaults.
- `acquisition_cdf.py` can run both the old and the new configuration and print them side by
  side over the same seeds, so the comparison is paired rather than two separate samples.
- 500 seeded runs for each configuration, the same seeds for both.
- The result is reported whatever it is. If the change does not help, that is the finding.

## Verification checks the pull request must show

1. `python verify.py --lane a` ending in `RESULT: PASS`.
2. The paired comparison table: fraction within 2 s, median, p90, p95 and timeout rate, for
   the baseline and the new configuration, on identical seeds.
3. Confirmation that the eleven scenario results are **unchanged**. The scenario grid must
   still read 7 of 11 with identical per-scenario values, because this task must not touch
   the tracking path. `verify.py` proves this.
4. If any committed baseline value moves, the pull request body carries a line beginning
   `BASELINE CHANGE:` naming which value moved and why. CI enforces this.

## You own

`core/`, `baseline/`.

## Notes

The bigger idea, acquiring at a wide field of view and handing over to the 4 x 3 tracking
field, is deliberately **not** in this task. It needs an argued sensor model, because pixel
solid angle grows with the square of the field ratio and the sky background per pixel grows
with it, while dark and read noise do not. Guessing that split would produce a number that
cannot be defended. Do the free, configuration-level wins first, measure them, and open that
as TASK-A4 with its noise model stated if it is still needed.

---

# RESULT, 2026-09-19

## The headline

| | baseline, 5 deg/s | improved, 10 deg/s + offset passes |
|---|---|---|
| acquired within 2 s | 29.8% | **49.4%** |
| median | 3.750 s | **2.033 s** |
| p90 | 12.603 s | **6.867 s** |
| p95 | 13.800 s | **7.267 s** |
| never acquired within 25 s | 0% | 0% |

500 seeded spawns, both arms on identical seeds. Paired: 429 faster, 10 slower, 61 unchanged.

**49.4% still does not meet ISRO's 2 second target.** This is a large improvement on a number
that continues to fail, and it must not be written up as a pass.

## What actually produced it, and what did not

Three of the four ideas in this task were wrong and are recorded here because they were
measured, not guessed.

**Serpentine ordering: rejected.** Total slew path over the 25 tiles is 72.2 degrees for the
existing expanding square, 86.7 for a row-major serpentine and 100.3 for a serpentine with
rows ordered centre-outward. The expanding square starts at boresight and grows outward, so it
never pays the long return leg a raster pays at the end of every row. On 40 held-out seeds
every serpentine variant scored at or below the baseline.

**Dwell (step and stare): rejected.** Holding still at each tile to accumulate confirmations
cost more than it bought, at both 8 and 16 frames.

**Slew rate: this is the whole win.** A full sweep costs 14.4 s at 5 deg/s and 7.2 s at
10 deg/s, and the annexure's parameter table gives Max Pan and Tilt Speed as 5 to 10 deg/s,
user-defined, with 5 as the default. The half-tile offset on alternate passes contributes the
rest.

## The defect this uncovered

The published 2026-09-02 figure of **169 of 500 spawns never acquiring within 25 s** was not a
property of the search. The grid generated 25 waypoints, 10 of them at plus or minus 6.800
degrees, against a pan and tilt travel limit of plus or minus 6.250 degrees. The search
advanced only on arriving within 0.05 degrees of its current waypoint, so an unreachable
waypoint stalled it permanently.

Isolated by changing exactly one thing in otherwise identical code, over 40 seeds:

| | timeouts | within 2 s |
|---|---|---|
| original waypoints, 10 of 25 unreachable | 13 of 40 | 16 of 40 |
| identical code, waypoints clamped to the travel limit | **0 of 40** | **16 of 40** |

Timeouts vanish and the fast path is untouched, which is what makes it a cause and not a
correlation.

**Second correction, and it cuts against us.** The 2026-09-02 median of 2.37 s, p90 of 5.10 s
and p95 of 5.63 s were computed over acquired runs only. They excluded the third of runs that
never finished, so they described the best two thirds. The honest baseline median over all
500 runs is 3.75 s, not 2.37 s. Anything quoting the old figures needs TASK-C5.
