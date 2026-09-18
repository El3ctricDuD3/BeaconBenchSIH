# TASK-B2: live statistics panel and detection overlay

Lane B. Blocked by TASK-B1.

## Goal

The window from B1 gains the real-time statistics the problem statement requires, and marks
on the video where the tracker thinks the beacon is.

## Why it matters

The annexure lists this as a thing the software "shall be able to" do, in these words:
"Display tracking performance and statistics in real-time". It sits inside Functional
Verification, 20% of the total.

## Definition of done

- A panel updates every frame with: current FPS, elapsed simulation time, acquisition time
  once acquired, current tracking error in pixels, running mean tracking error, maximum
  tracking error so far, and lock state shown as searching, locked, or lost.
- The detected beacon position is drawn on the camera view, visibly distinct from the beacon
  itself, so a viewer can see the tracker agreeing or disagreeing with the truth.
- Numbers are labelled with units. `12.4 px`, not `12.4`.
- Closing mid-run still exits cleanly.
- The headless path is untouched.

## Verification checks the pull request must show

1. `python verify.py --lane b` ending in `RESULT: PASS`.
2. A screen recording or GIF of at least 10 seconds showing the statistics changing and the
   overlay following the beacon.
3. A screenshot from the `salt&pepper 10%` scenario specifically, where the tracker is known
   to struggle at 11.68 px mean error. The overlay should visibly disagree with the beacon
   sometimes. That is correct behaviour and worth showing.
4. Measured FPS with the panel active, as a number, on named hardware.

## You own

`gui/`, `packaging/`.

## Do not touch

`core/`, `reporting/`, `docs/`, `baseline/`.

## Notes

If rendering the overlay costs enough frames to drop below 20 FPS, say so with the number
rather than quietly reducing what is drawn. Throughput is one of ISRO's five scored targets.
