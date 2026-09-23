# TASK-A14: the annexure's default scenario, inside the application

Lane A. Round 3, task 5 of 8. About two days.

## The gap, from the annexure's own parameter table

| row | the annexure says |
|---|---|
| 1. Screen Size (min.) | 2000 x 2000 pixels |
| 6. Initial Camera Position | Centre of the Screen |
| 11. Initial Target Location | User-defined, **Default: Random** |

All eleven of our scenarios start the beacon inside the field of view. The audit disabled
the controller and found the beacon stays in view on every frame of all eleven, with
estimation error unchanged (0.11 against 0.12 px). **So nothing in the application tests
pointing or acquisition, and its default is not the annexure's default.** The full-screen
results, 29.8%, 49.4% and 89.2% within 2 s, come from study scripts
(`core/acquisition_cdf.py`, `core/wide_fov_acquisition.py`), not from `run()`.

## Definition of done

1. **`Scenario` gains the screen and the initial location, in the annexure's names:** screen
   size (at least 2000 x 2000), and initial target location, either `random` or explicit
   coordinates. The eleven keep their explicit starts, so none of their numbers move, and the
   file format says the annexure's default is random.
2. **`run()` acquires when the target is not in view,** starting from the centre of the
   screen, using the two-stage search the study measured best: search at a wide field, hand
   over to the 4 x 3 deg tracking field. The reported acquisition time is the lock after
   handover, as in the study.
3. **The study's numbers are reproduced from `run()`,** within the sampling spread of their
   own seeds, or the difference is explained. This is the check that the move into the
   application did not change the method.
4. **A new "annexure default" grid:** random initial location on the 2000 x 2000 screen, each
   of the four mandatory motions, at least 20 seeds each, every target reported. This is the
   grid that matches what ISRO's default scenario looks like, and it becomes a headline
   alongside the eleven, not a replacement for them.

## Verification checks the PR must show

- `verify.py` PASS, the eleven unchanged.
- The study's figures beside `run()`'s, same seeds.
- The new grid's full table, including its failures.

## Then, in the same session

1. Mark TASK-A14 **DONE**. That unblocks `TASK-B6` step 4's wide-field acquisition item.
2. Add to `TASK-B6.md`: the new scenario fields and how to request the acquisition stage.
3. Append to `TASK-C10.md` part 3: the new grid, and say that it is the annexure's default.

## Chain

Next: `tasks/TASK-A12.md`.
