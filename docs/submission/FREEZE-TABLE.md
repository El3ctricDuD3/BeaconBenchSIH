# Freeze table: every number the submission quotes

**The only list the PDF, the three portal text blocks and the video may quote.**
Each number has a key, the places that quote it, and the line of a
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
| target_acquisition_s | 2 s | slide 2, abstract, description | `core/fsoc_spike.py:1445` | the five targets as the code encodes them, `TARGETS` |
| target_tracking_error_px | 10 px | abstract, description, demo video | `core/fsoc_spike.py:1445` |  |
| batch_starts_choice | 100 | slide 3, description | `gui/batch_runs.py:28` | the window's Run N starts button: 20, 100 or 200 random starts, `CHOICES` |
| batch_starts_choice_20 | 20 | demo video | `gui/batch_runs.py:28` | the smallest choice of the window's Run N starts button, shown in the video |
| playback_slowest | 0.1x | description, demo video | `gui/main.py:55` | playback speeds 1x, 0.5x, 0.25x, 0.1x, `PLAYBACK`; display only |
| link_handover_assumed_urad | 50 microradians | description | `core/mission_pass.py:90` | the link readout's assumed hand-over range |
| link_orbit_assumed_km | 550 km | description | `core/mission_pass.py:86` | the assumed pass for the point-ahead angle |
| target_loss_pct | 5% | abstract, description | `core/fsoc_spike.py:1445` | under 5% |
| target_reacquisition_s | 1 s | abstract, description | `core/fsoc_spike.py:1445` |  |
| target_throughput_fps | 20 FPS | abstract, description | `core/fsoc_spike.py:1445` | at least 20 |
| marking_functional_verification_pct | 20% | description | `docs/sources/ledger.md:13` | the four-band marking scheme |
| marking_benchmark_performance_1_pct | 30% | description | `docs/sources/ledger.md:14` |  |
| marking_benchmark_performance_2_pct | 30% | description | `docs/sources/ledger.md:15` |  |
| marking_technical_evaluation_pct | 20% | description | `docs/sources/ledger.md:16` |  |
| screen_px | 2000 px | slide 4, slide 5, abstract, description, demo video | `baseline/acquisition_cdf.json:2` | the annexure's 2000 x 2000 screen; the video study uses the same size |
| salt_pepper_max_pct | 10% | description | `core/scenario_io.py:91` | the annexure maximum, 0.10 as a fraction |
| jitter_max_px_per_frame | 20 px/frame | abstract, description | `core/scenario_io.py:95` | the annexure maximum |
| platform_max_px_per_frame | 20 px/frame | abstract, description | `core/scenario_io.py:100` | the annexure maximum, linear |
| noise_range_grey_levels | 0.0 to 20.0 | description | `core/scenario_io.py:89` | the range in the example error message |
| slew_default_deg_s | 5 deg/s | slide 4, abstract, description | `baseline/acquisition_cdf.json:9` | the default slew, `MAX_SLEW_DEG_S`; the full-screen study's baseline arm |
| slew_fast_deg_s | 10 deg/s | slide 2, abstract, description | `baseline/wide_fov_acquisition.json:5` | the annexure's fastest slew; also the improved full-screen arm |
| tracking_field_horizontal_deg | 4 deg | slide 2, abstract, description | `core/fsoc_spike.py:42` |  |
| tracking_field_vertical_deg | 3 deg | description | `docs/sources/atmosphere-scales.txt:3` | 4 x 3 deg |
| wide_search_field_deg | 12.5 deg | slide 2, abstract, description | `baseline/wide_fov_acquisition.json:92` | the whole screen in one frame |
| sensor_width_px | 640 px | description | `core/fsoc_spike.py:41` |  |
| sensor_height_px | 480 px | description | `core/fsoc_spike.py:41` |  |
| microradians_per_px | 109 microradians | description | `baseline/performance_log.json:14` | 109.08 |
| tracking_target_mrad | 1.091 mrad | abstract, description | `baseline/performance_log.json:25` | the 10 px target as an angle |
| best_error_microradians | 10 microradians | abstract | `docs/technical-report.md:360` | 0.09 px x 109.08 = 9.8, 'about 10' |
| platform_turnaround_px | 200 px | description | `core/fsoc_spike.py:93` | our reading of 'linear' |
| detector_smoothing_px | 3 x 3 | description | `core/fsoc_spike.py:718` | `_box3`, against impulse noise |
| lock_confirm_detections | three | description | `core/fsoc_spike.py:939` | consecutive accepted detections before lock |

### The scenario suite

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| scenarios_total | 12 | slide 4, abstract, description | `docs/technical-report.md:573` | 'twelve' in words too |
| scenarios_meeting_four_targets | 12 of 12 | slide 4, abstract, description, demo video | `docs/sources/ledger.md:20` | the scored pair: loss on the frames where the beacon is visible, re-acquisition from its reappearance, as `fs.verdict` scores them; 'All twelve' in the text blocks; `verify.py` [3/7] counts it from `baseline/scenario_baseline.json` |
| scenarios_meeting_four_targets_strict | 11 of 12 | slide 4, abstract, description | `docs/sources/ledger.md:21` | loss over all frames and re-acquisition from the loss declaration; the worst case fails on loss, 5.83%; 'eleven' in the text blocks |
| heldout_cells_hold | 159 of 161 | slide 4, slide 5, abstract, description | `docs/sources/ledger.md:27` | held-out cells meeting all four targets over all frames (160 on the scored pair), report seeds 10 to 19, never used for tuning (`baseline/reversal_report.json`); the no-network control holds the same 159 (`baseline/hard_conditions_lowlight_ctl.json`) |
| heldout_cells_hold_scored | 160 | abstract, description | `docs/sources/ledger.md:27` | the same 161 held-out cells on the scored pair (loss on visible frames, re-acquisition from reappearance): 160 |
| best_mean_error_px | 0.09 px | abstract, description | `baseline/scenario_baseline.json:20` | straight line through haze |
| reacquisition_s | 0.80 s | abstract, description | `baseline/scenario_baseline.json:11` | after the forced dropout |
| salt_pepper_max_error_px | 0.14 px | description | `baseline/scenario_baseline.json:72` | since TASK-A12's detector change; slide 3's re-captured run logged the same |
| salt_pepper_max_loss_pct | 4.33% | description | `baseline/scenario_baseline.json:75` |  |
| salt_pepper_max_visible_loss_pct | 0.35% | description | `baseline/scenario_baseline.json:79` | visible-frame loss |
| baseline_mean_error_px | 0.12 px | demo video | `baseline/scenario_baseline.json:7` | the baseline scenario (circular, clear, 10 px spot) that take A runs; the window shows the same 0.12 px |
| lowlight_random_error_px | 7.30 px | slide 4, description, demo video | `baseline/scenario_baseline.json:46` | the shipped loop since TASK-A30 (7.73 px since TASK-A28) |
| lowlight_random_error_px_mode_off | 10.84 px | description | `baseline/verifier_scenarios.json:94` | the classical detector with the low-light mode off: 'which failed at 10.84 px' |
| jitter_max_error_px | 0.92 px | description | `baseline/scenario_baseline.json:85` | meets all four targets since TASK-A19 |
| jitter_max_loss_pct | 4.33% | description | `baseline/scenario_baseline.json:88` | since TASK-A19 |
| jitter_max_error_before_px | 11.04 px | abstract, description | `docs/sources/shape-motion-results-a11.txt:70` | before TASK-A9 |
| platform_linear_max_error_px | 1.00 px | slide 4, abstract, description | `baseline/scenario_baseline.json:150` | 20 px/frame, since TASK-A30's restart on a fast reversal (6.44 px before) |
| platform_linear_max_p95_px | 0.34 px | slide 4, description | `baseline/scenario_baseline.json:151` | the same run's p95 (50.66 px before TASK-A30) |
| worst_case_error_px | 3.88 px | slide 4, abstract, description, demo video | `baseline/scenario_baseline.json:137` | every annexure maximum at once, a published failure; since TASK-A19 it fails on loss |
| worst_case_loss_pct | 5.83% | slide 4, abstract, description, demo video | `baseline/scenario_baseline.json:140` | over the 5% target |
| worst_case_loss_visible_pct | 1.93% | slide 4, abstract, description, demo video | `baseline/scenario_baseline.json:144` | the scored loss, on the frames where the beacon is visible |
| worst_case_random_starts_all_four | 62 | slide 4, abstract, description, demo video | `baseline/scorecard.json:1698` | of 100 starts (sample size on line 1699); TASK-A45: TASK-A21's protocol re-measured on today's code (617883e), scored pair |
| worst_case_random_starts_n | 100 | slide 4, abstract, description, demo video | `baseline/scorecard.json:1699` | the compound worst case sample size, TASK-A45: TASK-A21's protocol re-measured on today's code (617883e) |
| worst_case_random_starts_ci_low_pct | 52.21% | abstract, description | `baseline/scorecard.json:1702` | Wilson 95% lower bound; TASK-A45: TASK-A21's protocol re-measured on today's code (617883e) |
| worst_case_random_starts_ci_high_pct | 70.90% | abstract, description | `baseline/scorecard.json:1703` | Wilson 95% upper bound; TASK-A45: TASK-A21's protocol re-measured on today's code (617883e) |
| worst_case_random_starts_all_four_strict | 0 | abstract, description | `baseline/scorecard.json:1725` | every frame; TASK-A45: TASK-A21's protocol re-measured on today's code (617883e) |
| worst_case_random_starts_loss | 67 | description | `baseline/scorecard.json:1680` | of 100: loss under 5% on visible frames; TASK-A45: TASK-A21's protocol re-measured on today's code (617883e) |
| worst_case_random_starts_error | 91 | description | `baseline/scorecard.json:1671` | of 100: mean error within 10 px; TASK-A45: TASK-A21's protocol re-measured on today's code (617883e) |
| worst_case_random_starts_acq | 95 | description | `baseline/scorecard.json:1662` | of 100: acquisition within 2 s; TASK-A45: TASK-A21's protocol re-measured on today's code (617883e) |
| worst_case_random_starts_reacq | 89 | description | `baseline/scorecard.json:1689` | of 100: re-acquisition within 1 s from reappearance; TASK-A45: TASK-A21's protocol re-measured on today's code (617883e) |
| worst_case_saturation_pct | 36.5% | abstract, description | `baseline/scenario_baseline.json:143` | 'more than one frame in three' |
| jitter_max_error_before_a19_px | 14.06 px | abstract, description | `docs/sources/ai-scorer-results.txt:23` | before TASK-A19, a published failure |
| jitter_max_loss_before_a19_pct | 6.67% | description | `docs/sources/ai-scorer-results.txt:23` | before TASK-A19 |
| worst_case_error_before_a19_px | 53.25 px | description | `docs/sources/ai-scorer-results.txt:27` | before TASK-A19 |
| ab_classical_worst_case_error_px | 53.25 px | description | `docs/sources/ai-scorer-results.txt:48` | the A/B's classical arm, run before TASK-A19 |
| impulse_combination_density_pct | 2% | description | `core/test_scenario_io.py:372` | in rain, with Poisson noise and jitter |
| impulse_combination_error_px | 2.93 px | description | `core/test_scenario_io.py:378` | since TASK-A12's detector change, inside 10 px |
| impulse_combination_error_before_px | 25.36 px | description | `core/test_scenario_io.py:378` | before TASK-A12, a published failure |
| square_equal_peak_scenarios | 11 of 12 | abstract, description | `docs/sources/square-default-results.txt:23` | ISRO's default square at the round spot's peak brightness, on today's code (baseline/scenario_baseline_square.json, from lane-a/a41-square-default): scored four-target total; only the compound worst case misses (8.76% visible-frame loss) |
| square_worst_case_visible_loss_pct | 8.76% | description | `docs/sources/square-default-results.txt:20` | ISRO's default square in the compound worst case, loss on visible frames, today's code (the round spot: 1.93%) |
| square_flux_matched_scenarios | 11 of 12 | abstract, description | `docs/sources/shape-motion-results.txt:94` | "11 of 12 with a flux-matched square", dimmed to the round spot's total light |
| square_flux_matched_worst_vis_loss_pct | 9.81% | description | `docs/sources/shape-motion-results.txt:89` | the compound worst case, loss on the frames where the beacon is visible |

### Held-out seeds

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| platform_seeds_held | 20 of 20 | slide 4, abstract, description | `docs/sources/ledger.md:35` | report seeds, 5 to 20 px/frame; '20/20' on slide 4 |
| platform_seeds_held_before | 0 of 20 | description | `docs/sources/ledger.md:35` | before TASK-A11 |
| platform_rate_min_px_per_frame | 5 px/frame | abstract, description | `baseline/platform_boundary.json:6` | the lowest rate measured |
| random_seeds_held | 10 of 10 | abstract, description | `docs/sources/ledger.md:36` | report seeds 10 to 19, held out; '10/10' on slide 4 |
| random_seeds_held_before | 0 of 20 | description | `docs/sources/ledger.md:38` | before TASK-A9 |
| random_margin_px | 0.85 to 3.20 px | description | `docs/sources/ledger.md:37` | inside the 10 px target |
| lowlight_held_out | 40 of 40 | description | `docs/sources/ledger.md:28` | at each of the two noise levels, 10 and 6, since TASK-A28, unchanged by TASK-A30 (`baseline/reversal_report.json`); 64 of 80 before TASK-A28 |
| lowlight_held_out_before | 18 of 80 | description | `docs/sources/ledger.md:29` | before TASK-A12, 8 + 10 of 40 |
| salt_pepper_held_out | 40 of 40 | slide 4, abstract, description | `baseline/hard_conditions.json:16` | report seeds 10 to 19 on the four mandatory motions; '40/40' on slide 4 |
| salt_pepper_held_out_before | 10 | description | `baseline/hard_conditions.json:8` | of 40, before TASK-A12 |
| jitter_held_out | 39 of 40 | slide 4, abstract, description | `baseline/hard_conditions_a19.json:4` | report seeds 10 to 19 on the four mandatory motions, TASK-A19; 0 of 40 before |
| random_hypotheses_refuted | four | description | `docs/technical-report.md:667` | pre-registered, all refuted |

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
| app_5dps_starts_within_2s | 16 | abstract, description | `baseline/annexure_default.json:164` | of 20 starts whose every run acquires within 2 s; '16/20' on slide 4 |
| app_5dps_median_s | 0.95 s | description | `baseline/annexure_default.json:150` |  |
| app_5dps_slowest_s | 2.1 s | description | `baseline/annexure_default.json:151` |  |
| app_5dps_late_runs | 6 | description | `docs/sources/ledger.md:46` | 80 - 74; all in the band the search reaches third |
| app_10dps_runs_within_2s | 80 of 80 | abstract, description | `baseline/annexure_default.json:3172` | 10 deg/s, the annexure's maximum |
| app_10dps_starts_within_2s | 20 of 20 | slide 4 | `baseline/annexure_default.json:3187` | 20 of 20 starts; slide 4's chart shows this arm as 80 of 80 runs |
| app_10dps_median_s | 0.55 s | description | `baseline/annexure_default.json:3173` |  |
| app_10dps_slowest_s | 1.167 s | description | `baseline/annexure_default.json:3174` | 1.1667 |
| app_all_four_all_frames | 7 | description | `baseline/annexure_default.json:161` | of 80, at 5 deg/s; target loss counts the search |
| app_all_four_from_first_lock | 73 | description | `baseline/annexure_default.json:162` | of 80, at 5 deg/s |
| search_first_view_height_deg | 9.4 deg | description | `docs/sources/ledger.md:44` | a 12.5 deg field on the 4:3 sensor |
| acq_wide_misses | one in nine | slide 2, description | `baseline/wide_fov_acquisition.json:102` | 100 - 89.17 = 10.83%, one in 9.2 |
| acq_narrow_control_within_2s_pct | 42.5% | slide 2 | `baseline/wide_fov_acquisition.json:18` | the 4 deg control, like for like with 89.2% |
| screen_in_tracking_fields | about thirteen | description | `docs/sources/screen-field-area.txt:1` | derived world-to-sensor area ratio, 2000 x 2000 / (640 x 480), using core/fsoc_spike.py:41 and :109 |

### Identity under a distractor

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| identity_stock_wrong_pct | 44.28% | slide 2, abstract, description | `docs/sources/decoy-record.txt:1` | 1269 of 2866 locked frames over the five stock rows of `baseline/multi_target_results.json` (TASK-A36, #128) |
| identity_detector_wrong_pct | 0.00% | slide 2, abstract, description | `baseline/multi_target_results.json:32` | 0.0 on all five identity rows |
| identity_separation_min_deg | 0.15 deg | description | `baseline/multi_target_results.json:25` |  |
| identity_separation_max_deg | 1.20 deg | description | `baseline/multi_target_results.json:137` |  |
| identity_separations | five | description | `core/multi_target_run.py:26` |  |

### Supplied video

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| video_roundtrip_arrays_px | 0.362 px mean tracking error | description | `docs/sources/video-roundtrip-results.txt:14` | in-memory arrays, same seed and scenario as the H.264 runs |
| video_roundtrip_crf18_px | 0.363 px mean tracking error | slide 2, abstract, description | `docs/sources/video-roundtrip-results.txt:15` | PyAV 18.1.0, libavcodec 62.28.102 |
| video_quality_high_crf | 18 | abstract, description | `docs/sources/video-roundtrip-results.txt:15` | CRF 18 |
| video_quality_low_crf | 28 | description | `docs/sources/video-roundtrip-results.txt:16` | 'quality 28' |
| video_crf28_mean_px | 7.309 px mean tracking error | description | `docs/sources/video-roundtrip-results.txt:16` | PyAV 18.1.0, libavcodec 62.28.102 |
| video_crf28_rmse_px | 37.071 px RMSE | description | `docs/sources/video-roundtrip-results.txt:16` | PyAV 18.1.0, libavcodec 62.28.102 |
| video_crf28_worst_frame_px | 225.507 px maximum | description | `docs/sources/video-roundtrip-results.txt:16` | PyAV 18.1.0, libavcodec 62.28.102 |
| video_crf28_loss_pct | 0.50% | description | `docs/sources/video-roundtrip-results.txt:16` | PyAV 18.1.0, libavcodec 62.28.102 |
| video_2000_fps_with_dropout | 55.61 FPS | description | `baseline/speed_protocol_a18.json:8323` | the five videos with the 0.9 s dropout |
| video_2000_fps_median | 61.58 FPS | slide 4, abstract, description | `baseline/speed_protocol_a18.json:8322` | TASK-A18's pre-registered timing protocol on its build (#67), one laptop (i7-1360P): median of the three run medians over the 5 videos without a dropout; measured Mon 28 Sept on TASK-A18's build, to be re-measured on the final build Wed 30 Sept 07:00 |
| video_2000_fps_slowest | 54.41 FPS | slide 4, abstract, description | `baseline/speed_protocol_a18.json:8342` | the slowest video (seed 13 with the dropout), its lowest run |
| video_2000_held_out_videos | 5 | abstract, description | `docs/sources/ledger.md:57` | seeds 11 to 15 |
| video_2000_dropout_s | 0.9 s | abstract, description | `baseline/fullscreen_video.json:10` |  |
| video_2000_first_lock_error_px | 39.45 px | description | `baseline/fullscreen_video.json:437` | the largest of the 5 runs without a dropout, 39.03 to 39.45 |
| video_2000_dropout_worst_min_px | 21.77 px | slide 4, abstract, description | `baseline/fullscreen_video.json:200` | the least bad of the 5, with TASK-A26b's restart (101.94 px before) |
| video_2000_dropout_worst_max_px | 47.13 px | slide 4, abstract, description | `baseline/fullscreen_video.json:400` | the worst of the 5, with TASK-A26b's restart (862.33 px before) |
| video_2000_dropout_frames | 27 | slide 4, abstract, description | `baseline/fullscreen_video.json:197` | beacon-absent frames in the 0.9 s dropout; 5 of them reported locked on each video with TASK-A26b |
| video_centroid_seed11_rmse_px | 0.158 px | slide 5, abstract, description, demo video | `baseline/fullscreen_video_centroid.json:44` | raw centroid RMSE against the known truth, seed 11 without the dropout, 2000 x 2000; `reporting/compare_truth.py` (#108) compares against a truth file; exact regeneration requires the recorded encoded asset |
| video_centroid_seed11_frames | 300 | slide 5, abstract, description, demo video | `baseline/fullscreen_video_centroid.json:47` | the frames that RMSE covers |
| video_centroid_seed11_seed | 11 | slide 5, abstract, description | `baseline/fullscreen_video_centroid.json:8` | the recorded no-dropout video seed |
| video_centroid_crf | 23 | description | `baseline/fullscreen_video_centroid.json:2` | the report videos' H.264 quality (crf) |
| real_footage_clip3_lock_share | 99.82% | demo video | `docs/sources/real-footage/REPORT.md:12` |  |
| real_footage_insert_beyond_10px | 0 of 396 | demo video | `docs/sources/real-footage/REPORT.md:19` |  |
| real_footage_insert_window_from_s | 6.0 s | demo video | `docs/sources/real-footage/REPORT.md:19` | start of the clip3 insert window |
| real_footage_insert_window_to_s | 21.0 s | demo video | `docs/sources/real-footage/REPORT.md:19` | end of the clip3 insert window |
| real_footage_clip4_corner_s | 20.6 s | demo video | `docs/sources/real-footage/REPORT.md:17` | clip4, fully black cover: locked on the corner (2, 2) for 619 frames without re-acquiring the light |
| mission_pointing_mean_urad | 20.44 | slide 5 | `baseline/mission_pass_result.json:78` | mean pointing error after pull-in, microradians, in a simulated overhead pass (#93); no link margin claimed |
| mission_slant_range_km | 550 km | slide 5, description | `baseline/mission_pass_result.json:13` | the pass's minimum slant range, overhead |

### Throughput and the verification gate

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| throughput_loaded_laptop_fps | 13.8 FPS | description | `docs/sources/ledger.md:61` |  |

### The learned scorer, beside the classical detector

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| scorer_training_patches | 16,000 | description | `docs/sources/ai-scorer-results.txt:14` |  |
| scorer_patch_size_px | 21 x 21 | description | `core/ai_scorer.py:34` | the learned scorer's input patch, `P = 21` |
| scorer_training_accuracy | 0.997 | description | `docs/sources/ai-scorer-results.txt:14` |  |
| scorer_heldout_accuracy | 0.9965 | description | `baseline/ai_scorer_results.json:346` | 8,000 patches it never trained on, same simulator, own seed |
| scorer_heldout_patches | 8,000 | description | `baseline/ai_scorer_results.json:347` |  |
| ab_classical_scenarios | 12 | abstract, description | `baseline/ai_scorer_results.json:173` | the classical arm of the A/B as regenerated for C13 (#110), low-light mode on; counts the scored loss and re-acquisition (the record's note_a24) |
| ab_learned_scenarios | 11 | abstract, description | `baseline/ai_scorer_results.json:344` | the learned arm of the same run; an option in the loop since TASK-A15 (#46), classical the default |
| verifier_candidate_auc | 1.0000 | slide 2, demo video | `baseline/verifier_frames.json:50` | the verifier's candidate ROC AUC on the held-out frames (a ranking of bright spots; the closed loop's gain comes from trust, and a no-network control holds the same 159 of 161 cells, 2 differing with a maximum mean-error difference of 0.032 px at three-decimal reporting precision) |
| classical_candidate_auc | 0.9842 | slide 2, demo video | `baseline/verifier_frames.json:14` | the classical detector's SNR as a candidate ranking, same frames |
| verifier_heldout_frames | 10,800 | slide 2, description | `baseline/verifier_frames.json:7` | held-out frames, seeds 7411 to 7413, twelve conditions (TASK-A17b, #83) |
| verifier_beacon_among_candidates | 10,324 | description | `baseline/verifier_frames.json:10` | frames with the beacon among the detector's candidates; the verifier picks it on all of them |
| verifier_wrong_frames | 2 | description | `baseline/verifier_frames.json:54` | the verifier's wrong picks, both in the compound worst case, as many as the classical score's |
| learned_wrong_frames | 29 | description | `baseline/verifier_frames.json:30` | the learned scorer's wrong picks on the same frames, all in salt and pepper 10% |
| lowlight_ctl_max_diff_px | 0.032 px | abstract, description | `docs/sources/lowlight-control-difference.txt:1` | the no-network control against the verifier-gated mode in TASK-A28's comparison, before TASK-A30: 2 of 161 cells differ, maximum mean-error difference at three-decimal reporting precision |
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

### The plan of action

| key | number | quoted in | file:line | note |
|---|---|---|---|---|
| mission_handover_share_pct | 98.67% | description | `baseline/mission_pass_result.json:85` | 0.986667 of frames inside fine pointing's hand-over range, simulated overhead pass (#93) |
| mission_handover_range_urad | 50 | description | `baseline/mission_pass_result.json:83` | the hand-over range, microradians |
| plan_random_runs_all_four | 1,134 | slide 1, abstract, description, demo video | `baseline/scorecard.json:1916` | TASK-A45: TASK-A21's protocol re-measured on today's code (617883e); all four targets on the scored pair, pooled over the 12 scenarios |
| plan_random_runs_total | 1,200 | slide 1, abstract, description, demo video | `baseline/scorecard.json:1917` | runs: 100 random starts on each of the 12 scenarios, not 1,200 independent starts |
| plan_random_runs_all_four_strict | 64 | abstract, description | `baseline/scorecard.json:1943` | of the 1,200 runs, all four counting every frame; TASK-A45: TASK-A21's protocol re-measured on today's code (617883e) |
| plan_worst_case_wilson_low_pct | 52.21% | description | `baseline/scorecard.json:1702` | the compound worst case's 62 of 100, Wilson 95% lower bound |
| plan_worst_case_wilson_high_pct | 70.90% | description | `baseline/scorecard.json:1703` | its upper bound; the stage 1 exit is a lower bound above it |
| plan_video_centroid_pooled_px | 0.154 px | description | `docs/technical-report.md:429` | raw centroid RMSE pooled over 2,865 frames of the synthetic report videos |
| plan_farthest_start_deg | 8.63 deg | description | `docs/sources/plan-of-action-sources.md:18` | geometry at ISRO's defaults, not a measurement |
| plan_farthest_slew_s | 1.73 s | description | `docs/sources/plan-of-action-sources.md:20` | 8.63 deg at 5 deg/s, geometry alone, not a measured acquisition time |
| plan_camera_usd | US $556.50 | description | `docs/sources/plan-of-action-sources.md:10` | the vendor's page, read 29 Sept |
| plan_pan_tilt_usd | US $949.99 | description | `docs/sources/plan-of-action-sources.md:11` | the vendor's page, read 29 Sept |
| plan_random_all_four_range_low_pct | 92.83% | abstract, description | `baseline/scorecard.json:1920` | TASK-A51: the lower end of the 95% start-bootstrap range of the 1,134 of 1,200 runs (0.9283); the range is over starts, not a Wilson interval |
| plan_random_all_four_range_high_pct | 96.00% | abstract, description | `baseline/scorecard.json:1921` | TASK-A51: its upper end (0.96) |

## Not measurements: slide numbers, identifiers, dates and list numbering

| number | quoted in | why it is not traced |
|---|---|---|
| 2 | slide 2 | the slide number; "(row 2)" points at the slide's own second innovation |
| 3 | slide 3 | the slide number, and "Python 3" |
| 4 | slide 4 | the slide number |
| 5 | slide 5 | the slide number |
| 6 | slide 6 | the slide number |
| 187 | slide 5 | the count of traced rows in this table, as `check_freeze.py` prints it; recounted after every row edit |
| 2026 | slide 1, demo video | the year of the hackathon |
| 163605 | slide 1 | the team's ID on the SIH portal (checklist N3) |
| 26169 | slide 1, slide 6, description, demo video | the problem statement's ID |
| 9354 | slide 6, description | the SPIE volume of the MIT NODE paper |
| 2508.08950 | slide 6, description | an arXiv identifier |
| 2025 | slide 6, description | a publication year, arXiv:2508.08950 |
| 2023 | slide 6, description | a publication year, arXiv:2309.10999 and arXiv:2304.02804 |
| 2021 | description | a year: SAC's 300 m free-space link (docs/sources/plan-of-action-sources.md) |
| 10.2514 | description | a DOI, 10.2514/1.J062325 |
| 2015 | slide 6, description | a publication year, Proc. SPIE 9354 |
| 93540O | description | the SPIE article number |
| 2309.10999 | slide 6, description | an arXiv identifier |
| 2304.02804 | slide 6, description | an arXiv identifier |
| 1 | description, slide 4, demo video | section and list numbering, the band name Benchmark Performance-1, and the Stage 1 roadmap label |
| 2 | description | section and list numbering, the band name Benchmark Performance-2, and the date of the 2 September deck |
| 3 | description | section and list numbering, and "Python 3" |
| 4 | description | section and list numbering |
| 5 | description | section and list numbering |
| 35 | description | the refused input in the example error message |
| 5 | demo video | ISRO's five targets |
| 4 | demo video | ISRO's four machine-independent targets |
| 3 | demo video | the camera's 4 x 3 deg field of view, ISRO's default setting |
| 95 | abstract, description | the confidence level of a 95% range |
| 8 | demo video | 'figure of eight', the name of a motion path |
| 11 | demo video | seed 11, the name of the recorded test video (baseline/fullscreen_video_centroid.json) |
| 6 | demo video | the team name Mastaadmi6, as the narration says it |
| 10x | demo video | the 3D view slowed down ten times, a playback setting (the window's 0.1x) |
| 24 | abstract, description | the plan's horizon in months, a chosen milestone for stage 5 (12 to 24 months after the finale), not a measurement; TASK-A51 |
| 3 | abstract | stage numbering: "Stage 3" in the plan paragraph; TASK-A51 |
| 2 | abstract, description | the dimensional label 2D, not a measurement |
