"""Self-check for TASK-A28: the low-light mode.

    python core/test_lowlight_mode.py

With the switch off, the detector is today's classical Detector. On (the default), the verifier's trust applies only while the beacon is faint in
a dark frame, with hysteresis and a per-call log, and a scene that is not dark, the compound worst case included,
is left bit for bit. About a minute. Scenario seed 901 only: never a tuning, published or report seed.
"""

import dataclasses
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core import ai_verifier as av, lowlight_mode as lm  # noqa: E402

SAME = ("acq_s", "reacq_s", "err_mean_px", "err_p95_px", "err_max_px", "loss_pct", "sat_pct", "frames")
NET = av.load()


class mode:
    """The switches on, as `--set Detector.LOWLIGHT_MODE=True` would set them; restored on exit."""

    def __init__(self, on=True, dark=True, net=True):
        self.new = (on, dark, net)

    def __enter__(self):
        self.old = (fs.Detector.LOWLIGHT_MODE, fs.Detector.LOWLIGHT_DARK, fs.Detector.LOWLIGHT_NET)
        fs.Detector.LOWLIGHT_MODE, fs.Detector.LOWLIGHT_DARK, fs.Detector.LOWLIGHT_NET = self.new

    def __exit__(self, *exc):
        fs.Detector.LOWLIGHT_MODE, fs.Detector.LOWLIGHT_DARK, fs.Detector.LOWLIGHT_NET = self.old


def feed(det, snrs, dark):
    """det.detect() once per entry of `snrs` (None: no detection) on a dark or a bright frame; its answers."""
    img = np.zeros((480, 640), np.uint8) if dark else np.full((480, 640), 40, np.uint8)
    it = iter(snrs)

    def scripted(self, image, predict=None, roi=fs.SEARCH_ROI_PX):
        s = next(it)
        return None if s is None else (100.0, 100.0, s)

    orig, fs.Detector.detect = fs.Detector.detect, scripted
    try:
        return [det.detect(img) for _ in snrs]
    finally:
        fs.Detector.detect = orig


def compare(sc):
    """(the classical run, the run with the mode on, that run's detector) for one scenario."""
    with mode(on=False):
        base = fs.run(sc)
    with mode():
        det = fs.make_detector(sc)
        assert type(det) is lm.LowLightDetector
        got = fs.run(sc, detector=det)
    return base, got, det


def test_switch_off_is_classical():
    sc = fs.Scenario("off", motion="circular", seed=901, duration_s=3.0)
    with mode(on=False):
        assert type(fs.make_detector(sc)) is fs.Detector
        a, b = fs.run(sc), fs.run(sc, detector=fs.Detector())
    assert all(a[k] == b[k] for k in SAME), [(k, a[k], b[k]) for k in SAME if a[k] != b[k]]
    with mode():   # the verifier's own choice is not the mode's
        assert type(fs.make_detector(dataclasses.replace(sc, detector="verifier"))) is av.VerifierDetector


def test_default_is_on():
    assert (fs.Detector.LOWLIGHT_MODE, fs.Detector.LOWLIGHT_DARK, fs.Detector.LOWLIGHT_NET) == (True, True, True)
    assert type(fs.make_detector(fs.Scenario("default"))) is lm.LowLightDetector


def test_hysteresis_trust_and_log():
    det = lm.LowLightDetector(NET, dark=True, use_net=False)
    out = feed(det, [20.0] * 12, dark=True)
    assert det.events[0][:2] == (7, "engage"), det.events            # the 8th detection
    assert out[6] == (100.0, 100.0, 20.0) and out[7] == (100.0, 100.0, 80.0), out[5:9]
    feed(det, [45.0] * 30, dark=True)                                  # between the thresholds: stays on
    assert det.engaged and len(det.events) == 1
    feed(det, [80.0] * 12, dark=True)                                  # above SNR_OFF: releases
    assert not det.engaged and det.events[-1][1] == "release"
    feed(det, [20.0] * 40, dark=True)                                  # faint and dark again: engages again
    assert det.engaged and [e[1] for e in det.events] == ["engage", "release", "engage"], det.events
    assert [row[0] for row in det.log] == list(range(94))              # one row per call
    assert det.log[7][4] and not det.log[6][4] and len(det.trusted) > 0


def test_dark_qualifier_and_missing_detections():
    d2 = lm.LowLightDetector(NET, dark=True, use_net=False)
    out = feed(d2, [20.0] * 30, dark=False)      # faint on a bright frame: candidate 2 stays off
    assert not d2.events and all(o == (100.0, 100.0, 20.0) for o in out)
    d1 = lm.LowLightDetector(NET, dark=False, use_net=False)
    feed(d1, [20.0] * 30, dark=False)            # candidate 1 has no dark test
    assert d1.engaged
    d3 = lm.LowLightDetector(NET, dark=True, use_net=False)
    out = feed(d3, [None, None, 20.0, None] + [20.0] * 9, dark=True)
    assert out[0] is None and d3.log[0][1:] == (None, None, None, False) and d3.seen == 10
    assert d3.log[3][1] is None and d3.log[3][2] == d3.log[2][2]      # a miss leaves E where it was


def test_low_light_engages_and_helps():
    sc = fs.Scenario("ll", motion="random", atmosphere="lowlight", noise_sigma=10, seed=901, duration_s=5.0)
    base, got, det = compare(sc)
    rows = [r for r in det.log if r[1] is not None]
    assert len(det.events) == 1 and det.events[0][1] == "engage" and 7 <= det.events[0][0] <= 10, det.events
    assert sum(r[4] for r in rows) >= 0.95 * len(rows), (sum(r[4] for r in rows), len(rows))
    assert got["err_mean_px"] < base["err_mean_px"], (base["err_mean_px"], got["err_mean_px"])


def test_bright_and_worst_case_are_left_bit_for_bit():
    worst = next(s for s in fs.scenarios() if s.name.startswith("WORST"))
    for sc in (fs.Scenario("bright", motion="circular", seed=901, duration_s=3.0),
               dataclasses.replace(worst, seed=901, duration_s=4.0)):
        base, got, det = compare(sc)
        assert not det.events and not any(r[4] for r in det.log), sc.name
        assert all(base[k] == got[k] for k in SAME), (sc.name, [(k, base[k], got[k]) for k in SAME if base[k] != got[k]])


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t0 = time.time()
        t()
        print(f"PASS  {t.__name__} ({time.time() - t0:.1f} s)")
    print(f"RESULT: PASS ({len(tests)} checks)")
