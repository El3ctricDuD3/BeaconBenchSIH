# Requirements traceability: PS 26169 and its annexure

One row per requirement of PS 26169's statement and annexure: the five targets, the parameter table, the scored bands and the deliverables. Each row says where BeaconBench meets it, with the file and line that hold the evidence on main at `caea801`, and a status.

**35 requirements: 28 met, 7 partly, 0 not met. Every row is traced to a file.**

Statuses use the targets' own thresholds and our current definitions: target loss counts every frame, including a forced 0.9 s dropout, and re-acquisition is timed from the loss of lock. TASK-A24 (#75) adds loss on visible frames and re-acquisition from the beacon's return. Rows marked partly say what is missing. The deck and the portal text may quote the counts above; `docs/submission/FREEZE-TABLE.md` still governs every number they quote.

## 1. The five performance targets

| # | Requirement | Where BeaconBench meets it | Status |
|---|---|---|---|
| 1.1 | Acquisition time, 2 s or less | Target set at `core/fsoc_spike.py:1325`. Beacon in view: 0.07 s in all 12 scenarios (`baseline/scenario_baseline.json:6`). From a random start in the application, 20 held-out starts on the four mandatory motions: 80 of 80 runs within 2 s at 10 deg/s (`baseline/annexure_default.json:2886`), 74 of 80 at the default 5 deg/s (`baseline/annexure_default.json:128`), 16 of 20 starts on every motion against a pre-registered 17 (`baseline/annexure_default.json:143`). Studies: 29.8% of 500 spawns at 5 deg/s (`baseline/acquisition_cdf.json:15`), 89.2% of 120 at a 12.5 deg field (`baseline/wide_fov_acquisition.json:102`) | partly: met in view and at 10 deg/s; 6 of 80 runs miss at the default 5 deg/s |
| 1.2 | Mean tracking error, 10 px or less | 11 of 12 scenarios; best 0.09 px (`baseline/scenario_baseline.json:18`). Random walk under low light fails at 10.84 px (`baseline/scenario_baseline.json:40`). Measured as the tracker's reported position against the true beacon, on locked frames | partly: 11 of 12 scenarios |
| 1.3 | Target loss, under 5% | 11 of 12 scenarios at 4.33%, counting every frame including a forced 0.9 s dropout (`baseline/scenario_baseline.json:10`). The compound worst case, every annexure maximum at once: 5.83% (`baseline/scenario_baseline.json:120`). TASK-A24 (#75) adds loss on visible frames | partly: 11 of 12 scenarios |
| 1.4 | Re-acquisition time, 1 s or less | 12 of 12 scenarios; 0.80 s after the forced dropout, timed from the loss of lock (`baseline/scenario_baseline.json:11`) | met |
| 1.5 | Throughput, 20 FPS or more | 84 to 100 FPS at 640 x 480 on a quiet CI runner (`.github/workflows/regression.yml:42`). 2000 x 2000 video end to end: median 26.80 FPS of 5 held-out videos on one laptop (`baseline/fullscreen_video_a12.json:12`), slowest 18.34 (`baseline/fullscreen_video_a12.json:16`) | partly: depends on the machine; the slowest 2000 x 2000 video ran below 20 FPS |

## 2. The annexure's parameter table

| # | Requirement | Where BeaconBench meets it | Status |
|---|---|---|---|
| 2.1 | Screen size (min.) 2000 x 2000 px | `WORLD_PX = 2000` (`core/fsoc_spike.py:96`); scenario field `scene.world_width_px`, 2000 to 20000 (`core/scenario_io.py:120`) | met |
| 2.2 | Focal plane array 640 x 480 px (default) | `camera.screen_width_px` and `camera.screen_height_px`, default 640 x 480 (`core/scenario_io.py:102`) | met |
| 2.3 | Camera FOV user-defined, default 4 x 3 deg | `camera.fov_x_deg`, 0.5 to 60 deg, default 4 (`core/scenario_io.py:100`); the vertical field follows from the sensor's 4:3 | met |
| 2.4 | Initial camera position: centre of the screen | Always the centre (`core/scenario_io.py:132`) | met |
| 2.5 | Initial target location: user-defined, default random | `scene.initial_target_location`: `random` or `[x, y]`, and the run searches for it first (`core/scenario_io.py:129`). The annexure's default scenario is `scenarios/annexure-default/annexure-default-random-start.json` and the window's scenario 12 (`gui/main.py:47`). A file that leaves the field out starts on its motion's path, as every file before TASK-A14 did, and the window opens on scenario 0 | partly: random is supported and is scenario 12, but not the default of a file or of the window |
| 2.6 | Max pan/tilt speed 5 to 10 deg/s, default 5 | `camera.max_pan_tilt_speed_deg_s`, 5 to 10, default 5 (`core/scenario_io.py:106`) | met |
| 2.7 | Target motion: at least four, straight line, circular, figure of 8, random | `target.motion` (`core/scenario_io.py:60`). Measured: straight 0.09 px (`baseline/scenario_baseline.json:18`), circular 0.12 px (`baseline/scenario_baseline.json:7`), figure of 8 0.44 px (`baseline/scenario_baseline.json:29`); random in clear air holds on 10 of 10 held-out seeds (`tasks/TASK-C10.md:358`) | met |
| 2.8 | Target motion, optional: spiral, sinusoidal, user-defined | Spiral and sinusoidal (`core/fsoc_spike.py:52`), 0.48 px and 0.27 px (`docs/sources/shape-motion-results.txt:42`, `docs/sources/shape-motion-results.txt:44`). A user-defined path is not supported | partly: 2 of the 3 optional motions |
| 2.9 | Target shape: user-defined, default square | `gaussian` and `square` (`core/fsoc_spike.py:59`). Published figures use the Gaussian spot, by design (technical report, section 7); the square, flux-matched, met every target on 9 of 12 before TASK-A19, as the Gaussian did (`docs/sources/shape-motion-results.txt:43` and the table above it) | partly: the square runs and is measured, but is not the default |
| 2.10 | Target size 5 to 20 px, default 10 x 10 | `target.size_px`, 5 to 20, default 10 (`core/scenario_io.py:69`); measured at 5 px, 0.16 px (`baseline/scenario_baseline.json:95`), and at 20 px, 0.21 px (`baseline/scenario_baseline.json:106`) | met |
| 2.11 | Number of targets: 1 mandatory, multiple optional | `target.number_of_targets`, 1 to 8 (`core/scenario_io.py:71`). With an identical distractor, the opt-in identity detector locks the wrong target on 0.00% of frames (`baseline/multi_target_results.json:30`) | met |
| 2.12 | Atmospheric conditions: clear, haze, fog, rain, low light | `disturbances.atmospheric_condition` (`core/scenario_io.py:76`); one scenario each: 0.09 px in haze, 0.44 px in rain (`baseline/scenario_baseline.json:29`), 0.36 px in fog (`baseline/scenario_baseline.json:51`), and low light as row 1.2 | met |
| 2.13 | Noise: standard deviation up to 20 | `disturbances.noise_std_dev`, 0 to 20 (`core/scenario_io.py:78`); at 20 in the compound worst case, 3.88 px (`baseline/scenario_baseline.json:117`) | met |
| 2.14 | Noise types: Gaussian, Poisson, salt and pepper | `disturbances.poisson_noise` beside Gaussian noise and salt and pepper (`core/scenario_io.py:82`); fog with Poisson noise, 0.36 px (`baseline/scenario_baseline.json:51`) | met |
| 2.15 | Salt and pepper, about 10% of the image | `disturbances.salt_pepper_fraction`, 0 to 0.10 (`core/scenario_io.py:80`); at 10%, 0.14 px and 4.33% loss (`baseline/scenario_baseline.json:62`); 40 of 40 held-out runs (`baseline/hard_conditions.json:16`) | met |
| 2.16 | Camera jitter up to +/-20 px/frame | `disturbances.camera_jitter_px_per_frame`, 0 to 20 (`core/scenario_io.py:84`); at 20 px/frame, 0.92 px and 4.33% loss since TASK-A19 (`baseline/scenario_baseline.json:73`); 39 of 40 held-out runs (`baseline/hard_conditions_a19.json:17`) | met |
| 2.17 | Platform motion: linear by default and mandatory, up to +/-20 px/frame; optional circular, random, spiral, figure of 8 | `disturbances.platform_motion` (`core/fsoc_spike.py:73`) and `platform_motion_px_per_frame`, 0 to 20; linear at 20 px/frame, 6.44 px, p95 50.66 px (`baseline/scenario_baseline.json:128`); 20 of 20 held-out runs from 5 to 20 px/frame (`tasks/TASK-C10.md:296`) | met |
| 2.18 | AI methods, if used | Opt-in: `classical` (default), `learned`, `cnn` (`core/fsoc_spike.py:67`); the learned scorer holds 0.9965 accuracy on 8,000 held-out patches (`baseline/ai_scorer_results.json:346`) | met |

## 3. The scored bands

| # | Requirement | Where BeaconBench meets it | Status |
|---|---|---|---|
| 3.1 | Functional Verification: all mandatory functions, operational success, GUI | The window, `gui/main.py`, with the five targets live on screen and every scenario above, packaged as one executable (`packaging/build.ps1:13`) | met |
| 3.2 | Benchmark Performance-1: "Each team will be given few scenarios" | Scenario files in the annexure's own parameter names load and run (`core/scenario_io.py:8`): `python reporting/performance_log.py --scenario FILE`, or the window | met |
| 3.3 | Benchmark Performance-1: "Log of centroiding error" | A per-frame CSV per run, `frames_<scenario>.csv`: centroid, track, truth and error (`reporting/performance_log.py:93`) | met |
| 3.4 | Benchmark Performance-1: automatically generated performance logs, with the named fields | `performance_log.json` and `performance_summary.txt` on every run, carrying simulation duration, FPS, acquisition time, average and maximum tracking error, lock retention rate and processing time (`reporting/README.md:47`) | met |
| 3.5 | Benchmark Performance-2: .mp4 video at 30 fps, a complete screen, taken as input with the PTZ camera bypassed | `VideoFrameSource` (`core/video_io.py:243`); `python reporting/performance_log.py --video FILE` (`reporting/performance_log.py:702`) and the window's Open MP4 (`gui/main.py:154`); pointing is disabled on a recording | met |
| 3.6 | Benchmark Performance-2: centroiding error against predefined values, RMSE and timing | The per-frame centroid track is exported as CSV (`gui/main.py:375`) for comparison against the values ISRO holds; a recording has no truth, so no error is invented. Our own H.264 round trip: 0.363 px mean, 0.883 px RMSE at crf 18 (`GAPS-AGAINST-THE-RUBRIC.md:67`) | met: the comparison itself is ISRO's |
| 3.7 | Technical Evaluation: problem understanding, architecture, algorithms, AI and CV, novelty, documentation | `docs/technical-report.md`, sections 1 to 8, with a provenance row for every number (Appendix A) | met: judged by the evaluators |

## 4. The mandatory deliverables

| # | Requirement | Where BeaconBench meets it | Status |
|---|---|---|---|
| 4.1 | Standalone executable | `BeaconBench.exe`, one file, built by PyInstaller (`packaging/build.ps1:13`) | met |
| 4.2 | Modular source code | `core/` (tracking), `gui/` (window), `reporting/` (performance log), `docs/`; `python verify.py` checks lane boundaries and dependencies on every change | met |
| 4.3 | Technical report | `docs/technical-report.md`, 15 pages by `python docs/page_count.py` | met |
| 4.4 | User manual | `docs/user-manual.md` | met |
| 4.5 | Automatic performance log | `reporting/performance_log.py`, run by the window at the end of every run and from the command line | met |
