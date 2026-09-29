# TASK-A17b: an AI verifier that acts only where it is measured to help

Lane A. Branch `lane-a/a17b-ai-verifier`, from origin/main 1b181b1 with PR #73's branch merged
(ba14a27, clean; #73 merges first). **This section is the pre-registration, committed before any
held-out run.** Everything below the line "RESULT" is written after the held-out runs, once each.

## The ask

Nilay, 16:50 Mon 28 Sept: "We need to add this; if the PS asks for it and competitors have built it
we can't leave it out. Figure out a way to make it better; look at what the competitors have done
and make it better. Don't keep your bar so strict, but try to improve it nonetheless."

## What the records already show

1. **Detection is right; the tracker fails.** On tuning seeds the beacon sat on a peak other than the
   classical one in 1 frame in 3,600 on low light and on the worst case (tasks/TASK-A17.md, finding 1),
   and in 0 of 33,389 multi-peak frames of 60 tuning cells (the CNN margin tuning). A re-ranker has
   nothing to re-rank.
2. **Why the logistic converts low light.** The tracker sets its measurement noise from the detector's
   SNR, `r = 400 / snr` (`Tracker.step`). In a clipped low-light frame the classical SNR, on TASK-A12's
   clip-aware noise, reads a correct detection as weak and the filter trails a random walk. The logistic
   has no clip-aware noise and reports about 6.5 times the SNR; the classical detector reporting 6.5
   times its own SNR holds the same 10 of 12 tuning cells (TASK-A17.md, finding 2). Its salt-and-pepper
   losses (40 to 27 of 40 held-out cells) come from its own detector, which has no impulse median.
3. **The CNN re-ranker never acts** (margin 0.9): identical to classical on 12 of 12 scenarios and 161 of
   161 cells (baseline/cnn_compare.json, PR #73).
4. **Rivals' AI** (their READMEs and code, not re-run): ASTRAQ scores every candidate blob with an MLP
   (11-16-8-1, tanh) on 11 hand-made features, on by default; held-out AUC 0.9997 against 0.9817,
   detection 98.7% against 89.9%, wrong detections 0.59% against 8.40%. Read in its code
   (web/scripts/verifier/train.py): detection = frames where the best-scoring candidate over the
   threshold is the beacon, over frames with the beacon among the candidates; wrong = frames where it
   is not the beacon, over all frames; AUC over candidates; and the verifier's threshold was chosen on
   the test set itself (its `main()` loops thresholds over the test candidates). ThatKJ requires the
   classical and AI answers to agree within 8 px; LINK-SIGHT runs its network only when classical is
   unsure.

So the useful AI here is not a better detector: it is a verifier that tells the tracker when a
detection can be trusted, which the hand-made SNR gets wrong exactly where the loop fails.

## The design, frozen

`core/ai_verifier.py`, `VerifierDetector`, the new opt-in detector choice `verifier` (window label
"AI verifier (MLP)"):

- Runs `fsoc_spike.Detector` unchanged. On a frame where it returns nothing, returns nothing.
- Scores the classical peak with an MLP, 12 inputs, tanh layers of 16 and 8, one sigmoid output
  (353 weights), the shape of ASTRAQ's verifier. Its 12 features, all from the detector's own image
  and 3x3 box map: SNR on the MAD noise, contrast, contrast against the brightest peak, area over half
  height, spread and elongation of the 9 x 9 core, ring contrast at 6 to 9 px, raw-over-smoothed
  sharpness (an impulse), saturated neighbours, and the frame's fractions at 0 and at 255 and its
  noise. The same function scores every candidate peak for the AUC table.
- **TRUST**: if p >= P_TRUST and the classical SNR is below SNR_TRUST, the tracker is told SNR_TRUST.
- **VETO**: if p < P_VETO, the frame returns no detection (P_VETO = 0 is off).
- Otherwise the classical detection, bit for bit. It never adds a detection or moves one.
- NumPy only, deterministic, bounded: one classical detect, one 1-peak candidate pass, one 21 x 21
  feature window and a 353-weight MLP per frame.

**Training** (`python core/verifier_train.py --train`): 56 classical closed-loop runs, the 12 published
scenarios and the grid's 16 condition-motion cells at scenario seeds 501 (fit) and 502 (validate);
every 2nd frame, the 6 brightest full-frame peaks of the classical map, each labelled beacon when
within 5 px of a visible beacon. Weighted cross-entropy (positive weight negatives/positives, at most
8), Adam, 40 epochs of 512, learning rate 3e-3 halved after epochs 15 and 30, weight decay 1e-4, seed
170217. The shipped weights are refitted on both seeds with the same settings.

**Training trials, counted: 2.** Every number from `a9-measurements/a17b-scratch/train1.log` and
`train2.log`, validation on seed 502, which the fit never saw.

1. Trial 1, the design as above: 100,800 candidates (8,027 and 7,976 beacon). Validation AUC 1.0000
   against 0.9907 for its own SNR feature alone. It failed its own unit test: a saturated 3 x 3 block
   (a glint or hot-pixel cluster, which the simulator never draws) scored p = 1.000.
2. Trial 2, **frozen**: trial 1 plus 3,000 synthetic saturated k x k blocks (k = 1 to 4, on a sky of
   level 5 to 60 and noise 2 to 20) as negatives in the fit and 3,000 in validation. 106,800
   candidates; validation AUC 1.0000 against 0.9784 for the SNR feature; blocks at p >= 0.5: 0 of
   3,000; the beacon, when it is the classical peak, at p >= 0.9 in every logged validation frame of
   all 28 runs (287 frames per run, 227 on the worst case). Weights SHA-256 `bb567cd3...` (the full
   digest is in core/test_ai_verifier.py). Gradient check before training: worst relative error 8.1e-08.

Classical in-loop SNR, median over the logged validation frames: low light noise 10: 20.3; noise 6:
35.0; fog 19.3; rain 30.9; haze 40.7; worst case 16.0; clear sky, jitter and salt and pepper 71.6 to
99.1. The tuning levels below bracket these.

## Tuning, on tuning seeds only

**The rule, fixed at 17:20 before any `--tune` run** (a9-measurements/a17b-notes.md): P_TRUST 0.9, fixed
a priori; SNR_TRUST in {40, 80, 160} x P_VETO in {0, 0.05}: 6 candidates, plus 3 no-AI controls
(P_TRUST 0, every detection trusted, at the same three levels; attribution only, never selectable).
Cells: low light noise 10, low light noise 6 and salt and pepper 10%, 4 motions x seeds 1 to 5 (60),
and the 12 published scenarios at seeds 1 and 2 (24): 84. Jitter was left out: before A19 every jitter
cell fails on the tracker. Pick: drop a candidate that loses more than 1 tuning cell against classical
in any family or fails a published tuning run that classical passes; then most cells held; ties to the
lower SNR_TRUST, then veto off.

**Configurations, counted: 9 closed-loop (6 candidates, 3 controls), 840 runs, 17:32 to 19:15**
(`python core/verifier_train.py --tune --workers 4`; record a9-measurements/a17b-scratch/tune1.json):

| configuration | low light 10 | low light 6 | published 12 | salt and pepper | total | gained | lost | frames trusted | vetoed |
|---|---|---|---|---|---|---|---|---|---|
| classical | 15 of 20 | 15 of 20 | 18 of 24 | 19 of 20 | 67 of 84 | | | | |
| t40 | 15 | 16 | 18 | 19 | 68 | 1 | 0 | 27,605 | 0 |
| t40v | 15 | 16 | 18 | 19 | 68 | 1 | 0 | 27,524 | 21 |
| **t80, picked** | 19 | 19 | 20 | 19 | 77 | 10 | 0 | 32,354 | 0 |
| t80v | 19 | 19 | 20 | 19 | 77 | 10 | 0 | 32,354 | 17 |
| t160 | 19 | 19 | 20 | 19 | 77 | 10 | 0 | 47,952 | 0 |
| t160v | 19 | 19 | 20 | 19 | 77 | 10 | 0 | 47,957 | 16 |
| ctl40, no AI | 15 | 16 | 18 | 19 | 68 | 1 | 0 | 27,621 | 0 |
| ctl80, no AI | 19 | 19 | 20 | 19 | 77 | 10 | 0 | 32,360 | 0 |
| ctl160, no AI | 19 | 19 | 20 | 19 | 77 | 10 | 0 | 47,972 | 0 |

**Frozen: P_TRUST 0.9, SNR_TRUST 80, P_VETO 0 (veto off).** 80 and 160 tie at 77; the rule takes 80.

**What the tuning already says, which no held-out run can change: the no-AI control at the same level
holds exactly the same cells** (77 of 84). The verifier withheld trust from 6 of 32,360 detections in 84
runs: on these scenes it says yes to nearly every classical detection, because nearly every one is
right (finding 1). So the closed-loop gain is the trust level; the verifier's part is the gate that
makes that level safe to apply to an unseen frame, which these scenes barely test (it refuses 3,000 of
3,000 saturated blocks, and they never occur here). Every quotation of the result must carry this.

**Confirmation after the merge, pre-declared**: t80 and classical rerun on the same 84 cells plus jitter
20 px/frame at seeds 1 to 5 (20 cells) on the merged main (A19's tracker). If t80 loses any tuning cell
against classical there, the next candidate by the rule (t80v, then t160, then t160v) is confirmed the
same way before any held-out run; if none holds, nothing ships.

## Held-out, each run once, on main after #74 merges

Each command runs once, sequentially, 4 workers, on this branch after `git merge origin/main` brings
#74 (A19); the main commit is recorded in the result. No held-out run before this file is committed.

1. **The frame table**, like-for-like in form with ASTRAQ's:
   `python core/verifier_train.py --frames --workers 4 --out baseline/verifier_frames.json`.
   Held-out frame seeds **7411, 7412, 7413**, never used: `git grep -w` finds none in the tree, and
   `git log --all -G'[^.0-9]741[123]([^0-9]|$)'` finds no commit (plain `-S` hits are digits inside
   JSON decimals). The 12 published scenarios' conditions at each seed, one classical closed-loop run
   each, every 2nd frame logged: about 10,800 frames and 64,800 candidates (the classical map's 6
   brightest peaks over the whole frame, 8 px apart). A candidate is the beacon when within 5 px of a
   visible beacon. For classical (its SNR), learned (the logistic's probability on the raw patch), cnn
   and verifier: candidate ROC AUC; detection (frames where its answer is within 5 px of the beacon,
   over frames with the beacon among the candidates, ASTRAQ's denominator) and wrong detection
   (frames where it answers anything else, over all frames), (i) as shipped, each detector's own
   answer on the whole frame with no tracking window, and (ii) under ASTRAQ's protocol, the
   best-scoring candidate accepted at a threshold fixed a priori (classical SNR 6, its k; the other
   three 0.5), never tuned.
2. **The held-out grid**: `python core/hard_conditions.py --seeds report --detector verifier --workers 4
   --out baseline/hard_conditions_verifier.json`, 161 cells, against classical's report-seed grid on
   the same main (#74's `baseline/hard_conditions_a19.json` if it is that grid at main's code; otherwise
   `--detector classical`, once), by `python core/verifier_train.py --compare`.
3. **The 12 published scenarios**, 4 detectors: `python core/verifier_train.py --scenarios --workers 4
   --out baseline/verifier_scenarios.json`.
4. **Cost**, indicative only (loaded laptop): `python core/verifier_train.py --cost`, median ms per
   `detect()` over 300 frames of 4 scenarios, the four detectors alternated on the same frames.
5. **Secondary, attribution, not in the bar**: the no-AI control at the chosen SNR level (P_TRUST 0,
   every detection trusted) on the same 161 cells, `python core/verifier_train.py --grid ctl<level>
   --workers 4 --out baseline/hard_conditions_verifier_ctl.json`. It says how much of any gain needs the
   verifier and how much is the trust level alone.

Tracking results are reported strict, as the records define them, and with A24's measures (loss on
visible frames after the first lock, re-acquisition from the beacon's return) beside them if main has
them by then.

## The bar (Nilay, "not so strict"), fixed here

- **SHIP** as the new "AI" choice if, on held-out seeds, it holds at least as many of the 161 grid cells
  as classical in total AND more than classical on at least one condition family, AND it meets all four
  targets on at least as many of the 12 published scenarios as classical.
- **MAKE IT THE DEFAULT** (Nilay decides; this task reports) if in addition no condition family loses
  more than 2 cells against classical and no published scenario that classical passes fails.
- **REPORT in every case**: the frame table like-for-like with ASTRAQ's, the grid, the 12 scenarios and
  the cost per frame (indicative only on this loaded machine), and whether each rival comparison is
  like-for-like.

The detector stays opt-in in this PR whatever the result: the default is Nilay's call, and verify.py
must say "no measured value moved".

## Predictions

Written before any held-out run; each is scored right or wrong in the result.

1. Frame table, candidate AUC: verifier at least 0.999; classical (its SNR) between 0.960 and 0.995;
   learned and cnn each below the verifier.
2. Frame table, as shipped: the verifier's detection and wrong-detection counts equal classical's
   exactly (veto off, and it never adds or moves a detection). Under ASTRAQ's protocol: the verifier's
   wrong-detection rate at most classical's, and its detection within 1 point of classical's or above.
3. Held-out grid: the verifier holds at least 151 of 161 against classical's 143: low light noise 10,
   30 to between 36 and 40; noise 6, 34 to between 37 and 40; salt and pepper 40 of 40 for both; jitter
   within 1 cell of classical's 39; IMP-1 0 for both. No family loses more than 1 cell.
4. The 12 published scenarios: verifier 11 of 12 against classical's 10 ("random walk, lowlight"
   converts; the worst case fails for both); no scenario classical passes fails.
5. Cost: verifier over classical between 1.05 and 1.35 times in each of the 4 cost scenarios.
6. Bars: SHIP met; DEFAULT met.
7. If the secondary control runs: the no-AI control within 1 cell of the verifier's grid total.

## Guards

- `PYTHON_CPU_COUNT=4 python verify.py --lane a`: RESULT: PASS, "no measured value moved".
- `python core/test_ai_verifier.py`: 7 checks, shown able to fail (a mutation run, recorded).
- `python core/test_cnn_detector.py` and the GUI tests (gui.test_gui, test_session, test_video) pass.
- `python docs/submission/check_freeze.py`: RESULT: PASS (fsoc_spike.py edits line-neutral, 15 and 15).
- `python core/verifier_train.py --check`: the SHA-256 of the committed weights against the value recorded
  in the Guards of the result below (`bb567cd3...`); it prints that they were trained at 6494f1f and fails
  if the weights file changes. Planned as a rebuild, bit for bit; changed after the review of #83.
- `python core/verifier_train.py --check-rebuild`: the rebuild and its comparison with the committed
  weights; it reproduces them bit for bit only at 6494f1f.

---

# RESULT (written after the held-out runs; nothing above this line was edited after 2758e7b)

Held-out runs, each once, sequentially, 4 workers, at **afcb8c7** = this branch with main **dc5d111**
merged (#73, #72, #74). main moved to caea801 at about 20:07 (#76, two task notes, no code). Records:
`baseline/verifier_frames.json`, `hard_conditions_verifier.json`, `verifier_scenarios.json`,
`verifier_cost.json`, each committed as written. Log: a9-measurements/a17b-scratch/heldout.log.

**Post-merge confirmation (tuning seeds, pre-declared)**, 19:18 to 20:06: on A19's tracker, 104 tuning
cells, classical 88, t80 99 (+11, -0; jitter 19 and 19). t80 stood; no fallback.

## The bars

- **SHIP: met.** Grid 159 of 161 against classical's 143, more on two families (low light noise 10: 40
  against 30; noise 6: 40 against 34); the 12 published: 11 of 12 against 10.
- **DEFAULT (Nilay decides): met as written**: 0 of 161 cells lost, and every published scenario classical
  passes, the verifier passes. **Two facts the bar does not see, both against making it the default:**
  (1) the compound worst case, failed by both, gets worse: 3.884 px and 5.833% loss for classical, 10.060
  px and 11.000% for the verifier; (2) the gain needs no network: on tuning seeds the no-AI control (every
  detection trusted at SNR 80) held the same 77 of 84 as the verifier (section 5 for held-out).

## 1. The frame table (`baseline/verifier_frames.json`, 20:07:47 to 20:24:45)

10,800 frames (every 2nd frame of 36 classical closed-loop runs: the 12 published conditions at seeds
7411, 7412 and 7413), 64,800 candidates, 10,324 of them the beacon; the beacon was visible, and among the
candidates, in 10,324 frames.

| detector | candidate AUC | detection, as shipped | wrong, as shipped | detection, ASTRAQ protocol | wrong, ASTRAQ protocol |
|---|---|---|---|---|---|
| classical (its SNR) | 0.9842 | 100.00% (10,324) | 0.02% (2) | 100.00% (10,324) | 0.02% (2) |
| learned (logistic) | 0.9995 | 94.26% (9,731) | 0.27% (29) | 98.88% (10,208) | 0.10% (11) |
| cnn | 0.9993 | 100.00% (10,324) | 0.02% (2) | 99.83% (10,306) | 0.38% (41) |
| **verifier** | **1.0000** (1.000000 to 6 decimals) | 100.00% (10,324) | 0.02% (2) | 99.99% (10,323) | **0.00% (0)** |

Classical's 2 wrong frames are both on the worst case. The learned detector's 29 wrong are all salt and
pepper, and on the worst case it answers on 261 of 853 beacon frames (it declines to lock).

**Like-for-like with ASTRAQ (AUC 0.9997 against 0.9817; detection 98.7% against 89.9%; wrong 0.59%
against 8.40%): the definitions are the same, the data are not.** Same: candidate ROC AUC; detection over
frames with the beacon among the candidates; wrong over all frames; the best candidate accepted at a
threshold. Different: their 109,230 candidates are every blob of 3,879 frames of their scenes (28 a
frame), ours the 6 brightest peaks of 10,800 frames of ours; their verifier's threshold was chosen on
their test set, ours fixed at 0.5 before the run; and their baseline, a hand-tuned score at 89.9% and
8.40%, is far weaker than our classical detector at 100.00% and 0.02%. So "1.0000 against their 0.9997"
is not a like-for-like win. Within our own table the verifier ranks candidates better than classical's
SNR (1.0000 against 0.9842) and makes 0 wrong detections against 2 under the same protocol; none of that
moves the closed loop, whose gain comes from trust (below).

## 2. The held-out grid (`baseline/hard_conditions_verifier.json`, 20:24:45 to 20:39:12)

Classical: #74's `baseline/hard_conditions_a19.json`, its "after" list, report seeds 10 to 19 on A19's
code (the same as dc5d111 for these cells: #72 changes only `make_acquisition`, which returns None for
them).

| condition | classical | verifier |
|---|---|---|
| low light, noise 10 | 30 of 40 | **40 of 40** |
| low light, noise 6 | 34 of 40 | **40 of 40** |
| jitter 20 px/frame | 39 of 40 | 39 of 40 |
| salt and pepper 10% | 40 of 40 | 40 of 40 |
| IMP-1 | 0 of 1 | 0 of 1 |
| **all** | **143 of 161** | **159 of 161** |

16 cells gained, all random walk in low light (mean error 10.08 to 12.46 px down to 7.47 to 9.45 px, loss
4.33 to 4.67% either way); 0 lost. The numbers differ from classical's in all 161 cells (error, loss,
acquisition or re-acquisition): some frame of every run has an SNR under 80 and gets trusted; holds move
only in those 16. Tracking values are strict, as the records define them: A24's loss on visible frames and
re-acquisition from the beacon's return are not on main, so they are not reported.

## 3. The 12 published scenarios (`baseline/verifier_scenarios.json`, 20:39 to 20:45)

Four targets met: classical 10 of 12, learned 11, cnn 10, **verifier 11**. The verifier converts "random
walk, lowlight" (10.84 px to 7.56 px, loss 4.33%). Its other changes: haze 0.09 to 0.08 px, rain 0.44 to
0.28, fog 0.36 to 0.26, wobble 3.42 to 3.40, small spot 0.16 to 0.15, linear 6.44 to 6.43; and the
**worst case, 3.884 px at 5.833% loss to 10.060 px at 11.000%**, failed by both.

## 4. Cost (`baseline/verifier_cost.json`), median ms per detect(), 300 frames, loaded laptop, indicative

| scenario | classical | learned | cnn | verifier | verifier / classical |
|---|---|---|---|---|---|
| baseline clear circular | 11.61 | 21.77 | 13.47 | 13.71 | 1.18 |
| random walk, lowlight | 7.82 | 15.69 | 9.07 | 9.11 | 1.16 |
| salt and pepper 10% | 11.97 | 17.60 | 15.21 | 15.59 | 1.30 |
| worst case | 14.85 | 22.00 | 18.49 | 18.37 | 1.24 |

## 5. Secondary: the no-AI control on the held-out grid

`python core/verifier_train.py --grid ctl80 --workers 4 --out baseline/hard_conditions_verifier_ctl.json`, 21:00:56 to 21:19:45, once: every detection under SNR 80 trusted, no network. **159 of 161, the same cells as the verifier in every family** (low light 10: 40; low light 6: 40; jitter 39; salt and pepper 40; IMP-1 0); 154 of 161 cells identical to the verifier's in error, loss, acquisition and re-acquisition, the other 7 different in numbers but not in holds. **So on these scenes the whole closed-loop gain is the trust level, and a constant reaches it without the network.** The verifier's measured contribution is at the frame level (section 1): it would withhold trust from a peak it doubts (it refuses 3,000 of 3,000 saturated blocks), and the simulated scenes almost never offer one (it withheld trust from 6 of 32,360 detections on tuning seeds). Prediction 7 (within 1 cell): right.

## Predictions, scored

1. AUC: verifier at least 0.999 (1.0000), classical between 0.960 and 0.995 (0.9842), learned (0.9995)
   and cnn (0.9993) below the verifier: **right**.
2. As shipped the verifier's counts equal classical's (10,324 and 2 both); under the protocol its wrong
   rate at most classical's (0 against 2) and detection within 1 point (99.99% against 100.00%): **right**.
3. Grid at least 151 (159); low light 10 in 36 to 40 (40); noise 6 in 37 to 40 (40); salt and pepper 40
   both; jitter within 1 of 39 (39); IMP-1 0 both; no family loses more than 1 (0): **right**.
4. 11 of 12 against 10, lowlight random converts, worst case fails for both, nothing classical passes
   fails: **right**. Not predicted: the worst case got worse (3.884 to 10.060 px).
5. Cost 1.05 to 1.35 times in each scenario (1.16 to 1.30): **right**.
6. SHIP met, DEFAULT met: **right as written**.
7. The control within 1 cell of the verifier's grid total (159 and 159): **right**.

## Guards (verified locally at afcb8c7, 20:47 to 21:01)

- `PYTHON_CPU_COUNT=4 python verify.py --lane a`: **RESULT: PASS (all 14 checks)**, "no measured value
  moved".
- `python core/test_ai_verifier.py`: 7 of 7. Shown able to fail twice: trial 1's weights failed the block
  check (p = 1.000 on a saturated block), and a mutation run (every answer moved 0.01 px, patched in
  memory) fails 2 of 7 (the bit-for-bit run and the trust check).
- `python core/test_cnn_detector.py` 5 of 5; the GUI tests (`python -m unittest gui.test_gui
  gui.test_session gui.test_video`) 30 of 30; `python docs/submission/check_freeze.py` RESULT: PASS.
- **The rebuild at afcb8c7 (then `python core/verifier_train.py --check`, now `--check-rebuild`): FAILED**,
  digest 8276cffb... against the committed
  bb567cd3.... The weights were trained at 6494f1f, before main's A19 tracker was merged, and the rebuild
  draws its training candidates from classical closed-loop runs, which A19 changes. The committed weights
  are the ones every held-out number above used; they are not retrained after the held-out runs.
  **At the training commit 6494f1f, the rebuild reproduces them bit for bit** (21:20:15 to 21:33:29, in a temporary worktree removed after: digest bb567cd3..., "the committed weights, bit for bit"). So the weights are reproducible from their seeds at the code they were trained on; at main's code the same rebuild trains different weights, and would need a new pre-registered run before anyone swapped them in.
- **`python core/verifier_train.py --check` after the review of #83: passes at this head** (verified
  locally, 03:02 on 29 Sept). It computes the SHA-256 of the committed weights, compares it with the value
  recorded here, `bb567cd32a81d664031839956a812477f7df09a6110cbec18350174ac587e9f4`, and prints that they
  were trained at 6494f1f. It fails when the weights file changes: on a copy in a temporary folder with one
  weight moved by one unit in the last place (`w1[0,0]`, 0.10957697194441786 to 0.10957697194441787) it
  printed digest fd524a06... and DIFFERENT, and exited 1. `--check-rebuild` keeps the full rebuild; it
  reproduces the weights bit for bit only at 6494f1f. The committed weights file is unchanged.

## Counted

Training trials 2; tuning configurations 9 (840 runs) plus 1 post-merge confirmation (208 runs);
held-out runs 4, each once, plus the secondary control (`baseline/hard_conditions_verifier_ctl.json`). Files of #73 changed: `core/fsoc_spike.py`
(DETECTORS and its comment, `make_detector`: line-neutral, 15 and 15 lines against main) and
`gui/main.py` (the source label, 2 lines); `core/cnn_detector.py` unchanged (the verifier subclasses its
`CNNDetector` for `candidates()`).
