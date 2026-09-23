# Round 3: lane A's build plan, and how lanes B and C are kept busy while it runs

Written 2026-09-23. **To run it, the whole prompt is `Do TASK-A8`.** Each lane A task file
ends by pointing at the next one, so the round runs as one chain (`CLAUDE.md` step 8) until a
task is blocked on research or on a decision only Nilay can make.

## Why there is a round 3

An independent audit on 2026-09-23 scored main at **62.2 of 100** and main plus PR #16 at
**68.8** (`docs/submission/JUDGE-REPORT.md`). Six of its twelve findings were re-run and
reproduced before this plan was written; two of those were crashes that TASK-A7 introduced.
The decision is **fix everything now, and keep improving after**, not to publish the
weaknesses and stop. The internal hackathon judges separately asked where the unique
innovation is and what the encryption aspect is; TASK-A13 is lane A's answer to the second.

Two things were found while writing this plan, by reading rather than assuming:

1. **The annexure's default scenario is not one we run.** Its parameter table says screen
   2000 x 2000 px, initial camera position at the centre, initial target location **random**
   by default. All eleven of our scenarios start the beacon inside the field of view, so the
   application never has to search. The full-screen results (29.8%, 49.4%, 89.2%) live in
   study scripts only. That is a conformance gap in the band ISRO scores on supplied
   scenarios, so the task that closes it, **A14, moves up to fifth**.
2. **The random walk generator may be half of the random-motion failure.** It clamps the
   beacon's position at +/-1.6 x +/-1.1 deg but leaves its velocity alone, so over a
   600-frame run the beacon sits **pinned at the clamp for 317 frames** and stops dead
   whenever it arrives there. Its speed is median 1.49 deg/s, p95 4.30, and faster than the
   5 deg/s slew cap on 18 of 599 frames. A9 tests that against the tracker hypotheses; it
   does not assume either one.

## Order, and why this order

| # | task | size | lands by | why here |
|---|---|---|---|---|
| 1 | [TASK-A8](TASK-A8.md) crashes, one detector decision, every command smoke-tested | 1.5 h | Thu 24 | two commands crash today; unblocks lane B step 3 and lane C part 1 |
| 2 | [TASK-A11](TASK-A11.md) platform motion as the annexure defines it | 0.5 day | Thu 24 | a published claim is false today and is on the submission's slide 4 |
| 3 | [TASK-A9](TASK-A9.md) random motion, a mandatory motion that fails at default | 1 to 2 days | measurement Fri 25, fix Sun 27 | one of the four mandatory motions fails in clear air |
| 4 | [TASK-A10](TASK-A10.md) supplied video at full screen, and false locks | 1 day | Tue 29 | Benchmark Performance-2 is 30%; 5.44 FPS at 2000 x 2000 |
| 5 | [TASK-A14](TASK-A14.md) the annexure's default scenario inside the application | 2 days | Oct | the default in the parameter table, and nothing in the app exercises pointing |
| 6 | [TASK-A12](TASK-A12.md) low light, jitter 20, impulse noise | 1 to 2 days | Oct | fails across motions; needs A9's tracker settled first |
| 7 | [TASK-A13](TASK-A13.md) a coded beacon the terminal verifies | 2 days | after research | the honest, built answer to "what is the encryption aspect" |
| 8 | [TASK-A15](TASK-A15.md) the learned scorer inside the shipped loop | 1 day | Oct | the PS title says "AI-based" and the shipped loop has no AI in it |
| 9 | re-audit | 1 h | after 8 | the same sealed procedure, to measure what round 3 bought |

**The calendar it has to fit.** Nebula presentation Fri 25 Sept, RAAM deck Sun 27 Sept, SIH
submission freeze Sat 26 Sept (lane C freezes the deck on whatever is merged by then), hard
cutoff Wed 30 Sept. **Honest expectation: A8, A11 and A9's measurement land before the
freeze; the rest land after submission and before the December finale.** Anything not landed
by the freeze is stated on slide 4 as it measures today, with its task number.

## Rules every lane A task in this round follows

- **Measure first, and commit the measurement before changing anything.** Each task's first
  pull request, or first commit, is the failure reproduced in a committed file, so that lane
  C can quote it and the fix has a before to be compared with.
- **State the hypotheses and the acceptance test before tuning** (`research-integrity`).
  Tune on one set of seeds, report on a different set, and say which is which.
- **A change that moves a published number re-baselines in the same PR,** with
  `python verify.py --update-baseline` and a before-and-after table of every value that
  moved. Never re-baseline to silence a failure.
- **Relabel honestly, then keep improving.** Where something is worse than claimed, the
  correction lands first; the improvement lands beside it, and the record keeps both numbers.
- **Every documented command runs.** From A8 on, `verify.py` runs each command the README and
  manual document, briefly, and fails if any of them crashes. Two of the audit's findings
  were commands that crashed with no test to notice.

## Keeping lanes B and C busy: the brief-update protocol

This is the part that decides how long Shivam's and Krishna's sessions can run. Their briefs
chain on `TASKS.md`: a step is unblocked when the lane A task it names shows **DONE** there.
So the protocol is short and must be followed **in the same session as the merge, before
starting the next task**:

1. **Mark the task DONE on `TASKS.md` immediately after merging it.** That alone unblocks
   whatever their chains are waiting on.
2. **Write what changed into their briefs.** If the task changed an interface lane B uses,
   add the exact name, signature and one usage line to `TASK-B6.md`. If it moved a number
   lane C quotes, append a before-and-after table to `TASK-C10.md` part 3, so their update is
   mechanical rather than interpretive.
3. **If one of their PRs now needs a rebase or a change,** comment on that PR with the exact
   command.

**At the end of the round**, write the long-session briefs first, so lanes B and C have a full session of work while the re-audit runs, then run the re-audit and append its findings to both:

- **TASK-B7** for Shivam: a parameter-table screen that maps every annexure row to a GUI
  control and shows which are supported; a one-action path from "here is ISRO's scenario file
  or video" to "here is the performance log"; the rebuilt executable smoke-tested on a clean
  machine at 2000 x 2000; and a rehearsal checklist for the 10 to 15 minute Functional
  Verification demonstration.
- **TASK-C11** for Krishna: the report and manual moved to the final numbers; a timed
  demonstration script for Functional Verification mapped to what that band scores; a
  question-and-answer document built from the audit's findings and the internal judges'
  three questions; the performance log generated for every scenario and committed.

Both are written as chains, with the steps that depend on nothing placed first, so a session
can run for hours before it has to stop.

**Right at the start of the round**, before A8: add a `Chain` section to `TASK-C10.md`
(part 2, then part 1, then part 3 as lane A lands), so Krishna's session runs as long as
Shivam's already can.

## When the round stops

When every remaining lane A task is blocked on research or on a decision, report: what
merged, what each merge unblocked for lanes B and C, what is blocked and on what, and the
re-audit's score against 62.2 and 68.8 if it ran.
