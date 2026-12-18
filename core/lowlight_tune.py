"""TASK-A28: the tuning-seed harness for the low-light mode (TASK-A28's pre-registration).

    python core/lowlight_tune.py --workers 4 --out FILE.json          # classical, c1, c2 and c2ctl at 40 / 50
    python core/lowlight_tune.py --only c2@30 --classical FILE.json --out FILE2.json   # a fallback, classical reused
    python core/lowlight_tune.py --only c2 --match "noise 10 | random | 1"             # a smoke test

Tuning seeds 1 to 5 only: seed 0 is the published scenarios' and 10 to 19 are the report seeds. The 107 cells: the
four conditions of hard_conditions.py x 4 motions x 5 seeds (80), the 12 published scenarios at seeds 1 and 2 (24),
and the worst case at seeds 3 to 5 (3). It prints the pre-registered checks T1 to T5 for each configuration.
"""

import argparse
import dataclasses
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
import core.hard_conditions as hc  # noqa: E402
from core import lowlight_mode as lm  # noqa: E402

SEEDS = (1, 2, 3, 4, 5)
CONFIGS = {   # name: (dark qualifier, verifier gate, SNR_ON, SNR_OFF)
    "c1": (False, True, 40.0, 50.0), "c2": (True, True, 40.0, 50.0), "c2ctl": (True, False, 40.0, 50.0),
    "c2@30": (True, True, 30.0, 37.5), "c2@50": (True, True, 50.0, 62.5)}
DEFAULT = ("c1", "c2", "c2ctl")
ORDER = ("c2", "c2@30", "c2@50", "c1")   # the pre-registered order in which a configuration is frozen
FIELDS = ("err_mean_px", "err_max_px", "loss_pct", "acq_s", "reacq_s", "loss_visible_pct",
          "reacq_from_reappearance_s")


def cells():
    out = [fs.Scenario(f"{c} | {m} | {s}", **kw, motion=m, seed=s)
           for c, kw in hc.CONDITIONS.items() for m in hc.MOTIONS for s in SEEDS]
    pub = fs.scenarios()
    out += [dataclasses.replace(sc, name=f"PUB {sc.name} | {s}", seed=s) for sc in pub for s in SEEDS[:2]]
    worst = next(sc for sc in pub if sc.name.startswith("WORST"))
    return out + [dataclasses.replace(worst, name=f"PUB {worst.name} | {s}", seed=s) for s in SEEDS[2:]]


def met(r, scored):
    """How many of the four machine-independent targets a run meets, on the pair verdict() scores or strict."""
    loss = fs.scored_loss(r) if scored else r["loss_pct"]
    reacq = fs.scored_reacq(r) if scored else r["reacq_s"]
    return int((r["acq_s"] is not None and r["acq_s"] <= fs.TARGETS["acq_s"])
               + (r["err_mean_px"] <= fs.TARGETS["err_mean_px"]) + (loss < fs.TARGETS["loss_pct"])
               + (reacq is None or reacq <= fs.TARGETS["reacq_s"]))


def job(args):
    sc, name = args
    if name != "classical":
        dark, net, on, off = CONFIGS[name]
        fs.Detector.LOWLIGHT_MODE, fs.Detector.LOWLIGHT_DARK, fs.Detector.LOWLIGHT_NET = True, dark, net
        lm.LowLightDetector.SNR_ON, lm.LowLightDetector.SNR_OFF = on, off
    det = fs.make_detector(sc)
    r = fs.run(sc, detector=det)
    log = getattr(det, "log", [])
    return {"cell": sc.name, "config": name, **{k: r[k] for k in FIELDS},
            "holds": bool(hc.holds(r)), "met_strict": met(r, False), "met_scored": met(r, True),
            "engaged": sum(1 for row in log if row[4]), "detections": sum(1 for row in log if row[1] is not None),
            "events": [[e[0], e[1]] for e in getattr(det, "events", [])][:6]}


def family(cell):
    return "published 12 and worst case" if cell.startswith("PUB ") else cell.split(" | ")[0]


def report(res, names, log=print):
    by = {}
    for x in res:
        by.setdefault(x["config"], {})[x["cell"]] = x
    base = by["classical"]
    fams = sorted({family(c) for c in base})

    def hold(d, f=None):
        return sum(x["holds"] for c, x in d.items() if f is None or family(c) == f)

    log(f"{len(base)} cells; classical holds {hold(base)}: "
        + "; ".join(f"{f} {hold(base, f)} of {sum(family(c) == f for c in base)}" for f in fams))
    worst = sorted(c for c in base if c.startswith("PUB WORST"))
    passed = {}
    for n in names:
        got = by[n]
        gained = [c for c in base if got[c]["holds"] and not base[c]["holds"]]
        lost = [c for c in base if base[c]["holds"] and not got[c]["holds"]]
        t3 = [c for c in worst
              if got[c]["err_mean_px"] > base[c]["err_mean_px"] or got[c]["loss_pct"] > base[c]["loss_pct"]]
        t4 = [c for c in base if c.startswith("PUB ") and got[c]["met_scored"] < base[c]["met_scored"]]
        t5 = [c for c in base if got[c]["engaged"] == 0 and any(got[c][k] != base[c][k] for k in FIELDS)]
        ok = {"T1": len(gained) >= 8, "T2": not lost, "T3": not t3, "T4": not t4, "T5": not t5}
        passed[n] = all(ok.values())
        log(f"\n== {n}: holds {hold(got)} of {len(got)}, gained {len(gained)}, lost {len(lost)}; "
            + " ".join(f"{k} {'ok' if v else 'FAIL'}" for k, v in ok.items()))
        for f in fams:
            xs = [x for c, x in got.items() if family(c) == f]
            log(f"   {f:<28} holds {hold(got, f):>3}   cells engaged {sum(x['engaged'] > 0 for x in xs):>3} of "
                f"{len(xs):<3} engaged frames {sum(x['engaged'] for x in xs):>6} of "
                f"{sum(x['detections'] for x in xs)} detections")
        for c in worst:
            log(f"   {c:<34} err {base[c]['err_mean_px']:6.2f} to {got[c]['err_mean_px']:6.2f}   "
                f"loss {base[c]['loss_pct']:6.2f} to {got[c]['loss_pct']:6.2f}   engaged {got[c]['engaged']}")
        for label, bad in (("gained", gained), ("lost", lost), ("T3 worse", t3), ("T4 fewer targets", t4),
                           ("T5 differs though never engaged", t5)):
            if bad:
                log(f"   {label}: " + "; ".join(bad[:14]) + (" ..." if len(bad) > 14 else ""))
    pick = next((n for n in ORDER if passed.get(n)), None)
    log(f"\nFROZEN: {pick}" if pick else "\nNO CONFIGURATION IN THE PRE-REGISTERED ORDER MEETS T1 TO T5")
    return pick


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", nargs="+", choices=CONFIGS, help=f"default: {' '.join(DEFAULT)}")
    ap.add_argument("--match", nargs="+", metavar="TEXT", help="only the cells whose name contains one of these")
    ap.add_argument("--classical", type=Path, help="reuse the classical cells of an earlier --out file")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    names = list(args.only or DEFAULT)
    cs = [c for c in cells() if not args.match or any(m in c.name for m in args.match)]
    res = []
    if args.classical:
        keep = {c.name for c in cs}
        res = [x for x in json.loads(args.classical.read_text(encoding="utf-8"))["results"]
               if x["config"] == "classical" and x["cell"] in keep]
    jobs = [(sc, n) for n in ([] if args.classical else ["classical"]) + names for sc in cs]
    print(f"{time.strftime('%H:%M:%S')} {len(cs)} cells, {len(jobs)} runs, {args.workers} workers", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers, max_tasks_per_child=1) as ex:
        res += list(ex.map(job, jobs))
    print(f"{time.strftime('%H:%M:%S')} runs done", flush=True)
    pick = report(res, names)
    if args.out:
        args.out.write_text(json.dumps({"names": names, "results": res, "pick": pick}, indent=1, default=float)
                            + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
