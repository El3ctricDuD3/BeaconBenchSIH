# Technical report: AI-based virtual camera tracking for coarse alignment of mobile FSOC terminals

SIH 2026 problem statement 26169, ISRO / Department of Space.

**Every number in this report traces to a committed file.** The [provenance table](#appendix-a-provenance-of-every-number) names it, with the script,
specification or code it comes from; `python docs/check_provenance.py` checks that each cited file
exists and that every decimal in the text is accounted for.

**Hardware.** Unless a figure says otherwise it comes from `baseline/`, produced on the
reference machine on 2026-09-18, re-baselined by TASK-A11 on 2026-09-23 and by TASK-A9 on
2026-09-24, and reproduced on an Ubuntu CI runner. Where a figure depends on machine speed the
machine is named at the point of use, and section 6 explains which figures those are.

---

## Contents

[1. Problem understanding](#1-problem-understanding) / [2. System architecture](#2-system-architecture) / [3. Software modules](#3-description-of-software-modules) / [4. Tracking methods](#4-tracking-methods) /
[5. AI methods](#5-ai-methods) / [6. Test methodology](#6-test-methodology) / [7. Performance analysis](#7-performance-analysis) / [8. Future improvements](#8-future-improvements) /
[Appendix A: provenance of every number](#appendix-a-provenance-of-every-number) / [Appendix B: claims dropped for want of a source](#appendix-b-claims-dropped-for-want-of-a-source)

## 1. Problem understanding

A free space optical link carries data on a beam narrow enough that pointing, not power, is the
binding constraint, and on a moving vehicle it is continuous: the terminal must find the far end and
keep pointing while the platform pitches, rolls and vibrates. Fine tracking cannot acquire what it
cannot already see, so something coarser has to hand it a target that is already close. That is this
system: a camera watches a wide field, finds a beacon, and drives a gimbal until the beacon sits near
boresight. Everything here is measured in simulation: a claim about the algorithm, not a terminal.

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
   frame source   SceneFrameSource (rendered, steerable) or VideoFrameSource (.mp4, not)
       v          grayscale frame, 640 x 480 by default
   detector       search narrowed by the last estimate -> (x, y) and SNR, or nothing
       v
   tracker        constant-acceleration state, lock / loss / re-acquire -> estimate, lock flag
       v
   controller     boresight error -> pan/tilt, clamped to travel limit and slew cap
       v
   gimbal model   applied motion back to the tracker (ego-motion); new pan/tilt to the source
```

### The decision that shaped everything else

The frame source is an interface, not a function. `SceneFrameSource` renders the scene and responds
to pan and tilt; `VideoFrameSource` reads a supplied `.mp4` and does not. The detector, tracker and
controller cannot tell which they run on, so Benchmark Performance-2, 30% of the marks on
pre-recorded video, needs no second system: the same tracker runs unmodified, and one flag,
`steerable`, leaves the loop open on a recording, which does not respond to pan commands.

### Sensor and optical geometry

By default the sensor is 640 x 480 px over a 4.0 x 3.0 deg field, so one pixel is 0.00625 deg
or 109.08 microradian; the gimbal travels plus or minus 2.5 deg under a 5.0 deg/s slew cap, and
frames arrive at a nominal 30 FPS, 600 in a 20 s run. Every figure here uses these unless it
says otherwise, and a scenario file may set its own sensor, field of view and slew cap.

The angular scale is what makes the pixel target physically meaningful: ISRO's 10 px tracking
error is **1.091 mrad** here. A report stating only the pixel figure states a number whose
meaning depends on optics it has not disclosed.

### Control authority as a design constraint

At the 5 deg/s slew cap and 30 FPS, one frame of correction moves the beacon **26.7 px** across the
sensor: a filter that does not know the camera moved sees 26.7 px a frame of motion the target did
not make and fights its own control action, which section 4's compensation removes. The travel limit
exists for a related reason: without it a bad lock walks the camera off the scene.

## 3. Description of software modules

The repository separates the algorithm from the things that measure it, and both from the
things that report on them.

**`core/fsoc_spike.py`**, the tracking path and the measurement harness: scene rendering,
detection, tracking, control and the scenario sweep. `run()` executes one scenario and returns
its measured values, `main()` runs all twelve plus the external frame source path, and
everything else in the repository reads from this.

**Scenarios.** `core/scenario_io.py` reads a scenario from a JSON file in the annexure's own
parameter names, refusing any value outside the annexure's range by name, so an evaluator's
scenario needs no code; the twelve are such files. A file may also set its own camera, a square
target beside our Gaussian, and spiral or sinusoidal motion; section 7 measures the last two.

**Physics.** `core/turbulence.py` holds Kolmogorov and von Karman phase screens, validated by
`core/test_finite_screen.py` and `core/tune_subharmonics.py`, and **not wired into the scenario
sweep**: `core/atmosphere_scales.py` finds every angular effect sub-pixel at this sensor, so
`core/scintillation_run.py` models the effect that survives instead, as section 6 explains.

**Experiments beside the twelve.** `core/ai_scorer.py` runs all twelve twice, classical and
learned, so every improvement has its baseline beside it. `core/platform_boundary.py` runs
linear platform motion at 5 to 20 px/frame over ten seeds each. `core/multi_target_run.py` sweeps one
identical distractor across five separations and holds the opt-in `IdentityDetector`.
`core/acquisition_cdf.py` and `core/wide_fov_acquisition.py` measure acquisition from random
spawns over an area much larger than one field of view, the second searching wide and handing
over. `core/make_evidence.py` renders tracked frames under four disturbance regimes.

**Video.** `core/video_io.py` reads a supplied `.mp4` as `VideoFrameSource`, frame rate and
length from the file, and its `truth()` returns nothing: a recording carries none.
`core/video_roundtrip.py` writes the BP-2 scenario to H.264 and back, which is what section 7
measures. The tracking path is NumPy and Pillow; video adds PyAV, imported inside one function,
and the window adds `tkinter`. No GPU, cloud, network, external dataset or downloaded model.

**`reporting/performance_log.py`**, the automatic performance log, one of the five mandatory
deliverables: `performance_log.json` and `performance_summary.txt` carry all seven fields the problem
statement names, units in the names, each target beside its value and a verdict. Each simulated run
also gets a per-frame CSV of centroid, track, truth, error, lock and SNR, the centroiding log both
Benchmark bands name, with RMSE. `--video FILE` writes centroid and track alone for a supplied `.mp4`,
since a recording has no truth; `--scenario FILE` logs scenario files, each at its own camera geometry.

**`verify.py`** is the acceptance gate section 6 describes, and CI runs the same file.
**`docs/check_provenance.py`** checks every decimal in this report against a cited file.

## 4. Tracking methods

### Detection

Each frame is searched for the brightest compact region consistent with a beacon, globally, or near
the previous estimate while locked, which is cheaper and rejects distractors. The detector returns a
position and a signal-to-noise figure, or nothing: under salt-and-pepper noise at the annexure
maximum, frames with no candidate over threshold are common, and the filter coasts through them. TASK-A12 added two corrections, each only on a frame that shows its condition: a 3 x 3 median twice under heavy impulse noise, and a noise level from the unclipped half on a dark frame.

### Identity: which target, and keeping it

Picking the brightest candidate decides *nothing* about identity. With a second beacon on
screen, which target is designated is settled by whichever is momentarily brighter, and a
distractor entering the search window can take the lock silently. Section 7 measures the cost.

`IdentityDetector` is the **opt-in** subclass that fixes it, so the twelve annexure scenarios
keep the unmodified detector and stay comparable. It changes two choices and no thresholds.
**Designation**: the candidate nearest a supplied bearing hint, not the brightest, because a
coarse stage is told roughly where to look. **Association**: once locked, the candidate nearest
the **predicted** position, because continuity carries identity and brightness does not. A
tighter threshold was rejected: it would also drop the real beacon in the noisy scenarios.

### The filter and its state

The tracker carries a **constant-acceleration** state rather than constant-velocity, and that
is a measured decision rather than a default. Straight-line motion tracked at 0.09 px while
circular motion sat far worse under a constant-velocity model: a model signature, because a
constant-velocity filter lags systematically on a curved path and the lag grows with curvature
rather than with noise. The constant-acceleration state brought circular motion in line;
section 7's table now reads 0.12 px and 0.09 px respectively.

### Lock, loss and re-acquisition

The tracker is either locked or not: it locks when detections agree with its prediction consistently
enough, and drops lock when they stop. Those two transitions define three of the reported numbers:
**acquisition time** is the first frame at which lock is achieved, **target loss** is the fraction of frames spent
unlocked, and **re-acquisition time** is the interval from dropping lock to regaining it. The performance
log's **lock retention rate** is the complement of target loss. All are defined by the transitions rather than
by a separate bookkeeping path, which is why they cannot disagree with each other.

**A turning target** falls outside the gate frame after frame, and until TASK-A11 that ended the lock. Now,
when three consecutive rejected detections lie on a straight line to within 12 px (4 px until TASK-A9),
the track restarts on them, and while it has no detection the search window widens by 40 px a frame
from 70 px. The rule does not exclude impulse noise, whose spikes can line up by chance; salt and pepper at the annexure maximum still meets all four targets with it in place (section 7).

### Ego-motion compensation

This is the single most consequential decision in the tracking path. Each pan and tilt
increment the controller commands is converted to pixels and removed from the filter's state
before the next frame, so the filter sees only motion the *target* made. Without it the
26.7 px a frame of section 2 reaches the filter as target motion, the controller corrects for
motion that is not there, and the loop drives itself into saturation, the gimbal at its slew
cap most of the time, which is why section 7 reports saturation for every scenario.

### Gimbal limits

Pan and tilt are clamped to plus or minus 2.5 deg, and the increment fed back to the filter is
the one applied after clamping: feeding back the *commanded* one would desynchronise the filter
exactly when the gimbal is against its stop, when the tracker is already in trouble.

## 5. AI methods

### What the learned component is, and what it is not

It is a **candidate scorer**: when the detector produces possible beacon positions, the scorer ranks
them. It replaces neither detector, filter nor controller and produces no positions of its own. That
scope is deliberate (the loop stays analysable and the learned part can be removed without the
system ceasing to function), and the classical path is not a fallback left in but the baseline every
learned number is reported against. **Since TASK-A15 it is also in the loop, as an option:** a
scenario's `run.detector` or the window's Detector control selects it; classical stays the default.

### Training

The scorer's accuracy is **0.997** on its training patches, simulated with known labels, and **0.9965** on
8,000 it never saw: it did not memorise, but one generator made both sets, so neither says whether it
helps or how it does on real camera frames. The A/B below is the evidence that it helps.

### The A/B against the classical baseline

Both arms run all twelve scenarios, rerun together on the TASK-A12 commit. Nine are unchanged to
three decimal places, so the scorer does not perturb cases the classical detector already handles.
**For the three that change, target loss is shown beside error:** error is averaged over locked frames only,
so a scorer that declines to lock reports a smaller error over a smaller sample.

| Scenario | Classical err | Learned err | Classical loss | Learned loss | Targets |
|---|---|---|---|---|---|
| Salt and pepper 10% (annexure maximum) | **0.143 px** | 2.000 px | 4.3% | 2.7% | 10 px, under 5% |
| Random walk, lowlight | 10.842 px | **7.284 px** | 4.3% | 4.5% | 10 px, under 5% |
| Compound worst case | **53.252 px** | 76.795 px | 27.8% | **93.7%** | 10 px, under 5% |
| All five targets met, quiet machine, before TASK-A19 | **9 of 12** | **10 of 12** | - | - | - |

**The scorer added one scenario, before TASK-A19.** It first converted salt and pepper at the
annexure maximum, 11.685 px to 3.585 px, for 7 of 11 against 8 of 11, which TASK-A8 reproduced
after the audit found the A/B script crashing; TASK-A11's tracker change then let the classical
arm pass that scenario alone, and both arms met 9 of 12. Since TASK-A9 the learned arm converts
random walk under low light, 10.842 px (13.138 before TASK-A12) to 7.284 px with re-acquisition
in 0.833 s, inside all five targets but at 4.5% loss against a 5% limit. On salt and pepper
TASK-A12's classical detector, 0.143 px, beats the scorer's 2.000 px.

**The compound worst case is not an improvement and must not be read as one.** Target loss rises from
27.8% to **93.7%**, so the learned arm holds lock on roughly **38 of 600 frames** and its 76.795 px is the
error over those 38, worse than the classical 53.252 px then (449.333 before TASK-A12, 3.88 since
TASK-A19). It is **designed abstention**, and it is not banked here as accuracy.

## 6. Test methodology

### The scenario grid

Twelve scenarios vary motion type, atmosphere, sensor noise, impulsive noise, platform motion, frame
jitter and beacon spot size. Where the annexure specifies a maximum, the scenario uses the
annexure's maximum rather than a value we chose: salt and pepper at 10%, jitter at 20 px/frame, and
since TASK-A11 linear platform motion at 20 px/frame, the twelfth. **Before that, this report called
another scenario the platform maximum, until our own blind review showed otherwise:** `platform
wobble, 20 px amplitude` oscillates at 0.8 Hz and peaks at 3.35 px/frame, a sixth of the annexure's
rate. `WORST CASE all-max` applies every annexure maximum at once, and since 2026-09-24 that
includes linear platform motion in place of the wobble; it is not expected to pass, and section 7
reports that it does not. A thirteenth run, `prerendered handoff`, drives the tracker from
`ArrayFrameSource`, frames held in memory and never encoded, which exercises the interface and not
a video file; section 7 keeps the two apart. Each scenario runs 600 frames, 20 s of simulated time at
the nominal 30 FPS.

### Why the atmosphere is a contrast change and not a phase screen

The annexure specifies atmospheric disturbance as a "reduction in contrast and brightness", which
looks like a simplification until the angular arithmetic is done at the sensor the annexure also specifies.
One pixel there is **109.1 microradian**. At 1550 nm through a 100 mm aperture:

| Effect | Angular size | In pixels |
|---|---|---|
| Diffraction limit, lambda/D | 15.5 urad | 0.14 |
| Seeing disc, worst case swept: Cn2 1e-14 over 5 km | 51.9 urad | **0.48** |
| Angle-of-arrival jitter, same worst case | 18.2 urad | 0.167 |

The full sweep, Cn2 1e-16 to 1e-14 over 1 km and 5 km, is in `docs/sources/atmosphere-scales.txt`, and
**no row in it exceeds 0.48 px**. Every angular effect of turbulence is sub-pixel here, worst case included,
so blurring or displacing the beacon would model something a centroider cannot see. What is not
sub-pixel is intensity: Rytov variance over the same conditions reaches **3.806**. Turbulence does not
smear this beacon, it makes it flicker.

That justifies the annexure's own choice, and is why section 7's validated phase screens are
not in the sweep. What is modelled is the effect that survives at this scale: log-normal
irradiance with the mean preserved, log-amplitude an Ornstein-Uhlenbeck process so a fade has
duration. Those runs are additional to the twelve, and section 7 reports what they cost.

### Determinism, and why comparison is exact

The simulation is seeded, and the scenarios produce identical values on Windows and on an
Ubuntu CI runner to the last decimal place, first shown on 2026-09-18. `verify.py` therefore
compares every scenario against `baseline/scenario_baseline.json` **exactly**, so any drift at
all is a real behavioural change rather than noise.

### Acquisition is measured separately, and why

The twelve scenarios spawn the beacon in or near the initial field of view: right for
tracking error and lock retention, wrong for acquisition, since no search is exercised.
Full-screen acquisition is its own experiment: 500 random spawns over a 2000 px, 12.5 deg area,
an expanding-square search with 15% tile overlap, in two configurations paired on the same 500
seeds so a change in the search is not confused with luck in the spawns. **Searching at a wider
field is a third**, 120 seeded spawns per cell at the 10 deg/s cap, and since TASK-A14 the
application itself searches, on the annexure's default scenario (`--scenario 12`).

### The hardware caveat, stated before the results

**Four of ISRO's five targets are machine-independent. The fifth is not.** Acquisition time, tracking error,
target loss and re-acquisition time reproduce to the last decimal across operating systems and
across loaded and unloaded machines; throughput is a property of the machine, and it changes the
headline. On 2026-09-18, with eleven scenarios, a quiet Ubuntu CI runner measured **84 to 100 FPS**
and a developer laptop under load **13.8 FPS** on two of them, which then failed the 20 FPS target and
took the count meeting all five from 7 of 11 to **6 of 11**. **An evaluator running this on modest or
loaded hardware should expect the same, and find it stated here rather than discover it.**

So the two kinds of number are kept apart. `baseline/scenario_baseline.json` stores `null` for
throughput and never compares it, and its `det_met` counts **four** targets, not five;
`verify.py` reports throughput locally and enforces it only in CI, at a 60 FPS floor against
the runner's 84 to 100. The "10 of 12" in section 7 is precisely: ten scenarios meet all four
machine-independent targets, and on hardware fast enough for 20 FPS the fifth as well. The
13.8 FPS is a warning about hardware dependence, not a result.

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
| random walk, lowlight | 0.07 | *10.84* (13.14) | 39.42 (32.56) | 59.88 (367.55) | 4.33 (1.00) | 0.80 (0.03) | 6.6 (7.4) | 3/4 |
| fog + poisson | 0.07 | 0.36 | 1.39 | 4.84 | 4.33 | 0.80 | 1.4 | 4/4 |
| salt&pepper 10% (annexure max) | 0.07 | 0.14 (8.22) | 0.59 (0.81) | 2.84 (450.39) | 4.33 (0.83) | 0.80 (0.03) | 1.4 (4.9) | 4/4 |
| jitter 20px/frame (max) | 0.07 | 0.92 (14.06) | 1.55 (38.31) | 33.02 (92.31) | 4.33 (6.67) | 0.80 (0.03) | 1.4 (1.8) | 4/4 |
| platform wobble, 20 px amplitude | 0.07 | 3.41 | 5.02 | 27.84 | 4.33 | 0.80 | 1.7 | 4/4 |
| platform linear, 20 px/frame | 0.07 | 6.44 | 50.66 | 80.63 | 4.33 | 0.80 | 35.2 | 4/4 |
| small spot 5px | 0.07 | 0.16 | 0.67 | 3.10 | 4.33 | 0.80 | 1.4 | 4/4 |
| large spot 20px | 0.07 | 0.21 | 0.62 | 2.92 | 4.33 | 0.80 | 1.4 | 4/4 |
| **WORST CASE all-max** | 0.07 | 3.88 (53.25) | 8.97 (168.60) | 138.97 (287.15) | ***5.83*** (27.83) | 0.03 | ***36.5*** (66.1) | 3/4 |
| prerendered handoff (arrays, not video) | 0.07 | 0.36 | 1.63 | 6.48 | 4.33 | 0.80 | 0.0 | 4/4 |

Bracketed values are the published ones before the change that last moved them: TASK-A19's jitter
trigger of 2026-09-28 on jitter and the worst case, and TASK-A12's detector correction of 2026-09-25
on two rows, after which the track no longer holds on noise while the beacon is hidden, so loss and
re-acquisition count the forced dropout, 4.33% and 0.80 s, as in the clean rows. **Ten of the twelve
grid scenarios meet all four machine-independent targets**, against nine before TASK-A19 and
seven of eleven before TASK-A11. Two do not; both are discussed below. **Random walk under low light fails on the two together:** random motion alone holds in clear air
since TASK-A9 (below), and with low light this run misses the error target at 10.84 px. **Jitter at 20
px/frame paid for that fix**, 11.04 to 14.06 px, until TASK-A19's trigger brought it to 0.92 px (below).

### What passes, and by how much

Acquisition is **0.07 s** in every scenario against a 2 s target, which is expected rather than impressive:
these twelve spawn the beacon in or near the initial field of view, and the harder acquisition question
below answers worse. Best mean tracking error is **0.09 px** on straight-line motion under haze against
a 10 px target, roughly 10 microradian against 1.091 mrad. Re-acquisition after a forced dropout is
**0.80 s** against a 1 s target, a 20% margin measured on a single dropout per run.

### Linear platform motion and random motion, both mandatory

Platform motion is linear by default in the annexure, and mandatory, at up to 20 px/frame: 3.75 deg/s of
pointing against a 5 deg/s slew cap before the target moves at all. `core/platform_boundary.py` runs 5,
10, 15 and 20 px/frame over ten seeds each, seeds 0 to 4 for tuning and 5 to 9 reported, its
acceptance test registered before any change. **Before TASK-A11, 0 of 20 report runs held** a mean
error of 10 px or less with loss under 5%; **after, 20 of 20**, at 0.78, 1.77, 3.58 and 6.44 px, loss 4.33%, the
forced dropout. The mean flatters it: each turn still costs a few frames, so the grid's run at 20 px/frame
has a p95 of 50.66 px. "Linear" is our reading, constant speed turning back after 200 px, because the
annexure gives a rate and no range.

Random motion is the other mandatory motion the grid cannot isolate: its only random run is also its
low-light one, so TASK-A9 measured it alone, in clear air at default noise over 20 seeds. **Before its
fix, 0 of 20 held** 10 px with loss under 5%: 13.13 to 18.29 px, median 15.11, loss 6.17 to 14.67%. All
four pre-registered hypotheses were refuted; the change that worked, a restart tolerance of 12 px
rather than 4 (section 4), came after them, so it was tuned on seeds 0 to 9 and reported once on
seeds 10 to 19: **10 of 10 hold**, and 8 of 10 tuning seeds. Over all 20 the mean is 6.80 to 9.15 px, inside
the target by 0.85 to 3.20 px, p95 29.16 to 34.68 px: a pass on the report seeds, with a thin margin.

### Square targets and the optional motions

**Every published figure uses a Gaussian spot, and stays that way.** A beacon is a point source,
diffraction-limited at 0.14 px (section 6), so the sensor records the optics' blur of a point, which a
Gaussian models; the annexure's default square is the image of an extended object. The square is
measured, not adopted, and flux-matched: at equal peak it carries 1.48 times the light. **On
visible-frame loss the Gaussian meets every target on 12 of 12 and the square on 11 of 12; on loss
over all frames, 11 of 12 each.** Elsewhere loss agrees within a point; the square is ahead on six
by at most 0.14 px, behind on five by up to 0.55 px. In the worst case it lost 13.33% of frames
(9.81% visible) at 5.31 px, the Gaussian 5.83% (1.93%) at 3.88 px: not a ranking.
Measuring it found a bias: `argmax` on a flat top returns a corner, so the centroid window sat off-centre
and read a 20 px square **3.24 px** wrong, inside the 10 px target and so invisible to every pass-fail
check; the detector now centres on the plateau, for squares only. Spiral and sinusoidal, optional in
the annexure and kept apart from the mandatory four, meet every target, at 0.48 px (0.65 before
TASK-A11) and 0.27 px with the Gaussian.

### Benchmark Performance-2, a supplied video

**A supplied video carries no ground truth.** On ISRO's file the software cannot measure its
own error: it emits a per-frame centroid track, and ISRO compares it with values they hold.
Every error below comes from our own round trip (a rendered scenario written to `.mp4`, read
back through `VideoFrameSource`, then scored against the simulator's truth), never ISRO's files.

The 0.36 px this report used to quote was the `prerendered handoff` row, frames never encoded: it
proved the interface, not a file format. Below, the same frames go through H.264 and PyAV:

| Input | Mean | RMSE | Max | Loss |
|---|---|---|---|---|
| in-memory arrays, the old figure | 0.362 px | 0.882 px | 6.479 px | 4.33% |
| `.mp4`, H.264 crf 18 | **0.363 px** | 0.883 px | 6.509 px | 4.33% |
| `.mp4`, H.264 crf 23 | **0.335 px** (0.595) | 1.363 px (3.505) | 23.866 px (54.075) | 4.33% (4.50%) |
| `.mp4`, H.264 crf 28 | **7.036 px** (20.138) | 35.996 px (102.462) | 227.315 px (794.705) | 0.50% (2.17%) |

**The answer depends on an encoder we do not choose.** At crf 18 compression costs 0.001 px. At
crf 28, still watchable, it cost the band as first measured (bracketed); since TASK-A11's tracker
change the mean is inside the target, 7.036 px, but RMSE is 35.996 px and the worst frame
227.315 px while loss *improves* to 0.50%: the tracker holds lock on compression artefacts and
reports confident wrong positions, and SNR, in the per-frame log, is the one field that falls.
Building the reader also found the detector bounding its search by the 640 x 480 sensor, not the
frame it was handed, so larger video never locked; fixed, simulated numbers unchanged.

Saturation on this path is **0.0%**, a finding, not a good result: it runs **open-loop**, as a
recording ignores pan commands and closing a loop around one only saturates the gimbal.

**A supplied video covers a complete screen, and at that size it was slow:** our own blind review timed
5.44 FPS on a 2000 x 2000 video. TASK-A10 estimates the background on a decimated frame and,
once locked, smooths only near the prediction, tracking identical: on five held-out videos the median
was **39.00 FPS end to end** on 24 Sept. The code as submitted, run once, gives **26.80 FPS**, 20.53 with a
0.9 s dropout, slowest 18.34, below the target; the laptop, not the code, accounts for most of the
drop (see VID-3). A second run, made after we saw this one, gave 30.58: disclosed, not published.
A10's tracker half is open: the filter starts at rest, so the first locked frames err by up to 39.45 px, and
after the dropout the tracker restarts at the returning beacon (TASK-A26b), and the worst error in the 2 s after it returns is 21.77 to 47.13 px, with lock on 5 of 27 beaconless frames.

### The two results that miss ISRO's targets

These are published deliberately: a stated limit is a design specification, an unstated one is
a failure discovered on stage.

**Full-screen acquisition does not meet the 2 s target at the default 5 deg/s.** Over 500 random
spawns on the full 2000 px screen, in two search configurations paired on identical seeds, at a
wider search field, and in the application:

| Search configuration | Within 2 s | Median | p90 | p95 | Timed out | Spawns |
|---|---|---|---|---|---|---|
| Baseline: 5 deg/s, fixed grid | **29.8%** | **3.750 s** | 12.603 s | 13.800 s | 0 | 500 |
| 10 deg/s, half-tile offset on alternate passes | **49.4%** | **2.033 s** | 6.867 s | 7.267 s | 0 | 500 |
| **12.5 deg search field at 10 deg/s, then handover to 4 deg** | **89.2%** | **0.167 s** | - | - | 0 | 120 per cell |
| **The application, annexure default, random start, 5 deg/s** | **92.5%** | **0.950 s** | - | - | 0 | 80, 20 starts |
| The application at 10 deg/s | **100%** | 0.550 s | - | - | 0 | 80, 20 starts |

The faster search is a setting the annexure permits (pan and tilt speed 5 to 10 deg/s,
user-defined, 5 the default); paired over the same spawns it made 429 faster, 10 slower and 61
unchanged, and **at a single field it still fails the target**: half the spawns miss 2 s.

**Two figures published here on 2026-09-02 were wrong, one of them in our favour:** 169 of 500
spawns said never to acquire were a search stalled at waypoints outside the travel limit (CDF-5),
and that version's 2.367 s median covered acquired runs only.

The distribution is **bimodal**: the 53 spawns inside the initial field of view acquire in a
median **0.067 s** under both configurations, the 447 outside in **4.600 s** at 5 deg/s and
**2.533 s** at 10 deg/s: a 4 deg field searching a 12.5 deg area, a search limit, not a detection one.

**The third row is the one that changes the answer.** The annexure makes field of view user-defined, 4 x 3
deg only the default, so the coarse stage may search wide and narrow to the 4 deg tracking field
once locked; at 12.5 deg the screen's full width is one frame, and 9.4 of its 12.5 deg of height. Its time
is the lock **after handover**, since a detection that cannot be reproduced once narrowed is not an
acquisition. **It still does not meet the target for every spawn**: roughly one in nine misses 2 s, every one
starting above 4.69 deg elevation, beyond that first view. Its 4 deg control, 42.5% against
the 49.4% above, is a consistency check, not a reproduction.

**The application now searches (TASK-A14, TASK-A16)**, in `run()`, the window and the performance log:
it looks at the centre, then at the two bands the first view leaves, and hands over once its estimate is
inside the tracking field. Over 20 held-out random starts on each mandatory motion, the last two rows
above, it finds all 80 targets in both arms. At 5 deg/s 16 of 20 starts acquire within 2 s on every motion,
one short of the 17 pre-registered; the 6 late runs all start in the band the search reaches third and
miss by 1 to 3 frames. Target loss counts the search, so 7 of 80 runs per arm meet all four targets over
all frames, 73 and 79 from the first lock.

The sky background, swept rather than assumed, did not move the result at 4, 8 or 12.5 deg;
all-sky at 12.5 deg costs margin, 176 counts, 79 below saturation, and SNR 13.2 against 39.5, floor 5.0.

**The compound worst case fails, on loss.** With every disturbance at its annexure maximum at once,
linear platform motion at 20 px/frame included, mean tracking error is **3.88 px** against a 10 px target,
but target loss is **5.83%** against a 5% target, and controller saturation is **36.5%**: the gimbal is at its slew
cap more than one frame in three. Before TASK-A19 they were 53.25 px, 27.83% and 66.1%, and before
TASK-A12 449.33 px, 13.50% and 90.2%; neither change touched the controller, so much of that
failure was detection and jitter, not control authority. The learned scorer's 76.795 px here, before
TASK-A19, was abstention at 93.7% loss; section 5 says why.

### Low light, impulse noise and jitter, on held-out seeds

TASK-A12 pre-registered a bar for each, then ran report seeds 10 to 19 once on the four mandatory
motions (`baseline/hard_conditions.json`). **Low light holds 64 of 80 runs, from 18**; under random motion
it still fails, median 10.20 and 11.84 px at noise 6 and 10, random motion's thin margin. **Salt and
pepper at 10% holds 40 of 40, from 10.** The first scenario written by hand, 2% impulse in rain with
noise 15, Poisson, jitter and platform motion on an 800 x 600 camera at 8 deg/s, failed at 25.36 px and
meets 10 px at **2.93 px**. **Jitter held 0 of 40 before and after**: its change held 38 of 40 tuning cells but
broke random motion in clear air, seed 14 at 23.67% loss, and was not shipped; **TASK-A19's
trigger holds 39 of 40**, and 0 of 161 cells that held before fail (`baseline/hard_conditions_a19.json`).

### Turbulence: validated, not asserted

The phase screen generator is checked against Kolmogorov theory, D(r) = 6.88 (r/r0)^(5/3), by two
seeded experiments. The subharmonic sweep sets the level count: mean ratio to theory 0.574, 0.796,
**0.923** and fitted exponent 1.444, 1.586, **1.643** at 0, 2 and **5** levels, five closest to 5/3, or 1.667. A finite
screen *must* fall short of an infinite outer scale, and the shortfall *must* shrink as it grows: at 0.64, 1.28,
2.56 and **5.12 m** (L/r0 12.8, 25.6, 51.2, **102.4**) the ratio rises 0.832, 0.843, 0.861, **0.950** and the exponent
runs 1.610, 1.601, 1.616, **1.652**, within **0.9%** of **1.667**. That is a bounded simulation's signature, not a
bug; a flat ratio would have said the opposite, and the test could have come out that way.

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

**It breaks on lock, not on accuracy.** At Rytov 3.81 the mean error is 0.504 px, twenty times *inside* the 10
px target, while target loss goes from 4.33% to 7.00% against a 5% limit. The tracker is not centroiding
badly, it is losing the beacon in deep fades and finding it again: a different engineering problem with a
different fix, and reporting it as a tracking-accuracy result would aim that fix at the wrong component.

**Coherence time barely mattered, and not where it was expected to.** Between 10 ms and 40 ms
mean error moves by under 0.01 px and no verdict changes; the severe row's acquisition goes
0.400 s against 0.067 s and re-acquisition 0.833 s against 0.100 s, both inside their targets.
Longer fades were expected to cost more lock; loss went 7.00% to 6.83%, the wrong direction,
and is reported because a negative result quietly omitted looks exactly like one never run.

**The severe row is outside the model's own validity.** Rytov 3.806 is past the
weak-fluctuation regime in which log-normal irradiance holds, so it is labelled rather than
quoted clean: it says the tracker degrades gracefully at the edge of what the model can
represent, not that it survives Cn2 1e-14 over 5 km.

### Identity under a distractor

The parameter table says *Number of Targets: 1, mandatory*, remark *multiple optional*, so one
target satisfies the specification and this is upside rather than a gap closed. What makes it
worth measuring is the Functional Objective's wording (the system *identifies* and tracks a
*designated* target), and those verbs only bite when something else is on screen. Five
separations, one distractor identical in brightness and size to the designated target, on a
bearing that rotates through every relative geometry during a 20 s run. A locked frame counts
as wrong when the tracker's position is nearer the distractor's truth than the target's.

| Separation | In px | Wrong at acquisition | Transfers | Frames on wrong target | Mean error |
|---|---|---|---|---|---|
| 0.15 deg | 24 | **yes** | 22 | 48.78% | 11.702 px |
| 0.30 deg | 48 | no | 17 | 60.10% | 28.947 px |
| 0.50 deg | 80 | no | 10 | 24.30% | 19.589 px |
| 0.80 deg | 128 | no | 1 | 0.35% | 0.498 px |
| 1.20 deg | 192 | **yes** | 0 | 100.00% | 190.931 px |

Across the five, the stock tracker spent **46.67% of all locked frames on the wrong target** (46.26%
before TASK-A11, whose tracker change reshuffled the rows but not the total), locked the wrong one
at acquisition in 2 of 5, and transferred mid-track in **4 of 5**; at 1.20 deg it held the distractor from
acquisition to the end. Separation predicts none of it, which is the tell that this is not a resolution
problem: the system had no rule for which target was meant.

**That is worse than losing lock.** A tracker holding the wrong source reports a confident,
low error against a target nobody asked for, and hands it to fine pointing; mean error cannot
tell a swap from a noise-driven loss, hence the wrong-target column.

With the opt-in `IdentityDetector` of section 4, every row reads 0 transfers, **0.00%** of
frames on the wrong target and **0.116 px** mean error, exactly the single-target control, at
every separation. A distractor then costs nothing measurable.

**A self-inflicted failure, recorded.** The first designation rule used boresight as the hint
and held the distractor on 5 of 5; at the four widest separations the mean errors, 48.011,
80.008, 128.013 and 192.017 px, are the separations almost exactly. The scene puts the
distractor between boresight and target by construction. A flaw in one's own test that yields a
clean, confident, wrong number is what gets written up as a finding if nobody checks.

### Summary of the evidence

| Claim | Evidence | Verdict |
|---|---|---|
| Tracks to well within 10 px in benign and moderate conditions | 10 of 12 scenarios, best 0.09 px | supported |
| Tracks random motion, one of the four mandatory motions | clear air: 10 of 10 report seeds, 0 of 20 before TASK-A9; 6.80 to 9.15 px over all 20; the fix cost jitter until TASK-A19 | supported on the report seeds, **thin margin** |
| Holds the annexure's linear platform motion, up to 20 px/frame | 20 of 20 report runs, 6.44 px at 20 px/frame, p95 50.66 px | supported; turns cost the tail |
| Tracks a square target | 11 of 12 flux-matched, 12 of 12 Gaussian, on visible-frame loss (11 of 12 each over all frames) | measured, not adopted |
| Works on a supplied video | H.264 round trip: 0.363 px at crf 18; at crf 28 7.036 px mean but **35.996 px RMSE**, 227.315 px worst frame | **depends on the encoder** |
| Re-acquires within 1 s | 0.80 s | supported, 20% margin |
| Acquires within 2 s from an arbitrary position | the application, 20 held-out starts: 80 of 80 runs at 10 deg/s, 74 of 80 at 5; studies 29.8% to 89.2% | met at 10 deg/s; **not at the default 5 deg/s** |
| Survives every disturbance maximum at once | 3.88 px, 5.83% loss, 36.5% saturation | **not supported** |
| Tracks through impulse noise and low light | 40 of 40 and 64 of 80 held-out runs; 2.93 px at 2% in rain | since TASK-A12, **not low light under random motion** |
| Turbulence model matches theory | exponent 1.652 vs 1.667 | supported; screens not in use |
| Tracks through scintillation | 0.504 px at Rytov 3.81, but 7.00% loss | accuracy holds, **loss missed** when severe |
| Identifies and holds a designated target among distractors | stock 46.67% of locked frames on the wrong one; identity detector 0.00% at every separation | supported, with the opt-in detector |
| Sustains 20 FPS | hardware-dependent, see section 6 | conditional |
| The learned scorer improved on the classical baseline before A19 | Then 10 of 12 against 9: random walk lowlight, at 4.5% loss; on the worst case it abstains, 93.7% loss | by one scenario, **thin margin**; A/B only |

## 8. Future improvements

Ordered by marks at stake rather than by ease.

### The last 6 runs at 5 deg/s

They all start in the band the application's search reaches third, as the study's 13 misses start
beyond its first view. Reaching that band sooner, or a search field as tall as the screen, would
each be a new pre-registered trial.

### What the phase screens would still buy

`turbulence.py` is off the tracking path because section 6 measures its angular effects as
sub-pixel here. A screen would capture aperture averaging and saturated scintillation, the Rytov
3.806 regime, which a log-normal draw does not; a larger aperture or a longer path would need it.

### More than one distractor, and where the bearing hint comes from

The sweep uses one distractor of identical brightness; three, or one brighter than the
designated target, are not measured. Nor is the hint: the experiment gives a bearing with a stated
20 px error, where a real terminal's comes from an ephemeris or a prior acquisition, unbounded here.

### Hardware in the loop

Everything here is measured against a simulator with a model gimbal. The next step is a physical
camera on a real mount observing a real beacon: vignetting, fixed-pattern noise, gimbal backlash
and resonance, a non-stationary atmosphere. We expect worse errors; the simulated limits come first.

### What would change our minds

The compound worst case fails on loss at 36.5% saturation, down from 66.1% and 90.2% as TASK-A19
changed only the tracker and TASK-A12 only the detector. If a faster control loop or a higher slew cap
brought what remains down without improving mean error, the rest is not control authority either and
the detector is still the place to look. That experiment is cheap, has not been run, and is next.

---

## Appendix A: provenance of every number

Every numeric claim, with its file and the script that produced it; a claim with no source is
deleted, and Appendix B records those. `python docs/check_provenance.py` confirms every cited
file exists and every decimal in sections 1 to 8 appears here or in a cited file. Integers are
not checked: in prose they would raise more false alarms than findings.

### Specification, geometry and configuration

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| SPEC-1 | The five targets: acquisition 2 s, tracking error 10 px, target loss under 5%, re-acquisition 1 s, throughput 20 FPS | `core/fsoc_spike.py` | problem statement, encoded as `TARGETS` |
| SPEC-2 | Four scored bands and weights, 20 / 30 / 30 / 20 | `README.md` | specification annexure, transcribed |
| SPEC-3 | Five mandatory deliverables, report 10 to 15 pages | `briefs/BRIEF-lane-C-report-and-logs.md` | quoted |
| GEO-1 | Sensor 640 x 480 px over a 4.0 x 3.0 deg field: 0.00625 deg and 109.08 microradian per pixel, so the 10 px target is 1.091 mrad; slew cap 5.0 deg/s | `baseline/performance_log.json` | `core/make_evidence.py` |
| GEO-2 | Nominal frame rate 30 FPS | `core/fsoc_spike.py` | `FPS_NOMINAL`, a declared constant |
| TRK-1 | 26.7 px per frame of correction authority at the slew cap; gimbal travel limit plus or minus 2.5 deg | `core/fsoc_spike.py` | printed by `main()`; `GIMBAL_LIMIT_DEG` |
| PLT-1 | Wobble of 20 px amplitude at 0.8 Hz, peaking at 3.35 px/frame; the annexure's linear rate a separate attribute since TASK-A11 | `core/fsoc_spike.py` | comments on `platform_wobble_px`, `platform_px` |
| PLT-2 | Linear platform, 5 to 20 px/frame, seeds 5 to 9 reported: 0 of 20 held before TASK-A11, 20 of 20 after, mean 0.78, 1.77, 3.58, 6.44 px, loss 4.33%; grid run p95 50.66 px; 3.75 deg/s at 20 px/frame; turning at 200 px | `baseline/platform_boundary.json`, `baseline/platform_boundary_before.json`, `tasks/TASK-C10.md`, `baseline/scenario_baseline.json` | `core/platform_boundary.py`; means over report seeds; lane A's A11 record |
| TRK-2 | Restart after 3 rejected detections on a line within 12 px, 4 px before TASK-A9; search window 70 px, widening 40 px a missed frame | `core/fsoc_spike.py`, `tasks/TASK-C10.md` | `REINIT_AFTER`, `REINIT_TOL_PX`, `SEARCH_ROI_PX`, `SEARCH_ROI_GROWTH_PX`; the old value from lane A's A9 record |

### Measured tracking results

"As above" in the last column is `core/fsoc_spike.py` run via `verify.py --update-baseline`.

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| PERF-TABLE | The full 13-row table, every field, verbatim | `baseline/scenario_baseline.json` | as above |
| A9-1 | The table's bracketed values: before TASK-A12 on two rows, before TASK-A19 on jitter and the worst case; jitter 11.04 px before TASK-A9 | `tasks/TASK-C10.md`, `docs/sources/shape-motion-results-a11.txt`, `tasks/TASK-A19.md` | lane A's A9 and A12 records; `core/shape_motion_results.py` after TASK-A11 |
| A12-2 | Report seeds 10 to 19, once: low light 64 of 80 against 18, under random motion median 10.20 and 11.84 px; salt and pepper 40 of 40 against 10; jitter 0 of 40, its change broke random motion, seed 14 at 23.67% loss | `baseline/hard_conditions.json`, `tasks/TASK-A12.md` | `core/hard_conditions.py` |
| PERF-1 | 10 of 12 scenarios meet all four machine-independent targets; 9 before TASK-A19, which took jitter from 14.06 to 0.92 px; 7 of 11 before TASK-A11 | `baseline/scenario_baseline.json` | as above |
| PERF-2 | Best mean error 0.09 px; acquisition 0.07 s everywhere; re-acquisition 0.80 s. Worst case, every annexure maximum: 3.88 px, 5.83% loss, 36.5% saturation since TASK-A19; 53.25 px, 27.83%, 66.1% before it; 449.33 px, 13.50%, 90.2% before TASK-A12 | `baseline/scenario_baseline.json`, `tasks/TASK-C10.md`, `tasks/TASK-A19.md` | as above; before values: lane A's A12 and A19 records |
| PERF-3 | In-memory frame source, never encoded: 0.36 px mean error, all four deterministic targets met, controller saturation 0.0% because the path is open-loop | `baseline/scenario_baseline.json` | as above |
| VID-1 | Round trip on the same scenario, seed and 600 frames, PyAV 18.1.0: arrays 0.362 px mean, 0.882 px RMSE, 6.479 px max, 4.33% loss; H.264 crf 18 0.363, 0.883, 6.509, 4.33%; compression at crf 18 costs 0.001 px | `GAPS-AGAINST-THE-RUBRIC.md` | `core/video_roundtrip.py`, recorded by lane A under TASK-A5 |
| VID-2 | Since TASK-A11, identical after A9: crf 23 0.335 px mean, 1.363 RMSE, 23.866 max, 4.33% loss; crf 28 7.036 px, 35.996, 227.315, 0.50%. As first published: crf 23 0.595, 3.505, 54.075, 4.50%; crf 28 20.138, 102.462, 794.705, 2.17% | `GAPS-AGAINST-THE-RUBRIC.md` | `core/video_roundtrip.py`, recorded by lane A under TASK-A5, re-measured under TASK-A9 |
| VID-3 | 2000 x 2000, end to end: 5.44 FPS in our blind review. One laptop (i7-1360P), 5 held-out videos; median, with a 0.9 s dropout, slowest: 24 Sept, TASK-A10, 39.00, 35.92, 35.30; 25 Sept, as submitted, run once, 26.80, 20.53, 18.34, below 20; that hour, the code before TASK-A12 on the seed 7 tuning video: 29.86, 30.54 (39.94 on 24 Sept); 28 Sept, rerun after seeing it: 30.58, unpublished; tracking identical. Open: first locks up to 39.45 px; after the dropout 21.77 to 47.13 px with TASK-A26b's restart, lock on 5 of 27 beaconless frames | 5.44: `docs/submission/JUDGE-REPORT.md`; 24 Sept: `baseline/fullscreen_video.json`; 25 and 28 Sept: `baseline/fullscreen_video_a12.json` | the review's re-execution; `core/fullscreen_video.py` |
| PERF-4 | Salt and pepper at the annexure maximum, 0.14 px since TASK-A12, 8.22 px before it, 9.02 px before TASK-A9; circular motion 0.12 px under the constant-acceleration state | `baseline/scenario_baseline.json`, `tasks/TASK-C10.md` | as above |
| SHP-1 | At equal peak a square carries 1.48 times the Gaussian's signal, 1.007 flux-matched. Flux-matched square: 11 of 12 on visible-frame loss (Gaussian 12 of 12; 11 of 12 each over all frames); ahead on 6 by up to 0.14 px, behind on 5 by up to 0.55 px. Spiral 0.48 px, sinusoidal 0.27 px. Before TASK-A11, 8 of 11 against 7, spiral 0.65 px | `docs/sources/shape-motion-results.txt`, `docs/sources/shape-motion-results-a7.txt` | `core/shape_motion_results.py`, 2026-09-29 and 2026-09-22 |
| SHP-2 | Flux-matched square against the Gaussian: salt and pepper 0.16 px against 0.14 px, random walk lowlight 7.16 px against 7.30 px, all at 4.33% loss; worst case 5.31 px at 13.33% (9.81% visible) against 3.88 px at 5.83% (1.93%) | `docs/sources/shape-motion-results.txt` | `core/shape_motion_results.py` |
| SHP-3 | Plateau bias on a 20 px square, argmax at a corner: -2.29 px in each axis, 3.24 px | `core/test_target_shapes.py` | its flat-top test and docstring |
| RND-1 | Random motion, clear air, default noise, 20 s. After TASK-A9's fix: report seeds 10 to 19, 10 of 10 hold; tuning seeds 0 to 9, 8 of 10; all 20, mean 6.80 to 9.15 px, 0.85 to 3.20 px inside 10 px, p95 29.16 to 34.68 px. Before: 0 of 20, mean 13.13 to 18.29 px, median 15.11, loss 6.17 to 14.67%; four pre-registered hypotheses refuted | `baseline/random_motion.json`, `tasks/TASK-C10.md` | `core/random_motion.py`; before values and hypotheses from lane A's A9 record |
| IMP-1 | 2% salt and pepper, rain, noise 15, Poisson, 800 x 600 at 8 deg/s: 2.93 px since TASK-A12, 25.36 before it, 26.74 before TASK-A9, 263.79 before TASK-A11. Without impulse noise 3.16 px | `core/test_scenario_io.py` | its impulse-noise docstring |

### Acquisition: over the full screen, and searching wider before handover

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| CDF-1 | 500 spawns over a 2000 px, 12.5 deg area, expanding square, 15% tile overlap; arms paired on seeds; all 500 acquired, 0 past 25 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-2 | Baseline arm, 5 deg/s: 29.8% within 2 s, 149 of 500; median 3.750 s, p90 12.603 s, p95 13.800 s, slowest 22.767 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-3 | Improved arm, 10 deg/s, half-tile offset on alternate passes: 49.4%, 247 of 500; median 2.033 s, p90 6.867 s, p95 7.267 s, slowest 11.833 s; paired over the same spawns, 429 faster, 10 slower, 61 unchanged | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-4 | Inside the initial FOV: 53 runs, median 0.067 s in both arms. Outside: 447 runs, median 4.600 s baseline, 2.533 s improved | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-5 | Waypoint defect: 10 of 25 waypoints at plus or minus 6.800 deg against a plus or minus 6.250 deg limit, arrival tolerance 0.05 deg; clamped, timeouts 13 of 40 to 0 of 40, within-2 s unchanged at 16 of 40. Withdrawn 2026-09-02 figures, acquired runs only: median 2.367 s, p90 5.1 s, p95 5.633 s, 169 of 500 timed out | `tasks/TASK-C5.md` | lane A under TASK-A1; the withdrawn ones are not regenerable |
| WFA-1 | Nine cells, 120 seeded spawns each at a 10 deg/s cap, no timeouts; tiling follows the field, 25 waypoints at 4 deg and 9 at 12.5 deg | `baseline/wide_fov_acquisition.json` | `core/wide_fov_acquisition.py` |
| WFA-2 | 12.5 deg: 89.2% within 2 s, median 0.167 s, timed after handover to 4 deg; its 13 misses all start above 4.69 deg, outside the first view, 9.4 deg tall. 8.0 deg: 60.8%, median 1.533 s. 4.0 deg control: 42.5%, median 2.600 s, a consistency check and not a reproduction | `baseline/wide_fov_acquisition.json`, `tasks/TASK-A14.md` | `core/wide_fov_acquisition.py` |
| WFA-3 | Sky fraction 0.0 to 1.0, same result in every cell; all-sky at 12.5 deg: background 176 counts, SNR 13.2 against 39.5 all-dark, floor 5.0 | `baseline/wide_fov_acquisition.json` | `core/wide_fov_acquisition.py`, `snr()` |
| ANX-1 | The application, annexure default (TASK-A16): random start on 2000 x 2000, camera at centre, 4 motions x 20 held-out seeds (300..319), 80 of 80 found per arm. 5 deg/s: 74 of 80 within 2 s, median 0.950 s, slowest 2.100 s; 16 of 20 starts on every motion, 17 pre-registered; 6 late runs, 1 to 3 frames. 10 deg/s: 80 of 80, median 0.550 s, slowest 1.167 s. All four targets 7 of 80 per arm, 73 and 79 from the first lock; before TASK-A14, 12 found | `baseline/annexure_default.json`, `tasks/TASK-A16.md` | `core/annexure_default.py` |

### Learned scorer, always beside its classical baseline

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| AI-1 | 0.997 on 16,000 training; 0.9965 on 8,000 held out | `baseline/ai_scorer_results.json` | `core/ai_scorer.py` |
| AI-2 | Classical 9 of 12 and learned 10 of 12 scenarios meet all five targets; nine of twelve unchanged by the scorer on error, loss and re-acquisition | `docs/sources/ai-scorer-results.txt` | `core/ai_scorer.py`, both arms on the TASK-A12 commit |
| AI-3 | Salt and pepper 10%: classical 0.143 px at 4.3% loss since TASK-A12, learned 2.000 px at 2.7%. Random walk lowlight: classical 10.842 px at 4.3%, 13.138 before; learned 7.284 px at 4.5% with 0.833 s re-acquisition, inside all five targets | `docs/sources/ai-scorer-results.txt`, `baseline/ai_scorer_results.json` | as AI-2; the before values from the committed run |
| AI-4 | Compound worst case: classical 53.252 px at 27.8% loss since TASK-A12, 449.333 before; learned 76.795 px at 93.7% | `docs/sources/ai-scorer-results.txt`, `baseline/ai_scorer_results.json` | as AI-3 |
| AI-6 | Before TASK-A11: salt and pepper 11.685 px classical, 3.585 px learned; 7 of 11 and 8 of 11, reproduced by TASK-A8. After TASK-A11 and before TASK-A9, both arms 9 of 12 | `tasks/TASK-C10.md` | `core/ai_scorer.py`, as TASK-A8 printed it; lane A's A11 record |
| AI-5 | The learned arm locks on about 38 of 600 worst-case frames | `baseline/ai_scorer_results.json` | from AI-4 |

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
| MT-2 | Stock detector, frames on the wrong target: 48.78%, 60.10%, 24.30%, 0.35%, 100.00%; transfers 22, 17, 10, 1, 0; mean error 11.702, 28.947, 19.589, 0.498, 190.931 px | `baseline/multi_target_results.json` | `core/multi_target_run.py` |
| MT-3 | 46.67% of all locked frames on the wrong target, 1337 of 2865; wrong at acquisition 2 of 5, transferred mid-track 4 of 5. Before TASK-A11, 46.26% | `baseline/multi_target_results.json`, `tasks/TASK-C10.md` | summed over the five stock rows; lane A's A11 record |
| MT-4 | Identity detector: 0.00% wrong frames, 0 transfers, 0.116 px at every separation, matching the single-target control | `baseline/multi_target_results.json` | `core/multi_target_run.py` |
| MT-5 | Designation by a bearing hint carrying a deliberate 20 px error; association by nearest to the predicted position; opt-in subclass | `core/multi_target_run.py` | `IdentityDetector`, the class itself |
| MT-6 | The withdrawn boresight designation rule, 5 of 5 held on the distractor at 48.011, 80.008, 128.013 and 192.017 px | `tasks/TASK-A3.md` | measured by lane A under TASK-A3 |

### Hardware dependence, test methodology and the performance log

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| HW-1 | Four of five targets are machine-independent; the baseline counts four and stores throughput as null | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| HW-2 | A loaded laptop dropped to 13.8 FPS on two of the eleven scenarios of 2026-09-18, moving the five-target count from 7 of 11 to 6 of 11 | `tasks/TASK-C3.md` | measured and recorded by lane A |
| TST-1 | 12 disturbance scenarios plus the in-memory frame source path, 600 frames and 20 s each | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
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
