# BeaconBench

**A virtual camera that finds and tracks a moving optical beacon**, built for Smart India
Hackathon 2026, problem statement 26169 (ISRO / Department of Space): *"Development of an
AI-Based Virtual Camera Tracking System for Coarse Alignment of Mobile Free Space Optical
Communication (FSOC) Terminals"*.

BeaconBench simulates a pan-tilt camera looking at a sky with a beacon in it, injects the
disturbances a mobile optical link faces (atmospheric turbulence and scintillation, sensor
noise, camera jitter, platform motion, low light), closes a detect, track and point loop
around the beacon, and grades every run automatically against ISRO's five performance
targets. It can also bypass the simulated camera and track a supplied `.mp4` video.

![The BeaconBench window tracking a beacon through 10% salt-and-pepper noise, the annexure maximum](docs/submission/prototype/s2-scenario-live.png)

*The packaged executable tracking through 10% impulse noise, the maximum in ISRO's parameter
table: 0.14 px mean error. Real screen capture, not a mock-up.*

## What it does

- **Simulated sensor and sky.** A configurable field of view, slew limit and sensor; a
  Gaussian or square beacon; turbulence and scintillation set by Rytov variance; haze, fog
  and rain; Gaussian, Poisson and impulse noise. A Kolmogorov / von Kármán phase-screen
  generator is validated against theory separately, but not yet wired into the scenarios.
- **Detection.** A classical detector with sub-pixel centroiding by default, and three optional AI detectors, all in plain NumPy and trained on synthetic
  data: a logistic spot scorer (0.9965 accuracy on 8,000 held-out patches), a CNN that
  re-ranks candidate peaks, and an MLP verifier that sets how far the tracker trusts a
  detection. The default switches on the verifier's gate only in low light.
- **Tracking and pointing.** A filtered tracker with confirm-on-three-detections, restarts
  after a gap or a fast reversal, and a pan-tilt controller that keeps the beacon centred.
  For a beacon that starts outside the view, a full-screen search with a hand-over to the
  narrow tracking field.
- **Identity.** With an identical distractor in view, an identity detector keeps the lock on
  the designated target: wrong-target frames fall from 44.28% to 0.00%.
- **Real-time window.** A Tkinter GUI with live metrics, a tracking-error chart, a 3D mission
  view, live disturbance controls, a scenario builder, and a "Run 100 starts" button that
  estimates the chance of meeting each target.
- **Video input.** Benchmark Performance-2 supplies `.mp4` files instead of a camera;
  BeaconBench reads them and exports the per-frame centroid as CSV.
- **Automatic performance logs.** Every run writes the annexure's fields, per-frame CSVs and
  charts (error over time, the track on screen, each target against its limit).
- **Bring your own tracker.** `core/bench.py` scores any tracking algorithm on the same
  scenarios and targets through a small plug-in interface.

Runtime dependencies are NumPy and Pillow, plus PyAV for `.mp4` input only. No GPU, no
cloud, no internet, no external dataset, no downloaded model. A standalone Windows
executable is built with PyInstaller (`packaging/`).

## Results

Measured on the committed code. The simulation is seeded and deterministic, so every
accuracy figure below reproduces to the last decimal on Windows and Linux; throughput depends
on the machine.

| ISRO target | Result |
|---|---|
| Mean tracking error 10 px or less | 0.09 px in the best scenario; 3.88 px in the compound worst case, every disturbance at its maximum at once |
| Target loss under 5% | met by all 12 scenarios on the frames where the beacon is visible; 11 of 12 counting the forced blackout, the worst case at 5.83% |
| Re-acquisition 1 s or less | 0.80 s after a forced dropout |
| Throughput 20 FPS or more | 54 to 62 FPS end to end on 2000 x 2000 px video |
| Acquisition 2 s or less | 0.07 s with the beacon in view; for a full-screen search see the limits below |

- **Held out:** 159 of 161 test cells on seeds never used for tuning meet all four
  machine-independent targets (160 of 161 on visible-frame loss).
- **ISRO's default scenario** (a random start on a 2000 x 2000 px screen, searched for, then
  tracked): 74 of 80 runs acquire within 2 s at the default 5 deg/s slew, and 80 of 80 at
  10 deg/s.

### Known limitations

These are published on purpose rather than tuned away:

- **Full-screen acquisition misses the 2 s target.** Over 500 random spawns, 29.8% are
  acquired within 2 s at 5 deg/s and 49.4% at 10 deg/s; searching with a 12.5 deg field and
  handing over to the tracking field reaches 89.2% of 120.
- **The compound worst case** passes on visible-frame loss (1.93%) but fails strict loss,
  5.83% over all frames, at 36.5% controller saturation.
- **Video compression costs accuracy.** At H.264 quality 18 the round trip adds 0.001 px
  (0.363 px mean error); at quality 28 the mean error is 7.309 px.
- **It is a simulation.** Apart from a short test on phone footage of a light at night, it
  has not run against a real FSOC terminal.

## Quick start

Requires Python 3.11 or newer.

```bash
python -m pip install numpy pillow    # add av to read .mp4 video
python gui/main.py                    # the real-time window
```

Headless runs:

```bash
cd core
python fsoc_spike.py          # the disturbance scenario grid and the external-video path
python acquisition_cdf.py     # 500 random spawns with a full-screen search (slow)
cd ..
python reporting/performance_log.py --outdir out    # performance log, per-frame CSVs, charts
python -m core.bench --plugin core.plugins_example --scenario 12 --starts 20 --out bench-out
```

The last command scores the example plug-in in `core/plugins_example.py`; point `--plugin`
at your own module to benchmark another tracker. On Windows use `python`, not `python3`.

## Verification

```bash
python verify.py
```

One command, and CI runs the same file on every pull request. It runs the scenario suite and
compares every measured value against `baseline/scenario_baseline.json` exactly, checks the
published claims (including that the worst case is still reported as failing), checks
dependencies against an allowlist, compiles everything, and runs every command this README
and the user manual document. A pull request that edits the baseline must say which value
moved and why.

The documents are checked the same way: `docs/check_provenance.py` traces the technical
report's numbers to committed files, and `docs/submission/check_freeze.py` traces every
number in the submission to the file and line that holds it.

## Repository layout

| directory | contents |
|---|---|
| `core/` | the tracking system: scene and sensor simulation, detectors, tracker, controller, search, scenario files, studies |
| `gui/` | the real-time window, `python gui/main.py` |
| `reporting/` | the automatic performance log, per-frame logs and charts, and a truth comparison for supplied video |
| `scenarios/` | the twelve grid scenarios in the annexure's own field names, ISRO's default random-start scenario, and a user-defined path example |
| `baseline/` | committed reference results that `verify.py` compares against |
| `docs/` | the technical report, the user manual, the submission documents and the source records they cite |
| `packaging/` | the PyInstaller build of the standalone executable and its release smoke test |

## Documentation

- [Technical report](docs/technical-report.md): problem, architecture, algorithms, results and
  limits, with every number traced in Appendix A
- [User manual](docs/user-manual.md): installation, the scenario file format, every parameter
  with its unit and range, the window, and how to read the performance log
- [SIH presentation (PDF)](docs/submission/national-draft.pdf)

## Team

Built by a team for Smart India Hackathon 2026:
[@nilaymastaadmi](https://github.com/nilaymastaadmi),
[@El3ctricDuD3](https://github.com/El3ctricDuD3) and
[@BitGitBot](https://github.com/BitGitBot).
