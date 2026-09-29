"""TASK-A30: the tuning-seed and pointing harness for the feed-forward candidates and the reversal restart
(tasks/TASK-A30-prereg.md and its addendum 1).

    python core/feedforward_tune.py --workers 4 --out FILE.json          # tuning: off, then candidates 1 and 2 at gains 0.5, 0.75, 1.0
    python core/feedforward_tune.py --only c3a --off FILE.json --out F2.json    # the reversal restart, off cells reused
    python core/feedforward_tune.py --only c2@0.75 --match "platform linear"    # a smoke test
    python core/feedforward_tune.py --points --config c2@0.75 c3a --out FILE.json    # H3: pointing beside estimate error, off and on
    python core/feedforward_tune.py --diag                                # the pre-registration's diagnostic: three loop gains, no term

Tuning seeds 1 to 5 only: seed 0 is the published scenarios' and 10 to 19 are the report seeds. The 110 cells: the four
conditions of hard_conditions.py x 4 motions x 5 seeds (80), the 12 published scenarios at seeds 1 and 2 (24), the
compound worst case at seeds 3 to 5 (3) and "platform linear, 20 px/frame" at seeds 3 to 5 (3). Each run records the
estimate error (the tracker against the true beacon, run()'s) and the pointing error (the image centre against the true
beacon, on the same locked frames). Candidates 1 and 2 (the feed-forward, "c1@GAIN", "c2@GAIN") print the rule's L, W, P,
E and J; candidate 3 (the reversal restart, "c3a", "c3b", "c3c" for its pre-registered ladder of thresholds) prints T1 to T5.
"""

import argparse
import dataclasses
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

import core.fsoc_spike as fs  # noqa: E402
import core.hard_conditions as hc  # noqa: E402

SEEDS = (1, 2, 3, 4, 5)
REPORT_SEEDS = tuple(range(10, 20))
GAINS = (0.5, 0.75, 1.0)
CONFIGS = tuple(f"{k}@{g}" for k in ("c1", "c2") for g in GAINS)
C3 = {"c3a": (10.0, 12.0), "c3b": (12.0, 8.0), "c3c": (15.0, 6.0)}   # REVERSAL_MIN_PX, REVERSAL_TOL_PX, in the order they are tried
COMBOS = ("c3a+c2@1.0", "c3a+cf")   # information only, tuning seeds, not in any rule: candidate 3 with candidate 2; and (TASK-A30b) c3a with Tracker.REVERSAL_CONFIRM
ALL = CONFIGS + tuple(C3) + COMBOS
LOOP_GAINS = {"kp0.25": 0.25, "kp0.55 (shipped)": 0.55, "kp0.9": 0.9}      # the diagnostic's
REVERSALS = [10 + 20 * k for k in range(30)]    # frames at which the 20 px/frame linear platform turns back
COMPARED = ("est_mean", "est_p95", "est_max", "pt_mean", "pt_p95", "pt_max", "loss_pct", "acq_s", "reacq_s", "sat_pct",
            "loss_visible_pct", "reacq_from_reappearance_s")
TRK = []


class PointSource(fs.SceneFrameSource):
    """SceneFrameSource that notes, each time run() asks for the truth, when it did and how far the beacon is from the
    image centre: the boresight (pointing) error, on the frames the estimate error is taken on."""

    def __init__(self, sc):
        super().__init__(sc)
        self.centre = (sc.width / 2.0, sc.height / 2.0)
        self.seen = []       # (t, pointing error px, true x, true y)

    def truth(self, t):
        gt = super().truth(t)
        if gt is not None:
            self.seen.append((t, math.hypot(gt[0] - self.centre[0], gt[1] - self.centre[1]), gt[0], gt[1]))
        return gt


def met(r, scored):
    """How many of the four machine-independent targets a run meets, on the pair verdict() scores or strict."""
    loss = fs.scored_loss(r) if scored else r["loss_pct"]
    reacq = fs.scored_reacq(r) if scored else r["reacq_s"]
    return int((r["acq_s"] is not None and r["acq_s"] <= fs.TARGETS["acq_s"])
               + (r["err_mean_px"] <= fs.TARGETS["err_mean_px"]) + (loss < fs.TARGETS["loss_pct"])
               + (reacq is None or reacq <= fs.TARGETS["reacq_s"]))


def targets(x):
    """The six pass/fail readings of a record: the four machine-independent targets, loss and re-acquisition on both pairs."""
    lv, rr = x["loss_visible_pct"], x["reacq_from_reappearance_s"]
    loss_v = x["loss_pct"] if lv is None else lv
    reacq_v = x["reacq_s"] if rr is None else rr
    return {"acquisition": x["acq_s"] is not None and x["acq_s"] <= fs.TARGETS["acq_s"],
            "error": x["est_mean"] <= fs.TARGETS["err_mean_px"],
            "loss strict": x["loss_pct"] < fs.TARGETS["loss_pct"], "loss visible": loss_v < fs.TARGETS["loss_pct"],
            "re-acq strict": x["reacq_s"] is None or x["reacq_s"] <= fs.TARGETS["reacq_s"],
            "re-acq reappearance": reacq_v is None or reacq_v <= fs.TARGETS["reacq_s"]}


def set_config(cfg, kp=None):
    """The switches of a configuration: "off", "c1@GAIN" (candidate 1), "c2@GAIN" (candidate 2), "c3a", "c3b", "c3c", or
    two of them joined by "+" (information only, not a candidate of the pre-registration: "c3a+c2@1.0")."""
    parts = {p.partition("@")[0]: p.partition("@")[2] for p in cfg.split("+")}
    fs.Controller.FEEDFORWARD = "c1" in parts
    fs.Controller.FEEDFORWARD_GATED = "c2" in parts
    for k in ("c1", "c2"):
        if k in parts:
            fs.Controller.FEEDFORWARD_GAIN = float(parts[k])
    c3 = [k for k in parts if k in C3]
    fs.Tracker.REVERSAL_RESTART = bool(c3)
    fs.Tracker.REVERSAL_CONFIRM = "cf" in parts     # TASK-A30b: the guard, always set so that no config inherits it
    if c3:
        fs.Tracker.REVERSAL_MIN_PX, fs.Tracker.REVERSAL_TOL_PX = C3[c3[0]]
    if kp is not None:                       # the diagnostic: another proportional gain, feed-forward absent
        orig = fs.Controller.__init__

        def init(self, kp_=kp, ki=0.05, max_slew=fs.MAX_SLEW_DEG_S, deg_per_px=fs.DEG_PER_PX, dt=fs.DT):
            orig(self, kp_, ki, max_slew, deg_per_px, dt)
        fs.Controller.__init__ = init


def measure(sc, cfg, kp=None):
    if sc.searches:      # CodeRabbit on #111: a searching run hands over to a stage tracker this frame log does not follow
        raise ValueError(f"{sc.name}: a searching cell is not measured here (its hand-over tracker is not the one logged)")
    TRK.clear()
    set_config(cfg, kp)
    made_c, made_t, real_c, real_t = [], [], fs.make_controller, fs.make_tracker

    def make_tracker(s, dt):                 # the tracker run() gets, logged after each of its steps
        trk = real_t(s, dt)
        made_t.append(trk)
        step = trk.step

        def logged(z, snr):
            step(z, snr)
            TRK.append((bool(trk.locked), None if trk.x is None else (float(trk.x[0]), float(trk.x[1]))))
        trk.step = logged
        return trk
    fs.make_controller = lambda s, dt: made_c.append(real_c(s, dt)) or made_c[-1]
    fs.make_tracker = make_tracker
    src = PointSource(sc)
    r = fs.run(sc, source=src)
    est, pt, idx = [], [], []
    for t, p, gx, gy in src.seen:
        i = int(round(t * fs.FPS_NOMINAL))
        pos = TRK[i][1]
        est.append(math.hypot(pos[0] - gx, pos[1] - gy))
        pt.append(p)
        idx.append(i)
    est, pt, idx = np.array(est), np.array(pt), np.array(idx)
    assert len(est) and abs(est.mean() - r["err_mean_px"]) < 1e-9, "estimate error not reproduced from the frame log"
    rec = {"est_mean": r["err_mean_px"], "est_p95": r["err_p95_px"], "est_max": r["err_max_px"],
           "pt_mean": float(pt.mean()), "pt_p50": float(np.percentile(pt, 50)), "pt_p95": float(np.percentile(pt, 95)),
           "pt_max": float(pt.max()), "pt_mean_urad": float(pt.mean() * sc.deg_per_px * math.pi / 180 * 1e6),
           "loss_pct": r["loss_pct"], "acq_s": r["acq_s"], "reacq_s": r["reacq_s"], "sat_pct": r["sat_pct"],
           "loss_visible_pct": r["loss_visible_pct"], "reacq_from_reappearance_s": r["reacq_from_reappearance_s"],
           "holds": bool(hc.holds(r)), "holds_visible": bool(hc.holds_visible(r)),
           "met_strict": met(r, False), "met_scored": met(r, True), "locked_frames": int(len(est)),
           "ff_applied": int(sum(getattr(c, "applied", 0) for c in made_c)),
           "ff_updates": int(sum(getattr(c, "frames", 0) for c in made_c)),
           "rv_restarts": int(sum(getattr(t, "restarts", 0) for t in made_t))}
    if "platform linear" in sc.name:      # the tracker's latency at each turn of the platform: frames 0 to 6 after it
        rec["sig_est"] = [float(est[np.isin(idx, [f + o for f in REVERSALS])].mean()) for o in range(7)]
        rec["sig_pt"] = [float(pt[np.isin(idx, [f + o for f in REVERSALS])].mean()) for o in range(7)]
    return rec


def job(args):
    sc, cfg, kp = args
    try:
        return {"cell": sc.name, "config": cfg if kp is None else f"{cfg} kp{kp}", **measure(sc, cfg, kp)}
    except Exception as e:      # one bad cell must not cost the rest of a 30 minute run
        return {"cell": sc.name, "config": cfg, "error": repr(e)}


def tuning_cells():
    out = [fs.Scenario(f"{c} | {m} | {s}", **kw, motion=m, seed=s)
           for c, kw in hc.CONDITIONS.items() for m in hc.MOTIONS for s in SEEDS]
    pub = fs.scenarios()
    out += [dataclasses.replace(sc, name=f"PUB {sc.name} | {s}", seed=s) for sc in pub for s in SEEDS[:2]]
    for prefix in ("WORST", "platform linear"):
        sc = next(x for x in pub if x.name.startswith(prefix))
        out += [dataclasses.replace(sc, name=f"PUB {sc.name} | {s}", seed=s) for s in SEEDS[2:]]
    return out


def points_cells():
    pub = fs.scenarios()
    plat = next(x for x in pub if x.name.startswith("platform linear"))
    return ([dataclasses.replace(sc, name=f"PUB {sc.name} | 0") for sc in pub]
            + [dataclasses.replace(plat, name=f"PUB {plat.name} | {s}", seed=s) for s in REPORT_SEEDS])


def family(cell):
    return "published 12 and worst case" if cell.startswith("PUB ") else cell.split(" | ")[0]


def row_of(cell):
    return cell.rsplit(" | ", 1)[0]


def seed_of(cell):
    return int(cell.rsplit(" | ", 1)[1])


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def group(res):
    by = {}
    for x in res:
        by.setdefault(x["config"], {})[x["cell"]] = x
    return by


def rule(res, names, log=print):
    """The pre-registered rule for candidates 1 and 2: L, W, P, E, J per configuration, and the one it freezes."""
    by = group(res)
    base = by["off"]
    rows = sorted({row_of(c) for c in base if c.startswith("PUB ") and seed_of(c) in (1, 2)})
    worst = sorted(c for c in base if c.startswith("PUB WORST"))
    plat = sorted(c for c in base if c.startswith("PUB platform linear"))
    fams = sorted({family(c) for c in base})

    def row_pt(cfg, row):
        return mean(by[cfg][f"{row} | {s}"]["pt_mean"] for s in (1, 2))

    log(f"{len(base)} cells, {len(rows)} published rows, {len(worst)} worst-case cells, {len(plat)} platform linear cells;"
        f" off holds {sum(x['holds'] for x in base.values())}: "
        + "; ".join(f"{f} {sum(x['holds'] for c, x in base.items() if family(c) == f)}" for f in fams))
    log(f"off, platform linear (seeds 1 to 5): estimate mean {mean(base[c]['est_mean'] for c in plat):.3f}, p95 "
        f"{mean(base[c]['est_p95'] for c in plat):.2f}; pointing mean {mean(base[c]['pt_mean'] for c in plat):.2f}, p95 "
        f"{mean(base[c]['pt_p95'] for c in plat):.2f}, saturated {mean(base[c]['sat_pct'] for c in plat):.1f}%")
    scores = {}
    for n in names:
        got = by[n]
        lost = [c for c in base if base[c]["holds"] and not got[c]["holds"]]
        gained = [c for c in base if got[c]["holds"] and not base[c]["holds"]]
        w = [c for c in worst if got[c]["est_mean"] > base[c]["est_mean"] or got[c]["loss_pct"] > base[c]["loss_pct"]]
        bad_rows = [r for r in rows if row_pt(n, r) > 1.05 * row_pt("off", r) + 0.5]
        p95_up = mean(got[c]["pt_p95"] for c in plat) > 1.10 * mean(base[c]["pt_p95"] for c in plat)
        p = int(bool(bad_rows)) + int(p95_up)
        e = int(mean(got[c]["est_mean"] for c in plat) > 1.05 * mean(base[c]["est_mean"] for c in plat))
        j = mean(row_pt(n, r) / row_pt("off", r) for r in rows)
        idle = [c for c in base if got[c]["ff_applied"] == 0]
        impl = [c for c in idle if any(got[c][k] != base[c][k] for k in COMPARED)]
        kind, _, gain = n.partition("@")
        scores[n] = {"L": len(lost), "W": len(w), "P": p, "E": e, "J": j,
                     "key": (len(lost), len(w), p, e, int(j // 0.02), 0 if kind == "c2" else 1, float(gain)),
                     "impl_bad": impl}
        log(f"\n== {n}: holds {sum(x['holds'] for x in got.values())} of {len(got)}, gained {len(gained)}, "
            f"L {len(lost)}, W {len(w)}, P {p}, E {e}, J {j:.3f}; term applied on {sum(x['ff_applied'] for x in got.values())}"
            f" of {sum(x['ff_updates'] for x in got.values())} updates; cells never applied {len(idle)}, "
            f"of which differ from off {len(impl)}")
        for f in fams:
            xs = [x for c, x in got.items() if family(c) == f]
            log(f"   {f:<28} holds {sum(x['holds'] for x in xs):>3}   cells with the term {sum(x['ff_applied'] > 0 for x in xs):>3}"
                f" of {len(xs):<3} pointing mean {mean(x['pt_mean'] for x in xs):7.2f} (off "
                f"{mean(base[x['cell']]['pt_mean'] for x in xs):7.2f}) estimate mean {mean(x['est_mean'] for x in xs):7.3f} "
                f"(off {mean(base[x['cell']]['est_mean'] for x in xs):7.3f})")
        log(f"   platform linear: estimate mean {mean(got[c]['est_mean'] for c in plat):.3f} p95 "
            f"{mean(got[c]['est_p95'] for c in plat):.2f} | pointing mean {mean(got[c]['pt_mean'] for c in plat):.2f} p95 "
            f"{mean(got[c]['pt_p95'] for c in plat):.2f} | saturated {mean(got[c]['sat_pct'] for c in plat):.1f}% | est error at "
            f"frames 1, 2 after a reversal {mean(got[c]['sig_est'][1] for c in plat):.1f}, "
            f"{mean(got[c]['sig_est'][2] for c in plat):.1f}")
        for c in worst:
            log(f"   {c:<40} est {base[c]['est_mean']:6.2f} to {got[c]['est_mean']:6.2f}  loss {base[c]['loss_pct']:6.2f} to "
                f"{got[c]['loss_pct']:6.2f}  term {got[c]['ff_applied']}")
        for label, bad in (("lost", lost), ("gained", gained), ("pointing guard (a) rows", bad_rows),
                           ("impl check: applied 0 times but differs from off", impl)):
            if bad:
                log(f"   {label}: " + "; ".join(bad[:14]) + (" ..." if len(bad) > 14 else ""))
    pick = min(scores, key=lambda n: scores[n]["key"]) if scores else None
    log("\nFROZEN (candidates 1 and 2): " + (f"{pick}  key (L, W, P, E, J bin, candidate, gain) {scores[pick]['key']}" if pick else "none"))
    return pick, {n: {k: v for k, v in s.items() if k != "key"} for n, s in scores.items()}


def c3_rule(res, names, log=print):
    """The pre-registered rule for candidate 3 (addendum 1): T1 to T5 for each threshold set; the first in the ladder that meets all."""
    by = group(res)
    base = by["off"]
    worst = sorted(c for c in base if c.startswith("PUB WORST"))
    plat = sorted(c for c in base if c.startswith("PUB platform linear"))
    pub12 = sorted(c for c in base if c.startswith("PUB ") and seed_of(c) in (1, 2))
    fams = sorted({family(c) for c in base})
    passed = {}
    for n in names:
        got = by[n]
        p95_off, p95_new = mean(base[c]["est_p95"] for c in plat), mean(got[c]["est_p95"] for c in plat)
        mean_off, mean_new = mean(base[c]["est_mean"] for c in plat), mean(got[c]["est_mean"] for c in plat)
        t1 = p95_new <= 0.70 * p95_off and mean_new <= mean_off
        lost = [c for c in base if base[c]["holds"] and not got[c]["holds"]]
        gained = [c for c in base if got[c]["holds"] and not base[c]["holds"]]
        t3 = [c for c in worst if got[c]["est_mean"] > base[c]["est_mean"] or got[c]["loss_pct"] > base[c]["loss_pct"]]
        t4 = [(c, t) for c in pub12 for t, ok in targets(base[c]).items() if ok and not targets(got[c])[t]]
        idle = [c for c in base if got[c]["rv_restarts"] == 0]
        t5 = [c for c in idle if any(got[c][k] != base[c][k] for k in COMPARED)]
        ok = {"T1": t1, "T2": not lost, "T3": not t3, "T4": not t4, "T5": not t5}
        passed[n] = all(ok.values())
        log(f"\n== {n} {C3[n]}: holds {sum(x['holds'] for x in got.values())} of {len(got)}, gained {len(gained)}, lost {len(lost)}; "
            + " ".join(f"{k} {'ok' if v else 'FAIL'}" for k, v in ok.items()))
        log(f"   T1 platform linear (seeds 1 to 5): estimate p95 {p95_off:.2f} to {p95_new:.2f} ({100 * (1 - p95_new / p95_off):.1f}% fall, "
            f"need 30%), mean {mean_off:.3f} to {mean_new:.3f}; pointing mean {mean(base[c]['pt_mean'] for c in plat):.2f} to "
            f"{mean(got[c]['pt_mean'] for c in plat):.2f}, p95 {mean(base[c]['pt_p95'] for c in plat):.2f} to "
            f"{mean(got[c]['pt_p95'] for c in plat):.2f}; est max {mean(base[c]['est_max'] for c in plat):.1f} to "
            f"{mean(got[c]['est_max'] for c in plat):.1f}; saturated {mean(base[c]['sat_pct'] for c in plat):.1f}% to "
            f"{mean(got[c]['sat_pct'] for c in plat):.1f}%; est error at frames 1, 2 after a reversal "
            f"{mean(got[c]['sig_est'][1] for c in plat):.2f}, {mean(got[c]['sig_est'][2] for c in plat):.2f}; restarts per cell "
            f"{[got[c]['rv_restarts'] for c in plat]}")
        for f in fams:
            xs = [x for c, x in got.items() if family(c) == f]
            log(f"   {f:<28} holds {sum(x['holds'] for x in xs):>3}   cells with a restart {sum(x['rv_restarts'] > 0 for x in xs):>3}"
                f" of {len(xs):<3} restarts {sum(x['rv_restarts'] for x in xs):>4}  pointing mean {mean(x['pt_mean'] for x in xs):7.2f} (off "
                f"{mean(base[x['cell']]['pt_mean'] for x in xs):7.2f}) estimate mean {mean(x['est_mean'] for x in xs):7.3f} "
                f"(off {mean(base[x['cell']]['est_mean'] for x in xs):7.3f})")
        for c in worst:
            log(f"   {c:<40} est {base[c]['est_mean']:6.2f} to {got[c]['est_mean']:6.2f}  loss {base[c]['loss_pct']:6.2f} to "
                f"{got[c]['loss_pct']:6.2f}  restarts {got[c]['rv_restarts']}")
        for label, bad in (("lost", lost), ("gained", gained), ("T3 worse", t3), ("T4 target met by off, missed now", t4),
                           ("T5 differs though never restarted", t5)):
            if bad:
                log(f"   {label}: " + "; ".join(str(b) for b in bad[:14]) + (" ..." if len(bad) > 14 else ""))
    pick = next((n for n in C3 if passed.get(n)), None)
    log("\nFROZEN (candidate 3): " + (pick if pick else "NO THRESHOLD SET IN THE PRE-REGISTERED ORDER MEETS T1 TO T5"))
    return pick, passed


def pointing_rows(res, names, log=print):
    """Pointing error per published row, mean px over seeds 1 and 2: off, then each configuration."""
    by = group(res)
    rows = sorted({row_of(c) for c in by["off"] if c.startswith("PUB ") and seed_of(c) in (1, 2)})
    cols = ["off"] + [n for n in names if n in by]
    log("\npointing error, mean px over seeds 1 and 2, the published rows (per scenario, every configuration run)")
    log(f"{'row':<38}" + "".join(f"{n:>9}" for n in cols))
    for r in rows:
        log(f"{r[4:]:<38}" + "".join(f"{mean(by[n][f'{r} | {s}']['pt_mean'] for s in (1, 2)):>9.2f}" for n in cols))


def combo_report(res, combos, log=print):
    """Platform linear (seeds 1 to 5) beside off for the information-only combinations."""
    by = group(res)
    plat = sorted(c for c in by["off"] if c.startswith("PUB platform linear"))
    for n in combos:
        got = by[n]
        log(f"\n== {n} (information only): platform linear, seeds 1 to 5, off to {n}: estimate mean "
            f"{mean(by['off'][c]['est_mean'] for c in plat):.3f} to {mean(got[c]['est_mean'] for c in plat):.3f}, p95 "
            f"{mean(by['off'][c]['est_p95'] for c in plat):.2f} to {mean(got[c]['est_p95'] for c in plat):.2f}; pointing mean "
            f"{mean(by['off'][c]['pt_mean'] for c in plat):.2f} to {mean(got[c]['pt_mean'] for c in plat):.2f}, p95 "
            f"{mean(by['off'][c]['pt_p95'] for c in plat):.2f} to {mean(got[c]['pt_p95'] for c in plat):.2f}; saturated "
            f"{mean(by['off'][c]['sat_pct'] for c in plat):.1f}% to {mean(got[c]['sat_pct'] for c in plat):.1f}%; restarts per cell "
            f"{[got[c]['rv_restarts'] for c in plat]}, term applied {[got[c]['ff_applied'] for c in plat]}")


def points_report(res, cfgs, log=print):
    by = group(res)
    off = by["off"]
    for cfg in cfgs:
        on = by[cfg]
        log(f"\n== {cfg}\n{'cell':<44}{'est mean':>17}{'est p95':>17}{'pointing mean':>17}{'pointing p95':>17}{'sat %':>13}   (off, then {cfg})")
        for c in off:
            a, b = off[c], on[c]
            log(f"{c:<44}{a['est_mean']:>8.2f} {b['est_mean']:>7.2f}{a['est_p95']:>9.2f} {b['est_p95']:>7.2f}"
                f"{a['pt_mean']:>9.2f} {b['pt_mean']:>7.2f}{a['pt_p95']:>9.2f} {b['pt_p95']:>7.2f}{a['sat_pct']:>7.1f} {b['sat_pct']:>5.1f}")
        plat = [c for c in off if "platform linear" in c and seed_of(c) >= 10]
        if plat:
            log(f"platform linear, report seeds 10 to 19 (mean of {len(plat)}): estimate mean {mean(off[c]['est_mean'] for c in plat):.2f}"
                f" to {mean(on[c]['est_mean'] for c in plat):.2f}, p95 {mean(off[c]['est_p95'] for c in plat):.2f} to "
                f"{mean(on[c]['est_p95'] for c in plat):.2f}; pointing mean {mean(off[c]['pt_mean'] for c in plat):.2f} to "
                f"{mean(on[c]['pt_mean'] for c in plat):.2f}, p95 {mean(off[c]['pt_p95'] for c in plat):.2f} to "
                f"{mean(on[c]['pt_p95'] for c in plat):.2f}; saturated {mean(off[c]['sat_pct'] for c in plat):.1f}% to "
                f"{mean(on[c]['sat_pct'] for c in plat):.1f}%; estimate p95 fell 30% or more on "
                f"{sum(on[c]['est_p95'] <= 0.7 * off[c]['est_p95'] for c in plat)} of {len(plat)} seeds")


def diag_report(res, log=print):
    for name in LOOP_GAINS:
        rs = [x for x in res if x["config"] == f"off kp{LOOP_GAINS[name]}"]
        log(f"\n== {name} (mean over {len(rs)} seeds, min to max)")
        for k in ("est_mean", "est_p95", "est_max", "pt_mean", "pt_p50", "pt_p95", "pt_max", "sat_pct", "loss_pct"):
            v = [x[k] for x in rs]
            log(f"   {k:<12}{mean(v):9.3f}  ({min(v):.3f} to {max(v):.3f})")
        log("   estimate error at frames 0 to 6 after a reversal:", [round(mean(x["sig_est"][o] for x in rs), 2) for o in range(7)])
        log("   pointing error at frames 0 to 6 after a reversal:", [round(mean(x["sig_pt"][o] for x in rs), 2) for o in range(7)])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", nargs="+", choices=ALL, help=f"default: {' '.join(CONFIGS)}")
    ap.add_argument("--match", nargs="+", metavar="TEXT", help="only the cells whose name contains one of these")
    ap.add_argument("--off", type=Path, help="reuse the off cells of an earlier --out file instead of running them")
    ap.add_argument("--points", action="store_true", help="H3: the 12 published rows at seed 0 and platform linear at seeds 10 to 19")
    ap.add_argument("--config", nargs="+", choices=ALL, help="with --points: the configurations to set beside off")
    ap.add_argument("--diag", action="store_true", help="platform linear at seeds 1 to 5 under three loop gains, no term")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    res, names = [], []
    if args.diag:
        plat = [c for c in tuning_cells() if c.name.startswith("PUB platform linear")]
        jobs = [(sc, "off", kp) for kp in LOOP_GAINS.values() for sc in plat]
    elif args.points:
        if not args.config:
            ap.error("--points needs --config")
        cs = [c for c in points_cells() if not args.match or any(m in c.name for m in args.match)]
        jobs = [(sc, cfg, None) for cfg in ["off"] + args.config for sc in cs]
    else:
        cs = [c for c in tuning_cells() if not args.match or any(m in c.name for m in args.match)]
        names = list(args.only or CONFIGS)
        run_off = ["off"]
        if args.off:
            keep = {c.name for c in cs}
            res = [x for x in json.loads(args.off.read_text(encoding="utf-8"))["results"]
                   if x["config"] == "off" and x["cell"] in keep]
            run_off = []
        jobs = [(sc, cfg, None) for cfg in run_off + names for sc in cs]
    print(f"{time.strftime('%H:%M:%S')} {len(jobs)} runs, {args.workers} workers", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers, max_tasks_per_child=1) as ex:
        res += list(ex.map(job, jobs))
    print(f"{time.strftime('%H:%M:%S')} runs done", flush=True)
    errors = [x for x in res if "error" in x]
    for x in errors:
        print("ERROR", x["config"], x["cell"], x["error"])
    res = [x for x in res if "error" not in x]
    extra = {}
    if args.diag:
        diag_report(res)
    elif args.points:
        points_report(res, args.config)
    elif res:
        ff = [n for n in names if n not in C3 and n not in COMBOS]
        c3 = [n for n in names if n in C3]
        if ff:
            pick, scores = rule(res, ff)
            extra.update({"pick": pick, "scores": scores})
        if c3:
            pick3, passed = c3_rule(res, c3)
            extra.update({"pick_c3": pick3, "passed_c3": passed})
        pointing_rows(res, names)
        extra["names"] = names
        if any(n in COMBOS for n in names):
            combo_report(res, [n for n in names if n in COMBOS])
    if args.out:
        args.out.write_text(json.dumps({"results": res, "errors": errors, **extra}, indent=1, default=float) + "\n",
                            encoding="utf-8")
        print(f"wrote {args.out}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
