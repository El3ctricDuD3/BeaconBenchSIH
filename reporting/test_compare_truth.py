"""Unit tests for the Benchmark Performance-2 truth comparison."""

import csv
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from reporting.compare_truth import CompareError, compare, main


class CompareTruthTests(unittest.TestCase):
    """Cover metrics, pairing, validation, coordinate conversion, and missing truth."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="compare-truth-test-")
        self.folder = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def _frames(self, count=2):
        """Write a small detector and track CSV for a test."""
        path = self.folder / "frames.csv"
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["frame", "time_s", "centroid_x_px", "centroid_y_px",
                             "track_x_px", "track_y_px"])
            for i in range(count):
                writer.writerow([i, i / 30, 10.3, 20.4, 10.3, 20.4])
        return path

    def _frames_at_fps(self, fps, count=4):
        """Write frame times at a chosen rate with matching coordinates."""
        path = self.folder / f"frames-{fps}.csv"
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["frame", "time_s", "centroid_x_px", "centroid_y_px",
                             "track_x_px", "track_y_px"])
            for i in range(count):
                writer.writerow([i, i / fps, i, i, i, i])
        return path

    def _truth(self, rows, header=("frame", "x", "y"), name="truth.csv"):
        """Write header and rows to a truth CSV."""
        path = self.folder / name
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)
        return path

    def test_offset_has_half_pixel_rmse(self):
        """A 0.3 by 0.4 offset has radial RMSE 0.5 px."""
        report = compare(self._frames(), self._truth([[0, 10, 20], [1, 10, 20]]),
                         outdir=self.folder / "out")
        self.assertEqual(round(report["centroid"]["radial_error_px"]["rmse"], 6), 0.5)
        self.assertEqual(round(report["centroid"]["radial_error_px"]["mean"], 6), 0.5)
        self.assertEqual(round(report["centroid"]["radial_error_px"]["max"], 6), 0.5)

    def test_frame_and_time_pairing_agree(self):
        """Truth CSVs keyed by frame and seconds produce the same metrics."""
        frames = self._frames()
        by_frame = self._truth([[0, 10, 20], [1, 10, 20]])
        by_time = self._truth([[0, 10, 20], [1 / 30, 10, 20]],
                              ("time_s", "x", "y"), "truth-time.csv")
        first = compare(frames, by_frame, outdir=self.folder / "a")
        second = compare(frames, by_time, outdir=self.folder / "b")
        self.assertEqual(first["centroid"], second["centroid"])

    def test_unknown_truth_header_exits_two_and_names_header(self):
        """Unknown truth columns fail with their header in the message."""
        output = StringIO()
        with redirect_stderr(output):
            code = main(["--frames", str(self._frames()), "--truth",
                         str(self._truth([[1, 2]], ("foo", "bar", "baz")))])
        self.assertEqual(code, 2)
        self.assertIn("foo", output.getvalue())

    def test_nan_truth_is_rejected(self):
        """Non-finite truth coordinates fail validation."""
        with self.assertRaisesRegex(CompareError, "row 2.*finite"):
            compare(self._frames(), self._truth([[0, "nan", 2]]), outdir=self.folder / "out")

    def test_center_origin_uses_frame_dimensions(self):
        """A center-origin truth point converts to the full-frame center."""
        frames = self.folder / "center.csv"
        with frames.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["frame", "centroid_x_px", "centroid_y_px", "track_x_px", "track_y_px"])
            writer.writerow([0, 1000, 1000, 1000, 1000])
        report = compare(frames, self._truth([[0, 0, 0]]), outdir=self.folder / "center-out",
                         truth_origin="center", width=2000, height=2000)
        self.assertEqual(report["centroid"]["radial_error_px"]["max"], 0.0)

    def test_frames_missing_from_truth_are_counted(self):
        """Unpaired frames are counted and excluded from error metrics."""
        report = compare(self._frames(3), self._truth([[0, 10, 20]]),
                         outdir=self.folder / "out")
        self.assertEqual(report["counts"]["frames_without_truth"], 2)
        self.assertEqual(report["counts"]["frames_matched"], 1)
        self.assertEqual(report["centroid"]["n"], 1)

    def test_json_null_truth_excludes_pair_and_counts_detection(self):
        """A null truth frame excludes errors and records centroid and track false reports."""
        truth = self.folder / "truth.json"
        truth.write_text(json.dumps([[10, 20], None]), encoding="utf-8")
        report = compare(self._frames(), truth, outdir=self.folder / "out")
        self.assertEqual(report["centroid"]["n"], 1)
        self.assertEqual(report["track"]["n"], 1)
        self.assertEqual(report["counts"]["frames_absent"], 1)
        self.assertEqual(report["counts"]["detections_on_absent_frames"], 1)
        self.assertEqual(report["counts"]["track_reported_on_absent_frames"], 1)

    def test_empty_csv_coordinates_and_visible_zero_mark_absence(self):
        """An empty x/y pair and visible=0 both represent absent truth."""
        frames = self._frames()
        empty = self._truth([[0, 10, 20], [1, "", ""]], name="empty.csv")
        hidden = self._truth([[0, 10, 20, 1], [1, "ignored", "ignored", 0]],
                             ("frame", "x", "y", "visible"), "visible.csv")
        first = compare(frames, empty, outdir=self.folder / "empty-out")
        second = compare(frames, hidden, outdir=self.folder / "hidden-out")
        for report in (first, second):
            self.assertEqual(report["centroid"]["n"], 1)
            self.assertEqual(report["counts"]["frames_absent"], 1)
            self.assertEqual(report["counts"]["detections_on_absent_frames"], 1)
        self.assertEqual(first["centroid"], second["centroid"])

    def test_one_empty_truth_coordinate_exits_two_and_names_row(self):
        """Truth CSV rejects a row with only one coordinate and identifies its row."""
        output = StringIO()
        with redirect_stderr(output):
            code = main(["--frames", str(self._frames()), "--truth",
                         str(self._truth([[0, "", 20]]))])
        self.assertEqual(code, 2)
        self.assertIn("truth row 2", output.getvalue())

    def test_absent_window_excludes_exact_half_open_time_range(self):
        """Window boundaries use frame/fps and include start but exclude end."""
        frames = self._frames(4)
        truth = self._truth([[i, 10, 20] for i in range(4)])
        report = compare(frames, truth, outdir=self.folder / "window-out",
                         absent_windows=[(1 / 30, 3 / 30)])
        self.assertEqual(report["centroid"]["n"], 2)
        self.assertEqual(report["counts"]["frames_absent"], 2)
        self.assertEqual(report["counts"]["detections_on_absent_frames"], 2)

    def test_fps_argument_maps_time_truth_and_absent_window(self):
        """The explicit video rate maps truth keys and windows to the right frames."""
        frames = self._frames_at_fps(25)
        truth = self._truth([[i / 25, i, i] for i in range(4)],
                            ("time_s", "x", "y"), "truth-time-25.csv")
        code = main(["--frames", str(frames), "--truth", str(truth), "--fps", "25",
                     "--absent-window", "0.04", "0.08", "--outdir",
                     str(self.folder / "fps-arg-out")])
        self.assertEqual(code, 0)
        report = json.loads((self.folder / "fps-arg-out" / "compare_truth.json").read_text())
        self.assertEqual(report["frame_rate_source"], "--fps")
        self.assertEqual(report["counts"]["frames_absent"], 1)
        self.assertEqual(report["counts"]["detections_on_absent_frames"], 1)
        self.assertEqual(report["centroid"]["n"], 3)

    def test_frames_csv_rate_maps_times_and_ignores_processing_throughput(self):
        """The CSV's 25 fps rate wins over a logged processing throughput."""
        frames = self._frames_at_fps(25)
        truth = self._truth([[i / 25, i, i] for i in range(4)],
                            ("time_s", "x", "y"), "truth-time-inferred.csv")
        log = self.folder / "performance.json"
        log.write_text(json.dumps({"runs": [{"frames_per_second": 123.4}]}), encoding="utf-8")
        code = main(["--frames", str(frames), "--truth", str(truth), "--log", str(log),
                     "--absent-window", "0.04", "0.08", "--outdir",
                     str(self.folder / "fps-csv-out")])
        self.assertEqual(code, 0)
        report = json.loads((self.folder / "fps-csv-out" / "compare_truth.json").read_text())
        self.assertEqual(report["frame_rate_source"], "frames CSV")
        self.assertEqual(report["counts"]["frames_absent"], 1)
        self.assertEqual(report["centroid"]["n"], 3)
        self.assertEqual(report["timing"]["frames_per_second"], 123.4)

    def test_assumed_rate_warns_and_is_written_to_both_reports(self):
        """The fallback announces and records its assumed frame rate."""
        frames = self.folder / "frames-no-time.csv"
        with frames.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["frame", "centroid_x_px", "centroid_y_px", "track_x_px", "track_y_px"])
            writer.writerow([0, 10, 20, 10, 20])
        truth = self._truth([[0, 10, 20]])
        error_output = StringIO()
        with redirect_stderr(error_output):
            code = main(["--frames", str(frames), "--truth", str(truth), "--outdir",
                         str(self.folder / "fps-default-out")])
        self.assertEqual(code, 0)
        self.assertIn("frame rate assumed 30 fps; pass --fps to set it", error_output.getvalue())
        report = json.loads((self.folder / "fps-default-out" / "compare_truth.json").read_text())
        summary = (self.folder / "fps-default-out" / "compare_truth.txt").read_text()
        self.assertEqual(report["frame_rate_source"], "assumed 30")
        self.assertIn("Frame rate source: assumed 30", summary)

    def test_frames_csv_rate_spread_names_both_rows(self):
        """Inconsistent frame and time columns identify the rows that disagree."""
        frames = self._frames_at_fps(25)
        content = frames.read_text(encoding="utf-8").replace("3,0.12,3,3,3,3", "3,0.1,3,3,3,3")
        frames.write_text(content, encoding="utf-8")
        truth = self._truth([[0, 0, 0]])
        output = StringIO()
        with redirect_stderr(output):
            code = main(["--frames", str(frames), "--truth", str(truth)])
        self.assertEqual(code, 2)
        self.assertIn("rows 3 and 5", output.getvalue())

    def test_invalid_fps_exits_two(self):
        """Explicit non-positive rates fail with status two."""
        output = StringIO()
        with redirect_stderr(output):
            code = main(["--frames", str(self._frames()), "--truth",
                         str(self._truth([[0, 10, 20]])), "--fps", "0"])
        self.assertEqual(code, 2)
        self.assertIn("--fps must be greater than 0", output.getvalue())

    def test_self_test_prints_pass(self):
        """The command-line self-test remains green and prints its documented marker."""
        output = StringIO()
        with redirect_stdout(output):
            code = main(["--self-test"])
        self.assertEqual(code, 0)
        self.assertIn("self-test: PASS", output.getvalue())


if __name__ == "__main__":
    unittest.main()
