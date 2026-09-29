# Freeze table: every number the submission quotes

**The only list the PDF, the three portal text blocks and the video may quote**
(`SUBMISSION-CHECKLIST.md`). Each number has a key, the places that quote it, and the line of a
committed file that holds it. The video's facts file copies from here by key and takes no
number from anywhere else.

**Draft**, traced on main at `caea801`, Mon 28 September IST: #68's video speed and held-out
accuracy, and #74's (TASK-A19) jitter and worst case, carried into the deck, the text and the
report. Still to come: TASK-A24's loss and re-acquisition, and the final freeze, Wed 30 September
18:00 IST. Each re-resolves every line; the check must print `RESULT: PASS`.

`python docs/submission/check_freeze.py` checks it at whatever commit it runs on:

- every number in the deck, slide text and chart values, and in the three text blocks has a
  row here naming that place;
- every traced row's `file:line` holds its number, allowing for rounding and for a fraction
  quoted as a percentage;
- the mechanical freeze items: 6 slides, the template's headings kept, at most 150 words on a
  content slide, the PDF under 10 MB with 6 pages, each block inside its character cap, ASCII
  only.

It cannot see numbers written as words or drawn inside images, so rows whose number is a word
are traced by hand, and it cannot tell whether a number means what its key says. "Quoted in"
uses `slide 1` to `slide 6` (the PDF's pages), `title`, `abstract` and `description`.

## Traced: every measurement, with the line that holds it

### ISRO's targets and the annexure's parameters

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| target_acquisition_s | 2 s | slide 2, slide 4, abstract, description | `core/fsoc_spike.py:1445` | the five targets as the code encodes them, `TARGETS` |
| target_tracking_error_px | 10 px | slide 3, abstract, description | `core/fsoc_spike.py:1445` |  |
| target_loss_pct | 5% | abstract, description | `core/fsoc_spike.py:1445` | under 5% |
| target_reacquisition_s | 1 s | abstract, description | `core/fsoc_spike.py:1445` |  |
| target_throughput_fps | 20 FPS | abstract, description | `core/fsoc_spike.py:1445` | at least 20 |
| marking_functional_verification_pct | 20% | description | `README.md:126` | the four-band marking scheme |
| marking_benchmark_performance_1_pct | 30% | description | `README.md:127` |  |
| marking_benchmark_performance_2_pct | 30% | description | `README.md:128` |  |
| marking_technical_evaluation_pct | 20% | description | `README.md:129` |  |
| screen_px | 2000 px | slide 4, abstract, description | `baseline/acquisition_cdf.json:2` | the annexure's 2000 x 2000 screen; the video study uses the same size |
| salt_pepper_max_pct | 10% | slide 3, description | `core/scenario_io.py:91` | the annexure maximum, 0.10 as a fraction |
| jitter_max_px_per_frame | 20 px/frame | abstract, description | `core/scenario_io.py:95` | the annexure maximum |
| platform_max_px_per_frame | 20 px/frame | abstract, description | `core/scenario_io.py:100` | the annexure maximum, linear |
| noise_range_grey_levels | 0.0 to 20.0 | description | `core/scenario_io.py:89` | the range in the example error message |
| slew_default_deg_s | 5 deg/s | slide 4, abstract, description | `baseline/acquisition_cdf.json:9` | the default slew, `MAX_SLEW_DEG_S`; the full-screen study's baseline arm |
| slew_fast_deg_s | 10 deg/s | slide 2, slide 4, abstract, description | `baseline/wide_fov_acquisition.json:5` | the annexure's fastest slew; also the improved full-screen arm |
| tracking_field_horizontal_deg | 4 deg | slide 2, abstract, description | `core/fsoc_spike.py:42` |  |
| tracking_field_vertical_deg | 3 deg | description | `docs/sources/atmosphere-scales.txt:3` | 4 x 3 deg |
| wide_search_field_deg | 12.5 deg | slide 2, abstract, description | `baseline/wide_fov_acquisition.json:92` | the whole screen in one frame |
| sensor_width_px | 640 px | description | `core/fsoc_spike.py:41` |  |
| sensor_height_px | 480 px | description | `core/fsoc_spike.py:41` |  |
| microradians_per_px | 109 microradians | description | `baseline/performance_log.json:14` | 109.08 |
| tracking_target_mrad | 1.091 mrad | abstract, description | `baseline/performance_log.json:25` | the 10 px target as an angle |
| best_error_microradians | 10 microradians | abstract | `docs/technical-report.md:361` | 0.09 px x 109.08 = 9.8, 'about 10' |
| platform_turnaround_px | 200 px | description | `core/fsoc_spike.py:93` | our reading of 'linear' |
| detector_smoothing_px | 3 x 3 | description | `core/fsoc_spike.py:718` | `_box3`, against impulse noise |
| lock_confirm_detections | three | description | `core/fsoc_spike.py:939` | consecutive accepted detections before lock |

### The scenario suite

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| scenarios_total | 12 | slide 4, abstract, description | `docs/technical-report.md:668` | 'twelve' in words too |
| scenarios_meeting_four_targets | 10 of 12 | slide 4, abstract, description | `baseline/hard_conditions_a19.json:5` | 'Ten of twelve' in the text blocks; `verify.py` [3/7] counts it from `baseline/scenario_baseline.json`; 9 of 12 before TASK-A19 |
| best_mean_error_px | 0.09 px | abstract, description | `baseline/scenario_baseline.json:20` | straight line through haze |
| reacquisition_s | 0.80 s | abstract, description | `baseline/scenario_baseline.json:11` | after the forced dropout |
| salt_pepper_max_error_px | 0.14 px | slide 3, description | `baseline/scenario_baseline.json:72` | since TASK-A12's detector change; slide 3's re-captured run logged the same |
| salt_pepper_max_loss_pct | 4.33% | description | `baseline/scenario_baseline.json:75` |  |
| salt_pepper_max_error_before_a12_px | 8.22 px | description | `tasks/TASK-C10.md:527` | before TASK-A12 |
| salt_pepper_max_error_before_px | 11.68 px | description | `docs/sources/shape-motion-results-a7.txt:64` | before TASK-A11 and TASK-A9 |
| lowlight_random_error_px | 10.84 px | slide 4, abstract, description | `baseline/verifier_scenarios.json:94` | the classical detector, the low-light mode off; the shipped loop reads 7.30 px since TASK-A30 (7.73 px since TASK-A28; `baseline/scenario_baseline.json:46`), and the text still says 10.84 |
| jitter_max_error_px | 0.92 px | slide 4, description | `baseline/scenario_baseline.json:85` | meets all four targets since TASK-A19 |
| jitter_max_loss_pct | 4.33% | description | `baseline/scenario_baseline.json:88` | since TASK-A19 |
| jitter_max_error_before_px | 11.04 px | abstract, description | `docs/sources/shape-motion-results-a11.txt:70` | before TASK-A9 |
| platform_linear_max_error_px | 6.44 px | description | `baseline/lowlight_grid.json:143` | the grid before TASK-A30; the shipped loop reads 1.00 px since it (`baseline/scenario_baseline.json:150`), and the text still says 6.44 |
| platform_linear_max_p95_px | 50.66 px | description | `baseline/lowlight_grid.json:144` | the grid before TASK-A30; the shipped loop reads 0.34 px since it (`baseline/scenario_baseline.json:151`), and the text still says 50.66 |
| worst_case_error_px | 3.88 px | slide 4, abstract, description | `baseline/scenario_baseline.json:137` | every annexure maximum at once, a published failure; since TASK-A19 it fails on loss |
| worst_case_loss_pct | 5.83% | slide 4, abstract, description | `baseline/scenario_baseline.json:140` | over the 5% target |
| worst_case_error_before_px | 449.33 px | description | `tasks/TASK-C10.md:528` | before TASK-A12 |
| worst_case_saturation_pct | 36.5% | slide 4, abstract, description | `baseline/scenario_baseline.json:143` | 'more than one frame in three' |
| jitter_max_error_before_a19_px | 14.06 px | abstract, description | `tasks/TASK-A19.md:18` | before TASK-A19, a published failure |
| jitter_max_loss_before_a19_pct | 6.67% | description | `tasks/TASK-A19.md:18` | before TASK-A19 |
| worst_case_error_before_a19_px | 53.25 px | description | `tasks/TASK-A19.md:19` | before TASK-A19 |
| ab_classical_worst_case_error_px | 53.25 px | description | `docs/sources/ai-scorer-results.txt:48` | the A/B's classical arm, run before TASK-A19 |
| ab_classical_worst_case_loss_pct | 27.83% | description | `docs/sources/ai-scorer-results.txt:48` | as above |
| impulse_combination_density_pct | 2% | description | `core/test_scenario_io.py:372` | in rain, with Poisson noise and jitter |
| impulse_combination_error_px | 2.93 px | description | `core/test_scenario_io.py:378` | since TASK-A12's detector change, inside 10 px |
| impulse_combination_error_before_px | 25.36 px | description | `core/test_scenario_io.py:378` | before TASK-A12, a published failure |

### Held-out seeds

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| platform_seeds_held | 20 of 20 | slide 4, abstract, description | `tasks/TASK-C10.md:296` | report seeds, 5 to 20 px/frame; '20/20' on slide 4 |
| platform_seeds_held_before | 0 of 20 | description | `tasks/TASK-C10.md:296` | before TASK-A11 |
| platform_rate_min_px_per_frame | 5 px/frame | abstract, description | `baseline/platform_boundary.json:6` | the lowest rate measured |
| random_seeds_held | 10 of 10 | slide 4, abstract, description | `tasks/TASK-C10.md:358` | report seeds 10 to 19, held out; '10/10' on slide 4 |
| random_seeds_held_before | 0 of 20 | description | `tasks/TASK-C10.md:164` | before TASK-A9 |
| random_margin_px | 0.85 to 3.20 px | description | `tasks/TASK-C10.md:364` | inside the 10 px target |
| lowlight_held_out | 64 of 80 | slide 4, abstract, description | `tasks/TASK-C10.md:588` | low light at noise 10 and 6, 30 + 34 of 40 in `baseline/hard_conditions.json`; '64/80' on slide 4 |
| lowlight_held_out_before | 18 of 80 | description | `tasks/TASK-C10.md:588` | before TASK-A12, 8 + 10 of 40 |
| salt_pepper_held_out | 40 of 40 | slide 4, abstract, description | `baseline/hard_conditions.json:16` | report seeds 10 to 19 on the four mandatory motions; '40/40' on slide 4 |
| salt_pepper_held_out_before | 10 | description | `baseline/hard_conditions.json:8` | of 40, before TASK-A12 |
| jitter_held_out | 39 of 40 | abstract, description | `baseline/hard_conditions_a19.json:4` | report seeds 10 to 19 on the four mandatory motions, TASK-A19; 0 of 40 before |
| random_hypotheses_refuted | four | description | `docs/technical-report.md:678` | pre-registered, all refuted |

### Acquisition

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| acq_full_screen_within_2s_pct | 29.8% | abstract, description | `baseline/acquisition_cdf.json:15` | 5 deg/s, a published failure |
| acq_full_screen_spawns | 500 | abstract, description | `baseline/acquisition_cdf.json:12` | random spawns |
| acq_full_screen_median_s | 3.750 s | description | `baseline/acquisition_cdf.json:16` |  |
| acq_full_screen_fast_within_2s_pct | 49.4% | description | `baseline/acquisition_cdf.json:1041` | 10 deg/s, half-tile offset |
| acq_full_screen_fast_median_s | 2.033 s | description | `baseline/acquisition_cdf.json:1042` |  |
| acq_timeouts_superseded | 169 of 500 | description | `baseline/acquisition_cdf.json:2061` | the 2 September deck's defect, corrected |
| acq_wide_within_2s_pct | 89.2% | slide 2, abstract, description | `baseline/wide_fov_acquisition.json:102` | 0.8917, the same at every sky fraction |
| acq_wide_median_s | 0.167 s | description | `baseline/wide_fov_acquisition.json:103` |  |
| acq_wide_spawns | 120 | abstract, description | `baseline/wide_fov_acquisition.json:99` |  |
| app_random_starts | 20 | slide 4, abstract, description | `baseline/annexure_default.json:163` | TASK-A16's held-out seeds 300 to 319, one start each, run on the four mandatory motions |
| app_random_runs | 80 | abstract, description | `baseline/annexure_default.json:148` | runs per arm, all 80 acquired |
| app_5dps_runs_within_2s | 74 | abstract, description | `baseline/annexure_default.json:149` | of 80 runs, at 5 deg/s, the annexure's default |
| app_5dps_starts_within_2s | 16 | slide 4, abstract, description | `baseline/annexure_default.json:164` | of 20 starts whose every run acquires within 2 s; '16/20' on slide 4 |
| app_5dps_starts_bar | 17 | abstract, description | `tasks/TASK-A16.md:202` | pre-registered, missed by one start |
| app_5dps_median_s | 0.95 s | description | `baseline/annexure_default.json:150` |  |
| app_5dps_slowest_s | 2.1 s | description | `baseline/annexure_default.json:151` |  |
| app_5dps_late_runs | 6 | description | `tasks/TASK-A16.md:277` | 80 - 74; all in the band the search reaches third |
| app_late_frames | 1 to 3 frames | description | `tasks/TASK-A16.md:278` | how late each of the 6 is |
| app_10dps_runs_within_2s | 80 of 80 | abstract, description | `baseline/annexure_default.json:3172` | 10 deg/s, the annexure's maximum |
| app_10dps_starts_within_2s | 20 of 20 | slide 4 | `baseline/annexure_default.json:3187` | '20/20' on slide 4 |
| app_10dps_median_s | 0.55 s | description | `baseline/annexure_default.json:3173` |  |
| app_10dps_slowest_s | 1.167 s | description | `baseline/annexure_default.json:3174` | 1.1667 |
| app_all_four_all_frames | 7 | description | `baseline/annexure_default.json:161` | of 80, at 5 deg/s; target loss counts the search |
| app_all_four_from_first_lock | 73 | description | `baseline/annexure_default.json:162` | of 80, at 5 deg/s |
| search_first_view_height_deg | 9.4 deg | description | `tasks/TASK-C10.md:636` | a 12.5 deg field on the 4:3 sensor |
| acq_wide_misses | one in nine | slide 2, description | `baseline/wide_fov_acquisition.json:102` | 100 - 89.17 = 10.83%, one in 9.2 |
| acq_narrow_control_within_2s_pct | 42.5% | slide 2 | `baseline/wide_fov_acquisition.json:18` | the 4 deg control, like for like with 89.2% |
| screen_in_tracking_fields | about thirteen | description | `baseline/acquisition_cdf.json:3` | 12.5 x 12.5 deg over 4 x 3 deg = 13.0 |

### Identity under a distractor

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| identity_stock_wrong_pct | 46.67% | slide 2, abstract, description | `tasks/TASK-C10.md:309` | 1337 of 2865 locked frames over the five stock rows of `baseline/multi_target_results.json` |
| identity_detector_wrong_pct | 0.00% | slide 2, abstract, description | `baseline/multi_target_results.json:30` | 0.0 on all five identity rows |
| identity_separation_min_deg | 0.15 deg | description | `baseline/multi_target_results.json:23` |  |
| identity_separation_max_deg | 1.20 deg | description | `baseline/multi_target_results.json:127` |  |
| identity_separations | five | description | `docs/technical-report.md:724` |  |

### Supplied video

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| video_roundtrip_arrays_px | 0.362 px | description | `GAPS-AGAINST-THE-RUBRIC.md:66` | uncompressed frames |
| video_roundtrip_crf18_px | 0.363 px | slide 2, abstract, description | `GAPS-AGAINST-THE-RUBRIC.md:67` | our H.264 round trip at 640 x 480 |
| video_quality_high_crf | 18 | description | `GAPS-AGAINST-THE-RUBRIC.md:67` | 'quality 18' |
| video_quality_low_crf | 28 | description | `GAPS-AGAINST-THE-RUBRIC.md:79` | 'quality 28' |
| video_crf28_mean_px | 7.036 px | description | `GAPS-AGAINST-THE-RUBRIC.md:79` |  |
| video_crf28_rmse_px | 35.996 px | description | `GAPS-AGAINST-THE-RUBRIC.md:79` |  |
| video_crf28_worst_frame_px | 227.315 px | description | `GAPS-AGAINST-THE-RUBRIC.md:79` |  |
| video_crf28_loss_pct | 0.50% | description | `GAPS-AGAINST-THE-RUBRIC.md:79` |  |
| video_2000_fps_audit | 5.44 FPS | slide 4, abstract, description | `docs/submission/JUDGE-REPORT.md:96` | our own blind review |
| video_2000_fps_median | 26.80 FPS | slide 4, abstract, description | `baseline/fullscreen_video_a12.json:12` | median of 5 held-out videos, one laptop (i7-1360P), the code as submitted, run once by protocol on 25 Sept |
| video_2000_fps_with_dropout | 20.53 FPS | description | `baseline/fullscreen_video_a12.json:13` |  |
| video_2000_fps_slowest | 18.34 FPS | abstract, description | `baseline/fullscreen_video_a12.json:16` | below the 20 FPS target |
| video_2000_fps_second_run | 30.58 FPS | description | `baseline/fullscreen_video_a12.json:1605` | made after the first run was seen; disclosed, not published |
| video_2000_held_out_videos | 5 | abstract, description | `tasks/TASK-C10.md:453` | seeds 11 to 15 |
| video_2000_dropout_s | 0.9 s | description | `baseline/fullscreen_video.json:10` |  |
| video_2000_first_lock_error_px | 39.45 px | description | `baseline/fullscreen_video.json:437` | the largest of the 5 runs without a dropout, 39.03 to 39.45 |
| video_2000_dropout_worst_min_px | 21.77 px | description | `baseline/fullscreen_video.json:200` | the least bad of the 5, with TASK-A26b's restart (101.94 px before) |
| video_2000_dropout_worst_min_px_before_a26b | 101.94 px | slide 4 | `baseline/fullscreen_video_a12.json:208` | before TASK-A26b; slide 4 moves to 21.77 px in tonight's rebuild |
| video_2000_dropout_worst_max_px | 47.13 px | description | `baseline/fullscreen_video.json:400` | the worst of the 5, with TASK-A26b's restart (862.33 px before) |
| video_2000_dropout_worst_max_px_before_a26b | 862.33 px | slide 4 | `baseline/fullscreen_video_a12.json:416` | before TASK-A26b; slide 4 moves to 47.13 px in tonight's rebuild |
| video_2000_dropout_frames | 27 | description | `baseline/fullscreen_video.json:197` | beacon-absent frames in the 0.9 s dropout; 5 of them reported locked on each video with TASK-A26b |

### Throughput and the verification gate

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| throughput_ci_fps | 84 to 100 FPS | description | `.github/workflows/regression.yml:42` | a quiet CI runner at 640 x 480, 2026-09-18 |
| throughput_loaded_laptop_fps | 13.8 FPS | description | `tasks/TASK-C3.md:26` |  |
| verification_checks | 14 | slide 5, description | `TASKS.md:91` | `verify.py` prints `all 14 checks` |

### The learned scorer, beside the classical detector

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| scorer_training_patches | 16,000 | description | `tasks/TASK-C10.md:142` |  |
| scorer_patch_size_px | 21 x 21 | description | `core/ai_scorer.py:34` | the learned scorer's input patch, `P = 21` |
| scorer_training_accuracy | 0.997 | description | `docs/sources/ai-scorer-results.txt:14` |  |
| scorer_heldout_accuracy | 0.9965 | description | `baseline/ai_scorer_results.json:346` | 8,000 patches it never trained on, same simulator, own seed |
| scorer_heldout_patches | 8,000 | description | `baseline/ai_scorer_results.json:347` |  |
| ab_classical_scenarios | 12 |  | `baseline/ai_scorer_results.json:173` | the classical arm of the A/B as regenerated for C13 (#110), low-light mode on; counts the scored loss and re-acquisition (the record's note_a24); quoted from tonight's rebuild (C14) |
| ab_learned_scenarios | 11 |  | `baseline/ai_scorer_results.json:344` | the learned arm of the same run; an option in the loop since TASK-A15 (#46), classical the default; quoted from tonight's rebuild (C14) |
| ab_classical_scenarios_before_a19 | 9 | abstract, description | `docs/sources/ai-scorer-results.txt:29` | the classical arm of the A/B run before TASK-A19, as the text still quotes it; goes in tonight's rebuild (C14) |
| ab_learned_scenarios_before_a19 | 10 | abstract, description | `docs/sources/ai-scorer-results.txt:44` | '10 of 12' in the A/B run before TASK-A19; goes in tonight's rebuild (C14) |
| ab_learned_lowlight_error_px | 7.28 px | slide 4, description | `docs/sources/ai-scorer-results.txt:35` |  |
| ab_learned_lowlight_loss_pct | 4.5% | abstract, description | `docs/sources/ai-scorer-results.txt:35` | the extra scenario, against the 5% limit |
| ab_learned_worst_case_error_px | 76.80 px | description | `docs/sources/ai-scorer-results.txt:48` | abstention, not accuracy |
| ab_learned_worst_case_loss_pct | 93.67% | description | `docs/sources/ai-scorer-results.txt:48` |  |

### Scintillation and turbulence

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| scintillation_severe_rytov | 3.81 | description | `baseline/scintillation_results.json:102` | Rytov variance 3.806 |
| scintillation_severe_error_px | 0.504 px | description | `baseline/scintillation_results.json:106` |  |
| scintillation_severe_loss_pct | 7.00% | description | `baseline/scintillation_results.json:108` | fails the 5% target |
| turbulence_worst_cn2 | 1e-14 | slide 6, description | `docs/sources/atmosphere-scales.txt:20` | Cn2 |
| turbulence_worst_path_km | 5 km | slide 6, description | `docs/sources/atmosphere-scales.txt:20` |  |
| turbulence_seeing_px | 0.48 px | slide 6, description | `docs/sources/atmosphere-scales.txt:20` | seeing disc, the largest angular effect; slide 6 chart |
| turbulence_angle_of_arrival_px | 0.167 px | slide 6 | `docs/sources/atmosphere-scales.txt:20` | slide 6 chart |
| turbulence_diffraction_px | 0.14 px | slide 6 | `docs/sources/atmosphere-scales.txt:10` | slide 6 chart; 1550 nm through 100 mm |
| kolmogorov_constant | 6.88 | slide 6, description | `core/turbulence.py:117` | the literature value |
| kolmogorov_exponent | 5/3 | slide 6, description | `core/turbulence.py:117` |  |
| phase_screen_fitted_exponent | 1.652 | slide 6, description | `docs/sources/turbulence-finite-screen.txt:15` | against 5/3, 1.667 |

## Not measurements: slide numbers, identifiers, dates and list numbering

| number | quoted in | why it is not traced |
|---|---|---|
| 2 | slide 2 | the slide number; "(row 2)" points at the slide's own second innovation |
| 3 | slide 3 | the slide number, and "Python 3" |
| 4 | slide 4 | the slide number |
| 5 | slide 5 | the slide number |
| 6 | slide 6 | the slide number |
| 1 | slide 5 | "1 laptop": a design statement (no GPU, cloud or internet), not a measurement |
| 3 | slide 5 | "3 runtime packages": NumPy, Pillow and PyAV, as `README.md` names them |
| 0 | slide 5 | "0 external datasets, logins or paid licences": a design statement |
| 2026 | slide 1 | the year of the hackathon |
| 163605 | slide 1 | the team's ID on the SIH portal (checklist N3) |
| 26169 | slide 1, slide 6, description | the problem statement's ID |
| 9354 | slide 6, description | the SPIE volume of the MIT NODE paper |
| 2508.08950 | slide 6, description | an arXiv identifier |
| 2025 | slide 6, description | a publication year, arXiv:2508.08950 |
| 2023 | slide 6, description | a publication year, arXiv:2309.10999 and arXiv:2304.02804 |
| 2015 | slide 6, description | a publication year, Proc. SPIE 9354 |
| 93540O | description | the SPIE article number |
| 2309.10999 | slide 6, description | an arXiv identifier |
| 2304.02804 | slide 6, description | an arXiv identifier |
| 1 | description | section and list numbering, and the band name Benchmark Performance-1 |
| 2 | description | section and list numbering, the band name Benchmark Performance-2, and the date of the 2 September deck |
| 3 | description | section and list numbering, and "Python 3" |
| 4 | description | section and list numbering |
| 5 | description | section and list numbering |
| 35 | description | the refused input in the example error message |
