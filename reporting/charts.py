"""Charts for the automatic performance log, TASK-C12: three PNGs per traced run.

    error_vs_time_<run>.png   tracking error on locked frames against time, ISRO's 10 px
                              target as a dashed line, lock and loss shaded
    trajectory_<run>.png      the beacon (truth) against the track on the annexure's screen
    targets_<run>.png         ISRO's five targets, measured against required

Pillow only: verify.py allows NumPy, Pillow, av and tkinter at run time, and matplotlib is none
of them. Nothing is computed here that the log does not already hold: every point is a row of the
run's per-frame CSV, and every bar a value of its performance_log.json record.
`performance_log.write_charts()` is the caller; it decides which runs get charts.
"""

import math

from PIL import Image, ImageDraw, ImageFont

SIZE = (1280, 720)
BOX = (110, 120, 1240, 640)            # plot area: left, top, right, bottom
WHITE, INK, GREY, GRID = (255, 255, 255), (30, 30, 30), (110, 110, 110), (222, 222, 222)
BLUE = (31, 100, 180)
TARGET_RED = (200, 30, 30)             # the target line and a missed target, nothing else
PASS_GREEN = (40, 140, 80)
LOCKED_BAND, LOST_BAND = (226, 243, 229), (250, 226, 226)


def _font(size):
    # Pillow 10.1 and later ship a scalable default font; packaging pins 12.3.0
    return ImageFont.load_default(size=size)


def _nice(v):
    """The smallest of 1, 2, 2.5 or 5 times a power of ten that is at least v."""
    p = 10.0 ** math.floor(math.log10(v))
    return next(m * p for m in (1, 2, 2.5, 5, 10) if m * p >= v * (1 - 1e-12))


def _ticks(lo, hi, n):
    """Round values from lo to hi, about n steps apart."""
    step = _nice((hi - lo) / n)
    v = math.ceil(lo / step - 1e-9) * step
    while v <= hi + 1e-9:
        yield round(v, 9)
        v += step


def _heading(d, title, subtitle):
    d.text((BOX[0], 28), title, font=_font(26), fill=INK)
    d.text((BOX[0], 66), subtitle, font=_font(17), fill=GREY)


def _polylines(d, points, fill):
    """Join consecutive points, breaking the line at every None."""
    seg = []
    for p in list(points) + [None]:
        if p is not None:
            seg.append(p)
            continue
        if len(seg) > 1:
            d.line(seg, fill=fill, width=2)
        elif seg:
            d.ellipse([seg[0][0] - 2, seg[0][1] - 2, seg[0][0] + 2, seg[0][1] + 2], fill=fill)
        seg = []


def error_ymax(errors, target):
    """The error axis runs from 0 to a round number at least twice the target and at least the
    largest error, so the target line sits at a readable height and no point is clipped."""
    return _nice(max([2.0 * target] + list(errors)))


def _finite(v):
    """True for a real number; None, NaN and infinity are gaps in a chart, not points."""
    return v is not None and math.isfinite(v)


def _finite_point(p):
    return p is not None and all(math.isfinite(v) for v in p)


def error_vs_time(scenario, rows, target, path):
    """Tracking error on locked frames against time, the target dashed, lock and loss shaded.

    `rows` are the run's per-frame rows as `trace()` records them. A frame's band is green when
    the tracker holds lock and red when it does not: the search before the first lock, the forced
    dropout and any loss. The log's target loss counts only the frames after the first lock where
    the beacon is visible, so it can be smaller than the red share the subtitle prints.
    """
    L, T, R, B = BOX
    dt = rows[1]["time_s"] - rows[0]["time_s"] if len(rows) > 1 else 1.0 / 30.0
    t_end = rows[-1]["time_s"] + dt
    errors = [r["error_px"] for r in rows if _finite(r["error_px"])]
    ymax = error_ymax(errors, target)

    def fx(t):
        return L + (R - L) * t / t_end

    def fy(v):
        return B - (B - T) * v / ymax

    img = Image.new("RGB", SIZE, WHITE)
    d = ImageDraw.Draw(img)
    start = 0
    for i in range(1, len(rows) + 1):
        if i == len(rows) or rows[i]["locked"] != rows[start]["locked"]:
            d.rectangle([fx(rows[start]["time_s"]), T, fx(rows[i - 1]["time_s"] + dt), B],
                        fill=LOCKED_BAND if rows[start]["locked"] else LOST_BAND)
            start = i
    small = _font(16)
    for v in _ticks(0.0, ymax, 5):
        d.line([(L, fy(v)), (R, fy(v))], fill=GRID)
        d.text((L - 10, fy(v)), f"{v:g}", font=small, fill=INK, anchor="rm")
    for v in _ticks(0.0, t_end, 10):
        d.text((fx(v), B + 10), f"{v:g}", font=small, fill=INK, anchor="mt")
    d.rectangle(BOX, outline=INK)
    d.text(((L + R) / 2, B + 40), "time, s", font=small, fill=INK, anchor="mt")
    d.text((L, T - 8), "error, px", font=small, fill=INK, anchor="lb")

    _polylines(d, [(fx(r["time_s"]), fy(r["error_px"])) if _finite(r["error_px"]) else None
                   for r in rows], BLUE)
    x, y = L, fy(target)
    while x < R:                              # dashed, drawn last so the curve cannot hide it
        d.line([(x, y), (min(x + 12, R), y)], fill=TARGET_RED, width=3)
        x += 18
    label = f"{target:g} px target"
    x0, y0, x1, y1 = d.textbbox((R - 6, y - 6), label, font=small, anchor="rb")
    d.rectangle([x0 - 4, y0 - 2, x1 + 4, y1 + 2], fill=WHITE)
    d.text((R - 6, y - 6), label, font=small, fill=TARGET_RED, anchor="rb")

    locked = sum(1 for r in rows if r["locked"])
    # the mean and maximum cover the frames that have a finite error, which is every locked frame unless
    # a frame has none, and then the subtitle says how many
    frames = f"{locked} locked frames" if len(errors) == locked else f"{len(errors)} of {locked} locked frames"
    stats = (f"mean {sum(errors) / len(errors):.2f} px, max {max(errors):.2f} px over {frames}"
             if errors else "no locked frame had a ground truth")
    _heading(d, f"{scenario}: tracking error over time",
             f"{stats}; not locked on {100.0 * (1 - locked / len(rows)):.2f}% of {len(rows)} "
             "frames (red band), locked on the rest (green)")
    img.save(path)
    return ymax


def trajectory(scenario, points, screen_px, path):
    """The beacon (truth) against the track, both on the annexure's screen, in screen pixels.

    `points` is one (truth_xy, track_xy) pair per frame, either one None, already on the screen:
    the caller maps camera pixels through the pan and tilt each frame was drawn at. The view is
    square and fitted to the path with a margin, so a small circle is not lost on a 2000 px screen.
    """
    truth = [p[0] for p in points if _finite_point(p[0])]
    track = [p[1] for p in points if _finite_point(p[1])]
    xs = [p[0] for p in truth + track] or [0.0]           # nothing to draw still gives an axis
    ys = [p[1] for p in truth + track] or [0.0]
    side = max(max(xs) - min(xs), max(ys) - min(ys), 40.0) * 1.12
    x0 = (max(xs) + min(xs) - side) / 2.0
    y0 = (max(ys) + min(ys) - side) / 2.0
    L, T, n = BOX[0], BOX[1], BOX[3] - BOX[1]            # a square plot, n x n pixels

    def f(p):
        return (L + n * (p[0] - x0) / side, T + n * (p[1] - y0) / side)

    img = Image.new("RGB", SIZE, WHITE)
    d = ImageDraw.Draw(img)
    small = _font(16)
    for v in _ticks(x0, x0 + side, 5):
        px = f((v, 0.0))[0]
        d.line([(px, T), (px, T + n)], fill=GRID)
        d.text((px, T + n + 10), f"{v:g}", font=small, fill=INK, anchor="mt")
    for v in _ticks(y0, y0 + side, 5):
        py = f((0.0, v))[1]
        d.line([(L, py), (L + n, py)], fill=GRID)
        d.text((L - 10, py), f"{v:g}", font=small, fill=INK, anchor="rm")
    # the screen's edge, where the view reaches it
    (ex0, ey0), (ex1, ey1) = f((0.0, 0.0)), f((float(screen_px[0]), float(screen_px[1])))
    edge = [max(ex0, L), max(ey0, T), min(ex1, L + n), min(ey1, T + n)]
    edge_in_view = (edge[0] < edge[2] and edge[1] < edge[3]
                    and (ex0 > L or ey0 > T or ex1 < L + n or ey1 < T + n))
    if edge_in_view:
        d.rectangle(edge, outline=GREY, width=2)
    _polylines(d, [f(p[0]) if _finite_point(p[0]) else None for p in points], GREY)
    _polylines(d, [f(p[1]) if _finite_point(p[1]) else None for p in points], BLUE)
    d.rectangle([L, T, L + n, T + n], outline=INK)
    if truth:
        sx, sy = f(truth[0])
        d.ellipse([sx - 7, sy - 7, sx + 7, sy + 7], outline=INK, width=3)
    if track:
        tx, ty = f(track[0])
        d.rectangle([tx - 6, ty - 6, tx + 6, ty + 6], outline=BLUE, width=3)
    d.text((L + n / 2, T + n + 40), "screen x, px", font=small, fill=INK, anchor="mt")
    d.text((L, T - 8), "screen y, px", font=small, fill=INK, anchor="lb")

    kx, ky = L + n + 60, T + 20
    for colour, text in ((GREY, "beacon, ground truth"), (BLUE, "track, locked frames")):
        d.line([(kx, ky), (kx + 40, ky)], fill=colour, width=4)
        d.text((kx + 52, ky), text, font=small, fill=INK, anchor="lm")
        ky += 34
    d.ellipse([kx + 13, ky - 7, kx + 27, ky + 7], outline=INK, width=3)
    d.text((kx + 52, ky), "where the beacon started", font=small, fill=INK, anchor="lm")
    ky += 34
    d.rectangle([kx + 14, ky - 6, kx + 26, ky + 6], outline=BLUE, width=3)
    d.text((kx + 52, ky), "first locked frame", font=small, fill=INK, anchor="lm")
    if edge_in_view:
        ky += 34
        d.line([(kx, ky), (kx + 40, ky)], fill=GREY, width=2)
        d.text((kx + 52, ky), f"edge of the {screen_px[0]} x {screen_px[1]} px screen",
               font=small, fill=INK, anchor="lm")
    ky += 60
    for line in ("Camera pixels are mapped to the screen", "through the pan and tilt each frame",
                 "was drawn at. Camera jitter and", "platform motion, which pan and tilt",
                 "do not measure, stay in both curves."):
        d.text((kx, ky), line, font=small, fill=GREY, anchor="lm")
        ky += 24
    _heading(d, f"{scenario}: beacon and track on the screen",
             f"{len(truth)} frames with a ground truth, {len(track)} locked; the view is "
             f"{side:.0f} px square")
    img.save(path)


def targets(scenario, items, path):
    """ISRO's five targets as bars on one scale: measured over required, the requirement a line.

    `items` are (target, measured, required, measured_text, required_text, met), one per target in
    the log's order. `measured` is None where the log prints words instead ("never acquired",
    "no dropout", "unavailable"), and then no bar is drawn.
    """
    img = Image.new("RGB", SIZE, WHITE)
    d = ImageDraw.Draw(img)
    big, small = _font(20), _font(17)
    bar_l, half, top, pitch = 330, 280, 150, 96       # the requirement sits at bar_l + half
    for i, (name, measured, required, m_text, r_text, met) in enumerate(items):
        y = top + i * pitch
        d.text((BOX[0] - 60, y + 22), name, font=big, fill=INK, anchor="lm")
        d.rectangle([bar_l, y, bar_l + 2 * half, y + 44], fill=(244, 244, 244))
        if measured is not None and math.isfinite(measured):
            ratio = measured / required
            d.rectangle([bar_l, y + 6, bar_l + min(ratio, 2.0) * half, y + 38],
                        fill=PASS_GREEN if met else TARGET_RED)
            if ratio > 2.0:
                d.text((bar_l + 2 * half - 8, y + 22), f"{ratio:.1f} x", font=small,
                       fill=WHITE, anchor="rm")
        d.text((bar_l + 2 * half + 24, y + 12), f"{m_text}  (required {r_text})", font=small,
               fill=INK, anchor="lm")
        d.text((bar_l + 2 * half + 24, y + 36), "met" if met else "not met", font=small,
               fill=PASS_GREEN if met else TARGET_RED, anchor="lm")
    bottom = top + (len(items) - 1) * pitch + 44
    d.line([(bar_l + half, top - 14), (bar_l + half, bottom + 14)], fill=INK, width=3)
    d.text((bar_l + half, top - 18), "required", font=small, fill=INK, anchor="mb")
    d.text((bar_l, bottom + 20), "0", font=small, fill=INK, anchor="mt")
    d.text((bar_l + 2 * half, bottom + 20), "2 x required", font=small, fill=INK, anchor="mt")
    met = sum(1 for item in items if item[5])
    _heading(d, f"{scenario}: {met} of {len(items)} ISRO targets met",
             "bar: measured over required; throughput must pass the line, the other four stay "
             "short of it. Throughput moves with the machine's load.")
    img.save(path)
