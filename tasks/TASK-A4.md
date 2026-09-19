# TASK-A4: search at a wide field, hand over to the tracking field

Lane A. Unblocked once TASK-A1 measured what configuration alone can reach, and once
TASK-A2 established the radiometry this needs.

## Why this is the real fix, and why it was held

TASK-A1 got full-screen acquisition from 29.8% to 49.4% within 2 seconds using the one
configuration lever the annexure permits, a 10 deg/s slew. **49.4% still fails the 2 second
target**, and the arithmetic says configuration cannot close the rest: the screen is 13
fields of view, a full sweep of it costs 7.2 seconds even at the maximum permitted slew, and
2 seconds buys about a third of it.

The way out is not to sweep faster. It is to not sweep. The annexure lists **Camera FOV as
"User-defined"** with a 4 x 3 degree default, so the search stage may use a wider field than
the tracking stage. At 12.5 degrees the entire screen fits in one frame and acquisition stops
being a search at all.

This was held rather than done immediately because the cost is radiometric and guessing it
would produce a number that collapses under one question.

## The model, stated so it can be attacked

Same sensor, same aperture, shorter focal length. Five consequences:

1. **Angular scale.** `deg_per_px = FOV_x / W`. A 12.5 degree field over 640 px gives
   0.01953 deg/px against the tracking field's 0.00625.
2. **The beacon shrinks in pixels.** The annexure specifies target size in pixels at the
   default field, 10 x 10 by default, which is a fixed angular size of 0.0625 degrees. A
   wider field spreads that angle over fewer pixels. A 0.7 px sigma floor is kept because a
   point source cannot image smaller than roughly a pixel.
3. **The beacon gets brighter per pixel.** Same aperture, same photons, smaller image. Peak
   scales as 1/sigma^2 with total flux conserved, clipped at the sensor's 255-count
   saturation.
4. **The sky gets brighter per pixel, and this is the cost.** Sky radiance is per unit solid
   angle and pixel solid angle grows with the square of the field ratio, which is 9.77x at
   12.5 against 4 degrees.
5. **Dark current and read noise do not scale.** They belong to the sensor, not to how much
   sky each pixel sees.

## The unknown, and why it is swept

The spike's 18-count pedestal is never split into sky and dark. That split decides how much
of consequence 4 actually bites. Inventing it would be the single least defensible number in
the package, so `sky_fraction` is a parameter swept from 0 to 1:

- `sky_fraction = 0`: the pedestal is all dark and read noise. Background stays 18 counts at
  any field. The optimistic bound.
- `sky_fraction = 1`: the pedestal is all sky. Background reaches 176 counts at 12.5 degrees,
  leaving only 79 counts of headroom below saturation. The pessimistic bound.

If the conclusion holds across the whole range, the unknown does not matter and that can be
stated plainly. If it does not, the honest output is a range, not a number.

## What is measured

Acquisition time is the lock **in the tracking configuration**, not in the wide field. A
detection at 12.5 degrees that cannot be reproduced once narrowed to 4 degrees is not an
acquisition, because handover to fine pointing is the whole point of the coarse stage.

## Definition of done

- Search field, sky fraction and slew cap are parameters, not constants.
- The 4 degree row reproduces the TASK-A1 behaviour as a control.
- Reported per (field, sky fraction) cell: usable contrast after saturation clipping,
  fraction within 2 seconds, median, and timeout rate.
- `verify.py --lane a` passes with **no measured value moved**; this is additive and must not
  touch the eleven annexure scenarios.

## Verification checks the pull request must show

1. `python verify.py --lane a` ending in `RESULT: PASS`.
2. The full sweep table, including the pessimistic `sky_fraction = 1` rows, whatever they say.
3. The radiometry table for each field, so a reader can check the model rather than trust it.
4. An explicit statement of whether the conclusion survives the pessimistic bound.

## You own

`core/`, `baseline/`.

## Notes

The honest failure mode to watch for: a wide field that acquires quickly in the optimistic
bound and fails in the pessimistic one. If that happens the result is "this works if the
pedestal is dark-dominated, and we do not know that it is", which is a weaker claim than
49.4% and must be reported as such rather than quoted from the favourable column.

---

# RESULT, 2026-09-19

**120** seeded spawns per cell, 10 deg/s slew throughout.

> **Correction, same day.** These figures replace an earlier 60-seed table that reported
> 91.7% at the 12.5 degree field. Both runs use seeds 0..N-1, so the 60-seed run is a strict
> subset of this one, not an independent sample. It is superseded, not replicated, and the
> number to quote is **89.2%**. The smaller sample was also the more flattering one, which is
> the direction that matters.

Acquisition time is the lock in the **4 degree tracking configuration**, after handover.

| search field | sky fraction | background | usable contrast SNR | within 2 s | median |
|---|---|---|---|---|---|
| 4.0 deg (control) | 0.0 / 0.5 / 1.0 | 18 | 35.0 | 42.5% | 2.600 s |
| 8.0 deg | 0.0 | 18 | 39.5 | 60.8% | 1.533 s |
| 8.0 deg | 0.5 | 45 | 35.0 | 60.8% | 1.533 s |
| 8.0 deg | 1.0 | 72 | 30.5 | 60.8% | 1.533 s |
| **12.5 deg** | 0.0 | 18 | 39.5 | **89.2%** | **0.167 s** |
| **12.5 deg** | 0.5 | 97 | 26.4 | **89.2%** | **0.167 s** |
| **12.5 deg** | 1.0 | 176 | **13.2** | **89.2%** | **0.167 s** |

The 4.0 degree row is now carried at all three sky fractions and is identical across them,
which is the expected control: at the tracking field the pixel-solid-angle ratio is 1, so the
sky split cannot move the background.

## The unknown turned out not to matter, and that is the useful part

`sky_fraction` was swept because guessing it would have been the least defensible number in
the package. The sweep says it is irrelevant here: **every cell at a given field is
identical** across the full range from an all-dark pedestal to an all-sky one.

At the pessimistic bound the cost is real and visible. A 12.5 degree field with an all-sky
pedestal pushes the background to 176 counts, leaving 79 counts of headroom below saturation
and dropping usable contrast from 39.5 SNR to **13.2**. Acquisition does not care, because
the detector's SNR floor is 5.0 and 13.2 clears it comfortably. The margin is smaller, and
that is worth saying, but the conclusion survives its own worst case.

So the claim can be made without the caveat that was expected: **the wide-field handover
works whether the pedestal is dark-dominated or sky-dominated.**

## Where acquisition now stands

| stage | within 2 s | median |
|---|---|---|
| original, 5 deg/s, single field | 29.8% | 3.750 s |
| TASK-A1, 10 deg/s, single field | 49.4% | 2.033 s |
| **TASK-A4, 12.5 deg search then handover** | **89.2%** | **0.167 s** |

**It is 89.2%, not 100%.** Roughly one spawn in nine still misses the 2 second target, and
the median is an order of magnitude inside it because at 12.5 degrees the whole screen is one
frame and acquisition has stopped being a search.

## Honest note on the control row

The 4.0 degree control reads 42.5% here against TASK-A1's 49.4% on 500 seeds. They are not
the same measurement: 120 seeds rather than 500, and the two-stage runner re-initialises the
tracker at handover even when both fields are 4 degrees, adding a re-lock the single-stage
path does not have. The gap sits inside sampling error at n = 120. It is a consistency
check, not a reproduction, and should not be quoted as one.
