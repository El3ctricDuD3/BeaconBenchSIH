# BeaconBench: plan of record and competitive strategy

Lane A keeps this file current, with the pinned issue "Plan of record and competitive strategy (lane A keeps this current)". Last updated **Mon 28 Sept 2026, 16:10 IST** (from `date`).

Rival numbers are each rival's own README claims, not re-run by us. Our numbers carry the file and line they come from; a number marked "branch" is from a pull request that has not merged.

## 1. The goal and the dates

- **Goal (Nilay):** the best entry for PS 26169, not just a finished one. Beat the top of the field where it is strong, and show what no rival shows.
- **Selection:** ISRO picks 4 to 5 teams per problem statement for the finale (SIH 2026 Guidelines, PDF p.18). PS 26169 had 44 of 500 ideas submitted at 13:16 Mon 28 Sept.
- **What judges read:** the title, the idea description and a 6-slide PDF in SIH's template (Guidelines p.17). There is no video field: the video link goes inside the PDF and the description.
- **Criteria (Guidelines p.20, no weights):** novelty, complexity, clarity and detail in the prescribed format, feasibility, practicability, sustainability, scale of impact, user experience, potential for future work.

| When (IST) | What |
|---|---|
| Mon 28, 23:00 | timed speed protocol on the idle laptop (PR #67) |
| Tue 29, 14:00 | A24 (new loss and re-acquisition measures) merged |
| Tue 29, 15:00 | exe rebuilt from main |
| Tue 29, 17:00 to 18:30 | video recorded at 100% display scaling |
| Tue 29, 20:00 | last experiment; after this only text, video and checks |
| Tue 29, evening | deck rebuilt around what works (Krishna); video cut (lane A) |
| Wed 30, morning | narration; release test on Shivam's laptop; blind review of the deck |
| Wed 30, 12:00 to 14:00 | Krishna's cold read |
| **Wed 30, 18:00** | **content freeze** |
| **Wed 30, by 21:00** | **submit (Nilay)**; the portal closes 23:59 |

## 2. The field (full list: `research/RIVALS-2026-09-28.md`)

- **114 public GitHub repos** are PS 26169 entries, from roughly 80 to 95 teams; 22 have 20 or more commits and 27 were pushed since 25 Sept. **8 YouTube demos**, 4 of them from teams with no public repo.
- The realistic fight is against the top 10 to 15 public entries, plus perhaps 3 to 6 private entries of top-5 strength.
- **The bar to beat** (Krishna's C13 review on issue #59 reads six of these against their own documents: pranshu's headline acquisition and retention come from a 6 deg field at 20 deg/s by its own spec-compliance note; at the annexure's settings it measured 3.53 s, a 170 px median error and 14.7 fps):
  - **pranshukesavmishra/SIH-2026** (228 commits): top-hat + matched filter + CFAR, IMM, four-stream target identity with a Goertzel gate, a 497-parameter NumPy net (AUC 0.957 against 0.900), Smith predictor, an SGP4 ISS pass with link closure (99.3%), Monte Carlo, PySide6, PyInstaller, 69 tests, and **real hardware** (an ESP32 beacon and a stepper pan-tilt terminal) with a 1080p demo video. Claims about 1 s acquisition, 95 to 99% lock retention, zero decoy locks, about 50 fps at 640 x 480 on one core.
  - **rangala-nithin15/SIH26169-ASTRAQ:** a 3D truck-mounted ground station tracking a 550 km LEO beacon, 12 deg wide field then zoom, an exe and a live web demo. Claims acquisition 1.13 s mean and 1.50 s max over 20 random starts; 0% loss after lock in 8 of 9 scenarios; re-acquisition 0.03 s max after a 1 s blockage; 2.97 px RMS in open sky and 17.44 px under high jitter; 0.12 px video centroid at 2000 x 2000.
  - **ka1rav6/SAT-satellite-tracker:** C++ core, three.js, 20 test suites; 394 FPS on a synthetic frame, but 10.8 ms p50 on its own 2000 x 2000 video path; 0.141 px RMSE; a self-audit document.
  - **ThatKJ/FSOC:** C++20 core, TinyBeaconNet via ONNX, a classical/AI agreement rule, phone-camera and live-camera branches.
  - **Black-Cat-23/HORIZON:** ablations, seed-matched comparisons, failure replay and a Monte Carlo lab: the closest to our evidence style.
  - **bhutanisatyam-droid/LINK-SIGHT:** ONNX, PySide, 35 to 60 FPS, 0 to 4.2 px, re-lock under 0.75 s.
  - Also: Asteria (an installer), Signal-Horizon (a trained ONNX model at 0.7 to 1.0 px that publishes a 375 px failure), FSOC-PAT (15 Hz modulation identity). 25 rivals use three.js and 12 use Unity.
- **Private teams likely have** (inferred): hardware rigs; YOLOv8n with mAP but no held-out, decoy or real-frame tests; SGP4, a link budget, handover to a fast steering mirror, turbulence models; ISRO vocabulary (PAT, ATP); 3D screenshots and compliance tables.
- **Past ISRO winners** (SIH 2024 and 2025 finales, run by SAC at GTU Ahmedabad): every prize team traced showed working software, a live demo and quantified performance; ISRO adopted operational tools tied to its own data. The judges for 26169 are likely SAC optical-communication engineers.

## 3. Versus the field

| # | Area | Best rival claim (who) | Ours (source) | Status | Next move (owner) |
|---|---|---|---|---|---|
| 1 | Real-world evidence | ESP32 beacon + pan-tilt + 1080p video (pranshu); phone-camera branch (ThatKJ) | none yet | **gap** | 3 real-camera clips (`real-footage/FILMING.md`, Nilay), run through the .mp4 path with hand labels (lane A, Tue) |
| 2 | Demo video | 8 rival videos on YouTube | not recorded | **gap** | 3-minute real screen recording Tue 17:00; the first 60 s show the app working with the headline numbers (Nilay + lane A) |
| 3 | Neural detector with numbers | ASTRAQ: an MLP verifier on by default, AUC 0.9997 against 0.9817 on 3,879 held-out frames, detection 98.7% against 89.9% (per Krishna's C13 on #59); pranshu AUC 0.957 against 0.900; TinyBeaconNet ONNX (ThatKJ) | logistic scorer 0.9965 on 8,000 held-out patches (`baseline/ai_scorer_results.json:273-274`); with it 10 of 12 scenarios meet all four targets against 9 classical. A NumPy CNN (A17, branch) is identical to classical on 12 of 12 and misses its default rule | partial; patch accuracy is not comparable to AUC or detection rate | report AUC, detection rate and false detections for the shipped scorer on held-out frames (A17); Nilay decides on the CNN (lane A) |
| 4 | Compliance table on random starts | 1.13 s mean, 1.50 s max over 20 starts; 0% loss after lock; 0.03 s re-acquisition (ASTRAQ) | in the app since #61: found 80 of 80, within 2 s 52 of 80 runs, 13 of 20 starts (`baseline/annexure_default.json`); A16 (branch, held-out seeds 300..319): at 10 deg/s 80 of 80 within 2 s, median 0.550 s, slowest 1.167 s; at 5 deg/s 74 of 80, 16 of 20 starts against a pre-registered 17 | in progress | A24 makes visible-frame loss and reappearance re-acquisition primary; A16 goes to Nilay; A21 runs 1,200 random starts with 95% intervals Tue |
| 5 | Loss and re-acquisition as measured | 0% loss after lock; 0.03 s re-acquisition (ASTRAQ) | every scenario forces a 0.9 s blackout (27 frames). On 10 of 12 scenarios: loss 4.33% over all frames, 0.70% of visible frames; re-acquisition 0.800 s from the loss declaration, 0.083 s from reappearance (lane A measurement on d8579dc; A24 records both) | in progress | A24 (P0, before the Tue 15:00 exe) |
| 6 | Beacon identity against a decoy | zero decoy locks (pranshu, Goertzel gate); 15 Hz correlator (FSOC-PAT) | an identical distractor: stock tracker 46.67% of locked frames on the wrong target (1,337 of 2,865), opt-in identity detector 0.00% at all 5 separations (`baseline/multi_target_results.json`; freeze row `identity_stock_wrong_pct`) | **have** (slide 2, description) | show it in the video |
| 7 | Speed at 2000 x 2000 | 10.8 ms p50 on its 2000 x 2000 video (SAT); about 50 fps at 640 x 480 (pranshu) | 26.80 FPS median end to end, slowest 18.34, below the 20 target (`baseline/fullscreen_video_a12.json:12,16`); PR #67 halves detection time, bit-identical tracking | in progress | the timed protocol tonight 23:00, then merge #67 (lane A) |
| 8 | Camera jitter at 20 px/frame | 17.44 px RMS under high jitter (ASTRAQ) | 14.06 px, 6.67% loss: fails (`baseline/scenario_baseline.json:73,76`); A19 (branch): 39 of 40 held-out jitter cells hold | in progress | A19 PR (lane A) |
| 9 | Video accuracy | 0.12 px centroid at 2000 x 2000 (ASTRAQ); 0.141 px RMSE (SAT) | reported as track error: 0.736 px mean; the first locked frames err up to 39.45 px because the filter starts at rest (`baseline/fullscreen_video_a12.json:247,457`) | framing gap | report raw centroid error like-for-like; initialise the filter from the first detections (proposal, needs Nilay) |
| 10 | Tests | 102 to 103 tests (ASTRAQ); 69 to 73 (pranshu); 20 suites (SAT) | 94 test functions in 9 files on main 626e358 (count of `def test_`), plus verify.py's checks and check_freeze.py in CI on every change | **have** | state the number in the deck |
| 11 | Mission and link framing | SGP4 ISS pass, link closes 99.3% (pranshu); LEO ground station (ASTRAQ); gimbal plus fast steering mirror (OptiLign) | a 2D screen, as the brief describes | **gap** | microradian readout (B9, Shivam); ISRO vocabulary (PAT, fine-pointing handover) in the deck; a handover metric only with a cited primary source (P3) |
| 12 | Visual polish | three.js (25 repos), Unity (12), an installer (Asteria), a web demo (ASTRAQ), PySide6 (pranshu) | Tkinter window that fits any display scale (#66); all five targets live on screen (#57) | partial | B8b; B9 live error chart (Shivam, Tue 13:00); C12 charts in the performance log (Krishna, Tue 15:00) |
| 13 | Acquisition, beacon starting in view | SAT 0.067 s; pranshu median 1.27 s (6 deg field, 20 deg/s) | 0.07 s in all 12 scenarios (`baseline/scenario_baseline.json:6`), quoted nowhere yet | **have** | put it in the deck's compliance table (Krishna) |

**What almost no rival shows, and we do:** held-out seeds, a published failure boundary, a CI gate that re-checks every number in the deck, and one-command reproduction. That is our edge; we never call it "unique", we show it.

## 4. The 8 differentiators (all approved by Nilay, Mon 28)

| # | Differentiator | Priority | Owner | Status (Mon 16:10) |
|---|---|---|---|---|
| 1 | **New measures everywhere** (A24): loss on visible frames after the first lock, re-acquisition from the beacon's reappearance; the strict values beside them, in the core, verdict, performance log, window and baselines | P0 | lane A agent | started 16:07; PR by Tue 10:00, merged by Tue 14:00 |
| 2 | **Lock-integrity flag** (A20): the tracker says when its own lock is suspect (on video it reports lock on 5 to 11 of 27 blackout frames); changes no tracking number | P1 | lane A agent | started 16:07; pre-registered; PR by Tue 10:00 |
| 3 | **Operating-envelope heatmaps and a 1,200-run scorecard** (A21): 100 random starts x 12 scenarios with 95% intervals | P1 | lane A agent | harness today; runs Tue on the final code |
| 4 | **AI fail-safe metric:** "never worse than classical", per run and per override | P1 | A17 (secondary analysis) | in progress |
| 5 | **Sim-to-real:** the same metrics on Nilay's real clips, with hand or independent labels | P1 | Nilay films; lane A labels and runs | waiting for the clips |
| 6 | **Requirements traceability matrix** | P2 | a docs agent drafts, Krishna reviews | not started |
| 7 | **Single-core flight-computer budget** | P2 | lane A, after the speed protocol | not started |
| 8 | **Fine-pointing handover metric** | P3 | lane A, only with a cited primary source | not started |

## 5. Work in flight (Mon 28, 16:10)

| Item | What | Owner | State |
|---|---|---|---|
| #66 | window fits any display scale | lane A | **merged 15:59** (626e358) |
| #67 | video detection about 2x faster, bit-identical; timing protocol | lane A | 3 fixes before tonight's run in progress; run 23:00; then merge |
| #68 | speed 26.80 and AI 0.9965 in the deck, text and report | Krishna | blind review in progress |
| A16 | search order from a random start | lane A | held-out done; primary bar missed by one start; PR, then Nilay decides |
| A17 | CNN re-ranker | lane A | held-out done; default rule not met; PR with the measured negative |
| A19 | tracker for 20 px/frame jitter | lane A | held-out done; bars 2 to 4 being checked; PR moves published numbers |
| B8b | combobox wheel trap and minimum window size | lane A covering lane B | in progress |
| B9 | live error chart and microradian readout | Shivam | after #66 (merged); due Tue 13:00 |
| C12, C13 | charts in the performance log; competitor claims beside ours | Krishna | C13 posted on #59; C12 due Tue 15:00 |

## 6. Priorities, in lane A's order

1. A19 to merge (it moves published numbers, so its PR carries the deck, text and freeze-table edits).
2. #67's fixes, then the timed speed run at 23:00, then merge #67.
3. A24 merged by Tue 14:00, before the exe build.
4. A16 and A17 to Nilay as decisions, with their numbers.
5. A20 and A21 (the scorecard runs Tue on the final code).
6. Krishna's deck rebuild Tue evening: lead with what works, limits after, in proportion.

## 7. For Krishna's gap-finding agent

Already covered, so skip: the 114 public repos (`research/RIVALS-2026-09-28.md`), the gaps in section 3, and the differentiators in section 4. Look where we have not:
- traces of private teams on LinkedIn, Instagram and X (internal-hackathon posts, demo clips);
- college internal-round results for PS 26169;
- what SAC's optical-communication engineers value (their papers, talks and job posts: pointing accuracy in microradians, acquisition time, link margin);
- SIH judging patterns at the idea stage;
- anything a strong team would show that we lack.
Post findings on issue #59 with a URL for every claim. Lane A folds them into section 3, and each new move goes to Nilay for a decision.
