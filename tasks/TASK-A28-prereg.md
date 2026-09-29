# TASK-A28: a low-light mode that applies the AI verifier's help only where the beacon is faint

Lane A. Branch `lane-a/a28-lowlight-mode`, at 8084036 = origin/lane-a/a17b-ai-verifier 4bb3efa (PR #83,
open, not merged) with origin/main b5a52ee merged in. **This file is the pre-registration: the first commit
of this branch after that merge, pushed before any held-out run.** Everything below the line "RESULT" is
written after the held-out runs, once each. Times come from `date`.

## The ask

Challenge C18. One published scenario misses ISRO's 10 px error target: "random walk, lowlight" at 10.84 px
(`baseline/scenario_baseline.json`, that row's `err`). The verifier of #83 brings it to 7.56 px, but switched
on everywhere it takes the compound worst case from 3.884 px and 5.833% strict loss to 10.060 px and 11.000%,
so it ships opt-in. Build a mode that applies the verifier's help only when the beacon is faint, so the 12th
scenario meets 10 px and nothing else gets worse.

## What the records already show

A diagnostic on tuning seeds 1 to 5 only, run before this file was written (46 runs, 23 cells under classical
and under the verifier everywhere, 01:18 to 01:24 on 29 Sept; `a9-measurements/a28-scratch/a28_diag.py`,
`diag.log`; not committed, its numbers are quoted here). Classical detector SNR in the loop, median over
detections, and the fraction of pixels at 0 in the raw frame:

| scene (tuning seeds) | SNR p10 / median / p90 | pixels at 0 |
|---|---|---|
| low light, noise 10, random walk | 19.2 / 20.3 / 21.5 | 0.49 |
| low light, noise 6, random walk | 33.9 / 35.1 / 36.4 | 0.48 |
| fog + poisson | 18.0 / 19.2 / 20.5 | 0.02 |
| compound worst case | 14.6 / 16.0 / 17.3 | 0.10 |
| rain | 30.0 / 31.1 / 32.3 | 0.07 |
| haze | 39.6 / 40.7 / 42.0 | 0.01 |
| jitter 20 px/frame | 78.1 / 79.5 / 80.9 | 0.02 |

1. **The compound worst case is fainter than the low-light scenario** (16.0 against 20.3), and fog reads 19.2.
   A switch on integrated SNR alone cannot engage on low light and stay off on the worst case: every threshold
   that engages at 20.3 engages at 16.0. What separates low light from those scenes is what defines it: 48 to 49%
   of the pixels sit at 0 (TASK-A12's clip trigger is 25%; the largest share in any other scene is the worst
   case's 10%).
2. **Trust on the worst case is not a smooth effect.** Classical against the verifier everywhere, strict
   error px and loss %, seeds 1 to 5: 14.75 / 15.17 to 5.82 / 4.67; 4.66 / 9.67 to 9.48 / 10.33; 5.29 / 27.17 to
   7.52 / 12.50; 6.47 / 9.83 to 4.88 / 5.17; 11.18 / 13.83 to 5.23 / 4.83. Better on 4 of 5 seeds, worse on
   seed 2; on the published seed 0 it is 3.884 / 5.833 to 10.060 / 11.000 (PR #83). Classical's published
   worst-case row is a good draw (its tuning-seed losses are 9.67 to 27.17%), so any switch that engages
   there is a gamble on that one row. A mode that does not engage there leaves it bit-identical.
3. On the low-light random walk trust lifts every tuning seed: error 11.95 / 12.07 / 12.15 / 12.24 / 13.01 to
   9.24 / 9.27 / 9.41 / 9.07 / 9.09 px (noise 10) and 10.72 / 10.30 / 11.06 / 10.50 / 11.03 to 9.12 / 9.18 /
   9.34 / 8.96 / 9.13 px (noise 6). A17b's control found the gain is the trust level, not the network; this
   task carries that control inside the switch.

## The mechanism (frozen here; the thresholds are set by the rule below)

`core/lowlight_mode.py`, `LowLightDetector`, a subclass of #83's `VerifierDetector`. It runs
`fsoc_spike.Detector` unchanged and returns its detection bit for bit except on a frame where the mode is
engaged, when the verifier's TRUST applies (p >= 0.9 and classical SNR < 80: the tracker is told SNR 80;
A17b's frozen P_TRUST 0.9, SNR_TRUST 80, veto off; not re-tuned).

- **SNR estimate E**: an exponential average of the classical SNR of each detection, weight 1/16 per
  detection (about 0.53 s at 30 fps), started at the first detection. **Dark estimate D**: the same average of
  the fraction of pixels at 0 in every 4th row and column of the raw frame. A frame with no detection is no
  evidence: E, D and the state hold. No engagement before 8 detections.
- **Switch, with hysteresis**: engage when E < SNR_ON (and, for candidate 2, D >= DARK_ON); release when
  E > SNR_OFF (or, for candidate 2, D < DARK_OFF). Fixed a priori, not tuned: weight 1/16, 8 detections,
  DARK_ON 0.25 (= `Detector.CLIP_TRIGGER`), DARK_OFF 0.20. Starting thresholds SNR_ON 40, SNR_OFF 50 (the
  trust level 80 halved, and a 25% band).
- **Log**: one row per `detect()` call, (call, SNR or none, E, D, engaged), and a list of switch events (call,
  engage or release, E, D). Kept on the detector; nothing is written unless a caller asks.
- **Switches, all off by default** (`fsoc_spike.Detector`, settable by `hard_conditions.py --set`):
  `LOWLIGHT_MODE` False: `make_detector` is exactly today's. `LOWLIGHT_DARK` True: candidate 2, False:
  candidate 1. `LOWLIGHT_NET` True: the verifier's p >= 0.9 gate, False: the no-network control, every
  detection under SNR 80 trusted while engaged (A17b's `ctl80`, inside the same switch). The mode applies to
  `detector = "classical"` only; `"verifier"` stays #83's.
- **Candidate 1**: the briefed mechanism, SNR only (`LOWLIGHT_DARK` False). **Candidate 2**: the same with the
  dark qualifier. The briefed optional candidate, weighting each measurement by the integrated SNR, is dropped:
  the per-frame SNR of the low-light scene is already stable (p10 to p90 19.2 to 21.5), so weighting by its
  average changes r = 400 / SNR by under 6% and cannot move 10.84 px under 10.

## Tuning, on tuning seeds only (1 to 5; seed 0 is the published scenarios' and 10 to 19 are the report seeds)

Cells, 107: `hard_conditions.CONDITIONS` (low light noise 10, low light noise 6, jitter 20 px/frame, salt and
pepper 10%) x 4 motions x seeds 1 to 5 (80), the 12 published scenarios at seeds 1 and 2 (24), and the worst
case at seeds 3, 4 and 5 (3). Configurations: classical, candidate 1, candidate 2, and candidate 2 without the
network, each at SNR_ON 40 / SNR_OFF 50. Harness `core/lowlight_tune.py`, 4 workers. **The rule, fixed here
before any tuning run**: a configuration is frozen if it meets all of

- T1 gains: at least 8 cells that classical fails hold (#83's t80 gained 10 of 84);
- T2 no cell that classical holds fails;
- T3 worst case: on each of seeds 1 to 5, error and strict loss no higher than classical's on the same seed;
- T4 the 12 published scenarios at seeds 1 and 2: none has fewer of the four targets met than classical;
- T5 every cell on which the mode never engaged equals classical in every number (an implementation check);

taking candidate 2 before candidate 1. If candidate 2 at 40 / 50 fails, the alternatives, in this order, are 30 /
37.5 and 50 / 62.5. If none is frozen the switch ships off and the held-out runs are not made for it. The
tuning result and the frozen thresholds are appended to this file and pushed before any held-out run.

## Held-out, each run once, at the frozen configuration, sequentially, 4 workers

`PYTHON_CPU_COUNT=4` where a command does not take `--workers`.

- H1 the 12-scenario grid: `python core/hard_conditions.py --grid --set Detector.LOWLIGHT_MODE=True --out
  baseline/lowlight_grid.json` (the 13 lines verify.py compares, against `baseline/scenario_baseline.json`).
- H2 the held-out cells, 161, report seeds 10 to 19: `python core/hard_conditions.py --seeds report --set
  Detector.LOWLIGHT_MODE=True --workers 4 --out baseline/hard_conditions_lowlight.json`.
- H0 today, for "passes today": the same 161 cells at classical, `--out
  baseline/hard_conditions_classical_report.json`, at this tree with the switch off. It is compared with
  `baseline/hard_conditions_a19.json`'s report list; any difference is reported.
- H3 secondary, attribution, not in the bars: the control, H1 and H2 with `--set Detector.LOWLIGHT_NET=False`
  added: `baseline/lowlight_grid_ctl.json`, `baseline/hard_conditions_lowlight_ctl.json`.
- H4 switch off, bit for bit: the base commit 8084036 against this branch with `LOWLIGHT_MODE` False, on one
  simulated cell ("lowlight, noise 10 | random | 10") and one of the 10 report videos of A18
  (`a10-videos-report`, seed 11, no dropout), every tracking field compared. Candidate 1 is not run held-out.

## The bars (the brief's, fixed; all four are required for the switch to ship on)

1. `lowlight_random_error_px` (the "random walk, lowlight" row's `err`) at or under 10.0 px in H1.
2. In H1 no other row goes from meeting all four targets to missing one (checked on the scored pair, as
   `hard_conditions.py --grid` tags it, and on the strict pair, as `hard_conditions.holds` reads it), and the
   compound worst case keeps its error at or under 10 px and its strict loss at or under 5.83% (today 3.884 px,
   5.833%; the bar is read at two decimals, as the baseline prints it).
3. In H2 at least 143 of the 161 cells hold and no cell that holds in H0 fails.
4. H4: with the switch off, the tracking is bit-identical on the video and on the cell.

Met on all four: the mode ships on, in a last commit that changes the default and re-baselines only the values
that moved, each disclosed; it is not merged by me and lane A reviews it. Missed on any: it stays off, and the
PR reports that bar with its numbers.

## Predictions (written before any run of this mechanism; each is scored right or wrong in the result)

1. Tuning, candidate 2 at 40 / 50: gains 8 to 11 cells (the 4 + 4 random-walk cells of low light 10 and 6
   whose loss is not a dropout event, and the published low-light row at seeds 1 and 2), 0 lost; T1 to T5 all
   met; frozen at 40 / 50.
2. Candidate 2 engages in at least 95% of the detections of every low-light cell, first at detection 8 or 9,
   and in 0 frames of every other cell, including the worst case, on which it is bit-identical to classical.
3. Candidate 1 at 40 / 50 fails T3 on at least 1 of the 5 worst-case seeds (seed 2 predicted: 4.66 px to about
   9.5 px) and engages on fog, rain and the worst case.
4. H1: exactly one of the 12 rows moves, "random walk, lowlight": error 10.84 px to between 7.0 and 8.5 px,
   strict loss 4.33% unchanged, 3 of 4 targets to 4 of 4 on the scored pair. The other 11 rows and the handoff
   line are identical to the baseline in every printed field, so no regression, the worst case stays 3.88 px
   and 5.83%, and the headline moves from 11 of 12 to 12 of 12 (strict: 10 of 12 to 11 of 12).
5. H2: candidate 2 holds 158 to 160 of 161 (#83's everywhere-trust held 159), gaining 15 to 17 cells, all in
   low light on the random walk, and losing 0; the 81 cells that are not low light (jitter 40, salt and
   pepper 40, IMP-1) are identical to H0 in every number.
6. H3: the control holds within 1 cell of the verifier-gated total on H2 and moves the same 12 rows' holds; on
   H1 it reads within 0.1 px of the verifier-gated low-light row. If it matches, the PR says the gain is the
   trust level applied in low light and the network's part is the gate, as #83 found.
7. H0 equals `baseline/hard_conditions_a19.json` (143 of 161) in every cell.
8. H4: identical in every field, on the cell and on the video.

## Counted

Diagnostic 1 (46 runs, tuning seeds, before this file). Tuning configurations: 4 (classical, candidate 1,
candidate 2, candidate 2 without the network), 428 runs, more only if the fallback thresholds are needed. Held-out
executions: H0, H1, H2, H3 (two), H4 (two comparisons), each once.

---

# TUNING RESULT AND FREEZE (appended after the tuning run, pushed before any candidate held-out run)

Tuning run: `python core/lowlight_tune.py --workers 4 --out a9-measurements/a28-scratch/tune1.json`, 01:40:10 to
01:57:57 on 29 Sept, at 017aa2b (the harness and the mode as committed). The record is committed as
`baseline/lowlight_tuning.json`. 107 cells, 4 configurations (classical, candidate 1, candidate 2, candidate 2
without the network) at SNR_ON 40 / SNR_OFF 50 = 428 runs, tuning seeds 1 to 5 only.

| cells held (strict `hard_conditions.holds`) | classical | candidate 1 | candidate 2 | candidate 2, no network |
|---|---|---|---|---|
| low light, noise 10 (20) | 15 | 19 | 19 | 19 |
| low light, noise 6 (20) | 15 | 19 | 19 | 19 |
| jitter 20 px/frame (20) | 19 | 19 | 19 | 19 |
| salt and pepper 10% (20) | 19 | 19 | 19 | 19 |
| published 12 at seeds 1, 2, and the worst case at seeds 3 to 5 (27) | 20 | 24 | 22 | 22 |
| **all (107)** | **88** | **100** | **98** | **98** |
| gained / lost against classical | | 12 / 0 | 10 / 0 | 10 / 0 |
| T1 gains at least 8, T2 none lost, T3 worst case no worse on any of 5 seeds, T4 published rows, T5 unengaged cells identical | | all met | **all met** | all met |

**Frozen, by the rule written before the tuning: candidate 2 at SNR_ON 40, SNR_OFF 50, DARK_ON 0.25, DARK_OFF
0.20, weight 1/16, 8 detections, P_TRUST 0.9, SNR_TRUST 80.** It is the first configuration in the declared
order that meets T1 to T5; the fallback thresholds (30 / 37.5, 50 / 62.5) were not run. The 10 cells it gained are
the random walk in low light: noise 10 at seeds 1, 2, 4, 5; noise 6 at seeds 1, 2, 4, 5; the published row
"random walk, lowlight" at seeds 1 and 2. Seed 3 of both random-walk cells still misses on loss (10.67% under
classical and 11.00% under the mode, a dropout event, not error).

**Engagement, candidate 2 (from the per-frame logs):** 42 of 107 cells engaged, exactly the 40 low-light cells
and the published low-light row at seeds 1 and 2; every one engaged at call 7 (the 8th detection), stayed engaged
to the end (593 of 600 frames), and had 1 switch event. In the other 65 cells the mode never engaged, including the
worst case on all 5 seeds, and each of those equals classical in every field (T5). The worst case reads the same
under candidate 2 as under classical on every seed (error 14.75, 4.66, 5.29, 6.47, 11.18 px; strict loss 15.17,
9.67, 27.17, 9.83, 13.83%).

**The control, no network, inside the same switch: identical to candidate 2 in every field on all 107 cells** (same
10 gained, same 0 lost, 0 differing cells). On tuning seeds the verifier's gate changes nothing in the closed loop:
the gain is the trust level applied in low light, as #83 found.

**Candidate 1 (SNR only), on record though it is not frozen.** It engaged on 51 cells: the 42 above and, because
their SNR is under 40 too, the worst case on all 5 seeds (593 frames each), rain at seeds 1, 2 (0.44 to 0.30 px,
0.45 to 0.31) and fog at seeds 1, 2 (0.37 to 0.27, 0.35 to 0.28). Its worst case improved on every seed: error
14.75 to 5.88, 4.66 to 3.21, 5.29 to 3.95, 6.47 to 6.22, 11.18 to 2.34 px; strict loss 15.17 to 5.17, 9.67 to 4.67,
27.17 to 26.67, 9.83 to 7.50, 13.83 to 4.67%; it gained the worst case at seeds 2 and 5 (12 gained in all). The
same trust applied from the first frame, in the diagnostic above, took seed 2 from 4.66 to 9.48 px. So what the
worst case does under trust depends on when trust starts, which is what a chaotic run looks like; it is not a
consistent penalty, and its published seed 0 is one draw (10.060 px and 11.000% under trust from the first frame
in #83; candidate 1 has not been run on it). The pick is not changed by this: the rule was written first, and it
takes candidate 2 first, which leaves that row bit-identical instead of gambling on it.

## Predictions 1 to 3, scored

1. Candidate 2 gains 8 to 11 cells (10), loses 0, meets T1 to T5, frozen at 40 / 50: **right**.
2. Candidate 2 engages in at least 95% of the detections of every low-light cell, first at detection 8 or 9, and
   in 0 frames elsewhere, the worst case bit-identical: **right** (42 of 42 low-light cells engaged from the 8th
   detection, 593 of 600 frames; 0 frames in the other 65 cells).
3. Candidate 1 fails T3 on at least 1 of 5 worst-case seeds and engages on fog, rain and the worst case:
   **half wrong**. It engaged on all three (right); it did not fail T3, its worst case was better than
   classical's on 5 of 5 seeds (wrong). Prediction 3 came from the trust-from-frame-1 run, whose seed 2 got worse;
   trust from the 8th detection does not.

## Held-out, from here

Every candidate held-out run (H1, H2, H3, H4) starts after this addendum is pushed. **H0, the classical run on the
report seeds, started at 01:57:57, before this addendum was pushed** (the tuning script and H0 were chained in one
launch): it runs the switch-off detector, so no tuning result can reach it. Nothing in `core/` changes between
this push and the held-out runs.

---

# RESULT (written after the held-out runs; nothing above this line was edited after f547558)

Held-out runs, each once, at the frozen configuration (candidate 2, SNR_ON 40 / SNR_OFF 50, verifier-gated), 4
workers, on 29 Sept at f547558 (this branch, code unchanged since 017aa2b). Base: origin/lane-a/a17b-ai-verifier
4bb3efa (#83, open) with origin/main b5a52ee merged (8084036). Records, each committed as written:
`baseline/hard_conditions_classical_report.json` (H0, 01:57:57 to 02:04:40), `baseline/lowlight_grid.json` (H1,
02:04:40 to 02:05:22), `baseline/hard_conditions_lowlight.json` (H2, 02:05:22 to 02:12:31),
`baseline/lowlight_grid_ctl.json` (H3a, to 02:13:10), `baseline/hard_conditions_lowlight_ctl.json` (H3b, to
02:19:38). Analysis script: `a9-measurements/a28-scratch/analyze.py`.

## The bars

1. **Met. `lowlight_random_error_px` 10.84 to 7.73 px** (`baseline/lowlight_grid.json`, row "random walk,
   lowlight", `err`; 3 of 4 targets to 4 of 4; p95 39.42 to 29.98, max 59.88 to 46.44, controller saturation 6.6 to
   5.2%; strict loss 4.33%, acquisition 0.07 s and re-acquisition 0.80 s unchanged).
2. **Met. 0 regressions; 1 of 13 lines moved** (the low-light row above); the other 11 rows and the handoff line
   are identical to `baseline/scenario_baseline.json` in every field verify.py reads. The compound worst case is
   unchanged: 3.88 px, strict loss 5.83%, loss on visible frames 1.93% (under the bar's 10 px and 5.83%; it is not
   engaged, so its run is bit for bit today's). The grid meets all four targets in 12 of 12 on the scored pair
   (11 of 12 before) and 11 of 12 on the strict pair (10 before), the worst case failing the strict pair on loss
   as published. The guard's line "worst case meets 4 of 4 (NO LONGER FAILS)" is its own older wording: the
   baseline already carries `det_met` 4 for the worst case since TASK-A24 and this task does not touch it.
3. **Met. 159 of 161 held-out cells hold against 143** (`baseline/hard_conditions_lowlight.json` against
   `hard_conditions_classical_report.json`): low light noise 10 30 to 40 of 40, noise 6 34 to 40 of 40, jitter 39
   and 39, salt and pepper 40 and 40, IMP-1 0 and 0. 16 cells gained, all the random walk in low light (mean error
   10.08 to 12.46 px down to 7.52 to 9.46 px, loss 4.33 to 4.67% either way); **0 lost**. The other 81 cells (jitter
   40, salt and pepper 40, IMP-1) are identical to classical in error, loss, acquisition and re-acquisition. On
   the scored pair: 144 to 160 of 161. H0 equals A19's report list (`baseline/hard_conditions_a19.json`, "after")
   in all 161 cells, 143 of 161, so "passes today" is the same on either reading.
4. **Met. Bit-identical with the switch off**, on the base commit 8084036 (`core/` extracted with `git archive`)
   and this branch with `Detector.LOWLIGHT_MODE` False, `a9-measurements/a28-scratch/h4.py`, every detection and
   every tracker state hashed (SHA-256 of the full sequence): the simulated cell "lowlight, noise 10 | random | 10"
   4f9514a2...0503, 600 detections and 600 tracker states, 574 locked frames, error 11.733633896456222 px, loss
   4.333333333333334%, on both; the report video `fullscreen-2000x2000-seed11-10s-crf23.mp4` (300 frames)
   78ec7dde...aafd, 298 locked frames, on both, the detector `Detector` on both.

## The control, beside the mode

The no-network control, inside the same switch (every detection under SNR 80 trusted while engaged, no verifier
call): **159 of 161, the same cells** (H3b against H2: 0 gained, 0 lost; against classical 16 gained, 0 lost),
identical to the verifier-gated mode in error, loss, acquisition and re-acquisition in 159 of 161 cells; the 2
that differ are "lowlight, noise 10 | random | 17" (equal to 3 decimals) and "lowlight, noise 6 | random | 17"
(8.985 against 8.952 px), both holding in both. On the 12 scenarios (H3a) the control's 13 lines equal the mode's in
every field: the same 7.73 px. **The control matches.** So, as #83 found for the verifier everywhere, the gain is the
trust level applied in low light; what the mode adds over #83 is that it applies it only there (81 of 161 cells
untouched, 11 of 12 published rows untouched) and that the verifier's gate is a safeguard whose effect these
simulated scenes barely show (a difference of at most 0.03 px in 2 cells of 161).

## Predictions 4 to 8, scored

4. H1: exactly one row moves, error 7.0 to 8.5 px (7.73), strict loss 4.33% unchanged, 3 of 4 to 4 of 4, the other
   11 rows and the handoff line identical, the worst case 3.88 px and 5.83%, headline 11 to 12 of 12 (strict 10 to
   11): **right**.
5. H2: 158 to 160 of 161 (159), 15 to 17 gained (16), all low light on the random walk (16 of 16), 0 lost, the 81
   cells that are not low light identical (81 of 81): **right**.
6. H3: the control within 1 cell of the mode's total (159 and 159), and within 0.1 px on the low-light row (0.00 px):
   **right**. (Its wording "moves the same 12 rows' holds" meant the same cells: 0 gained, 0 lost between them.)
7. H0 equals A19's list in every cell (161 of 161 identical): **right**.
8. H4 identical in every field on the cell and on the video: **right**.

## What is not shown, and open

- **Candidate 1 was not run held-out.** On tuning seeds it also passed T1 to T5 and improved the worst case on 5 of
  5 seeds (12 cells gained against candidate 2's 10), so whether the mode should also cover faint scenes that are not
  dark is an open question with tuning-seed evidence for it and no held-out number; the pre-registered order took
  candidate 2, which leaves the published worst-case row untouched instead of gambling on it.
- **The dark test keys on pixels at exactly 0**, TASK-A12's clip trigger. A camera whose black level sits above 0
  would not trigger it; the mode would then stay off and behave as classical. It has been measured on simulated low
  light only (noise 10 and 6, 4 motions); no real footage.
- **Engagement on the held-out cells is inferred, not logged**: `hard_conditions.py` does not record it. The 81
  cells identical to classical show the mode did not act on them; the tuning logs show it engaged at the 8th
  detection in 42 of 42 low-light cells, and the unit test `core/test_lowlight_mode.py` checks the log and the
  hysteresis on scripted streams.
- 2 of 161 cells still miss, as under classical and #83: one jitter cell and IMP-1.

## Counted

Diagnostic 1 (46 runs, tuning seeds). Tuning: 4 configurations x 107 cells = 428 runs, 1 tuning execution, no
fallback thresholds needed. Held-out executions, each once: H0 (161 cells), H1 (13 lines), H2 (161 cells), H3a (13
lines), H3b (161 cells), H4 (the cell and the video, on 2 trees). Unit tests use scenario seed 901 only.

## Switch off, the published grid

`python core/hard_conditions.py --grid` with no --set, at f547558: "0 of 13 lines moved; 0 regression(s); grid 11 of 12; worst case meets 4 of 4 (NO LONGER FAILS); overrides none"

## Guards (verified locally at 4ce7763, 02:26 to 02:28)

- `PYTHON_CPU_COUNT=4 python verify.py --lane a --base origin/main`: **RESULT: PASS (all 14 checks)**, 02:26:16 to
  02:28:19, with the mode on: headline 12 of 12, "no measured value moved" against the baseline in which one row (5
  fields) was re-recorded from H1.
- `python core/test_lowlight_mode.py` 6 of 6; `core/test_ai_verifier.py` 7 of 7; `core/test_cnn_detector.py` 5 of 5;
  `core/test_learned_in_loop.py` 4 of 4; the GUI tests (`python -m unittest gui.test_gui gui.test_session
  gui.test_video`) 30 of 30; `python docs/submission/check_freeze.py` RESULT: PASS (125 traced numbers, 0 quoted
  without a row).
- `core/fsoc_spike.py`: 4 lines edited in place and 3 lines added after every line the freeze table cites (34, 35,
  80, 630, 850 and 1329 have not moved; the anchors were asserted by the edit script).

## The commit that ships it on, and what it leaves for others

The last code commit, 4ce7763, alone ships the mode on: the default of the three switches, the "random walk,
lowlight" row of `baseline/scenario_baseline.json` (err 10.84 to 7.73, p95 39.42 to 29.98, max 59.88 to 46.44,
sat 6.6 to 5.2, det_met 3 to 4: H1's values, nothing else in the file), `verify.py`'s HEADLINE 11 to 12, freeze
row 73, and four assertions that assumed the classical default is a bare `Detector` (`test_learned_in_loop.py`,
`test_ai_verifier.py`, `test_cnn_detector.py`, `gui/test_gui.py`). **To keep the switch off, revert that one
commit**: the tree is then the off state measured in H4 and in the published grid ("0 of 13 lines moved").

Left for others, not edited here: CLAUDE.md and AGENTS.md ("11 of 12 (10 of 12 counting the forced blackout)";
lane A, edit both); `docs/submission/SUBMISSION-TEXT.md` line 139 ("Low light under random motion (10.84 px)
fails"), the deck's slide 4 ("10 of 12"), and `docs/technical-report.md` lines 225, 233, 338 and 356 (lane C).
Freeze row 73 traces the text's 10.84 to the classical record until the text says 7.73. In `hard_conditions.py`,
`verifier_train.py` and `cnn_compare.py`, `detector = "classical"` now includes the mode; for a pure classical run
add `--set Detector.LOWLIGHT_MODE=False` (H0 and A19's list were measured with it off).

## CI

Run 36483418028, on the Linux runner, at a70949a: the `verify` step printed RESULT: PASS (all 14 checks), so the
re-recorded baseline row and the headline of 12 of 12 reproduce off Windows. The job then failed on its separate
gate, which refuses a pull request that edits `baseline/scenario_baseline.json` without a line beginning
`BASELINE CHANGE:` in the description. That line is now in the description; this commit re-triggers the run.
