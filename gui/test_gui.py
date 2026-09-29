"""Real Tk lifecycle tests; run on a desktop: python -m unittest gui.test_gui."""

from dataclasses import replace
import gc
import json
import math
from pathlib import Path
import sys
import tempfile
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import patch
import weakref

import numpy as np
from PIL import Image

from core import ai_scorer, fsoc_spike as fs
from gui.main import BeaconApp
from gui.session import Settings, default_values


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
            if getattr(self.app, "_mission_thread", None) and self.app._mission_thread.is_alive():
                self.app._mission_thread.join(0.5)
            self.app._render_latest(force_mission=True)

        self.assertEqual(self.app.phase, "complete")

        if getattr(self.app, "_mission_thread", None) and self.app._mission_thread.is_alive():
            self.app._mission_thread.join()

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

        self.app.mission_renderer.render = failing_render
        self.app.start()
        for _ in range(6):
            self.advance(1)
            if getattr(self.app, "_mission_thread", None) and self.app._mission_thread.is_alive():
                self.app._mission_thread.join(0.5)
            self.app._render_latest(force_mission=True)
            self.app.root.update()

        while self.app.phase != "complete":
            self.advance(1)
            self.app.root.update()

        if getattr(self.app, "_mission_thread", None) and self.app._mission_thread.is_alive():
            self.app._mission_thread.join()
        self.app.root.update()

        self.assertEqual(self.app.phase, "complete")
        self.assertIsNone(getattr(self.app, "mission_renderer", None))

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
    with "Tcl_AsyncDelete: async handler deleted by the wrong thread" (exit code 3). The 3D view
    renders and the learned scorer trains on threads of their own, so neither may be handed the
    app or a bound method of it, and a closed window must be freed by reference counting on the
    Tk thread, not left in a reference cycle for whichever thread next runs the garbage
    collector (a render thread allocates enough to be that thread)."""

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

    def open_with_render_running(self, gate):
        """A window with the 3D view on, its render thread busy inside render() until `gate` is
        set, then closed. Only weak references and the thread come back, so nothing here keeps
        the window alive."""
        root = tk.Tk()
        root.withdraw()
        app = BeaconApp(root, autostart=False, outdir=self.directory.name)
        entered = threading.Event()

        def render(*args):
            entered.set()
            gate.wait(10)
            return Image.new("RGB", (fs.W, fs.H))

        app.mission_renderer.render = render
        app.start()
        app._cancel_timer()
        app._tick()
        app._cancel_timer()
        app._render_latest(force_mission=True)          # starts the render thread
        self.assertTrue(entered.wait(5), "the render thread never reached render()")
        app.close()
        return weakref.ref(app), weakref.ref(root), app._mission_thread

    def test_the_render_thread_does_not_hold_the_window(self):
        gate = threading.Event()
        app_ref, root_ref, thread = self.open_with_render_running(gate)
        self.addCleanup(thread.join, 5)
        self.addCleanup(gate.set)                       # runs first: let the render finish
        # still inside render(), so still holding everything it was given: if that included the
        # app, the thread would be the last to let go of it and would free every Tk object
        self.assertTrue(thread.is_alive())
        self.assertIsNone(app_ref(), "the render thread holds the app")
        self.assertIsNone(root_ref(), "the closed window is waiting for the garbage collector")
        gate.set()
        thread.join(5)
        gc.collect()
        self.assertFalse(thread.is_alive())
        self.assertEqual(self.unraisable, [])
        self.assertEqual(set(self.freed_on), {threading.main_thread()})

    def test_a_closed_window_is_freed_by_reference_counting(self):
        # root.report_callback_exception was a bound method of the app, and the app holds the
        # root: a cycle, so the window outlived close() until some thread collected garbage
        gate = threading.Event()
        gate.set()
        app_ref, root_ref, thread = self.open_with_render_running(gate)
        thread.join(5)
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
