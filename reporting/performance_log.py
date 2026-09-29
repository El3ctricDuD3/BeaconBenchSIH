"""Automatic performance log for PS 26169.

Writes two artefacts side by side at the end of a run, plus one per-frame CSV and three charts
per run:

    performance_log.json      machine-readable, a superset of ISRO's named fields
    performance_summary.txt   human-readable, pass or fail visible without parsing JSON
    frames_<scenario>.csv     one row per frame: the centroiding log both Benchmark bands
                              name, referenced by filename from performance_log.json
    error_vs_time_<scenario>.png, trajectory_<scenario>.png, targets_<scenario>.png
                              TASK-C12's charts, drawn by reporting/charts.py from the same
                              rows and record; a run with no ground truth gets none

ISRO's problem statement names seven fields:

    "simulation duration, FPS, acquisition time, average and maximum tracking error,
     lock retention rate, processing time, etc."

All seven are emitted for every run, named so an evaluator can find them without reading
our code, and carrying units in the name. Three of them are not returned by
`core.fsoc_spike.run()` directly and are derived here without touching `core/`:

    simulation duration   frames / FPS_NOMINAL
    lock retention rate   100 - loss_pct
    processing time       frames / fps, exact because run() defines fps as n / t_compute

Entry point for other lanes: `write_performance_log(results, outdir)`. Lane B's GUI can
hand it a list of `core.fsoc_spike.run()` dicts and get both artefacts written. A result
that also carries per-frame `rows`, as `trace()` returns, gets its CSV and its RMSE too; one
without them gets neither, and says so with an explicit null rather than an invented value.
A result carrying `geometry`, as `trace()`'s do, is logged and converted to mrad at its own
camera; one without it is taken to be the default 640 x 480 over 4 x 3 deg.

Per-frame data needs `trace()`, because `run()` returns a summary only and `core/` is not
this lane's to change. `trace()` drives the same classes in the same order, with the detector
`core.fsoc_spike.make_detector()` picks, so every value of its summary is `run()`'s exactly
except FPS, which each measures for itself; `test_performance_log.py` proves that on every
scenario and on a 20 px square target.

numpy for the percentile, so p95 is computed exactly as core computes it.
"""

import argparse
import csv
import json
import math
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402  (path must be set before this import)
from reporting import charts  # noqa: E402
import core.lock_integrity as li  # noqa: E402

DEFAULT_OUTDIR = ROOT / "reporting" / "out"

# The seven fields ISRO names, mapped to the key each one is emitted under. Kept as data
# so the summary and the tests check the same list the docstring quotes.
ISRO_REQUIRED_FIELDS = {
    "simulation duration": "simulation_duration_s",
    "FPS": "frames_per_second",
    "acquisition time": "acquisition_time_s",
    "average tracking error": "mean_tracking_error_px",
    "maximum tracking error": "max_tracking_error_px",
    "lock retention rate": "lock_retention_rate_pct",
    "processing time": "processing_time_s",
}

# The per-frame CSV, column by column. Written into performance_log.json as well, so an
# evaluator who opens the summary first learns what the CSV holds without reading this file.
FRAME_COLUMNS = {
    "frame": "frame index, from 0",
    "time_s": "simulation time of the frame",
    "locked": "1 when the tracker holds lock, 0 when it does not",
    "snr": "detector signal-to-noise of this frame's centroid; empty when nothing was detected",
    "centroid_x_px": "the detector's measured centroid; empty when nothing was detected",
    "centroid_y_px": "the detector's measured centroid; empty when nothing was detected",
    "track_x_px": "the position the tracker reports, which error is measured from; "
                  "empty when not locked",
    "track_y_px": "the position the tracker reports, which error is measured from; "
                  "empty when not locked",
    "truth_x_px": "ground truth; the column is omitted when the source has none",
    "truth_y_px": "ground truth; the column is omitted when the source has none",
    "error_px": "distance from track to truth on locked frames, the population the summary's "
                "mean, p95, max and RMSE are computed over; the column is omitted when the "
                "source has no truth",
}
# A supplied video has no ground truth, so on that path these three columns cannot be
# computed. They are left out of the file entirely: a column of zeros would claim an error
# of zero, and a column of blanks would look like a measurement that went missing.
TRUTH_COLUMNS = ("truth_x_px", "truth_y_px", "error_px")
# TASK-A14. A run that searches for its target logs each frame's stage, and only such a run: the
# column, and its entry in performance_log.json, appear for it alone, so no other log changes.
STAGE_COLUMN = ("stage", "the acquisition stage, TASK-A14: search and handover frames are drawn "
                         "at the 12.5 deg search field and their pixels are that field's; confirm "
                         "and tracking frames are at the tracking field")
# TASK-A20: a pure function of state this log already carries (locked, snr, centroid, track
# and their history), computed by core/lock_integrity.py and never written back into the
# tracker. 1 when the lock looks suspect, 0 when verified, empty when the frame is not locked.
LOCK_SUSPECT_COLUMN = ("lock_suspect", "1 when core/lock_integrity.py flags this locked frame's "
                                       "evidence as insufficient (suspect), 0 when verified, "
                                       "empty when the frame is not locked")


def _finite(v):
    """The value, or None when JSON cannot represent it.

    `core.fsoc_spike.run()` yields NaN for its error metrics when a run never locks: `errs`
    stays empty, so it falls back to an all-NaN array and nanmean of that is NaN. Left
    alone, `json.dumps` writes a bare `NaN` token, which is not valid JSON and which strict
    parsers reject. The conversion happens here, at the reporting boundary, so `core/` does
    not have to change.

    Target comparisons deliberately keep using the raw value: `NaN <= 10` is False, which
    is exactly what `core.verdict()` scores, so a run with no lock fails the error target
    in both places.
    """
    return None if v is None or (isinstance(v, float) and not math.isfinite(v)) else v


def _show(v, spec, unit):
    """Format a measured value, or say it is unavailable rather than printing 'nan'."""
    return "unavailable" if _finite(v) is None else f"{v:{spec}} {unit}"


def geometry(sc):
    """What one pixel means in a run. TASK-A6 made the camera per-scenario, so the log states
    each run's own rather than the module's 640 x 480; the keys are the ones the log has
    always used, and for the default scenario the values are exactly the published ones."""
    return {
        "sensor_px": [sc.width, sc.height],
        "fov_deg": [sc.fov_x_deg, sc.fov_x_deg * sc.height / sc.width],
        "deg_per_px": sc.deg_per_px,
        "urad_per_px": round(math.radians(sc.deg_per_px) * 1e6, 2),
        "slew_cap_deg_s": sc.max_slew_deg_s,
        "nominal_fps": fs.FPS_NOMINAL,
    }


def trace(sc, source=None, n_frames=None):
    """`core.fsoc_spike.run()`, recording every frame as it goes.

    Returns run()'s summary dict with three keys added: `rmse_px`, `geometry`, and `rows`,
    one dict per frame. The loop is run()'s, call for call and in the same order, so the
    random streams are consumed identically and every non-timing value is run()'s to the last
    bit. The one call added, `source.truth()` on unlocked frames, reads state and draws no
    random number.

    If core's loop changes, this copy must change with it. `test_trace_matches_core_run`
    fails the moment the two disagree on any scenario, so the drift cannot go unnoticed.

    `n_frames` overrides everything else. Otherwise the length is the source's own
    `n_frames` when it declares one, as a supplied .mp4 does, and `sc.duration_s` when it
    does not; `int(n / 30 * 30)` can land one frame short in floating point, which is why a
    frame count is taken as a count.
    """
    src = source if source is not None else fs.SceneFrameSource(sc)
    # run() takes its timing from a source that declares it, as a supplied .mp4 does, and
    # so must this: otherwise a 25 fps file gets 30 fps timestamps in every row and a
    # filter stepping at the wrong interval. Sources that declare nothing are unchanged.
    src_fps = getattr(src, "fps", None)
    src_n = getattr(src, "n_frames", None)
    dt = 1.0 / float(src_fps) if src_fps else fs.DT
    # Geometry from the scenario, the same way run() now takes it. TASK-A6 made camera
    # FOV, sensor size and slew cap per-scenario instead of module constants, so a loaded
    # scenario with a different sensor would otherwise have its filter and its controller
    # converting pixels to degrees at the wrong scale here while run() used the right one.
    # Changed by lane A in the A6 pull request, because test_trace_matches_core_run cannot
    # catch it: all twelve use the default geometry, so the two loops would agree on every
    # scenario it runs while disagreeing on any file an evaluator hands us.
    # The detector is core's decision too, and make_detector() is the one place it is made:
    # a plain Detector() here read a 20 px square 1.79 to 1.89 px wrong where run() read it
    # at 0.03 to 0.11, found by the 2026-09-23 audit.
    det = fs.make_detector(sc)
    trk = fs.Tracker(dt=dt, deg_per_px=sc.deg_per_px)
    ctl = fs.Controller(max_slew=sc.max_slew_deg_s, deg_per_px=sc.deg_per_px, dt=dt)
    # TASK-A14: run()'s search, the same core component, for a target whose start the system is
    # not told. None for the twelve. Its frames are logged with their stage, in the pixels of
    # the field they were drawn at.
    acq = fs.make_acquisition(sc, dt, det) if src.steerable else None
    lim_pan, lim_tilt = sc.pointing_limit_deg
    # TASK-A20: reads trk.locked/trk.pos and the detector's own output below, after each
    # step; writes nothing back. One monitor for the whole call, so its evidence-run state
    # carries correctly across frames.
    lock_mon = li.LockIntegrityMonitor()

    pan = tilt = 0.0
    if n_frames is None:
        n_frames = int(src_n) if src_n else int(sc.duration_s * fs.FPS_NOMINAL)
    n = n_frames
    if n <= 0:
        # An empty video has nothing to track. Refuse it by name rather than divide by zero
        # computing target loss, and rather than write a log with no frames in it.
        raise ValueError(f"{sc.name}: need at least one frame to track, got {n}")
    errs, rows = [], []
    locked_frames = 0
    acq_time = reacq_time = loss_started = None
    was_locked = False
    t_compute = 0.0
    vis = fs.VisibleFrames(fs.visibility(src))   # TASK-A24, stepped where run() steps it

    for i in range(n):
        t = i * dt
        # TASK-C12: the pose this frame is drawn at, so the charts can put its pixels on the
        # screen. Bookkeeping only: it reads the loop's state and changes none of it.
        pose = {"pan_deg": pan, "tilt_deg": tilt}
        if acq is not None and not acq.done:
            img = acq.frame(src, t, pan, tilt)
            t0 = time.perf_counter()
            pan, tilt = acq.step(img, pan, tilt)
            t_compute += time.perf_counter() - t0
            d = acq.detection
            if not acq.done:
                gt = src.truth(t)
                rows.append({"frame": i, "time_s": t, "locked": False,
                             "snr": float(d[2]) if d else None,
                             "centroid": (float(d[0]), float(d[1])) if d else None,
                             "track": None,
                             "truth": (float(gt[0]), float(gt[1])) if gt is not None else None,
                             "error_px": None, "stage": acq.drawn,
                             "lock_suspect": lock_mon.update(False, None, d), **pose})
                continue
            trk = acq.tracker             # locked at the tracking field on this frame
        else:
            img = src.frame(t, pan, tilt)

            t0 = time.perf_counter()
            pred = trk.pos if trk.locked else None
            d = det.detect(img, predict=pred)
            z = (d[0], d[1]) if d else None
            snr = d[2] if d else 0.0
            trk.step(z, snr)
            t_compute += time.perf_counter() - t0

        if trk.locked and acq_time is None:
            acq_time = t
        if was_locked and not trk.locked:
            loss_started = t
        if (not was_locked) and trk.locked and loss_started is not None and reacq_time is None:
            reacq_time = t - loss_started
        was_locked = trk.locked
        vis.step(t, trk.locked)

        # Captured before the controller moves the camera, which is when run() measures
        # error, so the track, the centroid and the truth all belong to this frame.
        gt = src.truth(t)
        track = (float(trk.pos[0]), float(trk.pos[1])) if trk.locked else None
        err = None
        if trk.locked:
            locked_frames += 1
            if gt is not None:
                err = math.hypot(track[0] - gt[0], track[1] - gt[1])
                errs.append(err)
        rows.append({"frame": i, "time_s": t, "locked": trk.locked,
                     "snr": float(d[2]) if d else None,
                     "centroid": (float(d[0]), float(d[1])) if d else None,
                     "track": track,
                     "truth": (float(gt[0]), float(gt[1])) if gt is not None else None,
                     "error_px": err,
                     "lock_suspect": lock_mon.update(trk.locked, track, d), **pose})
        if acq is not None:
            rows[-1]["stage"] = acq.stage

        if trk.locked and src.steerable:
            fh, fw = img.shape[:2]
            ex = trk.pos[0] - fw / 2.0
            ey = trk.pos[1] - fh / 2.0
            dpan, dtilt = ctl.update(ex, ey)
            new_pan = max(-lim_pan, min(lim_pan, pan + dpan))
            new_tilt = max(-lim_tilt, min(lim_tilt, tilt + dtilt))
            dpan, dtilt = new_pan - pan, new_tilt - tilt
            pan, tilt = new_pan, new_tilt
            trk.ego_shift(dpan, dtilt)

    if errs:
        e = np.array(errs)
        mean, mx, p95 = float(np.nanmean(e)), float(np.nanmax(e)), float(np.nanpercentile(e, 95))
        # Over the same population as the mean, so mean <= RMSE <= max always holds.
        rmse = float(np.sqrt(np.mean(np.square(e))))
    else:
        # Nothing was measured: a truth-free source, or a run that never locked. run() reaches
        # the same NaN through nanmean of an all-NaN array and warns three times on the way;
        # on the video path that would be every run, so the NaN is set directly instead.
        mean = mx = p95 = rmse = float("nan")
    fps = n / t_compute if t_compute > 0 else float("inf")
    out = {
        "scenario": sc.name,
        "atmosphere": fs.atmosphere_settings(sc),
        "frames": n,
        "acq_s": acq_time,
        "reacq_s": reacq_time,
        "err_mean_px": mean,
        "err_max_px": mx,
        "err_p95_px": p95,
        "errs_px": np.asarray(errs),          # run() returns it since TASK-A27; compared in the test
        "loss_pct": 100.0 * (1.0 - locked_frames / n),
        "fps": fps,
        "sat_pct": 100.0 * ctl.saturated_frames / max(1, locked_frames),
        **vis.result(),
        "rmse_px": rmse,
        "geometry": geometry(sc),
        "screen_px": [sc.world_width_px, sc.world_height_px],   # TASK-C12, for the charts
        "rows": rows,
    }
    start = fs.initial_target_px(sc)
    if start is not None:
        # TASK-A14: where the target started, so a random start is on record in the log
        out["scene"] = scene(sc, start)
    return out


def scene(sc, start):
    """The annexure's screen and where the target started on it, in pixels and in angle."""
    return {"screen_px": [sc.world_width_px, sc.world_height_px],
            "camera_start": "centre of the screen",
            "initial_target_location": ("random" if sc.initial_target_location == "random"
                                        else "user-defined"),
            "initial_target_px": [start[0], start[1]],
            "initial_target_deg": [(start[0] - sc.world_width_px / 2.0) * sc.deg_per_px,
                                   (start[1] - sc.world_height_px / 2.0) * sc.deg_per_px],
            "search_fov_deg": fs.SEARCH_FOV_X_DEG}


def _cell(v):
    """One CSV cell. Floats at full precision, so the summary recomputes from the file."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "1" if v else "0"
    return repr(v) if isinstance(v, float) else str(v)


def write_frame_log(result, path):
    """Write one CSV row per frame from a `trace()` result. Returns the path.

    The truth and error columns are written only when the run had a ground truth on at least
    one frame. On a truth-free run, such as ISRO's supplied video, they are not in the file
    at all: nothing is filled in, and nothing is zero.
    """
    rows = result["rows"]
    has_truth = any(r["truth"] is not None for r in rows)
    cols = [c for c in FRAME_COLUMNS if has_truth or c not in TRUTH_COLUMNS]
    if any("stage" in r for r in rows):
        cols.append(STAGE_COLUMN[0])
    if any(LOCK_SUSPECT_COLUMN[0] in r for r in rows):
        cols.append(LOCK_SUSPECT_COLUMN[0])

    def values(r):
        c, k, g = r["centroid"], r["track"], r["truth"]
        return {"frame": r["frame"], "time_s": round(r["time_s"], 6), "locked": r["locked"],
                "snr": r["snr"],
                "centroid_x_px": c and c[0], "centroid_y_px": c and c[1],
                "track_x_px": k and k[0], "track_y_px": k and k[1],
                "truth_x_px": g and g[0], "truth_y_px": g and g[1],
                "error_px": r["error_px"], "stage": r.get("stage"),
                "lock_suspect": r.get("lock_suspect")}

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            v = values(r)
            w.writerow([_cell(v[col]) for col in cols])
    return path


def _on_screen(row, g, screen_px):
    """A row's truth and track on the annexure's screen, in screen pixels.

    Camera pixels go through the pan and tilt the frame was drawn at, at the scale of the field
    it was drawn at: TASK-A14's search and handover frames are the 12.5 deg field's. The screen's
    pixels are the tracking camera's, and the camera starts at the screen's centre.
    """
    (w, h), dpp = g["sensor_px"], g["deg_per_px"]
    scale = (fs.SEARCH_FOV_X_DEG / w / dpp if row.get("stage") in ("search", "handover")
             else 1.0)

    def to_screen(p):
        return None if p is None else (
            (p[0] - w / 2.0) * scale + row["pan_deg"] / dpp + screen_px[0] / 2.0,
            (p[1] - h / 2.0) * scale + row["tilt_deg"] / dpp + screen_px[1] / 2.0)
    return to_screen(row["truth"]), to_screen(row["track"])


def write_charts(result, outdir, stem):
    """TASK-C12: a traced run's three PNGs, beside its CSV. Returns {chart: file name}.

    Every value drawn is one the log already carries: the rows are the CSV's, the target bars
    the JSON record's, and the verdicts come from `_targets()`, the summary's own comparisons.
    """
    rows, g = result["rows"], result["geometry"]
    names = {k: f"{k}_{stem}.png" for k in ("error_vs_time", "trajectory", "targets")}
    charts.error_vs_time(result["scenario"], rows, fs.TARGETS["err_mean_px"],
                         outdir / names["error_vs_time"])
    screen = result["screen_px"]
    charts.trajectory(result["scenario"], [_on_screen(r, g, screen) for r in rows], screen,
                      outdir / names["trajectory"])
    t = fs.TARGETS
    measured = _scored(result)                  # the same five values _targets() prints and judges
    required = (t["acq_s"], t["err_mean_px"], t["loss_pct"], t["reacq_s"], t["fps"])
    charts.targets(result["scenario"],
                   [(name, m, q, m_text, q_text, met) for (name, m_text, q_text, met), m, q
                    in zip(_targets(result), measured, required)],
                   outdir / names["targets"])
    return names


def export_centroid_track(source, path, n_frames=None, name="external video"):
    """Benchmark Performance-2: track over an external frame source and write the centroid
    track, frame by frame, in the per-frame CSV schema. Returns the `trace()` result.

    A supplied video has no ground truth, so the software cannot measure its own error on
    it. It can only say where it found the beacon, frame by frame, for ISRO to compare with
    the values they hold. When `source.truth()` returns None, which `ArrayFrameSource` does
    when built without truths, the file carries the centroid and track columns and leaves
    truth and error out entirely.
    """
    r = trace(fs.Scenario(name), source=source, n_frames=n_frames)
    write_frame_log(r, path)
    return r


def _scored(r):
    """The five values ISRO's targets are judged on, in the targets' order: what `_targets()` prints and judges and what the
    target chart draws, so a bar cannot disagree with its label. Loss is on visible frames and re-acquisition from the
    beacon's reappearance where the run has them (TASK-A24), else strict."""
    return r["acq_s"], r["err_mean_px"], fs.scored_loss(r), fs.scored_reacq(r), r["fps"]


def _targets(r):
    """ISRO's five targets for one run: (name, measured, required, met).

    `core.fsoc_spike.verdict()` returns only a count. The summary has to name which target
    failed, so the comparisons are repeated here. They are kept identical to core's by
    reading core's own TARGETS dict, and `record()` asserts the totals still agree.
    """
    t = fs.TARGETS
    # TASK-A24: loss and re-acquisition as core's verdict() scores them, on visible frames and
    # from reappearance where the run has those, else strict; _loss_lines() prints both.
    acq, err, loss, reacq, fps = _scored(r)
    return [
        ("acquisition time",
         "never acquired" if acq is None else _show(acq, ".2f", "s"),
         f"<= {t['acq_s']:g} s",
         acq is not None and acq <= t["acq_s"]),
        ("mean tracking error",
         _show(err, ".2f", "px"),
         f"<= {t['err_mean_px']:g} px",
         err <= t["err_mean_px"]),
        ("target loss",
         _show(loss, ".2f", "%"),
         f"< {t['loss_pct']:g} %",
         loss < t["loss_pct"]),
        ("re-acquisition time",
         "no dropout" if reacq is None else _show(reacq, ".2f", "s"),
         f"<= {t['reacq_s']:g} s",
         reacq is None or reacq <= t["reacq_s"]),
        ("throughput",
         _show(fps, ".1f", "FPS"),
         f">= {t['fps']:g} FPS",
         fps >= t["fps"]),
    ]


def _urad_per_px(g):
    # computed exactly as core computes URAD_PER_PX, so a default run's mrad is unchanged
    return math.radians(g["deg_per_px"]) * 1e6 if g else fs.URAD_PER_PX


# Three errors, each against the true beacon, because PAT write-ups quote different ones (#79,
# proposal 1). The targets and every published count use the first; the other two are
# measured on locked frames too (the raw centroid only where the detector gave one) so the log
# can be read beside such results.
ERROR_DEFINITIONS = {
    "tracking error": "the tracker's reported beacon position against the true beacon, on "
                      "locked frames; ISRO's targets and every published count use this one",
    "raw centroid error": "the detector's centroid against the true beacon, on locked frames "
                          "with a detection, before the filter",
    "pointing error": "the true beacon against the image centre, where the camera points (the "
                      "boresight), on locked frames",
}


def error_kinds(r):
    """Raw centroid and pointing error, from a trace()'s per-frame rows.

    Over locked frames at the tracking field, the frames the tracking error is measured on:
    the search stages are drawn at a wider field, in other pixels. The image centre is the
    point the controller steers the track to. A bare run() dict has no rows, and a run with
    no ground truth has no truth, so each gets null rather than an estimate.
    """
    g = r.get("geometry")
    cen, pnt = [], []
    if g:
        cx, cy = g["sensor_px"][0] / 2.0, g["sensor_px"][1] / 2.0
        for x in r.get("rows") or []:
            k = x.get("truth")
            if not x["locked"] or k is None or x.get("stage") not in (None, "tracking"):
                continue
            pnt.append(math.hypot(k[0] - cx, k[1] - cy))
            if x.get("centroid") is not None:
                c = x["centroid"]
                cen.append(math.hypot(c[0] - k[0], c[1] - k[1]))
    out = {}
    for name, v in (("raw_centroid_error", cen), ("pointing_error", pnt)):
        a = np.array(v, dtype=float)
        out[f"{name}_mean_px"] = _finite(float(a.mean())) if v else None
        out[f"{name}_rmse_px"] = _finite(float(np.sqrt(np.mean(a * a)))) if v else None
        out[f"{name}_p95_px"] = _finite(float(np.percentile(a, 95))) if v else None
    m = out["pointing_error_mean_px"]
    out["pointing_error_mean_mrad"] = None if m is None else _finite(m * _urad_per_px(g) / 1000.0)
    return out


def record(r):
    """Turn one `core.fsoc_spike.run()` dict into an ISRO-named log record.

    Nothing is rounded away: every derived value keeps full precision in the JSON, and
    only the human-readable summary formats for reading.
    """
    frames, fps = r["frames"], r["fps"]
    # TASK-A20: null when this run's rows carry no lock_suspect key at all (a bare run()
    # dict, or a GUI session row built some other way), never a count of zero standing in
    # for "not measured".
    log_rows = r.get("rows")
    if log_rows is not None and any(LOCK_SUSPECT_COLUMN[0] in row for row in log_rows):
        suspect_lock_frames = sum(1 for row in log_rows if row.get("lock_suspect") is True)
        verified_lock_frames = sum(1 for row in log_rows if row.get("lock_suspect") is False)
    else:
        suspect_lock_frames = verified_lock_frames = None
    # run() computes fps as n / t_compute, so this inverts to the exact compute time it
    # measured. No second timing run, and no value core does not already expose.
    processing_s = frames / fps if fps else float("inf")
    g = r.get("geometry")
    targets = _targets(r)
    met = sum(1 for *_, ok in targets if ok)

    # If core's pass/fail logic ever moves, the summary must not keep quoting the old one.
    assert met == fs.verdict(r)[0], (
        f"{r['scenario']}: this module scores {met}/5 but core.verdict scores "
        f"{fs.verdict(r)[0]}/5. The target comparisons have drifted apart."
    )

    # Every float goes through _finite, so a run that never locked emits null rather than a
    # bare NaN token. The field is always present either way; an evaluator reading the log
    # sees the key and an explicit null, not a hole where a measurement should be.
    out = {
        "scenario": r["scenario"],
        "atmosphere": r.get("atmosphere"),
        # --- the seven fields ISRO names ---
        "simulation_duration_s": _finite(frames / fs.FPS_NOMINAL),
        "frames_per_second": _finite(fps),
        "acquisition_time_s": _finite(r["acq_s"]),
        "mean_tracking_error_px": _finite(r["err_mean_px"]),
        "max_tracking_error_px": _finite(r["err_max_px"]),
        "lock_retention_rate_pct": _finite(100.0 - r["loss_pct"]),
        "processing_time_s": _finite(processing_s),
        # --- supporting values, kept from the original schema ---
        "processing_time_per_frame_ms": _finite(
            1000.0 * processing_s / frames if frames else None),
        "frames": frames,
        "reacquisition_time_s": _finite(r["reacq_s"]),
        "p95_tracking_error_px": _finite(r["err_p95_px"]),
        # Benchmark Performance-2 names RMSE. It needs the per-frame errors, which only a
        # trace() result carries; a bare run() dict gets null, not an estimate.
        "rmse_tracking_error_px": _finite(r.get("rmse_px")),
        # locked frames measured two more ways; ERROR_DEFINITIONS says how
        **error_kinds(r),
        "per_frame_log": r.get("per_frame_log"),
        # TASK-C12: the run's three PNGs beside this file, null when none were drawn
        "charts": r.get("charts"),
        "target_loss_pct": _finite(r["loss_pct"]),
        "controller_saturation_pct": _finite(r["sat_pct"]),
        "suspect_lock_frames": suspect_lock_frames,
        "verified_lock_frames": verified_lock_frames,
        # --- TASK-A24, the two the verdict scores; null when the source cannot say when the
        # beacon is visible (a supplied recording) or there was nothing to measure ---
        "target_loss_visible_pct": _finite(r.get("loss_visible_pct")),
        "reacquisition_from_reappearance_s": _finite(r.get("reacq_from_reappearance_s")),
        # at the run's own angular scale; a bare run() dict carries none, so the default
        "mean_tracking_error_mrad": _finite(r["err_mean_px"] * _urad_per_px(g) / 1000.0),
        "geometry": g,
        # --- verdict ---
        "targets_met": f"{met}/5",
        "verdict": "PASS" if met == 5 else "FAIL",
        "targets": [
            {"target": n, "measured": m, "required": q, "verdict": "PASS" if ok else "FAIL"}
            for n, m, q, ok in targets
        ],
    }
    if r.get("scene"):
        out["scene"] = r["scene"]      # TASK-A14: the screen and where the target started
    return out


def build_log(results):
    """Assemble the full log document from a list of `run()` dicts."""
    runs = [record(r) for r in results]
    passing = sum(1 for x in runs if x["verdict"] == "PASS")
    # One geometry for the log when its runs share it, the published default when none of
    # them says (bare run() dicts), and null when they differ, where each run states its own.
    stated = [x["geometry"] for x in runs if x["geometry"]]
    g = (geometry(fs.Scenario("default")) if not stated
         else stated[0] if all(s == stated[0] for s in stated) else None)
    return {
        "problem_statement": "SIH26169",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "core/fsoc_spike.py",
        "isro_required_fields": ISRO_REQUIRED_FIELDS,
        "geometry": g,
        "targets": fs.TARGETS,
        "error_definitions": ERROR_DEFINITIONS,
        "target_in_angle": (
            {"tracking_error_10px_mrad": round(10 * _urad_per_px(g) / 1000, 3)} if g else None),
        "per_frame_log_columns": {
            **FRAME_COLUMNS,
            **({STAGE_COLUMN[0]: STAGE_COLUMN[1]} if any(x.get("scene") for x in runs) else {}),
            **({LOCK_SUSPECT_COLUMN[0]: LOCK_SUSPECT_COLUMN[1]}
               if any(x.get("suspect_lock_frames") is not None for x in runs) else {}),
        },
        "scenarios_meeting_all_targets": f"{passing}/{len(runs)}",
        "runs": runs,
    }


def _loss_lines(x):
    """TASK-A24: loss and re-acquisition both ways, labelled plainly. The verdict scores the
    first of each; a run whose source cannot say when the beacon is visible is scored strict."""
    lv, rv = x.get("target_loss_visible_pct"), x.get("reacquisition_from_reappearance_s")
    loss = _show(x["target_loss_pct"], ".2f", "%")
    reacq = x["reacquisition_time_s"]
    reacq = "no loss declared" if reacq is None else _show(reacq, ".3f", "s")
    return [
        "  loss and re-acquisition, the verdict scoring the first of each",
        "    target loss              "
        + (f"{lv:.2f} % while visible ({loss} over all frames)"
           if lv is not None else f"{loss} over all frames (visibility unknown for this run)"),
        "    re-acquisition           "
        + (f"{rv:.3f} s from reappearance ({reacq} from the loss declaration)"
           if rv is not None else f"not measured from reappearance ({reacq} from the loss "
                                  f"declaration)"),
    ]


def _summary_block(x):
    """The per-scenario detail: ISRO's five targets, then its seven named fields."""
    out = [f"SCENARIO: {x['scenario']}",
           f"VERDICT:  {x['verdict']}  ({x['targets_met']} ISRO targets met)",
           "",
           f"  {'ISRO target':<22}{'measured':>16}{'required':>16}   verdict",
           f"  {'-' * 58}"]
    for t in x["targets"]:
        out.append(f"  {t['target']:<22}{t['measured']:>16}{t['required']:>16}   {t['verdict']}")
    out += [""] + _loss_lines(x)
    reacq = x["reacquisition_time_s"]
    proc, per_frame = x["processing_time_s"], x["processing_time_per_frame_ms"]
    processing = ("unavailable" if proc is None or per_frame is None
                  else f"{proc:.3f} s total, {per_frame:.2f} ms/frame")
    out += [
        "",
        "  fields named in the problem statement",
        # The annotation states the NOMINAL rate, because the duration is frames divided by
        # it. frames_per_second is measured processing throughput and is a different number;
        # printing it here made the line contradict itself.
        f"    simulation duration      {_show(x['simulation_duration_s'], '.2f', 's')} "
        f"({x['frames']} frames at {fs.FPS_NOMINAL:.0f} FPS nominal)",
        f"    FPS                      {_show(x['frames_per_second'], '.2f', '(measured)')}",
        f"    acquisition time         "
        + ("never acquired" if x["acquisition_time_s"] is None
           else _show(x["acquisition_time_s"], ".4f", "s")),
        f"    average tracking error   {_show(x['mean_tracking_error_px'], '.2f', 'px')} "
        f"({_show(x['mean_tracking_error_mrad'], '.3f', 'mrad')})",
        f"    maximum tracking error   {_show(x['max_tracking_error_px'], '.2f', 'px')}",
        f"    lock retention rate      {_show(x['lock_retention_rate_pct'], '.2f', '%')}",
        f"    processing time          {processing}",
        f"    lock integrity           " + (
            "not measured" if x.get("suspect_lock_frames") is None
            else f"{x['suspect_lock_frames']} suspect, {x['verified_lock_frames']} verified "
                 f"of {x['suspect_lock_frames'] + x['verified_lock_frames']} locked frames"),
        "",
        "  supporting",
        f"    p95 tracking error       {_show(x['p95_tracking_error_px'], '.2f', 'px')}",
        f"    RMSE tracking error      {_show(x.get('rmse_tracking_error_px'), '.2f', 'px')}",
        f"    raw centroid error       {_show(x.get('raw_centroid_error_mean_px'), '.2f', 'px')} mean, "
        f"{_show(x.get('raw_centroid_error_rmse_px'), '.2f', 'px')} RMSE",
        f"    pointing error           {_show(x.get('pointing_error_mean_px'), '.2f', 'px')} mean, "
        f"{_show(x.get('pointing_error_rmse_px'), '.2f', 'px')} RMSE "
        f"({_show(x.get('pointing_error_mean_mrad'), '.3f', 'mrad')})",
        f"    per-frame log            {x.get('per_frame_log') or 'not written for this run'}",
        f"    charts                   "
        + (", ".join(x["charts"].values()) if x.get("charts") else "not drawn for this run"),
        f"    re-acquisition time      "
        + ("no dropout" if reacq is None else _show(reacq, ".2f", "s")),
        f"    controller saturation    {_show(x['controller_saturation_pct'], '.2f', '%')}",
    ]
    atmosphere = x.get("atmosphere")
    if atmosphere:
        out += ["", f"  atmosphere preset          {atmosphere['preset']}",
                f"    contrast gain            {atmosphere['contrast_gain']:g} ({atmosphere['contrast_gain_source']})",
                f"    brightness offset        {atmosphere['brightness_offset']:g} ({atmosphere['brightness_offset_source']})"]
    g = x.get("geometry")
    if g:
        out.append(f"    geometry                 {g['sensor_px'][0]} x {g['sensor_px'][1]} px "
                   f"over {g['fov_deg'][0]:g} x {g['fov_deg'][1]:g} deg, "
                   f"slew cap {g['slew_cap_deg_s']:g} deg/s")
    return "\n".join(out)


def summarise(log):
    """One human-readable page. Failures are stated, never softened."""
    runs = log["runs"]
    w = 78
    head = [
        "=" * w,
        "BeaconBench automatic performance log",
        "SIH 2026 problem statement 26169, ISRO / Department of Space",
        f"generated {log['generated_utc']} from {log['source']}",
        "=" * w,
        "",
        f"Scenarios meeting all five ISRO targets: {log['scenarios_meeting_all_targets']}",
        "",
        f"  {'scenario':<34}{'verdict':>8}{'mean err px':>13}{'acq s':>8}"
        f"{'loss %':>9}{'(all %)':>9}{'FPS':>8}",
        f"  {'-' * 89}",
    ]
    def col(v, spec, w):
        return (("n/a" if v is None else f"{v:{spec}}")).rjust(w)

    for x in runs:
        # TASK-A24: the loss the verdict scored, on visible frames where the run has them, and
        # the strict one, over all frames, beside it
        visible, strict = x.get("target_loss_visible_pct"), x["target_loss_pct"]
        head.append(
            f"  {x['scenario']:<34}{x['verdict']:>8}"
            f"{col(x['mean_tracking_error_px'], '.2f', 13)}"
            f"{col(x['acquisition_time_s'], '.2f', 8)}"
            f"{col(strict if visible is None else visible, '.2f', 9)}"
            f"{'(' + col(strict, '.2f', 0) + ')':>9}"
            f"{col(x['frames_per_second'], '.1f', 8)}"
        )

    failing = [x for x in runs if x["verdict"] == "FAIL"]
    if failing:
        head += [
            "",
            f"{len(failing)} scenario(s) do not meet every target. They are published "
            "deliberately",
            "as the boundary of what this system does, and are not to be removed or "
            "softened:",
        ]
        for x in failing:
            missed = ", ".join(t["target"] for t in x["targets"] if t["verdict"] == "FAIL")
            head.append(f"  {x['scenario']}: {x['targets_met']}, missing {missed}")

    head += ["", "Tracking error is the tracker's estimate against the true beacon, the error the",
             "targets use. Each run below also gives the raw centroid error, the detection",
             "against the true beacon, and the pointing error, the true beacon against the",
             "image centre, which is where the camera points."]
    body = [""] + ["-" * w] + [""]
    for x in runs:
        body += [_summary_block(x), "", "-" * w, ""]
    return "\n".join(head + body)


def _frame_log_name(scenario, taken=()):
    """frames_<scenario>.csv, stable per scenario so a re-run replaces its own file.

    Different names can reduce to the same file, "fog + poisson" and "fog poisson" both to
    frames_fog-poisson.csv, and one scenario can be logged twice. A later run must not
    overwrite an earlier one's file, or the earlier run's JSON record would point at data
    that is not its own, so a name already `taken` in this write gets -2, -3 and so on.
    """
    stem = "frames_" + re.sub(r"[^a-z0-9]+", "-", scenario.lower()).strip("-")
    name, k = stem + ".csv", 2
    while name in taken:
        name, k = f"{stem}-{k}.csv", k + 1
    return name


def write_performance_log(results, outdir=None):
    """Entry point. Write both artefacts from a list of `core.fsoc_spike.run()` dicts.

    Lane B: call this from the GUI with the runs you have; it needs nothing else.
    Results from `trace()` also get a per-frame CSV each, named in the JSON; the per-frame
    series is kept out of the JSON itself so the summary stays readable.
    Returns (json_path, summary_path).
    """
    outdir = Path(outdir) if outdir else DEFAULT_OUTDIR
    outdir.mkdir(parents=True, exist_ok=True)
    named, taken = [], set()
    for r in results:
        if r.get("rows"):
            name = _frame_log_name(r["scenario"], taken)
            taken.add(name)
            r = {**r, "per_frame_log": write_frame_log(r, outdir / name).name}
            # A truth-free run, a supplied video, has no error to draw, so it gets no charts,
            # as its CSV gets no error column.
            if any(x["truth"] is not None for x in r["rows"]):
                r["charts"] = write_charts(r, outdir, name[len("frames_"):-len(".csv")])
        named.append(r)
    log = build_log(named)
    jp, sp = outdir / "performance_log.json", outdir / "performance_summary.txt"
    # allow_nan=False makes this raise rather than emit NaN or Infinity, which are not valid
    # JSON. record() already converts them to null, so this is the backstop that keeps a
    # future change from quietly shipping an artefact a strict parser would reject.
    jp.write_text(json.dumps(log, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    sp.write_text(summarise(log), encoding="utf-8")
    return jp, sp


def scenarios():
    """The twelve, from core itself, so the two lists cannot drift.

    A hand-typed copy lived here until TASK-A11 renamed a scenario in core. The guard in
    `core/test_scenario_io.py` would have caught the drift, and its message names this fix.
    """
    return fs.scenarios()


def track_video(path, outdir=None):
    """Benchmark Performance-2 from the command line: a supplied .mp4 in, its per-frame
    centroid track out, as frames_<file>.csv. Returns an exit code.

    A recording carries no ground truth, so the track has no truth or error columns and no
    summary verdict is written: a pass or fail against targets this run cannot measure
    would be invented. The frame rate and length come from the file, not from 30 fps.
    """
    from core.video_io import VideoDecoderUnavailable, VideoFrameSource, VideoReadError
    out = (Path(outdir) if outdir else DEFAULT_OUTDIR) / _frame_log_name(Path(path).stem)
    try:
        with VideoFrameSource(path) as src:
            print(src.describe(), flush=True)
            r = export_centroid_track(src, out, name=Path(path).name)
    except (VideoDecoderUnavailable, VideoReadError) as e:
        print(f"cannot track {path}: {e}", file=sys.stderr)
        return 2
    locked = sum(1 for x in r["rows"] if x["locked"])
    acq = "never" if r["acq_s"] is None else f"{r['acq_s']:.3f} s"
    print(f"\ntracked {r['frames']} frames, locked on {locked}, acquisition {acq}")
    print(f"wrote {out}")
    return 0


def run_scenario_files(paths, outdir=None):
    """Benchmark Performance-1 from the command line: "Each team will be given few
    scenarios." Scenario files in, the artefacts the twelve get out, each run on its own
    geometry. Returns an exit code.

    Every file is loaded before any is run, so a bad one stops the command before anything
    is written, with the loader's message naming the field and its annexure range. A
    directory stands for every .json in it, because Windows shells do not expand *.json.
    """
    from core.scenario_io import ScenarioFileError, geometry_warnings, load
    files = [f for p in map(Path, paths)
             for f in (sorted(p.glob("*.json")) if p.is_dir() else [p])]
    if not files:
        print(f"no .json scenario files in {', '.join(paths)}", file=sys.stderr)
        return 2
    todo = []
    for f in files:
        try:
            todo.append(load(f))
        except ScenarioFileError as e:
            # most of the loader's messages name the file already; a range error does not
            msg = str(e)
            print(msg if str(f) in msg else f"cannot run {f}: {msg}", file=sys.stderr)
            return 2
    results = []
    for f, sc in zip(files, todo):
        print(f"running {sc.name} from {f} ...", flush=True)
        for w in geometry_warnings(sc):
            print(f"  WARNING: {w}", flush=True)
        results.append(trace(sc))
    jp, sp = write_performance_log(results, outdir)
    print(f"\nwrote {jp}")
    print(f"wrote {sp}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--outdir", default=None,
                    help=f"where to write both artefacts (default {DEFAULT_OUTDIR})")
    what = ap.add_mutually_exclusive_group()
    what.add_argument("--only", default=None,
                      help="run just the scenarios whose name contains this substring")
    what.add_argument("--scenario", nargs="+", default=None, metavar="FILE",
                      help="run scenario files, or every .json in a directory, instead of "
                           "the twelve; the format is core/scenario_io.py's")
    what.add_argument("--video", default=None, metavar="FILE",
                      help="track a supplied .mp4 and write its per-frame centroid track "
                           "instead of running the scenarios; needs the av package")
    a = ap.parse_args(argv)

    if a.video:
        return track_video(a.video, a.outdir)
    if a.scenario:
        return run_scenario_files(a.scenario, a.outdir)

    todo = scenarios()
    if a.only:
        todo = [s for s in todo if a.only.lower() in s.name.lower()]
        if not todo:
            print(f"no scenario name contains {a.only!r}", file=sys.stderr)
            return 2

    results = []
    for sc in todo:
        print(f"running {sc.name} ...", flush=True)
        results.append(trace(sc))

    # the external frame source path, Benchmark Performance-2, 30% of the marks
    if not a.only:
        print("running prerendered handoff ...", flush=True)
        sc = fs.Scenario("prerendered handoff", motion="figure8", atmosphere="haze",
                         noise_sigma=10, seed=7)
        gen = fs.SceneFrameSource(sc)
        frames, truths = [], []
        for i in range(int(sc.duration_s * fs.FPS_NOMINAL)):
            t = i * fs.DT
            frames.append(gen.frame(t, 0.0, 0.0))
            truths.append(gen.truth(t))
        results.append(trace(sc, source=fs.ArrayFrameSource(frames, truths)))

    jp, sp = write_performance_log(results, a.outdir)
    print(f"\nwrote {jp}")
    print(f"wrote {sp}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
