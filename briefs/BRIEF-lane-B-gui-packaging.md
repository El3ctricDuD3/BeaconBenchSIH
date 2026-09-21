# Lane B brief: real-time GUI and standalone executable

Forward this whole file. It is self-contained. You do not need the strategy repo or any
prior conversation to execute it.

## Context you need, and nothing more

We are building a software testbed for ISRO's SIH 2026 problem statement 26169: a virtual
camera that automatically finds and tracks a moving optical beacon in a simulated scene,
under injected disturbances. The tracking algorithm already works and is measured. It has no
user interface at all, and that is your lane.

ISRO's published marking scheme has four bands. Yours is **Functional Verification, 20% of
the total**, and the problem statement names the GUI and the standalone application under it.
The relevant clauses, quoted from the official problem statement:

> "A standalone executable application implementing the complete virtual camera tracking
> system. The application shall provide all the mandatory functions and features as described
> above."

> "Display tracking performance and statistics in real-time"

> "The user manual with the description of installation of software, application operation,
> parameter configuration, GUI description, etc."

Right now none of that exists. There is a working headless algorithm that runs scenarios and
writes JSON.

## End state

A person who has never seen this project downloads one file, double-clicks it, and watches a
beacon being tracked in real time with live statistics, without installing Python.

Concretely:

1. A desktop window opens showing the simulated camera view with the beacon visible and the
   detection marked on it.
2. A live statistics panel updates every frame: current FPS, elapsed simulation time,
   acquisition time once acquired, current tracking error in pixels, running mean tracking
   error, maximum tracking error, and lock state (searching / locked / lost).
3. Controls that let the operator pick a scenario and change parameters before a run, and
   start, pause and reset it. The parameters worth exposing are the ones the problem
   statement lists as configurable: noise level, turbulence strength, platform vibration,
   target speed, camera field of view and slew rate limit.
4. The run ends by writing the same performance log the headless version writes, to the same
   path, in the same format. Do not invent a new log format; lane C owns that schema.
5. `pyinstaller` produces a single-file executable for Windows that opens the window with no
   Python installed and no console error.

## Acceptance checks the PR must demonstrate

Put the evidence in the PR description. A PR without these is sent back without review.

- [ ] A screenshot of the window mid-run, showing the beacon, the detection marker and the
      statistics panel with non-zero values.
- [ ] A screen recording or GIF of at least 10 seconds showing the statistics updating and
      the camera following the beacon.
- [ ] The measured GUI frame rate, stated as a number, on named hardware. The target from the
      problem statement is 20 FPS or better. If the GUI drops below it, say so with the
      number rather than omitting it.
- [ ] The built executable's size and the exact `pyinstaller` command used.
- [ ] Evidence the executable ran on a machine with no Python install, or, if that is not
      available, a clean virtual environment with only the build dependency, and say which of
      the two you did.
- [ ] Confirmation that a headless run still works unchanged after your edits, by running the
      existing scenario script and diffing its JSON output against the committed baseline.

## Files

**Yours to create and own:** `gui/`, `packaging/`.

**Do not modify:** anything under `core/`. If the GUI needs something the core
does not expose, open an issue describing the call you need instead of editing core
yourself. Two people editing core in parallel is the one thing that will cost us a day.

**Read freely:** everything.

## Constraints

- Dependencies: **corrected 2026-09-21 by TASK-A5.** The core's *tracking path* runs on NumPy
  and Pillow; `.mp4` input additionally needs `av`, isolated in `core/video_io.py`. The line
  below is kept as it was written. What still holds is "no GPU, no cloud, no internet,
  no external dataset" is a claim we make on the deck. Your GUI may add exactly one UI
  dependency. Tkinter ships with Python and needs nothing, so prefer it; if you choose
  PyQt or similar, say why in the PR, because it changes both the executable size and that
  claim.
- No network calls anywhere in the application.
- The GUI must not change any measured number. If wiring the display changes tracking output,
  that is a bug in the wiring, not a new result.
- Keep the diff to your own directories.

## How to submit

Branch from `main`, name it `lane-b/<short-description>`, open a pull request against `main`.
Nilay reviews and merges. Do not push to `main`; it is protected.

## First task, if you want the smallest possible start

Get one window open that shows the existing simulation running, with a single number on it
(FPS). No controls, no parameters, no packaging. Ship that as PR 1. Everything above follows
in later PRs. A merged small PR beats an unmerged large one.
