"""Self-check for TASK-A17: the convolutional network in the loop, as an opt-in detector.

    python core/test_cnn_detector.py

The default must stay classical. The network may only choose among the classical detector's own
peaks: never overriding must give the classical run to the last bit, and when it does override,
the answer is the classical centroid on the peak it chose. About a minute on a loaded machine.
"""

import dataclasses
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core import cnn_detector as cnn, scenario_io  # noqa: E402

# The weights `python core/cnn_train.py --train` writes, as tasks/TASK-A17.md records them.
WEIGHTS_SHA256 = "f868bc69c598c560c83b79bb596b8437c4ab088fb38c0f9a001c629b9615c5ac"
SAME = ("acq_s", "reacq_s", "err_mean_px", "err_p95_px", "err_max_px", "loss_pct", "sat_pct", "frames")


def test_default_is_classical_and_cnn_is_a_choice():
    sc = fs.Scenario("default")
    assert sc.detector == "classical"
    assert "cnn" in fs.DETECTORS
    det = fs.make_detector(dataclasses.replace(sc, detector="cnn"))
    assert type(det) is cnn.CNNDetector and not det.flat_top
    assert fs.make_detector(dataclasses.replace(sc, detector="cnn", target_shape="square")).flat_top


def test_weights_are_the_committed_ones():
    net = cnn.load()
    assert sum(v.size for v in net.values()) == 1265
    from core import cnn_train
    assert cnn_train.digest(net) == WEIGHTS_SHA256, cnn_train.digest(net)


def test_never_overriding_is_the_classical_run_bit_for_bit():
    for kw in (dict(salt_pepper=0.10, noise_sigma=8), dict(motion="random", atmosphere="lowlight",
                                                           noise_sigma=10)):
        sc = fs.Scenario("tuning seed 1", duration_s=4.0, induce_loss_at_s=2.0, seed=1, **kw)
        det = cnn.cnn_detector()
        det.MARGIN = float("inf")
        a, b = fs.run(sc, detector=fs.Detector()), fs.run(sc, detector=det)   # a classical run, the low-light mode off
        assert all(a[k] == b[k] for k in SAME), kw
        assert det.overrides == []


def test_an_override_takes_the_classical_centroid_on_the_chosen_peak():
    # A dim beacon and, elsewhere, a 3 x 3 block of saturated pixels: too few pixels at 255 for
    # the impulse median, so the classical detector's brightest smoothed point is the block.
    rng = np.random.default_rng(3)
    img = rng.normal(20.0, 6.0, (480, 640))
    yy, xx = np.mgrid[0:480, 0:640]
    img += 90.0 * np.exp(-((xx - 400.3) ** 2 + (yy - 250.6) ** 2) / (2 * 3.5 ** 2))
    img[100:103, 150:153] = 255.0
    img = np.clip(img, 0, 255).astype(np.uint8)
    classical = fs.Detector().detect(img)
    assert abs(classical[0] - 151) < 2 and abs(classical[1] - 101) < 2, classical
    det = cnn.cnn_detector()
    d = det.detect(img)
    assert det.overrides == [0], det.overrides
    assert abs(d[0] - 400.3) < 0.5 and abs(d[1] - 250.6) < 0.5, d
    _, peaks = det.candidates(img)
    at = fs.Prediction(next(p for p in peaks if abs(p[0] - 400.3) < 3 and abs(p[1] - 250.6) < 3))
    at.roi = 1
    assert d == fs.Detector().detect(img, predict=at)


def test_scenario_files_accept_cnn():
    sc = dataclasses.replace(fs.scenarios()[0], detector="cnn")
    assert scenario_io.from_dict(scenario_io.to_dict(sc)) == sc


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} cnn-detector checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
