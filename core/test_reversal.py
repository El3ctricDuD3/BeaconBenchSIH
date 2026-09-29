"""TASK-A30 (tasks/TASK-A30-prereg.md, addendum 1): the restart on the first outlier of a fast reversal.

    python core/test_reversal.py

Scripted, noiseless targets for the tracker itself; scenario seed 901 only for the loop (seeds 1 to 5 are the tuning
seeds and 10 to 19 the report seeds).
"""

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core import reversal as rv  # noqa: E402

Y = 200.0


def turn(cls, before=30, speed=20.0, snr=50.0, turn_snr=None, jit=False, ahead=None):
    """A target moving +speed px/frame for `before` accepted detections, then its first detection after a reversal
    (or, with `ahead`, an outlier that many px beyond where the old direction predicts). Returns the tracker after that
    step and the detection."""
    trk = cls(dt=fs.DT, deg_per_px=fs.DEG_PER_PX)
    last = 100.0
    for k in range(before):
        last = 100.0 + speed * k
        trk.step((last, Y), snr)
    trk._jit_on = jit
    z = (last + speed + ahead, Y) if ahead is not None else (last - speed, Y)
    trk.step(z, snr if turn_snr is None else turn_snr)
    return trk, z


def err(trk, z):
    return math.hypot(trk.x[0] - z[0], trk.x[1] - z[1])


class TrackerTests(unittest.TestCase):
    def test_the_stock_tracker_is_two_speeds_off_at_the_first_frame_after_a_turn(self):
        trk, z = turn(fs.Tracker)
        self.assertGreater(err(trk, z), 35.0)                 # 40 px: the diagnostic of the pre-registration
        self.assertEqual((trk.miss, len(trk._rejected)), (1, 1))

    def test_it_restarts_on_the_first_outlier_of_a_fast_reversal(self):
        trk, z = turn(rv.ReversalTracker)
        self.assertLess(err(trk, z), 1e-9)
        self.assertEqual((trk.restarts, trk.miss, trk._rejected, trk.locked), (1, 0, [], True))
        self.assertAlmostEqual(trk.x[2], -20.0 / fs.DT, delta=5.0)      # the target now moves -20 px/frame
        self.assertAlmostEqual(trk.x[3], 0.0, delta=5.0)
        trk.step((z[0] - 20.0, Y), 50.0)                                  # and the next frame is an ordinary hit
        self.assertEqual((trk.miss, trk.restarts), (0, 1))
        self.assertLess(math.hypot(trk.x[0] - (z[0] - 20.0), trk.x[1] - Y), 1.0)

    def test_disarmed_it_is_the_stock_tracker(self):
        cases = {"white jitter": dict(jit=True), "slow target": dict(speed=8.0), "no jitter verdict yet": dict(before=15),
                 "weak detection": dict(turn_snr=10.0)}
        for name, kw in cases.items():
            with self.subTest(name):
                a, z = turn(rv.ReversalTracker, **kw)
                b, _ = turn(fs.Tracker, **kw)
                self.assertEqual(a.restarts, 0)
                self.assertEqual((a.miss, len(a._rejected)), (1, 1))
                self.assertEqual(a.x.tolist(), b.x.tolist())

    def test_an_outlier_that_is_not_the_mirror_image_is_left_to_the_gate(self):
        a, z = turn(rv.ReversalTracker, ahead=50.0)
        b, _ = turn(fs.Tracker, ahead=50.0)
        self.assertEqual((a.restarts, a.miss), (0, 1))
        self.assertEqual(a.x.tolist(), b.x.tolist())

    def test_the_mirror_tolerance_is_the_switch_s(self):
        saved = fs.Tracker.REVERSAL_TOL_PX
        try:
            fs.Tracker.REVERSAL_TOL_PX = 1.0
            trk, z = turn(rv.ReversalTracker, before=30)
            self.assertEqual(trk.restarts, 1)                  # an exact reversal is inside any tolerance
            trk = rv.ReversalTracker(dt=fs.DT, deg_per_px=fs.DEG_PER_PX)
            for k in range(30):
                trk.step((100.0 + 20.0 * k, Y), 50.0)
            trk.step((100.0 + 20.0 * 29 - 20.0 + 5.0, Y), 50.0)   # a turn that lands 5 px off the mirror image
            self.assertEqual(trk.restarts, 0)
            fs.Tracker.REVERSAL_TOL_PX = 12.0
            trk = rv.ReversalTracker(dt=fs.DT, deg_per_px=fs.DEG_PER_PX)
            for k in range(30):
                trk.step((100.0 + 20.0 * k, Y), 50.0)
            trk.step((100.0 + 20.0 * 29 - 20.0 + 5.0, Y), 50.0)
            self.assertEqual(trk.restarts, 1)
        finally:
            fs.Tracker.REVERSAL_TOL_PX = saved


class SwitchAndLoopTests(unittest.TestCase):
    def setUp(self):
        self.saved = (fs.Tracker.REVERSAL_RESTART, fs.make_tracker)
        self.made = []
        real = fs.make_tracker
        fs.make_tracker = lambda sc, dt: self.made.append(real(sc, dt)) or self.made[-1]

    def tearDown(self):
        fs.Tracker.REVERSAL_RESTART, fs.make_tracker = self.saved

    def scenario(self):
        return fs.Scenario("A30 reversal test", motion="circular", platform_motion="linear", platform_px=20.0,
                           noise_sigma=8, duration_s=3.0, induce_loss_at_s=99.0, seed=901)

    def test_on_by_default_and_the_switch_off_is_the_stock_tracker(self):
        self.assertEqual((fs.Tracker.REVERSAL_RESTART, fs.Tracker.REVERSAL_MIN_PX, fs.Tracker.REVERSAL_TOL_PX,
                          fs.Tracker.REVERSAL_SNR), (True, 10.0, 12.0, 15.0))
        fs.run(self.scenario())
        self.assertIsInstance(self.made[-1], rv.ReversalTracker)
        fs.Tracker.REVERSAL_RESTART = False
        fs.run(self.scenario())
        self.assertIs(type(self.made[-1]), fs.Tracker)

    def test_the_loop_restarts_on_the_platform_reversals(self):
        fs.Tracker.REVERSAL_RESTART = False
        off = fs.run(self.scenario())
        fs.Tracker.REVERSAL_RESTART = True
        on = fs.run(self.scenario())
        trk = self.made[-1]
        self.assertIsInstance(trk, rv.ReversalTracker)
        self.assertGreaterEqual(trk.restarts, 2)               # reversals at frames 10, 30, 50, 70; the first is inside the warm-up
        self.assertLess(on["err_mean_px"], off["err_mean_px"] - 1.0)
        self.assertEqual(off["frames"], on["frames"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
