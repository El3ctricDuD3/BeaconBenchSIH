"""Real Tk lifecycle tests; run on a desktop: python -m unittest gui.test_gui."""

from dataclasses import replace
import json
from pathlib import Path
import tempfile
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import patch

import numpy as np

from core import ai_scorer, fsoc_spike as fs
from gui.main import BeaconApp
from gui.session import Settings, default_values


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

    def test_live_loss_and_reacquisition_match_the_exported_result(self):
        # A full run of scenario 0 passes its forced dropout near 10 s, so the readouts see a
        # real loss and re-acquisition from the session's own transitions, none set by hand.
        self.app.start()
        self.advance(self.app.session.total_frames)
        self.assertEqual(self.app.phase, "complete")
        result = self.app.session.result()
        self.assertIsNotNone(result["reacq_s"])
        self.assertEqual(self.app.metrics["loss"].get(), f"{result['loss_pct']:.2f} %")
        self.assertEqual(self.app.metrics["reacq"].get(), f"{result['reacq_s']:.3f} s")
        # a later loss reads as searching, not as the first re-acquisition's time
        self.app.session.was_locked, self.app.session.loss_started = False, 15.0
        self.app.update_metrics(self.app.latest_snapshot)
        self.assertEqual(self.app.metrics["reacq"].get(), "Searching")

    def test_annexure_default_is_entry_12_and_the_window_names_each_stage(self):
        # TASK-A14: after the twelve, the annexure's default scenario, whose target starts at a
        # random point on the 2000 x 2000 screen. The window shows the search field's view while
        # it searches and says which stage it is in, then the tracking field's.
        from gui.main import STAGE_CAPTIONS, main
        self.assertEqual(len(self.app.catalog), 13)
        sc = self.app.catalog[12]
        self.assertTrue(sc.searches)
        with self.assertRaises(SystemExit):          # --scenario runs 0..12, and no further
            main(["--scenario", "13"])
        self.app.catalog[12] = replace(sc, duration_s=2.0)
        self.app.scenario_name.set(sc.name)
        self.app.load_scenario()
        self.assertIn("random point", self.app.truth_notice.cget("text"))
        self.app.start()
        captions = []
        while self.app.phase == "running":
            self.advance(1)
            self.app._render_latest()
            captions.append(self.app.caption.cget("text"))
        self.assertEqual(self.app.phase, "complete")
        for stage in ("search", "confirm", "tracking"):
            self.assertIn(STAGE_CAPTIONS[stage], captions)
        log = json.loads(Path(self.directory.name, "performance_log.json").read_text())
        self.assertEqual(log["runs"][0]["scene"]["initial_target_px"], list(fs.initial_target_px(sc)))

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

    def test_default_detector_is_cores_classical_and_unknown_names_fail(self):
        self.app.start()
        self.assertIs(type(self.app.session.detector), fs.Detector)
        self.assertNotIn("detector=", self.app.session.scenario.name)
        sc = self.app.catalog[0]
        with self.assertRaisesRegex(ValueError, "Detector"):
            Settings.parse(sc, {**default_values(sc), "detector": "neural"})

    def test_learned_trains_in_the_background_and_a_pressed_start_waits_for_it(self):
        release = threading.Event()

        def slow_training():     # stands in for the real 22 s of training
            release.wait(5)
            return np.zeros(ai_scorer.P * ai_scorer.P), 5.0, 1.0

        with patch.object(ai_scorer, "trained", slow_training):
            self.app.detector_name.set("learned")
            self.app._prepare_detector()
            self.assertEqual(str(self.app.start_button["state"]), "disabled")
            self.assertIn("Training", self.app.message.get())
            self.app.start()                    # pressed while it trains: nothing runs yet
            self.assertIsNone(self.app.session)
            self.assertTrue(self.app.pending_start)
            release.set()
            self.app.training.join(5)
            self.app._await_training()          # the poll that follows the thread's end
            self.assertEqual(self.app.phase, "running")
            self.assertIsInstance(self.app.session.detector, ai_scorer.AIDetector)
            self.assertIn("detector=learned", self.app.session.scenario.name)
            self.assertIn("Learned spot scorer", self.app.source_details["text"])
            self.advance(3)
            self.assertEqual(self.app.session.index, 3)

    def test_training_can_be_abandoned_withdrawn_or_fail_visibly(self):
        release = threading.Event()

        def slow_training():
            release.wait(5)
            return np.zeros(ai_scorer.P * ai_scorer.P), 5.0, 1.0

        with patch.object(ai_scorer, "trained", slow_training):
            self.app.detector_name.set("learned")
            self.app.start()                    # deferred for training
            self.app.reset()                    # withdraws it
            self.assertFalse(self.app.pending_start)
            self.app.start()
            self.app.detector_name.set("classical")
            self.app._prepare_detector()        # switching back needs no training
            self.assertFalse(self.app.pending_start)
            self.assertEqual(str(self.app.start_button["state"]), "normal")
            release.set()
            self.app.training.join(5)
            self.app._await_training()
            self.assertIsNone(self.app.session)     # nothing started without a new request

        fail = threading.Event()

        def failing_training():
            fail.wait(5)
            raise RuntimeError("out of memory")

        self.app.training = None
        with patch.object(ai_scorer, "trained", failing_training):
            self.app.detector_name.set("learned")
            self.app.start()
            worker = self.app.training
            fail.set()
            worker.join(5)
            self.app._await_training()
            self.assertIn("Could not train", self.app.message.get())
            self.assertIsNone(self.app.session)
            self.assertEqual(str(self.app.start_button["state"]), "disabled")
            self.assertIsNone(self.app.training)    # choosing learned again retries


if __name__ == "__main__":
    unittest.main()
