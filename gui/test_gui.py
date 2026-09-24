"""Real Tk lifecycle tests; run on a desktop: python -m unittest gui.test_gui."""

from dataclasses import replace
import json
from pathlib import Path
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

from gui.main import BeaconApp


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = BeaconApp(self.root, autostart=False, outdir=self.directory.name)
        self.root.update_idletasks()

    def tearDown(self):
        if self.root is not None:
            self.app.close()
        self.directory.cleanup()

    def advance(self, frames):
        self.app._cancel_timer()
        for _ in range(frames):
            self.app._tick()
            self.app._cancel_timer()

    def test_pause_freezes_reset_reseeds_and_close_cancels_callbacks(self):
        self.app.start()
        self.advance(5)
        first_truth = self.app.session.last["truth"]
        self.app.pause()
        count = self.app.session.index
        deadline = time.perf_counter() + 0.1
        while time.perf_counter() < deadline:
            self.root.update()
        self.assertEqual(self.app.session.index, count)
        self.assertEqual(self.app.phase, "paused")
        self.app.start()
        self.advance(1)
        self.assertEqual(self.app.session.index, count + 1)
        self.app.reset()
        self.assertIsNone(self.app.session)
        self.assertEqual(float(self.app.progress["value"]), 0)
        self.app.start()
        self.advance(5)
        self.assertEqual(self.app.session.last["truth"], first_truth)
        self.assertFalse(Path(self.directory.name, "performance_log.json").exists())
        self.app.close()
        self.root = None

    def test_invalid_input_is_visible_and_does_not_start(self):
        self.app.variables["noise_sigma"].set("nan")
        self.app.start()
        self.assertEqual(self.app.phase, "ready")
        self.assertIsNone(self.app.session)
        self.assertIn("Gaussian noise", self.app.message.get())

    def test_late_display_consumes_latest_frame_without_dropping_processing(self):
        self.app.catalog[0] = replace(self.app.catalog[0], duration_s=0.5)
        self.app.start()
        self.advance(12)  # deliberately suppress the independently scheduled paint
        self.assertEqual(self.app.session.index, 12)
        self.assertEqual(self.app.displayed_frames, 0)
        with patch.object(self.app, "draw", wraps=self.app.draw) as draw:
            self.app._display()
            self.app._cancel_timer()
            self.assertIs(draw.call_args.args[0], self.app.session.last)
        image = self.app.image
        self.app._render_latest()  # no duplicate count for the same frame
        self.assertEqual(self.app.displayed_frames, 1)
        self.advance(1)
        self.app._render_latest()
        self.assertIs(self.app.image, image)  # persistent Tk image, fresh pixels
        self.advance(2)
        self.assertEqual(self.app.phase, "complete")
        self.assertEqual(self.app.last_displayed_index, 15)
        self.assertEqual(self.app.session.result()["frames"], 15)
        self.assertIsNone(self.app.display_timer)
        self.app.reset()
        self.assertEqual(self.app.last_displayed_index, 0)
        self.assertIsNone(self.app.latest_snapshot)

    def test_pause_flushes_latest_and_cancels_both_callbacks(self):
        self.app.start()
        self.advance(3)
        self.app.pause()
        self.assertEqual(self.app.last_displayed_index, 3)
        self.assertIsNone(self.app.timer)
        self.assertIsNone(self.app.display_timer)
        self.app._display()
        self.assertEqual(self.app.session.index, 3)

    def test_window_fits_the_controls_and_validation_message(self):
        self.app.variables["noise_sigma"].set("bad")
        self.app.start()
        self.root.update_idletasks()
        self.assertLessEqual(self.root.winfo_reqheight(), self.root.winfo_height())
        self.assertLessEqual(self.root.winfo_reqwidth(), self.root.winfo_width())

    def test_completion_exports_and_reset_allows_another_scenario(self):
        self.app.catalog = [replace(sc, duration_s=0.2) for sc in self.app.catalog]
        for index in (0, 5):
            self.app.scenario_name.set(self.app.catalog[index].name)
            self.app.load_scenario()
            self.app.start()
            self.advance(6)
            self.assertEqual(self.app.phase, "complete")
            log = json.loads(Path(self.directory.name, "performance_log.json").read_text())
            self.assertEqual(log["runs"][0]["scenario"], self.app.catalog[index].name)
            self.assertEqual(log["runs"][0]["frames"], 6)
            self.app.reset()

    def test_failed_save_can_be_retried_and_reset_restores_start(self):
        self.app.catalog[0] = replace(self.app.catalog[0], duration_s=0.1)
        self.app.start()
        with patch("gui.main.export_session", side_effect=PermissionError("read only")):
            self.advance(3)
        self.assertIn("Could not save", self.app.status.get())
        self.assertEqual(self.app.start_button["text"], "Retry save")
        self.app.start_button.invoke()
        self.assertIsNone(self.app.error_message)
        self.assertTrue(self.app.paths[0].exists())
        self.app.reset()
        self.app.start_button.invoke()
        self.assertEqual(self.app.phase, "running")


if __name__ == "__main__":
    unittest.main()
