# reporting/ : lane C

Owned by lane C, see `briefs/BRIEF-lane-C-report-and-logs.md`.

Holds the automatic performance-log generator. The annexure names the required fields:
simulation duration, FPS, acquisition time, average and maximum tracking error, lock
retention rate, processing time.

## Running it

```bash
python reporting/performance_log.py              # all 12 scenarios, then the external path
python reporting/performance_log.py --only worst # one scenario, for a quick look
python reporting/test_performance_log.py         # schema and trace()-is-run() check, except FPS, about a minute
```

Both artefacts are written together at the end of the run, into `reporting/out/`
(gitignored, because generated output is not a source file):

| file | for |
|---|---|
| `performance_log.json` | machine-readable, a superset of ISRO's named fields |
| `performance_summary.txt` | human-readable, pass or fail visible without parsing JSON |
| `frames_<scenario>.csv` | one per run, the per-frame centroiding log |
| `error_vs_time_<scenario>.png`, `trajectory_<scenario>.png`, `targets_<scenario>.png` | three charts per run (TASK-C12), drawn with Pillow by `reporting/charts.py`: the error against the 10 px target with lock and loss shaded, truth against track on the screen, and the five targets measured against required. Section 6.6 of the user manual explains them. A run with no ground truth gets none |

A full run takes about three minutes; each scenario is 600 frames and the simulation is the
slow part, not the log.

## Comparing with a truth file (Benchmark Performance-2)

Compare an existing frame CSV with ISRO's truth file:

```bash
python reporting/compare_truth.py --frames reporting/out/frames_video.csv --truth truth.csv
```

Run the shipped video tracker first, then compare its CSV:

```bash
python reporting/compare_truth.py --video recording.mp4 --truth truth.csv --outdir reporting/out
```

Both commands write `compare_truth.json` and `compare_truth.txt`. They contain the input hashes,
frame counts, centroid and track error statistics, missing detections, and timing when a performance
log is supplied. Mark an absent beacon with `null` in JSON, empty x and y cells or a false `visible`
or `present` CSV value, or repeat `--absent-window START_S END_S`; both reports count absent frames,
detections on absent frames, and tracks reported on absent frames.
Use `--fps RATE` to set the video's frame rate; otherwise the tool reads it from the video container
or frames CSV, then assumes 30 fps and records the selected source in both reports.

For the seed 11 10-second dropout video, the `.truth.json` sidecar contains a truth point on every
frame and does not mark the blackout. The simulator applies `abs(t - induce_loss_at_s) < 0.45`, so
compare with `--absent-window 4.55 5.45`:

```bash
python reporting/compare_truth.py --video C:/path/to/fullscreen-2000x2000-seed11-10s-crf23-dropout.mp4 --truth C:/path/to/fullscreen-2000x2000-seed11-10s-crf23-dropout.truth.json --absent-window 4.55 5.45 --outdir reporting/out
```

Truth coordinates default to top-left origin; `--truth-origin center` shifts them by half of `--width`
and `--height`. `--truth-offset-px DX DY` is added to the truth coordinates (truth + offset = our pixel). Truth JSON list
indices are always zero-based; truth CSV frame keys use `--truth-frame-base 0` or `1` (default `0`).

## Entry point for lane B

```python
from reporting.performance_log import write_performance_log

write_performance_log(results, outdir=None)   # results: a list of core.fsoc_spike.run() dicts
```

That is the whole interface, and it is the function TASK-B3 should switch to. It returns
`(json_path, summary_path)`. `build_log(results)` and `summarise(log)` are available
separately if the GUI wants the document or the text without writing files.

## Where the seven fields come from

Four are returned by `core.fsoc_spike.run()` directly. Three are derived here, so that
`core/` did not have to change and no issue was needed:

| ISRO field | emitted as | source |
|---|---|---|
| simulation duration | `simulation_duration_s` | `frames / FPS_NOMINAL` |
| FPS | `frames_per_second` | `run()["fps"]` |
| acquisition time | `acquisition_time_s` | `run()["acq_s"]` |
| average tracking error | `mean_tracking_error_px` | `run()["err_mean_px"]` |
| maximum tracking error | `max_tracking_error_px` | `run()["err_max_px"]` |
| lock retention rate | `lock_retention_rate_pct` | `100 - run()["loss_pct"]` |
| processing time | `processing_time_s` | `frames / fps`, exact: `run()` defines `fps` as `n / t_compute` |

Field names carry their units so an evaluator can read the log without reading our code.
Beside the tracking error, the tracker's estimate against the true beacon, each run also gives
`raw_centroid_error_*_px`, the detection against the true beacon, and `pointing_error_*_px`,
the true beacon against the image centre, over locked frames, the raw centroid only where the
detector gave a centroid (`error_definitions` in the log says so); rivals quote one or the other, and the targets use the first.
The original schema's values are all still emitted alongside these, under the same names as
before where they were already self-describing.

## The rule this module exists to respect

The log reports what the run measured. It does not round a failure up, drop a scenario that
looks bad, or summarise twelve scenarios as "mostly passing". Two of our published results
miss ISRO's targets. The compound worst case, 53.25 px with 27.83% target loss and 66.1% controller saturation, is
one of the scenarios logged here, and the summary shows it failing with the targets it missed
listed. Full-screen acquisition, within 2 s in 29.8% of 500 random spawns at 5 deg/s and in
89.2% of 120 when the search runs at a 12.5 deg field, so missed at every configuration
measured, is a separate study (`core/acquisition_cdf.py`, `core/wide_fov_acquisition.py`)
and is reported in `docs/technical-report.md`, not in this log. A log that hides a failure is
worth less than no log.
