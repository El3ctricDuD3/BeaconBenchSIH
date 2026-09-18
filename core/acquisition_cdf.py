"""Full-screen acquisition test for PS 26169.

The annexure specifies a screen of minimum 2000x2000 px with the camera starting
at its centre and the target's initial location random. The 640x480 sensor at
4x3 deg sees ~1/13 of that world, so acquisition is a search problem, not a
detection-latency problem. fsoc_spike.py's scenario scenes span +/-1.6 deg and
never exercise the search; this script does.

Method: beacon spawns uniformly on the 2000x2000 screen (+/-6.25 deg at the
spike's 0.00625 deg/px), drifts on a slow straight line. The camera runs an
expanding-square tile search at the 5 deg/s slew cap using the spike's own
Detector and Tracker (lock = 3 consecutive confirmed hits, SNR-floored).
Acquisition time = first lock. N seeded runs -> CDF.

Output: acquisition_cdf.json, acquisition_cdf.png, and a console summary.
Dependencies: numpy, PIL; matplotlib used for the plot if present.
"""

import json
import math
from dataclasses import dataclass

import numpy as np

from fsoc_spike import (W, H, DEG_PER_PX, DT, FPS_NOMINAL, MAX_SLEW_DEG_S,
                        Detector, Tracker, Controller)

SCREEN_PX = 2000                       # annexure minimum, square
HALF_DEG = SCREEN_PX / 2 * DEG_PER_PX  # 6.25 deg half-extent
FOV_X = W * DEG_PER_PX                 # 4.0
FOV_Y = H * DEG_PER_PX                 # 3.0
TILE_X = FOV_X * 0.85                  # 15% overlap between visited tiles
TILE_Y = FOV_Y * 0.85
MAX_STEP = MAX_SLEW_DEG_S * DT         # deg per frame at the cap
TIMEOUT_S = 25.0
SPAWN_MARGIN_DEG = 0.15                # keep the spot fully on the screen
TARGET_S = 2.0                         # the annexure's acquisition target


class WideScene:
    """The spike's scene render, on the full annexure screen."""

    def __init__(self, seed, noise_sigma=6.0, spot_px=10.0):
        self.rng = np.random.default_rng(seed)
        lim = HALF_DEG - SPAWN_MARGIN_DEG
        self.az0 = float(self.rng.uniform(-lim, lim))
        self.el0 = float(self.rng.uniform(-lim, lim))
        ang = float(self.rng.uniform(0, 2 * math.pi))
        speed = 0.15                    # deg/s, the spike's straight-line rate
        self.vaz = speed * math.cos(ang)
        self.vel = speed * math.sin(ang)
        self.noise_sigma = noise_sigma
        self.sigma = max(0.7, spot_px / 4.0) + 0.8   # clear-atmosphere blur
        yy, xx = np.mgrid[0:H, 0:W]
        self._xx = xx.astype(np.float32)
        self._yy = yy.astype(np.float32)
        self.last_truth = None

    def beacon(self, t):
        lim = HALF_DEG - SPAWN_MARGIN_DEG
        az = self.az0 + self.vaz * t
        el = self.el0 + self.vel * t
        # reflect at the screen edge so the target stays on screen
        az = lim - abs((az + lim) % (4 * lim) - 2 * lim) if abs(az) > lim else az
        el = lim - abs((el + lim) % (4 * lim) - 2 * lim) if abs(el) > lim else el
        return az, el

    def frame(self, t, pan, tilt):
        az, el = self.beacon(t)
        cx = (az - pan) / DEG_PER_PX + W / 2.0
        cy = (el - tilt) / DEG_PER_PX + H / 2.0
        self.last_truth = (cx, cy)
        img = np.full((H, W), 18.0, dtype=np.float32)
        s = self.sigma
        x0, x1 = int(max(0, cx - 6 * s)), int(min(W, cx + 6 * s + 1))
        y0, y1 = int(max(0, cy - 6 * s)), int(min(H, cy + 6 * s + 1))
        if x1 > x0 and y1 > y0:
            sx = self._xx[y0:y1, x0:x1] - cx
            sy = self._yy[y0:y1, x0:x1] - cy
            img[y0:y1, x0:x1] += 210.0 * np.exp(-(sx * sx + sy * sy) / (2 * s * s))
        img += self.rng.normal(0, self.noise_sigma, img.shape).astype(np.float32)
        return np.clip(img, 0, 255).astype(np.uint8)


@dataclass(frozen=True)
class SearchConfig:
    """How the blind search covers the screen.

    The defaults reproduce the 2026-09-02 baseline exactly. Changing any of them is a
    deliberate experiment, and the paired runner below reports both arms on the same seeds.
    """
    name: str
    slew_cap_deg_s: float = MAX_SLEW_DEG_S   # spike hard-coded 5; annexure permits up to 10
    overlap: float = 0.15                    # fraction of tile width shared with its neighbour
    pattern: str = "ring"                    # "ring" (baseline) or "serpentine"
    offset_alternate_passes: bool = False     # shift the grid half a tile on every other pass
    dwell_frames: int = 0                    # frames held still on arriving at a waypoint

    # Why dwell exists. The tracker only declares a lock after CONFIRM consecutive confirmed
    # detections. While the camera is slewing, the scene translates under it every frame, so
    # a beacon crossing the field has to survive gating in motion. Sweeping faster buys less
    # time per tile, which is why raising the slew cap alone measured WORSE on the fraction
    # inside 2 s (24 seeds, 2026-09-19) even though it improved the tail. Step-and-stare is
    # the standard answer: travel fast between tiles, then hold still long enough to confirm.


BASELINE_SEARCH = SearchConfig("baseline: ring order, 5 deg/s, fixed grid")

IMPROVED_SEARCH = SearchConfig(
    "improved: serpentine, 10 deg/s, half-tile offset on alternate passes",
    slew_cap_deg_s=10.0,
    pattern="serpentine",
    offset_alternate_passes=True,
)


def search_waypoints(cfg=BASELINE_SEARCH, pass_idx=0):
    """Tile centres covering the screen.

    `ring` is the original expanding square: centre tile first, then each ring swept by
    angle. `serpentine` walks the centre row first and then alternates outward, reversing
    direction each row so consecutive waypoints are adjacent and the camera spends its time
    looking rather than travelling between distant tiles.

    With `offset_alternate_passes`, every second pass shifts the whole grid by half a tile.
    A beacon sitting in a seam between tiles on one pass is not in a seam on the next, which
    is what stops a drifting target from evading an identical repeated raster forever.
    """
    tile_x = FOV_X * (1.0 - cfg.overlap)
    tile_y = FOV_Y * (1.0 - cfg.overlap)
    nx = math.ceil((2 * HALF_DEG) / tile_x)
    ny = math.ceil((2 * HALF_DEG) / tile_y)

    shift_x = shift_y = 0.0
    if cfg.offset_alternate_passes and pass_idx % 2 == 1:
        shift_x, shift_y = tile_x / 2.0, tile_y / 2.0

    if cfg.pattern == "ring":
        pts = []
        for iy in range(-(ny // 2), ny // 2 + 1):
            for ix in range(-(nx // 2), nx // 2 + 1):
                pts.append((ix * tile_x, iy * tile_y, max(abs(ix), abs(iy))))
        pts.sort(key=lambda p: (p[2], math.atan2(p[1], p[0])))
        out = [(p[0], p[1]) for p in pts]

    elif cfg.pattern == "serpentine":
        # rows ordered outward from the centre so a near-centre target is still found early,
        # each row reversed against the last so the path stays contiguous
        rows = sorted(range(-(ny // 2), ny // 2 + 1), key=lambda iy: (abs(iy), iy))
        cols = list(range(-(nx // 2), nx // 2 + 1))
        out, flip = [], False
        for iy in rows:
            order = cols[::-1] if flip else cols
            out += [(ix * tile_x, iy * tile_y) for ix in order]
            flip = not flip

    else:
        raise ValueError(f"unknown search pattern {cfg.pattern!r}")

    lim = HALF_DEG
    return [(min(lim, max(-lim, x + shift_x)), min(lim, max(-lim, y + shift_y)))
            for x, y in out]


WAYPOINTS = search_waypoints()


def run_one(seed, cfg=BASELINE_SEARCH):
    """One acquisition trial. Returns (time_to_lock_or_None, started_in_fov).

    The detector, tracker and controller are the spike's own and are not touched here. Only
    where the camera points changes. If acquisition improves it is because the search got
    better, not because detection got looser.
    """
    scene = WideScene(seed)
    det = Detector()
    trk = Tracker()
    ctl = Controller()
    pan = tilt = 0.0
    max_step = cfg.slew_cap_deg_s * DT
    pass_idx = 0
    waypoints = search_waypoints(cfg, pass_idx)
    wp = 0
    dwell_left = 0
    n = int(TIMEOUT_S * FPS_NOMINAL)
    started_in_fov = (abs(scene.az0) <= FOV_X / 2) and (abs(scene.el0) <= FOV_Y / 2)

    for i in range(n):
        t = i * DT
        img = scene.frame(t, pan, tilt)
        pred = trk.pos if trk.locked else None
        d = det.detect(img, predict=pred)
        z = (d[0], d[1]) if d else None
        snr = d[2] if d else 0.0
        trk.step(z, snr)
        if trk.locked:
            return t, started_in_fov

        if trk.x is not None:
            # a candidate exists: centre it under closed-loop control
            ex = trk.x[0] - W / 2.0
            ey = trk.x[1] - H / 2.0
            dpan, dtilt = ctl.update(ex, ey)
        else:
            # blind search: slew toward the current waypoint at the cap
            tx, ty = waypoints[wp]
            dx, dy = tx - pan, ty - tilt
            dist = math.hypot(dx, dy)
            if dwell_left > 0:
                # holding still on the tile so the tracker can accumulate its confirmations
                dwell_left -= 1
                dpan = dtilt = 0.0
            elif dist < 0.05:
                if cfg.dwell_frames and dwell_left == 0:
                    dwell_left = cfg.dwell_frames
                wp += 1
                if wp >= len(waypoints):
                    # a full pass finished without a lock; lay the next one down differently
                    pass_idx += 1
                    waypoints = search_waypoints(cfg, pass_idx)
                    wp = 0
                dpan = dtilt = 0.0
            else:
                step = min(max_step, dist)
                dpan, dtilt = step * dx / dist, step * dy / dist
        pan = max(-HALF_DEG, min(HALF_DEG, pan + dpan))
        tilt = max(-HALF_DEG, min(HALF_DEG, tilt + dtilt))
        trk.ego_shift(dpan, dtilt)
    return None, started_in_fov


def run_arm(cfg, n_runs, label, seed_base=0):
    """Run one search configuration over seeds seed_base..seed_base+n_runs-1.

    `seed_base` exists so exploration and confirmation use disjoint scenes. Picking a
    configuration on the same seeds it is then reported on is selection bias: the winner is
    partly fitted to those particular spawns. Explore on a held-out range, confirm on 0..499.
    """
    times, fails, in_fov, out_fov = [], 0, [], []
    per_seed = []
    for seed in range(seed_base, seed_base + n_runs):
        t, started_in_fov = run_one(seed, cfg)
        per_seed.append(None if t is None else round(float(t), 3))
        if t is None:
            fails += 1
        else:
            times.append(t)
            (in_fov if started_in_fov else out_fov).append(t)
        if (seed - seed_base + 1) % 50 == 0:
            print(f"  [{label}] {seed - seed_base + 1}/{n_runs}, {fails} timeouts so far", flush=True)

    a = np.array(sorted(times))
    within = float((a <= TARGET_S).sum()) / n_runs if len(a) else 0.0
    return {
        "config": cfg.name,
        "slew_cap_deg_s": cfg.slew_cap_deg_s,
        "pattern": cfg.pattern,
        "tile_overlap": cfg.overlap,
        "offset_alternate_passes": cfg.offset_alternate_passes,
        "runs": n_runs,
        "acquired": len(a),
        "timeouts_over_25s": fails,
        "fraction_within_2s": round(within, 4),
        "median_s": round(float(np.median(a)), 3) if len(a) else None,
        "p90_s": round(float(np.percentile(a, 90)), 3) if len(a) else None,
        "p95_s": round(float(np.percentile(a, 95)), 3) if len(a) else None,
        "max_s": round(float(a.max()), 3) if len(a) else None,
        "spawn_in_initial_fov": {
            "runs": len(in_fov),
            "median_s": round(float(np.median(in_fov)), 3) if in_fov else None,
        },
        "spawn_outside_initial_fov": {
            "runs": len(out_fov),
            "median_s": round(float(np.median(out_fov)), 3) if out_fov else None,
        },
        "_times_sorted": [round(float(x), 3) for x in a],
        "_per_seed_s": per_seed,
    }


def _row(s):
    def f(v, spec=".3f"):
        return "n/a" if v is None else format(v, spec)
    return (f"  {s['config'][:52]:<54}"
            f"{s['fraction_within_2s'] * 100:>7.1f}%"
            f"{f(s['median_s']):>10}"
            f"{f(s['p90_s']):>9}"
            f"{f(s['p95_s']):>9}"
            f"{s['timeouts_over_25s'] / s['runs'] * 100:>10.1f}%")


def main(n_runs=500, configs=(BASELINE_SEARCH, IMPROVED_SEARCH)):
    """Paired comparison: every configuration sees the identical set of seeded spawns.

    Paired matters. Two independent samples of 500 random spawns differ by sampling noise
    alone, so an unpaired comparison cannot separate a real search improvement from luck.
    Here arm B faces exactly the scenes arm A faced.
    """
    arms = [run_arm(cfg, n_runs, cfg.pattern) for cfg in configs]

    print(f"\nfull-screen acquisition on the annexure's {SCREEN_PX}x{SCREEN_PX} px screen "
          f"({2 * HALF_DEG:.1f} x {2 * HALF_DEG:.1f} deg), {n_runs} identical seeded spawns per arm")
    print(f"  {'configuration':<54}{'<=2 s':>8}{'median':>10}{'p90':>9}{'p95':>9}{'timeout':>11}")
    print("  " + "-" * 99)
    for s in arms:
        print(_row(s))

    if len(arms) == 2:
        base, new = arms
        paired = [(b, n) for b, n in zip(base["_per_seed_s"], new["_per_seed_s"])]
        better = sum(1 for b, n in paired if n is not None and (b is None or n < b - 1e-9))
        worse = sum(1 for b, n in paired if b is not None and (n is None or n > b + 1e-9))
        same = n_runs - better - worse
        print(f"\n  paired over the same {n_runs} spawns: {better} faster, {worse} slower, "
              f"{same} unchanged")
        print(f"  acquired within 2 s: {base['fraction_within_2s'] * 100:.1f}% -> "
              f"{new['fraction_within_2s'] * 100:.1f}%")
        print(f"  never acquired in {TIMEOUT_S:.0f} s: "
              f"{base['timeouts_over_25s'] / n_runs * 100:.1f}% -> "
              f"{new['timeouts_over_25s'] / n_runs * 100:.1f}%")

    out = {"screen_px": SCREEN_PX, "screen_deg": round(2 * HALF_DEG, 2),
           "target_s": TARGET_S, "timeout_s": TIMEOUT_S, "arms": arms}
    with open("acquisition_cdf.json", "w") as f:
        json.dump(out, f, indent=1)
    print("\nwrote acquisition_cdf.json")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(6.4, 3.8), dpi=160)
        for s in arms:
            a = np.array(s["_times_sorted"])
            if not len(a):
                continue
            ax.step(a, np.arange(1, len(a) + 1) / s["runs"], where="post", lw=2,
                    label=f"{s['pattern']}, {s['slew_cap_deg_s']:.0f} deg/s "
                          f"({s['fraction_within_2s'] * 100:.0f}% within 2 s)")
        ax.axvline(TARGET_S, ls="--", lw=1, color="k")
        ax.set_xlabel("acquisition time (s)")
        ax.set_ylabel(f"fraction of {n_runs} random spawns")
        ax.set_title("Full-screen acquisition CDF, 2000x2000 px")
        ax.set_ylim(0, 1.02)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8, loc="lower right")
        fig.tight_layout()
        fig.savefig("acquisition_cdf.png")
        print("wrote acquisition_cdf.png")
    except Exception as e:  # matplotlib absent: numbers still stand
        print(f"plot skipped ({e}); acquisition_cdf.json carries the data")

    return arms


if __name__ == "__main__":
    main()
