"""TASK-A30: the feed-forward controller (TASK-A30's pre-registration).

    python core/test_feedforward.py

Scenario seed 901 only: seeds 1 to 5 are the tuning seeds and 10 to 19 the report seeds.
"""

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core import feedforward as ff  # noqa: E402


class Stub:
    """What the controller reads from fsoc_spike.Tracker: the state, the misses, the run of accepted detections."""

    def __init__(self, vx=0.0, vy=0.0, miss=0, hits=50, jit=False):
        self.x = [0.0, 0.0, vx, vy, 0.0, 0.0]
        self.miss, self.hits, self._jit_on = miss, hits, jit


def controller(gain=1.0, gated=False):
    return ff.FeedForwardController(gain, gated, max_slew=fs.MAX_SLEW_DEG_S, deg_per_px=fs.DEG_PER_PX, dt=fs.DT)


class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.saved = (fs.Controller.FEEDFORWARD, fs.Controller.FEEDFORWARD_GATED, fs.Controller.FEEDFORWARD_GAIN)

    def tearDown(self):
        fs.Controller.FEEDFORWARD, fs.Controller.FEEDFORWARD_GATED, fs.Controller.FEEDFORWARD_GAIN = self.saved

    def test_off_by_default_and_then_todays_controller(self):
        self.assertEqual(self.saved, (False, False, 1.0))
        self.assertIs(type(fs.make_controller(fs.Scenario("t"), fs.DT)), fs.Controller)

    def test_the_switches_pick_the_candidate_and_the_gain(self):
        sc = fs.Scenario("t", max_slew_deg_s=8.0)
        fs.Controller.FEEDFORWARD, fs.Controller.FEEDFORWARD_GAIN = True, 0.75
        c = fs.make_controller(sc, fs.DT)
        self.assertIsInstance(c, ff.FeedForwardController)
        self.assertEqual((c.gain, c.gated, c.max_step), (0.75, False, 8.0 * fs.DT))
        fs.Controller.FEEDFORWARD_GATED = True     # candidate 2 wins when both are on
        self.assertTrue(fs.make_controller(sc, fs.DT).gated)
        fs.Controller.FEEDFORWARD = False          # and it is a switch of its own
        self.assertTrue(fs.make_controller(sc, fs.DT).gated)


class LawTests(unittest.TestCase):
    def test_zero_gain_is_the_shipped_law_bit_for_bit(self):
        base, c = fs.Controller(), controller(gain=0.0)
        for ex, ey in [(0.0, 0.0), (3.0, -2.0), (40.0, 10.0), (-500.0, 300.0), (0.5, 0.25)] * 4:
            self.assertEqual(base.update(ex, ey), c.update(ex, ey, Stub(vx=900.0, vy=-300.0)))
        self.assertEqual(base.saturated_frames, c.saturated_frames)

    def test_the_term_is_gain_times_the_velocity_in_degrees_per_frame(self):
        c = controller(gain=0.5)
        dpan, dtilt = c.update(0.0, 0.0, Stub(vx=300.0, vy=-150.0))     # 10 and -5 px/frame
        self.assertAlmostEqual(dpan, 0.5 * 10.0 * fs.DEG_PER_PX, places=12)
        self.assertAlmostEqual(dtilt, 0.5 * -5.0 * fs.DEG_PER_PX, places=12)
        self.assertEqual((c.frames, c.applied), (1, 1))

    def test_the_sum_goes_through_the_slew_clamp_and_keeps_its_direction(self):
        c = controller(gain=1.0)
        dpan, dtilt = c.update(0.0, 0.0, Stub(vx=3000.0, vy=1500.0))    # 100 and 50 px/frame
        self.assertAlmostEqual(math.hypot(dpan, dtilt), c.max_step, places=12)
        self.assertAlmostEqual(dpan / dtilt, 2.0, places=9)
        self.assertEqual(c.saturated_frames, 1)

    def test_the_gate_of_candidate_two(self):
        g, free = controller(gated=True), controller(gated=False)
        self.assertTrue(g.applies(Stub()))
        self.assertFalse(g.applies(Stub(miss=1)))              # the last detection was rejected or missing
        self.assertFalse(g.applies(Stub(jit=True)))            # white jitter: the velocity is noise
        self.assertFalse(g.applies(Stub(hits=g.WARMUP - 1)))   # no jitter verdict yet
        self.assertTrue(g.applies(Stub(hits=g.WARMUP)))
        self.assertFalse(g.applies(None))
        self.assertTrue(free.applies(Stub(miss=3, jit=True, hits=0)))    # candidate 1 has no gate
        self.assertFalse(free.applies(None))

    def test_no_tracker_no_term(self):
        base, c = fs.Controller(), controller()
        self.assertEqual(base.update(7.0, -3.0), c.update(7.0, -3.0))
        self.assertEqual(c.applied, 0)


class LoopTests(unittest.TestCase):
    """fsoc_spike.run() reaches the controller through make_controller, and the term acts inside the loop."""

    def setUp(self):
        self.saved = (fs.Controller.FEEDFORWARD, fs.Controller.FEEDFORWARD_GATED, fs.make_controller)
        self.made = []
        real = fs.make_controller
        fs.make_controller = lambda sc, dt: self.made.append(real(sc, dt)) or self.made[-1]

    def tearDown(self):
        fs.Controller.FEEDFORWARD, fs.Controller.FEEDFORWARD_GATED, fs.make_controller = self.saved

    def scenario(self):
        return fs.Scenario("A30 test", motion="circular", platform_motion="linear", platform_px=20.0,
                           noise_sigma=8, duration_s=3.0, induce_loss_at_s=99.0, seed=901)

    def test_the_loop_runs_with_the_term_and_without(self):
        off = fs.run(self.scenario())
        self.assertIs(type(self.made[-1]), fs.Controller)
        fs.Controller.FEEDFORWARD = True
        on = fs.run(self.scenario())
        c = self.made[-1]
        self.assertIsInstance(c, ff.FeedForwardController)
        self.assertGreater(c.applied, 40)               # 90 frames, locked from the 3rd
        self.assertEqual(off["frames"], on["frames"])
        self.assertTrue(math.isfinite(on["err_mean_px"]) and on["err_mean_px"] < 10.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
