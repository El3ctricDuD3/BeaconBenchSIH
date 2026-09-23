"""Self-check for scenario files, the Benchmark Performance-1 "given few scenarios" path.

    python core/test_scenario_io.py

The expensive proof, that a loaded scenario reproduces the committed baseline to the last
decimal, is done on two scenarios rather than eleven: the eleven take five minutes and
`verify.py` already runs them from code every time. What matters here is that the loader
is faithful, and dataclass equality across all eleven proves that instantly, because the
simulation is a deterministic function of the Scenario.
"""

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core.fsoc_spike as fs  # noqa: E402
from core.scenario_io import (  # noqa: E402
    FIELDS, ScenarioFileError, dump, export_all, from_dict, geometry_warnings, load,
    to_dict,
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
        assert len(written) == 11, f"expected 11 files, wrote {len(written)}"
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
        del d[section][key]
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
    d["format_version"] = 2
    _expect(d, "is not supported", "a version from the future")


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


def test_impulse_noise_below_the_annexure_maximum_is_a_boundary_we_had_not_characterised():
    """The first scenario we did not author found a failure our published grid understates.

    Our published impulse-noise result is `salt&pepper 10% (annexure max)`: the annexure's
    maximum density, in clear air, at **11.68 px**. It already misses the 10 px target and
    we publish it as a miss.

    A fifth of that density, 2%, in rain with noise 15 and Poisson, on an 800x600 camera at
    8 deg/s, goes to **263.79 px**. Isolated by changing ONE thing at a time:

        as written, 800x600, 8 deg/s, rain        err 263.79  sat 24.7%
        no salt and pepper                        err   3.16  sat  0.6%   <- rescues it
        no Poisson                                err 109.60  sat 14.5%
        clear air instead of rain                 err 214.99  sat 31.7%
        640x480, 8 deg/s    (the sensor alone)    err 232.06  sat 40.5%
        800x600, 5 deg/s    (the slew cap alone)  err 132.59  sat 27.3%
        640x480, 5 deg/s    (the default camera)  err 312.86  sat 48.5%

    What this supports, and only this: the impulse noise is necessary, since removing it
    alone takes the run to 3.16 px, and no other single change rescues it.

    CORRECTED 2026-09-23. An earlier version of this docstring drew two conclusions the
    table does not support, and lane C refused to publish either (#23):

      * "It is not the geometry: the default 640x480 sensor is worse." The 312.86 px row
        it relied on changed the slew cap as well as the sensor. The sensor alone gives
        232.06 px, which is BETTER than 800x600, not worse.
      * "What decides the outcome is how much contrast the atmosphere has removed." In
        clear air it still fails, at 214.99 px, and saturation rises. Contrast is not
        what decides it.

    Which combination makes it fatal is not isolated. Recorded, not fixed: fixing it is a
    detector change and belongs in its own task with its own measurement.
    """
    base = dict(motion="figure8", atmosphere="rain", noise_sigma=15.0, salt_pepper=0.02,
                poisson=True, jitter_px=6.0, platform_px=4.0, spot_px=7.0,
                duration_s=6.0, induce_loss_at_s=3.0, seed=42, fov_x_deg=4.0,
                width=800, height=600, max_slew_deg_s=8.0)
    hard = fs.run(fs.Scenario("as written", **base))
    clean = fs.run(fs.Scenario("no impulse noise", **{**base, "salt_pepper": 0.0}))
    sensor = fs.run(fs.Scenario("sensor alone", **{**base, "width": 640, "height": 480}))
    clear = fs.run(fs.Scenario("clear air", **{**base, "atmosphere": "clear"}))

    assert clean["err_mean_px"] < 10.0, clean["err_mean_px"]
    assert hard["err_mean_px"] > 100.0, (
        f"this is published as a failure boundary at 263.79 px and it came back at "
        f"{hard['err_mean_px']:.2f} px. If something improved, re-measure and rewrite "
        f"the docstring; do not delete the test.")
    # The two corrections, held as assertions so the wrong reading cannot come back.
    assert sensor["err_mean_px"] < hard["err_mean_px"], (
        "the 640x480 sensor on its own is supposed to be better than 800x600 here")
    assert clear["err_mean_px"] > 100.0, (
        "clear air is supposed to still fail; if it does not, contrast may matter after all")
    print(f"        2% impulse noise: {clean['err_mean_px']:.2f} px without it, "
          f"{hard['err_mean_px']:.2f} with it; sensor alone {sensor['err_mean_px']:.2f}, "
          f"clear air {clear['err_mean_px']:.2f}")


def test_a_field_of_view_narrower_than_the_trajectory_is_warned_about():
    """A published boundary, not a bug. Say it before the run, not after.

    At a 2 degree field the beacon's own +/-1.2 by 0.84 degree path does not fit, so the
    target is outside the frame whenever the pointing loop is not holding it. It degrades
    rather than collapses, and the degradation is in the tail: p95 roughly five times
    worse, the mean barely moved. The loader says so before the run, because an evaluator
    watching only the mean would conclude the narrow field cost us nothing.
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
    assert narrow["err_p95_px"] > 2.0 * wide["err_p95_px"], (
        f"the warning claims a several-fold tail penalty and there was none: "
        f"p95 {narrow['err_p95_px']:.2f} narrow vs {wide['err_p95_px']:.2f} wide. "
        f"Re-measure before trusting the warning text.")
    print(f"        measured: p95 {wide['err_p95_px']:.2f} px at 4 deg, "
          f"{narrow['err_p95_px']:.2f} px at 2 deg, "
          f"mean only {wide['err_mean_px']:.2f} to {narrow['err_mean_px']:.2f}")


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
        if k == "fps":
            continue                       # throughput moves with machine load
        a, b = want[k], got[k]
        if isinstance(a, float) and isinstance(b, float):
            assert abs(a - b) < 1e-12, f"{k}: run()={a} trace()={b}"
        else:
            assert a == b, f"{k}: run()={a} trace()={b}"
    print(f"        960x720 at 6 deg: the two loops agree on all "
          f"{len(want) - 1} reported values")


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


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")
    print(f"\n{len(tests)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
