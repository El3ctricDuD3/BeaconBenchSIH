"""Tests for core/mission_pass.py (TASK-A27) and the user-defined path it stands on.

    python -m unittest core.test_mission_pass

The geometry is checked against a hand calculation and against a second calculation worked in a
different frame, and it fails if the orbit's node is wrong: the first revision left the node at 0,
so the satellite was 583 km away at elevation 69.7 deg at closest approach, not overhead, and the
old test (a rate anywhere between 0.5 and 3 deg/s) passed it.
"""
import json
import math
import os
import tempfile
import unittest
import warnings
from pathlib import Path

import numpy as np

from core import mission_pass as mp
from core.fsoc_spike import DEG_PER_PX, FPS_NOMINAL, Scenario, SceneFrameSource, beacon_truth
from core.scenario_io import ScenarioFileError, dump, from_dict, load, to_dict

ROOT = Path(__file__).resolve().parent.parent
ALT, LAT, INC = 550.0, 13.0, 97.4     # the module's assumed example values, typed again here


def hand_node():
    """The node that puts the satellite over the station's longitude, 0, at t = 0.

    The east longitude of a point at argument of latitude u on an orbit with node N is
    N + atan2(cos(i) sin(u), cos(u)), and it has to be 0 where sin(lat) = sin(i) sin(u).
    """
    lat, inc = math.radians(LAT), math.radians(INC)
    u0 = math.asin(math.sin(lat) / math.sin(inc))
    return -math.atan2(math.cos(inc) * math.sin(u0), math.cos(u0))


def reference(t, node_rad):
    """Elevation (deg), slant range (km) and line-of-sight rate (deg/s) at t seconds, worked in the
    Earth-fixed frame: the station sits still at longitude 0 and up is a fixed vector; the orbit
    is turned into that frame by rotation matrices, and the rate is a difference of unit vectors
    over 1 ms. Only the three Earth constants are shared with core/mission_pass.py."""
    r = mp.EARTH_RADIUS_KM + ALT
    n = math.sqrt(mp.EARTH_GM_KM3_S2 / r ** 3)
    lat, inc = math.radians(LAT), math.radians(INC)
    u0 = math.asin(math.sin(lat) / math.sin(inc))
    up = np.array([math.cos(lat), 0.0, math.sin(lat)])
    station = mp.EARTH_RADIUS_KM * up

    def rz(a):
        c, s = math.cos(a), math.sin(a)
        return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])

    rx = np.array([[1.0, 0.0, 0.0], [0.0, math.cos(inc), -math.sin(inc)],
                   [0.0, math.sin(inc), math.cos(inc)]])

    def direction(tt):
        u = u0 + n * tt
        plane = np.array([r * math.cos(u), r * math.sin(u), 0.0])
        d = rz(node_rad - mp.EARTH_OMEGA_RAD_S * tt) @ rx @ plane - station
        return d, d / np.linalg.norm(d)

    d, los = direction(t)
    h = 1e-3
    rate = np.linalg.norm(direction(t + h)[1] - direction(t - h)[1]) / (2 * h)
    return math.degrees(math.asin(min(1.0, float(los @ up)))), float(np.linalg.norm(d)), \
        math.degrees(rate)


def hand_rate_at_closest_approach():
    """Line-of-sight rate at zenith by hand. The satellite is overhead, so the line of sight is
    vertical and the rate is the horizontal speed of the satellite relative to the turning Earth,
    over the slant range. Circular speed v = sqrt(GM / r). Angular momentum about the pole
    gives the eastward speed, r cos(lat) v_east = r v cos(i), and the rest is northward.
    The Earth carries the point under the satellite east at omega r cos(lat)."""
    r = mp.EARTH_RADIUS_KM + ALT
    lat, inc = math.radians(LAT), math.radians(INC)
    v = math.sqrt(mp.EARTH_GM_KM3_S2 / r)                    # 7.589 km/s
    v_east = v * math.cos(inc) / math.cos(lat)               # -1.003 km/s, the orbit is retrograde
    v_north = math.sqrt(v * v - v_east * v_east)             # 7.522 km/s
    v_east_fixed = v_east - mp.EARTH_OMEGA_RAD_S * r * math.cos(lat)   # -1.494 km/s
    return math.degrees(math.hypot(v_east_fixed, v_north) / ALT)       # 0.79896 deg/s


class PassGeometry(unittest.TestCase):
    def test_closest_approach_is_overhead(self):
        g = mp.calculate_pass_geometry([0.0])
        self.assertAlmostEqual(g["el_deg"][0], 90.0, delta=1e-6)          # zenith
        self.assertAlmostEqual(g["slant_km"][0], 550.0, delta=1e-6)       # the orbit altitude

    def test_closest_approach_is_the_shortest_range_and_the_peak_rate(self):
        t = np.arange(-30.0, 30.01, 0.5)
        g = mp.calculate_pass_geometry(t)
        self.assertEqual(t[int(np.argmin(g["slant_km"]))], 0.0)
        self.assertEqual(t[int(np.argmax(g["el_deg"]))], 0.0)
        self.assertLessEqual(abs(t[int(np.argmax(g["rate_deg_s"]))]), 0.5)

    def test_rate_at_closest_approach_by_hand(self):
        rate = mp.calculate_pass_geometry([0.0])["rate_deg_s"][0]
        self.assertAlmostEqual(rate, hand_rate_at_closest_approach(), delta=1e-6)
        self.assertAlmostEqual(rate, 0.79896, delta=2e-5)                 # the number itself

    def test_two_other_times_against_hand_values(self):
        # Elevation (deg), slant range (km), rate (deg/s), from the Earth-fixed calculation in
        # reference() with the constants of the module, written down here as numbers.
        by_hand = {-10.0: (82.055614, 554.90061, 0.785480),
                   60.0: (49.306555, 705.22590, 0.498357)}
        for t, (el, slant, rate) in by_hand.items():
            g = mp.calculate_pass_geometry([t])
            self.assertAlmostEqual(g["el_deg"][0], el, delta=1e-4, msg=f"elevation at {t}")
            self.assertAlmostEqual(g["slant_km"][0], slant, delta=1e-3, msg=f"slant at {t}")
            self.assertAlmostEqual(g["rate_deg_s"][0], rate, delta=1e-5, msg=f"rate at {t}")

    def test_matches_the_earth_fixed_calculation_at_three_times(self):
        for t in (0.0, -10.0, 60.0):
            g = mp.calculate_pass_geometry([t])
            el, slant, rate = reference(t, hand_node())
            self.assertAlmostEqual(g["el_deg"][0], el, delta=5e-6, msg=f"elevation at {t}")
            self.assertAlmostEqual(g["slant_km"][0], slant, delta=1e-6, msg=f"slant at {t}")
            self.assertAlmostEqual(g["rate_deg_s"][0], rate, delta=1e-6, msg=f"rate at {t}")

    def test_the_old_node_error_is_visible_to_these_checks(self):
        # The control. With the node left at 0 the reference gives what the first revision did,
        # and every assertion above would fail on it.
        el, slant, rate = reference(0.0, 0.0)
        self.assertAlmostEqual(el, 69.71, delta=0.01)
        self.assertAlmostEqual(slant, 583.22, delta=0.01)
        self.assertGreater(abs(slant - 550.0), 30.0)
        self.assertGreater(abs(rate - hand_rate_at_closest_approach()), 0.01)


class ResidualCsv(unittest.TestCase):
    def test_offsets_are_line_of_sight_rate_times_timing_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pass.csv"
            t, _ = mp.generate_residual_motion_csv(path, timing_error_s=0.5)
            text = path.read_text().splitlines()
            data = np.loadtxt(path, delimiter=",", skiprows=1)
        self.assertEqual(text[0], "az_offset_deg,el_offset_deg")
        self.assertEqual(data.shape, (600, 2))
        self.assertEqual(t[300], 0.0)                                     # closest approach
        rate = mp.calculate_pass_geometry(t)["rate_deg_s"]
        np.testing.assert_allclose(np.hypot(data[:, 0], data[:, 1]), 0.5 * rate, atol=1e-8)
        # at closest approach, by hand: 0.5 s x 0.79896 deg/s along the pass, nothing across it
        self.assertAlmostEqual(data[300, 0], 0.5 * hand_rate_at_closest_approach(), delta=1e-6)
        self.assertAlmostEqual(data[300, 1], 0.0, delta=1e-6)
        self.assertAlmostEqual(data[300, 0] / DEG_PER_PX, 63.92, delta=0.01)   # px, and 6972 urad


class UserDefinedPath(unittest.TestCase):
    def test_csv_of_a_builtin_motion_renders_the_same_frames(self):
        n, dt = 60, 1.0 / FPS_NOMINAL
        rs = {"az": 0.0, "el": 0.0, "vaz": 0.0, "vel": 0.0, "rng": np.random.default_rng(0)}
        path = np.array([beacon_truth(i * dt, "straight", rs) for i in range(n)])
        with tempfile.TemporaryDirectory() as tmp:
            csv = os.path.join(tmp, "straight.csv")
            np.savetxt(csv, path, delimiter=",", header="az_offset_deg,el_offset_deg", comments="")
            built_in = SceneFrameSource(Scenario("built in", motion="straight", duration_s=2.0))
            from_csv = SceneFrameSource(Scenario("from csv", motion="user-defined",
                                                 user_defined_csv=csv, duration_s=2.0))
            for i in range(n):
                a = built_in.frame(i * dt, 0.0, 0.0)
                b = from_csv.frame(i * dt, 0.0, 0.0)
                self.assertTrue(np.array_equal(a, b), f"frame {i} differs")
                self.assertEqual(built_in.truth(i * dt), from_csv.truth(i * dt), f"truth {i}")

    def test_one_row_holds_and_bad_shapes_are_refused(self):
        def write(tmp, name, text):
            p = os.path.join(tmp, name)
            with open(p, "w", newline="\n") as f:
                f.write(text)
            return p

        with tempfile.TemporaryDirectory() as tmp:
            one = write(tmp, "one.csv", "h,v\n0.5,0.25\n")
            src = SceneFrameSource(Scenario("one", motion="user-defined", user_defined_csv=one,
                                            duration_s=1.0))
            for t in (0.0, 0.5):               # the only row, and past it: the last row holds
                src.frame(t, 0.0, 0.0)
                x, y = src.truth(t)
                self.assertAlmostEqual(x, 320.0 + 0.5 / DEG_PER_PX, delta=1e-9)   # 400 px
                self.assertAlmostEqual(y, 240.0 + 0.25 / DEG_PER_PX, delta=1e-9)  # 280 px
            for name, text in (("column.csv", "h\n1\n2\n3\n"), ("three.csv", "a,b,c\n1,2,3\n"),
                               ("nan.csv", "a,b\n1,nan\n"), ("empty.csv", "a,b\n")):
                with self.subTest(name), warnings.catch_warnings():
                    warnings.simplefilter("ignore")        # numpy warns about an empty file
                    with self.assertRaises(ValueError):
                        SceneFrameSource(Scenario(name, motion="user-defined",
                                                  user_defined_csv=write(tmp, name, text)))

    def test_user_defined_motion_without_a_csv_is_refused(self):
        d = to_dict(mp.mission_scenario())
        d["target"]["user_defined_csv"] = ""
        with self.assertRaises(ScenarioFileError):
            from_dict(d)
        del d["target"]["user_defined_csv"]
        with self.assertRaises(ScenarioFileError):
            from_dict(d)
        with self.assertRaises(ValueError):
            SceneFrameSource(Scenario("no csv", motion="user-defined"))

    def test_csv_path_is_read_next_to_the_scenario_file(self):
        with tempfile.TemporaryDirectory() as here, tempfile.TemporaryDirectory() as elsewhere:
            mp.generate_residual_motion_csv(Path(here) / mp.CSV_NAME)
            dump(mp.mission_scenario(), Path(here) / mp.JSON_NAME)
            cwd = os.getcwd()
            os.chdir(elsewhere)                       # a working directory with no CSV in it
            try:
                sc = load(Path(here) / mp.JSON_NAME)
                SceneFrameSource(sc).frame(0.0, 0.0, 0.0)
            finally:
                os.chdir(cwd)
            self.assertEqual(Path(sc.user_defined_csv), Path(here) / mp.CSV_NAME)
            d = to_dict(mp.mission_scenario())
            d["target"]["user_defined_csv"] = "not/next/to/it.csv"
            self.assertEqual(from_dict(d).user_defined_csv, "not/next/to/it.csv")


class CommittedNumbers(unittest.TestCase):
    """The files in baseline/ are what this code produces. `python -m core.mission_pass --write`
    regenerates them, and this test is what notices when they were not."""

    def test_baseline_files_reproduce(self):
        base = ROOT / "baseline"
        with tempfile.TemporaryDirectory() as tmp:
            r, offsets, boresight = mp.run_mission(tmp)
            fresh_csv = np.loadtxt(Path(tmp) / mp.CSV_NAME, delimiter=",", skiprows=1)
            fresh_scenario = json.loads((Path(tmp) / mp.JSON_NAME).read_text())
            geo = mp.pass_geometry_summary()
            res = mp.mission_results(r, offsets, boresight)
            mp.write_figure(Path(tmp) / "fig.png", r, res, geo, boresight)
            from PIL import Image
            with Image.open(Path(tmp) / "fig.png") as img:
                self.assertEqual(img.size, (1400, 1000))
        np.testing.assert_allclose(fresh_csv, np.loadtxt(base / mp.CSV_NAME, delimiter=",",
                                                         skiprows=1), atol=2e-9)
        self.assertEqual(fresh_scenario, json.loads((base / mp.JSON_NAME).read_text()))
        committed = json.loads((base / mp.RESULT_NAME).read_text())
        self.assertEqual(geo, committed["pass"])
        self.assertEqual(set(res), set(committed["results"]))
        for key, value in res.items():
            self.assertAlmostEqual(value, committed["results"][key], places=5, msg=key)
        self.assertEqual({k: [v, u, s] for k, (v, u, s) in mp.PARAMETERS.items()},
                         {k: [p["value"], p["unit"], p["source"]]
                          for k, p in committed["parameters"].items()})
        self.assertTrue((base / "figures" / "mission_pass.png").is_file())

    def test_every_constant_has_a_source_or_says_it_is_assumed(self):
        for name, (value, unit, source) in mp.PARAMETERS.items():
            self.assertTrue(source.startswith("https://") or source.startswith(mp.ASSUMED), name)


if __name__ == "__main__":
    unittest.main()
