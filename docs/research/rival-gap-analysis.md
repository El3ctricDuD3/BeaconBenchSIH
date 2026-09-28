# Rival gap analysis: BeaconBench against the strongest PS 26169 entries

**28 September 2026.** Lane C research note, for lane A (Nilay) and the team.

**Scope.** The ten strongest of the 114 public PS 26169 repositories on lane A's list (#59), read in
their code, documents and committed outputs, plus LumiTrack, which holds the best claimed number on
two metrics. The other 99 READMEs were scanned only for per-metric leaders (section 1.0).

**Method.** Every rival number is the rival's own claim, read on 28 Sept and not re-run: no rival
code was cloned, run or installed. Each is traced to `file:line` in that rival's repository, with the
conditions and the metric's definition taken from its code, and marked **committed** (an output file
in the repo holds it), **doc only** (a document states it, no output is committed) or
**contradicted** (the rival's own committed output or results document disagrees). Our numbers cite the freeze-table key
and the `file:line` that `docs/submission/FREEZE-TABLE.md` gives, on main at `caea801` (Mon 28, 19:36,
after #68, A16, A17 and A19 merged). Where a number of ours has no key, the file is cited and "no key"
is said.

**Bottom line.** Most rival headline numbers come from conditions easier than the annexure's
maxima: salt and pepper at 0.2% (ASTRAQ), 1 px of jitter, a beacon that starts in view or behind a
truth-derived cue (SAT, LumiTrack, LINK-SIGHT, FSOC-PAT), a 6 or 20 deg field and a 20 deg/s mount
(ZeroDrift, ThatKJ); and four READMEs disagree with the same team's results file or committed
outputs (SAT, FSOC-PAT, LINK-SIGHT, Signal-Horizon). Like for like, we trail on three things:
acquisition from a random start at 5 deg/s (ASTRAQ 20 of 20 starts within 2 s against our
application's 16 of 20 since A16, one-sided Fisher p = 0.053; at 10 deg/s ours is 20 of 20 too),
2000 x 2000 video speed (SAT about 93 FPS at its p50 frame time against our 26.80 median) and video
tracking after a dropout (ASTRAQ re-acquires in 0.47 s where our worst error is 101.94 to 862.33 px).
We lead on held-out seeds, on salt and pepper at 10% and linear platform motion at 20 px/frame
measured in closed loop (0.14 px and 6.44 px; no rival publishes either on held-out seeds), on
identity under an identical distractor, and on sample sizes. The largest avoidable risk is
definitional: we report the filter's estimate error, loss over all frames and re-acquisition from
losing lock, while most rivals report boresight error, loss over visible frames after lock and
re-acquisition from the beacon's return. Loss and re-acquisition are in hand: A24 (#75, open) adds
the rivals' definitions beside ours, and lane A measured 0.70% of visible frames and 0.083 s from
the beacon's return against 4.33% and 0.80 s. Error is not: since A19 our jitter row reads 0.92 px
under 20 px/frame jitter, 18 times under the 16.33 px floor SAT derives for boresight error under the
same jitter, and a judge who knows that floor will doubt the number unless its definition is printed
beside it (section 3, item 2).

**New against `research/STRATEGY.md`** (lane A's matrix, 16:10), so lane A can fold these in and skip
the rest:
1. The jitter row's definition: 0.92 px of estimate error against the 16.33 px boresight floor a
   rival derives for the same jitter (section 3, item 2; section 2, row 3).
2. A16 against ASTRAQ: at 5 deg/s 16 of 20 starts against 20 of 20, one-sided p = 0.053; at 10 deg/s
   level at 20 of 20, our slowest start 1.17 s against their 1.50 s at 5 deg/s (section 1.0).
3. Four rival READMEs disagree with their own committed outputs (sections 1.3 to 1.5), the class of
   error `check_freeze.py` prevents in ours: a line for slide 5.
4. Which annexure conditions each rival headline left out (section 1.10).
5. Techniques not yet in the plan: detector settings scheduled on SNR (section 2, row 8), modulation
   as identity, opt-in (row 9), a one-key scripted demo (row 10), velocity feed-forward (row 14).
6. How the rivals lay out results: a pass column, the command beside each number, a compliance slide
   (section 4).

### The rivals read

Each repository is pinned to the commit read on 28 Sept. A rival's `file:line` in this note opens at
`https://github.com/<repository>/blob/<commit>/<file>#L<line>`; the numbers are lane A's list on #59.

| name here | repository, commit read, and its number in lane A's list | stack | committed outputs behind its numbers |
|---|---|---|---|
| ZeroDrift | `pranshukesavmishra/SIH-2026` at [`2375ff6`](https://github.com/pranshukesavmishra/SIH-2026/tree/2375ff6b63f209821f1144a3e04d3ece19fd6c54), strongest-15 #1 | Python, PySide6, PyInstaller; ESP32 and stepper rig | Monte Carlo summary, AI training results, demo telemetry; the spec-condition run is doc only |
| ASTRAQ | `rangala-nithin15/SIH26169-ASTRAQ` at [`0e38241`](https://github.com/rangala-nithin15/SIH26169-ASTRAQ/tree/0e38241af907c49eab0ed66bcee75d25f2a133b1), #2 | React, three.js, TypeScript engine; optional Python engine; Electron | per-seed batch files and verifier evaluation in `docs/test-results/` |
| SAT | `ka1rav6/SAT-satellite-tracker` at [`173b4e6`](https://github.com/ka1rav6/SAT-satellite-tracker/tree/173b4e6e1d8515331ba25d5fb35d64e5e5cc9e54), #3 | C++20, OpenCV for decode only | one `docs/baseline/run.json`, video clips with truth, CI assertions |
| ThatKJ | `ThatKJ/FSOC` at [`8949300`](https://github.com/ThatKJ/FSOC/tree/8949300eae3dd94155ee74bd088d6409b71d20c2), #4 (team IRODOV) | C++20, OpenCV DNN, Next.js | model evaluation report |
| HORIZON | `Black-Cat-23/HORIZON` at [`f172cea`](https://github.com/Black-Cat-23/HORIZON/tree/f172ceabe668b3655b83f9b8605894e9787670b1), #5 | Python, static web UI, Unity mirrors | a 50-trial Monte Carlo JSON |
| SOLARIS | `Ankit-Raj06/FSOC_PROJECT` at [`065d8d6`](https://github.com/Ankit-Raj06/FSOC_PROJECT/tree/065d8d65790f4e84faef82531693b63cc6fcd8b3), #6 | Unity 6, native C++ | none |
| LINK-SIGHT | `bhutanisatyam-droid/LINK-SIGHT` at [`b1631ca`](https://github.com/bhutanisatyam-droid/LINK-SIGHT/tree/b1631ca5bba6e629a46c8ed14ceebe86b5adce78), #7 | Python, PySide6, ONNX Runtime | three GUI session logs |
| ASTERIA | `soham-salunkhe/Asteria` at [`b36daef`](https://github.com/soham-salunkhe/Asteria/tree/b36daef2a8dd35c7a005a353eec5927abf3e4247), #8 | React, three.js, Python | none |
| Signal-Horizon | `aryannarayan251004-sudo/Signal-Horizon` at [`291e34a`](https://github.com/aryannarayan251004-sudo/Signal-Horizon/tree/291e34a8d994fa6fabac6ed1c81060fee423f7fe), #9 | Python, OpenCV, ONNX | one run log and one HTML report |
| FSOC-PAT | `maithripagidi3284-coder/FSOC-PAT` at [`02dc28e`](https://github.com/maithripagidi3284-coder/FSOC-PAT/tree/02dc28e30f89712c911a1b02e37034cc3d55c198), #10 | Python, pygame, OpenCV | stress-test CSV and JSON |
| LumiTrack (leader) | `Ujjwal-Qubit/Run_Time_Terror` at [`449523f`](https://github.com/Ujjwal-Qubit/Run_Time_Terror/tree/449523f730c77bf5ca837e56bec4a5ed3b56701d), #29 of all 114 | Python, PySide6, React | none |

Three words used below: **estimate error** is the distance from the tracker's reported position to
the true beacon (ours); **centroid error** is the distance from the raw detection to the true beacon;
**boresight error** is the distance from the image centre to the true beacon, which is what the
pointing actually achieves.

---

## 1. Their claims against ours

### 1.0 Per-metric leaders: the best claimed number against ours

| metric | leader | their claim and conditions | ours | margin | like for like? |
|---|---|---|---|---|---|
| acquisition, random start | ASTRAQ | 20 of 20 within 2 s, mean 1.13 s, max 1.50 s; 12 deg search field zooming to 4 deg, 5 deg/s gimbal, start anywhere on the 12.5 deg screen, S&P 0.2%, jitter 1 px (`README.md:72`, `docs/test-results/batch_open-sky.txt:23`, committed) | application since A16, held-out seeds 300 to 319: at 5 deg/s 16 of 20 starts and 74 of 80 runs within 2 s, median 0.95 s, slowest 2.1 s (`baseline/annexure_default.json:143, 128, 129, 130`, no key); at 10 deg/s 20 of 20 starts and 80 of 80 runs, median 0.55 s, slowest 1.17 s (`:2901, 2886, 2887, 2888`, no key); A14 before it: 13 of 20 starts at 5 deg/s; study, 10 deg/s: 89.2% of 120, `acq_wide_within_2s_pct` (`baseline/wide_fov_acquisition.json:102`) | at 5 deg/s, 20 of 20 against 16 of 20 starts; at 10 deg/s, level | Yes on geometry. At 5 deg/s the gap is 4 starts, one-sided Fisher p = 0.053 (it was 0.004 at A14's 13 of 20); at 10 deg/s, the annexure's maximum slew, ours is 20 of 20 with a slowest 1.17 s against their 1.50 s at 5 deg/s |
| acquisition, beacon in view | LumiTrack | 0.000 to 0.033 s, start drawn within +-150 px of centre (`README.md:90`, `src/simulation/target_manager.py:139-151`, none committed) | 0.07 s (`baseline/scenario_baseline.json:6`, no key) | 1 to 2 frames | Roughly: our lock needs three consecutive detections (`lock_confirm_detections`, `core/fsoc_spike.py:731`) |
| tracking error | LumiTrack | mean 0.000 to 2.850 px; 0.0 px on a static, noiseless target (`README.md:92`, `scenarios/scenario_1_static.json`, none committed) | 0.09 px, `best_mean_error_px` (`baseline/scenario_baseline.json:18`) | 0.09 px | No: static and noiseless; their matrix peaks at S&P 8%, jitter 6 and platform 5 px/frame (`src/evaluation/matrix.py:302-395`) |
| target loss | ASTRAQ | 0.00% in 8 of 9 presets (`README.md:74`, batch files, committed) | 4.33% (`baseline/scenario_baseline.json:10`, no key); 0.70% of visible frames by lane A's measurement on `d8579dc`, recorded by A24 (#75, open) | 4.33 points; 0.70 under their definition | No: theirs is after first lock over visible frames; ours counts every frame, and a forced dropout hides 27 of 600 (4.5%) |
| re-acquisition | ASTRAQ | 0.03 s max over 40 events (`docs/test-results/batch_occlusion.txt:24`, committed) | 0.80 s, `reacquisition_s` (`baseline/scenario_baseline.json:11`); 0.083 s from the beacon's return by lane A's measurement, recorded by A24 (#75, open) | 0.77 s; 0.053 s under their definition | No: their clock starts when the beacon is visible again, ours when lock drops inside a 0.9 s outage |
| throughput, 640 x 480 | HORIZON | 2,271 FPS, algorithm step only, 440 us (`coarse-align-x/monte_carlo_benchmark_results.json:73-74`, committed) | 84 to 100 FPS on a CI runner, `throughput_ci_fps` (`.github/workflows/regression.yml:42`) | 23 to 27 times | No: no rendering in theirs. The best like-for-like is SAT, 394 FPS for a whole synthetic frame in C++ on one core (`README.md:51, 137`, doc only) |
| 2000 x 2000 video speed | SAT | p50 10.8 ms a frame (about 93 FPS), 2.70 times real time end to end (about 81 FPS) on a Core Ultra 7 256V (`tests/video/test_video_source.cpp:723`) | 26.80 FPS median of 5, slowest 18.34 (`baseline/fullscreen_video_a12.json:12, 16`) on an i7-1360P | 3 to 3.5 times | Partly: both laptops and H.264; their clip is black, linear, 6 s, no dropout; C++ against Python |
| video accuracy | SAT | centroid RMSE 0.0014 px on a noisy 640 x 480 H.264 clip, 0.1037 px on the 2000 x 2000 clip, against committed truth (`README.md:116-117`) | 0.363 px, `video_roundtrip_crf18_px` (`GAPS-AGAINST-THE-RUBRIC.md:67`); 0.729 px on clean 2000 x 2000 (`baseline/fullscreen_video.json:35`, no key) | 0.36 and 0.63 px | No: raw centroid of a box on analytic truth, against our filtered track of a Gaussian spot in haze |
| AI detection | ASTRAQ | AUC 0.9997 against 0.9817 classical; detection 98.7% against 89.9%; wrong accepts 0.59% against 8.40%; 3,879 held-out frames (`docs/test-results/verifier_offline_eval.txt:2-6`, committed) | accuracy 0.9965 on 8,000 held-out patches (`baseline/ai_scorer_results.json:273-274`); AUC and frame rates come from A17b (PR by Tue 12:00) | not computable | No: AUC and frame rates against patch accuracy |
| compound worst case | Signal-Horizon | 41 px, open defect; random motion, S&P 10%, Gaussian 15, Poisson, jitter 20, linear platform 20 px/frame, fog (`README.md:75-78`; `fsoc_engine.py:67-76`; doc only) | 3.88 px at 5.83% loss and 36.5% saturation since A19, `worst_case_error_px` (`baseline/scenario_baseline.json:117, 120, 123`); 53.25 px before (`worst_case_error_before_a19_px`) | 37 px | Close scenario; theirs is boresight RMS and uncommitted, ours estimate error; ours now meets 10 px and fails on loss |

The 99-README scan found no other leader. OptiLign's (#87 on lane A's list) 18 to 22 nrad is a
modelled fast-steering-mirror residual; its coarse gimbal RMS is 1,549 to 2,296 urad, against our
0.09 px (about 10 urad). Entry #57 (re-acquisition 0.056 s, loss 0.5%) and optinex-tracker (#52, a
live webcam, 2 ms a frame at 1280 x 720) sit behind the leaders above.

### 1.1 Acquisition (target: within 2 s)

| rival | claim | conditions and metric definition | measured how | ours |
|---|---|---|---|---|
| ASTRAQ | 1.13 s mean, 1.50 s max, 20 of 20 (`README.md:72`) | preset open-sky is the default config (`server/astraq_engine/config.py:204`): 12 deg field zooming to 4 deg at 10 deg/s (`:34-37`), gimbal 5 deg/s (`:42`), start uniform over +-5.85 deg (`target.py:42-44, 58-60`), S&P 0.2%, jitter 1 px, no platform motion (`config.py:74-80`), 15 s, seeds 1000 to 1019; acquisition runs to the first lock, 6 frames under 10 px of boresight error (`report.py:35`, `README.md:118`) | committed, `docs/test-results/batch_open-sky.txt:3-23` | application since A16: at 5 deg/s 16 of 20 starts and 74 of 80 runs within 2 s, median 0.95 s (`baseline/annexure_default.json:143, 128, 129`, no key), 13 of 20 starts before it (A14); at 10 deg/s 20 of 20 starts and 80 of 80 runs, median 0.55 s (`:2901, 2886, 2887`); study at 10 deg/s: `acq_wide_within_2s_pct` 89.2% of `acq_wide_spawns` 120, median 0.167 s (`baseline/wide_fov_acquisition.json:102, 99, 103`) |
| ASTRAQ, 4 deg only | 6.67 s mean, 12.70 s max (`README.md:86`) | wide field off, linear 0.5 deg/s; 6 of 20 within 2 s (my count of the raw file) | committed, `batch_ps-baseline.txt:3-23` | `acq_full_screen_within_2s_pct` 29.8% of 500 (`baseline/acquisition_cdf.json:15, 12`). Same physics, same answer: 30% and 29.8% |
| Signal-Horizon | 0.5 to 2.0 s, 21 scenarios, 100% lock (`README.md:66`) | 4 x 3 deg, 5 deg/s, random start, camera at centre (`fsoc_engine.py:34-54`); starts zoomed out 3.125 times so the screen's width is one frame (`:125, 422`), zooms in 0.22 times a frame once tracking (`:1462-1467`); acquisition counted at the tracking field (`:989-991`) | 1 of 21 committed: 1.533 s on a clean run (`report.html`); no results file | as ASTRAQ's row |
| ZeroDrift | about 1 s (`README.md:32-33`); Monte Carlo 64 of 64, median 1.27 s, p95 2.77 s, max 4.0 s | **Unlike ours:** their defaults were a 6 deg field and a 20 deg/s mount (`docs/PS26169_COMPLIANCE.md:24-25`); 4 Hz blinking beacon; 30 s runs | committed, `runs/mc-leo/summary.json`; the report says p95 2.66 s (`docs/technical_report.md:271`) | none comparable |
| ZeroDrift, spec run | 25.3 s, then 3.53 s after a fix (`PS26169_COMPLIANCE.md:137-138`); a 4 deg search measured 48 s (`:60`) | 4 x 3 deg, 5 deg/s, S&P 10%, beacon starts inside the first view (`scenarios/ps26169_benchmark.yaml:111-122`), platform 6 px/frame (`:170-176`), one 120 s run | doc only; shown red on their compliance slide (`docs/submission/deck_src/build_deck_v3.py:518`) | in view: 0.07 s (`baseline/scenario_baseline.json:6`, no key) |
| SAT | 0.067 s in view (`README.md:48`); a 4 deg search "cannot meet 2 s": 25 tiles, 18.7 s at 5 deg/s (`docs/RESULTS.md:57-65`) | clear, no noise, no clutter arm of a 200-run sweep | sweep log not committed (`logs/` holds only `.gitkeep`); one run, 0.0667 s (`docs/baseline/run.json`) | 0.07 s in view; our 500-spawn 4 deg search, 29.8%, is the measured form of their bound |
| LINK-SIGHT | 0.20 to 1.20 s (`README.md:170`) | **Unlike ours:** first slews to an "RF" cue, on by default, that is the truth plus 80 px Gaussian noise (`fsoc/frame_source.py:127-128, 235-243`; `fsoc/engine.py:280-299`); wall clock; lock declared 147 to 281 px off centre (log events) | 3 committed logs: 0.50, 0.17, 1.09 s | cued; no equivalent |
| FSOC-PAT | 0.23 s (EASY) to 1.72 s (SEVERE) (`README.md:120-123`) | **Unlike ours:** 60 Hz camera (`config.py:41`), target within 2.6 deg of centre (`README.md:206`), and the system is given an ephemeris prior with 0.55 deg of bias (`config.py:78-83`) | committed, `logs/stress_test_summary.csv:2-6` | cued; no equivalent |
| HORIZON | 84.0% success, median 0.11 s (`coarse-align-x/MONTE_CARLO_REPORT.md:18-19`) | own disturbances, 50 trials of 5 s (`monte_carlo_benchmark_results.json:3-4`); a second file says 99.4% of 500 trials, is written by no script and disagrees (`Benchmarks/results/horizon_benchmark_canonical.json:3-18`) | committed JSON; the 500-trial file looks hand-made | none comparable |
| LumiTrack | 0.000 to 0.033 s (`README.md:90`) | start within +-150 px of centre (`target_manager.py:139-151`) | none committed | 0.07 s in view |

### 1.2 Tracking error (target: 10 px)

| rival | claim | conditions and metric definition | measured how | ours |
|---|---|---|---|---|
| ASTRAQ | 2.97 px RMS (`README.md:73`); high jitter 17.44 px (`:88`); moving platform 7.02 px (`:87`) | **Unlike ours:** RMS boresight error on tracking frames after first lock (`web/src/core/analysis/metrics.ts:4`); the platform preset is circular, 12 px, plus vibration (`config.py:217`) | committed batch files | estimate error: `best_mean_error_px` 0.09 px (`baseline/scenario_baseline.json:18`); `jitter_max_error_px` 0.92 px since A19 (`:73`), 14.06 px before (`jitter_max_error_before_a19_px`); `platform_linear_max_error_px` 6.44 px, p95 50.66 px (`:128-129`) |
| SAT | centroid 0.141 px RMSE clear, 0.497 px at S&P 10% (`README.md:52, 63`); boresight 17.64 px under 20 px/frame jitter, 3.75 px without (`docs/RESULTS.md:22, 71-84`) | keeps centroid and tracking error apart by rule (`README.md:187`); derives a 16.33 px floor for boresight error under uniform +-20 px/frame jitter; weather table 5 seeds x 30 s | sweep not committed; `docs/baseline/run.json` (one run at S&P 10%, noise 20, jitter 20): boresight 17.17 px, centroid 0.197 px | `salt_pepper_max_error_px` 0.14 px at 4.33% loss (`baseline/scenario_baseline.json:62, 65`) |
| ZeroDrift | pointing p50 44 to 399 urad, p95 303 to 951 urad over 6 scenarios (`docs/technical_report.md:253-260`); spec run median 170 px (`PS26169_COMPLIANCE.md:138`) | **Unlike ours:** boresight against the true beacon; their report calls estimate-against-truth flattering and says the two differ by 5 times in their runs (`technical_report.md:242-247`); own scenarios at a 6 deg field | table from their runner; spec run doc only | at our 109 urad/px their p50 is 0.4 to 3.7 px of boresight error |
| Signal-Horizon | centroiding 0.7 to 1.0 px (`README.md:67`); jitter plus platform 19.7 px; worst case 41 px (`:71-78`) | centroid against truth, and boresight for the two failures | committed run log: centroid mean 0.707 px, clean run only (`run_log.csv`) | `worst_case_error_px` 3.88 px since A19, 53.25 px before (`baseline/scenario_baseline.json:117`) |
| FSOC-PAT | estimate 2.0 to 2.1 px, boresight 4.2 to 4.5 px (EASY) (`README.md:120`) | publishes both with definitions (`README.md:109-116`); presets are levels of turbulence, fade and distractors, not the annexure's maxima | committed CSV | 0.09 to 0.44 px estimate error on the clean rows (`docs/technical-report.md:336-338`) |
| LINK-SIGHT | 0.0 to 4.2 px steady state (`README.md:171`) | **Unlike ours:** the tracker's own estimate minus the image centre, no truth (`fsoc/engine.py:402-412`) | logs: mean 2.61 to 5.27 px, RMS 12.70 to 14.45 px, max 246.6 to 284.2 px; the README range is in none of them | none comparable |
| ThatKJ | 0.5461 deg RMS closed loop against 6.4549 deg open loop (`README.md:248`) | 20 x 15 deg camera (`include/fsoc/config.hpp:17-20`), about 17.5 px there | doc only | none comparable |
| LumiTrack | 0.000 to 2.850 px mean (`README.md:92`) | estimate against truth; see 1.0 | none committed | as above |

### 1.3 Target loss or retention (target: under 5%)

| rival | claim | conditions and metric definition | measured how | ours |
|---|---|---|---|---|
| ASTRAQ | 0% after lock in 8 of 9 presets, max 1.5% (`README.md:74`) | **Unlike ours:** after first lock, visible frames only (`TEST_REPORT.md:61`) | committed batch files | 4.33% on every clean row (`baseline/scenario_baseline.json:10`, no key): all 600 frames, including acquisition and a forced 0.9 s dropout that hides 27 frames |
| SAT | 0.00% after acquisition (`README.md:49`) | same arm reads 1.67% in `docs/RESULTS.md:23` | contradicted by its own results file | as above |
| ZeroDrift | retention 95 to 99% (`README.md:33`) | counts coasting through the beacon's off phase as locked (`technical_report.md:245-246`) | committed Monte Carlo: median 97.5%, worst 91.6% | as above |
| LINK-SIGHT | retention 96.8 to 99.2% (`README.md:172`) | tracking frames over all frames (`tools/generate_report.py:742`) | logs: 97.36 to 98.84% | as above |
| FSOC-PAT | post-lock retention 96.6 to 100% (`README.md:118-125`) | counts a degraded lock as retained (`README.md:144-145`) | committed CSV | as above |
| Signal-Horizon, LumiTrack | zero loss (`README.md:66`; `README.md:93`) | clean run; standard matrix | one run committed; none | as above |
| HORIZON | retention 72.7% (`MONTE_CARLO_REPORT.md:24`) | own disturbances | committed JSON | as above |

### 1.4 Re-acquisition (target: within 1 s)

| rival | claim | conditions and metric definition | measured how | ours |
|---|---|---|---|---|
| ASTRAQ | 0.03 s max, 40 events (`README.md:75`) | **Unlike ours:** 1 s outage every 6 s; clock starts when the beacon is visible again (`TEST_REPORT.md:61`) | committed, `batch_occlusion.txt:24` | `reacquisition_s` 0.80 s (`baseline/scenario_baseline.json:11`): clock starts when lock drops inside a 0.9 s outage |
| SAT | 0.109 s over 200 runs (`README.md:50`); hide 2 s, back in 5 frames (`RESULTS.md:130`) | `RESULTS.md:34` gives 0.090 s for the same set | contradicted by its own results file | as above |
| LINK-SIGHT | 0.15 to 0.65 s (`README.md:173`) | one 0.6 s beam break per log; the log's event times run from the beam's return | logs: 0.67, 0.73, 0.61 s, two above the README's range; the range is typed prose in `tools/generate_report.py:632` | as above |
| LumiTrack | within 0.067 s (`README.md:91`) | longest run of LOST frames (`docs/FINAL_ENGINEERING_REPORT.md:233`) | none committed | as above |
| HORIZON | 0.61 s (`MONTE_CARLO_REPORT.md:25`) | own disturbances | committed JSON | as above |

### 1.5 Throughput at 640 x 480 (target: at least 20 FPS)

| rival | claim | conditions and metric definition | measured how | ours |
|---|---|---|---|---|
| SAT | 394 FPS p50, 2.54 ms a frame (`README.md:51, 125-138`) | whole synthetic frame, sensor model included, one core, Core Ultra 7 256V, C++ | doc only; `RESULTS.md:583` says 382; its sweep reads 32.24 FPS p50 and 13.70 p5 with 8 workers on 8 cores (`RESULTS.md:25`) | `throughput_ci_fps` 84 to 100 on a quiet CI runner (`.github/workflows/regression.yml:42`); `throughput_loaded_laptop_fps` 13.8 (`tasks/TASK-C3.md:26`) |
| HORIZON | 2,271 FPS (`monte_carlo_benchmark_results.json:73-74`) | algorithm step only | committed JSON | as above |
| LumiTrack | 638.9 FPS (`README.md:94`) | the algorithm's frame call only, machine unnamed | none committed | as above |
| ThatKJ | full step P95 1.21 ms (`README.md:273, 277`) | Apple M5, uncontended | doc only | as above |
| Signal-Horizon | 30 to 215 FPS (`README.md:67`) | processing only | its one committed run reads 561.5 mean, 486.6 p5 (`report.html`), outside its own range | as above |
| ZeroDrift | about 50 fps on one core (`README.md:114`) | 25 to 37 fps on two cores (`technical_report.md:287`); 14.7 fps under spec conditions (`PS26169_COMPLIANCE.md:183`) | doc only | as above |
| FSOC-PAT | 44 to 59 FPS (EASY) down to 12 to 30 (`README.md:120-124`) | wall clock, development laptop | contradicted: the CSV reads 18.9 to 58.9, 16.3 to 16.7, 10.1 to 10.4, 8.7 to 10.0 and 18.4 to 19.4 FPS by preset (`logs/stress_test_summary.csv:2-6`) | as above |
| LINK-SIGHT | 30 to 60 Hz (`README.md:174`) | 40-frame window | logs: 30.1 to 34.5 fps | as above |

### 1.6 Supplied video: 2000 x 2000 speed, and accuracy

| rival | claim | conditions and metric definition | measured how | ours |
|---|---|---|---|---|
| SAT, speed | p50 10.8 ms, p99 26.1 ms, 2.70 times real time (`README.md:117-121, 149`) | own 6 s clip: black 2000 x 2000, beacon from (995, 995) at 3 and 1.5 px a frame, noise 8, H.264 crf 26, no S&P, no dropout (`tools/make_test_videos.sh:392-396`); CI asserts p99 under 50 ms and p5 over 20 FPS | committed clip and truth; the timing is a test comment (`tests/video/test_video_source.cpp:723`) | 26.80 FPS median of 5 held-out videos, 20.53 with a dropout, slowest 18.34, a second run 30.58 (`baseline/fullscreen_video_a12.json:12, 13, 16, 1605`); `video_2000_fps_audit` 5.44 before (`docs/submission/JUDGE-REPORT.md:96`); scene figure 8, haze, noise 10, crf 23, 10 s (`core/fullscreen_video.py:19-25, 54-55`) |
| SAT, accuracy | centroid 0.1037 px, boresight 0.888 px on that clip; 0.0014 px centroid on a noisy 640 x 480 clip (`README.md:113-117`) | analytic truth; crf 28 on the 2000 x 2000 clip loses lock, 88.080 px (`make_test_videos.sh:385`) | CI test against committed truth | clean 2000 x 2000 estimate mean 0.729 px (`baseline/fullscreen_video.json:35`, no key); first locked frames up to 39.45 px (`video_2000_first_lock_error_px`, `:437`); after a 0.9 s dropout worst 101.94 to 862.33 px (`video_2000_dropout_worst_min_px` `:200`, `..._max_px` `:400`); 640 x 480 `video_roundtrip_crf18_px` 0.363 px (`GAPS-AGAINST-THE-RUBRIC.md:67`) |
| ASTRAQ | 2000 x 2000: centroid RMSE 0.121 px, retention 92%, re-acquisition 0.47 s, 32 fps in Python; 640 x 480: 0.057 px at 280 fps (`TEST_REPORT.md:100-101`) | own generator, 1% S&P, a 0.6 s outage; unnamed Linux machine (`TEST_REPORT.md:3`) | doc only; a test asserts under 1.5 px RMSE at 640 x 480 | as above |
| FSOC-PAT | 640 x 480: 0.62 px (Gaussian), 0.78 px at 10% S&P, max 2.18 px (`README.md:151-159`) | own figure-8 videos, 3 x 3 median first | doc only; two external clips committed with truth | no S&P video number of ours |
| Signal-Horizon | 0.90 px at 172 FPS (`README.md:67`) | its video maker defaults to 1000 x 1000 (`make_video.py:18`) | none committed | as above |
| ZeroDrift, LINK-SIGHT, ASTERIA, LumiTrack | an .mp4 input exists; no number | | | |

### 1.7 AI

| rival | claim | conditions and metric definition | measured how | ours |
|---|---|---|---|---|
| ASTRAQ | 11-feature MLP verifier: AUC 0.9997 against 0.9817; detection 98.7% against 89.9%; wrong accepts 0.59% against 8.40%; worst condition 88.7% against 63.2% (`TEST_REPORT.md:67-75`) | 3,879 held-out frames, 109,230 candidates, 5 atmospheres, 2 fields, with and without a decoy; closed loop changes one preset of 9: weak beacon 17 to 20 of 20, acquisition 4.61 to 1.36 s | committed, `verifier_offline_eval.txt:1-28`, `verifier_closed_loop_ablation.txt:1-17` | logistic scorer on 21 x 21 patches: `scorer_training_accuracy` 0.997 on 16,000 (`docs/sources/ai-scorer-results.txt:14`); 0.9965 on 8,000 held-out (`baseline/ai_scorer_results.json:273-274`); `ab_learned_scenarios` 10 against `ab_classical_scenarios` 9 of 12 (`ai-scorer-results.txt:44, 29`), an A/B run before A19, since which classical alone meets 10 of 12; A17's NumPy CNN, opt-in since #73, is identical to classical on 12 of 12 |
| ZeroDrift | 497-parameter NumPy network, AUC 0.957 against 0.900 for the Goertzel (`README.md:26`) | 441 training and 145 test samples, 8-frame windows; calibrated, abstains between 0.48 and 0.52 | committed, `models/training_results.json`, `models/calibration.json` | as above |
| ThatKJ | TinyBeaconNet detection 0.4044, false positives 0.0133, centroid MAE 8.699 px (`models/eval_report.txt:7`) | 1,200 test images; used only where it agrees with the classical detector within 8 px (`README.md:228`) | committed | as above |
| LINK-SIGHT | three ONNX networks, 3.1k, 12.4k and 1.8k parameters, woken only on degradation (`README.md:79-80, 108-110`) | no metric published | none | as above |
| Signal-Horizon, FSOC-PAT, SOLARIS, ASTERIA | a CNN inside a 96 px ROI; a logistic classifier; YOLO in Unity; a YOLO adapter without weights (`README.md:313`) | no metric published | none | as above |

### 1.8 Tests and verification

| rival | claim | conditions | measured how | ours |
|---|---|---|---|---|
| SAT | 20 CTest suites (`README.md:18`) | CI on gcc, clang and MSVC with sanitizers, two-run fingerprints, a documentation number checker, BP-2 against committed truth (`.github/workflows/build.yml:185-193`) | CI | `verification_checks` 14 (`TASKS.md:91`); 101 test functions in 9 files on `caea801` (a count of `def test_`, no key); 12 scenarios replayed to the last decimal on Windows and a Linux runner; freeze table and provenance checks |
| LumiTrack | 444 passed (README badge); 398 (`docs/FINAL_ENGINEERING_REPORT.md:21`) | no CI workflow in its tree | counts disagree | as above |
| ZeroDrift | 69 tests (`README.md:29`); 40 (`:108`); 72 (`technical_report.md:224`); 132 (`PROJECT_STATE.md:61`) | pytest in CI; spec tests check the scenario's parameters, not performance (`tests/test_ps26169_spec.py`) | counts disagree | as above |
| ASTRAQ | 67 TypeScript and 36 Python tests (`TEST_REPORT.md:19-43`) | no CI workflow in its tree; Windows exe built, never run (`TEST_REPORT.md:17`) | report | as above |
| ThatKJ, HORIZON, LINK-SIGHT | CI for C++ and front end; 94 tests; 15 tests | | | as above |

### 1.9 Hardware or real camera

| rival | claim | conditions | measured how | ours |
|---|---|---|---|---|
| ZeroDrift | ESP32 beacon, stepper pan-tilt (MK1, MK2), live webcam tracker; 10 of 10 headless runs, median ring-to-beacon 3 to 6 px while lit, no decoy capture (`docs/PROJECT_STATE.md:238-241`) | the 10 runs are a synthetic handheld path in their browser tracker; no accuracy number from the rig itself found; commits since 19 Sept are rig, website and a demo video | test script | none; simulation only, which the annexure asks for |
| ThatKJ | phone camera in the loop (`README.md:44`) | branch only, not on the default branch | none | as above |
| all others | none | | | |

### 1.10 Where the annexure's conditions were not used in a headline

| rival | 4 x 3 deg field | 5 deg/s | S&P 10% | jitter 20 px/frame | random start on the screen | linear platform 20 px/frame |
|---|---|---|---|---|---|---|
| ZeroDrift headline | no, 6 deg | no, 20 deg/s | no | no | no | no |
| ZeroDrift spec run | yes | yes | yes | vibration, 19.8 px p99 | no, starts in view | no, 6 px/frame |
| ASTRAQ | tracks at 4, searches at 12 | yes | no, 0.2% | own preset, fails | yes | no, circular 12 px |
| SAT | yes | yes | in its sweep | in `run.json` | no, starts in view | no, 17 to 67 px/s drift ablation |
| LINK-SIGHT | yes | yes | 5 to 10% by scenario | no, 8 px | no, cued | no, 6 px |
| Signal-Horizon | yes | yes | in 7 of 21 scenarios | in 2 | yes | in the worst case only |
| FSOC-PAT | yes | yes | video only | no | no, cued | no |
| LumiTrack | yes | yes | no, 8% | no, 6 | no, +-150 px | no, 5 |
| ThatKJ | no, 20 x 15 deg | not stated | no numbers on these conditions | | | |
| HORIZON | yes, in its config | not stated | own disturbance levels, errors in degrees | | | |
| **BeaconBench** | yes | yes, and 10 | yes | yes, meets since A19 | yes (application since A14, search order since A16) | yes |

---

## 2. Techniques we lack

Ordered by expected effect on marks. Only techniques from the repos read above.

| # | technique, in our words | seen in | lane | covered? | evidence it would move |
|---|---|---|---|---|---|
| 1 | Search the unseen bands first. A 12.5 deg search field at 640 x 480 sees 12.5 x 9.4 deg, so on the 12.5 deg screen only two 1.56 deg bands, above and below, stay unseen after the first frame; tilting up 1.56 deg then down 3.13 deg covers both in about 0.94 s of slew at 5 deg/s. ASTRAQ clamps its search rings so the outer tiles sit inside the screen edge (`control.py:177-194`) and keeps zooming in while it centres (`engine.py:292-300`) | ASTRAQ, Signal-Horizon | A | A16, merged (#72): search order and early handover | Acquisition within 2 s at 5 deg/s: ours 16 of 20 starts and 74 of 80 runs since A16 (13 of 20 starts before); ASTRAQ 20 of 20, max 1.50 s. The 6 runs over 2 s, slowest 2.1 s, are what remains. Benchmark Performance-1 (30%) and slide 2 |
| 2 | Start the filter from the first detections' velocity, and never report lock without a measurement: prediction steers the search window, only a measurement moves the output | ZeroDrift (`PROJECT_STATE.md:222-225`), SAT (`README.md:190`) | A | proposed in `research/STRATEGY.md` section 3, row 9 (needs Nilay); A20's lock-integrity flag reports a suspect lock without changing tracking; slide 4 says started | Benchmark Performance-2 (30%): our first locked frames err up to 39.45 px and after a dropout the worst error is 101.94 to 862.33 px; ASTRAQ's 2000 x 2000 clip with a 0.6 s outage re-acquires in 0.47 s at 0.121 px (doc only) |
| 3 | Three errors per frame instead of one: raw centroid against truth, our estimate against truth, and boresight against truth, each with mean, RMSE and p95 | SAT (`README.md:187`), Signal-Horizon (`run_log.csv` header), FSOC-PAT (`README.md:109-116`), ZeroDrift | C: `reporting/` computes them from the per-frame CSV's centroid, track and truth columns and the frame size | partly: `research/STRATEGY.md` section 3, row 9 plans raw centroid error for video only | Benchmark Performance-1 scores a centroiding-error log. Since A19 our estimate error under 20 px/frame jitter is 0.92 px, 18 times under the 16.33 px boresight floor SAT derives for the same jitter (`docs/RESULTS.md:71-84`); printed without its boresight error, it reads as a measurement mistake. SAT's raw centroid holds 0.197 px with +-20 px/frame jitter, 10% S&P and noise 20 on (`docs/baseline/run.json`); our raw centroid under jitter is unmeasured. Answers ZeroDrift's objection to estimate error |
| 4 | Decode the video on several threads and crop instead of resampling; SAT proves the result is bit-identical at 1 and 4 decode threads (`test_video_source.cpp:644-676`) and found a per-pixel bicubic crop, not decode, made its video path 12 times slower (`README.md:144-151`) | SAT | A | partly: A18 is described as faster detection; decode is not named | Our decode takes 9.18 to 16.57 ms of each frame (`baseline/fullscreen_video_a12.json:36, 452`) at 26.80 FPS median and 18.34 slowest; SAT's whole frame is 10.8 ms at p50 |
| 5 | Under white jitter, stop smoothing: pass the raw measurement through when successive innovations are uncorrelated | SAT and ASTRAQ state the boresight floor, 16.33 px for uniform +-20 px/frame (`RESULTS.md:71-84`, `README.md:95`) | A | A19, merged (#74) | `jitter_max_error_px` 14.06 px at 6.67% loss before, 0.92 px at 4.33% since (`baseline/scenario_baseline.json:73, 76`); Signal-Horizon says it meets 10 px up to about 12 px/frame (doc only) |
| 6 | Report re-acquisition from the beacon's return and loss over visible frames after first lock, beside our own definitions | ASTRAQ, LINK-SIGHT, FSOC-PAT, SAT | A in `core/`, C in the deck and text | A24 (#75, open; merge by Tue 14:00) | Comparability: ours reads 0.80 s and 4.33% against 0.03 s and 0%; lane A measured 0.083 s from the beacon's return and 0.70% of visible frames. Our lock needs three consecutive detections, so from the beacon's return we cannot report under two frame intervals, 0.067 s |
| 7 | Verifier metrics a judge can compare: AUC against the classical score, detection and wrong-accept rates per condition, and a closed-loop ablation per scenario | ASTRAQ, ZeroDrift, ThatKJ | A computes, C reports | A17b (PR by Tue 12:00): AUC, detection and wrong-detection rates, like-for-like with ASTRAQ's | Technical Evaluation (20%) scores AI; ours is patch accuracy only |
| 8 | Switch detector settings on integrated SNR with hysteresis and logged triggers, and weight each measurement by its SNR in the filter | SAT (`RESULTS.md:509-518`: at beacon intensity 30, tracking RMS 59.02 to 4.86 px, retention 56.57 to 80.35%; `RESULTS.md:129`: fog 25.5 to 3.78 px), LINK-SIGHT | A | no; A17 may overlap on low light | `lowlight_random_error_px` 10.84 px, a published failure (`baseline/scenario_baseline.json:40`) |
| 9 | Beacon modulation as identity: score each track's brightness at the beacon's known blink rate, lock only above a threshold, drop a lock whose score fades | ZeroDrift (`technical_report.md:147-152`; no decoy lock in 64 runs), FSOC-PAT (15 Hz, lock at 0.62, drop below 0.58 for 12 frames, `README.md:90-92`) | A | no | Technical Evaluation (innovation). Our identity result needs a bearing hint (`identity_detector_wrong_pct` 0.00%, `baseline/multi_target_results.json:30`); modulation needs none. The annexure's beacon is not modulated, so opt-in only |
| 10 | One key runs a scripted demo: acquire, lose, coast, re-acquire | ASTRAQ (90 s demo, `README.md:142`), FSOC-PAT (`README.md:28-29`) | B | no | Functional Verification (20%) is a 10 to 15 minute live demo; no rival measured anything |
| 11 | Real footage through the existing .mp4 path: record an LED with a phone and export its centroid track | ZeroDrift (rig and webcam), ThatKJ (phone branch) | C records and documents; B if the window needs a button | `research/STRATEGY.md` section 3, row 1: Nilay films 3 clips, lane A labels them | Functional Verification and Technical Evaluation; no code change; no error figure is possible without truth, which our path already says |
| 12 | A window that fits any display scale and steps its drawing down when frames run slow | ASTRAQ (`TEST_REPORT.md:121-123`) | B | B8, merged (#66) | Functional Verification on an unknown projector |
| 13 | Fine-stage handover: model a fine sensor's capture range and report the fraction of frames a link would close | ZeroDrift (99.3% with a modelled fine stage against 14.7% coarse only, `technical_report.md:279-285`), SAT (handover 20 of 20 clean, 0 of 20 under 20 px jitter, `RESULTS.md:477-478`) | C with A's model | differentiator 8 (P3), only with a cited primary source | Technical Evaluation (problem understanding); needs the boresight error of row 3 first |
| 14 | Velocity feed-forward in the pan-tilt command | ASTRAQ (3.74 px against 12.80 without, `TEST_REPORT.md:90-94`), SAT (21.60 to 2.53 px, `RESULTS.md:236-237`) | A | no | Moves boresight error only, which we do not publish yet; our linear platform run saturates the controller 35.2% of frames (`docs/technical-report.md:344`) |

---

## 3. Claims in our deck or portal text a judge comparing entries would question

1. **Slide 2 and the abstract: "42.5% to 89.2% acquired within 2 s, 4 vs 12.5 deg field, 10 deg/s (study), one in nine misses".**
   Set against: ASTRAQ, 20 of 20 within 2 s, max 1.50 s, at 5 deg/s in its application.
   Why it hurts: our slide figure is a study, and a judge reads 89.2% against 100%. Since A16 the
   application itself does better and is on no slide: at 10 deg/s 20 of 20 starts and 80 of 80 runs
   within 2 s, slowest 1.17 s; at 5 deg/s 16 of 20 starts and 74 of 80 runs, against a pre-registered
   17 (one-sided p = 0.053 against ASTRAQ's 20 of 20).
   Fix: C11 Part 2 puts the application's numbers on slide 2 and in the text with their samples
   (starts and runs) and the missed bar, keeps the study as the ceiling, and states the lock rule.

2. **Abstract and description: "best mean tracking error 0.09 px" (`best_mean_error_px`); slide 4: "jitter 0.92 px" (`jitter_max_error_px`).**
   Set against: ASTRAQ 2.97 px RMS, FSOC-PAT 4.2 px, SAT 17.64 px under jitter, all boresight; SAT
   derives a 16.33 px floor for boresight error under uniform +-20 px/frame jitter, and ASTRAQ states
   a floor of about 16 px; ZeroDrift's report calls estimate-against-truth flattering, 5 times off its
   boresight figure.
   Why it hurts: both of ours are the filter's estimate against truth. 0.09 px is 33 to 196 times
   smaller than those boresight numbers, and 0.92 px under 20 px/frame jitter is 18 times under the
   floor a rival derives for the same jitter, so a judge who knows the floor will think we measured
   wrongly.
   Fix: state the definition beside each number ("the tracker's reported position against the true
   beacon"), and add boresight and raw centroid error from the per-frame CSV (section 2, row 3).

3. **Slide 4: "AI in the shipped loop: opt-in: 10 of 12 vs 9", beside "10 of 12 ... meet all four targets".**
   Set against: ASTRAQ's closed-loop ablation (weak beacon 17 to 20 of 20, acquisition 4.61 to 1.36 s).
   Why it hurts: since A19 classical meets 10 of 12 too, so the AI line reads as no gain; its A/B ran
   before A19, and its extra scenario (low light) is not the one A19 added (jitter).
   Fix: lane A's fix list on #59 (17:47) covers the "9"; then state the AI's gain as the scenario it
   adds, with A17b's held-out rates.

4. **Description: re-acquisition 0.80 s (`reacquisition_s`) and loss 4.33% (`salt_pepper_max_loss_pct` and the clean rows).**
   Set against: ASTRAQ 0.03 s and 0%, LumiTrack 0.067 s and 0.0%, SAT 0.00% after acquisition.
   Why it hurts: our definitions include the forced outage (27 of 600 frames hidden, 4.5%), so we
   read 27 times slower and 4.33 points worse, though the outage alone exceeds our whole loss figure.
   Fix: A24 (#75) adds both definitions; after it merges the headline reads "11 of 12 (10 of 12
   counting the forced blackout)" (Nilay's decision), and #75's description lists every line to change.

5. **Slide 4: "5.44 to 26.80 FPS, one laptop".**
   Set against: SAT, about 93 FPS at p50 on its 2000 x 2000 clip with a CI check that p5 exceeds 20;
   ASTRAQ 32 fps in Python.
   Why it hurts: the range reads as a spread of results, not before and after, and hides that the
   slowest video ran at 18.34 FPS, below 20 (`baseline/fullscreen_video_a12.json:16`).
   Fix: "5.44 before, 26.80 after (median of 5; slowest 18.34)", with the i7-1360P named. #68's review
   (F1) holds this row until tonight's timed run of #67 (A18).

6. **Slide 2: "0.363 px, our H.264 round trip".**
   Set against: SAT 0.0014 px (640 x 480, H.264, committed truth); ASTRAQ 0.057 px; FSOC-PAT 0.78 px
   with 10% S&P in the video.
   Why it misleads: theirs are raw centroid RMSE on a box beacon; ours is the filtered estimate's mean
   on a Gaussian spot in haze at noise 10. We also have no video number with salt and pepper.
   Fix: say "estimate error", add the raw centroid error of the same round trip, and a 10% S&P round
   trip (lane A runs, lane C reports).

7. **Slide 4: "video after a dropout: worst 101.94 to 862.33 px".**
   Set against: ASTRAQ's 2000 x 2000 clip with a 0.6 s outage, re-acquired in 0.47 s at 0.121 px.
   Why it hurts: honest, but it is the only Benchmark Performance-2 accuracy figure at the annexure's
   screen size on our slides, and a rival shows the same test passing.
   Fix: section 2, row 2 before the freeze if it lands; otherwise add the clean-run estimate error,
   0.729 px mean (`baseline/fullscreen_video.json:35`), beside it, so the failure is placed.

8. **Portal description: "accuracy 0.997 on those and 0.9965 on 8,000 new ones".**
   Set against: ASTRAQ's held-out AUC 0.9997 with detection and wrong-accept rates by condition, and
   ZeroDrift's held-out AUC 0.957.
   Why it hurts: since #68 we quote a held-out figure, but patch accuracy is not comparable to AUC or
   a detection rate, so the rivals' figures read stronger by default.
   Fix: A17b's AUC and frame-level rates (PR by Tue 12:00), like-for-like with ASTRAQ's.

9. **Slide 5: "14 checks".**
   Set against: LumiTrack's "444 passed", ZeroDrift's 132, ASTRAQ's 103, SAT's 20 suites.
   Why it hurts: 14 reads small; ours are whole-system checks, each replaying scenarios.
   Fix: say what the 14 hold (12 scenarios replayed to the last decimal on Windows and Linux, every
   documented command, the dependency allowlist, lane boundaries, the freeze table). A count of
   `def test_` finds 94 test functions in 9 files on `626e358` (lane A) and 101 on `caea801`; C12 adds
   4. It needs a freeze-table row, recounted on the final main, before it is quoted.

10. **Slide 4: "10 of 12 disturbance scenarios meet all four targets besides FPS, beacon starting in view".**
    Set against: LINK-SIGHT's claim that all five targets pass, ASTRAQ's 9 presets from random starts.
    Why it hurts: correct but reads weaker than rivals whose starts are also in view or cued (SAT,
    LumiTrack, FSOC-PAT, LINK-SIGHT, ZeroDrift's spec run) and who do not say so.
    Fix: keep the qualifier; put the random-start application result (item 1) next to it.

### Where we are ahead, with numbers, so the deck can lead with it

- **Held-out seeds.** Random motion 10 of 10, low light 64 of 80, salt and pepper 40 of 40, linear
  platform 20 of 20 (`random_seeds_held`, `lowlight_held_out`, `salt_pepper_held_out`,
  `platform_seeds_held`). No rival reports its tracker on seeds held out from tuning; ASTRAQ uses one
  set of 20, SAT 5, FSOC-PAT 3, ZeroDrift's spec run 1.
- **Salt and pepper at 10%, closed loop.** 0.14 px at 4.33% loss (`salt_pepper_max_error_px`). The
  nearest rival figures are SAT's 0.497 px raw centroid RMSE (5 seeds, sweep not committed) and
  FSOC-PAT's 0.78 px on video; ASTRAQ never runs above 3%, LumiTrack above 8%.
- **Linear platform motion at 20 px/frame.** 6.44 px mean, p95 50.66 px, and 5 to 20 px/frame on 20
  held-out seeds. No rival publishes a run at 20 px/frame; ZeroDrift's 6 px/frame spec run has a
  median error of 170 px.
- **Identity.** An identical distractor takes 46.67% of the stock tracker's locked frames and 0.00%
  of the identity detector's (`identity_stock_wrong_pct`, `identity_detector_wrong_pct`). SAT loses
  two orders of magnitude of accuracy with one decoy (`RESULTS.md:635`); ThatKJ documents a moving
  distractor that defeats its gate.
- **Sample sizes on acquisition.** 500 spawns, 120 and 80 runs, against ASTRAQ's 20, one committed
  Signal-Horizon run and ZeroDrift's single 48 s search. Our 4 deg figure, 29.8%, matches ASTRAQ's
  own raw file, 6 of 20 (30%).
- **Numbers that trace.** Every deck number has a freeze-table row checked by a script; four of the
  ten rivals have a README that their own results file or committed output contradicts (sections
  1.3 to 1.5).

---

## 4. How rivals structure their documents next to ours

- **README results table with ticks.** ASTRAQ puts ISRO's five targets, its numbers and a tick in the
  first screen (`README.md:70-78`); LINK-SIGHT adds margins ("40% margin"); LumiTrack has 16 PASS rows.
  Ours (`README.md:94-108`) has the numbers and two honest rows but no pass column.
- **Raw outputs beside the summary.** ASTRAQ commits one text file per preset with every seed
  (`docs/test-results/`), and FSOC-PAT a CSV the README cites. Ours commits JSON baselines with
  `file:line` in a freeze table, which traces further but is harder to skim than 20 rows of seeds.
- **A results document with the command beside each number.** SAT's `docs/RESULTS.md` and
  ASTRAQ's `TEST_REPORT.md`, which opens with the environment and ends with "not tested". Ours spreads
  this over the technical report, the freeze table and `JUDGE-REPORT.md`.
- **A compliance slide in the deck.** ZeroDrift's deck has "their table, our values", with its three
  open targets in red (`build_deck_v3.py:490-548`). Our slides 2 to 4 carry the same honesty in prose.
- **Live web prototypes and replays.** ASTRAQ hosts its simulator with a scripted demo; ZeroDrift's
  site replays committed telemetry; ThatKJ's Mission Control replays fixtures. We have none.
- **Videos.** ASTERIA and SOLARIS on YouTube; ZeroDrift added a demo video to its site on 28 Sept.
  Ours: the freeze table feeds a video facts file (`FREEZE-TABLE.md:4-6`).
- **Executables.** ASTERIA ships an installer and a portable exe as a GitHub release; LINK-SIGHT
  commits a 68 MB exe; ASTRAQ's Windows build was never run. Ours: PyInstaller in `packaging/`.
- **Stated limits.** SAT ("what does not pass"), ASTRAQ ("honest scope") and Signal-Horizon (a worst
  case it tells readers not to claim) publish failures, as we do.
- **Internal contradictions a judge can find.** SAT's README against its RESULTS (loss 0.00% and
  1.67%, re-acquisition 0.109 and 0.090 s), FSOC-PAT's FPS against its CSV, LINK-SIGHT's ranges
  against its logs, ZeroDrift's test counts (40 to 132). Our `check_freeze.py` exists to prevent this
  class; saying so on slide 5 is cheap.
