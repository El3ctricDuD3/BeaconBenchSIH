# TASK-C7: scintillation and multi-target identity into the report

Lane C. Unblocked: TASK-A2 (#7) and TASK-A3 (#11) are merged.

## What this is

Two lane A results landed that the report does not have. Both are additive sections, not
corrections, so nothing already written becomes wrong. Both carry caveats that must survive
into the prose, because in both cases the caveat is the interesting part.

Sources: `baseline/scintillation_results.json`, `baseline/multi_target_results.json`,
`core/atmosphere_scales.py`, `core/scintillation_run.py`, `core/multi_target_run.py`, and
the RESULT sections of `tasks/TASK-A2.md` and `tasks/TASK-A3.md`.

---

## Part 1: atmospheric turbulence, and why the model is what it is

This belongs in section 6, test methodology, or section 5 if you prefer it beside the other
physics. It is the answer to an obvious evaluator question: *why is your atmosphere a
contrast reduction rather than a phase screen?*

**The argument, which is arithmetic and reproducible via `core/atmosphere_scales.py`:** the
annexure specifies 640 x 480 over 4 x 3 degrees, so one pixel is **109.1 microradians**. At
1550 nm with a 100 mm aperture:

| effect | angular size | in pixels |
|---|---|---|
| diffraction limit, lambda/D | 15.5 urad | 0.14 px |
| seeing, Cn2 1e-15 over 1 km | 5.0 urad | 0.05 px |
| seeing, Cn2 1e-14 over 1 km | 19.7 urad | 0.18 px |
| seeing, Cn2 1e-14 over 5 km | 51.9 urad | **0.48 px** |
| angle-of-arrival jitter, same worst case | 18.2 urad | 0.167 px |

**Every angular effect of turbulence is sub-pixel at this configuration, including the worst
case.** Rytov variance over the same conditions reaches **3.806**. Turbulence does not blur
or displace this beacon, it makes it flicker.

That justifies the annexure's own choice rather than apologising for it: its atmospheric
disturbance is specified as a "reduction in contrast and brightness", which is a crude but
directionally correct stand-in for scintillation.

**The model added:** log-normal irradiance, mean preserved, log-amplitude evolved as an
Ornstein-Uhlenbeck process so fades have duration rather than being redrawn white each frame.

**Results.** Reference with scintillation off: 0.116 px, 4.33% loss, 5 of 5.

| Rytov | conditions | tau | err mean | loss | targets met |
|---|---|---|---|---|---|
| 0.020 | Cn2 1e-15, 1 km | 10 / 40 ms | 0.116 px | 4.33% | 5/5 |
| 0.199 | Cn2 1e-14, 1 km | 10 / 40 ms | 0.133-0.134 px | 4.33% | 5/5 |
| 0.381 | Cn2 1e-15, 5 km | 10 / 40 ms | 0.151-0.154 px | 4.33% | 5/5 |
| **3.806** | Cn2 1e-14, 5 km | 10 / 40 ms | **0.504-0.513 px** | **6.83-7.00%** | **4/5** |

**Three caveats that must survive into the prose:**

1. It breaks on **target loss, not accuracy**. At Rytov 3.81 the error is 0.504 px, twenty
   times *inside* the 10 px target, while loss goes 4.33% to 7.00% against a 5% limit. The
   failure is losing lock during deep fades, not centroiding badly. Say that; it is a
   different engineering problem with a different fix.
2. **Coherence time made no measurable difference** at 10 ms against 40 ms. That was not the
   expected result and it is a negative one. Report it rather than omitting the column.
3. The **Rytov 3.81 row is past the weak-fluctuation regime** where the log-normal model is
   valid. Label it, do not quote it as clean.

---

## Part 2: multi-target identity, and the gap it exposed

This is a new subsection, probably in section 4 (tracking methods) with the result in
section 7 (performance analysis).

**Frame it correctly.** The parameter table says *Number of Targets: 1, mandatory*, remark
*multiple optional*, so one target satisfies the specification. The reason this exists is the
Functional Objective's wording: the system *"identifies"* and tracks a *"designated"* target.
Those words only bite when something else is on screen.

**The finding.** Across five separations with one identical distractor, the stock tracker
spent **46.26% of all locked frames on the wrong target**: wrong at acquisition in 2 of 5,
transferred mid-track in **5 of 5**.

Why that is worse than losing lock, and the report should say it in these terms: a tracker
that loses lock reports a loss. A tracker holding the wrong source reports a confident,
precise, low error against a target nobody asked for, and hands it to fine pointing. Mean
tracking error cannot see it, because a swap and a noise-driven loss produce the same large
number. It needed its own metric.

| separation | in px | detector | wrong at acq | transfers | frames on wrong target | mean error |
|---|---|---|---|---|---|---|
| 0.15 deg | 24 | stock | YES | 1 | 82.66% | 20.021 px |
| 0.15 deg | 24 | identity | no | 0 | **0.00%** | **0.116 px** |
| 0.30 deg | 48 | stock | no | 11 | 18.83% | 14.744 px |
| 0.30 deg | 48 | identity | no | 0 | **0.00%** | **0.116 px** |
| 0.50 deg | 80 | stock | no | 10 | 22.92% | 25.489 px |
| 0.50 deg | 80 | identity | no | 0 | **0.00%** | **0.116 px** |
| 0.80 deg | 128 | stock | no | 1 | 49.13% | 62.952 px |
| 0.80 deg | 128 | identity | no | 0 | **0.00%** | **0.116 px** |
| 1.20 deg | 192 | stock | YES | 3 | 55.70% | 108.002 px |
| 1.20 deg | 192 | identity | no | 0 | **0.00%** | **0.116 px** |

Single-target control: 0.116 px. The identity detector matches it exactly at every
separation.

**The fix, and why it is not threshold-tightening**, which is the question an evaluator will
ask: designation by nearest to a supplied bearing hint carrying a deliberate 20 px error, and
association by nearest to the **predicted** position rather than the brightest candidate.
Neither raises a threshold. Tightening until distractors vanish would also drop the real
beacon in the noisy scenarios, trading a measured failure for an unmeasured one.

**Include the self-inflicted failure.** The first designation rule used boresight and failed
5 of 5, holding the distractor perfectly: errors of 48.011, 80.008, 128.013 and 192.017 px
are the separations almost exactly, the signature of a solid lock on the wrong object. The
cause was the test geometry, not the tracker; the distractor's bearing at t = 0 is pi, so it
sits between boresight and the target by construction. It is in `TASK-A3.md` and it belongs
in the report too, because a clean confident wrong number produced by one's own scene is
exactly what gets written up as a finding if nobody checks.

---

## Definition of done

- Both parts written, with every caveat above intact.
- `IdentityDetector` is described as **opt-in**, so a reader understands the eleven annexure
  scenarios still run the unmodified detector and remain comparable.
- Multi-target is described as **upside, not a gap closed**, since the spec makes it
  optional.
- Provenance rows added for every new number, pointing at the baseline JSON and the script.
- Page count stays inside 10 to 15. If both sections will not fit, say so in the PR rather
  than silently cutting a caveat; caveats are the last thing to go.

## Verification checks the pull request must show

1. `python verify.py --lane c` ending in `RESULT: PASS`.
2. `python docs/page_count.py`, inside 10 to 15.
3. `python docs/check_provenance.py` PASS.
4. The three scintillation caveats and the self-inflicted-failure paragraph pasted into the
   PR, so the reviewer can confirm none were dropped for space.

## You own

`reporting/`, `docs/`.
