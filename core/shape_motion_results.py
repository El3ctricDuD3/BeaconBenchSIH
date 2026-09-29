"""
What the annexure's default target shape costs, and how the two optional motions do.

    python -m core.shape_motion_results

TASK-A7. Three things the parameter table asks for and we did not have:

    Target Shape   "User-defined. Remarks: Default Square"
    Target Size    "5-20 x 5-20 pixels (user-defined). Default 10 x 10"
    Motion         "... Optional: Spiral, Sinusoidal, User-defined"

**The Gaussian stays the shape our published results use.** A beacon at this sensor scale
is a point source, one pixel is 109 microradians, and the report argues that properly. The
square exists because the table lists it and an evaluator may ask for it. Both are measured
here so that asking is answered with a number rather than a demonstration.

A square of side s integrates to s^2 times its amplitude; a Gaussian integrates to
2*pi*sigma^2 times its peak. At equal peak our 10 px square therefore carries 1.48x the
Gaussian's total signal, measured below, and an accuracy difference measured that way
would be partly a signal-level difference rather than a shape one. So the eleven are run
three ways: Gaussian, square at equal peak, and square carrying the same integrated
signal. The flux-matched column is the one that is about shape.
"""

import dataclasses
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402


def _row(name, r):
    acq = f"{r['acq_s']:.2f}" if r["acq_s"] is not None else " none"
    reacq = f"{r['reacq_s']:.2f}" if r["reacq_s"] is not None else "   -"
    # TASK-A24: the loss verdict() scores, on visible frames, beside the strict one
    lv = r["loss_visible_pct"]
    lv = f"{lv:.2f}" if lv is not None else "   -"
    met, of = fs.verdict(r)
    return (f"{name:<34} {acq:>5}  {r['err_mean_px']:>8.2f}  {r['err_p95_px']:>8.2f}  "
            f"{r['err_max_px']:>9.2f}  {r['loss_pct']:>6.2f}  {lv:>6}  {reacq:>5}  "
            f"{r['sat_pct']:>5.1f}   [{met}/{of}]")


def _head(title):
    print(f"\n{title}")
    h = (f"{'scenario':<34} {'acq':>5}  {'mean px':>8}  {'p95 px':>8}  {'max px':>9}  "
         f"{'loss%':>6}  {'vis%':>6}  {'reacq':>5}  {'sat%':>5}   targets")
    print(h)
    print("-" * len(h))
    return len(h)


def signal_carried():
    """How much light each shape actually carries, before comparing their accuracy."""
    print("\nWhat each shape carries, 10 px target, clear air, no noise")
    total = {}
    for kw, label in ((dict(target_shape="gaussian"), "gaussian"),
                      (dict(target_shape="square"), "square, equal peak"),
                      (dict(target_shape="square", target_flux_match=True),
                       "square, flux matched")):
        sc = fs.Scenario("x", noise_sigma=0.0, atmosphere="clear", spot_px=10.0, **kw)
        img = fs.SceneFrameSource(sc).frame(0.0, 0.0, 0.0).astype(float) - 18.0
        total[label] = float(img.sum())
        print(f"  {label:<22} total signal {img.sum():9.0f}   peak {img.max():6.1f}")
    ratio = total["square, equal peak"] / total["gaussian"]
    matched = total["square, flux matched"] / total["gaussian"]
    print(f"  At equal peak the square carries {ratio:.2f}x the signal, so an accuracy")
    print("  difference measured that way is partly signal and not shape. Flux matching")
    print(f"  brings it to {matched:.3f}x. Both are reported below; the flux-matched")
    print("  column is the one that is about shape.")


def squares_beside_gaussians(scs):
    """The eleven, three ways: as published, square at equal peak, square at equal flux."""
    width = _head(f"The {len(scs)} scenario{'s' if len(scs) != 1 else ''} with a square "
                  f"target, beside the Gaussian we publish")
    rows, collapses = [], []
    for sc in scs:
        g = fs.run(sc)
        sq = fs.run(fs.Scenario(**{**sc.__dict__, "target_shape": "square"}))
        fx = fs.run(fs.Scenario(**{**sc.__dict__, "target_shape": "square",
                                   "target_flux_match": True}))
        d = fx["err_mean_px"] - g["err_mean_px"]
        rows.append((sc.name, g, fx, d))
        print(_row(sc.name + "  gaussian", g))
        print(_row(f"{'':<12}square, equal peak", sq))
        print(_row(f"{'':<12}square, flux matched  ({d:+.2f} px)", fx))
        # A mean error is computed over locked frames only, so a run that loses the target
        # reports a small mean over the few frames it kept. Comparing means across two
        # runs with different loss is comparing two different samples, whichever of the
        # two lost more, so the test is on the absolute difference.
        if abs(fx["loss_pct"] - g["loss_pct"]) > 1.0:
            collapses.append((sc.name, g, fx))
    print("-" * width)

    g_met = sum(fs.verdict(g)[0] == 5 for _, g, _, _ in rows)
    s_met = sum(fs.verdict(fx)[0] == 5 for _, _, fx, _ in rows)
    print(f"all five targets met: {g_met} of {len(rows)} with a Gaussian, {s_met} of "
          f"{len(rows)} with a flux-matched square.")

    comparable = [r for r in rows if r[0] not in {c[0] for c in collapses}]
    better = sum(1 for _, g, sq, d in comparable if d < -0.005)
    worse = sum(1 for _, g, sq, d in comparable if d > 0.005)
    print(f"Mean error over the {len(comparable)} scenarios where both shapes held the "
          f"target to within")
    print(f"1 percentage point of the same loss: square better on {better}, "
          f"worse on {worse}.")
    print("These are the FLUX-MATCHED squares, so the difference is about shape and")
    print("not about one of them carrying more light than the other.")

    if collapses:
        print("")
        print(f"READ THESE {len(collapses)} BEFORE QUOTING ANY OF THE ABOVE.")
        for name, g, sq in collapses:
            print("")
            print(f"  {name}")
            print(f"    gaussian  mean {g['err_mean_px']:8.2f} px   "
                  f"loss {g['loss_pct']:6.2f}%   saturation {g['sat_pct']:5.1f}%")
            print(f"    square    mean {sq['err_mean_px']:8.2f} px   "
                  f"loss {sq['loss_pct']:6.2f}%   saturation {sq['sat_pct']:5.1f}%")
        print("")
        print("  A row is listed here when the two runs differ by more than one point of")
        print("  loss in EITHER direction: their mean errors then average different sets")
        print("  of frames and are not comparable, whichever shape lost more.")
        # Computed, not written down, so this paragraph cannot go stale the way it did
        # once already when the flux-matched column replaced the equal-peak one.
        flattering = [(n, g, sq) for n, g, sq in collapses
                      if sq["err_mean_px"] < g["err_mean_px"]
                      and sq["loss_pct"] > g["loss_pct"]]
        for name, g, sq in flattering:
            print("")
            print(f"  On {name} the square's mean error is LOWER, "
                  f"{sq['err_mean_px']:.2f} px against {g['err_mean_px']:.2f} px,")
            print(f"  and that is not an improvement. It held the target for "
                  f"{100 - sq['loss_pct']:.2f}% of the run")
            print(f"  against the Gaussian's {100 - g['loss_pct']:.2f}%, so the lower "
                  f"mean is an average over a")
            print("  smaller and easier set of frames. A smaller number over a smaller")
            print("  sample is not a better result.")
        print("")
        # Measured above, not typed: this line said 420.07 px until TASK-A11 moved it.
        worst = next((g for n, g, _, _ in rows if "WORST CASE" in n), None)
        print("  Every published figure stays Gaussian"
              + (f", including the compound worst\n  case at {worst['err_mean_px']:.2f} px."
                 if worst else "."))


def the_optional_motions(duration_s=20.0):
    width = _head("Spiral and sinusoidal, the annexure's optional extras")
    for motion in (m for m in fs.OPTIONAL_MOTIONS if m != "user-defined"):  # it needs a CSV
        for shape in ("gaussian", "square"):
            sc = fs.Scenario(f"{motion}, clear", motion=motion, target_shape=shape,
                             duration_s=duration_s)
            print(_row(f"{motion}, {shape}", fs.run(sc)))
    print("-" * width)
    print("Both stay inside the angular bounds the mandatory four use, so these numbers\n"
          "sit beside the published grid rather than in a category of their own.")


def the_square_is_really_a_square():
    """Evidence that the size range works and the edges are anti-aliased, as numbers.

    A picture would show a square. Numbers show the edge pixels taking intermediate
    values, which is the property that lets a sub-pixel position move the centroid, and a
    picture cannot show that at all.
    """
    from core.test_target_shapes import _square_frame

    print("\nA rendered square at both ends of the annexure's 5 to 20 px range")
    print("Each block is the row through the target centre. Background is 18.")
    for side in (5.0, 20.0):
        img = _square_frame(80.3, 60.0, side)
        row = img[60, 80 - 14:80 + 15].astype(int)
        print(f"\n  {side:.0f} x {side:.0f} px, centred at x = 80.3")
        print("   " + " ".join(f"{v:3d}" for v in row))
        edge = sorted({int(v) for v in row if 25 <= v <= 200})
        print(f"   edge pixels at intermediate values: {edge}")
        d = fs.Detector(flat_top=True).detect(img)
        print(f"   centroid {d[0]:.4f}, truth 80.3000, error {abs(d[0] - 80.3):.4f} px")


def main(quick=False):
    # --quick: one of the eleven and 2 s runs. Proves the script runs; the numbers mean
    # nothing.
    scs, dur = fs.scenarios(), 20.0
    if quick:
        scs, dur = [dataclasses.replace(s, duration_s=2.0) for s in scs[:1]], 2.0
    print("PS 26169, TASK-A7: target shape and the optional motions")
    print(f"geometry {fs.W}x{fs.H} over {fs.FOV_X_DEG} deg, {fs.DEG_PER_PX:.5f} deg/px")
    the_square_is_really_a_square()
    signal_carried()
    the_optional_motions(dur)
    squares_beside_gaussians(scs)
    print("\nThe Gaussian remains ours. The square is measured, not adopted.")
    return 0


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--quick", action="store_true",
                    help="smoke test: one scenario, 2 s runs; the numbers mean nothing")
    sys.exit(main(quick=ap.parse_args().quick))
