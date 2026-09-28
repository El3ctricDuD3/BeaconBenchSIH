"""TASK-A24: target loss on visible frames and re-acquisition from reappearance.

Run from the repository root: python -m unittest core.test_visible_frames
or directly:                  python core/test_visible_frames.py

Each measure is checked twice: by hand, on a lock sequence short enough to count, and on the
published baseline scenario, whose forced blackout is known (frames 287 to 313, 27 frames at
30 fps). Each check is shown able to fail: with the blackout counted as visible, both values
move and both checks reject them.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import fsoc_spike as fs  # noqa: E402


def counted(visible, locked, dt=0.1):
    v = fs.VisibleFrames(visible)
    for i, lk in enumerate(locked):
        v.step(i * dt, bool(lk))
    return v.result()


def failures(r):
    """What is wrong with the baseline scenario's two measures, as the definitions fix them.

    Visible frames from the first lock (frame 2) on: 598 frames less the 27 of the blackout,
    571, of which frames 314 and 315 are unlocked: 2 of 571. The beacon reappears on frame 314
    and the first locked frame at or after it is 316: 2 frames, 2/30 s.
    """
    out = []
    if r["loss_visible_pct"] is None or abs(r["loss_visible_pct"] - 100.0 * 2 / 571) > 1e-9:
        out.append(f"loss_visible_pct {r['loss_visible_pct']}, want 2 of 571 = 0.3503 %")
    if (r["reacq_from_reappearance_s"] is None
            or abs(r["reacq_from_reappearance_s"] - 2.0 / 30.0) > 1e-9):
        out.append(f"reacq_from_reappearance_s {r['reacq_from_reappearance_s']}, want 2/30 s")
    return out


class ByHand(unittest.TestCase):
    # t = 0.0 .. 1.1 s; the beacon is hidden on frames 4, 5 and 6
    VISIBLE = staticmethod(lambda t: not 0.35 < t < 0.65)

    def test_loss_counts_visible_frames_from_the_first_lock(self):
        # frame 0 is before the first lock; frames 4 to 6 are hidden; 7 and 10 are lost
        r = counted(self.VISIBLE, [0, 1, 1, 1, 1, 0, 0, 0, 1, 1, 0, 1])
        self.assertEqual(r["loss_visible_pct"], 100.0 * 2 / 8)     # frames 1-3 and 7-11
        # able to fail: the same run with the blackout counted as visible reads 4 of 11
        wrong = counted(lambda t: True, [0, 1, 1, 1, 1, 0, 0, 0, 1, 1, 0, 1])
        self.assertNotEqual(wrong["loss_visible_pct"], r["loss_visible_pct"])
        self.assertEqual(wrong["loss_visible_pct"], 100.0 * 4 / 11)

    def test_reacquisition_runs_from_the_first_visible_frame_to_the_first_lock(self):
        # reappears on frame 7, first locked at or after it on frame 8: one frame
        r = counted(self.VISIBLE, [0, 1, 1, 1, 1, 0, 0, 0, 1, 1, 0, 1])
        self.assertAlmostEqual(r["reacq_from_reappearance_s"], 0.1, places=12)
        # the lock held through the blackout: nothing to re-acquire, 0.0
        held = counted(self.VISIBLE, [0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1])
        self.assertEqual(held["reacq_from_reappearance_s"], 0.0)
        self.assertEqual(held["loss_visible_pct"], 0.0)
        # able to fail: with the blackout counted as visible there is no reappearance at all
        self.assertIsNone(counted(lambda t: True, [0, 1, 1, 1, 1, 0, 0, 0, 1, 1, 0, 1])
                          ["reacq_from_reappearance_s"])

    def test_none_where_there_is_nothing_to_measure(self):
        self.assertEqual(counted(None, [1] * 12),                       # a supplied recording
                         {"loss_visible_pct": None, "reacq_from_reappearance_s": None,
                          "reacq_reappeared": False})
        self.assertEqual(counted(self.VISIBLE, [0] * 12),               # never locked
                         {"loss_visible_pct": None, "reacq_from_reappearance_s": None,
                          "reacq_reappeared": False})
        # first locked after the blackout: that lock is acquisition, not re-acquisition
        late = counted(self.VISIBLE, [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1])
        self.assertIsNone(late["reacq_from_reappearance_s"])
        self.assertEqual(late["loss_visible_pct"], 0.0)
        # reappeared and never locked again
        gone = counted(self.VISIBLE, [1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0])
        self.assertIsNone(gone["reacq_from_reappearance_s"])
        self.assertEqual(gone["loss_visible_pct"], 100.0 * 5 / 9)

    def test_reappeared_but_never_relocked_scores_as_a_miss(self):
        """CodeRabbit on PR #75, core/fsoc_spike.py:1422. The tracker reports a lock during
        the blackout itself (frame 5, hidden: VisibleFrames.step never reaches the
        reappeared/reacq bookkeeping for a hidden frame), then never locks again once the
        beacon is genuinely visible (frames 7-11): a real failure to re-acquire, not "nothing
        to measure". Able to fail: fa7b71b's scored_reacq() falls back to the small strict
        reacq_s here and verdict()'s re-acquisition target wrongly passes.
        """
        locked = [1, 1, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0]      # frame 5 (hidden) spuriously locked
        r = counted(self.VISIBLE, locked)
        self.assertIsNone(r["reacq_from_reappearance_s"])   # unmeasured: unchanged by the fix
        self.assertTrue(r.get("reacq_reappeared"),
                         "a reappearance was observed; this is not 'nothing to measure'")
        full = dict(r, reacq_s=0.1)                          # a small, passing strict value
        scored = fs.scored_reacq(full)
        self.assertEqual(scored, float("inf"),
                          "reappeared but never relocked must score as a miss, not fall back "
                          "to the small strict reacq_s")
        self.assertFalse(scored is None or scored <= fs.TARGETS["reacq_s"],
                          "verdict() must not pass the re-acquisition target here")


class KnownBlackout(unittest.TestCase):
    def test_the_blackout_is_the_one_the_frame_source_renders(self):
        sc = fs.scenarios()[0]
        hidden = [i for i in range(600) if not fs.beacon_visible(sc, i * fs.DT)]
        self.assertEqual((hidden[0], hidden[-1], len(hidden)), (287, 313, 27))
        src = fs.SceneFrameSource(sc)
        see = fs.visibility(src)
        self.assertEqual([i for i in range(600) if not see(i * fs.DT)], hidden)
        self.assertIsNone(fs.visibility(fs.ArrayFrameSource([])))    # a recording cannot say

    def test_both_measures_on_the_baseline_scenario_and_each_able_to_fail(self):
        sc = fs.scenarios()[0]
        r = fs.run(sc)
        self.assertEqual(failures(r), [])
        # the strict measures beside them, unchanged: 26 of 600 frames, 0.800 s
        self.assertAlmostEqual(r["loss_pct"], 100.0 * 26 / 600, places=9)
        self.assertAlmostEqual(r["reacq_s"], 0.8, places=9)
        # the verdict scores the new pair: 5 of 5 here, as with the strict pair
        self.assertEqual(fs.scored_loss(r), r["loss_visible_pct"])
        self.assertEqual(fs.scored_reacq(r), r["reacq_from_reappearance_s"])
        # able to fail: the blackout counted as visible, in the measure only (the frames are
        # rendered as before), moves both values and the check names both
        with patch.object(fs, "visibility", lambda source: (lambda t: True)):
            wrong = fs.run(sc)
        self.assertEqual(wrong["loss_pct"], r["loss_pct"])
        self.assertEqual(len(failures(wrong)), 2, failures(wrong))
        self.assertAlmostEqual(wrong["loss_visible_pct"], 100.0 * 24 / 598, places=9)


if __name__ == "__main__":
    unittest.main()
