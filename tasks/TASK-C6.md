# TASK-C6: put the wide-field acquisition result into the report

Lane C. Unblocked: TASK-A4 merged.

## Why this exists

TASK-C5 corrected the acquisition section properly, and you wrote the wide-field search in as
the second half of the answer. TASK-A4 merged minutes after you opened that pull request, so
the numbers now exist and the report should carry them rather than describing the idea as
future work.

This is a small, targeted edit. Do not rewrite the section.

## What changed

Searching at a wider field than the tracking field. The annexure lists **Camera FOV as
"User-defined"** with 4 x 3 degrees only the default, so this is permitted outright. At a
12.5 degree search field the entire 12.5 x 12.5 degree screen is one frame, and acquisition
stops being a search and becomes a detection. The system then narrows to the 4 degree
tracking field.

**The reported time is the lock in the 4 degree tracking configuration, after handover.** A
detection at the wide field that cannot be reproduced once narrowed is not an acquisition,
because handover to fine pointing is the entire purpose of the coarse stage. Say this in the
report; it is the difference between a real number and a flattering one.

Measured over **120 seeded spawns per cell**, from `baseline/wide_fov_acquisition.json`:

| search field | sky fraction | background | usable contrast SNR | within 2 s | median |
|---|---|---|---|---|---|
| 4.0 deg (control) | 0.0 / 0.5 / 1.0 | 18 | 35.0 | 42.5% | 2.600 s |
| 8.0 deg | 0.0 | 18 | 39.5 | 60.8% | 1.533 s |
| 8.0 deg | 0.5 | 45 | 35.0 | 60.8% | 1.533 s |
| 8.0 deg | 1.0 | 72 | 30.5 | 60.8% | 1.533 s |
| **12.5 deg** | 0.0 | 18 | 39.5 | **89.2%** | **0.167 s** |
| **12.5 deg** | 0.5 | 97 | 26.4 | **89.2%** | **0.167 s** |
| **12.5 deg** | 1.0 | 176 | **13.2** | **89.2%** | **0.167 s** |

The three stages together:

| stage | within 2 s | median |
|---|---|---|
| original, 5 deg/s, single field | 29.8% | 3.750 s |
| TASK-A1, 10 deg/s, single field | 49.4% | 2.033 s |
| **TASK-A4, 12.5 deg search then handover** | **89.2%** | **0.167 s** |

## The part that is worth a paragraph of its own

`sky_fraction` splits the spike's 18-count background pedestal between sky, which scales with
pixel solid angle when the field widens, and dark plus read noise, which does not. Nothing in
the code states that split, and inventing it would have been the least defensible number in
the package. So it was swept from 0 to 1 instead of assumed.

**It proved inert.** Every cell at a given field is identical across the whole range. The
cost is real and visible in the radiometry: an all-sky pedestal at 12.5 degrees drives the
background to 176 counts, leaving 79 counts of headroom below saturation and cutting usable
contrast from 39.5 SNR to **13.2**. Acquisition does not care, because the detector's SNR
floor is 5.0. The margin shrinks threefold and the conclusion survives its own worst case.

That is worth writing up as method, not just as a result. An evaluator asking "what did you
assume about the sky background" should get "nothing, we swept it and it did not matter",
which is a stronger answer than any single assumed value.

Note also that the reported SNR is **usable contrast after saturation clipping**, not peak
over noise. At the all-sky 12.5 degree cell those differ by a factor of three, and peak over
noise would have overstated detectability.

## Definition of done

- The acquisition section carries the 89.2% result alongside the 29.8% and 49.4% stages, so
  the progression is visible rather than only the endpoint.
- It states that the time is measured **after handover, in the tracking configuration**.
- The sky-fraction sweep is described as method: swept, not assumed, and inert.
- **It still says 89.2% does not meet the 2 second target for every spawn.** Roughly one in
  nine misses. The deliverable table entry that currently reads "not supported, improving"
  should become something accurate for 89.2%, not "supported".
- Provenance rows point at `baseline/wide_fov_acquisition.json` and
  `core/wide_fov_acquisition.py`.
- Page count stays inside 10 to 15.

## Verification checks the pull request must show

1. `python verify.py --lane c` ending in `RESULT: PASS`.
2. `python docs/page_count.py`, inside 10 to 15.
3. `python docs/check_provenance.py` PASS.
4. The rewritten deliverable-table row pasted into the PR, so the reviewer can check it was
   not upgraded to a pass.

## You own

`reporting/`, `docs/`.

## Notes

One caveat to carry, from the A4 task file: the 4.0 degree control row reads 42.5% here
against TASK-A1's 49.4% on 500 seeds. Different sample size, and the two-stage runner
re-initialises the tracker at handover even when both fields are 4 degrees. It is a
consistency check, not a reproduction, and should not be presented as one.
