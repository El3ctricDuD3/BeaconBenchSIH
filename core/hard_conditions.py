"""TASK-A12: low light, jitter at 20 px/frame and impulse noise, across the four motions.

    python hard_conditions.py                          # tuning seeds 0 to 9, a few minutes
    python hard_conditions.py --seeds report           # seeds 10 to 19: run once, at the end
    python hard_conditions.py --set Detector.NAME=VALUE --out FILE.json
    python hard_conditions.py --quick                  # one short cell per condition; writes nothing
    python hard_conditions.py --grid --set ...         # the guard: the published grid under --set
    python hard_conditions.py --seeds report --detector cnn   # every cell on another detector (A17)

The published grid has one scenario per condition, on one motion and one seed. The audit
failed each condition across motions and seeds, so a fix is judged here on a matrix: every
condition on the four mandatory motions (straight, circular, figure 8, random), ten seeds
each, plus the hand-written 2% impulse case of core/test_scenario_io.py (IMP-1). A cell
"holds" when it meets the four machine-independent targets.

`--set` changes one class attribute of core/fsoc_spike.py for the run, so each candidate is
measured alone with the same script; an attribute the code does not have is refused.

`--grid` is the guard every candidate must pass: it runs the 12 scenarios of
fsoc_spike.scenarios() and the external-source rehearsal, the 13 lines verify.py compares, under
the same `--set`, and lists every value that differs from baseline/scenario_baseline.json at the
precision verify.py reads. A scenario that meets its four targets in the baseline and no longer
does is a REGRESSION. With no `--set` it must list nothing.
"""

import argparse
import json
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402

MOTIONS = ("straight", "circular", "figure8", "random")
# Each as its published scenario defines it (fsoc_spike.scenarios()), plus the audit's second
# low-light row at the default noise.
CONDITIONS = {
    "lowlight, noise 10": dict(atmosphere="lowlight", noise_sigma=10),
    "lowlight, noise 6": dict(atmosphere="lowlight", noise_sigma=6),
    "jitter 20 px/frame": dict(noise_sigma=8, jitter_px=20.0),
    "salt and pepper 10%": dict(noise_sigma=8, salt_pepper=0.10),
}
# core/test_scenario_io.py, test_impulse_noise_below_the_annexure_maximum_...: as written there
IMP1 = dict(motion="figure8", atmosphere="rain", noise_sigma=15.0, salt_pepper=0.02,
            poisson=True, jitter_px=6.0, platform_wobble_px=4.0, spot_px=7.0,
            duration_s=6.0, induce_loss_at_s=3.0, seed=42, fov_x_deg=4.0, width=800,
            height=600, max_slew_deg_s=8.0)
SEEDS = {"tune": tuple(range(10)), "report": tuple(range(10, 20))}
BASELINE = ROOT / "baseline" / "scenario_baseline.json"
# verify.py's field, run()'s key, and the decimals fsoc_spike.fmt() prints, which verify.py parses
GRID_FIELDS = (("acq", "acq_s", 2), ("err", "err_mean_px", 2), ("p95", "err_p95_px", 2),
               ("max", "err_max_px", 2), ("loss", "loss_pct", 2), ("reacq", "reacq_s", 2),
               ("sat", "sat_pct", 1),
               # TASK-A24, as fmt() prints them and verify.py parses them
               ("loss_visible", "loss_visible_pct", 2),
               ("reacq_reappear", "reacq_from_reappearance_s", 3))


def holds(r):
    return (r["acq_s"] is not None and r["acq_s"] <= fs.TARGETS["acq_s"]
            and r["err_mean_px"] <= fs.TARGETS["err_mean_px"]
            and r["loss_pct"] < fs.TARGETS["loss_pct"]
            and (r["reacq_s"] is None or r["reacq_s"] <= fs.TARGETS["reacq_s"]))


def holds_visible(r):
    """holds(), with loss and re-acquisition scored as verdict() scores them since TASK-A24."""
    reacq = fs.scored_reacq(r)
    return (r["acq_s"] is not None and r["acq_s"] <= fs.TARGETS["acq_s"]
            and r["err_mean_px"] <= fs.TARGETS["err_mean_px"]
            and fs.scored_loss(r) < fs.TARGETS["loss_pct"]
            and (reacq is None or reacq <= fs.TARGETS["reacq_s"]))


def apply(overrides):
    for target, value in overrides:
        cls, attr = target.split(".")
        owner = getattr(fs, cls)
        if not hasattr(owner, attr):
            raise SystemExit(f"--set {target}: fs.{cls} has no attribute {attr}")
        current = getattr(owner, attr)
        if isinstance(current, bool):
            # bool("False") is True, and a misspelled switch must not quietly read as False: true/false or 1/0 only
            if value.strip().lower() not in ("true", "false", "1", "0"):
                print(f"--set {target}={value}: a switch takes true or false (or 1 or 0)", file=sys.stderr)
                raise SystemExit(2)
            setattr(owner, attr, value.strip().lower() in ("true", "1"))
        else:
            setattr(owner, attr, type(current)(value))


def job(args):
    overrides, label, kw = args
    apply(overrides)
    r = fs.run(fs.Scenario(label, **kw))
    return label, {**{k: r[k] for k in ("err_mean_px", "err_p95_px", "err_max_px", "loss_pct",
                                       "acq_s", "reacq_s", "loss_visible_pct",
                                       "reacq_from_reappearance_s")},
                   "holds_visible": holds_visible(r)}, holds(r)


def grid_job(args):
    overrides, i = args
    apply(overrides)
    grid = fs.scenarios()
    if i < len(grid):
        r = fs.run(grid[i])
    else:
        # fsoc_spike.main()'s external-source rehearsal, the 13th line verify.py compares
        sc = fs.Scenario("prerendered handoff", motion="figure8", atmosphere="haze",
                         noise_sigma=10, seed=7)
        gen = fs.SceneFrameSource(sc)
        frames, truths = [], []
        for k in range(int(sc.duration_s * fs.FPS_NOMINAL)):
            frames.append(gen.frame(k * fs.DT, 0.0, 0.0))
            truths.append(gen.truth(k * fs.DT))
        ext = fs.ArrayFrameSource(frames, truths)
        ext.visible = fs.visibility(gen)     # as fsoc_spike.main() declares it (TASK-A24)
        r = fs.run(sc, source=ext)
    got = {f: None if r[key] is None else float(f"{r[key]:.{nd}f}") for f, key, nd in GRID_FIELDS}
    got["det_met"] = float(holds_count(got))
    return r["scenario"], got


def holds_count(s):
    """verify.det_met: how many of the four machine-independent targets a grid line meets, loss
    and re-acquisition scored on TASK-A24's pair where the line has it."""
    loss = s["loss"] if s.get("loss_visible") is None else s["loss_visible"]
    reacq = s["reacq"] if s.get("reacq_reappear") is None else s["reacq_reappear"]
    return ((s["acq"] is not None and s["acq"] <= fs.TARGETS["acq_s"])
            + (s["err"] <= fs.TARGETS["err_mean_px"]) + (loss < fs.TARGETS["loss_pct"])
            + (reacq is None or reacq <= fs.TARGETS["reacq_s"]))


def guard(overrides, out=None):
    """The grid under `overrides` against the committed baseline. Returns the regression count."""
    base = json.loads(BASELINE.read_text(encoding="utf-8"))["scenarios"]
    with ProcessPoolExecutor(max_tasks_per_child=1) as ex:
        rows = list(ex.map(grid_job, [(overrides, i) for i in range(len(fs.scenarios()) + 1)]))
    moved, regressions = 0, 0
    for name, got in rows:
        want = base[name]
        diff = [f"{f} {want[f]} -> {got[f]}" for f, _, _ in GRID_FIELDS if want[f] != got[f]]
        tag = ""
        if want["det_met"] == 4 and got["det_met"] < 4:
            tag, regressions = "  REGRESSION", regressions + 1
        elif want["det_met"] < 4 and got["det_met"] == 4:
            tag = "  now meets 4 of 4"
        if want["det_met"] != got["det_met"]:
            diff.append(f"det_met {want['det_met']:.0f} -> {got['det_met']:.0f}")
        if diff:
            moved += 1
            print(f"{name:<34} {'; '.join(diff)}{tag}")
    grid = [(n, g) for n, g in rows if n != "prerendered handoff"]
    held = sum(g["det_met"] == 4 for _, g in grid)
    worst = next(g for n, g in grid if n.startswith("WORST CASE"))
    print(f"\n{moved} of {len(rows)} lines moved; {regressions} regression(s); grid {held} of "
          f"{len(grid)}; worst case meets {worst['det_met']:.0f} of 4 ("
          f"{'still fails' if worst['det_met'] < 4 else 'NO LONGER FAILS'}); "
          f"overrides {overrides or 'none'}")
    if out:
        out.write_text(json.dumps({"overrides": overrides, "grid": dict(rows)}, indent=1) + "\n",
                       encoding="utf-8")
        print(f"wrote {out}")
    return regressions


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--seeds", choices=SEEDS, default="tune")
    ap.add_argument("--set", action="append", default=[], metavar="Class.ATTR=VALUE")
    ap.add_argument("--quick", action="store_true", help="one 2 s cell per condition; writes nothing")
    ap.add_argument("--out", type=Path, help="write the cells as JSON here")
    ap.add_argument("--detector", choices=fs.DETECTORS, default="classical",
                    help="the spot detector every cell runs (TASK-A17); --grid ignores it")
    ap.add_argument("--workers", type=int, default=None,
                    help="worker processes for the cells (default: one per CPU)")
    ap.add_argument("--grid", action="store_true",
                    help="run the published grid under --set against the baseline instead")
    args = ap.parse_args(argv)
    overrides = [tuple(s.split("=", 1)) for s in args.set]
    apply(overrides)   # refuse a bad --set before starting any work
    if args.grid:
        return 1 if guard(overrides, args.out) else 0

    seeds = SEEDS[args.seeds][:1] if args.quick else SEEDS[args.seeds]
    motions = MOTIONS[:1] if args.quick else MOTIONS
    extra = {"duration_s": 2.0} if args.quick else {}
    det = {"detector": args.detector}
    jobs = [(overrides, f"{cond} | {m} | {s}", {**kw, "motion": m, "seed": s, **det, **extra})
            for cond, kw in CONDITIONS.items() for m in motions for s in seeds]
    jobs.append((overrides, "IMP-1 | figure8 | 42", {**IMP1, **det, **extra}))
    # one process per run: --set patches the module, and a worker must not carry it further
    with ProcessPoolExecutor(max_workers=args.workers, max_tasks_per_child=1) as ex:
        cells = list(ex.map(job, jobs))

    print(f"{'condition':<24}{'motion':<10}{'hold':>8}{'mean px, median':>18}{'loss %, median':>17}")
    for cond in [*CONDITIONS, "IMP-1"]:
        for m in (motions if cond != "IMP-1" else ("figure8",)):
            rs = [(r, h) for label, r, h in cells if label.startswith(f"{cond} | {m} |")]
            print(f"{cond:<24}{m:<10}{sum(h for _, h in rs):>4} of {len(rs):<2}"
                  f"{statistics.median(r['err_mean_px'] for r, _ in rs):>15.2f}"
                  f"{statistics.median(r['loss_pct'] for r, _ in rs):>16.2f}")
    total = sum(h for _, _, h in cells)
    print(f"\n{total} of {len(cells)} cells hold; seeds {args.seeds}; overrides {overrides or 'none'}; "
          f"detector {args.detector}")
    print(f"{sum(r['holds_visible'] for _, r, _ in cells)} of {len(cells)} hold with loss on visible "
          f"frames and re-acquisition from reappearance, as verdict() scores them (TASK-A24)")
    if args.quick:
        # 2 s cells end before every forced dropout (10 s, and 3 s for IMP-1), so a quick "hold"
        # has not met the part of the run where these conditions failed
        print("quick run: 2 s cells, before any forced dropout; a smoke test, not a result; "
              "nothing written")
    elif args.out:
        args.out.write_text(json.dumps({"seeds": args.seeds, "overrides": overrides,
                                        "detector": args.detector,
                                        "cells": [{"cell": label, **r, "holds": h}
                                                  for label, r, h in cells]}, indent=1) + "\n",
                            encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
