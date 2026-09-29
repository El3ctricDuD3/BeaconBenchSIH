"""Real MP4 decoding and Tk integration, including C8's truth-free CSV contract."""

import csv
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
import gc
from unittest.mock import patch

from core import fsoc_spike as fs
from core.video_io import VideoFrameSource, decoder_available
from gui.main import BeaconApp
from gui.make_test_video import make_video
from gui.session import Session, Settings, export_session


@unittest.skipUnless(decoder_available(), "optional PyAV decoder is not installed")
class VideoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.path = make_video(Path(cls.directory.name) / "wide.mp4", frames=12,
                              fps=25, width=1280, height=720)

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def tearDown(self):
        gc.collect()        # a mock's hold on a window ends here, on the Tk thread

    def test_native_rate_geometry_truth_free_export_and_core_parity(self):
        source = VideoFrameSource(self.path)
        session = Session(Settings(fs.Scenario("irrelevant simulator")), source)
        try:
            self.assertEqual(session.total_frames, 12)
            self.assertEqual(session.tracker.dt, 1 / 25)
            while not session.done:
                snapshot = session.step()
                self.assertEqual(snapshot["image"].shape, (720, 1280))
                self.assertIsNone(snapshot["truth"])
                self.assertIsNone(snapshot["error"])
            self.assertEqual((session.pan, session.tilt), (0, 0))
            self.assertEqual(session.errors, [])
            self.assertGreater(session.last["detection"][0], 640)
            with VideoFrameSource(self.path) as reference:
                expected = fs.run(fs.Scenario("reference"), reference)
            for key in ("frames", "acq_s", "reacq_s", "loss_pct", "sat_pct",
                        "loss_visible_pct", "reacq_from_reappearance_s"):
                self.assertEqual(session.result()[key], expected[key], key)
            # TASK-A24: a supplied recording cannot say when the beacon is visible, so null
            self.assertIsNone(session.result()["loss_visible_pct"])
            self.assertIsNone(session.result()["reacq_from_reappearance_s"])
            with tempfile.TemporaryDirectory() as directory:
                (path,) = export_session(session, directory)
                with path.open(newline="") as file:
                    reader = csv.DictReader(file)
                    rows = list(reader)
                    self.assertFalse(any("truth" in name or "error" in name for name in reader.fieldnames))
                self.assertEqual(len(rows), 12)
                self.assertAlmostEqual(float(rows[-1]["time_s"]), 11 / 25)
                self.assertGreater(float(rows[-1]["centroid_x_px"]), 640)
                self.assertGreater(float(rows[-1]["snr"]), 0)
                for row in rows:
                    for column, value in row.items():
                        if value:
                            with self.subTest(frame=row["frame"], column=column):
                                float(value)
                    if row["locked"] == "0":
                        self.assertEqual(row["track_x_px"], "")
                        self.assertEqual(row["track_y_px"], "")
        finally:
            session.close()

    def test_fractional_rate_preserved(self):
        path = make_video(Path(self.directory.name) / "fractional.mp4", frames=3, fps=30000 / 1001)
        with VideoFrameSource(path) as source:
            session = Session(Settings(fs.Scenario("fractional")), source)
            while not session.done:
                session.step()
            self.assertAlmostEqual(session.last["time"], 2 * 1001 / 30000)

    def test_file_dialog_playback_export_reset_and_letterbox(self):
        root = tk.Tk()
        root.withdraw()
        with tempfile.TemporaryDirectory() as directory:
            app = BeaconApp(root, autostart=False, outdir=directory)
            try:
                with patch("gui.main.filedialog.askopenfilename", return_value=str(self.path)):
                    app.open_button.invoke()
                self.assertEqual(app.video_path, self.path)
                self.assertTrue(all(str(entry["state"]) == "disabled" for entry in app.entries))
                self.assertIn("no ground truth", app.truth_notice["text"])
                app.variables["noise_sigma"].set("bad")  # disabled simulator inputs are ignored
                app.start()
                source = app.session.source
                for _ in range(12):
                    app._cancel_timer()
                    app._tick()
                self.assertEqual(app.phase, "complete")
                # the tile shows the displayed frame's time, not the next frame's
                self.assertEqual(app.metrics["time"].get(), f"{app.session.last['time']:.2f} s")
                self.assertEqual(app.metrics["current"].get(), "Unavailable")
                self.assertNotEqual(app.metrics["snr"].get(), "—")
                self.assertEqual(app.canvas.itemcget(app.truth_item, "state"), "hidden")
                self.assertEqual(app.canvas.coords(app.image_item), [0, 60])
                point = app.session.last["detection"]
                box = app.canvas.coords(app.detection_item)
                self.assertAlmostEqual((box[0] + box[2]) / 2, point[0] / 2)
                self.assertAlmostEqual((box[1] + box[3]) / 2, 60 + point[1] / 2)
                destination = Path(directory) / "chosen.csv"
                with patch("gui.main.filedialog.asksaveasfilename", return_value=str(destination)):
                    app.export_button.invoke()
                self.assertEqual(destination.read_bytes(), app.paths[0].read_bytes())
                app.reset()
                app.start()
                self.assertIsNot(app.session.source, source)
                app._cancel_timer()
                app._tick()
                self.assertEqual(app.session.last["time"], 0)
                app.pause()
                self.assertIn("Paused at 0.00 s", app.status.get())
                with patch.object(app.session.source, "close", wraps=app.session.source.close) as close:
                    app.use_simulator()
                    close.assert_called_once()
                self.assertTrue(all(str(entry["state"]) == "normal" for entry in app.entries))
            finally:
                app.close()



class NoDecoderTests(unittest.TestCase):
    """Runs with or without PyAV: it covers the machine that lacks the decoder."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def tearDown(self):
        gc.collect()        # a mock's hold on a window ends here, on the Tk thread

    def test_bad_video_preserves_selection_and_missing_decoder_disables_open(self):
        root = tk.Tk()
        root.withdraw()
        with patch("gui.main.decoder_available", return_value=False):
            app = BeaconApp(root, autostart=False)
        try:
            self.assertEqual(str(app.open_button["state"]), "disabled")
            self.assertIn("decoder unavailable", app.message.get())
            self.assertFalse(app.open_video(Path(self.directory.name) / "missing.mp4"))
            self.assertIsNone(app.video_path)
            self.assertIsNone(app.session)
        finally:
            app.close()
