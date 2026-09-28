# The board

**Before this file, read [SUBMISSION-CHECKLIST.md](SUBMISSION-CHECKLIST.md).** This board
tracks engineering and every task on it is merged or in review. The 30 September cutoff is
a portal form, not a build, and the checklist tracks that instead.

One task at a time, in order, per lane. Each task file states its goal, its definition of
done, and the exact evidence its pull request must carry. To start any of them, the whole
prompt is:

> `Do TASK-B1`

`CLAUDE.md` (Claude Code) or `AGENTS.md` (Codex and others) tells the assistant what to do
with that. They are the same file. Nothing else is needed, and it does not matter which tool
each person uses.

## Status

**Nilay updates this column when he merges. Do not edit it in your pull request.** Two open
pull requests both editing this one table collide, and resolving that conflict is pure
friction for work that is already done. `TASKS.md` is lane A's file; `verify.py` will flag it
if you touch it.

### Lane B, owner: BitGitBot. Directories: `gui/`, `packaging/`

ISRO band: Functional Verification, 20% of the total. The GUI is named in it explicitly.

| task | what | blocked by | status |
|---|---|---|---|
| [TASK-B1](tasks/TASK-B1.md) | a window opens and shows the beacon being tracked, with a live FPS number | nothing | **DONE** #12 |
| [TASK-B2](tasks/TASK-B2.md) | full live statistics panel and detection overlay | B1 | **DONE** #12 |
| [TASK-B3](tasks/TASK-B3.md) | parameter controls, scenario picker, start/pause/reset | B2, and reads better after C1 | **DONE** #12 |
| [TASK-B4](tasks/TASK-B4.md) | one-file standalone executable via PyInstaller | B3 | **DONE** #12, 30.75 MB, starts in 5.33 s |
| [TASK-B5](tasks/TASK-B5.md) | display cadence, `.mp4` in the GUI, bundled decoder, numeric CSV export. Loaded row measured by lane A on a different machine (i7-1360P) and **not a two-party call**: Google Meet in Chrome, camera on, one participant, 29.96 display / 74.58 processing FPS against a 30.02 / 77.93 no-call control | nothing | **DONE** #16 |
| [TASK-B6](tasks/TASK-B6.md) | real prototype screenshots and a demo recording for the deck, then the GUI uses core's `make_detector`, exposes scenario files, square targets and the optional motions, and the executable is re-measured on a 2000 x 2000 video. **While Shivam is away (until Sun 27 Sept): part 1 (screenshots, recording notes) moves to lane C, TASK-C10 chain step 4b, because the deck freezes Sat 26; parts 2 to 4 wait for him** | B5; parts 2 to 4 need A8 to A14 | part 1: lane C; rest QUEUED for Shivam |
| [TASK-B7](tasks/TASK-B7.md) | the final executable where a judge would run it: review the live readouts (#57), version information in the exe, the release run on a second laptop (SmartScreen, scenarios 0, 5, 11 and an .mp4); handshake on #58 | B6 | QUEUED |

### Lane C, owner: El3ctricDuD3. Directories: `reporting/`, `docs/`

ISRO band: Technical Evaluation, 20% of the total, plus the performance log, which is a
mandatory deliverable in its own right.

**Round 1 complete. Round 2 opened 2026-09-21** after re-reading the annexure against the
merged code: see [GAPS-AGAINST-THE-RUBRIC.md](GAPS-AGAINST-THE-RUBRIC.md). Standing
constraint: the technical report renders at **15 pages against a 10 to 15 limit**, so it is
at the ceiling and anything added needs something cut.

| task | what | blocked by | status |
|---|---|---|---|
| [TASK-C1](tasks/TASK-C1.md) | performance log emitting every field ISRO names, plus a readable summary | nothing | **DONE** #2 |
| [TASK-C2](tasks/TASK-C2.md) | technical report skeleton: all 8 ISRO sections, every number traced to a source file | C1 | **DONE** #3 |
| [TASK-C3](tasks/TASK-C3.md) | technical report complete, 10 to 15 pages | C2 | **DONE** #4, 14 pages |
| [TASK-C4](tasks/TASK-C4.md) | user manual, all seven sections | C2, B3 | **DONE** #5 and #14 |
| [TASK-C5](tasks/TASK-C5.md) | correct the acquisition section: the 169 timeouts were a defect, and the old median/p90/p95 were computed over acquired runs only | A1 merged | **DONE** #9 |
| [TASK-C6](tasks/TASK-C6.md) | put the wide-field result (89.2% within 2 s) into the report, and write up the sky-fraction sweep as method | A4 merged | **DONE** #10 |
| [TASK-C7](tasks/TASK-C7.md) | scintillation and multi-target identity into the report, caveats intact | A2, A3 merged | **DONE** #13, report now **15 pages, at the ceiling** |
| [TASK-C8](tasks/TASK-C8.md) | **per-frame centroiding log + BP-2 centroid export + RMSE.** "Log of Centroiding error" is a named criterion in bands worth **60%** and we emit summaries only | nothing | **DONE** #15, truth and error columns absent on a supplied video, not zero |
| [TASK-C9](tasks/TASK-C9.md) | report and manual after the round-2 gaps close | A6, A7, B5 | **DONE** #18 and #23. Part 2 caught two wrong claims in lane A's own brief by re-running them |
| [TASK-C10](tasks/TASK-C10.md) | the claims the audit disproved in the report and manual, then **the submission deck and portal text**: at most 150 words a slide, three innovations with a number each, an honest answer on encryption. **Freeze Sat 26 Sept** | part 1 partly on A8, A9 | **IN PROGRESS**: part 1 and part 3 through A10 merged (#40, #42, #43), screenshots #41, freeze table and `check_freeze.py` #44; **freeze Sat 26** |
| [TASK-C11](tasks/TASK-C11.md) | the re-measured video speed and the AI's held-out accuracy into the deck, text and report; A14 into them if it merges; a cold read before the freeze; handshake on #59 | C10 | QUEUED |

### Lane A, owner: Nilay. Directories: `core/`, `baseline/`

ISRO bands: Benchmark Performance 1 and 2, 60% of the total, the largest share on the board.

**Unfrozen 2026-09-19.** These were held until the 7 November shortlist on the reasoning
that nothing built before then changes whether the team is shortlisted. That reasoning was
correct and has been overruled deliberately: the decision is to build to the best possible
state now, because the quality of the work is the differentiator against other teams, and
because December is short if the shortlist lands.

| task | what | blocked by | status |
|---|---|---|---|
| [TASK-A1](tasks/TASK-A1.md) | full-screen acquisition: 29.8% -> **49.4%** within 2 s, and the 34% timeout tail was a defect and is now 0% | nothing | **DONE** #6 |
| [TASK-A2](tasks/TASK-A2.md) | atmospheric physics. Reframed: turbulence is **sub-pixel in angle** at this sensor, so the effect modelled is scintillation, not blur | nothing | **DONE** #7 |
| [TASK-A3](tasks/TASK-A3.md) | multi-target identity: stock tracker spent **46.26% of locked frames on the wrong target**, opt-in identity detector takes it to **0.00%** | nothing | **DONE** #11 |
| [TASK-A4](tasks/TASK-A4.md) | wide-field search then handover: **89.2% within 2 s, median 0.167 s**, and the sky-fraction unknown proved irrelevant | A1 | **DONE** #8 |
| [TASK-A5](tasks/TASK-A5.md) | **read an actual .mp4.** `ArrayFrameSource` takes arrays we generated; the 30% band has never been run against a real video file | nothing | **DONE** #17. 0.363 px through H.264 at crf 18 against 0.362 on arrays, and **20.1 px at crf 28**. Fixed a detector defect that returned `None` on any frame larger than 640x480 |
| [TASK-A6](tasks/TASK-A6.md) | load a scenario from a file. BP-1 says "each team will be given few scenarios"; ours are hardcoded | nothing | **DONE** #21. The eleven live in `scenarios/` as data; a hand-written file found a boundary at **263.79 px** with 2% impulse noise in rain |
| [TASK-A7](tasks/TASK-A7.md) | square target shape (the annexure's default) plus spiral and sinusoidal motion | A6 | **DONE** #22. Found a **3.24 px** centroid bias on a 20 px square: `argmax` on a flat top is a corner. Square measured flux-matched, not just equal-peak |

**Round 3 opened 2026-09-23.** Run order, calendar and the brief-update protocol that keeps
lanes B and C busy are in [tasks/ROUND-3-PLAN.md](tasks/ROUND-3-PLAN.md); the whole prompt is
`Do TASK-A8`. It opened after an independent audit scored main 62.2 of 100 and main plus
PR #16 68.8 (`docs/submission/JUDGE-REPORT.md`). The decision is to fix everything now and
keep improving after, rather than publish the weaknesses and stop. Two of the audit's findings
were crashes introduced by TASK-A7, which is why A8 is first.

| task | what | blocked by | status |
|---|---|---|---|
| [TASK-A8](tasks/TASK-A8.md) | the two crashes A7 introduced, each with a success-path test; `make_detector(sc)`; a 14th check that runs every documented command; README and GAPS drift. Step 0 gives TASK-C10 a chain | nothing | **DONE** #25 |
| [TASK-A11](tasks/TASK-A11.md) | platform motion as the annexure defines it: relabel the 20 px wobble, then linear at up to 20 px/frame (the mandatory default), measured and improved | A8 | **DONE** #26 |
| [TASK-A9](tasks/TASK-A9.md) | random motion in clear air at default settings: 0 of 20 seeds (#27), four pre-registered hypotheses all refuted, then a post-hoc fix (`REINIT_TOL_PX` 4 -> 12) reported once on held-out seeds: **10 of 10**. Jitter 20 px/frame gets worse, 11.04 -> 14.06 px | A8 | **DONE** #27, #38 |
| [TASK-A10](tasks/TASK-A10.md) | supplied video at 2000 x 2000: 5.44 FPS to at least 20, no lock sustained by noise, velocity initialised from detections | A8 | **speed DONE** #39 `b293694`: 2000 x 2000 video 5.29 -> 39.94 FPS end to end, 39.00 median on 5 held-out videos, tracking unchanged. **Tracker half IN PROGRESS** (`lane-a/a10-tracker`, October): its first fixes failed the grid guards |
| [TASK-A14](tasks/TASK-A14.md) | the annexure's default scenario inside the application: 2000 x 2000 screen, camera at centre, random initial target, search then handover in `run()` | A10 | QUEUED |
| [TASK-A12](tasks/TASK-A12.md) | low light, jitter 20, impulse noise: noise from the unclipped half of a dark frame, a 3 x 3 median twice under impulses, jitter in the process noise, each tested alone first | A9 | QUEUED |
| [TASK-A13](tasks/TASK-A13.md) | a coded beacon the terminal verifies before handover: authentication of the pointing target, never called encryption | research | **BLOCKED on research** |
| [TASK-A15](tasks/TASK-A15.md) | the learned scorer inside the shipped loop as an opt-in through `make_detector`, A/B rerun on the final tracker | A12 | **opt-in DONE** #46 `8a49647` (`run.detector: learned`; A/B rerun identical, classical 9, learned 10 of 12); the rerun on the final tracker waits for A12 |

Acquisition across the three lane A stages: **29.8% -> 49.4% -> 89.2%** within ISRO's 2
second target, median **3.750 s -> 2.033 s -> 0.167 s**. It is not 100%; roughly one spawn in
nine still misses, and every artefact says so.

## The only two places the lanes touch each other

Neither is a file conflict. The directories never overlap, and `verify.py` fails any branch
that strays outside its own.

1. **TASK-B3 writes the performance log that TASK-C1 defines.** RESOLVED: #12 imports
   `reporting.performance_log` directly rather than inventing a second format, which is what
   this touchpoint existed to prevent.
2. **TASK-C4 documents the GUI that TASK-B3 builds.** Now live: the GUI landed in #12, so
   C4's remaining section is unblocked and should be written against `gui/` as merged, not
   as planned.

## Why the order is what it is

B1 before everything else in lane B because a window that opens is the thing every later
task attaches to, and because a merged small change beats an unmerged large one.

C1 before everything else in lane C because the report reads its numbers out of the log. A
report written before the log emits ISRO's named fields would be written from the wrong
source and then rewritten.

C4 waits on B3 because you cannot document a GUI that does not exist yet. Write the rest of
the manual first and leave the GUI section last; the task file says so.

## Handing a task over mid-flight

If a task is half done and someone else picks it up, the branch and its pull request are the
handover. The PR description says which protocol step it stopped at. The next person reads
that and continues. Nobody starts a second branch for the same task.
