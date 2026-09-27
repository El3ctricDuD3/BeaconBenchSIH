# Lane B implementation and acceptance evidence

Measured 2026-09-20 on **HP OMEN 16-wd0xxx, Intel Core i5-13420H, 16 GB RAM,
Windows 11 x64**. Runtime/build: Python 3.12.14, NumPy 2.3.5, Pillow 12.3.0,
Tk 8.6 and PyInstaller 6.22.3. Measurements below are observations, not guarantees
on other hardware or under other load.

## Delivered

- **TASK-B1:** real simulated camera frames, live display FPS and clean window closure.
- **TASK-B2:** searching/locked/lost, simulation/acquisition time, current/mean/max pixel
  error, detector and filter overlays, truth reference, processing FPS and camera pointing.
- **TASK-B3:** all 11 presets, validated disturbance/speed/FOV/slew controls, start/pause/
  resume/reset, and automatic logs through lane C's writer and schema.
- **TASK-B4:** one-file Windows executable, pinned build inputs and reproducible build
  and clean-virtual-environment test scripts.

Only `gui/` and `packaging/` source files changed. The supplied `core/`, `reporting/`,
`docs/`, `baseline/`, root files and verification layer are unchanged.

The download had no Git history, so initial validation used a local import snapshot.
GitHub access was restored on 2026-09-20. The submission is based on the team's actual
`main` commit `48b7c2c275962f5ddbb6bf2d33c1fd4610cb4381`, preserving its newer files.
The tracking core, reporting writer, verification script and Part B task definitions
match the tested snapshot byte for byte. Review and merge remain the repository
owner's responsibility; the team's task board is untouched.

## Verification

Exact commands, from the repository root:

```powershell
python -m unittest gui.test_session -v
python -m unittest gui.test_gui -v
python verify.py --lane b --base main
```

On this host these commands used the bundled Python executable, or the equivalent
`packaging/.venv/Scripts/python.exe` for desktop tests, because the default `python`
points to an unrelated environment without NumPy.

- **9 session integration tests passed.** All 11 presets match every non-timing field
  from core's runner in shortened runs covering dropout. Tests also check coordinate
  alignment, custom geometry/speed, seeded reset behavior, external open-loop input,
  invalid values, no-lock reports and write failures.
- **5 real Tk tests passed.** Pause freezes time; resume continues; reset clears the
  filter/camera and reseeds; invalid fields remain visible; completion writes reports;
  failed writes can be retried; and the window fits its controls and validation message.
- The full headless suite reproduced **all 12 reported scenarios** exactly against the
  committed baseline, in 355.2 seconds. Headless processing throughput was 24.7–34.5 FPS.

The verification result block was:

```text
========================================================================
RESULT: PASS  (all 13 checks)

Safe to open the pull request. Paste this output into the description.
```

Full output: [verification.txt](evidence/verification.txt),
[session-tests.txt](evidence/session-tests.txt), [gui-tests.txt](evidence/gui-tests.txt).
The checker uses local `--base main`, not a fabricated remote-tracking ref.

## Visual evidence

| Check | Actual captured evidence |
|---|---|
| Baseline running, beacon and non-zero statistics | [baseline-running.png](evidence/baseline-running.png) |
| Tracking and statistics over more than 10 seconds | [tracking.gif](evidence/tracking.gif): 13 actual desktop captures spanning 32.839 seconds; the last frames hold the completed result |
| Salt-and-pepper scenario selected and running | [salt-running.png](evidence/salt-running.png) |
| Tracker disagreement in the stress scenario | [salt-disagreement.png](evidence/salt-disagreement.png), near the forced dropout |
| Pause retains the image/time; resume continues; reset clears it | [pause-reset.gif](evidence/pause-reset.gif): captured UI state sequence, 2.5 seconds per state; actual freeze/reseed behavior is also asserted by the Tk tests |
| Out-of-range noise visibly rejected | [invalid-input.png](evidence/invalid-input.png) |
| Built executable running | [standalone-running.png](evidence/standalone-running.png); captured from the window owned by `packaging/dist/BeaconBench.exe` |

The PNG captures and capture timing list are retained beside the GIFs. `make_evidence.py`
assembles them without synthesizing a GUI or altering measurements.

## Measured GUI performance

Display FPS is measured across the entire 600-frame run, including rendering and pacing,
excluding pauses. It is separate from the detector/filter-only FPS in lane C's log.

| Run | Display FPS | Active wall time | Context |
|---|---:|---:|---|
| Source GUI, baseline | 18.38 | 32.65 s | Full headless verification was running concurrently |
| Source GUI, baseline recording | 20.52 | 29.24 s | Recording overlapped the end of the verification run |
| EXE, baseline clean-venv smoke | 12.90 | 46.50 s | Launched with hidden startup style; desktop-access approval was pending during the run |
| EXE, salt-and-pepper, foreground | **21.17** | **28.34 s** | Active foreground window, no concurrent regression suite |

Correction from TASK-B5: the 18.38 and 12.90 FPS observations describe **display
smoothness**, not failure of ISRO's scored processing-speed target. The annexure specifies
20 FPS processing and a 20 Hz simulated-camera update interval, neither a Tk repaint
requirement. These historical measurements are retained unchanged; the foreground result
does not establish the display rate under every scenario or background load.

Raw timing: [loaded source](evidence/source-gui-loaded.json),
[recorded source](evidence/source-gui-recorded.json),
[clean EXE](evidence/standalone-clean-gui.json),
[foreground EXE](evidence/standalone-salt-gui.json).

The completed EXE baseline preserved **0.12 px** mean error. Its completed salt-and-pepper
run preserved **11.68 px** mean error and **FAIL (4/5)**, with 38.9 processing FPS. See
[baseline log](evidence/standalone-baseline-log.json) and
[salt-and-pepper log](evidence/standalone-salt-log.json). GUI rendering did not improve
or conceal the known tracking failure.

## Build and standalone check

Exact build command:

```powershell
packaging/.venv/Scripts/python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name BeaconBench --paths . --distpath packaging/dist --workpath packaging/build --specpath packaging/build gui/main.py
```

- File: `packaging/dist/BeaconBench.exe`
- Size: **30,749,162 bytes (30.75 MB)**
- Python: **3.12.14**, Windows x64
- SHA-256: `EF1CA3AFC387B82C2A8B91CEC1102D6DE5BC37D7A9A46FA3FCD36CFD0BA68179`
- Startup: **5.33 s**, process launch to the first Tk-ready/idle callback, sampled at
  25 ms and including one-file extraction. This is a reproducible launch-to-ready
  proxy, not a stopwatch measurement of a human double-click to screen illumination.

Command: `./packaging/smoke.ps1 -Python <Python-3.12.14-executable>`.
The test venv had only PyInstaller and its build dependencies installed; NumPy and Pillow
were verified absent. Python environment variables were cleared for the child, PATH was
restricted, and the EXE ran from a separate working directory. It completed 600 frames,
wrote both logs and exited with code 0, with `frozen: true` and `error: null`.

This is the allowed **clean-venv fallback on a host with Python installed**. A physical
machine or Windows VM without Python was not available and is not claimed tested.
[Installed test packages](evidence/clean-venv-packages.txt),
[startup measurement](evidence/standalone-startup.json).

## Integration choices and remaining boundaries

- Target speed's 0.25–2× range and horizontal FOV's 2–8 degree range are GUI-selected
  experimental bounds; they are not invented annexure limits. Other limits come from
  core's documented scenario/annexure bounds and the scintillation experiment.
- Custom FOV changes geometry only. It does not supply lane A's missing sky-background
  sensor model and cannot substantiate a wide-FOV acquisition claim.
- Lane C's writer hardcodes the default camera metadata. The GUI calls that writer and
  corrects only the existing camera/angular fields for a custom run, using lane C's
  summary renderer. A future `write_performance_log(..., geometry=...)` API would remove
  that adapter; no reporting source changes were made.
- As of 2026-09-20 this GUI demonstrated core's in-FOV classical tracker. It still does not
  implement full-screen search; an MP4 decoder (TASK-B5) and the learned scorer (TASK-A15,
  #48) have since been added. The worst-case baseline then reported
  **420.07 px / 92.0% saturation**. (Both as of 2026-09-20: TASK-B5 added MP4 input with a
  bundled decoder, and the worst case was 449.33 px / 90.2% from 2026-09-23 and is 53.25 px / 66.1% since TASK-A12 on 2026-09-25.) The historical full-screen acquisition result was
  **30% within 2 s over 500 spawns**; the supplied updated board reports lane A's 49.4%
  improved configuration. Neither number is replaced by the GUI's in-FOV latency.
- Network access is unnecessary at runtime. No runtime dependency beyond NumPy, Pillow
  and Python's Tkinter was introduced.
