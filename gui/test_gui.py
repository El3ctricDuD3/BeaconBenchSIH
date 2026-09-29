"""Real Tk lifecycle tests; run on a desktop: python -m unittest gui.test_gui."""

from contextlib import ExitStack
from dataclasses import replace
import gc
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import tempfile
import threading
import time
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import weakref

import numpy as np
from PIL import Image

from core import ai_scorer, fsoc_spike as fs
from gui.live_panel import LivePanel
from gui.main import PLAYBACK, STATS_INTERVAL, BeaconApp
from gui.mission_view import MissionViewRenderer
from gui.mission_worker import MissionWorker
from gui.session import LIVE_RANGE, LIVE_STEP, ConfiguredSource, Settings, default_values


class InProcessWorker:
    """TASK-A40: stands in for the render process in the tests that count, fail or hold up
    renderer.render(): a patched method cannot be seen from another process. One thread per render,
    the same calls as a RenderJob (is_alive, join)."""

    def submit(self, renderer, pan, tilt, truth, deg_per_px, result, stage=None):
        def render():
            try:
                result["image"] = renderer.render(pan, tilt, truth, deg_per_px, stage)
            except Exception as error:
                result["error"] = error
        job = threading.Thread(target=render, daemon=True)
        job.start()
        return job

    def close(self):
        pass


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = tk.Tk()
        self.root.withdraw()
        scenario = {} if self._testMethodName == "test_window_defaults_to_annexure_scenario" else {"scenario_index": 0}
        self.app = BeaconApp(self.root, autostart=False, outdir=self.directory.name, **scenario)
        self.root.update_idletasks()

    def tearDown(self):
        if self.root is not None:
            self.app.close()
        self.directory.cleanup()
        # a mock keeps what it was called with, and an exception its traceback (and so the app),
        # until a collection: make it here, on the Tk thread, once nothing else holds the window
        self.app = self.root = None
        gc.collect()

    def advance(self, frames):
        self.app._cancel_timer()
        for _ in range(frames):
            self.app._tick()
            self.app._cancel_timer()

    def test_window_defaults_to_annexure_scenario(self):
        self.assertEqual(self.app.scenario_name.get(), self.app.catalog[12].name)
        self.assertEqual(self.app.picker.get(), self.app.catalog[12].name)

    def test_five_target_marks_update_live(self):
        self.assertEqual(set(self.app.target_marks), {"acq", "mean", "loss", "reacq", "compute"})
        self.app.start()
        self.advance(6)
        self.app._render_latest()
        self.assertEqual(self.app.target_marks["acq"].get(), "PASS")
        self.assertEqual(self.app.target_marks["mean"].get(), "PASS")
        self.assertIn(self.app.target_marks["reacq"].get(), ("…", "PASS"))

    def test_metrics_and_chart_change_ten_times_a_second_and_pause_and_the_end_show_the_last_frame(self):
        # TASK-A40: the text and the chart are display only; the log keeps every frame
        app = self.app
        app.catalog[0] = replace(app.catalog[0], duration_s=1.0)
        app.start()
        app._cancel_timer()
        with patch.object(app, "update_metrics", wraps=app.update_metrics) as metrics, \
                patch.object(app.error_chart, "refresh", wraps=app.error_chart.refresh) as chart:
            self.advance(1)
            app._render_latest()
            self.assertEqual((metrics.call_count, chart.call_count), (1, 1), "the first frame shows at once")
            for _ in range(3):                                   # 3 frames well inside 0.1 s
                self.advance(1)
                app._render_latest()
            self.assertEqual((metrics.call_count, chart.call_count), (1, 1), "the text changed every frame")
            app._stats_at = time.perf_counter() - STATS_INTERVAL - 0.01
            self.advance(1)
            app._render_latest()
            self.assertEqual((metrics.call_count, chart.call_count), (2, 2), "the text never caught up")
            app._stats_at = time.perf_counter()
            self.advance(1)
            app.pause()                                          # paused on frame 6: it must say so
            self.assertEqual(app.metrics["time"].get(), f"{app.latest_snapshot['time']:.2f} s")
            self.assertEqual(metrics.call_count, 3)
            app.start()
            app._cancel_timer()
            while app.session.index < app.session.total_frames - 1:
                self.advance(1)
            app._stats_at = time.perf_counter()                  # the last frame comes right after an update
            self.advance(1)
            self.assertEqual(app.phase, "complete")
            self.assertEqual(app.metrics["time"].get(), f"{app.latest_snapshot['time']:.2f} s")
            self.assertEqual(app.progress["value"], 100.0)
            self.assertNotIn("…", {mark.get() for key, mark in app.target_marks.items() if key != "reacq"})

    def test_pause_on_a_frame_already_drawn_still_brings_the_text_up_to_it(self):
        # Codex review of A40: pause inside the 0.1 s window after a draw left the text a frame behind
        app = self.app
        app.catalog[0] = replace(app.catalog[0], duration_s=1.0)
        app.start()
        app._cancel_timer()
        self.advance(1)
        app._render_latest()
        app._stats_at = time.perf_counter()          # the next frame lands inside the 0.1 s window
        self.advance(1)
        app._render_latest()                         # drawn, but the text is held back
        self.assertNotEqual(app.metrics["time"].get(), f"{app.latest_snapshot['time']:.2f} s")
        app.pause()
        self.assertEqual(app.metrics["time"].get(), f"{app.latest_snapshot['time']:.2f} s")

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

    def test_error_chart_reads_every_processed_frame_only_when_painted(self):
        self.app.catalog[0] = replace(self.app.catalog[0], duration_s=0.5)
        self.app.start()
        self.advance(12)  # suppress the 30 FPS paint callback
        self.assertEqual(len(self.app.session.chart_samples), 12)
        self.assertEqual(list(self.app.error_chart.samples), [])
        self.app._render_latest()
        self.assertEqual(list(self.app.error_chart.samples), list(self.app.session.chart_samples))
        self.advance(3)
        self.assertEqual(self.app.phase, "complete")
        self.assertEqual(list(self.app.error_chart.samples), list(self.app.session.chart_samples))
        self.assertEqual(len(self.app.error_chart.samples), 15)
        self.app.reset()
        self.assertEqual(list(self.app.error_chart.samples), [])

    def test_error_chart_keeps_reacquisition_marker_after_history_eviction(self):
        self.app.start()
        self.advance(1)
        for i in range(1, 400):
            self.app.session._record({"time": i / 30, "error": 1.0,
                                      "lock": "lost" if i == 98 else "locked"})
        with patch.object(self.app.error_chart, "create_rectangle",
                          wraps=self.app.error_chart.create_rectangle) as rectangle:
            self.app.error_chart.refresh(self.app.session)
        self.assertEqual(list(self.app.error_chart.samples), list(self.app.session.chart_samples))
        self.assertLessEqual(len(self.app.error_chart.samples), 302)
        self.assertIn(self.app.error_chart.STATE_COLORS["re-acquired"],
                      [call.kwargs.get("fill") for call in rectangle.call_args_list])

    def test_error_chart_final_reacquisition_marker_has_width_and_stays_on_top(self):
        chart = self.app.error_chart
        chart.samples.extend(((9.9, 1.0, "lost"), (10.0, 1.0, "locked")))
        with patch.object(chart, "create_rectangle", wraps=chart.create_rectangle) as rectangle:
            chart.render()
        marker = [call for call in rectangle.call_args_list
                  if call.kwargs.get("fill") == chart.STATE_COLORS["re-acquired"]]
        self.assertEqual(len(marker), 1)
        self.assertGreaterEqual(marker[0].args[2] - marker[0].args[0], 4)
        self.assertEqual(rectangle.call_args_list[-1], marker[0])

    def test_current_error_angle_uses_the_selected_field_of_view(self):
        self.app.variables["fov_x"].set("8")
        self.app.start()
        self.advance(6)
        error = self.app.latest_snapshot["error"]
        self.assertIsNotNone(error)
        self.app._render_latest()
        expected = error * math.radians(self.app.session.settings.deg_per_px) * 1e6
        self.assertIn(f"{expected:.1f} µrad", self.app.metrics["current"].get())
        self.assertAlmostEqual(math.radians(self.app.session.settings.deg_per_px) * 1e6,
                               218.1661564992912, places=6)

    def test_detector_legend_names_every_picker_choice(self):
        labels = self.app.detector_legend.cget("text")
        for choice in self.app.detector_picker.cget("values"):
            self.assertIn(f"{choice}:", labels)
        self.assertIn("cnn: CNN re-ranker (AI)", labels)

    def test_pause_flushes_latest_and_cancels_both_callbacks(self):
        self.app.start()
        self.advance(3)
        self.app.pause()
        self.assertEqual(self.app.last_displayed_index, 3)
        self.assertIsNone(self.app.timer)
        self.assertIsNone(self.app.display_timer)
        self.app._display()
        self.assertEqual(self.app.session.index, 3)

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
        # TASK-A24: the scored measure, visible frames and reappearance, then the strict one
        self.assertEqual(self.app.metrics["loss"].get(),
                         f"{result['loss_visible_pct']:.2f} % ({result['loss_pct']:.2f} %)")
        self.assertEqual(self.app.metrics["reacq"].get(),
                         f"{result['reacq_from_reappearance_s']:.3f} s ({result['reacq_s']:.3f} s)")
        self.assertEqual(self.app.metrics["loss"].get(), "0.35 % (4.33 %)")
        self.assertEqual(self.app.metrics["reacq"].get(), "0.067 s (0.800 s)")
        self.assertEqual({key: mark.get() for key, mark in self.app.target_marks.items()},
                         dict.fromkeys(self.app.target_marks, "PASS"))
        self.app.session.errors[:] = [20.0]
        self.app.update_metrics(self.app.latest_snapshot)
        self.assertEqual(self.app.target_marks["mean"].get(), "FAIL")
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

    def test_the_search_view_is_drawn_as_dark_as_the_tracking_view_and_the_detector_still_gets_the_bright_frame(self):
        # A37: a frame at the search field carries 176 counts of sky where the tracking field has 18,
        # so the camera panel flashed light grey for the first second of a run. The window draws the
        # search field's frames without that pedestal; the frame the detector is handed is not touched.
        sc = self.app.catalog[12]
        self.app.catalog[12] = replace(sc, duration_s=2.0)
        self.app.scenario_name.set(sc.name)
        self.app.load_scenario()
        self.app.start()

        def shown():        # the canvas image's own pixels, at its four corners (no beacon there)
            get = lambda x, y: int(self.root.tk.call(str(self.app.image), "get", x, y)[0])
            return sum(get(x, y) for x, y in ((4, 4), (600, 4), (4, 440), (600, 440))) / 4

        dark = {"search": [], "handover": [], "tracking": []}
        while self.app.phase == "running" and not dark["tracking"]:
            self.advance(1)
            self.app._render_latest()
            stage = self.app.latest_snapshot["stage"]
            if stage in dark:
                dark[stage].append(shown())
                if stage != "tracking":     # what the detector sees is still the bright frame
                    self.assertGreater(self.app.latest_snapshot["image"].mean(), 100)
        wide = dark["search"] + dark["handover"]
        self.assertTrue(wide and dark["tracking"])
        self.assertLess(max(wide), 2 * max(dark["tracking"]) + 10, (max(wide), max(dark["tracking"])))

    def test_load_path_adds_a_selected_entry_that_runs_and_a_bad_file_says_why(self):
        # TASK-A29: ISRO's user-defined motion. One control loads a CSV of t_s, x_px, y_px; the path
        # becomes the last entry, selected, and a second path replaces it. A bad file changes nothing.
        good = Path(self.directory.name, "route.csv")
        good.write_text("t_s,x_px,y_px\n0,400,400\n1,700,500\n2,1000,900\n", encoding="utf-8")
        bad = Path(self.directory.name, "bad.csv")
        bad.write_text("x,y\n1,2\n", encoding="utf-8")
        entries = len(self.app.catalog)
        self.assertFalse(self.app.load_path(bad))
        self.assertIn("Could not load path", self.app.message.get())
        self.assertEqual(len(self.app.catalog), entries)
        self.assertTrue(self.app.load_path(good))
        self.assertTrue(self.app.load_path(good))         # again: replaced, not added twice
        self.assertEqual(len(self.app.catalog), entries + 1)
        sc = self.app.catalog[-1]
        self.assertEqual((sc.motion, sc.name), ("path", "user path: route.csv"))
        self.assertEqual(self.app.scenario_name.get(), sc.name)
        self.assertIn(sc.name, self.app.picker.cget("values"))
        self.assertIn("Your path", self.app.truth_notice.cget("text"))
        self.app.catalog[-1] = replace(sc, duration_s=2.0)
        self.app.start()
        self.assertEqual(str(self.app.path_button.cget("state")), "disabled")
        while self.app.phase == "running":
            self.advance(1)
        self.assertEqual(self.app.phase, "complete")
        log = json.loads(Path(self.directory.name, "performance_log.json").read_text())
        self.assertEqual(log["runs"][0]["scene"]["initial_target_px"], [400.0, 400.0])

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
        self.assertIsInstance(self.app.session.detector, fs.Detector)   # TASK-A28: the mode is a Detector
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

    def test_mission_view_renders_frame_of_right_size_and_does_not_change_tracking(self):
        import sys
        # Run standard scenario with view off (removed renderer)
        self.app.catalog[0] = replace(self.app.catalog[0], duration_s=0.2)
        renderer = self.app.mission_renderer
        self.app.mission_renderer = None
        self.app.start()

        # run until done
        while self.app.phase != "complete":
            self.advance(1)

        self.assertEqual(self.app.phase, "complete")

        log_off = json.loads(Path(self.directory.name, "performance_log.json").read_text())
        mean_error_off = log_off["runs"][0]["mean_tracking_error_px"]
        frames_off = log_off["runs"][0]["frames"]

        # Run with view on
        self.app.reset()
        self.app.mission_renderer = renderer
        self.app.start()

        while self.app.phase != "complete":
            self.advance(1)
            self.app.root.update()
            if getattr(self.app, "_mission_job", None) and self.app._mission_job.is_alive():
                self.app._mission_job.join(0.5)
            self.app._render_latest(force_mission=True)

        self.assertEqual(self.app.phase, "complete")

        if getattr(self.app, "_mission_job", None) and self.app._mission_job.is_alive():
            self.app._mission_job.join()

        self.app.root.update()

        # Check that mission image was created and sized correctly
        self.assertIsNotNone(self.app.mission_image)
        self.assertEqual(self.app.mission_image.width(), fs.W)
        self.assertEqual(self.app.mission_image.height(), fs.H)

        log_on = json.loads(Path(self.directory.name, "performance_log.json").read_text())
        mean_error_on = log_on["runs"][0]["mean_tracking_error_px"]
        frames_on = log_on["runs"][0]["frames"]

        # Path and error must be identical
        self.assertEqual(mean_error_on, mean_error_off)
        self.assertEqual(frames_on, frames_off)

    def test_mission_view_renderer_failure_safety(self):
        import sys
        self.app.catalog[0] = replace(self.app.catalog[0], duration_s=0.2)

        def failing_render(*args, **kwargs):
            raise RuntimeError("Fake rendering failure")

        self.app.mission_worker = InProcessWorker()
        self.app.mission_renderer.render = failing_render
        self.app.start()
        for _ in range(6):
            self.advance(1)
            if getattr(self.app, "_mission_job", None) and self.app._mission_job.is_alive():
                self.app._mission_job.join(0.5)
            self.app._render_latest(force_mission=True)
            self.app.root.update()

        while self.app.phase != "complete":
            self.advance(1)
            self.app.root.update()

        if getattr(self.app, "_mission_job", None) and self.app._mission_job.is_alive():
            self.app._mission_job.join()
        self.app.root.update()

        self.assertEqual(self.app.phase, "complete")
        self.assertIsNone(getattr(self.app, "mission_renderer", None))

    def test_mission_view_does_not_render_when_hidden(self):
        self.app.catalog[0] = replace(self.app.catalog[0], duration_s=2.0)
        
        call_count = [0]
        original_render = self.app.mission_renderer.render
        def counting_render(*args, **kwargs):
            call_count[0] += 1
            return original_render(*args, **kwargs)
        self.app.mission_worker = InProcessWorker()
        self.app.mission_renderer.render = counting_render
        
        self.app.start()
        for _ in range(60):
            self.advance(1)
            self.app._render_latest()
            if getattr(self.app, "_mission_job", None) and self.app._mission_job.is_alive():
                self.app._mission_job.join()
        
        self.assertEqual(call_count[0], 0, "Mission view rendered while hidden")

    def test_mission_view_redraws_at_least_ten_times_a_second(self):
        # TASK-A38: 0.2 s between renders (5 a second) looked laggy. A render that finished 0.1 s
        # ago must be followed by a new one while the tab is visible and none is running.
        self.app.catalog[0] = replace(self.app.catalog[0], duration_s=2.0)
        starts = []
        original_render = self.app.mission_renderer.render
        def counting_render(*args, **kwargs):
            starts.append(time.perf_counter())
            return original_render(*args, **kwargs)
        self.app.mission_worker = InProcessWorker()
        self.app.mission_renderer.render = counting_render
        self.app.start()
        self.advance(3)
        self.app.notebook.select(self.app.mission_tab)
        self.app.root.update()
        thread = getattr(self.app, "_mission_job", None)
        if thread is not None and thread.is_alive():
            thread.join()
        before = len(starts)
        self.app.last_mission_draw = time.perf_counter() - 0.1
        self.app.draw(self.app.latest_snapshot)
        self.app._mission_job.join()
        self.assertEqual(len(starts), before + 1, "3D view waited more than 0.1 s before the next render")
        self.app.last_mission_draw = time.perf_counter() - 0.02   # too soon: 1/15 s has not passed
        self.app.draw(self.app.latest_snapshot)
        self.app._mission_job.join()
        self.assertEqual(len(starts), before + 1, "3D view rendered again within 1/15 s")

    def test_mission_view_draws_when_selected_after_the_run(self):
        self.app.catalog[0] = replace(self.app.catalog[0], duration_s=2.0)
        call_count = [0]
        original_render = self.app.mission_renderer.render
        def counting_render(*args, **kwargs):
            call_count[0] += 1
            return original_render(*args, **kwargs)
        self.app.mission_worker = InProcessWorker()
        self.app.mission_renderer.render = counting_render
        self.app.start()
        for _ in range(90):
            self.advance(1)
            if self.app.phase != "running":
                break
        self.assertNotEqual(self.app.phase, "running")
        self.assertEqual(call_count[0], 0)
        # One tab change, as one click gives: the binding is replaced by a single direct call,
        # so a second event cannot apply the first render's image and hide a missing poll.
        self.app.notebook.unbind("<<NotebookTabChanged>>")
        self.app.notebook.select(self.app.mission_tab)
        self.app.root.update()
        self.app._on_tab_changed(None)
        if getattr(self.app, "_mission_job", None) and self.app._mission_job.is_alive():
            self.app._mission_job.join()
        self.assertGreater(call_count[0], 0, "Mission view not drawn when selected after the run")
        for _ in range(100):   # the after-run poll applies the finished image on the Tk thread
            if self.app.mission_canvas.itemcget(self.app.mission_image_item, "image"):
                break
            self.app.root.after(20)
            self.app.root.update()
        self.assertTrue(self.app.mission_canvas.itemcget(self.app.mission_image_item, "image"),
                        "Mission image not applied when selected after the run")

    def test_mission_view_orbit_and_export_command(self):
        import subprocess
        import sys
        outdir = Path(self.directory.name) / "frames"
        subprocess.run([sys.executable, "-m", "gui.mission_view", "--export-frames", str(outdir), "--frames", "2"], check=True)
        self.assertTrue((outdir / "frame_0000.png").exists())
        self.assertTrue((outdir / "frame_0001.png").exists())

    def test_mission_view_framing(self):
        from gui.mission_view import MissionViewRenderer, project
        import numpy as np
        renderer = MissionViewRenderer(1280, 720)
        eye, V, P = renderer.get_view_proj()
        pts = [[-10, -10, 10], [10, -10, 10], [10, 10, 10], [-10, 10, 10], [0, 0, 0]]
        proj = project(np.array(pts), V, P, 1280, 720)
        xs = proj[:, 0]
        width = np.max(xs) - np.min(xs)
        self.assertGreaterEqual(width / 1280, 0.40)

    def run_and_digest(self, frames, between=None):
        """The loaded entry to its end frame by frame: a hash of every frame and every track, and the
        log's tracking values (timing fields excepted)."""
        self.app.start()
        chain = hashlib.sha256()
        for k in range(frames):
            self.advance(1)
            snap = self.app.latest_snapshot
            chain.update(snap["image"].tobytes())
            chain.update(repr((snap["position"], snap["detection"], snap["truth"], snap["pan"], snap["tilt"])).encode())
            if between is not None:
                between(k)
        self.assertEqual(self.app.phase, "complete")
        log = json.loads(Path(self.directory.name, "performance_log.json").read_text())["runs"][0]
        return chain.hexdigest(), {k: v for k, v in log.items() if k not in LiveDisturbanceTests.TIMING}

    def test_hidden_3d_tab_settings_change_starts_no_render(self):
        app = self.app
        app.notebook.select(app.camera_tab)
        self.assertIsNone(getattr(app, "_mission_job", None))
        app.redraw_mission()
        self.assertIsNone(getattr(app, "_mission_job", None))

    def test_scene_settings_reach_the_renderer_through_the_dialog_and_closing_frees_it(self):
        from gui.scene_settings import step_from_dist, step_from_km
        app, renderer = self.app, self.app.mission_renderer
        app.open_scene_settings()
        dialog = app.scene_dialog
        self.assertIsNotNone(dialog)
        app.open_scene_settings()                               # a second press raises the same dialog
        self.assertIs(app.scene_dialog, dialog)
        self.root.update()
        dialog.vars["cam_x"].set(4.0)                           # what a slider's command does after a drag
        dialog._moved("cam_x", 0.1)
        self.assertEqual(renderer.scene_settings()["cam_x"], 4.0)
        dialog.vars["beacon_km"].set(step_from_km(50.0))
        dialog._moved("beacon_km", 1)
        self.assertAlmostEqual(renderer.scene_settings()["beacon_km"], 50.0, places=6)
        dialog.vars["beacon_type"].set("UAV")
        dialog._type_chosen(None)
        settings = renderer.scene_settings()
        self.assertEqual((settings["beacon_type"], settings["beacon_km"]), ("uav", 5.0))
        self.assertAlmostEqual(dialog.vars["beacon_km"].get(), step_from_km(5.0), places=6)   # the slider follows
        dialog._apply(labels=False)
        self.assertFalse(renderer.scene_settings()["labels"])
        dialog.vars["zoom"].set(step_from_dist(10.0))
        dialog._moved("zoom", 1)
        self.assertAlmostEqual(renderer.dist, 10.0, places=6)
        app.set_mission_view("top")                             # a preset moves the zoom slider too
        self.assertAlmostEqual(dialog.vars["zoom"].get(), step_from_dist(26.0), places=6)
        self.assertTrue(dialog.controls["altitude_km"].instate(["disabled"]))   # not a mission pass
        # the canvas: wheel zooms, left-drag orbits, shift- or right-drag pans
        before = renderer.dist
        self.assertEqual(app.on_mission_wheel(SimpleNamespace(delta=120)), "break")
        self.assertLess(renderer.dist, before)
        app.on_mission_press(SimpleNamespace(x=10, y=10))
        az, center = renderer.az, renderer.center.copy()
        app.on_mission_drag(SimpleNamespace(x=30, y=10, state=0))
        self.assertNotEqual(renderer.az, az)
        self.assertTrue(np.array_equal(renderer.center, center))
        az = renderer.az
        app.on_mission_drag(SimpleNamespace(x=50, y=10, state=1))
        app.on_mission_drag(SimpleNamespace(x=70, y=10, state=0), pan=True)
        self.assertEqual(renderer.az, az)
        self.assertFalse(np.array_equal(renderer.center, center))
        dialog.reset_scene()
        self.assertEqual(renderer.user, {})
        dialog.close()
        self.assertIsNone(app.scene_dialog)
        self.assertIsNone(dialog.app)                           # the app is not held by a closed dialog

    def test_changing_scene_settings_during_a_run_leaves_the_tracking_as_it_was(self):
        self.app.catalog[0] = replace(self.app.catalog[0], duration_s=0.4)
        renderer = self.app.mission_renderer
        self.app.mission_renderer = None
        plain = self.run_and_digest(12)
        self.app.reset()
        self.app.mission_renderer = renderer

        def between(k):                 # the settings moved while the run runs, as far as they go
            if k == 2:
                self.app.set_scene(beacon_km=900.0, cam_x=-7.0, cam_y=6.0, search_deg=30.0, beacon_type="satellite")
            elif k == 5:
                self.app.set_mission_view("top")
            elif k == 8:
                self.app.on_mission_wheel(SimpleNamespace(delta=-360))
        moved = self.run_and_digest(12, between)
        self.assertEqual(moved[0], plain[0])                    # every frame, track, pointing angle, bit for bit
        self.assertEqual(moved[1], plain[1])                    # and every tracking value in the log


class LiveDisturbanceTests(unittest.TestCase):
    """TASK-B16: the Live disturbances panel changes a run that is in progress, from its next frame,
    marks every such run, and changes nothing in a run where no control moved."""

    TIMING = {"frames_per_second", "processing_time_s", "processing_time_per_frame_ms", "targets",
              "targets_met", "verdict"}

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = tk.Tk()
        self.root.withdraw()
        # scenario 0 opens in view, so a run tracks from its first frame; the window's default, 12, searches first
        self.app = BeaconApp(self.root, autostart=False, outdir=self.directory.name, scenario_index=0)
        self.app.mission_renderer = None          # these tests are about the disturbances
        self.root.update_idletasks()

    def tearDown(self):
        self.app.close()
        self.directory.cleanup()
        self.app = self.root = None         # as GuiTests: collect here, on the Tk thread, with nothing holding the window
        gc.collect()

    def advance(self, frames):
        self.app._cancel_timer()
        for _ in range(frames):
            self.app._tick()
            self.app._cancel_timer()

    def use(self, seconds, **changes):
        """Entry 0 for this long, with these values (the same name, so the window still finds it)."""
        self.app.catalog[0] = replace(self.app.catalog[0], duration_s=seconds, **changes)
        self.app.load_scenario()

    def move(self, control, position):
        """What the user does: put a slider at this many steps, or the list at this choice."""
        self.app.live.vars[control].set(position)

    def noise(self):
        """The standard deviation of a patch of the last frame that holds no beacon."""
        return float(np.std(self.app.latest_snapshot["image"][:100, :150].astype(float)))

    def log(self):
        return json.loads(Path(self.directory.name, "performance_log.json").read_text())["runs"][0]

    def test_moving_the_noise_control_changes_the_next_frames_noise(self):
        self.use(2.0)
        self.app.start()
        self.advance(20)
        before = self.noise()
        self.assertEqual(self.app.session.source.sc.noise_sigma, 6.0)
        self.move("noise_sigma", 200)                   # 20.0 grey levels
        self.advance(1)
        self.assertEqual(self.app.session.source.sc.noise_sigma, 20.0)
        self.assertGreater(self.noise(), 2 * before)    # the very next frame, not a later one
        self.assertEqual(self.app.session.live_changes[0]["time_s"], 20 * self.app.session.dt)
        self.assertEqual(self.app.live.readouts["noise_sigma"].get(), "20")

    def test_the_atmosphere_and_the_other_three_controls_reach_the_frames_too(self):
        self.use(2.0)
        self.app.start()
        self.advance(10)
        sky = float(np.mean(self.app.latest_snapshot["image"][:100, :150]))
        self.move("atmosphere", "fog")
        self.advance(1)
        self.assertGreater(float(np.mean(self.app.latest_snapshot["image"][:100, :150])), sky + 10)
        for control, position, field, value in (("salt_pepper", 100, "salt_pepper", 0.1),
                                                 ("jitter_px", 200, "jitter_px", 20.0),
                                                 ("platform_px", 200, "platform_px", 20.0)):
            with self.subTest(control=control):
                self.move(control, position)
                self.advance(1)
                self.assertEqual(getattr(self.app.session.source.sc, field), value)
        self.assertEqual(self.app.session.source.sc.atmosphere, "fog")
        self.assertEqual(len(self.app.session.live_changes), 4)

    def test_contrast_and_brightness_controls_change_the_next_frame_and_dropdown_resets_them(self):
        self.use(0.5, noise_sigma=0.0)
        self.app.start()
        self.advance(1)
        before = self.app.latest_snapshot["image"].copy()
        self.move("contrast_gain", 40)       # 0.50
        self.move("brightness_offset", 60)   # +10 grey levels
        self.advance(1)
        source = self.app.session.source
        self.assertEqual((source.sc.contrast_gain, source.sc.brightness_offset), (0.5, 10.0))
        self.assertFalse(np.array_equal(before, self.app.latest_snapshot["image"]))
        self.assertEqual([c["control"] for c in self.app.session.live_changes],
                         ["contrast_gain", "brightness_offset"])
        self.move("atmosphere", "haze")
        self.advance(1)
        self.assertIsNone(source.sc.contrast_gain)
        self.assertIsNone(source.sc.brightness_offset)
        self.assertAlmostEqual(self.app.live._value("contrast_gain", self.app.live.vars["contrast_gain"].get()),
                               fs.ATMOSPHERE["haze"][0])
        self.assertAlmostEqual(self.app.live._value("brightness_offset", self.app.live.vars["brightness_offset"].get()),
                               fs.ATMOSPHERE["haze"][1])
        self.advance(12)
        logged = self.log()
        self.assertEqual([c["control"] for c in logged["live_changes"]],
                         ["contrast_gain", "brightness_offset", "atmospheric_condition"])
        self.assertEqual(logged["atmosphere"]["preset"], "haze")
        self.assertEqual(logged["atmosphere"]["contrast_gain_source"], "preset")
        self.assertIn("brightness offset", Path(self.directory.name, "performance_summary.txt").read_text())

    def test_a_change_is_in_the_log_and_the_summary_and_the_run_is_marked(self):
        self.use(1.0)
        self.app.start()
        self.advance(10)
        self.move("noise_sigma", 200)
        self.advance(1)
        self.move("atmosphere", "low light")
        self.advance(30)
        self.assertEqual(self.app.phase, "complete")
        dt = self.app.session.dt
        note = "custom: changed during the run"
        run = self.log()
        self.assertEqual(run["live_changes"], [
            {"time_s": 10 * dt, "control": "noise_std_dev", "old": 6.0, "new": 20.0},
            {"time_s": 11 * dt, "control": "atmospheric_condition", "old": "clear", "new": "lowlight"}])
        self.assertEqual(run["custom_run"], note)
        self.assertEqual(run["scenario"], self.app.catalog[0].name + " [" + note + "]")
        summary = Path(self.directory.name, "performance_summary.txt").read_text()
        self.assertIn(note.upper(), summary)
        self.assertIn("noise_std_dev", summary)
        self.assertIn("lowlight", summary)
        self.assertEqual(self.app.live.mark.get(), note)                 # in the window, too:
        self.assertIn(note, self.app.preset_details.cget("text"))        # beside the scenario name
        self.assertIn(note, self.app.status.get())
        self.app.reset()                                                 # a new run starts unmarked
        self.assertEqual(self.app.live.mark.get(), "")
        self.assertNotIn(note, self.app.preset_details.cget("text"))

    def digest(self, frames):
        """Run the loaded scenario to its end; a hash of every frame and every track, and the log."""
        self.app.start()
        chain = hashlib.sha256()
        for _ in range(frames):
            self.advance(1)
            snap = self.app.latest_snapshot
            chain.update(snap["image"].tobytes())
            chain.update(repr((snap["position"], snap["detection"], snap["truth"])).encode())
        self.assertEqual(self.app.phase, "complete")
        run = {k: v for k, v in self.log().items() if k not in self.TIMING}
        return chain.hexdigest(), run

    def test_with_no_control_moved_the_log_equals_a_run_without_the_panel_code_path(self):
        # values that are not whole steps of a slider: an untouched slider must not round them
        self.use(2.0, noise_sigma=7.35, salt_pepper=0.0125, jitter_px=13.37, platform_px=6.66,
                 platform_motion="figure8")
        with_panel = self.digest(60)
        self.assertEqual(self.app.session.live_changes, [])
        self.assertEqual(self.app.live.mark.get(), "")
        self.app.reset()
        with patch.object(LivePanel, "sync", lambda panel, session: None):
            without = self.digest(60)
        self.assertEqual(with_panel[0], without[0])           # every frame and track, bit for bit
        self.assertEqual(with_panel[1], without[1])           # and every tracking value in the log
        self.assertNotIn("live_changes", with_panel[1])
        self.assertEqual(with_panel[1]["scenario"], self.app.catalog[0].name)   # an unmarked name

    def test_the_wheel_over_an_unfocused_control_does_not_change_it(self):
        # TASK-B8b: a picker under a resting pointer changed on the wheel; a slider must not.
        # Enabled as a run enables them, but no run: this test must not depend on how fast one goes.
        self.app.live.enable(True)
        self.root.deiconify()
        self.root.update()
        for control, widget in self.app.live.controls.items():
            with self.subTest(control=control):
                value = self.app.live.vars[control].get()
                for delta in (-120, 120):
                    widget.event_generate("<MouseWheel>", delta=delta)
                    self.root.update()
                    self.assertEqual(self.app.live.vars[control].get(), value)   # after each turn
        # a slider that has the focus does take the wheel, one step each way
        noise = self.app.live.controls["noise_sigma"]
        value = self.app.live.vars["noise_sigma"].get()
        with patch.object(LivePanel, "_focused", staticmethod(lambda widget: True)):
            noise.event_generate("<MouseWheel>", delta=120)
            self.assertEqual(self.app.live.vars["noise_sigma"].get(), value + 1)
            noise.event_generate("<MouseWheel>", delta=-120)
            self.assertEqual(self.app.live.vars["noise_sigma"].get(), value)

    def test_ranges_are_the_annexures_and_each_control_starts_at_and_resets_to_the_scenario(self):
        from core import scenario_io
        table = {attr: rng for _, _, attr, _, rng, _ in scenario_io.FIELDS}
        for attr, (low, high) in LIVE_RANGE.items():
            self.assertEqual((low, high), table[attr])
            widget = self.app.live.controls[attr]
            self.assertEqual((float(widget.cget("from")), float(widget.cget("to"))),
                             (0.0, round((high - low) / LIVE_STEP[attr])))
        self.assertEqual(list(self.root.tk.splitlist(self.app.live.controls["atmosphere"].cget("values"))),
                         ["clear", "haze", "fog", "rain", "low light"])
        sc = next(sc for sc in self.app.catalog if sc.salt_pepper > 0)
        haze = next(sc for sc in self.app.catalog if sc.atmosphere == "haze")
        self.app.scenario_name.set(sc.name)
        self.app.load_scenario()
        self.assertEqual(self.app.live.readouts["salt_pepper"].get(), f"{sc.salt_pepper:g}")
        self.assertEqual(self.app.live.readouts["noise_sigma"].get(), f"{sc.noise_sigma:g}")
        self.assertEqual(self.app.live.vars["salt_pepper"].get(), sc.salt_pepper / LIVE_STEP["salt_pepper"])
        self.assertEqual(self.app.live.vars["atmosphere"].get(), "clear")
        self.app.scenario_name.set(haze.name)
        self.app.load_scenario()
        self.assertEqual(self.app.live.vars["atmosphere"].get(), "haze")
        self.app.start()
        self.advance(3)
        self.move("noise_sigma", 200)
        self.advance(1)
        self.app.reset()
        self.assertEqual(self.app.live.readouts["noise_sigma"].get(), f"{haze.noise_sigma:g}")
        self.assertEqual(self.app.live.vars["atmosphere"].get(), "haze")
        self.assertTrue(self.app.live.controls["noise_sigma"].instate(["disabled"]))   # live only in a run

    def test_a_platform_rate_carries_on_from_where_the_platform_is(self):
        # the path is a phase that grows at the rate; a new rate must not put the platform somewhere
        # else. Two sources, one changed at frame 30; only the change frame onwards may differ.
        base = replace(self.app.catalog[0], jitter_px=0.0, platform_motion="circular", platform_px=10.0)
        steady, moved = ConfiguredSource(Settings(base)), ConfiguredSource(Settings(base))
        gaps = []
        for i in range(60):
            t = i * fs.DT
            if i == 30:
                moved.set_live("platform_px", 20.0, t)
            steady.frame(t, 0.0, 0.0)
            moved.frame(t, 0.0, 0.0)
            gaps.append(np.hypot(*np.subtract(steady.truth(t), moved.truth(t))))
        self.assertLess(max(gaps[:31]), 1e-9)                  # up to and including the change frame
        self.assertGreater(gaps[31], 0.5)                      # then the faster platform is ahead
        # from rest, on a path core sets up only for a nonzero rate: no jump, and it then moves
        for kind in fs.PLATFORM_MOTIONS:
            with self.subTest(platform_motion=kind):
                source = ConfiguredSource(Settings(replace(base, platform_motion=kind, platform_px=0.0)))
                still = ConfiguredSource(Settings(replace(base, platform_motion=kind, platform_px=0.0)))
                for i in range(40):
                    t = i * fs.DT
                    if i == 20:
                        source.set_live("platform_px", 10.0, t)
                    source.frame(t, 0.0, 0.0)
                    still.frame(t, 0.0, 0.0)
                    if i in (19, 20):
                        self.assertEqual(source.truth(t), still.truth(t))
                self.assertGreater(np.hypot(*np.subtract(source.truth(t), still.truth(t))), 1.0)

    def test_the_session_takes_plain_values_only_in_range_and_records_only_real_changes(self):
        session = self.start_session()
        self.assertIsNone(session.set_live("noise_sigma", session.live["noise_sigma"]))
        for attr, bad in (("noise_sigma", 20.5), ("salt_pepper", -0.001), ("jitter_px", float("nan")),
                          ("atmosphere", "smog"), ("speed", 1.0)):
            with self.subTest(attr=attr), self.assertRaises(ValueError):
                session.set_live(attr, bad)
        self.assertEqual(session.live_changes, [])

    def start_session(self):
        self.app.start()
        return self.app.session

    def test_no_tk_object_is_touched_off_the_tk_thread_while_controls_move_during_a_run(self):
        # the learned scorer trains on a thread; a Tk variable used or freed there took the window down
        main, seen = threading.current_thread(), []

        def watched(method):
            def call(variable, *args):
                seen.append(threading.current_thread())
                return method(variable, *args)
            return call
        self.use(2.0)
        with ExitStack() as stack:
            for cls, name in ((tk.StringVar, "get"), (tk.DoubleVar, "get"), (tk.BooleanVar, "get"),
                              (tk.Variable, "set")):
                stack.enter_context(patch.object(cls, name, watched(getattr(cls, name))))
            self.app.mission_renderer = MissionViewRenderer(fs.W, fs.H)
            self.app.start()
            for i in range(20):
                if i == 10:
                    self.move("noise_sigma", 150)
                self.advance(1)
                self.app._render_latest(force_mission=True)
                thread = getattr(self.app, "_mission_job", None)
                if thread is not None:
                    thread.join()
        self.assertGreater(len(seen), 40)
        self.assertEqual({thread for thread in seen}, {main})
        self.assertEqual(len(self.app.session.live_changes), 1)


class SlowMotionTests(unittest.TestCase):
    """TASK-A38: a playback speed below 1x stretches the wall-clock wait between frames and nothing
    else. The window's own _tick and _display run here on a virtual clock the pending callbacks
    move, which is what the Tk loop does without the waiting, so the pacing is the real code's."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = BeaconApp(self.root, autostart=False, outdir=self.directory.name)   # entry 12 searches first
        self.app.mission_renderer = None
        self.root.update_idletasks()

    def tearDown(self):
        self.app.close()
        self.directory.cleanup()
        self.app = self.root = None
        gc.collect()

    def play(self, speed, seconds):
        app = self.app
        app.reset()
        app.catalog[12] = replace(app.catalog[12], duration_s=seconds)
        app.load_scenario()
        app.playback.set(speed)
        app._playback_changed()
        clock, queue, tokens = [1000.0], [], itertools.count(1)

        def perf():
            clock[0] += 1e-6            # every reading moves the clock on: a step takes a nonzero time
            return clock[0]

        def after(ms, func=None, *args):
            token = next(tokens)
            queue.append((clock[0] + ms / 1000.0, token, func, args))
            return token

        def after_cancel(token):
            queue[:] = [item for item in queue if item[1] != token]

        chain, walls, stages = hashlib.sha256(), [], []
        with patch("time.perf_counter", perf), patch.object(app.root, "after", after), \
                patch.object(app.root, "after_cancel", after_cancel):
            begun = clock[0]
            app.start()
            while queue and app.phase == "running":
                queue.sort()
                due, _, func, args = queue.pop(0)
                clock[0] = max(clock[0], due)
                index = app.session.index
                func(*args)
                if app.session.index != index:          # a frame was processed: when, and what it was
                    snap = app.latest_snapshot
                    walls.append(clock[0] - begun)
                    stages.append(snap["stage"])
                    chain.update(snap["image"].tobytes())
                    chain.update(repr((snap["position"], snap["detection"], snap["truth"],
                                       snap["pan"], snap["tilt"], snap["time"])).encode())
        self.assertEqual(app.phase, "complete")
        log = json.loads(Path(self.directory.name, "performance_log.json").read_text())["runs"][0]
        tracking = {k: v for k, v in log.items() if k not in LiveDisturbanceTests.TIMING | {"playback"}}
        return SimpleNamespace(digest=chain.hexdigest(), tracking=tracking, log=log, walls=walls, stages=stages)

    def test_the_choices_are_one_a_half_a_quarter_and_a_tenth(self):
        self.assertEqual(list(PLAYBACK.values()), [1.0, 0.5, 0.25, 0.1])
        self.assertEqual(tuple(self.app.playback_picker.cget("values")), tuple(PLAYBACK))
        self.assertEqual(self.app.playback.get(), "1x")

    def test_slow_motion_stretches_only_the_pacing(self):
        fast = self.play("1x", 3.0)
        slow = self.play("0.25x", 3.0)
        self.assertEqual(len(fast.walls), 90)
        self.assertEqual(fast.digest, slow.digest)          # every frame, detection, truth and pointing angle, bit for bit
        self.assertEqual(fast.tracking, slow.tracking)      # and every tracking value in the log
        self.assertNotIn("playback", fast.log)
        self.assertEqual((slow.log["playback"]["mode"], slow.log["playback"]["speed"]), ("slow motion", 0.25))
        self.assertAlmostEqual(fast.walls[-1], 89 / 30.0, delta=0.05)         # 90 frames at 30 a second
        self.assertAlmostEqual(slow.walls[-1] / fast.walls[-1], 4.0, delta=0.05)   # the same frames, 4 times as long

    def test_at_a_tenth_the_two_second_acquisition_plays_over_twenty_seconds(self):
        run = self.play("0.1x", 2.5)
        self.assertAlmostEqual(run.walls[60], 20.0, delta=0.5)      # frame 60 is 2.0 s of the run
        self.assertEqual(run.stages[0], "search")                   # the camera view shows the wide search first
        self.assertIn("tracking", run.stages[:61])                  # then the hand-over and the lock, inside those 2 s
        self.assertEqual(self.play("1x", 2.5).digest, run.digest)

    def test_the_window_and_the_log_say_slow_motion_and_label_the_rate(self):
        self.assertEqual((self.app.slow_mark.get(), self.app.fps_title.get()), ("", "DISPLAY FPS"))
        self.play("0.25x", 1.0)
        self.assertIn("SLOW MOTION 0.25x", self.app.slow_mark.get())
        self.assertEqual(self.app.fps_title.get(), "PLAYBACK FPS (0.25x)")
        self.assertIn("SLOW MOTION 0.25x playback", self.app.status.get())
        self.assertIn("SLOW MOTION PLAYBACK, 0.25x", Path(self.directory.name, "performance_summary.txt").read_text())
        self.app.diagnostics = Path(self.directory.name, "diagnostics.json")
        self.app._write_diagnostics()
        data = json.loads(self.app.diagnostics.read_text())
        self.assertEqual((data["slow_motion"], data["playback_speed"]), (True, 0.25))
        self.play("1x", 1.0)                                        # back at real time: nothing is marked
        self.assertEqual((self.app.slow_mark.get(), self.app.fps_title.get()), ("", "DISPLAY FPS"))
        self.assertNotIn("SLOW MOTION", self.app.status.get())
        self.assertNotIn("SLOW MOTION", Path(self.directory.name, "performance_summary.txt").read_text())

    def test_a_change_during_the_run_marks_it_slow_motion(self):
        self.app.catalog[12] = replace(self.app.catalog[12], duration_s=1.0)
        self.app.load_scenario()
        self.app.start()
        self.app._cancel_timer()
        self.assertEqual(self.app.session.playback_slowest, 1.0)
        self.app.playback.set("0.5x")
        self.app._playback_changed()
        self.assertEqual(self.app.session.playback_slowest, 0.5)
        self.app.playback.set("1x")
        self.app._playback_changed()
        self.assertEqual(self.app.session.playback_slowest, 0.5)    # the slowest pace the run was shown at


class WindowFitTests(unittest.TestCase):
    """TASK-B8: the window fits the screen at 100%, 125% and 150% display scaling, whether or
    not the process is DPI-aware, and what the screen cannot hold scrolls into view.

    tk scaling is pixels per point: 1.333 at 96 dpi (100%, and what a process that is not
    DPI-aware sees at any scaling), 1.667 at 125% and 2.0 at 150%. On a 1920 x 1080 panel a
    DPI-aware process sees a 1080 px screen; one that is not sees 864 at 125% and 720 at 150%.
    This laptop is 1.333 on 864; Shivam's, whose python is DPI-aware, is 1.667 on 1080."""

    def setUp(self):
        self.addCleanup(gc.collect)     # runs last: a mock's hold on a window ends here, on the Tk thread

    def test_window_fits_the_screen_at_100_125_and_150_percent(self):
        for scaling in (1.333, 1.667, 2.0):
            for screen in (1080, 864, 720):
                with self.subTest(scaling=scaling, screen=screen):
                    self.check_fit(scaling, screen)

    def test_body_fits_1080p_at_100_percent_without_scrolling(self):
        root, app = self.open_window(96 / 72, 1080)
        self.assertLessEqual(app.body.winfo_reqheight(), 850)
        # Not the scrollbar: Tk caps a window at the real screen, so on a smaller or scaled
        # display it maps whatever the layout (1920 x 1080 at 125% failed that way).

    def test_populated_scenario_note_does_not_push_third_column_off_screen(self):
        # At 1,650 px the empty labels fit, but their text grows the requested body.
        root, app = self.open_window(96 / 72, 928)  # 928 * 16 / 9 = 1,649 px
        self.assertTrue(app.source_details.cget("text"))
        self.assertEqual(int(app.extra_column.grid_info()["row"]), 8)
        self.assertLessEqual(app.body.winfo_reqwidth() + app.scrollbar.winfo_reqwidth(),
                             928 * 16 // 9)

    def check_fit(self, scaling, screen):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root, app = tk.Tk(), None
        default = root.tk.call("tk", "scaling")
        try:
            root.withdraw()
            root.tk.call("tk", "scaling", scaling)       # before anything is built
            with patch.object(root, "winfo_screenheight", return_value=screen), \
                    patch.object(root, "winfo_screenwidth", return_value=screen * 16 // 9):
                app = BeaconApp(root, autostart=False, outdir=directory.name)
                app.variables["noise_sigma"].set("bad")  # the validation message adds a line
                app.start()
                root.deiconify()
                root.update()
            # the taskbar (48 px) and the title bar (31 px) at 100%, in this window's own pixels
            self.assertLessEqual(root.winfo_height(), screen - round(79 * scaling * 72 / 96))
            self.assertGreaterEqual(root.winfo_width(), 1120)
            for part in root.pack_slaves():              # header, sources and footer in full
                self.assertLessEqual(part.winfo_y() + part.winfo_height(), root.winfo_height())
                if part not in (app.viewport, app.scrollbar):
                    self.assertGreaterEqual(part.winfo_height(), part.winfo_reqheight())
            body, view = app.body, app.viewport
            self.assertGreaterEqual(float(str(view.cget("scrollregion")).split()[3]), body.winfo_reqheight())
            self.assertEqual(bool(app.scrollbar.winfo_ismapped()), body.winfo_reqheight() > view.winfo_height())
            self.assertGreaterEqual(body.winfo_width(), body.winfo_reqwidth())   # nothing cut at the side
            view.yview_moveto(1.0)                       # scrolled down, the body's last row shows
            root.update()
            self.assertLessEqual(body.winfo_rooty() + body.winfo_height(),
                                 view.winfo_rooty() + view.winfo_height())
        finally:
            # Tk keeps the scaling on the display after this root is gone: put it back, or the
            # next root sizes its default fonts from this scaling and builds smaller than it should
            root.tk.call("tk", "scaling", default)
            app.close() if app else root.destroy()

    def open_window(self, scaling, screen):
        """The app mapped at this tk scaling on a screen this tall, built as check_fit builds it."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root, app = tk.Tk(), None
        self.addCleanup(lambda: app.close() if app else root.destroy())
        self.addCleanup(root.tk.call, "tk", "scaling", root.tk.call("tk", "scaling"))   # runs first
        root.withdraw()
        root.tk.call("tk", "scaling", scaling)
        with patch.object(root, "winfo_screenheight", return_value=screen), \
                patch.object(root, "winfo_screenwidth", return_value=screen * 16 // 9):
            app = BeaconApp(root, autostart=False, outdir=directory.name)
        root.deiconify()
        root.update()
        return root, app

    def test_the_live_panel_sits_beside_the_run_configuration_on_1080p_and_under_it_on_a_narrow_screen(self):
        # TASK-B16: at 100% on 1920 x 1080 the panel sits in a third column and adds no height to the
        # window, whatever height the camera column grows to; on a screen too narrow for a third
        # column it goes under the run configuration, and the body scrolls as B8 made it
        root, app = self.open_window(1.333, 1080)
        panel = app.extra_column
        self.assertEqual(int(panel.grid_info()["column"]), 2)
        self.assertLessEqual(root.winfo_reqwidth(), 1920)
        self.assertLessEqual(panel.winfo_x() + panel.winfo_width(), app.body.winfo_width())
        with_panel = root.winfo_reqheight()
        panel.grid_remove()
        root.update_idletasks()
        self.assertEqual(root.winfo_reqheight(), with_panel)
        root, app = self.open_window(1.333, 720)
        self.assertEqual((int(app.extra_column.grid_info()["column"]), int(app.extra_column.grid_info()["row"])), (0, 8))
        self.assertLessEqual(app.extra_column.winfo_x() + app.extra_column.winfo_width(), app.body.winfo_width())

    def test_the_wheel_over_a_closed_picker_scrolls_the_body_and_keeps_its_value(self):
        # TASK-B8b, #66's review: the wheel stepped a picker instead of scrolling, so a picker
        # scrolled under a resting pointer changed the scenario, or chose learned and trained
        root, app = self.open_window(1.333, 720)          # 150% on 1080p, not DPI-aware
        self.assertTrue(app.scrollbar.winfo_ismapped())
        with patch.object(ai_scorer, "trained", lambda: None):   # no 20 s of training if it does choose
            for name, picker in (("scenario", app.picker), ("detector", app.detector_picker)):
                with self.subTest(picker=name):
                    app.viewport.yview_moveto(0)
                    root.update()
                    value = picker.get()
                    picker.event_generate("<MouseWheel>", delta=-120)
                    root.update()
                    self.assertEqual(picker.get(), value)
                    self.assertGreater(app.viewport.yview()[0], 0)
        self.assertIsNone(app.training)

    def test_the_window_can_be_made_shorter_than_it_opens(self):
        # TASK-B8b, #66's CodeRabbit thread: the minimum size was the launch size (asked 490 px,
        # got 640). Now it is the header, sources and footer in full over a body that shows 150
        # points (200 px at 100%) and scrolls the rest; the width is unchanged.
        for scaling in (1.333, 1.667, 2.0):
            with self.subTest(scaling=scaling):
                root, app = self.open_window(scaling, 864)
                width, height = root.winfo_width(), root.winfo_height()
                low_width, low = root.minsize()
                self.assertEqual(low_width, width)
                self.assertLess(low, height)
                root.geometry(f"{width}x{low}")
                root.update()
                self.assertEqual(root.winfo_height(), low)
                for part in root.pack_slaves():
                    self.assertLessEqual(part.winfo_y() + part.winfo_height(), low)
                    if part not in (app.viewport, app.scrollbar):
                        self.assertGreaterEqual(part.winfo_height(), part.winfo_reqheight())
                self.assertGreaterEqual(app.viewport.winfo_height(), root.winfo_pixels("150p"))
                self.assertTrue(app.scrollbar.winfo_ismapped())


class TkThreadTests(unittest.TestCase):
    """Tk belongs to the thread that made it: a Variable, a PhotoImage or the root released on
    another thread raises "main thread is not in main loop", and the last of them aborts Python
    with "Tcl_AsyncDelete: async handler deleted by the wrong thread" (exit code 3). The learned
    scorer trains on a thread of its own, so it may not be handed the app or a bound method of
    it, and a closed window must be freed by reference counting on the Tk thread, not left in a
    reference cycle for whichever thread next runs the garbage collector (a training thread
    allocates enough to be that thread). The 3D view renders in a process (TASK-A40), which
    holds no Tk object at all and must end with the window."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.unraisable, self.freed_on = [], []
        self.addCleanup(setattr, sys, "unraisablehook", sys.unraisablehook)
        sys.unraisablehook = self.unraisable.append
        original = tk.Variable.__del__

        def record(variable):
            self.freed_on.append(threading.current_thread())
            original(variable)

        patcher = patch.object(tk.Variable, "__del__", record)
        patcher.start()
        self.addCleanup(patcher.stop)
        gc.collect()            # a window an earlier test left behind is freed here, on this thread
        if gc.isenabled():
            gc.disable()        # from here on only reference counting frees anything
            self.addCleanup(gc.enable)
            self.addCleanup(gc.collect)     # a failing run's leftovers go here, on this thread

    def open_with_render_running(self, wait_for_render):
        """A window with the 3D view on and a render asked of its process, then closed at once (or
        once the image is back). Only weak references and the process come back, so nothing here
        keeps the window alive."""
        root = tk.Tk()
        root.withdraw()
        app = BeaconApp(root, autostart=False, outdir=self.directory.name)
        app.start()
        app._cancel_timer()
        app._tick()
        app._cancel_timer()
        app._render_latest(force_mission=True)          # asks the render process, starting it
        process = app.mission_worker.process
        self.assertIsNotNone(process, "no render process was started")
        if wait_for_render:
            app._mission_job.join(30)
        app.close()
        return weakref.ref(app), weakref.ref(root), process

    def test_the_render_process_ends_with_the_window_and_does_not_hold_it(self):
        app_ref, root_ref, process = self.open_with_render_running(wait_for_render=False)
        self.addCleanup(process.join, 5)
        self.assertFalse(process.is_alive(), "the 3D render process outlived its window")
        self.assertIsNone(app_ref(), "the render process holds the app")
        self.assertIsNone(root_ref(), "the closed window is waiting for the garbage collector")
        self.assertEqual(self.unraisable, [])
        self.assertEqual(set(self.freed_on), {threading.main_thread()})

    def test_a_closed_window_is_freed_by_reference_counting(self):
        # root.report_callback_exception was a bound method of the app, and the app holds the
        # root: a cycle, so the window outlived close() until some thread collected garbage
        app_ref, root_ref, process = self.open_with_render_running(wait_for_render=True)
        self.assertFalse(process.is_alive())
        self.assertIsNone(app_ref(), "a closed window is left in a reference cycle")
        self.assertIsNone(root_ref())
        self.assertEqual(self.unraisable, [])
        self.assertEqual(set(self.freed_on), {threading.main_thread()})

    def test_the_training_thread_does_not_hold_the_window(self):
        gate = threading.Event()
        entered = threading.Event()

        def blocked_training():
            entered.set()
            gate.wait(10)

        def open_and_close():
            root = tk.Tk()
            root.withdraw()
            app = BeaconApp(root, autostart=False, outdir=self.directory.name)
            app.detector_name.set("learned")
            app._prepare_detector()                     # starts the training thread
            app.close()
            return weakref.ref(app), weakref.ref(root), app.training

        with patch.object(ai_scorer, "trained", blocked_training):
            app_ref, root_ref, thread = open_and_close()
            self.addCleanup(thread.join, 5)
            self.addCleanup(gate.set)
            self.assertTrue(entered.wait(5))
            self.assertTrue(thread.is_alive())
            self.assertIsNone(app_ref(), "the training thread holds the app")
            self.assertIsNone(root_ref())
            gate.set()
            thread.join(5)
            self.assertFalse(thread.is_alive())


if __name__ == "__main__":
    unittest.main()


class MissionProcessTests(unittest.TestCase):
    """TASK-A40: the 3D view renders in a process of its own, so a render never holds the window GIL.
    What comes back must be what the window would have drawn itself, and the process must end with
    the window."""

    PAN, TILT, TRUTH, DPP = 1.5, -0.8, (400.0, 200.0), 4.0 / 640.0

    def setUp(self):
        self.window = MissionViewRenderer(640, 480)
        self.window.reset("Annexure Default", "random")
        self.worker = MissionWorker()
        self.addCleanup(self.worker.close)

    def ask(self, renderer, truth=None, stage="tracking", worker=None):
        result = {}
        job = (worker or self.worker).submit(renderer, self.PAN, self.TILT, truth or self.TRUTH, self.DPP, result, stage)
        job.join(30)
        self.assertFalse(job.is_alive(), "the render process gave no answer in 30 s")
        return result

    def test_the_picture_from_the_process_is_the_one_the_window_would_draw(self):
        local = MissionViewRenderer(640, 480)
        local.reset("Annexure Default", "random")
        for step in range(4):
            if step == 1:
                for renderer in (self.window, local):
                    renderer.set_scene(cam_x=2.0, beacon_type="satellite", marker_color="cyan", grid=False)
                    renderer.orbit(30, -10)
            if step == 3:                       # a new run: the trail starts again on both sides
                for renderer in (self.window, local):
                    renderer.reset("Annexure Default", "random")
            truth = (self.TRUTH[0] - 150.0 * (3 - step), self.TRUTH[1])   # the beacon moves, so the trail has a shape
            answer = self.ask(self.window, truth=truth)
            self.assertNotIn("error", answer)
            expected = local.render(self.PAN, self.TILT, truth, self.DPP, "tracking")
            self.assertEqual(answer["image"].size, expected.size)
            self.assertEqual(answer["image"].tobytes(), expected.tobytes(), f"render {step} differs")

    def test_one_bad_request_is_an_error_answer_and_the_process_carries_on(self):
        answer = self.ask(self.window, truth=(1.0,))
        self.assertIsInstance(answer["error"], RuntimeError)
        self.assertIn("IndexError", str(answer["error"]))
        self.assertIn("image", self.ask(self.window))

    def test_a_process_that_died_answers_with_an_error_instead_of_hanging(self):
        self.assertIn("image", self.ask(self.window))
        self.worker.process.terminate()
        self.worker.process.join(5)
        answer = self.ask(self.window)
        self.assertIsInstance(answer["error"], RuntimeError)

    def test_one_render_at_a_time(self):
        job = self.worker.submit(self.window, self.PAN, self.TILT, self.TRUTH, self.DPP, {})
        with self.assertRaises(RuntimeError):
            self.worker.submit(self.window, self.PAN, self.TILT, self.TRUTH, self.DPP, {})
        job.join(30)

    def test_closing_ends_the_process_and_so_does_losing_the_window(self):
        self.ask(self.window)
        process = self.worker.process
        self.worker.close()
        self.assertFalse(process.is_alive())
        self.worker.close()                      # a second close is harmless
        orphan = MissionWorker()                 # a window that died without closing: its pipe end goes
        self.addCleanup(orphan.close)
        self.assertIn("image", self.ask(self.window, worker=orphan))
        process = orphan.process
        orphan.conn.close()
        process.join(10)
        self.assertFalse(process.is_alive(), "the render process outlived a window that vanished")

    def test_the_render_process_imports_no_tk_so_a_packaged_exe_opens_no_second_window(self):
        # a frozen exe starts its child from the same executable: the child must land in
        # gui.mission_worker.serve, which needs no Tk, and main() must sit behind freeze_support()
        import ast
        import subprocess
        root = Path(__file__).resolve().parent.parent
        code = "import sys, gui.mission_worker; sys.exit(1 if {'tkinter', 'PIL.ImageTk'} & set(sys.modules) else 0)"
        done = subprocess.run([sys.executable, "-c", code], cwd=root)
        self.assertEqual(done.returncode, 0, "gui.mission_worker pulls in Tk")
        tree = ast.parse((root / "gui" / "main.py").read_text(encoding="utf-8"))
        guard = next(node for node in tree.body if isinstance(node, ast.If) and
                     isinstance(node.test, ast.Compare) and getattr(node.test.left, "id", "") == "__name__")
        self.assertEqual(ast.unparse(guard.body[0]), "multiprocessing.freeze_support()")


class TestMissionViewAngle(unittest.TestCase):
    def test_default_angle(self):
        from gui.mission_view import MissionViewRenderer
        import math
        renderer = MissionViewRenderer()
        self.assertAlmostEqual(renderer.az, math.radians(135))
        self.assertAlmostEqual(renderer.el, math.radians(30))
        renderer.reset("Annexure Default")
        self.assertAlmostEqual(renderer.az, math.radians(135))
        self.assertAlmostEqual(renderer.el, math.radians(30))
