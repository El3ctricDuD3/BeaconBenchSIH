import unittest

import numpy as np

from core.fsoc_spike import Tracker


class RestartOnJumpTests(unittest.TestCase):
    def setUp(self):
        self.restart_on_jump = Tracker.RESTART_ON_JUMP
        self.jump_px = Tracker.JUMP_PX

    def tearDown(self):
        Tracker.RESTART_ON_JUMP = self.restart_on_jump
        Tracker.JUMP_PX = self.jump_px

    @staticmethod
    def run_sequence(sequence):
        tracker = Tracker()
        positions = []
        locks = []
        for detection in sequence:
            tracker.step(detection, 48.0 if detection is not None else 0.0)
            pos = tracker.pos
            positions.append(None if pos is None else np.array(pos, dtype=float))
            locks.append(tracker.locked)
        return positions, locks

    def dropout_sequence(self):
        return [
            (100.0, 100.0), (101.0, 100.0), (102.0, 100.0),
            None, None, None, None, None, None,
            # isolated noise detections far apart, as in the diagnostic video (frames 146,
            # 152, 158): each one starts or drags the unlocked filter, none confirms a lock
            (1200.0, 1300.0), None, None, (300.0, 1500.0), None, None, (1600.0, 200.0), None,
            (100.0, 100.0), (101.0, 100.0), (102.0, 100.0),
        ]

    def test_switch_off_leaves_a_far_detection_to_the_gate(self):
        self.assertIs(Tracker.RESTART_ON_JUMP, True)  # on since its bars were met (addendum 2)
        sequence = self.dropout_sequence()
        far = sequence.index((1200.0, 1300.0))
        Tracker.RESTART_ON_JUMP = False
        positions_off, _ = self.run_sequence(sequence)
        Tracker.RESTART_ON_JUMP = True
        Tracker.JUMP_PX = 200.0
        positions_on, _ = self.run_sequence(sequence)
        # on: the unlocked filter restarts exactly at the far detection; off: the Kalman update only drags it
        # part of the way (about 297 px short here), the failure the switch was built for
        np.testing.assert_allclose(positions_on[far], (1200.0, 1300.0))
        self.assertGreater(np.linalg.norm(positions_off[far] - (1200.0, 1300.0)), 100.0)
        # before the far detection the two paths are the same tracker, frame for frame
        for a, b in zip(positions_off[:far], positions_on[:far]):
            np.testing.assert_array_equal(a, b)

    def test_enabled_restarts_and_confirms_promptly_after_return(self):
        Tracker.RESTART_ON_JUMP = True
        Tracker.JUMP_PX = 200.0
        sequence = self.dropout_sequence()
        positions, locks = self.run_sequence(sequence)
        return_frame = sequence.index((100.0, 100.0), 3)
        confirming_frame = next(i for i in range(return_frame, len(locks)) if locks[i])
        self.assertLessEqual(confirming_frame - return_frame, 2)
        self.assertLess(np.linalg.norm(positions[confirming_frame] - (102.0, 100.0)), 5.0)

    def test_locked_tracker_matches_switch_off_without_gap(self):
        sequence = [(float(100 + i), float(200 + 2 * i)) for i in range(10)]
        Tracker.RESTART_ON_JUMP = False
        positions_off, locks_off = self.run_sequence(sequence)
        Tracker.RESTART_ON_JUMP = True
        positions_on, locks_on = self.run_sequence(sequence)
        self.assertTrue(all(locks_off[Tracker.CONFIRM - 1:]))   # lock needs CONFIRM detections
        self.assertEqual(locks_on, locks_off)
        for off, on in zip(positions_off, positions_on):
            np.testing.assert_array_equal(on, off)

    def test_unlocked_detection_within_threshold_uses_normal_update(self):
        Tracker.JUMP_PX = 200.0
        Tracker.RESTART_ON_JUMP = False
        off = Tracker()
        off.step((0.0, 0.0), 48.0)
        off.step((50.0, 0.0), 48.0)
        expected = np.array(off.pos, dtype=float)

        Tracker.RESTART_ON_JUMP = True
        on = Tracker()
        on.step((0.0, 0.0), 48.0)
        on.step((50.0, 0.0), 48.0)
        np.testing.assert_array_equal(np.array(on.pos, dtype=float), expected)
        self.assertNotEqual(float(on.pos[0]), 50.0)


if __name__ == "__main__":
    unittest.main()
