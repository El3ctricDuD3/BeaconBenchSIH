# reporting/ — lane C

Owned by lane C, see `briefs/BRIEF-lane-C-report-and-logs.md`.

Holds the automatic performance-log generator. The annexure names the required fields:
simulation duration, FPS, acquisition time, average and maximum tracking error, lock
retention rate, processing time.

## Running it

```bash
python reporting/performance_log.py              # all 11 scenarios + the external path
python reporting/performance_log.py --only worst # one scenario, for a quick look
python reporting/test_performance_log.py         # schema self-check, under a second
```

Both artefacts are written together at the end of the run, into `reporting/out/`
(gitignored, because generated output is not a source file):

| file | for |
|---|---|
| `performance_log.json` | machine-readable, a superset of ISRO's named fields |
| `performance_summary.txt` | human-readable, pass or fail visible without parsing JSON |

A full run takes about three minutes; each scenario is 600 frames and the simulation is the
slow part, not the log.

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
The original schema's values are all still emitted alongside these, under the same names as
before where they were already self-describing.

## The rule this module exists to respect

The log reports what the run measured. It does not round a failure up, drop a scenario that
looks bad, or summarise eleven scenarios as "mostly passing". Two of our published results
miss ISRO's targets — full-screen acquisition at 30% within 2 s, and the compound worst case
at 420.07 px with 92.0% controller saturation — and both appear in the summary, named, with
the targets they missed listed. A log that hides a failure is worth less than no log.
