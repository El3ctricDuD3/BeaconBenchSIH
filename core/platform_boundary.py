"""Linear platform motion at the annexure's rates: where the loop holds, and where it breaks.

    python platform_boundary.py            # 4 rates x 10 seeds, writes platform_boundary.json
    python platform_boundary.py --quick    # one rate, one seed, 2 s; writes nothing

TASK-A11. The annexure: "Platform Motion: +/- 20 pixels/frame (max.) User selectable.
Default/Mandatory: Linear." Until A11 the application had no linear platform motion at all,
only a 20 px amplitude wobble peaking at 3.35 px/frame. What linear means over a whole run is
our interpretation, in `fsoc_spike.PLATFORM_TRAVEL_PX`: constant speed along a straight line,
turning back at 200 px.

The arithmetic that makes 20 px/frame the hard case: 20 px/frame at 30 fps and 0.00625
deg/px is 3.75 deg/s of pointing the gimbal must supply, against a 5 deg/s slew cap, before
the target's own motion is added.

Everything else is held at the wobble scenario's settings (circular target, noise 8), so the
two platform rows compare like with like. The seed changes only the noise.

PRE-REGISTERED, 2026-09-23, before any change to the loop was tried:
    seeds 0 to 4 are for tuning, seeds 5 to 9 are for reporting, and are only looked at once;
    the improvement is accepted if, on the REPORT seeds at 20 px/frame, the mean error is at
    most 10 px and the loss under 5% on at least 4 of the 5, and nothing among the eleven
    that meets its four deterministic targets today stops meeting them.
"""

import json

import fsoc_spike as fs

RATES = (5.0, 10.0, 15.0, 20.0)
TUNE_SEEDS = tuple(range(0, 5))
REPORT_SEEDS = tuple(range(5, 10))


def scenario(rate, seed, duration_s=20.0):
    return fs.Scenario(f"platform linear, {rate:g} px/frame", motion="circular",
                       platform_motion="linear", platform_px=rate, noise_sigma=8,
                       seed=seed, duration_s=duration_s)


def holds(r):
    return r["err_mean_px"] <= fs.TARGETS["err_mean_px"] and r["loss_pct"] < fs.TARGETS["loss_pct"]


def main(rates=RATES, seeds=TUNE_SEEDS + REPORT_SEEDS, duration_s=20.0, write=True):
    print(__doc__.strip().split("\n\n")[0])
    print(f"\n  {'rate':>10}{'seed':>6}{'set':>8}{'err mean':>10}{'p95':>9}{'max':>9}"
          f"{'loss':>8}{'sat':>7}  holds")
    rows = []
    for rate in rates:
        for seed in seeds:
            r = fs.run(scenario(rate, seed, duration_s))
            row = {"rate_px_per_frame": rate, "seed": seed,
                   "set": "tune" if seed in TUNE_SEEDS else "report",
                   **{k: (round(v, 3) if isinstance(v, float) else v)
                      for k, v in r.items() if k not in ("scenario", "fps")},
                   "holds": holds(r)}
            rows.append(row)
            print(f"  {rate:>6g} px/f{seed:>6}{row['set']:>8}{r['err_mean_px']:>10.2f}"
                  f"{r['err_p95_px']:>9.2f}{r['err_max_px']:>9.2f}{r['loss_pct']:>7.2f}%"
                  f"{r['sat_pct']:>6.1f}%  {'yes' if row['holds'] else 'NO'}", flush=True)

    print("\n  error <= 10 px and loss < 5%, by rate:")
    for rate in rates:
        for which in ("tune", "report"):
            g = [x for x in rows if x["rate_px_per_frame"] == rate and x["set"] == which]
            if g:
                print(f"    {rate:>4g} px/frame, {which:<6} seeds: "
                      f"{sum(x['holds'] for x in g)} of {len(g)}")
    if not write:
        return rows
    with open("platform_boundary.json", "w") as f:
        json.dump({"note": ("Linear platform motion, TASK-A11. Circular target, noise 8, "
                            "20 s. Seeds 0-4 tune, 5-9 report. 'holds' is mean error "
                            "<= 10 px and loss < 5%."),
                   "travel_px": fs.PLATFORM_TRAVEL_PX, "rows": rows}, f, indent=1)
    print("\nwrote platform_boundary.json")
    return rows


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--quick", action="store_true",
                    help="smoke test on the smallest input; writes nothing")
    # --quick: one rate, one tuning seed, 2 s. Proves the script runs and writes nothing;
    # the numbers mean nothing.
    if ap.parse_args().quick:
        main(rates=(20.0,), seeds=(0,), duration_s=2.0, write=False)
    else:
        main()
