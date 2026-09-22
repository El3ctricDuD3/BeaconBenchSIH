# TASK-C9: the report and manual after the rubric gaps close

Lane C. **Part 1 merged in #18 on 2026-09-22.** Part 2 is below, at the end of this file.
This is the last lane C task.

## Part 1, done. Do not redo any of it.

Items 1, 2 and 3 are complete: the BP-2 number is replaced by the `.mp4` round trip, the
absence of ground truth on a supplied video is stated, and the dependency claim is correct
in both documents. `--video FILE` exists and its happy path has now been run against a real
25 fps file, so the manual's caveat that it was untested can go.

Everything below is the original brief, kept because part 2 still needs items 4, 5 and 6.

## Why it is last, and why it is not small

Five tasks are about to change things the report asserts. Doing this before they land means
writing it twice.

**The report is at 15 pages against a 10 to 15 limit.** Zero margin. Everything below has to
fit by cutting something else, and caveats are the last thing to go. If it will not fit, say
so in the pull request rather than dropping a caveat silently.

## What changes

1. **The Benchmark Performance-2 number is replaced, not supplemented.** Our published
   0.36 px was measured on uncompressed arrays we generated. TASK-A5 measures the same path
   through a real `.mp4`. Compression costs accuracy; whatever the round-trip number is, it
   is the one that describes the finale, and it replaces the array figure. Say what changed
   and why, rather than swapping the digits.
2. **Say plainly that a supplied video has no ground truth.** The software emits a centroid
   track; ISRO compares it against values they hold. Our error figures on that path come from
   our own round trip, not from their files, and the report should not blur the two.
3. **The dependency claim is corrected.** "NumPy and Pillow only" does not survive a video
   decoder. What survives: no GPU, no cloud, no internet, no external dataset, no downloaded
   model. Correct every place it appears; do not widen it quietly.
4. **New capabilities get a line each**, not a section: scenario files, square targets,
   spiral and sinusoidal motion, per-frame centroid logging with RMSE.
5. **The square-target results** sit beside the Gaussian ones, with the Gaussian stated as
   ours and why.
6. **The user manual** covers opening a video, the disabled pointing controls on a recording,
   the scenario file format, and reading the per-frame log.

## Definition of done

- Every item above written, page count inside 10 to 15, provenance rows for every new number.
- The BP-2 section makes it impossible to read the array number as a video number.
- No caveat from the existing report dropped to make room. If something had to go, the pull
  request names it and says why it was the safest cut.

## Verification checks the pull request must show

1. `python verify.py --lane c` ending in `RESULT: PASS`.
2. `python docs/page_count.py`, inside 10 to 15.
3. `python docs/check_provenance.py` PASS.
4. The rewritten BP-2 paragraph pasted in full.
5. A list of what was cut to make room, if anything.

## You own

`reporting/`, `docs/`.


---

# Part 2

> ## HOW TO RUN THIS. Updated 2026-09-22.
>
> **Part 1 is merged in #18. Do not redo any of it.** Start a fresh branch off main:
>
> ```
> git checkout main && git pull
> git checkout -b lane-c/report-part-2
> ```
>
> **Blockers as of 2026-09-22:** TASK-A6 merged (#21), TASK-A7 merged (#22), TASK-B5 is a
> draft with one measurement outstanding. So **items 1 to 5 and 7 below are ready now** and
> only item 6, the manual's paragraph on disabled pointing controls, needs B5.
>
> ### Do them in this order, and the order matters
>
> 1. **Make room in the report.** It is at 15 of 15 pages with zero headroom, by your own
>    measurement in #18, and everything else here adds material. Cut first, write second.
>    Cutting last is how a caveat becomes the cheapest thing to remove, and no caveat comes
>    out of that report.
> 2. **The impulse-noise paragraph.** Numbers and provenance are in the section below.
> 3. **Item 4**, a line each for scenario files, square targets, spiral and sinusoidal.
> 4. **Item 5**, square results beside the Gaussian. Read "The square comparison, and the
>    one way to get it wrong" below before writing a single number of this.
> 5. **The A7 plateau defect**, one line, for the same reason the 640x480 detector bound
>    got one.
> 6. **Item 6, the manual.** The scenario file format now; the disabled pointing controls
>    only if B5 has merged by the time you reach this. **If it has not, write everything
>    else, say so in the pull request, and do not guess at the GUI's behaviour from the
>    task file.** A sentence describing a control you have not seen is how a manual starts
>    lying.
> 7. **Delete the `--video` "untested" caveat** from the manual. Its happy path was run on a
>    real 25 fps file: 300 frames, 290 locked, acquisition 0.080 s, timestamps stepping
>    0.04 s. It is tested now.
>
> ### Numbers you need, so you do not have to go looking
>
> Run these yourself rather than copying from here, and if any of them disagrees with this
> file, **the run wins and you say so in the pull request**:
>
> ```
> python -m core.shape_motion_results        # square vs Gaussian, spiral, sinusoidal
> python core/test_scenario_io.py            # the impulse-noise isolation table
> python core/test_target_shapes.py          # the 3.24 px plateau bias
> ```
>
> ### Definition of done
>
> - Every item above written, page count inside 10 to 15, a provenance row for every new
>   number.
> - **No caveat from the existing report dropped to make room.** If something had to go, the
>   pull request names it and says why it was the safest cut.
> - `python verify.py --lane c` ends in `RESULT: PASS`.
> - `python docs/page_count.py` inside 10 to 15, `python docs/check_provenance.py` PASS.
> - Open the pull request, report its URL, and stop. Nilay merges.
>
> About half a day. This is the last task in lane C.


## Item 1 and 2: make the room, and add one finding

**The report is at 15 of 15 with zero headroom**, by your own measurement, and part 2 adds
square-target results plus three capability lines. That cutting work does not depend on
anything lane A is doing, so do it first rather than last, when the deadline is closer and
the temptation to drop a caveat is higher.

While you are in there, one finding from TASK-A6 that is ready now and does not need A6 to
merge. The first scenario written by hand rather than exported from our own list hit a
failure boundary we had not characterised:

| scenario | mean | p95 | saturation |
|---|---:|---:|---:|
| `salt&pepper 10% (annexure max)`, clear air, published | 11.68 px | 60.26 px | 6.1% |
| 2% salt and pepper, rain, noise 15, Poisson | **263.79 px** | 893.14 px | 24.7% |
| the same scenario with the impulse noise removed | 3.16 px | 7.94 px | 0.6% |
| the same scenario on the default 640x480 sensor | 312.86 px | 911.84 px | 48.5% |

Read together these say something our published result does not: **what decides the outcome
is not the impulse density, it is how much contrast the atmosphere has already removed
before the impulses land.** A fifth of the density is twenty times worse once rain has
scaled the beacon peak from 210 to 126. It is not the geometry either, since the default
sensor is the worse of the two.

This sharpens an existing published weakness rather than adding a new one, so it is a
paragraph, not a section. Source: `core/test_scenario_io.py`, the docstring of
`test_impulse_noise_in_poor_contrast_is_a_boundary_we_had_not_characterised`, which holds
the isolation table and the seed.

## Then: A6 and A7 merged on 2026-09-22, so items 4 and 5 are ready now

- **Item 4**, a line each: scenario files loaded from disk (#21), square targets, spiral
  and sinusoidal motion (#22).
- **Item 5**, square-target results beside the Gaussian ones, with the Gaussian stated as
  ours and why. **Read the next section before writing this one.**
- **Item 6**, the manual: the scenario file format and how to write one, plus the disabled
  pointing controls on a recording once B5 lands.

### The square comparison, and the one way to get it wrong

`python -m core.shape_motion_results` prints the eleven three times: Gaussian, square at
equal peak, and square carrying the same integrated signal.

**Use the flux-matched column.** At equal peak a 10 px square carries **1.48x** the
Gaussian's total signal, measured, because a square of side s integrates to s squared
times its amplitude while a Gaussian integrates to 2 pi sigma squared times its peak. An
equal-peak comparison therefore measures signal level, not shape, and the first version of
the A7 script made exactly that mistake and said so in its own docstring.

With the signal advantage removed:

```
all five targets met: 7 of 11 with a Gaussian, 8 of 11 with a flux-matched square.
Mean error over the 8 scenarios where both shapes held the target to within
1 percentage point of the same loss: square better on 6, worse on 2.
```

Three rows carry a caveat and the script prints it: on `WORST CASE all-max` and on
`salt&pepper 10%` the square's mean is **lower** and that is not an improvement, because it
held the target for less of the run and the mean then averages a smaller, easier set of
frames. **Every published figure stays Gaussian, including 420.07 px.**

### The defect A7 found, which deserves a line of its own

`argmax` returns the first maximum. A Gaussian has one, at its centre; a uniform square has
a plateau of them and the first is a corner, so the fixed centroid window sat off-centre
and truncated the target asymmetrically. On a 20 x 20 px square, the top of the annexure's
own size range, that was **3.24 px of error in a run that still passed the 10 px target**,
which is why it would have reached the finale unnoticed. Fixed, and the fix is off by
default so the Gaussian path is untouched by construction.

This belongs in the report for the same reason the 640x480 detector bound did: both were
found by implementing something the annexure asks for, and both would have cost marks
silently.

### Spiral and sinusoidal, measured

Both meet all five targets. Spiral 0.65 px mean, sinusoidal 0.27 px, Gaussian targets. The
tracker does not struggle on a spiral. Keep them labelled as the annexure's **optional**
extras rather than folded in with the mandatory four: "at least four: Straight Line,
Circular, Figure of 8, Random" is a requirement we meet, and claiming the optional ones as
part of it is claiming credit that was not offered.

## Verification checks part 2 must show

1. `python verify.py --lane c` ending in `RESULT: PASS`.
2. `python docs/page_count.py`, inside 10 to 15.
3. `python docs/check_provenance.py` PASS.
4. What you cut to make room, named, with why each was the safest cut.
5. The impulse-noise paragraph pasted in full.
