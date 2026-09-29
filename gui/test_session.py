"""Integration checks: GUI orchestration must produce core's exact measurements."""

from dataclasses import replace
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from core import fsoc_spike as fs
from gui.session import ConfiguredSource, FIELDS, Session, Settings, default_values, export_session

# Not compared between the loops: fps moves with machine load, and errs_px is core's raw
# per-frame error array (TASK-A27), which Session does not report; its mean, p95 and max are.
UNCOMPARED = {"fps", "errs_px"}
from reporting.performance_log import scenarios


def complete(settings, source=None):
    session = Session(settings, source)
    while not session.done:
        session.step()
    return session


class SessionTests(unittest.TestCase):
    def test_live_atmosphere_overrides_change_the_next_frame_and_are_logged(self):
        sc = replace(scenarios()[0], duration_s=0.1, noise_sigma=0.0, induce_loss_at_s=-1)
        baseline = Session(Settings(sc))
        changed = Session(Settings(sc))
        base_frame = baseline.step()["image"]
        changed.set_live("contrast_gain", 0.50)
        changed.set_live("brightness_offset", 10.0)
        actual = changed.step()["image"]
        expected = np.clip(base_frame.astype(np.float32) * 0.50 + 10.0, 0, 255).astype(np.uint8)
        np.testing.assert_array_equal(actual, expected)
        self.assertEqual([row["time_s"] for row in changed.live_changes], [0.0, 0.0])
        self.assertEqual([row["control"] for row in changed.live_changes],
                         ["contrast_gain", "brightness_offset"])
        while not changed.done:
            changed.step()
        with tempfile.TemporaryDirectory() as directory:
            jp, sp = export_session(changed, directory)
            logged = json.loads(jp.read_text())["runs"][0]
            self.assertEqual(logged["atmosphere"]["contrast_gain"], 0.50)
            self.assertEqual(logged["atmosphere"]["contrast_gain_source"], "user-defined")
            self.assertIn("brightness offset        10 (user-defined)", sp.read_text())
            self.assertEqual(logged["live_changes"], changed.live_changes)

    def test_changing_live_atmosphere_resets_both_overrides_to_its_preset(self):
        sc = replace(scenarios()[0], duration_s=0.1, noise_sigma=0.0, induce_loss_at_s=-1)
        session = Session(Settings(sc))
        session.set_live("contrast_gain", 0.50)
        session.set_live("brightness_offset", 10.0)
        session.set_live("atmosphere", "haze")
        self.assertIsNone(session.source.sc.contrast_gain)
        self.assertIsNone(session.source.sc.brightness_offset)
        self.assertEqual(session.live["contrast_gain"], fs.ATMOSPHERE["haze"][0])
        self.assertEqual(session.live["brightness_offset"], fs.ATMOSPHERE["haze"][1])
        while not session.done:
            session.step()
        with tempfile.TemporaryDirectory() as directory:
            jp, _ = export_session(session, directory)
            atmosphere = json.loads(jp.read_text())["runs"][0]["atmosphere"]
        self.assertEqual(atmosphere["preset"], "haze")
        self.assertEqual(atmosphere["contrast_gain_source"], "preset")
        self.assertEqual(atmosphere["brightness_offset_source"], "preset")

    def test_boresight_offset_list(self):
        scenario = replace(scenarios()[0], duration_s=0.2, noise_sigma=0)
        source = fs.ArrayFrameSource([np.zeros((fs.H, fs.W), dtype=np.uint8)] * 6, [(320, 240), (330, 240), None, (320, 250), (320, 240), (320, 240)])
        truths = [(320, 240), (330, 240), None, (320, 250), (320, 240), (320, 240)]
        blank = [np.zeros((fs.H, fs.W), dtype=np.uint8)] * 6
        session = Session(Settings(scenario), fs.ArrayFrameSource(blank, truths))
        while not session.done:     # blank frames never lock, so nothing counts before a lock
            session.step()
        self.assertEqual(session.boresight_offsets, [])
        session = Session(Settings(scenario), source)
        session.acquisition = 0.0   # as if locked on the first frame: every visible frame counts
        while not session.done:
            session.step()
        self.assertEqual(len(session.boresight_offsets), 5)
        self.assertEqual(session.boresight_offsets[0], 0)
        self.assertEqual(session.boresight_offsets[1], 10)
        self.assertEqual(session.boresight_offsets[2], 10) # 4th truth
        
    def test_chart_history_stays_bounded_and_remembers_evicted_state(self):
        session = Session(Settings(replace(scenarios()[0], duration_s=0.1)))
        for i in range(400):
            session._record({"time": i / 30, "error": float(i),
                             "lock": "lost" if i == 98 else "locked"})
        self.assertLessEqual(len(session.chart_samples), 302)
        self.assertEqual(session.chart_samples[0][0], 99 / 30)
        self.assertEqual(session.chart_previous_state, "lost")
        self.assertEqual(session.chart_samples[-1][0], 399 / 30)

    def test_default_adapter_is_exactly_core_for_each_scenario(self):
        for scenario in scenarios():
            with self.subTest(scenario=scenario.name):
                # A short forced dropout covers acquisition, coasting, loss and recovery.
                scenario = replace(scenario, duration_s=1.6, induce_loss_at_s=0.65)
                expected = fs.run(scenario)
                actual = complete(Settings(scenario)).result()
                for key in expected.keys() - UNCOMPARED:
                    self.assertEqual(expected[key], actual[key], key)

    def test_simulator_builds_the_tracker_run_builds(self):
        # the 1.6 s parity run above is too short for A30's reversal restart to arm (20 accepted
        # detections, a fast reversal), so check the construction itself
        for scenario in scenarios():
            with self.subTest(scenario=scenario.name):
                session = Session(Settings(scenario))
                self.assertIs(type(session.tracker), type(fs.make_tracker(scenario, session.dt)))

    def test_overlay_position_matches_displayed_frame_before_camera_moves(self):
        session = Session(Settings(scenarios()[0]))
        while session.index < 6:
            frame = session.step()
        px, py = frame["position"]
        self.assertAlmostEqual(frame["error"], math.hypot(px - frame["truth"][0], py - frame["truth"][1]))
        self.assertNotEqual(frame["position"], session.tracker.pos)

    def test_external_source_remains_open_loop(self):
        scenario = replace(scenarios()[0], duration_s=0.2)
        generator = fs.SceneFrameSource(scenario)
        frames, truths = [], []
        for i in range(6):
            frames.append(generator.frame(i * fs.DT, 0, 0))
            truths.append(generator.truth(i * fs.DT))
        expected = fs.run(scenario, fs.ArrayFrameSource(frames, truths))
        actual = complete(Settings(scenario), fs.ArrayFrameSource(frames, truths))
        self.assertEqual(actual.pan, 0)
        self.assertEqual(actual.tilt, 0)
        for key in expected.keys() - UNCOMPARED:
            self.assertEqual(expected[key], actual.result()[key])

    def test_no_lock_is_null_in_report_and_partial_runs_cannot_export(self):
        scenario = replace(scenarios()[0], duration_s=0.2, noise_sigma=0)
        source = fs.ArrayFrameSource([np.zeros((fs.H, fs.W), dtype=np.uint8)] * 6)
        session = Session(Settings(scenario), source)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                export_session(session, directory)
            while not session.done:
                session.step()
            jp, _ = export_session(session, directory)
            run = json.loads(jp.read_text())["runs"][0]
            self.assertIsNone(run["mean_tracking_error_px"])
            self.assertIsNone(run["acquisition_time_s"])
            self.assertEqual(run["target_loss_pct"], 100)
            self.assertEqual(run["verdict"], "FAIL")

    def test_invalid_parameters_are_rejected(self):
        sc = scenarios()[0]
        for key, (_, _, low, high) in FIELDS.items():
            for value in ("", "abc", "nan", "inf", "-inf", str(low - 1), str(high + 1)):
                with self.subTest(key=key, value=value):
                    values = default_values(sc)
                    values[key] = value
                    with self.assertRaises(ValueError):
                        Settings.parse(sc, values)

    def test_all_presets_round_trip_and_custom_parameters_are_named(self):
        for sc in scenarios():
            self.assertEqual(Settings.parse(sc, default_values(sc)), Settings(sc))
        values = default_values(scenarios()[0])
        values["speed"] = "2"
        self.assertIn("custom: speed=2", Settings.parse(scenarios()[0], values).scenario.name)

    def test_custom_fov_projection_and_control_use_consistent_scale(self):
        sc = replace(scenarios()[0], duration_s=1.0)
        original = (fs.DEG_PER_PX, fs.FOV_X_DEG, fs.URAD_PER_PX, fs.MAX_SLEW_DEG_S)
        normal = ConfiguredSource(Settings(sc))
        wide = ConfiguredSource(Settings(sc, fov_x=8.0))
        normal.frame(0, 0, 0)
        wide.frame(0, 0, 0)
        self.assertEqual(wide.truth(0)[0] - fs.W / 2, (normal.truth(0)[0] - fs.W / 2) / 2)
        session = Session(Settings(sc, fov_x=8.0, slew=10.0))
        while not session.done:
            pan, tilt = session.pan, session.tilt
            session.step()
            self.assertLessEqual(math.hypot(session.pan - pan, session.tilt - tilt), 10 * fs.DT + 1e-12)
        self.assertLess(session.result()["err_mean_px"], 1.0)
        self.assertEqual(original, (fs.DEG_PER_PX, fs.FOV_X_DEG, fs.URAD_PER_PX, fs.MAX_SLEW_DEG_S))
        with tempfile.TemporaryDirectory() as directory:
            jp, sp = export_session(session, directory)
            log = json.loads(jp.read_text())
            self.assertEqual(log["geometry"]["fov_deg"], [8.0, 6.0])
            self.assertEqual(log["geometry"]["slew_cap_deg_s"], 10.0)
            expected = session.result()["err_mean_px"] * math.radians(8 / 640) * 1000
            self.assertAlmostEqual(log["runs"][0]["mean_tracking_error_mrad"], expected)
            self.assertIn("mrad", sp.read_text())

    def test_target_speed_affects_every_motion_and_preserves_seed(self):
        for motion in ("circular", "straight", "figure8", "random"):
            with self.subTest(motion=motion):
                sc = replace(scenarios()[0], motion=motion)
                source = ConfiguredSource(Settings(sc, speed=2))
                repeat = ConfiguredSource(Settings(sc, speed=2))
                normal = ConfiguredSource(Settings(sc))
                for i in range(5):
                    image = source.frame(i * fs.DT, 0, 0)
                    np.testing.assert_array_equal(image, repeat.frame(i * fs.DT, 0, 0))
                    normal.frame(i * fs.DT, 0, 0)
                self.assertNotEqual(source.truth(4 * fs.DT), normal.truth(4 * fs.DT))
                self.assertEqual(source.sc.induce_loss_at_s, 10)

    def test_annexure_default_searches_and_the_three_loops_agree(self):
        # TASK-A14: one core search component, called by run(), trace() and this Session. Seed 0
        # starts 4.14 deg from the centre in elevation, outside the 4 x 3 deg field, so all three
        # really search, and they must agree on every reported value to 6 decimals.
        from reporting.performance_log import trace
        sc = fs.annexure_default()
        az, el = fs.SceneFrameSource(sc).start_deg
        self.assertTrue(abs(az) > 2.0 or abs(el) > 1.5, "the start must be outside the 4 x 3 field")
        want, logged = fs.run(sc), trace(sc)
        session = Session(Settings(sc))
        stages = []
        while not session.done:
            stages.append(session.step()["stage"])
        got = session.result()
        # TASK-A24: the two visible-frame measures are among the values compared, and on this
        # run both are measured: the search ends before the blackout, which the lock then meets
        for key in ("loss_visible_pct", "reacq_from_reappearance_s"):
            self.assertIsNotNone(want[key], key)
            self.assertIn(key, logged)
            self.assertIn(key, got)
        for key in want.keys() - UNCOMPARED:
            for loop, value in (("trace", logged[key]), ("Session", got[key])):
                with self.subTest(key=key, loop=loop):
                    if want[key] is None:
                        self.assertIsNone(value)
                    else:
                        self.assertAlmostEqual(want[key], value, places=6)
        self.assertEqual([row.get("stage") for row in logged["rows"]], stages)
        order = [s for i, s in enumerate(stages) if i == 0 or stages[i - 1] != s]
        self.assertEqual(order[0], "search")
        self.assertEqual(order[-2:], ["confirm", "tracking"])
        self.assertEqual(logged["scene"]["initial_target_px"], list(fs.initial_target_px(sc)))

    def test_the_search_never_moves_the_camera_faster_than_the_slew_cap(self):
        # The study re-points the camera in one frame at handover; the application slews it at
        # the cap. The check is shown able to fail: in the study's setting it catches the jump.
        for study in (False, True):
            with self.subTest(study=study), patch.object(fs.Acquisition, "STUDY", study):
                session = Session(Settings(fs.annexure_default()))
                fastest = 0.0
                while session.index < 90:
                    pan, tilt = session.pan, session.tilt
                    session.step()
                    fastest = max(fastest, math.hypot(session.pan - pan, session.tilt - tilt))
                cap = fs.MAX_SLEW_DEG_S * fs.DT + 1e-12
                (self.assertGreater if study else self.assertLessEqual)(fastest, cap)

    def test_a_scenario_that_searches_keeps_the_default_tracking_field(self):
        sc = fs.annexure_default()
        values = default_values(sc)
        self.assertEqual(Settings.parse(sc, values), Settings(sc))
        values["fov_x"] = "8"
        with self.assertRaisesRegex(ValueError, "Horizontal FOV"):
            Settings.parse(sc, values)

    def test_write_failure_is_not_silently_ignored(self):
        session = complete(Settings(replace(scenarios()[0], duration_s=0.1)))
        with patch("gui.session.reporting.write_performance_log", side_effect=PermissionError("read only")):
            with self.assertRaises(PermissionError):
                export_session(session)


if __name__ == "__main__":
    unittest.main()
