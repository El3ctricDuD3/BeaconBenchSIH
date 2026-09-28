"""TASK-A17: a small convolutional network re-ranks the classical detector's candidate peaks.

The classical detector (fsoc_spike.Detector) takes the brightest point of its smoothed map.
CNNDetector runs it unchanged, then scores the few brightest peaks of the same map, inside the
same search window, with a convolutional network on 21 x 21 patches. It moves to another peak
only when the network scores that peak more than MARGIN above the classical choice, and the
centroid is then the classical detector's own, taken on the chosen peak. A frame on which the
choice matches returns exactly what the classical detector returns, to the last bit, and a
frame on which the classical detector finds nothing returns nothing: the network never adds a
detection, it only chooses between the ones the classical threshold admits.

The network: a patch standardised by its median and MAD, as ai_scorer's; conv 3x3, 1 to 8
channels, ReLU; 2 x 2 max-pool; conv 3x3, 8 to 16 channels, ReLU; global average pool; dense 16
to 1; sigmoid. 1,265 parameters in core/cnn_weights.npz, which `python core/cnn_train.py
--train` rebuilds bit for bit from its stated seed. Runtime: NumPy only. The design, its tuning
and its held-out measurement are in tasks/TASK-A17.md.
"""

from pathlib import Path

import numpy as np

# fsoc_spike.make_detector() imports this as `core.cnn_detector` from the repository root; a
# script run from core/ imports it as `cnn_detector`. Either way it shares that fsoc_spike.
if __package__:
    from . import fsoc_spike as fs
else:
    import fsoc_spike as fs

P = 21                      # patch side, as ai_scorer's
HALF = P // 2
WEIGHTS = Path(__file__).resolve().with_name("cnn_weights.npz")
PARAMS = ("w1", "b1", "w2", "b2", "w3", "b3")


def normalise(patches):
    """(n, 21, 21) patches -> the network's input: (p - median) / (1.4826 MAD), clipped, / 10."""
    p = np.asarray(patches, np.float32)
    med = np.median(p, axis=(1, 2), keepdims=True)
    mad = np.median(np.abs(p - med), axis=(1, 2), keepdims=True) + 1e-6
    return ((p - med) / (1.4826 * mad)).clip(-10, 60) / 10.0


def cols(x, out):
    """The windows of a 3x3 valid convolution: (n, h, w[, c]) -> (n, out, out, 9 * c)."""
    return np.concatenate([x[:, i:i + out, j:j + out].reshape(len(x), out, out, -1)
                           for i in range(3) for j in range(3)], axis=-1)


def forward(net, x):
    """Logits for normalised patches x, shape (n, 21, 21), and the activations training needs."""
    c1 = cols(x, 19)
    z1 = c1 @ net["w1"] + net["b1"]                         # (n, 19, 19, 8)
    q = np.maximum(z1, 0.0)[:, :18, :18].reshape(len(x), 9, 2, 9, 2, -1)
    p1 = q.max(axis=(2, 4))                                 # (n, 9, 9, 8)
    c2 = cols(p1, 7)
    z2 = c2 @ net["w2"] + net["b2"]                         # (n, 7, 7, 16)
    h = np.maximum(z2, 0.0).mean(axis=(1, 2))               # (n, 16)
    return h @ net["w3"] + net["b3"], (c1, z1, q, p1, c2, z2, h)


def sigmoid(z):
    return 0.5 * (1.0 + np.tanh(0.5 * z))                  # no overflow warning at any z


def load(path=WEIGHTS):
    with np.load(path) as z:
        return {k: z[k] for k in PARAMS}


class CNNDetector(fs.Detector):
    """fsoc_spike.Detector, with the network choosing among its brightest candidate peaks."""

    # Frozen in tasks/TASK-A17.md before any held-out run, from tuning seeds only.
    MARGIN = 0.9
    K_TRACK = 3       # peaks weighed inside a locked track's window, as ai_scorer's
    K_SEARCH = 6      # peaks weighed on a full-frame search, ai_scorer.TOPK
    NMS_PX = 8        # a peak's neighbourhood, masked before the next is taken, as ai_scorer's

    def __init__(self, net, flat_top=False):
        super().__init__(flat_top=flat_top)
        self.net = net
        self.calls = 0
        self.overrides = []   # the detect() calls, counted from 0, on which the network's peak won

    def candidates(self, img, predict=None, roi=fs.SEARCH_ROI_PX):
        """The image the classical detector centroids on, and the brightest peaks of its smoothed
        map inside its search window, brightest first, so the first is the classical choice.

        The map is Detector.detect()'s own: the same impulse median, and _box3, whose values over
        any region are bit-identical to that region of the whole frame smoothed at once."""
        f = img.astype(np.float32)
        fh, fw = f.shape[:2]
        if self.IMPULSE_MEDIAN and np.count_nonzero(img >= 255) > self.IMPULSE_TRIGGER * fh * fw:
            f = fs._median3(fs._median3(img)).astype(np.float32)
        if predict is None:
            y0, y1, x0, x1, k = 0, fh, 0, fw, self.K_SEARCH
        else:
            px, py = predict
            r = getattr(predict, "roi", roi)
            x0, x1 = int(max(0, px - r)), int(min(fw, px + r + 1))
            y0, y1 = int(max(0, py - r)), int(min(fh, py + r + 1))
            k = self.K_TRACK
        view = fs._box3(f, y0, y1, x0, x1)
        peaks = []
        for _ in range(k):
            jy, jx = np.unravel_index(int(np.argmax(view)), view.shape)
            if not np.isfinite(view[jy, jx]):
                break
            peaks.append((int(jx) + x0, int(jy) + y0))
            view[max(0, jy - self.NMS_PX):jy + self.NMS_PX + 1,
                 max(0, jx - self.NMS_PX):jx + self.NMS_PX + 1] = -np.inf
        return f, peaks

    def scores(self, f, peaks):
        """The network's probability that each peak is the beacon."""
        fh, fw = f.shape[:2]
        ps = []
        for x, y in peaks:
            x0, y0 = min(max(0, x - HALF), fw - P), min(max(0, y - HALF), fh - P)
            ps.append(f[y0:y0 + P, x0:x0 + P])
        return sigmoid(forward(self.net, normalise(np.stack(ps)))[0])

    def detect(self, img, predict=None, roi=fs.SEARCH_ROI_PX):
        self.calls += 1
        d = super().detect(img, predict, roi)
        if d is None:
            return None
        f, peaks = self.candidates(img, predict, roi)
        if len(peaks) < 2 or min(f.shape[:2]) < P:
            return d
        s = self.scores(f, peaks)
        j = 1 + int(np.argmax(s[1:]))
        if s[j] - s[0] <= self.MARGIN:
            return d          # unsure, or the classical peak is the network's choice too
        at = fs.Prediction(peaks[j])
        at.roi = 1            # the classical detector, confined to the 3 x 3 around that peak
        alt = super().detect(img, predict=at)
        if alt is None:
            return d          # the peak is under the classical threshold: keep the classical one
        self.overrides.append(self.calls - 1)
        return alt


_NET = None


def cnn_detector(flat_top=False):
    """The detector fsoc_spike.make_detector() returns for `detector = "cnn"`."""
    global _NET
    if _NET is None:
        _NET = load()
    return CNNDetector(_NET, flat_top=flat_top)
