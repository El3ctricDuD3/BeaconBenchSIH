"""Why random motion fails: four hypotheses, each tested on its own, on the tuning seeds only.

    python random_motion_hypotheses.py            # every arm, seeds 0 to 9, a few minutes
    python random_motion_hypotheses.py --quick    # two arms, one seed, 2 s; nothing written

TASK-A9. Pre-registered in the task file before any of this ran:

    H1  the generator's hard stops at its clamp break a constant-acceleration filter
        test: the same random draws, but the walk reflects at its bounds instead of stopping
    H2  the target sometimes outruns the gimbal
        test: the annexure's 10 deg/s slew cap; and, separately, a walk whose speed is capped
        below the 5 deg/s slew
    H3  the filter's process noise, gate, confirmation or coast length are wrong for a
        manoeuvring target
        test: a grid over q, gate_chi2, CONFIRM and COAST_FRAMES
    H4  the control loop drives the target out of view
        test: the camera held still, estimation only (the walk stays inside the 4 x 3 deg
        field, so a still camera always sees it)

Seeds 10 to 19 are not run here; they are for reporting a fix, once. Each arm changes one
thing against the control, and the generator arms change only the generator, so the tracker
is the same code in every row that is not H3.

RESULT, 2026-09-23: all four refuted on the tuning seeds. Control 14.96 px median, 0 of 10
hold; reflecting at the bounds is worse (27.30 px); the 10 deg/s slew (14.91) and a speed cap
(14.69) change nothing; the best of 35 tracker settings holds 0 of 10; a still camera gives
15.01 px, so the error is in estimation, not pointing.

DIAGNOSIS, after the tests, on tuning seed 0 with the camera still: the detector is right to
0.05 px median and never more than 10 px off, but the tracker gates out 239 of 573 of those
detections, because its motion model expects far smoother motion than this walk, whose
velocity changes by about 5.6 px/frame every frame. H3's grid stopped at q = 2700, about three
orders of magnitude short of that, so it could not have tested the idea it was meant to.

POST-HOC, found after seeing the tuning seeds, and labelled so: q = 1e7 holds 8 of 10 tuning
seeds (1.29 px median), and REINIT_TOL_PX = 12 holds 8 of 10 (8.63 px).

ACCEPTANCE, fixed 2026-09-24 before any report seed was run for a candidate: a candidate is
accepted if, on report seeds 10 to 19, mean error <= 10 px and loss < 5% on at least 8 of 10;
nothing in the published grid that meets its four deterministic targets stops meeting them;
and the compound worst case still fails. Candidates are compared on the tuning seeds and the
grid only; the report seeds are run once, for the one chosen.
"""

import itertools
import math
import statistics
from concurrent.futures import ProcessPoolExecutor

import fsoc_spike as fs

TUNE_SEEDS = tuple(range(10))
_original_truth = fs.beacon_truth


def _walk(rng_state, reflect=False, speed_cap=None):
    """beacon_truth's random walk, drawing the same numbers, with one thing changed."""
    rng = rng_state["rng"]
    rng_state["vaz"] = 0.90 * rng_state["vaz"] + rng.normal(0, 0.035)
    rng_state["vel"] = 0.90 * rng_state["vel"] + rng.normal(0, 0.030)
    if speed_cap is not None:
        v = math.hypot(rng_state["vaz"], rng_state["vel"])
        if v > speed_cap:
            rng_state["vaz"] *= speed_cap / v
            rng_state["vel"] *= speed_cap / v
    az = rng_state["az"] + rng_state["vaz"]
    el = rng_state["el"] + rng_state["vel"]
    if reflect:
        for key, vkey, lim in (("az", "vaz", 1.6), ("el", "vel", 1.1)):
            p = az if key == "az" else el
            if abs(p) > lim:
                p = math.copysign(2 * lim - abs(p), p)
                rng_state[vkey] = -rng_state[vkey]
            if key == "az":
                az = p
            else:
                el = p
    az = max(-1.6, min(1.6, az))
    el = max(-1.1, min(1.1, el))
    rng_state["az"], rng_state["el"] = az, el
    return az, el


class _StillSource(fs.SceneFrameSource):
    steerable = False


def _run(arm, seed, duration_s):
    # The hypotheses were tested on the tracker as it was before TASK-A9's fix, and
    # baseline/random_motion_hypotheses.json records that. Pinned here so a rerun
    # reproduces it; the shipped default is 12 px (core/fsoc_spike.py).
    fs.Tracker.REINIT_TOL_PX = 4.0
    kind, params = arm
    if kind in ("reflect", "speed_cap"):
        cap = params.get("cap")
        fs.beacon_truth = lambda t, motion, rs: (
            _walk(rs, reflect=(kind == "reflect"), speed_cap=cap) if motion == "random"
            else _original_truth(t, motion, rs))
    if kind == "tracker":
        for k, v in params.items():
            setattr(fs.Tracker, k, v)
    sc = fs.Scenario("random, clear", motion="random", seed=seed, duration_s=duration_s,
                     max_slew_deg_s=params.get("slew", fs.MAX_SLEW_DEG_S))
    if kind == "tracker" and ("q" in params or "gate" in params):
        orig = fs.Tracker.__init__

        def init(self, dt=fs.DT, q=params.get("q", 900.0), gate_chi2=params.get("gate", 13.8),
                 deg_per_px=fs.DEG_PER_PX):
            orig(self, dt=dt, q=q, gate_chi2=gate_chi2, deg_per_px=deg_per_px)
        fs.Tracker.__init__ = init
    src = _StillSource(sc) if kind == "still" else None
    r = fs.run(sc, source=src)
    return arm, seed, r["err_mean_px"], r["loss_pct"], r["sat_pct"]


def arms(quick=False):
    out = [("control", {}), ("reflect", {}), ("slew10", {"slew": 10.0}),
           ("speed_cap", {"cap": 5.0 * fs.DT * 0.8}), ("still", {})]
    if quick:
        return out[:2]
    for q, gate, confirm, coast in itertools.product((300.0, 900.0, 2700.0), (9.2, 13.8, 20.0),
                                                     (2, 3), (5, 10)):
        if (q, gate, confirm, coast) != (900.0, 13.8, 3, 5):
            out.append(("tracker", {"q": q, "gate": gate, "CONFIRM": confirm,
                                    "COAST_FRAMES": coast}))
    return out


def main(quick=False):
    seeds = TUNE_SEEDS[:1] if quick else TUNE_SEEDS
    duration_s = 2.0 if quick else 20.0
    jobs = [(a, s) for a in arms(quick) for s in seeds]
    # A frozen key per arm, since the dicts in `arms` are not hashable.
    key = lambda arm: (arm[0], tuple(sorted(arm[1].items())))
    results = {}
    # One process per run: each arm patches the module, and a reused worker would carry
    # one arm's patch into the next arm's run.
    with ProcessPoolExecutor(max_tasks_per_child=1) as ex:
        for arm, seed, err, loss, sat in ex.map(_run, *zip(*jobs), [duration_s] * len(jobs)):
            results.setdefault(key(arm), []).append((err, loss, sat))
    print(__doc__.strip().split("\n\n")[0])
    print(f"\n  {'arm':<58}{'holds':>7}{'err median':>12}{'loss median':>13}{'sat median':>12}")
    rows = []
    for (kind, params), rs in results.items():
        holds = sum(e <= 10 and l < 5 for e, l, _ in rs)
        label = kind + ("" if not params else " " + ", ".join(f"{k}={v:g}" for k, v in params))
        med = [statistics.median(x[i] for x in rs) for i in range(3)]
        rows.append((holds, -med[0], label, med))
    named = [r for r in rows if not r[2].startswith("tracker")]
    grid = sorted((r for r in rows if r[2].startswith("tracker")), reverse=True)
    for holds, _, label, med in named + grid[:10]:
        print(f"  {label:<58}{holds:>4}/{len(seeds):<2}{med[0]:>12.2f}{med[1]:>12.2f}%"
              f"{med[2]:>11.1f}%")
    if grid:
        print(f"  ... and {len(grid) - 10} more tracker settings, all in the JSON")
    if not quick:
        import json
        with open("random_motion_hypotheses.json", "w") as f:
            json.dump({"note": "TASK-A9 hypothesis tests, tuning seeds 0-9, random motion, "
                               "clear air, 20 s. Medians over seeds.",
                       "rows": [{"arm": label, "holds": holds, "seeds": len(seeds),
                                 "err_median_px": round(med[0], 3),
                                 "loss_median_pct": round(med[1], 3),
                                 "sat_median_pct": round(med[2], 3)}
                                for holds, _, label, med in named + grid]}, f, indent=1)
        print("wrote random_motion_hypotheses.json")
    return rows


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--quick", action="store_true",
                    help="smoke test on the smallest input; writes nothing")
    main(quick=ap.parse_args().quick)
