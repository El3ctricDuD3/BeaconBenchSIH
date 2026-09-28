# TASK-A26: the video after the forced dropout (challenge C4)

Lane A. Written by lane A on Mon 28 Sept, 22:15 IST. Due: PR by Tue 29 Sept 14:00; no experiment
after Tue 20:00.

## The problem (re-check each number)
On the 2000 x 2000 report videos (C:\Users\toshn\sih-2026\a10-videos-report\, seeds 11 to 15,
with and without a 0.9 s dropout), the tracker reports lock on 5, 5, 5, 11 and 5 of the 27 blackout
frames where no beacon is present (baseline/fullscreen_video.json, "absent locked"), follows noise,
and after the beacon returns the worst error reaches 690.1, 101.94, 772.38, 862.33 and 131.72 px
(the 2 s after reappearance). Slide 4 quotes this range. Judges score supplied videos at 30% of the
finale marks.

## What exists
- A20 (lane-a/a20-lock-integrity, PR pending or merged): core/lock_integrity.py computes a per-frame
  "suspect lock" flag from signals the loop already has, without changing tracking. Use it.
- A25 (PR #86, switches off): two tracker changes; its velocity-from-two-detections start hurt the
  compound worst case (3.88 to 10.28 px). Do not repeat it.
- TASK-A10's parked history: an ungated tentative-track gate (L2) took the worst case's loss from
  13.5% to 96.17%. Gate every change narrowly.

## The task
Make the camera stop following a suspect lock during a blackout, so it does not slew away and the
beacon is still in view when it returns. Candidates (pre-register one or two, each behind a switch,
default off until its bar is met): (a) on a suspect-lock frame the controller holds its last
commanded rate instead of chasing the measurement; (b) a suspect lock that lasts K frames is
declared lost, triggering the normal re-search. Tuning data: the tuning videos in
C:\Users\toshn\sih-2026\a10-videos\ and simulated tuning seeds. Held-out: the 10 report videos and
core/hard_conditions.py --seeds report (161 cells), run once.

## Pre-registration first (tasks/TASK-A26-prereg.md or a section here, its own commit before any
held-out run): the switch, the tuning rule, predictions with numbers, and the bars:
1. The worst error in the 2 s after reappearance falls on at least 4 of the 5 dropout report videos.
2. Absent-locked frames do not rise on any report video.
3. No held-out cell that holds today fails; the 12-scenario grid has no regression in any row
   (`python core/hard_conditions.py --grid`), and "no measured value moved" holds with the switch off.
A change that misses its bar stays off and is reported as work in progress.

## Evidence in the PR
Before and after per report video; the grid and held-out comparisons; trials counted; every
published number that moves (old to new, file:line) for Krishna's deck.

## Rules for whoever runs this task (a Claude, Codex, Antigravity or Gemini agent, or a person)

- Read CLAUDE.md (same as AGENTS.md) first: lanes, the branch, `python verify.py --lane a`
  (or b) must print RESULT: PASS, never push main, never change a measured number to pass a check.
- Commits carry no Co-Authored-By line and no line naming an AI tool; the PR description has no
  "Generated with" line. No em-dashes. Times come from the clock, never estimated.
- No new runtime dependency: NumPy, Pillow, av and tkinter only. No network calls in shipped code.
- Presentation rule (Nilay, Mon 28 Sept): judge-facing text leads with strengths and describes a
  limit as work in progress with its exact number, never as a failure. PRs and task files still
  state plainly whether a pre-registered bar was met.
- If docs/submission/FREEZE-TABLE.md cites a line you move, re-point that row; run
  `python docs/submission/check_freeze.py`.
- Open a PR against main and stop; lane A reviews and merges. Post progress on the team page's
  thread: issue #58 (lane B) or #59 (lane C), or tell Nilay. The team page: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6
