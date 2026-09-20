# BeaconBench desktop GUI — TASK-B1, B2 and B3

From the repository root, with Python, NumPy, Pillow and working Tk installed:

```powershell
python gui/main.py
python gui/main.py --no-autostart
```

The first command starts the baseline automatically. The second opens the configuration
screen before any frames are processed. No internet, GPU or extra UI package is used.

## Operating the window

- Pick any of the 11 classical scenarios. Selecting a preset restores its parameter values.
- Start runs 600 frames (20 seconds of simulation at 30 FPS nominal). On slower hardware
  wall-clock duration is longer. Every frame is processed and displayed; none are skipped.
- Pause freezes the frame number, random generators, camera and filter. Resume continues
  the same run. Configuration is disabled while running or paused.
- Reset discards the incomplete run, clears the image and statistics, and starts the next
  run with a fresh camera, filter and the preset's original seed. Parameter edits are kept.
  Choose a preset again to restore its default parameters.
- When complete, both lane C performance-log files are saved. Reset enables another run.
  Closing or resetting an incomplete run does not emit a misleading complete-run report.

The amber square is the detector's measurement; the mint ring is the Kalman estimate;
the blue cross is simulated ground truth. Measurements can disagree in noisy scenes.
Coordinates are captured **before** ego-motion compensation, so all three marks belong
to the displayed frame. Missing detections hide their marker. Lock means the filter's
own state, including its short coasting period; a ground-truth error is not used to decide
whether the filter is locked.

The display shows display FPS, simulation time, acquisition time, current/mean/maximum
tracking error, processing FPS, camera pointing and searching/locked/lost state. Error
statistics include only locked frames, exactly as core does. Display FPS is a rolling
wall-clock measurement including rendering/pacing. Processing FPS is detection + tracking
only, exactly the definition in the headless log. Pause time is excluded from throughput
evidence. These are intentionally different measurements.

## Parameters and provenance

| Control | Range | Source / interpretation |
|---|---|---|
| Gaussian noise | 0–20 grey levels | `Scenario.noise_sigma`, annexure maximum |
| Impulse noise | 0–0.10 fraction | `Scenario.salt_pepper`, annexure maximum |
| Turbulence | 0–3.806 Rytov variance | `core/scintillation_run.py`, additional scintillation experiments; zero preserves the 11 presets |
| Platform vibration | 0–20 px/frame | `Scenario.platform_px`, annexure maximum |
| Camera jitter | 0–20 px/frame | `Scenario.jitter_px`, annexure maximum |
| Target speed | 0.25–2 × nominal | GUI-selected experimental range, not an annexure limit; nominal is each core trajectory |
| Horizontal FOV | 2–8 degrees | GUI-selected experimental range around the annexure's user-defined 4-degree default; vertical = horizontal × 3/4 |
| Slew limit | 5–10 deg/s | Annexure range, default 5 |

Every field rejects blanks, non-numbers, NaN, infinity and out-of-range values before a run.
Custom parameter values appear in the scenario name in the performance log. Target speed
changes only the trajectory clock; dropout, vibration and scintillation keep simulation time.
For random motion it interpolates the same seeded nominal random walk. A 2× multiplier is
not a constant angular velocity on curved/random paths.

FOV changes **geometry only**: pixel spot size and sky background do not change. These runs
are exploratory and cannot establish wide-FOV acquisition performance without lane A's
sensor model. The GUI displays this limitation for custom FOV. Rytov variance above 1 also
displays a notice about the weak-turbulence model's limits.

This is the existing in-FOV, single-target classical tracking simulation. It does not claim
to run the separate full-screen acquisition experiment, learned scorer or external MP4
decoder. The published compound worst case remains selectable and remains a failure;
its committed reference is **420.07 px** mean error and **92.0%** saturation. The historical
full-screen result was **30% of 500 spawns within 2 s**; the supplied updated acquisition
baseline/board reports 49.4% for lane A's improved configuration. The GUI does not substitute
its in-FOV acquisition latency for either full-screen measurement.

## Integration and output

`session.py` orchestrates core's `SceneFrameSource`, `Detector`, `Tracker` and `Controller`
one frame at a time. It never changes core globals or copies the detector/filter algorithms.
The reporting module supplies the 11 presets and `write_performance_log` supplies the format.

Source runs write the usual `reporting/out/performance_log.json` and
`reporting/out/performance_summary.txt`. Each completed run replaces these two current-run
files, as the headless writer does. Use `--outdir PATH` to retain runs in separate folders.
The executable defaults to `%LOCALAPPDATA%/BeaconBench/reporting/out`, outside PyInstaller's
temporary extraction folder. The actual log path appears in the window after completion.

Lane C's writer currently hardcodes 4×3 geometry. After calling it, the GUI corrects the
existing camera and angular-error fields for custom FOV/slew, then uses lane C's own
summary renderer. There is no second performance-log schema. A future lane C API accepting
camera metadata would remove that adapter; no cross-lane source was modified.

## Checks

```powershell
python -m unittest gui.test_session -v
python -m unittest gui.test_gui -v
python verify.py --lane b --base main
```

The first suite compares every non-timing result to core's runner for all 11 presets with
a shortened forced-dropout run; it also covers open-loop sources, custom geometry/speed,
invalid values and report failures. The second uses real Tk widgets to exercise pause,
resume, reset, validation, completion/export and retrying a failed save.

This download has no Git history. The workspace copy has a local `main` snapshot of the
untouched supplied files, so verification uses `--base main`; it does not claim that local
snapshot is an authenticated `origin/main`.

For reproducible GUI throughput evidence:

```powershell
python gui/main.py --scenario 5 --diagnostics gui/out/salt-gui.json --exit-on-complete
```

Diagnostics are GUI timing evidence, separate from the lane C performance log. See
`packaging/README.md` for the single-file build and `gui/EVIDENCE.md` for measured results.
