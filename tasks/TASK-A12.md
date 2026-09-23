# TASK-A12: low light, jitter at 20 px/frame, and impulse noise

Lane A. Round 3, task 6 of 8. One to two days. **After A9**, so the tracker is not tuned
twice against moving numbers.

## What fails, from the audit and our own runs

| condition | result |
|---|---|
| low light, noise 10, circular | 0 of 5 seeds pass (audit) |
| low light, noise 6 | 4 of 5 seeds fail, worst error 1031.65 px (audit) |
| jitter 20 px/frame | fails on 4 of 4 motions (audit) |
| salt and pepper 10% | fails on 3 of 4 motions (audit); the published scenario misses at 11.68 px |
| 2% salt and pepper in rain, noise 15, Poisson | 263.79 px, and 3.16 px without the impulse noise (ours, `core/test_scenario_io.py`) |

## Hypotheses, stated before any change

| | hypothesis | candidate |
|---|---|---|
| impulse noise | the 3 x 3 box smoothing spreads a 255-count spike into a blob that competes with the beacon | a 3 x 3 median prefilter before smoothing, which removes isolated impulses and barely moves a spot 5 px wide or more |
| low light | contrast gain 0.35 leaves the beacon about 73 counts above background against noise 10, too little for a box filter | a matched filter at the spot's size, and background statistics that clip the beacon out of the MAD |
| jitter 20 | a jump of up to 20 px a frame is gated out as an outlier by a filter whose measurement noise does not include jitter | measurement noise that includes the scenario's jitter, or an adaptive estimate of it |

## Definition of done

1. Reproduce each audit row on committed seeds first.
2. Test each hypothesis on its own before combining them, tuning on seeds 0 to 9 and
   reporting on 10 to 19.
3. **No regression is accepted silently:** every scenario that passes today must still pass,
   and every value that moves goes into the before-and-after table and the re-baseline.
4. The median prefilter touches the same detector every path uses; confirm through
   `make_detector` that `run()`, `trace()` and the GUI all get it.

## Then, in the same session

1. Mark TASK-A12 **DONE**.
2. Append to `TASK-C10.md` part 3: the before-and-after table.

## Chain

Next: `tasks/TASK-A13.md`. **If its research has not arrived, skip to `tasks/TASK-A15.md`,
and report A13 as blocked on research.**
