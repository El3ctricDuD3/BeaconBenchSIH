import math
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from gui.mission_view import (VIEW_PRESETS, MissionViewRenderer, calculate_pass_geometry, display_radius,
                              project, pt_from_spherical)


class TestMissionViewFraming(unittest.TestCase):
    def test_mission_view_frames_the_pass(self):
        renderer = MissionViewRenderer(1280, 720)
        renderer.reset("Mission A27")
        points = np.array([
            pt_from_spherical(10.0, rec["az"], rec["el"])
            for rec in renderer.pass_records
        ])

        eye, view, projection = renderer.get_view_proj()
        projected = project(points, view, projection, 1280, 720)
        inside = (
            (projected[:, 0] >= 0)
            & (projected[:, 0] <= 1280)
            & (projected[:, 1] >= 0)
            & (projected[:, 1] <= 720)
            & (projected[:, 2] >= -1)
            & (projected[:, 2] <= 1)
        )
        self.assertTrue(np.all(inside), f"{np.count_nonzero(~inside)} of {len(points)} pass points outside the frame")

        camera_mount = project(
            np.array([[0.0, 0.3, 0.0]]), view, projection, 1280, 720
        )[0]
        self.assertTrue(
            0 <= camera_mount[0] <= 1280
            and 0 <= camera_mount[1] <= 720
            and -1 <= camera_mount[2] <= 1
        )

    def test_normal_view_unchanged(self):
        renderer = MissionViewRenderer()
        renderer.reset("baseline clear circular")
        self.assertAlmostEqual(renderer.az, math.radians(135))
        self.assertAlmostEqual(renderer.el, math.radians(30))
        self.assertEqual(renderer.dist, 22.0)

    def test_mission_label(self):
        renderer = MissionViewRenderer(640, 480)
        renderer.reset("Mission A27")
        mid = renderer.pass_records[len(renderer.pass_records) // 2]
        image = renderer.render(
            mid["az"], mid["el"], (320, 240), 12.5 / 640.0
        )
        self.assertIsInstance(image, Image.Image)
        self.assertEqual(image.size, (640, 480))


class TestSceneSettings(unittest.TestCase):
    """TASK-A38: the scene settings place the illustration and never move the beacon off the
    direction the simulation gives. The renderer alone, no window."""

    PAN, TILT, TRUTH, DPP = 1.5, -0.8, (400.0, 200.0), 4.0 / 640.0

    def simulation_direction(self):
        # written out here, not taken from the renderer: the camera's pan and tilt plus the beacon's
        # offset from the image centre, image y growing downward
        az = self.PAN + (self.TRUTH[0] - 320.0) * self.DPP
        el = self.TILT - (self.TRUTH[1] - 240.0) * self.DPP
        return np.array(pt_from_spherical(1.0, az, el))

    def scene(self, mission=False, **settings):
        renderer = MissionViewRenderer(640, 480)
        renderer.reset("Mission A27" if mission else "baseline clear circular")
        if "beacon_type" in settings:            # a type brings its own range, so set it first
            renderer.set_scene(beacon_type=settings.pop("beacon_type"))
        renderer.set_scene(**settings)
        return renderer

    def picture(self, renderer, stage=None, frames=4):
        for k in range(frames):      # a few frames, so the trail has a shape
            image = renderer.render(self.PAN, self.TILT, (self.TRUTH[0] - 150 * (frames - 1 - k), self.TRUTH[1]),
                                    self.DPP, stage)
        return np.asarray(image)

    def test_the_beacon_stays_on_the_simulations_direction_wherever_the_camera_and_range_are(self):
        expected = self.simulation_direction()
        bore = np.array(pt_from_spherical(1.0, self.PAN, self.TILT))
        off_axis = math.acos(float(np.dot(bore, expected)))
        for cam in ((0.0, 0.0, 0.0), (3.0, 2.0, -4.0), (-8.0, 5.0, 6.0), (10.0, -1.5, 10.0)):
            for kind in ("ground", "uav", "satellite"):
                for km in (0.1, 1.0, 5.0, 550.0, 1000.0):
                    renderer = self.scene(beacon_type=kind, beacon_km=km, cam_x=cam[0], cam_y=cam[1], cam_z=cam[2])
                    geo = renderer.geometry(self.PAN, self.TILT, self.TRUTH, self.DPP)
                    offset = geo["beacon"] - geo["cam"]
                    label = f"{kind} {km} km at {cam}"
                    self.assertAlmostEqual(np.linalg.norm(offset), display_radius(km), places=9, msg=label)
                    np.testing.assert_allclose(offset / np.linalg.norm(offset), expected, atol=1e-9, err_msg=label)
                    seen = math.acos(float(np.dot(bore, offset / np.linalg.norm(offset))))
                    self.assertAlmostEqual(seen, off_axis, places=9, msg=label)   # its angle off the line of sight

    def test_the_drawn_beacon_is_where_the_geometry_puts_it(self):
        for changes in ({}, {"cam_x": 4.0, "cam_y": 3.0, "cam_z": -2.0}, {"beacon_km": 300.0}, {"beacon_type": "satellite"}):
            renderer = self.scene(marker_color=(1, 254, 3), labels=False, los=False, trail=False, **changes)
            image = renderer.render(self.PAN, self.TILT, self.TRUTH, self.DPP)
            eye, view, proj = renderer.get_view_proj()
            geo = renderer.geometry(self.PAN, self.TILT, self.TRUTH, self.DPP)
            x, y, depth = project(np.array([geo["beacon"]]), view, proj, 640, 480)[0]
            self.assertTrue(0 <= x < 640 and 0 <= y < 480 and -1 <= depth <= 1, f"{changes}: beacon off screen")
            self.assertEqual(image.getpixel((round(x), round(y))), (1, 254, 3), changes)

    def test_range_is_compressed_on_a_log_scale_and_held_to_its_limits(self):
        self.assertAlmostEqual(display_radius(0.1), 3.0)
        self.assertAlmostEqual(display_radius(1.0), 6.0)
        self.assertAlmostEqual(display_radius(1000.0), 15.0)
        self.assertEqual(display_radius(5000.0), display_radius(1000.0))
        radii = [display_radius(km) for km in (0.1, 1, 5, 50, 550, 1000)]
        self.assertEqual(radii, sorted(radii))
        renderer = self.scene(beacon_km=50000.0, cam_x=99.0, marker_size=0.0)
        settings = renderer.scene_settings()
        self.assertEqual((settings["beacon_km"], settings["cam_x"], settings["marker_size"]), (1000.0, 10.0, 0.5))
        with self.assertRaises(KeyError):
            renderer.set_scene(pan=1.0)

    def test_defaults_follow_the_scenario_and_a_type_brings_its_range(self):
        ground = MissionViewRenderer()
        ground.reset("baseline clear circular", "circular")
        self.assertEqual((ground.scene_settings()["beacon_type"], ground.scene_settings()["beacon_km"]), ("ground", 1.0))
        uav = MissionViewRenderer()
        uav.reset("random walk, lowlight", "random")
        self.assertEqual((uav.scene_settings()["beacon_type"], uav.scene_settings()["beacon_km"]), ("uav", 5.0))
        sat = self.scene(mission=True)
        self.assertEqual((sat.scene_settings()["beacon_type"], sat.scene_settings()["beacon_km"]), ("satellite", 550.0))
        sat.set_scene(altitude_km=800.0)
        self.assertEqual(sat.scene_settings()["beacon_km"], 800.0)       # the satellite is at its orbit altitude
        sat.set_scene(beacon_km=120.0)
        sat.reset("Mission A27")                                          # a new run keeps the user's choices
        self.assertEqual(sat.scene_settings()["beacon_km"], 120.0)
        sat.clear_scene()
        self.assertEqual(sat.scene_settings()["beacon_km"], 550.0)

    def test_every_scene_setting_changes_the_picture(self):
        base = self.picture(self.scene())
        changes = {"cam_x": 3.0, "cam_y": 2.5, "cam_z": -3.0, "beacon_type": "uav", "beacon_km": 50.0,
                   "marker_size": 2.5, "marker_color": "red", "search_deg": 20.0, "labels": False,
                   "frustum": False, "los": False, "grid": False, "trail": False, "search_region": False}
        for key, value in changes.items():
            self.assertFalse(np.array_equal(base, self.picture(self.scene(**{key: value}))),
                             f"{key}={value} left the picture as it was")
        self.assertFalse(np.array_equal(base, self.picture(self.scene(beacon_type="satellite"))))
        # the wide search the camera makes at the start of a run is highlighted, and again at the hand-over
        searching = self.picture(self.scene(), stage="search")
        self.assertFalse(np.array_equal(base, searching))
        self.assertFalse(np.array_equal(searching, self.picture(self.scene(), stage="handover")))
        self.assertFalse(np.array_equal(searching, self.picture(self.scene(frustum=False), stage="search")))

    def test_every_mission_pass_setting_changes_the_picture(self):
        base = self.picture(self.scene(mission=True))
        for key, value in (("altitude_km", 900.0), ("lat_deg", 40.0), ("incl_deg", 60.0)):
            other = self.scene(mission=True, **{key: value})
            self.assertFalse(np.array_equal(base, self.picture(other)), f"{key}={value} left the picture as it was")
        low, high = (self.scene(mission=True, altitude_km=km).pass_records for km in (400.0, 1200.0))
        self.assertNotEqual(low[0]["az"], high[0]["az"])                 # calculate_pass_geometry, recomputed
        self.assertEqual(self.scene(mission=True).pass_records[0], calculate_pass_geometry(duration_s=60.0)[0])

    def test_the_view_controls_change_the_picture_and_keep_the_scene_in_frame(self):
        base = self.picture(self.scene())
        for act in (lambda r: r.zoom(3), lambda r: r.zoom(-3), lambda r: r.pan_view(60, 25), lambda r: r.orbit(40, 10),
                    lambda r: r.set_view("front"), lambda r: r.set_view("side"), lambda r: r.set_view("top")):
            renderer = self.scene()
            act(renderer)
            self.assertFalse(np.array_equal(base, self.picture(renderer)))
        for name in VIEW_PRESETS:                        # every preset shows the terminal and the beacon
            renderer = self.scene(mission=name == "mission")
            renderer.set_view(name)
            eye, view, proj = renderer.get_view_proj()
            geo = renderer.geometry(self.PAN, self.TILT, self.TRUTH, self.DPP)
            for point in (geo["cam"], geo["beacon"]):
                x, y, depth = project(np.array([point]), view, proj, 640, 480)[0]
                self.assertTrue(0 <= x < 640 and 0 <= y < 480 and -1 <= depth <= 1, f"{name}: {point} off screen")
        renderer = self.scene()
        renderer.zoom(1000)
        self.assertEqual(renderer.dist, 2.0)
        renderer.zoom(-1000)
        self.assertEqual(renderer.dist, 80.0)

    def test_the_pan_keeps_the_point_under_the_pointer(self):
        renderer = self.scene()
        _, view, proj = renderer.get_view_proj()
        point = np.array([[0.0, 0.0, 6.0]])
        before = project(point, view, proj, 640, 480)[0]
        renderer.pan_view(50, -20)               # drag 50 px right and 20 px up
        _, view, proj = renderer.get_view_proj()
        after = project(point, view, proj, 640, 480)[0]
        self.assertAlmostEqual(after[0] - before[0], 50, delta=2.0)
        self.assertAlmostEqual(after[1] - before[1], -20, delta=2.0)

    def test_a_beacon_behind_the_eye_or_a_zoom_into_the_scene_still_draws(self):
        renderer = self.scene()
        renderer.dist, renderer.center = 2.0, np.array([0.0, 0.0, 0.5])   # the eye inside the frustum
        self.assertEqual(renderer.render(self.PAN, self.TILT, self.TRUTH, self.DPP).size, (640, 480))
        self.assertEqual(renderer.render(0.0, 0.0, None, self.DPP).size, (640, 480))   # no beacon this frame

    def test_a_render_that_overlaps_reset_leaves_the_new_runs_trail_alone(self):
        # TASK-A40 (CodeRabbit on #132): a render drew on self.trail, so one still running when
        # reset() started the next run put the old run's direction on the new run's trail
        renderer = self.scene()
        renderer.render(self.PAN, self.TILT, self.TRUTH, self.DPP)
        renderer.render(self.PAN, self.TILT, self.TRUTH, self.DPP)
        self.assertEqual(len(renderer.trail), 2)
        geometry = renderer.geometry

        def geometry_then_reset(*args, **kwargs):
            answer = geometry(*args, **kwargs)
            renderer.reset("Annexure Default")       # the Tk thread, while this render is under way
            return answer

        renderer.geometry = geometry_then_reset
        renderer.render(self.PAN, self.TILT, self.TRUTH, self.DPP)
        renderer.geometry = geometry
        self.assertEqual(renderer.trail, [], "the old run's render wrote to the new run's trail")
        renderer.render(self.PAN, self.TILT, self.TRUTH, self.DPP)
        self.assertEqual(len(renderer.trail), 1)

    def test_a_new_run_state_clears_the_trail_of_the_render_process(self):
        # the render process keeps a trail of its own, and it belongs to the run the state names
        window, worker = self.scene(), MissionViewRenderer(640, 480)
        for _ in range(3):
            worker.apply_state(window.state())
            worker.render(self.PAN, self.TILT, self.TRUTH, self.DPP)
        self.assertEqual(len(worker.trail), 3)
        window.reset("Annexure Default")
        worker.apply_state(window.state())
        self.assertEqual(worker.trail, [])
        self.assertEqual(worker.run, window.run)

    def test_the_scene_frame_command_writes_a_picture_with_settings(self):
        import subprocess
        import sys
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "scene.png"
            subprocess.run([sys.executable, "-m", "gui.mission_view", "--scene-frame", str(target), "--size", "320x240",
                            "--set", "cam_x=3", "--set", "beacon_km=50", "--set", "grid=false", "--view", "side",
                            "--stage", "search"], check=True)
            with Image.open(target) as picture:
                self.assertEqual(picture.size, (320, 240))


if __name__ == "__main__":
    unittest.main()
