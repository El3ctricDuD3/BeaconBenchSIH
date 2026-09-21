# TASK-C9: the report and manual after the rubric gaps close

Lane C. Blocked by A5, A6, A7, B6 and C8 merging. This is the last lane C task.

## Why it is last, and why it is not small

Five tasks are about to change things the report asserts. Doing this before they land means
writing it twice.

**The report is at 15 pages against a 10 to 15 limit.** Zero margin. Everything below has to
fit by cutting something else, and caveats are the last thing to go. If it will not fit, say
so in the pull request rather than dropping a caveat silently.

## What changes

1. **The Benchmark Performance-2 number is replaced, not supplemented.** Our published
   0.36 px was measured on uncompressed arrays we generated. TASK-A5 measures the same path
   through a real `.mp4`. Compression costs accuracy; whatever the round-trip number is, it
   is the one that describes the finale, and it replaces the array figure. Say what changed
   and why, rather than swapping the digits.
2. **Say plainly that a supplied video has no ground truth.** The software emits a centroid
   track; ISRO compares it against values they hold. Our error figures on that path come from
   our own round trip, not from their files, and the report should not blur the two.
3. **The dependency claim is corrected.** "NumPy and Pillow only" does not survive a video
   decoder. What survives: no GPU, no cloud, no internet, no external dataset, no downloaded
   model. Correct every place it appears; do not widen it quietly.
4. **New capabilities get a line each**, not a section: scenario files, square targets,
   spiral and sinusoidal motion, per-frame centroid logging with RMSE.
5. **The square-target results** sit beside the Gaussian ones, with the Gaussian stated as
   ours and why.
6. **The user manual** covers opening a video, the disabled pointing controls on a recording,
   the scenario file format, and reading the per-frame log.

## Definition of done

- Every item above written, page count inside 10 to 15, provenance rows for every new number.
- The BP-2 section makes it impossible to read the array number as a video number.
- No caveat from the existing report dropped to make room. If something had to go, the pull
  request names it and says why it was the safest cut.

## Verification checks the pull request must show

1. `python verify.py --lane c` ending in `RESULT: PASS`.
2. `python docs/page_count.py`, inside 10 to 15.
3. `python docs/check_provenance.py` PASS.
4. The rewritten BP-2 paragraph pasted in full.
5. A list of what was cut to make room, if anything.

## You own

`reporting/`, `docs/`.
