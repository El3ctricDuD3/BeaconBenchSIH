# Results ledger

Measured results that the technical report and the submission's freeze table quote, recorded
during development. Each line states one result and names the committed record that holds the
per-run values behind it. A count that no record stores verbatim (a "12 of 12", a "159 of 161")
is stated here so that it has a file and a line to cite. Lines marked *recomputed* were
re-derived from the named record when this file was written; the others are quoted from the
development record of the change that measured them.

## Specification

- The problem statement's annexure lists five mandatory deliverables: a standalone executable, documented modular source code, a technical report of 10 to 15 pages, a user manual, and an automatically generated performance log.
- Functional Verification, 20% of the marks: a 10 to 15 minute live demonstration, scored on implementation of all mandatory functions, operational success and the GUI.
- Benchmark Performance-1, 30% of the marks: a few scenarios given to each team, scored on execution, the centroiding-error log and the automatically generated performance logs.
- Benchmark Performance-2, 30% of the marks: supplied .mp4 videos at 30 fps covering the complete screen, which the software takes as input in place of its PTZ camera.
- Technical Evaluation, 20% of the marks: a presentation scored on problem understanding, architecture, algorithm selection, AI and computer vision, innovation, documentation and Q&A.

## The scenario grid (`baseline/scenario_baseline.json`)

- The grid meets all four machine-independent targets in 12 of 12 scenarios on the scored pair (loss on the frames where the beacon is visible, re-acquisition from its reappearance), as `fs.verdict` scores them. *Recomputed.*
- On the strict pair (loss over all frames, re-acquisition from the loss declaration) the grid meets all four in 11 of 12; the compound worst case fails it on loss, 5.83%. *Recomputed.*
- Salt and pepper 10%, the annexure maximum: 11.68 px before TASK-A11, 9.02 px after it and before TASK-A9, 0.14 px since TASK-A12.
- Before TASK-A19, jitter 20 px/frame read 14.06 px mean error and 6.67% loss, and the compound worst case 53.25 px, 27.83% loss and 66.1% saturation (`docs/sources/ai-scorer-results.txt`, lines 23 and 27). Before TASK-A12 the compound worst case read 449.33 px, 13.50% loss and 90.2% saturation.

## Held-out cells (`baseline/reversal_report.json`, `baseline/hard_conditions_lowlight.json`)

- Report seeds 10 to 19, never used for tuning: 159 of 161 held-out cells hold all four targets over all frames, and 160 of 161 on the scored pair. *Recomputed from `baseline/reversal_report.json`.*
- Low light: 40 of 40 held-out cells hold at each of the two noise levels, 10 and 6, since TASK-A28. *Recomputed from `baseline/hard_conditions_lowlight.json`.*
- Low light before TASK-A12: 18 of 80 held-out cells held (8 + 10 of 40); after it, 64 of 80 (`baseline/hard_conditions.json`).
- TASK-A12's low-light change: under random motion the remaining failures are random motion's thin margin, mean 10.20 to 11.84 px, not detection.
- TASK-A12's withdrawn jitter change broke random motion: report seeds 10 to 19 held 9 of 10, seed 14 at 23.67% loss against 4.50% before.

## Platform and random motion (`baseline/platform_boundary.json`, `baseline/random_motion.json`)

- Linear platform motion, report seeds, 5 to 20 px/frame: before TASK-A11, 0 of 20 seeds held; after it, 20 of 20.
- Random motion in clear air, report seeds 10 to 19: after TASK-A9, 10 of 10 hold 10 px and 5% loss, against 0 of 10 before; tuning seeds 0 to 9, 8 of 10.
- Random motion, all 20 seeds after TASK-A9: mean error 6.80 to 9.15 px, under the 10 px target by 0.85 to 3.20 px; p95 29.16 to 34.68 px.
- Random motion before TASK-A9 (the record after TASK-A11): 0 of 20 seeds held; mean error 13.13 to 18.29 px, median 15.11; loss 6.17 to 14.67%.

## Acquisition (`baseline/acquisition_cdf.json`, `baseline/wide_fov_acquisition.json`, `baseline/annexure_default.json`)

- The full-screen search advanced to its next waypoint only on arriving within 0.05 deg of the current one, so the waypoints outside the plus or minus 6.250 deg travel limit stalled it.
- The withdrawn 2026-09-02 figures, computed over acquired runs only, were a median of 2.367 s, a p90 of 5.1 s and a p95 of 5.633 s (whole frames at 30 FPS: 71, 153 and 169), published rounded as 2.37, 5.10 and 5.63 s.
- On the 4:3 sensor a 12.5 deg search field is 9.4 deg tall (12.5 x 3/4 = 9.375 deg).
- Searching at 12.5 deg, all 13 of the 120 spawns that miss 2 s start above 4.69 deg elevation, beyond the first search view.
- The annexure default in the application at 5 deg/s: 74 of 80 runs acquire within 2 s, so 6 runs take longer. *Recomputed from `baseline/annexure_default.json`.*

## Identity with a distractor (`baseline/multi_target_results.json`)

- The stock tracker's wrong-target share of locked frames: 46.26% before TASK-A11, 46.67% at TASK-A11, 44.28% now (1,269 of 2,866). *The last recomputed.*
- The first designation rule used boresight as the hint and failed 5 of 5, holding the distractor at every separation: mean errors 48.011, 80.008, 128.013 and 192.017 px, almost exactly the separations.

## Learned scorer and video

- TASK-A8's A/B, salt and pepper 10%: mean error 11.685 px classical against 3.585 px with the learned scorer; 7 of 11 against 8 of 11 scenarios meeting all five targets, and 9 of 12 for both after TASK-A11.
- Video round trip at H.264 crf 23 (TASK-A5): 0.335 px mean error, 1.363 px RMSE, 23.866 px maximum, 4.33% loss.
- The held-out report set at 2000 x 2000 is 5 videos, seeds 11 to 15 (`baseline/fullscreen_video_a12.json`).

## Throughput

- Measured on 2026-09-18: the CI runner reached 84 to 100 FPS, and a loaded laptop dropped to 13.8 FPS on two of the eleven scenarios, taking the five-target count from 7 of 11 to 6 of 11.
