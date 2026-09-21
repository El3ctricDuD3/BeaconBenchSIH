# TASK-C8: per-frame centroiding log, and the export ISRO actually compares against

Lane C. Unblocked. **Do this before anything else in lane C.** It is named in the scoring
criteria of two bands totalling 60% of the marks, and it is half a day.

## What the annexure says, verbatim

Benchmark Performance-1, criterion 2: **"Log of Centroiding error"**.

Benchmark Performance-2, criterion 1: **"Comparison of Centroiding error with predefined
error values"**.

## What we have, and why it does not satisfy either

`reporting/performance_log.py` emits per-run summaries: `mean_tracking_error_px`,
`max_tracking_error_px`, `p95_tracking_error_px`, lock retention, and the rest. Confirmed by
reading `baseline/performance_log.json`: **there is no per-frame series anywhere in it.**

A summary cannot be compared against predefined per-frame values. "Log of centroiding error"
means a log, one row per frame, not a mean.

## The part that is easy to miss, and it changes the design

**ISRO's supplied video has no ground truth in it.** Every error number we publish today is
computed against a truth our own simulator generated. On a supplied `.mp4` the software
**cannot compute its own error at all**. It can only emit where it thinks the beacon is,
frame by frame, and ISRO compares that against values they hold.

So there are two different outputs, not one:

- **Simulated runs (BP-1):** we know the truth, so log the centroid **and** the error.
- **Supplied video (BP-2):** we do not know the truth, so log the centroid and **leave error
  absent**, not zero and not blank. An error column filled with zeros on a video where we
  cannot know the answer is a false claim in a file an evaluator will open.

## Definition of done

**Part 1, the per-frame log.** One row per frame, emitted automatically alongside the
existing summary, never replacing it:

- frame index and timestamp in seconds
- centroid x and y in pixels, the measured position
- truth x and y in pixels, **only when a truth exists**, absent otherwise
- centroiding error in pixels, **only when a truth exists**, absent otherwise
- lock state, so a reader can tell a missing centroid from a lost lock
- SNR, so a low-confidence frame is visible as one

CSV alongside the JSON. An evaluator comparing against their own values will open it in a
spreadsheet, not parse JSON.

**Part 2, the BP-2 export.** A function that takes a run over an external frame source and
writes the centroid track in the same schema with the truth and error columns absent. It must
be callable on a run where `truth()` returns `None` for every frame, and must not crash,
fabricate, or silently substitute zeros.

**Part 3, RMSE.** BP-2 criterion 2 names **"RMSE"** explicitly, alongside acquisition,
re-acquisition, lock retention and FPS. We report mean, p95 and max but not RMSE. Add it to
the summary where a truth exists. It is one line and it is a named criterion.

## Verification checks the pull request must show

1. `python verify.py --lane c` ending in `RESULT: PASS`, with **no measured value moved**.
2. The first ten rows of a per-frame CSV from a simulated run, showing truth and error
   populated.
3. The first ten rows from a truth-free run, showing those columns **absent rather than
   zero**, and a sentence confirming nothing crashed.
4. The RMSE for one scenario, and confirmation it agrees with the mean and p95 already
   reported for that scenario (RMSE sits between mean and max; if it does not, something is
   wrong).

## You own

`reporting/`, `docs/`.

## Notes

`core/` will grow a real `.mp4` reader under TASK-A5. You do not need to wait for it: take
the truth-free path from any `FrameSource` whose `truth()` returns `None`, which
`ArrayFrameSource` already does when constructed without truths. Test against that.

Do not put the per-frame series inside the existing summary JSON as a giant array. A 600-row
array inside a summary file makes the summary unreadable, which is the file an evaluator
opens first. Separate file, referenced by name from the summary.
