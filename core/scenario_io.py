"""
A scenario is data, not code.

    python -m core.scenario_io --export scenarios/     # write the eleven out
    python -m core.scenario_io --check  scenarios/     # load them back and diff
    python -m core.scenario_io --run    scenarios/baseline-clear-circular.json

Benchmark Performance-1, verbatim: **"Each team will be given few scenarios."**

Until now ours lived in a Python list and the only honest answer to "can you run the one
we describe?" was to edit source code in front of the evaluator. This module makes the
eleven a file format, and makes any file in that format run.

TWO RULES THIS FILE EXISTS TO KEEP
-----------------------------------
1. **One source of truth.** The eleven are exported from `fsoc_spike.scenarios()`, never
   retyped. If the two ever diverge, `core/test_scenario_io.py` fails and says where.
2. **An error names the field and its allowed range.** An evaluator typing a value at a
   finale should read `disturbances.noise_std_dev must be 0 to 20, got 35`, not a
   `KeyError` and a traceback. Every range below is quoted from the annexure's own
   parameter table, and the message carries the quote.

The field names follow the annexure's parameter table rather than our internal attribute
names, so a judge reading one of these files recognises their own document. The mapping
between the two lives in `FIELDS` below and is the only place it exists.
"""

import argparse
import csv
import json
import math
import sys
from pathlib import Path

from .fsoc_spike import (ALL_MOTIONS, ATMOSPHERE, DETECTORS, FPS_NOMINAL, INITIAL_LOCATIONS,
                         MAX_PATH_WAYPOINTS, OPTIONAL_MOTIONS, PLATFORM_MOTIONS, PLATFORM_TRAVEL_PX, SHAPES,
                         SPAWN_MARGIN_PX, TARGETS, USER_MOTIONS, WORLD_PX, Scenario,
                         _platform_unit_path, initial_target_px, run, scenarios)

# Version 2, TASK-A11: `disturbances.platform_motion_px_per_frame` became what its name
# says, a peak rate along a `platform_motion` path. In version 1 the same key was the
# amplitude of an oscillation, which is now `platform_wobble_amplitude_px`. A version 1 file
# still loads, and keeps the meaning it was written with; see _upgrade_v1().
FORMAT_VERSION = 2
READABLE_VERSIONS = (1, 2)


class ScenarioFileError(ValueError):
    """A scenario file that cannot be run, with a message that says which field."""


# ----------------------------------------------------------------------------
# The mapping. Annexure name on the left, our attribute on the right, and the
# limit the annexure puts on it. Nothing else knows both names.
#
#   (section, key, attribute, kind, low, high, annexure quote)
#
# low/high of None means unbounded on that side. `kind` is the constructor used for
# validation and conversion.
# ----------------------------------------------------------------------------
FIELDS = [
    ("target", "motion", "motion", "choice", ALL_MOTIONS,
     'Motion: "Selectable, at least four: Straight Line, Circular, Figure of 8, Random. '
     'Optional: Spiral, Sinusoidal, User-defined"'),
    ("target", "path_waypoints", "path_waypoints", "waypoints", None,
     'Motion "Optional: ... User-defined": with motion "path", [t_s, x_px, y_px] waypoints on the '
     "screen, straight lines between them, the last position held after the last. A file may give "
     "target.path_file instead, a CSV with the columns t_s,x_px,y_px. Ours, not the annexure's."),
    ("target", "shape", "target_shape", "choice", SHAPES,
     'Target Shape: "User-defined. Remarks: Default Square"'),
    ("target", "match_gaussian_flux", "target_flux_match", "bool", None,
     "Ours, not the annexure's. Square only: carry the same total signal as the "
     "Gaussian of this size rather than the same peak. See the Scenario docstring."),
    ("target", "size_px", "spot_px", "float", (5.0, 20.0),
     'Target Size: "5-20 x 5-20 pixels (user-defined). Default 10 x 10"'),
    ("target", "number_of_targets", "n_targets", "int", (1, 8),
     'Number of Targets: "1" mandatory, remark "multiple optional"'),
    ("target", "user_defined_csv", "user_defined_csv", "str", None,
     'Motion: "User-defined" path, loaded from this CSV and added to the analytical motion.'),
    ("target", "distractor_separation_deg", "distractor_sep_deg", "float", (0.0, 4.0),
     "How close a distractor passes the designated target. Ours, not the annexure's."),

    ("disturbances", "atmospheric_condition", "atmosphere", "choice", tuple(ATMOSPHERE),
     'Atmospheric conditions: "Clear, Haze, Fog, Rain, Low light"'),
    ("disturbances", "contrast_gain", "contrast_gain", "float", (0.10, 1.00),
     "User-defined contrast gain; 1.00 means no contrast reduction."),
    ("disturbances", "brightness_offset", "brightness_offset", "float", (-50.0, 50.0),
     "User-defined brightness offset in grey levels on a 0 to 255 scale."),
    ("disturbances", "noise_std_dev", "noise_sigma", "float", (0.0, 20.0),
     'Noise: "Standard deviation up to 20"'),
    ("disturbances", "salt_pepper_fraction", "salt_pepper", "float", (0.0, 0.10),
     'Salt and pepper: "~10% of image"'),
    ("disturbances", "poisson_noise", "poisson", "bool", None,
     'Noise types: "Gaussian, Poisson, Salt and Pepper"'),
    ("disturbances", "camera_jitter_px_per_frame", "jitter_px", "float", (0.0, 20.0),
     'Camera jitter: "up to +/- 20 pixels/frame"'),
    ("disturbances", "platform_motion", "platform_motion", "choice", PLATFORM_MOTIONS,
     'Platform Motion: "User selectable. Default/Mandatory: Linear. Optional: Circular, '
     'random, spiral, figure of 8"'),
    ("disturbances", "platform_motion_px_per_frame", "platform_px", "float", (0.0, 20.0),
     'Platform Motion: "+/- 20 pixels/frame (max.)", the peak rate along the path'),
    ("disturbances", "platform_wobble_amplitude_px", "platform_wobble_px", "float",
     (0.0, 40.0),
     "Ours, not the annexure's: the amplitude of the oscillation two of the eleven use. "
     "0 disables it."),
    ("disturbances", "scintillation_rytov_variance", "scint_rytov", "float", (0.0, 5.0),
     "Ours, not the annexure's. 0 disables scintillation, which is the default."),
    ("disturbances", "scintillation_coherence_time_s", "scint_tau_s", "float", (1e-4, 1.0),
     "Ours, not the annexure's. Intensity coherence time."),

    ("camera", "fov_x_deg", "fov_x_deg", "float", (0.5, 60.0),
     'Camera FOV: "User-defined", remark "Default 4 deg x 3 deg"'),
    ("camera", "screen_width_px", "width", "int", (64, 4096),
     "Sensor width. The annexure's default focal plane array is 640 x 480."),
    ("camera", "screen_height_px", "height", "int", (64, 4096),
     "Sensor height. The annexure's default focal plane array is 640 x 480."),
    ("camera", "max_pan_tilt_speed_deg_s", "max_slew_deg_s", "float", (5.0, 10.0),
     'Max Pan/Tilt Speed: "5-10 deg/sec", remark "Default 5 deg/sec"'),

    ("run", "duration_s", "duration_s", "float", (0.1, 600.0),
     "How long the scenario runs. Ours; the annexure does not fix it."),
    ("run", "induce_loss_at_s", "induce_loss_at_s", "float", (-1.0, 600.0),
     "Forced occlusion, so re-acquisition time is measurable. Negative disables it."),
    ("run", "seed", "seed", "int", (0, 2 ** 31 - 1),
     "Random seed. The reason two runs of the same file give the same numbers."),
    ("run", "detector", "detector", "choice", DETECTORS,
     'Ours. The annexure says "AI methods (if used)": "learned" runs the learned spot '
     'scorer (core/ai_scorer.py) in the loop, "classical" the median/MAD detector.'),

    # TASK-A14. The screen the camera looks at, NOT the sensor: camera.screen_width_px and
    # camera.screen_height_px above are the focal plane array, 640 x 480, and keep their names.
    ("scene", "world_width_px", "world_width_px", "int", (WORLD_PX, 20000),
     'Screen Size (min.): "2000 x 2000 pixels". The virtual screen the camera looks at, in pixels '
     "of the tracking field (12.5 deg across at the default); not camera.screen_width_px, the "
     "sensor."),
    ("scene", "world_height_px", "world_height_px", "int", (WORLD_PX, 20000),
     'Screen Size (min.): "2000 x 2000 pixels". Its height; not camera.screen_height_px, the '
     "sensor."),
    ("scene", "initial_target_location", "initial_target_location", "location",
     INITIAL_LOCATIONS,
     'Initial Target Location: "User-defined, Default: Random". "random", or [x, y] in screen '
     'pixels, and the run searches for it first; or "trajectory", where the motion\'s own path '
     "starts, within 1.6 deg of the centre, as in every file before TASK-A14. Initial Camera "
     'Position: "Centre of the Screen", always.'),
]

SECTIONS = ("target", "disturbances", "camera", "run", "scene")

# Fields a hand-written file may leave out, with the value used when it does.
#
# Everything the annexure's parameter table names stays REQUIRED, because a scenario that
# silently defaults the noise level or the field of view is not the scenario anybody
# described. This is only for knobs that are ours: an evaluator writing a file should not
# have to take a position on how we scale a square against a Gaussian.
OPTIONAL_WITH_DEFAULT = {
    ("target", "user_defined_csv"): "",
    ("target", "match_gaussian_flux"): False,
    ("disturbances", "platform_wobble_amplitude_px"): 0.0,
    ("disturbances", "contrast_gain"): None,
    ("disturbances", "brightness_offset"): None,
    # TASK-A15. Optional, so every file written before it loads unchanged, as version 2.
    ("run", "detector"): "classical",
    # TASK-A32. The annexure's default location is random. A path motion starts at its first
    # waypoint, so the omitted-key case keeps trajectory for that motion below.
    ("scene", "world_width_px"): WORLD_PX,
    ("scene", "world_height_px"): WORLD_PX,
    ("scene", "initial_target_location"): "random",
    # TASK-A29. Only a "path" scenario has waypoints; every file written before it loads unchanged.
    ("target", "path_waypoints"): None,
}


def _upgrade_v1(d, source):
    """A version 1 file as version 2, with the meaning it was written with.

    Version 1's `platform_motion_px_per_frame` drove the oscillation that is now
    `platform_wobble_amplitude_px`, in pixels of amplitude despite its name. Reading it as
    the new rate would silently turn a 3.35 px/frame wobble into a 20 px/frame sweep, so it
    is moved to the key that says what it always did, and the change is printed.
    """
    d = {**d, "format_version": FORMAT_VERSION}
    dist = dict(d.get("disturbances", {})) if isinstance(d.get("disturbances"), dict) else {}
    if "platform_motion_px_per_frame" in dist:
        amp = dist.pop("platform_motion_px_per_frame")
        dist["platform_wobble_amplitude_px"] = amp
        dist["platform_motion_px_per_frame"] = 0.0
        dist.setdefault("platform_motion", "linear")
        if amp:
            print(f"note: {source} is format_version 1, whose platform_motion_px_per_frame "
                  f"was the amplitude of an oscillation. Read as "
                  f"platform_wobble_amplitude_px = {amp}; the annexure's platform rate is "
                  f"0 in this file. Format 2 names both.", file=sys.stderr)
    d["disturbances"] = dist
    return d


def _fail(msg):
    raise ScenarioFileError(msg)


def _check_waypoints(rows, where):
    """`rows` as a tuple of (t_s, x_px, y_px) float triples, or a ScenarioFileError naming `where`.

    At least two waypoints, finite numbers, the first at t_s = 0 and the times strictly rising, so
    a position is defined at every time and there is no time before the first waypoint. An x or y
    off the screen is not an error here: the run clamps it.
    """
    if not isinstance(rows, (list, tuple)) or len(rows) < 2:
        _fail(f"{where} needs at least 2 waypoints [t_s, x_px, y_px], got {str(rows)[:80]}")
    if len(rows) > MAX_PATH_WAYPOINTS:
        _fail(f"{where} has {len(rows)} waypoints and at most {MAX_PATH_WAYPOINTS} are read: "
              f"positions between waypoints are interpolated, so keep the corners of the path")
    out = []
    for i, row in enumerate(rows, 1):
        ok = (isinstance(row, (list, tuple)) and len(row) == 3
              and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                      and math.isfinite(v) for v in row))
        if not ok:
            _fail(f"{where} waypoint {i} must be three finite numbers [t_s, x_px, y_px], "
                  f"got {str(row)[:80]}")
        if not out and row[0] != 0:
            _fail(f"{where} waypoint 1: the first waypoint must be at t_s = 0, got {row[0]:g}")
        if out and row[0] <= out[-1][0]:
            _fail(f"{where} waypoint {i}: t_s must rise, got {row[0]:g} after {out[-1][0]:g}")
        out.append(tuple(float(v) for v in row))
    return tuple(out)


def read_path_csv(path):
    """The waypoints in a CSV with the header t_s,x_px,y_px, as `_check_waypoints` returns them.

    Blank lines are skipped. An unreadable file, a wrong header, a cell that is not a number or
    more than MAX_PATH_WAYPOINTS waypoints (the file is not read past them) is a ScenarioFileError
    naming the file and the line.
    """
    path = Path(path)
    table = []
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            for n, row in enumerate(csv.reader(f), 1):
                if any(c.strip() for c in row):
                    table.append((n, row))
                    if len(table) > MAX_PATH_WAYPOINTS + 1:              # the header is not a waypoint
                        _fail(f"{path} line {n}: more than {MAX_PATH_WAYPOINTS} waypoints, and at most "
                              f"{MAX_PATH_WAYPOINTS} are read: positions between waypoints are "
                              f"interpolated, so keep the corners of the path")
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        _fail(f"cannot read the path file {path}: {exc}")
    if not table or [c.strip().lower() for c in table[0][1]] != ["t_s", "x_px", "y_px"]:
        _fail(f"{path}: the first line must be the header t_s,x_px,y_px")
    rows = []
    for n, row in table[1:]:
        try:
            rows.append([float(c) for c in row])
        except ValueError:
            _fail(f"{path} line {n}: t_s, x_px and y_px must be numbers, got {','.join(row)[:80]}")
    return _check_waypoints(rows, str(path))


def path_scenario(csv_path):
    """A scenario that runs the path in `csv_path`, the annexure's other defaults, for the window.

    It lasts 20 s, the length of the twelve, or until the path's last waypoint if that is later.
    """
    csv_path = Path(csv_path)
    waypoints = read_path_csv(csv_path)
    return Scenario(f"user path: {csv_path.name}", motion="path", path_waypoints=waypoints,
                    duration_s=min(600.0, max(20.0, waypoints[-1][0])))


def _check_one(section, key, attr, kind, limit, note, value):
    """Validate one value and return it converted, or raise naming the field."""
    where = f"{section}.{key}"

    if kind == "waypoints":
        return _check_waypoints(value, where)

    if kind == "bool":
        if not isinstance(value, bool):
            _fail(f"{where} must be true or false, got {value!r}\n    annexure: {note}")
        return value

    if kind == "str":
        if not isinstance(value, str):
            _fail(f"{where} must be a string, got {value!r}\n    annexure: {note}")
        return value

    if kind == "choice":
        if value not in limit:
            _fail(f"{where} must be one of {', '.join(sorted(limit))}, got {value!r}"
                  f"\n    annexure: {note}")
        return value

    if kind == "location":
        # a name, or [x, y]: whether the point is on the screen is checked once both screen
        # dimensions are known, in from_dict()
        if isinstance(value, str) and value in limit:
            return value
        if (isinstance(value, list) and len(value) == 2
                and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)):
            return (float(value[0]), float(value[1]))
        _fail(f"{where} must be {' or '.join(repr(v) for v in limit)}, or [x, y] in screen "
              f"pixels, got {value!r}\n    annexure: {note}")

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{where} must be a number, got {value!r}\n    annexure: {note}")

    lo, hi = limit
    if not (lo <= value <= hi):
        _fail(f"{where} must be {lo} to {hi}, got {value}\n    annexure: {note}")

    if kind == "int":
        if float(value) != int(value):
            _fail(f"{where} must be a whole number, got {value}\n    annexure: {note}")
        return int(value)
    return float(value)


def to_dict(sc: Scenario):
    """A Scenario as the file format. The inverse of `from_dict`."""
    out = {"format_version": FORMAT_VERSION, "name": sc.name}
    for section in SECTIONS:
        out[section] = {}
    for section, key, attr, kind, limit, note in FIELDS:
        value = getattr(sc, attr)
        if kind == "waypoints" and value is None:
            continue    # only a path scenario has any waypoints
        if attr in ("contrast_gain", "brightness_offset") and value is None:
            continue
        out[section][key] = value
    return out


def from_dict(d, source="<dict>", base=None):
    """A Scenario from the file format, or `ScenarioFileError` naming the field.

    An omitted start is random, except with motion "path", where it starts at its first waypoint.
    `base` is the folder a relative target.path_file is read from, the file's own.
    """
    if not isinstance(d, dict):
        _fail(f"{source}: the file must contain a JSON object, got {type(d).__name__}")

    # Required and strictly an integer. Python treats True == 1 and 1.0 == 1, so a file
    # saying "format_version": true would otherwise be accepted as version 1, and a
    # version field that accepts anything is not a version field.
    readable = " and ".join(str(v) for v in READABLE_VERSIONS)
    if "format_version" not in d:
        _fail(f"{source}: format_version is required, and this build reads versions "
              f"{readable}")
    version = d["format_version"]
    if type(version) is not int:
        _fail(f"{source}: format_version must be a whole number, got {version!r}")
    if version not in READABLE_VERSIONS:
        _fail(f"{source}: format_version {version} is not supported, "
              f"this build reads versions {readable}")
    if version == 1:
        d = _upgrade_v1(d, source)

    name = d.get("name")
    if not isinstance(name, str) or not name.strip():
        _fail(f"{source}: name is required and must be a non-empty string")

    known_top = {"format_version", "name", *SECTIONS}
    extra_top = sorted(set(d) - known_top)
    if extra_top:
        _fail(f"{source}: unknown top-level field(s) {', '.join(extra_top)}. "
              f"Allowed: {', '.join(sorted(known_top))}")

    kwargs = {"name": name}
    for section in SECTIONS:
        body = d.get(section, {})
        if not isinstance(body, dict):
            _fail(f"{source}: {section} must be an object, got {type(body).__name__}")
        allowed = {k for s, k, *_ in FIELDS if s == section}
        if section == "target":
            allowed.add("path_file")        # read below into path_waypoints
        extra = sorted(set(body) - allowed)
        if extra:
            _fail(f"{source}: unknown field(s) in {section}: {', '.join(extra)}. "
                  f"Allowed there: {', '.join(sorted(allowed))}")

    target = d.get("target", {})
    if "path_file" in target:
        if "path_waypoints" in target:
            _fail(f"{source}: give target.path_file or target.path_waypoints, not both")
        if not isinstance(target["path_file"], str):
            _fail(f"{source}: target.path_file must be a file name, got {target['path_file']!r}")
        csv_file = Path(target["path_file"])
        if base is not None and not csv_file.is_absolute():
            csv_file = Path(base) / csv_file
        d = {**d, "target": {**{k: v for k, v in target.items() if k != "path_file"},
                             "path_waypoints": read_path_csv(csv_file)}}

    missing = []
    for section, key, attr, kind, limit, note in FIELDS:
        body = d.get(section, {})
        if key not in body:
            if (section, key) in OPTIONAL_WITH_DEFAULT:
                default = OPTIONAL_WITH_DEFAULT[(section, key)]
                if ((section, key) == ("scene", "initial_target_location")
                        and kwargs.get("motion") == "path"):
                    default = "trajectory"
                kwargs[attr] = default
            else:
                missing.append(f"{section}.{key}")
            continue
        kwargs[attr] = _check_one(section, key, attr, kind, limit, note, body[key])
    if missing:
        _fail(f"{source}: missing required field(s): {', '.join(missing)}")

    loc = kwargs["initial_target_location"]
    if isinstance(loc, tuple):
        for v, size, axis in zip(loc, (kwargs["world_width_px"], kwargs["world_height_px"]), "xy"):
            if not SPAWN_MARGIN_PX <= v <= size - SPAWN_MARGIN_PX:
                _fail(f"{source}: scene.initial_target_location {axis} must be "
                      f"{SPAWN_MARGIN_PX} to {size - SPAWN_MARGIN_PX} on a {size} px screen, "
                      f"got {v:g}: a target starts at least {SPAWN_MARGIN_PX} px inside the screen")

    # TASK-A29: waypoints go with motion "path" and with nothing else, and a path starts the
    # target itself, so it takes no other start.
    if kwargs["motion"] == "path" and kwargs["path_waypoints"] is None:
        _fail(f'{source}: target.motion "path" needs target.path_file or target.path_waypoints')
    if kwargs["motion"] != "path" and kwargs["path_waypoints"] is not None:
        _fail(f'{source}: target.path_file and target.path_waypoints go with target.motion "path", '
              f"not {kwargs['motion']!r}")
    if kwargs["motion"] == "path" and kwargs["user_defined_csv"]:
        _fail(f'{source}: target.user_defined_csv goes with target.motion "user-defined", not "path": '
              f"a path follows its own waypoints and would ignore the per-frame offsets")
    if kwargs["motion"] == "path" and loc != "trajectory":
        _fail(f'{source}: scene.initial_target_location must be "trajectory" (or left out) with '
              f'target.motion "path": the path starts the target at its first waypoint')

    if kwargs["motion"] == "user-defined" and not kwargs["user_defined_csv"]:
        _fail(f"{source}: target.motion is user-defined, so target.user_defined_csv must name the "
              f"CSV of per-frame beacon offsets (one header row, then two columns, in degrees)")

    # Square pixels. deg/px is derived from the horizontal FOV and the width, so a
    # height that does not match would silently make the vertical scale wrong.
    sc = Scenario(**kwargs)
    return sc


#: Angular half-amplitude reached by each trajectory in `beacon_truth()`, in degrees.
#: Fixed for the closed trajectories; computed for the two that sweep.
_FIXED_HALF_AMPLITUDE_DEG = {
    "circular": (1.2, 0.84),
    "figure8": (1.2, 0.84),
    "random": (1.6, 1.1),
    "spiral": (1.44, 1.01),
}

#: Elevation amplitude of the two motions whose azimuth is a linear sweep.
_SWEEP_ELEVATION_DEG = {"straight": 0.35, "sinusoidal": 0.9}


def trajectory_half_amplitude(sc: Scenario):
    """How far from boresight this scenario's trajectory actually goes.

    `straight` and `sinusoidal` sweep azimuth linearly, `-1.5 + 0.15 t`, so how far they
    reach depends on how long the run is: 1.5 deg at the default 20 s, 3.0 deg at 40 s.
    A fixed number here was right for the eleven and wrong for anything longer, which
    would have silently withheld the field-of-view warning from exactly the long scenario
    that most needed it.
    """
    if sc.motion in _FIXED_HALF_AMPLITUDE_DEG:
        return _FIXED_HALF_AMPLITUDE_DEG[sc.motion]
    if sc.motion in _SWEEP_ELEVATION_DEG:
        reach = max(1.5, abs(-1.5 + 0.15 * sc.duration_s))
        return (reach, _SWEEP_ELEVATION_DEG[sc.motion])
    return (0.0, 0.0)


def geometry_warnings(sc: Scenario):
    """Things that will run but will not behave, said before the run rather than after.

    A scenario is legal and still physically awkward. The one that matters: a field of
    view narrower than the beacon's own trajectory. The target is then outside the frame
    whenever the pointing loop is not holding it, and the loop only runs while locked.

    Measured, figure-of-eight at 800x600, 6 s, forced dropout at 3 s, seed 42:

                                            mean     p95     max   loss
        before TASK-A11
        4.0 deg field, trajectory fits      1.15    4.29   28.13
        2.0 deg field, trajectory does not  3.21   20.71   62.67
        since TASK-A11 (the tracker keeps a turning target, and widens its search while
        it has none)
        4.0 deg field, trajectory fits      0.56    3.06   14.51  14.44%
        2.0 deg field, trajectory does not  0.90    0.87   29.34  14.44%

    So it degrades rather than collapses. Before A11 the cost was in the tail, p95 about
    five times worse. Since A11 the tail is not worse; the worst frame is, twice the wide
    field's, and the mean is 1.6 times. Loss and re-acquisition are identical either way.

    This is a warning and not an error on purpose. A steering camera is allowed to follow
    a target beyond its instantaneous field of view; that is what a pointing system is
    for. An evaluator who asks for it should get it, with the consequence stated.
    """
    out = []
    amp_x, amp_y = trajectory_half_amplitude(sc)
    # Platform motion carries the target across the image too, as far on each axis as its
    # path actually goes (linear is horizontal only), and the wobble's amplitude on top. The
    # random path's reach depends on the seed; its bound, 1 on each axis, is used.
    reach_x = reach_y = 0.0
    if sc.platform_px > 0:
        if sc.platform_motion == "random":
            reach_x = reach_y = 1.0
        else:
            pts = [_platform_unit_path(sc.platform_motion, i / 400) for i in range(400)]
            reach_x = max(abs(x) for x, _ in pts)
            reach_y = max(abs(y) for _, y in pts)
    amp_x += (PLATFORM_TRAVEL_PX * reach_x + sc.platform_wobble_px) * sc.deg_per_px
    amp_y += (PLATFORM_TRAVEL_PX * reach_y + sc.platform_wobble_px) * sc.deg_per_px
    half_x = sc.fov_x_deg / 2.0
    half_y = sc.fov_x_deg / 2.0 * sc.height / sc.width
    if amp_x > half_x or amp_y > half_y:
        out.append(
            f"the {sc.motion} trajectory reaches {amp_x:.2f} x {amp_y:.2f} deg from "
            f"boresight and this field of view is {half_x:.2f} x {half_y:.2f} deg, so "
            f"the target leaves the frame whenever the pointing loop is not holding it. "
            f"Expect the worst frames to degrade: in a measured case the largest error "
            f"doubled, 14.51 px to 29.34 px, and the mean rose from 0.56 to 0.90 px. "
            f"The run still completes.")
    px_per_frame = sc.max_slew_deg_s / FPS_NOMINAL / sc.deg_per_px
    if px_per_frame < 4.0:
        out.append(
            f"the slew cap gives only {px_per_frame:.1f} px/frame of correction at this "
            f"angular scale, so the loop may not keep up with the target")
    if sc.spot_px < 5.0 or sc.spot_px > 20.0:
        out.append(f"target size {sc.spot_px} px is outside the annexure's 5 to 20")
    return out


def dump(sc: Scenario, path):
    path = Path(path)
    path.write_text(json.dumps(to_dict(sc), indent=2) + "\n", encoding="utf-8")
    return path


def load(path):
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        _fail(f"cannot read {path}: {exc}")
    try:
        d = json.loads(text)
    except json.JSONDecodeError as exc:
        _fail(f"{path} is not valid JSON: line {exc.lineno}, column {exc.colno}: {exc.msg}")
    sc = from_dict(d, source=str(path), base=path.parent)
    # A relative CSV path names a file next to the scenario file, wherever the command runs from.
    # A path that is not there stays as written, so a working-directory-relative path still works.
    offsets_csv = sc.user_defined_csv
    if offsets_csv and not Path(offsets_csv).is_absolute() and (path.parent / offsets_csv).is_file():
        sc.user_defined_csv = str(path.parent / offsets_csv)
    return sc


def _slug(name):
    keep = [c.lower() if c.isalnum() else "-" for c in name]
    out = "".join(keep)
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")


def export_all(outdir):
    """Write the eleven, generated from `scenarios()` and never retyped."""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    written = []
    for sc in scenarios():
        written.append(dump(sc, outdir / f"{_slug(sc.name)}.json"))
    return written


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--export", metavar="DIR", help="write the eleven as files")
    g.add_argument("--check", metavar="DIR", help="load files back and diff against code")
    g.add_argument("--run", metavar="FILE", help="load one file and run it")
    args = ap.parse_args(argv)

    if args.export:
        for p in export_all(args.export):
            print(f"wrote {p}")
        return 0

    if args.check:
        bad = 0
        for sc in scenarios():
            p = Path(args.check) / f"{_slug(sc.name)}.json"
            loaded = load(p)
            if loaded != sc:
                bad += 1
                print(f"DIFFERS  {p.name}")
                for f in sc.__dataclass_fields__:
                    a, b = getattr(sc, f), getattr(loaded, f)
                    if a != b:
                        print(f"           {f}: code={a!r} file={b!r}")
            else:
                print(f"ok       {p.name}")
        print(f"\n{len(scenarios()) - bad} of {len(scenarios())} identical")
        return 1 if bad else 0

    sc = load(args.run)
    optional = (" (an optional motion, not one of the mandatory four)"
                if sc.motion in OPTIONAL_MOTIONS else
                " (the annexure's user-defined motion)" if sc.motion in USER_MOTIONS else "")
    print(f"loaded {sc.name} from {args.run}")
    print(f"  motion {sc.motion}{optional}, target {sc.target_shape} "
          f"{sc.spot_px:g} px, sensor {sc.width}x{sc.height} over {sc.fov_x_deg:g} deg")
    start = initial_target_px(sc)
    if start is not None:
        # TASK-A14: where the target starts, in screen pixels and in angle, printed before the
        # run so a random start is on record whatever the run does
        how = ("random" if sc.initial_target_location == "random" else
               "the path's first waypoint" if sc.motion == "path" else "given")
        az = (start[0] - sc.world_width_px / 2.0) * sc.deg_per_px
        el = (start[1] - sc.world_height_px / 2.0) * sc.deg_per_px
        print(f"  screen {sc.world_width_px}x{sc.world_height_px} px, camera at its centre; "
              f"target starts at ({start[0]:.1f}, {start[1]:.1f}) px, {how}, "
              f"({az:+.3f}, {el:+.3f}) deg; the run searches for it first")
    for w in geometry_warnings(sc):
        print(f"  WARNING: {w}")
    r = run(sc)
    print(f"  acquisition  {'never' if r['acq_s'] is None else format(r['acq_s'], '.3f')} s")
    print(f"  error mean   {r['err_mean_px']:.5f} px")
    print(f"  error p95    {r['err_p95_px']:.5f} px")
    print(f"  error max    {r['err_max_px']:.5f} px")
    print(f"  loss         {r['loss_pct']:.5f} %")
    print(f"  re-acquire   {'never' if r['reacq_s'] is None else format(r['reacq_s'], '.3f')} s")
    # TASK-A24: the pair the verdict scores; the two lines above are the strict ones
    lv, rv = r["loss_visible_pct"], r["reacq_from_reappearance_s"]
    print(f"  loss while visible       {'none' if lv is None else format(lv, '.5f') + ' %'}")
    print(f"  re-acquire, reappearance {'none' if rv is None else format(rv, '.3f') + ' s'}")
    # Two different numbers, and conflating them is an easy mistake to make in a hurry.
    # Processing Speed is the scored target at 20 FPS; the 30 fps nominal rate is the
    # simulated camera's own cadence and is not a throughput requirement.
    print(f"  throughput   {r['fps']:.1f} FPS, ISRO Processing Speed target "
          f"{TARGETS['fps']:.0f}, camera rate {FPS_NOMINAL:.0f} fps")
    return 0


if __name__ == "__main__":
    # A bad file must produce the one-line message this module exists to produce, not a
    # traceback with that message at the bottom of it. Every error raised here already
    # names its field and its allowed range; wrapping the exit is what gets that in front
    # of an evaluator instead of a stack trace.
    try:
        sys.exit(main())
    except ScenarioFileError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
