"""Learned spot scorer for PS 26169: the AI component, measured.

The spike's measured failure mode is detection under impulse noise: a salt
pixel can win the argmax and capture the lock (worst frame 451 px under 10%
salt-and-pepper). This module trains a small logistic scorer on 21x21 patches
(beacon point-spread function vs impulse/noise), ranks the top-K candidate
peaks with it, and re-runs the spike's 11 scenarios classical vs AI-assisted
under identical conditions.

Labels are free: the simulator knows where the beacon is. No external data,
no GPU; numpy only. Honest by construction: whatever the A/B shows is what
ships on the slide, including a negative result.

Run: python ai_scorer.py           (writes ai_scorer_results.json)
     python ai_scorer.py --quick   (smoke test, seconds, writes nothing)
"""

import argparse
import dataclasses
import json
import math
import threading

import numpy as np

# Run as a script from core/, this module is `ai_scorer` beside `fsoc_spike`. Imported by
# core.fsoc_spike.make_detector() from the repository root, it is `core.ai_scorer`, and a
# bare `import fsoc_spike` would fail there because core/ is not on the path.
if __package__:
    from . import fsoc_spike as fs
else:
    import fsoc_spike as fs

P = 21          # patch size
HALF = P // 2
TOPK = 6
SCORE_FLOOR = 0.5
RNG = np.random.default_rng(2026)


# ---------------------------------------------------------------- training data
def synth_patch(positive):
    gain = float(RNG.uniform(0.35, 1.0))
    off = float(RNG.uniform(-5, 25))
    bg = 18.0 * gain + off
    img = np.full((P, P), bg, np.float32)
    if positive:
        spot = float(RNG.uniform(5, 20))
        sigma = max(0.7, spot / 4.0) + float(RNG.uniform(0.8, 2.2))
        cx = HALF + float(RNG.uniform(-2, 2))
        cy = HALF + float(RNG.uniform(-2, 2))
        yy, xx = np.mgrid[0:P, 0:P].astype(np.float32)
        img += 210.0 * gain * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * sigma * sigma))
    img += RNG.normal(0, float(RNG.uniform(4, 20)), img.shape).astype(np.float32)
    n_imp = int(RNG.integers(0, 4)) if positive else int(RNG.integers(1, 7))
    for _ in range(n_imp):
        # impulses biased toward the centre: the confuser is a spike AT the peak
        ix = int(np.clip(RNG.normal(HALF, 4), 0, P - 1))
        iy = int(np.clip(RNG.normal(HALF, 4), 0, P - 1))
        img[iy, ix] = 255.0 if RNG.random() < 0.5 else 0.0
    img = np.clip(img, 0, 255)
    med = float(np.median(img))
    mad = float(np.median(np.abs(img - med))) + 1e-6
    return ((img - med) / (1.4826 * mad)).clip(-10, 60).reshape(-1) / 10.0


def train(n_per_class=8000, epochs=300, lr=0.5, l2=1e-4):
    X = np.stack([synth_patch(i < n_per_class) for i in range(2 * n_per_class)])
    y = np.concatenate([np.ones(n_per_class), np.zeros(n_per_class)])
    idx = RNG.permutation(len(y))
    X, y = X[idx], y[idx]
    w = np.zeros(X.shape[1])
    b = 0.0
    n = len(y)
    for _ in range(epochs):
        z = X @ w + b
        p = 1.0 / (1.0 + np.exp(-z))
        g = p - y
        w -= lr * (X.T @ g / n + l2 * w)
        b -= lr * float(g.mean())
    acc = float((((X @ w + b) > 0) == (y > 0.5)).mean())
    return w, b, acc


def heldout_accuracy(w, b, n_per_class=4000, seed=26169):
    """Accuracy on patches the scorer never trained on: the same generator, its own seed.

    Training accuracy alone cannot show the weights generalise; this draws fresh patches
    from a stream training never touched, and restores the module's stream after.
    """
    global RNG
    saved, RNG = RNG, np.random.default_rng(seed)
    try:
        X = np.stack([synth_patch(i < n_per_class) for i in range(2 * n_per_class)])
    finally:
        RNG = saved
    y = np.arange(2 * n_per_class) < n_per_class
    return float((((X @ w + b) > 0) == y).mean())


_TRAINED = None
_TRAIN_LOCK = threading.Lock()


def trained():
    """(w, b, training accuracy) for the published scorer, trained once per process.

    Training draws every patch from the module's RNG, so the weights depend on how many
    draws came before. Reseeding here makes them the ones a fresh `python ai_scorer.py`
    publishes whatever ran first in this process, and the cache means the loop pays the
    training once, not once per scenario or per frame.
    """
    global RNG, _TRAINED
    # Locked because a window may train in the background while its main thread asks for the
    # detector: two first calls would interleave their draws on the shared RNG and cache
    # weights that no seeded run produces.
    with _TRAIN_LOCK:
        if _TRAINED is None:
            RNG = np.random.default_rng(2026)
            _TRAINED = train()
    return _TRAINED


def learned_detector():
    """The detector fsoc_spike.make_detector() returns for `detector = "learned"`."""
    w, b, _ = trained()
    return AIDetector(w, b)


def extract_patch(img, cx, cy):
    # Clamped to the frame handed in, not to the 640x480 sensor constants: in the loop
    # (TASK-A15) a scenario may set any screen size.
    fh, fw = img.shape[:2]
    x0, y0 = int(round(cx)) - HALF, int(round(cy)) - HALF
    x0 = max(0, min(fw - P, x0))
    y0 = max(0, min(fh - P, y0))
    p = img[y0:y0 + P, x0:x0 + P].astype(np.float32)
    med = float(np.median(p))
    mad = float(np.median(np.abs(p - med))) + 1e-6
    return ((p - med) / (1.4826 * mad)).clip(-10, 60).reshape(-1) / 10.0


class AIDetector(fs.Detector):
    """The spike's detector with a learned candidate re-ranker: top-K peaks on
    the smoothed map, each scored on the raw image patch, best score wins."""

    def __init__(self, w, b, k=6.0, win=9):
        super().__init__(k=k, win=win)
        self.w, self.b = w, b

    def detect(self, img, predict=None, roi=fs.SEARCH_ROI_PX):
        f = img.astype(np.float32)
        # Every window below is bounded by this frame's size, as Detector's are since TASK-A5.
        # Bounded by the 640x480 constants, a larger frame was searched in its top-left
        # corner only. At 640x480, where every published number comes from, nothing changes.
        fh, fw = f.shape[:2]
        med = float(np.median(f))
        mad = float(np.median(np.abs(f - med))) + 1e-6
        sigma = 1.4826 * mad
        acc = np.zeros_like(f)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                acc += np.roll(np.roll(f, dy, axis=0), dx, axis=1)
        sm = acc / 9.0
        thr = med + self.k * (sigma / 3.0)

        if predict is not None:
            px, py = predict
            roi = getattr(predict, "roi", roi)
            rx0, rx1 = int(max(0, px - roi)), int(min(fw, px + roi + 1))
            ry0, ry1 = int(max(0, py - roi)), int(min(fh, py + roi + 1))
            if rx1 - rx0 < 3 or ry1 - ry0 < 3:
                return None
            view = sm[ry0:ry1, rx0:rx1].copy()
            ox, oy, kk = rx0, ry0, 3
        else:
            view = sm.copy()
            ox, oy, kk = 0, 0, TOPK

        best = None
        for _ in range(kk):
            jy, jx = np.unravel_index(int(np.argmax(view)), view.shape)
            if view[jy, jx] < thr:
                break
            iy, ix = jy + oy, jx + ox
            score = 1.0 / (1.0 + math.exp(-(float(extract_patch(f, ix, iy) @ self.w) + self.b)))
            if best is None or score > best[0]:
                best = (score, ix, iy)
            y0, y1 = max(0, jy - 8), min(view.shape[0], jy + 9)
            x0, x1 = max(0, jx - 8), min(view.shape[1], jx + 9)
            view[y0:y1, x0:x1] = -1e9
        if best is None or best[0] < SCORE_FLOOR:
            return None
        _, ix, iy = best

        w_ = self.win
        y0, y1 = max(0, iy - w_), min(fh, iy + w_ + 1)
        x0, x1 = max(0, ix - w_), min(fw, ix + w_ + 1)
        patch = sm[y0:y1, x0:x1] - med
        patch = np.clip(patch, 0, None)
        tot = float(patch.sum())
        if tot <= 1e-6:
            return None
        yy, xx = np.mgrid[y0:y1, x0:x1]
        cx = float((patch * xx).sum() / tot)
        cy = float((patch * yy).sum() / tot)
        snr = (float(sm[iy, ix]) - med) / (sigma / 3.0)
        return cx, cy, snr


def main(argv=None):
    ap = argparse.ArgumentParser(description="classical vs learned spot scorer, A/B")
    ap.add_argument("--quick", action="store_true",
                    help="smoke test: a small training set and three short scenarios; "
                         "writes nothing and its numbers are not the published ones")
    args = ap.parse_args(argv)

    n, epochs = (500, 60) if args.quick else (8000, 300)
    print("training the spot scorer (numpy logistic, 21x21 patches)...")
    # The full run takes its weights from trained(), the function the loop's
    # `detector = "learned"` uses, so the two cannot drift apart.
    w, b, acc = train(n_per_class=n, epochs=epochs) if args.quick else trained()
    print(f"  training accuracy: {acc:.4f} on {2 * n:,} synthetic patches")
    n_held = 500 if args.quick else 4000
    held = heldout_accuracy(w, b, n_per_class=n_held)
    print(f"  held-out accuracy: {held:.4f} on {2 * n_held:,} unseen patches")
    scs = fs.scenarios()
    if args.quick:
        scs = [dataclasses.replace(sc, duration_s=2.0)
               for sc in scs if sc.salt_pepper or sc.name.startswith("baseline")]

    out = {"train_acc": acc, "classical": {}, "ai": {}}
    for label in ("classical", "ai"):
        print(f"\n--- {label} ---")
        passed = 0
        for sc in scs:
            r = fs.run(sc, detector=AIDetector(w, b) if label == "ai" else None)
            p, q = fs.verdict(r)
            passed += (p == q)
            out[label][r["scenario"]] = {k: (round(v, 3) if isinstance(v, float) else v)
                                         for k, v in r.items() if k != "scenario"}
            print(fs.fmt(r))
        out[label]["scenarios_passing_all_targets"] = passed
        print(f"  passing all 5 targets: {passed} of {len(scs)}")
    # appended last so every line the report and freeze table cite keeps its number
    out["heldout_acc"], out["heldout_patches"] = held, 2 * n_held
    if args.quick:
        print("\nquick run: nothing written")
        return 0

    with open("ai_scorer_results.json", "w") as f:
        json.dump(out, f, indent=1)
    print("\nwrote ai_scorer_results.json")

    for name in ("salt&pepper 10% (annexure max)", "WORST CASE all-max", "random walk, lowlight"):
        c, a = out["classical"][name], out["ai"][name]
        print(f"{name}: mean {c['err_mean_px']} -> {a['err_mean_px']} px, "
              f"max {c['err_max_px']} -> {a['err_max_px']} px, "
              f"loss {c['loss_pct']} -> {a['loss_pct']} %")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
