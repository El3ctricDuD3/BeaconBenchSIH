# TASK-B14: a 3D mission view (challenge C3)

Lane B (gui/). Written by lane A on Mon 28 Sept, 22:15 IST. Due: Tue 29 Sept 15:00 (the exe is
rebuilt then for the 17:00 recording). Any agent can run it: "Do TASK-B14".

## Why
37 public rivals show a 3D scene (three.js or Unity). Judges see our window and the video first.
A small 3D view of the link geometry gives the same first impression while staying inside our
dependency rule.

## The task
Add a panel or tab to the window that draws, with NumPy (perspective projection) and Pillow only:
the ground terminal and its camera, the camera's 4 x 3 degree field as a cone, the target terminal
(a satellite on its pass, or the beacon on the annexure screen), the line of sight, and a trail of
where the beacon has been. It updates with the running scenario (a few frames per second is
enough; it must not slow the tracking loop: measure the loop's rate with the view on and off and
report it). If TASK-A27's mission pass exists, show the pass geometry; if not, show a demonstration
pass with an honest caption ("illustrative geometry"). Also export a short PNG sequence for the
video. Keep the window's existing controls and readouts unchanged; `python -m unittest gui.test_gui
gui.test_session gui.test_video` must pass, with a test for the view.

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
