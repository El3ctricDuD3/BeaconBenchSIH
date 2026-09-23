# What is left, and who has it

Written 2026-09-22, updated 2026-09-23. **Seven days to the hard cutoff, 30 September 2026.** No requests are
entertained after it.

Read this before `TASKS.md`. The board tracks engineering; this tracks submission, and the
two are not the same thing. **Every engineering task on the board is merged or in review.
Nothing on the critical path to 30 September is engineering.**

---

## The thing most likely to lose this, stated first

The 30 September deadline is **not a code deadline**. It is a portal form that only the team
leader can fill in: a title, an abstract, a description, a six-slide PDF and a dropdown.
**None of it is written yet.** Losing on a thin abstract after three weeks of measured
engineering is the failure mode worth naming out loud.

---

## Nilay, team leader

**Credentials arrived 2026-09-23.** The institute nominated the team as **Mastaadmi6** with
Nilay as team leader; only the team leader can submit. The blocker that held this list is
gone. What remains is writing, not waiting.

### The portal's idea form, as it actually is

The guidelines described ten fields. The live form has six, so the college letter and the
member details appear to sit with the institute's nomination rather than with the idea.
**Check the dashboard for them once**, then work from this table:

| field | limit | state |
|---|---|---|
| Idea Title | 100 characters | not written |
| Idea Description | 50,000 characters | not written |
| Idea Template | PDF, 10 MB, **their template, at most 6 slides including the title** | not built |
| Abstract / Summary | 10,000 characters | not written |
| Technology Bucket | dropdown | not chosen; the options are only visible on the portal |
| YouTube link | optional | skip; the annexure's demo video is a December deliverable |

The template is fixed: title, proposed solution, technical approach, feasibility and
viability, impact and benefits, research and references. Points and diagrams rather than
paragraphs, and it is uploaded as PDF only. The pointers may not be changed.

There is a **Save as Draft** button. Use it early: a draft that exists on the 27th beats a
perfect one that does not exist on the 30th.

### Order

| # | item | state |
|---|---|---|
| 1 | Log in, confirm team name and PS 26169, look for the college letter and member fields | **do today** |
| 2 | Idea title, abstract, description | drafting |
| 3 | The 6-slide PDF in their template | after 2, because it is built from the same text |
| 4 | Save as draft, then submit | by 27 Sept, three days of margin before the 30th |
| 5 | Decide on a second idea | see below; up to two PS are allowed |
| 6 | Merge PR #16 | waiting on Shivam's one measurement, this evening |
| 7 | Judging session | running on everything except #16's pending row |

## Shivam, lane B, `gui/` and `packaging/`

Lane B is one measurement away from finished.

| # | item | state |
|---|---|---|
| 1 | Display cadence, part 1 | **done**, 22.70 to 29.65 median display FPS under matched load, processing throughput did not fall |
| 2 | `.mp4` open in the GUI, part 2 | **done** |
| 3 | Decoder bundled into the executable | **done**, 58,156,460 bytes, verified on a clean environment with no `av`, no NumPy, no Pillow, and no ffmpeg on PATH |
| 4 | Pointing controls disabled on a recording | **done** |
| 5 | Error shown as unavailable rather than 0.00 | **done** |
| 6 | **Foreground run with a browser and a real video call** | **PENDING, the only open item.** Cannot be run until the evening of 2026-09-23, recorded as an open item in the judge's record |
| 7 | **Mark PR #16 ready for review** | pending 6 |

On 6: report whatever it measures. A known 17 FPS that is explained beats an unexplained
stutter in a room, and the scored Processing Speed target passes regardless, because it is
a different number from the display rate.

---

## Krishna, lane C, `reporting/` and `docs/`

**Complete.** TASK-C9 part 2 merged in #23: report at 15 pages with 37 px spare, provenance
PASS, square results flux-matched, and `--scenario FILE` writing the performance log for a
scenario file. The one manual note on disabled pointing controls waits for #16.

He also caught two wrong claims in lane A's brief about the impulse-noise boundary, by
re-running them rather than copying them, and published neither. See the correction in
`tasks/TASK-C9.md`.

---

## Nilay, engineering, lane A, `core/` and `baseline/`

**Complete.** A1 to A7 all merged. Nothing outstanding.

---

## What is deliberately not being done

- **The impulse-noise weakness is recorded, not fixed.** 2% salt and pepper, below the
  annexure's own maximum, costs the error target in combination with rain, Poisson noise
  and platform motion. Which combination makes it fatal is not isolated. Fixing it is a detector change and needs its own
  measurement; there is no time to do that properly before 30 September, and doing it
  badly is worse than publishing it.
- **The compound worst case stays at 420.07 px** and full-screen acquisition stays at 30%
  within 2 s over 500 spawns. Both are published as the failure boundary on purpose.
- **No demo video.** The ISRO annexure lists a 3 to 5 minute video as optional, and it is
  a December deliverable, not a September one.
