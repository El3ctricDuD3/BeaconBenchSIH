"""TASK-A28: a low-light mode. The AI verifier's help (core/ai_verifier.py, TASK-A17b) is applied only while
the beacon is faint in a dark frame; every other frame returns the classical detection bit for bit.

fsoc_spike.Detector runs unchanged. Two estimates are kept over the detections it returns: E, an exponential
average of the classical SNR, and D, the same average of the fraction of pixels at 0 (ALPHA = 1/16: about 16
detections, half a second at 30 fps). Once WARMUP detections are in, the mode engages when E < SNR_ON and
D >= DARK_ON, and releases when E > SNR_OFF or D < DARK_OFF; `dark` False (candidate 1) ignores D. While
engaged, A17b's TRUST applies: a detection the verifier gives p >= P_TRUST, whose SNR is under SNR_TRUST, is
passed to the tracker at SNR_TRUST. `use_net` False is the no-network control: every detection under SNR_TRUST
is trusted. Every detect() call is a row of `log` and every switch an entry of `events`.

The switch is fsoc_spike.Detector.LOWLIGHT_MODE, with LOWLIGHT_DARK and LOWLIGHT_NET (set at the end of that
file, all True: on since the four bars of TASK-A28's pre-registration were met), read by make_detector for
`detector = "classical"`. LOWLIGHT_MODE False is today's classical detector, bit for bit. The constants, the
tuning and the held-out measurement: TASK-A28's pre-registration.
"""

import numpy as np

# Imported as fsoc_spike was (`core.lowlight_mode` from the repository root, `lowlight_mode` from core/)
if __package__:
    from . import ai_verifier as av, fsoc_spike as fs
else:
    import ai_verifier as av
    import fsoc_spike as fs


class LowLightDetector(av.VerifierDetector):
    """fsoc_spike.Detector, with the verifier's TRUST applied only while the low-light mode is engaged."""

    ALPHA = 1.0 / 16.0                # weight of each detection in E and D
    WARMUP = 8                        # detections seen before the mode can engage
    SNR_ON, SNR_OFF = 40.0, 50.0      # engage below the first, release above the second
    DARK_ON, DARK_OFF = 0.25, 0.20    # share of pixels at 0: engage at or above the first, release below the second
    STEP = 4                          # D is read from every 4th row and column

    def __init__(self, net, flat_top=False, dark=True, use_net=True):
        super().__init__(net, flat_top=flat_top)
        self.dark, self.use_net = dark, use_net
        self.snr = self.dark_frac = None   # E and D
        self.seen = 0                      # detections so far
        self.engaged = False
        self.log = []      # one row per detect() call: (call, classical SNR or None, E, D, engaged)
        self.events = []   # one entry per switch: (call, "engage" or "release", E, D)

    def _observe(self, call, snr, img):
        s = img[::self.STEP, ::self.STEP]
        dark = np.count_nonzero(s <= 0) / s.size
        if self.snr is None:
            self.snr, self.dark_frac = snr, dark
        else:
            self.snr += self.ALPHA * (snr - self.snr)
            self.dark_frac += self.ALPHA * (dark - self.dark_frac)
        self.seen += 1
        if self.seen < self.WARMUP:
            return
        if not self.engaged:
            if self.snr < self.SNR_ON and (not self.dark or self.dark_frac >= self.DARK_ON):
                self.engaged = True
                self.events.append((call, "engage", self.snr, self.dark_frac))
        elif self.snr > self.SNR_OFF or (self.dark and self.dark_frac < self.DARK_OFF):
            self.engaged = False
            self.events.append((call, "release", self.snr, self.dark_frac))

    def detect(self, img, predict=None, roi=fs.SEARCH_ROI_PX):
        self.calls += 1
        call = self.calls - 1
        d = fs.Detector.detect(self, img, predict, roi)
        if d is None:                      # no detection is no evidence: E, D and the state hold
            self.log.append((call, None, self.snr, self.dark_frac, self.engaged))
            return None
        self._observe(call, float(d[2]), img)
        self.log.append((call, float(d[2]), self.snr, self.dark_frac, self.engaged))
        if not self.engaged or d[2] >= self.SNR_TRUST:
            return d
        if self.use_net:
            f, peaks = self.candidates(img, predict, roi)
            if not peaks or float(av.probability(self.net, av.features(img, f, peaks[:1]))[0]) < self.P_TRUST:
                return d
        self.trusted.append(call)
        return d[0], d[1], self.SNR_TRUST


def lowlight_detector(flat_top=False):
    """The detector fsoc_spike.make_detector() returns for `detector = "classical"` while Detector.LOWLIGHT_MODE
    is on, as Detector.LOWLIGHT_DARK (candidate 2, else 1) and LOWLIGHT_NET (the gate, else the control) say."""
    return LowLightDetector(av.verifier_detector(flat_top=flat_top).net, flat_top=flat_top,
                            dark=fs.Detector.LOWLIGHT_DARK, use_net=fs.Detector.LOWLIGHT_NET)
