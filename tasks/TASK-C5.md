# TASK-C5: correct the acquisition section of the technical report

Lane C. Blocked by lane A's acquisition pull request being merged. Do not start before then.

## Why this exists

TASK-C3 is merged and the report is good, but three of its numbers are now known to be
wrong, and one of them is wrong in our favour in a way that would not survive a judge
re-running the code. This is not a rewrite. It is a correction with a short explanation.

## What was found, 2026-09-19

The published acquisition result said **169 of 500 spawns never acquired within 25 seconds**,
and the report repeats it in three places (the results table, the prose beneath it, and
provenance row CDF-3).

That 34% was a **defect in the search, not a property of it.** The tile grid generated 25
waypoints, of which 10 sat at plus or minus 6.800 degrees. The camera's pan and tilt travel
limit is plus or minus 6.250 degrees. The search advanced to its next waypoint only on
arriving within 0.05 degrees of the current one, so a waypoint outside the travel limit could
never be reached and the search stalled there for the rest of the run.

Isolated by changing exactly one thing in otherwise identical code, clamping the waypoints to
the travel limit, over 40 seeds:

| | timeouts | within 2 s |
|---|---|---|
| original waypoints, 10 of 25 unreachable | 13 of 40 | 16 of 40 |
| identical code, waypoints clamped | **0 of 40** | **16 of 40** |

Timeouts go to zero and the fast path is untouched, which is what makes this a cause rather
than a correlation.

**The second correction matters as much.** The 2026-09-02 median of 2.37 s, p90 of 5.10 s and
p95 of 5.63 s were computed **over acquired runs only**. They silently excluded the third of
runs that never finished, so they described the best two thirds and flattered the result. On
all 500 runs the honest baseline median is 3.75 s, not 2.37 s.

## The numbers that replace them

From `baseline/acquisition_cdf.json`, 500 seeded spawns, both arms paired on identical seeds:

| | baseline, 5 deg/s | improved, 10 deg/s + offset passes |
|---|---|---|
| acquired within 2 s | 29.8% | **49.4%** |
| median | 3.750 s | **2.033 s** |
| p90 | 12.603 s | **6.867 s** |
| p95 | 13.800 s | **7.267 s** |
| never acquired within 25 s | 0% | 0% |

Paired outcome: 429 of 500 spawns faster, 10 slower, 61 unchanged.

The improvement is one configuration change the annexure explicitly permits. Its parameter
table gives *Max Pan Speed* and *Max Tilt Speed* as **5 to 10 deg/s, user-defined**, with 5 as
the default, plus a half-tile grid offset on alternate passes.

## Definition of done

- Every appearance of the 169 timeouts is replaced, and the report **explains the defect
  rather than deleting the number quietly**. A reader of the earlier version must be able to
  see what changed and why.
- The median, p90 and p95 are the all-runs figures, and the report states in one sentence
  that the earlier ones were computed over acquired runs only.
- The acquisition row in the results table carries both arms.
- The report still says plainly that **49.4% within 2 s does not meet ISRO's 2 second
  target**. It is a large improvement on a number that still fails, and the section must not
  read as a pass.
- Provenance row CDF-3 and any sibling rows point at the regenerated
  `baseline/acquisition_cdf.json`.
- Page count stays inside 10 to 15.

## Verification checks the pull request must show

1. `python verify.py --lane c` ending in `RESULT: PASS`.
2. `python docs/page_count.py` output, inside 10 to 15.
3. `python docs/check_provenance.py` PASS.
4. The corrected paragraph pasted into the PR description, so the reviewer can read the
   explanation without opening the file.

## You own

`reporting/`, `docs/`.

## Notes

This is the second time reading a number carefully has changed what it means, after the
learned-scorer loss column in C3. Both were cases of a figure that was literally true and
materially misleading. That pattern is worth carrying into the rest of the report.
