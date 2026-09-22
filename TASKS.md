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
| [TASK-B5](tasks/TASK-B5.md) | **two parts.** Part 1, display frame rate for the live demo, 12.90 to 21.17 depending on load, unblocked now. Part 2, open an `.mp4` in the GUI and bundle the decoder into the offline executable, needs A5 | part 2 needs A5 | **NEXT** |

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
| [TASK-C9](tasks/TASK-C9.md) | report and manual after the round-2 gaps close. **Part 1 DONE** #18: BP-2 number replaced by the `.mp4` round trip, dependency claim corrected, `--video FILE` added, and a `trace()` drift caught that would have put wrong timestamps on every row of a non-30-fps log. **Part 2** is the page budget plus items 4 to 6 | part 2 needs A6, A7, B5 | **PART 2 NEXT** |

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

**Lane A is complete.** A1 to A7 are all merged. Everything still open belongs to lane B
(TASK-B5, both parts) or lane C (TASK-C9 part 2, which needs B5).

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
