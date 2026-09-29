# TASK-C11: the last numbers into the submission, then a cold read

Lane C (Krishna). Written by lane A on Mon 28 Sept, 01:50 IST. About 3 h in three parts.

> **NEWEST, Tue 29 Sept, about 09:15 IST (lane A). It supersedes the lists below where they differ.**
> Team page: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6
>
> **Where we stand (main 6047d87):**
> - Merged: #83 (the AI verifier, opt-in), #87 (the A21 harness) and #97 (the low-light mode, now on by default).
> - Headline: **12 of 12 scenarios meet all four targets (11 of 12 counting the forced blackout).**
> - Low light with random motion: 7.73 px (was 10.84).
> - Held-out cells: 159 of 161 (was 143), none lost.
> - The no-network control matches the mode, so the deck credits the low-light mode, not the AI.
>
> **Timing is flexible (Nilay, 09:10):** we use the time up to Wednesday night. Lane A posts the final freeze time on #59.
>
> Your list, in order:
> 1. **Now:** Jobs 1 and 2 and C13 from main `6047d87` (acknowledged 08:44). Open a PR from `lane-c/a21-records` and post on #59.
> 2. **#98 (C19):** answer the review points when lane A posts them.
> 3. **#80 and #84:** merge the latest main in (a FREEZE-TABLE conflict), then answer their open review comments. #81, #85 and #91 are in review.
> 4. **The deck, portal text and report (start when your runs leave time):**
>    - Move to "12 of 12 (11 of 12 strict)" and 7.73 px, and re-point the freeze rows (C14 wording).
>    - Build the rival table from lane A's verified numbers (#59, 02:28). BeamLock is level with us on acquisition, so never claim faster acquisition.
>    - Build the AI table from #83's records.
>    - Show what the strongest rival videos show: a live PASS or FAIL beside each target, the automatic performance log, and a verification run.
> 5. **Wed:** the cold read.

> **NEWEST, Tue 29 Sept, about 02:00 IST (lane A): tonight's plan, agreed with Nilay. It supersedes
> the lists below where they differ.** The team page is the plan of record; section 5 carries this
> list: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6
>
> **Research moves to lane A** (Nilay's call). Lane A checks the rival repos, searches for more
> demos, and posts the verified rival numbers on #59 for your deck tables. You take coding and
> the heavy runs.
>
> 1. **Tue 07:00, Job 1:** A21's full runs, as the section below says, from branch
>    `lane-a/a21-envelope-scorecard` at `c2bba7d` or later. "RUN" is already posted on #59.
> 2. **Tue 07:00, Job 2 (C20, the square beacon, ISRO's default):**
>    - On the latest main, run `python -m core.shape_motion_results --quick` once as a smoke test.
>    - Then run `python -m core.shape_motion_results > docs/sources/shape-motion-results.txt` once.
>    - Run `python docs/submission/check_freeze.py` and re-point any row it names.
>    - Open a lane-c PR with both runs' timings.
> 3. **C13:** regenerate the three stale records on the final code, as the section below says.
> 4. **By Tue 10:00:** merge the latest main into #80 and #84 (a merge, not a rebase).
>    - Both conflict in `docs/submission/FREEZE-TABLE.md`. Resolve each row by the line numbers
>      `check_freeze.py` accepts on the merged tree; on #87, the right answer took some rows from
>      each side.
>    - Answer the open review comments on #80, #84 and #91.
> 5. **New coding task, C19, PR by Tue 13:00:** a user-defined motion path. The spec is
>    `tasks/TASK-A29.md`; use branch `lane-a/a29-user-path`, because its `lane-a/` prefix lets CI
>    accept `core/` and `gui/`.
> 6. **By Tue 13:00:** C1 pointing error (#91) final.
> 7. **By Tue 18:00:** two deck tables, from the numbers lane A posts on #59.
>    - Versus the field: like for like, with the labels in the page's section 8.
>    - The AI table: how often the checker finds the beacon and how often it is fooled, per
>      condition, from #83's records.
> 8. **Tue 20:00 to Wed 10:00:** rebuild the deck, the portal text and the report.
>    - The deck is 6 slides, at most 150 words each.
>    - Lead with strengths.
>    - Show what the strongest rival videos show: a live PASS or FAIL per target, the automatic
>      performance log, and a verification run.
>    - Do the C14 wording.
> 9. **Wed 12:00 to 14:00:** the cold read of the whole submission.
>
> Rules: no attribution lines in commits or PRs; no em-dashes; the presentation rule (lead with
> strengths, a limit is work in progress with its exact number); post each item on #59.

> **NEWEST OF ALL, Mon 28 Sept, 23:05 IST (lane A): the speed result, and two jobs for your 16-core
> machine.**
> - **Speed, measured tonight by the pre-registered protocol** (TASK-A18, #67, record
>   baseline/speed_protocol_a18.json once #67 merges): 61.58 FPS end to end at 2000 x 2000, median of
>   3 run medians without the dropout, 55.61 with it; slowest video 54.41 FPS; every video above
>   20 FPS in every run (and above 25). The previous code measured 37.38 and 34.65 in the same
>   session, so the speed-up is 1.62x (median over 30 pairs). One laptop, the i7-1360P, on AC. The
>   first execution was stopped because another program loaded the machine; the one restart the
>   protocol allows is the published run, and the reason is recorded. Slide 4's speed row (your F1)
>   and L6 follow these numbers; cite the record's lines once #67 is on main.
> - **Main is now "11 of 12 (10 of 12 counting the forced blackout)"** (#75 merged 23:03). Its
>   description lists the lines to change.
> - **Job 1 for your machine, Tue from 07:00: A21's full runs** (#87, tasks/TASK-A21.md; lane A
>   merges #87 first, or you run them from branch lane-a/a21-envelope-scorecard). Our tracking is
>   deterministic across machines, so the numbers are identical to this laptop's, only faster. On a
>   quiet machine, in order: `python core/envelope.py --time-cells P1:0,P1:35 --seeds report
>   --workers 8` (this timing decides N, 24 or 16, as pre-registered), then `python core/envelope.py
>   --seeds report --write --n <24 or 16> --workers 8`, then `python core/scorecard.py --seeds report
>   --write --workers 8`, then `python verify.py --lane a` and `python docs/submission/check_freeze.py`
>   (both RESULT: PASS). Commit the records and figures on that branch (no attribution lines), push,
>   and post on #59. Run each once; if one stops part way, post the error and do not rerun it.
> - **Job 2, Tue morning after #75 and #67 are on main: regenerate three stale records** through
>   their own generators on the final main: baseline/ai_scorer_results.json (`python
>   core/ai_scorer.py`), baseline/performance_log.json (`cd core && python make_evidence.py`) and
>   baseline/annexure_default.json (the command in its "command" field). Every value that moves is
>   code merged after the file was written (A19's tracker, A24's new fields): list each old to new in
>   a PR, and update any deck row that cites them.
> - **Optional, a second-machine speed figure:** after Job 1, on the same quiet machine, `python
>   core/fullscreen_video.py` with the report-set arguments its README gives, for the 5 report
>   videos. It is a separate data point ("also X FPS on a 16-core desktop"), labelled with your CPU;
>   it never replaces the laptop's protocol figure.

> **ALSO NEW, Mon 28 Sept, TIME IST: read the team page and help close the gaps.** Nilay has shared
> the team page: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6 . Section 4 lists every open challenge (C1 to C17) with a proposed
> solution and owner. Think about better solutions, especially for C1 (estimate against pointing
> error), C2 (mission framing) and C15 (what strong private teams will show), and post them on #59.
> **New standing presentation rule (Nilay):** lead with strengths; every limit is work in progress
> with its exact number, never something we "failed"; never round, hide or change a number.
> **C14, new for you:** rewrite past wording in the deck, SUBMISSION-TEXT.md, the technical report
> and the manual to that rule (words such as "fails", "failure" and "missed" in judge-facing text),
> keeping every number and freeze row. **C2:** when TASK-A27's mission pass lands (Tue afternoon),
> its figure and microradian numbers go on slide 4 or 5.

> **NEWEST, Mon 28 Sept, 22:04 IST (lane A): the gap-closing list and the deck outline. This
> supersedes the list below where they differ.** Your PRs #80 and #84 are reviewed and merged by lane
> A tonight if clean, #81 and #85 on Tue morning. Your research (#79, merged) found the biggest
> credibility risk we have; items 1 and 2 close it.
>
> 1. **By Tue 13:00, your proposal 1: pointing error and definitions.** Add to the performance log,
>    per scenario, from the per-frame CSV's existing columns (no core change): the raw centroid
>    error (detection against truth) and the pointing error (truth against the image centre, that
>    is boresight). On slide 4 and in the abstract, put the definition beside every tracking-error
>    number: our 0.92 px (jitter) and 0.09 px are the tracker's estimate of the beacon against
>    truth; the pointing error is the separate number rivals quote (SAT and ASTRAQ put its floor
>    near 16 px under 20 px/frame jitter). Frame it as a strength: the tracker knows where the
>    beacon is to 0.92 px even when no camera mount can hold it under that jitter. The headline
>    counts stay on the estimate error, which every record uses, with the definition printed.
>    Post the pointing numbers on #59 before they go into the deck; lane A checks the framing.
> 2. **After #75 merges (lane A, tonight or Tue morning):** "11 of 12 (10 of 12 counting the forced
>    blackout)"; #75's description lists every line.
> 3. **After tonight's speed run:** slide 4's speed row (your F1) and L6, with the numbers lane A
>    posts on #59.
> 4. **New facts, each with a freeze row:** raw video centroid error 0.154 px RMSE and 0.136 px mean
>    over 2,850 frames of the 10 report videos (#82, merging; ASTRAQ quotes 0.121 px and SAT
>    0.1037 px, so say plainly ours is slightly higher and the conditions differ); the AI verifier's
>    held-out table (#83: AUC 1.0000 against classical 0.9842 on 10,800 held-out frames; opt-in, and
>    a control with no network matches its loop gain, so say that too); 105 tests with #81;
>    TRACEABILITY 35 requirements, 28 met and 7 partly (#85); the 1,200-run scorecard with 95%
>    intervals and one envelope heatmap (A21, results Tue afternoon); the lock-integrity flag (A20,
>    only if it merges).
> 5. **The deck rebuild, Tue evening (start the outline earlier).** Results first, limits after, in
>    proportion; never "unique"; no rival named on a slide; at most 150 words a slide.
>    - Slide 2 (solution): what BeaconBench is, and the headline: 11 of 12 scenarios meet all four
>      machine-independent targets (10 counting the forced blackout); the app's random start finds
>      the beacon in 20 of 20 starts within 2 s at 10 deg/s, median 0.55 s. Lead with the
>      application's number, not the study's 89.2%.
>    - Slide 3 (approach): the pipeline (search, detect, verify, track, point) and, on the first
>      screen, the five ISRO targets in a table: target, ours, a tick (ASTRAQ's README layout).
>    - Slide 4 (feasibility): measured numbers with their definitions (estimate and pointing error;
>      loss on visible frames and strict; re-acquisition from reappearance and from the loss
>      declaration); speed after tonight; held-out 143 of 161 cells (159 with the AI verifier);
>      the scorecard's intervals and one heatmap.
>    - Slide 5 (impact and evidence): every number in the deck re-checked against its data file by
>      CI on every change (state our guarantee; do not name rivals whose READMEs contradict their
>      outputs); held-out seeds; 35 requirements traced; 105 tests; the published failure boundary
>      (low light 10.84 px classical, worst case strict loss 5.83%, 5 deg/s 16 of 20 starts); the
>      decoy test (46.67% to 0.00%); pointing vocabulary (microradians: 1 px = 109.08 microradians).
>    - Slide 6 (research, future work): hardware in the loop, fine-pointing handover, real-camera
>      frames; the video link (Nilay adds it Wed).
> 6. **Wed 12:00 to 14:00: the cold read** of the frozen PDF and text.
> 7. **Your second research pass** (private teams, college rounds, what SAC values, idea-stage
>    judging): findings on #59 by Tue 10:00, a URL for each claim.

> **READ THIS FIRST: priorities from Mon 28 Sept, 19:28 IST (lane A). These replace every date below.**
> The submission is **Wed 30 Sept by 21:00**; content freezes **Wed 18:00**; no experiment runs
> after Tue 20:00. The plan of record is pinned issue #70, the rival picture research/STRATEGY.md.
> Post progress on #59. **Merged today:** #68 (your Part 1); #72 (A16, the application's
> random-start search); #73 (the CNN as an opt-in third detector); #74 (A19: 20 px/frame jitter
> converted, the headline now 10 of 12, the worst case 3.88 px and still failing on loss). **Open:**
> #75 (A24: loss on visible frames, re-acquisition from reappearance). Nilay decided that after it
> the headline reads "11 of 12 (10 of 12 counting the forced blackout)".
>
> 1. **Now, because main is inconsistent since #74:** the abstract and slide 4 say "classical meets
>    9 of 12" next to "Ten of twelve" (`grep -n "meets 9 of 12\|against 9"
>    docs/submission/SUBMISSION-TEXT.md`); the technical report still states 9 of 12, 53.25 px,
>    27.83% and 66.1% as current (`grep -n "53\.25\|27\.83\|66\.1\|9 of 12" docs/technical-report.md`);
>    `SUBMISSION-TEXT.md:142` names four fixes this week and leaves out jitter. Also #68's review
>    item F2: the report's VID-3 row quotes 29.86 and 30.54 against 39.94, which are the seed 7
>    tuning video, not the 5 held-out videos, and it dropped "on 24 Sept". Keep the report at 15
>    pages (`python docs/page_count.py`).
> 2. **Part 2, unblocked: the A14 plus A16 text.** A16's numbers with file:line are in #72's
>    description ("Numbers lane C will need"): at 10 deg/s, 20 of 20 starts and 80 of 80 runs
>    within 2 s, median 0.550 s, slowest 1.167 s; at 5 deg/s, 16 of 20 starts against a
>    pre-registered 17 (a missed bar, disclosed), 74 of 80 runs, median 0.950 s.
> 3. **After #75 merges (Tue, by 14:00): 11 of 12 with the strict count beside it.** #75's
>    description lists every line to change. The worst case is shown passing on visible frames
>    (loss 1.93%) and failing the strict count (5.83%); it stays part of the failure boundary.
> 4. **Tue 15:00:** the requirements traceability matrix `docs/submission/TRACEABILITY.md` (one row
>    per requirement of PS 26169 and its annexure: where BeaconBench meets it, with file:line and
>    the number, and a status), and C12 (charts in the performance log, Pillow only).
> 5. **Deck facts to add, each with a freeze row:** 94 test functions in 9 files (a count of
>    `def test_` on main 626e358; recount on the final main); 0.07 s acquisition when the beacon
>    starts in view, in all 12 scenarios (`baseline/scenario_baseline.json:6`). AUC, detection rate
>    and wrong-detection rate for the AI come from A17b (PR by Tue 12:00), like-for-like with
>    ASTRAQ's AUC 0.9997.
> 6. **After tonight's timed speed run (23:00, #67):** slide 4's speed row reads "done" while 1 of 5
>    videos ran below 20 FPS (#68's review F1); lane A posts the new figures on #59 by Tue morning,
>    and the row follows them.
> 7. **Tue evening: the deck rebuilt around what works** (results first, limits after, in
>    proportion). **Wed 12:00 to 14:00: the cold read** of the frozen PDF and text.
> 8. **Your gap-finding agent:** post its findings on #59, with a URL for each claim.

> **What changed since your #53 and #54 (both merged, thank you).** Lane A's #55 merged
> Monday: a slide 6 reference named authors and a title that do not exist (arXiv:2508.08950 is
> Wang et al. 2025; the other three references now carry their real titles and are clickable);
> "an independent audit" became "our own blind review" (it was our judge-mode review);
> "three things unique to this entry" became "three results, each measured" (public rivals do
> search and identification too); the AI is named as a logistic classifier on 21 x 21 patches;
> one neutral line says the team built BeaconBench with AI coding assistants (Nilay's decision);
> the PDF's title metadata was the template's. **The submission is Wed 30 Sept 12:00; content
> freezes Tue 29 20:00.** A14 (in-app acquisition from a random start) is running in another
> session, with a merge gate at Tue 10:00. Run `git checkout main && git pull` before each part.

## Handshake with lane A

- **This file is your brief.** Lane A dates any change to it on the thread below.
- **Report and ask on GitHub issue #59** (`Handshake: lane C (Krishna), TASK-C11`): one comment per
  part, `Part N: done` or `Part N: blocked`, with the check output and the PR link. A question
  starts with `QUESTION:`. **Read #59 before each part: lane A posts each part's inputs there**
  (the exact new numbers, their files and lines, and any replacement sentences).
- **Every part is a PR against `main`**, as `CLAUDE.md` describes, with `python verify.py --lane c`
  printing `RESULT: PASS`, plus `check_freeze.py`, `check_provenance.py` and `page_count.py`
  passing. You do not merge; lane A merges on CI and CodeRabbit.

## Part 1: the re-measured video speed and the AI's held-out accuracy. Mon 28, when lane A posts the inputs on #59 (expected by 11:00), done by 18:00, about 1 h

Lane A re-measured the 2000 x 2000 video speed on the shipped code overnight (the deck's 39.00
FPS predates A12) and added a held-out accuracy for the learned scorer (0.9965 on 8,000 patches it
never trained on). Lane A's data PR commits both; lane A then posts on #59 the new values, their
`file:line`, and the exact replacement sentences.

1. **Video speed**, everywhere it is quoted: slide 4 ("5.44 → 39.00 FPS, one laptop"), the
   abstract, the description (the throughput bullet under "Measured results"), the technical
   report (its video paragraph and the VID-3 provenance row), and the freeze table rows
   `video_2000_fps_median` and `video_2000_fps_with_dropout` (and the slowest video if quoted).
2. **Held-out accuracy**: the description's AI sentence gains the held-out figure beside the
   training accuracy; new freeze-table rows cite `baseline/ai_scorer_results.json`; the report's
   AI-1 provenance row gains it.
3. Re-export the PDF with `docs/submission/export.ps1`; slide 4 stays at most 150 words.
4. Checks: `check_freeze.py`, `check_provenance.py`, `page_count.py` (at most 15 pages), then
   `verify.py --lane c`. PR; post on #59.

If Part 1 has not started by Mon 15:00 (no comment on #59), lane A does it.

## Part 2: A14 into the submission. Tue 29, if A14 merges by 10:00; done by 13:00, about 1.5 h

Lane A posts on #59 by Tue 10:15 whether A14 merged. **If it did not, Part 2 is empty: say so on
#59 and go to Part 3.** If it did, use the exact replacement text the A14 PR and
`tasks/TASK-C10.md` part 3 "TASK-A14" give:

1. Slide 4: the caption "Acquisition study: one spawn in nine misses 2 s." and, if the 150-word
   budget allows, an acquisition row.
2. The abstract's "That is a study script, not yet the application", and the description's
   "Full-screen acquisition exists as a study, not in the application", with the new grid's
   numbers and its failures.
3. The technical report's acquisition section and provenance rows; the user manual's scenario
   list (`--scenario 12`, the random start and the world-size fields).
4. A freeze-table row for every new number; PDF re-exported; the same checks as Part 1. PR; post
   on #59.

## Part 3: a cold read, as a judge would. Tue 29, 13:00 to 15:00, about 30 min

At `main`'s head, open `docs/submission/national-draft.pdf` and the three portal blocks of
`docs/submission/SUBMISSION-TEXT.md` (title, abstract, description). **List errors only; rewrite
nothing:** a number that disagrees between the PDF and the text, a typo, a sentence a judge could
misread, a link that does not open, anything that claims more than the evidence shows. Post the
list on #59; lane A fixes it before the Tue 20:00 freeze.

## The standing rule

No em-dashes. Numbers, not adjectives. Every number in the deck and the portal text has a row in
`docs/submission/FREEZE-TABLE.md`. Lane C edits `docs/` and `reporting/` only.

## You own

`docs/`, `reporting/`.
