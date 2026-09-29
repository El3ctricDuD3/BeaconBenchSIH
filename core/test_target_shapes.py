"""Self-check for square targets and the two optional motions.

    python core/test_target_shapes.py

The annexure's parameter table says **"Target Shape: User-defined. Remarks: Default
Square"** and **"Motion: ... Optional: Spiral, Sinusoidal, User-defined"**. Neither existed.

The Gaussian remains the shape our own published results use, because a beacon at this
sensor scale is a point source and that is the physically correct model. Square exists
because the table lists it, and these checks are about it being a real square rather than a
box drawn to satisfy a checklist.
"""

import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402


def _square_frame(cx, cy, side, sigma=0.8, w=160, h=120, peak=210.0):
    """A clean frame with one anti-aliased square at an exact sub-pixel position."""
    img = np.full((h, w), 18.0, dtype=np.float32)
    half = side / 2.0
    reach = int(half + 6 * sigma) + 1
    x0, x1 = max(0, int(cx) - reach), min(w, int(cx) + reach + 1)
    y0, y1 = max(0, int(cy) - reach), min(h, int(cy) + reach + 1)
    fx = fs._blurred_edge_profile(x0, x1, cx, half, sigma)
    fy = fs._blurred_edge_profile(y0, y1, cy, half, sigma)
    img[y0:y1, x0:x1] += peak * np.outer(fy, fx)
    return np.clip(img, 0, 255).astype(np.uint8)


def test_the_square_edge_is_anti_aliased_not_snapped():
    """Edge pixels must take intermediate values, or a sub-pixel move cannot be seen."""
    img = _square_frame(80.0, 60.0, 10.0)
    row = img[60, 66:95].astype(int)
    interior = [v for v in row if v > 200]
    background = [v for v in row if v < 25]
    edge = [v for v in row if 25 <= v <= 200]
    assert interior, row
    assert background, row
    assert len(edge) >= 4, f"no soft edge, the square is snapping to pixels: {row}"
    print(f"        edge pixels between background and interior: {sorted(set(edge))}")


def test_a_sub_pixel_move_moves_the_centroid_by_the_same_amount():
    """The property the anti-aliasing exists for, measured rather than asserted."""
    det = fs.Detector(flat_top=True)
    base = det.detect(_square_frame(80.0, 60.0, 10.0))
    assert base is not None
    worst = 0.0
    for shift in (0.1, 0.25, 0.5, 0.75):
        moved = det.detect(_square_frame(80.0 + shift, 60.0, 10.0))
        assert moved is not None, shift
        seen = moved[0] - base[0]
        worst = max(worst, abs(seen - shift))
        assert abs(seen - shift) < 0.05, f"moved {shift} px, centroid saw {seen:.4f} px"
    print(f"        sub-pixel shifts of 0.10 to 0.75 px tracked to within "
          f"{worst:.4f} px")


def test_the_annexure_size_range_works_at_both_ends():
    """5 x 5 and 20 x 20, the ends of the annexure's stated range."""
    for side in (5.0, 20.0):
        img = _square_frame(80.0, 60.0, side)
        lit = (img > (18 + 210 * 0.5)).sum()          # pixels above half intensity
        expected = side * side
        assert abs(lit - expected) < 0.45 * expected, (
            f"{side} px square lit {lit} px above half intensity, expected near "
            f"{expected:.0f}")
        d = fs.Detector(flat_top=True).detect(img)
        assert d is not None and math.hypot(d[0] - 80.0, d[1] - 60.0) < 0.05, (side, d)
        print(f"        {side:.0f} x {side:.0f} px square: {lit} px above half "
              f"intensity, centroid within 0.05 px")


def test_a_flat_topped_target_needs_the_plateau_aware_peak_and_here_is_why():
    """The bug this found, kept as a test so the fix cannot be quietly reverted.

    `argmax` returns the FIRST maximum. A Gaussian has exactly one, at the centre. A
    uniform square has a plateau of them, and the first is a corner, so the fixed +/-9 px
    centroid window sits off-centre over the target and truncates it asymmetrically. The
    bias is toward the top-left and it grows with the target, because a bigger plateau puts
    `argmax` further from the middle.

    At 20 x 20 px, the top of the annexure's own size range, it is -2.29 px in both axes.
    That still passes the 10 px target, which is exactly why it would have survived to the
    finale unnoticed.
    """
    img = _square_frame(80.0, 60.0, 20.0)
    naive = fs.Detector().detect(img)
    fixed = fs.Detector(flat_top=True).detect(img)
    assert naive is not None and fixed is not None
    bias = math.hypot(naive[0] - 80.0, naive[1] - 60.0)
    good = math.hypot(fixed[0] - 80.0, fixed[1] - 60.0)
    assert bias > 2.0, (
        f"the plateau bias is {bias:.3f} px, not the 3.24 px measured when this was "
        f"found. If the detector improved, re-measure and rewrite this docstring.")
    assert good < 0.05, good
    print(f"        20 px square: {bias:.3f} px off with a point-source peak, "
          f"{good:.4f} px with the plateau-aware one")

    # and it is genuinely shape-specific: a Gaussian is unaffected either way
    sc = fs.Scenario("g", noise_sigma=0.0)
    gimg = fs.SceneFrameSource(sc).frame(0.0, 0.0, 0.0)
    a, b = fs.Detector().detect(gimg), fs.Detector(flat_top=True).detect(gimg)
    assert math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-9, (a, b)


def test_a_square_scenario_runs_and_the_gaussian_default_is_untouched():
    assert fs.Scenario("x").target_shape == "gaussian", "the default shape changed"
    sc = fs.Scenario("square run", target_shape="square", motion="circular",
                     noise_sigma=6.0, duration_s=5.0, induce_loss_at_s=2.5)
    r = fs.run(sc)
    assert r["acq_s"] is not None and r["err_mean_px"] < 10.0, r
    print(f"        square target end to end: acq {r['acq_s']:.2f}s, "
          f"err {r['err_mean_px']:.3f} px, loss {r['loss_pct']:.2f}%")


def test_the_two_optional_motions_stay_inside_the_same_bounds():
    """Comparable with the mandatory four, or the numbers beside them mean nothing."""
    ref = max(abs(v) for t in range(600)
              for v in fs.beacon_truth(t * fs.DT, "circular", None))
    for motion in (m for m in fs.OPTIONAL_MOTIONS if m != "user-defined"):  # a path, not a curve
        pts = [fs.beacon_truth(i * fs.DT, motion, None) for i in range(600)]
        ax = max(abs(p[0]) for p in pts)
        ay = max(abs(p[1]) for p in pts)
        assert ax <= 1.6 and ay <= 1.1, f"{motion} leaves the random walk's bounds: {ax}, {ay}"
        # and it actually moves, rather than being a straight line with a new name
        span = max(p[0] for p in pts) - min(p[0] for p in pts)
        assert span > 1.0, f"{motion} barely moves in azimuth: {span:.2f} deg"
        print(f"        {motion}: azimuth to {ax:.2f} deg, elevation to {ay:.2f} deg, "
              f"circular reaches {ref:.2f}")


def test_the_optional_motions_are_kept_separate_from_the_mandatory_four():
    """The annexure distinguishes them, so the code should not quietly merge them."""
    assert fs.MOTIONS == ("straight", "circular", "figure8", "random")
    # TASK-A29 (#98) added USER_MOTIONS ("path"), deliberately apart from OPTIONAL_MOTIONS: the three groups are disjoint
    # and together are ALL_MOTIONS
    assert set(fs.ALL_MOTIONS) == set(fs.MOTIONS) | set(fs.OPTIONAL_MOTIONS) | set(fs.USER_MOTIONS)
    assert not set(fs.MOTIONS) & set(fs.OPTIONAL_MOTIONS)
    assert not (set(fs.MOTIONS) | set(fs.OPTIONAL_MOTIONS)) & set(fs.USER_MOTIONS)


def test_an_unknown_motion_still_names_every_one_that_exists():
    try:
        fs.beacon_truth(0.0, "zigzag", None)
    except ValueError as exc:
        for m in fs.ALL_MOTIONS:
            assert m in str(exc), f"{m} missing from: {exc}"
        return
    raise AssertionError("an unknown motion was accepted")


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
