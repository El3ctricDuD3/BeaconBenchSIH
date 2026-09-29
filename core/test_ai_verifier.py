"""Self-check for TASK-A17b: the AI verifier in the loop, as an opt-in detector.

    python core/test_ai_verifier.py

The default must stay classical. The verifier may only change the SNR the tracker is told, or
withhold a detection: never acting must give the classical run to the last bit, trusting must keep
the classical point, and the network must tell a beacon from an impulse block. About a minute.
"""

import dataclasses
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core import ai_verifier as av, scenario_io  # noqa: E402

# The weights `python core/verifier_train.py --train` writes, as tasks/TASK-A17b.md records them.
WEIGHTS_SHA256 = "bb567cd32a81d664031839956a812477f7df09a6110cbec18350174ac587e9f4"
SAME = ("acq_s", "reacq_s", "err_mean_px", "err_p95_px", "err_max_px", "loss_pct", "sat_pct", "frames")


def beacon_and_block():
    """A dim beacon at (400.3, 250.6) and a 3 x 3 saturated block at (151, 101): too few pixels at
    255 for the impulse median, so the classical detector's brightest point is the block."""
    rng = np.random.default_rng(3)
    img = rng.normal(20.0, 6.0, (480, 640))
    yy, xx = np.mgrid[0:480, 0:640]
    img += 90.0 * np.exp(-((xx - 400.3) ** 2 + (yy - 250.6) ** 2) / (2 * 3.5 ** 2))
    img[100:103, 150:153] = 255.0
    return np.clip(img, 0, 255).astype(np.uint8)


def test_default_is_classical_and_verifier_is_a_choice():
    sc = fs.Scenario("default")
    assert sc.detector == "classical"
    assert "verifier" in fs.DETECTORS
    det = fs.make_detector(dataclasses.replace(sc, detector="verifier"))
    assert type(det) is av.VerifierDetector and not det.flat_top
    assert fs.make_detector(dataclasses.replace(sc, detector="verifier", target_shape="square")).flat_top


def test_weights_are_the_committed_ones():
    net = av.load()
    assert net["w1"].shape == (av.N_FEATURES, 16) and net["w3"].shape == (8, 1)
    from core import verifier_train
    assert verifier_train.digest(net) == WEIGHTS_SHA256, verifier_train.digest(net)


def test_never_acting_is_the_classical_run_bit_for_bit():
    for kw in (dict(salt_pepper=0.10, noise_sigma=8), dict(motion="random", atmosphere="lowlight",
                                                           noise_sigma=10)):
        sc = fs.Scenario("tuning seed 1", duration_s=4.0, induce_loss_at_s=2.0, seed=1, **kw)
        det = av.verifier_detector()
        det.P_TRUST, det.P_VETO = float("inf"), 0.0
        a, b = fs.run(sc, detector=fs.Detector()), fs.run(sc, detector=det)   # a classical run, the low-light mode off
        assert all(a[k] == b[k] for k in SAME), kw
        assert det.trusted == [] and det.vetoed == [] and det.calls > 0


def test_trust_raises_only_the_snr_and_keeps_the_classical_point():
    img = beacon_and_block()
    img[100:103, 150:153] = 20                       # the beacon alone
    classical = fs.Detector().detect(img)
    det = av.verifier_detector()
    det.P_TRUST, det.SNR_TRUST = 0.0, 1e6
    assert det.detect(img) == (classical[0], classical[1], 1e6) and det.trusted == [0]
    det.P_TRUST = 1.01                               # a probability never reaches it
    assert det.detect(img) == classical and det.trusted == [0]


def test_veto_withholds_and_never_adds_a_detection():
    img = beacon_and_block()
    det = av.verifier_detector()
    det.P_VETO = 1.01
    assert fs.Detector().detect(img) is not None and det.detect(img) is None and det.vetoed == [0]
    flat = np.full((480, 640), 20, np.uint8)         # nothing to find: nothing is added
    det.P_VETO, det.P_TRUST = 0.0, 0.0
    assert fs.Detector().detect(flat) is None and det.detect(flat) is None


def test_the_verifier_tells_the_beacon_from_an_impulse_block():
    img = beacon_and_block()
    det = av.verifier_detector()
    det.K_SEARCH = 6
    f, peaks = det.candidates(img)
    beacon = next(i for i, p in enumerate(peaks) if abs(p[0] - 400.3) < 3 and abs(p[1] - 250.6) < 3)
    assert peaks[0] == (151, 101) and beacon > 0, peaks
    p = av.probability(det.net, av.features(img, f, peaks))
    assert p[beacon] > 0.9 > 0.1 > p[0], p.round(3)


def test_scenario_files_accept_verifier():
    sc = dataclasses.replace(fs.scenarios()[0], detector="verifier")
    assert scenario_io.from_dict(scenario_io.to_dict(sc)) == sc


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} verifier checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
