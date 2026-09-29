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
  wall-clock duration is longer. Every frame is processed. The display has its own
  nominal 30 Hz schedule and shows the latest processed frame; intermediate display
  frames may be skipped when a repaint is late. This never skips processing or changes
  simulation time, controller updates, errors or exported results. The final frame is shown.
- Pause freezes the frame number, random generators, camera and filter. Resume continues
  the same run. Configuration is disabled while running or paused, except the Live
  disturbances panel (TASK-B16): Gaussian noise 0 to 20, salt and pepper 0 to 0.10, camera
  jitter 0 to 20 px/frame, platform motion 0 to 20 px/frame (the scenario's own path) and the
  atmosphere, each starting at the scenario's value. A control moved during a run acts from the
  next frame. The run is then marked "custom: changed during the run" beside the scenario name,
  in its `performance_log.json` entry (`live_changes`: time in s, control, old value, new value)
  and in `performance_summary.txt`, and its scenario name says so: it is never a preset's
  published number. A run where no control moves is bit-identical to one without the panel. The
  wheel moves a slider only while it has the focus; elsewhere it scrolls the window.
- Reset discards the incomplete run, clears the image and statistics, and starts the next
  run with a fresh camera, filter and the preset's original seed. Parameter edits are kept.
  Choose a preset again to restore its default parameters.
- Build a scenario... (TASK-A39) opens a dialog generated from `FIELDS` in `core/scenario_io.py`, so it
  offers every parameter a scenario file can carry, in five groups (Target, Disturbances, Camera,
  Run, Scene), each with its unit, its range and the annexure's note. It starts from the selected
  preset, and Reset to preset restores it. Run reads the values back through the file loader, so a
  value outside ISRO's range is rejected with the loader's own message, and otherwise starts the
  scenario as "Custom: <preset>", marked custom in its log entry (`custom_run`, with its `seed`).
  A preset run unchanged is the preset itself, and its log is the one selecting it gives. Save
  writes a scenario file, Open reads one. The window's own limits still apply to what it runs
  (its field of view is 2 to 8 deg, turbulence to 3.806). New random start runs the selected
  scenario under a fresh seed as a custom run: the seed is in its name and its log, and entering
  it in the dialog's Seed field replays the run. The default scenario keeps seed 0.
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

The annexure's scored 20 FPS requirement is **processing speed**, and its 20 Hz update
interval concerns the **simulated camera**. Neither specifies Tk repaint rate. Display
smoothness is a live-demonstration quality goal, not a failed ISRO processing target.

## Parameters and provenance

| Control | Range | Source / interpretation |
|---|---|---|
| Gaussian noise | 0–20 grey levels | `Scenario.noise_sigma`, annexure maximum |
| Impulse noise | 0–0.10 fraction | `Scenario.salt_pepper`, annexure maximum |
| Turbulence | 0–3.806 Rytov variance | `core/scintillation_run.py`, additional scintillation experiments; zero preserves the 12 presets |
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
to run the separate full-screen acquisition experiment or the learned scorer. It does open
an `.mp4`, with the decoder bundled into the executable (see "MP4 input and centroid export" below). The
published compound worst case remains selectable and remains a failure; its committed
reference is **53.25 px** mean error, 27.83% target loss and **66.1%** saturation since TASK-A12
(2026-09-25; 449.33 px and 90.2% from 2026-09-23, 420.07 px and 92.0% before TASK-A11). The historical
full-screen result was **30% of 500 spawns within 2 s**; the supplied updated acquisition
baseline/board reports 49.4% for lane A's improved configuration. The GUI does not substitute
its in-FOV acquisition latency for either full-screen measurement.

## Integration and output

`session.py` orchestrates core's `SceneFrameSource`, `Detector`, `Tracker` and `Controller`
one frame at a time. It never changes core globals or copies the detector/filter algorithms.
The reporting module supplies the 12 presets and `write_performance_log` supplies the format.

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

The first suite compares every non-timing result to core's runner for all 12 presets with
a shortened forced-dropout run; it also covers open-loop sources, custom geometry/speed,
invalid values and report failures. The second uses real Tk widgets to exercise pause,
resume, reset, validation, completion/export and retrying a failed save.

TASK-B5 is based on the team's current `main`, following the merge of B1–B4 in PR #12.

For reproducible GUI throughput evidence:

```powershell
python gui/main.py --scenario 5 --profile --diagnostics gui/out/salt-gui.json --exit-on-complete
```

Diagnostics are GUI timing evidence, separate from the lane C performance log. See
`packaging/README.md` for the single-file build and `gui/EVIDENCE.md` for measured results.

`--profile` records simulation, detection/tracking, control, array-to-Pillow conversion,
Tk image transfer/overlay updates, and Tk metric updates separately. Tk timings measure
synchronous calls, not physical monitor scanout; OS painting and timer waits remain in
wall-clock time. Diagnostics distinguish `frames_processed`, `frames_displayed` and
`frames_not_displayed`. Profiling is off by default. Pause cancels both schedules; reset
clears both snapshots and counters. All Tk calls remain on the main thread.

For matched measurements against the instrumented pre-optimization commit:

```powershell
git worktree add --detach packaging/out/b5-reference 37299ec22be2c27f9e8d5d884aab0e36bba94edd
python -m gui.benchmark --reference packaging/out/b5-reference --label headless-load
```

Start the stated background workload separately and keep it active for the whole test.
The harness alternates before/after order over three pairs, checks 600 processed frames,
and writes diagnostics under `gui/out/b5-benchmark/`. See `gui/B5-EVIDENCE.md` for results
and video-input validation.

## MP4 input and centroid export (TASK-B5)

Choose **Open MP4…**, select a file in the Windows picker, then press **Start**.
The source's native dimensions, frame count and frame rate are read from the file.
Tracking and exported centroids use original pixels; only the preview and its overlays
are scaled to fit the 640×480 canvas, preserving aspect ratio. A 25 or 29.97 FPS file
keeps its own source clock and tracker time step. Display refresh remains capped at
30 Hz. Every source frame is processed even if some intermediate previews are skipped.

Video disables every simulator control, including FOV, slew and platform vibration.
It never steers the camera. Error reads **Unavailable / N/A** because supplied video
has no ground truth. There is no simulator-derived truth overlay or video accuracy
verdict. Watch **Detection SNR**, centroid and lock together: compression artefacts
can produce a confidently locked but wrong track. SNR alone is not an accuracy score.

Completion automatically writes `video_centroids.csv` to the output directory.
**Save centroid CSV…** lets the evaluator choose another destination without a terminal.
This uses lane C's `write_frame_log` schema: frame, source time, lock, SNR, measured
centroid and tracked position; truth and error columns are omitted entirely. Blank
values mean no detection/track. CSV rows are retained in memory until reset for export;
decoded frames are not accumulated. Reset closes the decoder and reopens at frame zero
on the next Start. **Use simulator** restores the scenario controls.

The optional source dependency is `av==18.1.0`; the packaged EXE includes it. If it is
missing, Open MP4 is disabled with an explanation and simulation remains available.
Only `core.video_io` imports the decoder, inside its existing lazy loader.

```powershell
python -m gui.make_test_video
python gui/main.py --video gui/out/b5-demo.mp4 --profile --diagnostics gui/out/video.json
python -m unittest gui.test_video -v
```

The generated MP4 is ignored by Git. The test fixture contains only the project's
rendered scene. Integration checks cover real 1280×720 decoding, 25/29.97 FPS timing,
open-loop behavior, core parity, truth-free CSV, file-picker routing, letterboxed
overlays, reset and decoder release.

## Link Readout Citation

The formula for pointing loss of a Gaussian beam used in the Link Readout is: L_dB = -10 log10(exp(-2 theta^2 / theta_d^2)).
This is the definition of a Gaussian beam's far-field profile, I(theta)/I0 = exp(-2 theta^2 / theta_d^2), with theta_d the 1/e^2 intensity half-angle; theta_d and the hand-over range are the assumed values of core/mission_pass.py.
