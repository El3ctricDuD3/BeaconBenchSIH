"""TASK-A30 (tasks/TASK-A30-prereg.md, addendum 1): the restart on the first outlier of a fast reversal.

    python core/test_reversal.py

Scripted, noiseless targets for the tracker itself; scenario seed 901 only for the loop (seeds 1 to 5 are the tuning
seeds and 10 to 19 the report seeds).
"""

import math
import subprocess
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


def warmed(cls, before=30, speed=20.0, snr=50.0):
    """A tracker after `before` accepted detections at +speed px/frame; the last accepted one is at 680."""
    trk = cls(dt=fs.DT, deg_per_px=fs.DEG_PER_PX)
    for k in range(before):
        trk.step((100.0 + speed * k, Y), snr)
    return trk


DECOY = (660.0, Y)     # the mirror point of a track that has coasted from 680 to 700 at +20 px/frame


class ConfirmTests(unittest.TestCase):
    """TASK-A30b (tasks/TASK-A30b-prereg.md): the restart waits for a second detection on the mirrored track."""

    def setUp(self):
        self.saved = fs.Tracker.REVERSAL_CONFIRM
        fs.Tracker.REVERSAL_CONFIRM = True

    def tearDown(self):
        fs.Tracker.REVERSAL_CONFIRM = self.saved

    def feed(self, cls, zs, snr=50.0):
        trk = warmed(cls)
        out = []
        for z in zs:
            trk.step(z, snr)
            out.append((trk.x.tolist(), trk.miss, trk.restarts if hasattr(trk, "restarts") else None, trk.locked))
        return trk, out

    def test_off_by_default(self):
        self.assertFalse(self.saved)

    def test_bar1_case_a_one_decoy_does_not_restart_the_track(self):
        trk, out = self.feed(rv.ReversalTracker, [DECOY])
        stock, ref = self.feed(fs.Tracker, [DECOY])
        self.assertEqual((trk.restarts, trk.miss, trk.locked), (0, 1, True))
        self.assertEqual(out[0][0], ref[0][0])                         # the stock tracker's own coasted state
        self.assertGreater(math.hypot(trk.x[0] - DECOY[0], trk.x[1] - DECOY[1]), 35.0)   # 700, not 660
        trk.step((720.0, Y), 50.0)                                     # the real target is back: an ordinary hit
        self.assertEqual((trk.miss, trk.restarts), (0, 0))
        self.assertLess(math.hypot(trk.x[0] - 720.0, trk.x[1] - Y), 1.0)

    def test_the_same_case_a_restarts_on_the_decoy_with_the_guard_off(self):
        fs.Tracker.REVERSAL_CONFIRM = False
        trk, _ = self.feed(rv.ReversalTracker, [DECOY])
        self.assertEqual((trk.restarts, trk.miss, trk.locked), (1, 0, True))       # the blocker of the #111 review
        self.assertEqual(trk.x[:2].tolist(), list(DECOY))

    def test_bar1_case_b_a_decoy_held_for_three_frames(self):
        trk, out = self.feed(rv.ReversalTracker, [DECOY] * 3)
        stock, ref = self.feed(fs.Tracker, [DECOY] * 3)
        self.assertEqual(trk.restarts, 0)                              # the reversal restart never fired
        self.assertEqual([o[0] for o in out], [o[0] for o in ref])     # every frame is the stock tracker's
        self.assertEqual(out[1][1], 2)                                 # frame 2: still coasting, candidate dropped
        # frame 3: TASK-A11's ordinary restart, three rejected detections on a straight line, exactly as stock
        self.assertEqual((out[2][1], trk.x[:2].tolist(), trk.x[2:4].tolist()), (0, list(DECOY), [0.0, 0.0]))

    def test_a_genuine_reversal_is_confirmed_on_the_second_frame(self):
        z1, z2 = (660.0, Y), (640.0, Y)
        trk, out = self.feed(rv.ReversalTracker, [z1, z2])
        stock, ref = self.feed(fs.Tracker, [z1])
        self.assertEqual(out[0][0], ref[0][0])                         # frame 1: coasting, 40 px off as the stock tracker
        self.assertAlmostEqual(err(stock, z1), 40.0, delta=1e-6)
        self.assertEqual((out[0][2], out[1][2]), (0, 1))
        self.assertLess(err(trk, z2), 1e-9)                            # frame 2: on the newer detection
        self.assertEqual((trk.miss, trk._rejected, trk.locked), (0, [], True))
        self.assertAlmostEqual(trk.x[2], -20.0 / fs.DT, delta=5.0)     # moving -20 px/frame
        trk.step((620.0, Y), 50.0)
        self.assertEqual((trk.miss, trk.restarts), (0, 1))
        self.assertLess(math.hypot(trk.x[0] - 620.0, trk.x[1] - Y), 1.0)

    def test_a_second_detection_that_fails_a_condition_leaves_the_frame_to_the_base_tracker(self):
        cases = {"no detection": ((660.0, Y), None, 50.0),
                 "weak second detection": ((660.0, Y), (640.0, Y), 10.0),
                 "second detection off the mirrored track": ((660.0, Y), (660.0, Y + 30.0), 50.0),
                 "second detection where the old direction predicts": ((660.0, Y), (720.0, Y), 50.0)}
        for name, (z1, z2, snr2) in cases.items():
            with self.subTest(name):
                a = warmed(rv.ReversalTracker)
                b = warmed(fs.Tracker)
                for trk in (a, b):
                    trk.step(z1, 50.0)
                    trk.step(z2, snr2)
                self.assertEqual(a.restarts, 0)
                self.assertEqual(a.x.tolist(), b.x.tolist())
                self.assertEqual((a.miss, a.locked), (b.miss, b.locked))

    def test_a_first_detection_off_the_mirror_point_is_never_a_candidate(self):
        a, b = warmed(rv.ReversalTracker), warmed(fs.Tracker)
        for trk in (a, b):
            trk.step((660.0, Y + 30.0), 50.0)
            trk.step((640.0, Y + 30.0), 50.0)
        self.assertEqual((a.restarts, a._held), (0, False))
        self.assertEqual(a.x.tolist(), b.x.tolist())

    def test_switched_off_the_tracker_keeps_no_state_and_restarts_on_the_first_detection(self):
        fs.Tracker.REVERSAL_CONFIRM = False
        trk = warmed(rv.ReversalTracker)
        for z in ((660.0, Y), (640.0, Y), (620.0, Y)):
            trk.step(z, 50.0)
            self.assertFalse(trk._held)
        self.assertEqual(trk.restarts, 1)                              # A30: on the first, then ordinary hits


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

    def test_the_confirmed_loop_still_restarts_on_the_platform_reversals(self):
        fs.Tracker.REVERSAL_CONFIRM = False
        a30 = fs.run(self.scenario())
        fs.Tracker.REVERSAL_CONFIRM = True
        try:
            guarded = fs.run(self.scenario())
            trk = self.made[-1]
            fs.Tracker.REVERSAL_RESTART = False
            off = fs.run(self.scenario())
        finally:
            fs.Tracker.REVERSAL_CONFIRM = False
        self.assertGreaterEqual(trk.restarts, 2)
        self.assertLess(guarded["err_mean_px"], off["err_mean_px"] - 1.0)     # still better than the stock tracker
        self.assertGreaterEqual(guarded["err_mean_px"], a30["err_mean_px"])   # and pays its frame per reversal
        self.assertEqual(off["frames"], guarded["frames"])


class HandoverTests(unittest.TestCase):
    """TASK-A30b, follow-up a (CodeRabbit on #111): the tracker a run keeps after a random-start acquisition."""

    def setUp(self):
        self.saved = fs.Tracker.HANDOVER_USES_FACTORY
        self.acq = []
        self.real = fs.make_acquisition
        fs.make_acquisition = lambda *a, **k: self.acq.append(self.real(*a, **k)) or self.acq[-1]

    def tearDown(self):
        fs.Tracker.HANDOVER_USES_FACTORY, fs.make_acquisition = self.saved, self.real

    def scenario(self):
        return fs.Scenario("A30b hand-over test", motion="circular", platform_motion="linear", platform_px=20.0,
                           initial_target_location="random", noise_sigma=8, duration_s=3.0, induce_loss_at_s=99.0, seed=1)

    def test_off_by_default_and_the_hand_over_tracker_is_then_the_base_one(self):
        self.assertFalse(self.saved)
        self.assertTrue(self.scenario().searches)
        self.assertTrue(fs.Tracker.REVERSAL_RESTART)
        fs.run(self.scenario())
        self.assertIs(type(self.acq[-1].tracker), fs.Tracker)         # A30's restart does not reach a searching run

    def test_switched_on_the_hand_over_tracker_is_the_factory_s_at_the_tracking_field_s_scale(self):
        fs.Tracker.HANDOVER_USES_FACTORY = True
        sc = self.scenario()
        fs.run(sc)
        trk = self.acq[-1].tracker
        self.assertIsInstance(trk, rv.ReversalTracker)
        self.assertEqual(trk.deg_per_px, sc.deg_per_px)
        self.assertGreaterEqual(trk.restarts, 1)
        fs.Tracker.REVERSAL_RESTART = False
        try:
            fs.run(sc)
            self.assertIs(type(self.acq[-1].tracker), fs.Tracker)     # and it follows that switch as make_tracker does
        finally:
            fs.Tracker.REVERSAL_RESTART = True


class SetSwitchTests(unittest.TestCase):
    """CodeRabbit on #118: a misspelled switch in --set must stop the run with exit status 2, not quietly read as False."""

    def run_core(self, *args):
        return subprocess.run([sys.executable, *args], cwd=ROOT / "core", capture_output=True, text=True, timeout=300)

    def test_a_misspelled_switch_exits_2(self):
        for script in ("multi_target_run.py", "hard_conditions.py"):
            r = self.run_core(script, "--quick", "--set", "Tracker.REVERSAL_CONFIRM=Tru")
            self.assertEqual(r.returncode, 2, (script, r.stderr[-300:]))
            self.assertIn("true or false", r.stderr, script)

    def test_true_false_and_digits_still_parse(self):
        r = self.run_core("multi_target_run.py", "--quick", "--set", "Tracker.REVERSAL_CONFIRM=TRUE",
                          "--set", "Tracker.REVERSAL_RESTART=0")
        self.assertEqual(r.returncode, 0, r.stderr[-300:])


if __name__ == "__main__":
    unittest.main(verbosity=2)
