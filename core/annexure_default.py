"""TASK-A14: the annexure's default scenario, measured through the application's own run().

    python annexure_default.py                        # tuning seeds 0 to 9, every arm; prints
    python annexure_default.py --seeds report --write # seeds 300 to 319, once, writes the baseline
    python annexure_default.py --seeds a14 --out FILE # TASK-A14's report seeds 200 to 219, now seen
    python annexure_default.py --reproduce dry        # R2a and R2b on seeds 120 to 139
    python annexure_default.py --reproduce study      # R2a and R2b on the study's seeds 0 to 119
    python annexure_default.py --fps                  # the GUI's entry, 5 times, one at a time
    python annexure_default.py --quick                # one short run per arm; writes nothing

The annexure's parameter table: Screen Size (min.) 2000 x 2000, Initial Camera Position the
centre of the screen, Initial Target Location "User-defined, Default: Random". The twelve
published scenarios start the beacon in view; this grid starts it at a random point on the
screen, on each of the four mandatory motions, and the run searches for it with
fsoc_spike.Acquisition before it tracks. Every value is run()'s, the application's own loop.

Arms, pre-registered in tasks/TASK-A14.md before any code: A, the application at the annexure's
default 5 deg/s; B, at its maximum and the study's 10 deg/s; T0, the application as it stood
before this task, which holds the camera at the centre and finds only a target that starts in, or
wanders into, the 4 x 3 deg field. R2a and R2b put the application beside
core/wide_fov_acquisition.py on the study's seeds: its scene at the study's settings, R2a in the
study's own setting (a one-frame handover), R2b in the application's (a handover at the cap).

Every target of every run is reported, the four machine-independent ones twice. "meets" and
"four_met" are the strict pair as first published: loss over ALL frames, as the twelve were scored,
counts the search as loss. Loss after acquisition is given beside it, and a re-acquisition that
passes because nothing was lost is said to be vacuous rather than counted as measured. Since
TASK-A24 verdict() scores loss on the frames where the beacon is visible, from the first lock on,
and re-acquisition from the beacon's reappearance after the forced blackout; "four_met_visible"
and the cells' "*_visible" and "reacq_reappear_*" counts are that verdict's.
"""

import argparse
import json
import os
import platform
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402

SEEDS = {"tune": tuple(range(10)), "report": fs.ANNEXURE_DEFAULT_SEEDS,
         "a14": tuple(range(200, 220))}   # TASK-A14's report seeds, seen since TASK-A16
ARMS = {  # name: (slew cap deg/s, Acquisition.ENABLED)
    "A": (5.0, True),
    "B": (10.0, True),
    "T0": (5.0, False),
}
REPRODUCTION_SEEDS = {"dry": tuple(range(120, 140)), "study": tuple(range(120))}
STUDY_WITHIN_2S, STUDY_MEDIAN_S = 0.8917, 0.167    # baseline/wide_fov_acquisition.json, 12.5 deg
OUT = ROOT / "baseline" / "annexure_default.json"
WORKERS = max(1, min(10, (os.cpu_count() or 2) - 2))


def study_match(seed):
    """The application's scene at the study's settings: straight motion, 0.15 deg/s like the
    study's drift, clear air, noise 6, 10 deg/s, 25 s (its timeout), no forced dropout."""
    return fs.Scenario(f"study match, seed {seed}", motion="straight",
                       initial_target_location="random", seed=seed, max_slew_deg_s=10.0,
                       duration_s=25.0, induce_loss_at_s=-1.0)


def _job(args):
    """One run in a worker. Both switches are set every time, so a reused worker inherits none."""
    kind, key, sc = args
    fs.Acquisition.STUDY = kind == "R2a"
    fs.Acquisition.ENABLED = ARMS[key][1] if kind == "grid" else True
    return kind, key, sc, fs.run(sc)


def _run(jobs):
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        return list(ex.map(_job, jobs))


def _num(v):
    """A value JSON can hold: a run that never locks has no error, so null, never NaN."""
    return None if v is None or v != v or v in (float("inf"), float("-inf")) else v


def describe(sc, r):
    """Everything reported for one run, with each rate's bound asserted where it is computed."""
    n = r["frames"]
    start = fs.initial_target_px(sc)
    az, el = ((start[0] - sc.world_width_px / 2.0) * sc.deg_per_px,
              (start[1] - sc.world_height_px / 2.0) * sc.deg_per_px)
    half_x, half_y = sc.fov_x_deg / 2.0, sc.fov_x_deg * sc.height / sc.width / 2.0
    locked = round(n * (1.0 - r["loss_pct"] / 100.0))
    acq = r["acq_s"]
    out = {"motion": sc.motion, "seed": sc.seed,
           "start_px": [round(start[0], 3), round(start[1], 3)],
           "start_deg": [round(az, 4), round(el, 4)],
           "start_in_tracking_field": abs(az) <= half_x and abs(el) <= half_y,
           "start_in_first_search_view": abs(el) <= fs.SEARCH_FOV_X_DEG * sc.height / sc.width / 2,
           "acq_s": None if acq is None else round(acq, 4),
           "err_mean_px": _num(r["err_mean_px"]), "err_p95_px": _num(r["err_p95_px"]),
           "err_max_px": _num(r["err_max_px"]), "loss_pct": r["loss_pct"],
           "reacq_s": r["reacq_s"], "sat_pct": r["sat_pct"], "fps": _num(r["fps"])}
    if acq is None:
        out["loss_after_acq_pct"] = None
        out["reacq"] = "never acquired"
    else:
        first = round(acq * fs.FPS_NOMINAL)      # frames before the first lock are all unlocked
        lost = (n - locked) - first
        assert 0 <= lost <= n - first, (sc.name, lost, n, first)
        out["loss_after_acq_pct"] = 100.0 * lost / (n - first)
        out["reacq"] = ("measured" if r["reacq_s"] is not None else
                        "no loss, vacuous pass" if lost == 0 else "lost, never re-acquired")
    t = fs.TARGETS
    out["meets"] = {
        "acquisition": acq is not None and acq <= t["acq_s"],
        "error": r["err_mean_px"] <= t["err_mean_px"],
        "loss": r["loss_pct"] < t["loss_pct"],
        "reacquisition": r["reacq_s"] is None or r["reacq_s"] <= t["reacq_s"],
        "fps": r["fps"] >= t["fps"]}
    out["four_met"] = sum(out["meets"][k] for k in ("acquisition", "error", "loss",
                                                     "reacquisition"))
    # TASK-A16: the same four with loss counted from the first lock, as the deck presents it
    after_ok = out["loss_after_acq_pct"] is not None and out["loss_after_acq_pct"] < t["loss_pct"]
    out["four_met_loss_from_first_lock"] = sum((out["meets"]["acquisition"], out["meets"]["error"],
                                                after_ok, out["meets"]["reacquisition"]))
    assert 0.0 <= r["loss_pct"] <= 100.0
    # TASK-A24: the two measures core's verdict() scores, and the four targets scored on them;
    # "meets" and "four_met" above stay the strict pair, unchanged
    out["loss_visible_pct"] = r["loss_visible_pct"]
    out["reacq_from_reappearance_s"] = r["reacq_from_reappearance_s"]
    reacq = fs.scored_reacq(r)
    out["four_met_visible"] = (out["meets"]["acquisition"] + out["meets"]["error"]
                               + (fs.scored_loss(r) < t["loss_pct"])
                               + (reacq is None or reacq <= t["reacq_s"]))
    assert out["four_met_visible"] + out["meets"]["fps"] == fs.verdict(r)[0], sc.name
    return out


def cell(runs):
    """One motion in one arm: every target as n of the runs."""
    n = len(runs)
    acq = [x["acq_s"] for x in runs if x["acq_s"] is not None]
    after = [x["loss_after_acq_pct"] for x in runs if x["loss_after_acq_pct"] is not None]
    reacq = [x["reacq_s"] for x in runs if x["reacq_s"] is not None]
    errs = [x["err_mean_px"] for x in runs if x["err_mean_px"] is not None]
    visible = [x["loss_visible_pct"] for x in runs if x["loss_visible_pct"] is not None]
    reappear = [x["reacq_from_reappearance_s"] for x in runs
                if x["reacq_from_reappearance_s"] is not None]
    return {
        "runs": n,
        "started_outside_tracking_field": sum(not x["start_in_tracking_field"] for x in runs),
        "acquired": len(acq),
        "acquired_within_2s": sum(x["meets"]["acquisition"] for x in runs),
        "acq_median_s": round(statistics.median(acq), 4) if acq else None,
        "acq_max_s": round(max(acq), 4) if acq else None,
        "error_within_10px": sum(x["meets"]["error"] for x in runs),
        "err_mean_px_median": (statistics.median(errs) if errs else None),
        "loss_under_5pct_all_frames": sum(x["meets"]["loss"] for x in runs),
        "loss_under_5pct_after_acquisition": sum(v < 5.0 for v in after),
        "loss_after_acq_pct_median": round(statistics.median(after), 3) if after else None,
        "reacq_measured": len(reacq),
        "reacq_within_1s": sum(v <= 1.0 for v in reacq),
        "reacq_no_loss_vacuous": sum(x["reacq"] == "no loss, vacuous pass" for x in runs),
        "reacq_lost_never": sum(x["reacq"] == "lost, never re-acquired" for x in runs),
        "all_four": sum(x["four_met"] == 4 for x in runs),
        "all_four_loss_from_first_lock": sum(x["four_met_loss_from_first_lock"] == 4 for x in runs),
        "starts": len({x["seed"] for x in runs}),
        # acquisition follows the start, so a start counts once: every one of its runs within 2 s
        "starts_within_2s_every_run": sum(
            all(y["meets"]["acquisition"] for y in runs if y["seed"] == s)
            for s in {x["seed"] for x in runs}),
        "fps_min": round(min(x["fps"] for x in runs if x["fps"] is not None), 1),
        # TASK-A24: scored as verdict() now scores, on visible frames and from reappearance
        "loss_under_5pct_visible": sum(fs.scored_loss(x) < 5.0 for x in runs),
        "loss_visible_pct_median": round(statistics.median(visible), 3) if visible else None,
        "reacq_reappear_measured": len(reappear),
        "reacq_reappear_within_1s": sum(v <= 1.0 for v in reappear),
        "all_four_visible": sum(x["four_met_visible"] == 4 for x in runs),
    }


def scenarios(seeds, shape="gaussian", flux_match=False):
    """Build the annexure grid without changing its Gaussian default."""
    if shape not in ("gaussian", "square"):
        raise ValueError(f"unknown target shape: {shape}")
    if flux_match and shape != "square":
        raise ValueError("--flux-match applies only to --shape square")
    return [fs.Scenario(**{**sc.__dict__, "target_shape": shape,
                           "target_flux_match": flux_match})
            for sc in fs.annexure_default_scenarios(seeds)]


def grid(seeds, arms, write=False, duration_s=None, reproduction=None,
         shape="gaussian", flux_match=False, out=None):
    scs = scenarios(seeds, shape, flux_match)
    if duration_s is not None:
        scs = [fs.Scenario(**{**sc.__dict__, "duration_s": duration_s}) for sc in scs]
    jobs = [("grid", arm, fs.Scenario(**{**sc.__dict__, "max_slew_deg_s": ARMS[arm][0]}))
            for arm in arms for sc in scs]
    t0 = time.time()
    done = _run(jobs)
    wall = time.time() - t0
    result = {}
    for arm in arms:
        runs = [describe(sc, r) for kind, key, sc, r in done if key == arm]
        cells = {m: cell([x for x in runs if x["motion"] == m]) for m in fs.MOTIONS}
        total = cell(runs)
        result[arm] = {"slew_cap_deg_s": ARMS[arm][0], "search": ARMS[arm][1],
                       "cells": cells, "total": total, "runs": runs}
    _print_grid(result, seeds, wall)
    if write:
        _write(result, seeds, wall, reproduction, shape, flux_match, out)
    return result


def _print_grid(result, seeds, wall):
    print(f"annexure default: random start on a 2000 x 2000 screen, camera at its centre; "
          f"seeds {seeds[0]}..{seeds[-1]}, {len(seeds)} per motion; {wall:.0f} s wall on "
          f"{WORKERS} workers")
    cols = ("acquired_within_2s", "acq_median_s", "error_within_10px",
            "loss_under_5pct_all_frames", "loss_under_5pct_after_acquisition", "reacq_within_1s",
            "reacq_measured", "reacq_no_loss_vacuous", "reacq_lost_never", "all_four",
            "all_four_loss_from_first_lock", "fps_min")
    head = ("<=2 s", "acq med", "err<=10", "loss<5", "after<5", "re<=1", "re meas",
            "re none", "re lost", "all 4", "4, lock", "FPS min")
    for arm, a in result.items():
        what = "search" if a["search"] else "no search (before TASK-A14)"
        print(f"\narm {arm}: {what}, {a['slew_cap_deg_s']:g} deg/s")
        print(f"  {'motion':<10}" + "".join(f"{h:>9}" for h in head))
        for name, c in [*a["cells"].items(), ("all", a["total"])]:
            print(f"  {name:<10}" + "".join(
                f"{('-' if c[k] is None else c[k]):>9}" for k in cols))
        t = a["total"]
        void = t["started_outside_tracking_field"] < t["runs"] / 2
        print(f"  started outside the 4 x 3 deg field: {t['started_outside_tracking_field']} of "
              f"{t['runs']}{'  VOID: the search was not tested' if void else ''}")
        print(f"  starts whose every run acquires within 2 s: {t['starts_within_2s_every_run']} of "
              f"{t['starts']}")


def _write(result, seeds, wall, reproduction=None, shape="gaussian", flux_match=False, out=None):
    doc = {
        "generator": "core/annexure_default.py --seeds report --write --with-reproduction FILE",
        "pre_registration": ("tasks/TASK-A14.md, Pre-registration, committed 2026-09-28; the search "
                             "order, the handover and the report seeds 300..319 are "
                             "tasks/TASK-A16.md's, pre-registered the same day"),
        "note": ("The annexure's default scenario: a random start on the 2000 x 2000 screen, the "
                 "camera at its centre, each of the four mandatory motions, every other value the "
                 "Scenario default (clear air, noise 6, 10 px Gaussian, 640 x 480 over 4 x 3 deg, "
                 "20 s, forced dropout at 10 s). Every value is fsoc_spike.run()'s. loss_pct is "
                 "over all frames, as the twelve are scored and verdict() counts it, so the search "
                 "counts as loss; loss_after_acq_pct is over the frames from the first lock. A "
                 "re-acquisition of null with nothing lost passes vacuously and is labelled so. "
                 "four_met_loss_from_first_lock counts the four targets with that loss in place "
                 "of loss_pct; starts_within_2s_every_run counts a start once, since acquisition "
                 "follows the start and not the motion. "
                 "fps was measured with the runs spread over worker processes, so it is a floor."),
        "note_a24": ("TASK-A24: verdict() now scores loss_visible_pct, over the frames from the "
                     "first lock on where the beacon is visible, and reacq_from_reappearance_s, "
                     "from the first visible frame after the forced blackout to the first locked "
                     "frame at or after it. four_met_visible and the cells' "
                     "loss_under_5pct_visible, reacq_reappear_* and all_four_visible count targets "
                     "that way; every earlier field, the strict pair included, is unchanged."),
        "target": {"shape": shape, "flux_match": flux_match},
        "seeds": list(seeds), "workers": WORKERS, "wall_s": round(wall, 1),
        "machine": f"{platform.processor()} / {platform.system()} {platform.release()} / "
                   f"Python {platform.python_version()}",
        "arms": result,
    }
    if reproduction is not None:
        doc["reproduction"] = {
            "generator": "core/annexure_default.py --reproduce study --out FILE",
            "study": {"source": "baseline/wide_fov_acquisition.json, 12.5 deg cells",
                      "fraction_within_2s": STUDY_WITHIN_2S, "median_s": STUDY_MEDIAN_S,
                      "never_acquired": 0, "runs": 120},
            **reproduction}
    path = Path(out) if out else OUT
    path.write_text(json.dumps(doc, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    print(f"\nwrote {path}")


def reproduce(which):
    """R2a and R2b of tasks/TASK-A14.md on `which` seeds, beside the study's committed cell."""
    seeds = REPRODUCTION_SEEDS[which]
    jobs = [(kind, kind, study_match(s)) for kind in ("R2a", "R2b") for s in seeds]
    done = _run(jobs)
    out = {}
    for kind in ("R2a", "R2b"):
        times = [r["acq_s"] for k, _, sc, r in done if k == kind]
        got = sorted(t for t in times if t is not None)
        within = sum(t <= fs.TARGETS["acq_s"] for t in got) / len(times)
        med = statistics.median(got) if got else None
        out[kind] = {"runs": len(times), "acquired": len(got),
                     "never_acquired": len(times) - len(got),
                     "fraction_within_2s": round(within, 4),
                     "median_s": None if med is None else round(med, 3),
                     "per_seed_s": [None if t is None else round(t, 3) for t in times]}
    lo, hi = STUDY_WITHIN_2S - 0.08, STUDY_WITHIN_2S + 0.08
    a = out["R2a"]
    checks = {"within 2 s in 81.2% to 97.2%": lo <= a["fraction_within_2s"] <= hi,
              "median 0.133 to 0.200 s": a["median_s"] is not None
              and 0.133 <= a["median_s"] <= 0.200,
              "at most 3 of 120 never acquired": a["never_acquired"] <= 3 * len(seeds) / 120}
    print(f"seeds {seeds[0]}..{seeds[-1]}; the study, 12.5 deg, seeds 0..119: "
          f"{STUDY_WITHIN_2S * 100:.1f}% within 2 s, median {STUDY_MEDIAN_S:.3f} s, 0 never")
    for kind in ("R2a", "R2b"):
        x = out[kind]
        print(f"  {kind}: {x['fraction_within_2s'] * 100:.1f}% within 2 s, median "
              f"{x['median_s']} s, {x['never_acquired']} of {x['runs']} never acquired")
    for name, ok in checks.items():
        print(f"  R2a tolerance, {name}: {'PASS' if ok else 'FAIL'}")
    out["R2a_tolerance"] = {k: ("PASS" if v else "FAIL") for k, v in checks.items()}
    out["seeds"] = list(seeds)
    return out


def fps(times=5):
    """The window's entry, run() alone on this machine, one at a time: throughput with nothing
    else of ours running. Whether the machine was otherwise quiet is for the caller to state."""
    sc = fs.annexure_default()
    rates = [fs.run(sc)["fps"] for _ in range(times)]
    print(f"{sc.name}: {', '.join(f'{v:.1f}' for v in rates)} FPS; median "
          f"{statistics.median(rates):.1f}")
    return rates


def main(argv=None):
    global WORKERS
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--seeds", choices=SEEDS, default="tune")
    ap.add_argument("--arms", default=",".join(ARMS), help="comma-separated, from A, B, T0")
    ap.add_argument("--write", action="store_true",
                    help="write baseline/annexure_default.json; report seeds only")
    ap.add_argument("--reproduce", choices=REPRODUCTION_SEEDS,
                    help="R2a and R2b beside the study instead of the grid")
    ap.add_argument("--out", metavar="FILE",
                    help="where to write the JSON of --reproduce or of a grid run; never the baseline")
    ap.add_argument("--workers", type=int, default=WORKERS,
                    help=f"worker processes (default {WORKERS}); fewer when the machine is shared")
    ap.add_argument("--with-reproduction", metavar="FILE",
                    help="with --write: a --reproduce study JSON to store beside the grid")
    ap.add_argument("--shape", choices=("gaussian", "square"), default="gaussian",
                    help="beacon shape (default: gaussian)")
    ap.add_argument("--flux-match", action="store_true",
                    help="match a square beacon's total light to the Gaussian")
    ap.add_argument("--fps", action="store_true", help="throughput of the window's entry")
    ap.add_argument("--quick", action="store_true",
                    help="smoke test: one 2 s run per arm on seed 0; writes nothing")
    a = ap.parse_args(argv)
    if a.flux_match and a.shape != "square":
        ap.error("--flux-match requires --shape square")
    if a.shape != "gaussian":
        if not a.out:
            ap.error("--shape square requires --out FILE; the published Gaussian record is protected")
        if Path(a.out).resolve() == OUT.resolve():
            ap.error("a non-default shape cannot write baseline/annexure_default.json")
    WORKERS = max(1, a.workers)
    if a.fps:
        fps()
        return 0
    if a.reproduce:
        res = reproduce(a.reproduce)
        if a.out:
            Path(a.out).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
            print(f"wrote {a.out}")
        return 0 if all(v == "PASS" for v in res["R2a_tolerance"].values()) else 1
    if a.quick:
        grid((0,), tuple(ARMS), duration_s=2.0)
        print("quick run: nothing written")
        return 0
    arms = tuple(x.strip() for x in a.arms.split(","))
    if a.write and (a.seeds != "report" or sorted(arms) != sorted(ARMS)):
        # the baseline is the registered record: every arm, on the report seeds, or nothing
        raise SystemExit(f"--write needs --seeds report and every arm, {', '.join(ARMS)}")
    reproduction = None
    if a.with_reproduction:
        reproduction = json.loads(Path(a.with_reproduction).read_text(encoding="utf-8"))
        study = list(REPRODUCTION_SEEDS["study"])
        if (reproduction.get("seeds") != study
                or any(len(reproduction.get(k, {}).get("per_seed_s", [])) != len(study)
                       for k in ("R2a", "R2b"))):
            raise SystemExit(f"{a.with_reproduction} is not a --reproduce study result on "
                             f"seeds 0..119; only that one is stored beside the grid")
    result = grid(SEEDS[a.seeds], arms, write=a.write, reproduction=reproduction,
                  shape=a.shape, flux_match=a.flux_match, out=a.out)
    if a.out:
        if not a.write:
            Path(a.out).write_text(json.dumps({"target": {"shape": a.shape,
                                                            "flux_match": a.flux_match},
                                               "seeds": list(SEEDS[a.seeds]), "arms": result},
                                              indent=1, allow_nan=False) + "\n", encoding="utf-8")
            print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
