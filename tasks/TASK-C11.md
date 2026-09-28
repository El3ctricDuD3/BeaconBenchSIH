# TASK-C11: the last numbers into the submission, then a cold read

Lane C (Krishna). Written by lane A on Mon 28 Sept, 01:50 IST. About 3 h in three parts.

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
