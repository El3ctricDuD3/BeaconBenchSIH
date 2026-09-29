"""TASK-A17b: an AI verifier over the classical detector's peaks, which sets how far the tracker
trusts a detection.

Where the loop fails, the tracker fails, not detection: on tuning seeds the beacon sat on a peak
other than the classical detector's in 1 frame in 3,600 (tasks/TASK-A17.md, finding 1). In a
clipped low-light frame the classical SNR, from TASK-A12's clip-aware noise, reads a correct
detection as weak, and the tracker, whose measurement noise is r = 400 / snr, then trails a
randomly moving beacon (finding 2). VerifierDetector runs fsoc_spike.Detector unchanged, scores
its peak with a small MLP on 12 blob features (12-16-8-1, tanh, the shape of ASTRAQ's verifier),
and acts in two ways only:

- TRUST: if the verifier gives the classical peak p >= P_TRUST and the classical SNR is below
  SNR_TRUST, the tracker is told SNR_TRUST, so it follows a detection the verifier is sure of.
- VETO: if p < P_VETO, the frame returns no detection (P_VETO = 0 turns it off).

Every other frame returns the classical detection bit for bit, and a frame on which the classical
detector finds nothing returns nothing: the verifier never adds a detection or moves one. NumPy
only; the weights are core/verifier_weights.npz, which `python core/verifier_train.py --train`
rebuilds from its stated seeds. Design, tuning and held-out measurement: tasks/TASK-A17b.md.
"""

from pathlib import Path

import numpy as np

# Imported as fsoc_spike was (`core.ai_verifier` from the repository root, `ai_verifier` from core/)
if __package__:
    from . import fsoc_spike as fs
    from .cnn_detector import CNNDetector
else:
    import fsoc_spike as fs
    from cnn_detector import CNNDetector

WEIGHTS = Path(__file__).resolve().with_name("verifier_weights.npz")
PARAMS = ("mu", "sd", "w1", "b1", "w2", "b2", "w3", "b3")
R = 10                                   # a peak is judged on the 21 x 21 around it
N_FEATURES = 12
_YY, _XX = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float64)
_RING = (np.hypot(_YY, _XX) >= 6) & (np.hypot(_YY, _XX) <= 9)
_CORE = (np.abs(_YY) <= 4) & (np.abs(_XX) <= 4)


def frame_stats(img, f):
    """The context a peak is judged in: median and MAD noise of the detector's image on every 4th
    pixel, and the fractions of the raw frame at 0 and at 255."""
    s = f[::4, ::4]
    med = float(np.median(s))
    sigma = 1.4826 * float(np.median(np.abs(s - med))) + 1e-3
    r = img[::4, ::4]
    return med, sigma, np.count_nonzero(r <= 0) / r.size, np.count_nonzero(r >= 255) / r.size


def features(img, f, peaks, stats=None):
    """(k, 12) blob features of peaks [(x, y), ...], brightest first, on the detector's image f;
    img is the raw frame. Windows wrap at the frame edge, as the detector's smoothing does."""
    med, sigma, clip, imp = stats if stats is not None else frame_stats(img, f)
    fh, fw = f.shape[:2]
    out = np.zeros((len(peaks), N_FEATURES))
    a_top = None
    for i, (x, y) in enumerate(peaks):
        S = fs._box3(f, y - R, y + R + 1, x - R, x + R + 1).astype(np.float64)
        a = float(S[R, R]) - med                          # the peak's smoothed contrast
        a_top = max(a, 1e-3) if a_top is None else a_top
        core = np.clip(S - med, 0.0, None) * _CORE
        tot = float(core.sum()) + 1e-9
        mx, my = float((core * _XX).sum()) / tot, float((core * _YY).sum()) / tot
        vxx = float((core * (_XX - mx) ** 2).sum()) / tot
        vyy = float((core * (_YY - my) ** 2).sum()) / tot
        vxy = float((core * (_XX - mx) * (_YY - my)).sum()) / tot
        tr, det = vxx + vyy, vxx * vyy - vxy * vxy
        disc = max(tr * tr / 4.0 - det, 0.0) ** 0.5
        l1, l2 = tr / 2.0 + disc, max(tr / 2.0 - disc, 1e-3)
        raw = img[np.ix_(np.arange(y - 2, y + 3) % fh, np.arange(x - 2, x + 3) % fw)].astype(np.float64)
        pos = max(a, 0.0)
        out[i] = (np.log1p(pos / (sigma / 3.0)),                        # SNR on the MAD noise
                  np.log1p(pos) / 6.0,                                   # contrast, counts
                  min(max(a / a_top, -1.0), 1.0),                        # against the brightest
                  np.log1p(np.count_nonzero(S >= med + a / 2.0)) / 6.0,  # area over half height
                  np.log1p(tr) / 3.0,                                    # spread
                  min(np.log(max(l1, 1e-3) / l2) / 3.0, 3.0),            # elongation
                  min(max((float(S[_RING].mean()) - med) / max(a, 1e-3), -1.0), 1.0),  # ring
                  min(max((float(raw[1:4, 1:4].max()) - float(S[R, R])) / (pos + sigma), -2.0), 5.0),
                  np.count_nonzero(raw >= 255) / 25.0,                   # saturated neighbours
                  clip, imp, np.log(sigma) / 4.0)                        # the frame's context
    return out


def logits(net, X):
    h = np.tanh(((X - net["mu"]) / net["sd"]) @ net["w1"] + net["b1"])
    h = np.tanh(h @ net["w2"] + net["b2"])
    return (h @ net["w3"] + net["b3"])[:, 0]


def probability(net, X):
    return 0.5 * (1.0 + np.tanh(0.5 * logits(net, X)))   # the sigmoid, no overflow warning


def load(path=WEIGHTS):
    with np.load(path) as z:
        return {k: z[k] for k in PARAMS}


class VerifierDetector(CNNDetector):
    """fsoc_spike.Detector, with the verifier setting how far the tracker trusts its peak."""

    # Frozen in tasks/TASK-A17b.md before any held-out run, from tuning seeds only: 6 candidates
    # (SNR_TRUST 40, 80, 160; P_VETO 0, 0.05) on 84 tuning cells; 80 and 160 tied at 77 of 84
    # against classical's 67, and the rule took the lower level, veto off.
    P_TRUST = 0.9
    SNR_TRUST = 80.0
    P_VETO = 0.0
    K_TRACK = K_SEARCH = 1   # only the classical peak is judged: a re-ranker has no headroom here

    def __init__(self, net, flat_top=False):
        super().__init__(net, flat_top=flat_top)
        self.trusted = []    # detect() calls, counted from 0, on which TRUST raised the SNR
        self.vetoed = []     # and those on which VETO withheld the detection

    def detect(self, img, predict=None, roi=fs.SEARCH_ROI_PX):
        self.calls += 1
        d = fs.Detector.detect(self, img, predict, roi)
        if d is None:
            return None
        f, peaks = self.candidates(img, predict, roi)
        if not peaks:
            return d
        p = float(probability(self.net, features(img, f, peaks[:1]))[0])
        if p < self.P_VETO:
            self.vetoed.append(self.calls - 1)
            return None
        if p >= self.P_TRUST and d[2] < self.SNR_TRUST:
            self.trusted.append(self.calls - 1)
            return d[0], d[1], self.SNR_TRUST
        return d


_NET = None


def verifier_detector(flat_top=False):
    """The detector fsoc_spike.make_detector() returns for `detector = "verifier"`."""
    global _NET
    if _NET is None:
        _NET = load()
    return VerifierDetector(_NET, flat_top=flat_top)
