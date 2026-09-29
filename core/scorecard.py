"""TASK-A21: the scorecard, 100 random starts in each of the 12 scenarios, every target with a 95% interval.

    python scorecard.py                                     # tuning seeds 0 to 9, all 12; prints
    python scorecard.py --seeds report --write --workers 8  # held-out seeds 5000 to 5099, once, on lane A's go
    python scorecard.py --scenarios 0,10                    # a subset on the tuning seeds, to time it
    python scorecard.py --quick                             # 12 short runs on seed 0; writes nothing

Pre-registered in tasks/TASK-A21.md before any held-out run. Each of the twelve scenarios of
fsoc_spike.scenarios() runs with its target starting at a random point on the 2000 x 2000 screen
(initial_target_location "random", the annexure's default), found by the application's own
search (fsoc_spike.make_acquisition, which run() calls), then tracked. A seed draws the start and
every other random stream of its run, so the twelve runs on one seed share a start and are not
independent: the independence unit is the start, and n is the number of starts.

Loss and re-acquisition are reported both ways, as Nilay decided on 28 Sept: first, loss on the
beacon's visible frames after the first lock, and re-acquisition from its reappearance after the
forced blackout; beside them, run()'s own, loss over all frames and re-acquisition from the loss
declaration. The first pair is read from the core's result once TASK-A24 has merged, and is
computed here from performance_log.trace()'s per-frame rows until then; when both exist they are
compared, and every disagreement is counted in the record.

Intervals: Wilson 95% for a fraction of independent runs (one scenario, one run per start); a
percentile bootstrap for a mean, and for a fraction pooled over scenarios a bootstrap over the
starts, so runs that share a start are resampled together. The resampling seed is BOOT_SEED.
"""

import argparse
import dataclasses
import json
import math
import platform
import statistics
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from reporting.performance_log import trace  # noqa: E402

# The held-out seeds are named in tasks/TASK-A21.md, where their absence from every earlier
# commit is recorded. The tuning seeds were already seen.
SEEDS = {"tune": tuple(range(10)), "report": tuple(range(5000, 5100))}
# The published grid's failure boundary on main 626e358: the three scenarios meeting fewer than
# 4 of the 4 machine-independent targets in baseline/scenario_baseline.json. They go last.
BOUNDARY = ("random walk, lowlight", "jitter 20px/frame (max)", "WORST CASE all-max")
BLACKOUT_HALF_S = 0.45   # SceneFrameSource.frame(): occluded when abs(t - induce_loss_at_s) < 0.45
# TASK-A24's result keys, once merged, and the names this file records them under
CORE_KEYS = {"loss_visible_pct": "loss_visible_pct",
             "reacq_from_reappearance_s": "reacq_reappear_s"}
TARGETS = ("acquisition", "error", "loss", "reacquisition")
BOOT_SEED, BOOT_REPS = 2921, 10000
Z95 = 1.959964
QUICK = {"duration_s": 3.0, "induce_loss_at_s": 1.5}   # short, with the blackout inside it
OUT_JSON = ROOT / "baseline" / "scorecard.json"
OUT_TABLE = ROOT / "baseline" / "scorecard.md"
RUN_COLUMNS = ("scenario", "seed", "motion", "start_px", "acq_s", "err_mean_px", "err_p95_px",
               "err_max_px", "loss_visible_pct", "loss_all_pct", "reacq_reappear_s",
               "reacq_declared_s", "reacq_status", "source")


def visible_measures(sc, rows):
    """TASK-A24's two measures from per-frame rows, for a core that does not return them yet.

    Loss: of the frames from the first lock on where the beacon is visible (outside the forced
    blackout), the percentage not locked; None when the run never locks. Re-acquisition: from the
    first visible frame after the blackout to the first locked frame at or after it; None when
    the run has no blackout or never locks after it, and the status says which.
    """
    occ = [abs(x["time_s"] - sc.induce_loss_at_s) < BLACKOUT_HALF_S for x in rows]
    first = next((i for i, x in enumerate(rows) if x["locked"]), None)
    loss = None
    if first is not None:
        seen = [x["locked"] for i, x in enumerate(rows) if i >= first and not occ[i]]
        loss = 100.0 * seen.count(False) / len(seen) if seen else None
    back = next((i for i in range(1, len(rows)) if occ[i - 1] and not occ[i]), None)
    if back is None:
        return loss, None, "no blackout"
    relock = next((i for i in range(back, len(rows)) if rows[i]["locked"]), None)
    if relock is None:
        return loss, None, "never re-locked"
    status = "first lock after the blackout" if first >= back else "measured"
    return loss, rows[relock]["time_s"] - rows[back]["time_s"], status


def _num(v, nd=4):
    """A value JSON can hold, rounded: None for a run with nothing to measure, never NaN."""
    if v is None or v != v or v in (float("inf"), float("-inf")):
        return None
    return round(float(v), nd)


def measure(sc, radius_px=None):
    """One run of the application's loop, reduced to what the scorecard and the envelope report.

    trace() is run() recording every frame, value for value (test_trace_matches_core_run). Both
    search switches are set on every call, so a reused worker inherits nothing.
    """
    fs.Acquisition.STUDY = False
    fs.Acquisition.ENABLED = True
    r = trace(sc)
    rows = r["rows"]
    loss_v, reacq_v, status = visible_measures(sc, rows)
    raw = {"loss_visible_pct": loss_v, "reacq_reappear_s": reacq_v}
    source, disagree = "trace rows", []
    for key, ours in CORE_KEYS.items():
        if key in r:
            source = "core"
            a, b = r[key], raw[ours]
            if (a is None) != (b is None) or (a is not None and abs(a - b) > 1e-6):
                disagree.append(f"{ours}: core {a}, rows {b}")
            raw[ours] = a
    t = fs.TARGETS
    lv, rv = raw["loss_visible_pct"], raw["reacq_reappear_s"]
    meets = {  # the primary measures, judged on unrounded values
        "acquisition": r["acq_s"] is not None and r["acq_s"] <= t["acq_s"],
        "error": r["err_mean_px"] == r["err_mean_px"] and r["err_mean_px"] <= t["err_mean_px"],
        "loss": lv is not None and lv < t["loss_pct"],
        "reacquisition": status == "no blackout" if rv is None else rv <= t["reacq_s"]}
    strict = {  # run()'s own loss and re-acquisition, judged as verdict() judged them at 626e358
        **{k: meets[k] for k in ("acquisition", "error")},
        "loss": r["loss_pct"] < t["loss_pct"],
        "reacquisition": r["reacq_s"] is None or r["reacq_s"] <= t["reacq_s"]}
    start = fs.initial_target_px(sc)
    m = {"scenario": sc.name, "seed": sc.seed, "motion": sc.motion,
         "start_px": None if start is None else [round(start[0], 1), round(start[1], 1)],
         "acq_s": _num(r["acq_s"]), "err_mean_px": _num(r["err_mean_px"]),
         "err_p95_px": _num(r["err_p95_px"]), "err_max_px": _num(r["err_max_px"]),
         "loss_visible_pct": _num(lv), "loss_all_pct": _num(r["loss_pct"]),
         "reacq_reappear_s": _num(rv), "reacq_declared_s": _num(r["reacq_s"]),
         "reacq_status": status, "source": source, "disagree": disagree,
         "meets": meets, "meets_strict": strict}
    if radius_px is not None:
        # the handover hook: frames whose tracking error is inside a fine-pointing capture radius
        inside = [x["error_px"] is not None and x["error_px"] <= radius_px for x in rows]
        first_in = next((x["time_s"] for x, ok in zip(rows, inside) if ok), None)
        m["inside_radius_pct"] = _num(100.0 * sum(inside) / len(rows))
        m["first_inside_s"] = _num(first_in)
    return m


def _job(args):
    i, sc, radius_px = args
    return i, measure(sc, radius_px)


def run_all(scs, workers, radius_px=None):
    """Every scenario in worker processes; results in the order given, and the wall time."""
    out, t0, step = [None] * len(scs), time.time(), max(1, len(scs) // 10)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        jobs = [(i, sc, radius_px) for i, sc in enumerate(scs)]
        for done, (i, m) in enumerate(ex.map(_job, jobs, chunksize=1), 1):
            out[i] = m
            if done % step == 0 and len(scs) >= 50:
                print(f"  {done} of {len(scs)} runs, {time.time() - t0:.0f} s", flush=True)
    return out, time.time() - t0


def wilson(k, n):
    """Wilson score 95% interval for k of n independent runs."""
    if n == 0:
        return None
    p, z2 = k / n, Z95 * Z95
    d = 1.0 + z2 / n
    c = (p + z2 / (2 * n)) / d
    h = Z95 * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def boot_ci(values):
    """Percentile bootstrap 95% interval of the mean, BOOT_REPS resamples from BOOT_SEED."""
    v = np.asarray(values, dtype=float)
    if v.size == 0:
        return None
    idx = np.random.default_rng(BOOT_SEED).integers(0, v.size, size=(BOOT_REPS, v.size))
    means = v[idx].mean(axis=1)
    return [round(float(np.percentile(means, 2.5)), 4), round(float(np.percentile(means, 97.5)), 4)]


def frac(k, n):
    return {"k": int(k), "n": n, "rate": round(k / n, 4) if n else None, "wilson95": wilson(k, n)}


def dist(values):
    v = [x for x in values if x is not None]
    if not v:
        return {"n": 0, "mean": None, "ci95": None, "p95": None, "max": None}
    a = np.asarray(v, dtype=float)
    return {"n": len(v), "mean": round(float(a.mean()), 4), "ci95": boot_ci(a),
            "p95": round(float(np.percentile(a, 95)), 4), "max": round(float(a.max()), 4)}


TESTS = {**{t: (lambda m, t=t: m["meets"][t]) for t in TARGETS},
         "all_four": lambda m: all(m["meets"].values()),
         "loss_all_frames": lambda m: m["meets_strict"]["loss"],
         "reacq_from_declaration": lambda m: m["meets_strict"]["reacquisition"],
         "all_four_strict": lambda m: all(m["meets_strict"].values())}
DISTS = ("acq_s", "err_mean_px", "loss_visible_pct", "loss_all_pct", "reacq_reappear_s",
         "reacq_declared_s")


def summarize(runs):
    """One scenario: one run per start, so each fraction has a Wilson interval over n starts."""
    n = len(runs)
    s = {"n_starts": n, **{key: frac(sum(test(m) for m in runs), n) for key, test in TESTS.items()}}
    s.update({key: dist([m[key] for m in runs]) for key in DISTS})
    s["never_acquired"] = sum(m["acq_s"] is None for m in runs)
    s["reacq_status"] = dict(Counter(m["reacq_status"] for m in runs))
    if "inside_radius_pct" in runs[0]:
        s["inside_radius_pct"] = dist([m["inside_radius_pct"] for m in runs])
        s["first_inside_s"] = dist([m["first_inside_s"] for m in runs])
    return s


def pooled(runs):
    """Fractions over scenarios that share starts: n is the starts, the interval a bootstrap
    over them (each start carries all of its runs)."""
    by_seed = {}
    for m in runs:
        by_seed.setdefault(m["seed"], []).append(m)
    seeds = sorted(by_seed)
    out = {"n_starts": len(seeds), "runs": len(runs)}
    for key, test in TESTS.items():
        k = sum(test(m) for m in runs)
        per_start = [statistics.fmean(test(m) for m in by_seed[s]) for s in seeds]
        out[key] = {"k": int(k), "runs": len(runs), "rate": round(k / len(runs), 4),
                    "start_bootstrap95": boot_ci(per_start)}
    return out


def git_info():
    """The commit measured, and whether its tracking code is origin/main's."""
    def git(*args):
        try:
            p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return None, None
        return p.returncode, p.stdout.strip()
    rc_h, head = git("rev-parse", "HEAD")
    rc_m, main = git("rev-parse", "origin/main")
    rc, _ = git("diff", "--quiet", "origin/main", "HEAD", "--", "core/fsoc_spike.py", "reporting/")
    return {"head": head if rc_h == 0 else None, "origin_main": main if rc_m == 0 else None,
            "tracking_code_is_origin_main": {0: True, 1: False}.get(rc)}


def machine():
    return (f"{platform.processor()} / {platform.system()} {platform.release()} / "
            f"Python {platform.python_version()}")


def _pct(f, key="wilson95"):
    lo, hi = f[key]
    k, n = f["k"], f.get("n", f.get("runs"))
    return f"{k}/{n} [{100 * lo:.0f}, {100 * hi:.0f}]"


def _dist_txt(d, nd=2, never=None):
    if not d["n"]:
        return "-"
    lo, hi = d["ci95"]
    txt = f"{d['mean']:.{nd}f} [{lo:.{nd}f}, {hi:.{nd}f}] / {d['p95']:.{nd}f} / {d['max']:.{nd}f}"
    return txt + (f"; never {never}" if never else "")


def table(summary, pool, head):
    lines = [head, "",
             "Fractions: runs meeting the target of n (one run per start) [Wilson 95%, %]; pooled "
             "rows: of all their runs, [bootstrap over the starts, 95%, %]. Distributions: mean "
             "[bootstrap 95%] / p95 / max over the runs that have the value. Loss and "
             "re-acquisition first on the visible frames after the first lock and from the "
             "beacon's reappearance; in brackets, over all frames and from the loss declaration.",
             "",
             "| Scenario | n | Acquisition <= 2 s | Acquisition s | Error <= 10 px | Error px | "
             "Loss < 5% on visible frames (all frames in brackets) | Loss %, visible | "
             "Re-acq <= 1 s from reappearance (from declaration in brackets) | "
             "Re-acq s from reappearance | All four, scored pair (strict in brackets) |",
             "|" + "---|" * 11]
    for name, s in summary.items():
        lines.append(
            f"| {name} | {s['n_starts']} | {_pct(s['acquisition'])} | "
            f"{_dist_txt(s['acq_s'], never=s['never_acquired'])} | {_pct(s['error'])} | "
            f"{_dist_txt(s['err_mean_px'])} | {_pct(s['loss'])} ({s['loss_all_frames']['k']}) | "
            f"{_dist_txt(s['loss_visible_pct'])} | {_pct(s['reacquisition'])} "
            f"({s['reacq_from_declaration']['k']}) | {_dist_txt(s['reacq_reappear_s'], 3)} | "
            f"{_pct(s['all_four'])} ({s['all_four_strict']['k']}) |")
    for name, p in pool.items():
        b = "start_bootstrap95"
        lines.append(
            f"| {name}, pooled ({p['runs']} runs) | {p['n_starts']} starts | "
            f"{_pct(p['acquisition'], b)} | - | {_pct(p['error'], b)} | - | "
            f"{_pct(p['loss'], b)} ({p['loss_all_frames']['k']}) | - | "
            f"{_pct(p['reacquisition'], b)} ({p['reacq_from_declaration']['k']}) | - | "
            f"{_pct(p['all_four'], b)} ({p['all_four_strict']['k']}) |")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--seeds", choices=SEEDS, default="tune")
    ap.add_argument("--write", action="store_true",
                    help="write baseline/scorecard.json and scorecard.md; the report seeds only")
    ap.add_argument("--workers", type=int, default=4,
                    help="worker processes: 4 while the machine is shared, 8 for the held-out run")
    ap.add_argument("--scenarios", help="comma-separated indices into fsoc_spike.scenarios()")
    ap.add_argument("--capture-radius-px", type=float,
                    help="the handover hook: also report the frames within this tracking error")
    ap.add_argument("--quick", action="store_true",
                    help="smoke test: 12 short runs on tuning seed 0; writes nothing")
    a = ap.parse_args(argv)
    grid = fs.scenarios()
    names = [sc.name for sc in grid]
    if any(b not in names for b in BOUNDARY):
        raise SystemExit(f"a boundary scenario is missing from fsoc_spike.scenarios(): {BOUNDARY}")
    if (a.seeds == "report") != a.write:
        raise SystemExit("the held-out seeds run once, to write the record: --seeds report and "
                         "--write go together")
    if a.write and (a.quick or a.scenarios):
        raise SystemExit("--write records the pre-registered run: all 12 scenarios, full length")
    idx = range(len(grid)) if not a.scenarios else [int(i) for i in a.scenarios.split(",")]
    seeds = (0,) if a.quick else SEEDS[a.seeds]
    radius = a.capture_radius_px
    if a.quick and radius is None:
        radius = 5.0   # a placeholder that exercises the hook, not a cited radius
    jobs = [dataclasses.replace(grid[i], initial_target_location="random", seed=s,
                                **(QUICK if a.quick else {})) for i in idx for s in seeds]
    started = time.strftime("%Y-%m-%d %H:%M:%S")
    runs, wall = run_all(jobs, a.workers, radius)
    by_name = {}
    for m in runs:
        by_name.setdefault(m["scenario"], []).append(m)
    chosen = [names[i] for i in idx]
    order = [n for n in chosen if n not in BOUNDARY] + [n for n in BOUNDARY if n in chosen]
    summary = {n: summarize(by_name[n]) for n in order}
    pool = {}
    if len(order) == len(grid):
        inside = [m for m in runs if m["scenario"] not in BOUNDARY]
        pool = {f"the {len(grid) - len(BOUNDARY)} inside the published envelope": pooled(inside),
                f"all {len(grid)}": pooled(runs)}
    sources = dict(Counter(m["source"] for m in runs))
    disagree = [f"{m['scenario']}, seed {m['seed']}: {d}" for m in runs for d in m["disagree"]]
    per_run = wall * a.workers / len(runs)
    head = (f"TASK-A21 scorecard: {len(order)} scenario(s) x {len(seeds)} random start(s), seeds "
            f"{seeds[0]}..{seeds[-1]}; measures from {sources}; {len(runs)} runs in {wall:.0f} s "
            f"on {a.workers} workers")
    print(table(summary, pool, head))
    print(f"\ntiming: {per_run:.1f} s per run per worker on this machine as loaded; 1,200 runs "
          f"would take about {1200 * per_run / 8 / 60:.0f} min on 8 workers at that rate")
    print(f"core and trace rows disagree on {len(disagree)} value(s)")
    for line in disagree[:20]:
        print(f"  {line}")
    if radius is not None:
        print(f"handover hook: capture radius {radius:g} px"
              f"{' (placeholder: exercises the hook, not a result)' if a.quick else ''}")
    if a.quick:
        print("quick run: 3 s runs with the blackout at 1.5 s on tuning seed 0; a smoke test, "
              "not a result; nothing written")
        return 0
    if a.write:
        doc = {"generator": "core/scorecard.py --seeds report --write",
               "pre_registration": "tasks/TASK-A21.md",
               "commit": git_info(), "started": started, "wall_s": round(wall, 1),
               "workers": a.workers, "machine": machine(),
               "seeds": list(seeds), "independence_unit": (
                   "the start: the 12 runs on one seed share their start and every other random "
                   "stream, so each scenario has n = 100 independent starts and a pooled row has "
                   "n = 100 starts, not 1,200"),
               "definitions": {
                   "acquisition": "first lock <= 2 s from the start of the run, search included",
                   "error": "run()'s mean tracking error over locked frames <= 10 px",
                   "loss": "unlocked share of the visible frames after the first lock < 5% "
                           "(TASK-A24 (a)); loss_all_frames is run()'s, over all frames",
                   "reacquisition": "first visible frame after the forced blackout to the first "
                                    "locked frame at or after it <= 1 s (TASK-A24 (b)); "
                                    "reacq_from_declaration is run()'s",
                   "fps": "not reported: a throughput figure from this harness is not a claim"},
               "measure_source": sources, "core_rows_disagreements": disagree,
               "capture_radius_px": radius, "scenarios": summary, "pooled": pool,
               "runs": {"columns": list(RUN_COLUMNS) + (
                   ["inside_radius_pct", "first_inside_s"] if radius is not None else []),
                   "rows": [[m[c] for c in RUN_COLUMNS] + (
                       [m["inside_radius_pct"], m["first_inside_s"]] if radius is not None
                       else []) for m in runs]}}
        OUT_JSON.write_text(json.dumps(doc, indent=1, allow_nan=False) + "\n", encoding="utf-8")
        OUT_TABLE.write_text(table(summary, pool, f"# {head}") + "\n", encoding="utf-8")
        print(f"wrote {OUT_JSON} and {OUT_TABLE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
