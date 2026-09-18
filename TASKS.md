# The board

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
| [TASK-B1](tasks/TASK-B1.md) | a window opens and shows the beacon being tracked, with a live FPS number | nothing | TODO |
| [TASK-B2](tasks/TASK-B2.md) | full live statistics panel and detection overlay | B1 | TODO |
| [TASK-B3](tasks/TASK-B3.md) | parameter controls, scenario picker, start/pause/reset | B2, and reads better after C1 | TODO |
| [TASK-B4](tasks/TASK-B4.md) | one-file standalone executable via PyInstaller | B3 | TODO |

### Lane C, owner: El3ctricDuD3. Directories: `reporting/`, `docs/`

ISRO band: Technical Evaluation, 20% of the total, plus the performance log, which is a
mandatory deliverable in its own right.

| task | what | blocked by | status |
|---|---|---|---|
| [TASK-C1](tasks/TASK-C1.md) | performance log emitting every field ISRO names, plus a readable summary | nothing | **DONE** #2 |
| [TASK-C2](tasks/TASK-C2.md) | technical report skeleton: all 8 ISRO sections, every number traced to a source file | C1 | **DONE** #3 |
| [TASK-C3](tasks/TASK-C3.md) | technical report complete, 10 to 15 pages | C2 | **NEXT** |
| [TASK-C4](tasks/TASK-C4.md) | user manual, including the GUI description | C2, B3 | TODO |

### Lane A, owner: Nilay. Directory: `core/`

ISRO bands: Benchmark Performance 1 and 2, 60% of the total. **Deliberately not started
before 7 November**, when the shortlist result is known. Listed so the other lanes can see
what is coming and not duplicate it.

| task | what | status |
|---|---|---|
| TASK-A1 | wide-FOV acquisition mode and the 10 deg/s sweep, then republish the acquisition CDF | AFTER 7 NOV |
| TASK-A2 | wire the validated `turbulence.py` into the scenario table and re-emit the 11 rows | AFTER 7 NOV |
| TASK-A3 | multi-target support. The annexure says "one or more moving targets" and its functional objective says "identifies"; neither is implemented | AFTER 7 NOV |

## The only two places the lanes touch each other

Neither is a file conflict. The directories never overlap, and `verify.py` fails any branch
that strays outside its own.

1. **TASK-B3 writes the performance log that TASK-C1 defines.** If C1 has not merged by the
   time B3 starts, B3 calls the existing behaviour and leaves a one-line comment naming the
   function it will switch to. C1 is lane C's first task and B3 is lane B's third, so in
   practice C1 lands first. Neither lane waits on the other.
2. **TASK-C4 documents the GUI that TASK-B3 builds.** C4 writes everything except the GUI
   section first, so lane C is never blocked; only that one section waits.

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
