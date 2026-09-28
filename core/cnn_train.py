"""Build time for TASK-A17's network: its training data, its training, and its measurement.

    python core/cnn_train.py --train      # rebuild core/cnn_weights.npz from SEED, bit for bit
    python core/cnn_train.py --check      # rebuild in memory; exit 1 unless it equals the file
    python core/cnn_train.py --tune       # the margin, on tuning scenario seeds only
    python core/cnn_train.py --heldout    # held-out patch accuracy, network and logistic (once)
    python core/cnn_train.py --ab         # the 12 published scenarios, three detectors (once)
    python core/cnn_train.py --quick      # smoke test: gradient check, tiny training; writes nothing

NumPy only, as the runtime is: the backward pass is written out below. Nothing in this file runs
in the tracking loop; core/cnn_detector.py is what ships. The design, the trials counted and the
held-out results are in tasks/TASK-A17.md.
"""

import os

if __name__ == "__main__":
    # One BLAS thread, so every sum is taken in the same order and the weights repeat bit for bit.
    for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import dataclasses  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import statistics  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core import ai_scorer, cnn_detector as cnn  # noqa: E402

P, HALF = cnn.P, cnn.HALF
SEED = 17017            # training patches, initial weights, batch order
TUNE_SEED = 17018       # tuning patches: every architecture and training choice was read here
HELDOUT_SEED = 17019    # held-out patches, drawn once, after the pre-registration
SYNTH_SEED = 17020      # ai_scorer.synth_patch at a new seed: the logistic's own generator
N_TRAIN = 64000
EPOCHS = 12
BATCH = 256
LR = 3e-3
L2 = 1e-4
# Tuning scenario seeds: hard_conditions.py's tuning seeds 0 to 9 less 0, which every published
# scenario uses, so the 12 stay a held-out set for the network.
TUNE_SEEDS = tuple(range(1, 10))
MARGINS = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
RIGHT_PX = 5.0          # a peak within this of the truth is the beacon
RESULTS = ROOT / "baseline" / "cnn_results.json"

# ------------------------------------------------------------------ training data
ATMOS = tuple(fs.ATMOSPHERE.values())
S = P + 8               # rendered side: room for two median passes, the box and 4 px recentring
KINDS = ("beacon", "noise", "tail", "cluster")


def scene(rng, kind):
    """One candidate patch, rendered as SceneFrameSource.frame() renders a frame and cut where
    Detector would put a candidate: (the image the classical detector centroids on, the raw frame).

    18-count sky, a 210-count Gaussian beacon with a log-normal flicker, an atmosphere from the
    table with its gain, offset and blur each pushed past the table's range, spot 4 to 24 px,
    Gaussian noise 0 to 26, Poisson noise on 30%, salt and pepper 0 to 13% on 55% (the frame's
    impulse median from 1%, where its 0.5%-at-255 trigger fires), clipped to 8 bits. Camera jitter
    and platform motion only move the beacon between frames, so inside one patch they are the
    offset of the beacon from the candidate, which the draws below cover.
    kind: "beacon" (the candidate is the beacon), "noise" (no beacon: the highest noise peak
    near the centre), "tail" (the beacon 9 to 16 px away, as the next peak after a beacon is
    masked), "cluster" (a 2 to 4 px block of impulses at the centre).
    """
    gain, off, blur = ATMOS[int(rng.integers(len(ATMOS)))]
    gain *= rng.uniform(0.7, 1.15)
    off += rng.uniform(-6.0, 6.0)
    blur *= rng.uniform(0.8, 1.4)
    sigma = max(0.7, rng.uniform(4.0, 24.0) / 4.0) + blur
    noise = rng.uniform(0.0, 26.0)
    poisson = rng.random() < 0.3
    u = rng.random()
    sp = 0.0 if u < 0.45 else rng.uniform(0.001, 0.01) if u < 0.6 else rng.uniform(0.01, 0.13)
    img = np.full((S, S), 18.0)
    c = S // 2
    if kind in ("beacon", "tail"):
        if kind == "beacon":
            bx, by = c + rng.uniform(-1.5, 1.5, 2)
        else:
            r, a = rng.uniform(9.0, 16.0), rng.uniform(0.0, 2 * math.pi)
            bx, by = c + r * math.cos(a), c + r * math.sin(a)
        yy, xx = np.mgrid[0:S, 0:S]
        amp = 210.0 * math.exp(rng.normal(0.0, 0.3))
        img += amp * np.exp(-((xx - bx) ** 2 + (yy - by) ** 2) / (2 * sigma * sigma))
    img = img * gain + off
    if poisson:
        img = rng.poisson(np.clip(img, 0, None)).astype(np.float64)
    img += rng.normal(0.0, noise, img.shape)
    flat = img.reshape(-1)
    n_imp = int(rng.binomial(S * S, sp))
    if n_imp:
        idx = rng.integers(0, S * S, n_imp)
        flat[idx[:n_imp // 2]] = 255.0
        flat[idx[n_imp // 2:]] = 0.0
    if kind == "cluster":
        side = int(rng.integers(2, 5))
        y0, x0 = c - side // 2 + rng.integers(-1, 2, 2)
        block = img[y0:y0 + side, x0:x0 + side]
        block[rng.random(block.shape) < rng.uniform(0.6, 1.0)] = 255.0
    raw = np.clip(img, 0, 255).astype(np.uint8)
    f = raw.astype(np.float32)
    if sp >= 0.01:
        f = fs._median3(fs._median3(raw)).astype(np.float32)
    sm = fs._box3(f, 1, S - 1, 1, S - 1)          # sm[i, j] is the map at f[i + 1, j + 1]
    w = 3 if kind == "beacon" else 4
    sub = sm[c - 1 - w:c + w, c - 1 - w:c + w]
    jy, jx = np.unravel_index(int(np.argmax(sub)), sub.shape)
    py, px = int(jy) + c - w, int(jx) + c - w
    cut = (slice(py - HALF, py + HALF + 1), slice(px - HALF, px + HALF + 1))
    return f[cut], raw[cut].astype(np.float32)


def patches(seed, n):
    """n patches, half beacons; negatives half noise peaks, a quarter tails, a quarter clusters.
    Returns (network input image, raw frame, label)."""
    rng = np.random.default_rng(seed)
    kinds = np.concatenate([np.zeros(n // 2, int), rng.choice([1, 2, 3], n - n // 2, p=[0.5, 0.25, 0.25])])
    X = np.empty((n, P, P), np.float32)
    R = np.empty((n, P, P), np.float32)
    for i, k in enumerate(kinds):
        X[i], R[i] = scene(rng, KINDS[k])
    return X, R, (kinds == 0).astype(np.float64)


# ------------------------------------------------------------------ the network, trained
def init(rng):
    """He initialisation; small positive biases so no ReLU starts dead."""
    return {"w1": rng.normal(0.0, math.sqrt(2 / 9), (9, 8)), "b1": np.full(8, 0.01),
            "w2": rng.normal(0.0, math.sqrt(2 / 72), (72, 16)), "b2": np.full(16, 0.01),
            "w3": rng.normal(0.0, math.sqrt(1 / 16), 16), "b3": np.zeros(())}


def grads(net, x, y, l2=L2):
    """Mean cross-entropy (plus L2 on the weights) and its gradient, by hand."""
    logit, (c1, z1, q, p1, c2, z2, h) = cnn.forward(net, x)
    n, ch = len(x), p1.shape[-1]
    loss = float(np.mean(np.logaddexp(0.0, logit) - y * logit))
    loss += 0.5 * l2 * sum(float((net[k] ** 2).sum()) for k in ("w1", "w2", "w3"))
    g = (cnn.sigmoid(logit) - y) / n                               # d loss / d logit
    G = {"w3": h.T @ g, "b3": np.array(g.sum())}
    dz2 = (g[:, None] * net["w3"])[:, None, None, :] / (z2.shape[1] * z2.shape[2]) * (z2 > 0)
    G["w2"] = c2.reshape(-1, c2.shape[-1]).T @ dz2.reshape(-1, dz2.shape[-1])
    G["b2"] = dz2.sum(axis=(0, 1, 2))
    dc2 = dz2 @ net["w2"].T
    dp1 = np.zeros_like(p1)
    for t, (i, j) in enumerate((i, j) for i in range(3) for j in range(3)):
        dp1[:, i:i + 7, j:j + 7] += dc2[..., t * ch:(t + 1) * ch]
    # The pool's gradient goes to ONE maximum per window. A clipped frame has flat regions whose
    # 3x3 windows are identical, so ties are common, and routing it to every tied unit counted it
    # up to four times (the gradient check caught it on b1).
    first = q.transpose(0, 1, 3, 5, 2, 4).reshape(n, 9, 9, ch, 4).argmax(axis=-1)
    dq = (np.arange(4) == first[..., None]) * dp1[..., None]
    dz1 = np.zeros_like(z1)
    dz1[:, :18, :18] = dq.reshape(n, 9, 9, ch, 2, 2).transpose(0, 1, 4, 2, 5, 3).reshape(n, 18, 18, ch)
    dz1 *= z1 > 0
    G["w1"] = c1.reshape(-1, 9).T @ dz1.reshape(-1, ch)
    G["b1"] = dz1.sum(axis=(0, 1, 2))
    for k in ("w1", "w2", "w3"):
        G[k] = G[k] + l2 * net[k]
    return loss, G


def train(x, y, seed=SEED, epochs=EPOCHS, log=print):
    """Adam, cosine-decayed learning rate, float64 throughout; float32 weights out."""
    rng = np.random.default_rng([seed, 1])
    net = init(rng)
    m = {k: np.zeros_like(v) for k, v in net.items()}
    v = {k: np.zeros_like(v_) for k, v_ in net.items()}
    per = len(x) // BATCH
    steps, t = epochs * per, 0
    for e in range(epochs):
        order = rng.permutation(len(x))
        total = 0.0
        for b in range(per):
            i = order[b * BATCH:(b + 1) * BATCH]
            loss, G = grads(net, x[i], y[i])
            total += loss
            t += 1
            lr = LR * (0.05 + 0.95 * 0.5 * (1.0 + math.cos(math.pi * t / steps)))
            for k in net:
                m[k] = 0.9 * m[k] + 0.1 * G[k]
                v[k] = 0.999 * v[k] + 0.001 * G[k] * G[k]
                net[k] = net[k] - lr * (m[k] / (1 - 0.9 ** t)) / (np.sqrt(v[k] / (1 - 0.999 ** t)) + 1e-8)
        log(f"  epoch {e + 1:>2}/{epochs}: mean loss {total / per:.4f}")
    return {k: np.asarray(val, np.float32) for k, val in net.items()}


def digest(net):
    """SHA-256 of the weights' bytes in PARAMS order: the file's zip timestamps are not the weights."""
    h = hashlib.sha256()
    for k in cnn.PARAMS:
        h.update(np.ascontiguousarray(net[k], np.float32).tobytes())
    return h.hexdigest()


def accuracy(net, X, y):
    return float(((cnn.forward(net, cnn.normalise(X))[0] > 0) == (y > 0.5)).mean())


def build(log=print):
    X, _, y = patches(SEED, N_TRAIN)
    log(f"training on {len(y):,} patches (seed {SEED}), {EPOCHS} epochs of {BATCH}")
    net = train(cnn.normalise(X).astype(np.float64), y, log=log)
    return net, accuracy(net, X, y)


# ------------------------------------------------------------------ the logistic, like for like
def logistic_accuracy(raw, y):
    """ai_scorer's published scorer on the input its detector gives it: the raw frame's patch."""
    w, b, _ = ai_scorer.trained()
    x = cnn.normalise(raw).reshape(len(raw), -1)
    return float((((x @ w + b) > 0) == (y > 0.5)).mean())


def synth_set(n_per_class, seed):
    """ai_scorer.synth_patch's own patches at `seed`, restoring its stream after."""
    saved, ai_scorer.RNG = ai_scorer.RNG, np.random.default_rng(seed)
    try:
        X = np.stack([ai_scorer.synth_patch(i < n_per_class) for i in range(2 * n_per_class)])
    finally:
        ai_scorer.RNG = saved
    return X, (np.arange(2 * n_per_class) < n_per_class).astype(np.float64)


# ------------------------------------------------------------------ in the loop
class Probe(cnn.CNNDetector):
    """The classical detector's decisions, with every multi-peak frame's scores and distances
    to the truth logged, so each margin can be read off one run (the first divergence only)."""

    def __init__(self, net, src):
        super().__init__(net)
        self.src, self.log = src, []

    def detect(self, img, predict=None, roi=fs.SEARCH_ROI_PX):
        d = fs.Detector.detect(self, img, predict, roi)
        if d is not None:
            f, peaks = self.candidates(img, predict, roi)
            if len(peaks) >= 2:
                gx, gy = self.src.truth(None)
                self.log.append((self.scores(f, peaks).tolist(),
                                 [math.hypot(x - gx, y - gy) for x, y in peaks]))
        return d


def tune_cells():
    """Every published condition but jitter (a tracker failure, not tuned for), on tuning seeds."""
    worst = next(s for s in fs.scenarios() if s.name.startswith("WORST"))
    hard = [s for s in fs.scenarios() if s.salt_pepper or s.atmosphere == "lowlight"] + [worst]
    cells = []
    for base in fs.scenarios():
        if base.jitter_px and not base.salt_pepper:
            continue
        seeds = TUNE_SEEDS if base in hard else TUNE_SEEDS[:3]
        for s in seeds:
            cells.append(dataclasses.replace(base, name=f"{base.name} | {s}", seed=s))
    # the hard conditions on the other three mandatory motions too, three seeds each
    for m in ("straight", "circular", "figure8"):
        for s in TUNE_SEEDS[:3]:
            cells.append(fs.Scenario(f"lowlight 10 {m} | {s}", motion=m, atmosphere="lowlight",
                                     noise_sigma=10, seed=s))
    return cells


def _probe_job(sc):
    net = cnn.load()
    src = fs.SceneFrameSource(sc)
    probe = Probe(net, src)
    r = fs.run(sc, source=src, detector=probe)
    return sc.name, probe.log, r["err_mean_px"]


def _loop_job(args):
    sc, detector, margin = args
    det = None
    if detector == "cnn":
        det = cnn.cnn_detector(flat_top=(sc.target_shape == "square"))
        det.MARGIN = margin
    r = fs.run(sc, detector=det) if det is not None else fs.run(sc)
    return sc.name, detector, {k: r[k] for k in ("err_mean_px", "loss_pct", "acq_s", "reacq_s")}, \
        holds(r), (det.overrides if det is not None else [])


def holds(r):
    t = fs.TARGETS
    return bool(r["acq_s"] is not None and r["acq_s"] <= t["acq_s"] and r["err_mean_px"] <= t["err_mean_px"]
                and r["loss_pct"] < t["loss_pct"] and (r["reacq_s"] is None or r["reacq_s"] <= t["reacq_s"]))


def tune(workers):
    cells = tune_cells()
    print(f"tuning on {len(cells)} cells, seeds {TUNE_SEEDS[0]} to {TUNE_SEEDS[-1]}; margins {MARGINS}")
    with ProcessPoolExecutor(max_workers=workers) as ex:
        logs = list(ex.map(_probe_job, cells))
    frames = [fr for _, log, _ in logs for fr in log]
    print(f"{len(frames)} frames with a classical detection and 2 or more peaks")
    rows = []
    for M in MARGINS:
        right = wrong = neutral = 0
        for s, dist in frames:
            j = 1 + int(np.argmax(s[1:]))
            if s[j] - s[0] > M:
                ok0, okj = dist[0] <= RIGHT_PX, dist[j] <= RIGHT_PX
                right += okj and not ok0
                wrong += ok0 and not okj
                neutral += ok0 == okj
        rows.append((M, right, wrong, neutral))
        print(f"  margin {M:.1f}: overrides right {right}, wrong {wrong}, neither {neutral}")
    safe = [r for r in rows if r[2] == 0]
    pick = safe[0] if safe and safe[0][1] > 0 else rows[-1]
    print(f"rule: smallest margin with no wrong override, the largest if it gains none -> {pick[0]:.1f}")
    oracle = sum(1 for s, dist in frames if dist[0] > RIGHT_PX and min(dist[1:]) <= RIGHT_PX)
    print(f"oracle: {oracle} of {len(frames)} frames have the beacon on a peak other than the classical one")
    return pick[0], cells


def tune_confirm(margin, cells, workers):
    jobs = [(sc, d, margin) for sc in cells for d in ("classical", "cnn")]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        out = list(ex.map(_loop_job, jobs))
    res = {(n, d): (r, h, o) for n, d, r, h, o in out}
    moved = [(n, res[(n, "classical")][0]["err_mean_px"], res[(n, "cnn")][0]["err_mean_px"],
              len(res[(n, "cnn")][2])) for n, d, *_ in out if d == "cnn"
             and res[(n, "cnn")][0] != res[(n, "classical")][0]]
    hc = sum(res[(sc.name, "classical")][1] for sc in cells)
    hn = sum(res[(sc.name, "cnn")][1] for sc in cells)
    ov = sum(len(res[(sc.name, "cnn")][2]) for sc in cells)
    print(f"closed loop at margin {margin}: classical holds {hc} of {len(cells)}, network {hn}; "
          f"{ov} overrides; {len(moved)} cells moved")
    for n, a, b, k in moved:
        print(f"  {n}: {a:.3f} -> {b:.3f} px, {k} overrides")


# ------------------------------------------------------------------ held out, run once each
def heldout():
    net = cnn.load()
    X, R, y = patches(HELDOUT_SEED, 8000)
    Xs, ys = synth_set(4000, SYNTH_SEED)
    out = {
        "network_own_generator": accuracy(net, X, y),
        "logistic_own_generator_raw_input": logistic_accuracy(R, y),
        "network_synth_patch": float(((cnn.forward(net, Xs.reshape(-1, P, P).astype(np.float32))[0] > 0)
                                      == (ys > 0.5)).mean()),
        "logistic_synth_patch": float((((Xs @ ai_scorer.trained()[0] + ai_scorer.trained()[1]) > 0)
                                       == (ys > 0.5)).mean()),
        "patches": {"own_generator": len(y), "own_seed": HELDOUT_SEED,
                    "synth_patch": len(ys), "synth_seed": SYNTH_SEED},
    }
    for k, v in out.items():
        print(f"  {k}: {v}")
    return out


def _ab_job(args):
    sc, detector = args
    det = None
    if detector == "cnn":
        det = cnn.cnn_detector(flat_top=(sc.target_shape == "square"))
    elif detector == "learned":
        det = ai_scorer.learned_detector()
    r = fs.run(sc, detector=det) if det is not None else fs.run(sc)
    keep = ("acq_s", "reacq_s", "err_mean_px", "err_p95_px", "err_max_px", "loss_pct", "sat_pct")
    return sc.name, detector, {**{k: r[k] for k in keep}, "det_met": sum((
        r["acq_s"] is not None and r["acq_s"] <= fs.TARGETS["acq_s"],
        r["err_mean_px"] <= fs.TARGETS["err_mean_px"], r["loss_pct"] < fs.TARGETS["loss_pct"],
        r["reacq_s"] is None or r["reacq_s"] <= fs.TARGETS["reacq_s"])),
        "overrides": getattr(det, "overrides", None)}


def cost(frames=300):
    """Median detect() time per frame, classical and network, on the same frames, alternated."""
    out = {}
    for name in ("baseline clear circular", "salt&pepper 10% (annexure max)", "WORST CASE all-max"):
        sc = next(s for s in fs.scenarios() if s.name == name)
        src = fs.SceneFrameSource(sc)
        imgs = [src.frame(i * fs.DT, 0.0, 0.0) for i in range(frames)]
        truth = [None] * frames
        cl, nn = fs.Detector(), cnn.cnn_detector()
        tc, tn = [], []
        for i, img in enumerate(imgs):
            pred = None if i % 10 == 0 else fs.Prediction(truth[i - 1] or (320.0, 240.0))
            for det, ts in ((cl, tc), (nn, tn)) if i % 2 else ((nn, tn), (cl, tc)):
                t0 = time.perf_counter()
                d = det.detect(img, predict=pred)
                ts.append(time.perf_counter() - t0)
            truth[i] = (d[0], d[1]) if d else None
        out[name] = {"classical_ms": 1e3 * statistics.median(tc), "network_ms": 1e3 * statistics.median(tn)}
        print(f"  {name}: classical {out[name]['classical_ms']:.2f} ms, network {out[name]['network_ms']:.2f} ms")
    return out


def ab(workers):
    scs = fs.scenarios()
    jobs = [(sc, d) for d in ("classical", "learned", "cnn") for sc in scs]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        rows = list(ex.map(_ab_job, jobs))
    res = {d: {} for d in ("classical", "learned", "cnn")}
    for name, d, r in rows:
        res[d][name] = {k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()}
    for d in res:
        res[d]["scenarios_meeting_four_targets"] = sum(v["det_met"] == 4 for v in res[d].values())
    for sc in scs:
        c, l_, n = (res[d][sc.name] for d in ("classical", "learned", "cnn"))
        print(f"{sc.name:<34} err {c['err_mean_px']:>7} / {l_['err_mean_px']:>7} / {n['err_mean_px']:>7} px"
              f"  loss {c['loss_pct']:>6} / {l_['loss_pct']:>6} / {n['loss_pct']:>6} %"
              f"  met {c['det_met']}/{l_['det_met']}/{n['det_met']}  overrides {len(n['overrides'])}")
    print("four targets met: classical {} / learned {} / network {} of 12".format(
        *(res[d]["scenarios_meeting_four_targets"] for d in res)))
    # (d) the compound worst case on hard_conditions.py's report seeds, 10 to 19
    worst = next(s for s in scs if s.name.startswith("WORST"))
    wjobs = [(dataclasses.replace(worst, name=f"{worst.name} | {s}", seed=s), d)
             for d in ("classical", "learned", "cnn") for s in range(10, 20)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        wrows = list(ex.map(_ab_job, wjobs))
    res["worst_case_report_seeds"] = {d: {n: {k: (round(v, 3) if isinstance(v, float) else v)
                                              for k, v in r.items()} for n, dd, r in wrows if dd == d}
                                      for d in ("classical", "learned", "cnn")}
    for d, runs in res["worst_case_report_seeds"].items():
        e = statistics.median(r["err_mean_px"] for r in runs.values())
        lo = statistics.median(r["loss_pct"] for r in runs.values())
        ov = sum(len(r["overrides"] or []) for r in runs.values())
        print(f"worst case, seeds 10 to 19, {d}: median error {e:.2f} px, median loss {lo:.2f}%, "
              f"{sum(r['det_met'] == 4 for r in runs.values())} of 10 meet four targets, overrides {ov}")
    return res


def quick():
    rng = np.random.default_rng(0)
    net = init(rng)
    X, _, y = patches(1, 64)
    x = cnn.normalise(X).astype(np.float64)
    _, G = grads(net, x, y, l2=0.0)
    worst = 0.0
    for k in cnn.PARAMS:
        flat = net[k].reshape(-1)
        for i in rng.choice(flat.size, min(4, flat.size), replace=False):
            old = flat[i]
            flat[i] = old + 1e-6
            up = grads(net, x, y, l2=0.0)[0]
            flat[i] = old - 1e-6
            dn = grads(net, x, y, l2=0.0)[0]
            flat[i] = old
            num, ana = (up - dn) / 2e-6, G[k].reshape(-1)[i]
            worst = max(worst, abs(num - ana) / max(1e-8, abs(num) + abs(ana)))
    print(f"gradient check: worst relative difference {worst:.2e} on 24 parameters")
    assert worst < 1e-4, worst
    X, _, y = patches(2, 2048)
    tiny = train(cnn.normalise(X).astype(np.float64), y, epochs=1, log=print)
    print(f"tiny training accuracy {accuracy(tiny, X, y):.4f} (2,048 patches, 1 epoch)")
    sc = fs.Scenario("quick", salt_pepper=0.10, noise_sigma=8, duration_s=2.0, seed=1)
    det = cnn.CNNDetector(tiny)
    r = fs.run(sc, detector=det)
    print(fs.fmt(r) + f"  overrides {len(det.overrides)}")
    print("quick run: nothing written")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    for flag in ("train", "check", "tune", "heldout", "ab", "quick"):
        ap.add_argument(f"--{flag}", action="store_true")
    ap.add_argument("--workers", type=int, default=4, help="processes for the loop runs (at most 4 here)")
    a = ap.parse_args(argv)
    if a.quick:
        quick()
    if a.train or a.check:
        t0 = time.perf_counter()
        net, acc = build()
        print(f"training accuracy {acc:.4f}; weights digest {digest(net)}; {time.perf_counter() - t0:.0f} s")
        Xt, Rt, yt = patches(TUNE_SEED, 8000)
        print(f"tuning patches (seed {TUNE_SEED}, 8,000): network {accuracy(net, Xt, yt):.4f}, "
              f"logistic on the raw frame {logistic_accuracy(Rt, yt):.4f}")
        if a.train:
            np.savez(cnn.WEIGHTS, **net)
            print(f"wrote {cnn.WEIGHTS.name}")
        else:
            ref = cnn.load()
            same = all(np.array_equal(net[k], ref[k]) for k in cnn.PARAMS)
            print("check: " + ("the committed weights, bit for bit" if same else "DIFFERENT from the committed weights"))
            if not same:
                return 1
    if a.tune:
        margin, cells = tune(a.workers)
        tune_confirm(margin, cells, a.workers)
    if a.heldout or a.ab:
        out = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}
        if a.heldout:
            print("held-out patch accuracy")
            out["heldout_patch_accuracy"] = heldout()
        if a.ab:
            print("the 12 published scenarios: classical / learned (logistic) / network")
            out["ab"] = ab(a.workers)
            print("per-frame cost, median over 300 frames, on a loaded machine")
            out["cost_ms"] = cost()
        out["margin"] = cnn.CNNDetector.MARGIN
        out["weights_digest"] = digest(cnn.load())
        RESULTS.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {RESULTS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
