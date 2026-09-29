"""Compare a BeaconBench frame log with ISRO's predefined centroid values."""

import argparse
import csv
import hashlib
import json
import math
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


FRAME_NAMES = ("frame", "frame_index", "frame_no", "index", "n")
TIME_NAMES = ("t", "time", "time_s", "timestamp_s")
X_NAMES = ("x", "cx", "x_px", "centroid_x", "centroid_x_px", "truth_x_px")
Y_NAMES = ("y", "cy", "y_px", "centroid_y", "centroid_y_px", "truth_y_px")
MEASURES = ("centroid", "track")


class CompareError(Exception):
    """Represent invalid inputs that should exit with status 2."""


def _number(value, label):
    """Parse a finite number and name its source on failure."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise CompareError(f"{label} must be numeric, got {value!r}")
    if not math.isfinite(number):
        raise CompareError(f"{label} must be finite, got {value!r}")
    return number


def _read_truth(path, fps, frame_base=0):
    """Read truth JSON points or a keyed truth CSV."""
    path = Path(path)
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CompareError(f"cannot read truth JSON {path}: {exc}")
        if not isinstance(data, list):
            raise CompareError("truth JSON must be a list of [x, y] points")
        truth = {}
        for i, point in enumerate(data):
            if point is None:
                truth[i] = None
                continue
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                raise CompareError(f"truth row {i + 1} must contain [x, y]")
            truth[i] = (_number(point[0], f"truth row {i + 1} x"),
                        _number(point[1], f"truth row {i + 1} y"))
        return truth

    try:
        with path.open("r", newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            headers = reader.fieldnames or []
            lowered = {name.strip().lower(): name for name in headers if name}
            x_name = next((lowered[name] for name in X_NAMES if name in lowered), None)
            y_name = next((lowered[name] for name in Y_NAMES if name in lowered), None)
            frame_name = next((lowered[name] for name in FRAME_NAMES if name in lowered), None)
            time_name = next((lowered[name] for name in TIME_NAMES if name in lowered), None)
            visible_name = lowered.get("visible") or lowered.get("present")
            if not x_name or not y_name or not (frame_name or time_name):
                accepted = (f"frame: {', '.join(FRAME_NAMES)}; time: {', '.join(TIME_NAMES)}; "
                            f"x: {', '.join(X_NAMES)}; y: {', '.join(Y_NAMES)}")
                raise CompareError(f"cannot identify truth columns in header {headers!r}; "
                                   f"accepted names: {accepted}")
            key_name = frame_name or time_name
            truth = {}
            for row_no, row in enumerate(reader, 2):
                raw_key = row.get(key_name)
                if raw_key is None or not raw_key.strip():
                    raise CompareError(f"truth row {row_no} has an empty {key_name} key")
                value = _number(raw_key, f"truth row {row_no} {key_name}")
                if frame_name and value != int(value):
                    raise CompareError(f"truth row {row_no} frame key must be an integer")
                key = int(value) - frame_base if frame_name else int(round(value * fps))
                if key < 0:
                    raise CompareError(f"truth row {row_no} maps to frame {key}; check --truth-frame-base "
                                       "or the time column")
                if key in truth:
                    raise CompareError(f"truth row {row_no} duplicates frame key {key}")
                visible = row.get(visible_name) if visible_name else None
                if visible_name:
                    token = "" if visible is None else visible.strip().lower()
                    if token in ("0", "0.0", "false", "no", "n"):
                        truth[key] = None
                        continue
                    if token and token not in ("1", "1.0", "true", "yes", "y"):
                        raise CompareError(f"truth row {row_no} has invalid {visible_name} value {visible!r}")
                raw_x, raw_y = row.get(x_name), row.get(y_name)
                empty_x = raw_x is None or not raw_x.strip()
                empty_y = raw_y is None or not raw_y.strip()
                if empty_x and empty_y:
                    if visible_name and token:
                        raise CompareError(f"truth row {row_no} says {visible_name} {visible!r} but has no x and y")
                    truth[key] = None
                elif empty_x != empty_y:
                    raise CompareError(f"truth row {row_no} must have both x and y or neither")
                else:
                    truth[key] = (_number(raw_x, f"truth row {row_no} {x_name}"),
                                  _number(raw_y, f"truth row {row_no} {y_name}"))
            return truth
    except OSError as exc:
        raise CompareError(f"cannot read truth CSV {path}: {exc}")


def _read_frames(path, fps):
    """Read per-frame detector and tracker coordinates from CSV."""
    rows = []
    try:
        with Path(path).open("r", newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            headers = reader.fieldnames or []
            lowered = {name.strip().lower(): name for name in headers if name}
            frame_name = lowered.get("frame")
            time_name = lowered.get("time_s") or lowered.get("time")
            if not (frame_name or time_name):
                raise CompareError(f"frames CSV needs frame or time_s column; header found {headers!r}")
            for measure in MEASURES:
                if (f"{measure}_x_px" not in lowered or f"{measure}_y_px" not in lowered):
                    raise CompareError(f"frames CSV is missing {measure}_x_px or {measure}_y_px")
            seen = set()
            for row_no, row in enumerate(reader, 2):
                raw_key = row.get(frame_name) if frame_name else row.get(time_name)
                if raw_key is None or not raw_key.strip():
                    raise CompareError(f"frames row {row_no} has an empty frame/time key")
                value = _number(raw_key, f"frames row {row_no} frame/time")
                key = int(value) if frame_name else int(round(value * fps))
                if frame_name and value != key:
                    raise CompareError(f"frames row {row_no} frame key must be an integer")
                if key in seen:
                    raise CompareError(f"frames row {row_no} duplicates frame key {key}")
                seen.add(key)
                parsed = {"frame": key}
                for measure in MEASURES:
                    x = row.get(lowered[f"{measure}_x_px"])
                    y = row.get(lowered[f"{measure}_y_px"])
                    empty_x = x is None or not x.strip()
                    empty_y = y is None or not y.strip()
                    if empty_x != empty_y:
                        raise CompareError(f"frames row {row_no} must have both x and y or neither for {measure}")
                    parsed[measure] = (None if empty_x else
                                       (_number(x, f"frames row {row_no} {measure} x"),
                                        _number(y, f"frames row {row_no} {measure} y")))
                rows.append(parsed)
    except OSError as exc:
        raise CompareError(f"cannot read frames CSV {path}: {exc}")
    return rows


def _log_data(path):
    """Read optional performance metadata and reject malformed JSON."""
    if path is None:
        return None
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CompareError(f"cannot read performance log {path}: {exc}")


def _frames_csv_fps(path):
    """Infer frame rate from frame and time columns, checking their agreement."""
    try:
        with Path(path).open("r", newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            headers = reader.fieldnames or []
            lowered = {name.strip().lower(): name for name in headers if name}
            frame_name = lowered.get("frame")
            time_name = lowered.get("time_s") or lowered.get("time")
            if not frame_name or not time_name:
                return None
            rates = []
            for row_no, row in enumerate(reader, 2):
                frame = _number(row.get(frame_name), f"frames row {row_no} frame")
                seconds = _number(row.get(time_name), f"frames row {row_no} time")
                if seconds > 0:
                    rates.append((frame / seconds, row_no))
    except OSError as exc:
        raise CompareError(f"cannot read frames CSV {path}: {exc}")
    if not rates:
        return None
    middle = float(np.median([rate for rate, _ in rates]))
    if middle <= 0:
        return None
    low = min(rates, key=lambda item: item[0])
    high = max(rates, key=lambda item: item[0])
    if (high[0] - low[0]) / middle > 0.01:
        raise CompareError(f"frames CSV frame rate spread exceeds 1% between rows {low[1]} and {high[1]}")
    return middle


def _timing(log):
    """Copy timing fields from a top-level or first-run performance record."""
    keys = ("frames_per_second", "processing_time_s", "simulation_duration_s")
    if not isinstance(log, dict):
        return None
    source = log
    if not any(key in source for key in keys) and log.get("runs"):
        source = log["runs"][0]
    values = {key: source[key] for key in keys if key in source}
    return values or None


def _geometry(log):
    """Find full-frame dimensions in a performance log when present."""
    if not isinstance(log, dict):
        return None, None
    candidates = [log]
    candidates.extend(log.get("runs", []))
    for candidate in candidates:
        geometry = candidate.get("geometry") if isinstance(candidate, dict) else None
        if isinstance(geometry, dict) and geometry.get("sensor_px"):
            return geometry["sensor_px"][0], geometry["sensor_px"][1]
    return None, None


def _digest(path):
    """Return a file's SHA-256 in lowercase hexadecimal."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _stats(values):
    """Calculate the requested error statistics without rounding."""
    if not values:
        return {"mean": None, "rmse": None, "p95": None, "max": None}
    arr = np.asarray(values, dtype=float)
    return {"mean": float(np.mean(arr)), "rmse": float(np.sqrt(np.mean(arr * arr))),
            "p95": float(np.percentile(arr, 95)), "max": float(np.max(arr))}


def _window_absent_frames(frame_rows, fps, absent_windows):
    """Return CSV frame keys whose time falls in any half-open absence window."""
    absent = set()
    for start, end in absent_windows:
        start = _number(start, "absent window start")
        end = _number(end, "absent window end")
        if start >= end:
            raise CompareError("absent window start must be less than end")
        absent.update(row["frame"] for row in frame_rows
                      if start <= row["frame"] / fps < end)
    return absent


def _block(pairs):
    """Summarize x, y, and radial error for a list of measured/truth pairs."""
    dx = [measured[0] - truth[0] for measured, truth in pairs]
    dy = [measured[1] - truth[1] for measured, truth in pairs]
    radial = [math.hypot(x, y) for x, y in zip(dx, dy)]
    dx_stats, dy_stats = _stats(dx), _stats(dy)
    return {"n": len(pairs), "dx_px": {"mean": dx_stats["mean"], "rmse": dx_stats["rmse"]},
            "dy_px": {"mean": dy_stats["mean"], "rmse": dy_stats["rmse"]},
            "radial_error_px": _stats(radial)}


def compare(frames_path, truth_path, log_path=None, outdir=None, truth_origin="topleft",
            truth_offset_px=(0.0, 0.0), width=None, height=None, absent_windows=(),
            fps=30.0, frame_rate_source="assumed 30", truth_frame_base=0):
    """Compare frame and truth coordinates and write JSON and text reports."""
    log = _log_data(log_path)
    fps = _number(fps, "frame rate")
    if fps <= 0:
        raise CompareError("frame rate must be greater than 0")
    truth = _read_truth(truth_path, fps, truth_frame_base)
    frame_rows = _read_frames(frames_path, fps)
    absent_frames = {key for key, point in truth.items() if point is None}
    absent_frames.update(_window_absent_frames(frame_rows, fps, absent_windows))
    if truth_origin == "center":
        log_width, log_height = _geometry(log)
        width = width if width is not None else log_width
        height = height if height is not None else log_height
        if width is None or height is None:
            raise CompareError("--truth-origin center needs --width and --height or dimensions in the log")
        dx, dy = _number(width, "width") / 2, _number(height, "height") / 2
    else:
        dx = dy = 0.0
    offset_x = _number(truth_offset_px[0], "truth x offset")
    offset_y = _number(truth_offset_px[1], "truth y offset")
    truth = {key: (None if point is None else
                   (point[0] + dx + offset_x, point[1] + dy + offset_y))
             for key, point in truth.items()}
    pairs = {name: [] for name in MEASURES}
    matched = set()
    missing_detection = 0
    missing_track = 0
    detections_on_absent = 0
    tracks_on_absent = 0
    for row in frame_rows:
        if row["frame"] in absent_frames:
            detections_on_absent += row["centroid"] is not None
            tracks_on_absent += row["track"] is not None
            continue
        target = truth.get(row["frame"])
        if target is None:
            continue
        matched.add(row["frame"])
        for name in MEASURES:
            if row[name] is None:
                if name == "centroid":
                    missing_detection += 1
                else:
                    missing_track += 1
            else:
                pairs[name].append((row[name], target))
    report = {
        "frame_rate_source": frame_rate_source,
        "inputs": {"frames": {"path": str(Path(frames_path)), "sha256": _digest(frames_path)},
                   "truth": {"path": str(Path(truth_path)), "sha256": _digest(truth_path)},
                   "performance_log": ({"path": str(Path(log_path)), "sha256": _digest(log_path)}
                                       if log_path else None),
                   "truth_origin": truth_origin, "truth_offset_px": [offset_x, offset_y]},
        "counts": {"frames_in_csv": len(frame_rows), "frames_with_truth": sum(
                       point is not None for point in truth.values()),
                   "frames_matched": len(matched),
                   "frames_without_truth": len(frame_rows) - len(matched),
                   "frames_absent": len(absent_frames),
                   "detections_on_absent_frames": detections_on_absent,
                   "track_reported_on_absent_frames": tracks_on_absent},
        "centroid": _block(pairs["centroid"]), "track": _block(pairs["track"]),
        "frames_with_no_detection": missing_detection,
        "frames_with_no_track": missing_track, "timing": _timing(log),
        "timing_label": "this run, this machine" if log_path else None,
    }
    radial_errors = [math.hypot(measured[0] - target[0], measured[1] - target[1])
                     for measured, target in pairs["centroid"]]
    if not absent_frames and radial_errors and sum(error > 100 for error in radial_errors) / len(radial_errors) > 0.01:
        print("warning: truth has no absent frames and more than 1% of matched centroid errors exceed 100 px; "
              "if the video contains a dropout, pass --absent-window START END", file=sys.stderr)
    destination = Path(outdir) if outdir else Path(frames_path).parent
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "compare_truth.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (destination / "compare_truth.txt").write_text(_summary(report), encoding="utf-8")
    return report


def _summary(report):
    """Format a compact plain text summary rounded to three decimals."""
    def value(number):
        """Format one optional number to three decimal places."""
        return "n/a" if number is None else f"{number:.3f}"

    lines = ["Benchmark Performance-2 truth comparison",
             f"Frame rate source: {report['frame_rate_source']}",
             f"Frames in CSV: {report['counts']['frames_in_csv']}",
             f"Frames with truth: {report['counts']['frames_with_truth']}",
             f"Frames matched: {report['counts']['frames_matched']}",
             f"Frames without truth: {report['counts']['frames_without_truth']}",
             f"Frames absent: {report['counts']['frames_absent']}",
             f"Detections on absent frames: {report['counts']['detections_on_absent_frames']}",
             "Track reported on absent frames: "
             f"{report['counts']['track_reported_on_absent_frames']}"]
    for name in MEASURES:
        block = report[name]
        radial = block["radial_error_px"]
        lines.extend([f"{name}: n={block['n']}",
                      f"  dx mean/RMSE: {value(block['dx_px']['mean'])} / {value(block['dx_px']['rmse'])} px",
                      f"  dy mean/RMSE: {value(block['dy_px']['mean'])} / {value(block['dy_px']['rmse'])} px",
                      "  radial mean/RMSE/p95/max: " + "/".join(
                          value(radial[key]) for key in ("mean", "rmse", "p95", "max")) + " px"])
    lines.append(f"Frames with no detection: {report['frames_with_no_detection']}")
    lines.append(f"Frames with no track: {report['frames_with_no_track']}")
    if report["timing"] is not None:
        lines.append("Timing (this run, this machine): " + ", ".join(
            f"{key} {value(number)}" for key, number in report["timing"].items()))
    return "\n".join(lines) + "\n"


def _self_test():
    """Exercise known offsets and equivalent frame/time truth keys."""
    with tempfile.TemporaryDirectory(prefix="compare-truth-") as temp:
        folder = Path(temp)
        frames = folder / "frames.csv"
        frame_truth = folder / "truth-frame.csv"
        time_truth = folder / "truth-time.csv"
        with frames.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["frame", "time_s", "centroid_x_px", "centroid_y_px",
                             "track_x_px", "track_y_px"])
            for i in range(4):
                writer.writerow([i, i / 30, i + 0.3, i + 0.4, i + 0.3, i + 0.4])
        for path, key in ((frame_truth, "frame"), (time_truth, "time_s")):
            with path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow([key, "x", "y"])
                for i in range(4):
                    writer.writerow([i if key == "frame" else i / 30, i, i])
        one = compare(frames, frame_truth, outdir=folder / "by-frame")
        two = compare(frames, time_truth, outdir=folder / "by-time")
        values = [one[name]["radial_error_px"]["rmse"] for name in MEASURES]
        same = all(one[name] == two[name] for name in MEASURES)
        if all(round(number, 6) == 0.5 for number in values) and same:
            print("self-test: PASS")
            return 0
        print(f"self-test mismatch: RMSE={values!r}; frame/time agree={same}", file=sys.stderr)
        return 1


def main(argv=None):
    """Parse arguments, optionally run video tracking, then compare inputs."""
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog=("Truth CSV frame keys use --truth-frame-base (default 0); truth JSON array indices are always 0-based. "
                "--truth-origin center shifts coordinates by half --width and --height. "
                "--truth-offset-px DX DY is added to truth coordinates (truth + offset = our pixel)."))
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--frames", help="per-frame CSV produced by performance_log.py")
    source.add_argument("--video", help="run performance_log.py on this video first")
    parser.add_argument("--truth")
    parser.add_argument("--log", help="optional performance_log.json")
    parser.add_argument("--fps", type=float,
                        help="video frame rate for mapping time keys and absent windows")
    parser.add_argument("--outdir")
    parser.add_argument("--truth-origin", choices=("topleft", "center"), default="topleft",
                        help="coordinate origin of truth values (default: topleft)")
    parser.add_argument("--truth-offset-px", nargs=2, type=float, default=(0.0, 0.0), metavar=("DX", "DY"),
                        help="pixel offset added to truth x and y (truth + offset = our pixel)")
    parser.add_argument("--width", type=float, help="frame width in pixels for center-origin truth")
    parser.add_argument("--height", type=float, help="frame height in pixels for center-origin truth")
    parser.add_argument("--truth-frame-base", type=int, choices=(0, 1), default=0,
                        help="frame number origin for truth CSV frame keys (default: 0)")
    parser.add_argument("--absent-window", nargs=2, action="append", type=float, default=[],
                        metavar=("START_S", "END_S"),
                        help="mark frame times in [START_S, END_S) absent; repeatable")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return _self_test()
    if not args.truth or not (args.frames or args.video):
        parser.error("provide --truth and either --frames or --video")
    frames_path = args.frames
    log_path = args.log
    try:
        fps = args.fps
        if fps is not None:
            fps = _number(fps, "--fps")
            if fps <= 0:
                raise CompareError("--fps must be greater than 0")
            frame_rate_source = "--fps"
        elif args.video:
            from core.video_io import VideoReadError, probe
            try:
                video_info = probe(args.video)
            except VideoReadError as exc:
                raise CompareError(str(exc)) from exc
            fps = _number(video_info["fps"], "video container frame rate")
            if fps <= 0:
                raise CompareError("video container frame rate must be greater than 0")
            frame_rate_source = "video container"
        else:
            fps = _frames_csv_fps(frames_path)
            if fps is None:
                fps = 30.0
                frame_rate_source = "assumed 30"
                print("frame rate assumed 30 fps; pass --fps to set it", file=sys.stderr)
            else:
                frame_rate_source = "frames CSV"
        if args.video:
            from reporting import performance_log
            outdir = Path(args.outdir) if args.outdir else performance_log.DEFAULT_OUTDIR
            outdir.mkdir(parents=True, exist_ok=True)
            started = time.perf_counter()
            code = performance_log.main(["--video", args.video, "--outdir", str(outdir)])
            wall = time.perf_counter() - started
            if code:
                return code
            frames_path = str(outdir / performance_log._frame_log_name(Path(args.video).stem))
            if not log_path:
                # the video path writes no performance_log.json, so time the run here: end to
                # end, decode included, on whatever machine ran it
                with open(frames_path, newline="", encoding="utf-8") as stream:
                    count = sum(1 for _ in csv.DictReader(stream))
                timing = Path(outdir) / "video_run_timing.json"
                timing.write_text(json.dumps({"frames_per_second": count / wall,
                                              "processing_time_s": wall}), encoding="utf-8")
                log_path = str(timing)
        report = compare(frames_path, args.truth, log_path, args.outdir,
                         args.truth_origin, args.truth_offset_px, args.width, args.height,
                         args.absent_window, fps, frame_rate_source, args.truth_frame_base)
        print(f"wrote {Path(args.outdir or Path(frames_path).parent) / 'compare_truth.json'}")
        print(f"wrote {Path(args.outdir or Path(frames_path).parent) / 'compare_truth.txt'}")
        return 0
    except (CompareError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
