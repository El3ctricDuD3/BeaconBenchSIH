# TASK-A8: the two crashes A7 introduced, one detector decision, every command run

Lane A. Round 3, task 1 of 8 (`tasks/ROUND-3-PLAN.md`). About 1.5 hours. **First, because
two documented commands crash today and two other lanes are waiting on this.**

Branch: `lane-a/a8-crashes-and-seam` (an empty local branch of that name already exists at
`db53291`; reuse it or recreate it from `main`).

## Step 0, before anything else: give Krishna's brief a chain

`TASK-C10.md` has no `Chain` section, so Krishna's session stops after one part. Add one:
part 2 (the submission, freeze Saturday 26 September) first, then part 1, then part 3 as lane
A marks tasks DONE, with the same unblock rule and stop condition as `TASK-B6.md`. Push it
to `main` before starting A8, so it reaches him even if A8 runs long. About 10 minutes.

## What is broken, each reproduced on 2026-09-23 before this was written

| # | defect | reproduced with | cause |
|---|---|---|---|
| 1 | `python -m core.scenario_io --run <file>` crashes: `NameError: name 'is_optional_motion' is not defined` (`core/scenario_io.py` near line 355) | `python -m core.scenario_io --run scenarios/baseline-clear-circular.json` | a splice in #22 that rewrote the trajectory table deleted the function sitting between the two anchors; the only CLI test fails at `load()` before reaching it |
| 2 | `python ai_scorer.py` completes the classical arm, then `TypeError: main.<locals>.<lambda>() got an unexpected keyword argument 'flat_top'` | `cd core && python ai_scorer.py` | the script swaps in the learned detector by monkeypatching `fs.Detector` with a lambda; #22 made `run()` call `Detector(flat_top=...)` |
| 3 | square targets are detected with the plateau-aware detector in `run()` and the plain one in `reporting/performance_log.py` (`trace()`) and `gui/session.py`. 20 px square: `trace()` 1.79 to 1.89 px, `run()` 0.03 to 0.11 px | audit finding 11 | the decision "which detector for this scenario" is written in three places |
| 4 | README says `gui/`, `packaging/`, `reporting/`, `docs/` are "Empty, yours to fill" (lines 46 to 49), quotes the retracted "30% within 2 s, median 2.37 s" (line 88), and calls the performance log incomplete (line 130); `GAPS-AGAINST-THE-RUBRIC.md` never marks gaps 3 to 5 closed | read | nobody's check covers documentation that describes the repository |

**The root cause of 1 and 2 is the same, and it is the thing to fix, not just the two
symptoms: no test runs the commands the documentation tells people to run.**

## Definition of done

1. **`make_detector(sc)` in `core/fsoc_spike.py`**, the single place that decides which
   detector a scenario gets. `run()` uses it. Signature: `make_detector(sc) -> Detector`.
   A15 will extend it; keep it one function.
2. **Crash 1 fixed** by testing `sc.motion in OPTIONAL_MOTIONS` directly, and a test that
   runs `python -m core.scenario_io --run scenarios/baseline-clear-circular.json` in a
   subprocess and requires exit 0 and the result lines. It must fail against today's code.
3. **Crash 2 fixed** without a monkeypatch that has to track `Detector`'s signature:
   `ai_scorer.py` builds its learned detector through a supported path (a subclass, or a
   parameter `make_detector` accepts). Add a `--quick` mode (two scenarios, short runs) and
   a test that runs it. **Then run the full A/B and publish exactly what it prints.** If it
   differs from `baseline/ai_scorer_results.json` or from "7 of 11 to 8 of 11", say so, say
   why, and update the file in the same PR.
4. **A 14th check in `verify.py`: every documented command runs.** A list of the commands
   the README and user manual document, each run briefly (quick flags where a command is
   slow), failing on a non-zero exit or a traceback. Beside it, a test that finds every
   `python ...` command in `README.md` and `docs/user-manual.md` and fails if one is missing
   from the list, so a newly documented command cannot escape the check. Commands that need
   `av` are skipped with a printed reason when it is absent, never silently. Keep the whole
   check under 90 seconds.
5. **README, GAPS and the operating files brought up to date:** the directory table, the
   acquisition row (29.8% / 49.4% / 89.2%, median 3.750 s, 2.033 s, 0.167 s), the
   performance-log line, and gaps 3 to 5 marked closed with their PR numbers. `CLAUDE.md` and
   `AGENTS.md` still tell every assistant that full-screen acquisition reaches 2 s in "30% of
   500 random spawns", the pre-fix figure; correct it in both, byte for byte, keeping the
   instruction never to soften the failure boundary.

## Verification checks the PR must show

- `python verify.py --lane a`: `RESULT: PASS (all 14 checks)`, no measured value moved.
- Both new crash tests shown failing against `main` before the fix.
- The full `ai_scorer.py` output, pasted, whatever it says.
- The list of documented commands the new check found, and each one's runtime.

## Then, in the same session (the brief-update protocol)

1. Mark TASK-A8 **DONE** on `TASKS.md`. That unblocks lane B's `TASK-B6` step 3 and lane C's
   `TASK-C10` part 1 rows 3 and 4.
2. Add to `TASK-B6.md` part 2 and `TASK-C10.md` part 1: the exact signature and one usage line
   for `make_detector`.
3. Add to `TASK-C10.md` part 1 row 3: the A/B figures the rerun printed, verbatim.

## Chain

Next: `tasks/TASK-A11.md`.
