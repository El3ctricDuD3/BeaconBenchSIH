# TASK-C10: the claims the audit disproved, then the submission deck and text

> **Fri 25 01:20: you are on the Amazon ML build until Sun 27 21:00, so lane A carries your
> freeze work (the checklist's fallback, a stated one-off exception to the lane rule): the A15
> sentences, the Team ID row, the 11 drifted freeze-table lines, the final freeze on Mon 15:00.**
> Your only ask is optional: a cold 30-minute read of the final PDF on Mon 13:00 to 14:00.

**The 30 September schedule, 2026-09-24: read `SUBMISSION-CHECKLIST.md` first.** Your items are
K1 to K6, with times. **Changed Thu 23:20 by Nilay: the boundary is Mon 28 15:00.** Sat 26 18:00
is now a freeze rehearsal (the whole pass, `check_freeze.py` PASS); the final freeze (K4) is
merged by **Mon 15:00**, carrying every lane A merge up to Mon 10:00. Its `number | file:line`
table is what the demo video quotes. Sun the cold skim read (K5). Nilay submits Mon 28 20:00.

Lane C. **Part 1 and part 2 start now.** Part 3 waits for lane A to re-baseline. Open one
pull request per part.

**The 30 September portal deadline is the one that matters this week**, and Nilay is the only
person who can submit. Part 2 is what he uploads. **Freeze is Saturday 26 September**, so he
has a day of margin.

## Chain

This task runs as a chain (`CLAUDE.md` / `AGENTS.md` step 8). Work through the steps in this
order, straight on from one to the next, without waiting to be asked:

| step | what | unblocked when |
|---|---|---|
| 1 | Part 2 (a) to (e): the deck and the three portal text fields | now |
| 2 | Part 1 row 1: the platform wording | now |
| 3 | Part 1 rows 3 and 4: the learned-scorer figure, and `trace()` using `make_detector` | TASK-A8 is DONE |
| 4 | Part 1 row 2: the random-motion attribution | TASK-A9 shows MEASURED or DONE |
| 4b | **Prototype screenshots and recording notes for the deck** (TASK-B6 part 1, moved here while Shivam is away; details below the table) | TASK-B5 is DONE (lane A merges #16 first) |
| 5 | Part 2's freeze pass | Saturday 26 September, on whatever is merged by then |
| 6 | Part 3: one update per lane A task, in the order they land | each of A9, A10, A11, A12, A14 is DONE, each on its own |

**Step 4b, in full.** Shivam is away until Sunday 27 September, and slide 3 is the place the
internal judges and the template both ask for a working prototype. Take TASK-B6 part 1 as
written in `tasks/TASK-B6.md` (the three screenshots `s1-video-tracking.png`,
`s2-scenario-live.png`, `s3-csv-export.png`, and the recording notes), with two changes:

- Save them to **`docs/submission/prototype/`**, with its `README.md` and `RECORDING.md`
  there, so the PR stays inside `docs/` and `verify.py --lane c` passes.
- Take them from the packaged executable if you can build it (`packaging/build.ps1`; PyInstaller
  is a build-time tool only). **B5 is DONE (#16, merged `6b880c8`).** On lane A's machine
  `build.ps1` stopped at pip with a `NativeCommandError` under Windows PowerShell 5.1 once its
  output was redirected; the dependencies were already installed, so its PyInstaller line run
  directly built it in about 90 s (57.6 MB):
  `packaging/.venv/Scripts/python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name BeaconBench --paths . --distpath packaging/dist --workpath packaging/build --specpath packaging/build gui/main.py`.
  Then `./packaging/smoke.ps1` checks it before you take screenshots. If the build fails on your machine, take them from
  `python gui/main.py` on the same commit and **say so in the README beside each image**: the
  deck must not call a source run "the executable".

Real screen captures only, as TASK-B6 says. Then place the best one on slide 3 in the freeze
pass (step 5).

**How to tell whether a step is unblocked.** Run `git fetch origin` and read
`git show origin/main:TASKS.md`. A step is unblocked when the lane A task it names shows the
status in the table there. Check again before each step, because lane A may land work while
you are in the middle of the chain, and a step that was blocked when you started may be open
by the time you reach it. Lane A also appends the exact numbers that moved to part 3 of this
file when it merges, so read `git show origin/main:tasks/TASK-C10.md` before each part 3 item.

**Pull requests.** One per step. Steps 2 to 4 may instead be pushed to the open part 1 PR as
extra commits, as long as it has not merged. Branch from `main`; if a step needs your own
unmerged work, follow `CLAUDE.md`'s rule for building on your own unmerged work.

**When to stop.** When every remaining step is either in an open PR or blocked. Then report:
every PR URL you opened, and every blocked step with the lane A task or the date it is
waiting for. When Nilay later says `Do TASK-C10` again, resume at the first step that has no
PR yet.

**Never do a blocked step half-way.** A blocked row is left alone until its dependency lands;
its claim stays marked as re-verification pending, and no number is written in advance of
the commit that measures it.

## Two inputs this task answers

1. **An independent audit, 2026-09-23.** Main scored 62.2 of 100; main plus PR #16, 68.8.
   Full report: `docs/submission/JUDGE-REPORT.md`. Read its sections 3, 4 and 8. It
   re-executed our claims rather than reading them, and several did not hold. The decision
   is to **fix everything now and keep improving after**, not to publish weaknesses and stop.
2. **The internal hackathon judges** had three points about the deck:
   - it is too cramped;
   - where is the innovation that is unique to this entry;
   - what is the encryption aspect of the project.

## Where the submission files are

Copied into this repo on 2026-09-23 so you can reach them, in `docs/submission/`:

| file | what it is |
|---|---|
| `SUBMISSION-TEXT.md` | draft 1 of the three portal text fields, each measured against its cap |
| `SIH2026-IDEA-PS26169-BeaconBench-national.pptx` | draft 1 of the 6-slide deck |
| `national-draft.pdf` | draft 1 exported |
| `SIH2026-IDEA-Presentation-Format.pptx` | the portal's own template. Its headings and pointer labels may not be changed |
| `acquisition-cdf.png` | the slide 4 chart, drawn from `baseline/acquisition_cdf.json` and `baseline/wide_fov_acquisition.json` |
| `export.ps1` | a PowerPoint PDF exporter. Reference, not a requirement |
| `JUDGE-REPORT.md` | the audit |

**Do not commit a Python script that imports `pptx` (python-pptx).** `verify.py` check 4 scans
every `.py` file in the repository against the runtime allowlist, and `pptx` is not on it, so
the push turns CI red. Keep deck-editing scripts outside the repository and commit only the
`.pptx` and the exported PDF. That is also why the script that built draft 1 is not here.

---

## Part 1: correct what the audit disproved in the report and manual. Start now.

| claim | what is true | where | blocked by |
|---|---|---|---|
| the platform scenario is "the annexure maximum" | it is a **20 px amplitude oscillation** at 0.8 Hz, peaking at **3.35 px/frame** (20 x 2 pi x 0.8 / 30). The annexure's linear +/-20 px/frame is not yet modelled; TASK-A11 is adding it | `docs/technical-report.md` near line 284; `docs/user-manual.md` near lines 391 and 544 | nothing |
| random-walk failure is a low-light failure | the audit found random motion fails in **clear air** at default settings too. Do not quote a number until TASK-A9 commits one; then correct the attribution with it | report s.7 table and text | A9 |
| "8 of 11 with the learned scorer" | `python ai_scorer.py` crashes at HEAD, so the figure cannot currently be reproduced. Mark it as re-verification pending, then restore it with whatever TASK-A8's rerun prints, even if it differs | report s.5, summary table | A8 |
| `trace()`'s summary equals `run()`'s exactly | false for square targets: `trace()` uses the plain detector, `run()` the plateau-aware one. 20 px square: 1.79 to 1.89 px against 0.03 to 0.11 px | `reporting/performance_log.py` near line 160 | A8 |

For the last row, once TASK-A8 adds `core.fsoc_spike.make_detector(sc)`: use it in
`trace()`, and add a 20 px square scenario to `test_trace_matches_core_run`, which today
checks only Gaussians. The new case must fail against the current code; say so in the PR.

**Landed in #25, 2026-09-23.** The interface, exactly:

```python
from core.fsoc_spike import make_detector

det = make_detector(sc)               # sc is a core.fsoc_spike.Scenario; returns a Detector
d = det.detect(img, predict=pred)     # unchanged: (cx, cy, snr) or None
```

It returns `Detector(flat_top=(sc.target_shape == "square"))` today, and TASK-A15 may make it
return the learned detector for a scenario that asks for one, so call it and never construct
a `Detector` yourself. `core.fsoc_spike.run(sc, detector=...)` also accepts an override; the
GUI and `trace()` should not need it.

**SUPERSEDED by TASK-A11 (#26): do not quote "8 of 11". Both arms now meet all five on 9 of 12; see the A11 section in part 3.** The A8 record follows, for the history.

**Row 3, the learned-scorer figure: re-verified by TASK-A8 (#25).** `python ai_scorer.py`
runs again, and the full A/B reproduced `baseline/ai_scorer_results.json` in every field
except FPS. Quote it as printed:

```
  training accuracy: 0.9970 on 16,000 synthetic patches
--- classical ---
  passing all 5 targets: 7 of 11
--- ai ---
  passing all 5 targets: 8 of 11
salt&pepper 10% (annexure max): mean 11.685 -> 3.585 px, max 451.605 -> 212.166 px, loss 2.0 -> 3.833 %
WORST CASE all-max: mean 420.074 -> 41.814 px, max 1106.952 -> 118.318 px, loss 13.0 -> 94.667 %
random walk, lowlight: mean 39.032 -> 28.273 px, max 406.601 -> 170.72 px, loss 11.333 -> 22.0 %
```

So "8 of 11 with the learned scorer" is restored, with its conditions attached: the scorer
converts one scenario (salt and pepper), leaves eight unchanged, and on the compound worst
case lowers error only by declining to lock, at 94.67% target loss. That last clause is not
optional wherever the 8 of 11 appears. The audit's other point stands: the learned scorer is
in this A/B only, not in the shipped loop (TASK-A15).

**Row 2, the random-motion attribution: unblocked by TASK-A9's measurement (#27, merged
2026-09-24).** `baseline/random_motion.json`, `python random_motion.py`: random target motion,
**clear air**, default noise (6), 20 s, seeds 0 to 19, on the tracker as A11 left it.

| | mean error | p95 | loss | seeds meeting error <= 10 px and loss < 5% |
|---|---|---|---|---|
| after A11 (the committed record) | 13.13 to 18.29 px, median 15.11 | 49.55 to 67.62 | 6.17 to 14.67%, median 7.17 | **0 of 20** |
| before A11 (`main` at `c625f79`'s tracker, the audit's) | 24.30 to 39.33 px, median 33.55 | 78.58 to 115.76 | 18.50 to 30.33%, median 23.50 | 0 of 20 |

So `random walk, lowlight`'s failure is **not a low-light failure**: random motion fails in
clear air at default settings too. Say that in s.7 with the after-A11 row. The fix is in
progress; say "being fixed (A9)" only, with no number until it merges.

---

## Part 2: the submission deck and portal text. Start now; freeze Saturday 26 September.

### (a) "Too cramped": a measured budget, not an impression

The internal-round deck ran **289 to 479 words per content slide**, measured. Draft 1 of the
national deck is similar. **Budget: at most 150 words per content slide, and one visual on
every slide.** Measure it, do not estimate it:

```
python -c "from pptx import Presentation; import sys; [print(i+1, sum(len(r.text.split()) for sh in s.shapes if sh.has_text_frame for p in sh.text_frame.paragraphs for r in p.runs)) for i, s in enumerate(Presentation(sys.argv[1]).slides)]" docs/submission/SIH2026-IDEA-PS26169-BeaconBench-national.pptx
```

Detail that does not fit moves to the portal's **Idea Description** field, which allows
50,000 characters. The PDF carries the argument; the description carries the evidence.

### (b) "Where is the innovation unique to us": exactly three, each with its number

One block on slide 2, three items, one sentence and one measured number each. The internal
judges could not find it because draft 1 spread it across six bullets on two slides.
Candidates, all already measured and committed:

| candidate | number | why it is ours |
|---|---|---|
| search wide, track narrow | acquisition within 2 s: **29.8% to 89.2%**, median 3.750 s to 0.167 s | acquisition is the hardest part of coarse alignment, and the annexure's user-defined field of view permits it outright |
| identifies the designated target | wrong-target locked frames: **46.26% to 0.00%** | the functional objective says "identifies" and "designated"; with an identical distractor the stock tracker failed it |
| honest on ISRO's video | error column **omitted** on a supplied `.mp4`, centroid track exported for ISRO's comparison; 0.363 px through H.264 in our round trip | a recording has no ground truth, and we do not invent an error for it |
| every number reproduced by machine | 13 checks, exact to the last decimal on Windows and Linux; it caught two wrong figures in our own 2 September deck | the published failure boundaries are part of the result, not hidden |

Pick three. **Recommendation: the first three.** Say in the PR which you chose and why. If
lane A's TASK-A13 (coded beacon) lands and is measured before the freeze, it may take one
slot.

### (c) "What is the encryption aspect": the honest answer, in two or three lines

The question deserves a straight answer, not a stretched one. **There is no encryption in
this project, and there should not be at this stage.** Draft wording:

> Coarse alignment carries no user data, so data encryption sits at another layer of the
> link and outside PS 26169. What this stage secures is the pointing itself. An optical
> link's resistance to interception depends on a narrow beam aimed at the right partner
> *[source needed]*, and BeaconBench identifies the designated terminal among identical
> distractors: wrong-target frames fall from 46.26% to 0.00%.

- **Do not remove *[source needed]* without a source.** Nilay is arranging the research.
  Without one, cut the sentence rather than assert it.
- If TASK-A13 lands and is measured before the freeze, add one line saying the beacon can
  carry a code the terminal verifies before handover, which rejects a spoofed beacon, with
  its measured number. Not before.
- Put the answer where a judge looking for it will find it: slide 2 beside the innovations,
  or slide 4 under risks.

### (d) Remove what the audit flagged, unless re-verified before the freeze

"8 of 11 with AI", "platform at the annexure maximum", "acquisition 0.07 s" as an
acquisition claim, "BP-2 at 30 fps", and anything implying all four mandatory motions pass.
Check `SUBMISSION-TEXT.md` for the same claims; the abstract states the AI one.

### (e) Weaknesses, stated with their fix status

Slide 4 lists what fails today and what is being done: random motion at default settings
(A9), 2000 x 2000 video speed (A10), low light and impulse noise (A12), linear platform motion
(A11). "Being fixed" is only written for a task that has actually started.

### Tools

`napkin.ai` or `whimsical.com` for diagrams: the pipeline, and the three-innovation block.
Export PNG at 2x or better. **A diagram must show what the code does.** No AI-generated
image is presented as the prototype or as a result; the prototype screenshots come from
TASK-B6 part 1, taken from the real executable.

### The freeze pass, Saturday 26 September

Every number on every slide and in all three text fields traced to a committed file at the
freeze commit, listed in the PR as `number | file:line`. Export the PDF, check every slide
visually for overflow, confirm 6 slides and the template's headings unchanged. Hand the PDF
and the three text blocks to Nilay. **He uploads and submits; you do not.**

**Lane A's review of draft 2 (#28), 2026-09-23: the deck is clean and uncramped, and every
number traced. Four things for the freeze pass:**

1. **Slide 2, the first innovation's arrow, "29.8% -> 89.2%", changes two things at once**:
   the slew (5 -> 10 deg/s) and the search field (4 -> 12.5 deg). This came from this brief's
   own recommendation, not from you. Like-for-like in one study, both at 10 deg/s and 120
   spawns, it is **42.5% -> 89.2%** (`baseline/wide_fov_acquisition.json`, the 4.0 and
   12.5 deg rows). The portal text already names both configurations; only the arrow needs it.
2. **The compound worst case moves to linear 20 px/frame platform motion (Nilay's decision
   8)**, so "every annexure maximum" becomes true of it and the published boundary moves
   from 411.60 px. Lane A lands it next; take the new number from
   `baseline/scenario_baseline.json` once it merges, and retire the "except platform motion"
   wording in the text.
3. **Slide 5's "14 checks on every change" is true once #33 merges**: until then CI showed
   green even when `verify.py` failed.
4. **Slide 1's Team ID** stays a placeholder until Nilay supplies it.

---

## Part 3: after lane A re-baselines

TASK-A9 to A12 change measured numbers. When each merges, update the report and manual with
the new figures, keep the page count inside 10 to 15, and keep the old figure beside the new
one wherever the change is an improvement. The standing rule: **relabel honestly, then keep
improving**, and the record shows both.


### TASK-A11, merged #26: every published number it moved

**Headline: 7 of 11 -> 9 of 12.** A twelfth scenario was added (the annexure's linear platform
motion at 20 px/frame), and a tracker change let it and salt and pepper 10% meet all four
deterministic targets.

| scenario | mean error | p95 | max | loss | targets |
|---|---|---|---|---|---|
| random walk, lowlight | 39.03 -> 23.65 px | 143.07 -> 74.68 | 406.60 -> 630.13, **worse** | 11.33 -> 3.83% | still fails |
| salt&pepper 10% (annexure max) | 11.68 -> 9.02 px | 60.26 -> 1.56 | 451.60 -> 450.39 | 2.00 -> 1.00% | **now meets all four** |
| jitter 20px/frame (max) | 10.86 -> 11.04 px, **worse** | 27.52 -> 27.68 | 50.23 -> 46.20 | 6.00%, same | still fails |
| WORST CASE all-max | 420.07 -> **411.60 px** | 816.49 -> 818.15 | 1106.95 -> 980.39 | 13.00%, same; saturation 92.0 -> **92.5%** | still fails, still the published boundary |
| platform linear, 20 px/frame | new: 6.44 px | 50.66 | 80.63 | 4.33% | meets all four |

The platform scenario is **renamed** `platform wobble, 20 px amplitude`, values unchanged. That
closes part 1 row 1: say "a 20 px amplitude oscillation, at most 3.35 px/frame", and that
the annexure's linear motion is now modelled separately and measured.

**Linear platform motion, `baseline/platform_boundary.json`**, 10 seeds per rate, seeds 5-9
reported: before A11 **0 of 20** report seeds held at 5 to 20 px/frame; after, **20 of 20**,
mean error 0.78 / 1.77 / 3.58 / 6.44 px at 5 / 10 / 15 / 20 px/frame, loss 4.33% (the forced
dropout). **The p95 at 20 px/frame is 50.6 px**, because each turn still costs a few frames;
quote it with the mean. "Linear" is our interpretation, constant speed turning back at
200 px, because the annexure gives a rate and no range; say so.

**The learned scorer: "8 of 11 with AI" can no longer be quoted.** On a quiet machine,
classical **9 of 12**, learned **9 of 12**: the scorer now adds no scenario, because the
classical tracker passes salt and pepper by itself. It still lowers random walk lowlight to
13.41 px (at 7.17% loss against 3.83%) and the worst case to 41.81 px only by declining to
lock, at 94.67% loss. The honest line is that the shipped loop is classical and meets 9 of
12; the learned scorer is an experiment that no longer changes the count (TASK-A15).

**Innovation 2, identity:** the stock tracker's wrong-target share is now **46.67%**
(was 46.26%); the identity detector stays at **0.00%**. Quote 46.67% -> 0.00%.

**Unchanged, re-measured to prove it:** full-screen acquisition (40 of 40 spawns identical
per seed in both arms: 29.8% and 49.4% stand), the wide-field handover (all 7 cells
identical: 89.2% stands), scintillation (every error and loss identical), the external
frame source (0.36 px).

**Two claims the tests caught, now rewritten in core:** the too-narrow field of view
penalty is now in the worst frame (14.51 -> 29.34 px), not the p95; and the 2% impulse-noise
case in rain is **26.74 px** (was 263.79), still failing, with the old "the 640x480 sensor
alone is better" conclusion withdrawn because it reversed with the tracker.

**Yours to regenerate:** `baseline/performance_log.json` (lane C's record) and every figure
from `python shape_motion_results.py`, which moved for spiral, random walk, salt and pepper,
jitter and the worst case in both shapes. `reporting/README.md` quotes 420.07 px and 92.0%.

### Decision 8, merged #35 (2026-09-24): the compound worst case is every annexure maximum

Its platform motion is now the annexure's **linear 20 px/frame**, not the 20 px wobble, so
"every disturbance at its annexure maximum" is true of it again. Retire the "except platform
motion" wording everywhere.

| | before (#26) | now (#35) |
|---|---|---|
| mean error | 411.60 px | **449.33 px** |
| p95 | 818.15 | 971.87 |
| max | 980.39 | 1187.78 |
| loss | 13.00% | 13.50% |
| controller saturation | 92.5% | **90.2%** |

It still fails, and stays the published boundary. Nothing else in the grid moved; the
headline is still 9 of 12. The learned scorer on it: 76.80 px at **93.67% loss** (was 41.81 px
at 94.67%), so the abstention clause stays. `scenarios/worst-case-all-max.json` carries the
new fields. `baseline/performance_log.json` is not regenerated yet: its per-run FPS fields need
a quiet machine, and an unrelated local model held the CPU at 100% when it was due. Lane A
does it; the report cites only its geometry block, which is unchanged.

### TASK-A9, merged #38 (2026-09-24): random motion now holds; every published number it moved

One change, `Tracker.REINIT_TOL_PX` 4 -> 12 px, found **after** all four pre-registered
hypotheses were refuted, so say it that way: tuned on seeds 0-9, reported once on seeds 10-19.
**The headline stays 9 of 12.** Full tables and method: #38's description.

**Random motion in clear air (RND-1, `baseline/random_motion.json`).** Replace "being fixed
(A9)" in section 7, the summary-of-evidence row and RND-1:

| | before (#27) | after (#38) |
|---|---|---|
| report seeds 10-19 holding 10 px and 5% loss | 0 of 10 | **10 of 10** |
| tuning seeds 0-9 | 0 of 10 | 8 of 10 (seeds 3 and 8 fail on loss, 11.00% and 12.33%) |
| all 20 seeds, mean error | 13.13 to 18.29 px, median 15.11 | **6.80 to 9.15 px** |
| all 20 seeds, p95 | 49.55 to 67.62 px | **29.16 to 34.68 px** |
| all 20 seeds, loss | 6.17 to 14.67% | 4.33 to 12.33% |

Quote the margin with the pass: every mean is under 10 px by 0.85 to 3.20 px, and the p95 is
about 30 px. A fair verdict for the summary row is "supported on the report seeds, with a thin
margin".

**Section 7's attribution changes again.** "Random walk fails on its motion, not its light" was
true before A9. Now random motion holds in clear air, and `random walk, lowlight` still fails
at 13.14 px, so low light is now part of that failure. Rewrite the sentence to say both.

**The grid (`baseline/scenario_baseline.json`), 3 rows moved, 10 identical:**

| scenario | mean error | p95 | max | loss | targets |
|---|---|---|---|---|---|
| random walk, lowlight | 23.65 -> **13.14 px** | 74.68 -> 32.56 | 630.13 -> 367.55 | 3.83 -> 1.00% | still fails |
| salt&pepper 10% (annexure max) | 9.02 -> **8.22 px** | 1.56 -> 0.81 | 450.39, same | 1.00 -> 0.83% | meets all four |
| jitter 20px/frame (max) | 11.04 -> **14.06 px, worse** | 27.68 -> 38.31 | 46.20 -> **92.31, worse** | 6.00 -> 6.67% | still fails |

The jitter regression is the cost of the fix and goes wherever the gain goes. TASK-A12 is the
task that addresses jitter.

**The learned scorer (AI-1 to AI-5), quiet machine: classical 9 of 12, learned 10 of 12.**
Retire part 3's A11 line "the scorer now adds no scenario". It adds `random walk, lowlight`:
7.28 px, 4.50% loss, 0.83 s re-acquisition, against classical 13.14 px. Salt and pepper
(2.00 px) and the worst case (76.79 px at 93.67% loss, the abstention clause) are unchanged.
Its jitter row moves with the classical one, 11.04 -> 14.06 px.

**IMP-1, the 2% impulse noise case (`core/test_scenario_io.py`), 4 of 7 rows moved:**
as written **26.74 -> 25.36 px**, still failing; no salt and pepper 3.16, same; no Poisson
100.24 -> 92.90; clear air 48.25, same; default camera 226.80 -> 217.87. The docstring has a
"since A9" column beside the older two.

**VID-2 and the section 7 video table: an A11 correction, not A9.** The crf 23 and crf 28 rows
moved with A11 and were never re-measured:

| | as published | since A11 (A9 identical) |
|---|---|---|
| crf 23 | 0.595 px, rmse 3.505, max 54.075, 4.50% | **0.335 px**, 1.363, 23.866, 4.33% |
| crf 28 | 20.138 px, rmse 102.462, max 794.705, 2.17% | **7.036 px**, 35.996, 227.315, 0.50% |

**At crf 28 the mean now meets the 10 px target.** "Compression at crf 28 costs the band" and
the summary row's "**20.138 px at crf 28**" no longer hold for the mean. What still holds, and
is the honest replacement: RMSE 36.0 px and a 227.3 px worst frame at 0.50% loss, so the
tracker still returns confident wrong positions on some frames. VID-2 cites
`GAPS-AGAINST-THE-RUBRIC.md`, which now carries a dated re-measurement with these values
beside its original table. The portal text quotes 20.138 too. crf 18's 0.363 px is unchanged.

**Yours to regenerate: `docs/sources/shape-motion-results.txt` (SHP-1, SHP-2).** Run
`python -m core.shape_motion_results` on a quiet machine: its `[n/5]` columns count the 20 FPS
target. Lane A's quiet run of this branch, for checking yours against:

| row | before (your file, at A11) | after |
|---|---|---|
| random walk, lowlight: gaussian / square equal peak / square flux-matched | 23.65 / 20.39 / 22.15 px | 13.14 / 15.34 / 15.40 px |
| salt and pepper: gaussian / flux-matched square | 9.02 / 3.63 px | 8.22 / 3.63 px |
| jitter: gaussian / square equal peak / flux-matched | 11.04 / 10.70 / 10.77 px | 14.06 / 12.94 / 12.69 px |
| worst case: gaussian / equal peak / flux-matched | 411.60 / 242.26 / 40.02 px | 449.33 / 114.44 / 67.18 px |

The worst-case row mixes two merges: #35 moved it to 449.33 / 114.44 / 95.64 px, then A9 moved
the flux-matched square 95.64 -> 67.18 px (loss 34.83%, holding the target 65.17% of the run
against the Gaussian's 86.50%). SHP-2's random-walk clause ("22.15 px at 6.33% against 23.65 px
at 3.83%") becomes 15.40 px at 3.67% against 13.14 px at 1.00%: the square is now **behind** the
Gaussian there. The script still lists it among its three not-comparable pairs (loss differs by
2.67 points), but no longer as a row where the square only looks better. Still
"all five targets met: 9 of 12 with a Gaussian, 9 of 12 with a flux-matched square".

**`baseline/performance_log.json`, regenerated on a quiet machine.** It also carries the
regeneration owed since A11 and #35: the salt and pepper panel 27.19 -> 12.66 px and the
worst-case panel 495.23 -> 395.33 px, then A9's own step, salt and pepper 12.66 -> 12.40 px.
The report cites only its geometry block (GEO-1), which is unchanged.

**Unchanged, re-measured to prove it:** acquisition (40 of 40 seeds identical per arm, so 29.8%
and 49.4% stand), the wide-field handover (7 of 7 cells, 89.2% stands), the platform boundary
(40 of 40 rows), multi-target (46.67% -> 0.00% stands), scintillation (every error and loss
field), the external frame source (0.36 px), the worst case (449.33 px, 90.2%).

### TASK-A10 speed half, merged #39 `b293694` (2026-09-24): a 2000 x 2000 video at 39 FPS end to end

Source: `baseline/fullscreen_video.json`. Throughput is machine-dependent: one laptop
(i7-1360P), quiet, 2026-09-24. Say so beside the number wherever it appears.

**Replace "a full-screen 2000 x 2000 video ran at 5.44 frames per second in an independent
audit, against the 20 target"** in the abstract, the description, slide 4's risks and the
report. Keep the audit's 5.44 as the audit's measurement; ours, same file back to back:

| end-to-end FPS | before | after |
|---|---:|---:|
| 2000 x 2000 | 5.29 | **39.94** |
| 2000 x 2000, 0.9 s dropout | 5.28 | 34.60 |
| 1920 x 1080 | 9.66 | 65.19 |
| 640 x 480 | 57.03 | 90.39 |
| **held-out report set**, 5 videos at 2000 x 2000, median | | **39.00; 35.92 with the dropout; slowest 35.30** |

A slide 4 line that fits: "2000 x 2000 video: 5.44 FPS in the audit -> 39.00 FPS median on 5
held-out videos (A10)". Quote the report-set median as the result; the 39.94 is the paired
before-and-after on the tuning video.

**Unchanged, measured to prove it:** every tracking number on every video, the 12-scenario
grid, and the 640 x 480 round trip (0.363 px at crf 18, 0.335 at crf 23, 7.036 at crf 28).
The published FPS figures TST-2 (CI, 84 to 100) and HW-2 are dated measurements and become
conservative, not false; leave them.

**Still open, and stays on slide 4 as a risk with its fix status (A10's tracker half):** on
2000 x 2000 videos the first locked frames err by up to 39.45 px, because the filter starts
at rest; after a 0.9 s dropout the worst error is 101.94 to 862.33 px across the 5 held-out
videos; and on 1 of the 5 the track stays locked on 11 of 27 frames with no beacon.

### TASK-A15, merged #46 `8a49647` (2026-09-25): the learned scorer is in the loop, as an option

Source: #46's description (the A/B rerun on that branch was identical to
`baseline/ai_scorer_results.json` in every deterministic field) and `core/fsoc_spike.py`'s
`make_detector`. **No number moves**; three sentences change. Use these, or tighter wording with
the same facts:

- **Slide 4 row**, replacing "AI in the shipped loop | A/B only: 10 of 12 | A15: learned scorer,
  opt-in | planned": **"AI in the shipped loop | learned scorer, opt-in: 10 of 12 vs 9 | A15:
  scenario file or app window | done"**. The app window's Detector control merged in #48
  (`a6117a9`, Fri 25): choosing learned there runs the same scorer, 7.284 px on random walk in low
  light, logged as "[custom: detector=learned]". The manual's section 5 can name the control and
  its one-off training notice (about 20 s).
- **Abstract**, replacing "The learned spot scorer is not yet in the shipped loop; in an A/B
  against the classical detector it meets 10 of 12 against 9, the extra one at 4.5% loss against
  a 5% limit.": **"The learned spot scorer runs inside the tracking loop as an option, chosen by
  the scenario field run.detector; the classical detector stays the default. On the same twelve
  scenarios it meets 10 of 12 against the classical 9, the extra one at 4.5% loss against a 5%
  limit."**
- **Description**, replacing "Putting the scorer into the shipped loop as an option is planned
  (A15).": **"Since A15 the scorer runs inside the shipped loop as an option (run.detector:
  learned in a scenario file); the classical detector stays the default because the scorer wins
  on one scenario and abstains on the worst case."**
- **Report and manual:** the report's AI section says the same, and the manual's scenario-file
  parameter table gains `run.detector` (`classical` or `learned`, optional, default classical).
  The one-off training when a learned scenario starts takes about 22 s on the i7-1360P.

### TASK-A12, in review on `lane-a/a12-hard-conditions` (2026-09-25): low light and impulse noise fixed, jitter not

**Applies only if the PR merges by Mon 10:00.** If it does not, nothing below goes into the
submission and every number above stands. Source: the PR's description and `tasks/TASK-A12.md`
(pre-registration, two addenda, result). Two detector corrections, each acting only on a frame
that shows its condition: **L**, over 25% of pixels clipped at 0, takes the noise from the
unclipped upper half; **I**, over 0.5% of pixels at 255, runs a 3x3 median twice and takes the
threshold from the map it is compared with. **J**, the jitter fix, held 38 of 40 tuning cells but
broke random motion in clear air (report seed 14, loss 4.50% -> 23.67%), so it is **not shipped**
and is published as a negative result. **The headline stays 9 of 12.**

**Held-out seeds 10 to 19, run once (`baseline/hard_conditions.json`)**, each condition on the
four mandatory motions, 10 seeds each, holding the four machine-independent targets:

| condition | before | after | pre-registered bar |
|---|---:|---:|---|
| low light, noise 10 | 8 of 40 | **30 of 40** | 25, met |
| low light, noise 6 | 10 of 40 | **34 of 40** | 25, met |
| jitter 20 px/frame | 0 of 40 | 0 of 40 | 20, **not met: J not shipped** |
| salt and pepper 10% | 10 of 40 | **40 of 40** | 32, met |
| 2% impulse in rain (IMP-1) | 25.36 px | **2.93 px** at 14.44% loss | under 10 px, met |

Low light under random motion still fails on most seeds (0 and 4 of 10), at 10.20 to 11.84 px
median: random motion's thin margin, not detection. IMP-1's 14.44% loss is its forced dropout,
26 of 180 frames, as it always was without impulse noise.

**The grid (`baseline/scenario_baseline.json`), 3 rows moved, 10 identical:**

| scenario | mean error | p95 | max | loss | re-acq | sat | targets |
|---|---|---|---|---|---|---|---|
| random walk, lowlight | 13.14 -> **10.84 px** | 32.56 -> 39.42 | 367.55 -> 59.88 | 1.00 -> 4.33% | 0.03 -> 0.80 s | 7.4 -> 6.6% | still fails |
| salt&pepper 10% (annexure max) | 8.22 -> **0.14 px** | 0.81 -> 0.59 | 450.39 -> 2.84 | 0.83 -> 4.33% | 0.03 -> 0.80 s | 4.9 -> 1.4% | meets all four |
| WORST CASE all-max | 449.33 -> **53.25 px** | 971.87 -> 168.60 | 1187.78 -> 287.15 | 13.50 -> **27.83%** | 0.03, same | 90.2 -> **66.1%** | **still fails** |

**The compound worst case still fails** and stays published as the boundary: 53.25 px and
27.83% target loss, controller saturated 66.1% of the time ("two frames in three", not "more
than nine in ten"). Quote 449.33 px as the value before A12 wherever the history is told.

**By row ID:** PERF-TABLE the three rows above; PERF-1 unchanged (9 of 12); PERF-2 the worst
case as above; PERF-4 salt and pepper 0.14 px (8.22 before A12, 9.02 before A9). IMP-1: as
written 2.93 px; no salt and pepper 3.16, same; no Poisson 3.67; clear air 2.72; 640 x 480 at
8 deg/s 2.88; 800 x 600 at 5 deg/s 2.94; default camera 2.78; every row 14.44% loss.
`core/test_scenario_io.py` has a "since A12" column, and lines 301 and 307 still hold the 2%
and the as-written row. AI-3: classical salt and pepper 8.217 -> **0.143 px** at 4.3% loss,
now better than the learned 2.000 px; classical random walk lowlight 13.138 -> **10.842 px** at
4.3%, the learned 7.284 px unchanged, still the scorer's one conversion. AI-4: classical
449.333 -> **53.252 px** at 27.8%; the learned 76.795 px at 93.7% is unchanged, so **"it lowers
the compound worst case to 76.80 px" is no longer true**. Write "on the compound worst case it
declines to lock, 76.80 px at 93.67% loss, where the classical detector reaches 53.25 px at
27.83%". AI-1, AI-2 (9 and 10 of 12, nine unchanged by the scorer) and AI-5 unchanged.

**SHP-1 and SHP-2, `docs/sources/shape-motion-results.txt`, yours to regenerate on a quiet
machine** (its `[n/5]` columns count throughput). Lane A's run of this branch, to check yours
against:

| row | before | after |
|---|---|---|
| random walk, lowlight: gaussian / square equal peak / flux-matched | 13.14 / 15.34 / 15.40 px | 10.84 / 10.66 / 11.36 px, all 4.33% loss |
| salt and pepper: gaussian / equal peak / flux-matched | 8.22 / 3.15 / 3.63 px | 0.14 / 0.13 / 0.16 px, all 4.33% loss |
| worst case: gaussian / equal peak / flux-matched | 449.33 / 114.44 / 67.18 px | 53.25 / 63.02 / 47.98 px; loss 27.83 / 25.67 / 17.33% |

SHP-1 becomes: loss within a point on 11 of 12 (was 9); flux-matched ahead on 6 of 11 by at most
1.37 px, behind on 5 by up to 0.55 px; still 9 of 12 for both shapes. SHP-2 becomes: salt and
pepper 0.16 px at 4.33% against 0.14 px at 4.33%; random walk lowlight 11.36 px at 4.33%
against 10.84 px at 4.33%; worst case 47.98 px at 17.33% against 53.25 px at 27.83%, holding
the target 82.67% of the run against 72.17%. The script's "read these first" list shrinks from
3 rows to 1, the worst case.

**Slide 4, as #51 left it (task codes gone, plain words).** The row "Low light, jitter, impulse
noise | jitter 11.04 → 14.06 px; 2% impulse 25.36 px | Median prefilter, noise and jitter models |
planned" becomes, in two rows if the budget allows: "Low light, impulse noise | held-out seeds:
low light 18 → 64 of 80, salt and pepper 10 → 40 of 40; 2% impulse 25.36 → 2.93 px | Noise from
the unclipped half; median twice | done" and "Jitter, 20 px/frame | 14.06 px; a fix held 38 of
40 but broke random motion | Not shipped; needs a new trigger | open". In one row: "Low light,
impulse noise; jitter | 18 → 64 of 80 and 10 → 40 of 40 held-out seeds, 2% impulse 25.36 → 2.93
px; jitter still 14.06 px | Median prefilter, noise estimate; jitter model failed a guard | done;
jitter open". The row "Compound worst case | 449.33 px, 90.2% saturation" becomes "53.25 px,
27.83% loss, 66.1% saturation".

**Freeze table.** Values: `salt_pepper_max_error_px` 0.14, `salt_pepper_max_loss_pct` 4.33,
`lowlight_random_error_px` 10.84, `worst_case_error_px` 53.25, `worst_case_loss_pct` 27.83,
`worst_case_saturation_pct` 66.1 ("two frames in three", not "more than nine frames in ten"),
`impulse_combination_error_px` 2.93. Citations: the five `target_*` rows move from
`core/fsoc_spike.py:935` to `:1018`. New keys, if slide 4 quotes them, cite
`baseline/hard_conditions.json` lines 5 to 18. On this branch merged with main at `e317910`,
`check_freeze.py` reports exactly these 11 problems and no other.

**Portal text, line numbers as of main `e317910`.** Line 63: the worst case as above, and "low
light under random motion fails at 13.14 px" -> 10.84 px. Line 126: "from 13.14 px to 7.28 px"
-> from 10.84 px, and the worst-case sentence as in AI-4. Line 135: replace "Planned: a median
prefilter, a noise estimate that ignores clipped pixels, and jitter in the motion noise, each
tested alone first" with the measured result: low light and salt and pepper held on held-out
seeds (18 -> 64 of 80, 10 -> 40 of 40), 2% impulse 25.36 -> 2.93 px; still failing, low light
under random motion (10.84 px) and 20 px/frame jitter (14.06 px), whose fix failed a guard.
Line 142: the worst case, "449.33 px mean error, 13.50% target loss, and the controller
saturated 90.2% of the time, so the gimbal is at its slew cap for more than nine frames in ten"
-> 53.25 px, 27.83% target loss, saturated 66.1% of the time, two frames in three; it still
fails. Line 147: the impulse item is fixed, 2.93 px.

**Unchanged, re-measured on and off to prove it:** PLT-2 (every field), RND-1 (random motion
and its hypotheses, every field), SCI-1 to SCI-3, MT-1 to MT-4, WFA-1 to WFA-3 (9 cells x 120
seeds), VID-1 and VID-2 on the cloud VM (on and off identical at crf 18, 23, 28), SHP-3,
CDF-1 to CDF-4 (all 500 spawns per arm), VID-3 on the cloud VM's own encodes (seeds 11 to 15
at 2000 x 2000 and seed 7 at three sizes, every tracking field), TUR-1 to TUR-3, ATM-1 to
ATM-3, and LOG-1 and LOG-2 (the per-frame CSV identical). SPEC, GEO's geometry, TRK, PLT-1, HW
and TST are constants or structure and cannot move.

**Yours or a laptop's to regenerate, FPS in the file:** `baseline/performance_log.json` (GEO-1's
file; its salt and pepper panel 12.40 -> 0.14 px, worst-case panel 395.33 -> 50.39 px; geometry
unchanged), `baseline/ai_scorer_results.json`, `docs/sources/shape-motion-results.txt`,
`baseline/fullscreen_video.json`. The cloud VM's H.264 encode differs from the laptop's, so the
video rows (VID-1's .mp4 rows, VID-2, VID-3) are confirmed on the laptop.

### TASK-A14, in review as #61 (2026-09-28): the annexure's default scenario, inside the application

**Applies only if #61 merges.** If it does not, nothing below goes into the submission and every
number above stands. Source: `tasks/TASK-A14.md` (pre-registration, freeze, result) and
`baseline/annexure_default.json`. **This grid is the annexure's default scenario**: Screen Size
2000 x 2000, Initial Camera Position the centre of the screen, Initial Target Location random. It
is a headline beside the twelve, not a replacement: the twelve, "9 of 12" and every number in
them are unchanged (verify.py: no measured value moved).

**What changed.** The application now searches. One core component, `fsoc_spike.Acquisition`,
runs the study's two-stage search (12.5 deg search field, hand over to the 4 x 3 deg field) inside
`run()`, the window (`--scenario 12`) and the performance log. It differs from the study in one
pre-registered way that matters: **the study re-pointed the camera at handover in one frame, up to
7.8 deg, where the 10 deg/s cap allows 0.33 deg a frame**; the application slews it at the cap.

**The study, reproduced (seeds 0..119, 12.5 deg, 10 deg/s):**

| arm | within 2 s | median | never acquired |
|---|---:|---:|---:|
| the study as committed | 89.2% (107 of 120) | 0.167 s | 0 |
| the study through the new component | 9 of 9 rows of `baseline/wide_fov_acquisition.json` identical | | |
| the application's scene, the study's one-frame handover | 92.5% (111) | 0.167 s | 0, inside the pre-registered tolerance |
| the application as shipped, handover at the cap | 91.7% (110) | 0.567 s | 0 |

**Where the study's "one spawn in nine" goes, now measured:** all 13 of its 13 misses start above
4.69 deg elevation, beyond the first search view on the side its waypoint ring reaches fourth
(3.067 to 4.100 s each). **Correction for three places that say "the whole screen is one frame" at
12.5 deg:** on the 4:3 sensor a 12.5 deg field is 9.4 deg tall, so 23% of the start band lies
outside the first view, and that is where every miss starts.

**The annexure-default grid, 20 held-out seeds (200..219) on each of the four mandatory motions:**

| | 5 deg/s, the annexure's default | 10 deg/s, its maximum | before TASK-A14, no search |
|---|---:|---:|---:|
| targets found | **80 of 80** | 80 of 80 | 17 of 80 |
| within 2 s | **52 of 80** | 52 of 80 | 7 of 80 |
| median acquisition | **1.167 s** | 0.617 s | 2.933 s, of the 17 |
| slowest | 9.500 s | 5.600 s | 10.533 s |
| mean error within 10 px | 78 of 80 | 79 of 80 | 16 of 80 |
| re-acquisition within 1 s | 78 of 80, measured on all 80 | 78 of 80, all 80 | 15 of 16 measured |
| target loss under 5%, all frames (the twelve's definition) | **0 of 80** | 0 of 80 | 3 of 80 |
| all four machine-independent targets | **0 of 80** | 0 of 80 | 3 of 80 |

- **Every start inside the first search view is found within 2 s: 48 of 48 in both arms.** 8 of
  the 20 held-out starts lie beyond it (40%, against 23% for a uniform start) and 7 of those 8
  miss in both arms, 6 of them on the side the search reaches fourth. A seed's start is the same on
  all four motions, so for acquisition 52 of 80 runs is 13 of 20 independent starts; quote both.
  The larger sample of the same search at 10 deg/s, 120 study seeds, finds 110 of 120 within 2 s.
- **No run meets all four targets, and the reason is the definition, not the tracker:** target
  loss counts every frame before the lock, the forced dropout already spends at least 24 of the 29
  frames the 5% allows, and no search locked within the 5 left: the fastest took 9 frames at 5 deg/s
  and 6 at 10 deg/s, and the least loss measured is 35 and 31 frames (5.83% and 5.17%). Loss counted from the first lock is under 5% on
  50 (5 deg/s) and 66 (10 deg/s) of 80. The application before this task meets all four on 3 runs
  only because it never searches: those 3 are one start inside the 4 x 3 field.
- The error and re-acquisition misses are random motion only (seeds 200, 215, 218), its thin
  clear-air margin, as in the twelve. Throughput: lowest 56.1 FPS with 10 runs in parallel on the
  i7-1360P laptop; the quiet single-run figure is in #61.

**Replacement text, by location. Exact; check each document's character budget.**

1. **Deck, slide 4**, the last line, "Acquisition study: one spawn in nine misses 2 s." becomes
   "Random start, in the app: all 80 found, 28 of 80 miss 2 s." (keep the two-run split: "Random
   start, in the app: " | "all 80 found, 28 of 80 miss 2 s."). The line above it, "9 of 12 ...
   beacon starting in view", stays true.

2. **SUBMISSION-TEXT.md, the abstract (line 65)**, the sentence "That is a study script, not yet the
   application, and one spawn in nine still misses, so the target is missed at every configuration
   measured." becomes "The application now runs that search itself from a random start on the
   annexure's default screen: it finds all 80 held-out targets, 52 of them within 2 s at the default
   5 degrees per second, so the target is still missed at every configuration measured." (+112
   characters.)

3. **SUBMISSION-TEXT.md, innovation 1 (line 98)**: in "at 12.5 degrees, where the whole screen is
   one frame, at 10 degrees per second" replace "where the whole screen is one frame" with "where
   the screen's full width is one frame". Then replace the last two sentences, "It still misses at
   every configuration measured: one spawn in nine takes longer than 2 s. This is a study script
   today; putting the search into the application is planned." with "One spawn in nine still takes
   longer than 2 s, every one starting beyond that first view, which is 9.4 degrees tall. The
   application now runs the same search on the annexure's default scenario, a random start with the
   camera at the screen's centre, and slews onto the target within the slew cap where the study
   jumped in one frame: over 80 held-out runs on the four mandatory motions it finds every target,
   52 within 2 s at 5 degrees per second, median 1.167 s. Every start inside the first view is found
   within 2 s; 7 of the 8 starts beyond it miss, so it still misses at every configuration
   measured."

4. **SUBMISSION-TEXT.md, weaknesses (line 141)**, the bullet "Full-screen acquisition exists as a
   study, not in the application, whose scenes start the beacon in view. Planned: the annexure's
   default scenario inside the application, a 2000 x 2000 screen with a random initial target,
   searched then handed over." becomes "Full-screen acquisition misses 2 s for a target that starts
   beyond the first search view: in the annexure's default scenario, now inside the application,
   28 of 80 held-out runs miss and none of the 48 inside it do. Because target loss counts the
   search, no run of it meets all four targets."

5. **docs/technical-report.md, the acquisition table (lines 448-452)**: two new rows under the 12.5
   deg row:
   "| **In the application, annexure default: random start, 12.5 deg search, handover at the 5 deg/s cap** | **65.0%** | **1.167 s** | 8.313 s | 8.968 s | 0 | 80, four motions |"
   "| The same at 10 deg/s | 65.0% | 0.617 s | 4.450 s | 4.702 s | 0 | 80, four motions |"

6. **docs/technical-report.md, "The third row is the one that changes the answer" (lines 473-479)**:
   replace "at 12.5 deg the whole screen is one frame" with "at 12.5 deg the screen's full width is
   one frame, and 9.4 of its 12.5 deg of height". After "roughly one in nine misses 2 s." insert
   "Every one of those 13 misses starts above 4.69 deg elevation, beyond the first view on the side
   the waypoint ring reaches fourth." Then add a paragraph after it:
   "**The application now searches (TASK-A14).** The same search runs inside `run()`, the window and
   the performance log, one component in `core/fsoc_spike.py`, with one pre-registered difference:
   the study re-pointed the camera at handover in one frame, up to 7.8 deg where 10 deg/s allows
   0.33 deg a frame, and the application slews it at the cap. On the study's 120 seeds, the
   application's scene with the study's handover acquires 92.5% within 2 s, median 0.167 s, inside
   the pre-registered tolerance of the study's 89.2%; with the capped handover, 91.7%, median
   0.567 s. On the annexure's default scenario, 20 held-out random starts on each mandatory motion,
   it finds 80 of 80 targets, 52 within 2 s at 5 deg/s (median 1.167 s) and 52 at 10 deg/s (median
   0.617 s): every start inside the first view within 2 s, 48 of 48, and 7 of the 8 starts beyond it
   missing. **No run meets all four targets**: target loss counts every frame before the lock, the
   forced dropout spends at least 24 of the 29 frames 5% allows, and no search locked within the 5
   left (the fastest took 9 frames at 5 deg/s, 6 at 10 deg/s; the least loss measured is 35 and 31
   frames). The application before this task found 17 of the same 80."

7. **docs/technical-report.md, the claims table (line 593)**: the "Acquires within 2 s from an
   arbitrary position" row becomes "| Acquires within 2 s from an arbitrary position | in the
   application, annexure default: 52 of 80 at 5 and at 10 deg/s, all 80 found; studies 29.8% to 49.4%
   at one field, 89.2% searching at 12.5 deg | **not met for every start**: 28 of 80 miss, all beyond
   the first search view |".

8. **docs/technical-report.md, section 8, "The last ninth of the acquisition gap" (lines 606-611)**
   becomes "### Starts beyond the first search view" with "The misses are now named: the study's 13
   of 120 and the application's 28 of 80 are starts beyond the first 12.5 x 9.4 deg search view,
   most on the side the waypoint ring reaches fourth. A search order that visits the nearer band
   first, or a search field as tall as the screen, would each be a new pre-registered trial on
   these seeds."

9. **Appendix A, new rows** under the acquisition block:
   "| ANX-1 | Annexure default in the application: random start on 2000 x 2000, camera at centre, four motions x 20 held-out seeds (200..219); 80 of 80 found; within 2 s 52 of 80 at 5 deg/s (median 1.167 s, p90 8.313 s) and 52 of 80 at 10 deg/s (median 0.617 s, p90 4.450 s); 48 of 48 starts inside the first view within 2 s; before TASK-A14, 17 found, 7 within 2 s | `baseline/annexure_default.json` | `core/annexure_default.py` |"
   "| ANX-2 | All four targets on 0 of 80 in both arms; loss from the first lock under 5% on 50 and 66 of 80; error within 10 px on 78 and 79; re-acquisition within 1 s on 78 and 78 of 80 | `baseline/annexure_default.json` | `core/annexure_default.py` |"
   "| WFA-4 | The study through the application's component, 9 of 9 rows identical; its 13 misses all start above 4.69 deg elevation; the application beside it on seeds 0..119: 92.5% within 2 s, median 0.167 s, with the study's one-frame handover, and 91.7%, median 0.567 s, at the slew cap | `baseline/annexure_default.json` (`reproduction`), `tasks/TASK-A14.md` | `core/wide_fov_acquisition.py --reproduce`, `core/annexure_default.py --reproduce study` |"

## You own

`reporting/`, `docs/`.
