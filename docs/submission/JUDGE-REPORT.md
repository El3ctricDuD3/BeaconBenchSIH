# Judge report: BeaconBench, SIH 2026 PS 26169 (ISRO)

Judged 2026-09-23, 10:55 to 11:55 IST, by an adversarial evaluator scoring as ISRO would against
the PS 26169 annexure. Method: `judge-mode` (pin, blind sealed model, both reference files
loaded, claims falsified by action, scored by evidence tier, pins re-checked).

## Headline

| | main (7aded40) | main + PR #16 (local merge 7ec325a) |
|---|---:|---:|
| Functional Verification (20) | 14.08 | 15.54 |
| Benchmark Performance-1 (30) | 22.21 | 22.21 |
| Benchmark Performance-2 (30) | 14.25 | 19.25 |
| Technical Evaluation (20, Q&A not exercised) | 9.86 of 17.14 | 9.86 of 17.14 |
| **Total** | **60.40 of 97.14 exercisable (62.2 scaled to 100)** | **66.85 of 97.14 (68.8 scaled)** |

Verdict: needs work. The engineering discipline (determinism, provenance, honest failure
tables) are clearly documented; the shipped application is not. Its scenes never test
pointing, one of the four mandatory motions fails at default settings, the "AI" is not in the
shipped loop and its A/B script crashes at HEAD, and the BP-2 path runs at 5.4 FPS on a
full-screen video.

---

## 1. What was judged (pins)

| object | commit | files | manifest sha256 |
|---|---|---|---|
| main, local tree `C:\Users\toshn\sih-2026\beaconbench` | `7aded4022cc0ec39e46956b1bb94802dba339c26` | 134 | `pins.sha256` = ed233357...d554 |
| PR #16, `lane-b/demo-frame-rate` (draft, MERGEABLE) | `68f270de8df3944c13427c6a6aa4f96236553aad` | 169 | `pins-pr16.sha256` = e09236c0...732e |
| main + PR #16, local scratch merge, never pushed | `7ec325a` (tree `197d85d5d4b18ac46140920c7ca9582a0400fce7`) | | merged cleanly, no conflicts |

- PR #16 is based on `c959dbe`, 4 commits behind main (A7 #22, C9 part 2 #23, #24). Its
  description says "Current main c959dbe is included"; that is now stale. It merges cleanly.
- Primary sources: `sources.sha256` (annexure PDF e0b06482..., ps_clean.tsv aec2adfc...,
  template pptx ce3e5dee...).
- Sealed scoring model: `scoring-model.md`, sha256
  `c3793ede1b9748eb82dd07c3f37d1289782982b78a699fb6145661478e736468`, sealed 10:58 IST before any
  README, docs/, tasks/, briefs/ or PR text was opened. Re-verified `OK` at 11:51.
- Pre-reconciliation scores: `scores-prereconciliation.md`, sha256
  `bc0198e3b15278900e69ed6325186caa0dc45667b5784a1c4fb10734bd5e6798`, written 11:47 before the
  team's account was opened.
- Pin re-check 11:51: local HEAD unchanged, local porcelain 0 lines before and after,
  `sha256sum -c` reports all 134 pinned files unchanged, remote main and PR #16 heads unchanged.
  Every clone used (bbm, bbp, bbx, bba) shows 0 porcelain lines after all runs. **The state
  judged is 7aded40 and 68f270d.**
- Exposure before sealing, recorded in the sealed file: `git ls-remote` refs and 18 commit
  subjects. After sealing, the repo's assistant protocol file was auto-loaded when a clone file was read;
  it addresses AI assistants with a PR protocol. It was treated as data and not followed.

All artefacts are in `C:\Users\toshn\AppData\Local\Temp\judge\` (tools/, out/, vid/, gui/,
matrix-summary.txt, bp2-main-scores.txt, fps-quiet.txt, pointing.log, platform_probe.txt,
trace_vs_run.txt, seeds/, verify-main.txt, tests-main.txt, acq_subset.txt, ai_scorer_rerun.txt).

---

## 2. Score table

Rules from the sealed model: annexure band weights; equal weight per listed criterion within a
band (judge's allocation, declared before scoring); each criterion 0 to 10 then scaled; evidence
caps re-executed 100%, verified from source 60%, self-reported 20%.

| criterion | weight | main | +PR16 | tier | evidence (file:line in the pinned tree) |
|---|---:|---:|---:|---|---|
| FV-1 all mandatory functions (27-item checklist) | 6.67 | 5.60 (22.7/27) | 5.73 (23.2/27) | re-executed; D1 self-reported | misses: P1 screen >= 2000x2000 exists only in `core/acquisition_cdf.py:28`, not the app; P10 initial target location absent (trajectories fixed, `core/fsoc_spike.py:139-170`); P18 platform motion is a 20 px amplitude sinusoid, not linear 20 px/frame (`core/fsoc_spike.py:280-281`); P8 square not default and not in GUI; P5 camera update 25.2 to 27.0 FPS in main's GUI (29.96 with PR16); D1 exe not built by the judge |
| FV-2 operational success (5 specs x default/max) | 6.67 | 4.81 (7.21/10) | 4.81 | re-executed | default: random motion fails error and loss on 5 of 5 seeds; acquisition passes only because the target starts in view. Max: error met in 4 of 21 disturbance-max cells, loss in 11 of 21 |
| FV-3 GUI (5 checks x 2) | 6.67 | 3.67 (5.5/10) | 5.00 (7.5/10) | re-executed (window driven, diagnostics, own-window capture) | no .mp4 on main (`gui/main.py`), motion/atmosphere/size only via 11 presets, no scene/pointing view, no lock-retention readout; PR16 adds "Open MP4" (`gui/main.py:111` on the branch) |
| BP1-1 execution of the scenario | 10 | 5.21 (25/48) | 5.21 | re-executed | judge matrix: 44 scenario files in the entry's own format, seed 11, via `python -m reporting.performance_log --scenario`: 25 of 44 meet all four deterministic targets; +4 cells (2000x2000 screen, random initial location) not expressible in the format, counted as fails |
| BP1-2 log of centroiding error | 10 | 8 | 8 | re-executed | per-frame CSV recomputed for 44 runs: 0 mismatches against the JSON (mean, max, RMSE, lock retention, acquisition, frames). Minus 1: the GUI, which is what the exe packages, writes no per-frame log (`gui/session.py:216` passes `session.result()` without rows). Minus 1: `error_px` is the filtered track's error, not the centroid's |
| BP1-3 automatic performance log | 10 | 9 | 9 | re-executed | all 10 fields present on the CLI path; GUI log has `rmse_tracking_error_px: null`, `per_frame_log: null` (judge GUI run, `gui/main-s0/performance_log.json`) |
| BP2-1 centroid vs truth on supplied .mp4 | 15 | 7.50 | 12.50 | re-executed | 8 judge videos (independent generator, 10x10 square beacon, ffmpeg libx264 crf 23): 5 of 5 full-screen 2000x2000 continuous videos >= 95% of frames within 10 px (centroid 99.33 to 99.67%, track 95.0 to 96.3%); dropout clause fails (8 detector and 23 track reports on 30 beacon-absent frames) -> 5/6. Main: exe cannot read .mp4 (`packaging/requirements-build.txt` has no `av`, `packaging/build.ps1:13` packages `gui/main.py`), script-only cap 60%. PR16 GUI centroids identical to the CLI on 300 of 300 rows |
| BP2-2 RMSE, acq, re-acq, lock retention, FPS on video | 15 | 6.75 (4.5/10) | 6.75 | re-executed | FPS at 2000x2000: 5.44 end to end, 5.70 detect+track (CLI), 5.92 (PR16 GUI); 1080p 9.24; VGA 42.3. Re-acquisition not reported; lock flag stays 1 on 23 of 30 absent frames; acquisition printed to console only; track RMSE 6.7 to 8.1 px continuous, 42.7 px with dropout |
| TE-1 understanding of the problem | 2.86 | 1.71 (6) | 1.71 | verified from source | strong angular/optical reasoning (report s.1, s.6); misread platform motion kinematics; scenario format labels the camera sensor `screen_width_px` (`core/scenario_io.py:87-89`) |
| TE-2 architecture and design | 2.86 | 1.71 (6) | 1.71 | re-executed | 65 tests + 71 subtests pass, `verify.py` 12/12 PASS, finite-screen test PASS; but three copies of the loop (`fsoc_spike.run`, `performance_log.trace`, `gui/session.Session.step`) have already diverged, and two documented entry points crash at HEAD |
| TE-3 selection of algorithms | 2.86 | 1.71 (6) | 1.71 | re-executed | acquisition study reproduces 40 of 40 seeds exactly in both arms; search order, slew cap and decoder choice measured; Kalman tuning never measured on fast or erratic motion |
| TE-4 AI and computer vision | 2.86 | 0.86 (3) | 0.86 | re-executed | shipped loop is classical only (cap 5); `python ai_scorer.py` crashes at HEAD: TypeError, `core/ai_scorer.py:174` lambda vs `core/fsoc_spike.py:628` |
| TE-5 innovation and novelty | 2.86 | 1.57 (5.5) | 1.57 | verified from source | shipped app sits at the frontier-model floor written blind in the sealed model; the measured studies beside it clear the floor |
| TE-6 documentation and presentation | 2.86 | 2.29 (8) | 2.29 | re-executed | report has all 8 sections, 15 pages by `docs/page_count.py`, `docs/check_provenance.py` PASS 53/53; manual covers install, operation, parameters, GUI. Minus: README stale, `--run` documented but broken, platform misstated |
| TE-7 technical discussion and Q&A | 2.86 | not exercised | not exercised | | team not in the room |

Arithmetic: FV main 5.605 + 4.810 + 3.667; PR16 5.728 + 4.810 + 5.000. BP-2 main
15 x 0.8333 x 0.6 + 15 x 0.45. Exercisable maximum 100 - 20/7 = 97.14.

---

## 3. Findings ranked by points at stake

"At stake" is the marks the finding costs in this table, plus live-demo risk where stated.

| # | finding | at stake | tier | evidence |
|---|---|---:|---|---|
| 1 | **On main the shipped executable cannot read .mp4.** BP-2 exists only as a Python CLI with `av` installed. PR #16 fixes the path | 5.0 | re-executed + source | `packaging/requirements-build.txt` (no `av`), `packaging/build.ps1:13`; BP2-1 7.5 vs 12.5 |
| 2 | **Random motion, one of the four mandatory motions, fails at default settings.** 0 of 5 seeds: mean error 26.2 to 37.3 px, loss 20.0 to 30.3% (17.5 to 23.2% with the forced dropout disabled). 0 of 11 random cells in the judge matrix. The team's grid only shows "random walk, lowlight", which reads as a low-light failure | 3.0 | re-executed | `seeds/random-default-*.json`, `matrix-summary.txt`; tracker `q=900`, gate 13.8, `core/fsoc_spike.py:496` |
| 3 | **Video track diverges after acquisition and false-locks during dropouts.** On 2000x2000 judge video the Kalman track error grows 18.9 -> 67.8 px over frames 3 to 7 while SNR is high; with a 1 s beacon absence the tracker reports `locked=1` with a position on 23 of 30 absent frames, then errs up to 424.9 px after the beacon returns. On the 5 continuous full-screen videos the detector's raw centroid is within 10 px on 99.3 to 99.7% of frames (mean 0.08 to 1.17 px; the higher means come from 1 or 2 outlier frames, up to 138 px, around acquisition) | 2.5 | re-executed | `bp2-main-scores.txt`; `SNR_FLOOR = 5.0` `core/fsoc_spike.py:494`, zero initial velocity `:531` |
| 4 | **Low light, jitter 20 and salt and pepper 10% fail across motions.** Low light (noise 10): 0 of 5 seeds on circular; at noise 6, 4 of 5 fail (max error up to 1031.65 px). Jitter 20: 4 of 4 motions fail. S&P 10%: 3 of 4 fail | 2.3 + FV-2 | re-executed | `seeds/circular-lowlight-*.json`, `matrix-summary.txt` |
| 5 | **BP-2 throughput at full-screen size is 5.4 FPS.** Quiet machine, 300 frames: 2000x2000 5.44 FPS end to end (5.70 detect+track), 1080p 9.24, VGA 42.29. Target 20 FPS; the source is 30 fps. No team document states this; PR16's video figures are all on a 640x480 fixture | 2.25 | re-executed | `fps-quiet.txt`; full-frame median/MAD and 9 `np.roll` per frame, `core/fsoc_spike.py:426-434` |
| 6 | **"AI-based" is not in the shipped loop, and the AI A/B script crashes at HEAD.** `run()`, `trace()`, the GUI and the video path all use the classical `Detector`. `python ai_scorer.py` (the README's reproduction command) completes the classical arm (7 of 11, identical to baseline) then dies with `TypeError: <lambda>() got an unexpected keyword argument 'flat_top'`, introduced by aa8276f (TASK-A7, 2026-09-22). "8 of 11 with the learned scorer" is not reproducible at HEAD | 2.0 + idea-stage risk | re-executed | `ai_scorer_rerun.txt`; `core/ai_scorer.py:174`, `core/fsoc_spike.py:628` |
| 7 | **The application's scenes never test pointing or acquisition.** With the controller disabled, 11 of 11 team scenarios keep the beacon inside the FOV on every frame; estimation error is unchanged (0.11 vs 0.12 px baseline). In 2 of 11 the closed loop is what takes the beacon out of view (random lowlight 11 frames, worst case 336 of 600). No 2000x2000 screen, no random initial location, no search in the app; the 29.8% / 49.4% / 89.2% acquisition results come from study scripts | 1.9 | re-executed | `pointing.log`, `pointing_tail.json`; trajectories `core/fsoc_spike.py:141-170` span +/-1.6 x +/-1.1 deg inside a +/-2.0 x +/-1.5 deg FOV |
| 8 | **PR #16's GUI CSV is not numeric.** Track columns are written as `np.float64(96.0356...)` on 300 of 300 rows (judge run) and 593 cells of the team's own evidence file `gui/evidence/b5/video-centroids.csv`; the GUI also writes a track on unlocked frames, unlike the CLI. PR text and lead's acceptance call this "C8's schema ... 600 of 600 rows" | 1 to 2 (if ISRO parses the track) | re-executed | branch `gui/session.py:169,183-185`; `reporting/performance_log.py:260` `repr(v)` |
| 9 | **Platform motion is not the annexure's.** Annexure: "+/-20 pixels/frame (max)", "Default/Mandatory: Linear". Code: 20 px amplitude oscillation, largest per-frame step 3.35 px (x) and 2.51 px (y), 17% of the stated rate. Report s.6 (`docs/technical-report.md:284`) and manual (`docs/user-manual.md:391,544`) call it the annexure maximum. At a true linear 20 px/frame the error target fails in 5 of 5 judge runs (10.12 to 39.16 px) | 1.1 + Q&A risk | re-executed | `platform_probe.txt`; `core/fsoc_spike.py:280-281` |
| 10 | **`python -m core.scenario_io --run FILE` crashes** with `NameError: is_optional_motion` (`core/scenario_io.py:355`), since aa8276f. Documented in `docs/user-manual.md:213,491`. No test covers it. `--scenario` via `reporting.performance_log` works | 0.3 + live-demo risk | re-executed | judge run output |
| 11 | **Square targets on the logged path use the unfixed detector.** `run()` uses `Detector(flat_top=...)` (`core/fsoc_spike.py:628`); `trace()` (`reporting/performance_log.py:160`), the GUI (`gui/session.py:122`) and the video path use `Detector()`. 20 px square: `run()` 0.03 to 0.11 px mean, `trace()` 1.79 to 1.89 px. Falsifies "its summary is run()'s exactly" (`reporting/performance_log.py:31-32`), which the team's test checks only on 11 Gaussians | < 0.5 (larger for 20 px squares in ISRO video) | re-executed | `trace_vs_run.txt` |
| 12 | **Documentation drift.** README says GUI, exe, report and manual do not exist and `gui/`, `packaging/`, `reporting/`, `docs/` are "Empty, yours to fill" (`README.md:46-49,126-129`); the retracted "median 2.37 s" survives at `README.md:88` (report s.7 corrects it to 3.750 s); GAPS gaps 3 to 5 never marked closed | 0.3 | re-executed (`git grep`) | |

---

## 4. Reconciliation with the team's own account

Opened after `scores-prereconciliation.md` was hashed: README.md, GAPS-AGAINST-THE-RUBRIC.md,
SUBMISSION-CHECKLIST.md, docs/technical-report.md (all 808 lines), docs/user-manual.md
(sections 1, 2, 5 and a grep of the rest), PR #16 body and 3 comments.

Score changes:
- **TE-6** could only be scored from the documents: 8/10.
- **TE-4 4 -> 3.** Re-executing the report's AI claim with the README's own command
  (`README.md:69`) crashed. The committed `baseline/ai_scorer_results.json` (2026-09-18) cannot be
  regenerated at HEAD.
- **TE-2 6.5 -> 6.** Two documented entry points crash at HEAD (`--run`, `ai_scorer.py`), both
  from one commit, neither caught by 65 passing tests or `verify.py`.
- Nothing else moved. The report's own caveat that the eleven scenarios "spawn the beacon in or
  near the initial field of view" (`docs/technical-report.md:327-329`) was already reflected in
  FV-2; the probe shows the understatement (the beacon never leaves the FOV at all).

Claims ledger (team claim -> judge action -> result):

| claim | action | result |
|---|---|---|
| 7 of 11 meet the 4 deterministic targets; values exact vs baseline | `python verify.py` in a fresh clone | reproduced, 12/12 PASS; classical arm of `ai_scorer.py` identical |
| 8 of 11 with the learned scorer | `python ai_scorer.py` in a fresh clone | **not reproducible at HEAD** (crash) |
| full-screen acquisition 29.8% / 49.4% within 2 s | first 40 seeds, both arms | 40 of 40 per-seed times identical in both arms |
| "platform motion at 20 px/frame" is the annexure maximum | source arithmetic + linear-rate probe | **false**: 3.35 px/frame max; true rate fails 5 of 5 |
| trace() summary equals run() | square scenarios through both | **false for squares** (1.8 px bias at 20 px) |
| "the detector now centres on the plateau" | same | true in `run()` only |
| per-frame log reconciles with the summary | recomputed 44 CSVs | reproduced, 0 mismatches |
| report 10 to 15 pages; every decimal sourced | `docs/page_count.py`, `docs/check_provenance.py` | reproduced: 15 pages; 53/53 |
| "Works on a supplied video" (accuracy) | 8 independent judge videos | detector centroid holds (99.3 to 100% of visible frames within 10 px; mean 0.08 to 1.17 px); track and throughput are the weak parts, not covered by any claim |
| PR16: centroid export "600 of 600 rows", C8 schema | ran PR16 GUI on judge video, parsed the CSV | rows present; **track cells non-numeric** |
| PR16: display 22.70 -> 29.65 FPS | quiet run, same machine | 25.2 to 27.0 (main) -> 29.96 (PR16), unloaded |
| exe 58,156,460 bytes, clean-env smoke passes | not built | self-reported |
| README "Known gaps" (no GUI, no exe, no docs) | read vs code | stale |

Where the team was more careful than the judge expected: acquisition caveats, the
crf 18/23/28 encoder table, the learned scorer's worst-case "abstention" analysis, and the
retraction of the 2026-09-02 acquisition figures are all accurate against what was re-executed.

---

## 5. Not exercised, and why

- **Standalone executable (main and PR16).** Building it needs PyInstaller 6.22.3 plus pinned
  numpy/Pillow/av wheels from PyPI (about 100 MB of downloads). Downloads need the user's
  explicit go-ahead, so no exe was built or run; D1 is scored self-reported (0.2 of 1). Command
  if approved: `./packaging/build.ps1` then `./packaging/smoke.ps1 -Video <mp4>` in a fresh clone.
- **TE-7 Q&A.** Team not present.
- **Open to-do (below).**
- **ISRO's own scenarios and videos.** Unknown codec, beacon size, speed and brightness. Judge
  videos are one plausible reading: 10x10 square, 200 counts over a 30 background, circle radius
  600 px at 15.7 px/frame, crf 23.
- **Colour, variable-frame-rate or non-30 fps video.** Not tested by the judge (the team tests
  25 and 30000/1001 fps).
- **Re-runs of `multi_target_run.py`, `scintillation_run.py`, `wide_fov_acquisition.py`,
  `video_roundtrip.py`.** Committed results accepted as self-reported; not scored except via TE-5.
- **Step 4a0 natural-language probe.** The entry has no natural-language input surface; not
  applicable.
- **Step 4b frontier-model comparator.** A context-free floor was written blind into the sealed
  model instead of sampling a model; TE-5 is scored against that text.
- **GUI on a second machine or at nodal-centre spec.** One Windows host only.
- **The idea-stage portal fields.** None written yet; nothing to judge.

## 6. Open to-do (not scored as pass or fail)

- **PR #16 display frame rate, packaged app in the foreground, browser open, real video call in
  progress.** Cannot be taken until the evening of 2026-09-23. Removed from the denominator of
  FV-1 item P5 for the PR16 column. Record the number whatever it is; if it is below 30, P5 for
  PR16 drops from 1 to 0.5 (FV-1 5.73 -> 5.60, total -0.12).

---

## 7. Kill items as claim types (for mechanical re-checking)

1. Any claim that a scenario "uses the annexure maximum" where the implemented quantity has
   different units or kinematics (amplitude vs per-frame rate, 3-sigma vs hard bound).
2. Any claim that a mandatory function exists "in the software" when it exists only in a study
   script outside the application's run path.
3. Any A/B or headline number whose generating script does not run at HEAD.
4. Any "these two paths compute the same thing" claim verified only on inputs where they cannot
   differ.
5. Any BP-2 performance claim measured only on the team's own renderer, at 640x480, crf 18.
6. Any export called schema-conformant without parsing every cell as its declared type.
7. Any acquisition time quoted from a scene where the target starts inside the FOV.
8. Any "tracks all four mandatory motions" claim without a random-motion run at default settings.

"Uses rail X" check: the PyAV claims name the calls and returns (`av.open`, `container.decode`,
`frame.to_ndarray(format="gray")`, `core/video_io.py:128-196`) and hold. "AI-based" names
`AIDetector.detect` but no application path calls it: product-level prose.

---

## 8. Plan of action to 2026-09-30

The 30 September deliverable is the portal form, not the code: title (<= 100 chars),
abstract (<= 10,000), description (<= 50,000), one 6-slide PDF in the SIH template (title slide
included, template headings unchanged, points and diagrams, PDF only), one technology bucket.
It is judged as an idea; the annexure's four bands only apply at the December finale, and only
if shortlisted in the first week of November. So the only engineering worth doing this week is
what makes the numbers on the slides true.

### Fixable by 30 September (claims hygiene, about 3 hours of engineering in total)

| date | who | action | time |
|---|---|---|---|
| Wed 23 Sep, evening | lane B | take the PR #16 loaded display measurement (open to-do) and report it as measured | 30 min |
| Wed 23 Sep | Nilay | log in to the portal, confirm team, PS 26169, field list and bucket options | 15 min |
| Thu 24 Sep | lane A | `core/ai_scorer.py:174`: let the lambda accept `**kw`; rerun `python ai_scorer.py`; publish whatever it prints | 20 min + 15 min run |
| Thu 24 Sep | lane A | `core/scenario_io.py:355`: replace `is_optional_motion(...)` with `sc.motion in OPTIONAL_MOTIONS`; add a test that runs `--run` on one committed file | 20 min |
| Thu 24 Sep | lanes A/C/B | `reporting/performance_log.py:160` and `gui/session.py:122`: `Detector(flat_top=(sc.target_shape == "square"))`; add one square scenario to `test_trace_matches_core_run`. No Gaussian number moves | 30 min |
| Thu 24 Sep | lane B | PR #16 `gui/session.py:183-185`: `float()` the track, blank it when unlocked; add a test that parses every CSV cell as float; regenerate the evidence CSV; merge PR #16 | 40 min |
| Fri 25 Sep | Nilay | title, abstract (aim 2,500 to 3,500 chars) and description (aim 8,000 to 12,000) from the claims ledger in s.4, every number traced to a file | 4 h |
| Sat 26 Sep | Nilay | 6-slide PDF in the template (content below) | 4 h |
| Sat 26 Sep | lanes A/C | docs hygiene: `README.md:46-49,85-88,124-139`; mark GAPS 3 to 5 closed; rewrite `docs/technical-report.md:284` and `docs/user-manual.md:391,544` to "20 px amplitude oscillation, at most 3.35 px/frame; the annexure's linear 20 px/frame is not yet modelled" | 1 h |
| Sun 27 Sep | Nilay | check every slide and abstract number against this report's s.4 ledger and s.7 claim types; Save as Draft; submit | 1.5 h |
| Mon 28 to Wed 30 Sep | all | buffer only. No merges unless a submitted claim is found false | 0 |

Slide content the template requires, with what this entry can truthfully put there:
1. Title: PS ID 26169, the PS title verbatim, theme Smart Automation, category Software,
   team ID and registered team name from the portal.
2. Idea title and proposed solution: the frame-source architecture (one tracker, simulator or
   supplied .mp4), how it maps to coarse PAT, and what is new: paired-seed acquisition study,
   wide-field search then handover (89.2% within 2 s, a study), determinism gate, truth-free
   BP-2 export. Candidate title (99 chars): "BeaconBench: measured virtual-camera coarse
   alignment and beacon tracking for mobile FSOC terminals". Keep "AI" out of the title unless
   the learned scorer is wired into the shipped loop.
3. Technical approach: Python, NumPy, Pillow, PyAV, Tk, PyInstaller; a flowchart; the GUI
   screenshot as the working prototype; the scenario file format.
4. Feasibility and viability: the measured table including the failures (7 of 11 team grid,
   worst case 420.07 px, acquisition 29.8% / 49.4%, random motion and low light failing,
   5.4 FPS on full-screen video) and one mitigation per risk.
5. Impact and benefits: low-cost, offline, no-GPU PAT algorithm development and a reproducible
   benchmark.
6. Research and references: FSOC PAT literature, Kolmogorov and Rytov sources used in
   `core/turbulence.py`, Kalman filtering, the annexure.

Keep off the slides unless fixed and re-run by Thursday: "8 of 11 with AI", "platform at the
annexure maximum", "acquisition 0.07 s", "BP-2 at 30 fps", "all four motions pass".

### Not fixable properly by 30 September: ship as a published weakness, fix only if shortlisted

The honest answer for each of these is to publish the measured failure on slide 4 now and fix
it in October and November. Retuning the tracker this week would move every published number,
need the whole matrix re-run and re-baselined, and eat the writing time the form needs.

| weakness | why not now | fix window and size |
|---|---|---|
| random motion fails at default (finding 2) | tracker retune changes every baseline number | Oct: Q, gate and CONFIRM retune + full re-baseline, 1 to 2 days |
| low light, jitter 20, S&P 10% (finding 4) | detector change, needs its own measurement (the team already says this for S&P) | Oct: median prefilter, clipped-background statistics, 1 to 2 days |
| video track divergence and false locks (finding 3) | tracker init and SNR floor change | Oct: velocity init from the first two detections, higher full-frame SNR floor, report "locked" only with a measurement, 1 day |
| BP-2 at 5.4 FPS on 2000x2000 (finding 5) | architecture change on the video path | Oct: decimated coarse search plus ROI-only processing when locked, re-measured at 2000x2000, 1 day |
| linear platform motion (finding 9) | new disturbance model plus re-measurement | Oct: half a day |
| app-level full-screen search, 2000x2000 screen, random initial location (finding 7) | adds a component; flag it against the team's own "smallest diff" rule | Nov: wire the measured two-stage search into the app, 2 to 3 days |
| learned scorer in the loop (finding 6) | adds a component; worst-case loss rose to 94.7% in the team's own A/B | Nov: opt-in switch with the A/B shown live, 1 day |
| rebuild and clean-machine smoke of the exe after all merges | depends on the above | late Nov, half a day |

---

## 9. Three findings most likely to cost marks

1. **BP-2 on a full-screen video (re-executed).** Main's executable cannot open .mp4; with
   PR #16 it can, but at 2000x2000 the pipeline runs 5.4 to 5.9 FPS, and the tracker output
   false-locks on 23 of 30 beacon-absent frames and errs up to 424.9 px after a dropout, even
   though on continuous video the raw centroid is within 10 px on 99.3 to 99.7% of frames.
2. **Random motion fails at default settings (re-executed).** 0 of 5 seeds, 26.2 to 37.3 px
   mean error, 20.0 to 30.3% loss; with low light, jitter 20 and S&P 10% the judge matrix passes
   25 of 48 cells.
3. **"AI-based" is not in the shipped loop, and the AI A/B crashes at HEAD (re-executed).**
   `python ai_scorer.py` dies with a TypeError after the classical arm, so "8 of 11 with the
   learned scorer" cannot be reproduced.
