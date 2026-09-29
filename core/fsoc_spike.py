"""
PS 26169 feasibility spike, 2026-09-01.

Purpose: decide whether ISRO's five published performance targets are reachable,
and whether the swappable-frame-source architecture holds up. This is a decision
artifact, not the competition entry.

Targets from the official PS 26169 annexure:
    acquisition time      <= 2 s
    tracking error        <= 10 px
    target loss           <  5 %
    re-acquisition time   <= 1 s
    processing speed      >= 20 FPS

Annexure disturbance limits exercised here:
    salt and pepper ~10% of image, Gaussian, Poisson
    noise standard deviation up to 20
    camera jitter up to +/- 20 px/frame
    platform motion up to +/- 20 px/frame
    atmospheric conditions: clear, haze, fog, rain, low light

Dependencies: numpy only.
"""

import math
import time
from dataclasses import dataclass, field

import numpy as np

import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import core.lock_integrity as li

# ----------------------------------------------------------------------------
# Geometry. Annexure: 640x480 sensor, default FOV 4 deg x 3 deg.
# ----------------------------------------------------------------------------
W, H = 640, 480
FOV_X_DEG = 4.0
DEG_PER_PX = FOV_X_DEG / W          # 0.00625 deg/px
URAD_PER_PX = math.radians(DEG_PER_PX) * 1e6   # ~109 urad/px
FPS_NOMINAL = 30.0
DT = 1.0 / FPS_NOMINAL
MAX_SLEW_DEG_S = 5.0                # annexure allows 5 to 10; use the tight end
GIMBAL_LIMIT_DEG = 2.5              # travel limit; scene spans about +/-1.6 deg
HOLD_ON_SUSPECT_LOCK = False

#: The four the annexure makes mandatory. "Motion: Selectable, at least four: Straight
#: Line, Circular, Figure of 8, Random." Spiral and Sinusoidal are listed as optional and
#: arrive with TASK-A7. Kept as a constant so the scenario file loader validates against
#: the same list beacon_truth() implements, rather than a copy of it.
MOTIONS = ("straight", "circular", "figure8", "random")

#: The annexure's optional extras: "Optional: Spiral, Sinusoidal, User-defined". Kept in
#: their own tuple so the distinction between what is required and what is upside survives
#: in the code, and so a scenario file can say which it is using.
OPTIONAL_MOTIONS = ("spiral", "sinusoidal", "user-defined")
#: The third optional motion, "User-defined" (TASK-A29): the target follows waypoints given as
#: Scenario.path_waypoints, (t_s, x_px, y_px) on the screen. Apart from OPTIONAL_MOTIONS because
#: it needs the waypoints and starts where its first one is, so the run searches for it.
#: Not "user-defined" above, which adds a CSV of per-frame degree offsets (TASK-A27) to a base motion.
USER_MOTIONS = ("path",)
ALL_MOTIONS = MOTIONS + OPTIONAL_MOTIONS + USER_MOTIONS

#: Target shapes. "Target Shape: User-defined. Remarks: Default Square."
#: The Gaussian stays the shape our own published results use, because a beacon at this
#: sensor scale is a point source and that is the physically correct model; the report
#: argues it. Square exists because the parameter table lists it and an evaluator may ask.
SHAPES = ("gaussian", "square")

#: Spot detectors a scenario can ask for, TASK-A15, A17 and A17b. "classical" is Detector below
#: and the default. "learned" is core/ai_scorer.py's AIDetector, a logistic scorer re-ranking its
#: top peaks: 10 of 12 scenarios meet the four machine-independent targets against 9, and on the
#: compound worst case it lowers the error only by declining to lock, 93.67% loss. "cnn" is
#: core/cnn_detector.py's CNNDetector, a network choosing among this Detector's peaks (A17).
#: "verifier" is core/ai_verifier.py's: this Detector, an MLP setting the tracker's trust (A17b).
DETECTORS = ("classical", "learned", "cnn", "verifier")

#: Platform motion. "Platform Motion: +/- 20 pixels/frame (max.) User selectable.
#: Default/Mandatory: Linear. Optional: Circular, random, spiral, figure of 8, etc." Each is a
#: path the platform drags the line of sight along, run at a peak rate in the annexure's own
#: unit, pixels per frame. See _platform_unit_path().
PLATFORM_MOTIONS = ("linear", "circular", "figure8", "spiral", "random")

#: How far the platform carries the line of sight before a path turns back, in pixels.
#: AN INTERPRETATION: the annexure gives a rate and no range, and a literally constant
#: 20 px/frame for 20 s is 12,000 px, 75 deg, far past the 2.5 deg of gimbal travel modelled
#: here. 200 px is 1.25 deg, which beside the widest excursion of the circular target the
#: platform scenarios use (1.2 deg) keeps the pointing the loop must reach inside that travel.
PLATFORM_TRAVEL_PX = 200.0

#: Half-width of the window a locked track searches around its prediction, in pixels, and
#: how much it widens for each frame in a row the track has gone without an accepted
#: detection. TASK-A11: when a target turns, the prediction runs on the old way, and at
#: 20 px/frame a turn opens the gap by 40 px a frame, so a fixed 70 px window lost the target
#: in two frames, before the tracker could see it had turned. A fixed 110 px window held the
#: turn but admitted more of the frame on every frame: the two-target study's stock detector
#: moved onto the distractor far more often, and the compound worst case went from 420.07 px
#: to 450.57 px. Widening only while the track is missing keeps 70 px whenever it is not.
SEARCH_ROI_PX = 70
SEARCH_ROI_GROWTH_PX = 40

#: TASK-A14, the annexure's "Screen Size (min.) 2000 x 2000 pixels": the virtual screen the camera
#: looks at, in pixels of the tracking field, so 12.5 x 12.5 deg at 0.00625 deg/px. It is not the
#: sensor, which is Scenario.width x height, 640 x 480.
WORLD_PX = 2000
#: Where a target starts, Scenario.initial_target_location, besides explicit (x, y) screen pixels.
#: "random" is the annexure's default. "trajectory" is the start the motion's own path defines,
#: within 1.6 deg of the screen's centre, which every published scenario uses.
INITIAL_LOCATIONS = ("random", "trajectory")
#: A random or explicit start stays this far inside the screen: the study's 0.15 deg margin at
#: 0.00625 deg/px, so the default target's 6-sigma render, 19.8 px, stays on it.
SPAWN_MARGIN_PX = 24
#: The random start's stream is np.random.default_rng([seed, PLACEMENT_STREAM]), which the noise
#: (seed), motion (seed + 1) and platform (seed + 2) streams never touch, so drawing it moves none.
PLACEMENT_STREAM = 14
#: The search field of the two-stage acquisition core/wide_fov_acquisition.py measured best
#: (TASK-A4): at 12.5 deg over 640 px the whole default screen is one frame wide.
SEARCH_FOV_X_DEG = 12.5
#: TASK-A16: the application hands over to the tracking field once the target will be inside it
#: less this margin on each side, 40 px of the tracking field (tasks/TASK-A16.md).
HANDOVER_MARGIN_DEG = 0.25
#: The share of the 18-count pedestal that is sky, and so scales with pixel solid angle when the
#: field widens. The study swept it, 0, 0.5 and 1.0, with the same result in every cell; the
#: application takes the end that costs the most contrast, 175.8 counts of background at 12.5 deg.
SEARCH_SKY_FRACTION = 1.0


class Prediction(tuple):
    """A predicted (x, y) that also says how wide to search around it.

    A tuple, so every caller that unpacks or indexes the position is unchanged, and every
    copy of the loop that passes `tracker.pos` to `detect()` gets the search width with it,
    without a new argument to thread through six call sites in three lanes.
    """

ATMOSPHERE = {
    # name: (contrast_gain, brightness_offset, extra_blur_sigma_px)
    "clear":    (1.00, 0.0, 0.8),
    "haze":     (0.70, 12.0, 1.4),
    "fog":      (0.45, 25.0, 2.2),
    "rain":     (0.60, 8.0, 1.8),
    "lowlight": (0.35, -5.0, 1.0),
}


def atmosphere_settings(sc):
    gain, offset, _ = ATMOSPHERE[sc.atmosphere]
    return {
        "preset": sc.atmosphere,
        "contrast_gain": sc.contrast_gain if sc.contrast_gain is not None else gain,
        "contrast_gain_source": "user-defined" if sc.contrast_gain is not None else "preset",
        "brightness_offset": sc.brightness_offset if sc.brightness_offset is not None else offset,
        "brightness_offset_source": "user-defined" if sc.brightness_offset is not None else "preset",
    }


@dataclass
class Scenario:
    name: str
    motion: str = "circular"        # straight | circular | figure8 | random
    atmosphere: str = "clear"
    contrast_gain: float | None = field(default=None, kw_only=True)       # A31: keyword only, so
    brightness_offset: float | None = field(default=None, kw_only=True)   # positional calls do not shift
    noise_sigma: float = 6.0        # annexure max 20
    salt_pepper: float = 0.0        # fraction of image, annexure ~0.10
    poisson: bool = False
    jitter_px: float = 0.0          # camera jitter, annexure max 20 px/frame
    # Platform motion, the annexure's: a path type and its peak rate in px/frame, max 20.
    # Rate 0, the default, is no platform motion; the type then does nothing.
    platform_motion: str = "linear"   # annexure: "Default/Mandatory: Linear"
    platform_px: float = 0.0          # peak rate, px/frame
    # Ours, and what "platform_px" meant until TASK-A11: an oscillation of this AMPLITUDE in
    # pixels, 0.8 Hz across and 0.6 Hz down, peaking at 3.35 px/frame at 20 px. Two of the
    # eleven use it and keep it, so their published numbers do not move.
    platform_wobble_px: float = 0.0
    spot_px: float = 10.0           # annexure default 10x10, range 5-20
    duration_s: float = 20.0
    induce_loss_at_s: float = 10.0  # force an occlusion to measure re-acquisition
    seed: int = 0

    # Scintillation. OFF by default, so every annexure scenario above is unaffected.
    #
    # Why intensity and not blur: see core/atmosphere_scales.py. At the annexure's 640x480
    # over 4x3 deg, one pixel is 109 microradians. The seeing disc lambda/r0 is 0.05 px in
    # typical turbulence and 0.48 px in the strongest case in that table, and angle-of-arrival
    # jitter at most 0.17 px. Every angular effect of turbulence is sub-pixel here, so
    # blurring or displacing the beacon would model something a centroider cannot see.
    # Rytov variance meanwhile reaches 3.8. Turbulence makes this beacon flicker, not smear.
    scint_rytov: float = 0.0        # log-intensity variance; 0 disables scintillation
    scint_tau_s: float = 0.010      # intensity coherence time, seconds

    # Distractors. n_targets = 1 by default, so every annexure scenario is unaffected.
    #
    # The parameter table says "Number of Targets: 1, mandatory", remark "multiple optional",
    # so one target satisfies the spec. The reason to support more is the Functional
    # Objective's wording: the system "identifies" and tracks a "designated" target. Those
    # words only bite when something else is on screen to confuse it. Target 0 is always the
    # designated one; the rest are distractors of identical brightness and size, because a
    # dimmer distractor would make the test meaningless.
    n_targets: int = 1
    user_defined_csv: str = ""
    distractor_sep_deg: float = 0.8   # how close a distractor passes to the designated target

    # Parameters the annexure's table calls user-defined and we had hardcoded as module
    # constants. Defaults are exactly those constants, so every published number is
    # unchanged; TASK-A6 made them loadable because Benchmark Performance-1 says "each
    # team will be given few scenarios" and editing Python in front of an evaluator is
    # not an answer.
    target_shape: str = "gaussian"          # annexure default is Square; TASK-A7 adds it
    # How a square is scaled against the Gaussian of the same size.
    #
    # False, the default, gives both the same PEAK brightness. That is the obvious
    # comparison and it is not a fair one: a square of side s integrates to s^2 times its
    # amplitude while a Gaussian integrates to 2*pi*sigma^2 times its peak, so at equal
    # peak a 10 px square carries about 2.5 times the total signal. Any accuracy
    # difference measured that way is partly a signal-level difference, not a shape one.
    #
    # True matches the integrated signal instead, which is the physical comparison: a
    # beacon has a fixed output and spreading it differently does not create photons.
    target_flux_match: bool = False
    fov_x_deg: float = FOV_X_DEG            # "Camera FOV: User-defined", default 4x3 deg
    width: int = W                          # sensor columns
    height: int = H                         # sensor rows
    max_slew_deg_s: float = MAX_SLEW_DEG_S  # "Max Pan/Tilt Speed: 5-10 deg/sec"

    # Which spot detector the loop runs, one of DETECTORS. Ours, not the annexure's, which
    # says "AI methods (if used)". "classical" by default, so every published number is
    # computed by exactly the detector that computed it before. make_detector() reads it.
    detector: str = "classical"

    # TASK-A14, the annexure's rows 1, 6 and 11. The screen the camera looks at, in pixels of the
    # tracking field (not width x height, the sensor), and where the target starts on it: "random",
    # the annexure's default, (x, y) screen pixels, or "trajectory", which every published scenario
    # uses, so none of their numbers can move. The camera always starts at the screen's centre.
    # Any start but "trajectory" is not given to the system: the run searches for it first.
    world_width_px: int = WORLD_PX
    world_height_px: int = WORLD_PX
    initial_target_location: object = "trajectory"
    # TASK-A29, motion "path" only: the (t_s, x_px, y_px) waypoints on the screen, t_s rising.
    path_waypoints: object = None

    @property
    def deg_per_px(self):
        """Angular scale of one pixel for this scenario, not for the module default."""
        return self.fov_x_deg / self.width

    @property
    def searches(self):
        """True when the run must find the target before it can track it (TASK-A14). A path
        starts on the screen wherever its first waypoint is, so it always searches."""
        return self.initial_target_location != "trajectory" or self.motion == "path"

    @property
    def pointing_limit_deg(self):
        """How far the camera may pan and tilt from the screen's centre. The twelve keep the
        2.5 deg gimbal limit; a scenario that searches can point anywhere on its screen, 6.25 deg
        each way at the default 2000 px."""
        if not self.searches:
            return (GIMBAL_LIMIT_DEG, GIMBAL_LIMIT_DEG)
        return (self.world_width_px / 2.0 * self.deg_per_px,
                self.world_height_px / 2.0 * self.deg_per_px)


#: MAX_PATH_WAYPOINTS is the most waypoints a scenario file may give; core/scenario_io.py refuses more.
MAX_PATH_WAYPOINTS = 10_000

#: The last path's columns, (waypoints, array of shape (3, n)), so a frame loop turns the tuple into
#: arrays once and not on every frame. One slot is enough: a run follows one path.
_path_cache = (None, None)


def _path_columns(waypoints):
    global _path_cache
    cached, columns = _path_cache
    if cached is not waypoints:
        columns = np.array(waypoints, dtype=float).T
        _path_cache = (waypoints, columns)
    return columns


def path_px(sc, t):
    """Where a "path" scenario's beacon is at time t, in screen pixels (TASK-A29).

    Straight lines between the waypoints, clamped to the screen. After the last waypoint the
    target holds its last position. The loader requires the first waypoint at t_s = 0, so no
    time falls before it.
    """
    if not sc.path_waypoints:
        raise ValueError('motion "path" needs path_waypoints, (t_s, x_px, y_px) on the screen')
    ts, xs, ys = _path_columns(sc.path_waypoints)
    return (min(max(float(np.interp(t, ts, xs)), 0.0), float(sc.world_width_px)),
            min(max(float(np.interp(t, ts, ys)), 0.0), float(sc.world_height_px)))


def initial_target_px(sc):
    """Where the target starts on the screen, in screen pixels, or None for "trajectory".

    "random" is uniform on the screen less SPAWN_MARGIN_PX, drawn from its own stream, so the
    same seed gives the same start and every other stream is untouched (tasks/TASK-A14.md).
    A "path" starts at its first waypoint.
    """
    if sc.motion == "path":
        return path_px(sc, 0.0)
    loc = sc.initial_target_location
    if loc == "trajectory":
        return None
    m = SPAWN_MARGIN_PX
    if loc == "random":
        rng = np.random.default_rng([sc.seed, PLACEMENT_STREAM])
        return (float(rng.uniform(m, sc.world_width_px - m)),
                float(rng.uniform(m, sc.world_height_px - m)))
    if isinstance(loc, str):
        raise ValueError(f"initial_target_location must be one of {', '.join(INITIAL_LOCATIONS)} "
                         f"or (x, y) screen pixels, got {loc!r}")
    x, y = (float(v) for v in loc)
    if not (m <= x <= sc.world_width_px - m and m <= y <= sc.world_height_px - m):
        raise ValueError(f"initial_target_location ({x:g}, {y:g}) must lie {m} px inside the "
                         f"{sc.world_width_px} x {sc.world_height_px} px screen")
    return (x, y)


def _fold(v, lim):
    """Reflect v back into [-lim, lim] at its edges, as the study's drift reflects."""
    return lim - abs((v + lim) % (4 * lim) - 2 * lim) if abs(v) > lim else v


# ----------------------------------------------------------------------------
# Beacon truth, in world angular coordinates (degrees).
# ----------------------------------------------------------------------------
def beacon_truth(t, motion, rng_state):
    """Return (az_deg, el_deg) of the beacon at time t."""
    amp = 1.2
    if motion == "straight":
        return (-1.5 + 0.15 * t, 0.35 * math.sin(0.05 * t))
    if motion == "circular":
        w = 2 * math.pi / 12.0
        return (amp * math.cos(w * t), 0.7 * amp * math.sin(w * t))
    if motion == "figure8":
        w = 2 * math.pi / 14.0
        return (amp * math.sin(w * t), 0.7 * amp * math.sin(2 * w * t))
    if motion == "spiral":
        # Radius breathes 0 -> 1.2 -> 0 over 16 s while the bearing turns every 5 s. A
        # spiral that reset its radius would put a jump in the truth, and a jump is a
        # discontinuity the tracker would be unfairly punished for rather than a motion.
        r = 0.6 * amp * (1.0 - math.cos(2 * math.pi * t / 16.0))
        w = 2 * math.pi / 5.0
        return (r * math.cos(w * t), 0.7 * r * math.sin(w * t))
    if motion == "sinusoidal":
        # A linear sweep in azimuth with a real oscillation in elevation. Distinct from
        # "straight", whose elevation term is nearly flat at 0.35*sin(0.05t).
        return (-1.5 + 0.15 * t, 0.9 * math.sin(2 * math.pi * t / 6.0))
    if motion == "user-defined":
        return (0.0, 0.0)
    if motion == "random":
        # smooth random walk, deterministic in t via the supplied state
        az, el = rng_state["az"], rng_state["el"]
        rng = rng_state["rng"]
        rng_state["vaz"] = 0.90 * rng_state["vaz"] + rng.normal(0, 0.035)
        rng_state["vel"] = 0.90 * rng_state["vel"] + rng.normal(0, 0.030)
        az = max(-1.6, min(1.6, az + rng_state["vaz"]))
        el = max(-1.1, min(1.1, el + rng_state["vel"]))
        rng_state["az"], rng_state["el"] = az, el
        return (az, el)
    if motion == "path":
        raise ValueError('motion "path" is drawn from the scenario\'s waypoints by path_px(), '
                         "not from a time alone")
    raise ValueError(f"motion must be one of {', '.join(ALL_MOTIONS)}, got {motion!r}")


def _platform_unit_path(kind, p, coeffs=None):
    """A point on a unit platform path at phase p, one period per unit of p.

    Every path starts at the origin, so platform motion never displaces the target at t = 0,
    and stays inside [-1, 1] on each axis; PLATFORM_TRAVEL_PX scales it.
    """
    a = 2 * math.pi * p
    if kind == "linear":
        # Out along a straight line, back through the start, out the other way and back, at
        # constant speed. The turn is instantaneous, which no real platform manages: this is
        # the hardest version of linear motion, so a tracker that holds it holds a gentler one.
        u = p % 1.0
        return (4 * u if u < 0.25 else 2 - 4 * u if u < 0.75 else 4 * u - 4), 0.0
    if kind == "circular":
        return 0.5 * (math.cos(a) - 1.0), 0.5 * math.sin(a)
    if kind == "figure8":
        return math.sin(a), 0.5 * math.sin(2 * a)
    if kind == "spiral":
        r = 0.5 * (1.0 - math.cos(a))
        return r * math.cos(4 * a), r * math.sin(4 * a)
    if kind == "random":
        # Seeded sinusoids at whole-number frequencies: smooth, bounded and periodic. Not a
        # clamped random walk, which pins at its bounds and stops dead (see TASK-A9).
        return tuple(sum(amp * (math.sin(f * a + ph) - math.sin(ph)) for amp, f, ph in axis)
                     for axis in coeffs)
    raise ValueError(f"platform motion must be one of {', '.join(PLATFORM_MOTIONS)}, "
                     f"got {kind!r}")


def _blurred_edge_profile(lo, hi, centre, half_width, sigma):
    """One axis of a uniform square seen through a blur, sampled at pixel centres.

    A square convolved with a Gaussian has a closed form, so there is no supersampling
    and no aliasing to argue about:

        f(x) = 1/2 [ erf((x - c + w) / (sigma*sqrt2)) - erf((x - c - w) / (sigma*sqrt2)) ]

    for a square of half-width w centred at c. It is separable in x and y, so a 20 px
    square costs about 40 `erf` calls per axis rather than an area of them, and the edge
    pixels come out at intermediate values. That is what lets a sub-pixel position move
    the centroid: a hard-edged square snapping to integer pixels would quantise the
    centroid and make the tracker look worse than it is, which would not be a fair test.
    """
    k = 1.0 / (sigma * math.sqrt(2.0))
    return np.array(
        [0.5 * (math.erf((i - centre + half_width) * k)
                - math.erf((i - centre - half_width) * k))
         for i in range(lo, hi)], dtype=np.float32)


# ----------------------------------------------------------------------------
# Frame sources. The swappable interface is the whole point: Benchmark
# Performance-2 requires bypassing the internal camera and ingesting external
# video, and that cannot be retrofitted late.
# ----------------------------------------------------------------------------
class FrameSource:
    #: A live/simulated camera responds to pan and tilt, so the pointing loop can
    #: be closed around it. Pre-recorded video does not: its viewpoint is fixed.
    #: Benchmark Performance-2 supplies .mp4 files, so that path must run
    #: open-loop and report centroiding error only. Closing a loop around a
    #: recording produces permanent controller saturation and a meaningless score.
    steerable = True

    def frame(self, t, pan, tilt):
        raise NotImplementedError

    def truth(self, t):
        """Optional ground truth in pixels, or None when unknown (real video)."""
        return None


class SceneFrameSource(FrameSource):
    """Synthetic scene: sub-pixel Gaussian beacon plus the annexure disturbances."""

    def __init__(self, sc: Scenario):
        self.sc = sc
        self.rng = np.random.default_rng(sc.seed)
        self._rs = {"az": 0.0, "el": 0.0, "vaz": 0.0, "vel": 0.0,
                    "rng": np.random.default_rng(sc.seed + 1)}
        self._last_truth_px = None
        self._all_truth_px = []
        self._user_csv_data = None
        if sc.user_defined_csv or sc.motion == "user-defined":
            self._user_csv_data = _load_user_path(sc.user_defined_csv)
        # Geometry from the scenario, not from the module constants. Identical for the
        # eleven, which all use the annexure's 640x480 over 4 deg, and different the
        # moment an evaluator hands us a scenario file with another sensor in it.
        self._w, self._h = sc.width, sc.height
        self._deg_per_px = sc.deg_per_px
        yy, xx = np.mgrid[0:sc.height, 0:sc.width]
        self._xx = xx.astype(np.float32)
        self._yy = yy.astype(np.float32)
        # log-amplitude state for scintillation, held between frames so the flicker is
        # temporally correlated rather than redrawn white each frame
        self._chi = 0.0
        self._scint_last_t = None
        # Platform path, set up once. The phase advances at whatever rate makes the path's
        # largest step per frame equal the scenario's px/frame, measured on the path itself
        # rather than derived by hand for each shape. The random path draws from its own
        # generator, so the noise streams every published number came from are untouched.
        self._plat_coeffs = None
        self._plat_phase_per_frame = 0.0
        if sc.platform_px > 0:
            if sc.platform_motion == "random":
                prng = np.random.default_rng(sc.seed + 2)
                self._plat_coeffs = []
                for _ in range(2):
                    amps = prng.uniform(0.2, 1.0, 3)
                    amps *= 0.5 / amps.sum()      # |sin - sin| <= 2, so the axis stays in +/-1
                    self._plat_coeffs.append(
                        [(float(a), int(f), float(ph)) for a, f, ph in
                         zip(amps, prng.integers(1, 5, 3), prng.uniform(0, 2 * math.pi, 3))])
            ps = np.linspace(0.0, 1.0, 4001)
            pts = np.array([_platform_unit_path(sc.platform_motion, q, self._plat_coeffs)
                            for q in ps])
            peak = float(np.hypot(*np.diff(pts, axis=0).T).max()) * (len(ps) - 1)
            self._plat_phase_per_frame = sc.platform_px / (PLATFORM_TRAVEL_PX * peak)
        # TASK-A14. A target that starts where its motion's path does ("trajectory", all twelve)
        # is untouched. Any other start is converted to angles once, here; the path is translated
        # to pass through it at the first frame and folded back SPAWN_MARGIN_PX inside the screen.
        self.start_px = initial_target_px(sc)
        self._offset = None
        if self.start_px is not None:
            self.start_deg = ((self.start_px[0] - sc.world_width_px / 2.0) * sc.deg_per_px,
                              (self.start_px[1] - sc.world_height_px / 2.0) * sc.deg_per_px)
            self._band = ((sc.world_width_px / 2.0 - SPAWN_MARGIN_PX) * sc.deg_per_px,
                          (sc.world_height_px / 2.0 - SPAWN_MARGIN_PX) * sc.deg_per_px)
        # The field the next frame is drawn at: None is the scenario's own, and Acquisition sets
        # the search field's deg/px while it searches.
        self.view_deg_per_px = None

    def _scintillation(self, t):
        """Irradiance multiplier from atmospheric scintillation, mean 1.

        Standard weak-to-moderate model: irradiance is log-normal,
            I / I0 = exp(2*chi - 2*var_chi),
        where chi is the log-amplitude and the Rytov variance is sigma_R^2 = 4*var_chi.
        Subtracting 2*var_chi in the exponent keeps the mean irradiance at I0, so turning
        scintillation on does not secretly brighten or dim the beacon; it only makes it vary.

        chi is evolved as an Ornstein-Uhlenbeck process rather than redrawn per frame:
            chi <- a*chi + sqrt(1 - a^2)*sigma_chi*N(0,1),   a = exp(-dt/tau).
        Scintillation has a coherence time of order milliseconds to tens of milliseconds. At
        30 fps a frame is 33 ms, so with the default tau of 10 ms consecutive frames are
        nearly independent, while a slower atmosphere would give visibly correlated fades.
        White noise would be the tau -> 0 limit and would understate fade duration, which is
        exactly what costs a tracker its lock.
        """
        sc = self.sc
        if sc.scint_rytov <= 0.0:
            return 1.0
        var_chi = sc.scint_rytov / 4.0
        dt = DT if self._scint_last_t is None else max(1e-6, t - self._scint_last_t)
        self._scint_last_t = t
        a = math.exp(-dt / max(1e-6, sc.scint_tau_s))
        self._chi = (a * self._chi
                     + math.sqrt(max(0.0, 1.0 - a * a)) * math.sqrt(var_chi)
                     * float(self.rng.normal()))
        return math.exp(2.0 * self._chi - 2.0 * var_chi)

    def _place(self, az, el):
        """The motion's path through the start, folded back inside the screen (TASK-A14)."""
        if self.start_px is None:
            return az, el
        if self._offset is None:      # the first frame drawn: the path's first point is the start
            self._offset = (self.start_deg[0] - az, self.start_deg[1] - el)
        return (_fold(az + self._offset[0], self._band[0]),
                _fold(el + self._offset[1], self._band[1]))

    def _world_to_px(self, az, el, pan, tilt):
        dpp = self._deg_per_px if self.view_deg_per_px is None else self.view_deg_per_px
        x = (az - pan) / dpp + self._w / 2.0
        y = (el - tilt) / dpp + self._h / 2.0
        return x, y

    def frame(self, t, pan, tilt):
        sc = self.sc
        if sc.motion == "path":
            # TASK-A29: screen pixels to angles about the screen's centre, as the start is
            x, y = path_px(sc, t)
            az, el = ((x - sc.world_width_px / 2.0) * sc.deg_per_px,
                      (y - sc.world_height_px / 2.0) * sc.deg_per_px)
        else:
            base_az, base_el = beacon_truth(t, sc.motion, self._rs)
            if self._user_csv_data is not None:
                frame_idx = int(round(t * FPS_NOMINAL))
                if frame_idx < len(self._user_csv_data):
                    base_az += float(self._user_csv_data[frame_idx, 0])   # float: an np.float64 makes
                    base_el += float(self._user_csv_data[frame_idx, 1])   # NumPy 2 round pixels differently
                elif len(self._user_csv_data) > 0:
                    base_az += float(self._user_csv_data[-1, 0])
                    base_el += float(self._user_csv_data[-1, 1])
            az, el = self._place(base_az, base_el)

        # angle-of-arrival jitter (beam wander) plus platform motion, in pixels
        jit_x = self.rng.normal(0, sc.jitter_px / 3.0) if sc.jitter_px else 0.0
        jit_y = self.rng.normal(0, sc.jitter_px / 3.0) if sc.jitter_px else 0.0
        plat_x = (sc.platform_wobble_px * math.sin(2 * math.pi * 0.8 * t)
                  if sc.platform_wobble_px else 0.0)
        plat_y = (sc.platform_wobble_px * math.cos(2 * math.pi * 0.6 * t)
                  if sc.platform_wobble_px else 0.0)
        if self._plat_phase_per_frame:
            ux, uy = _platform_unit_path(sc.platform_motion,
                                         self._plat_phase_per_frame * t * FPS_NOMINAL,
                                         self._plat_coeffs)
            plat_x += PLATFORM_TRAVEL_PX * ux
            plat_y += PLATFORM_TRAVEL_PX * uy
        # TASK-A14, the search field: the same angles cover fewer pixels there, by this ratio
        ratio = 1.0 if self.view_deg_per_px is None else self.view_deg_per_px / self._deg_per_px
        if ratio != 1.0:
            jit_x, jit_y, plat_x, plat_y = (v / ratio for v in (jit_x, jit_y, plat_x, plat_y))

        cx, cy = self._world_to_px(az, el, pan, tilt)
        cx += jit_x + plat_x
        cy += jit_y + plat_y
        self._last_truth_px = (cx, cy)

        # Distractor truth positions. Each one shadows the designated target at a fixed
        # angular separation on a slowly rotating bearing, so over a run it sweeps through
        # every relative geometry including a close pass, rather than sitting at one angle
        # where the answer would depend on which angle was picked.
        self._all_truth_px = [(cx, cy)]
        for k in range(1, max(1, sc.n_targets)):
            bearing = 2 * math.pi * (0.07 * t + k / max(1, sc.n_targets - 1) * 0.5)
            dx = sc.distractor_sep_deg * math.cos(bearing)
            dy = sc.distractor_sep_deg * math.sin(bearing)
            dxp, dyp = self._world_to_px(az + dx, el + dy, pan, tilt)
            self._all_truth_px.append((dxp + jit_x + plat_x, dyp + jit_y + plat_y))

        preset_gain, preset_offset, blur = ATMOSPHERE[sc.atmosphere]
        gain = sc.contrast_gain if sc.contrast_gain is not None else preset_gain
        offset = sc.brightness_offset if sc.brightness_offset is not None else preset_offset
        sigma = max(0.7, sc.spot_px / 4.0) + blur

        # How far from the centre a target still contributes, and therefore how big a
        # window to render it in. The Gaussian branch computes exactly `6 * sigma` as it
        # always did, so the eleven are untouched. A square reaches its own half-width
        # plus the blur that softens its edge.
        square = sc.target_shape == "square"
        edge_sigma = max(0.5, blur)     # a blur of 0 would give a hard edge and alias
        half_px = sc.spot_px / 2.0
        flux_sigma = sigma              # the Gaussian a flux-matched square carries the signal of
        background, brighten = 18.0, None
        if ratio != 1.0:
            # TASK-A14, the search field, with the study's radiometry (wide_fov_acquisition.py,
            # FovScene): the beacon keeps its angular size, so it covers fewer pixels; it keeps its
            # integrated signal, so its peak rises, clipped at 237 counts as there; and the sky part
            # of the 18-count pedestal scales with each pixel's solid angle, 9.77x at 12.5 deg.
            sigma = max(0.7, sc.spot_px / ratio / 4.0) + blur / ratio
            edge_sigma, half_px = max(0.5, blur / ratio), half_px / ratio
            brighten = ratio * ratio if square else (flux_sigma / sigma) ** 2
            background = min(254.0, 18.0 * (1.0 - SEARCH_SKY_FRACTION)
                             + 18.0 * SEARCH_SKY_FRACTION * ratio * ratio)
        reach = (half_px + 6.0 * edge_sigma) if square else 6 * sigma

        img = np.full((self._h, self._w), background, dtype=np.float32)   # sky background
        # the atmosphere keeps evolving whether or not the beacon is rendered this frame,
        # so advance the scintillation state before the occlusion test, not inside it
        scint = self._scintillation(t)

        occluded = not beacon_visible(sc, t)      # forced dropout, one test shared with TASK-A24
        if not occluded:
            # render every target, designated first, each only in a local window for speed.
            # Distractors are identical in brightness and size: a dimmer one would make the
            # identity test easy and therefore meaningless.
            for (tx_px, ty_px) in self._all_truth_px:
                x0 = int(max(0, tx_px - reach))
                x1 = int(min(self._w, tx_px + reach + 1))
                y0 = int(max(0, ty_px - reach))
                y1 = int(min(self._h, ty_px + reach + 1))
                if x1 <= x0 or y1 <= y0:
                    continue
                peak = 210.0 * scint
                if square and sc.target_flux_match:
                    # Integrated signal equal to the Gaussian of the same size:
                    #   gaussian  = peak * 2*pi*sigma^2
                    #   square    = amplitude * side^2
                    peak *= (2.0 * math.pi * flux_sigma * flux_sigma) / (sc.spot_px ** 2)
                if brighten is not None:
                    peak = min(237.0, peak * brighten)
                if square:
                    fx = _blurred_edge_profile(x0, x1, tx_px, half_px, edge_sigma)
                    fy = _blurred_edge_profile(y0, y1, ty_px, half_px, edge_sigma)
                    img[y0:y1, x0:x1] += peak * np.outer(fy, fx)
                else:
                    sx = self._xx[y0:y1, x0:x1] - tx_px
                    sy = self._yy[y0:y1, x0:x1] - ty_px
                    img[y0:y1, x0:x1] += peak * np.exp(-(sx * sx + sy * sy)
                                                       / (2 * sigma * sigma))

        # atmosphere: contrast and brightness, per the annexure description
        img = img * gain + offset

        if sc.poisson:
            img = self.rng.poisson(np.clip(img, 0, None)).astype(np.float32)
        if sc.noise_sigma:
            img += self.rng.normal(0, sc.noise_sigma, img.shape).astype(np.float32)
        if sc.salt_pepper:
            n = int(sc.salt_pepper * img.size)
            idx = self.rng.integers(0, img.size, n)
            flat = img.reshape(-1)
            half = n // 2
            flat[idx[:half]] = 255.0
            flat[idx[half:]] = 0.0

        return np.clip(img, 0, 255).astype(np.uint8)

    def truth(self, t):
        return self._last_truth_px

    def all_truth_px(self):
        """Truth positions of every target this frame, designated one first."""
        return list(self._all_truth_px)


class ArrayFrameSource(FrameSource):
    """Ingests pre-rendered frames, standing in for ISRO's supplied .mp4.

    This exists to prove the interface: the tracker is never told which source
    it is reading from.
    """

    steerable = False

    def __init__(self, frames, truths=None):
        self.frames = frames
        self.truths = truths
        self._i = 0
        self._t = None

    def frame(self, t, pan, tilt):
        self._i = min(int(round(t * FPS_NOMINAL)), len(self.frames) - 1)
        self._t = t
        return self.frames[self._i]

    def truth(self, t):
        if self.truths is None:
            return None
        return self.truths[self._i]


# ----------------------------------------------------------------------------
# Detection: background estimate, adaptive threshold, windowed centre of gravity.
# ----------------------------------------------------------------------------
def _box3(f, y0, y1, x0, x1):
    """The 3x3 box mean over rows y0:y1 and columns x0:x1 of `f`.

    Neighbours wrap at the frame edge exactly as np.roll does, and the nine are added in the
    same order the full-frame version used, so any region is bit-identical to the same
    region of the whole frame smoothed at once (test_detector_region_smoothing_is_exact).
    """
    fh, fw = f.shape
    sub = f[np.ix_(np.arange(y0 - 1, y1 + 1) % fh, np.arange(x0 - 1, x1 + 1) % fw)]
    h, w = y1 - y0, x1 - x0
    acc = np.zeros((h, w), dtype=np.float32 if f.dtype == np.uint8 else f.dtype)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            acc += sub[1 - dy:1 - dy + h, 1 - dx:1 - dx + w]
    return acc / 9.0


def _med3(a, b, c):
    return np.maximum(np.minimum(a, b), np.minimum(np.maximum(a, b), c))


def _median3(f):
    """The 3x3 median of the whole frame, edges wrapping as np.roll does (TASK-A12, I).

    Exact, not approximate: sort each column of three, then the median of the largest minimum,
    the median of the medians and the smallest maximum is the median of all nine. It matched
    np.median on 300 random frames with ties and on 180 scene frames. Run on the uint8 frame
    through views of one padded copy, two passes cost 1.19 ms at 640x480; a 19-exchange network
    on nine float32 copies cost 14.03 ms and took salt and pepper from 120.5 to 30.7 FPS.
    """
    fh, fw = f.shape
    p = np.pad(f, 1, mode="wrap")
    a, b, c = p[:fh], p[1:fh + 1], p[2:]
    lo = np.minimum(np.minimum(a, b), c)
    hi = np.maximum(np.maximum(a, b), c)
    mid = _med3(a, b, c)
    x0, x1, x2 = slice(0, fw), slice(1, fw + 1), slice(2, fw + 2)
    return _med3(np.maximum(np.maximum(lo[:, x0], lo[:, x1]), lo[:, x2]),
                 _med3(mid[:, x0], mid[:, x1], mid[:, x2]),
                 np.minimum(np.minimum(hi[:, x0], hi[:, x1]), hi[:, x2]))


class Detector:
    """Median-MAD threshold, 3x3 box smoothing to suppress impulse noise, then a
    windowed centre of gravity. When the tracker is locked the search is confined
    to a region of interest around the prediction, which is what stops a
    salt-and-pepper spike at the frame edge from capturing the track. A frame
    clipped at 0, or carrying impulses at 255, gets the two TASK-A12 corrections
    below; any other frame is detected exactly as before them."""

    # TASK-A10, speed at full screen; the numbers are in its pull request. Each was
    # a separate pre-registered hypothesis and can be switched off alone for measurement
    # (core/fullscreen_video.py). A third, a cold search on 4 x 4 block means, was measured
    # and not kept: in alternating paired runs it bought 1% against up to 8.6% run-to-run
    # spread, and it changed which noise peak an unlocked search finds.
    ROI_SMOOTHING = True   # S2: once locked, smooth only near the prediction. Exact.
    STATS_STEP = 4         # S1: frames above 640x480, median and MAD from every 4th pixel

    # TASK-A12, pre-registered on main (d797afd), tuned on seeds 0 to 9 and frozen; the trials,
    # the two addenda and the report-seed result are in tasks/TASK-A12.md. Each acts only when
    # its condition is measured in the frame (no other published scene has more than 10.4% of
    # pixels at 0 or any at 255), so a scene without it is untouched. Switchable for measurement.
    CLIP_AWARE = True       # L: over 25% of pixels at 0, noise from the upper half of the background
    CLIP_TRIGGER = 0.25
    IMPULSE_MEDIAN = True   # I: over 0.5% of pixels at 255, a 3x3 median, twice, before the box
    IMPULSE_TRIGGER = 0.005

    def __init__(self, k=6.0, win=9, flat_top=False):
        self.k = k
        self.win = win
        # A point source has one brightest pixel and `argmax` finds it. A uniform square
        # has a plateau of equally bright pixels, and `argmax` returns the first of them,
        # which is a corner. The centroid window then sits off-centre over the target and
        # truncates it asymmetrically, which biases the answer: measured at -2.29 px in
        # both axes on a 20 x 20 square, the top of the annexure's size range.
        #
        # Off by default, so the Gaussian path this project publishes is untouched by
        # construction rather than by argument. run() turns it on for a square target.
        self.flat_top = flat_top

    def detect(self, img, predict=None, roi=SEARCH_ROI_PX):
        f = img if img.dtype == np.uint8 else img.astype(np.float32)   # uint8 stays: TASK-A18
        # Bound every window by the frame we were actually handed, not by the module's
        # 640x480 sensor constants. They are identical for the simulated path, so no
        # published number moves, but a supplied BP-2 video need not be 640x480 and the
        # annexure says it "covers a complete screen". Clamping a 1920x1080 frame to W
        # and H would have searched its top-left corner and nothing else.
        fh, fw = f.shape[:2]
        # The decimated estimate below (TASK-A10, S1) applies only where full-frame statistics
        # cost enough to matter: frames of more than four times the 640x480 sensor, so
        # 1920x1080 and 2000x2000 video. #39 drew the line at the sensor size itself, which also
        # approximated the 800x600 scenarios of core/test_scenario_io.py and moved a published
        # result, IMP-1, from 25.36 to 32.41 px. No published simulated scenario is that large.
        big = fh * fw > 4 * W * H
        n = 3        # the box's side: smoothing divides the noise standard deviation by it
        own = None   # under impulse noise, the smoothed map the threshold is set on
        if self.IMPULSE_MEDIAN and _count_ge255(img) > self.IMPULSE_TRIGGER * fh * fw:
            # Twice: at 10% impulse noise 5% of pixels are salt, and 5 or more of 9 neighbours
            # are salt about 12 times a frame. One pass leaves those at 255, a smoothed 78.67
            # counts that won the search while the beacon was hidden; the second removes them.
            f = _median3(_median3(img)).astype(np.float32)
            # "MAD / 3" assumes the box averages independent pixels, which a median breaks: the
            # smoothed map spreads 2.46 counts where the rule assumes 0.99. So the threshold
            # comes from the map it is compared with. With the beacon hidden, 0 pixels pass it,
            # against 4,119 by the rule after one pass at 10% impulse noise and 1,852 at 2%.
            own = _box3(f, 0, fh, 0, fw)
            n = 1
        base = own if own is not None else f
        s = base[::self.STATS_STEP, ::self.STATS_STEP] if (big and self.STATS_STEP > 1) else base
        med, mad = _median_mad(s)   # a uint8 sample: from one 256-bin histogram (TASK-A18)
        if self.CLIP_AWARE and np.count_nonzero(s <= 0) > self.CLIP_TRIGGER * s.size:
            # A frame clipped at 0 has lost its lower half, and the MAD with it: at 48.7% of
            # pixels clipped it read the noise as 1.48 against a true 10, so a threshold of 3.97
            # passed noise peaks of 18.22 while the beacon was hidden. The upper half is intact
            # while fewer than half are clipped, and gives 10.38, a threshold of 21.76. Floored at
            # the MAD branch's own minimum, 1.4826e-6: a noiseless frame, black but for the beacon,
            # has a flat upper half, sigma 0, and divided by zero in the SNR below.
            sigma = max((float(np.percentile(s.astype(np.float32), 75)) - med) / 0.6745, 1.4826e-6)
        else:
            sigma = 1.4826 * (mad + 1e-6)
        thr = med + self.k * (sigma / n)

        if predict is not None:
            px, py = predict
            roi = getattr(predict, "roi", roi)
            rx0, rx1 = int(max(0, px - roi)), int(min(fw, px + roi + 1))
            ry0, ry1 = int(max(0, py - roi)), int(min(fh, py + roi + 1))
            if rx1 - rx0 < 3 or ry1 - ry0 < 3:
                return None
            if own is not None:
                sm = own
            elif self.ROI_SMOOTHING:
                # Smooth only what the search and the centroid window below can reach, the same
                # neighbours in the same order, into a map laid out as f is (review of #67, D1).
                m = 7 * self.win + 3
                sm = np.zeros(f.shape, np.float32) if f.flags.c_contiguous else np.zeros_like(f, dtype=np.float32)
                y0_, y1_ = max(0, ry0 - m), min(fh, ry1 + m)
                x0_, x1_ = max(0, rx0 - m), min(fw, rx1 + m)
                sm[y0_:y1_, x0_:x1_] = _box3(f, y0_, y1_, x0_, x1_)
            else:
                sm = _box3(f, 0, fh, 0, fw)
            sub = sm[ry0:ry1, rx0:rx1]
            jy, jx = np.unravel_index(int(np.argmax(sub)), sub.shape)
            iy, ix = jy + ry0, jx + rx0
        else:
            box = _box3_u8 if f.dtype == np.uint8 else _box3   # TASK-A18: same map
            sm = own if own is not None else box(f, 0, fh, 0, fw)
            iy, ix = np.unravel_index(int(np.argmax(sm)), sm.shape)

        if sm[iy, ix] < thr:
            return None

        w = self.win
        if self.flat_top:
            # Re-centre on the middle of the bright region rather than its first pixel,
            # and widen the window to cover the whole of it. Both are measured from the
            # image, so nothing has to be told the target's size.
            pad = 3 * self.win
            by0, by1 = max(0, iy - pad), min(fh, iy + pad + 1)
            bx0, bx1 = max(0, ix - pad), min(fw, ix + pad + 1)
            box = sm[by0:by1, bx0:bx1]
            strong = box >= med + 0.5 * (float(sm[iy, ix]) - med)
            ys, xs = np.nonzero(strong)
            if ys.size:
                iy = int(round(float(ys.mean()))) + by0
                ix = int(round(float(xs.mean()))) + bx0
                half = max(int(ys.max() - ys.min()), int(xs.max() - xs.min())) // 2
                w = max(w, half + 3)
        y0, y1 = max(0, iy - w), min(fh, iy + w + 1)
        x0, x1 = max(0, ix - w), min(fw, ix + w + 1)
        patch = sm[y0:y1, x0:x1] - med
        patch = np.clip(patch, 0, None)
        tot = float(patch.sum())
        if tot <= 1e-6:
            return None
        yy, xx = np.mgrid[y0:y1, x0:x1]
        cx = float((patch * xx).sum() / tot)
        cy = float((patch * yy).sum() / tot)
        snr = (float(sm[iy, ix]) - med) / (sigma / n)
        return cx, cy, snr


def make_detector(sc):
    """The detector a scenario gets. The only place that decision is made.

    run(), reporting's trace() and the GUI must all call this rather than construct a
    Detector themselves: when the choice lived in three places, a square target was
    detected with the plateau-aware detector in run() and the plain one in the other two,
    1.79 to 1.89 px of error against 0.03 to 0.11 px on the same 20 px square.

    `sc.detector == "learned"` gives ai_scorer's AIDetector, trained once per process and then
    reused (ai_scorer.trained()), with no plateau handling for a square target; "cnn" and
    "verifier" give cnn_detector's and ai_verifier's detectors, weights from core/*.npz, flat_top
    as below. All are imported here and not at the top because each module imports this one.
    """
    if sc.detector in ("learned", "cnn", "verifier") or (sc.detector == "classical" and Detector.LOWLIGHT_MODE):  # A28
        # imported as this module was, so each shares it rather than loading a second copy
        if __package__:
            from . import ai_scorer, ai_verifier, cnn_detector, lowlight_mode
        else:
            import ai_scorer, ai_verifier, cnn_detector, lowlight_mode  # noqa: E401
        make = {"cnn": cnn_detector.cnn_detector, "verifier": ai_verifier.verifier_detector, "classical": lowlight_mode.lowlight_detector}
        return (ai_scorer.learned_detector() if sc.detector == "learned"
                else make[sc.detector](flat_top=(sc.target_shape == "square")))
    if sc.detector != "classical":
        # scenario_io refuses an unknown name in a file; a Scenario built in code does not pass
        # through it, and falling back to classical would report a run nobody asked for
        raise ValueError(f"detector must be one of {', '.join(DETECTORS)}, got {sc.detector!r}")
    return Detector(flat_top=(sc.target_shape == "square"))


# ----------------------------------------------------------------------------
# Constant-velocity Kalman filter with innovation gating.
# ----------------------------------------------------------------------------
class Tracker:
    """Constant-velocity Kalman filter with innovation gating, filtering in a
    camera-compensated frame. ego_shift() removes the known pan/tilt motion so the
    filter models target motion only and does not fight the control loop.
    Lock requires CONFIRM consecutive accepted measurements, so a single noise
    spike cannot declare acquisition."""

    CONFIRM = 3
    SNR_FLOOR = 5.0
    # A maneuver, TASK-A11. When the target turns, the filter keeps predicting the old
    # direction and the gate rejects the real target as an outlier, frame after frame, until
    # the track unlocks. Measured on linear platform motion before this existed: every
    # unlock at 5 px/frame came 7 or 19 frames after a turn. So when the last REINIT_AFTER
    # rejected detections agree with each other, moving at a steady velocity to within
    # REINIT_TOL_PX of a straight line, the track restarts on them instead of coasting.
    # Impulse noise cannot trigger it: spikes land at random places, not on a line.
    #
    # The tolerance was 4 px until TASK-A9. A random target changes velocity by about
    # 5.6 px/frame every frame, so its own path bent more than 4 px across three frames and
    # the restart never fired: the tracker gated out 239 of 573 detections the detector had
    # right to 0.05 px. Tuned on random motion, clear air, seeds 0 to 9 (4 px: 0 of 10 hold,
    # 8 px: 5, 12 px: 8), then reported once on seeds 10 to 19: 10 of 10.
    REINIT_AFTER = 3
    REINIT_TOL_PX = 12.0
    COAST_FRAMES = 5     # frames without a measurement before the lock is dropped
    # TASK-A19 (tasks/TASK-A19.md): TASK-A12's J with a new trigger. Jitter moves the beacon up to
    # 20 px a frame, which no model predicts, so the gate rejected detections right to 0.06 px; J adds
    # the innovations' variance to the process noise of position, so the filter follows them, but
    # its trigger, median innovation over 10 px, fired on random motion in clear air (d8579dc, --set
    # Tracker.JITTER_Q=True). A displacement that returns gives the detections' second difference D
    # a lag-1 autocovariance of -4 sigma^2, and a drift, random or not, does not: -mean(D[t] D[t-1])
    # / 4 over JITTER_WINDOW consecutive detections fires it within the bounds, and holds over gaps.
    JITTER_WHITE = True
    JITTER_MIN_PX = 3.0      # sigma of the white displacement, px: the gate passes 99% below it
    JITTER_MAX_PX = 20.0     # the annexure's maximum jitter, px/frame
    JITTER_WINDOW = 20       # consecutive detections: 17 lag-1 products per axis
    RESTART_ON_JUMP = True   # TASK-A26b; on since its three pre-registered bars were met (addendum 2)
    JUMP_PX = 400.0          # TASK-A26b, frozen by its tuning rule (addendum 1)

    def __init__(self, dt=DT, q=900.0, gate_chi2=13.8,   # chi2, 2 dof, ~99.9%
                 deg_per_px=DEG_PER_PX):
        self.dt = dt
        self.deg_per_px = deg_per_px
        # constant-acceleration model: a constant-velocity filter lags badly on
        # curved trajectories, which is the figure-of-eight and circular cases
        self.F = np.array([
            [1, 0, dt, 0, 0.5 * dt * dt, 0],
            [0, 1, 0, dt, 0, 0.5 * dt * dt],
            [0, 0, 1, 0, dt, 0],
            [0, 0, 0, 1, 0, dt],
            [0, 0, 0, 0, 1, 0],
            [0, 0, 0, 0, 0, 1]], float)
        self.H = np.array([[1, 0, 0, 0, 0, 0], [0, 1, 0, 0, 0, 0]], float)
        g = np.array([[dt * dt / 2, 0], [0, dt * dt / 2],
                      [dt, 0], [0, dt], [1.0, 0], [0, 1.0]], float)
        self.Q = g @ g.T * q
        self.gate = gate_chi2
        self.n = 6
        self.x = None
        self.P = None
        self.locked = False
        self.miss = 0
        self.hits = 0
        self._rejected = []     # consecutive gated-out detections, in the current camera frame
        self._dets, self._innov, self._jit_on = [], [], False   # TASK-A19; see JITTER_WHITE

    def ego_shift(self, dpan_deg, dtilt_deg):
        """The camera moved, so every image-plane position shifts by the negative
        of that motion. Applying it to the state keeps the filter in a frame where
        the target moves smoothly."""
        if self.x is None:
            return
        self.x[0] -= dpan_deg / self.deg_per_px
        self.x[1] -= dtilt_deg / self.deg_per_px
        for z in self._rejected + self._dets:
            z -= (dpan_deg / self.deg_per_px, dtilt_deg / self.deg_per_px)

    def start(self, z):
        self.x = np.array([z[0], z[1], 0.0, 0.0, 0.0, 0.0], float)
        self.P = np.diag([25.0, 25.0, 400.0, 400.0, 2500.0, 2500.0])
        self.locked = False
        self.miss = 0
        self.hits = 1
        self._rejected = []

    def step(self, z, snr):
        # a detection too weak to be a beacon is not a detection; without this
        # floor the filter locks onto noise and drags the camera off target
        if z is not None and snr < self.SNR_FLOOR:
            z = None
        if self.x is None:
            if z is not None:
                self.start(z)
            return
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q

        if (self.RESTART_ON_JUMP and not self.locked and z is not None and
                np.hypot(*(np.array(z, float) - self.H @ self.x)) > self.JUMP_PX):
            self.start(z)
            return

        if z is None:
            self.miss += 1
            self.hits = 0
            self._rejected, self._dets = [], []
            if self.miss > self.COAST_FRAMES:   # coast a few frames before declaring loss
                self.locked = False
                if self.miss > 20:       # give up and allow a full-frame re-search
                    self.x = None
            return

        r = max(1.0, 400.0 / max(snr, 1.0))     # measurement noise from SNR
        R = np.diag([r, r])
        y = np.array([z[0], z[1]], float) - self.H @ self.x
        if self.JITTER_WHITE:
            self._dets = (self._dets + [np.array(z, float)])[-self.JITTER_WINDOW:]
            if len(self._dets) == self.JITTER_WINDOW:
                d = np.diff(self._dets, 2, axis=0)
                s2 = -float(np.mean(d[1:] * d[:-1])) / 4.0
                self._jit_on = self.JITTER_MIN_PX ** 2 <= s2 <= self.JITTER_MAX_PX ** 2
            if self.locked:            # J's amount (A12): the variance of the last 15 innovations
                self._innov = (self._innov + [float(np.hypot(*y))])[-15:]
                s2 = (float(np.median(self._innov)) / 1.1774) ** 2 if self._jit_on else 0.0
                self.P[0, 0] += s2     # a 2-D Gaussian's median radius is 1.1774 sigma
                self.P[1, 1] += s2
        S = self.H @ self.P @ self.H.T + R
        try:
            Sinv = np.linalg.inv(S)
        except np.linalg.LinAlgError:
            return
        nis = float(y @ Sinv @ y)
        if self.locked and nis > self.gate:
            self.miss += 1                       # reject the outlier, keep coasting
            self._rejected.append(np.array(z, float))
            last = self._rejected[-self.REINIT_AFTER:]
            if (len(last) == self.REINIT_AFTER and
                    max(np.hypot(*(c - 2 * b + a)) for a, b, c in zip(last, last[1:], last[2:]))
                    <= self.REINIT_TOL_PX):
                v = (last[-1] - last[-2]) / self.dt
                self.x = np.array([*last[-1], *v, 0.0, 0.0], float)
                self.P = np.diag([25.0, 25.0, 400.0, 400.0, 2500.0, 2500.0])
                self.miss = 0
                self._rejected = []
                # Still locked, as the same target. With one target on screen it is: nothing
                # else draws a straight line. With an identical distractor it may not be, and
                # this tracker has no rule for which is designated; that is the identity
                # detector's job (multi_target_run.py), which stays at 0.00% wrong-target
                # frames with this in place, while the stock tracker moved 46.26% -> 46.67%.
                # Dropping the lock to reconfirm instead would cost 3 frames per turn, about
                # 15% loss at 20 px/frame, which fails the loss target this exists to meet.
                return
            if self.miss > self.COAST_FRAMES:
                self.locked = False
            return
        self._rejected = []
        K = self.P @ self.H.T @ Sinv
        self.x = self.x + K @ y
        self.P = (np.eye(self.n) - K @ self.H) @ self.P
        self.miss = 0
        self.hits += 1
        if self.hits >= self.CONFIRM:
            self.locked = True

    @property
    def pos(self):
        if self.x is None:
            return None
        p = Prediction((self.x[0], self.x[1]))
        p.roi = SEARCH_ROI_PX + SEARCH_ROI_GROWTH_PX * self.miss
        return p


# ----------------------------------------------------------------------------
# Pan/tilt controller with an explicit slew-rate limit.
# ----------------------------------------------------------------------------
class Controller:
    def __init__(self, kp=0.55, ki=0.05, max_slew=MAX_SLEW_DEG_S,
                 deg_per_px=DEG_PER_PX, dt=DT):
        self.kp, self.ki = kp, ki
        self.ix = self.iy = 0.0
        self.deg_per_px = deg_per_px
        self.dt = dt
        self.max_step = max_slew * dt       # degrees per frame
        self.saturated_frames = 0

    def update(self, err_px_x, err_px_y, trk=None):
        ex = err_px_x * self.deg_per_px
        ey = err_px_y * self.deg_per_px
        self.ix = max(-0.5, min(0.5, self.ix + ex * self.dt))
        self.iy = max(-0.5, min(0.5, self.iy + ey * self.dt))
        dpan = self.kp * ex + self.ki * self.ix
        dtilt = self.kp * ey + self.ki * self.iy
        mag = math.hypot(dpan, dtilt)
        if mag > self.max_step:
            dpan *= self.max_step / mag
            dtilt *= self.max_step / mag
            self.saturated_frames += 1
        return dpan, dtilt


# ----------------------------------------------------------------------------
# Acquisition, TASK-A14: find a target whose start the system is not told.
# ----------------------------------------------------------------------------
def search_waypoints(fov_x_deg, width, height, limits):
    """Where the search field looks, in order: the study's expanding square at 85% tiles, centre
    first, then each ring by angle (core/acquisition_cdf.py measured that order at 72.2 deg of
    slew over 25 tiles against 86.7 for a serpentine), clamped to the pointing limits. Nine
    waypoints for a 12.5 deg field on the 2000 px screen."""
    tile_x, tile_y = fov_x_deg * 0.85, (fov_x_deg * height / width) * 0.85
    nx = max(1, math.ceil((2 * limits[0]) / tile_x))
    ny = max(1, math.ceil((2 * limits[1]) / tile_y))
    pts = [(ix * tile_x, iy * tile_y, max(abs(ix), abs(iy)))
           for iy in range(-(ny // 2), ny // 2 + 1)
           for ix in range(-(nx // 2), nx // 2 + 1)]
    pts.sort(key=lambda p: (p[2], math.atan2(p[1], p[0])))
    return [(min(limits[0], max(-limits[0], x)), min(limits[1], max(-limits[1], y)))
            for x, y, _ in pts]


def sweep_waypoints(fov_x_deg, width, height, limits):
    """The application's search order, TASK-A16. Where the search field spans the screen's width
    from pan 0, as the 12.5 deg field spans the default 2000 px screen, the camera never pans: the
    centre, then the tilt that puts the field's lower edge on the screen's, then its upper edge, and
    round again. The centre view misses only the bands beyond 4.69 deg of elevation; the first stop
    that sees the far one is 4.69 deg of slew away, against 33.84 for the expanding square. Any
    other screen, wider or taller than three views, keeps search_waypoints()."""
    half_x, half_y = fov_x_deg / 2.0, fov_x_deg * height / width / 2.0
    if half_x + 1e-9 < limits[0] or limits[1] > 3.0 * half_y + 1e-9:
        return search_waypoints(fov_x_deg, width, height, limits)
    e = max(0.0, limits[1] - half_y)
    return [(0.0, 0.0), (0.0, -e), (0.0, e)]


class Acquisition:
    """The two-stage acquisition TASK-A4 measured best, one component every frame loop shares.

    Search at a wide field, where the default screen is one frame wide; on the lock there, point
    at the target and hand over to the tracking field; confirm the lock there. run(), reporting's
    trace() and gui/session.py give it every frame until `done`, the lock at the tracking field,
    then run exactly as before on the tracker it hands them. core/wide_fov_acquisition.py's
    run_two_stage(), the reference, calls it too.

    `instant_handover=True`, with the stage objects that study built, is the study: the camera is
    re-pointed in the one frame of the search lock, up to 7.8 deg where 10 deg/s allows 0.33, and
    baseline/wide_fov_acquisition.json reproduces exactly. The application's setting slews that
    re-pointing at the cap, the search tracker following the target, which needs each stage's
    tracker and controller at its own pixel scale. Both were pre-registered in tasks/TASK-A14.md.
    Stages: "search", "handover" (locked at the search field, slewing), "confirm" (at the tracking
    field, before its lock), "tracking" (done). `drawn` is the stage the last frame was drawn and
    processed in, which names its field: on the frame the handover completes, `stage` is already
    "confirm" while that frame is still the search field's.
    """

    #: Measurement switches, as Detector's are. STUDY gives the loops the study's setting (arm R2a
    #: of tasks/TASK-A14.md). ENABLED False is the application before TASK-A14 (arm T0).
    STUDY = False
    ENABLED = True

    def __init__(self, search_fov_deg, width, height, slew_deg_s, limits, make_stage,
                 instant_handover=False, dt=DT, waypoints=None, switch_box_deg=None):
        self.w, self.h = width, height
        self.search_deg_per_px = search_fov_deg / width
        self.limits = limits
        self.max_step = slew_deg_s * dt
        self.make_stage = make_stage
        self.instant = instant_handover
        self.stage = self.drawn = "search"
        self.detector, self.tracker, self.controller = make_stage("search")
        self.waypoints = waypoints or search_waypoints(search_fov_deg, width, height, limits)
        # TASK-A16: (half width, half height) in deg of the offset at which the application hands
        # over to the tracking field; None keeps the one-step rule alone, as the study has it
        self.switch_box = switch_box_deg
        self.wp = 0
        self.detection = None

    @property
    def done(self):
        return self.stage == "tracking"

    @property
    def wide(self):
        """True while frames are drawn at the search field."""
        return self.stage in ("search", "handover")

    def frame(self, source, t, pan, tilt):
        """This frame, drawn at the stage's field by a source that can draw one."""
        source.view_deg_per_px = self.search_deg_per_px if self.wide else None
        return source.frame(t, pan, tilt)

    def step(self, img, pan, tilt):
        """One frame: detect, track, steer. Returns the camera's new (pan, tilt)."""
        self.drawn = self.stage
        trk, ctl = self.tracker, self.controller
        d = self.detector.detect(img, predict=trk.pos if trk.locked else None)
        trk.step((d[0], d[1]) if d else None, d[2] if d else 0.0)
        self.detection = d
        lx, ly = self.limits
        if self.wide:
            if trk.locked:
                # point at where the search field says the target is
                tp = max(-lx, min(lx, pan + (trk.pos[0] - self.w / 2.0) * self.search_deg_per_px))
                tt = max(-ly, min(ly, tilt + (trk.pos[1] - self.h / 2.0) * self.search_deg_per_px))
                dist = math.hypot(tp - pan, tt - tilt)
                if self.instant or dist <= self.max_step:
                    self.detector, self.tracker, self.controller = self.make_stage("track")
                    self.stage = "confirm"
                    return tp, tt
                self.stage = "handover"
                dpan, dtilt = self.max_step * (tp - pan) / dist, self.max_step * (tt - tilt) / dist
                if self.switch_box is not None:
                    # TASK-A16: the next frame, after this capped step, will hold the target
                    # inside the tracking field less its margin, so it is drawn at that field
                    ox = (trk.pos[0] - self.w / 2.0) * self.search_deg_per_px - dpan
                    oy = (trk.pos[1] - self.h / 2.0) * self.search_deg_per_px - dtilt
                    if abs(ox) <= self.switch_box[0] and abs(oy) <= self.switch_box[1]:
                        self.detector, self.tracker, self.controller = self.make_stage("track")
                        self.stage = "confirm"
            elif trk.x is not None:
                self.stage = "search"
                dpan, dtilt = ctl.update(trk.x[0] - self.w / 2.0, trk.x[1] - self.h / 2.0)
            else:
                self.stage = "search"
                tx, ty = self.waypoints[self.wp]
                dx, dy = tx - pan, ty - tilt
                dist = math.hypot(dx, dy)
                if dist < 0.05:
                    self.wp = (self.wp + 1) % len(self.waypoints)
                    dpan = dtilt = 0.0
                else:
                    step = min(self.max_step, dist)
                    dpan, dtilt = step * dx / dist, step * dy / dist
        else:
            if trk.locked:
                self.stage = "tracking"
                return pan, tilt
            if trk.x is not None:
                dpan, dtilt = ctl.update(trk.x[0] - self.w / 2.0, trk.x[1] - self.h / 2.0)
            else:
                dpan = dtilt = 0.0       # hold: the search field said it is here
        pan = max(-lx, min(lx, pan + dpan))
        tilt = max(-ly, min(ly, tilt + dtilt))
        trk.ego_shift(dpan, dtilt)
        return pan, tilt


def make_acquisition(sc, dt=DT, detector=None, slew_deg_s=None):
    """The search a scenario gets, or None when its target starts where its path does, as all
    twelve do. The only place that decision is made, as make_detector() is for the detector.

    `detector` is the loop's own, shared by both stages (Detector keeps no state between frames);
    `slew_deg_s` overrides the scenario's cap, as the window's Slew limit does.
    """
    if not sc.searches or not Acquisition.ENABLED:
        return None
    det = detector if detector is not None else make_detector(sc)
    slew = sc.max_slew_deg_s if slew_deg_s is None else slew_deg_s
    if Acquisition.STUDY:
        return Acquisition(SEARCH_FOV_X_DEG, sc.width, sc.height, slew, sc.pointing_limit_deg,
                           lambda field: (det, Tracker(), Controller()), instant_handover=True,
                           dt=dt)

    def stage(field):
        dpp = SEARCH_FOV_X_DEG / sc.width if field == "search" else sc.deg_per_px
        # TASK-A30b: the tracking stage is the tracker the run keeps after the hand-over; with the switch on it is the one the
        # application builds (make_tracker reads sc.deg_per_px, this field's pixel scale), so A30's restart applies to it
        trk = make_tracker(sc, dt) if field != "search" and Tracker.HANDOVER_USES_FACTORY else Tracker(dt=dt, deg_per_px=dpp)
        return (det, trk, Controller(max_slew=slew, deg_per_px=dpp, dt=dt))
    # TASK-A16: the application's order and its earlier handover; the study keeps its own
    half_x, half_y = sc.fov_x_deg / 2.0, sc.fov_x_deg * sc.height / sc.width / 2.0
    return Acquisition(SEARCH_FOV_X_DEG, sc.width, sc.height, slew, sc.pointing_limit_deg,
                       stage, dt=dt,
                       waypoints=sweep_waypoints(SEARCH_FOV_X_DEG, sc.width, sc.height,
                                                 sc.pointing_limit_deg),
                       switch_box_deg=(max(0.0, half_x - HANDOVER_MARGIN_DEG),
                                       max(0.0, half_y - HANDOVER_MARGIN_DEG)))


# ----------------------------------------------------------------------------
# Scenario runner. Emits exactly the annexure's performance-log fields.
# ----------------------------------------------------------------------------
def run(sc: Scenario, source: FrameSource = None, verbose=False, detector=None):
    src = source if source is not None else SceneFrameSource(sc)

    # A frame source may declare its own timing, and a supplied .mp4 does. The annexure
    # says 30 fps, but reading the rate out of the file costs one line and assuming it
    # is how a 25 fps file reports an acquisition time that is silently 20% wrong.
    # Sources that declare nothing keep the nominal rate and the scenario's duration, so
    # every simulated number is unchanged.
    src_fps = getattr(src, "fps", None)
    src_n = getattr(src, "n_frames", None)
    dt = 1.0 / float(src_fps) if src_fps else DT

    det = detector if detector is not None else make_detector(sc)
    trk = make_tracker(sc, dt)  # TASK-A30
    ctl = make_controller(sc, dt)  # TASK-A30
    # TASK-A14: a target whose start the system is not told is searched for first. None for the
    # twelve, whose loop below is unchanged.
    acq = make_acquisition(sc, dt, det) if src.steerable else None
    lim_pan, lim_tilt = sc.pointing_limit_deg

    monitor = li.LockIntegrityMonitor() if HOLD_ON_SUSPECT_LOCK else None
    last_dpan = last_dtilt = 0.0

    pan = tilt = 0.0
    n = int(src_n) if src_n else int(sc.duration_s * FPS_NOMINAL)
    errs = []
    locked_frames = 0
    acq_time = None
    reacq_time = None
    loss_started = None
    was_locked = False
    t_compute = 0.0
    # TASK-A24: loss on the frames where the beacon is visible, re-acquisition from reappearance
    vis = VisibleFrames(visibility(src))

    for i in range(n):
        t = i * dt
        suspect = False
        if acq is not None and not acq.done:
            img = acq.frame(src, t, pan, tilt)
            t0 = time.perf_counter()
            pan, tilt = acq.step(img, pan, tilt)
            t_compute += time.perf_counter() - t0
            if not acq.done:
                continue                  # searching: nothing is locked and the camera has moved
            trk = acq.tracker             # locked at the tracking field on this frame
            if HOLD_ON_SUSPECT_LOCK:
                suspect = monitor.update(True, trk.pos, acq.detection)
        else:
            img = src.frame(t, pan, tilt)

            t0 = time.perf_counter()
            pred = trk.pos if trk.locked else None
            d = det.detect(img, predict=pred)
            z = (d[0], d[1]) if d else None
            snr = d[2] if d else 0.0
            
            if HOLD_ON_SUSPECT_LOCK:
                suspect = monitor.update(trk.locked, trk.pos if trk.locked else None, d)
                if suspect:
                    z, snr = None, 0.0
                    
            trk.step(z, snr)
            t_compute += time.perf_counter() - t0

        if trk.locked and acq_time is None:
            acq_time = t
        if was_locked and not trk.locked:
            loss_started = t
        if (not was_locked) and trk.locked and loss_started is not None and reacq_time is None:
            reacq_time = t - loss_started
        was_locked = trk.locked
        vis.step(t, trk.locked)

        if trk.locked:
            locked_frames += 1
            gt = src.truth(t)
            if gt is not None:
                px, py = trk.pos
                errs.append(math.hypot(px - gt[0], py - gt[1]))
        if trk.locked and src.steerable:
            # Centre of the frame we were handed, which is the scenario's sensor and not
            # necessarily the module's 640x480.
            fh, fw = img.shape[:2]
            ex = trk.pos[0] - fw / 2.0
            ey = trk.pos[1] - fh / 2.0
            if HOLD_ON_SUSPECT_LOCK and suspect:
                dpan, dtilt = last_dpan, last_dtilt
            else:
                dpan, dtilt = ctl.update(ex, ey, trk)  # TASK-A30
                last_dpan, last_dtilt = dpan, dtilt
            # a real gimbal has travel limits; without them a bad lock walks the
            # camera off the sky and the run never recovers
            new_pan = max(-lim_pan, min(lim_pan, pan + dpan))
            new_tilt = max(-lim_tilt, min(lim_tilt, tilt + dtilt))
            dpan, dtilt = new_pan - pan, new_tilt - tilt
            pan, tilt = new_pan, new_tilt
            # the filter lives in a camera-compensated frame, so remove the
            # motion we just commanded instead of letting it look like target motion
            trk.ego_shift(dpan, dtilt)

    if errs:
        errs = np.array(errs)
        err_mean = float(np.nanmean(errs))
        err_max = float(np.nanmax(errs))
        err_p95 = float(np.nanpercentile(errs, 95))
    else:
        # No truth on this path, so there is no error to report. NaN, never 0.0: a zero
        # would be a false claim of perfect tracking in a file an evaluator opens. Taken
        # as an explicit branch rather than by letting nanmean warn over an empty slice,
        # because a BP-2 run should not print three NumPy RuntimeWarnings to an
        # evaluator's terminal. The eleven simulated scenarios always populate errs, so
        # every published value is computed by exactly the code that computed it before.
        err_mean = err_max = err_p95 = float("nan")
    fps = n / t_compute if t_compute > 0 else float("inf")
    return {
        "scenario": sc.name,
        "atmosphere": atmosphere_settings(sc),
        "frames": n,
        "acq_s": acq_time,
        "reacq_s": reacq_time,
        "err_mean_px": err_mean,
        "err_max_px": err_max,
        "err_p95_px": err_p95,
        "errs_px": errs,
        "loss_pct": 100.0 * (1.0 - locked_frames / n),
        "fps": fps,
        "sat_pct": 100.0 * ctl.saturated_frames / max(1, locked_frames),
        **vis.result(),
    }


TARGETS = {"acq_s": 2.0, "err_mean_px": 10.0, "loss_pct": 5.0, "reacq_s": 1.0, "fps": 20.0}


# ----------------------------------------------------------------------------
# TASK-A24: target loss while the beacon is visible, re-acquisition from its reappearance.
#
# ISRO's problem statement names the targets (acquisition <= 2 s, tracking error <= 10 px,
# target loss < 5%, re-acquisition <= 1 s, >= 20 FPS) but not when loss and re-acquisition
# are measured. Every scenario forces a 0.9 s blackout, 27 frames at 30 fps, in which there
# is no beacon to hold. loss_pct counts those frames as lost, so a perfect run reads 4.33%,
# and reacq_s runs from the tracker's loss declaration, so its 0.800 s is mostly the blackout.
# Nilay's decision of 2026-09-28: "visible and reappearance first, strict beside". verdict()
# scores the two measures below; loss_pct and reacq_s stay in every result, unchanged.
# ----------------------------------------------------------------------------
def beacon_visible(sc, t):
    """Whether the scene shows the beacon at time t: always, except the forced blackout of
    0.45 s either side of `sc.induce_loss_at_s`. SceneFrameSource.frame() renders by this test."""
    return not abs(t - sc.induce_loss_at_s) < 0.45


def visibility(source):
    """A function of time saying whether `source` shows the beacon, or None if it cannot know.

    A simulated scene knows its blackout. Any other source declares it by carrying a `visible`
    attribute, a function of time, as frames we rendered from a scenario can; a supplied
    recording carries none, so its two visible-frame measures are None.
    """
    declared = getattr(source, "visible", None)
    if declared is not None:
        return declared
    if isinstance(source, SceneFrameSource):
        return lambda t: beacon_visible(source.sc, t)
    return None


class VisibleFrames:
    """The two measures the verdict scores, counted frame by frame (TASK-A24).

    loss_visible_pct            of the frames from the first locked one on where the beacon
                                is visible, the percentage not locked. "From the first lock"
                                leaves out a search for a target whose start is not given;
                                "visible" leaves out the forced blackout.
    reacq_from_reappearance_s   from the first visible frame after the blackout to the first
                                locked frame at or after it, so 0.0 when the lock was held
                                through. Only for a blackout seen after the first lock: a
                                first lock after it is acquisition, not re-acquisition.

    Each is None when it cannot be measured: the source cannot say when the beacon is visible
    (a supplied recording), the run never locked, or, for re-acquisition, no blackout followed
    the first lock or the beacon reappeared and was never locked again. run(), trace() in
    reporting/performance_log.py and gui/session.py's Session each step one on every frame at
    the tracking field, after that frame's lock is known.
    """

    def __init__(self, visible):
        self.visible = visible
        self.locked_once = False
        self.frames = self.lost = 0
        self.hidden = False          # a blackout frame has passed since the first lock
        self.reappeared = None       # the time of the first visible frame after it
        self.reacq = None

    def step(self, t, locked):
        if self.visible is None:
            return
        self.locked_once = self.locked_once or locked
        if not self.locked_once:
            return
        if not self.visible(t):
            self.hidden = True
            return
        self.frames += 1
        self.lost += not locked
        if self.hidden and self.reappeared is None:
            self.reappeared = t
        if self.reappeared is not None and self.reacq is None and locked:
            self.reacq = t - self.reappeared

    def result(self):
        return {"loss_visible_pct": 100.0 * self.lost / self.frames if self.frames else None,
                "reacq_from_reappearance_s": self.reacq,
                # TASK-A24 fix (CodeRabbit #75, core/fsoc_spike.py:1422): whether a blackout
                # actually reappeared, so scored_reacq() can tell "nothing to measure" apart
                # from "reappeared and never relocked".
                "reacq_reappeared": self.reappeared is not None}


def scored_loss(r):
    """The target loss verdict() scores: on visible frames, or loss_pct where a run has none."""
    v = r.get("loss_visible_pct")
    return r["loss_pct"] if v is None else v


def scored_reacq(r):
    """The re-acquisition time verdict() scores: from reappearance, or reacq_s where a run has
    nothing to measure. None passes exactly where reacq_s's own None always has: no
    reappearance was even observed, so there was no loss to recover from. A beacon that
    reappeared and was never locked again is a real failure, not "nothing to measure": score
    it as a miss, never fall back to the earlier strict value (CodeRabbit on #75)."""
    v = r.get("reacq_from_reappearance_s")
    if v is not None:
        return v
    if r.get("reacq_reappeared"):
        return float("inf")
    return r["reacq_s"]


def verdict(r):
    ok = []
    ok.append(r["acq_s"] is not None and r["acq_s"] <= TARGETS["acq_s"])
    ok.append(r["err_mean_px"] <= TARGETS["err_mean_px"])
    ok.append(scored_loss(r) < TARGETS["loss_pct"])
    reacq = scored_reacq(r)
    ok.append(reacq is None or reacq <= TARGETS["reacq_s"])
    ok.append(r["fps"] >= TARGETS["fps"])
    return sum(ok), len(ok)


def fmt(r):
    """One scenario's line. Loss and re-acquisition print the scored measure first and the
    strict one in brackets; None where a run cannot measure it."""
    a = f"{r['acq_s']:.2f}" if r["acq_s"] is not None else "none"
    ra = f"{r['reacq_s']:.2f}" if r["reacq_s"] is not None else "-"
    lv, rv = r.get("loss_visible_pct"), r.get("reacq_from_reappearance_s")
    lv = "None" if lv is None else f"{lv:.2f}"
    rv = "None" if rv is None else f"{rv:.3f}"
    p, q = verdict(r)
    return (f"{r['scenario']:<34} acq {a:>5}s  err {r['err_mean_px']:>6.2f}px "
            f"(p95 {r['err_p95_px']:>6.2f}, max {r['err_max_px']:>7.2f})  "
            f"loss {lv:>5}% ({r['loss_pct']:.2f}%)  reacq {rv:>5}s ({ra}s)  "
            f"{r['fps']:>6.1f} FPS  sat {r['sat_pct']:>5.1f}%   [{p}/{q}]")


def scenarios():
    """The eleven annexure scenarios. The single source of truth for that list.

    `core/scenario_io.py` exports these to files rather than retyping them, and
    `core/test_scenario_io.py` fails if `reporting/performance_log.py`'s copy drifts
    from this one.
    """
    return [
        Scenario("baseline clear circular", motion="circular"),
        Scenario("straight line, haze", motion="straight", atmosphere="haze", noise_sigma=10),
        Scenario("figure8, rain", motion="figure8", atmosphere="rain", noise_sigma=12),
        Scenario("random walk, lowlight", motion="random", atmosphere="lowlight", noise_sigma=10),
        Scenario("fog + poisson", motion="circular", atmosphere="fog", noise_sigma=14, poisson=True),
        Scenario("salt&pepper 10% (annexure max)", motion="circular", salt_pepper=0.10, noise_sigma=8),
        Scenario("jitter 20px/frame (max)", motion="circular", jitter_px=20.0, noise_sigma=8),
        # A 20 px AMPLITUDE wobble, peaking at 3.35 px/frame. It was named "platform 20px/frame (max)"
        # until TASK-A11; the annexure's rate is modelled separately.
        Scenario("platform wobble, 20 px amplitude", motion="circular", platform_wobble_px=20.0,
                 noise_sigma=8),
        Scenario("small spot 5px", motion="circular", spot_px=5.0, noise_sigma=8),
        Scenario("large spot 20px", motion="circular", spot_px=20.0, noise_sigma=8),
        # Every annexure maximum at once. Its platform motion was the 20 px wobble until
        # 2026-09-23, when it moved to the annexure's linear 20 px/frame (decision 8) so the
        # name is true: 411.60 px before, re-measured after.
        Scenario("WORST CASE all-max", motion="random", atmosphere="fog", noise_sigma=20,
                 salt_pepper=0.10, poisson=True, jitter_px=20.0, platform_motion="linear",
                 platform_px=20.0, spot_px=8.0),
        # The annexure's own platform motion at its maximum, TASK-A11: linear, 20 px/frame.
        # Last, so the GUI's scenario numbers 0 to 10 still mean what they meant.
        Scenario("platform linear, 20 px/frame", motion="circular", platform_motion="linear",
                 platform_px=20.0, noise_sigma=8),
        ]


#: The grid's report seeds, TASK-A16's held-out set, pre-registered in tasks/TASK-A16.md: disjoint
#: from every seed this grid ran before its freeze. TASK-A14's, 200 to 219, are now seen; the tuning
#: seeds are 0 to 9.
ANNEXURE_DEFAULT_SEEDS = tuple(range(300, 320))


def annexure_default_scenarios(seeds=ANNEXURE_DEFAULT_SEEDS, slew_deg_s=MAX_SLEW_DEG_S):
    """The annexure's default scenario, TASK-A14: a random start on the 2000 x 2000 screen, the
    camera at its centre, each of the four mandatory motions, every other value the default.

    A separate list, never part of scenarios(): the twelve stay the published grid. Measured by
    core/annexure_default.py into baseline/annexure_default.json.
    """
    return [Scenario(f"annexure default, {motion}, seed {seed}", motion=motion,
                     initial_target_location="random", seed=seed, max_slew_deg_s=slew_deg_s)
            for motion in MOTIONS for seed in seeds]


def annexure_default():
    """The window's entry after the twelve, `gui/main.py --scenario 12`: the annexure's default
    scenario on circular motion, the Scenario default, at seed 0, a tuning seed."""
    return Scenario("annexure default: random start", initial_target_location="random")


# ----------------------------------------------------------------------------
# TASK-A18: the 2000 x 2000 video path, faster and bit-identical. Detector.detect() keeps a
# uint8 frame (every decoded video) as uint8 and calls the helpers below instead of converting the
# whole frame to float32 first; a float frame (every simulated scenario) takes the code it always
# took. They sit here and not beside Detector because docs/submission/FREEZE-TABLE.md cites line
# numbers above (627, 1291) and check_freeze.py fails when a cited line moves.
# ----------------------------------------------------------------------------
def _count_ge255(img):
    """np.count_nonzero(img >= 255), with the count skipped when a uint8 frame holds no 255."""
    if img.dtype == np.uint8 and int(img.max()) < 255:
        return 0
    return int(np.count_nonzero(img >= 255))


def _hist_median(h, d):
    """np.median of the values d[i], each counted h[i] times: the same order statistics."""
    order = np.argsort(d, kind="stable")
    c = np.cumsum(h[order])
    n = int(c[-1])
    lo = d[order[np.searchsorted(c, (n - 1) // 2, side="right")]]
    hi = d[order[np.searchsorted(c, n // 2, side="right")]]
    return float((lo + hi) / 2.0)


def _median_mad(s):
    """float(np.median(s)) and float(np.median(np.abs(s - med))), as detect() took them on float32.

    A uint8 sample gets both from one 256-bin histogram, exactly: the middle values are multiples
    of 0.5 below 256, which float32 holds exactly, as it does their mean, so the float32 route and
    this one produce the same two numbers, and a median is an order statistic a histogram gives
    without a sort.
    """
    if s.dtype != np.uint8:
        med = float(np.median(s))
        return med, float(np.median(np.abs(s - med)))
    h = np.bincount(s.ravel(), minlength=256)
    v = np.arange(256, dtype=np.float64)
    med = _hist_median(h, v)
    return med, _hist_median(h, np.abs(v - med))


def _box3_u8(u, y0, y1, x0, x1):
    """_box3 over a whole uint8 frame, the same float32 map by integer sums.

    Each partial sum of the nine neighbours is an integer of at most 9 x 255, exact in float32 in
    any order, so summing them in uint16, rows then columns, and dividing the float32 total by 9.0
    as _box3 does gives the same bits. Edges wrap as np.roll does, as in _box3.
    """
    fh, fw = u.shape
    assert (y0, y1, x0, x1) == (0, fh, 0, fw), "whole frame only"
    p = np.empty((fh + 2, fw + 2), np.uint8)       # the frame wrapped by one pixel, as np.pad's
    p[1:-1, 1:-1], p[0, 1:-1], p[-1, 1:-1] = u, u[-1], u[0]           # "wrap" would, without
    p[:, 0], p[:, -1] = p[:, -2], p[:, 1]                              # its extra copies
    r = np.add(p[:, :-2], p[:, 1:-1], dtype=np.uint16)
    r += p[:, 2:]
    acc = r[:-2] + r[1:-1]
    acc += r[2:]
    return np.divide(acc, 9.0, dtype=np.float32)   # float32 / 9.0, as _box3 divides


def _load_user_path(csv_path):
    """The per-frame beacon offsets of a user-defined motion, in degrees, shape (frames, 2).

    One header row, then one row per frame: the horizontal and the vertical offset. Row i is the
    frame at t = i / FPS_NOMINAL, and past the last row the last offset holds. A file of any other
    shape is refused here, naming the file, instead of as an IndexError inside frame().
    """
    if not csv_path:
        raise ValueError('motion "user-defined" needs user_defined_csv: the CSV of per-frame '
                         'beacon offsets, in degrees')
    data = np.loadtxt(csv_path, delimiter=',', skiprows=1, ndmin=2)
    if data.shape[0] < 1 or data.shape[1] != 2 or not np.all(np.isfinite(data)):
        raise ValueError(f"{csv_path}: a user-defined path is one header row, then at least one "
                         f"row of exactly two finite numbers (horizontal and vertical offset, in "
                         f"degrees); this file reads as shape {data.shape}")
    return data


def main():
    print("PS 26169 feasibility spike")
    print(f"geometry: {W}x{H}, FOV {FOV_X_DEG} deg, {DEG_PER_PX:.5f} deg/px = "
          f"{URAD_PER_PX:.1f} urad/px, so the 10 px target = "
          f"{10*URAD_PER_PX/1000:.2f} mrad")
    print(f"slew cap {MAX_SLEW_DEG_S} deg/s = {MAX_SLEW_DEG_S*DT/DEG_PER_PX:.1f} px/frame "
          f"of correction authority at {FPS_NOMINAL:.0f} fps")
    print("targets: acq <=2s, err <=10px, loss <5%, reacq <=1s, fps >=20")
    print("loss is scored on frames where the beacon is visible and reacq from its reappearance "
          "(TASK-A24); the strict values, counting the forced 0.9 s blackout, are in brackets")
    print("-" * 152)

    results = []
    for sc in scenarios():
        r = run(sc)
        results.append(r)
        print(fmt(r))

    print("-" * 152)
    passed = sum(1 for r in results if verdict(r)[0] == verdict(r)[1])
    print(f"scenarios meeting all 5 published targets: {passed} of {len(results)}")

    # ---- prove the swappable frame source, which is 30% of the marks ----
    print()
    print("Benchmark Performance-2 rehearsal: same tracker, external frame source")
    sc = Scenario("prerendered handoff", motion="figure8", atmosphere="haze",
                  noise_sigma=10, seed=7)
    gen = SceneFrameSource(sc)
    frames, truths = [], []
    pan = tilt = 0.0
    for i in range(int(sc.duration_s * FPS_NOMINAL)):
        t = i * DT
        frames.append(gen.frame(t, pan, tilt))
        truths.append(gen.truth(t))
    ext = ArrayFrameSource(frames, truths)
    ext.visible = visibility(gen)     # TASK-A24: rendered here, so its blackout is known
    r2 = run(sc, source=ext)
    print(fmt(r2))
    print("tracker consumed externally supplied frames with no change to detect/track/log.")


# TASK-A28 (tasks/TASK-A28-prereg.md): the low-light mode, ON since its four bars were met; LOWLIGHT_MODE False is today's classical detector,
# bit for bit. LOWLIGHT_DARK False is candidate 1 (SNR only), LOWLIGHT_NET False the no-network control. Set here, after every line the freeze table cites.
Detector.LOWLIGHT_MODE, Detector.LOWLIGHT_DARK, Detector.LOWLIGHT_NET = True, True, True


# TASK-A30 (tasks/TASK-A30-prereg.md): velocity feed-forward in the pan-tilt command, OFF: both switches False is today's Controller, bit for bit.
# FEEDFORWARD is candidate 1 (the tracker's velocity added to the step on every frame), FEEDFORWARD_GATED candidate 2 (only while the estimate is fresh
# and not white jitter; it wins when both are True), FEEDFORWARD_GAIN the gain. Set here, after every line the freeze table cites.
Controller.FEEDFORWARD, Controller.FEEDFORWARD_GATED, Controller.FEEDFORWARD_GAIN = False, False, 1.0


def make_controller(sc, dt):
    """The pan-tilt controller a scenario gets. The only place that decision is made: today's Controller unless
    Controller.FEEDFORWARD or FEEDFORWARD_GATED is on (TASK-A30), when core/feedforward.py's, imported here and not at
    the top because it imports this module."""
    kw = dict(max_slew=sc.max_slew_deg_s, deg_per_px=sc.deg_per_px, dt=dt)
    if not (Controller.FEEDFORWARD or Controller.FEEDFORWARD_GATED):
        return Controller(**kw)
    if __package__:
        from . import feedforward
    else:
        import feedforward  # noqa: E401
    return feedforward.FeedForwardController(Controller.FEEDFORWARD_GAIN, Controller.FEEDFORWARD_GATED, **kw)


# TASK-A30 (tasks/TASK-A30-prereg.md, addendum 1): a restart on the first outlier of a fast reversal, ON since its four bars were met; False is the tracker of 6047d87, bit for bit.
# REVERSAL_MIN_PX is the speed (px/frame) below which the restart stays disarmed, REVERSAL_TOL_PX how far the detection may lie from the mirror image
# of the coasted track, REVERSAL_SNR the weakest detection it acts on. Set here, after every line the freeze table cites.
Tracker.REVERSAL_RESTART, Tracker.REVERSAL_MIN_PX, Tracker.REVERSAL_TOL_PX, Tracker.REVERSAL_SNR = True, 10.0, 12.0, 15.0

# TASK-A30b (tasks/TASK-A30b-prereg.md): the reversal restart waits for a second detection on the mirrored track before it acts, so one decoy at the mirror
# point cannot trigger it. False is A30's tracker, bit for bit; it acts only while REVERSAL_RESTART is True. Set here, after every line the freeze table cites.
Tracker.REVERSAL_CONFIRM = False

# TASK-A30b, CodeRabbit on #111: when a scenario searches, the acquisition hand-over builds a base Tracker, so REVERSAL_RESTART does not apply
# after a random-start acquisition. True routes the tracking stage through make_tracker. OFF: turning it on moves every searching cell (the
# 1,200-run scorecard), which cannot be rerun today. False is today's hand-over, bit for bit.
Tracker.HANDOVER_USES_FACTORY = False


def make_tracker(sc, dt):
    """The tracker a scenario gets. The only place that decision is made: today's Tracker unless
    Tracker.REVERSAL_RESTART is on (TASK-A30), when core/reversal.py's, imported here and not at the top because it
    imports this module."""
    if not Tracker.REVERSAL_RESTART:
        return Tracker(dt=dt, deg_per_px=sc.deg_per_px)
    if __package__:
        from . import reversal
    else:
        import reversal  # noqa: E401
    return reversal.ReversalTracker(dt=dt, deg_per_px=sc.deg_per_px)


if __name__ == "__main__":
    main()
