"""
TASK-A10, step 1: the three audit findings on a supplied video, reproduced on videos we make.

    python core/fullscreen_video.py [--quick] [--crf 23] [--keep DIR]

Benchmark Performance-2 is 30% of the marks, and the annexure's supplied videos "cover a
complete screen" of at least 2000 x 2000 px. The only video evidence published so far is at
640 x 480. The audit (docs/submission/JUDGE-REPORT.md, findings 3 and 5) measured, on its own
videos:

  1. throughput at 2000 x 2000: 5.44 FPS end to end, 5.70 detect and track; 9.24 at 1080p;
  2. a false lock through a dropout: `locked=1` with a position on 23 of 30 beacon-absent
     frames, then up to 424.9 px of error when the beacon returns;
  3. divergence after acquisition: track error 18.9 -> 67.8 px over frames 3 to 7 while SNR
     is high, because the filter starts with zero velocity.

This script makes the videos itself and measures all three, before anything is changed, so
the fix has a committed "before". The scene is the published external-source scenario
(figure 8, haze, noise sigma 10, seed 7) rendered at each size with the camera still, which
is what a supplied video is: the beacon crosses a fixed screen and nothing steers.

Honest differences from the audit's videos, stated rather than hidden:
  - the beacon is our Gaussian 10 px spot, the audit's a 10 x 10 px square;
  - the dropout is the simulator's own forced occlusion, 27 frames (0.9 s), not 30;
  - the encoder is x264 through PyAV at crf 23, the audit's crf, via ffmpeg's libx264.

Truth comes from the simulator and is used only to score. `VideoFrameSource.truth()` returns
None; the tracker never sees a truth. Throughput depends on the machine, so every run records
the processor and the CPU load before it starts, times each video in three passes and
reports the median beside all three; the timing rows are not re-baselined.

Writes fullscreen_video.json next to this script.
"""

import argparse
import json
import math
import platform
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core.video_io import VideoFrameSource, decoder_version, write_gray_mp4  # noqa: E402

SIZES = ((640, 480), (1920, 1080), (2000, 2000))
SCENE = dict(motion="figure8", atmosphere="haze", noise_sigma=10, seed=7)
DURATION_S = 10.0
DROPOUT_AT_S = 5.0           # the forced occlusion covers |t - 5.0| < 0.45 s
NO_DROPOUT_AT_S = 1.0e9      # far past the end: no occlusion
WITHIN_PX = 10.0


def scenario(w, h, dropout, duration_s):
    return fs.Scenario(f"fullscreen {w}x{h}{' dropout' if dropout else ''}", width=w,
                       height=h, duration_s=duration_s,
                       induce_loss_at_s=DROPOUT_AT_S if dropout else NO_DROPOUT_AT_S, **SCENE)


def absent(t, sc):
    """The simulator's own occlusion test, so 'absent' means exactly what it rendered."""
    return abs(t - sc.induce_loss_at_s) < 0.45


def make_video(sc, path, crf, reuse=False):
    gen = fs.SceneFrameSource(sc)
    n = int(round(sc.duration_s * fs.FPS_NOMINAL))
    side = Path(path).with_suffix(".truth.json")   # scoring only; the tracker never reads it
    if reuse and Path(path).exists() and side.exists():
        # the same encoded file for every configuration compared, so a difference in
        # tracking cannot come from a second pass through the encoder. The name carries the
        # crf (main() below), so a kept file is only ever reused at the crf it was made with
        return [tuple(v) for v in json.loads(side.read_text(encoding="utf-8"))]
    frames, truths = [], []
    for i in range(n):
        t = i * fs.DT
        frames.append(np.clip(gen.frame(t, 0.0, 0.0), 0, 255).astype(np.uint8))
        truths.append(gen.truth(t))
    write_gray_mp4(path, frames, crf=crf)
    side.write_text(json.dumps([list(v) for v in truths]), encoding="utf-8")
    return truths


def measure(path, sc, truths):
    src = VideoFrameSource(path)
    dt = 1.0 / src.fps
    det, trk = fs.Detector(), fs.Tracker(dt=dt)
    
    import core.lock_integrity as li
    monitor = li.LockIntegrityMonitor() if fs.HOLD_ON_SUSPECT_LOCK else None
    
    n = len(truths)
    rows = []
    t_decode = t_track = 0.0
    wall0 = time.perf_counter()
    for i in range(n):
        t = i * dt
        a = time.perf_counter()
        img = src.frame(t, 0.0, 0.0)
        b = time.perf_counter()
        d = det.detect(img, predict=trk.pos if trk.locked else None)
        
        if fs.HOLD_ON_SUSPECT_LOCK:
            suspect = monitor.update(trk.locked, trk.pos if trk.locked else None, d)
            if suspect:
                d = None

        trk.step((d[0], d[1]) if d else None, d[2] if d else 0.0)
        c = time.perf_counter()
        t_decode += b - a
        t_track += c - b
        gt = truths[i]
        raw = math.hypot(d[0] - gt[0], d[1] - gt[1]) if (d and not absent(t, sc)) else None
        err = (math.hypot(trk.pos[0] - gt[0], trk.pos[1] - gt[1])
               if (trk.locked and trk.pos is not None) else None)
        rows.append({"t": t, "absent": absent(t, sc), "locked": bool(trk.locked),
                     "detected": d is not None, "raw_err": raw, "err": err})
    wall = time.perf_counter() - wall0
    src.close()
    return rows, {"end_to_end_fps": n / wall, "detect_track_fps": n / t_track,
                  "decode_ms_per_frame": 1000.0 * t_decode / n}


def _centroid_stats(vals):
    """mean/RMSE/p95/max/n of a raw centroid error sample. X1: new field, additive only."""
    if not vals:
        return {"mean": None, "rmse": None, "p95": None, "max": None, "n": 0}
    arr = np.asarray(vals, dtype=float)
    return {
        "mean": round(float(np.mean(arr)), 3),
        "rmse": round(float(np.sqrt(np.mean(np.square(arr)))), 3),
        "p95": round(float(np.percentile(arr, 95)), 3),
        "max": round(float(np.max(arr)), 3),
        "n": len(vals),
    }


def _visible(rows):
    """core's VisibleFrames over this study's own rows: a frame is visible when its beacon is
    present, so the measures verdict() scores since TASK-A24 come out as run() computes them."""
    present = {r["t"]: not r["absent"] for r in rows}
    v = fs.VisibleFrames(present.__getitem__)
    for r in rows:
        v.step(r["t"], r["locked"])
    return v.result()


def summarise(rows, timing):
    n = len(rows)
    errs = [r["err"] for r in rows if r["err"] is not None]
    present = [r for r in rows if not r["absent"]]
    # "within 10 px" is a share of the frames that HAVE a beacon; a coasting track on an
    # absent frame has a truth to compare with but nothing to be right about
    present_errs = [r["err"] for r in present if r["err"] is not None]
    raws = [r["raw_err"] for r in present if r["raw_err"] is not None]
    first = next((i for i, r in enumerate(rows) if r["locked"]), None)
    gone = [i for i, r in enumerate(rows) if r["absent"]]
    out = {
        "frames": n,
        **{k: round(v, 3) for k, v in timing.items()},
        "acq_s": None if first is None else round(rows[first]["t"], 3),
        "loss_pct": round(100.0 * (1 - sum(r["locked"] for r in rows) / n), 3),
        # TASK-A24: generated here, so each frame's beacon is known present or absent
        **{k: None if v is None else round(v, 3) for k, v in _visible(rows).items()},
        "track_mean_px": round(float(np.mean(errs)), 3) if errs else None,
        "track_rmse_px": round(float(np.sqrt(np.mean(np.square(errs)))), 3) if errs else None,
        "track_max_px": round(float(np.max(errs)), 3) if errs else None,
        "track_within_10px_pct": round(100.0 * sum(e <= WITHIN_PX for e in present_errs) / len(present), 2),
        "raw_centroid_within_10px_pct": round(100.0 * sum(e <= WITHIN_PX for e in raws) / len(present), 2),
        # finding 3: error over the first ten locked frames
        "first_10_locked_err_px": ([round(r["err"], 2) for r in rows[first:] if r["err"] is not None][:10]
                                   if first is not None else []),
    }
    for k in ("loss_pct", "track_within_10px_pct", "raw_centroid_within_10px_pct"):
        assert 0.0 <= out[k] <= 100.0, (k, out[k])   # a rate outside [0, 100] is a defect
    if gone:
        after = rows[gone[-1] + 1:gone[-1] + 1 + int(2 * fs.FPS_NOMINAL)]
        after_errs = [r["err"] for r in after if r["err"] is not None]
        out.update({
            # finding 2: a lock reported while nothing is there to lock on
            "absent_frames": len(gone),
            "absent_frames_reported_locked": sum(rows[i]["locked"] for i in gone),
            "absent_frames_with_detection": sum(rows[i]["detected"] for i in gone),
            "max_err_2s_after_return_px": round(max(after_errs), 2) if after_errs else None,
        })
    # X1: raw centroid error vs known truth on frames with a detection, additive only.
    out["raw_centroid_error_px"] = {
        "all": _centroid_stats(raws),
        "locked": _centroid_stats([r["raw_err"] for r in rows if r["raw_err"] is not None and r["locked"]]),
        "unlocked": _centroid_stats([r["raw_err"] for r in rows if r["raw_err"] is not None and not r["locked"]]),
    }
    return out


def measure_report_dir(report_dir, seeds=range(11, 16)):
    """X1: measure the pre-made report videos in report_dir instead of generating new ones.
    Same measure()/summarise() as the synth pipeline below; only the video source changes, so
    tracking is unaffected. Seeds 11-15, 2000x2000, crf 23, with and without the 0.9 s dropout:
    the set baseline/fullscreen_video.json's report_set already reports on."""
    report_dir = Path(report_dir)
    runs = []
    for seed in seeds:
        seed_run = {"seed": seed, "rows": []}
        for dropout in (False, True):
            name = f"fullscreen-2000x2000-seed{seed}-{DURATION_S:g}s{'-dropout' if dropout else ''}.mp4"
            path = report_dir / name
            truth_path = path.with_suffix(".truth.json")
            truths = [tuple(v) for v in json.loads(truth_path.read_text(encoding="utf-8"))]
            SCENE["seed"] = seed
            sc = scenario(2000, 2000, dropout, DURATION_S)
            rows, timing = measure(path, sc, truths)
            seed_run["rows"].append({"width": 2000, "height": 2000, "dropout": dropout,
                                     "source": name, **summarise(rows, timing)})
        runs.append(seed_run)
    return runs


def processor_name():
    """The marketing name where Windows records it, else what platform reports."""
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                             r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    except Exception:
        return platform.processor()


def cpu_load_pct():
    """Best effort, for the record; None where it cannot be read."""
    try:
        import subprocess
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "(Get-Counter '\\Processor(_Total)\\% Processor Time' -SampleInterval 1 "
                            "-MaxSamples 3).CounterSamples | ForEach-Object { $_.CookedValue }"],
                           capture_output=True, text=True, timeout=30)
        vals = [float(x) for x in r.stdout.split()]
        return round(sum(vals) / len(vals), 1) if vals else None
    except Exception:
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--quick", action="store_true", help="640x480 only, 2 s, smoke test")
    ap.add_argument("--crf", type=int, default=23)
    ap.add_argument("--keep", type=Path, help="keep the generated .mp4 files here")
    ap.add_argument("--reuse", action="store_true", help="with --keep: use a kept file if present")
    ap.add_argument("--repeats", type=int, default=3, help="timed passes per video; the median is reported")
    ap.add_argument("--size", action="append", help="only this WIDTHxHEIGHT; repeatable")
    ap.add_argument("--seed", type=int, default=SCENE["seed"], help="scene seed (report set: 11 to 15)")
    ap.add_argument("--no-roi-smoothing", action="store_true", help="switch off S2")
    # getattr, because the same script also times the detector as it was before TASK-A10,
    # which has none of these switches (the "before" row of the PR's throughput table)
    ap.add_argument("--stats-step", type=int, default=getattr(fs.Detector, "STATS_STEP", 1),
                    help="S1; 1 is off")
    ap.add_argument("--out", type=Path, help="where to write the JSON (default beside this script)")
    ap.add_argument("--report-dir", type=Path,
                    help="X1: measure the pre-made report videos here instead of generating new "
                         "ones (seeds 11-15, 2000x2000, with/without dropout); writes the same "
                         "tracking fields plus raw_centroid_error_px to --out")
    args = ap.parse_args(argv)

    for flag, value in (("ROI_SMOOTHING", not args.no_roi_smoothing),
                        ("STATS_STEP", args.stats_step)):
        if hasattr(fs.Detector, flag):
            setattr(fs.Detector, flag, value)

    if args.report_dir:
        runs = measure_report_dir(args.report_dir)
        record = {
            "note": ("X1: raw centroid error vs known truth on the pre-made report videos "
                     "(seeds 11-15, 2000x2000, crf 23, with/without the 0.9s dropout) that "
                     "baseline/fullscreen_video.json's report_set already measures. Every "
                     "field here except raw_centroid_error_px, the timing fields, and source must equal report_set bit for "
                     "bit; raw_centroid_error_px is the only new field "
                     "(core/fullscreen_video.py:_centroid_stats). Tracking is unchanged."),
            "machine": f"{processor_name()} / {platform.platform()}",
            "decoder": decoder_version(),
            "source_dir": str(args.report_dir),
            "runs": runs,
        }
        out = args.out or Path(__file__).with_name("fullscreen_video_centroid.json")
        out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {out.name}: {sum(len(r['rows']) for r in runs)} videos")
        return

    SCENE["seed"] = args.seed
    sizes = SIZES[:1] if args.quick else SIZES
    if args.size:
        sizes = [tuple(int(v) for v in s.lower().split("x")) for s in args.size]
    duration = 2.0 if args.quick else DURATION_S
    record = {"machine": f"{processor_name()} / {platform.platform()}",
              "cpu_load_before_pct": None if args.quick else cpu_load_pct(),
              "decoder": decoder_version(), "crf": args.crf, "scene": dict(SCENE),
              # None where the detector under test has no such switch
              "detector": {k.lower(): getattr(fs.Detector, k, None)
                           for k in ("ROI_SMOOTHING", "STATS_STEP")},
              "duration_s": duration, "rows": []}
    print(f"machine {record['machine']}; CPU before {record['cpu_load_before_pct']}%; "
          f"x264 crf {args.crf}; {record['decoder']}")
    print(f"{'video':<24}{'e2e FPS':>9}{'det+trk':>9}{'dec ms':>8}{'mean px':>9}{'max px':>9}"
          f"{'loss %':>8}{'absent locked':>15}{'max after':>11}")
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = args.keep or Path(tmp)
        out_dir.mkdir(parents=True, exist_ok=True)
        for w, h in sizes:
            for dropout in (False, True):
                if args.quick and dropout:
                    continue
                sc = scenario(w, h, dropout, duration)
                path = out_dir / (f"fullscreen-{w}x{h}-seed{SCENE['seed']}-{duration:g}s"
                                  f"-crf{args.crf}{'-dropout' if dropout else ''}.mp4")
                truths = make_video(sc, path, args.crf, reuse=args.reuse and bool(args.keep))
                runs = [measure(path, sc, truths) for _ in range(1 if args.quick else args.repeats)]
                rows = runs[0][0]
                # the same file must track the same way every pass, or the timing compares unlike runs
                assert all([r["err"] for r in x] == [r["err"] for r in rows] for x, _ in runs), "not deterministic"
                timing = {k: float(np.median([tm[k] for _, tm in runs])) for k in runs[0][1]}
                s = {"width": w, "height": h, "dropout": dropout, **summarise(rows, timing),
                     "timing_passes": [{k: round(v, 3) for k, v in tm.items()} for _, tm in runs]}
                record["rows"].append(s)
                gone = (f"{s['absent_frames_reported_locked']} of {s['absent_frames']}"
                        if dropout else "-")
                after = f"{s['max_err_2s_after_return_px']}" if dropout else "-"
                print(f"{w}x{h}{' dropout' if dropout else '':<14}{s['end_to_end_fps']:>9.2f}"
                      f"{s['detect_track_fps']:>9.2f}{s['decode_ms_per_frame']:>8.1f}"
                      f"{s['track_mean_px'] or float('nan'):>9.2f}{s['track_max_px'] or float('nan'):>9.2f}"
                      f"{s['loss_pct']:>8.2f}{gone:>15}{after:>11}")
                print(f"{'':<24}first 10 locked frames, px: {s['first_10_locked_err_px']}")
    if not args.quick:
        out = args.out or Path(__file__).with_name("fullscreen_video.json")
        out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {out.name}")


if __name__ == "__main__":
    main()
