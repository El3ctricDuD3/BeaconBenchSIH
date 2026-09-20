# Technical report: AI-based virtual camera tracking for coarse alignment of mobile FSOC terminals

SIH 2026 problem statement 26169, ISRO / Department of Space.

**Every number in this report is regenerated from a committed output file.** The
[provenance table](#appendix-a-provenance-of-every-number) names the file and the script for
each one. Verify it with `python docs/check_provenance.py`.

**Hardware for every measurement in this report.** Unless a figure says otherwise, it comes
from `baseline/`, produced on the reference machine on 2026-09-18 and reproduced on an
Ubuntu CI runner the same day. Where a figure depends on machine speed, the machine is named
at the point of use. Section 6 explains which figures those are and why it matters.

---

## Contents

1. [Problem understanding](#1-problem-understanding)
2. [System architecture](#2-system-architecture)
3. [Description of software modules](#3-description-of-software-modules)
4. [Tracking methods](#4-tracking-methods)
5. [AI methods](#5-ai-methods)
6. [Test methodology](#6-test-methodology)
7. [Performance analysis](#7-performance-analysis)
8. [Future improvements](#8-future-improvements)
- [Appendix A: provenance of every number](#appendix-a-provenance-of-every-number)
- [Appendix B: claims dropped for want of a source](#appendix-b-claims-dropped-for-want-of-a-source)

---

## 1. Problem understanding

A free space optical link carries data on a beam narrow enough that pointing, not power,
is the binding constraint. On a fixed tower that is a commissioning problem solved once. On
a moving vehicle it is a continuous one: the terminal must find the far end, point at it,
and keep pointing while the platform pitches, rolls and vibrates.

The beam is far narrower than the pointing uncertainty of a vehicle-mounted gimbal. Fine
tracking cannot acquire what it cannot already see, so something coarser has to hand it a
target that is already close. That is the job this system does. A camera watches a wide
field, finds a beacon in it, and drives a gimbal until the beacon sits near boresight,
closely enough and steadily enough that fine tracking can take over.

### What the problem statement asks for

Five performance targets define success. Four of them are properties of the algorithm. The
fifth is a property of the machine it runs on, which is a distinction this report returns to
in section 6 because it changes how the headline result should be read.

| Target | Threshold | Depends on hardware |
|---|---|---|
| Acquisition time | 2 s or less | no |
| Mean tracking error | 10 px or less | no |
| Target loss | under 5% | no |
| Re-acquisition time | 1 s or less | no |
| Throughput | 20 FPS or more | **yes** |

Four scored bands carry the marks: Functional Verification at 20%, Benchmark Performance-1
at 30%, Benchmark Performance-2 at 30%, and Technical Evaluation at 20%. The two Benchmark
bands together are 60% of the total, and Benchmark Performance-2 specifically exercises the
system against externally supplied video rather than our own rendered scene. That shaped the
architecture, and section 2 explains how.

Five deliverables are mandatory: a standalone executable, documented modular source, this
technical report at 10 to 15 pages, a user manual, and an automatically generated
performance log.

### Scope, stated before the results rather than after

This is a simulated testbed. The scene is rendered, the disturbances are injected, and the
gimbal is a model with a travel limit and a slew cap rather than a physical mount. That
licenses a claim about the *algorithm* — given frames with these statistics, the tracker
achieves these errors — and not one about a *terminal*: real optics vignette, real sensors
have fixed-pattern noise, real gimbals have backlash and resonances, and a real atmosphere is
not stationary for the length of a run.

Calibration against the annexure's parameter table, and the turbulence model section 7
validates rather than asserts, narrow that gap without closing it. Every number here is a
measurement of this software, and the honest next step is hardware in the loop, which
section 8 names.

---

## 2. System architecture

The system is a closed loop around a single moving estimate of where the beacon is.

```
   +-------------------+
   |   frame source    |   SceneFrameSource  (rendered scene, steerable)
   |                   |   ArrayFrameSource  (external video, not steerable)
   +---------+---------+
             | 640 x 480 grayscale frame
             v
   +-------------------+
   |     detector      |   candidate search, narrowed by the previous estimate
   +---------+---------+
             | measurement (x, y) + SNR, or nothing this frame
             v
   +-------------------+
   |  tracker (filter) |   constant-acceleration state, lock / loss / re-acquire
   +---------+---------+
             | estimate (x, y), lock flag
             +-------------------------------> performance log
             v
   +-------------------+
   |    controller     |   error from boresight -> pan/tilt increment
   +---------+---------+
             | clamped to the gimbal travel limit and slew cap
             v
   +-------------------+
   |   gimbal model    |
   +---------+---------+
             |
             +--> commanded motion fed back to the tracker (ego-motion compensation)
             +--> new pan/tilt handed to the frame source for the next frame
```

### The decision that shaped everything else

The frame source is an interface, not a function. `SceneFrameSource` renders the scene and
responds to pan and tilt commands. `ArrayFrameSource` replays supplied frames and does not.
The detector, the tracker and the controller are written against the interface and cannot
tell which one they are running on.

That matters because Benchmark Performance-2 is 30% of the marks and supplies pre-recorded
video. Without this split, that band would need a second system. With it, the same tracker
runs unmodified and the only difference is that the loop is left open, because a recording
does not respond to pan commands. Section 7 reports the result: 0.36 px mean error on the
external path, which meets every accuracy target.

The property the interface carries is `steerable`. The controller runs only when the source
is steerable. That single flag is what makes one codebase serve both bands.

### Sensor and optical geometry

| Quantity | Value |
|---|---|
| Sensor | 640 x 480 px |
| Field of view | 4.0 x 3.0 deg |
| Angular scale | 0.00625 deg/px, 109.08 microradian/px |
| Gimbal travel limit | plus or minus 2.5 deg |
| Slew cap | 5.0 deg/s |
| Nominal frame rate | 30 FPS |
| Run length | 20 s, 600 frames |

The angular scale is what makes the pixel target physically meaningful: ISRO's 10 px
tracking error is **1.091 mrad** at this geometry. A report that states only the pixel figure
is stating a number whose meaning depends on optics it has not disclosed.

### Control authority as a design constraint

At the 5 deg/s slew cap and 30 FPS, one frame of correction moves the beacon **26.7 px**
across the sensor. That number drives the whole tracking design. A filter that does not know
the camera moved sees 26.7 px of apparent target motion per frame that the target did not
make, and fights its own control action. Section 4 describes the compensation that removes
it.

The gimbal travel limit exists for a related reason: without a bound, a bad lock walks the
camera off the scene and the run never recovers, because nothing brings it back.

---

## 3. Description of software modules

The repository separates the algorithm from the things that measure it, and both from the
things that report on them.

**`core/fsoc_spike.py`** — the tracking path and the measurement harness. Scene rendering,
detection, tracking, control and the scenario sweep. `run()` executes one scenario and
returns its measured values; `main()` runs all eleven plus the external frame source path.
Everything else in the repository reads from this.

**`core/turbulence.py`** — Kolmogorov and von Karman phase screens with subharmonic
augmentation, and the structure-function machinery that validates them. **Validated but not
yet wired into the scenario sweep**, which still uses the annexure's contrast-and-brightness
atmosphere. Section 8 treats that as outstanding work rather than a footnote.

**`core/test_finite_screen.py`, `core/tune_subharmonics.py`** — the two experiments that
justify the turbulence settings instead of asserting them. One sweeps the subharmonic level
count; the other grows the screen at fixed sampling to test whether the residual shortfall
against theory is a bug or the finite screen. Section 7 reports both.

**`core/ai_scorer.py`** — trains the learned candidate scorer and runs all eleven scenarios
twice, classical and learned, so every improvement has its baseline beside it.

**`core/acquisition_cdf.py`** — acquisition from many random spawns across a search area much
larger than one field of view, kept separate from the eleven scenarios for the reason
section 6 gives.

**`core/make_evidence.py`** — renders tracked frames under four disturbance regimes to one
sheet.

**`reporting/performance_log.py`** — the automatic performance log, one of the five mandatory
deliverables. Writes `performance_log.json` and `performance_summary.txt` together at the end
of a run, with all seven fields the problem statement names, each carrying its unit in the
field name. The summary states each target beside the measured value and a verdict, so a
reader sees pass or fail without parsing JSON. `write_performance_log(results, outdir)` is
the entry point other components call.

**`verify.py`** — the acceptance gate. Runs the suite, compares every scenario against the
committed baseline exactly, checks the claims this report makes and the dependency allowlist,
compiles everything, and checks a branch stayed inside its own directories. CI runs this same
file, so a green local run is a green CI run.

**`docs/check_provenance.py`** — parses the provenance table, confirms every cited file
exists, fails if planned and traced claims ever differ, and reports any decimal in the prose
that no cited source accounts for.

Module line counts and file counts are deliberately not stated: they change with every commit
and would be stale before this report is read.

---

## 4. Tracking methods

### Detection

Each frame is searched for the brightest compact region consistent with a beacon. When the
tracker already holds a lock, the previous estimate narrows the search, which both costs less
and rejects distractors that a global search would accept. When there is no lock, the search
is global. The detector returns a position and a signal-to-noise figure, or nothing at all
for that frame.

Returning nothing is a normal outcome, not an error. Under salt-and-pepper noise at the
annexure maximum, frames where no candidate passes threshold are common, and the filter is
expected to coast through them.

### The filter and its state

The tracker carries a **constant-acceleration** state rather than constant-velocity. This is
a measured decision, not a default. Straight-line motion tracked at 0.09 px while circular
motion sat far worse under a constant-velocity model. That gap is a model signature: a
constant-velocity filter lags systematically on a curved path, and the lag grows with
curvature rather than with noise. Moving to a constant-acceleration state brought circular
motion in line with straight-line motion. Both figures now appear in the scenario table in
section 7 at 0.12 px and 0.09 px respectively.

### Lock, loss and re-acquisition

The tracker is either locked or not. It locks when detections agree with its prediction
consistently enough; it drops lock when they stop. Those two transitions define three of the
reported numbers:

- **acquisition time** is the first frame at which lock is achieved
- **target loss** is the fraction of frames spent unlocked
- **re-acquisition time** is the interval from dropping lock to regaining it

The performance log's **lock retention rate** is the complement of target loss. These are
defined by the transitions rather than by a separate bookkeeping path, which is why they
cannot disagree with each other.

### Ego-motion compensation

This is the single most consequential decision in the tracking path.

The filter operates in a camera-compensated frame. After the controller commands a pan and
tilt increment, that increment is converted to pixels and removed from the filter's state
before the next frame arrives. The filter therefore sees only motion the *target* made.

Without it, the 26.7 px per frame of correction authority from section 2 is presented to the
filter as target motion. The filter then predicts motion that is not there, the controller
corrects for the prediction, and the loop drives itself. The failure mode is not gradual
degradation but controller saturation: the gimbal spends most of its frames at the slew cap.
Section 7 reports saturation percentages for every scenario, and they are the diagnostic to
watch.

### Gimbal limits

Pan and tilt are clamped to plus or minus 2.5 deg, and the increment actually applied, after
clamping, is what gets fed back to the filter. Feeding back the *commanded* increment rather
than the *applied* one would desynchronise the filter from reality exactly when the gimbal is
against its stop, which is precisely when the tracker is already in trouble.

---

## 5. AI methods

### What the learned component is, and what it is not

It is a **candidate scorer**. When the detector produces possible beacon positions, the
scorer ranks them. It does not replace the detector, the filter or the controller, and it
does not produce positions of its own. This scope is deliberate: the tracking loop's
behaviour stays analysable, and the learned part can be removed without the system ceasing
to function. The classical path is not a fallback that was left in; it is the baseline that
every learned number is reported against.

### Training

The scorer is trained on data generated by the same simulator, labelled by the known ground
truth. Training accuracy is **0.997**.

That number should be read with suspicion, and the report states so rather than quoting it
as a result. Accuracy on a self-generated set with known labels measures whether the model
can fit the data, not whether it helps. The evidence that it helps is the A/B below.

### The A/B against the classical baseline

Both arms run all eleven scenarios. Eight of the eleven are unchanged to three decimal
places, which is itself a useful finding: the scorer does not perturb cases the classical
detector already handles. Three change.

**Tracking error alone would misrepresent this result, so target loss is shown beside it.**
Mean error is computed over locked frames only, so a scorer that declines to lock reports a
smaller error over a smaller sample. Reading the two columns together is the only way to tell
an accuracy gain from a shrinking denominator.

| Scenario | Classical err | Learned err | Classical loss | Learned loss | Targets |
|---|---|---|---|---|---|
| Salt and pepper 10% (annexure maximum) | 11.685 px | **3.585 px** | 2.0% | **3.8%** | 10 px, under 5% |
| Random walk, lowlight | 39.032 px | 28.273 px | 11.3% | **22.0%** | 10 px, under 5% |
| Compound worst case | 420.074 px | 41.814 px | 13.0% | **94.7%** | 10 px, under 5% |
| Scenarios meeting all targets | **7 of 11** | **8 of 11** | — | — | — |

**One scenario is genuinely converted, and it is the first row.** Salt and pepper at the
annexure maximum goes from failing at 11.685 px to passing at 3.585 px while target loss
rises only from 2.0% to 3.8%, staying inside the 5% target. Error down threefold on a sample
that barely moved is a real gain, in exactly the regime the annexure singles out.

**The compound worst case is not a tenfold improvement, and must not be read as one.** Target
loss rises from 13.0% to **94.7%**, which means the learned arm holds lock on roughly **32 of
600 frames**. The 41.814 px is the error over those 32 frames. It fell because the sample
shrank, not because tracking improved. Re-acquisition on that scenario is **10.433 s** against
a 1 s target, ten times over. By every measure other than the one the error column reports,
the learned arm does worse here than the classical one.

What it actually is, stated as the engineering decision it is: **designed abstention.** A
coarse-alignment stage exists to hand fine tracking a target that is already close. One that
is confidently wrong is worse than one that declines to lock, because a confident wrong
position is acted on. The classical arm at 420.074 px and 13.0% loss is exactly confidently
wrong: it keeps lock and reports a position most of a frame from the truth. The learned arm
mostly refuses. That is defensible behaviour at the edge of the envelope and arguably the
safer failure mode, but it is abstention, not accuracy, and this report does not bank it as
accuracy.

Random walk under low light is the same shape at smaller scale: error down 28% while loss
nearly doubles, 11.3% to 22.0%. Both remain failures against the 10 px and 5% targets.

The pattern is consistent with what the scorer does. It helps where the classical detector is
confused by impulsive noise into picking the wrong candidate, it changes nothing in the eight
scenarios where candidate selection was never the limiting factor, and where the scene is
degraded past the point of reliable detection it declines rather than guesses.

---

## 6. Test methodology

### The scenario grid

Eleven scenarios vary motion type, atmosphere, sensor noise, impulsive noise, platform
vibration, frame jitter and beacon spot size. Where the annexure specifies a maximum, the
scenario uses the annexure's maximum rather than a value we chose: salt and pepper at 10%,
jitter at 20 px/frame, platform motion at 20 px/frame. One scenario, `WORST CASE all-max`,
applies every maximum simultaneously. It is not expected to pass, and section 7 reports that
it does not.

A twelfth run, `prerendered handoff`, drives the tracker from `ArrayFrameSource` to exercise
the Benchmark Performance-2 path.

Each scenario runs 600 frames, 20 s of simulated time at the nominal 30 FPS.

### Determinism, and why comparison is exact

The simulation is seeded. The same eleven scenarios produced identical values on Windows and
on an Ubuntu CI runner on 2026-09-18, to the last decimal place. Because of that, `verify.py`
compares every scenario against `baseline/scenario_baseline.json` **exactly**, not within a
tolerance. Any drift at all is therefore a real behavioural change rather than noise, and the
check says so instead of leaving a reader to guess whether a small difference matters.

### Acquisition is measured separately, and why

The eleven scenarios measure tracking once the beacon has been found, and they spawn it
within or near the initial field of view. That is the right measurement for tracking error
and lock retention, and the wrong one for acquisition, because it never exercises a search.

Full-screen acquisition is therefore its own experiment: 500 random spawns over a 2000 px,
12.5 deg search area, using an expanding-square search with 15% tile overlap, run in two
search configurations paired on the same 500 seeds so that a change in the search is not
confused with luck in the spawns. This is the harder and more honest question, and section 7
reports that the system does not meet ISRO's acquisition target under either.

**Searching at a wider field is a third experiment**, 120 seeded spawns per cell, every cell at
the 10 deg/s cap. Widening the field changes the optics and the search path together, because
the tiling is derived from the field: 25 waypoints at 4 deg become 9 at 12.5 deg, where the
first tile already covers the screen and the rest are never walked. It reports the lock in the
4 deg tracking configuration **after handover**, not the detection at the wide field. One
unknown in it was swept rather than assumed: the 18-count background pedestal splits between
sky, which scales with pixel solid angle as the field widens, and dark plus read noise, which
does not. Nothing states that split, so it was swept from all-dark to all-sky in every cell
rather than invented, and it proved inert. "We swept it and it did not matter" is a stronger
answer than any assumed value.

### The hardware caveat, stated before the results

**Four of ISRO's five targets are machine-independent. The fifth is not.** Acquisition time,
tracking error, target loss and re-acquisition time are properties of the algorithm and
reproduce to the last decimal across operating systems and across loaded and unloaded
machines. Throughput is a property of the machine.

This is not a technicality. It changes the headline number:

| Machine | Measured throughput | Scenarios meeting all five targets |
|---|---|---|
| Ubuntu CI runner, quiet, 2026-09-18 | 84 to 100 FPS | **7 of 11** |
| Developer laptop under load, 2026-09-18 | **13.8 FPS** on two scenarios | **6 of 11** |

On a machine slow enough that two scenarios fall below 20 FPS, those two scenarios fail the
throughput target and the headline becomes 6 of 11. **An evaluator running this on modest or
loaded hardware should expect that, and should find it stated here rather than discover it.**

The project handles this by separating the two kinds of number rather than blending them:

- `baseline/scenario_baseline.json` stores `null` for throughput on every scenario. It is not
  compared at all, because an exact comparison of a machine-dependent number would fail for
  reasons that have nothing to do with the code.
- The count of targets met in the baseline, `det_met`, counts **four** targets, not five, and
  the file says so in its own note.
- `verify.py` reports throughput locally and enforces it only in CI, where the machine is
  quiet. CI enforces a 60 FPS floor, chosen to leave headroom against the runner's measured
  84 to 100 while still catching a serious regression.

So the "7 of 11" figure in section 7 is precisely: seven scenarios meet all four
machine-independent targets, and on hardware fast enough to sustain 20 FPS they meet the
fifth as well. Stated that way it is reproducible on any machine. Stated as a bare "7 of 11"
it is not, which is why this report does not state it that way.

The single developer-laptop measurement in this report is the 13.8 FPS in the table above,
and it appears there as a warning about hardware dependence rather than as a performance
result. No laptop figure is used anywhere to support a claim about how well the system
performs. Such figures are not comparable between machines, and quoting one as a result
would invite exactly the discrepancy this section exists to prevent.

### The acceptance gate

`verify.py` is the single command. It runs the scenario suite, compares against the baseline
exactly, checks the claims this report makes, checks the dependency allowlist, compiles
everything, and checks lane boundaries. A green run proves the measured values have not
moved and the published failures are still published. It does not prove the simulation
resembles a real terminal; nothing in this repository proves that, and section 1 says so.

---

## 7. Performance analysis

### The full scenario table

Every value below is reproduced from `baseline/scenario_baseline.json`. Errors are in pixels,
times in seconds, loss and saturation in percent. "Met" counts the four machine-independent
targets; see section 6.

| Scenario | Acq | Mean err | p95 | Max | Loss | Reacq | Sat | Met |
|---|---|---|---|---|---|---|---|---|
| baseline clear circular | 0.07 | 0.12 | 0.52 | 2.70 | 4.33 | 0.80 | 1.4 | 4/4 |
| straight line, haze | 0.07 | **0.09** | 0.26 | 1.15 | 4.33 | 0.80 | 1.4 | 4/4 |
| figure8, rain | 0.07 | 0.44 | 2.01 | 7.32 | 4.33 | 0.80 | 0.3 | 4/4 |
| random walk, lowlight | 0.07 | *39.03* | 143.07 | 406.60 | *11.33* | 0.03 | 22.4 | 2/4 |
| fog + poisson | 0.07 | 0.36 | 1.39 | 4.84 | 4.33 | 0.80 | 1.4 | 4/4 |
| salt&pepper 10% (annexure max) | 0.07 | *11.68* | 60.26 | 451.60 | 2.00 | 0.03 | 6.1 | 3/4 |
| jitter 20px/frame (max) | 0.07 | *10.86* | 27.52 | 50.23 | *6.00* | 0.03 | 1.4 | 2/4 |
| platform 20px/frame (max) | 0.07 | 3.41 | 5.02 | 27.84 | 4.33 | 0.80 | 1.7 | 4/4 |
| small spot 5px | 0.07 | 0.16 | 0.67 | 3.10 | 4.33 | 0.80 | 1.4 | 4/4 |
| large spot 20px | 0.07 | 0.21 | 0.62 | 2.92 | 4.33 | 0.80 | 1.4 | 4/4 |
| **WORST CASE all-max** | 0.07 | ***420.07*** | 816.49 | 1106.95 | ***13.00*** | 0.03 | ***92.0*** | 2/4 |
| prerendered handoff (external) | 0.07 | 0.36 | 1.63 | 6.48 | 4.33 | 0.80 | 0.0 | 4/4 |

Seven of the eleven grid scenarios meet all four machine-independent targets. Four do not,
and they are discussed below rather than averaged away.

### What passes, and by how much

Acquisition is **0.07 s** in every scenario against a 2 s target, a margin of nearly thirty
times. This is expected rather than impressive: the eleven scenarios spawn the beacon in or
near the initial field of view. The harder acquisition question is answered below and the
answer is worse.

Best mean tracking error is **0.09 px** on straight-line motion under haze, against a 10 px
target. In angle that is roughly 10 microradian against a 1.091 mrad target. Re-acquisition
after a forced dropout is **0.80 s** against a 1 s target, with the qualification that the
margin is 20% and the measurement is of a single dropout per run.

### Benchmark Performance-2, the external frame source

The `prerendered handoff` row is the tracker driven by `ArrayFrameSource`: the same detector,
filter and logging, consuming frames it did not render. Mean error **0.36 px**, p95 1.63 px,
max 6.48 px, loss 4.33%, and all four machine-independent targets met.

Controller saturation on that row is **0.0%**, and the reason is worth stating because it is
a finding rather than a good result. That path runs **open-loop**. A pointing loop cannot be
closed around pre-recorded video, because the recording does not respond to pan commands;
commanding the gimbal produces no change in the next frame, the error does not fall, and the
controller drives to its limit. Running the path open-loop is the correct handling, and it is
the reason this band produces a usable number at all.

### The two results that miss ISRO's targets

These are published deliberately. A stated limit is a design specification; an unstated one
is a failure discovered on stage.

**Full-screen acquisition does not meet the 2 s target.** Over 500 random spawns across the
full 2000 px search area, in two search configurations paired on identical seeds, and then at
a search field wider than the tracking field:

| Search configuration | Within 2 s | Median | p90 | p95 | Timed out | Spawns |
|---|---|---|---|---|---|---|
| Baseline: 5 deg/s, fixed grid | **29.8%** | **3.750 s** | 12.603 s | 13.800 s | 0 | 500 |
| 10 deg/s, half-tile offset on alternate passes | **49.4%** | **2.033 s** | 6.867 s | 7.267 s | 0 | 500 |
| **12.5 deg search field at 10 deg/s, then handover to 4 deg** | **89.2%** | **0.167 s** | — | — | 0 | 120 per cell |

The faster search is one configuration change the annexure permits outright: its parameter
table gives max pan and tilt speed as 5 to 10 deg/s, user-defined, with 5 as the default.
Paired over the same spawns it made 429 faster, 10 slower and 61 unchanged. **At a single
field it still fails the target:** half those spawns miss 2 s and the median is still above
it. A large improvement on a number that does not pass is reported as one.

**Two figures published here on 2026-09-02 were wrong, one of them in our favour.** They are
corrected rather than dropped, so that a reader of that version can see what moved.

The first was a defect reported as a property: 169 of 500 spawns were said never to acquire
inside the 25 s budget. The tile grid generated 25 waypoints, of which 10 sat at plus or
minus 6.800 deg, outside the camera's plus or minus 6.250 deg pan and tilt travel limit. The
search advanced only on arriving within 0.05 deg of its current waypoint, so a waypoint
beyond the travel limit could never be reached and the search stalled on it for the rest of
the run. Clamping the waypoints to the travel limit, with nothing else changed, over 40
seeds: timeouts fall from 13 of 40 to 0 of 40 while the count acquiring within 2 s stays
identical at 16 of 40. The tail goes to zero and the fast path does not move, which is what
makes this a cause rather than a correlation.

The second was a true number over the wrong population. That version's median of 2.367 s, p90
of 5.1 s and p95 of 5.633 s were computed over acquired runs only, so they excluded the third
of runs that never finished and described the best two thirds. Every figure above covers all
500 runs, and on that basis the baseline median is 3.750 s, not 2.367 s.

The distribution is **bimodal**, and splitting it explains why:

| Spawn location | Runs | Baseline median | 10 deg/s median |
|---|---|---|---|
| Inside the initial field of view | 53 | **0.067 s** | **0.067 s** |
| Outside the initial field of view | 447 | **4.600 s** | **2.533 s** |

If the beacon is already in frame, acquisition is immediate and neither configuration changes
that. If it is not, the expanding square search dominates, because the field of view is 4 deg
inside a 12.5 deg area. That is where the faster slew and the offset passes buy their
improvement, and it is a search-strategy limit rather than a detection limit.

**The third row is the one that changes the answer.** The annexure lists camera field of view
as user-defined, with 4 x 3 deg only the default, so the coarse stage may search wide and
narrow to the 4 deg tracking field once locked. At 12.5 deg the whole screen is one frame and
acquisition stops being a search and becomes a detection.

Its time is the lock in the 4 deg tracking configuration **after handover**, not the detection
at the wide field: a detection that cannot be reproduced once narrowed is not an acquisition,
because handing over to fine pointing is what the coarse stage is for. **It still does not meet
the target for every spawn**, and roughly one spawn in nine misses 2 s. The 4 deg control in
that experiment reads 42.5% against the 49.4% above; the sample is smaller and the two-stage
runner re-initialises the tracker at handover even when neither field changes, so it is a
consistency check and not a reproduction.

The sky background was swept rather than assumed, and it did not move the result: at 4, 8 and
12.5 deg alike the figures are identical from an all-dark pedestal to an all-sky one. What it
costs is margin rather than acquisition. An all-sky pedestal at 12.5 deg drives the background
to 176 counts, leaving 79 below saturation and cutting usable contrast from 39.5 to 13.2 SNR
against a detector floor of 5.0. The margin shrinks threefold and the conclusion survives its
own worst case.

**The compound worst case fails.** With every disturbance at its annexure maximum
simultaneously, mean tracking error is **420.07 px** against a 10 px target, target loss is
**13.00%** against a 5% target, and controller saturation is **92.0%**.

That saturation figure is the explanation rather than an extra symptom. At 92% the gimbal is
at its slew cap for nine frames in ten. The controller is no longer regulating; it is
commanding maximum correction almost continuously and still not keeping up. Mean error of
420.07 px on a 640 px wide sensor means the estimate is most of a frame away from the truth,
so the system is not tracking the beacon in that scenario in any useful sense. It is the
boundary of the operating envelope, and it is reported as such. The learned scorer reports
41.814 px on this scenario, which looks like a tenfold improvement and is not one: its target
loss is 94.7%, so that error is measured over roughly 32 of 600 frames. Section 5 sets out
why that is abstention rather than accuracy.

### Turbulence: validated, not asserted

The phase screen generator is checked against Kolmogorov theory, D(r) = 6.88 (r/r0)^(5/3).
Two experiments, both seeded and both reproducible.

The subharmonic sweep sets the level count by measurement:

| Subharmonic levels | Mean ratio to theory | Fitted exponent |
|---|---|---|
| 0 | 0.574 | 1.444 |
| 2 | 0.796 | 1.586 |
| **5** | **0.923** | **1.643** |

Five levels comes closest to unity. Theory gives an exponent of 5/3, or 1.667.

The finite-screen experiment then asks whether the residual shortfall is a bug. Kolmogorov
theory assumes an infinite outer scale; a simulated screen of finite extent cannot carry
power at scales beyond its own size, so it *must* fall short, and the shortfall *must* shrink
as the screen grows. Growing the screen at fixed sampling and a fixed evaluation band:

| Screen | L/r0 | Mean ratio | Fitted exponent |
|---|---|---|---|
| 0.64 m | 12.8 | 0.832 | 1.610 |
| 1.28 m | 25.6 | 0.843 | 1.601 |
| 2.56 m | 51.2 | 0.861 | 1.616 |
| **5.12 m** | **102.4** | **0.950** | **1.652** |

The ratio rises toward 1.0 as the screen grows, and the fitted exponent reaches **1.652**
against a theoretical **1.667**, within **0.9%**. That is the signature of a finite outer
scale in a bounded simulation, not an error in the generator. Had the ratio stayed flat as
the screen grew, the conclusion would have been the opposite, and the experiment was designed
so that it could have come out that way.

**This generator is not yet wired into the scenario table.** The eleven scenarios still use
the annexure's contrast-and-brightness atmosphere model. The validation above is therefore
evidence about `turbulence.py`, not about the errors in the scenario table. Section 8 treats
that as the outstanding work it is.

### Summary of the evidence

| Claim | Evidence | Verdict |
|---|---|---|
| Tracks to well within 10 px in benign and moderate conditions | 7 of 11 scenarios, best 0.09 px | supported |
| Works on externally supplied video | 0.36 px, 4 of 4 targets, open-loop | supported |
| Re-acquires within 1 s | 0.80 s | supported, 20% margin |
| Acquires within 2 s from an arbitrary position | 29.8% to 49.4% at a single field; 89.2%, median 0.167 s, searching at 12.5 deg and handing over | **not met for every spawn**, one in nine misses |
| Survives all disturbances at maximum simultaneously | 420.07 px, 92.0% saturation | **not supported** |
| Turbulence model matches Kolmogorov theory | exponent 1.652 vs 1.667 | supported, model not yet in use |
| Sustains 20 FPS | hardware-dependent, see section 6 | conditional |
| The learned scorer improves on the classical baseline | 1 of 11 scenarios converted, 8 unchanged; the worst-case error drop is abstention at 94.7% loss, not accuracy | **partially supported** |

---

## 8. Future improvements

Ordered by marks at stake rather than by ease.

### The last ninth of the acquisition gap

Acquisition was the largest gap in this report and is no longer, but 89.2% is not 100%: about
one spawn in nine still takes longer than 2 s to lock after handover. At a 12.5 deg search
field the whole screen is in frame, so the search is no longer the limit, and where that last
ninth goes has not been measured. Naming it needs an instrumented run, not an argument.

### Wiring the validated turbulence model into the scenario table

`turbulence.py` is validated to within 0.9% of the theoretical exponent and is imported only
by its own two experiments. The scenario sweep does not use it. Until it does, this project's
atmospheric claims rest on the annexure's simpler model, and the validation demonstrates the
quality of a component that is not on the measured path.

Wiring it in will change the numbers in section 7, and probably for the worse, since a
physically modelled atmosphere is harsher than a contrast adjustment. That is the point of
doing it.

### Multiple simultaneous targets

The annexure says "one or more moving targets" and its functional objective uses the verb
"identifies". **Neither is implemented.** The system tracks exactly one beacon and does not
identify it among several. This is a gap against a stated clause, not a refinement, and it is
listed here rather than omitted because an evaluator reading the annexure will look for it.

### Hardware in the loop

Everything in this report is measured against a simulator. The disturbances are injected with
known statistics and the gimbal is a model. The honest next step is a physical camera on a
real mount observing a real beacon, which would test the things a simulation cannot: optical
vignetting, fixed-pattern sensor noise, gimbal backlash and resonance, and an atmosphere that
is not stationary for the length of a run.

We expect the tracking errors to be worse and the failure modes to be different. Publishing
the simulated numbers first, with their limits stated, is what makes that comparison
meaningful when it happens.

### What would change our minds

The compound worst case fails at 92% controller saturation. If a faster control loop or a
higher slew cap brought saturation down without improving mean error, the problem is not
control authority and the detector would be the place to look. That experiment is cheap and
has not been run. It is the next thing we would do.

---

## Appendix A: provenance of every number

Every numeric claim in this report appears below with the file it comes from and the script
that produced that file. A claim with no traceable source is deleted from the report rather
than marked TODO; see [Appendix B](#appendix-b-claims-dropped-for-want-of-a-source).

```bash
python docs/check_provenance.py
```

confirms every cited file exists, that the count of planned claims equals the count of traced
ones, and that every decimal value written in sections 1 to 8 appears either in this table or
in a file this table cites. That last check is what stops a number being typed into the prose
and never recorded here; it covers decimals only, because integers in ordinary prose would
produce more false alarms than findings.

### Specification constants

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| SPEC-1 | Acquisition time target, 2 s or less | `core/fsoc_spike.py` | problem statement, encoded as `TARGETS` |
| SPEC-2 | Tracking error target, 10 px or less | `core/fsoc_spike.py` | problem statement, encoded as `TARGETS` |
| SPEC-3 | Target loss target, under 5% | `core/fsoc_spike.py` | problem statement, encoded as `TARGETS` |
| SPEC-4 | Re-acquisition target, 1 s or less | `core/fsoc_spike.py` | problem statement, encoded as `TARGETS` |
| SPEC-5 | Throughput target, 20 FPS or more | `core/fsoc_spike.py` | problem statement, encoded as `TARGETS` |
| SPEC-6 | Four scored bands and weights, 20 / 30 / 30 / 20 | `README.md` | specification annexure, transcribed |
| SPEC-7 | Five mandatory deliverables, report 10 to 15 pages | `briefs/BRIEF-lane-C-report-and-logs.md` | problem statement, quoted verbatim |

### Geometry and configuration

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| GEO-1 | Sensor 640 x 480 px | `baseline/performance_log.json` | `core/make_evidence.py` |
| GEO-2 | Field of view 4.0 x 3.0 deg | `baseline/performance_log.json` | `core/make_evidence.py` |
| GEO-3 | 0.00625 deg per pixel | `baseline/performance_log.json` | `core/make_evidence.py` |
| GEO-4 | 109.08 microradian per pixel | `baseline/performance_log.json` | `core/make_evidence.py` |
| GEO-5 | Slew cap 5.0 deg/s | `baseline/performance_log.json` | `core/make_evidence.py` |
| GEO-6 | The 10 px target equals 1.091 mrad | `baseline/performance_log.json` | `core/make_evidence.py` |
| GEO-7 | Nominal frame rate 30 FPS | `core/fsoc_spike.py` | `FPS_NOMINAL`, a declared constant |
| TRK-1 | 26.7 px per frame of correction authority at the slew cap | `core/fsoc_spike.py` | computed and printed by `main()` |
| TRK-2 | Gimbal travel limit plus or minus 2.5 deg | `core/fsoc_spike.py` | `GIMBAL_LIMIT_DEG`, a declared constant |

### Measured tracking results

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| PERF-TABLE | The full 12-scenario table, every field, reproduced verbatim | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-1 | 7 of 11 scenarios meet all four machine-independent targets | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-2 | Best mean tracking error 0.09 px | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-3 | Acquisition time 0.07 s in every scenario | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-4 | Re-acquisition 0.80 s against a 1 s target | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-5 | External frame source, mean error 0.36 px | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-6 | External frame source meets all four deterministic targets | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-7 | Compound worst case fails at 420.07 px | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-8 | Compound worst case, 92.0% controller saturation | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-9 | Compound worst case, 13.00% target loss | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-10 | Salt and pepper at the annexure maximum, 11.68 px classical | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-11 | External frame source controller saturation 0.0%, open-loop | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-12 | Circular motion 0.12 px under the constant-acceleration state | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |

### Acquisition over the full screen

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| CDF-1 | 500 random spawns, both arms paired on identical seeds; all 500 acquired and 0 timed out beyond 25 s, in both arms | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-2 | Search area 2000 px, 12.5 deg, expanding square with 15% tile overlap | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-3 | Baseline arm, 5 deg/s: 29.8% within the 2 s target, 149 of 500 | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-4 | Baseline arm, over all 500 runs: median 3.750 s, 90th percentile 12.603 s, 95th percentile 13.800 s, slowest 22.767 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-5 | Improved arm, 10 deg/s with a half-tile offset on alternate passes: 49.4% within 2 s, 247 of 500 | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-6 | Improved arm: median 2.033 s, 90th percentile 6.867 s, 95th percentile 7.267 s, slowest 11.833 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-7 | Paired over the same 500 spawns: 429 faster, 10 slower, 61 unchanged | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-8 | Spawned inside the initial FOV: 53 runs, median 0.067 s in both arms. Outside: 447 runs, median 4.600 s baseline and 2.533 s improved | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-9 | The waypoint defect: 10 of 25 waypoints at plus or minus 6.800 deg against a plus or minus 6.250 deg travel limit, arrival tolerance 0.05 deg; clamped, 13 of 40 timeouts become 0 of 40 with 16 of 40 within 2 s unchanged | `tasks/TASK-C5.md` | measured and recorded by lane A under TASK-A1 |
| CDF-10 | Superseded 2026-09-02 figures, computed over acquired runs only: median 2.367 s, 90th percentile 5.1 s, 95th percentile 5.633 s, 169 of 500 timed out | `tasks/TASK-C5.md` | withdrawn; that run is superseded and not regenerable |

### Searching at a wider field, then handing over

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| WFA-1 | Nine cells, 120 seeded spawns each at a 10 deg/s cap, no timeouts; tiling follows the field, 25 waypoints at 4 deg and 9 at 12.5 deg | `baseline/wide_fov_acquisition.json` | `core/wide_fov_acquisition.py` |
| WFA-2 | 12.5 deg field: 89.2% within 2 s, median 0.167 s, timed after handover to the 4 deg tracking field | `baseline/wide_fov_acquisition.json` | `core/wide_fov_acquisition.py` |
| WFA-3 | 8.0 deg field: 60.8%, median 1.533 s. 4.0 deg control: 42.5%, median 2.600 s, a consistency check and not a reproduction | `baseline/wide_fov_acquisition.json` | `core/wide_fov_acquisition.py` |
| WFA-4 | Sky fraction swept 0.0 to 1.0, identical in every cell; all-sky at 12.5 deg gives background 176 counts and usable contrast 13.2 SNR against 39.5 all-dark, detector floor 5.0 | `baseline/wide_fov_acquisition.json` | `core/wide_fov_acquisition.py`, `snr()` |

### Learned scorer, always beside its classical baseline

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| AI-1 | Training accuracy 0.997 | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-2 | Classical scorer, 7 of 11 scenarios meet all targets | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-3 | Learned scorer, 8 of 11 scenarios meet all targets | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-4 | Salt and pepper 10%, classical 11.685 px | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-5 | Salt and pepper 10%, learned 3.585 px | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-6 | Compound worst case, classical 420.074 px | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-7 | Compound worst case, learned 41.814 px, still failing | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-8 | Random walk lowlight, classical 39.032 px | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-9 | Random walk lowlight, learned 28.273 px, still failing | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-10 | Eight of eleven scenarios unchanged by the scorer, on error, loss and re-acquisition | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-11 | Salt and pepper 10% target loss, classical 2.0%, learned 3.8% | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-12 | Random walk lowlight target loss, classical 11.3%, learned 22.0% | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-13 | Compound worst case target loss, classical 13.0%, learned 94.7% | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-14 | Compound worst case re-acquisition, learned arm 10.433 s against a 1 s target | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-15 | The learned arm holds lock on roughly 32 of 600 frames in the worst case | `baseline/ai_scorer_results.json` | derived from AI-13 at 600 frames per scenario |

### Turbulence validation

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| TUR-1 | Finite-screen table, four grid sizes, ratio and fitted exponent | `docs/sources/turbulence-finite-screen.txt` | `core/test_finite_screen.py` |
| TUR-2 | Mean ratio to theory 0.950 at a 5.12 m screen | `docs/sources/turbulence-finite-screen.txt` | `core/test_finite_screen.py` |
| TUR-3 | Fitted exponent 1.652 at a 5.12 m screen | `docs/sources/turbulence-finite-screen.txt` | `core/test_finite_screen.py` |
| TUR-4 | Kolmogorov theoretical exponent 5/3, 1.667 | `docs/sources/turbulence-finite-screen.txt` | `core/test_finite_screen.py` |
| TUR-5 | Fitted exponent within 0.9% of theory | `docs/sources/turbulence-finite-screen.txt` | derived from TUR-3 and TUR-4 |
| TUR-6 | Subharmonic level sweep, 0 to 8 levels, ratio and exponent | `docs/sources/turbulence-subharmonics.txt` | `core/tune_subharmonics.py` |
| TUR-7 | 5 subharmonic levels closest to unity, ratio 0.923, exponent 1.643 | `docs/sources/turbulence-subharmonics.txt` | `core/tune_subharmonics.py` |
| TUR-8 | Kolmogorov structure-function constant 6.88 in D(r) = 6.88 (r/r0)^(5/3) | `core/turbulence.py` | `theoretical_D()`, the literature value |

### Hardware dependence of the throughput target

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| HW-1 | Four of five targets are machine-independent; the baseline counts four | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| HW-2 | CI runner measured 84 to 100 FPS on 2026-09-18 | `.github/workflows/regression.yml` | recorded by lane A in the workflow |
| HW-3 | A loaded laptop dropped to 13.8 FPS on two scenarios, 2026-09-18 | `tasks/TASK-C3.md` | measured and recorded by lane A |
| HW-4 | On such hardware the headline moves from 7 of 11 to 6 of 11 | `tasks/TASK-C3.md` | measured and recorded by lane A |
| HW-5 | Throughput is stored as null per scenario and never compared exactly | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |

### Test methodology and the performance log

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| TST-1 | 11 disturbance scenarios plus the external-frame-source path | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| TST-2 | 600 frames per scenario | `baseline/performance_log.json` | `core/make_evidence.py` |
| TST-3 | 20 s simulated duration per scenario | `core/fsoc_spike.py` | `Scenario.duration_s`, a declared default |
| TST-4 | Acquisition measured over 500 spawns, separately from tracking | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| TST-5 | The acceptance gate and the checks it runs, in order | `verify.py` | the script itself |
| TST-6 | CI enforces a 60 FPS floor | `.github/workflows/regression.yml` | declared in the workflow |
| LOG-1 | The log emits all seven fields the problem statement names | `reporting/performance_log.py` | `ISRO_REQUIRED_FIELDS` |
| GAP-1 | Six known gaps, recorded and numbered | `README.md` | maintained by lane A |

---

## Appendix B: claims dropped for want of a source

Listed so the decision is visible and reversible rather than silent.

| Claim considered | Why it was dropped |
|---|---|
| Controller saturation fell from 92% to under 3% with ego-motion compensation | `core/README.md` prose only. Describes a pre-fix state of the code that no committed output file holds and no current script regenerates. |
| Mean error fell from 113.95 px to 0.12 px with ego-motion compensation | As above. The 0.12 px end point is traceable (`PERF-12`); the 113.95 px starting point is not. |
| Circular-path error fell from 33.90 px to 0.12 px with a constant-acceleration state | As above. Section 4 therefore describes the defect qualitatively and quotes only the traceable end points. |
| Closing the loop around pre-recorded video gave 87% saturation | `core/README.md` prose only. The open-loop result is traceable (`PERF-5`, `PERF-11`); the closed-loop comparison is not. |
| Throughput of 22 to 41 FPS, or any figure measured on a developer laptop | Not comparable between machines. Section 6 cites the CI runner and the recorded slow-hardware measurement instead (`HW-2`, `HW-3`). |
| Module line counts or a count of files in `core/` | Changes with every commit, so it would be stale before this report is read. |

Recovering the first four requires committing the output that produces them. Three are
before-and-after measurements of code that no longer exists in the "before" state, so
reproducing them means re-running a reverted build. That is lane A's call; until then this
report describes those defects qualitatively, which needs no number.
