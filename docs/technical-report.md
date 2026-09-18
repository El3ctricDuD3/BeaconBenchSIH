# Technical report: AI-based virtual camera tracking for coarse alignment of mobile FSOC terminals

SIH 2026 problem statement 26169, ISRO / Department of Space.

**Status: skeleton (TASK-C2).** Section headings and outlines are final; the prose is
TASK-C3. Every number the finished report will state is listed in
[the provenance table](#provenance-of-every-number) below, with the file it comes from and
the script that produced that file. Nothing gets written from memory or copied off a slide.

Target length 10 to 15 pages, per the problem statement.

---

## Contents

The eight headings below are ISRO's own section list, in ISRO's own order, quoted from the
problem statement via `briefs/BRIEF-lane-C-report-and-logs.md`. An evaluator scoring against
a list finds evidence fastest when the document uses that list's headings.

1. [Problem understanding](#1-problem-understanding)
2. [System architecture](#2-system-architecture)
3. [Description of software modules](#3-description-of-software-modules)
4. [Tracking methods](#4-tracking-methods)
5. [AI methods](#5-ai-methods)
6. [Test methodology](#6-test-methodology)
7. [Performance analysis](#7-performance-analysis)
8. [Future improvements](#8-future-improvements)

---

## 1. Problem understanding

**Target length: 1 page.**

Outline:

- What coarse alignment is for in a mobile FSOC link, and why a camera does it: the optical
  beam is far narrower than the pointing uncertainty of a vehicle-mounted terminal, so
  something has to close the gap before fine tracking can lock.
- What the problem statement actually asks for, stated as its five performance targets
  (`SPEC-1` through `SPEC-5`) rather than paraphrased.
- The four scored bands and their weights (`SPEC-6`), so the report's own structure is
  visibly aligned to how it will be marked.
- The five mandatory deliverables (`SPEC-7`), and where each one lives in this repository.
- Scope boundary, stated plainly: this is a simulated testbed, not flight software. The
  scene is rendered, the disturbances are injected, and the gimbal is a model. What that
  does and does not license us to claim.

---

## 2. System architecture

**Target length: 1.5 pages, including one block diagram.**

Outline:

- The closed loop, one stage at a time: frame source, detector, tracker, controller, gimbal
  model, and the ego-motion feedback path that closes back onto the tracker.
- The frame-source abstraction and why it is the architecture's load-bearing decision:
  `SceneFrameSource` and `ArrayFrameSource` satisfy the same interface, so the identical
  tracker runs against rendered scenes and against externally supplied frames. Benchmark
  Performance-2 is 30% of the marks and is a frame-source swap, not a second system.
- Sensor and optical geometry (`GEO-1` to `GEO-5`), and the conversion that makes the pixel
  target physically meaningful (`GEO-6`): 10 px is 1.091 mrad at this geometry.
- Timing: nominal frame rate and per-run duration (`GEO-7`, `TST-2`).
- Control authority as a design constraint (`TRK-1`, `TRK-2`): at the slew cap the camera
  displaces the beacon by a fixed number of pixels per frame, which is what forces
  ego-motion compensation to exist at all.
- Block diagram, drawn from the above. No numbers on the diagram that are not in the table.

---

## 3. Description of software modules

**Target length: 1.5 pages.**

Outline, one subsection per module, each stating its inputs, outputs and single
responsibility:

- `core/fsoc_spike.py` — scene rendering, detection, tracking, control, and the scenario
  sweep. The measurement harness.
- `core/turbulence.py` — Kolmogorov and von Karman phase screens with subharmonic
  augmentation, plus the structure-function validation.
- `core/test_finite_screen.py`, `core/tune_subharmonics.py` — the two experiments that
  justify the turbulence generator's settings rather than asserting them.
- `core/ai_scorer.py` — the learned candidate scorer and the classical-versus-learned A/B.
- `core/acquisition_cdf.py` — full-screen acquisition over many random spawns.
- `core/make_evidence.py` — evidence panels.
- `reporting/performance_log.py` — the automatically generated performance log, one of the
  five mandatory deliverables. Emits all seven fields the problem statement names
  (`LOG-1`).
- `verify.py` — the acceptance gate. What each of its checks proves, and why the repository
  treats it as lane A's file that no other lane may edit.

Deliberately not claimed here: module line counts or file counts. They change with every
commit, so they would be stale by the time the report is read.

---

## 4. Tracking methods

**Target length: 2 pages.**

Outline:

- Detection: how a candidate beacon is found in a noisy frame, and how the previous estimate
  narrows the search.
- The filter and its state. Why a constant-acceleration state rather than constant-velocity:
  curved trajectories leave a characteristic signature that a constant-velocity model cannot
  follow.
- Lock, loss and re-acquisition: what counts as each, since the lock retention rate and the
  re-acquisition time in the performance log are defined by these transitions.
- Ego-motion compensation. The filter operates in a camera-compensated frame, so commanded
  gimbal motion is removed rather than being presented to the filter as target motion. This
  is the single most consequential decision in the tracking path (`TRK-1` gives the size of
  the effect it cancels).
- Gimbal travel limits (`TRK-2`) and why an unbounded controller walks the camera off the
  scene and never recovers.

**Excluded from this section, deliberately.** `core/README.md` records three defects the
spike found, with before-and-after numbers: controller saturation dropping from 92% to
under 3%, mean error from 113.95 px to 0.12 px, and circular-path error from 33.90 px to
0.12 px. Those numbers describe intermediate states of the code during development. No
committed output file reproduces them and no current script regenerates them, so under the
rule that every number must be traceable they are not quoted in this report. The *defects*
and their fixes are described qualitatively, which needs no number. See
[what was dropped](#claims-dropped-for-want-of-a-source).

---

## 5. AI methods

**Target length: 1.5 pages.**

Outline:

- What the learned component is and, just as importantly, what it is not: it scores
  candidate detections, it does not replace the tracker or the controller.
- Features, training data and how the training set was generated from the same simulator.
- Training accuracy (`AI-1`), reported with the caveat that accuracy on a self-generated
  set is a sanity check, not evidence of field performance. The A/B below is the evidence.
- The classical-versus-learned A/B across all 11 scenarios (`AI-2`, `AI-3`), and the three
  scenarios where the difference is real (`AI-4` to `AI-9`). Each learned figure is stated
  beside its classical baseline, never alone.
- Honest reading of the result: the scorer helps most where the classical detector is
  confused by impulsive noise, and changes nothing in the seven scenarios that already pass.
  It does not rescue the compound worst case, which still fails.

---

## 6. Test methodology

**Target length: 1.5 pages.**

Outline:

- The disturbance model and the scenario grid (`TST-1`): what is varied, and why the maxima
  are the annexure's maxima rather than numbers we chose.
- Run length and frame count per scenario (`TST-2`, `TST-3`).
- The separate full-screen acquisition experiment and why it needs its own method: 11
  scenarios measure tracking once locked, acquisition needs many random spawns (`TST-4`).
- Determinism as a test property. The simulation is seeded, so the scenario table is
  compared against a committed baseline exactly rather than within a tolerance. Any drift
  is a real behavioural change. `verify.py` is what enforces this (`TST-5`).
- Why throughput is the one exception, checked against a floor rather than exactly, and
  where that floor is enforced (`TST-6`).
- The acceptance gate itself: what `verify.py` checks, in order, and what a green run does
  and does not prove.

---

## 7. Performance analysis

**Target length: 3.5 pages. This is the section that carries the marks.**

Outline:

- The full scenario table reproduced verbatim from the committed baseline (`PERF-TABLE`),
  all 12 rows including the external-frame-source path.
- Headline results: how many scenarios meet all five targets (`PERF-1`), best mean tracking
  error (`PERF-2`), acquisition time (`PERF-3`), re-acquisition time (`PERF-4`).
- Benchmark Performance-2, the external frame source (`PERF-5`, `PERF-6`). 30% of the marks,
  and the section states plainly that this path is open-loop because a pointing loop cannot
  be closed around pre-recorded video that does not respond to pan commands.
- **The two results that miss ISRO's targets, stated as results and not as footnotes.**
  Full-screen acquisition reaches the 2 s target in 29.8% of 500 random spawns (`CDF-4`)
  with a median of 2.367 s (`CDF-5`); the compound worst case fails at 420.07 px (`PERF-7`)
  with 92.0% controller saturation (`PERF-8`) and 13.0% target loss (`PERF-9`). Neither is
  rounded, softened or omitted. A stated limit is a design specification; an unstated one is
  a failure on stage.
- Acquisition analysed rather than merely reported (`CDF-1` to `CDF-11`): the distribution is
  bimodal, and splitting it by whether the beacon spawned inside the initial field of view
  explains why. That split is the argument for the wide-FOV sweep in section 8.
- Turbulence validated rather than asserted (`TUR-1` to `TUR-7`): the phase structure
  function against Kolmogorov theory, the subharmonic sweep that sets the level count, and
  the finite-screen experiment showing the residual deficit shrinks as the screen grows,
  which identifies it as the bounded simulation's finite outer scale rather than a generator
  bug.
- One paragraph of limitations that the numbers above do not cover.

---

## 8. Future improvements

**Target length: 1.5 pages.**

Outline, ordered by marks at stake rather than by ease:

- Wide-FOV acquisition mode and a sweep, aimed directly at the acquisition result in
  section 7. The bimodal split (`CDF-9`, `CDF-10`) is the evidence that this is the right
  fix rather than a guess.
- Wiring the validated turbulence generator into the scenario table. It is validated
  (`TUR-1` to `TUR-7`) but not yet used by the scenario sweep, which still uses the
  annexure's simpler contrast-based atmosphere. Stating this is a correctness obligation,
  not an optional disclosure.
- Multiple simultaneous targets. The annexure says "one or more moving targets" and its
  functional objective uses the verb "identifies"; neither is implemented.
- The remaining gaps recorded in `README.md` (`GAP-1`).
- What we would measure next, and what result would change our minds.

---

## Provenance of every number

Every numeric claim the finished report will make appears in this table. The rule from the
lane C brief: *every number in the report is regenerated from a committed output file, not
typed from memory or copied from a slide.* A claim with no traceable source is deleted from
the plan rather than marked TODO — see [the list of dropped
claims](#claims-dropped-for-want-of-a-source).

Verify this table mechanically:

```bash
python docs/check_provenance.py
```

It reads the table below, confirms every cited source file exists, and prints the two counts
TASK-C2 asks for.

### Specification constants

These come from ISRO's problem statement, not from our measurements, so "regenerate it" does
not apply. They are traced to the committed file that quotes the statement.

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
| PERF-1 | 7 of 11 scenarios meet all five targets | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-2 | Best mean tracking error 0.09 px | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-3 | Acquisition time 0.07 s | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-4 | Re-acquisition 0.80 s against a 1 s target | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-5 | External frame source, mean error 0.36 px | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-6 | External frame source meets all four deterministic targets | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-7 | Compound worst case fails at 420.07 px | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-8 | Compound worst case, 92.0% controller saturation | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-9 | Compound worst case, 13.0% target loss | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| PERF-10 | Salt and pepper at the annexure maximum, 11.68 px classical | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |

### Acquisition over the full screen

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| CDF-1 | 500 random spawns | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-2 | 331 acquired | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-3 | 169 timed out beyond 25 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-4 | 29.8% acquired within the 2 s target | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-5 | Median acquisition 2.367 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-6 | 90th percentile 5.1 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-7 | 95th percentile 5.633 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-8 | Slowest acquisition 23.533 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-9 | Spawned inside the initial FOV: 53 runs, median 0.067 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-10 | Spawned outside the initial FOV: 278 runs, median 2.917 s | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| CDF-11 | Search area 2000 px, 12.5 deg, expanding square with 15% tile overlap | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |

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

### Test methodology and the performance log

| ID | Claim | Source file | Generated by |
|---|---|---|---|
| TST-1 | 11 disturbance scenarios plus the external-frame-source path | `baseline/scenario_baseline.json` | `core/fsoc_spike.py` via `verify.py --update-baseline` |
| TST-2 | 600 frames per scenario | `baseline/performance_log.json` | `core/make_evidence.py` |
| TST-3 | 20 s simulated duration per scenario | `core/fsoc_spike.py` | `Scenario.duration_s`, a declared default |
| TST-4 | Acquisition measured over 500 spawns, separately from tracking | `baseline/acquisition_cdf.json` | `core/acquisition_cdf.py` |
| TST-5 | The acceptance gate and the checks it runs, in order | `verify.py` | the script itself |
| TST-6 | CI enforces a 60 FPS floor; the runner measured 84 to 100 FPS | `.github/workflows/regression.yml` | declared in the workflow |
| LOG-1 | The log emits all seven fields the problem statement names | `reporting/performance_log.py` | `ISRO_REQUIRED_FIELDS` |
| GAP-1 | Six known gaps, recorded and numbered | `README.md` | maintained by lane A |

---

## Claims dropped for want of a source

The brief's rule is that an untraceable claim is deleted from the plan, not carried as a
TODO. These were considered and dropped. They are listed so the decision is visible and
reversible rather than silent.

| Claim considered | Why it was dropped |
|---|---|
| Controller saturation fell from 92% to under 3% with ego-motion compensation | Recorded in `core/README.md` prose only. Describes a pre-fix state of the code that no committed output file holds and no current script regenerates. |
| Mean error fell from 113.95 px to 0.12 px with ego-motion compensation | As above. The 0.12 px end point is traceable (`PERF-TABLE`); the 113.95 px starting point is not. |
| Circular-path error fell from 33.90 px to 0.12 px with a constant-acceleration state | As above. |
| Closing the loop around pre-recorded video gave 87% saturation | Recorded in `core/README.md` prose only. The open-loop result is traceable (`PERF-5`); the closed-loop comparison is not. |
| Throughput of 22 to 41 FPS, or any figure measured on a developer laptop | Machine-dependent and not comparable between machines. `baseline/scenario_baseline.json` records FPS but deliberately excludes it from exact comparison. The report cites the CI floor instead (`TST-6`). |
| Module line counts or a count of files in `core/` | Changes with every commit, so it would be stale before the report is read. |

If lane A wants any of the first four in the report, the fix is to commit the output that
produces them, not to quote the README. Three of them are before-and-after measurements of
code that no longer exists in that state, so reproducing them means re-running a reverted
build; that is lane A's call to make, and the report simply omits them until then.

---

## How to regenerate every source

```bash
python verify.py --update-baseline       # baseline/scenario_baseline.json   (lane A only)
cd core && python make_evidence.py       # baseline/performance_log.json     (lane A only)
cd core && python ai_scorer.py           # baseline/ai_scorer_results.json   (lane A only)
cd core && python acquisition_cdf.py     # baseline/acquisition_cdf.json     (lane A only, slow)
cd core && python test_finite_screen.py  # docs/sources/turbulence-finite-screen.txt
cd core && python tune_subharmonics.py   # docs/sources/turbulence-subharmonics.txt
python reporting/performance_log.py      # reporting/out/, the deliverable log
```

The four `baseline/` files are lane A's and are already committed; lane C reads them and
never regenerates them. The two `docs/sources/` files are lane C's own, captured because
no committed output for the turbulence validation existed. Both scripts are seeded
(`default_rng(23)` and `default_rng(11)`), so re-running reproduces them exactly.
