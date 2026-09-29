import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core.fsoc_spike as fs


class SuspectLockHoldTests(unittest.TestCase):
    """TASK-A26's HOLD_ON_SUSPECT_LOCK (off by default, a registered negative result): with it on, a run with a
    dropout completes and the controller is still called on the frames it does not hold."""

    def test_switch_is_off_by_default(self):
        self.assertIs(fs.HOLD_ON_SUSPECT_LOCK, False)

    def test_suspect_lock_hold_runs_and_still_updates(self):
        sc = fs.Scenario("test_hold", motion="straight", duration_s=1.0, induce_loss_at_s=0.2)
        calls = []
        original_update = fs.Controller.update

        def counting_update(self, *args, **kwargs):
            res = original_update(self, *args, **kwargs)
            calls.append(res)
            return res

        fs.HOLD_ON_SUSPECT_LOCK = True
        try:
            with patch.object(fs.Controller, "update", new=counting_update):
                fs.run(sc)
        finally:
            fs.HOLD_ON_SUSPECT_LOCK = False
        self.assertGreater(len(calls), 0)


if __name__ == "__main__":
    unittest.main()
