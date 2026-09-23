"""
What an .mp4 costs us, measured.

    python core/video_roundtrip.py [--out DIR] [--keep]

Benchmark Performance-2 is 30% of the marks and until now the only evidence behind it
was `ArrayFrameSource`: our own frames, in memory, handed back to our own tracker. That
measured the interface, not the file format. The published figure from that path is

    prerendered handoff, external frame source:  0.36 px mean, 5 of 5 targets met

This script takes the same scenario, the same seed and the same frames, encodes them to
H.264 in an .mp4, decodes them back through `VideoFrameSource`, and re-runs the tracker
open-loop on what comes out. The difference between the two rows is the compression.

WHY THIS NUMBER IS NOT IN baseline/scenario_baseline.json
---------------------------------------------------------
`verify.py` compares the baseline exactly, to the last decimal, and that works because
the simulation is seeded and deterministic. H.264 encoding is not: x264 build options,
ffmpeg version and thread count all move the output bits, and therefore the centroid, in
the last decimals. Pinning this number to an exact comparison would produce a check that
fails on a teammate's machine for a reason that is not a defect. It is measured, printed
and quoted in the report instead, with the encoder version beside it.

The truth used for scoring comes from the simulator and is used ONLY to score this round
trip. `VideoFrameSource.truth()` returns None throughout and the tracker never sees it,
which is exactly the situation at the finale: ISRO holds the truth, we emit centroids.
"""

import argparse
import dataclasses
import math
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core.video_io import (  # noqa: E402
    VideoFrameSource, decoder_available, decoder_version, probe, write_gray_mp4,
)

#: The scenario the published external-source result was measured on. Do not change it
#: without changing what the report says it compares against.
PUBLISHED = dict(name="prerendered handoff", motion="figure8", atmosphere="haze",
                 noise_sigma=10, seed=7)
PUBLISHED_ARRAY_ERR_PX = 0.36


def render(sc):
    gen = fs.SceneFrameSource(sc)
    frames, truths = [], []
    for i in range(int(sc.duration_s * fs.FPS_NOMINAL)):
        t = i * fs.DT
        frames.append(gen.frame(t, 0.0, 0.0))
        truths.append(gen.truth(t))
    return frames, truths


def score(source, truths, n, dt):
    """Run the tracker open-loop over a source and score it against supplied truths.

    The source is never asked for a truth: `source.truth()` returns None on the video
    path by contract. `truths` is the simulator's record, passed in from outside, and it
    exists here only so the round trip can be quantified.
    """
    det, trk = fs.Detector(), fs.Tracker(dt=dt)
    errs, locked, acq, t_compute = [], 0, None, 0.0
    for i in range(n):
        t = i * dt
        img = source.frame(t, 0.0, 0.0)
        t0 = time.perf_counter()
        d = det.detect(img, predict=trk.pos if trk.locked else None)
        trk.step((d[0], d[1]) if d else None, d[2] if d else 0.0)
        t_compute += time.perf_counter() - t0
        if trk.locked:
            if acq is None:
                acq = t
            locked += 1
            gt = truths[min(i, len(truths) - 1)]
            errs.append(math.hypot(trk.pos[0] - gt[0], trk.pos[1] - gt[1]))
    e = np.asarray(errs) if errs else np.asarray([np.nan])
    return {
        "acq_s": acq,
        "mean": float(np.nanmean(e)),
        "rmse": float(np.sqrt(np.nanmean(e * e))),
        "p95": float(np.nanpercentile(e, 95)),
        "max": float(np.nanmax(e)),
        "loss_pct": 100.0 * (1.0 - locked / n),
        "fps": n / t_compute if t_compute else float("inf"),
    }


def row(label, r, extra=""):
    acq = f"{r['acq_s']:.2f}s" if r["acq_s"] is not None else "  none"
    return (f"{label:<26} {acq:>7}  {r['mean']:>8.3f}  {r['rmse']:>8.3f}  "
            f"{r['p95']:>8.3f}  {r['max']:>8.3f}  {r['loss_pct']:>6.2f}  "
            f"{r['fps']:>6.1f}   {extra}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=None,
                    help="directory for the .mp4 files (default: a temporary one)")
    ap.add_argument("--keep", action="store_true",
                    help="keep the encoded files instead of deleting them")
    ap.add_argument("--crf", type=int, nargs="*", default=[18, 23, 28],
                    help="x264 quality settings to measure, lower is better")
    ap.add_argument("--quick", action="store_true",
                    help="smoke test: 2 s of video at the first crf only; the numbers "
                         "are not the published ones")
    args = ap.parse_args(argv)
    if not args.crf:
        ap.error("--crf needs at least one quality setting")

    if not decoder_available():
        print("No video decoder installed, so BP-2 input cannot be measured.")
        print("  pip install av")
        return 1

    sc = fs.Scenario(**PUBLISHED)
    if args.quick:
        sc, args.crf = dataclasses.replace(sc, duration_s=2.0), args.crf[:1]
    frames, truths = render(sc)
    n = len(frames)

    print("Benchmark Performance-2: the same scenario through an actual .mp4")
    print(f"decoder     {decoder_version()}")
    print(f"scenario    {sc.name}: {sc.motion}, {sc.atmosphere}, "
          f"noise sigma {sc.noise_sigma}, seed {sc.seed}, {n} frames")
    print("truth       from the simulator, used ONLY to score this comparison.")
    print("            VideoFrameSource.truth() returns None on every frame below.")
    print()
    head = (f"{'path':<26} {'acq':>7}  {'mean px':>8}  {'rmse px':>8}  "
            f"{'p95 px':>8}  {'max px':>8}  {'loss%':>6}  {'FPS':>6}   notes")
    print(head)
    print("-" * len(head))

    array = score(fs.ArrayFrameSource(frames), truths, n, fs.DT)
    print(row("in-memory arrays", array,
              f"the published path, {PUBLISHED_ARRAY_ERR_PX} px"))

    tmp = None
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
    else:
        tmp = tempfile.TemporaryDirectory()
        out = Path(tmp.name)

    results = {}
    try:
        for crf in args.crf:
            path = out / f"bp2_roundtrip_crf{crf}.mp4"
            write_gray_mp4(path, frames, fps=fs.FPS_NOMINAL, crf=crf)
            size_mb = path.stat().st_size / 1e6
            info = probe(path)
            with VideoFrameSource(path) as src:
                assert src.truth(0.0) is None
                r = score(src, truths, src.n_frames, 1.0 / src.fps)
            results[crf] = (r, size_mb, info)
            print(row(f".mp4 H.264 crf {crf}", r,
                      f"{size_mb:.2f} MB, {info['fps']:.0f} fps read from file"))
    finally:
        if tmp is not None and not args.keep:
            tmp.cleanup()
        elif args.keep:
            print(f"\nfiles kept in {out}")

    print("-" * len(head))
    if args.quick:
        print("\nquick run: 2 s of video, so no conclusion is drawn from these rows")
        return 0
    # The reference row is the best quality actually measured, not a hardcoded 18: --crf
    # takes any list, and labelling a crf 23 result as crf 18 would misreport it.
    ref_crf = min(results)
    r = results[ref_crf][0]
    d = r["mean"] - array["mean"]
    # Computed, not asserted: this sentence used to say the targets were met whatever the
    # rows above showed.
    met = (r["mean"] <= fs.TARGETS["err_mean_px"] and r["acq_s"] is not None
           and r["acq_s"] <= fs.TARGETS["acq_s"] and r["loss_pct"] < fs.TARGETS["loss_pct"])
    print(f"\nAt crf {ref_crf}, the best quality measured here, the file costs "
          f"{d:+.3f} px:\n{array['mean']:.3f} px on arrays against {r['mean']:.3f} px "
          f"through the file. Accuracy, acquisition\nand loss "
          f"{'all still meet their targets' if met else 'DO NOT all meet their targets'}.")

    # The FPS column is throughput on whatever machine this ran on, and it moves with
    # background load. verify.py enforces the 20 FPS floor and CI enforces it on a quiet
    # runner; quoting this column as a pass or a fail here would be quoting the load.
    print(f"\nThroughput above ({array['fps']:.1f} to "
          f"{max(v[0]['fps'] for v in results.values()):.1f} FPS) depends on what else "
          f"this machine was doing.\nThe 20 FPS target is enforced by verify.py and by "
          f"CI on an idle runner, not by this table.")

    bad = [(c, v[0]) for c, v in sorted(results.items()) if v[0]["mean"] > 10.0]
    if bad:
        c, b = bad[0]
        print(f"\nTHE RESULT THAT MATTERS, and it is not a good one. At crf {c} the "
              f"mean error is {b['mean']:.1f} px\nagainst a 10 px target, with a "
              f"{b['max']:.0f} px worst frame. Compression destroys a sub-pixel\n"
              f"Gaussian long before it destroys a picture a human would call fine.")
        print(f"Note the loss figure: {b['loss_pct']:.2f}%, LOWER than crf "
              f"{ref_crf}'s {r['loss_pct']:.2f}%. The tracker does not\n"
              f"report trouble. It holds lock on compression artefacts and reports a "
              f"confident wrong answer,\nwhich is the failure mode to say out loud "
              f"rather than the one to hide.")
        print("\nWe do not control the encoder ISRO uses. This is a dependency on the "
              "supplied file,\nit belongs in the report, and it is the argument for "
              "reporting SNR alongside every centroid.")

    print("\nThe .mp4 rows are what happens at the finale. They replace the array "
          "figure in the report\nrather than sitting beside it: the array number "
          "describes a file format ISRO will not supply.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
