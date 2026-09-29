# TASK-A29: a user-defined motion path (challenge C19)

Owner: Krishna (assigned by lane A on Tue 29 Sept, about 02:00 IST, at Nilay's call). PR by Tue 29 Sept
13:00 IST. Any agent can run it: "Do TASK-A29". The team page is the plan of record:
https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6

## Why
ISRO's parameter table lists target motion as "Optional: Spiral, Sinusoidal, User-defined". We support
the first two only. The third closes a "partly" row in docs/submission/TRACEABILITY.md (row 2.8, once
#85 merges) and completes the user-defined motion option in the requirements table.

## The task
1. Branch `lane-a/a29-user-path` from the latest `origin/main`. The `lane-a/` prefix lets CI's lane
   check accept changes in `core/` and `gui/`.
2. Scenario files accept `target_motion: "path"` with either:
   - `path_file`: a CSV with columns `t_s, x_px, y_px` on the 2000 x 2000 screen; or
   - `path_waypoints`: inline, `[[t_s, x_px, y_px], ...]`.

   Positions are linearly interpolated between waypoints and clamped to the screen. After the last
   waypoint the target holds its last position; write that in the docstring. The first waypoint
   must be at `t_s = 0` and the times must increase, so there is no time before the first
   waypoint; the loader rejects any other file with a clear error message. See how
   `core/scenario_io.py` and `core/fsoc_spike.py` handle "spiral" and "sinusoidal". Never read a
   file over 1,000 lines whole: grep it and read slices.
3. An example: `scenarios/user-path-example.csv` (at least 6 waypoints across the screen) and a
   scenario JSON that uses it.
4. The window: one "Load path..." control in the scenario panel that picks such a CSV and runs it.
   Keep every existing control unchanged and the GUI change small. Shivam (B12, B15) and the 3D view
   (B14, `lane-b/b14-3d-view`) also touch `gui/`; lane A merges them in order.
5. Tests:
   - interpolation at, between and after waypoints;
   - a bad file gives a clear error message, including a first waypoint not at `t_s = 0` and
     times that do not increase;
   - the example runs and its five-target result is reported. Do not tune anything to make it pass.

## Done when
- `python verify.py --lane a --base origin/main` prints RESULT: PASS with no measured value moved:
  every existing scenario stays bit-identical.
- `python -m unittest gui.test_gui gui.test_session gui.test_video` passes.
- `python docs/submission/check_freeze.py` prints RESULT: PASS.

Then open a PR titled "TASK-A29: a user-defined motion path (ISRO's third optional motion)", listing
those result lines and the example's five-target result.

## Rules
- The repo's CLAUDE.md (same as AGENTS.md) is the protocol.
- Never push main; never merge; never force-push; never use `git stash`.
- No new runtime dependency (NumPy, Pillow, av, tkinter only) and no network calls in shipped code.
- Commit messages carry no Co-Authored-By line and no line naming an AI tool; the PR description
  has no "Generated with" line. No em-dashes.
- Never change a measured number to pass a check.
- The mission pass (#93) also edits `core/scenario_io.py`: whichever merges second takes the other
  in with `git merge origin/main`.
- Post progress on #59.
