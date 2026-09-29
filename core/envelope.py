"""TASK-A21: operating-envelope heatmaps, pass/fail against ISRO's targets across disturbance
strengths.

    python envelope.py                                        # every cell on tuning seeds (1,020 runs); prints, writes nothing
    python envelope.py --quick                                # one tiny cell, one seed; writes nothing
    python envelope.py --plane P1 --seeds tune --workers 4     # one plane on tuning seeds, prints
    python envelope.py --time-cells P1:0,P1:35 --seeds report --workers 4   # loaded-machine timing
    python envelope.py --seeds report --write --n 24 --workers 8   # the held-out run, Tuesday's go

Pre-registered in tasks/TASK-A21.md before any held-out run. Three two-parameter planes:

  P1  noise sigma x jitter px/frame, clear air              6 x 6 = 36 cells
  P2  atmosphere x linear platform speed px/frame            5 x 6 = 30 cells
  P3  salt and pepper % x spot size px                       6 x 6 = 36 cells

Every cell runs N seeds (motion cycling straight/circular/figure8/random across them) through
core/scorecard.py's measure(), which reads TASK-A24's loss_visible_pct / reacq_from_reappearance_s
from the core result when present, else computes them from performance_log.trace() rows, and
counts every disagreement. Every other Scenario field (target starts in view, 20 s, blackout at
10 s, 5 deg/s) is core/fsoc_spike.py's own default, left untouched. Per cell: the fraction of N
runs meeting all four machine-independent targets, and each target's own pass rate. Rendered as
PNG heatmaps, NumPy and Pillow only, no matplotlib, annexure maxima marked with a blue border,
into baseline/figures/.

N = 24 or 16 is decided from a timing taken Tuesday on a quiet machine (--time-cells), never from
tonight's on this loaded, shared one: --write refuses to run without an explicit --n.
"""

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core.scorecard import TARGETS, frac, git_info, machine, measure, run_all  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

MOTIONS = ("straight", "circular", "figure8", "random")
SEEDS = {"tune": tuple(range(10)), "report": tuple(range(6000, 6024))}
OUT_JSON = ROOT / "baseline" / "envelope.json"
FIGDIR = ROOT / "baseline" / "figures"

# axis values, the base Scenario kwargs held fixed, and the annexure's own maximum on each axis
# that is stated as a maximum (an axis that IS the annexure's full range, like spot size, has none)
PLANES = {
    "P1": {
        "title": "P1: noise sigma x jitter (clear air)",
        "x_key": "noise_sigma", "x_vals": [4, 8, 12, 16, 20, 24], "x_label": "noise sigma",
        "x_fmt": lambda v: f"{v:g}",
        "y_key": "jitter_px", "y_vals": [0, 5, 10, 15, 20, 25], "y_label": "jitter px/frame",
        "y_fmt": lambda v: f"{v:g}",
        "base": {}, "annexure_max": {"noise_sigma": 20, "jitter_px": 20},
    },
    "P2": {
        "title": "P2: atmosphere x linear platform speed",
        "x_key": "atmosphere", "x_vals": ["clear", "haze", "rain", "fog", "lowlight"],
        "x_label": "atmosphere", "x_fmt": lambda v: f"{v} ({fs.ATMOSPHERE[v][0]:.2f})",
        "y_key": "platform_px", "y_vals": [0, 5, 10, 15, 20, 25], "y_label": "platform px/frame",
        "y_fmt": lambda v: f"{v:g}",
        "base": {"noise_sigma": 8}, "annexure_max": {"platform_px": 20},
    },
    "P3": {
        "title": "P3: salt and pepper x spot size",
        "x_key": "salt_pepper", "x_vals": [0, 0.025, 0.05, 0.075, 0.10, 0.125],
        "x_label": "salt and pepper", "x_fmt": lambda v: f"{100 * v:g}%",
        "y_key": "spot_px", "y_vals": [5, 8, 11, 14, 17, 20], "y_label": "spot px",
        "y_fmt": lambda v: f"{v:g}",
        "base": {"noise_sigma": 8}, "annexure_max": {"salt_pepper": 0.10},
    },
}
TOTAL_CELLS = sum(len(p["x_vals"]) * len(p["y_vals"]) for p in PLANES.values())
QUICK = {"duration_s": 3.0, "induce_loss_at_s": 1.5}


def cell_coords(plane, idx):
    """Flat index (as --time-cells P1:0 .. P1:35 names cells) to (xi, yi), x fastest."""
    nx = len(PLANES[plane]["x_vals"])
    return idx % nx, idx // nx


def cell_scenarios(plane, xi, yi, seeds, quick=False):
    p = PLANES[plane]
    kw = {**p["base"], p["x_key"]: p["x_vals"][xi], p["y_key"]: p["y_vals"][yi]}
    if quick:
        kw.update(QUICK)
    return [fs.Scenario(f"{plane} x{xi} y{yi} seed{s}", motion=MOTIONS[i % len(MOTIONS)], seed=s,
                        **kw) for i, s in enumerate(seeds)]


def cell_summary(ms):
    n = len(ms)
    s = {"n": n, "all_four": frac(sum(all(m["meets"].values()) for m in ms), n)}
    s.update({t: frac(sum(m["meets"][t] for m in ms), n) for t in TARGETS})
    s["disagree"] = sum(len(m["disagree"]) for m in ms)
    return s


def _font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:   # Pillow before the `size` kwarg on load_default (9.2)
        return ImageFont.load_default()


def _color(rate):
    if rate is None:
        return (130, 130, 130)
    lo, mid, hi = (196, 46, 46), (224, 168, 24), (32, 140, 72)
    a, b, t = (lo, mid, rate / 0.5) if rate <= 0.5 else (mid, hi, (rate - 0.5) / 0.5)
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


CELL_PX, MARGIN_L, MARGIN_T, MARGIN_R, MARGIN_B = 92, 190, 66, 30, 58


def render_heatmap(plane, grid, loaded_note, out_path):
    """A pass/fail-rate heatmap for one plane: NumPy/Pillow only, no matplotlib."""
    xs, ys = plane["x_vals"], plane["y_vals"]
    nx, ny = len(xs), len(ys)
    w, h = MARGIN_L + nx * CELL_PX + MARGIN_R, MARGIN_T + ny * CELL_PX + MARGIN_B
    img = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(img)
    f_title, f_axis, f_cell = _font(22), _font(15), _font(19)
    d.text((18, 14), plane["title"], fill=(15, 15, 15), font=f_title)
    amax = plane["annexure_max"]
    for yi in range(ny):
        row_top = MARGIN_T + yi * CELL_PX          # largest y value drawn at the top
        y_val = ys[ny - 1 - yi]
        for xi in range(nx):
            col_left = MARGIN_L + xi * CELL_PX
            cell = grid[ny - 1 - yi][xi]
            rate = cell["all_four"]["rate"]
            d.rectangle([col_left, row_top, col_left + CELL_PX, row_top + CELL_PX],
                       fill=_color(rate), outline=(255, 255, 255), width=2)
            txt = "-" if rate is None else f"{100 * rate:.0f}"
            tb = d.textbbox((0, 0), txt, font=f_cell)
            d.text((col_left + (CELL_PX - (tb[2] - tb[0])) / 2,
                    row_top + (CELL_PX - (tb[3] - tb[1])) / 2 - tb[1]), txt,
                   fill=(255, 255, 255), font=f_cell)
        d.text((14, row_top + CELL_PX / 2 - 8), plane["y_fmt"](y_val), fill=(15, 15, 15),
               font=f_axis)
    for xi in range(nx):
        col_left = MARGIN_L + xi * CELL_PX
        d.text((col_left + 6, MARGIN_T + ny * CELL_PX + 8), plane["x_fmt"](xs[xi]),
               fill=(15, 15, 15), font=f_axis)
    if plane["x_key"] in amax and amax[plane["x_key"]] in xs:
        cx = MARGIN_L + xs.index(amax[plane["x_key"]]) * CELL_PX
        d.rectangle([cx, MARGIN_T, cx + CELL_PX, MARGIN_T + ny * CELL_PX],
                   outline=(20, 70, 210), width=4)
    if plane["y_key"] in amax and amax[plane["y_key"]] in ys:
        ry = MARGIN_T + (ny - 1 - ys.index(amax[plane["y_key"]])) * CELL_PX
        d.rectangle([MARGIN_L, ry, MARGIN_L + nx * CELL_PX, ry + CELL_PX],
                   outline=(20, 70, 210), width=4)
    d.text((18, h - 22), f"cell = % of N runs meeting all 4 ISRO targets; blue border = annexure "
           f"maximum{loaded_note}", fill=(95, 95, 95), font=f_axis)
    img.save(out_path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--seeds", choices=SEEDS, default="tune")
    ap.add_argument("--write", action="store_true",
                    help="write baseline/envelope.json and the heatmaps; report seeds only")
    ap.add_argument("--workers", type=int, default=4,
                    help="worker processes: 4 while the machine is shared, 8 for the held-out run")
    ap.add_argument("--plane", choices=[*PLANES, "all"], default="all")
    ap.add_argument("--n", type=int, choices=(16, 24), default=None,
                    help="runs per cell from the report seeds; the pre-registered fallback "
                         "decided from Tuesday's quiet-machine timing; required with --write")
    ap.add_argument("--time-cells", metavar="PLANE:IDX,...",
                    help="time only these cells (index 0..len(plane)-1, x fastest); prints a "
                         "projected total for the full grid at 8 workers; writes nothing")
    ap.add_argument("--quick", action="store_true",
                    help="smoke test: one tiny cell, one seed, 3 s runs; writes nothing")
    a = ap.parse_args(argv)

    if a.quick:
        scs = cell_scenarios("P1", 0, 0, (0,), quick=True)
        m = measure(scs[0])
        print(f"quick run: 1 cell, 1 seed, 3 s run with the blackout at 1.5 s on tuning seed 0; "
              f"meets {sum(m['meets'].values())} of 4; a smoke test, not a result; nothing "
              f"written")
        return 0

    seeds_all = SEEDS[a.seeds]
    seeds = seeds_all[:a.n] if a.n else seeds_all

    if a.time_cells:
        cells = [tok.split(":") for tok in a.time_cells.split(",")]
        cells = [(plane, int(idx)) for plane, idx in cells]
        rows, t0 = [], time.time()
        for plane, idx in cells:
            xi, yi = cell_coords(plane, idx)
            ms, wall = run_all(cell_scenarios(plane, xi, yi, seeds), a.workers)
            rows.append((plane, idx, len(ms), wall))
        total_wall, total_runs = time.time() - t0, sum(r[2] for r in rows)
        for plane, idx, n, wall in rows:
            print(f"  {plane}:{idx} - {n} runs in {wall:.1f} s on {a.workers} workers")
        per_run = total_wall * a.workers / total_runs if total_runs else float("nan")
        proj_min = TOTAL_CELLS * len(seeds) * per_run / 8 / 60
        print(f"timing: {per_run:.2f} s per run per worker on this machine as loaded; "
              f"{TOTAL_CELLS} cells x {len(seeds)} seeds would take about {proj_min:.0f} min on "
              f"8 workers at that rate. This is a loaded-machine number: it does not decide N. "
              f"N is decided from the same command run Tuesday on a quiet machine.")
        return 0

    if a.write and (a.seeds != "report" or a.n is None or a.plane != "all"):
        raise SystemExit("--write records the pre-registered run: --seeds report, --plane all "
                         "and an explicit --n (16 or 24, from Tuesday's quiet-machine timing) are "
                         "all required")

    planes = list(PLANES) if a.plane == "all" else [a.plane]
    started, t0 = time.strftime("%Y-%m-%d %H:%M:%S"), time.time()
    out_planes, total_disagree = {}, 0
    for plane in planes:
        p = PLANES[plane]
        nx, ny = len(p["x_vals"]), len(p["y_vals"])
        grid = [[None] * nx for _ in range(ny)]
        for yi in range(ny):
            for xi in range(nx):
                ms, _ = run_all(cell_scenarios(plane, xi, yi, seeds), a.workers)
                grid[yi][xi] = cell_summary(ms)
                total_disagree += grid[yi][xi]["disagree"]
        out_planes[plane] = {"x_key": p["x_key"], "x_vals": p["x_vals"], "y_key": p["y_key"],
                             "y_vals": p["y_vals"], "annexure_max": p["annexure_max"],
                             "cells": grid}
    wall = time.time() - t0
    total_runs = sum(len(PLANES[pl]["x_vals"]) * len(PLANES[pl]["y_vals"]) for pl in planes) \
        * len(seeds)
    print(f"TASK-A21 envelope: {len(planes)} plane(s), {total_runs} runs in {wall:.0f} s on "
          f"{a.workers} workers (seeds {a.seeds}, n {len(seeds)} per cell)")
    print(f"core and trace rows disagree on {total_disagree} value(s)")
    if a.write:
        FIGDIR.mkdir(parents=True, exist_ok=True)
        loaded_note = "" if a.workers >= 8 else " (loaded-machine run)"
        for plane in planes:
            out = FIGDIR / f"envelope_{plane.lower()}.png"
            render_heatmap({**PLANES[plane], **out_planes[plane]}, out_planes[plane]["cells"],
                          loaded_note, out)
            print(f"wrote {out}")
        doc = {"generator": f"core/envelope.py --seeds report --write --n {a.n} "
                            f"--workers {a.workers}",
               "pre_registration": "tasks/TASK-A21.md", "commit": git_info(), "started": started,
               "wall_s": round(wall, 1), "workers": a.workers, "machine": machine(),
               "n_per_cell": len(seeds), "seeds": list(seeds), "total_runs": total_runs,
               "core_rows_disagreements": total_disagree, "planes": out_planes}
        OUT_JSON.write_text(json.dumps(doc, indent=1, allow_nan=False) + "\n", encoding="utf-8")
        print(f"wrote {OUT_JSON}")
    else:
        print("not written: pass --write (with --seeds report and --n) to record a run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
