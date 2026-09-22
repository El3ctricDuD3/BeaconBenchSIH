# What is left, and who has it

Written 2026-09-22. **Eight days to the hard cutoff, 30 September 2026.** No requests are
entertained after it.

Read this before `TASKS.md`. The board tracks engineering; this tracks submission, and the
two are not the same thing. **Every engineering task on the board is merged or in review.
Nothing on the critical path to 30 September is engineering.**

---

## The thing most likely to lose this, stated first

The 30 September deadline is **not a code deadline**. It is a portal form with ten fields,
and the team leader is the only person who can fill it in. Losing on a missing PDF after
three weeks of measured engineering is the failure mode worth naming out loud.

The portal login reaches the team leader's email **only after the SPOC uploads the
nominated teams**, which the 2026-09-17 selection email said would happen "within the next
two days". That was five days ago.

---

## Nilay, team leader

Ordered by what blocks what, not by size.

| # | item | state | note |
|---|---|---|---|
| 1 | **SIH portal credentials** | **BLOCKED, chase today** | Expected ~19 Sept, not arrived. The standing instruction was to chase the SPOC if nothing lands by 24 Sept. Nothing else on this list can be submitted without it. Check spam. |
| 2 | **College authorization letter, as a PDF** | not started | Needs the institute, not the team. Longest lead time of anything here, and it does not need the portal to be open. Start it before the credentials arrive. |
| 3 | **Details of all 6 members** | not started | Name, gender, email and mobile for each. Two of the six have not been involved in the build; collect their details anyway. |
| 4 | **Idea title** | not written | One field, and the first thing an evaluator reads. |
| 5 | **Idea description** | not written | |
| 6 | **Idea presentation PDF** | not built | Deliberately last, per the decision on 2026-09-21: the deck is built from the finished work rather than the work being shaped to fit a deck. The finished work now exists. |
| 7 | Confirm the chosen PS on the portal | pending #1 | PS 26169. Up to 2 PS allowed at this stage; we are entering one. |
| 8 | Review and merge PR #16 | waiting on Shivam | Lane B's last task. |
| 9 | Review and merge C9 part 2 | waiting on Krishna | Lane C's last task. |
| 10 | Run the judging session | after 8 and 9 | Fresh session, prompt held separately. |

Items 2 to 6 do **not** need the portal to be open. They are the ones to do while waiting.

---

## Shivam, lane B, `gui/` and `packaging/`

Lane B is one measurement away from finished.

| # | item | state |
|---|---|---|
| 1 | Display cadence, part 1 | **done**, 22.70 to 29.65 median display FPS under matched load, processing throughput did not fall |
| 2 | `.mp4` open in the GUI, part 2 | **done** |
| 3 | Decoder bundled into the executable | **done**, 58,156,460 bytes, verified on a clean environment with no `av`, no NumPy, no Pillow, and no ffmpeg on PATH |
| 4 | Pointing controls disabled on a recording | **done** |
| 5 | Error shown as unavailable rather than 0.00 | **done** |
| 6 | **Foreground run with a browser and a real video call** | **PENDING, the only open item** |
| 7 | **Mark PR #16 ready for review** | pending 6 |

On 6: report whatever it measures. A known 17 FPS that is explained beats an unexplained
stutter in a room, and the scored Processing Speed target passes regardless, because it is
a different number from the display rate.

---

## Krishna, lane C, `reporting/` and `docs/`

TASK-C9 part 2. **Nothing blocks the first item, and it is the one with a hard ceiling.**

| # | item | state | blocked by |
|---|---|---|---|
| 1 | **Make room in the report** | start now | nothing. It is at 15 of 15 pages with zero headroom and part 2 adds material |
| 2 | The impulse-noise paragraph | start now | nothing. 2% salt and pepper in rain is 263.79 px against the published 11.68 px at 10% in clear air; the isolation table is in `core/test_scenario_io.py` |
| 3 | A line each: scenario files, square targets, spiral and sinusoidal | ready | A6 and A7 merged |
| 4 | Square-target results beside the Gaussian | ready | A7 merged. **Use the flux-matched column**, not the equal-peak one: at equal peak the square carries 1.48x the light and the comparison is then about signal, not shape |
| 5 | Manual: the scenario file format | ready | A6 merged |
| 6 | Manual: opening a video, disabled pointing controls | ready | B5 merged or about to be |
| 7 | Drop the "untested" caveat on `--video` | ready | its happy path was run on a real 25 fps file, 300 frames, 290 locked |

Do 1 and 2 before the others. Cutting under deadline pressure is when a caveat starts to
look like the cheapest thing to remove, and no caveat comes out of that report.

---

## Nilay, engineering, lane A, `core/` and `baseline/`

**Complete.** A1 to A7 all merged. Nothing outstanding.

---

## What is deliberately not being done

- **The impulse-noise weakness is recorded, not fixed.** 2% salt and pepper in poor
  contrast costs the error target. Fixing it is a detector change and needs its own
  measurement; there is no time to do that properly before 30 September, and doing it
  badly is worse than publishing it.
- **The compound worst case stays at 420.07 px** and full-screen acquisition stays at 30%
  within 2 s over 500 spawns. Both are published as the failure boundary on purpose.
- **No demo video.** The ISRO annexure lists a 3 to 5 minute video as optional, and it is
  a December deliverable, not a September one.
