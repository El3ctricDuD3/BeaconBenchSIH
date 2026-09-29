"""CLI and scenario-builder checks for TASK-A33's opt-in target shape."""

import contextlib
import io
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import annexure_default as ad  # noqa: E402
import core.fsoc_spike as fs  # noqa: E402


class AnnexureDefaultShapeTests(unittest.TestCase):
    def test_no_flags_builds_todays_gaussian_scenarios_for_three_seeds(self):
        seeds = (0, 1, 2)
        self.assertEqual(ad.scenarios(seeds), fs.annexure_default_scenarios(seeds))

    def test_square_without_a_separate_output_path_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with patch.object(ad, "grid", side_effect=AssertionError("simulation started")):
                with self.assertRaises(SystemExit) as raised:
                    ad.main(["--shape", "square"])
        self.assertEqual(raised.exception.code, 2)

    def test_flux_match_is_square_only(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                ad.main(["--flux-match"])
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
