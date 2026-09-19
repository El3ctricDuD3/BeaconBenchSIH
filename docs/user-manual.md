# BeaconBench user manual

Software testbed for SIH 2026 problem statement 26169, ISRO / Department of Space: an
AI-based virtual camera tracking system for coarse alignment of mobile free space optical
communication terminals.

This manual covers installation, running the software, every configurable parameter, and how
to read the performance log. For what the system does and how well it does it, see
[the technical report](technical-report.md).

> **Section 5, the GUI, is not written yet.** The graphical interface is TASK-B3 and has not
> merged. That section is a placeholder and says so rather than describing an interface that
> does not exist. Everything else in this manual is complete and verified.

---

## Contents

1. [Requirements](#1-requirements)
2. [Installation](#2-installation)
3. [Running the software](#3-running-the-software)
4. [Parameter configuration](#4-parameter-configuration)
5. [The graphical interface](#5-the-graphical-interface) — *pending TASK-B3*
6. [Reading the performance log](#6-reading-the-performance-log)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. Requirements

| | |
|---|---|
| Python | 3.9 or later. Verified on 3.13 in CI and 3.14.6 locally |
| Packages | NumPy and Pillow. Nothing else |
| Disk | under 50 MB including the virtual environment |
| Network | none, at runtime |
| GPU | none |
| Dataset | none. Every scene is generated |

The dependency list is deliberately this short, and `verify.py` enforces it: a run fails if
any module outside NumPy, Pillow, `tkinter` and the standard library is imported by shipped
code. Matplotlib is permitted inside a guarded block in `core/acquisition_cdf.py` for drawing
a chart, and that script runs without it.

Windows, Linux and macOS all work. The eleven scenarios produce identical values on Windows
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

**5. Confirm it works.**

```bash
python -c "import numpy, PIL; print(numpy.__version__, PIL.__version__)"
```

**On Windows use `python`, not `python3`.** The Microsoft Store stub installed at `python3`
has no NumPy and will fail at the first import.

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

One result from that run is worth more than the installation check itself. The clean
environment resolved **NumPy 2.5.3**, while `baseline/` was produced on **2.5.2**, and the
`no measured value moved` check still passed: every scenario matched the committed baseline
exactly across that version change. **A fresh install reproduces the published numbers, not
merely runs.** That is the property the determinism argument in the technical report depends
on, and it had not previously been tested against a different NumPy build.

---

## 3. Running the software

Every command below is run from the repository root with the virtual environment active,
unless it says otherwise.

### The eleven disturbance scenarios

This is the main measurement. It runs the tracker against eleven disturbance combinations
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

Writes `reporting/out/performance_log.json` and `reporting/out/performance_summary.txt`.
Section 6 explains how to read them. To run a single scenario instead of all twelve:

```bash
python reporting/performance_log.py --only worst
python reporting/performance_log.py --outdir some/other/directory
```

### The other experiments

```bash
cd core
python test_finite_screen.py   # turbulence against Kolmogorov theory, about 30 s
python tune_subharmonics.py    # how many subharmonic levels the generator needs
python ai_scorer.py            # classical versus learned scorer across all scenarios
python acquisition_cdf.py      # 500 random spawns on the full screen. Slow
python make_evidence.py        # evidence_panels.png and a performance log
```

`acquisition_cdf.py` is the slowest by a wide margin and prints progress as it goes.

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

### 4.1 Scenario parameters

A scenario is a `Scenario` object in `core/fsoc_spike.py`. These are the parameters you change
to define a new test case. **Ranges below are the annexure's specification; the code does not
validate them**, so a value outside the range will run and produce a number that is simply not
comparable to the published results.

| Parameter | Unit | Default | Valid range | What it does |
|---|---|---|---|---|
| `name` | — | required | any string | Label used in the output table and the log |
| `motion` | — | `circular` | `straight`, `circular`, `figure8`, `random` | Beacon trajectory |
| `atmosphere` | — | `clear` | `clear`, `haze`, `fog`, `rain`, `lowlight` | Atmospheric preset, see 4.3 |
| `noise_sigma` | grey levels | 6.0 | 0 to 20 | Gaussian sensor noise standard deviation. 20 is the annexure maximum |
| `salt_pepper` | fraction | 0.0 | 0.0 to 0.10 | Fraction of pixels set to black or white. 0.10 is the annexure maximum |
| `poisson` | — | `False` | `True`, `False` | Adds shot noise |
| `jitter_px` | px/frame | 0.0 | 0 to 20 | Camera jitter. 20 is the annexure maximum |
| `platform_px` | px/frame | 0.0 | 0 to 20 | Platform motion. 20 is the annexure maximum |
| `spot_px` | px | 10.0 | 5 to 20 | Beacon spot diameter. The annexure default is 10 x 10 |
| `duration_s` | s | 20.0 | above 0 | Simulated run length. 20 s is 600 frames at 30 FPS |
| `induce_loss_at_s` | s | 10.0 | 0 to `duration_s` | When to force an occlusion, so re-acquisition can be measured |
| `seed` | — | 0 | any integer | Random seed. The same seed reproduces the run exactly |

Defining a scenario:

```python
from core.fsoc_spike import Scenario, run, fmt

sc = Scenario("my test", motion="figure8", atmosphere="fog",
              noise_sigma=14, salt_pepper=0.05, spot_px=8.0, seed=3)
print(fmt(run(sc)))
```

### 4.2 Fixed system geometry

These describe the modelled camera and gimbal. They are constants in `core/fsoc_spike.py`
rather than per-scenario settings, because changing one changes what every published number
means. **Changing any of these invalidates comparison against `baseline/`.**

| Constant | Unit | Value | Meaning |
|---|---|---|---|
| `W`, `H` | px | 640, 480 | Sensor resolution, the annexure's |
| `FOV_X_DEG` | deg | 4.0 | Horizontal field of view. Vertical follows at 3.0 |
| `DEG_PER_PX` | deg/px | 0.00625 | Angular scale, derived |
| `URAD_PER_PX` | microrad/px | 109.08 | The same scale in microradians, derived |
| `FPS_NOMINAL` | FPS | 30.0 | Simulated frame rate. Not the processing rate |
| `DT` | s | 0.0333 | Frame interval, derived |
| `MAX_SLEW_DEG_S` | deg/s | 5.0 | Gimbal slew cap. The annexure allows 5 to 10; the tight end is used |
| `GIMBAL_LIMIT_DEG` | deg | 2.5 | Gimbal travel limit either side of centre |

At this geometry ISRO's 10 px tracking target is **1.091 mrad**, and one frame of correction
at the slew cap moves the beacon **26.7 px** across the sensor.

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
| `n_runs` | `acquisition_cdf.py` | — | 500 | Number of random spawns |
| `P` | `ai_scorer.py` | px | 21 | Candidate patch size |
| `TOPK` | `ai_scorer.py` | — | 6 | Candidates scored per frame |
| `SCORE_FLOOR` | `ai_scorer.py` | — | 0.5 | Below this a candidate is rejected |
| `DELTA` | `test_finite_screen.py` | m | 0.005 | Phase screen sample spacing |
| `R0` | `test_finite_screen.py` | m | 0.05 | Fried parameter |
| `LEVELS` | `test_finite_screen.py` | — | 5 | Subharmonic levels, chosen by measurement |

### 4.5 Command-line options

| Script | Option | Meaning |
|---|---|---|
| `verify.py` | `--lane b\|c` | Also check the branch stayed inside that lane's directories |
| | `--fps-floor N` | Minimum acceptable throughput. Default 20, ISRO's target |
| | `--enforce-fps` | Fail on the floor instead of warning. CI passes this |
| | `--base REF` | Git ref to diff against for the lane check. Default `origin/main` |
| | `--update-baseline` | Rewrite the committed baseline. Lane A only, and deliberately |
| `reporting/performance_log.py` | `--outdir DIR` | Where to write both artefacts |
| | `--only TEXT` | Run only scenarios whose name contains this |
| `docs/page_count.py` | `--min N`, `--max N` | Acceptable page range. Default 10 and 15 |
| | `--no-pdf` | Count pages without writing the PDF |
| `docs/check_provenance.py` | `--self-test` | Run the checker's own regression tests |

---

## 5. The graphical interface

**Not yet written. This section is blocked on TASK-B3.**

The graphical interface does not exist in the merged software at the time of writing, so
there is nothing to describe. This placeholder is deliberate: a manual that described a
planned interface would be wrong on the day someone tried to follow it, and the task file
requires this section to describe the GUI "as TASK-B3 actually merged it, not as planned".

When TASK-B3 merges, this section will cover each control and readout, and the pull request
will state the commit hash of the `gui/` it documents.

Until then the software is run from the command line, as section 3 describes. Nothing in
sections 1 to 4 or 6 depends on the interface.

---

## 6. Reading the performance log

Running `python reporting/performance_log.py` writes two files side by side into
`reporting/out/`.

### 6.1 The human-readable summary

`performance_summary.txt` is the one to open first. It needs no tooling and shows pass or
fail directly.

It opens with a table, one line per scenario, then a list naming every scenario that missed a
target and which target it missed. Four of the twelve are expected to appear in that list;
see the technical report for why they are published rather than removed.

Then one block per scenario:

```
SCENARIO: baseline clear circular
VERDICT:  PASS  (5/5 ISRO targets met)

  ISRO target                   measured        required   verdict
  ----------------------------------------------------------
  acquisition time                0.07 s          <= 2 s   PASS
  mean tracking error            0.12 px        <= 10 px   PASS
  target loss                     4.33 %           < 5 %   PASS
  re-acquisition time             0.80 s          <= 1 s   PASS
  throughput                    56.3 FPS       >= 20 FPS   PASS

  fields named in the problem statement
    simulation duration      20.00 s (600 frames at 30 FPS nominal)
    FPS                      56.27 (measured)
    acquisition time         0.0667 s
    average tracking error   0.12 px (0.013 mrad)
    maximum tracking error   2.70 px
    lock retention rate      95.67 %
    processing time          10.663 s total, 17.77 ms/frame
```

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
`controller_saturation_pct`, `mean_tracking_error_mrad`, `targets_met` and `verdict`, plus a
`targets` array giving the measured value, the requirement and a verdict for each of the five.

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
slow or busy machine can fail the 20 FPS target on scenarios that pass everywhere else. The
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
either without writing files.

---

## 7. Troubleshooting

**`ModuleNotFoundError: No module named 'numpy'`** — the virtual environment is not active,
or you are on the Windows Store `python3` stub. Activate the environment and use `python`.

**`ModuleNotFoundError: No module named 'core'`** — run from the repository root, not from
inside `core/`. The scripts in `core/` are the exception and expect `cd core` first, as
section 3 shows.

**`verify.py` fails on "no measured value moved"** — a scenario produced a different number
from the committed baseline. The simulation is deterministic, so this is a real behavioural
change, not noise. Find what changed; do not update the baseline to silence it.

**`verify.py` fails on "lane boundary could be determined"** — the lane check needs
`origin/main`. Run `git fetch origin` and try again. A check that cannot run is not a pass.

**Throughput below 20 FPS** — close other programs and re-run. Throughput depends on machine
load, and `verify.py` reports it locally without failing on it for that reason. If it is still
low, that is a real result for your hardware and section 6.3 explains what it does and does
not mean.

**The scenario suite seems to hang** — it is not hanging. A full run is about three minutes
and `acquisition_cdf.py` is considerably longer; that one prints progress as it goes.
