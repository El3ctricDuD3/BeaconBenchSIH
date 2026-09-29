"""Self-check for scenario files, the Benchmark Performance-1 "given few scenarios" path.

    python core/test_scenario_io.py

The expensive proof, that a loaded scenario reproduces the committed baseline to the last
decimal, is done on two scenarios rather than eleven: the eleven take five minutes and
`verify.py` already runs them from code every time. What matters here is that the loader
is faithful, and dataclass equality across all eleven proves that instantly, because the
simulation is a deterministic function of the Scenario.
"""

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

import core.fsoc_spike as fs  # noqa: E402
from core.scenario_io import (  # noqa: E402
    FIELDS, ScenarioFileError, dump, export_all, from_dict, geometry_warnings, load,
    path_scenario, read_path_csv, to_dict,
)

BASELINE = json.loads((ROOT / "baseline" / "scenario_baseline.json").read_text())["scenarios"]


def _expect(d, fragment, label):
    try:
        from_dict(d, source="test.json")
    except ScenarioFileError as exc:
        assert fragment in str(exc), f"{label}: wanted {fragment!r} in:\n{exc}"
        print(f"        rejected {label}: {str(exc).splitlines()[0]}")
        return
    raise AssertionError(f"{label}: accepted a file it should have refused")


def test_every_scenario_field_is_in_the_file_format():
    """A field added to Scenario and forgotten here would silently not round trip."""
    covered = {attr for _, _, attr, *_ in FIELDS} | {"name"}
    declared = set(fs.Scenario.__dataclass_fields__)
    missing = sorted(declared - covered)
    assert not missing, (
        f"Scenario has field(s) the file format cannot express: {missing}. "
        f"Add them to FIELDS in core/scenario_io.py with their annexure range.")
    assert not sorted(covered - declared - {"name"}), "FIELDS names a field Scenario lacks"


def test_the_eleven_round_trip_exactly():
    """Export from code, read back, and require dataclass equality on all eleven."""
    with tempfile.TemporaryDirectory() as d:
        written = export_all(d)
        assert len(written) == len(fs.scenarios()), (
            f"expected {len(fs.scenarios())} files, wrote {len(written)}")
        for sc, path in zip(fs.scenarios(), written):
            back = load(path)
            assert back == sc, (
                f"{path.name} did not round trip:\n"
                + "\n".join(f"  {f}: code={getattr(sc, f)!r} file={getattr(back, f)!r}"
                            for f in fs.Scenario.__dataclass_fields__
                            if getattr(sc, f) != getattr(back, f)))


def test_a_loaded_scenario_reproduces_the_committed_baseline():
    """The check that proves the loader is faithful rather than approximately right.

    The comparison is `verify.py`'s own: its regex over `fmt()`'s line, its
    `EXACT_FIELDS`, its `det_met`. Writing a second comparison here would be a second
    definition of "unchanged", and the point of this test is that loading a scenario from
    a file changes nothing about the run that CI already blesses.
    """
    import verify

    picked = ["baseline clear circular", "WORST CASE all-max"]
    with tempfile.TemporaryDirectory() as d:
        export_all(d)
        for name in picked:
            path = Path(d) / f"{_slug(name)}.json"
            line = fs.fmt(fs.run(load(path)))
            m = verify.SCEN_RE.match(line.rstrip())
            assert m, f"{name}: verify.py cannot parse the line this produced:\n{line}"
            got = {k: (None if v == "None" else float(v))
                   for k, v in m.groupdict().items() if k != "name"}
            got["det_met"] = verify.det_met(got)
            want = BASELINE[name]
            for field in verify.EXACT_FIELDS:
                assert want[field] == got[field], (
                    f"{name}.{field}: baseline={want[field]} loaded from file="
                    f"{got[field]}. The file format is not reproducing the scenario.")
            print(f"        {name}: all {len(verify.EXACT_FIELDS)} exact-compared "
                  f"baseline values reproduced from a file")


def _slug(name):
    from core.scenario_io import _slug as s
    return s(name)


def test_an_out_of_range_value_is_refused_by_name():
    d = to_dict(fs.scenarios()[0])
    d["disturbances"]["noise_std_dev"] = 35
    _expect(d, "disturbances.noise_std_dev must be 0.0 to 20.0, got 35",
            "noise above the annexure maximum")


def test_an_unknown_field_is_refused_by_name():
    d = to_dict(fs.scenarios()[0])
    d["target"]["target_colour"] = "green"
    _expect(d, "unknown field(s) in target: target_colour", "an invented field")


def test_our_own_knobs_may_be_left_out_but_the_annexure_s_may_not():
    """A hand-written file should not have to take a position on our rendering choices."""
    from core.scenario_io import OPTIONAL_WITH_DEFAULT

    for (section, key), default in OPTIONAL_WITH_DEFAULT.items():
        d = to_dict(fs.scenarios()[0])
        d[section].pop(key, None)       # path_waypoints is already left out of the export when it is None
        sc = from_dict(d, source="test.json")
        attr = next(a for s_, k, a, *_ in FIELDS if (s_, k) == (section, key))
        assert getattr(sc, attr) == default, (section, key, getattr(sc, attr))
        print(f"        {section}.{key} may be omitted, defaults to {default!r}")

    # and an annexure parameter still may not be
    d = to_dict(fs.scenarios()[0])
    del d["disturbances"]["noise_std_dev"]
    _expect(d, "missing required field(s): disturbances.noise_std_dev",
            "an annexure parameter left out")


def test_a_missing_field_is_refused_by_name():
    d = to_dict(fs.scenarios()[0])
    del d["camera"]["max_pan_tilt_speed_deg_s"]
    _expect(d, "missing required field(s): camera.max_pan_tilt_speed_deg_s",
            "a field left out")


def test_the_version_field_is_required_and_strictly_an_integer():
    """`True == 1` in Python, so a version field that is not type-checked is not one."""
    d = to_dict(fs.scenarios()[0])
    del d["format_version"]
    _expect(d, "format_version is required", "no version at all")

    d = to_dict(fs.scenarios()[0])
    d["format_version"] = True
    _expect(d, "format_version must be a whole number", "a boolean version")

    d = to_dict(fs.scenarios()[0])
    d["format_version"] = 3
    _expect(d, "is not supported", "a version from the future")


def test_a_version_1_file_keeps_the_meaning_it_was_written_with():
    """Version 1's platform key was an oscillation's amplitude. It must not become a rate.

    The file committed before TASK-A11 for the platform scenario is reproduced here exactly,
    and must load as the scenario the code has now, a 20 px wobble, not as a 20 px/frame
    sweep, which would be a different and much harder scenario under the same name.
    """
    wobble = next(sc for sc in fs.scenarios() if sc.platform_wobble_px)
    d = to_dict(wobble)
    d["format_version"] = 1
    d["name"] = "platform 20px/frame (max)"
    dist = d["disturbances"]
    del dist["platform_motion"], dist["platform_wobble_amplitude_px"]
    dist["platform_motion_px_per_frame"] = 20.0
    got = from_dict(d, source="v1.json")
    assert got.platform_wobble_px == 20.0 and got.platform_px == 0.0, got
    import dataclasses
    assert dataclasses.replace(got, name=wobble.name) == wobble, got
    print("        version 1, platform 20: loaded as a 20 px wobble, rate 0")


def test_platform_motion_runs_at_the_rate_the_annexure_names():
    """Each path's largest step is the scenario's px/frame, and it stays inside its travel."""
    import numpy as np
    for kind in fs.PLATFORM_MOTIONS:
        sc = fs.Scenario("p", platform_motion=kind, platform_px=20.0, noise_sigma=0.0)
        ref = fs.Scenario("r", noise_sigma=0.0)
        a, b = fs.SceneFrameSource(sc), fs.SceneFrameSource(ref)
        off = []
        for i in range(600):
            t = i * fs.DT
            a.frame(t, 0.0, 0.0)
            b.frame(t, 0.0, 0.0)
            off.append(np.subtract(a.truth(t), b.truth(t)))
        off = np.array(off)
        step = np.hypot(*np.diff(off, axis=0).T).max()
        assert 19.9 <= step <= 20.0 + 1e-9, (kind, step)
        assert np.abs(off).max() <= fs.PLATFORM_TRAVEL_PX + 1e-9, (kind, np.abs(off).max())
        assert np.hypot(*off[0]) < 1e-9, (kind, off[0])
        print(f"        {kind:<9} peak {step:6.3f} px/frame, within "
              f"{np.abs(off).max():5.1f} px of the start")


def test_a_turn_at_the_annexure_maximum_does_not_cost_the_lock():
    """Linear platform motion at 20 px/frame turns every 20 frames. Before TASK-A11 each
    turn cost the lock: the gate rejected the real target until the track dropped, and a
    70 px search window lost it within two frames. Tuning seed 0: 68.07 px mean error and
    32.67% loss then. The only loss allowed now is the forced dropout, 4.33% of the run.
    """
    sc = next(s for s in fs.scenarios() if s.name == "platform linear, 20 px/frame")
    assert sc.platform_motion == "linear" and sc.platform_px == 20.0, sc
    r = fs.run(sc)
    assert abs(r["loss_pct"] - 4.3333) < 0.01, r["loss_pct"]
    assert r["err_mean_px"] <= 10.0, r["err_mean_px"]
    print(f"        {sc.name}: {r['err_mean_px']:.2f} px mean, {r['loss_pct']:.2f}% loss, "
          f"the forced dropout only")


def test_a_bad_file_gives_the_command_line_one_line_not_a_traceback():
    """The messages exist so an evaluator can read them. A traceback hides them.

    Runs the module the way a person would, in a subprocess, because the wrapper being
    tested is the `__main__` guard and importing it would skip exactly that.
    """
    import subprocess

    with tempfile.TemporaryDirectory() as d:
        bad = Path(d) / "bad.json"
        bad.write_text(json.dumps({"format_version": 1, "name": "bad", "target": {},
                                   "disturbances": {}, "camera": {}, "run": {}}),
                       encoding="utf-8")
        p = subprocess.run([sys.executable, "-m", "core.scenario_io", "--run", str(bad)],
                           cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert p.returncode == 2, p.returncode
    assert "Traceback" not in p.stderr, p.stderr
    assert p.stderr.startswith("error: "), p.stderr
    assert "missing required field(s): target.motion" in p.stderr, p.stderr
    print(f"        exit 2, one line, no traceback: {p.stderr.strip()[:72]}...")


def test_a_good_file_runs_from_the_command_line_and_reproduces_the_baseline():
    """The success path of `--run`, which the bad-file test above never reaches.

    TASK-A7 deleted a helper `--run` called after `load()`, and every test still passed,
    because the only command-line test stops at `load()`. This one runs to the end.
    """
    import subprocess

    f = ROOT / "scenarios" / "baseline-clear-circular.json"
    p = subprocess.run([sys.executable, "-m", "core.scenario_io", "--run", str(f)],
                       cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, f"exit {p.returncode}:\n{p.stderr}"
    assert "Traceback" not in p.stderr, p.stderr
    out = {ln[2:15].strip(): ln[15:].split()[0] for ln in p.stdout.splitlines()
           if ln.startswith("  ") and not ln.startswith("   ") and len(ln) > 15}
    for key in ("acquisition", "error mean", "error p95", "error max", "loss",
                "re-acquire", "throughput"):
        assert key in out, f"no {key!r} line:\n{p.stdout}"
    err = float(out["error mean"])
    assert round(err, 2) == BASELINE["baseline clear circular"]["err"], (err, p.stdout)
    print(f"        exit 0, error mean {err:.5f} px, matches the baseline's "
          f"{BASELINE['baseline clear circular']['err']}")


def test_an_unknown_motion_lists_the_ones_that_exist():
    d = to_dict(fs.scenarios()[0])
    d["target"]["motion"] = "zigzag"
    _expect(d, "target.motion must be one of", "a motion we do not implement")


def test_a_scenario_we_did_not_author_loads_and_runs():
    """The path an evaluator uses: a file written by hand, not exported from our code."""
    hand_written = {
        "format_version": 1,
        "name": "evaluator scenario, tight FOV and a fast slew",
        "target": {"motion": "figure8", "shape": "gaussian", "size_px": 7.0,
                   "number_of_targets": 1, "distractor_separation_deg": 0.8},
        "disturbances": {"atmospheric_condition": "rain", "noise_std_dev": 15.0,
                         "salt_pepper_fraction": 0.0, "poisson_noise": True,
                         "camera_jitter_px_per_frame": 6.0,
                         "platform_motion_px_per_frame": 4.0,
                         "scintillation_rytov_variance": 0.0,
                         "scintillation_coherence_time_s": 0.01},
        "camera": {"fov_x_deg": 4.0, "screen_width_px": 800, "screen_height_px": 600,
                   "max_pan_tilt_speed_deg_s": 8.0},
        "run": {"duration_s": 6.0, "induce_loss_at_s": 3.0, "seed": 42},
    }
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "evaluator.json"
        p.write_text(json.dumps(hand_written, indent=2), encoding="utf-8")
        sc = load(p)

    assert sc.width == 800 and sc.height == 600
    assert abs(sc.deg_per_px - 4.0 / 800) < 1e-12
    assert not geometry_warnings(sc), geometry_warnings(sc)
    r = fs.run(sc)
    assert r["frames"] == 180, r["frames"]
    assert r["acq_s"] is not None, "never acquired on a scenario we did not author"
    assert r["err_mean_px"] < 10.0, r["err_mean_px"]
    print(f"        800x600 at 4 deg FOV, 0.005 deg/px: acq {r['acq_s']:.2f}s, "
          f"err {r['err_mean_px']:.3f} px, loss {r['loss_pct']:.2f}%")


def test_the_annexure_s_screen_and_start_are_optional_and_checked_by_name():
    """TASK-A14. `scene` is new: a file without it loads as every file before it did, a 2000 x
    2000 screen and the target where its motion's path starts, and the twelve are exactly that."""
    d = to_dict(fs.scenarios()[0])
    del d["scene"]
    sc = from_dict(d, source="old.json")
    assert (sc.world_width_px, sc.world_height_px, sc.initial_target_location) == (
        2000, 2000, "trajectory"), sc
    assert all(not s.searches for s in fs.scenarios()), "a published scenario would search"
    d["scene"] = {"initial_target_location": "random"}
    assert from_dict(d).initial_target_location == "random"
    d["scene"]["initial_target_location"] = [1500, 300.5]
    assert from_dict(d).initial_target_location == (1500.0, 300.5)
    d["scene"]["initial_target_location"] = [1990, 300]
    _expect(d, "scene.initial_target_location x must be 24 to 1976", "a start off the screen")
    d["scene"]["initial_target_location"] = "centre"
    _expect(d, "scene.initial_target_location must be 'random' or 'trajectory'", "a bad name")
    d["scene"] = {"world_width_px": 1920}
    _expect(d, "scene.world_width_px must be 2000 to 20000", "a screen under the annexure's")


def test_a_random_start_is_its_own_stream_and_moves_no_other():
    """The start is drawn from default_rng([seed, 14]): the same seed gives the same start on
    every motion, and the noise and motion streams are exactly those of the same seed without it."""
    a = fs.Scenario("a", motion="circular", initial_target_location="random", seed=7)
    b = fs.Scenario("b", motion="random", initial_target_location="random", seed=7)
    c = fs.Scenario("c", motion="circular", seed=7)
    assert fs.initial_target_px(a) == fs.initial_target_px(b) != fs.initial_target_px(
        fs.Scenario("d", initial_target_location="random", seed=8))
    sa, sc_ = fs.SceneFrameSource(a), fs.SceneFrameSource(c)
    assert sa.rng.bit_generator.state == sc_.rng.bit_generator.state
    assert sa._rs["rng"].bit_generator.state == sc_._rs["rng"].bit_generator.state
    sa.frame(0.0, 0.0, 0.0)
    x, y = sa.start_px
    assert abs((x - 1000) * sa._deg_per_px - sa.start_deg[0]) < 1e-12
    print(f"        seed 7 starts at ({x:.1f}, {y:.1f}) px on both motions; noise and motion "
          f"streams untouched")


def test_a_random_start_file_runs_through_both_scenario_file_paths():
    """The annexure's default as a file: `--run` and the performance log both search for it,
    and both put where it started on record."""
    import subprocess

    f = ROOT / "scenarios" / "annexure-default" / "annexure-default-random-start.json"
    assert load(f) == fs.annexure_default(), f"{f.name} has drifted from fs.annexure_default()"
    p = subprocess.run([sys.executable, "-m", "core.scenario_io", "--run", str(f)],
                       cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0 and "Traceback" not in p.stderr, p.stderr
    x, y = fs.initial_target_px(fs.annexure_default())
    assert f"target starts at ({x:.1f}, {y:.1f}) px, random" in p.stdout, p.stdout
    want = fs.run(fs.annexure_default())
    assert f"acquisition  {want['acq_s']:.3f} s" in p.stdout, p.stdout
    with tempfile.TemporaryDirectory() as d:
        q = subprocess.run([sys.executable, "reporting/performance_log.py", "--scenario", str(f),
                            "--outdir", d], cwd=ROOT, capture_output=True, text=True,
                           timeout=300)
        assert q.returncode == 0, q.stderr
        run = json.loads((Path(d) / "performance_log.json").read_text())["runs"][0]
        header = (Path(d) / run["per_frame_log"]).read_text().splitlines()[0]
    assert run["scene"]["initial_target_px"] == [x, y], run["scene"]
    assert run["acquisition_time_s"] == want["acq_s"], run
    assert header.endswith(",stage,lock_suspect"), header  # TASK-A20 appended lock_suspect
    print(f"        both paths: start ({x:.1f}, {y:.1f}) px, acquisition {want['acq_s']:.3f} s "
          f"after the search")


def test_impulse_noise_below_the_annexure_maximum_is_a_boundary_we_had_not_characterised():
    """The first scenario we did not author found a failure our published grid understated.

    A fifth of the annexure's maximum impulse density, 2%, in rain with noise 15 and
    Poisson, on an 800x600 camera at 8 deg/s. Isolated by changing ONE thing at a time, mean
    error in px: before TASK-A11's tracker change, since it, since TASK-A9's (REINIT_TOL_PX
    4 -> 12, 2026-09-24), and since TASK-A12's impulse correction (2026-09-25, below):

                                                  before A11   since A11   since A9   since A12
        as written, 800x600, 8 deg/s, rain            263.79       26.74      25.36        2.93
        no salt and pepper                              3.16        3.16       3.16        3.16
        no Poisson                                    109.60      100.24      92.90        3.67
        clear air instead of rain                     214.99       48.25      48.25        2.72
        640x480, 8 deg/s    (the sensor alone)        232.06       80.20      78.94        2.88
        800x600, 5 deg/s    (the slew cap alone)      132.59      318.55     318.55        2.94
        640x480, 5 deg/s    (the default camera)      312.86      226.80     217.87        2.78

    Until A12 the impulse noise was necessary to the failure, since removing it alone took the
    run to 3.16 px, and no other single change rescued it. The failure was the forced dropout:
    with the beacon hidden the detector found impulses and noise, the track locked onto them
    and chased them until the beacon returned. Since A12 a 3x3 median runs twice and the
    threshold comes from the map it is compared with, so nothing passes it while the beacon
    is hidden: the case meets 10 px as written, and every single change stays between 2.72
    and 3.67 px. Every row now loses 14.44% of the run, 26 of 180 frames, the forced dropout,
    as the row without impulse noise always did; the 3.33% "as written" had before A12 was
    the track holding a lock on noise through the dropout, not tracking.

    What the table does not support is any ranking of the other factors: before A11 the
    640x480 sensor alone was better than 800x600 here, and since A11 it was worse. (CORRECTED
    2026-09-23, #23 and #24: an earlier docstring drew geometry and contrast conclusions from
    this table that it did not support either.)
    """
    base = dict(motion="figure8", atmosphere="rain", noise_sigma=15.0, salt_pepper=0.02,
                poisson=True, jitter_px=6.0, platform_wobble_px=4.0, spot_px=7.0,
                duration_s=6.0, induce_loss_at_s=3.0, seed=42, fov_x_deg=4.0,
                width=800, height=600, max_slew_deg_s=8.0)
    hard = fs.run(fs.Scenario("as written", **base))
    clean = fs.run(fs.Scenario("no impulse noise", **{**base, "salt_pepper": 0.0}))
    others = {label: fs.run(fs.Scenario(label, **{**base, **kw}))["err_mean_px"]
              for label, kw in (("no Poisson", {"poisson": False}),
                                ("clear air", {"atmosphere": "clear"}),
                                ("sensor alone", {"width": 640, "height": 480}),
                                ("slew cap alone", {"max_slew_deg_s": 5.0}))}

    assert clean["err_mean_px"] < 10.0, clean["err_mean_px"]
    assert hard["err_mean_px"] <= 10.0, (
        f"published at 2.93 px since TASK-A12 and it came back at {hard['err_mean_px']:.2f} px: "
        f"the impulse correction in Detector.detect() stopped working. Re-measure and rewrite "
        f"the docstring; do not delete the test.")
    worse = {k: v for k, v in others.items() if v > 10.0}
    assert not worse, f"a single change took it back above 10 px: {worse}"
    print(f"        2% impulse noise: {hard['err_mean_px']:.2f} px as written, "
          f"{clean['err_mean_px']:.2f} without it; each single change "
          f"({', '.join(f'{k} {v:.2f}' for k, v in others.items())})")


def test_a_field_of_view_narrower_than_the_trajectory_is_warned_about():
    """A published boundary, not a bug. Say it before the run, not after.

    At a 2 degree field the beacon's own +/-1.2 by 0.84 degree path does not fit, so the
    target is outside the frame whenever the pointing loop is not holding it. It degrades
    rather than collapses. Before TASK-A11 the cost was p95 about five times worse; since
    A11's tracker change the p95 is not worse, and the cost is the worst frame, twice the
    wide field's. This test caught that the warning's old numbers had gone stale.
    """
    sc = fs.Scenario("narrow field", motion="figure8", fov_x_deg=2.0, width=800,
                     height=600, max_slew_deg_s=8.0, duration_s=6.0,
                     induce_loss_at_s=3.0, seed=42)
    warnings = geometry_warnings(sc)
    assert warnings, "a 2 deg field with a 1.2 deg trajectory drew no warning"
    assert "leaves the frame" in warnings[0], warnings
    print(f"        warned: {warnings[0][:96]}...")

    # and the warning is telling the truth, measured against the same scenario in a
    # field wide enough to contain it
    narrow = fs.run(sc)
    wide = fs.run(fs.Scenario("wide field", motion="figure8", fov_x_deg=4.0, width=800,
                              height=600, max_slew_deg_s=8.0, duration_s=6.0,
                              induce_loss_at_s=3.0, seed=42))
    assert not geometry_warnings(fs.Scenario(
        "wide field", motion="figure8", fov_x_deg=4.0, width=800, height=600,
        max_slew_deg_s=8.0, duration_s=6.0, induce_loss_at_s=3.0, seed=42))
    assert narrow["err_max_px"] > 1.5 * wide["err_max_px"], (
        f"the warning claims the worst frame doubles and it did not: max "
        f"{narrow['err_max_px']:.2f} narrow vs {wide['err_max_px']:.2f} wide. "
        f"Re-measure before trusting the warning text.")
    for part in (f"{wide['err_max_px']:.2f}", f"{narrow['err_max_px']:.2f}"):
        assert part in warnings[0], f"the warning quotes stale numbers, not {part}"
    print(f"        measured: max {wide['err_max_px']:.2f} px at 4 deg, "
          f"{narrow['err_max_px']:.2f} px at 2 deg; p95 {wide['err_p95_px']:.2f} and "
          f"{narrow['err_p95_px']:.2f}")


def test_the_committed_scenario_files_match_the_code():
    """`scenarios/` is committed so an evaluator can read and edit it. Guard the copy.

    A committed file is a second statement of the eleven and can go stale the moment
    somebody changes `scenarios()` and forgets to re-export. Regenerate with:

        python -m core.scenario_io --export scenarios
    """
    d = ROOT / "scenarios"
    assert d.is_dir(), "scenarios/ is missing; regenerate it with --export"
    for sc in fs.scenarios():
        path = d / f"{_slug(sc.name)}.json"
        assert path.exists(), f"{path.name} is missing; re-export scenarios/"
        assert load(path) == sc, (
            f"{path.name} has drifted from core.fsoc_spike.scenarios(). Re-export with "
            f"python -m core.scenario_io --export scenarios")
    extra = sorted(q.name for q in d.glob("*.json")
                   if q.stem not in {_slug(x.name) for x in fs.scenarios()})
    assert not extra, f"scenarios/ holds files that are not one of the eleven: {extra}"


def test_the_reporting_loop_follows_a_loaded_scenario_geometry():
    """The seam this task creates, guarded from the side that can see it.

    `reporting/performance_log.py` keeps a second copy of `run()`'s loop to produce the
    per-frame log, and its own `test_trace_matches_core_run` compares the two. That test
    runs the eleven, and all eleven use the annexure's 640x480 over 4 degrees. So from the
    moment camera geometry became per-scenario, the two loops could disagree on any file an
    evaluator hands us while agreeing on everything that test runs.

    This checks it from the scenario-file side, where a non-default sensor exists.
    """
    from reporting.performance_log import trace

    sc = fs.Scenario("loaded sensor", motion="circular", noise_sigma=6.0, duration_s=5.0,
                     induce_loss_at_s=2.5, seed=3, fov_x_deg=6.0, width=960, height=720,
                     max_slew_deg_s=9.0)
    want, got = fs.run(sc), trace(sc)
    for k in want:
        if k in ("fps", "errs_px"):
            continue                       # throughput moves with machine load
        a, b = want[k], got[k]
        if isinstance(a, float) and isinstance(b, float):
            assert abs(a - b) < 1e-12, f"{k}: run()={a} trace()={b}"
        else:
            assert a == b, f"{k}: run()={a} trace()={b}"
    print(f"        960x720 at 6 deg: the two loops agree on all "
          f"{len(want) - 2} reported values")


def test_the_reporting_copy_of_the_eleven_has_not_drifted():
    """`reporting/performance_log.py` keeps its own copy of the list. Guard the seam.

    Lane C needs the eleven to build the performance log and cannot import lane A's
    `main()`. That is a legitimate second list, and a second list is a drift risk, so it
    is checked here rather than trusted.
    """
    import reporting.performance_log as pl
    mine, theirs = fs.scenarios(), pl.scenarios()
    assert len(mine) == len(theirs), f"{len(mine)} here, {len(theirs)} in reporting/"
    for a, b in zip(mine, theirs):
        assert a == b, (
            f"the eleven have drifted between core/ and reporting/:\n"
            f"  core:      {a}\n  reporting: {b}\n"
            f"Fix by making reporting/performance_log.py call core.fsoc_spike.scenarios().")


def _path_scenario(waypoints, **kw):
    return fs.Scenario("path test", motion="path", path_waypoints=tuple(waypoints), **kw)


def test_a_path_is_interpolated_between_waypoints_held_and_clamped_to_the_screen():
    """TASK-A29: at a waypoint, halfway between two, after the last, and off the screen."""
    sc = _path_scenario([(0.0, 100.0, 200.0), (2.0, 500.0, 600.0), (4.0, 2500.0, -50.0)])
    at = lambda t: tuple(round(v, 6) for v in fs.path_px(sc, t))      # noqa: E731
    assert at(0.0) == (100.0, 200.0) and at(2.0) == (500.0, 600.0)
    assert at(1.0) == (300.0, 400.0), at(1.0)                       # halfway along the first leg
    assert at(3.0) == (1500.0, 275.0), at(3.0)                      # halfway along the second leg
    assert at(4.0) == at(99.0) == (2000.0, 0.0), "the last position is held, clamped to the screen"
    assert fs.initial_target_px(sc) == (100.0, 200.0) and sc.searches


def test_the_path_is_where_the_camera_sees_the_beacon():
    """Point the camera at the waypoint and the beacon's ground truth is the frame's centre."""
    sc = _path_scenario([(0.0, 400.0, 400.0), (2.0, 1100.0, 500.0)], duration_s=3.0)
    source = fs.SceneFrameSource(sc)
    pan, tilt = (1100.0 - 1000.0) * sc.deg_per_px, (500.0 - 1000.0) * sc.deg_per_px
    source.frame(2.0, pan, tilt)
    x, y = source.truth(2.0)
    assert abs(x - sc.width / 2.0) < 1e-6 and abs(y - sc.height / 2.0) < 1e-6, (x, y)


def test_a_path_scenario_round_trips_and_leaves_the_eleven_alone():
    sc = _path_scenario([(0.0, 400.0, 400.0), (2.0, 1100.0, 500.0)], duration_s=3.0)
    assert from_dict(to_dict(sc)) == sc
    for other in fs.scenarios():
        assert "path_waypoints" not in to_dict(other)["target"], other.name


def test_a_bad_path_gives_a_clear_error():
    base = to_dict(_path_scenario([(0.0, 400.0, 400.0), (2.0, 1100.0, 500.0)]))
    with_target = lambda **kw: {**base, "target": {**base["target"], **kw}}   # noqa: E731
    _expect(with_target(path_waypoints=[[0, 1, 2]]), "needs at least 2 waypoints", "one waypoint")
    _expect(with_target(path_waypoints=[[0, 1, 2], [0, 3, 4]]), "t_s must rise", "time standing still")
    _expect(with_target(path_waypoints=[[0, 1, 2], [-1, 3, 4]]), "t_s must rise, got -1 after 0",
            "time going backwards")
    _expect(with_target(path_waypoints=[[1, 1, 2], [2, 3, 4]]), "the first waypoint must be at t_s = 0",
            "a first waypoint after t_s = 0")
    _expect(with_target(path_waypoints=[[-1, 1, 2], [2, 3, 4]]), "the first waypoint must be at t_s = 0",
            "a first waypoint before t_s = 0")
    _expect(with_target(path_waypoints=[[0, 1, 2], [1, "x", 4]]), "waypoint 2 must be three finite",
            "a word for a position")
    _expect(with_target(path_waypoints=[[0, 1, 2], [1, float("inf"), 4]]), "three finite numbers",
            "an infinite position")
    _expect(with_target(path_waypoints=[[i * 0.05, 1, 2] for i in range(fs.MAX_PATH_WAYPOINTS + 1)]),
            f"at most {fs.MAX_PATH_WAYPOINTS} are read", "inline waypoints over the limit")
    _expect(with_target(path_file="a.csv"), "not both", "a file and inline waypoints")
    _expect(with_target(user_defined_csv="offsets.csv"), 'goes with target.motion "user-defined", not "path"',
            "a path with per-frame offsets (CodeRabbit, PR 98)")
    _expect({**base, "target": {k: v for k, v in base["target"].items() if k != "path_waypoints"}},
            'target.motion "path" needs', "motion path with no waypoints")
    _expect({**base, "target": {**base["target"], "motion": "circular"}}, 'go with target.motion "path", not \'circular\'',
            "waypoints with another motion")
    _expect({**base, "scene": {**base["scene"], "initial_target_location": "random"}},
            "must be \"trajectory\"", "a path with a random start")
    with tempfile.TemporaryDirectory() as d:
        for text, fragment, label in (
                ("x,y\n0,1\n", "must be the header t_s,x_px,y_px", "a wrong header"),
                ("t_s,x_px,y_px\n0,1,2\n1,abc,4\n", "line 3: t_s, x_px and y_px must be numbers",
                 "a word in a cell"),
                ("t_s,x_px,y_px\n0,1,2\n", "needs at least 2 waypoints", "a header and one row"),
                ("t_s,x_px,y_px\n1,1,2\n2,3,4\n", "the first waypoint must be at t_s = 0",
                 "a first row after t_s = 0"),
                ("t_s,x_px,y_px\n0,1,2\n2,3,4\n1,5,6\n", "waypoint 3: t_s must rise",
                 "times out of order"),
                ("", "must be the header t_s,x_px,y_px", "an empty file"),
                ("t_s,x_px,y_px\n0,1," + "x" * (csv.field_size_limit() + 1) + "\n",
                 "cannot read the path file", "a cell larger than the csv reader allows"),
                ("t_s,x_px,y_px\n" + "".join(f"{i * 0.05:g},1,2\n" for i in range(fs.MAX_PATH_WAYPOINTS + 1)),
                 f"more than {fs.MAX_PATH_WAYPOINTS} waypoints", "one waypoint over the limit")):
            p = Path(d) / "p.csv"
            p.write_text(text, encoding="utf-8")
            try:
                read_path_csv(p)
            except ScenarioFileError as exc:
                assert fragment in str(exc), f"{label}: wanted {fragment!r} in:\n{exc}"
                print(f"        rejected {label}: {str(exc).splitlines()[0]}")
            else:
                raise AssertionError(f"{label}: accepted a file it should have refused")
        try:
            read_path_csv(Path(d) / "missing.csv")
        except ScenarioFileError as exc:
            assert "cannot read the path file" in str(exc), exc
        else:
            raise AssertionError("a missing path file was accepted")


def test_a_path_at_the_limit_loads_and_a_dense_path_is_prepared_once():
    """The limit is inclusive; a frame loop does not unpack the whole path on every frame (CodeRabbit, PR 98)."""
    n = fs.MAX_PATH_WAYPOINTS
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "dense.csv"
        p.write_text("t_s,x_px,y_px\n" + "".join(f"{i * 0.05:g},{100 + i % 1500},{200 + i % 1300}\n"
                                                 for i in range(n)), encoding="utf-8")
        sc = path_scenario(p)
    assert len(sc.path_waypoints) == n and sc.duration_s == min(600.0, sc.path_waypoints[-1][0])
    assert fs._path_columns(sc.path_waypoints) is fs._path_columns(sc.path_waypoints), "columns rebuilt per call"
    ts, xs, ys = zip(*sc.path_waypoints)
    for t in (0.0, 0.025, 123.456, sc.path_waypoints[-1][0], 1e6):
        want = (min(max(float(np.interp(t, ts, xs)), 0.0), float(sc.world_width_px)),
                min(max(float(np.interp(t, ts, ys)), 0.0), float(sc.world_height_px)))
        assert fs.path_px(sc, t) == want, (t, fs.path_px(sc, t), want)
    print(f"        {n} waypoints load; path_px matches np.interp on the unpacked path at 5 times")


def test_the_committed_path_example_runs_and_reports_its_five_targets():
    """The example is run as it stands and its result reported, whatever it is: nothing is tuned."""
    sc = load(ROOT / "scenarios" / "user-path" / "user-path-example.json")
    assert sc.motion == "path" and len(sc.path_waypoints) >= 6 and sc.searches
    assert sc.path_waypoints == path_scenario(ROOT / "scenarios" / "user-path-example.csv").path_waypoints
    r = fs.run(sc)
    passed, total = fs.verdict(r)
    assert total == 5 and r["frames"] == int(sc.duration_s * fs.FPS_NOMINAL), (total, r["frames"])
    print("        " + fs.fmt(r))


class AtmosphereScenarioFileTests(unittest.TestCase):
    def test_optional_contrast_and_brightness_keys_load_and_validate(self):
        data = to_dict(fs.scenarios()[0])
        self.assertNotIn("contrast_gain", data["disturbances"])
        self.assertNotIn("brightness_offset", data["disturbances"])
        old = from_dict(data)
        self.assertIsNone(old.contrast_gain)
        self.assertIsNone(old.brightness_offset)
        data["disturbances"].update(contrast_gain=0.55, brightness_offset=-12)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "custom.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            loaded = load(path)
        self.assertEqual((loaded.contrast_gain, loaded.brightness_offset), (0.55, -12.0))
        for key, value, message in (("contrast_gain", 1.01, "disturbances.contrast_gain must be 0.1 to 1.0"),
                                    ("brightness_offset", -51, "disturbances.brightness_offset must be -50.0 to 50.0")):
            invalid = to_dict(fs.scenarios()[0])
            invalid["disturbances"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ScenarioFileError, message):
                from_dict(invalid)



class InitialTargetLocationDefaultTests(unittest.TestCase):
    def test_file_without_initial_location_defaults_to_random(self):
        data = to_dict(fs.scenarios()[0])
        del data["scene"]["initial_target_location"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "no-start.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            loaded = load(path)
        self.assertEqual(loaded.initial_target_location, "random")

    def test_path_file_without_initial_location_starts_at_trajectory(self):
        data = to_dict(fs.scenarios()[0])
        data["target"]["motion"] = "path"
        data["target"]["path_waypoints"] = [[0, 1000, 1000], [1, 1100, 1000]]
        del data["scene"]["initial_target_location"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "path-no-start.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            loaded = load(path)
        self.assertEqual(loaded.initial_target_location, "trajectory")

    def test_every_shipped_file_keeps_its_previous_start_location(self):
        root = ROOT / "scenarios"
        files = sorted(root.rglob("*.json"))
        self.assertEqual(len(files), 14)
        expected = {
            "annexure-default/annexure-default-random-start.json": "random",
            "user-path/user-path-example.json": "trajectory",
            **{p.name: "trajectory" for p in root.glob("*.json")},
        }
        self.assertEqual(set(expected), {p.relative_to(root).as_posix() for p in files})
        for path in files:
            with self.subTest(path=path.relative_to(root).as_posix()):
                self.assertEqual(load(path).initial_target_location,
                                 expected[path.relative_to(root).as_posix()])

def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
