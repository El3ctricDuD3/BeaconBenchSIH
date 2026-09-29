"""Self-check for the performance log.

    python reporting/test_performance_log.py

Most checks use synthetic run dicts in the shape `core.fsoc_spike.run()` returns, so they
prove the schema and the verdict logic without re-running the simulation. The per-frame
checks cannot: they have to prove `trace()` is `run()` frame for frame, so they run every
scenario, shortened to 2 s with the forced dropout moved to 1 s so acquisition, loss and
re-acquisition are all exercised. That takes tens of seconds, not the minutes a full suite
takes. The full-length numbers are proved by `verify.py`, which runs the suite.
"""

import csv
import dataclasses
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from reporting.performance_log import (  # noqa: E402
    ISRO_REQUIRED_FIELDS, TRUTH_COLUMNS, build_log, error_kinds, export_centroid_track, record,
    scenarios, summarise, trace, write_frame_log, write_performance_log,
)

# A run meeting all five targets, and the published compound failure, values taken from
# baseline/scenario_baseline.json so the test fails if the schema stops describing them.
PASSING = {
    "scenario": "baseline clear circular", "frames": 600, "acq_s": 0.06666666666666667,
    "reacq_s": 0.8000000000000007, "err_mean_px": 0.11615, "err_max_px": 2.70180,
    "err_p95_px": 0.51611, "loss_pct": 4.333333333333334, "fps": 57.2694,
    "sat_pct": 1.3937282229965158,
}
FAILING = {
    "scenario": "WORST CASE all-max", "frames": 600, "acq_s": 0.06666666666666667,
    "reacq_s": 0.03333333333333499, "err_mean_px": 53.25, "err_max_px": 287.15,
    "err_p95_px": 168.6, "loss_pct": 27.83, "fps": 33.98, "sat_pct": 66.1,
}
# A run that never locks. core.fsoc_spike.run() leaves `errs` empty, falls back to an
# all-NaN array, and nanmean of that is NaN. No committed scenario reaches this, but lane
# B's GUI calls write_performance_log() with live runs where it is easy to reach.
NO_LOCK = {
    "scenario": "no beacon in frame", "frames": 600, "acq_s": None, "reacq_s": None,
    "err_mean_px": float("nan"), "err_max_px": float("nan"), "err_p95_px": float("nan"),
    "loss_pct": 100.0, "fps": 61.4, "sat_pct": 0.0,
}


def _strict(text):
    """Parse JSON the way a strict consumer does: NaN and Infinity are not valid JSON."""
    def reject(tok):
        raise AssertionError(f"artefact contains the bare token {tok!r}, which is not JSON")
    return json.loads(text, parse_constant=reject)


def test_all_seven_isro_fields_present_and_carry_units():
    for raw in (PASSING, FAILING):
        x = record(raw)
        for isro_name, key in ISRO_REQUIRED_FIELDS.items():
            assert key in x, f"{raw['scenario']}: missing {isro_name!r} (key {key!r})"
            assert x[key] is not None, f"{raw['scenario']}: {key} is None"
            # units live in the name, so an evaluator never has to guess
            assert key.endswith(("_s", "_px", "_pct", "_second")), \
                f"{key} does not carry its unit"
        assert x["mean_tracking_error_px"] == raw["err_mean_px"]


def test_derived_fields_are_exact():
    x = record(PASSING)
    assert x["simulation_duration_s"] == 600 / fs.FPS_NOMINAL == 20.0
    assert x["lock_retention_rate_pct"] == 100.0 - PASSING["loss_pct"]
    # run() defines fps as frames / t_compute, so this inverts to the compute time exactly
    assert abs(x["processing_time_s"] - 600 / PASSING["fps"]) < 1e-12
    assert abs(x["processing_time_per_frame_ms"] - 1000 / PASSING["fps"]) < 1e-9


def test_verdicts_match_core():
    assert record(PASSING)["verdict"] == "PASS"
    assert record(PASSING)["targets_met"] == "5/5"
    assert record(FAILING)["verdict"] == "FAIL"
    # core scores four machine-independent targets plus FPS; agreement is asserted inside
    # record(), this just proves the failing case really is scored as failing
    assert fs.verdict(FAILING)[0] < 5


def test_failing_run_names_which_targets_it_missed():
    x = record(FAILING)
    missed = {t["target"] for t in x["targets"] if t["verdict"] == "FAIL"}
    assert "mean tracking error" in missed, missed
    assert "target loss" in missed, missed
    text = summarise(build_log([PASSING, FAILING]))
    assert "WORST CASE all-max" in text
    assert "FAIL" in text
    assert "53.25" in text, "the published failure boundary must appear unrounded"
    assert "1/2" in text, "the header must state how many scenarios met every target"


def test_write_produces_both_artefacts():
    with tempfile.TemporaryDirectory() as d:
        jp, sp = write_performance_log([PASSING, FAILING], d)
        assert jp.exists() and sp.exists()
        log = json.loads(jp.read_text(encoding="utf-8"))
        assert log["scenarios_meeting_all_targets"] == "1/2"
        assert len(log["runs"]) == 2
        summary = sp.read_text(encoding="utf-8")
        # the whole point: verdict visible without parsing JSON
        assert "VERDICT:" in summary and "ISRO target" in summary


def test_no_lock_run_emits_valid_json_not_nan():
    x = record(NO_LOCK)
    # every required field is still present, explicitly null rather than missing
    for isro_name, key in ISRO_REQUIRED_FIELDS.items():
        assert key in x, f"missing {isro_name!r} (key {key!r})"
    assert x["mean_tracking_error_px"] is None
    assert x["max_tracking_error_px"] is None
    assert x["verdict"] == "FAIL"
    with tempfile.TemporaryDirectory() as d:
        jp, sp = write_performance_log([NO_LOCK], d)
        raw = jp.read_text(encoding="utf-8")
        assert "NaN" not in raw, "bare NaN token written to the artefact"
        log = _strict(raw)
        assert log["runs"][0]["mean_tracking_error_px"] is None
        summary = sp.read_text(encoding="utf-8")
        assert "nan" not in summary.lower(), "summary printed 'nan' instead of unavailable"
        assert "unavailable" in summary


def test_simulation_duration_annotation_uses_the_nominal_rate():
    # duration is frames / FPS_NOMINAL, so annotating it with the measured processing rate
    # made the line contradict itself: 600 frames at 56.3 FPS is 10.7 s, not 20 s
    text = summarise(build_log([PASSING]))
    assert f"600 frames at {fs.FPS_NOMINAL:.0f} FPS nominal" in text, text
    assert f"at {PASSING['fps']:.1f} FPS)" not in text


def _short(sc):
    # 2 s leaves room for the forced dropout at 1 s to drop lock and re-acquire, so the
    # comparison covers the transitions as well as steady tracking
    return dataclasses.replace(sc, duration_s=2.0, induce_loss_at_s=1.0)


def _handoff(truths=True):
    """The external-frame-source run, shortened: pre-rendered frames, with or without truth."""
    sc = _short(fs.Scenario("prerendered handoff", motion="figure8", atmosphere="haze",
                            noise_sigma=10, seed=7))
    gen = fs.SceneFrameSource(sc)
    frames, gts = [], []
    for i in range(int(sc.duration_s * fs.FPS_NOMINAL)):
        t = i * fs.DT
        frames.append(gen.frame(t, 0.0, 0.0))
        gts.append(gen.truth(t))
    return sc, frames, (gts if truths else None)


def _same(a, b):
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        return np.array_equal(a, b)          # errs_px, core's per-frame error array
    return a == b or (isinstance(a, float) and isinstance(b, float)
                      and math.isnan(a) and math.isnan(b))


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    return rows[0], rows[1:]


def test_trace_matches_core_run():
    # The per-frame log is only a log of the published numbers if trace() IS run(). Compare
    # every value but throughput, on every scenario and the external-source path.
    cases = [(_short(sc), None) for sc in scenarios()]
    # A 20 px square, the top of the annexure's size range. Every published scenario is a
    # Gaussian, on which the plain and the plateau-aware detector agree, so without this case
    # the comparison could not see the two loops choosing different detectors: the audit of
    # 2026-09-23 found trace() 1.79 to 1.89 px on this target against run()'s 0.03 to 0.11.
    cases.append((_short(fs.Scenario("square 20 px", target_shape="square", spot_px=20.0)),
                  None))
    # TASK-A14: a random start on the annexure's screen, which both loops search for through
    # the same core component; its dropout at 1 s falls inside the search, so 3 s here
    cases.append((dataclasses.replace(fs.annexure_default(), duration_s=3.0,
                                      induce_loss_at_s=2.0), None))
    sc, frames, gts = _handoff()
    cases.append((sc, (frames, gts)))
    reacquired = 0
    for sc, external in cases:
        src = (lambda: fs.ArrayFrameSource(*external)) if external else (lambda: None)
        want, got = fs.run(sc, source=src()), trace(sc, source=src())
        for k in want:
            if k != "fps":
                assert _same(got[k], want[k]), f"{sc.name}: {k} {got[k]!r} != run()'s {want[k]!r}"
        assert len(got["rows"]) == want["frames"]
        reacquired += want["reacq_s"] is not None
    assert reacquired >= 6, f"only {reacquired} runs exercised re-acquisition"


def test_frame_log_reconciles_with_the_summary():
    r = trace(_short(scenarios()[0]))
    with tempfile.TemporaryDirectory() as d:
        header, rows = _read_csv(write_frame_log(r, Path(d) / "f.csv"))
    col = {c: i for i, c in enumerate(header)}
    errs = np.array([float(x[col["error_px"]]) for x in rows if x[col["error_px"]]])
    # full precision in the file, so the summary recomputes from it exactly
    assert errs.mean() == r["err_mean_px"]
    assert np.percentile(errs, 95) == r["err_p95_px"]
    assert errs.max() == r["err_max_px"]
    assert math.sqrt(np.mean(errs ** 2)) == r["rmse_px"]
    assert r["err_mean_px"] <= r["rmse_px"] <= r["err_max_px"], "RMSE outside [mean, max]"
    # an error only where the tracker is locked, and every locked frame has a track
    for x in rows:
        locked = x[col["locked"]] == "1"
        assert bool(x[col["error_px"]]) == locked, x
        assert bool(x[col["track_x_px"]]) == locked, x


def test_truth_free_run_writes_no_truth_or_error_columns():
    # ISRO's video carries no ground truth. The export must not crash, must not invent a
    # truth, and must not fill an error column with zeros or leave it standing empty.
    sc, frames, _ = _handoff(truths=False)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "track.csv"
        r = export_centroid_track(fs.ArrayFrameSource(frames), path, n_frames=len(frames))
        header, rows = _read_csv(path)
    for c in TRUTH_COLUMNS:
        assert c not in header, f"{c} written for a run with no truth"
    assert len(rows) == len(frames)
    col = {c: i for i, c in enumerate(header)}
    tracked = [x for x in rows if x[col["locked"]] == "1"]
    assert tracked and all(x[col["track_x_px"]] and x[col["track_y_px"]] for x in tracked)
    # no truth means no error at all, not an error of zero
    assert math.isnan(r["err_mean_px"]) and math.isnan(r["rmse_px"])


def test_trace_follows_a_source_that_declares_its_own_timing():
    # A supplied .mp4 declares its frame rate and length and run() uses both. A 25 fps file
    # traced at 30 fps timing would put a wrong timestamp on every row and step the filter
    # at the wrong interval. This is the drift the copied loop was always going to risk.
    sc, frames, gts = _handoff()

    class Declared(fs.ArrayFrameSource):
        fps = 25.0

        def __init__(self):
            super().__init__(frames, gts)
            self.n_frames = len(frames) - 7        # not the scenario's own duration

    want, got = fs.run(sc, source=Declared()), trace(sc, source=Declared())
    for k in want:
        if k != "fps":
            assert _same(got[k], want[k]), f"{k}: {got[k]!r} != run()'s {want[k]!r}"
    assert got["frames"] == len(frames) - 7
    assert got["rows"][25]["time_s"] == 25 * (1.0 / 25.0)


def test_video_without_a_decoder_says_so_and_writes_nothing():
    # On a machine without av, or given a file that is not a video, the command must stop
    # with a sentence and a non-zero exit, not a traceback and not an empty track.
    import contextlib
    import io
    from reporting.performance_log import main
    with tempfile.TemporaryDirectory() as d:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = main(["--video", str(Path(d) / "no-such-file.mp4"), "--outdir", d])
        assert code == 2, code
        assert "cannot track" in err.getvalue(), err.getvalue()
        assert not list(Path(d).glob("frames_*.csv"))


def test_empty_source_is_refused_by_name_not_divided_by_zero():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "track.csv"
        try:
            export_centroid_track(fs.ArrayFrameSource([]), path, n_frames=0)
        except ValueError as e:
            assert "at least one frame" in str(e), e
        else:
            raise AssertionError("an empty source was accepted")
        assert not path.exists(), "a log was written for a run with no frames"


def test_names_that_collide_get_their_own_files():
    # "fog + poisson" and "fog poisson" reduce to one file name, and a scenario can be
    # logged twice. Each run must keep its own file, or an earlier record points at data
    # a later run wrote over it.
    r = trace(_short(scenarios()[0]))
    runs = [{**r, "scenario": "fog + poisson"}, {**r, "scenario": "fog poisson"},
            {**r, "scenario": "fog + poisson"}]
    with tempfile.TemporaryDirectory() as d:
        jp, _ = write_performance_log(runs, d)
        names = [x["per_frame_log"] for x in _strict(jp.read_text(encoding="utf-8"))["runs"]]
        assert names == ["frames_fog-poisson.csv", "frames_fog-poisson-2.csv",
                         "frames_fog-poisson-3.csv"], names
        assert all((Path(d) / n).exists() for n in names)


def test_each_run_logs_its_own_geometry_not_the_module_default():
    # TASK-A6 made the camera per-scenario. 800 px over 4 deg is 0.005 deg/px, not the
    # module's 0.00625, so a log that stated 640 x 480 for every run and converted every
    # error to mrad at that scale would mislabel any loaded file that set its own sensor.
    r = trace(_short(fs.Scenario("800x600 file", width=800, height=600, max_slew_deg_s=8.0)))
    x = record(r)
    assert x["geometry"] == {"sensor_px": [800, 600], "fov_deg": [4.0, 3.0],
                             "deg_per_px": 0.005, "urad_per_px": 87.27,
                             "slew_cap_deg_s": 8.0, "nominal_fps": 30.0}, x["geometry"]
    assert math.isclose(x["mean_tracking_error_mrad"],
                        r["err_mean_px"] * math.radians(0.005) * 1e3)
    log = build_log([r])
    assert log["geometry"] == x["geometry"]
    assert log["target_in_angle"] == {"tracking_error_10px_mrad": 0.873}
    assert "800 x 600 px over 4 x 3 deg" in summarise(log)

    # two sensors in one log share no geometry, so the log says so rather than pick one
    mixed = build_log([r, trace(_short(scenarios()[0]))])
    assert mixed["geometry"] is None and mixed["target_in_angle"] is None
    assert [x["geometry"]["sensor_px"] for x in mixed["runs"]] == [[800, 600], [640, 480]]

    # a plain run() dict carries no geometry: the published default, exactly as before
    plain = build_log([PASSING])
    assert plain["runs"][0]["geometry"] is None
    assert plain["geometry"] == {"sensor_px": [640, 480], "fov_deg": [4.0, 3.0],
                                 "deg_per_px": 0.00625, "urad_per_px": 109.08,
                                 "slew_cap_deg_s": 5.0, "nominal_fps": 30.0}
    assert plain["target_in_angle"] == {"tracking_error_10px_mrad": 1.091}
    assert plain["runs"][0]["mean_tracking_error_mrad"] == \
        PASSING["err_mean_px"] * fs.URAD_PER_PX / 1000.0


def test_scenario_files_get_the_log_the_eleven_get():
    # Benchmark Performance-1: "Each team will be given few scenarios." Handed as files,
    # they get the same artefacts the twelve get, with the values trace() gives the loaded
    # scenario, and a bad file is refused by name before anything is written.
    import contextlib
    import io
    from core.scenario_io import dump
    from reporting.performance_log import main
    sc = _short(fs.Scenario("an evaluator's scenario", motion="figure8", atmosphere="rain",
                            noise_sigma=12.0, width=800, height=600))
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        dump(sc, d / "given.json")
        out = d / "out"
        with contextlib.redirect_stdout(io.StringIO()):
            assert main(["--scenario", str(d), "--outdir", str(out)]) == 0
        (x,) = _strict((out / "performance_log.json").read_text(encoding="utf-8"))["runs"]
        assert x["scenario"] == sc.name
        assert x["mean_tracking_error_px"] == trace(sc)["err_mean_px"]
        assert x["geometry"]["sensor_px"] == [800, 600]
        assert (out / x["per_frame_log"]).exists()

        (d / "bad.json").write_text('{"format_version": 1}', encoding="utf-8")
        err, out2 = io.StringIO(), d / "out2"
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = main(["--scenario", str(d / "given.json"), str(d / "bad.json"),
                         "--outdir", str(out2)])
        assert code == 2, code
        assert "bad.json" in err.getvalue(), err.getvalue()
        assert not out2.exists(), "a refused file still wrote output"


def test_plain_run_dicts_get_null_rmse_and_no_frame_log():
    # lane B's GUI passes run()-shaped dicts with no rows: they must still write, and must
    # say RMSE is unavailable rather than guessing one
    with tempfile.TemporaryDirectory() as d:
        jp, sp = write_performance_log([PASSING], d)
        x = _strict(jp.read_text(encoding="utf-8"))["runs"][0]
        assert x["rmse_tracking_error_px"] is None and x["per_frame_log"] is None
        assert not list(Path(d).glob("frames_*.csv"))
        assert "not written for this run" in sp.read_text(encoding="utf-8")


def test_frame_series_lives_beside_the_summary_not_inside_it():
    r = trace(_short(scenarios()[0]))
    with tempfile.TemporaryDirectory() as d:
        jp, sp = write_performance_log([r], d)
        raw = jp.read_text(encoding="utf-8")
        x = _strict(raw)["runs"][0]
        assert x["per_frame_log"] == "frames_baseline-clear-circular.csv"
        assert (Path(d) / x["per_frame_log"]).exists()
        assert '"rows"' not in raw, "the per-frame series leaked into the summary JSON"
        assert x["rmse_tracking_error_px"] == r["rmse_px"]
        assert "RMSE tracking error" in sp.read_text(encoding="utf-8")


def test_charts_are_drawn_beside_the_log():
    # TASK-C12: three PNGs per traced run, named in the JSON and the summary, at the size the
    # report and the deck lay them out at. A random start too, whose search frames are drawn at
    # the 12.5 deg field.
    from PIL import Image
    from reporting import charts
    runs = [trace(_short(scenarios()[0])),
            trace(dataclasses.replace(fs.annexure_default(), duration_s=3.0,
                                      induce_loss_at_s=2.0))]
    with tempfile.TemporaryDirectory() as d:
        jp, sp = write_performance_log(runs, d)
        for x in _strict(jp.read_text(encoding="utf-8"))["runs"]:
            assert set(x["charts"]) == {"error_vs_time", "trajectory", "targets"}, x["charts"]
            for name in x["charts"].values():
                with Image.open(Path(d) / name) as im:
                    assert (im.format, im.size) == ("PNG", charts.SIZE), (name, im.size)
        assert "error_vs_time_baseline-clear-circular.png" in sp.read_text(encoding="utf-8")


def test_error_chart_draws_the_target_line_at_its_height():
    # Every error here is 40 px, so the axis runs from 0 to 50: the 10 px line must cross the
    # plot box a fifth of the way up from its floor, and the error curve a fifth of the way
    # down from its top. Read off the pixels, so a flipped or rescaled axis fails.
    from PIL import Image
    from reporting import charts
    rows = [{"time_s": i / 30.0, "locked": i >= 15, "error_px": 40.0 if i >= 15 else None}
            for i in range(120)]
    left, top, right, bottom = charts.BOX
    with tempfile.TemporaryDirectory() as d:
        charts.error_vs_time("synthetic", rows, 10.0, Path(d) / "e.png")
        with Image.open(Path(d) / "e.png") as im:
            px = im.convert("RGB").load()

    def share(y, colour):
        return sum(px[x, y] == colour for x in range(left, right)) / (right - left)
    target_y, curve_y = bottom - (bottom - top) // 5, top + (bottom - top) // 5
    assert share(target_y, charts.TARGET_RED) > 0.5, share(target_y, charts.TARGET_RED)
    for y in (target_y - 8, target_y + 8, curve_y):
        assert share(y, charts.TARGET_RED) < 0.05, (y, share(y, charts.TARGET_RED))
    assert max(share(y, charts.BLUE) for y in (curve_y - 1, curve_y, curve_y + 1)) > 0.8


def test_trajectory_puts_the_random_start_where_the_log_says_it_began():
    # The screen mapping, checked against the log's own record: frame 0 is drawn at the 12.5 deg
    # search field with the camera at the screen's centre, so its truth, mapped to the screen,
    # lands on scene.initial_target_px.
    from reporting.performance_log import _on_screen
    r = trace(dataclasses.replace(fs.annexure_default(), duration_s=1.0))
    first, _ = _on_screen(r["rows"][0], r["geometry"], r["screen_px"])
    assert r["rows"][0]["stage"] == "search"
    assert math.dist(first, r["scene"]["initial_target_px"]) < 1.0, (first, r["scene"])


def test_trajectory_breaks_the_truth_line_where_a_frame_has_no_truth():
    # frames 0 and 2 have truth, frame 1 has none: no line may be drawn across the missing frame
    from PIL import Image
    from reporting import charts

    def centre_is_grey(truth_x):
        pts = [((x, 1000.0) if x is not None else None, None) for x in truth_x]
        with tempfile.TemporaryDirectory() as d:
            charts.trajectory("gap", pts, (2000, 2000), Path(d) / "t.png")
            img = Image.open(Path(d) / "t.png").convert("RGB")
        n = charts.BOX[3] - charts.BOX[1]            # the plot is a square, n x n pixels
        cx, cy = charts.BOX[0] + n // 2, charts.BOX[1] + n // 2
        return any(img.getpixel((cx + i, cy + j)) == charts.GREY
                   for i in range(-3, 4) for j in range(-3, 4))
    assert centre_is_grey([900.0, 1000.0, 1100.0]), "control: a full truth line crosses the centre"
    assert not centre_is_grey([900.0, None, 1100.0]), "the line joined frames across the gap"


def test_charts_treat_nan_and_infinite_values_as_gaps():
    # CodeRabbit, PR 81: a non-finite error or coordinate must not abort the report
    from reporting import charts

    nan, inf = float("nan"), float("inf")
    rows = [{"time_s": i / 30.0, "locked": True, "error_px": e}
            for i, e in enumerate([1.0, nan, 2.0, inf, None, 3.0])]
    with tempfile.TemporaryDirectory() as d:
        ymax = charts.error_vs_time("gaps", rows, 10.0, Path(d) / "e.png")
        assert math.isfinite(ymax) and ymax > 0 and (Path(d) / "e.png").stat().st_size > 0, ymax
        all_bad = [dict(r, error_px=nan) for r in rows]
        assert math.isfinite(charts.error_vs_time("none", all_bad, 10.0, Path(d) / "n.png"))
        pts = [((900.0, 1000.0), (901.0, 1001.0)), ((nan, 1000.0), (inf, 1.0)), (None, None),
               ((1100.0, 1000.0), (1101.0, 1001.0))]
        charts.trajectory("gaps", pts, (2000, 2000), Path(d) / "t.png")
        charts.trajectory("empty", [(None, None), ((nan, nan), (inf, inf))], (2000, 2000), Path(d) / "z.png")
        assert all((Path(d) / n).stat().st_size > 0 for n in ("t.png", "z.png"))


def test_the_error_chart_names_the_frames_its_mean_and_maximum_cover():
    # Codex's blind review of PR 81: six locked frames, three with a finite error, must not read "over 6 locked frames"
    from reporting import charts

    def subtitle(errors):
        rows = [{"time_s": i / 30.0, "locked": True, "error_px": e} for i, e in enumerate(errors)]
        seen, real = [], charts._heading
        charts._heading = lambda draw, title, sub: seen.append(sub) or real(draw, title, sub)
        try:
            with tempfile.TemporaryDirectory() as d:
                charts.error_vs_time("population", rows, 10.0, Path(d) / "e.png")
        finally:
            charts._heading = real
        return seen[0]

    nan, inf = float("nan"), float("inf")
    gaps = subtitle([1.0, nan, 2.0, inf, None, 3.0])
    assert gaps.startswith("mean 2.00 px, max 3.00 px over 3 of 6 locked frames;"), gaps
    whole = subtitle([1.0, 2.0, 3.0])
    assert whole.startswith("mean 2.00 px, max 3.00 px over 3 locked frames;"), whole


def test_the_target_chart_draws_the_scored_loss_and_reacquisition():
    # CodeRabbit, PR 81: the bars must be the values the labels and verdicts use
    from reporting import charts
    from reporting.performance_log import write_charts

    run = trace(_short(scenarios()[0]))
    run.update(loss_pct=12.0, loss_visible_pct=0.5, reacq_s=0.9,
               reacq_from_reappearance_s=0.25, reacq_reappeared=True)
    seen = []
    real = charts.targets
    charts.targets = lambda scenario, items, path: seen.append(items) or real(scenario, items, path)
    try:
        with tempfile.TemporaryDirectory() as d:
            write_charts(run, Path(d), "x")
    finally:
        charts.targets = real
    (items,) = seen
    assert items[2][1] == 0.5 and items[3][1] == 0.25, (items[2][1], items[3][1])
    assert "0.50" in items[2][3] and "0.25" in items[3][3], (items[2][3], items[3][3])   # the label says the same


def test_the_target_chart_plots_the_five_values_its_labels_print():
    # lane A's ask on PR 81: on the annexure default run (600 frames) each of the five bars equals the number in its label,
    # to the precision the label prints; the loss bar is the scored loss, not the raw all-frames one
    from reporting import charts
    from reporting.performance_log import _targets, write_charts

    run = trace(fs.annexure_default())
    assert len(run["rows"]) == 600, len(run["rows"])
    seen, real = [], charts.targets
    charts.targets = lambda scenario, items, path: seen.append(items) or real(scenario, items, path)
    try:
        with tempfile.TemporaryDirectory() as d:
            write_charts(run, Path(d), "x")
    finally:
        charts.targets = real
    (items,) = seen
    labels = _targets(run)
    assert len(items) == len(labels) == 5
    for (name, bar, _need, label, _need_text, met), (lname, ltext, _lneed, lmet) in zip(items, labels):
        assert name == lname and met == lmet and label == ltext, (name, label, ltext)
        number = ltext.split()[0]
        if bar is None:
            continue                                   # a target the log answers in words (never acquired, no dropout)
        places = len(number.split(".")[1]) if "." in number else 0
        assert abs(bar - float(number)) <= 0.5 * 10 ** -places + 1e-9, (name, bar, ltext)
    assert items[2][1] == fs.scored_loss(run) and items[2][1] != run["loss_pct"], (items[2][1], run["loss_pct"])


def test_truth_free_and_plain_runs_get_no_charts():
    # A supplied video has no error to draw, and a plain run() dict has no rows to draw from
    sc, frames, _ = _handoff(truths=False)
    runs = [trace(sc, source=fs.ArrayFrameSource(frames)), PASSING]
    with tempfile.TemporaryDirectory() as d:
        jp, sp = write_performance_log(runs, d)
        assert [x["charts"] for x in _strict(jp.read_text(encoding="utf-8"))["runs"]] == \
            [None, None]
        assert not list(Path(d).glob("*.png"))
        assert "not drawn for this run" in sp.read_text(encoding="utf-8")


def test_pointing_and_raw_centroid_errors_are_measured_against_truth():
    # Proposal 1 of the review in #79: locked frames measured two more ways.
    # Pointing error is the true beacon against the image centre, raw centroid error the
    # detection against the true beacon; unlocked frames and the wider search field are left out.
    g = {"sensor_px": [640, 480], "deg_per_px": 4.0 / 640}
    rows = [
        {"locked": True, "truth": (323.0, 244.0), "centroid": (323.0, 245.0)},   # 5 px off centre
        {"locked": True, "truth": (320.0, 228.0), "centroid": None},             # 12 px, no detection
        {"locked": False, "truth": (0.0, 0.0), "centroid": (0.0, 0.0)},          # not locked
        {"locked": True, "truth": (0.0, 0.0), "centroid": (9.0, 9.0), "stage": "handover"},
    ]
    x = error_kinds({"geometry": g, "rows": rows})
    assert math.isclose(x["pointing_error_mean_px"], 8.5), x
    assert math.isclose(x["pointing_error_rmse_px"], math.sqrt((25 + 144) / 2)), x
    assert math.isclose(x["raw_centroid_error_mean_px"], 1.0), x
    assert math.isclose(x["pointing_error_mean_mrad"], 8.5 * math.radians(4.0 / 640) * 1e3), x
    # a bare run() dict has no rows: null, never an estimate
    assert set(error_kinds(PASSING).values()) == {None}
    # and a real run carries all of them, with the definitions in the log
    log = build_log([trace(fs.scenarios()[0])])
    r = log["runs"][0]
    assert 0 < r["raw_centroid_error_mean_px"] < r["mean_tracking_error_px"] < r["pointing_error_mean_px"], r
    assert set(log["error_definitions"]) == {"tracking error", "raw centroid error", "pointing error"}


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
