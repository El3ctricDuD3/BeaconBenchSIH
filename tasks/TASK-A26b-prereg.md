# TASK-A26b pre-registration: restart an unlocked tracker on a jump

Written Tue 29 Sept 2026, committed before any tuning or held-out run (lane A; drafted by Codex from lane A's brief a9-measurements/briefs-tue29/A26B-CODEX.md). Approved as C4's next step by Nilay at about 10:50 IST.

## Switch

`Tracker.RESTART_ON_JUMP`, default `False`. The threshold is `Tracker.JUMP_PX`, initially
`200.0` as a placeholder until tuning freezes its value.

## Mechanism

After the SNR floor and predict step, if the tracker is unlocked, has a state, and receives
a detection more than `JUMP_PX` from the predicted position, restart the filter at that
detection instead of applying the Kalman update. A locked tracker is unchanged. With the
switch off, the current tracker path is unchanged.

This addresses a tracker failure seen in the tuning video
`a10-videos\fullscreen-2000x2000-seed7-10s-crf23-dropout.mp4` only. Lane A's diagnostic
(`a9-measurements\a26-scratch\diag_a26b.txt`) found the beacon absent on frames 137 to 163.
The lock dropped at frame 142 after `COAST_FRAMES` 5. Noise detections at frames 146, 152,
and 158 had SNR 6.1 to 6.5, versus about 47 for the beacon, and were 991 to 1,446 px from
truth. They started or updated the unlocked filter far away. When the beacon returned on
frame 164, its detection was 0.1 px from truth at SNR 48.3, but it updated the noise state
instead of restarting it. The tracker locked at frame 166 with 103.4 px error, then flew
off to 224, 353, 489, 634, and 786 px errors on frames 167 to 171. Lock dropped at 172,
the tracker re-locked at 175, and tracking was normal from 180. This diagnostic is tuning
data, not held-out evidence.

## Tuning rule

Use tuning data only: the tuning videos in `C:\Users\toshn\sih-2026\a10-videos\` and
simulated tuning seeds via `python core/hard_conditions.py --seeds tune`. Choose
`JUMP_PX` from `{50, 100, 200, 400}`. Among values with no regression on the simulated
tuning cells, select the value with the lowest sum of worst errors in the 2 seconds after
reappearance over the tuning dropout videos. Break ties by choosing the larger `JUMP_PX`.
Count every tuning run as a trial. A regression is a tuning cell that holds with the switch off and fails with it on. The switch lives in `Tracker`, so the simulator, the video path and the window all use the same rule; nothing else changes.

## Predictions

- On the 5 dropout report videos, the worst error in the 2 seconds after reappearance falls
  below 10 px on at least 4 videos.
- Absent frames reported locked do not rise on any report video.
- 0 held-out cells are lost.

## Bars

1. The worst error in the 2 seconds after reappearance falls on at least 4 of the 5 dropout
   report videos.
2. Absent frames reported locked do not rise on any report video.
3. No held-out cell that holds today fails; the 12-scenario grid has no regression in any
   row (`python core/hard_conditions.py --grid`); and with the switch off no measured value
   moves. The report cell baseline is 159 of 161 holding with the switch off.

## Held-out set and default decision

The held-out set is the 10 report videos in
`C:\Users\toshn\sih-2026\a10-videos-report\` and the 161 report cells from
`python core/hard_conditions.py --seeds report`. Run it once after tuning is frozen.

If all three bars are met, a separate last commit sets `RESTART_ON_JUMP = True` and lists
every published number that moves. Otherwise, leave the switch off and report the result as
it is.

## Addendum 1, Tue 29 Sept 12:06 IST (lane A): the tuning result and the freeze, before any held-out run
Tuning data only, run by lane A from ad841cc between 11:03 and 12:05 (a9-measurements/a26b-scratch/tune.sh; raw output tune_v_*.json and tune_c_*.json there, outside the repository). Trials: 10 (the switch off, then JUMP_PX 50, 100, 200 and 400; each on the 6 tuning videos and on the 161 tuning cells).
| JUMP_PX | tuning cells holding (off: 152 of 161) | regressions (a cell that holds off and fails on) | worst error in the 2 s after reappearance, 640x480 / 1920x1080 / 2000x2000 dropout (off: 5.61 / 177.48 / 785.59 px) | sum | absent frames reported locked (off: 5, 5, 5 of 27) |
|---|---|---|---|---|---|
| 50 | 151 | 1 (jitter 20 px/frame, random, seed 5) | 3.28 / 21.24 / 22.05 | 46.57 | 5, 5, 5 |
| 100 | 151 | 1 (the same cell) | 3.28 / 21.24 / 22.05 | 46.57 | 5, 5, 5 |
| 200 | 152 | 0 | 3.28 / 21.24 / 22.05 | 46.57 | 5, 5, 5 |
| 400 | 152 | 0 | 3.28 / 21.24 / 22.05 | 46.57 | 5, 5, 5 |
By the rule (no regression, then the lowest sum, ties to the larger JUMP_PX): **JUMP_PX = 400, frozen**; core/fsoc_spike.py's placeholder becomes 400.0 in this commit and the switch stays off. On the tuning videos the worst error after reappearance falls on 3 of 3, but the first prediction's "below 10 px" is not met on the two large videos (21.24 and 22.05 px); it stays as written.
The held-out set runs once next, from this commit (a9-measurements/a26b-scratch/heldout.sh 400): the 10 report videos with the switch off and on, the 161 report cells with it on (compared with baseline/hard_conditions_lowlight.json, 159 of 161, which the switch-off path reproduces), and the grid with it on.
## Addendum 2, Tue 29 Sept 13:30 IST (lane A): the held-out result, run once, and the decision
Run once from 98f4183 (a9-measurements/a26b-scratch/heldout.sh 400), 12:06 to 12:42; raw output held_v_False.json,
held_v_True.json, held_c_on.json, held_grid_on.txt and heldout.log there, outside the repository. Every number below
was recomputed from those files by lane A at 13:30.
| Bar | Needed | Result | Met |
|---|---|---|---|
| 1. worst error in the 2 s after reappearance falls, 5 dropout report videos (seeds 11 to 15) | at least 4 of 5 | 5 of 5: 690.10 to 44.06, 101.94 to 21.77, 772.38 to 22.05, 862.33 to 47.13, 131.72 to 22.09 px | yes |
| 2. absent frames reported locked do not rise, any report video | none rises | 5, 5, 5, 11, 5 of 27 became 5, 5, 5, 5, 5; the 5 videos without a dropout are identical in every tracking field | yes |
| 3. report cells, grid, switch off | no cell lost; no grid regression; nothing moves with the switch off | 159 of 161 hold (0 lost, 0 gained; 157 of 161 identical to baseline/hard_conditions_lowlight.json in every field, the 4 others are salt and pepper 10% at seed 18); grid 0 of 13 lines moved, 0 regressions; switch off: every tracking field of the 10 report rows of baseline/fullscreen_video.json reproduces exactly | yes |
Mean track error on the 5 dropout videos: 1.59 to 40.37 px became 1.06 to 1.42 px.
Predictions: (1) below 10 px on at least 4 videos: WRONG, 0 of 5 are below 10 px (21.77 to 47.13 px); (2) absent
frames reported locked do not rise: right; (3) 0 held-out cells lost: right.
Trials: tuning 10 (addendum 1); held-out 1 (the videos off and on, the cells on, the grid on). Disclosed: the first
attempt at the 161 cells (12:10, 4 workers while other jobs ran) died on MemoryError at 12:21 and wrote no result; it
was rerun once with 2 workers, 12:22 to 12:42.
Values that move with the switch on, beyond the bars (all in the report videos with a dropout; listed in the default
commit): all-frame loss rose on 2 of 5 (8.00 to 8.67%, 7.67 to 8.33%) and fell on 2 (9.33 to 8.33%, 9.67 to 8.67%);
frames within 10 px fell on 1 (97.07 to 96.70%) and rose on 4; absent frames with a detection rose on 1 (8 to 10).
Deviation: the held-out ran before A30 (#111) merged. A30's restart acts on a locked fast reversal, A26b's on an
unlocked jump, and the video path builds `fs.Tracker` directly, so A30 does not reach the video results above. After
main merged in (ed6d635), a combination check with both on, run once: grid 0 of 13 lines moved, 0 regressions; 161 report cells
159 of 161 hold, 0 lost, 0 gained, 157 of 161 identical to baseline/reversal_report.json (A30's record; the same 4 salt and pepper cells at seed 18 differ) (a9-measurements/a26b-scratch/combo_*).
Decision: all three bars are met; `RESTART_ON_JUMP = True` in the next, separate commit.
