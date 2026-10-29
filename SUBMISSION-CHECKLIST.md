# The 30 September submission: who does what, and when

## THE PLAN FROM SAT 26, UPDATED MON 28 (read this first; it supersedes every schedule below)

> **Mon 28, 01:30, after the final audit** (Codex plus three independent reviewers; the full
> write-up is outside the repo, `sih-2026/a9-measurements/audit-2026-09-28/FINAL-AUDIT.md`).
> Nilay's decisions: merge #55 and #56; the text says "our own blind review" not "an independent
> audit" and "measured" not "unique"; one neutral AI-assistance line in the description;
> **content freeze Tue 29 20:00, submit Wed 30 12:00** (the portal closes 30 Sept at an
> unknown hour); A14 in the cloud with a **merge gate Tue 10:00**. Monday's order: text fixes
> (#55), live target-loss and re-acquisition readouts in the window, every test file run once,
> the idle-laptop pass overnight (video speed on the shipped code, the AI results with held-out
> accuracy 0.9965), portal fields checked Mon 10:00, recording Mon 15:00. Not before Wednesday:
> the tracker false-lock fix, one frame loop, a neural detector, IMM, jitter, a README rewrite.

Written Sat 26 Sept after lane A's audit (`sih-2026/a9-measurements/audit-2026-09-26/AUDIT.md`):
lane A 58/90, Codex blind 61/90, Thursday's blind screening 56/90, on SIH's nine criteria.

**Boundary, moved by Nilay (Sat 26: "we have time til wednesday"): final freeze Tue 29 Sept
15:00 IST, submit Tue 29 by 20:00, Wed 30 is margin (the portal closes 30 Sept).** The last merge
that moves a number is Mon 28 18:00.

### The end goal at the freeze

| level | deck and portal text | video (optional field) |
|---|---|---|
| **Minimum: ships whatever happens** | main's deck and text (#53, #54) plus the citation fix (#55's P0 half) and the video speed measured on the shipped code; `check_freeze.py` PASS and CI `RESULT: PASS` on the freeze commit; 6 slides, at most 150 words each, under 10 MB | none needed; if a cut exists by the freeze, it goes |
| **Target: planned** | plus #55's clarity and AI-visibility edits (approved by Nilay Sat 26), and A14's in-app result if its PR merges by Mon 18:00 | about 3 minutes, real screen recording, narrated, showing all eight of the PS's functions |
| **Stretch: if time** | plus a larger annotated screenshot on slide 3, a dated roadmap line to the December finale, the ERNET link surviving the PDF export | an A14 take (the in-app search) |

### Decisions, Sat 26, Nilay
1. #53 and #54 merged (lane A, after CI and CodeRabbit; #54 rebased onto #53's squash, one-line difference, #53's own fix).
2. Deck edits: clarity on slides 2 and 4, AI visible on slides 2 and 3, encryption reframed as pointing security. **The title stays** (decision 1).
3. Video: about 3 minutes.
4. A14 goes in, in a cloud session (`sih-2026/PROMPT-CLOUD-A14-2026-09-26.md`, reviewed by Codex and corrected on six points it verified in the code).

### Who does what, by priority

| ID | priority | task | owner | when | status |
|---|---|---|---|---|---|
| P0.1 | must | merge #53, #54 | lane A | Sat | **done** (`ef15a21`, `abf8181`) |
| P0.2 | must | citation fix (arXiv:2508.08950 is Wang et al. 2025, not "Kani et al."); real titles for three more | lane A | Sat | in #55 |
| P0.3 | must | video speed re-measured on an idle laptop (`a9-measurements/a12_regen.py`), baselines PR, then 39.00 updated in its six places | lane A; Nilay frees the laptop 45 min | Sat or overnight | waiting on an idle laptop |
| P0.4 | must | executable rebuilt from main, smoke-tested, hash recorded | lane A (lane B's, Shivam away) | before recording | |
| P0.5 | must | record the takes (A to D, plus E: disturbances configured live, F: the generated performance log) | Nilay + lane A, about 1.5 h | Sat evening | |
| P0.6 | must | silent cut, Nilay approves; Sarvam voice, Nilay approves one beat; final render | lane A; Nilay 25 min | Sun | |
| P0.7 | must | final freeze: `check_freeze.py`, CI, PDF, text blocks and the video's facts from one commit | lane A | **Tue 15:00** | |
| P0.8 | must | portal draft; YouTube unlisted, played logged out; **submit** | Nilay | draft Mon evening, submit **Tue by 20:00** | |
| P0.9 | must | the portal's idea counter for PS 26169 (35 of 500 on Sat 26); submit at once if it passes 300 | lane A reports | every morning | |
| P1.1 | should | #55: clarity, AI visible, encryption reframed | lane A; **Nilay approves the PR** | Sat | open |
| P1.2 | should | A14 in a cloud session; PR by Mon 12:00, merged by Mon 18:00 on its pre-registered guards | cloud session; Nilay starts it (1 min) | now | prompt ready |
| P1.3 | should | A14's numbers into the deck, text and report; exe rebuilt; the A14 take | lane A; Nilay 15 min | Mon evening, Tue morning | |
| P1.4 | should | stale lines: `gui/README.md`, `gui/EVIDENCE.md`, `gui/B5-EVIDENCE.md`, `TASKS.md` | lane A | Sat | this PR |
| P1.5 | should | Codex blind re-review of the final PDF and text, errors only | lane A | Mon | |
| P1.6 | should | the rebuilt executable run on a second laptop: three scenarios and one .mp4 | Shivam, 15 min | Sun evening | |
| P1.7 | could | a cold read of the final PDF and text, errors only | Krishna | Tue 12:00 to 14:00 | optional |
| P2 | could | larger annotated screenshot (slide 3), roadmap line, ERNET link in the PDF | lane A | if time | |

### By day
- **Sat 26:** #55 for approval; the plan (this PR); Nilay starts the A14 cloud session; the idle-laptop pass (P0.3) when Nilay says, else overnight; executable rebuilt; recording in the evening.
- **Sun 27:** silent cut and approval; voice sample, approval, full narration; speed number into the deck and text; Shivam's second-laptop run.
- **Mon 28:** A14 PR by 12:00, reviewed and merged by 18:00 if its guards hold; its numbers into the docs; counter check.
- **Tue 29:** A14 take and final render by 12:00; Krishna's optional cold read 12:00 to 14:00; **freeze 15:00**; Nilay uploads, pastes and **submits by 20:00**.
- **Wed 30:** margin only.

### If the plan changes
- **The laptop is never quiet:** the speed pass runs overnight; if that is void too, the
  shipped-code measurement is waived as an explicit exception to the minimum, and the deck says "39.00 FPS, measured before this week's detector change" with the paired +1.44 ms a frame beside it, never an estimate.
- **A14 misses Mon 18:00, or fails a guard:** nothing of it ships; the deck keeps "planned" and the result is published after the submission.
- **Recording slips:** Sun 10:00; last chance Mon evening with the 90 s storyboard.
- **Sarvam fails:** the captions-only cut, or Nilay's own voice.
- **#55 is not approved by Sun 18:00:** its P0 citation fix ships alone.
- **The counter passes 300:** submit the latest frozen state at once.
- **The portal fails on Tuesday:** Wednesday is margin.

### Rules added Sat 26
- **Before starting any docs or number task, list the open PRs** (`gh pr list`). Lane A duplicated #53 and #54 on Fri 25 because it did not.
- **Every citation is checked against its source** (arXiv's API, the publisher's page) before it ships. One on slide 6 named authors and a title that do not exist.

Rewritten 2026-09-24 10:50 IST. Replaces the 22-23 Sept version, whose Shivam items are done
(#16) or moved to lane C (TASK-C10 step 4b). Read this before `TASKS.md`.

> **CHANGED Thu 24, 23:20, Nilay: the boundary is Mon 28 Sept 15:00 IST, not the Saturday
> freeze.** "We will do everything to make this the best version possible." Every change, code,
> deck, text and video, is merged by **Mon 15:00**; then only checks, and the submit gate.
> What this moves:
> - **Lane A keeps building until the boundary**, each change merged only on its pre-registered
>   bars and guards and a CI log that prints `RESULT: PASS`: A15 tonight (#46), then the AI
>   selector in the app window (Fri, the GUI builds its own detector today), then A12, A10's
>   tracker half and A14 as time allows. **The last merge that moves a published number is
>   Mon 10:00**, so Krishna has 5 hours to carry it.
> - **Krishna's freeze (K4) moves to Mon 15:00.** Saturday 18:00 becomes a freeze *rehearsal*:
>   the whole freeze pass on that day's main, `check_freeze.py` PASS, so Monday is deltas only.
> - **Recording stays Fri 18:00.** A take is redone on Mon morning only if a merge changes what
>   the window shows. The video's numbers come from Monday's freeze table.
> - **Submit stays Mon 20:00** after the gate; Tue 29 and Wed 30 remain margin.

**Hard cutoff: Wed 30 Sept, portal form, team leader only. Our submit date: Mon 28 Sept by
20:00 IST.** Tue 29 and Wed 30 are margin and nothing new enters the submission on them. A
portal outage or a lost evening on the 30th must cost us nothing.

**Two people this week.** Shivam is away until Sun 27. Nilay's week also holds the Amazon ML
approach doc (25 to 27), the RAAM deck (due 27) and IBM Bob (27), so nothing below asks more
than 45 minutes of him on any day, and nothing on Sun 27 asks more than 30.

---

## What is submitted, and where it stands on Thu 24

| portal field | limit | state Thu 24 | owner |
|---|---|---|---|
| Idea Title | 100 characters | **option A chosen** (95 chars) | done |
| Abstract / Summary | 10,000 characters | draft 2, 3,265 chars; 4 claims stale (below) | Krishna |
| Idea Description | 50,000 characters | draft 2, 14,310 chars; same stale claims | Krishna |
| Idea Template PDF | their template, 6 slides, 10 MB | built; 148/116/148/147/130 words; Team ID a placeholder; slide 3 lacks the executable | Krishna |
| Technology Bucket | dropdown | options visible only on the portal | Nilay pastes them, lane A recommends |
| YouTube link | optional | **now in scope**: a 75 to 90 s real screen recording | Nilay + lane A session |

**Stale claims in the drafts** (all in TASK-C10 part 3 with their files):
1. Compound worst case 411.60 px, 92.5% saturation -> **449.33 px, 90.2%**, now with linear
   20 px/frame platform motion, so "every annexure maximum" is finally true (#35).
2. "Random motion fails at default settings" -> **holds on 10 of 10 report seeds in clear
   air**; low light still fails, 13.14 px (#38).
3. "Both arms meet 9 of 12" -> classical 9, **learned scorer 10** (#38).
4. "2000 x 2000 video at 5.44 FPS" -> **39.00 FPS median end to end on 5 held-out videos**
   (35.92 with a dropout), merged in #39; TASK-C10 part 3 has the table and wording.
5. TASK-A12, if merged by Mon 10:00: low light and impulse noise fixed on held-out seeds, jitter
   not (J failed a guard and ships off); the worst case **still fails, at 53.25 px, 27.83%
   loss, 66.1%**; IMP-1 25.36 -> 2.93 px. TASK-C10 part 3 has every moved number by row ID.

**The idea-stage criteria** (SIH guidelines slide 20, no official weights): novelty,
complexity, clarity and prescribed format, feasibility, practicability, sustainability, scale
of impact, user experience, future work. Each has a slide. Two are weak today: user
experience (no screenshot of the real application yet, step 4b fixes it) and clarity (a Team
ID placeholder and the 4 stale claims).

**Decided by Nilay, Thu 24 11:05, not to be reopened:**
1. **Title: option A**, "BeaconBench: Virtual Camera Tracking for FSOC Coarse Alignment,
   Measured Against ISRO's Targets".
2. **No statement about AI assistance** in the submission. A deliberate choice, recorded here.
3. **Video narration: a Sarvam AI voiceover, synthesised only after Nilay approves the silent
   cut.** Footage is real screen recording only; Remotion builds the captions and titles over
   it. Generative video tools (Google AI Studio and the like) make none of the footage.

---

## Who owns which files. Nobody edits the other's.

| owner | owns | never touches |
|---|---|---|
| **Krishna** (lane C) | `docs/` including everything in `docs/submission/` (deck, PDF, `SUBMISSION-TEXT.md`, `prototype/` screenshots), `reporting/` | `core/`, `baseline/`, `tasks/`, `TASKS.md`, this file, the portal |
| **Nilay and the lane A session** | `core/`, `baseline/`, `tasks/`, `TASKS.md`, this file; the video build, kept outside the repo in `sih-2026/video/`; **the portal (only the team leader can submit)** | `docs/`, `reporting/` |
| nobody until Shivam is back | `gui/`, `packaging/` | rebuilding the executable with `packaging/build.ps1` unchanged is allowed; editing it is not |

**One source for every number.** Krishna's freeze table (`number | file:line` at the freeze
commit, Sat 26) is the only list the PDF, the three text blocks **and the video** may quote.
The video's facts file copies from it, by key; it never takes a number from anywhere else.

**Handoffs are messages with a commit hash**, in the team chat. Nilay merges a Krishna PR
within 2 hours of its CI log printing `RESULT: PASS`, between 08:00 and 23:00.

---

## The plan from Fri 25 01:20: light mode, and lane A carries lane C's freeze work

**Supersedes the day-by-day schedule further down, which is kept as the record.** Nilay and
Krishna are both on the Amazon ML build until **Sun 27 21:00**, and it runs on this laptop, so
nothing CPU-heavy runs here until then. A12 runs in a cloud session (Nilay's decision,
`PROMPT-CLOUD-A12-2026-09-25.md`). Everything else is light work by the lane A session.

**Lane A does lane C's freeze work** as the one-off exception this checklist's fallbacks already
name: pull requests on `docs/submission/`, each merged only on a CI log that prints
`RESULT: PASS` and on `check_freeze.py` passing, each PR saying it is lane A working in lane C's
directory. Krishna's only ask is optional: a cold 30-minute read of the final PDF on Monday.
The deck's PDF is exported here with `docs/submission/export.ps1` (PowerPoint is installed).

| when | who | what | CPU on this laptop |
|---|---|---|---|
| Fri 25 | lane A | **freeze-prep PR on docs/submission**: the three A15 sentences (slide 4 row, abstract, description), Team ID 163605 as a not-a-measurement row, the 11 freeze-table rows re-pointed to lines #46, #48 and #49 moved, slide 4's task codes (A9 to A15) in plain words, the manual's section 5 line for the Detector control; PDF re-exported; `check_freeze.py` PASS. **Fri 25: Krishna's #50 (open, CI PASS 15 of 15) already carried A15 into the deck, text, manual and report and re-pointed the rows #49 moved; Team ID was already on slide 1 and in the table. `lane-a/freeze-prep`, stacked on #50, re-points the 8 rows `f0b706c`'s TASK-C10 note moved (+5 lines) and puts slide 4's and the description's task codes in plain words** | seconds |
| Fri 25 | lane A | the narration script, sized to the cut's 85.7 s at the Sarvam voice's slow rate | none |
| Fri 25, 18:00 to 19:00 | Nilay | the recording session, 4 takes, **only if Amazon can pause for the hour**; otherwise Sat or Sun morning | the app on 1 core, 45 min |
| Sat 26 | lane A | freeze rehearsal on main: `check_freeze.py` PASS and the PDF read page by page | seconds |
| Sat 26 | lane A | trim the takes, check their frames; render the silent cut when Nilay says the laptop is free | about 5 min |
| Sat 26 | Nilay | approve the silent cut, 20 min, whenever free | none |
| Sun 27, by 20:00 | cloud | A12's pull request, ready and not merged | none here |
| Sun 27 | lane A | Sarvam: one beat for Nilay's yes on voice and pace, then the rest; final render | about 5 min |
| Sun 27, after 21:00 | Nilay | approve the voice (5 min); paste the fields into the portal and **Save as Draft** (30 min) | none |
| **Mon 28, by 10:00** | lane A | merge A12 if its CI `RESULT` line and CodeRabbit are clean and it met its pre-registered bars; **the last merge that moves a published number** | none |
| Mon 28, by 13:00 | lane A | carry A12's moved numbers into the deck, text and freeze table (docs PR); re-export the PDF | seconds |
| Mon 28, 13:00 to 14:00 | Krishna, optional | a cold read of the final PDF and text as a screener would; errors only, no rewrites | none |
| **Mon 28, 15:00** | lane A | **final freeze**: `check_freeze.py` PASS on main, PDF, the three text blocks and the video's facts all from the freeze commit, handed to Nilay | seconds |
| Mon 28, 15:00 to 20:00 | Nilay | YouTube upload (unlisted, played logged out), paste the frozen fields, the submit gate, **SUBMIT by 20:00** | none |
| Tue 29, Wed 30 | | margin | |

**Not in this submission, by this plan:** A10's tracker half and A14 (October), and the blind
screening review's phase 2 and 3 (its sealed phase 1 is on branch `review/screening-2026-09-25`;
lane A applies only its low-risk points, the task codes above).

## The schedule (as planned Thu 24; superseded by the table above)

Times are IST. "Lane A" is Nilay's assistant session; Nilay's own minutes are listed separately.

### Thu 24

| # | who | what | done when |
|---|---|---|---|
| K1 | Krishna | TASK-C10 part 3's A9 items and decision 8 into the report, manual and `SUBMISSION-TEXT.md`: stale claims 1 to 3 above. Keep "5.44 FPS" until Fri 15:00 | **done**: #40 merged Thu 22:10 |
| K2 | Krishna | TASK-C10 step 4b: 3 screenshots of the real executable (source run labelled if the build fails), into `docs/submission/prototype/` | **done**: #41 merged Thu 22:10, built from `082c224` |
| A1 | lane A | A10 split in two. **Speed PR** (S1 to S3, 32.98 FPS on the tuning video) with its report set, open by 22:00. The tracker half (L1, L2, V) is not on the 30 Sept path: on the grid, V alone breaks salt and pepper (8.22 -> 31.42 px) and L2 alone takes the worst case's loss from 13.5% to 96.17%, so it needs more work, in October | **done**: #39 merged Thu 12:05 |
| A2 | lane A | the video's shot list, storyboard and facts-file skeleton, in `sih-2026/video/` | Nilay approves, 10 min |
| N1 | Nilay, 15 min | log in to the portal; confirm Mastaadmi6 and PS 26169; paste the Technology Bucket options to lane A; **Save as Draft** with draft 2's title A, abstract and description, so a draft exists whatever happens | draft saved |
| N2 | Nilay, 10 min | three decisions: title, the AI-assistance line, video narration | **answered 11:05**, below |

### Fri 25

| # | who | what | done when |
|---|---|---|---|
| N3 | Nilay, 2 min | Team ID to Krishna | **done Thu 23:00: Team ID 163605** (slide 1; `check_freeze.py` needs it as a not-a-measurement row) |
| A3 | lane A + Nilay's merge | A10 speed PR merged on `RESULT: PASS`; its number into TASK-C10 part 3; message Krishna with the hash | **done Thu 12:10** (`12fa0ba`): Krishna can take K3's A10 item today |
| K3 | Krishna | slide 1 Team ID; slide 2's arrow to like-for-like **42.5% -> 89.2%**; best screenshot on slide 3; the A10 number into slide 4, abstract, description and report | **done Thu** (#42 merged 22:30) **except the Team ID**, which waits on N3; the manual's section 5 also merged (#43) |
| A8 | lane A (cloud agent, from Thu 23:30) | **a blind screener-style review** of deck draft 3 and the portal text against SIH's 9 idea-stage criteria, then a ranked fix list, on branch `review/screening-2026-09-25` | fix list to Krishna by Fri 12:00 |
| A9 | lane A (this session; the cloud run was stopped) | **TASK-A15**: the learned scorer selectable in the loop through a scenario field, classical stays the default, no published number moves. The statement's expected solution says "AI-assisted", and slide 4 now says "A/B only" | **done Fri 00:05: #46 merged `8a49647`** (CI RESULT: PASS 15 checks; 2 CodeRabbit points fixed); Krishna's three sentences are in TASK-C10 part 3 |
| A10 | lane A | **the AI selector in the app window**: the GUI calls `make_detector`, a Detector: classical / learned control, a notice for the 21.7 s one-off training; exe rebuilt | **done Fri 00:05: #48 merged `a6117a9`** (CI RESULT: PASS 15 checks; 3 CodeRabbit points fixed; GUI tests 10 of 10). Exe rebuilt from `a6117a9` (57,567,335 bytes); dry run: learned 7.284 px in the window. Take D added to the shot list |
| A4 | lane A | rebuild the executable from main after A3; dry-run every shot on it | **done Thu 12:08**: `_main/packaging/dist/BeaconBench.exe`, dry run clean |
| N4 | Nilay, 45 min, 18:00 to 19:00 | **recording session.** Nilay operates the application himself from the shot list and presses Record (Xbox Game Bar, window capture, so no desktop or tool leaks in). Lane A checks each take's frames on the file before the next | every shot has one clean take |

### Sat 26, deck freeze

| # | who | what | done when |
|---|---|---|---|
| K4 | Krishna | **Sat 18:00 rehearsal, Mon 15:00 final: the freeze pass** (TASK-C10 part 2), with the freeze table and `check_freeze.py` already on main (#44, Thu). First apply A8's fixes and, if A9 merged, its slide 4 row and abstract sentence (lane A sends the exact text); add Team ID 163605 as a not-a-measurement row: every number traced at the freeze commit into the freeze table; PDF exported; 6 slides; headings unchanged; at most 150 words a slide; under 10 MB; character counts measured; text blocks ASCII only | rehearsal merged Sat 18:00; **final merged Mon 15:00**, then PDF, 3 blocks and freeze table to Nilay |
| A5 | lane A | silent cut of the video: real footage, sticker captions, no voice yet; every number checked by key against K4's freeze table; the narration script sized against the Sarvam voice's slowest measured rate | cut and script ready by 20:00 |
| N5 | Nilay, 20 min | merge K4; approve the silent cut's look and timing, and the narration script | by 21:00 |

### Sun 27 (RAAM and IBM Bob day)

| # | who | what | done when |
|---|---|---|---|
| N6 | Nilay, 30 min | paste the frozen title, abstract and description into the portal, upload the PDF, pick the bucket, **Save as Draft**, screenshot each field | screenshots sent to lane A |
| A6 | lane A | check the screenshots against the frozen files: character counts, no text lost at a paste, the PDF's page count | a list of errors, or "clean" |
| K5 | Krishna | the 2-minute skim test: read the frozen PDF cold, as a screener with 500 decks. Report errors and anything unclear; rewrite nothing | list by 20:00 |
| A7 | lane A | final video: Sarvam narration, one beat first for Nilay's yes on voice and pace (5 min of his), then the rest laid per screen; frames sampled at the start, middle, end and every cut; duration, resolution and rate read back with `ffprobe` | file ready |

### Mon 28, submit

| # | who | what | done when |
|---|---|---|---|
| K6 | Krishna | carry lane A's merges up to 10:00 into the deck and text, then the final freeze by 15:00; after 15:00 fixes from A6 or K5 only | final freeze 15:00 |
| N7 | Nilay, 15 min | upload the video to YouTube as **unlisted**; open the link in a logged-out window and play it through; paste it into the portal | plays logged out |
| N8 | Nilay, 15 min | the gate below, then **SUBMIT**; save the confirmation page as PDF into `sih-2026/submitted/` | **by 20:00** |

### Tue 29 and Wed 30

Margin. Nothing enters the BeaconBench submission. See the second idea, below.

---

## The submit gate (N8). Every line true, or do not press Submit

- [ ] PDF: 6 slides, the template's headings unchanged, under 10 MB, opened and read on a
      second device.
- [ ] Slide 1's Team ID matches the portal's.
- [ ] Every number in the PDF, the three text blocks and the video matches K4's freeze table
      by key; none is from an earlier draft.
- [ ] Title at most 100, abstract at most 10,000, description at most 50,000 characters, as
      pasted (read back from A6's screenshots), ASCII only.
- [ ] Technology Bucket chosen.
- [ ] Video: unlisted, plays logged out, about 3 minutes (Nilay, Sat 26; the annexure suggests
      3 to 5), real screen footage only, every
      on-screen number in its facts file.
- [ ] K5's skim list is empty or every item is fixed.

**If the video is not ready by Mon 18:00, submit without it.** It is an optional field, and it
never delays the required ones.

---

## Fallbacks

| if | then |
|---|---|
| the A10 speed PR has not merged by Fri 15:00 | the deck keeps "5.44 FPS in an independent audit; fix in progress", as slide 4 already frames its other weaknesses. The freeze does not wait |
| Krishna is unavailable for the freeze | draft 2's PDF and text already exist; the lane A session does K4 on the same checks, as a one-off exception to the lane rule, and says so in the PR |
| the portal is down on Mon 28 | submit Tue 29 from the saved draft; Wed 30 is the last margin |
| Nilay cannot record on Fri | record Sat morning; the silent cut moves to Sat 21:00 and approval to Sun |

---

## A second idea on another PS, only through this gate

Up to two problem statements are allowed per team. A second idea starts **only when every line
is true**: BeaconBench is submitted, not saved as a draft, with its confirmation saved; its
video link plays logged out; K5's list is closed. The earliest that can happen is Mon 28
evening, which leaves Tue 29 and Wed 30: about 12 hours for a deck and text only, which is all
the idea stage asks. The candidates are the four kept from the 31 Aug selection (26228, 26166,
26103, 26147; research in `sih-2026/final/`). Before any work: confirm on the portal that the
second slot is open to this team. Krishna joins only after the gate; lane A engineering pauses
for those two days.

---

## After 30 September

Lane A resumes TASK-A10's tracker half, then A14, A12, A15 and A13 (research), toward the
7 November shortlist and the December finale. Shivam resumes TASK-B6 parts 2 to 4 from Sun 27.
