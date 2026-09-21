# What we cannot do yet, read against ISRO's own scoring table

Written 2026-09-21, after re-reading the annexure against the merged code rather than
against memory. Every gap below is quoted from the annexure and confirmed by running or
grepping the repo, not inferred.

The project looked finished. It is not, and one of these is serious.

---

## The scoring table, and where we actually stand

| band | weight | what the annexure says it scores | our state |
|---|---|---|---|
| Functional Verification | 20% | implementation of all mandatory functions, operational success, GUI | GUI and executable ship. **Two listed parameters unimplemented**, see gaps 4 and 5 |
| Benchmark Performance-1 | 30% | execution of the scenario, **log of centroiding error**, automatically generated performance logs | Performance logs ship. **No per-frame centroiding log**, gap 2. **Cannot load a supplied scenario**, gap 3 |
| Benchmark Performance-2 | 30% | comparison of centroiding error with predefined error values, RMSE and timing parameters | **Cannot read an .mp4 at all**, gap 1 |
| Technical Evaluation | 20% | problem understanding, architecture, algorithms, AI and CV, novelty, documentation, Q&A | Report 15 pages, manual complete |

---

## Gap 1, critical: we cannot read an .mp4. This is 30% of the marks.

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

---

## Gap 2: no per-frame centroiding log, and it is named in both benchmark bands

Benchmark Performance-1 criterion 2 is, verbatim, **"Log of Centroiding error"**. Benchmark
Performance-2 criterion 1 is **"Comparison of Centroiding error with predefined error
values"**.

Our performance log emits per-run summaries only: `err_mean_px`, `err_max_px`, `err_p95_px`,
`loss_pct`, and the rest. Confirmed by reading `baseline/performance_log.json`: there is no
per-frame series in it.

A summary cannot be compared against predefined per-frame values. This affects the scoring of
**60% of the total**, and it is the cheapest gap on this page to close.

---

## Gap 3: we cannot load a scenario somebody else defines

Benchmark Performance-1: **"Each team will be given few scenarios."**

Our eleven scenarios are hardcoded in `scenarios()`. The GUI selects among them by index,
`--scenario 0..10`. There is no path that reads a scenario definition from a file. If an
evaluator describes a scenario at the finale, we would be editing Python in front of them.

---

## Gap 4: target shape. The annexure's default is a square; we only draw a Gaussian spot

Parameter table row 9: **"Target Shape: User-defined, Remarks: Default Square."**

We render a sub-pixel Gaussian. That is the physically right model for a point source and the
report defends it well, but "user-defined with a square default" is a listed parameter under
a band that scores "implementation of all mandatory functions". Supporting both costs very
little and removes an easy deduction.

---

## Gap 5, minor: optional motion types

Row 12: **"Motion: Selectable, at least four: Straight Line, Circular, Figure of 8, Random.
Optional: Spiral, Sinusoidal, User-defined."**

We have exactly the four mandatory ones. Spiral and sinusoidal are explicitly optional, so
this is upside, not a deduction. Cheap to add once gap 3 makes motion loadable.

---

## Ranked by marks at risk, which is the order to do them in

| # | gap | band at risk | effort |
|---|---|---|---|
| 1 | `.mp4` ingest | **30%**, and it is the band we boast about | 1 day |
| 2 | per-frame centroid log and BP-2 export | named in **60%** | half a day |
| 3 | load an external scenario spec | 30% | half a day |
| 4 | GUI opens a video, executable bundles the decoder | 20%, and it is the live demo | half a day |
| 5 | square target shape | 20% | 2 hours |
| 6 | display frame rate | demo quality, not a scored target | half a day |
| 7 | spiral and sinusoidal motion | upside only | 1 hour |

Seven days, three people. This fits with room to spare, which is the only reason gap 1 is
survivable.
