# TASK-A11: platform motion as the annexure defines it

Lane A. Round 3, task 2 of 8. About half a day. **Second, because a published claim is false
today and it sits on the submission's feasibility slide.**

## What the annexure says, verbatim, and what we built

> **Platform Motion: +/- 20 pixels/frame (max.)** User selectable. **Default/Mandatory:
> Linear.** Optional: Circular, random, spiral, figure of 8, etc.

What `SceneFrameSource.frame()` does: `plat_x = platform_px * sin(2 pi 0.8 t)`,
`plat_y = platform_px * cos(2 pi 0.6 t)`. With `platform_px = 20` that is a 20 **pixel
amplitude** wobble whose largest step is **3.35 px/frame** in x and 2.51 in y, 17% of the
stated rate, and not the mandatory linear motion at all. The scenario is named
`platform 20px/frame (max)` and the report and manual call it the annexure maximum. The audit
measured true linear 20 px/frame failing the error target in 5 of 5 runs, at 10.12 to
39.16 px.

## Definition of done

1. **Relabel first, in its own commit.** Rename the scenario to what it is (a 20 px
   amplitude Lissajous wobble, 3.35 px/frame peak) and move its baseline key with
   `--update-baseline`. **No value may change**; the PR shows the rename is the only diff in
   `baseline/scenario_baseline.json`. The report and manual wording is lane C's, already in
   `TASK-C10.md` part 1.
2. **Platform motion becomes a selectable type in the annexure's unit.** Linear (the default
   and mandatory one), then circular, random, spiral and figure of 8, each parameterised by
   its maximum rate in **px/frame**, the annexure's unit. Two constraints on the design:
   - the existing wobble stays exactly reproducible, so the eleven's baseline does not move;
   - the scenario file names the fields in the annexure's words, and old scenario files still
     load, with the change stated.
3. **Decide and write down what "linear" means over a whole run.** A constant 20 px/frame for
   20 s is 12,000 px, 75 deg, far beyond the 12.5 deg screen and the +/-2.5 deg gimbal travel
   modelled here. A bounded interpretation is needed (for instance constant speed reversing
   inside the screen). Choose one, justify it in the docstring and the PR, and flag it as an
   interpretation, since the annexure does not say.
4. **Reproduce the audit's failure, then publish the boundary.** Linear at 5, 10, 15 and
   20 px/frame, 5 seeds each, committed to `baseline/`. Note the arithmetic that makes 20 the
   hard case: 20 px/frame at 30 fps is 3.75 deg/s against a 5 deg/s slew cap, a margin of
   1.33 before any target motion is added.
5. **Then improve it.** The tracker's `ego_shift` removes *commanded* camera motion; platform
   motion is uncommanded. Candidates to measure: estimating the platform rate from the
   background or from the track's common-mode drift, and feeding it forward to the
   controller; and the annexure's 10 deg/s slew option, which doubles the margin. Pre-register
   the acceptance test, tune on seeds 0 to 4, report on 5 to 9.
6. The new linear scenario joins the grid, which makes the headline "N of 12". Say so.

## Verification checks the PR must show

- `verify.py` PASS, and the relabel commit's baseline diff showing a key rename only.
- The boundary table (rate by seed) before and after the improvement, with which seeds tuned
  and which reported.

## Then, in the same session

1. Mark TASK-A11 **DONE**. That unblocks `TASK-B6` step 4's linear-platform item.
2. Add to `TASK-B6.md`: the new scenario fields and allowed values, one line each.
3. Append to `TASK-C10.md` part 3: before-and-after table, and the new headline count.

## Chain

Next: `tasks/TASK-A9.md`.
