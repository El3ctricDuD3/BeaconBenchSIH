"""Random motion in clear air at default settings: one of the four mandatory motions.

    python random_motion.py            # 20 seeds, writes random_motion.json
    python random_motion.py --quick    # one seed, 2 s; writes nothing

TASK-A9. The annexure makes four target motions mandatory: straight line, circular, figure
of 8 and random. The published grid's only random scenario is `random walk, lowlight`, so a
random-motion failure read as a low-light one. This measures random motion with nothing
else wrong: clear air, the default noise, seeds 0 to 19. Seeds 0 to 9 are for tuning any fix,
10 to 19 for reporting it.

It also measures the generator, because the first hypothesis is about it: how many frames
the beacon spends pinned at its clamp, and how fast it moves against the slew cap.
"""

import json

import numpy as np

import fsoc_spike as fs

SEEDS = tuple(range(20))
TUNE_SEEDS = tuple(range(10))


def scenario(seed, duration_s=20.0):
    return fs.Scenario("random, clear", motion="random", seed=seed, duration_s=duration_s)


def generator_stats(sc):
    """Frames pinned at the clamp, and speed in deg/s, from beacon_truth itself."""
    rs = {"az": 0.0, "el": 0.0, "vaz": 0.0, "vel": 0.0,
          "rng": np.random.default_rng(sc.seed + 1)}
    pts = np.array([fs.beacon_truth(i * fs.DT, "random", rs)
                    for i in range(int(sc.duration_s * fs.FPS_NOMINAL))])
    pinned = int(np.sum((np.abs(pts[:, 0]) >= 1.6) | (np.abs(pts[:, 1]) >= 1.1)))
    speed = np.hypot(*np.diff(pts, axis=0).T) * fs.FPS_NOMINAL
    return {"pinned_frames": pinned, "frames": len(pts),
            "speed_median_deg_s": round(float(np.median(speed)), 3),
            "speed_p95_deg_s": round(float(np.percentile(speed, 95)), 3),
            "speed_max_deg_s": round(float(speed.max()), 3),
            "frames_over_slew_cap": int(np.sum(speed > sc.max_slew_deg_s))}


def main(seeds=SEEDS, duration_s=20.0, write=True):
    print(__doc__.strip().split("\n\n")[0])
    rows = []
    for seed in seeds:
        sc = scenario(seed, duration_s)
        r = fs.run(sc)
        met, _ = fs.verdict(r)
        row = {"seed": seed, "set": "tune" if seed in TUNE_SEEDS else "report",
               **{k: (round(v, 3) if isinstance(v, float) else v)
                  for k, v in r.items() if k not in ("scenario", "fps")},
               "generator": generator_stats(sc)}
        rows.append(row)
        print(f"  seed {seed:>2} {row['set']:<6} err {r['err_mean_px']:7.2f} px  "
              f"p95 {r['err_p95_px']:7.2f}  loss {r['loss_pct']:6.2f}%  "
              f"sat {r['sat_pct']:5.1f}%  pinned {row['generator']['pinned_frames']:>3}", flush=True)
    for which in ("tune", "report"):
        g = [x for x in rows if x["set"] == which]
        if g:
            ok = sum(x["err_mean_px"] <= 10 and x["loss_pct"] < 5 for x in g)
            print(f"  {which} seeds: error <= 10 px and loss < 5% on {ok} of {len(g)}")
    if write:
        with open("random_motion.json", "w") as f:
            json.dump({"note": "TASK-A9. Random motion, clear air, noise 6, 20 s.",
                       "rows": rows}, f, indent=1)
        print("wrote random_motion.json")
    return rows


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--quick", action="store_true",
                    help="smoke test on the smallest input; writes nothing")
    # --quick: one tuning seed, 2 s. Proves the script runs and writes nothing; the
    # numbers mean nothing.
    if ap.parse_args().quick:
        main(seeds=(0,), duration_s=2.0, write=False)
    else:
        main()
