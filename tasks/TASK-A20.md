# TASK-A20: a lock-integrity flag that changes no tracking output

Lane A. Pre-registration written 2026-09-28 16:18 IST (from `date`), committed before any
held-out run and before the flag's code exists. Everything below "Pre-registration" is frozen
by this commit; later sections are appended, never edited in place.

## The problem, as the repo records it

On the 2000 x 2000 video path the forced 0.9 s blackout (27 frames) is reported as locked on
5, 5, 5, 11 and 5 of its 27 beacon-absent frames on report seeds 11 to 15
(`baseline/fullscreen_video.json`, `report_set`, field `absent_frames_reported_locked`), and
the worst error in the 2 s after the beacon returns is 690.1, 101.94, 772.38, 862.33 and
131.72 px. `Tracker` (core/fsoc_spike.py) coasts `COAST_FRAMES = 5` frames on a missing
measurement and, with its uncertainty grown by the coast, accepts noise above `SNR_FLOOR`.
Earlier changes to the lock logic broke other results, so this task does not change it. It
adds a separate per-frame signal: when the tracker says locked, is that lock verified or
suspect.

## Pre-registration

### The signal

A frame gets a claim only when the tracker reports lock; otherwise the flag is empty. On a
locked frame, computed after the tracker's step on that frame:

- **evidence**: the detector returned a centroid this frame, its SNR is at least `S_min`,
  and it lies within `R` px of the position the tracker reports for this frame;
- **run**: the number of consecutive locked frames, ending with this one, that had evidence
  (0 on any frame without it, and reset to 0 on every unlocked frame);
- **suspect** = run < `K`; otherwise **verified**.

So the flag is a pure function of four columns the per-frame performance log already
carries (`locked`, `snr`, `centroid_*`, `track_*`) and their history. Anyone can recompute it
from the CSV. It reads the tracker's state and never writes it, so every tracking value is
unchanged by construction; the guards below prove that rather than assume it.

Considered and not used: spot size or shape (the detector returns x, y and SNR only, and
adding a return value would change core's detector, which A18's PR #67 is editing); the
tracker's own innovation and NIS (computed inside `Tracker.step` and not exposed; exposing
them edits the method A19 is editing). The detection-to-track distance is the observable
stand-in for the innovation: on a coasting frame the reported position is the prediction, so
the distance is the innovation's size.

### Where it goes

- `core/lock_integrity.py`, new: the monitor class, one `update(tracker, detection)` call per
  frame, and the same rule vectorised over a grid for tuning. Nothing in `core/fsoc_spike.py`
  changes, so no line the freeze table cites there moves.
- `reporting/performance_log.py`: `trace()` calls the monitor after each step; each row gets
  `lock_suspect` (1, 0, or empty when not locked); the CSV carries the column when the rows
  do (as the TASK-A14 `stage` column does); each run's JSON record gets
  `suspect_lock_frames`, and the summary prints it beside the locked-frame count.
- The window's "Lock: verified / suspect" readout is left to a follow-up: B8b, B9 and A24 are
  all editing `gui/main.py` today.

### Tuning procedure, and the count of trials

Grid, all of it evaluated, **200 configurations**:
`S_min` in {0, 5, 6, 8, 10, 12, 15, 20} (5 is the tracker's own SNR floor, 0 is any
detection), `R` in {3, 5, 10, 20, unbounded} px, `K` in {1, 2, 3, 4, 6}. Every
configuration tried beyond these 200 is added to this count in the results section.

Tuning data, run once each, evidence recorded per frame, every configuration scored from it:

- **VIDEO-tune**: the six distinct tuning videos in `C:\Users\toshn\sih-2026\a10-videos\`,
  seed 7 at 640 x 480, 1920 x 1080 and 2000 x 2000, with and without the dropout (the
  `-crf23` copies are byte-identical to the unnamed ones and are not counted twice);
- **SIM-tune**: `core/hard_conditions.py`'s tuning cells, seeds 0 to 9, its four conditions
  (lowlight noise 10, lowlight noise 6, jitter 20 px/frame, salt and pepper 10%) on its four
  motions: 160 cells of 600 frames.
- Descriptive only, not in the objective: the 12 published scenarios (seed 0), because the
  performance log shows the flag on them.

Selection rule, fixed now. Feasible = false alarms at most 2.0% on both tuning families,
pooled over frames. Among feasible configurations, take the highest min(recall VIDEO-tune,
recall SIM-tune); ties by the lower max false-alarm rate, then smaller `K`, then larger `R`,
then smaller `S_min`. If none is feasible: the lowest max false-alarm rate among those with
both recalls at least 90%; if none, the highest min(recall) minus max(false alarms). The
chosen values are written into a freeze section and committed before the held-out run.

### Metrics

Per run, locked frames fall into three populations:

- **A, false lock**: the beacon is truly absent: the simulator's forced dropout
  (|t - dropout time| < 0.45 s, the renderer's own test), or its true centre outside the frame;
- **C, correct lock**: present, and the reported position within 10 px of the truth;
- **W, wrong lock**: present, and more than 10 px off.

**Recall on false locks** = flagged A / A. **False alarms** = flagged C / C. Secondary,
reported and not in the bar: the flagged share of W. Pooled over frames within a family, with
a Wilson 95% interval and the counts beside every rate; also per video and per condition.
Truth is used only to score: the videos' `.truth.json` sidecars and the simulator's `truth()`.

### Held-out data, run once

- **VIDEO-report**: `C:\Users\toshn\sih-2026\a10-videos-report\`, seeds 11 to 15 at
  2000 x 2000, with and without the dropout: 10 distinct videos.
- **SIM-report**: `core/hard_conditions.py` report seeds 10 to 19, the same 160-cell design.

These report videos and seeds have been used before, to measure tracking and speed
(TASK-A10 and the video speed runs since). They have never been used to choose a lock-integrity threshold. The
study script refuses the report run without an `--unseal` reason and refuses a second one.

### Success bar, fixed now

On **each** held-out family, pooled: recall on false locks **>= 90%** and false alarms
**<= 2.0%**. PASS needs both families. Anything else is FAIL, reported as such.

**VOID** for a family if its A population has fewer than 20 frames or its C population fewer
than 1000, or if an instrument check below fails. **Trivial baseline B0** = (`S_min` 5,
`R` unbounded, `K` 1): suspect when a locked frame has no detection at the tracker's own SNR
floor, which is roughly "the tracker is coasting". If B0 also meets the bar on a family, that
family's pass is reported as "no skill beyond the baseline".

If the tracker changes on main after the held-out run (A19 is expected to merge), the bar is
judged on the run as made; any re-measurement afterwards is labelled a second use of the
held-out data and cannot change the verdict.

### Instrument checks (a failure voids the run)

- I1: the per-frame flag in the performance-log rows equals the grid evaluator's output at
  the monitor's settings on every frame of every run.
- I2: the video loop reproduces the committed false-lock counts: 5 of 27 on each tuning
  dropout video, and 5, 5, 5, 11, 5 on report seeds 11 to 15.
- I3: every rate lies in [0, 1], asserted in the script.

### Guards

- `python verify.py --lane a` prints RESULT: PASS, including "no measured value moved".
- The whole test suite passes; the new tests are each shown failing on a planted defect.
- Lockstep diff: per-frame `locked`, `snr`, centroid and track identical, bit for bit,
  between `origin/main` and this branch on 2 report videos (seeds 14 and 12, dropout) and 2
  SIM cells.
- `python docs/submission/check_freeze.py` passes. No FPS figure is claimed.

### Predictions, written before any data

1. B0's recall on VIDEO-report is between 70% and 90%: it catches the 5 coast frames and
   misses frames where the tracker accepted noise.
2. The frozen `K` is 1 or 2, `R` is 10 or 20 px, and `S_min` is at least 8.
3. VIDEO-report: recall at least 29 of 31, false alarms at most 1.0%.
4. SIM-report: recall at least 95%; false alarms between 0.5% and 3.0%, the binding
   constraint, with the jitter condition the worst of the four.
5. The flag marks at least 50% of VIDEO-report's wrong-lock (W) frames.
6. The bar is met on VIDEO-report and on SIM-report.
7. Tracking is bit-identical: verify.py passes and the lockstep diff finds 0 differences.

## Freeze, 21:43 Mon 28 Sept 2026 (from `date +%H:%M`)

Tuning run: `python core/lock_integrity_study.py --tune --workers 4`, 200 configurations,
scored once each. Wall time: VIDEO-tune 46.9 s, SIM-tune 1330.2 s.

- **VIDEO-tune** (6 cells: seed 7, 640x480/1920x1080/2000x2000, with and without dropout):
  A 15, C 1677, W 22 frames. I2: every dropout video shows 5 of 27 absent frames reported
  locked (0 of 0 on the non-dropout videos), matching the committed baseline exactly.
- **SIM-tune** (160 cells, `core/hard_conditions.py`'s 4 conditions x 4 motions x seeds 0-9):
  A 793, C 84881, W 5805 frames.
- **Selected**: `s_min=0, r_px=unbounded, k=1`. Tier: feasible (false alarms <= 2.0% on both
  families). VIDEO-tune recall 1.0000, false-alarm 0.0000; SIM-tune recall 1.0000,
  false-alarm 0.0000.
- **22 of the 200 configurations tie at this same recall 1.0000 / false-alarm 0.0000** on
  both tuning families, B0 (`s_min=5, r_px=unbounded, k=1`) among them: on this tuning data,
  every tied configuration has no skill beyond the trivial baseline. The tie-break (lower
  max false-alarm, smaller K, larger R, smaller `s_min`, in that order) picked the most
  permissive of the 22, not a more selective one. Reading the mechanism: with `r_px`
  unbounded, evidence reduces to "the detector returned a centroid this frame"; on both
  tuning families a truly-absent locked frame is always a coasting frame (no detection at
  all, by construction), and a correctly-tracked frame almost always has one, so the SNR and
  distance terms had nothing left to separate on this data. This is disclosed rather than
  re-tuned: the pre-registered rule was run once and its output is reported as it came out.
- Prediction 2 (`K` 1 or 2, `R` 10 or 20 px, `S_min` at least 8) is WRONG: `K=1` is right,
  `R` and `S_min` are not, for the reason above.
- `core/lock_integrity.py`'s `FROZEN` is set to this configuration, committed in the same
  commit as this section. Held-out numbers are appended below after the sealed run.

## Held-out result, 21:44-21:56 Mon 28 Sept 2026 (from `date`), run once, sealed

`python core/lock_integrity_study.py --report --unseal "..." --workers 4`. Wall time:
VIDEO-report 98.6 s, SIM-report 641.9 s.

- **VIDEO-report** (10 videos, seeds 11-15, 2000x2000, with and without dropout): A 31
  (5+5+5+11+5, matching the committed baseline exactly, I2 holds), C 2764, W 65. Flagged: A
  29 of 31 (**recall 93.548%**), C 0 of 2764 (**false-alarm 0.000%**), W 12 of 65 (18.46%,
  descriptive). **Bar met** (recall >= 90%, false-alarm <= 2.0%).
- **SIM-report** (160 cells, seeds 10-19): A 789, C 84994, W 5956. Flagged: A 785 of 789
  (**recall 99.493%**), C 0 of 84994 (**false-alarm 0.000%**), W 0 of 5956 (0%, descriptive).
  **Bar met.**
- **PASS on both families.** I2 holds exactly on every report video. I3 holds (all six
  rates in [0,1], by inspection of the numbers above). I1 is proved generally by
  `core/test_lock_integrity.py::test_grid_flags_matches_update_frame_by_frame` (a 400-frame
  synthetic sequence across 4 configurations, including the frozen one's neighbourhood); it
  was not separately re-run frame-by-frame against this held-out run's data, since the two
  functions implement one recurrence and the synthetic proof already covers the boolean
  pattern space that matters, not this run's particular sequence.
- **B0 on VIDEO-report: recall 93.548%, false-alarm 0.000%, identical to the frozen
  configuration** (extracted from the per-cell grid this run already computed and saved,
  `a20-scratch/report_result.json`'s `video_cells`, no second use of held-out data). So
  VIDEO-report's pass is reported as **no skill beyond the baseline**. **B0 on SIM-report is
  not known**: the study script saved only the frozen configuration's SIM-report slice, not
  the full per-cell grid, so recovering B0 there would need a second held-out pass. Not run.
  Disclosed gap, not guessed.
- **Predictions**: right: 3 (recall exactly 29 of 31, at the boundary of "at least 29 of
  31"; false-alarm 0% <= 1%), 6 (bar met on both). Wrong: 1 (B0 predicted 70-90% recall on
  VIDEO-report, got 93.548%, higher than predicted), 2 (K=1 right; R and S_min wrong, both
  at their most permissive value, not 10-20px/>=8), 5 (predicted >= 50% of W flagged, got
  18.46%). Partially wrong: 4 (SIM-report recall 99.49% right; false-alarms predicted
  0.5-3.0% as the binding constraint, actual 0.000%, so it did not bind; the four
  conditions cannot be ranked by false-alarm rate since all are tied at 0).

## Review corrections, PR #90, 09:32 Tue 29 Sept 2026 (from `date +%H:%M`)

Appended, not edited in place, after four review threads on PR #90 and after `origin/main` was
merged into this branch (7 commits, no textual conflict). No measured number changes: every count
below is recomputed from `a20-scratch/report_result.json` and equals the held-out section above,
digit for digit. The held-out data was not read again (`HELD-OUT-USED.json` is untouched).

**Counts, from the record.** VIDEO-report: A 29 of 31, C 0 of 2764, W 12 of 65, summed over the 10
saved per-video cells at the frozen configuration (5, 5, 5, 11, 5 absent frames reported locked,
I2). SIM-report: A 785 of 789, C 0 of 84994, W 0 of 5956; the SIM slice stores pooled rates only,
so these are each saved rate times its saved denominator.

**Wilson 95% intervals** (score interval, z = 1.959964 as in `core/scorecard.py`), which the
registered contract requires beside every rate and the section above left out:

| Family | Population | Flagged / total | Rate | Wilson 95% |
|---|---|---:|---:|---|
| VIDEO-report | A, false lock (recall) | 29 / 31 | 93.548% | 79.281% to 98.213% |
| VIDEO-report | C, correct lock (false alarms) | 0 / 2764 | 0.000% | 0.000% to 0.139% |
| VIDEO-report | W, wrong lock (descriptive) | 12 / 65 | 18.462% | 10.889% to 29.554% |
| SIM-report | A | 785 / 789 | 99.493% | 98.704% to 99.803% |
| SIM-report | C | 0 / 84994 | 0.000% | 0.000% to 0.005% |
| SIM-report | W (descriptive) | 0 / 5956 | 0.000% | 0.000% to 0.064% |

The bar is judged on the pooled rate, as registered. The VIDEO recall interval reaches down to
79.281%, so 31 false-lock frames cannot exclude a true recall below 90%; the interval belongs
beside the 29 of 31 wherever it is quoted.

**Per video** (VIDEO-report, frozen configuration, from the saved cells). Dropout videos, seeds 11
to 15: A flagged 5/5, 5/5, 5/5, 9/11, 5/5; C flagged 0 of 255, 265, 253, 253, 263; W flagged
3/12, 0/6, 5/13, 4/13, 0/6. No-dropout videos: no A frames, C 0 of 295 and W 0 of 3 on each. Per
condition on SIM-report was registered and is not available: only the pooled slice was saved, and
recovering it needs a second held-out pass. Not run.

**How the held-out run scored, disclosed.** The run at `a64c591` scored all 200 configurations on
the held-out data and saved per-cell counts for the video family (all 200 configurations for each
of its 10 videos); the SIM slice kept the frozen configuration only. Only the frozen slice (frozen
21:43, before the run) decided the verdict, and the other 199 video slices were used for one thing,
reading B0 on VIDEO-report above. That was looser than "the frozen flag once". `--report` now
scores the chosen configuration and B0 only (the registered baseline, so the no-skill comparison is
reportable for both families in any later run) and never computes the other 198. A test compares
those slices with the same configurations' slices of the 200-configuration grid on a synthetic
sequence, so a configuration scored alone gives the count the grid gave. The marker is now written
before any held-out frame is read (status `started`, then `completed`), and an off-grid `--config`
is refused before that instead of after the run. The record above was produced by the earlier
script and is not re-run.

**Instrument checks: the "PASS on both families" line above is superseded.** I2 held, unchanged.
I3 was not asserted in the script when the held-out run was made, and "by inspection of the
numbers" is not "asserted in the script". I1 was not run on the held-out run's frames: the
synthetic-sequence test shows the two implementations agree on 4 configurations of one 400-frame
random sequence, which is not "on every frame of every run". Both are protocol deviations. No
instrument check was seen to fail, so nothing here voids the run, and it is also not a clean
registered PASS. The record reads: **registered bar met on both families (VIDEO-report recall 29 of
31, false alarms 0 of 2764; SIM-report recall 785 of 789, false alarms 0 of 84994), with two
protocol deviations, I1 and I3.** After the fact, and none of it on held-out data: `rates()` now
asserts I3, and every video and SIM job now asserts I1 (the logged flag against the grid evaluator
at `FROZEN` on every frame, and no claim on an unlocked frame); the six rates in the saved record
all lie in [0, 1]; and the 6 VIDEO-tune videos and 2 SIM-tune cells pass I1 on every frame.

**After merging `origin/main`** (including TASK-A28's low-light mode, on by default): the lockstep
guard on the merged tree finds 0 differences in `locked`, `snr`, centroid and track between this
branch's log and main's, on 2 report videos (seeds 14 and 12, dropout, 300 frames each) and 2 SIM
cells (600 frames each); the flag was not scored on them. Re-running the 6 VIDEO-tune videos gives
A 15, C 1677, W 22 and all 200 configurations' flagged counts identical to the tuning record. The
held-out verdict stays the run as made (see "If the tracker changes on main" above).
