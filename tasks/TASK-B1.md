# TASK-B1: a window that shows the beacon being tracked

Lane B. Blocked by nothing. This is the first task in the lane.

## Goal

One desktop window opens, shows the simulated camera view with the beacon visible, and
displays a live FPS number. Nothing else. No controls, no parameter panel, no packaging.

This is deliberately small. It is the surface every later lane B task attaches to, and a
merged small change is worth more than an unmerged large one.

## Why it matters

ISRO's Functional Verification band is 20% of the total and names the GUI. Right now the
software has no user interface at all, so this band currently scores nothing.

## Definition of done

- Running `python gui/main.py` from the repo root opens a window.
- The window renders the camera view from the running simulation, frame by frame, and the
  beacon is visible in it.
- A live FPS readout updates as it runs.
- Closing the window exits cleanly with no traceback.
- The headless path is untouched: `python core/fsoc_spike.py` still prints the same table.

## Verification checks the pull request must show

1. `python verify.py --lane b` output, ending in `RESULT: PASS`.
2. A screenshot of the window mid-run with the beacon visible and the FPS readout showing a
   non-zero number.
3. The measured GUI frame rate as a number, and the machine you measured it on. ISRO's
   target is 20 FPS or better. If yours is below that, state the number anyway; do not omit
   it. A known slow number is a task, a hidden one is a defect.
4. One sentence confirming the headless run is unchanged, which `verify.py` proves for you.

## You own

`gui/`, `packaging/`.

## Do not touch

`core/`, `reporting/`, `docs/`, `baseline/`. If you need something `core/` does not expose,
open an issue naming the exact function or value and work around it for now.

## Notes

Prefer `tkinter`. It ships with Python, needs no install, keeps the standalone executable
small, and `verify.py` already allows it. Choosing anything else means adding a runtime
dependency, which contradicts a claim on our deck, so raise it before doing it.

The simulation classes live in `core/fsoc_spike.py`. Import them, drive them a frame at a
time, and draw the resulting array. Do not copy the algorithm into `gui/`.
