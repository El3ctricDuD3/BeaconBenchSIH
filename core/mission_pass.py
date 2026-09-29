"""LEO-pass mission scenario (TASK-A27): one satellite pass turned into a per-frame beacon offset.

Run from the repository root:

    python -m core.mission_pass            # print the mission numbers, write nothing
    python -m core.mission_pass --write    # also write baseline/mission_pass.csv, mission_pass.json,
                                           # mission_pass_result.json and figures/mission_pass.png

Every number this module prints or writes is produced by this file and by nothing else.

The model: analytic two-body geometry in NumPy (no SGP4, no TLE, no download)
- A circular orbit at a stated altitude and inclination around a spherical, rotating Earth. J2 and
  drag are ignored for the few minutes of one pass.
- A ground station at a stated latitude, longitude 0, on the same sphere.
- THE PASS IS OVERHEAD. The orbit's node is chosen so that the ground track passes exactly over
  the station at closest approach. At t = 0 the satellite is at the station's zenith: elevation
  90 deg, slant range equal to the orbit altitude, which is the shortest range any pass can have.
  (An earlier revision took the argument of latitude from the station latitude but left the node
  at 0. The satellite was then 1.674 deg of arc from the station at t = 0, at elevation 69.7 deg
  and slant range 583 km, not overhead. core/test_mission_pass.py keeps that error as a control.)
- Coarse pointing is open loop from the predicted orbit, so the camera sees a residual. The
  prediction is late by the ephemeris timing error, which leaves the beacon ahead of the boresight
  along its direction of motion by (line-of-sight angular rate) x (timing error). The rate is the
  one seen from the station on the turning Earth. It is a rate on the sky, taken from the
  line-of-sight unit vector, not the rate of the azimuth angle: azimuth is undefined at zenith.
- The residual is resolved in the pass's own image axes: horizontal is the direction the beacon
  moves across the sky at closest approach, vertical is across it. An altazimuth mount would need
  an unbounded azimuth rate at the zenith of an overhead pass, so it is not assumed; these axes
  stay smooth through zenith. The CSV keeps the scenario file's column names, az_offset_deg
  (horizontal image axis) and el_offset_deg (vertical image axis).
- The tracker runs on the 20 s around closest approach. That is where the slant range is shortest
  and the line-of-sight rate is at its peak, so it is the hardest 20 s of the pass.
  baseline/mission_pass_result.json gives the time of the peak.

The numbers (definitions are repeated in the result JSON)
- Pointing error: the beacon's offset from the camera's optical axis in each locked frame, from the
  scene's own truth, with the axis following the tracker in the closed loop. The transmit beam is
  taken to share the axis, with no point-ahead. It starts at the open-loop residual (about 64 px)
  and the loop pulls it in: pull_in_s is the time until it stays inside the hand-over range. The
  pointing_error_hold and pointing_loss numbers are over the frames after that.
- Tracker error: the benchmark's own metric, the tracker's position against the beacon's true
  position. It is the measurement error, reported beside the pointing error and much smaller.
  Microradians are pixels x URAD_PER_PX, the annexure sensor's 640 px over 4 deg.
- Handover share: frames with pointing error <= HANDOVER_URAD, divided by ALL frames of the window.
  A frame without a lock counts as outside the range. The share of locked frames is given too.
- Pointing loss of a Gaussian beam: L = exp(-2 (error / divergence)^2), in dB as -10 log10 L. The
  divergence is the 1/e^2 intensity half-angle, so this is the beam's intensity profile
  I(theta) = I0 exp(-2 theta^2 / divergence^2) read at the pointing error.
- Time in beam: frames with pointing error <= divergence, divided by the frame rate.
- There is no absolute link margin: no transmit power or receiver sensitivity is modelled. The
  pointing loss is the term that comes off a link margin.
"""
import argparse
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from core.fsoc_spike import FPS_NOMINAL, URAD_PER_PX, Scenario, SceneFrameSource, run
from core.scenario_io import dump, load

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "baseline"
CSV_NAME = "mission_pass.csv"          # next to mission_pass.json, which is what load() resolves
JSON_NAME = "mission_pass.json"
RESULT_NAME = "mission_pass_result.json"

ASSUMED = "assumed example value"
JPL_PHYS = "https://ssd.jpl.nasa.gov/planets/phys_par.html"
JPL_ASTRO = "https://ssd.jpl.nasa.gov/astro_par.html"

#: name: (value, unit, source). The one place a constant is written, so the code, the JSON and the
#: sources cannot drift apart. A source is a public page that states the value, or the words
#: "assumed example value". No value here is cited from memory.
PARAMETERS = {
    "earth_mean_radius": (6371.0084, "km",
                          f"{JPL_PHYS} : Earth row, Mean Radius (km), 6371.0084"),
    "earth_gm": (398600.435507, "km^3 s^-2",
                 f"{JPL_ASTRO} : Planetary Masses, JPL planetary ephemeris DE440, "
                 f"GM (km3 s-2), Earth 398600.435507"),
    "earth_sidereal_rotation_period": (0.99726968, "d",
                                       f"{JPL_PHYS} : Earth row, Sidereal Rotation Period (d), "
                                       f"0.99726968"),
    "orbit_altitude": (550.0, "km", ASSUMED),
    "orbit_inclination": (97.4, "deg", ASSUMED),
    "station_latitude": (13.0, "deg", ASSUMED),
    "ephemeris_timing_error": (0.5, "s", ASSUMED),
    "handover_range": (50.0, "urad", ASSUMED),
    "beam_divergence": (100.0, "urad", f"{ASSUMED}; the 1/e^2 intensity half-angle"),
}
EARTH_RADIUS_KM = PARAMETERS["earth_mean_radius"][0]
EARTH_GM_KM3_S2 = PARAMETERS["earth_gm"][0]
EARTH_OMEGA_RAD_S = 2.0 * math.pi / (PARAMETERS["earth_sidereal_rotation_period"][0] * 86400.0)
ALTITUDE_KM = PARAMETERS["orbit_altitude"][0]
INCLINATION_DEG = PARAMETERS["orbit_inclination"][0]
STATION_LAT_DEG = PARAMETERS["station_latitude"][0]
TIMING_ERROR_S = PARAMETERS["ephemeris_timing_error"][0]
HANDOVER_URAD = PARAMETERS["handover_range"][0]
DIVERGENCE_URAD = PARAMETERS["beam_divergence"][0]
WINDOW_S = 20.0


def _orbit_angles(lat_deg, inclination_deg):
    """(latitude, inclination, u0, node) in radians for an ascending pass over the station.

    u0 is the argument of latitude at t = 0, where the satellite crosses the station latitude:
    sin(lat) = sin(inc) sin(u0). A point at argument of latitude u on an orbit with node Omega
    has east longitude Omega + atan2(cos(inc) sin(u), cos(u)) at t = 0, when the Earth-fixed and
    inertial axes coincide. Setting that to the station's longitude, 0, gives the node.
    """
    lat, inc = math.radians(lat_deg), math.radians(inclination_deg)
    if abs(math.sin(lat)) > abs(math.sin(inc)):
        raise ValueError(f"an orbit inclined {inclination_deg:g} deg never reaches latitude "
                         f"{lat_deg:g} deg")
    u0 = math.asin(math.sin(lat) / math.sin(inc))
    node = -math.atan2(math.cos(inc) * math.sin(u0), math.cos(u0))
    return lat, inc, u0, node


def _enu_vector(t, altitude_km, lat_deg, inclination_deg):
    """Station-to-satellite vector (km) in the station's east, north, up axes, shape (3, ...).

    t is seconds from closest approach. The axes turn with the Earth, so this is what a camera on
    the ground sees.
    """
    lat, inc, u0, node = _orbit_angles(lat_deg, inclination_deg)
    r = EARTH_RADIUS_KM + altitude_km
    u = u0 + math.sqrt(EARTH_GM_KM3_S2 / r ** 3) * np.asarray(t, dtype=float)
    xs = r * (math.cos(node) * np.cos(u) - math.sin(node) * np.sin(u) * math.cos(inc))
    ys = r * (math.sin(node) * np.cos(u) + math.cos(node) * np.sin(u) * math.cos(inc))
    zs = r * np.sin(u) * math.sin(inc)
    theta = EARTH_OMEGA_RAD_S * np.asarray(t, dtype=float)   # the station's inertial longitude
    st, ct = np.sin(theta), np.cos(theta)
    sl, cl = math.sin(lat), math.cos(lat)
    dx = xs - EARTH_RADIUS_KM * cl * ct
    dy = ys - EARTH_RADIUS_KM * cl * st
    dz = zs - EARTH_RADIUS_KM * sl
    east = -st * dx + ct * dy
    north = -sl * ct * dx - sl * st * dy + cl * dz
    up = cl * ct * dx + cl * st * dy + sl * dz
    return np.stack([east, north, up])


def calculate_pass_geometry(times, altitude_km=ALTITUDE_KM, lat_deg=STATION_LAT_DEG,
                            inclination_deg=INCLINATION_DEG):
    """The pass as seen from the station, at `times` (seconds from closest approach, t = 0).

    Returns a dict of arrays: t_s; az_deg and el_deg (azimuth from north, elevation); slant_km;
    rate_deg_s, the angular rate of the line of sight on the sky; and rate_along_deg_s and
    rate_cross_deg_s, that rate resolved along the pass's direction of motion at closest
    approach and across it (the image axes of the module docstring). The rates are the central
    difference of the line-of-sight unit vector over 0.01 s either side.
    """
    t = np.atleast_1d(np.asarray(times, dtype=float))
    args = (altitude_km, lat_deg, inclination_deg)
    v = _enu_vector(t, *args)
    slant = np.linalg.norm(v, axis=0)
    los = v / slant

    def unit(tt):
        w = _enu_vector(tt, *args)
        return w / np.linalg.norm(w, axis=0)

    h = 0.01
    dlos = (unit(t + h) - unit(t - h)) / (2.0 * h)             # rad/s, perpendicular to los
    p = (unit(np.array([h])) - unit(np.array([-h])))[:, 0]     # motion at closest approach
    along = p[:, None] - np.sum(p[:, None] * los, axis=0) * los
    along /= np.linalg.norm(along, axis=0)
    cross = np.cross(los, along, axis=0)
    return {
        "t_s": t,
        "az_deg": np.degrees(np.arctan2(v[0], v[1])),
        "el_deg": np.degrees(np.arctan2(v[2], np.hypot(v[0], v[1]))),
        "slant_km": slant,
        "rate_deg_s": np.degrees(np.linalg.norm(dlos, axis=0)),
        "rate_along_deg_s": np.degrees(np.sum(dlos * along, axis=0)),
        "rate_cross_deg_s": np.degrees(np.sum(dlos * cross, axis=0)),
    }


def generate_residual_motion_csv(csv_path, timing_error_s=TIMING_ERROR_S):
    """Write the per-frame beacon offset (degrees) for the WINDOW_S around closest approach.

    Frame i is at t = (i - frames / 2) / FPS_NOMINAL, so closest approach is frame 300 of 600.
    Returns (t, offsets), offsets of shape (frames, 2).
    """
    n = int(WINDOW_S * FPS_NOMINAL)
    t = (np.arange(n) - n // 2) / FPS_NOMINAL
    g = calculate_pass_geometry(t)
    offsets = timing_error_s * np.column_stack((g["rate_along_deg_s"], g["rate_cross_deg_s"]))
    np.savetxt(csv_path, offsets, delimiter=",", header="az_offset_deg,el_offset_deg",
               comments="", fmt="%.9f")
    return t, offsets


def mission_scenario():
    """The scenario the tracker runs: the user-defined path next to it, sensor noise, clear air.

    No forced blackout (a negative induce_loss_at_s disables it). The default one, 0.9 s at
    t = 10 s, would land on closest approach and cap the hand-over share at 95.5% whatever the
    tracker does. The twelve benchmark scenarios are what measure re-acquisition.
    """
    return Scenario(name="LEO Pass Mission (A27)", motion="user-defined",
                    user_defined_csv=CSV_NAME, duration_s=WINDOW_S, atmosphere="clear",
                    platform_motion="linear", platform_px=0.0, noise_sigma=6.0,
                    induce_loss_at_s=-1.0)


class _RecordingSource(SceneFrameSource):
    """A SceneFrameSource that keeps where the beacon truly sat in each frame run() scored.

    run() asks for the truth once per locked frame, when it adds that frame's tracker error, so
    the list lines up with result["errs_px"]. Nothing it renders or returns is changed.
    """

    def __init__(self, sc):
        super().__init__(sc)
        self.truths = []

    def truth(self, t):
        gt = super().truth(t)
        if gt is not None:
            self.truths.append(gt)
        return gt


def run_mission(directory):
    """Write the CSV and the scenario file into `directory`, load that file the way an evaluator
    would, and run the tracker on it.

    Returns (run result, image-axis offsets in degrees, boresight offsets in px). The boresight
    offset is how far the beacon sat from the frame centre in each locked frame.
    """
    directory = Path(directory)
    _, offsets = generate_residual_motion_csv(directory / CSV_NAME)
    dump(mission_scenario(), directory / JSON_NAME)
    sc = load(directory / JSON_NAME)
    src = _RecordingSource(sc)
    r = run(sc, source=src)
    truths = np.asarray(src.truths, dtype=float).reshape(-1, 2)
    boresight_px = np.hypot(truths[:, 0] - sc.width / 2.0, truths[:, 1] - sc.height / 2.0)
    return r, offsets, boresight_px


def _locked_from(r):
    """The first locked frame. run() scores only locked frames, so a lock that was lost part way
    would leave the errors with no time axis; refuse that rather than place them wrongly."""
    n_locked = np.asarray(r["errs_px"]).size
    if n_locked == 0:
        raise RuntimeError("the tracker never locked, so there is no pointing error to report")
    first = int(r["frames"]) - n_locked
    if first != int(round(r["acq_s"] * FPS_NOMINAL)):
        raise RuntimeError("the tracker lost lock during the pass, so its errors cannot be placed "
                           "on the time axis")
    return first


def mission_results(r, offsets, boresight_px):
    """The mission numbers, from run()'s result, the open-loop residual and the boresight offsets."""
    n = int(r["frames"])
    first = _locked_from(r)
    b_urad = boresight_px * URAD_PER_PX
    bad = np.nonzero(b_urad > HANDOVER_URAD)[0]
    settle = int(bad[-1]) + 1 if bad.size else 0     # locked frames before the offset stays in range
    hold_px = boresight_px[settle:]
    hold_urad = b_urad[settle:]
    handover = int(np.count_nonzero(b_urad <= HANDOVER_URAD))
    db_per_unit = 20.0 * math.log10(math.e)          # -10 log10 exp(-2 x^2) = 8.686 x^2
    loss_db = db_per_unit * (hold_urad / DIVERGENCE_URAD) ** 2
    resid_urad = np.hypot(offsets[:, 0], offsets[:, 1]) * math.pi / 180.0 * 1e6
    res = {
        "acquisition_s": r["acq_s"],
        "frames": n,
        "frames_locked": int(b_urad.size),
        "open_loop_residual_max_px": float(resid_urad.max() / URAD_PER_PX),
        "open_loop_residual_max_urad": float(resid_urad.max()),
        "pull_in_s": (first + settle) / FPS_NOMINAL,
        "pointing_error_hold_mean_px": float(hold_px.mean()),
        "pointing_error_hold_mean_urad": float(hold_urad.mean()),
        "pointing_error_hold_p95_px": float(np.percentile(hold_px, 95)),
        "pointing_error_hold_p95_urad": float(np.percentile(hold_urad, 95)),
        "pointing_error_hold_max_px": float(hold_px.max()),
        "pointing_error_hold_max_urad": float(hold_urad.max()),
        "handover_range_urad": HANDOVER_URAD,
        "handover_frames": handover,
        "handover_share": handover / n,
        "handover_share_of_locked_frames": handover / b_urad.size,
        "beam_divergence_urad": DIVERGENCE_URAD,
        "time_in_beam_s": float(np.count_nonzero(b_urad <= DIVERGENCE_URAD)) / FPS_NOMINAL,
        "pointing_loss_db_hold_at_mean_error":
            db_per_unit * (float(hold_urad.mean()) / DIVERGENCE_URAD) ** 2,
        "pointing_loss_db_hold_frame_mean": float(loss_db.mean()),
        "pointing_loss_db_hold_worst_frame": float(loss_db.max()),
        "tracker_error_mean_px": float(r["err_mean_px"]),
        "tracker_error_mean_urad": float(r["err_mean_px"]) * URAD_PER_PX,
        "tracker_error_p95_px": float(r["err_p95_px"]),
        "tracker_error_p95_urad": float(r["err_p95_px"]) * URAD_PER_PX,
        "tracker_error_max_px": float(r["err_max_px"]),
        "tracker_error_max_urad": float(r["err_max_px"]) * URAD_PER_PX,
    }
    return {k: round(v, 6) if isinstance(v, float) else v for k, v in res.items()}


def pass_geometry_summary():
    """The pass in numbers, from the geometry: what the JSON states about which pass this is."""
    lat, inc, u0, node = _orbit_angles(STATION_LAT_DEG, INCLINATION_DEG)
    n = int(WINDOW_S * FPS_NOMINAL)
    t = (np.arange(n) - n // 2) / FPS_NOMINAL
    g = calculate_pass_geometry(t)
    i_max = int(np.argmax(g["rate_deg_s"]))
    out = {
        "kind": "overhead",
        "description": "the orbit's node is chosen so the ground track passes over the station at "
                       "closest approach (t = 0): zenith, elevation 90 deg, slant range equal to "
                       "the orbit altitude",
        "window_s": WINDOW_S,
        "window_centre": "closest approach",
        "node_deg": math.degrees(node),
        "argument_of_latitude_at_closest_approach_deg": math.degrees(u0),
        "max_elevation_deg": float(g["el_deg"].max()),
        "min_slant_range_km": float(g["slant_km"].min()),
        "closest_approach_s": float(t[int(np.argmin(g["slant_km"]))]),
        "los_rate_max_deg_s": float(g["rate_deg_s"][i_max]),
        "los_rate_max_at_s": float(t[i_max]),
    }
    return {k: round(v, 6) if isinstance(v, float) else v for k, v in out.items()}


def mission_definitions():
    return {
        "pointing_error": "the beacon's offset from the camera's optical axis in each locked "
                          "frame, from the scene's truth, with the axis following the tracker "
                          "(closed loop); the transmit beam is taken to share the axis, with no "
                          "point-ahead. urad = px x camera_urad_per_px",
        "pull_in_s": "time from the start of the window until the pointing error stays inside "
                     "handover_range_urad; pointing_error_hold and pointing_loss_db_hold are "
                     "over the frames after it",
        "handover_share": "frames with pointing error <= handover_range_urad, over ALL frames of "
                          "the window (a frame without a lock counts as outside)",
        "handover_share_of_locked_frames": "the same count over the locked frames only",
        "pointing_loss_db_hold": "-10 log10 exp(-2 (error / beam_divergence_urad)^2), over the "
                                 "hold frames; the divergence is the 1/e^2 intensity half-angle. "
                                 "at_mean_error uses the mean error, frame_mean the mean of the "
                                 "per-frame dB, worst_frame the largest",
        "time_in_beam_s": "frames with pointing error <= beam_divergence_urad, over 30 fps",
        "tracker_error": "the benchmark's own metric: the tracker's position against the beacon's "
                         "true position, on locked frames; the measurement error, not the "
                         "pointing error",
        "open_loop_residual": "the beacon's offset from the boresight before the tracker acts: "
                              "line-of-sight rate x ephemeris_timing_error",
        "forced_blackout": "off (induce_loss_at_s = -1); the benchmark's 0.9 s blackout would sit "
                           "on closest approach and cap handover_share at 95.5%",
        "link_margin": "not computed: no transmit power or receiver sensitivity is modelled; "
                       "pointing_loss_db is the term that comes off a link margin",
        "az_offset_deg, el_offset_deg": "horizontal and vertical image axes: along the pass's "
                                        "motion at closest approach, and across it",
    }


def _font(size):
    from PIL import ImageFont
    return ImageFont.load_default(size=size)


def write_figure(path, r, res, geo, boresight_px):
    """The deck figure: elevation over the pass, and the pointing error over the tracker window."""
    from PIL import Image, ImageDraw
    n = int(r["frames"])
    first = _locked_from(r)
    t_err = (np.arange(first, n) - n // 2) / FPS_NOMINAL
    pointing = boresight_px * URAD_PER_PX
    tracker = np.asarray(r["errs_px"], dtype=float) * URAD_PER_PX
    wide = calculate_pass_geometry(np.arange(-300.0, 300.5, 1.0))

    w, h = 1400, 1000
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    f_title, f_label, f_tick = _font(30), _font(22), _font(18)
    ink, grid, blue = (25, 25, 25), (218, 218, 218), (30, 90, 180)
    red, grey, amber, light = (200, 40, 40), (105, 105, 105), (255, 224, 165), (120, 185, 230)

    def axes(box, xlim, ylim, xticks, yticks, xlabel, ylabel, log=False):
        x0, y0, x1, y1 = box
        sx = lambda v: x0 + (v - xlim[0]) / (xlim[1] - xlim[0]) * (x1 - x0)
        if log:
            lo, hi = math.log10(ylim[0]), math.log10(ylim[1])
            sy = lambda v: y1 - (math.log10(max(v, ylim[0])) - lo) / (hi - lo) * (y1 - y0)
        else:
            sy = lambda v: y1 - (v - ylim[0]) / (ylim[1] - ylim[0]) * (y1 - y0)
        for v in xticks:
            d.line([(sx(v), y0), (sx(v), y1)], fill=grid)
            d.text((sx(v), y1 + 8), f"{v:g}", font=f_tick, fill=ink, anchor="mt")
        for v in yticks:
            d.line([(x0, sy(v)), (x1, sy(v))], fill=grid)
            d.text((x0 - 10, sy(v)), f"{v:g}", font=f_tick, fill=ink, anchor="rm")
        d.rectangle(box, outline=ink, width=2)
        d.text(((x0 + x1) / 2, y1 + 38), xlabel, font=f_label, fill=ink, anchor="mt")
        d.text((x0, y0 - 10), ylabel, font=f_label, fill=ink, anchor="lb")
        return sx, sy

    d.text((w / 2, 20), "LEO pass, overhead: pointing error of the tracker on the open-loop residual",
           font=f_title, fill=ink, anchor="mt")

    # top: the pass, as elevation over time, with the tracker window marked
    sx, sy = axes((110, 120, 1350, 400), (-300, 300), (0, 90), range(-300, 301, 100),
                  (0, 30, 60, 90), "time from closest approach (s)", "elevation (deg)")
    d.rectangle([sx(-WINDOW_S / 2), sy(90), sx(WINDOW_S / 2), sy(0)], fill=amber)
    d.line([(sx(-WINDOW_S / 2), sy(90)), (sx(-WINDOW_S / 2), sy(0))], fill=grey)
    d.line([(sx(WINDOW_S / 2), sy(90)), (sx(WINDOW_S / 2), sy(0))], fill=grey)
    keep = wide["el_deg"] >= 0
    d.line([(sx(a), sy(b)) for a, b in zip(wide["t_s"][keep], wide["el_deg"][keep])],
           fill=blue, width=4)
    d.text((sx(48), sy(90) + 8),
           f"tracker window, {WINDOW_S:g} s\nelevation {geo['max_elevation_deg']:.0f} deg, slant "
           f"range {geo['min_slant_range_km']:.0f} km\nline-of-sight rate "
           f"{geo['los_rate_max_deg_s']:.2f} deg/s at closest approach\nopen-loop residual "
           f"{res['open_loop_residual_max_urad']:.0f} urad ({res['open_loop_residual_max_px']:.0f} "
           f"px) for a {TIMING_ERROR_S:g} s timing error",
           font=f_tick, fill=ink, anchor="la")

    # bottom: pointing error over the window, log scale, against the hand-over range and the beam
    sx, sy = axes((110, 580, 1350, 880), (-WINDOW_S / 2, WINDOW_S / 2), (0.1, 10000.0),
                  range(-10, 11, 2), (0.1, 1, 10, 100, 1000, 10000),
                  "time from closest approach (s)", "error (microradians, log scale)", log=True)
    d.line([(sx(a), sy(b)) for a, b in zip(t_err, tracker)], fill=light, width=2)
    d.line([(sx(a), sy(b)) for a, b in zip(t_err, pointing)], fill=blue, width=3)
    d.line([(sx(-WINDOW_S / 2), sy(HANDOVER_URAD)), (sx(WINDOW_S / 2), sy(HANDOVER_URAD))],
           fill=red, width=3)
    x = sx(-WINDOW_S / 2)
    while x < sx(WINDOW_S / 2):
        d.line([(x, sy(DIVERGENCE_URAD)), (min(x + 14, sx(WINDOW_S / 2)), sy(DIVERGENCE_URAD))],
               fill=grey, width=2)
        x += 24
    x_lab = sx(-WINDOW_S / 2) + 150
    d.text((sx(WINDOW_S / 2) - 10, sy(HANDOVER_URAD) + 6),
           f"fine-pointing hand-over range {HANDOVER_URAD:g} urad", font=f_tick, fill=red,
           anchor="rt")
    d.text((x_lab, sy(DIVERGENCE_URAD) - 6),
           f"beam divergence {DIVERGENCE_URAD:g} urad (1/e^2 half-angle)", font=f_tick, fill=grey,
           anchor="lb")
    d.text((x_lab, sy(3000.0)), "dark blue: pointing error, the beacon's offset from the boresight",
           font=f_tick, fill=blue, anchor="lm")
    d.text((x_lab, sy(1200.0)), "light blue: tracker error against truth (the benchmark metric)",
           font=f_tick, fill=(60, 140, 200), anchor="lm")
    d.text((sx(WINDOW_S / 2) - 10, sy(10000.0) + 10),
           f"pulled in to the hand-over range in {res['pull_in_s']:.2f} s, held for the rest\n"
           f"hold: mean {res['pointing_error_hold_mean_urad']:.1f} urad "
           f"({res['pointing_error_hold_mean_px']:.2f} px), p95 "
           f"{res['pointing_error_hold_p95_urad']:.1f}, max {res['pointing_error_hold_max_urad']:.1f} "
           f"urad\npointing loss {res['pointing_loss_db_hold_at_mean_error']:.2f} dB at the mean, "
           f"{res['pointing_loss_db_hold_worst_frame']:.2f} dB worst frame\n"
           f"inside the hand-over range in {100 * res['handover_share']:.1f}% of all frames",
           font=f_tick, fill=ink, anchor="ra")

    d.text((110, 950),
           "Orbit altitude, inclination, station latitude, timing error, hand-over range and beam "
           "divergence are assumed example values; Earth constants from JPL SSD.\n"
           "Reproduce: python -m core.mission_pass --write",
           font=f_tick, fill=grey, anchor="la")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description="LEO-pass mission scenario (TASK-A27)")
    ap.add_argument("--write", action="store_true",
                    help="write the CSV, the scenario, the result JSON and the figure to baseline/")
    args = ap.parse_args(argv)

    with tempfile.TemporaryDirectory() as tmp:
        r, offsets, boresight_px = run_mission(BASELINE if args.write else tmp)
    res = mission_results(r, offsets, boresight_px)
    geo = pass_geometry_summary()

    print(f"pass: {geo['kind']}, max elevation {geo['max_elevation_deg']:.2f} deg, min slant range "
          f"{geo['min_slant_range_km']:.3f} km, peak line-of-sight rate "
          f"{geo['los_rate_max_deg_s']:.4f} deg/s at t = {geo['los_rate_max_at_s']:.3f} s")
    print(f"open-loop residual before tracking: {res['open_loop_residual_max_px']:.2f} px "
          f"({res['open_loop_residual_max_urad']:.0f} urad) for a {TIMING_ERROR_S:g} s timing error")
    print(f"acquisition: {res['acquisition_s']:.3f} s; {res['frames_locked']} of {res['frames']} "
          f"frames locked; pulled in to the hand-over range at {res['pull_in_s']:.3f} s")
    print(f"pointing error (beacon offset from the boresight), hold: mean "
          f"{res['pointing_error_hold_mean_px']:.4f} px ({res['pointing_error_hold_mean_urad']:.2f} "
          f"urad), p95 {res['pointing_error_hold_p95_px']:.4f} px "
          f"({res['pointing_error_hold_p95_urad']:.2f} urad), max "
          f"{res['pointing_error_hold_max_px']:.4f} px ({res['pointing_error_hold_max_urad']:.2f} urad)")
    print(f"hand-over range {HANDOVER_URAD:g} urad: {res['handover_frames']} of {res['frames']} "
          f"frames = {100 * res['handover_share']:.2f}% "
          f"({100 * res['handover_share_of_locked_frames']:.2f}% of locked frames)")
    print(f"time in beam (error <= {DIVERGENCE_URAD:g} urad): {res['time_in_beam_s']:.3f} s of "
          f"{WINDOW_S:g} s")
    print(f"pointing loss, Gaussian beam {DIVERGENCE_URAD:g} urad, hold frames: "
          f"{res['pointing_loss_db_hold_at_mean_error']:.3f} dB at the mean error, "
          f"{res['pointing_loss_db_hold_frame_mean']:.3f} dB frame mean, "
          f"{res['pointing_loss_db_hold_worst_frame']:.3f} dB worst frame")
    print(f"tracker error against truth (benchmark metric): mean {res['tracker_error_mean_px']:.5f} "
          f"px ({res['tracker_error_mean_urad']:.2f} urad), p95 {res['tracker_error_p95_px']:.5f} px "
          f"({res['tracker_error_p95_urad']:.2f} urad), max {res['tracker_error_max_px']:.5f} px "
          f"({res['tracker_error_max_urad']:.2f} urad)")

    if args.write:
        out = {
            "format": "mission_pass_result, version 1",
            "generated_by": "python -m core.mission_pass --write",
            "scenario_file": JSON_NAME,
            "pass": geo,
            "parameters": {k: {"value": v, "unit": u, "source": s}
                           for k, (v, u, s) in PARAMETERS.items()},
            "derived": {
                "earth_rotation_rate_rad_s": EARTH_OMEGA_RAD_S,
                "camera_urad_per_px": URAD_PER_PX,
                "camera_urad_per_px_source": "the annexure sensor, 640 px over 4 deg "
                                             "(core/fsoc_spike.py W, FOV_X_DEG); a spec, not a "
                                             "citation",
            },
            "results": res,
            "definitions": mission_definitions(),
        }
        (BASELINE / RESULT_NAME).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
        write_figure(BASELINE / "figures" / "mission_pass.png", r, res, geo, boresight_px)
        print(f"wrote baseline/{CSV_NAME}, baseline/{JSON_NAME}, baseline/{RESULT_NAME}, "
              f"baseline/figures/mission_pass.png")


if __name__ == "__main__":
    main()
