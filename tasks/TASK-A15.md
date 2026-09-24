# TASK-A15: the learned scorer inside the shipped loop, as an opt-in

> **Status 2026-09-25 00:00: item 1 and item 3's field DONE, #46 (`8a49647`).** The scenario field
> is `run.detector` (`classical`, the default, or `learned`), optional in format version 2, and
> `make_detector` refuses any other name. The A/B rerun on this branch was identical to
> `baseline/ai_scorer_results.json` in every deterministic field of all 12 scenarios (classical
> 9 of 12, learned 10 of 12), so the default stays classical. Also fixed: `AIDetector` bounded
> its windows by the 640 x 480 constants and returned `None` on a 2000 x 2000 frame. The scorer
> trains once per process, 21.7 s. **Open:** item 2, the A/B on the round's final tracker, after
> A12; the GUI selector, which lane A is building now (checklist row A10).

Lane A. Round 3, task 8 of 8. About one day.

## The gap

The problem statement is titled "AI-Based Virtual Camera Tracking". The annexure says "AI
methods (if used)", so AI is optional, and the shipped loop is honest to run without it. But
today it has none at all: `run()`, `trace()`, the GUI and the video path all use the
classical detector. The learned spot scorer exists only inside `core/ai_scorer.py`'s own A/B,
where it converts 1 of 11 scenarios, leaves 8 unchanged, and on the compound worst case
lowers error only by declining to lock, at 94.7% target loss.

## Definition of done

1. `make_detector(sc)` (from A8) chooses between the classical detector and the learned
   scorer, from a scenario field named in the file format. **Default stays classical** unless
   the A/B, rerun after A9, A10 and A12 have changed the tracker, shows the learned scorer
   winning across the grid rather than on one scenario.
2. The A/B is rerun against the round's final tracker and published whatever it shows,
   including abstention, with target loss beside every error.
3. The words "AI-based" are used in the report, manual and deck only for what the shipped
   loop actually does, and that sentence names the scenario field that turns it on.

## Then, in the same session

1. Mark TASK-A15 **DONE**.
2. Add the scenario field and a GUI toggle to the lane B brief, and the rerun A/B table to the
   lane C brief.

## Chain

This is the last task. Go back to `tasks/ROUND-3-PLAN.md` and do its closing steps in this
order: write the long-session briefs `TASK-B7` and `TASK-C11` first, so lanes B and C have a
full session of work while the re-audit runs; then the re-audit; then append its findings to
those two briefs.
