# Technical report: AI-based virtual camera tracking for coarse alignment of mobile FSOC terminals

SIH 2026 problem statement 26169, ISRO / Department of Space.

**Every number in this report is regenerated from a committed output file.** The
[provenance table](#appendix-a-provenance-of-every-number) names the file and the script for
each one; `python docs/check_provenance.py` verifies it.

**Hardware.** Unless a figure says otherwise it comes from `baseline/`, produced on the
reference machine on 2026-09-18 and reproduced on an Ubuntu CI runner the same day. Where a
figure depends on machine speed the machine is named at the point of use, and section 6
explains which figures those are.

---

## Contents

[1. Problem understanding](#1-problem-understanding) / [2. System architecture](#2-system-architecture) / [3. Software modules](#3-description-of-software-modules) / [4. Tracking methods](#4-tracking-methods) /
[5. AI methods](#5-ai-methods) / [6. Test methodology](#6-test-methodology) / [7. Performance analysis](#7-performance-analysis) / [8. Future improvements](#8-future-improvements) /
[Appendix A: provenance of every number](#appendix-a-provenance-of-every-number) / [Appendix B: claims dropped for want of a source](#appendix-b-claims-dropped-for-want-of-a-source)

## 1. Problem understanding

A free space optical link carries data on a beam narrow enough that pointing, not power, is
the binding constraint. On a fixed tower that is a commissioning problem solved once; on a
moving vehicle it is continuous, because the terminal must find the far end and keep pointing
while the platform pitches, rolls and vibrates. The beam is far narrower than the pointing
uncertainty of a vehicle-mounted gimbal, and fine tracking cannot acquire what it cannot
already see, so something coarser has to hand it a target that is already close. That is the
job this system does: a camera watches a wide field, finds a beacon in it, and drives a gimbal
until the beacon sits near boresight, closely and steadily enough for fine tracking to take
over. Everything here is measured in simulation: a claim about the algorithm, not a terminal.

### What the problem statement asks for

Five performance targets define success. Four are properties of the algorithm; the fifth is a
property of the machine it runs on, a distinction section 6 returns to because it changes how
the headline result should be read.

| Target | Threshold | Depends on hardware |
|---|---|---|
| Acquisition time | 2 s or less | no |
| Mean tracking error | 10 px or less | no |
| Target loss | under 5% | no |
| Re-acquisition time | 1 s or less | no |
| Throughput | 20 FPS or more | **yes** |

Four scored bands carry the marks: Functional Verification 20%, Benchmark Performance-1 30%,
Benchmark Performance-2 30%, Technical Evaluation 20%. The two Benchmark bands are 60% of the
total, and Benchmark Performance-2 exercises the system against externally supplied video
rather than our own rendered scene, which shaped the architecture; section 2 explains how.
Five deliverables are mandatory: a standalone executable, documented modular source, this
report at 10 to 15 pages, a user manual, and an automatic performance log.

## 2. System architecture

The system is a closed loop around a single moving estimate of where the beacon is.

```
   frame source    SceneFrameSource (rendered scene, steerable)
                   VideoFrameSource (supplied .mp4, not steerable)
        |          640 x 480 grayscale frame
        v
   detector        candidate search, narrowed by the previous estimate
        |          measurement (x, y) + SNR, or nothing this frame
        v
   tracker         constant-acceleration state, lock / loss / re-acquire
        |          estimate (x, y) and lock flag, also to the performance log
        v
   controller      boresight error -> pan/tilt, clamped to travel limit and slew cap
        v
   gimbal model    applied motion back to the tracker (ego-motion compensation),
                   new pan/tilt to the frame source for the next frame
```

### The decision that shaped everything else

The frame source is an interface, not a function. `SceneFrameSource` renders the scene and
responds to pan and tilt commands; `VideoFrameSource` reads a supplied `.mp4` and does not. The
detector, tracker and controller are written against the interface and cannot tell which one
they are running on.

That matters because Benchmark Performance-2 is 30% of the marks and supplies pre-recorded
video. Without this split that band would need a second system; with it the same tracker runs
unmodified, and the only difference is that the loop is left open because a recording does not
respond to pan commands. The property the interface carries is `steerable`, the controller runs
only when the source is steerable, and that single flag is what makes one codebase serve both
bands.

### Sensor and optical geometry

By default the sensor is 640 x 480 px over a 4.0 x 3.0 deg field, so one pixel is 0.00625 deg
or 109.08 microradian; the gimbal travels plus or minus 2.5 deg under a 5.0 deg/s slew cap, and
frames arrive at a nominal 30 FPS, 600 in a 20 s run. Every figure here uses these unless it
says otherwise, and a scenario file may set its own sensor, field of view and slew cap.

The angular scale is what makes the pixel target physically meaningful: ISRO's 10 px tracking
error is **1.091 mrad** here. A report stating only the pixel figure states a number whose
meaning depends on optics it has not disclosed.

### Control authority as a design constraint

At the 5 deg/s slew cap and 30 FPS, one frame of correction moves the beacon **26.7 px**
across the sensor, and that number drives the whole tracking design: a filter that does not
know the camera moved sees 26.7 px of apparent target motion per frame that the target did
not make, and fights its own control action. Section 4 describes the compensation that removes
it. The gimbal travel limit exists for a related reason — without a bound, a bad lock walks
the camera off the scene and nothing brings it back.

## 3. Description of software modules

The repository separates the algorithm from the things that measure it, and both from the
things that report on them.

**`core/fsoc_spike.py`** — the tracking path and the measurement harness: scene rendering,
detection, tracking, control and the scenario sweep. `run()` executes one scenario and returns
its measured values, `main()` runs all eleven plus the external frame source path, and
everything else in the repository reads from this.

**Scenarios.** `core/scenario_io.py` reads a scenario from a JSON file in the annexure's own
parameter names, refusing any value outside the annexure's range by name, so an evaluator's
scenario needs no code; the eleven are such files. A file may also set its own camera, a square
target beside our Gaussian, and spiral or sinusoidal motion; section 7 measures the last two.

**Physics.** `core/turbulence.py` holds Kolmogorov and von Karman phase screens, validated by
`core/test_finite_screen.py` and `core/tune_subharmonics.py`, and **not wired into the scenario
sweep**: `core/atmosphere_scales.py` finds every angular effect sub-pixel at this sensor, so
`core/scintillation_run.py` models the effect that survives instead, as section 6 explains.

**Experiments beside the eleven.** `core/ai_scorer.py` runs all eleven twice, classical and
learned, so every improvement has its baseline beside it. `core/multi_target_run.py` sweeps one
identical distractor across five separations and holds the opt-in `IdentityDetector`.
`core/acquisition_cdf.py` and `core/wide_fov_acquisition.py` measure acquisition from random
spawns over an area much larger than one field of view, the second searching wide and handing
over. `core/make_evidence.py` renders tracked frames under four disturbance regimes.

**Video.** `core/video_io.py` reads a supplied `.mp4` as `VideoFrameSource`, frame rate and
length from the file, and its `truth()` returns nothing: a recording carries none.
`core/video_roundtrip.py` writes the BP-2 scenario to H.264 and back, which is what section 7
measures. The tracking path is NumPy and Pillow; video adds PyAV, imported inside one function,
and the window adds `tkinter`. No GPU, cloud, network, external dataset or downloaded model.

**`reporting/performance_log.py`** — the automatic performance log, one of the five mandatory
deliverables. Writes `performance_log.json` and `performance_summary.txt` with all seven fields
the problem statement names, units in the field names, and every target beside its measured
value and a verdict, so pass or fail is visible without parsing JSON. Each simulated run also
gets a per-frame CSV of centroid, track, truth, error, lock and SNR, the centroiding log both
Benchmark bands name, with RMSE in the summary. `--video FILE` writes the centroid and track
alone for a supplied `.mp4`, with no truth, error, RMSE or verdict: a recording has no truth.
`--scenario FILE` writes all three for scenario files, each logged at its own camera geometry.

**`verify.py`** is the acceptance gate section 6 describes, and CI runs the same file.
**`docs/check_provenance.py`** checks every decimal in this report against a cited file.

## 4. Tracking methods

### Detection

Each frame is searched for the brightest compact region consistent with a beacon. A held lock
narrows the search to the previous estimate, which costs less and rejects distractors a global
search would accept; without a lock the search is global. The detector returns a position and
a signal-to-noise figure, or nothing at all for that frame. Returning nothing is a normal
outcome rather than an error: under salt-and-pepper noise at the annexure maximum, frames
where no candidate passes threshold are common and the filter coasts through them.

### Identity: which target, and keeping it

Picking the brightest candidate decides *nothing* about identity. With a second beacon on
screen, which target is designated is settled by whichever is momentarily brighter, and a
distractor entering the search window can take the lock silently. Section 7 measures the cost.

`IdentityDetector` is the **opt-in** subclass that fixes it, the same pattern as the learned
scorer, so the eleven annexure scenarios keep the unmodified detector and stay comparable. It
changes two choices and no thresholds. **Designation**: pick the candidate nearest a supplied
bearing hint rather than the brightest in frame, because a coarse stage is given an approximate
direction to look in, not asked to guess which source is meant. **Association**: once locked,
pick the candidate nearest the **predicted** position rather than the brightest in the window,
because continuity carries identity and brightness does not. Tightening a threshold until
distractors vanish was the other option and was rejected: it would also drop the real beacon in
the noisy scenarios, trading a measured failure for an unmeasured one.

### The filter and its state

The tracker carries a **constant-acceleration** state rather than constant-velocity, and that
is a measured decision rather than a default. Straight-line motion tracked at 0.09 px while
circular motion sat far worse under a constant-velocity model — a model signature, because a
constant-velocity filter lags systematically on a curved path and the lag grows with curvature
rather than with noise. The constant-acceleration state brought circular motion in line;
section 7's table now reads 0.12 px and 0.09 px respectively.

### Lock, loss and re-acquisition

The tracker is either locked or not: it locks when detections agree with its prediction
consistently enough, and drops lock when they stop. Those two transitions define three of the
reported numbers — **acquisition time** is the first frame at which lock is achieved, **target
loss** is the fraction of frames spent unlocked, and **re-acquisition time** is the interval
from dropping lock to regaining it. The performance log's **lock retention rate** is the
complement of target loss. All are defined by the transitions rather than by a separate
bookkeeping path, which is why they cannot disagree with each other.

### Ego-motion compensation

This is the single most consequential decision in the tracking path. The filter operates in a
camera-compensated frame: after the controller commands a pan and tilt increment, that
increment is converted to pixels and removed from the filter's state before the next frame
arrives, so the filter sees only motion the *target* made.

Without it, the 26.7 px per frame of correction authority from section 2 is presented to the
filter as target motion. The filter predicts motion that is not there, the controller corrects
for the prediction, and the loop drives itself. The failure mode is not gradual degradation
but controller saturation, the gimbal spending most of its frames at the slew cap, which is
why section 7 reports a saturation percentage for every scenario.

### Gimbal limits

Pan and tilt are clamped to plus or minus 2.5 deg, and the increment fed back to the filter is
the one actually applied after clamping. Feeding back the *commanded* increment instead would
desynchronise the filter from reality exactly when the gimbal is against its stop, which is
precisely when the tracker is already in trouble.

## 5. AI methods

### What the learned component is, and what it is not

It is a **candidate scorer**: when the detector produces possible beacon positions, the scorer
ranks them. It replaces neither detector, filter nor controller and produces no positions of
its own. That scope is deliberate — the loop stays analysable and the learned part can be
removed without the system ceasing to function — and the classical path is not a fallback left
in but the baseline every learned number is reported against.

### Training

The scorer is trained on data from the same simulator, labelled by known ground truth, and
training accuracy is **0.997**. That number should be read with suspicion rather than quoted
as a result: accuracy on a self-generated set with known labels measures whether the model can
fit the data, not whether it helps. The evidence that it helps is the A/B below.

### The A/B against the classical baseline

Both arms run all eleven scenarios. Eight are unchanged to three decimal places, itself a
useful finding — the scorer does not perturb cases the classical detector already handles.
Three change. **Tracking error alone would misrepresent that, so target loss is shown beside
it:** mean error is computed over locked frames only, so a scorer that declines to lock
reports a smaller error over a smaller sample, and reading both columns together is the only
way to tell an accuracy gain from a shrinking denominator.

| Scenario | Classical err | Learned err | Classical loss | Learned loss | Targets |
|---|---|---|---|---|---|
| Salt and pepper 10% (annexure maximum) | 11.685 px | **3.585 px** | 2.0% | **3.8%** | 10 px, under 5% |
| Random walk, lowlight | 39.032 px | 28.273 px | 11.3% | **22.0%** | 10 px, under 5% |
| Compound worst case | 420.074 px | 41.814 px | 13.0% | **94.7%** | 10 px, under 5% |
| Scenarios meeting all targets | **7 of 11** | **8 of 11** | — | — | — |

**One scenario is genuinely converted, and it is the first row.** Salt and pepper at the
annexure maximum goes from failing at 11.685 px to passing at 3.585 px while target loss rises
only from 2.0% to 3.8%, inside the 5% target. Error down threefold on a sample that barely
moved is a real gain, in exactly the regime the annexure singles out.

**The compound worst case is not a tenfold improvement and must not be read as one.** Target
loss rises from 13.0% to **94.7%**, so the learned arm holds lock on roughly **32 of 600
frames** and the 41.814 px is the error over those 32: it fell because the sample shrank, not
because tracking improved. Re-acquisition there is **10.433 s** against a 1 s target. By every
measure except the error column, the learned arm does worse here than the classical one.

What it is, stated as the engineering decision it is: **designed abstention.** A coarse stage
that is confidently wrong is worse than one that declines to lock, because a confident wrong
position is acted on. The classical arm at 420.074 px and 13.0% loss is exactly confidently
wrong; the learned arm mostly refuses. That is arguably the safer failure mode at the edge of
the envelope, but it is abstention, not accuracy, and is not banked here as accuracy.

Random walk under low light is the same shape at smaller scale: error down 28% while loss
nearly doubles, 11.3% to 22.0%, and both remain failures against the 10 px and 5% targets. The
pattern fits what the scorer does — it helps where impulsive noise confuses candidate
selection, changes nothing where selection was never the limit, and declines rather than
guesses where the scene is degraded past reliable detection.

## 6. Test methodology

### The scenario grid

Eleven scenarios vary motion type, atmosphere, sensor noise, impulsive noise, platform
vibration, frame jitter and beacon spot size. Where the annexure specifies a maximum, the
scenario uses the annexure's maximum rather than a value we chose: salt and pepper at 10%,
jitter at 20 px/frame, platform motion at 20 px/frame. One scenario, `WORST CASE all-max`,
applies every maximum simultaneously; it is not expected to pass, and section 7 reports that
it does not. A twelfth run, `prerendered handoff`, drives the tracker from `ArrayFrameSource`,
frames held in memory and never encoded, which exercises the interface and not a video file;
section 7 keeps the two apart. Each scenario runs 600 frames, 20 s of simulated
time at the nominal 30 FPS.

### Why the atmosphere is a contrast change and not a phase screen

The annexure specifies atmospheric disturbance as a "reduction in contrast and brightness",
which looks like a simplification until the angular arithmetic is done at the sensor the
annexure also specifies. One pixel there is **109.1 microradian**. At 1550 nm through a
100 mm aperture:

| Effect | Angular size | In pixels |
|---|---|---|
| Diffraction limit, lambda/D | 15.5 urad | 0.14 |
| Seeing disc, worst case swept: Cn2 1e-14 over 5 km | 51.9 urad | **0.48** |
| Angle-of-arrival jitter, same worst case | 18.2 urad | 0.167 |

The full sweep, Cn2 1e-16 to 1e-14 over 1 km and 5 km, is in
`docs/sources/atmosphere-scales.txt`, and **no row in it exceeds 0.48 px**. Every angular
effect of turbulence is sub-pixel here, worst case included, so blurring or displacing the
beacon would model something a centroider cannot see. What is not sub-pixel is intensity:
Rytov variance over the same conditions reaches **3.806**. Turbulence does not smear this
beacon, it makes it flicker.

That justifies the annexure's own choice rather than apologising for it, and is why the
validated phase screens of section 7 are not in the scenario sweep. What is modelled instead
is the effect that survives at this scale: log-normal irradiance with the mean preserved,
log-amplitude evolved as an Ornstein-Uhlenbeck process so a fade has duration rather than
being redrawn white each frame. Those runs are additional to the eleven, not a replacement,
and section 7 reports what they cost.

### Determinism, and why comparison is exact

The simulation is seeded, and the same eleven scenarios produced identical values on Windows
and on an Ubuntu CI runner on 2026-09-18 to the last decimal place. `verify.py` therefore
compares every scenario against `baseline/scenario_baseline.json` **exactly**, not within a
tolerance, so any drift at all is a real behavioural change rather than noise.

### Acquisition is measured separately, and why

The eleven scenarios measure tracking once the beacon has been found, spawning it within or
near the initial field of view. That is the right measurement for tracking error and lock
retention and the wrong one for acquisition, because it never exercises a search.

Full-screen acquisition is therefore its own experiment: 500 random spawns over a 2000 px,
12.5 deg search area, using an expanding-square search with 15% tile overlap, run in two
configurations paired on the same 500 seeds so a change in the search is not confused with
luck in the spawns. Section 7 reports that the system does not meet ISRO's acquisition target
under either.

**Searching at a wider field is a third experiment**, 120 seeded spawns per cell at the
10 deg/s cap. Widening the field changes the optics and the search path together, because the
tiling follows the field: 25 waypoints at 4 deg become 9 at 12.5 deg, where the first tile
already covers the screen. How the 18-count pedestal splits between sky, which scales with
pixel solid angle, and dark plus read noise, which does not, is stated nowhere, so it was swept
from all-dark to all-sky in every cell rather than assumed.

### The hardware caveat, stated before the results

**Four of ISRO's five targets are machine-independent. The fifth is not.** Acquisition time,
tracking error, target loss and re-acquisition time are properties of the algorithm and
reproduce to the last decimal across operating systems and across loaded and unloaded
machines. Throughput is a property of the machine, and that is not a technicality — it changes
the headline number:

| Machine | Measured throughput | Scenarios meeting all five targets |
|---|---|---|
| Ubuntu CI runner, quiet, 2026-09-18 | 84 to 100 FPS | **7 of 11** |
| Developer laptop under load, 2026-09-18 | **13.8 FPS** on two scenarios | **6 of 11** |

On a machine slow enough that two scenarios fall below 20 FPS, those two fail the throughput
target and the headline becomes 6 of 11. **An evaluator running this on modest or loaded
hardware should expect that, and should find it stated here rather than discover it.**

The project separates the two kinds of number rather than blending them.
`baseline/scenario_baseline.json` stores `null` for throughput on every scenario and never
compares it, because an exact comparison of a machine-dependent number would fail for reasons
that have nothing to do with the code; its `det_met` counts **four** targets, not five, and
says so in its own note; and `verify.py` reports throughput locally but enforces it only in
CI, where the machine is quiet, at a 60 FPS floor — headroom against the runner's measured 84
to 100 while still catching a serious regression.

So the "7 of 11" in section 7 is precisely: seven scenarios meet all four machine-independent
targets, and on hardware fast enough to sustain 20 FPS they meet the fifth as well. Stated
that way it is reproducible on any machine; stated bare it is not. The 13.8 FPS above is the
only developer-laptop measurement here and appears as a warning about hardware dependence
rather than a result, because such figures are not comparable between machines.

### The acceptance gate

`verify.py` is the single command: it runs the scenario suite, compares against the baseline
exactly, checks the claims this report makes and the dependency allowlist, compiles everything
and checks lane boundaries. A green run proves the measured values have not moved and the
published failures are still published. It does not prove the simulation resembles a real
terminal; nothing here proves that, and section 1 says so.

## 7. Performance analysis

### The full scenario table

Every value below is reproduced from `baseline/scenario_baseline.json`. Errors in pixels, times
in seconds, loss and saturation in percent; "Met" counts the four machine-independent targets.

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
| prerendered handoff (arrays, not video) | 0.07 | 0.36 | 1.63 | 6.48 | 4.33 | 0.80 | 0.0 | 4/4 |

Seven of the eleven grid scenarios meet all four machine-independent targets. Four do not, and
they are discussed below rather than averaged away.

### What passes, and by how much

Acquisition is **0.07 s** in every scenario against a 2 s target, which is expected rather
than impressive: these eleven spawn the beacon in or near the initial field of view, and the
harder acquisition question below answers worse. Best mean tracking error is **0.09 px** on
straight-line motion under haze against a 10 px target, roughly 10 microradian against
1.091 mrad. Re-acquisition after a forced dropout is **0.80 s** against a 1 s target, a 20%
margin measured on a single dropout per run.

### Square targets and the optional motions

**Every published figure uses a Gaussian spot, and stays that way.** A beacon is a point source,
diffraction-limited at 0.14 px (section 6), so the sensor records the optics' blur of a point,
which a Gaussian models; the annexure's default square is the image of an extended object. The
square is measured, not adopted, and flux-matched: at equal peak it carries 1.48 times the light.

| Scenario | Gaussian, published | Square, flux-matched |
|---|---|---|
| salt and pepper 10% | 11.68 px, 2.00% loss | 9.26 px, **4.83%** loss |
| random walk, lowlight | 39.03 px, 11.33% loss | **63.49 px**, 13.50% loss |
| WORST CASE all-max | 420.07 px, 13.00% loss | 67.03 px, **32.50%** loss |

**The square passes 8 of 11 against 7, and the extra one is not better tracking.** It is salt
and pepper, a lower error over fewer frames, the effect section 5 warns of; the worst case's
67.03 px likewise averages the 67.50% of the run the square held, against the Gaussian's 87.00%.
Where loss agrees within a point, the square is ahead on six of eight by at most 0.09 px and
behind on two, by up to 0.55 px. Measuring it found a bias: `argmax` on a flat top returns a
corner, so the centroid window sat off-centre and read a 20 px square **3.24 px** wrong, inside
the 10 px target and so invisible to every pass-fail check; the detector now centres on the
plateau, for squares only. Spiral and sinusoidal, optional in the annexure and kept apart from
the mandatory four, meet every target, at 0.65 and 0.27 px with the Gaussian.

### Benchmark Performance-2, a supplied video

**A supplied video carries no ground truth.** On ISRO's file the software cannot measure its
own error: it emits a per-frame centroid track, and ISRO compares it with values they hold.
Every error below comes from our own round trip — a rendered scenario written to `.mp4`, read
back through `VideoFrameSource`, then scored against the simulator's truth — never ISRO's files.

The 0.36 px this report used to quote was the `prerendered handoff` row: frames held in memory
and never encoded, so it proved the interface and not a file format. It is replaced by the same
scenario, seed and 600 frames through H.264, decoded by PyAV:

| Input | Mean | RMSE | Max | Loss |
|---|---|---|---|---|
| in-memory arrays, the old figure | 0.362 px | 0.882 px | 6.479 px | 4.33% |
| `.mp4`, H.264 crf 18 | **0.363 px** | 0.883 px | 6.509 px | 4.33% |
| `.mp4`, H.264 crf 23 | **0.595 px** | 3.505 px | 54.075 px | 4.50% |
| `.mp4`, H.264 crf 28 | **20.138 px** | 102.462 px | 794.705 px | 2.17% |

**The answer depends on an encoder we do not choose.** At crf 18 compression costs 0.001 px; at
crf 28, still watchable, it costs the band — 20.138 px against a 10 px target — and loss
*improves* to 2.17% meanwhile, because the tracker holds lock on compression artefacts and
reports a confident wrong position; SNR, which the per-frame log carries, is the one field that
falls. Building the reader also found the detector bounding its search by the 640 x 480 sensor,
not the frame it was handed, so larger video never locked; fixed, simulated numbers unchanged.

Saturation on this path is **0.0%**, a finding rather than a good result: it runs **open-loop**,
because a recording ignores pan commands and closing a loop around one only saturates the gimbal.

### The two results that miss ISRO's targets

These are published deliberately: a stated limit is a design specification, an unstated one is
a failure discovered on stage.

**Full-screen acquisition does not meet the 2 s target.** Over 500 random spawns across the
full 2000 px search area, in two search configurations paired on identical seeds, and then at
a search field wider than the tracking field:

| Search configuration | Within 2 s | Median | p90 | p95 | Timed out | Spawns |
|---|---|---|---|---|---|---|
| Baseline: 5 deg/s, fixed grid | **29.8%** | **3.750 s** | 12.603 s | 13.800 s | 0 | 500 |
| 10 deg/s, half-tile offset on alternate passes | **49.4%** | **2.033 s** | 6.867 s | 7.267 s | 0 | 500 |
| **12.5 deg search field at 10 deg/s, then handover to 4 deg** | **89.2%** | **0.167 s** | — | — | 0 | 120 per cell |

The faster search is a configuration change the annexure permits outright — its parameter
table gives max pan and tilt speed as 5 to 10 deg/s, user-defined, with 5 the default — and
paired over the same spawns it made 429 faster, 10 slower and 61 unchanged. **At a single
field it still fails the target:** half those spawns miss 2 s and the median is still above
it. A large improvement on a number that does not pass is reported as one.

**Two figures published here on 2026-09-02 were wrong, one of them in our favour**, and are
corrected rather than dropped. The first was a defect reported as a property: 169 of 500
spawns were said never to acquire inside the 25 s budget, when 10 of the 25 generated
waypoints sat at plus or minus 6.800 deg, outside a plus or minus 6.250 deg travel limit, and
the search advanced only on arriving within 0.05 deg of its waypoint, so it stalled there for
the rest of the run. Clamping the waypoints and changing nothing else, over 40 seeds, timeouts
fall from 13 of 40 to 0 of 40 while the count acquiring within 2 s stays at 16 of 40 — the
tail goes and the fast path does not move, which makes this a cause rather than a correlation.
The second was a true number over the wrong population: that version's median of 2.367 s, p90
of 5.1 s and p95 of 5.633 s covered acquired runs only, excluding the third that never
finished. Every figure above covers all 500, which is why the baseline median is 3.750 s.

The distribution is **bimodal**: the 53 spawns inside the initial field of view acquire in a
median **0.067 s** under both configurations, the 447 outside in **4.600 s** at 5 deg/s and
**2.533 s** at 10 deg/s, because a 4 deg field is searching a 12.5 deg area. That makes this a
search-strategy limit, not a detection one, and it is where the faster slew buys its gain.

**The third row is the one that changes the answer.** The annexure lists field of view as
user-defined with 4 x 3 deg only the default, so the coarse stage may search wide and narrow
to the 4 deg tracking field once locked; at 12.5 deg the whole screen is one frame and
acquisition becomes a detection rather than a search. Its time is the lock **after handover**
in the 4 deg configuration, not the detection at the wide field, because a detection that
cannot be reproduced once narrowed is not an acquisition. **It still does not meet the target
for every spawn**, and roughly one in nine misses 2 s. The 4 deg control there reads 42.5%
against the 49.4% above: a smaller sample, and the two-stage runner re-initialises the tracker
at handover even when neither field changes, so it is a consistency check, not a reproduction.

The sky background was swept rather than assumed and did not move the result: at 4, 8 and
12.5 deg alike the figures are identical from an all-dark pedestal to an all-sky one. What it
costs is margin — an all-sky pedestal at 12.5 deg drives the background to 176 counts, leaving
79 below saturation and cutting usable contrast from 39.5 to 13.2 SNR against a detector floor
of 5.0. The margin shrinks threefold and the conclusion survives its own worst case.

**The compound worst case fails.** With every disturbance at its annexure maximum
simultaneously, mean tracking error is **420.07 px** against a 10 px target, target loss is
**13.00%** against a 5% target, and controller saturation is **92.0%**. That saturation is the
explanation rather than an extra symptom: at 92% the gimbal is at its slew cap for nine frames
in ten, so the controller is no longer regulating, it is commanding maximum correction almost
continuously and still not keeping up. Mean error of 420.07 px on a 640 px wide sensor puts
the estimate most of a frame from the truth, so the system is not tracking the beacon there in
any useful sense. It is the boundary of the operating envelope and is reported as such. The
learned scorer's 41.814 px here is abstention at 94.7% target loss, not a tenfold improvement;
section 5 sets out why.

### Impulse noise below the annexure maximum

**The grid understates what impulse noise can do.** Its impulse run, 10% salt and pepper in
clear air, misses at 11.68 px. The first scenario written by hand, 2% in rain with noise 15,
Poisson, jitter and platform motion on an 800 x 600 camera at 8 deg/s, fails at **263.79 px**, p95
893.14 px, saturation 24.7%, and passes at 3.16 px without the impulse noise. Without Poisson it
still fails at 109.60 px, in clear air at 214.99 px, on the default camera at 312.86 px: a fifth
of the annexure's density breaks it, and none of those three changes rescues it. Which
combination makes it fatal is not yet isolated; the fix is a detector change, recorded not made.

### Turbulence: validated, not asserted

The phase screen generator is checked against Kolmogorov theory, D(r) = 6.88 (r/r0)^(5/3), by
two seeded and reproducible experiments. The subharmonic sweep sets the level count by
measurement: the mean ratio to theory rises 0.574, 0.796, **0.923** and the fitted exponent
1.444, 1.586, **1.643** at 0, 2 and **5** levels, five coming closest to the theoretical
exponent of 5/3, or 1.667. The finite-screen experiment then asks whether the residual
shortfall is a bug. Kolmogorov theory assumes an infinite outer scale, so a screen of finite
extent cannot carry power beyond its own size: it *must* fall short, and the shortfall *must*
shrink as the screen grows. Growing it at fixed sampling and a fixed evaluation band, through
0.64, 1.28, 2.56 and **5.12 m** (L/r0 12.8, 25.6, 51.2, **102.4**), the mean ratio rises 0.832,
0.843, 0.861, **0.950** and the fitted exponent runs 1.610, 1.601, 1.616, **1.652** — within
**0.9%** of the theoretical **1.667**. That is the signature of a finite outer scale in a
bounded simulation, not an error in the generator. Had the ratio stayed flat as the screen grew
the conclusion would have been the opposite, and the experiment was designed so that it could
have come out that way.

### What scintillation costs, measured

Eight runs, four Rytov variances against two coherence times, all on the same circular-motion
scenario; the reference with scintillation off is **0.116 px, 4.33% loss, 5 of 5**.

| Rytov | Conditions | Mean err | Loss | Met |
|---|---|---|---|---|
| 0.020 | Cn2 1e-15, 1 km | 0.116 px | 4.33% | 5/5 |
| 0.199 | Cn2 1e-14, 1 km | 0.133 to 0.134 px | 4.33% | 5/5 |
| 0.381 | Cn2 1e-15, 5 km | 0.151 to 0.154 px | 4.33% | 5/5 |
| **3.806** | Cn2 1e-14, 5 km, **past weak fluctuation** | **0.504 to 0.513 px** | **6.83 to 7.00%** | **4/5** |

Ranges span the two coherence times. "Met" is out of five here and includes throughput, unlike
the 4/4 column earlier; the target the severe row misses is target loss.

**It breaks on lock, not on accuracy.** At Rytov 3.81 the mean error is 0.504 px, twenty times
*inside* the 10 px target, while target loss goes from 4.33% to 7.00% against a 5% limit. The
tracker is not centroiding badly, it is losing the beacon in deep fades and finding it again —
a different engineering problem with a different fix, and reporting it as a tracking-accuracy
result would aim that fix at the wrong component.

**Coherence time barely mattered, and not where it was expected to.** Between 10 ms and 40 ms
mean error moves by under 0.01 px, a thousandth of the 10 px target, and no verdict changes at
any Rytov. The severe row's timings do move — acquisition 0.400 s against 0.067 s and
re-acquisition 0.833 s against 0.100 s — and both stay inside their targets. A fade spanning
several frames was expected to cost more lock than one redrawn each frame; target loss went
7.00% to 6.83% instead, which is the wrong direction. The column is reported rather than
dropped, because a negative result quietly omitted looks exactly like one never run.

**The severe row is outside the model's own validity.** Rytov 3.806 is past the
weak-fluctuation regime in which log-normal irradiance holds, so it is labelled rather than
quoted clean: it says the tracker degrades gracefully at the edge of what the model can
represent, not that it survives Cn2 1e-14 over 5 km.

### Identity under a distractor

The parameter table says *Number of Targets: 1, mandatory*, remark *multiple optional*, so one
target satisfies the specification and this is upside rather than a gap closed. What makes it
worth measuring is the Functional Objective's wording — the system *identifies* and tracks a
*designated* target — and those verbs only bite when something else is on screen. Five
separations, one distractor identical in brightness and size to the designated target, on a
bearing that rotates through every relative geometry during a 20 s run. A locked frame counts
as wrong when the tracker's position is nearer the distractor's truth than the target's.

| Separation | In px | Wrong at acquisition | Transfers | Frames on wrong target | Mean error |
|---|---|---|---|---|---|
| 0.15 deg | 24 | **yes** | 1 | 82.66% | 20.021 px |
| 0.30 deg | 48 | no | 11 | 18.83% | 14.744 px |
| 0.50 deg | 80 | no | 10 | 22.92% | 25.489 px |
| 0.80 deg | 128 | no | 1 | 49.13% | 62.952 px |
| 1.20 deg | 192 | **yes** | 3 | 55.70% | 108.002 px |

Across the five, the stock tracker spent **46.26% of all locked frames on the wrong target**,
locked the wrong one at acquisition in 2 of 5, and transferred mid-track in **5 of 5**.
Separation predicts none of it, which is the tell that this is not a resolution problem: the
system had no rule for which target was meant.

**That is worse than losing lock.** A tracker that loses lock reports a loss; a tracker
holding the wrong source reports a confident, precise, low error against a target nobody asked
for, and hands it to fine pointing. Mean tracking error cannot see it, because a swap and a
noise-driven loss produce the same large number, so the swap needed a metric of its own: the
wrong-target column above.

With the opt-in `IdentityDetector` of section 4, every row reads 0 transfers, **0.00%** of
frames on the wrong target and **0.116 px** mean error — exactly the single-target control, at
every separation. A distractor then costs nothing measurable.

**A self-inflicted failure, recorded.** The first designation rule used boresight as the hint
and failed 5 of 5, holding the distractor perfectly: mean errors of 48.011, 80.008, 128.013
and 192.017 px are the separations almost exactly, the signature of a solid lock on the wrong
object. The cause was the scene, not the tracker — the distractor's initial bearing puts it
between boresight and the target by construction, so a nearest-boresight rule picks it every
time. It is recorded because a flaw in one's own test that produces a clean, confident, wrong
number is exactly what gets written up as a finding if nobody checks.

### Summary of the evidence

| Claim | Evidence | Verdict |
|---|---|---|
| Tracks to well within 10 px in benign and moderate conditions | 7 of 11 scenarios, best 0.09 px | supported |
| Tracks a square target | 8 of 11 flux-matched against 7, the extra on fewer frames | measured, not adopted |
| Works on a supplied video | H.264 round trip: 0.363 px at crf 18, **20.138 px at crf 28** | **depends on the encoder** |
| Re-acquires within 1 s | 0.80 s | supported, 20% margin |
| Acquires within 2 s from an arbitrary position | 29.8% to 49.4% at a single field; 89.2%, median 0.167 s, searching at 12.5 deg and handing over | **not met for every spawn**, one in nine misses |
| Survives all disturbances at maximum simultaneously | 420.07 px, 92.0% saturation | **not supported** |
| Tracks through impulse noise | 11.68 px at 10%, 263.79 px at 2% in rain | **not supported** in combination |
| Turbulence model matches theory | exponent 1.652 vs 1.667 | supported; screens not in use |
| Tracks through scintillation | 0.504 px at Rytov 3.81, but 7.00% loss | accuracy holds, **loss missed** when severe |
| Identifies and holds a designated target among distractors | stock 46.26% of locked frames on the wrong one; identity detector 0.00% at every separation | supported, with the opt-in detector |
| Sustains 20 FPS | hardware-dependent, see section 6 | conditional |
| The learned scorer improves on the classical baseline | 1 of 11 converted, 8 unchanged; the worst-case error drop is abstention at 94.7% loss | **partially supported** |

## 8. Future improvements

Ordered by marks at stake rather than by ease.

### The last ninth of the acquisition gap

Acquisition was the largest gap here and is no longer, but 89.2% is not 100%: about one spawn
in nine still takes longer than 2 s to lock after handover. At a 12.5 deg search field the
whole screen is in frame, so the search is no longer the limit, and where that last ninth goes
has not been measured. Naming it needs an instrumented run, not an argument.

### What the phase screens would still buy

`turbulence.py` is imported only by its two validation experiments and `atmosphere_scales.py`,
nothing on the tracking path, because section 6 measures its angular effects as sub-pixel here.
What a screen would capture and a log-normal draw does not is aperture averaging and saturated
scintillation, the regime of the Rytov 3.806 row and why that row is labelled rather than
trusted. A larger aperture or a longer path than those specified would make it worth doing.

### More than one distractor, and where the bearing hint comes from

Identity is implemented and measured, so what is left is narrower. The sweep uses exactly one
distractor of identical brightness; three, or one brighter than the designated target, are not
measured. Nor is the hint: the experiment supplies a bearing with a stated 20 px error, and on a
real terminal it comes from an ephemeris or a prior acquisition, with an error nobody here has
bounded. A designation rule is only as good as its hint, as the boresight failure in section 7
shows.

### Hardware in the loop

Everything here is measured against a simulator, with disturbances injected at known
statistics and a gimbal that is a model. The honest next step is a physical camera on a real
mount observing a real beacon, testing what a simulation cannot: vignetting, fixed-pattern
noise, gimbal backlash and resonance, and a non-stationary atmosphere. We expect worse errors
and different failure modes, and publishing the simulated limits first makes that comparison.

### What would change our minds

The compound worst case fails at 92% controller saturation. If a faster control loop or a
higher slew cap brought saturation down without improving mean error, the problem is not
control authority and the detector would be the place to look. That experiment is cheap, has
not been run, and is the next thing we would do.

---

## Appendix A: provenance of every number

Every numeric claim appears below with its file and the script that produced it; a claim with no
traceable source is deleted rather than marked TODO, and Appendix B records those.
`python docs/check_provenance.py` confirms every cited file exists, the claim counts match, and
every decimal in sections 1 to 8 appears here or in a cited file. Integers are not checked: in
ordinary prose they would produce more false alarms than findings.

### Specification, geometry and configuration

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| SPEC-1 | The five targets: acquisition 2 s, tracking error 10 px, target loss under 5%, re-acquisition 1 s, throughput 20 FPS | `core/fsoc_spike.py` | problem statement, encoded as `TARGETS` |
| SPEC-2 | Four scored bands and weights, 20 / 30 / 30 / 20 | `README.md` | specification annexure, transcribed |
| SPEC-3 | Five mandatory deliverables, report 10 to 15 pages | `briefs/BRIEF-lane-C-report-and-logs.md` | quoted |
| GEO-1 | Sensor 640 x 480 px over a 4.0 x 3.0 deg field: 0.00625 deg and 109.08 microradian per pixel, so the 10 px target is 1.091 mrad; slew cap 5.0 deg/s | `baseline/performance_log.json` | `core/make_evidence.py` |
| GEO-2 | Nominal frame rate 30 FPS | `core/fsoc_spike.py` | `FPS_NOMINAL`, a declared constant |
| TRK-1 | 26.7 px per frame of correction authority at the slew cap; gimbal travel limit plus or minus 2.5 deg | `core/fsoc_spike.py` | printed by `main()`; `GIMBAL_LIMIT_DEG` |

### Measured tracking results

"As above" in the last column is `core/fsoc_spike.py` run via `verify.py --update-baseline`.

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| PERF-TABLE | The full 12-scenario table, every field, verbatim | `baseline/scenario_baseline.json` | as above |
| PERF-1 | 7 of 11 scenarios meet all four machine-independent targets | `baseline/scenario_baseline.json` | as above |
| PERF-2 | Best mean error 0.09 px; acquisition 0.07 s everywhere; re-acquisition 0.80 s. Worst case: 420.07 px mean error, 13.00% loss, 92.0% saturation | `baseline/scenario_baseline.json` | as above |
| PERF-3 | In-memory frame source, never encoded: 0.36 px mean error, all four deterministic targets met, controller saturation 0.0% because the path is open-loop | `baseline/scenario_baseline.json` | as above |
| VID-1 | Round trip on the same scenario, seed and 600 frames, PyAV 18.1.0: arrays 0.362 px mean, 0.882 px RMSE, 6.479 px max, 4.33% loss; H.264 crf 18 0.363, 0.883, 6.509, 4.33%; compression at crf 18 costs 0.001 px | `GAPS-AGAINST-THE-RUBRIC.md` | `core/video_roundtrip.py`, recorded by lane A under TASK-A5 |
| VID-2 | crf 23: 0.595 px mean, 3.505 RMSE, 54.075 max, 4.50% loss. crf 28: 20.138 px, 102.462, 794.705, 2.17% | `GAPS-AGAINST-THE-RUBRIC.md` | `core/video_roundtrip.py`, recorded by lane A under TASK-A5 |
| PERF-4 | Salt and pepper at the annexure maximum, 11.68 px classical; circular motion 0.12 px under the constant-acceleration state | `baseline/scenario_baseline.json` | as above |
| SHP-1 | At equal peak a square carries 1.48 times the Gaussian's signal, 1.007 flux-matched. Flux-matched, every target met in 8 of 11 against 7 of 11; where loss agrees within a point, ahead on 6 of 8 by at most 0.09 px, behind on 2 by up to 0.55 px. Spiral and sinusoidal meet every target, Gaussian 0.65 px and 0.27 px | `docs/sources/shape-motion-results.txt` | `core/shape_motion_results.py` |
| SHP-2 | Flux-matched square against the published Gaussian: salt and pepper 9.26 px at 4.83% loss against 11.68 px at 2.00%; random walk lowlight 63.49 px at 13.50% against 39.03 px at 11.33%; worst case 67.03 px at 32.50% against 420.07 px at 13.00%, holding the target 67.50% of the run against 87.00% | `docs/sources/shape-motion-results.txt` | `core/shape_motion_results.py` |
| SHP-3 | Plateau bias on a 20 px square, argmax at a corner: -2.29 px in each axis, 3.24 px | `core/test_target_shapes.py` | its flat-top test and docstring |
| IMP-1 | 2% salt and pepper, rain, noise 15, Poisson, 800 x 600 at 8 deg/s: 263.79 px, p95 893.14 px, saturation 24.7%. Without the impulse noise 3.16 px; without Poisson 109.60 px; clear air 214.99 px; the default camera, 640 x 480 and 5 deg/s, 312.86 px | `core/test_scenario_io.py` | docstring of its impulse-noise test |

### Acquisition: over the full screen, and searching wider before handover

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| CDF-1 | 500 spawns over a 2000 px, 12.5 deg area, expanding square, 15% tile overlap; arms paired on seeds; all 500 acquired, 0 past 25 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-2 | Baseline arm, 5 deg/s: 29.8% within 2 s, 149 of 500; median 3.750 s, p90 12.603 s, p95 13.800 s, slowest 22.767 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-3 | Improved arm, 10 deg/s, half-tile offset on alternate passes: 49.4%, 247 of 500; median 2.033 s, p90 6.867 s, p95 7.267 s, slowest 11.833 s; paired over the same spawns, 429 faster, 10 slower, 61 unchanged | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-4 | Inside the initial FOV: 53 runs, median 0.067 s in both arms. Outside: 447 runs, median 4.600 s baseline, 2.533 s improved | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-5 | Waypoint defect: 10 of 25 waypoints at plus or minus 6.800 deg against a plus or minus 6.250 deg limit, arrival tolerance 0.05 deg; clamped, timeouts 13 of 40 to 0 of 40, within-2 s unchanged at 16 of 40 | `tasks/TASK-C5.md` | measured by lane A under TASK-A1 |
| CDF-6 | Superseded 2026-09-02 figures, over acquired runs only: median 2.367 s, p90 5.1 s, p95 5.633 s, 169 of 500 timed out | `tasks/TASK-C5.md` | withdrawn; superseded and not regenerable |
| WFA-1 | Nine cells, 120 seeded spawns each at a 10 deg/s cap, no timeouts; tiling follows the field, 25 waypoints at 4 deg and 9 at 12.5 deg | `baseline/wide_fov_acquisition.json` | `core/wide_fov_acquisition.py` |
| WFA-2 | 12.5 deg: 89.2% within 2 s, median 0.167 s, timed after handover to 4 deg. 8.0 deg: 60.8%, median 1.533 s. 4.0 deg control: 42.5%, median 2.600 s, a consistency check and not a reproduction | `baseline/wide_fov_acquisition.json` | `core/wide_fov_acquisition.py` |
| WFA-3 | Sky fraction 0.0 to 1.0, same result in every cell; all-sky at 12.5 deg: background 176 counts, contrast 13.2 SNR against 39.5 all-dark, floor 5.0 | `baseline/wide_fov_acquisition.json` | `core/wide_fov_acquisition.py`, `snr()` |

### Learned scorer, always beside its classical baseline

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| AI-1 | Training accuracy 0.997 | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-2 | Classical 7 of 11 and learned 8 of 11 scenarios meet all targets; eight of eleven unchanged by the scorer on error, loss and re-acquisition | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-3 | Salt and pepper 10%: classical 11.685 px at 2.0% loss, learned 3.585 px at 3.8% loss. Random walk lowlight: classical 39.032 px at 11.3% loss, learned 28.273 px at 22.0% loss, both still failing | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-4 | Compound worst case: classical 420.074 px at 13.0% loss, learned 41.814 px at 94.7% loss, learned re-acquisition 10.433 s against a 1 s target | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-5 | The learned arm locks on about 32 of 600 worst-case frames | `baseline/ai_scorer_results.json` | from AI-4 |

### Turbulence, atmospheric scale and scintillation

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| TUR-1 | Finite screen at 0.64, 1.28, 2.56 and 5.12 m, L/r0 12.8, 25.6, 51.2, 102.4: mean ratio 0.832, 0.843, 0.861, 0.950, fitted exponent 1.610, 1.601, 1.616, 1.652, within 0.9% of the theoretical 5/3, or 1.667 | `docs/sources/turbulence-finite-screen.txt` | `core/test_finite_screen.py` |
| TUR-2 | Subharmonic level sweep, 0 to 8 levels: ratio 0.574, 0.796, 0.923 and exponent 1.444, 1.586, 1.643 at 0, 2 and 5 levels, 5 closest to unity | `docs/sources/turbulence-subharmonics.txt` | `core/tune_subharmonics.py` |
| TUR-3 | Constant 6.88 in D(r) = 6.88 (r/r0)^(5/3), the literature value | `core/turbulence.py` | `theoretical_D()` |
| ATM-1 | One pixel is 109.1 microradian at 640 x 480 over 4 x 3 deg; diffraction limit 15.5 urad, 0.14 px, at 1550 nm through a 100 mm aperture | `docs/sources/atmosphere-scales.txt` | `core/atmosphere_scales.py` |
| ATM-2 | Worst case in the sweep, Cn2 1e-14 over 5 km: seeing 51.9 urad, 0.48 px; angle-of-arrival jitter 18.2 urad, 0.167 px | `docs/sources/atmosphere-scales.txt` | `core/atmosphere_scales.py` |
| ATM-3 | Cn2 swept 1e-16 to 1e-14 over 1 km and 5 km; no row exceeds 0.48 px, and Rytov variance reaches 3.806 | `docs/sources/atmosphere-scales.txt` | `core/atmosphere_scales.py` |
| SCI-1 | Eight runs, coherence times 10 and 40 ms; scintillation off 0.116 px, 4.33% loss, 5 of 5; met count out of five, throughput included | `baseline/scintillation_results.json` | `core/scintillation_run.py` |
| SCI-2 | Rytov 0.020: 0.116 px. Rytov 0.199: 0.133 to 0.134 px. Rytov 0.381: 0.151 to 0.154 px. All 4.33% loss, 5 of 5 | `baseline/scintillation_results.json` | `core/scintillation_run.py` |
| SCI-3 | Rytov 3.806, written 3.81 in prose: 0.504 to 0.513 px, loss 6.83 to 7.00%, 4 of 5. Across coherence times mean error moves by under 0.01 px, 0.009 at this row, where acquisition is 0.400 s against 0.067 s and re-acquisition 0.833 s against 0.100 s | `baseline/scintillation_results.json` | `core/scintillation_run.py` |

### Identity under a distractor

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| MT-1 | Five separations, 0.15, 0.30, 0.50, 0.80 and 1.20 deg, 24 to 192 px, one identical distractor, 20 s per cell | `baseline/multi_target_results.json` | `core/multi_target_run.py` |
| MT-2 | Stock detector, frames on the wrong target: 82.66%, 18.83%, 22.92%, 49.13%, 55.70%; mean error 20.021, 14.744, 25.489, 62.952, 108.002 px | `baseline/multi_target_results.json` | `core/multi_target_run.py` |
| MT-3 | 46.26% of all locked frames on the wrong target, 1288 of 2784; wrong at acquisition 2 of 5, transferred mid-track 5 of 5 | `baseline/multi_target_results.json` | summed over the five stock rows |
| MT-4 | Identity detector: 0.00% wrong frames, 0 transfers, 0.116 px at every separation, matching the single-target control | `baseline/multi_target_results.json` | `core/multi_target_run.py` |
| MT-5 | Designation by a bearing hint carrying a deliberate 20 px error; association by nearest to the predicted position; opt-in subclass | `core/multi_target_run.py` | `IdentityDetector`, the class itself |
| MT-6 | The withdrawn boresight designation rule, 5 of 5 held on the distractor at 48.011, 80.008, 128.013 and 192.017 px | `tasks/TASK-A3.md` | measured by lane A under TASK-A3 |

### Hardware dependence, test methodology and the performance log

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| HW-1 | Four of five targets are machine-independent; the baseline counts four and stores throughput as null | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| HW-2 | A loaded laptop dropped to 13.8 FPS on two scenarios, 2026-09-18, moving the headline from 7 of 11 to 6 of 11 | `tasks/TASK-C3.md` | measured and recorded by lane A |
| TST-1 | 11 disturbance scenarios plus the in-memory frame source path, 600 frames and 20 s each | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| TST-2 | The acceptance gate and its checks; CI measured 84 to 100 FPS on 2026-09-18 and enforces a 60 FPS floor | `verify.py`, `.github/workflows/regression.yml` | the script and the workflow |
| LOG-1 | Emits all seven ISRO-named fields | `reporting/performance_log.py` | `ISRO_REQUIRED_FIELDS` |
| LOG-2 | A per-frame CSV per run, RMSE in the summary; truth and error columns omitted when the source has no truth | `reporting/performance_log.py` | `trace()`, `write_frame_log()` |
| GAP-1 | Six known gaps, recorded and numbered | `README.md` | maintained by lane A |

---

## Appendix B: claims dropped for want of a source

Listed so the decision is visible and reversible rather than silent.

| Claim considered | Why it was dropped |
|---|---|
| Controller saturation fell from 92% to under 3% with ego-motion compensation | `core/README.md` prose only: a pre-fix state no committed file holds and no script regenerates. |
| Mean error fell from 113.95 px to 0.12 px with ego-motion compensation | As above. The 0.12 px end point is traceable (`PERF-4`); the 113.95 px start is not. |
| Circular-path error fell from 33.90 px to 0.12 px with a constant-acceleration state | As above, so section 4 describes the defect qualitatively and quotes only traceable end points. |
| Closing the loop around pre-recorded video gave 87% saturation | `core/README.md` prose only. The open-loop result is traceable (`PERF-3`); the comparison is not. |
| Throughput of 22 to 41 FPS on a developer laptop | Not comparable between machines. Section 6 cites CI (`TST-2`); the one laptop figure kept, `HW-2`, is a warning, not a result. |
| Module line counts or a count of files in `core/` | Changes with every commit; stale before it is read. |
