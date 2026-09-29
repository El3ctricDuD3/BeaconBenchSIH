"""TASK-A39: the scenario builder. The conversions need no display; the dialog tests open real
Tk windows, like gui/test_gui.py: python -m unittest gui.test_scenario_builder."""

from dataclasses import replace
import gc
import json
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from core import fsoc_spike as fs, scenario_io
from gui import scenario_builder as sb
from gui.main import BeaconApp, catalog
from gui.session import CUSTOM_NOTE, CUSTOM_PREFIX

# Keys of a log entry that measure this machine's speed, not the tracking: the only ones two runs
# of the same scenario may differ in.
TIMING = ("frames_per_second", "processing_time", "per_second")

# The default scenario (catalog entry 12) run in the window on origin/main 6415fbe, before this task.
# Seed 0, so a random start that never moves: the pressing of "New random start" must not change it.
DEFAULT_ON_MAIN = {"acq_s": 0.6333333333333333, "err_mean_px": 0.11975920549465928,
                   "err_max_px": 2.7163360430719687, "loss_pct": 7.166666666666666}


def tracking(entry):
    """A log entry without its timing fields."""
    if isinstance(entry, dict):
        speed = str(entry.get("measured", "")).endswith(" FPS")      # the throughput target's row
        return {k: tracking(v) for k, v in entry.items()
                if not any(t in k for t in TIMING) and not (speed and k == "measured")}
    if isinstance(entry, list):
        return [tracking(v) for v in entry]
    return entry


class ConversionTests(unittest.TestCase):
    """What is typed becomes a Scenario by the loader's own validation, and only by it."""

    def test_the_dialog_offers_every_field_the_loader_reads(self):
        self.assertEqual([(s.section, s.key, s.attr, s.kind) for s in sb.SPECS],
                         [(r[0], r[1], r[2], r[3]) for r in scenario_io.FIELDS])

    def test_every_preset_survives_the_text_round_trip_unedited(self):
        for sc in catalog():
            data = sb.dict_from_values(sc.name, sb.values_from_scenario(sc))
            self.assertEqual(scenario_io.from_dict(data, "test"), sc, sc.name)      # dataclass equality
            built = sb.build(sc, sb.custom_name(sc.name), sb.values_from_scenario(sc))
            self.assertIs(built, sc, sc.name)      # opened and run unchanged, it is the preset itself

    def test_a_changed_scenario_is_marked_custom(self):
        base = catalog()[2]
        raw = sb.values_from_scenario(base)
        raw[("target", "shape")], raw[("target", "size_px")] = "square", "15"
        raw[("disturbances", "poisson_noise")] = True
        sc = sb.build(base, sb.custom_name(base.name), raw)
        self.assertEqual((sc.name, sc.target_shape, sc.spot_px, sc.poisson),
                         (CUSTOM_PREFIX + base.name, "square", 15.0, True))
        self.assertEqual(replace(sc, name=base.name, target_shape=base.target_shape, spot_px=base.spot_px,
                                 poisson=base.poisson), base)       # nothing else moved
        # a name that is a preset's, on values that are not, must not pass for the preset
        self.assertTrue(sb.build(base, base.name, raw).name.startswith(CUSTOM_PREFIX))

    def test_a_value_outside_ISROs_range_is_rejected_with_the_loaders_message(self):
        base, checked = catalog()[2], 0
        for spec in sb.SPECS:
            if spec.kind not in ("float", "int"):
                continue
            lo, hi = spec.limit
            for bad in (hi + 1, lo - 1):
                raw = sb.values_from_scenario(base)
                raw[(spec.section, spec.key)] = str(bad)
                with self.assertRaises(scenario_io.ScenarioFileError) as caught:
                    sb.build(base, sb.custom_name(base.name), raw)
                self.assertIn(f"{spec.section}.{spec.key} must be {lo} to {hi}, got {float(bad)}",
                              str(caught.exception))
                checked += 1
        self.assertEqual(checked, 2 * sum(1 for s in sb.SPECS if s.kind in ("float", "int")))
        raw = sb.values_from_scenario(base)
        raw[("disturbances", "noise_std_dev")] = "abc"
        with self.assertRaisesRegex(scenario_io.ScenarioFileError,
                                    r"disturbances\.noise_std_dev must be a number, got 'abc'"):
            sb.build(base, sb.custom_name(base.name), raw)
        raw = sb.values_from_scenario(base)
        raw[("target", "number_of_targets")] = "2.5"
        with self.assertRaisesRegex(scenario_io.ScenarioFileError,
                                    r"target\.number_of_targets must be a whole number, got 2\.5"):
            sb.build(base, sb.custom_name(base.name), raw)

    def test_a_saved_file_loads_back_to_the_same_scenario(self):
        with tempfile.TemporaryDirectory() as tmp:
            for index in (0, 2, 12):
                base = catalog()[index]
                edited = replace(base, name=CUSTOM_PREFIX + base.name, motion="spiral", target_shape="square",
                                 target_flux_match=True, spot_px=15.0, poisson=True, n_targets=2, width=800,
                                 height=600, initial_target_location=(500.0, 700.0), seed=4242)
                for sc in (base, edited):
                    built = sb.build(base, sc.name, sb.values_from_scenario(sc))
                    path = scenario_io.dump(built, Path(tmp, f"{index}.json"))
                    self.assertEqual(scenario_io.load(path), sc, (index, sc.name))

    def test_the_captions_quote_the_scenarios_own_geometry_and_the_defaults_unchanged(self):
        texts = ("CAMERA VIEW / 640 × 480 px", "CONFIRMING / 4 x 3 deg tracking field",
                 "SEARCHING / 12.5 x 9.4 deg field over the 2000 x 2000 screen")
        for text in texts:
            self.assertEqual(sb.caption_text(text, catalog()[12]), text)
        wide = replace(catalog()[12], width=1280, height=720, fov_x_deg=6.0, world_width_px=3000, world_height_px=2500)
        self.assertEqual([sb.caption_text(t, wide) for t in texts],
                         ["CAMERA VIEW / 1280 × 720 px", "CONFIRMING / 6 x 3.375 deg tracking field",
                          "SEARCHING / 12.5 x 7.0 deg field over the 3000 x 2500 screen"])

    def test_new_random_start_seeds_differ_and_stay_in_range(self):
        first, second = sb.fresh_seed(), sb.fresh_seed()
        top = scenario_io.FIELDS[[f[2] for f in scenario_io.FIELDS].index("seed")][4][1]
        self.assertNotEqual(first, second)
        self.assertTrue(all(sb.SEED_FLOOR <= s <= top for s in (first, second)))
        default = catalog()[12]
        self.assertNotEqual(fs.initial_target_px(replace(default, seed=first)),
                            fs.initial_target_px(replace(default, seed=second)))
        self.assertEqual(sb.restart_name(default.name, 7), "Custom: seed 7, annexure default: random start")
        self.assertEqual(sb.restart_name("Custom: seed 3, annexure default: random start", 9),
                         "Custom: seed 9, annexure default: random start")

    @patch("time.time_ns")
    def test_new_random_start_seeds_never_repeat_in_session(self, mock_time):
        mock_time.return_value = 0
        sb._seeds["issued"].clear()
        seeds = [sb.fresh_seed() for _ in range(3)]
        self.assertEqual(len(set(seeds)), 3)
        top = next(spec.limit[1] for spec in sb.SPECS if spec.attr == "seed")
        for s in seeds:
            self.assertTrue(sb.SEED_FLOOR <= s <= top)


class DialogTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = BeaconApp(self.root, scenario_index=0, autostart=False, outdir=self.directory.name)
        self.dialog = None
        self.root.update_idletasks()

    def tearDown(self):
        if self.dialog is not None and self.dialog.top is not None:
            self.dialog.close()
        self.app.close()
        self.directory.cleanup()
        self.app = self.root = self.dialog = None      # freed here, on the Tk thread
        gc.collect()

    def advance(self, frames):
        self.app._cancel_timer()
        for _ in range(frames):
            self.app._tick()
            self.app._cancel_timer()

    def open(self, index=None):
        if index is not None:
            self.app.scenario_name.set(self.app.catalog[index].name)
            self.app.load_scenario()
        self.dialog = sb.open_builder(self.app)
        return self.dialog

    def put(self, section, key, value):
        self.dialog.vars[(section, key)].set(value)

    def log(self):
        return json.loads(Path(self.directory.name, "performance_log.json").read_text())

    def test_the_window_has_the_two_buttons(self):
        self.assertEqual([b.cget("text") for b in self.app.scenario_buttons],
                         ["Build a scenario...", "New random start"])

    def test_the_dialog_has_a_control_for_every_field_in_five_groups_and_fits_a_screen(self):
        dialog = self.open()
        self.assertEqual(len(dialog.labels), len(scenario_io.FIELDS))
        self.assertEqual([dialog.notebook.tab(i, "text") for i in range(5)],
                         ["Target", "Disturbances", "Camera", "Run", "Scene"])
        self.assertLessEqual(dialog.top.winfo_reqheight(), 1080)
        self.assertLessEqual(dialog.top.winfo_reqwidth(), 1920)
        self.assertEqual(dialog.name.get(), "Custom: " + self.app.catalog[0].name)

    def test_a_preset_run_without_edits_is_the_preset_and_logs_the_same_tracking(self):
        preset = self.app.catalog[0]
        self.app.start()                                # selecting the preset, as before this task
        self.advance(int(preset.duration_s * 30) + 5)
        self.assertEqual(self.app.phase, "complete")
        selected = tracking(self.log()["runs"][0])
        self.app.reset()
        Path(self.directory.name, "performance_log.json").unlink()

        dialog = self.open()
        dialog.run()                                    # nothing edited
        self.assertIsNone(dialog.top)                   # it closed: the run started
        self.assertEqual(self.app.session.scenario, preset)     # dataclass equality, the name included
        self.advance(int(preset.duration_s * 30) + 5)
        self.assertEqual(self.app.phase, "complete")
        built = self.log()["runs"][0]
        self.maxDiff = None
        self.assertEqual(tracking(built), selected)
        self.assertNotIn("custom_run", built)

    def test_a_custom_square_15px_figure8_with_poisson_noise_runs_and_is_marked_custom(self):
        dialog = self.open(0)
        for section, key, value in (("target", "motion", "figure8"), ("target", "shape", "square"),
                                    ("target", "size_px", "15"), ("disturbances", "poisson_noise", True),
                                    ("run", "duration_s", "2"), ("run", "seed", "31337")):
            self.put(section, key, value)
        dialog.run()
        sc = self.app.session.scenario
        self.assertEqual((sc.name, sc.motion, sc.target_shape, sc.spot_px, sc.poisson, sc.duration_s, sc.seed),
                         ("Custom: baseline clear circular", "figure8", "square", 15.0, True, 2.0, 31337))
        self.assertEqual(self.app.scenario_name.get(), sc.name)
        self.assertIn(sc, self.app.catalog)
        self.assertEqual(self.app.catalog[0].name, "baseline clear circular")   # the preset is untouched
        self.advance(65)
        self.assertEqual(self.app.phase, "complete")
        run = self.log()["runs"][0]
        self.assertEqual((run["scenario"], run["custom_run"], run["seed"]), (sc.name, CUSTOM_NOTE, 31337))

    def test_an_out_of_range_value_is_shown_with_the_loaders_message_and_nothing_starts(self):
        dialog = self.open(0)
        self.put("disturbances", "noise_std_dev", "35")
        dialog.run()
        self.assertEqual(dialog.message.get(), "disturbances.noise_std_dev must be 0.0 to 20.0, got 35.0\n"
                         "    annexure: " + dict((f[1], f[5]) for f in scenario_io.FIELDS)["noise_std_dev"])
        self.assertIsNotNone(dialog.top)
        self.assertIsNone(self.app.session)
        self.assertEqual(dialog.notebook.index("current"), 1)               # its group is brought forward
        self.assertNotEqual(str(dialog.labels[("disturbances", "noise_std_dev")].cget("foreground")), "")

    def test_a_bad_file_is_reported_in_the_dialog_and_never_raises(self):
        dialog = self.open(0)
        before = dialog.values()
        with tempfile.TemporaryDirectory() as tmp:
            broken = Path(tmp, "broken.json")
            broken.write_text("{not json", encoding="utf-8")
            dialog.open_file(broken)
            self.assertIn("is not valid JSON", dialog.message.get())
            out_of_range = Path(tmp, "range.json")
            data = scenario_io.to_dict(self.app.catalog[0])
            data["disturbances"]["noise_std_dev"] = 35
            out_of_range.write_text(json.dumps(data), encoding="utf-8")
            dialog.open_file(out_of_range)
            self.assertIn("disturbances.noise_std_dev must be 0.0 to 20.0, got 35", dialog.message.get())
            dialog.open_file(Path(tmp, "missing.json"))
            self.assertIn("cannot read", dialog.message.get())
            dialog.save(tmp)                                                 # a folder, not a file
            self.assertIn("Could not save", dialog.message.get())
        self.assertEqual(dialog.values(), before)                            # nothing was half-loaded

    def test_save_then_open_in_the_dialog_gives_the_preset_back_for_three_presets(self):
        with tempfile.TemporaryDirectory() as tmp:
            for index in (0, 2, 12):
                preset = self.app.catalog[index]
                dialog = self.open(index)
                path = Path(tmp, f"{index}.json")
                dialog.save(path)
                self.assertEqual(scenario_io.load(path), preset)
                self.put("target", "size_px", "17")                          # spoil it, then open the file
                dialog.open_file(path)
                self.assertEqual(replace(dialog.scenario(), name=preset.name), preset)
                dialog.close()

    def test_a_relative_csv_path_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            dialog = self.open(0)
            csv_name = "test_offsets.csv"
            Path(tmp, csv_name).write_text("t_s,x_px,y_px\n0,0,0\n1,1,1", encoding="utf-8")
            self.put("target", "motion", "user-defined")
            self.put("target", "user_defined_csv", csv_name)
            sc = dialog.scenario()
            path = Path(tmp, "saved.json")
            scenario_io.dump(sc, path)
            loaded = scenario_io.load(path)
            self.assertEqual(sc, loaded)

    def test_the_windows_own_rules_are_reported_in_the_dialog(self):
        dialog = self.open(12)
        self.put("camera", "fov_x_deg", "10")           # the file format allows it; the window runs 2 to 8
        dialog.run()
        self.assertIn("Horizontal FOV: use 2 to 8 deg.", dialog.message.get())
        self.assertIsNotNone(dialog.top)
        self.assertIsNone(self.app.session)

    def test_a_shorter_screen_scrolls_the_tab_instead_of_growing_past_it(self):
        with patch.object(tk.Misc, "winfo_screenheight", return_value=768):
            dialog = self.open()
        height = int(dialog.top.geometry().partition("x")[2].partition("+")[0])
        self.assertLessEqual(height, 768)
        tab = dialog.tabs["disturbances"]
        self.assertGreater(tab.inner.winfo_reqheight(), int(tab.canvas.cget("height")))    # more than shows: it scrolls

    def test_a_custom_field_of_view_with_a_random_start_still_searches_and_tracks(self):
        dialog = self.open(12)
        self.put("camera", "fov_x_deg", "6")
        dialog.run()
        self.assertEqual(self.app.session.scenario.fov_x_deg, 6.0)
        self.advance(60)
        self.assertEqual(self.app.phase, "running")
        self.assertIsNone(self.app.error_message)
        self.assertIn(self.app.latest_snapshot["stage"], ("search", "handover", "confirm", "tracking"))

    def test_a_custom_sensor_field_of_view_and_slew_are_run_as_core_runs_them(self):
        dialog = self.open(0)
        for key, value in (("screen_width_px", "800"), ("screen_height_px", "600"), ("fov_x_deg", "6"),
                           ("max_pan_tilt_speed_deg_s", "8")):
            self.put("camera", key, value)
        self.put("run", "duration_s", "3")
        dialog.run()
        sc = self.app.session.scenario
        self.advance(95)
        self.assertEqual(self.app.phase, "complete")
        core = fs.run(sc)
        got = self.app.session.result()
        for key in ("err_mean_px", "err_max_px", "err_p95_px", "loss_pct"):
            self.assertAlmostEqual(got[key], core[key], places=9, msg=key)
        self.assertEqual(self.log()["geometry"]["sensor_px"], [800, 600])

    def test_new_random_start_gives_a_new_seed_and_a_new_start_each_time(self):
        default = self.app.catalog[12]
        self.app.scenario_name.set(default.name)
        self.app.load_scenario()
        seeds, starts = [], []
        for _ in range(2):
            seed = sb.new_random_start(self.app)        # the second press resets the run the first began
            sc = self.app.session.scenario
            self.assertEqual((sc.seed, sc.initial_target_location), (seed, "random"))
            self.assertTrue(sc.name.startswith(f"Custom: seed {seed}, annexure default"))
            seeds.append(seed)
            starts.append(fs.initial_target_px(sc))
        self.assertNotEqual(seeds[0], seeds[1])
        self.assertNotEqual(starts[0], starts[1])
        self.assertEqual((default.seed, default.name), (0, "annexure default: random start"))
        self.assertIs(self.app.catalog[12], default)     # the default itself is never changed
        self.assertIn(f"seed {seeds[1]}", self.app.scenario_name.get())      # the seed shows beside the name

    def test_the_default_scenario_keeps_its_published_tracking_when_new_random_start_exists(self):
        default = self.app.catalog[12]
        self.app.scenario_name.set(default.name)
        self.app.load_scenario()
        self.open().close()                              # the dialog opened and cancelled changes nothing
        self.assertEqual(default.seed, 0)
        self.app.start()
        self.advance(int(default.duration_s * 30) + 5)
        run = self.log()["runs"][0]
        self.assertEqual(run["scenario"], "annexure default: random start")
        for key, value in DEFAULT_ON_MAIN.items():
            self.assertEqual(self.app.session.result()[key], value, key)


if __name__ == "__main__":
    unittest.main()
