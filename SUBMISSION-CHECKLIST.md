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

1. **Finish TASK-B5 (PR #16).** The audit found the GUI's centroid CSV writes
   `np.float64(...)` text in 593 cells; fix that first, then take the one loaded-machine
   measurement, then mark the PR ready. About 1.5 hours.
2. **TASK-B6 part 1** straight after: three screenshots of the real executable for the deck,
   and a 60 to 90 second real screen recording for the portal's optional video field. Lane C
   needs the screenshots before the Saturday freeze.
3. TASK-B6 parts 2 to 4 follow lane A as each task lands.

---

## Krishna, lane C, `reporting/` and `docs/`

1. **TASK-C10 part 2: the submission deck and portal text**, from the drafts now in
   `docs/submission/`. The internal judges said the deck was cramped, could not find the
   innovation unique to us, and asked about encryption; the task answers all three.
   **Freeze Saturday 26 September**, then he hands the PDF and text to Nilay.
2. TASK-C10 part 1 in parallel: the claims the audit disproved in the report and manual.
3. TASK-C10 part 3 as lane A re-baselines.

---

## Nilay, engineering, lane A, `core/` and `baseline/`

**Round 3, opened 2026-09-23.** TASK-A8 first (two crashes lane A introduced in A7, and the
helper that stops the GUI and the log drifting from `run()`), then A9 to A14. See `TASKS.md`.

---

## What is deliberately not being done

- **Nothing is being left as a published weakness and abandoned.** The decision on
  2026-09-23 was to fix everything the audit found, starting now, and keep improving after.
  Anything not fixed by the Saturday freeze is stated on slide 4 as it measures, with its
  task, and the work continues after submission.
- **No demo footage is generated.** The optional video is a real screen recording; tools may
  trim or caption it, never fabricate it.
