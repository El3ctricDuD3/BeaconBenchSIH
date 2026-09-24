# What we cannot do yet, read against ISRO's own scoring table

Written 2026-09-21, after re-reading the annexure against the merged code rather than
against memory. Every gap below is quoted from the annexure and confirmed by running or
grepping the repo, not inferred.

The project looked finished. It is not, and one of these is serious.

---

## The scoring table, and where we actually stand

| band | weight | what the annexure says it scores | our state |
|---|---|---|---|
| Functional Verification | 20% | implementation of all mandatory functions, operational success, GUI | GUI and executable ship. Square target and the optional motions **closed**, gaps 4 and 5, #22. Linear platform motion missing, found 2026-09-23, TASK-A11 |
| Benchmark Performance-1 | 30% | execution of the scenario, **log of centroiding error**, automatically generated performance logs | Performance logs ship. Per-frame centroiding log **closed**, gap 2, #15. Loading a supplied scenario **closed**, gap 3, #21 |
| Benchmark Performance-2 | 30% | comparison of centroiding error with predefined error values, RMSE and timing parameters | `.mp4` ingest and RMSE **closed**, gap 1, #17 and #15. Accuracy now depends on the encoder ISRO supplies, see gap 1 |
| Technical Evaluation | 20% | problem understanding, architecture, algorithms, AI and CV, novelty, documentation, Q&A | Report 15 pages, manual complete |

---

## Gap 1, critical: we cannot read an .mp4. This is 30% of the marks. CLOSED 2026-09-21

**Status: closed by #17.** The statement of the gap below is left exactly as it was
written, because it was right and because the closing note depends on it. Read to the end
of this section: closing it produced a worse finding than the gap itself.

**What the annexure says**, verbatim, for Benchmark Performance-2:

> "Each team will be given a few video files (.mp4) @30 fps, covering a complete screen with
> noise and moving beacon spot. The software needs to bypass its PTZ camera and take this
> video as an input to the coarse pointing system."

**What we actually have.** `core/fsoc_spike.py` line 268, `ArrayFrameSource`:

> "Ingests pre-rendered frames, standing in for ISRO's supplied .mp4."

It takes a list of NumPy arrays that **we generated ourselves** in the same process. Our
loudest claim, *"external frame source path, 0.36 px, 5 of 5 targets"*, was measured on our
own arrays handed back to our own tracker. **The .mp4 path has never been run, because it
does not exist.** Checked: no `cv2`, no `imageio`, no `av`, no ffmpeg binding anywhere in the
repo. NumPy and Pillow cannot decode video.

The architecture is right and that is worth keeping: the tracker genuinely does not know
which source it reads from, and that is what made the interface easy to extend. But an
interface with no implementation behind it scores nothing when a judge hands over a file.

**This also costs us a claim.** "NumPy and Pillow only" cannot survive a video decoder. What
survives is the part that actually matters: no GPU, no cloud, no internet, no external
dataset, no trained model downloaded from anywhere. The dependency line has to be corrected
everywhere it appears rather than quietly widened.

**One consequence nobody has written down.** ISRO's video has **no ground truth in it**. Every
error number we publish today is computed against a truth we generated. On a supplied video
the software cannot compute its own error at all; it can only emit the centroid track, and
ISRO compares that against values they hold. So the deliverable for BP-2 is **a per-frame
centroid export**, not an error figure. We do not currently emit one. See gap 2.

### Closed 2026-09-21 by TASK-A5, and it found something nobody was looking for

`core/video_io.py` opens an `.mp4` and the tracker runs on it. Measured on the same
scenario the 0.36 px claim came from, 600 frames, PyAV 18.1.0:

| path | mean px | rmse px | max px | loss % |
|---|---:|---:|---:|---:|
| in-memory arrays, the published path | 0.362 | 0.882 | 6.479 | 4.33 |
| `.mp4`, H.264 crf 18 | 0.363 | 0.883 | 6.509 | 4.33 |
| `.mp4`, H.264 crf 23 | 0.595 | 3.505 | 54.075 | 4.50 |
| `.mp4`, H.264 crf 28 | **20.138** | 102.462 | 794.705 | 2.17 |

**Re-measured 2026-09-24, under TASK-A9: the crf 23 and crf 28 rows above are out of date.**
They moved with TASK-A11's tracker change on 2026-09-23, whose PR (#26) said every tracker
study was re-measured and missed this one. Same file, scenario and code path, measured on
`main` after A11 and again with A9's change, identical both times:

| path | mean px | rmse px | max px | loss % |
|---|---:|---:|---:|---:|
| `.mp4`, H.264 crf 23 | 0.335 | 1.363 | 23.866 | 4.33 |
| `.mp4`, H.264 crf 28 | **7.036** | 35.996 | 227.315 | 0.50 |

The arrays and crf 18 rows did not move. At crf 28 the **mean now meets** the 10 px target,
so the next paragraph's "costs us the band" no longer holds for the mean. The tail says the
same thing it did: RMSE 36.0 px and a 227.3 px worst frame at 0.50% loss, so on some frames
the tracker still returns a confident wrong position. The rows above stay as TASK-A5's record.

Compression at a quality a viewer would call excellent costs 0.001 px. Compression at a
quality a viewer would still call watchable cost us the band when TASK-A5 measured it,
20.1 px against a 10 px target; since TASK-A11 the mean is 7.036 px, inside the target,
with a 227.3 px worst frame and 36.0 px RMSE. **We do not choose the encoder ISRO uses.**

Read the loss column before concluding the tracker would tell us. At crf 28 loss is
0.50% since TASK-A11 (2.17% at TASK-A5), *better* than crf 18's 4.33%. Nothing reports
trouble. The tracker holds lock on
compression artefacts and returns a confident wrong answer, which is the worst of the
available failure modes. SNR is the one channel that visibly collapses, which is why
TASK-B5 now requires SNR on screen for the video path.

**A second defect surfaced on the way, and it was the more dangerous one.**
`Detector.detect` bounded its search windows by the module's 640x480 sensor constants
instead of by the frame it was handed. The annexure says the supplied video "covers a
complete screen" and the parameter table's screen size is at least 2000x2000 px. On a
1920x1080 frame with an unmissable beacon at (1500.7, 900.3) the detector returned
`None`, on the cold search and on the predicted path alike. Fixed; `core/test_video_io.py`
keeps it fixed; every simulated number is unchanged because the frame is 640x480 there.
Had ISRO handed us anything other than a 640x480 file, this band would have scored zero
and the live demonstration would have shown a tracker that never locked at all.

---

## Gap 2: no per-frame centroiding log, and it is named in both benchmark bands. CLOSED 2026-09-21 by TASK-C8, #15

**Closed.** `reporting/performance_log.py` now writes one CSV per scenario with the centroid
and error for every frame, and a truth-free track for a supplied video. What follows is the
state before #15.

Benchmark Performance-1 criterion 2 is, verbatim, **"Log of Centroiding error"**. Benchmark
Performance-2 criterion 1 is **"Comparison of Centroiding error with predefined error
values"**.

Our performance log emits per-run summaries only: `err_mean_px`, `err_max_px`, `err_p95_px`,
`loss_pct`, and the rest. Confirmed by reading `baseline/performance_log.json`: there is no
per-frame series in it.

A summary cannot be compared against predefined per-frame values. This affects the scoring of
**60% of the total**, and it is the cheapest gap on this page to close.

---

## Gap 3: we cannot load a scenario somebody else defines. CLOSED 2026-09-22 by TASK-A6, #21

**Closed.** `python -m core.scenario_io --run FILE` runs a scenario file written in the
annexure's own field names, and `reporting/performance_log.py --scenario` logs it. What
follows is the state before #21.

Benchmark Performance-1: **"Each team will be given few scenarios."**

Our eleven scenarios are hardcoded in `scenarios()`. The GUI selects among them by index,
`--scenario 0..10`. There is no path that reads a scenario definition from a file. If an
evaluator describes a scenario at the finale, we would be editing Python in front of them.

---

## Gap 4: target shape. The annexure's default is a square; we only draw a Gaussian spot. CLOSED 2026-09-22 by TASK-A7, #22

**Closed.** A square target of 5 to 20 px is selectable and measured beside the Gaussian;
the published results stay Gaussian. What follows is the state before #22.

Parameter table row 9: **"Target Shape: User-defined, Remarks: Default Square."**

We render a sub-pixel Gaussian. That is the physically right model for a point source and the
report defends it well, but "user-defined with a square default" is a listed parameter under
a band that scores "implementation of all mandatory functions". Supporting both costs very
little and removes an easy deduction.

---

## Gap 5, minor: optional motion types. CLOSED 2026-09-22 by TASK-A7, #22

**Closed.** Spiral and sinusoidal target motion exist beside the mandatory four. What
follows is the state before #22.

Row 12: **"Motion: Selectable, at least four: Straight Line, Circular, Figure of 8, Random.
Optional: Spiral, Sinusoidal, User-defined."**

We have exactly the four mandatory ones. Spiral and sinusoidal are explicitly optional, so
this is upside, not a deduction. Cheap to add once gap 3 makes motion loadable.

---

## Ranked by marks at risk, which is the order to do them in

| # | gap | band at risk | effort |
|---|---|---|---|
| 1 | `.mp4` ingest | **30%**, and it is the band we boast about | ~~1 day~~ **DONE** #17 |
| 2 | per-frame centroid log and BP-2 export | named in **60%** | ~~half a day~~ **DONE** #15 |
| 3 | load an external scenario spec | 30% | ~~half a day~~ **DONE** #21 |
| 4 | GUI opens a video, executable bundles the decoder | 20%, and it is the live demo | in #16, open |
| 5 | square target shape | 20% | ~~2 hours~~ **DONE** #22 |
| 6 | display frame rate | demo quality, not a scored target | in #16, open |
| 7 | spiral and sinusoidal motion | upside only | ~~1 hour~~ **DONE** #22 |

Seven days, three people. This fits with room to spare, which is the only reason gap 1 was
survivable.

**Position on 2026-09-21, evening.** Gaps 1 and 2 are closed, which is both benchmark
bands' hardest requirement. Gaps 3, 5 and 7 are lane A's remaining queue; gap 4 is lane B
part 2, now unblocked; gap 6 is lane B part 1 and is in draft awaiting two measurements
under realistic load.

**Position on 2026-09-23.** Gaps 1, 2, 3, 5 and 7 are closed. Gaps 4 and 6 are lane B's PR
#16, open. An independent audit the same day scored the repository 62.2 of 100 and found gaps
this page did not list, among them random motion failing in clear air, 5.44 FPS on a
2000 x 2000 video, and the annexure's default scenario (target starting outside the field of
view) never being run by the application. Those are round 3: `tasks/ROUND-3-PLAN.md`.
