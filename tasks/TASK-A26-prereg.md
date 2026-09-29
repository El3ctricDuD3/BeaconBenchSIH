# TASK-A26 Pre-registration

## Switch
`HOLD_ON_SUSPECT_LOCK` (default: off).

## Rule
On a suspect-lock frame, the camera holds its last trusted command (commanded rate) instead of following the detection.

## Tuning Rule and Data
- **Tuning data:** The tuning videos in `C:\Users\toshn\sih-2026\a10-videos\` and the simulated tuning seeds only.
- **Tuning rule:** We evaluate the switch. If it reduces the worst error in the 2 seconds after reappearance without introducing regressions in the tuning set, we freeze it and proceed to the held-out set.

## Predictions
- The worst error in the 2 s after reappearance will drop to under 100.0 px for all 5 dropout report videos (baseline is 101.94 to 862.33 px).
- Absent-locked frames will remain at or below their baseline counts on all report videos.
- 0 regressions on the 12-scenario grid and simulated tuning cells.

## Bars
1. The worst error in the 2 s after reappearance falls on at least 4 of the 5 dropout report videos.
2. Absent-locked frames do not rise on any report video.
3. No held-out cell that holds today fails; the 12-scenario grid has no regression in any row (`python core/hard_conditions.py --grid`), and "no measured value moved" holds with the switch off.

## Held-out Set and Trials
- **Held-out set:** The 10 report videos in `C:\Users\toshn\sih-2026\a10-videos-report\` and `core/hard_conditions.py --seeds report` (161 cells), run once.
- **Trial counting:** The evaluation on the held-out set counts as exactly 1 trial. It will be run exactly once after tuning is frozen.

## Addendum 1, Tue 29 Sept 10:55 IST (lane A): tuning result, and the run stops here
Four tuning runs, switch off and on, on the tuning data only (C:\Users\toshn\sih-2026\a10-videos\ and the simulated tuning seeds), by Antigravity between 10:19 and 10:40 (raw output in a9-measurements/a26-scratch/tune_*_u8.txt, outside the repository):
- Tuning videos: every accuracy column is identical with the switch on and off. 2000 x 2000 with the dropout: mean 10.74 px, worst error in the 2 s after the return 785.59 px, absent frames reported locked 5 of 27, both ways. 1920 x 1080 with the dropout: 177.48 px both ways. Only the timing columns differ.
- Simulated tuning cells: 152 of 161 hold off, 153 of 161 on (jitter, random motion: 8 to 9 of 10); the other rows move by at most 0.2 px.
- Why: on a video the camera is bypassed (pointing is disabled on a recording), so holding the camera's commanded rate cannot change what the tracker reports. The mechanism cannot reach the failure it was aimed at.
- By the tuning rule above ("if it reduces the worst error in the 2 seconds after reappearance ... we freeze it and proceed to the held-out set"), it did not reduce it on any tuning video, so the held-out set is NOT run. HOLD_ON_SUSPECT_LOCK stays off (default False). Trials counted: 4 tuning runs, 0 held-out runs.
- Next: TASK-A26b acts in the tracker instead (its own pre-registration, written before any run).
