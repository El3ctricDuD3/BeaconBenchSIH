# TASK-B4: standalone executable

Lane B. Blocked by TASK-B3.

## Goal

A person with no Python installed double-clicks one file and the application runs.

## Why it matters

"A standalone executable application implementing the complete virtual camera tracking
system" is the first of ISRO's five mandatory deliverables, quoted from the problem
statement.

## Definition of done

- A documented PyInstaller build in `packaging/` produces a single-file Windows executable.
- The executable opens the GUI, runs a scenario to completion, and writes its performance
  log, with no Python on the machine and no console error window.
- `packaging/README.md` states the exact build command, the resulting file size, and the
  Python version it was built with.
- The build is reproducible by someone else from that README alone.

## Verification checks the pull request must show

1. `python verify.py --lane b` ending in `RESULT: PASS`.
2. The exact `pyinstaller` command and the resulting executable size in MB.
3. Evidence the executable ran without Python present. If you do not have a clean machine,
   use a fresh virtual environment with only PyInstaller installed and say explicitly which
   of the two you did. Do not describe the weaker test as the stronger one.
4. A screenshot of the running executable.
5. Startup time from double-click to visible window, as a number.

## You own

`gui/`, `packaging/`.

## Do not touch

`core/`, `reporting/`, `docs/`, `baseline/`.

## Notes

PyInstaller is a build-time tool, not a runtime dependency, so it does not conflict with the
"NumPy and Pillow only" claim. Do not commit `dist/` or `build/`; they are already ignored.
