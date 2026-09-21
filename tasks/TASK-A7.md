# TASK-A7: square targets, and the two optional motions

Lane A. Blocked by TASK-A6, which makes shape and motion loadable rather than hardcoded.
About 3 hours for both parts.

## Part 1: target shape. The annexure's default is a square and we do not draw one.

Parameter table row 9: **"Target Shape: User-defined. Remarks: Default Square."** Row 10:
**"Target Size: 5-20 x 5-20 pixels (user-defined). Default 10 x 10."**

We render a sub-pixel Gaussian, always. That is the physically correct model for a point
source at this sensor scale and the report defends it properly, so **the Gaussian stays the
default we use for our own results.** But "user-defined with a square default" is a listed
parameter under a band that scores *"implementation of all mandatory functions"*, and a judge
working down the parameter table will look for it.

### Definition of done, part 1

- Target shape is a parameter with at least `gaussian` and `square`.
- Square means a uniform-intensity square of the specified pixel size, anti-aliased at the
  edges so a sub-pixel position still moves the centroid. A hard-edged square that snaps to
  integer pixels would make centroiding look artificially bad and would not be a fair test of
  the tracker.
- Target size honours the full 5 to 20 px range for both shapes.
- **Run the eleven with square targets and report what it costs.** A uniform square has a
  different centroid response to noise than a Gaussian, and the number may be worse. That is
  a result, not a problem, and it belongs in the report.
- The eleven with Gaussian targets stay byte-identical. This is additive.

## Part 2: spiral and sinusoidal motion

Row 12: **"Motion: Selectable, at least four: Straight Line, Circular, Figure of 8, Random.
Optional: Spiral, Sinusoidal, User-defined."**

We have exactly the four mandatory ones. The other three are explicitly optional, so this is
upside rather than a deduction, and it is an hour's work once A6 makes motion loadable.

### Definition of done, part 2

- `spiral` and `sinusoidal` implemented alongside the existing four, staying inside the same
  angular bounds so they are comparable with the rest.
- `user-defined` satisfied by A6's scenario file being able to express them, rather than by a
  separate mechanism.
- One run of each, reported. If the tracker struggles on a spiral, say so.

## Verification checks the pull request must show

1. `python verify.py --lane a` ending in `RESULT: PASS`, **no measured value moved**.
2. The eleven re-run with square targets, as a table beside the Gaussian numbers, whatever
   the difference is.
3. One run each of spiral and sinusoidal with their measured error.
4. A rendered frame of a square target at 5 px and at 20 px, to show the anti-aliasing is
   real and the size range works.

## You own

`core/`, `baseline/`.

## Notes

Do not switch our headline results to square targets. The Gaussian is the defensible physical
model and the report argues for it; square exists because the parameter table lists it and an
evaluator may ask for it. Both, measured, with the Gaussian as ours.
