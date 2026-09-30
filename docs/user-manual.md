# BeaconBench user manual

Software testbed for SIH 2026 problem statement 26169, ISRO / Department of Space: an
AI-based virtual camera tracking system for coarse alignment of mobile free space optical
communication terminals.

This manual covers installation, running the software, the graphical interface, every
configurable parameter, and how to read the performance log. For what the system does and how
well it does it, see [the technical report](technical-report.md).

---

## Contents

1. [Requirements](#1-requirements)
2. [Installation](#2-installation)
3. [Running the software](#3-running-the-software)
4. [Parameter configuration](#4-parameter-configuration)
5. [The graphical interface](#5-the-graphical-interface)
6. [Reading the performance log](#6-reading-the-performance-log)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. Requirements

| | |
|---|---|
| Python | 3.9 or later. Verified on 3.13 in CI and 3.14.6 locally |
| Packages | NumPy and Pillow for everything except reading a video. A supplied `.mp4` also needs PyAV (`av`). The graphical interface needs `tkinter`, which ships with Python, and PyAV too if it opens a video |
| Disk | under 50 MB including the virtual environment; PyAV adds about 70 MB |
| Network | none, at runtime |
| GPU | none |
| Dataset | none. Every scene is generated |

The dependency list is deliberately this short, and `verify.py` enforces it: a run stops if
any module outside NumPy, Pillow, `av`, `tkinter` and the standard library is imported by
shipped code, with one exception. Matplotlib may be imported inside a guarded block in
`core/acquisition_cdf.py` to draw a chart, and that script runs without it. `av` is imported
inside one function in `core/video_io.py`, so only video input needs it installed. What holds
without exception: no GPU, no cloud, no network, no external dataset, no downloaded model.

Windows, Linux and macOS all work. The twelve scenarios produce identical values on Windows
and Linux to the last decimal.

---

## 2. Installation

These steps were run end to end in a clean virtual environment before being written down;
see [the verification note](#installation-verification) at the end of this section.

**1. Get the source.**

```bash
git clone https://github.com/nilaymastaadmi/beaconbench
cd beaconbench
```

**2. Create a virtual environment.** This keeps the two dependencies out of your system
Python and makes the environment reproducible.

```bash
python -m venv .venv
```

**3. Activate it.**

```bash
.venv\Scripts\activate          # Windows, cmd or PowerShell
source .venv/bin/activate       # Linux and macOS
```

**4. Install the two dependencies.**

```bash
python -m pip install numpy pillow
```

The graphical interface of section 5 also needs Tk, which is not a pip package. It ships with
Python on Windows and macOS. On Debian or Ubuntu it is a separate system package:

```bash
sudo apt install python3-tk
```

Nothing outside section 5 needs it, so skip this if you are only running the command line.

Reading a supplied `.mp4`, which Benchmark Performance-2 needs, also needs the PyAV decoder. It
ships its own build of ffmpeg, so nothing else has to be installed on the machine:

```bash
python -m pip install av
```

Three things need it: *Tracking a supplied video* in section 3, opening a video in the window
(section 5.4), and `core/video_roundtrip.py`. Everything else runs without it.

**5. Confirm it works.**

```bash
python -c "import numpy, PIL; print(numpy.__version__, PIL.__version__)"
```

**On Windows use `python`, not `python3`.** The Microsoft Store stub installed at `python3`
has no NumPy and stops at the first import.

### Installation verification

These instructions were followed on a clean environment rather than written from memory.

The environment was a fresh `python -m venv` on Windows 11 (10.0.26200), Python 3.14.6, with
no inherited site-packages, into which only `numpy` and `pillow` were installed by step 4. It
resolved **NumPy 2.5.3 and Pillow 12.3.0**. Executed inside it:

| Command | Result |
|---|---|
| the version check in step 5 | printed both versions |
| `python verify.py` | `RESULT: PASS`, all 12 checks |
| `python reporting/performance_log.py --only "baseline clear"` | wrote both artefacts |

**Section 5 was checked the same way, later and in its own fresh environment.** Another
`python -m venv` on the same Windows 11 host, Python 3.14.6, again with only `numpy` and
`pillow` installed, resolving NumPy 2.5.3 and Pillow 12.3.0; Tk 8.6 came with Python. Inside
it, `python gui/main.py --scenario 0 --exit-on-complete`, with `--outdir` and `--diagnostics`
pointed at a scratch directory, opened the window, ran all 600 frames at **28.13 display
FPS** and wrote both log files where `--outdir` put them.

That run's performance log differs from the headless log for the same scenario **only in the
throughput fields**. Acquisition time, mean tracking error, target loss and re-acquisition
time are identical, which is the evidence for section 5's claim that the window runs the same
tracker rather than a second copy of it. The check exercised the launch commands and the
options then listed in section 5.6; it did not press the buttons, so the control descriptions
in 5.1 are read from the merged `gui/` source rather than from a session with a human at the
keyboard.

One result from that run is worth more than the installation check itself. The clean
environment resolved **NumPy 2.5.3**, while `baseline/` was produced on **2.5.2**, and the
`no measured value moved` check still passed: every scenario matched the committed baseline
exactly across that version change. **A fresh install reproduces the published numbers, not
merely runs.** That is the property the determinism argument in the technical report depends
on, and it had not previously been tested against a different NumPy build.

**The `av` step was checked later and on its own.** PyAV 18.1.0, the version lane A measured
with, was installed on the same Windows 11 host under Python 3.14.6 with `pip install --target`
into a folder of its own, where it took 68 MB. `core/video_roundtrip.py` then reproduced lane A's
published figures to every printed decimal, and the video command in section 3 tracked all 600
frames of the crf 18 file it wrote, producing the CSV with no truth or error columns and nothing
else. Lane A ran the same command on a 25 fps file and got timestamps 0.04 s apart. Without the
decoder, the command stops with the message section 7 quotes and writes nothing.

**Section 5's video mode was checked on 2026-09-24 IST**, against the merged TASK-B5 source on the
same host, Python 3.14.6 with PyAV 18.1.0, not in a fresh environment. `gui/main.py` with
`--video`, `--exit-on-complete`, `--outdir` and `--diagnostics` tracked a 640 x 480 file of 600
frames made by `gui/make_test_video.py`, wrote `video_centroids.csv` with 600 rows and no truth
or error columns, and exited 0. A 1280 x 720 file logged centroids beyond x = 640. A missing
file and a `.txt` file each left the simulator selected, wrote nothing and exited 1. Again no
button was pressed, so 5.1 is read from the source.

**The Detector control was checked on 2026-09-25 IST**, against the merged #48 source on the same
host, an Intel Core Ultra 7 155H. `gui/main.py` with `--scenario 3`, `--detector learned`,
`--exit-on-complete` and `--outdir` logged `random walk, lowlight [custom: detector=learned]` at
7.284 px mean error and 4.5% strict loss (0.35% visible in the published
`baseline/ai_scorer_results.json`), and exited 0 after 38 s
with the training included; the training alone, timed in its own process, took 19.1 s.
`--scenario 11` ran linear platform motion, and 12 was refused.

---

## 3. Running the software

Every command below is run from the repository root with the virtual environment active,
unless it says otherwise.

### The twelve disturbance scenarios

This is the main measurement. It runs the tracker against twelve disturbance combinations
plus the external-frame-source path, and prints one line per scenario.

```bash
cd core
python fsoc_spike.py
```

Takes roughly three minutes. Each line reports acquisition time, mean error, p95 and maximum
error, target loss, re-acquisition time, throughput, controller saturation, and how many of
the five targets that scenario met.

### The automatic performance log

This is the deliverable artefact. It runs the same scenarios and writes both a
machine-readable log and a human-readable summary.

```bash
python reporting/performance_log.py
```

Writes `reporting/out/performance_log.json` and `reporting/out/performance_summary.txt`,
plus one `frames_<scenario>.csv` per scenario, the per-frame centroiding log, and three PNG
charts per scenario. Section 6 explains how to read all of them. To run a single scenario instead of all of them:

```bash
python reporting/performance_log.py --only worst
python reporting/performance_log.py --outdir some/other/directory
```

### Running a scenario file

Benchmark Performance-1 says each team will be given scenarios. A scenario is a JSON file,
section 4.1 describes the format, and the twelve are committed as such files in `scenarios/`. To
run scenario files and write the performance log for them:

```bash
python reporting/performance_log.py --scenario path/to/scenario.json
python reporting/performance_log.py --scenario scenarios/
```

The second form runs every `.json` in a directory, which is the one to use on Windows, where the
shell does not expand `*.json`. Several files can also be named at once, and all of them go into
one log. Every file is checked before anything runs, so a file with a mistake in it stops the
command with one sentence naming the field and its allowed range, and nothing is written.

The log, the summary, and a per-frame CSV and three charts per scenario are written exactly as
for the twelve. Each
run is logged at its own camera, so an 800 x 600 file reports milliradians at its own angular
scale, and a field of view narrower than the beacon's path draws a warning before the run.

To check a file, or run one without writing a log:

```bash
python -m core.scenario_io --run path/to/scenario.json
python -m core.scenario_io --check scenarios/
```

`--run` prints the result. `--check` confirms the committed files still match the twelve in the
code.

### Tracking a supplied video

Benchmark Performance-2 supplies `.mp4` files. This tracks one and writes its centroid track:

```bash
python reporting/performance_log.py --video path/to/file.mp4
```

It first prints what it read from the file, resolution, frame rate and frame count, then
tracks every frame and writes `reporting/out/frames_<file>.csv`. Frame rate and length are read
from the file rather than assumed to be 30 fps, so a 25 fps file reports correct times.

**A recording carries no ground truth, so the software cannot compute its own error on it.** The
CSV has the centroid, the tracked position, lock state and SNR for every frame and **no truth or
error columns**; the comparison against true positions is made by whoever holds them. For the
same reason no target verdict is written. Section 6.5 describes the columns.

The pointing loop stays open, because a recording cannot be steered. If the file is not
640 x 480, positions are in the file's own pixels and the printed header says so. Without the
decoder the command stops with one sentence saying how to install it, and writes nothing. The
window tracks a video the same way from **Open MP4…**, section 5.4.

### The other experiments

These are additional to the twelve scenarios rather than part of them, and none of them
changes the committed baseline.

```bash
cd core
python atmosphere_scales.py      # what turbulence does at this sensor. Arithmetic, instant
python test_finite_screen.py     # turbulence against Kolmogorov theory, about 30 s
python tune_subharmonics.py      # how many subharmonic levels the generator needs
python scintillation_run.py      # four Rytov variances against two coherence times
python multi_target_run.py       # a designated beacon beside one identical distractor
python ai_scorer.py              # classical versus learned scorer across all scenarios
python wide_fov_acquisition.py   # search at a wide field, then hand over to the tracking field
python acquisition_cdf.py        # 500 random spawns on the full screen. Hours, not minutes
python video_roundtrip.py        # the BP-2 scenario through H.264 and back. Needs av
python shape_motion_results.py   # square targets beside the Gaussian, and the optional motions. About 10 minutes
python make_evidence.py          # evidence_panels.png and a performance log
```

**Five of them only print.** `atmosphere_scales.py`, `test_finite_screen.py`,
`tune_subharmonics.py` and `shape_motion_results.py` write no file; their output is captured
into `docs/sources/` when the technical report needs to cite it. `video_roundtrip.py` encodes
its test videos into a temporary directory and deletes them unless given `--keep`. The other six
write into `core/` beside themselves:

| Script | Writes |
|---|---|
| `scintillation_run.py` | `scintillation_results.json` |
| `multi_target_run.py` | `multi_target_results.json` |
| `ai_scorer.py` | `ai_scorer_results.json` |
| `wide_fov_acquisition.py` | `wide_fov_acquisition.json` |
| `acquisition_cdf.py` | `acquisition_cdf.json`, and `acquisition_cdf.png` if Matplotlib is installed |
| `make_evidence.py` | `evidence_panels.png` and a `performance_log.json` |

The committed copies of the six JSON files live in `baseline/`, and re-running a script
writes beside the script rather than over the baseline, so comparing the two is a diff. The
two images are not committed; regenerate them when you want them. `acquisition_cdf.py` is the
slowest by a wide margin and prints progress as it goes; `wide_fov_acquisition.py` is next.

### The graphical interface

```bash
python gui/main.py
```

Opens the desktop window and starts the baseline scenario. Section 5 describes the controls,
the readouts, tracking a supplied video in the window, and what the window does not do.

### The acceptance gate

Before proposing any change, run:

```bash
python verify.py --lane c
```

It must print `RESULT: PASS`. This is the same script continuous integration runs, so a green
local run is a green CI run. It checks that the suite runs, that every scenario still matches
the committed baseline exactly, that the claims the report makes still hold, that no
unapproved dependency crept in, that everything compiles, and that a branch stayed inside the
directories its lane owns.

### Checking the documents

```bash
python docs/check_provenance.py              # every number in the report has a source
python docs/check_provenance.py --self-test  # the checker's own regression tests
python docs/page_count.py                    # renders the report, checks it is 10 to 15 pages
```

---

## 4. Parameter configuration

### 4.1 Scenario files and parameters

A scenario is a JSON file, and the twelve published ones are committed in `scenarios/`. The file
uses the annexure's own parameter names, so a judge working down the parameter table can write
one without reading our code. `scenarios/baseline-clear-circular.json` in full:

```json
{
  "format_version": 2,
  "name": "baseline clear circular",
  "target": {
    "motion": "circular",
    "shape": "gaussian",
    "match_gaussian_flux": false,
    "size_px": 10.0,
    "number_of_targets": 1,
    "distractor_separation_deg": 0.8
  },
  "disturbances": {
    "atmospheric_condition": "clear",
    "noise_std_dev": 6.0,
    "salt_pepper_fraction": 0.0,
    "poisson_noise": false,
    "camera_jitter_px_per_frame": 0.0,
    "platform_motion": "linear",
    "platform_motion_px_per_frame": 0.0,
    "platform_wobble_amplitude_px": 0.0,
    "scintillation_rytov_variance": 0.0,
    "scintillation_coherence_time_s": 0.01
  },
  "camera": {
    "fov_x_deg": 4.0,
    "screen_width_px": 640,
    "screen_height_px": 480,
    "max_pan_tilt_speed_deg_s": 5.0
  },
  "run": {
    "duration_s": 20.0,
    "induce_loss_at_s": 10.0,
    "seed": 0
  }
}
```

To write your own, copy one of these and change the values. `format_version` must be `2` and
`name` must not be empty. A version 1 file still loads with the meaning it was written with:
its `platform_motion_px_per_frame` was the amplitude of the wobble below, so it is read as
`platform_wobble_amplitude_px`; when that amplitude is not zero, loading prints a note saying
so. Every other field below
is required except `match_gaussian_flux` and `platform_wobble_amplitude_px`, which are ours
rather than the annexure's and default to `false` and 0. A file is checked when it is loaded:
a missing field, a field that does not exist or a value outside its range stops the run with one
sentence naming the field, quoting the annexure where the range is the annexure's.

A scenario can also be created in Python, with the attribute names in the second column:

```python
from core.fsoc_spike import Scenario, run, fmt

sc = Scenario("my test", motion="figure8", atmosphere="fog",
              noise_sigma=14, salt_pepper=0.05, spot_px=8.0, seed=3)
print(fmt(run(sc)))
```

**A scenario created in Python is not checked**, so a value outside the range runs and produces a
number that is simply not comparable to the published results.

| In the file | `Scenario` attribute | Default | Range | What it does |
|---|---|---|---|---|
| `name` | `name` | required | any text | Label in the output table and the log |
| `target.motion` | `motion` | `circular` | `straight`, `circular`, `figure8`, `random`, and the optional `spiral`, `sinusoidal` | Beacon trajectory. The first four are the annexure's mandatory set |
| `target.shape` | `target_shape` | `gaussian` | `gaussian`, `square` | Beacon image. Published results use the Gaussian; the annexure's default is the square, which the technical report measures |
| `target.match_gaussian_flux` | `target_flux_match` | `false` | `true`, `false` | Square only: carry the Gaussian's total signal rather than its peak |
| `target.size_px` | `spot_px` | 10.0 | 5 to 20 px | Beacon spot size. The annexure default is 10 x 10 |
| `target.number_of_targets` | `n_targets` | 1 | 1 to 8 | More than one adds identical distractors |
| `target.distractor_separation_deg` | `distractor_sep_deg` | 0.8 | 0 to 4 deg | How close a distractor passes the designated target |
| `disturbances.atmospheric_condition` | `atmosphere` | `clear` | `clear`, `haze`, `fog`, `rain`, `lowlight` | Atmospheric preset, see 4.3 |
| `disturbances.contrast_gain` | `contrast_gain` | preset | 0.10 to 1.00 | User-defined gain; 1.00 means no contrast reduction. Omit to use the preset |
| `disturbances.brightness_offset` | `brightness_offset` | preset | -50 to 50 grey levels | User-defined offset on the 0 to 255 scale. Omit to use the preset |
| `disturbances.noise_std_dev` | `noise_sigma` | 6.0 | 0 to 20 grey levels | Gaussian sensor noise. 20 is the annexure maximum |
| `disturbances.salt_pepper_fraction` | `salt_pepper` | 0.0 | 0 to 0.10 | Fraction of pixels set to black or white. 0.10 is the annexure maximum |
| `disturbances.poisson_noise` | `poisson` | `false` | `true`, `false` | Adds shot noise |
| `disturbances.camera_jitter_px_per_frame` | `jitter_px` | 0.0 | 0 to 20 px/frame | Camera jitter. 20 is the annexure maximum |
| `disturbances.platform_motion` | `platform_motion` | `linear` | `linear`, `circular`, `figure8`, `spiral`, `random` | Path of the platform's motion. Linear is the annexure's default and mandatory one |
| `disturbances.platform_motion_px_per_frame` | `platform_px` | 0.0 | 0 to 20 px/frame | Peak rate along that path; 20 is the annexure maximum. Linear runs at constant speed and turns back after 200 px: our reading, because the annexure gives a rate and no range |
| `disturbances.platform_wobble_amplitude_px` | `platform_wobble_px` | 0.0 | 0 to 40 px | Ours, not the annexure's: an oscillation of this amplitude at 0.8 Hz across and 0.6 Hz down. At 20 px it peaks at 3.35 px/frame, a sixth of the annexure's rate. The wobble scenario uses it; `WORST CASE all-max` instead uses linear motion at 20 px/frame |
| `disturbances.scintillation_rytov_variance` | `scint_rytov` | 0.0 | 0 to 5 | Scintillation strength; 0 turns it off. Above 1 is outside the model's validity |
| `disturbances.scintillation_coherence_time_s` | `scint_tau_s` | 0.01 | 0.0001 to 1 s | How long a fade lasts |
| `camera.fov_x_deg` | `fov_x_deg` | 4.0 | 0.5 to 60 deg | Horizontal field of view. Vertical follows from the sensor's aspect |
| `camera.screen_width_px` | `width` | 640 | 64 to 4096 px | Sensor width |
| `camera.screen_height_px` | `height` | 480 | 64 to 4096 px | Sensor height |
| `camera.max_pan_tilt_speed_deg_s` | `max_slew_deg_s` | 5.0 | 5 to 10 deg/s | Gimbal slew cap, the annexure's range |
| `run.duration_s` | `duration_s` | 20.0 | 0.1 to 600 s | Simulated run length. 20 s is 600 frames at 30 FPS |
| `run.induce_loss_at_s` | `induce_loss_at_s` | 10.0 | -1 to 600 s | When to force an occlusion, so re-acquisition can be measured. Negative turns it off |
| `run.seed` | `seed` | 0 | 0 to 2147483647 | Random seed. The same seed reproduces the run exactly |
| `run.detector` | `detector` | `classical` | `classical`, `learned`, `cnn`, `verifier` | Classical is median/MAD plus the verifier gate in low light since TASK-A28. In TASK-A28's comparison, the no-network control holds the same 159 of 161 held-out cells over all frames; 2 cells differ from the verifier-gated mode, with a maximum mean-error difference of 0.032 px at three-decimal reporting precision; no neural gain is claimed. `learned` is the opt-in spot scorer, trained once per process; `cnn` re-ranks peaks; `verifier` applies the trust gate throughout. An omitted field selects classical; format version 2 remains valid |
| `scene.world_width_px` | `world_width_px` | 2000 | 2000 to 20000 px | The annexure's Screen Size (min.), 2000 x 2000: the virtual screen the camera looks at, in pixels of the tracking field, 12.5 deg across at the default. Not `camera.screen_width_px`, which is the sensor. Optional |
| `scene.world_height_px` | `world_height_px` | 2000 | 2000 to 20000 px | The screen's height. Not `camera.screen_height_px`, the sensor. Optional |
| `scene.initial_target_location` | `initial_target_location` | `random` | `random`, `trajectory`, or `[x, y]` in screen pixels | The annexure's Initial Target Location, default Random. Omit this key to get a random start; the run searches for the beacon with a 12.5 deg field, the screen's full width at the default scale, before handing over to the tracking field. Set `trajectory` to start where the motion's path starts, within 1.6 deg of the centre; `path` motion always starts at its first waypoint. A `[x, y]` start must be at least 24 px from the screen edge. The camera always starts at the screen's centre. Optional |

Two things are legal but warned about before the run. A field of view narrower than the beacon's
own path lets the target leave the frame whenever the loop is not holding it, which shows in the
worst frames: in the measured case the largest error doubled, 14.51 to 29.34 px, and the mean
rose from 0.56 to 0.90 px. Before TASK-A11's tracker change the cost was in the p95 instead,
about five times worse. A slew cap that gives under 4 px of
correction per frame at the scenario's angular scale may not keep up with the target.

### 4.2 Default camera and fixed constants

These constants in `core/fsoc_spike.py` describe the modelled camera and gimbal. Four of them,
the sensor size, field of view and slew cap, are only the defaults for a scenario's own `width`,
`height`, `fov_x_deg` and `max_slew_deg_s`: a scenario may set its own, and its numbers then
describe that camera. Every published figure uses the defaults, and the rest are fixed.
**Changing any constant invalidates comparison against `baseline/`.**

| Constant | Unit | Value | Meaning |
|---|---|---|---|
| `W`, `H` | px | 640, 480 | Default sensor resolution, the annexure's |
| `FOV_X_DEG` | deg | 4.0 | Default horizontal field of view. Vertical follows at 3.0 |
| `DEG_PER_PX` | deg/px | 0.00625 | Default angular scale, derived. A scenario's own is `Scenario.deg_per_px` |
| `URAD_PER_PX` | microrad/px | 109.08 | The same scale in microradians, derived |
| `FPS_NOMINAL` | FPS | 30.0 | Simulated frame rate, fixed. Not the processing rate |
| `DT` | s | 0.0333 | Frame interval, derived |
| `MAX_SLEW_DEG_S` | deg/s | 5.0 | Default gimbal slew cap. The annexure allows 5 to 10; the tight end is the default |
| `GIMBAL_LIMIT_DEG` | deg | 2.5 | Gimbal travel limit either side of centre, fixed |

At the default geometry ISRO's 10 px tracking target is **1.091 mrad**, and one frame of
correction at the slew cap moves the beacon **26.7 px** across the sensor.

### 4.3 Atmosphere presets

Each preset is a triple of contrast gain, brightness offset and extra blur, in `ATMOSPHERE` in
`core/fsoc_spike.py`.

| Preset | Contrast gain | Brightness offset | Extra blur (px) |
|---|---|---|---|
| `clear` | 1.00 | 0.0 | 0.8 |
| `haze` | 0.70 | +12.0 | 1.4 |
| `fog` | 0.45 | +25.0 | 2.2 |
| `rain` | 0.60 | +8.0 | 1.8 |
| `lowlight` | 0.35 | −5.0 | 1.0 |

### 4.4 Experiment constants

Per-experiment settings, each in its own script.

| Constant | Script | Unit | Value | Meaning |
|---|---|---|---|---|
| `SCREEN_PX` | `acquisition_cdf.py` | px | 2000 | Search area, the annexure minimum |
| `TIMEOUT_S` | `acquisition_cdf.py` | s | 25.0 | Give up on a spawn after this |
| `TARGET_S` | `acquisition_cdf.py` | s | 2.0 | The annexure's acquisition target |
| `SPAWN_MARGIN_DEG` | `acquisition_cdf.py` | deg | 0.15 | Keeps the spot fully on screen |
| `n_runs` | `acquisition_cdf.py` | n/a | 500 | Number of random spawns |
| `P` | `ai_scorer.py` | px | 21 | Candidate patch size |
| `TOPK` | `ai_scorer.py` | n/a | 6 | Candidates scored per frame |
| `SCORE_FLOOR` | `ai_scorer.py` | n/a | 0.5 | Below this a candidate is rejected |
| `DELTA` | `test_finite_screen.py` | m | 0.005 | Phase screen sample spacing |
| `R0` | `test_finite_screen.py` | m | 0.05 | Fried parameter |
| `LEVELS` | `test_finite_screen.py` | n/a | 5 | Subharmonic levels, chosen by measurement |
| `WAVELENGTH_M` | `atmosphere_scales.py` | m | 1550e-9 | Telecom C-band |
| `APERTURE_M` | `atmosphere_scales.py` | m | 0.10 | Receive aperture |
| `CN2_CASES` | `atmosphere_scales.py` | m^-2/3 | 1e-16, 1e-15, 1e-14 | Turbulence strengths swept |
| `PATHS_M` | `atmosphere_scales.py` | m | 1000, 5000 | Path lengths swept |
| `CASES` | `scintillation_run.py` | Rytov variance | 0.020, 0.199, 0.381, 3.806 | The four conditions, taken from `atmosphere_scales.py` |
| `TAUS` | `scintillation_run.py` | s | 0.010, 0.040 | Coherence times swept |
| `SEPARATIONS_DEG` | `multi_target_run.py` | deg | 0.15, 0.30, 0.50, 0.80, 1.20 | Distractor separations swept |
| `DURATION_S` | `multi_target_run.py` | s | 20.0 | Run length per cell |
| `PEDESTAL` | `wide_fov_acquisition.py` | counts | 18.0 | Background level, sky plus dark combined |
| `cases` | `wide_fov_acquisition.py` | deg, fraction | 4.0 once, then 8.0 and 12.5 against sky 0.0, 0.5, 1.0 | Seven cells, because sky fraction cannot move the background at the 4 deg tracking field |
| `n_runs` | `wide_fov_acquisition.py` | n/a | 60 | Seeded spawns per cell |

**Neither of those last two defaults reproduces the committed wide-field result.**
`baseline/wide_fov_acquisition.json` holds **nine** cells at **120** runs each, 4.0 deg swept
against all three sky fractions as well, and the script as merged runs seven at 60. Running
it gives the same conclusion at a smaller sample and a shorter grid, not the published 89.2%.
Use the committed file for that figure, or `main(n_runs=120)` with the 4 deg rows restored to
regenerate it.

### 4.5 Command-line options

| Script | Option | Meaning |
|---|---|---|
| `verify.py` | `--lane b\|c` | Also check the branch stayed inside that lane's directories |
| | `--fps-floor N` | Minimum acceptable throughput. Default 20, ISRO's target |
| | `--enforce-fps` | Return nonzero below the floor instead of warning. CI passes this |
| | `--base REF` | Git ref to diff against for the lane check. Default `origin/main` |
| | `--update-baseline` | Rewrite the committed baseline. Lane A only, and deliberately |
| `reporting/performance_log.py` | `--outdir DIR` | Where to write the log, the summary, the per-frame CSVs and the charts |
| | `--only TEXT` | Run only scenarios whose name contains this |
| | `--scenario FILE ...` | Run scenario files, or every `.json` in a directory, instead of the twelve |
| | `--video FILE` | Track a supplied `.mp4` and write its centroid track instead of running the scenarios. Needs `av`. Only one of `--only`, `--scenario` and `--video` at a time |
| `core/scenario_io.py`, run as `python -m core.scenario_io` | `--run FILE` | Load one scenario file, print any warning, run it and print the result. Writes nothing |
| | `--check DIR` | Load the committed files and confirm each still matches the twelve in the code |
| | `--export DIR` | Write the twelve from the code as scenario files |
| `core/video_roundtrip.py` | `--crf N [N ...]` | H.264 quality settings to measure, lower is better. Default 18 23 28 |
| | `--out DIR`, `--keep` | Where the encoded files go, and keep them instead of deleting them |
| `docs/page_count.py` | `--min N`, `--max N` | Acceptable page range. Default 10 and 15 |
| | `--no-pdf` | Count pages without writing the PDF |
| `docs/check_provenance.py` | `--self-test` | Run the checker's own regression tests |
| `gui/main.py` | eight options | Listed in [section 5.6](#56-command-line-options) beside the window they change |

---

## 5. The graphical interface

The desktop window is the Functional Verification deliverable. It runs the same tracker the
command line runs, one frame at a time, and shows what it is doing while it does it. It tracks
one of two sources: the simulator, which it starts on, or a supplied `.mp4` (section 5.4).

```bash
python gui/main.py
python gui/main.py --no-autostart
```

The first starts the annexure's random-start scenario immediately; the second opens on the configuration
controls with nothing running, which is what you want before changing parameters. It needs
`tkinter`, which ships with Python, and no other UI package; opening a video also needs PyAV,
which the executable bundles. Nothing reaches the network. A one-file Windows executable is
compiled from the same source; see `packaging/README.md`.

### 5.1 The controls

Three source buttons run along the top of the window; the scenario list, the parameter fields,
the Detector choice and Start, Pause and Reset sit on the right.

| Control | What it does |
|---|---|
| **Open MP4…** | Opens a file dialog for an `.mp4` and switches the window to video mode, section 5.4. A file that will not open, or is not an `.mp4`, leaves the window as it was and says why in one line. Disabled during a run, and when the PyAV decoder is missing, in which case the window says so and the simulator still works |
| **Use simulator** | Leaves video mode and restores the scenario controls |
| **Save centroid CSV…** | After a video run completes, saves its per-frame centroid log wherever you choose, `video_centroids.csv` by default. Disabled otherwise |
| Scenario list | Any of the 12 published scenarios. Choosing one restores that preset's parameter values |
| Live Disturbances | Gaussian noise, impulse noise, camera jitter, platform motion, atmosphere, contrast gain and brightness offset. In a running simulator, changes apply from the next frame and mark the run custom. The two atmosphere values start at the preset values; changing atmosphere resets both |
| **Detector** | `classical` (default, including the low-light verifier gate), `learned` (spot scorer), `cnn` (CNN re-ranker), or `verifier` (trust gate throughout). The first time `learned` is chosen in a session the window trains it in the background, saying "Training the learned spot scorer on 16,000 simulated patches, once per session: about 20 s.", and Start is disabled until it reads "Learned spot scorer ready." A training that does not complete says why and is never shown as ready: choose `learned` again to retry, or `classical` to go on without it. It applies to scenarios and supplied videos alike, and is locked during a run |
| **Start** | Runs the source from its first frame: 600 frames, 20 s of simulation at the nominal 30 FPS, or every frame of a video at the file's own frame rate. While paused this same button reads **Resume** and continues the run; after a log that could not be saved it reads **Retry save** |
| **Pause** | Freezes the frame counter, the random generators, the camera and the filter, and on a video the source time |
| **Reset** | Discards an incomplete run, clears the image and statistics, and starts the next run with a fresh camera and filter and the preset's original seed, or from a video's first frame. Your parameter edits are kept; choose the preset again to restore its defaults |

**Every frame is processed; not every frame is displayed.** Processing follows the source's
clock, 30 frames a second for a scenario and the file's own rate for a video. The display has a
schedule of its own, 30 repaints a second, and draws the latest processed frame, so on
a slow or busy machine it can skip one. Nothing else is skipped: simulation time, the
controller, the errors and the saved results are the same either way, and the last frame is
always drawn.

Configuration is locked while a run is active or paused. A complete scenario run writes both
performance-log files, a complete video run writes `video_centroids.csv`, and Reset re-enables
the controls for another. Closing or resetting an incomplete run writes nothing, so a partial
run cannot be mistaken for a finished one. Every scenario run contains a forced dropout near
10 s, which is where the re-acquisition figure comes from.


**The scenario builder and New random start.** The **Build a scenario...** button opens a dialog to construct a scenario. You can pick target paths or motion offsets, and open, save, or run the scenario. The **New random start** button runs the currently selected scenario with a fresh seed as a custom run.

**The 3D Mission View and Scene settings.** In the 3D tab, the mouse wheel zooms, dragging orbits the view, and right-dragging pans it. You can snap to view presets to quickly reorient. The **Scene settings** dialog lets you adjust the visual settings of the 3D scene, and its Reset scene settings button restores defaults.

**Playback speed.** The Playback speed dropdown scales the wait between frames. Below 1x gives slow motion for the display, but simulation math, tracking, and results do not change. The performance log marks a slowed run.

**Run 100 starts.** The **Run 100 starts** button runs a batch for the chosen scenario, with choices of 20, 100, or 200 seeds. A result panel shows an acquisition histogram against the 2 s target and summary statistics. The panel's **Save results** button writes a JSON scorecard of the batch run.

**Link readout.** The Link readout shows performance against mission parameters. Each line reports a metric: Pointing error (urad), Tracking error (urad), Mean / P95 (urad), share of frames after first lock inside hand-over range, Hand-over mark, Pointing loss (live), and Pointing loss (mean). The bottom lines list Handover (assumed) and Divergence (assumed). The calculations assume an orbit altitude of 550.0 km, orbit inclination of 97.4 deg, station latitude of 13.0 deg, ephemeris timing error of 0.5 s, hand-over range of 50.0 urad, and beam divergence of 100.0 urad. Handover (assumed) and Divergence (assumed) are editable in the readout and update it at once; the others are set in core/mission_pass.py.

### 5.2 The parameter fields

These are the quantities of section 4, exposed with validation. Every field rejects blanks,
non-numbers, NaN, infinity and out-of-range values before a run starts. In video mode every
field and the scenario list are disabled: a recording's noise, motion and camera are whatever
the file holds. The Detector choice stays available, so a recording can be tracked with either.

| Field | Range | Where the range comes from |
|---|---|---|
| Gaussian noise | 0 to 20 grey levels | `Scenario.noise_sigma`, the annexure maximum |
| Impulse noise | 0 to 0.10 fraction | `Scenario.salt_pepper`, the annexure maximum |
| Turbulence | 0 to 3.806 Rytov variance | `core/scintillation_run.py`; zero preserves the 12 presets exactly |
| Platform vibration | 0 to 20 px/frame | `Scenario.platform_px`, the annexure maximum. Since TASK-A11 this is the annexure's platform rate along a linear path, not a vibration; the label predates that change |
| Camera jitter | 0 to 20 px/frame | `Scenario.jitter_px`, the annexure maximum |
| Target speed | 0.25 to 2 x nominal | A GUI-chosen experimental range, not an annexure limit |
| Horizontal FOV | 2 to 8 deg | A GUI-chosen range around the annexure's user-defined 4 deg default; vertical is horizontal x 3/4 |
| Slew limit | 5 to 10 deg/s | The annexure's range, default 5 |

Custom values appear in the scenario name written into the performance log, so a log from a
modified run is never mistaken for a preset one; the learned detector counts as one, as in
`random walk, lowlight [custom: detector=learned]`. Target speed changes the trajectory clock
only: dropout, vibration and scintillation keep simulation time, and on curved or random
paths a 2x multiplier is not a constant angular velocity.

**Two limits the window states for itself.** Changing the field of view changes geometry
only, the pixel spot size and the sky background do not change with it, so those runs are
exploratory and cannot establish wide-field acquisition performance. Setting Rytov variance
above 1 leaves the weak-fluctuation regime in which the log-normal model is valid. The window
displays a notice in both cases rather than leaving you to know it.

### 5.3 The display

The amber square is the detector's measurement, the mint ring is the filter's estimate and the
blue cross is the simulated ground truth. They disagree in noisy scenes, which is the point of
showing all three; a frame with no detection simply has no amber square, and a video, which
has no ground truth, has no blue cross. All three are captured before ego-motion compensation,
so they belong to the frame you are looking at.

The caption above the image names the source, `CAMERA VIEW / 640 × 480 px` or `VIDEO /` with
the file's own size, and reads searching, locked or lost. Four tiles show display FPS, source
time, mean error over locked frames and the detection's SNR. A panel beside the controls shows
acquisition time, current error, maximum error, processing rate, camera pan/tilt and the
centroid in source pixels. Under the tiles, one line describes the source, naming the detector
for a scenario, and a second states its main limit; the line at the foot of the window says what the run is doing and, when it
finishes, where its output went. Error statistics count locked frames only, exactly as the
headless runner does, and "locked" is the filter's own state including its short coasting
period rather than a judgement made against ground truth.

**Display FPS and processing rate are different measurements and neither substitutes for the
other.** Processing rate is detection plus tracking only, the same definition as the headless
log and the figure ISRO's 20 FPS target is scored against. Display FPS is wall-clock across
the whole run including rendering and pacing, with pause time excluded. Since TASK-B5 the
display repaints on a schedule of 30 a second, and a run that keeps up reads a little over 30
because the clock stops at the last frame: a 600-frame scenario spans 599 frame intervals, so
it reads at most 30.05. Lane B measured 26.48 to 30.01
display FPS on its machine (12.90 to 21.17 before B5), and lane A 29.96 to 30.02 on another,
where processing ran at 74.58 to 78.07 FPS (`gui/B5-EVIDENCE.md`). On the laptop this section
was last checked on, an Intel Core Ultra 7 155H on 2026-09-24, the baseline scenario displayed
30.03 FPS and processed 120.35; a 640 x 480 video displayed 27.34 FPS, drawing 555 of its 600
frames, and processed all 600 at 128.71. Expect your own numbers to differ, and read them as a
property of the machine rather than of the tracker.

### 5.4 A supplied video

**Open MP4…** reads the file's resolution, frame rate and frame count, and **Start** tracks
every frame at the file's own rate. Tracking runs in the file's own pixels, whatever its size;
only the preview and its overlays are scaled to fit the 640 x 480 view, keeping the aspect
ratio. A 1280 x 720 file, for example, logs centroids beyond x = 640.

A recording carries no ground truth and cannot be steered, so video mode changes what the
window claims:

- the scenario list and every parameter field are disabled;
- the camera is never steered: pan/tilt reads **Disabled (video)** and the loop is open, as on
  the command line (section 3);
- current and maximum error read **Unavailable** and mean error **N/A**, no truth marker is
  drawn, and no target verdict is given;
- detection SNR, the centroid in source pixels and the lock state stay on screen. Read them
  together: compression can hold a confident lock on a wrong position, and SNR is the field
  that falls when it does. SNR on its own is not an accuracy score.

When the last frame is processed the window writes `video_centroids.csv` to the output folder
of section 5.6 and prints its path; **Save centroid CSV…** writes another copy wherever you
choose. It is the per-frame log the command line writes for a video, described in section 6.5:
frame, time, lock state, SNR, measured centroid and tracked position, one row per frame, with
no truth or error columns. A blank centroid means no detection in that frame, and a blank track
means the filter was not locked.

### 5.5 What the window does not do

It runs simulated scenarios or supplied video. It opens on the annexure random-start
scenario, searches, then tracks; the twelve in-view presets remain selectable.
Acquisition studies reach 2 s in 29.8% of 500 random spawns at 5 deg/s, and 89.2% of 120 with a 12.5 deg search field at 10 deg/s. These studies do not describe the improved default app search. Its 5 deg/s result is 74 of 80 within 2 s, a stage 1 item. The compound worst case stays selectable: 3.88 px mean error, 5.83% strict loss
(1.93% visible), 36.5% saturation. It meets the scored pair and misses strict loss. The preset list does not open scenario files, so square targets and the
optional spiral and sinusoidal motions are not in it; **Build a scenario...** opens, edits and runs scenario files, and section 3 has the commands
for them.

### 5.6 Command-line options

| Option | Meaning |
|---|---|
| `--scenario N` | Start on scenario 0 to 12, in the window's order, overriding default 12; 11 is linear platform motion, and 12 is the annexure's default, a random start on the 2000 x 2000 screen that the run searches for first. A larger number is refused |
| `--detector NAME` | `classical` (default), `learned`, `cnn` or `verifier`, as the Detector control; `learned` trains first, about 20 s |
| `--video PATH` | Open that `.mp4` at start, as **Open MP4…** does, and run it unless `--no-autostart` is given. A file that will not open leaves the simulator selected and nothing running, with the reason in the window; with `--exit-on-complete` the program then exits with status 1 |
| `--no-autostart` | Open on the configuration controls without running |
| `--outdir PATH` | Write the performance log, or a video's `video_centroids.csv`, somewhere other than `reporting/out/` |
| `--diagnostics PATH` | Write GUI timing evidence, separately from the performance log |
| `--profile` | Add per-stage timings to the diagnostics |
| `--exit-on-complete` | Close after one run, for build smoke tests |

The executable defaults its output to `%LOCALAPPDATA%/BeaconBench/reporting/out`, because a
PyInstaller temporary extraction folder disappears when the program exits. Either way the
window prints the path it actually wrote to when a run finishes.

---

## 6. Reading the performance log

Running `python reporting/performance_log.py` writes two files side by side into
`reporting/out/`, and beside them each run's per-frame CSV (section 6.5) and three charts
(section 6.6).

### 6.1 The human-readable summary

`performance_summary.txt` is the one to open first. It needs no tooling and shows pass or
stop directly.

It opens with a table, one line per scenario, then a list naming every scenario that missed a
target and which target it missed. Three of the thirteen runs are expected to appear in that
list, and more on a machine too slow for 20 FPS; see the technical report for why they are
published rather than removed.

Then one block per scenario:

```
SCENARIO: baseline clear circular
VERDICT:  PASS  (5/5 ISRO targets met)

  ISRO target                   measured        required   verdict
  ----------------------------------------------------------
  acquisition time                0.07 s          <= 2 s   PASS
  mean tracking error            0.12 px        <= 10 px   PASS
  target loss                     0.35 %           < 5 %   PASS
  re-acquisition time             0.07 s          <= 1 s   PASS
  throughput                   466.5 FPS       >= 20 FPS   PASS

  loss and re-acquisition, the verdict scoring the first of each
    target loss              0.35 % while visible (4.33 % over all frames)
    re-acquisition           0.067 s from reappearance (0.800 s from the loss declaration)

  fields named in the problem statement
    simulation duration      20.00 s (600 frames at 30 FPS nominal)
    FPS                      466.49 (measured)
    acquisition time         0.0667 s
    average tracking error   0.12 px (0.013 mrad)
    maximum tracking error   2.70 px
    lock retention rate      95.67 %
    processing time          1.286 s total, 2.14 ms/frame
    lock integrity           5 suspect, 569 verified of 574 locked frames

  supporting
    p95 tracking error       0.52 px
    RMSE tracking error      0.32 px
    raw centroid error       0.05 px mean, 0.06 px RMSE
    pointing error           6.96 px mean, 15.31 px RMSE (0.759 mrad)
    per-frame log            frames_baseline-clear-circular.csv
    charts                   error_vs_time_baseline-clear-circular.png, trajectory_baseline-clear-circular.png, targets_baseline-clear-circular.png
    re-acquisition time      0.80 s
    controller saturation    1.39 %
    geometry                 640 x 480 px over 4 x 3 deg, slew cap 5 deg/s
```

**Three errors, and the targets use the first.** The *tracking error* is the tracker's reported
position against the true beacon; the targets, the verdict and every published count use it. The
*raw centroid error* is the detector's centroid against the true beacon, before the filter. The
*pointing error* is the true beacon against the image centre, where the camera actually points;
it is what a mount holds, and what "boresight" or "pointing" error usually means. All
three are over locked frames at the tracking field, search and handover frames left out (the raw centroid error only where the detector gave a centroid), and `performance_log.json` restates them under
`error_definitions`. The pointing error's RMSE carries the gimbal's slew onto the beacon after
each lock, at most the run's 5 deg/s slew cap, which is why it sits well above its mean: in the run above, 10 of 574
locked frames are more than 20 px off centre, all of them in the frames right after a lock.

**Read the verdict line, not the error alone.** Mean error is computed over locked frames
only, so a scenario that loses lock often reports a smaller error over a smaller sample. The
lock retention rate beside it is what tells you whether the error is measured over a
meaningful number of frames.

### 6.2 The machine-readable log

`performance_log.json` carries the same run data plus the geometry and the targets. Every
field name carries its unit, so no external key is needed to interpret it.

The seven fields the problem statement names, and the key each is emitted under:

| Problem statement field | Key in the log |
|---|---|
| simulation duration | `simulation_duration_s` |
| FPS | `frames_per_second` |
| acquisition time | `acquisition_time_s` |
| average tracking error | `mean_tracking_error_px` |
| maximum tracking error | `max_tracking_error_px` |
| lock retention rate | `lock_retention_rate_pct` |
| processing time | `processing_time_s` |

Supporting fields are also emitted: `processing_time_per_frame_ms`, `frames`,
`reacquisition_time_s`, `p95_tracking_error_px`, `target_loss_pct`,
`controller_saturation_pct`, `mean_tracking_error_mrad`, `raw_centroid_error_mean_px`,
`raw_centroid_error_rmse_px`, `raw_centroid_error_p95_px`, `pointing_error_mean_px`,
`pointing_error_rmse_px`, `pointing_error_p95_px`, `pointing_error_mean_mrad`, `targets_met` and
`verdict`, plus a
`targets` array giving the measured value, the requirement and a verdict for each of the five.

**Each run states its own camera under `geometry`**, sensor, field of view, angular scale and
slew cap, and its `mean_tracking_error_mrad` is converted at that scale, so a scenario file with
its own sensor is not reported at the default one. The top-level `geometry` is the camera the
runs share: the default when none states one, and `null` when runs on different cameras share a
log, with `target_in_angle` null beside it. A run that states none, as the window's do, has
`null` in its own `geometry` and the top-level one applies.

Two conventions worth knowing:

- **`null` means unavailable, not zero.** If a run never achieves lock there is no error to
  report, and the field is `null` rather than a fabricated value or a `NaN` token that strict
  JSON parsers reject. The key is always present.
- **`acquisition_time_s` of `null` means the beacon was never acquired**, which is different
  from acquiring instantly.

### 6.3 Three numbers worth understanding

**Simulation duration is not processing time.** Duration is how much simulated time a run
covers, always `frames / 30`. Processing time is how long your computer took. A 20 s
simulation that processes at 56 FPS takes about 10.7 s of wall clock.

**FPS is the only hardware-dependent target.** The other four reproduce to the last decimal
across machines and operating systems. Throughput moves with machine speed and load, so a
slow or busy machine can miss the 20 FPS target on scenarios that pass everywhere else. The
technical report's section 6 covers this and gives measured figures at both ends.

**Controller saturation is the diagnostic.** It is the fraction of locked frames in which the
gimbal was commanded at its slew cap. A few percent is normal. A high value means the
controller is no longer regulating, and it usually explains a large tracking error rather than
being a second independent symptom.

### 6.4 Calling the log from your own code

```python
from reporting.performance_log import write_performance_log
from core.fsoc_spike import Scenario, run

results = [run(Scenario("my test", motion="circular"))]
json_path, summary_path = write_performance_log(results)
```

`build_log(results)` returns the document and `summarise(log)` returns the text, if you want
either without writing files. `run()` returns a summary only. `trace(Scenario(...))` from
`reporting.performance_log` returns `run()`'s values exactly plus `rows`, `rmse_px`, `geometry`
and `screen_px`, and writes nothing itself; pass its results to `write_performance_log()`, and
that call writes a per-frame CSV and three charts for each and fills in RMSE. `export_centroid_track(source, path)` traces an
external source and writes its own CSV, with no summary.

### 6.5 The per-frame log

Every run of `python reporting/performance_log.py` also writes one CSV per scenario,
`frames_<scenario>.csv`, beside the two files above: one row per frame, the centroiding log both
Benchmark bands name. So does any `trace()` result passed to `write_performance_log()`. A plain
`run()` result gets none, and that includes the scenario runs the window saves; a video run in the window writes this CSV as `video_centroids.csv`, section 5.4. `performance_log.json` names each run's
file under `per_frame_log` and describes every column under `per_frame_log_columns`, so the
summary explains the CSV without this manual.

| Column | Meaning |
|---|---|
| `frame`, `time_s` | frame index from 0, and its time in seconds |
| `locked` | 1 when the tracker holds lock, 0 when it does not |
| `snr` | detector signal-to-noise; empty when nothing was detected |
| `centroid_x_px`, `centroid_y_px` | what the detector measured; empty when nothing was detected |
| `track_x_px`, `track_y_px` | the position the tracker reports; empty when not locked |
| `truth_x_px`, `truth_y_px` | ground truth; **the columns are absent** when there is none |
| `error_px` | track to truth on locked frames; **absent** when there is no truth |

Three things to read carefully:

- **A missing centroid means different things depending on `locked`.** On a locked row the
  tracker is coasting through a frame with no detection; on an unlocked row the beacon is lost.
- **Error is measured from the track, not the centroid**, because the track is what the system
  reports and hands on. `error_px` is exactly the distance from `track` to `truth`.
- **On a supplied video the truth and error columns are not in the file at all**, not zeros,
  not blanks, because nothing in a recording says where the beacon really was.

### 6.6 The charts

Beside each run's CSV the log draws three PNGs, 1280 x 720 px, named after the run as the CSV
is:

| File | What it shows |
|---|---|
| `error_vs_time_<scenario>.png` | tracking error on locked frames against time, with ISRO's 10 px target as a dashed red line; bands are green where the tracker holds lock and red where it does not, every unlocked frame (the search before the first lock, the forced dropout and any loss); the target loss on the targets chart counts only frames where the beacon is visible, so the red bands can be longer than that loss |
| `trajectory_<scenario>.png` | the beacon's ground truth (grey) and the track (blue) on the annexure's 2000 x 2000 px screen, with the start circled and the first locked frame boxed |
| `targets_<scenario>.png` | ISRO's five targets as bars of measured over required, the requirement drawn as a line, each marked met or not met |

`performance_log.json` names them under `charts`, and the summary lists them. A run with no
ground truth, such as a supplied video, gets no charts, as its CSV gets no error column. A plain
`run()` result gets none either, and that includes the runs the window saves.

Two things to read carefully:

- **The trajectory is on the screen, not in the camera.** Camera pixels are mapped through the
  pan and tilt each frame was drawn at, and at the scale of the field it was drawn at: a random
  start's search frames are the 12.5 deg field's. Camera jitter and platform motion, which pan
  and tilt do not measure, stay in both curves, which is why the compound worst case's truth is
  jagged.
- **The error axis stretches to the largest error.** It runs from 0 to a round number at least
  twice the target, so the 10 px line sits low on a run that misses the target by a wide margin, as the
  compound worst case does.

The summary's **RMSE** is computed from the same `error_px` values as the mean, so it always
sits between the mean and the maximum. It is often well above the mean: across the twelve
published runs it is 1.1 to 4.3 times the mean, because the errors are small most of the time
with transients on top, and RMSE weights the transients. Watch `snr` on a video: if the file is
heavily compressed, SNR is the field that falls while lock and loss still look healthy.

---

## 7. Troubleshooting

**`ModuleNotFoundError: No module named 'numpy'`**, the virtual environment is not active,
or you are on the Windows Store `python3` stub. Activate the environment and use `python`.

**`ModuleNotFoundError: No module named 'core'`**, run from the repository root, not from
inside `core/`. The scripts in `core/` are the exception and expect `cd core` first, as
section 3 shows.

**`cannot track FILE.mp4: No video decoder is installed`**, install it with
`python -m pip install av`. Only video input needs it; everything else runs without it.

**`cannot run FILE: disturbances.noise_std_dev must be 0.0 to 20.0, got 35`**, a scenario file
asks for something outside the allowed range, here noise above the annexure's maximum of 20. The
message names the field and, on the next line, quotes the annexure's range. `unknown field(s)`
means a name that is not in the table in section 4.1, often a typo, and `missing required
field(s)` names the fields to add. Nothing ran and nothing was written; fix the file and re-run.

**`ModuleNotFoundError: No module named 'tkinter'`**, only the graphical interface needs it.
It ships with Python on Windows and macOS; on Debian or Ubuntu install `python3-tk`. Nothing
in sections 3, 4 or 6 depends on it.

**Open MP4… is greyed out**, the PyAV decoder is not installed, and the window says so under
the parameter fields. Install it with `python -m pip install av`, or use the executable, which
bundles it. The simulator works without it.

**Start is greyed out after choosing learned**, the learned spot scorer is training, once per
session, about 20 s, and the window says when it is ready. If it says it could not train,
choose `learned` again to retry, or `classical` to run without it.

**The GUI window shows fewer than 20 display FPS**, that is display FPS, not the scored
throughput. Section 5.3 explains the difference; the number ISRO's target applies to is the
processing rate, and both are reported separately for that reason.

**`verify.py` reports "no measured value moved"**, a scenario produced a different number
from the committed baseline. The simulation is deterministic, so this is a real behavioural
change, not noise. Find what changed; do not update the baseline to silence it.

**`verify.py` reports "lane boundary could be determined"**, the lane check needs
`origin/main`. Run `git fetch origin` and try again. A check that cannot run is not a pass.

**Throughput below 20 FPS**, close other programs and re-run. Throughput depends on machine
load, and `verify.py` reports it locally without rejecting a run on it for that reason. If it is still
low, that is a real result for your hardware and section 6.3 explains what it does and does
not mean.

**The scenario suite seems to hang**, it is not hanging. A full run is about three minutes
and `acquisition_cdf.py` is considerably longer; that one prints progress as it goes.
