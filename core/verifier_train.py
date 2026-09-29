"""TASK-A17b: train, tune and measure the AI verifier in core/ai_verifier.py. NumPy only.

    python core/verifier_train.py --train                  # rebuild core/verifier_weights.npz
    python core/verifier_train.py --check                  # verify the committed weights' SHA-256
    python core/verifier_train.py --check-rebuild          # rebuild and compare (only at 6494f1f)
    python core/verifier_train.py --tune --workers 4       # gate configurations, tuning seeds only
    python core/verifier_train.py --frames --workers 4     # held-out frames: AUC, detection, wrong
    python core/verifier_train.py --scenarios --workers 4  # the 12 published scenarios, 4 detectors
    python core/verifier_train.py --cost                   # ms per detect(), 4 detectors, same frames
    python core/verifier_train.py --compare A.json B.json  # two hard_conditions.py records
    python core/verifier_train.py --grid ctl80 --workers 4 # the report grid, no-AI control

Seeds. The verifier learns from candidates in TRAIN_SEEDS runs; the gate is tuned on TUNE_SEEDS,
hard_conditions.py's tuning seeds less 0 (seed 0's cells coincide with published scenarios); the
held-out frames are FRAME_SEEDS, drawn once, after the pre-registration, and the held-out grid is
hard_conditions.py --seeds report (10 to 19). The design and every number: tasks/TASK-A17b.md.
"""

import argparse
import dataclasses
import json
import math
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.ai_scorer as ai  # noqa: E402
import core.ai_verifier as av  # noqa: E402
import core.cnn_detector as cnn  # noqa: E402
import core.fsoc_spike as fs  # noqa: E402
import core.hard_conditions as hc  # noqa: E402

TRAIN_SEEDS = (501, 502)     # scenario seeds of the training candidates: 501 fits, 502 validates
TUNE_SEEDS = (1, 2, 3, 4, 5)
FRAME_SEEDS = (7411, 7412, 7413)   # held-out frames; confirmed unused in tasks/TASK-A17b.md
MLP_SEED = 170217            # initial weights and batch order
EPOCHS, BATCH, LR, WD = 40, 512, 3e-3, 1e-4
# digest() of the committed weights, the value tasks/TASK-A17b.md records (core/test_ai_verifier.py pins
# the same one). They were trained at commit 6494f1f; --check compares against this, --check-rebuild rebuilds.
WEIGHTS_SHA256 = "bb567cd32a81d664031839956a812477f7df09a6110cbec18350174ac587e9f4"
EVERY = 2                    # every 2nd frame of a run is logged
NAMES = ("classical", "learned", "cnn", "verifier")
# ASTRAQ's protocol (its web/scripts/verifier/train.py frame_eval): per frame the best-scoring candidate,
# accepted at a threshold. Ours are fixed a priori, each scorer's own: the classical threshold is k = 6
# in SNR, the logistic's SCORE_FLOOR is 0.5, and 0.5 for the two networks. ASTRAQ picked its verifier's
# threshold on its test set; these were never tuned.
THRESHOLDS = {"classical": 6.0, "learned": 0.5, "cnn": 0.5, "verifier": 0.5}


# ------------------------------------------------------------------ candidates in the loop
def classical_scale(det, img):
    """(median, sigma / n) as fsoc_spike.Detector.detect() sets them, so any peak's classical SNR
    is (its smoothed value - median) / scale: the classical detector's own confidence."""
    f = img.astype(np.float32)
    fh, fw = f.shape[:2]
    big = fh * fw > 4 * fs.W * fs.H
    n, own = 3, None
    if det.IMPULSE_MEDIAN and np.count_nonzero(img >= 255) > det.IMPULSE_TRIGGER * fh * fw:
        f = fs._median3(fs._median3(img)).astype(np.float32)
        own, n = fs._box3(f, 0, fh, 0, fw), 1
    base = own if own is not None else f
    s = base[::det.STATS_STEP, ::det.STATS_STEP] if (big and det.STATS_STEP > 1) else base
    med = float(np.median(s))
    if det.CLIP_AWARE and np.count_nonzero(s <= 0) > det.CLIP_TRIGGER * s.size:
        sigma = max((float(np.percentile(s, 75)) - med) / 0.6745, 1.4826e-6)
    else:
        sigma = 1.4826 * (float(np.median(np.abs(s - med))) + 1e-6)
    return med, sigma / n


class Probe(fs.Detector):
    """The classical detector in the loop. Every EVERY-th frame it logs the classical map's six
    brightest full-frame peaks (cnn_detector's candidates()): features, labels (within 5 px of a
    visible beacon) and, when evaluating, every detector's score of each peak and its own answer
    on the whole frame."""

    def __init__(self, sc, src, evaluate=False):
        super().__init__(flat_top=(sc.target_shape == "square"))
        self.sc, self.src, self.evaluate, self.i, self.rows = sc, src, evaluate, -1, []
        self.peaker = cnn.CNNDetector(cnn.load())
        if evaluate:
            ft = sc.target_shape == "square"
            self.dets = {"classical": fs.Detector(flat_top=ft), "learned": ai.learned_detector(),
                         "cnn": cnn.cnn_detector(flat_top=ft), "verifier": av.verifier_detector(ft)}
            self.wb, self.vnet = ai.trained()[:2], av.load()

    def detect(self, img, predict=None, roi=fs.SEARCH_ROI_PX):
        self.i += 1
        d = super().detect(img, predict, roi)
        if self.i % EVERY == 0:
            self.record(img, d, predict is not None)
        return d

    def record(self, img, d, locked):
        f, peaks = self.peaker.candidates(img, None)
        if not peaks or min(f.shape[:2]) < 2 * av.R + 1:
            return
        fh, fw = img.shape[:2]
        gx, gy = self.src.truth(None)
        vis = abs(self.i * fs.DT - self.sc.induce_loss_at_s) >= 0.45 and 0 <= gx < fw and 0 <= gy < fh
        X = av.features(img, f, peaks)
        y = [bool(vis and math.hypot(x - gx, yy - gy) <= 5.0) for x, yy in peaks]
        row = {"X": X, "y": y, "vis": vis, "snr": d[2] if d else None, "locked": locked}
        if self.evaluate:
            med, scale = classical_scale(self, img)
            w, b = self.wb
            raw = img.astype(np.float32)
            row["scores"] = {
                "classical": [(float(fs._box3(f, yy, yy + 1, x, x + 1)[0, 0]) - med) / scale
                              for x, yy in peaks],
                "learned": [1.0 / (1.0 + math.exp(-(float(ai.extract_patch(raw, x, yy) @ w) + b)))
                            for x, yy in peaks],
                "cnn": self.dets["cnn"].scores(f, peaks).tolist(),
                "verifier": av.probability(self.vnet, X).tolist()}
            ans = {}
            for name, det in self.dets.items():
                a = det.detect(img, None)
                ok = a is not None and vis and math.hypot(a[0] - gx, a[1] - gy) <= 5.0
                ans[name] = (bool(ok), bool(a is not None and not ok), None if a is None else a[2])
            row["ans"] = ans
        self.rows.append(row)


def _probe_job(args):
    sc, evaluate = args
    src = fs.SceneFrameSource(sc)
    probe = Probe(sc, src, evaluate)
    r = fs.run(sc, source=src, detector=probe)
    return sc.name, probe.rows, hc.holds(r)


def train_cells(seeds):
    cells = []
    for s in seeds:
        cells += [dataclasses.replace(sc, name=f"{sc.name} | {s}", seed=s) for sc in fs.scenarios()]
        cells += [fs.Scenario(f"{c} | {m} | {s}", **kw, motion=m, seed=s)
                  for c, kw in hc.CONDITIONS.items() for m in hc.MOTIONS]
    return cells


# ------------------------------------------------------------------ the MLP, 12-16-8-1
def init(rng):
    sizes = (av.N_FEATURES, 16, 8, 1)
    net = {}
    for k, (a, b) in enumerate(zip(sizes[:-1], sizes[1:]), 1):
        net[f"w{k}"] = rng.normal(0.0, math.sqrt(1.0 / a), (a, b))
        net[f"b{k}"] = np.zeros(b)
    return net


def loss_grads(net, xn, y, wt, wd=WD):
    """Weighted cross-entropy on standardised xn and its gradient for every weight."""
    h1 = np.tanh(xn @ net["w1"] + net["b1"])
    h2 = np.tanh(h1 @ net["w2"] + net["b2"])
    z = (h2 @ net["w3"] + net["b3"])[:, 0]
    p = 0.5 * (1.0 + np.tanh(0.5 * z))
    eps = 1e-12
    loss = float(-(wt * (y * np.log(p + eps) + (1 - y) * np.log(1 - p + eps))).sum() / len(y))
    loss += 0.5 * wd * sum(float((net[k] ** 2).sum()) for k in ("w1", "w2", "w3"))
    g = (wt * (p - y))[:, None] / len(y)
    gr = {"w3": h2.T @ g + wd * net["w3"], "b3": g.sum(0)}
    g2 = (g @ net["w3"].T) * (1 - h2 ** 2)
    gr["w2"], gr["b2"] = h1.T @ g2 + wd * net["w2"], g2.sum(0)
    g1 = (g2 @ net["w2"].T) * (1 - h1 ** 2)
    gr["w1"], gr["b1"] = xn.T @ g1 + wd * net["w1"], g1.sum(0)
    return loss, gr


def gradcheck(seed=1):
    rng = np.random.default_rng(seed)
    net = init(rng)
    x, y = rng.normal(size=(64, av.N_FEATURES)), (rng.random(64) < 0.3).astype(float)
    wt = np.where(y == 1, 3.0, 1.0)
    _, gr = loss_grads(net, x, y, wt)
    worst = 0.0
    for k in gr:
        for idx in [tuple(rng.integers(0, s) for s in net[k].shape) for _ in range(4)]:
            old = net[k][idx]
            net[k][idx] = old + 1e-6
            lp, _ = loss_grads(net, x, y, wt)
            net[k][idx] = old - 1e-6
            lm, _ = loss_grads(net, x, y, wt)
            net[k][idx] = old
            num = (lp - lm) / 2e-6
            worst = max(worst, abs(num - gr[k][idx]) / max(1e-8, abs(num) + abs(gr[k][idx])))
    return worst


def train(X, y, seed=MLP_SEED, epochs=EPOCHS):
    rng = np.random.default_rng(seed)
    mu, sd = X.mean(0), X.std(0) + 1e-6
    xn = (X - mu) / sd
    net = init(rng)
    m = {k: np.zeros_like(v) for k, v in net.items()}
    v2 = {k: np.zeros_like(v) for k, v in net.items()}
    wpos = min(float((y == 0).sum()) / max(1.0, float((y == 1).sum())), 8.0)
    lr, t = LR, 0
    for ep in range(epochs):
        idx = rng.permutation(len(y))
        for s in range(0, len(y), BATCH):
            j = idx[s:s + BATCH]
            _, gr = loss_grads(net, xn[j], y[j], np.where(y[j] == 1, wpos, 1.0))
            t += 1
            for k in net:
                m[k] = 0.9 * m[k] + 0.1 * gr[k]
                v2[k] = 0.999 * v2[k] + 0.001 * gr[k] * gr[k]
                net[k] = net[k] - lr * (m[k] / (1 - 0.9 ** t)) / (np.sqrt(v2[k] / (1 - 0.999 ** t)) + 1e-8)
        if ep in (15, 30):
            lr *= 0.5
    return {"mu": mu, "sd": sd, **net}


def auc(score, y):
    """ROC AUC by ranks, ties averaged (the Mann-Whitney statistic)."""
    score, y = np.asarray(score, float), np.asarray(y, bool)
    _, inv, cnt = np.unique(score, return_inverse=True, return_counts=True)
    ranks = (np.cumsum(cnt) - (cnt - 1) / 2.0)[inv]
    n1, n0 = int(y.sum()), int((~y).sum())
    return float((ranks[y].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def blocks(seed, n=3000):
    """Saturated k x k blocks (k = 1 to 4) on a noisy sky, each a negative: a glint or a hot-pixel
    cluster the simulator never draws, which the first fit trusted at p = 1.000 (trial 1)."""
    rng = np.random.default_rng([seed, 2])
    peaker = cnn.CNNDetector(cnn.load())
    peaker.K_SEARCH = 1
    X = np.zeros((n, av.N_FEATURES))
    for i in range(n):
        img = rng.normal(rng.uniform(5, 60), rng.uniform(2, 20), (fs.H, fs.W))
        k, x, y = int(rng.integers(1, 5)), int(rng.integers(20, fs.W - 24)), int(rng.integers(20, fs.H - 24))
        img[y:y + k, x:x + k] = 255.0
        img = np.clip(img, 0, 255).astype(np.uint8)
        f, peaks = peaker.candidates(img, None)
        X[i] = av.features(img, f, peaks[:1])[0]
    return X, np.zeros(n)


def stack(results):
    X = np.concatenate([r["X"] for _, rows, _ in results for r in rows])
    y = np.concatenate([np.array(r["y"], float) for _, rows, _ in results for r in rows])
    return X, y


def digest(net):
    """SHA-256 of the weights in ai_verifier.PARAMS order, as float64."""
    import hashlib
    h = hashlib.sha256()
    for k in av.PARAMS:
        h.update(np.ascontiguousarray(net[k], dtype=np.float64).tobytes())
    return h.hexdigest()


def build(workers, path=av.WEIGHTS, log=print):
    log(f"gradient check, worst relative error {gradcheck():.2e}")
    cells = train_cells(TRAIN_SEEDS)
    with ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        res = list(ex.map(_probe_job, [(sc, False) for sc in cells]))
    fit = [r for r in res if r[0].endswith(f"| {TRAIN_SEEDS[0]}")]
    val = [r for r in res if r[0].endswith(f"| {TRAIN_SEEDS[1]}")]
    Xf, yf = stack(fit)
    Xv, yv = stack(val)
    (Bf, bf), (Bv, bv) = blocks(TRAIN_SEEDS[0]), blocks(TRAIN_SEEDS[1])
    Xf, yf, Xv, yv = np.concatenate([Xf, Bf]), np.concatenate([yf, bf]), np.concatenate([Xv, Bv]), np.concatenate([yv, bv])
    log(f"candidates: fit {len(yf):,} ({int(yf.sum()):,} beacon), validate {len(yv):,} ({int(yv.sum()):,})")
    net = train(Xf, yf)
    pv = av.probability(net, Xv)
    log(f"validation AUC: verifier {auc(pv, yv):.4f}, SNR feature alone {auc(Xv[:, 0], yv):.4f}; "
        f"saturated blocks at p >= 0.5: {int((pv[-len(bv):] >= 0.5).sum())} of {len(bv)}")
    # per condition: the classical in-loop SNR on logged frames and the verifier's p of the beacon
    for name, rows, _ in val:
        snr = [r["snr"] for r in rows if r["snr"] is not None and r["locked"]]
        pb = [float(av.probability(net, r["X"][:1])[0]) for r in rows if r["y"][0]]
        pn = [float(av.probability(net, r["X"][:1])[0]) for r in rows if r["snr"] and not r["y"][0]]
        log(f"  {name[:44]:<44} snr med {statistics.median(snr) if snr else float('nan'):7.1f}"
            f"  p(beacon top) med {statistics.median(pb) if pb else float('nan'):.3f}"
            f" <0.9 {sum(p < 0.9 for p in pb):4d}/{len(pb):4d}  top not beacon {len(pn):3d},"
            f" p>=0.9 {sum(p >= 0.9 for p in pn):3d}")
    X, y = np.concatenate([Xf, Xv]), np.concatenate([yf, yv])
    final = train(X, y)
    np.savez(path, **final)
    log(f"wrote {path}: trained on {len(y):,} candidates from seeds {TRAIN_SEEDS}, digest {digest(final)}")
    return final


# ------------------------------------------------------------------ the gate, closed loop
# (name, P_TRUST, SNR_TRUST, P_VETO), fixed before tuning (a9-measurements/a17b-notes.md, 17:20).
# The "ctl" rows trust every detection, P_TRUST 0: the no-AI control, for attribution, never picked.
CONFIGS = ([(f"t{s:.0f}{'v' if v else ''}", 0.9, s, v) for s in (40.0, 80.0, 160.0) for v in (0.0, 0.05)]
           + [(f"ctl{s:.0f}", 0.0, s, 0.0) for s in (40.0, 80.0, 160.0)])


def tune_cells(seeds=TUNE_SEEDS, jitter=False):
    """The grid's conditions on tuning seeds (jitter only after A19's tracker), and the twelve."""
    cells = [fs.Scenario(f"{c} | {m} | {s}", **kw, motion=m, seed=s)
             for c, kw in hc.CONDITIONS.items() if jitter or "jitter" not in c
             for m in hc.MOTIONS for s in seeds]
    cells += [dataclasses.replace(sc, name=f"PUB {sc.name} | {s}", seed=s)
              for sc in fs.scenarios() for s in seeds[:2]]
    return cells


def _loop_job(args):
    sc, cfg = args
    if cfg is None:
        r, acted = fs.run(sc), (0, 0)
    else:
        det = av.verifier_detector(flat_top=(sc.target_shape == "square"))
        det.P_TRUST, det.SNR_TRUST, det.P_VETO = cfg[1:]
        r = fs.run(sc, detector=det)
        acted = (len(det.trusted), len(det.vetoed))
    keep = {k: r[k] for k in ("err_mean_px", "loss_pct", "acq_s", "reacq_s")}
    return sc.name, None if cfg is None else cfg[0], keep, hc.holds(r), acted


def family(name):
    return name.split(" | ")[0] if not name.startswith("PUB ") else "published 12"


def tune(workers, configs=CONFIGS, cells=None, log=print):
    cells = cells or tune_cells()
    log(f"{len(cells)} tuning cells x {len(configs)} configurations and classical")
    jobs = [(sc, None) for sc in cells] + [(sc, c) for c in configs for sc in cells]
    with ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        res = list(ex.map(_loop_job, jobs))
    base = {n: h for n, c, _, h, _ in res if c is None}
    fams = sorted({family(n) for n in base})
    log(f"{'config':<10}" + "".join(f"{f[:22]:>24}" for f in fams) + f"{'total':>8}{'+':>4}{'-':>4}")
    log(f"{'classical':<10}" + "".join(f"{sum(h for n, h in base.items() if family(n) == f):>24}"
                                       for f in fams) + f"{sum(base.values()):>8}")
    out = {"cells": [c.name for c in cells], "classical": base, "configs": {}}
    for c in configs:
        got = {n: (h, a) for n, cc, _, h, a in res if cc == c[0]}
        gain = sum(h and not base[n] for n, (h, _) in got.items())
        lost = sum(base[n] and not h for n, (h, _) in got.items())
        log(f"{c[0]:<10}" + "".join(f"{sum(h for n, (h, _) in got.items() if family(n) == f):>24}"
                                     for f in fams)
            + f"{sum(h for h, _ in got.values()):>8}{gain:>4}{lost:>4}"
            + f"   trusted {sum(a[0] for _, a in got.values()):,}, vetoed {sum(a[1] for _, a in got.values()):,}")
        out["configs"][c[0]] = {"params": c[1:], "holds": {n: h for n, (h, _) in got.items()}}
    return out


# ------------------------------------------------------------------ held-out measurements
def frames(workers, seeds=FRAME_SEEDS, log=print):
    cells = [dataclasses.replace(sc, name=f"{sc.name} | {s}", seed=s) for sc in fs.scenarios()
             for s in seeds]
    with ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        res = list(ex.map(_probe_job, [(sc, True) for sc in cells]))
    rows = [r for _, rs, _ in res for r in rs]
    y = np.concatenate([np.array(r["y"], bool) for r in rows])
    has = sum(any(r["y"]) for r in rows)
    out = {"frame_seeds": list(seeds), "frames": len(rows), "candidates": int(len(y)),
           "beacon_candidates": int(y.sum()), "frames_beacon_among_candidates": has,
           "frames_beacon_visible": sum(r["vis"] for r in rows), "detectors": {}}
    log(f"held-out frames {len(rows):,} (every {EVERY}nd frame of {len(res)} classical runs, seeds "
        f"{list(seeds)}); candidates {len(y):,} ({int(y.sum()):,} beacon); beacon among them in {has:,}")
    log(f"{'detector':<11}{'AUC':>8}{'detection':>11}{'wrong':>9}   as shipped (its own answer)"
        f"{'detection':>12}{'wrong':>9}   ASTRAQ's protocol (best candidate over a fixed threshold)")
    for name in NAMES:
        s = np.concatenate([np.array(r["scores"][name], float) for r in rows])
        ok = sum(r["ans"][name][0] for r in rows)
        bad = sum(r["ans"][name][1] for r in rows)
        best = [int(np.argmax(r["scores"][name])) for r in rows]
        acc = [r["scores"][name][k] >= THRESHOLDS[name] for r, k in zip(rows, best)]
        pok = sum(a and r["y"][k] for r, k, a in zip(rows, best, acc))
        pbad = sum(a and not r["y"][k] for r, k, a in zip(rows, best, acc))
        d = {"auc": auc(s, y), "detection_pct": 100.0 * ok / has, "wrong_pct": 100.0 * bad / len(rows),
             "correct_frames": ok, "wrong_frames": bad, "threshold": THRESHOLDS[name],
             "protocol_detection_pct": 100.0 * pok / has, "protocol_wrong_pct": 100.0 * pbad / len(rows),
             "protocol_correct_frames": pok, "protocol_wrong_frames": pbad}
        out["detectors"][name] = d
        log(f"{name:<11}{d['auc']:>8.4f}{d['detection_pct']:>10.2f}%{d['wrong_pct']:>8.2f}%"
            f"{'':<29}{d['protocol_detection_pct']:>10.2f}%{d['protocol_wrong_pct']:>8.2f}%")
    by = {}
    for (name, rs, _) in res:
        by.setdefault(name.split(" | ")[0], []).extend(rs)
    out["by_scenario"] = {k: {n: [sum(r["ans"][n][0] for r in rs), sum(r["ans"][n][1] for r in rs)]
                              for n in NAMES} | {"frames": len(rs), "beacon": sum(any(r["y"]) for r in rs)}
                          for k, rs in by.items()}
    return out


def grid(workers, name, seeds="report", log=print):
    """hard_conditions.py's grid (same cells, labels and record) run with the verifier at configuration
    `name`; for the no-AI control, which hard_conditions.py's --detector cannot express."""
    cfg = next(c for c in CONFIGS if c[0] == name)
    cells = [fs.Scenario(f"{c} | {m} | {s}", **kw, motion=m, seed=s)
             for c, kw in hc.CONDITIONS.items() for m in hc.MOTIONS for s in hc.SEEDS[seeds]]
    cells.append(fs.Scenario("IMP-1 | figure8 | 42", **hc.IMP1))
    with ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        res = list(ex.map(_loop_job, [(sc, cfg) for sc in cells]))
    log(f"{sum(h for _, _, _, h, _ in res)} of {len(res)} cells hold; seeds {seeds}; {name} {cfg[1:]}")
    return {"seeds": seeds, "detector": f"verifier {name}", "params": cfg[1:],
            "cells": [{"cell": n, **r, "holds": h, "trusted": a[0], "vetoed": a[1]} for n, _, r, h, a in res]}


def _scenario_job(args):
    sc, name = args
    r = fs.run(dataclasses.replace(sc, detector=name))
    return sc.name, name, {k: r[k] for k in ("err_mean_px", "loss_pct", "acq_s", "reacq_s")}, hc.holds(r)


def scenarios(workers, log=print):
    jobs = [(sc, n) for sc in fs.scenarios() for n in NAMES]
    with ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        res = list(ex.map(_scenario_job, jobs))
    out = {}
    for sc, name, r, h in res:
        out.setdefault(sc, {})[name] = {**{k: (round(v, 3) if isinstance(v, float) else v)
                                           for k, v in r.items()}, "holds": h}
    for sc, d in out.items():
        log(f"{sc[:34]:<34}" + "".join(f"  {n[:4]} {d[n]['err_mean_px']:7.2f} px {d[n]['loss_pct']:6.2f}%"
                                       f" {'Y' if d[n]['holds'] else 'n'}" for n in NAMES))
    log("four targets met: " + ", ".join(f"{n} {sum(d[n]['holds'] for d in out.values())} of 12"
                                         for n in NAMES))
    return out


def cost(frames_n=300, log=print):
    """Median detect() time per frame for the four detectors on the same frames, order rotated."""
    out = {}
    for name in ("baseline clear circular", "random walk, lowlight", "salt&pepper 10% (annexure max)",
                 "WORST CASE all-max"):
        sc = next(s for s in fs.scenarios() if s.name == name)
        src = fs.SceneFrameSource(sc)
        imgs = [src.frame(i * fs.DT, 0.0, 0.0) for i in range(frames_n)]
        dets = [fs.Detector(), ai.learned_detector(), cnn.cnn_detector(), av.verifier_detector()]
        ts = [[] for _ in dets]
        prev = None
        for i, img in enumerate(imgs):
            pred = None if (i % 10 == 0 or prev is None) else fs.Prediction(prev)
            for k in range(4):
                j = (i + k) % 4
                t0 = time.perf_counter()
                d = dets[j].detect(img, predict=pred)
                ts[j].append(time.perf_counter() - t0)
                if j == 0:
                    prev = (d[0], d[1]) if d else None
        out[name] = {n: 1e3 * statistics.median(t) for n, t in zip(NAMES, ts)}
        log(f"  {name[:32]:<32}" + "".join(f"  {n} {v:6.2f} ms" for n, v in out[name].items()))
    return out


def compare(a_path, b_path, log=print):
    """Cells held in two hard_conditions.py records (A, B), by condition, and every cell that moved."""
    def load_cells(path):
        record = json.loads(Path(path).read_text(encoding="utf-8"))
        return record["cells"] if "cells" in record else record["after"]

    a = {c["cell"]: c for c in load_cells(a_path)}
    b = {c["cell"]: c for c in load_cells(b_path)}
    assert set(a) == set(b), "the two records hold different cells"
    fams = []
    for k in a:
        if k.split(" | ")[0] not in fams:
            fams.append(k.split(" | ")[0])
    out = {}
    for f in fams:
        ks = [k for k in a if k.split(" | ")[0] == f]
        out[f] = [sum(a[k]["holds"] for k in ks), sum(b[k]["holds"] for k in ks), len(ks)]
        log(f"{f:<24}{out[f][0]:>5}{out[f][1]:>5} of {out[f][2]}")
    log(f"{'all':<24}{sum(v[0] for v in out.values()):>5}{sum(v[1] for v in out.values()):>5} of {len(a)}")
    moved = {k: [a[k]["holds"], b[k]["holds"]] for k in a if a[k]["holds"] != b[k]["holds"]}
    for k, (x, y) in moved.items():
        log(f"  moved: {k}: {x} -> {y}; err {a[k]['err_mean_px']:.2f} -> {b[k]['err_mean_px']:.2f} px, "
            f"loss {a[k]['loss_pct']:.2f} -> {b[k]['loss_pct']:.2f}%")
    same = sum(all(a[k][f] == b[k][f] for f in ("err_mean_px", "loss_pct", "acq_s", "reacq_s")) for k in a)
    log(f"cells identical in error, loss, acquisition and re-acquisition: {same} of {len(a)}")
    return {"by_condition": out, "moved": moved, "identical_cells": same}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--train", action="store_true")
    g.add_argument("--check", action="store_true", help="verify the committed weights' SHA-256 against the recorded value")
    g.add_argument("--check-rebuild", action="store_true", help="rebuild and compare with the committed weights; reproduces bit for bit only at 6494f1f")
    g.add_argument("--tune", action="store_true")
    g.add_argument("--frames", action="store_true")
    g.add_argument("--scenarios", action="store_true")
    g.add_argument("--cost", action="store_true")
    g.add_argument("--compare", nargs=2, metavar="JSON")
    g.add_argument("--grid", metavar="CONFIG", help="hard_conditions.py's report grid at a configuration")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", nargs="+", metavar="CONFIG", help="--tune: these configurations only")
    ap.add_argument("--jitter", action="store_true", help="--tune: the jitter family too (after A19)")
    ap.add_argument("--out", type=Path, help="write the result as JSON here")
    args = ap.parse_args(argv)
    t0 = time.perf_counter()
    if args.train or args.check_rebuild:
        tmp = ROOT / "core" / "_verifier_check.npz"
        try:
            net = build(args.workers, path=tmp if args.check_rebuild else av.WEIGHTS)
        finally:
            if args.check_rebuild:
                tmp.unlink(missing_ok=True)
        if args.check_rebuild:
            same = digest(net) == digest(av.load())
            print("the committed weights, bit for bit" if same else "DIFFERENT from the committed weights")
            return 0 if same else 1
        res = None
    elif args.check:
        d = digest(av.load())
        print(f"digest {d}")
        if d != WEIGHTS_SHA256:
            print(f"DIFFERENT from the recorded weights ({WEIGHTS_SHA256})")
            return 1
        print("the committed weights, as recorded in tasks/TASK-A17b.md; trained at 6494f1f")
        return 0
    elif args.tune:
        res = tune(args.workers, [c for c in CONFIGS if not args.only or c[0] in args.only],
                   tune_cells(jitter=args.jitter))
    elif args.frames:
        res = frames(args.workers)
    elif args.scenarios:
        res = scenarios(args.workers)
    elif args.cost:
        res = cost()
    elif args.grid:
        res = grid(args.workers, args.grid)
    else:
        res = compare(*args.compare)
    print(f"{time.perf_counter() - t0:.0f} s")
    if args.out and res is not None:
        args.out.write_text(json.dumps(res, indent=1, default=float) + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
