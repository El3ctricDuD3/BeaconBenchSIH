"""Frame-at-a-time GUI adapter. Detection, tracking and control stay in core."""

import json
import math
import os
import sys
import time
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from core import fsoc_spike as fs, scenario_io
from reporting import performance_log as reporting

CHART_WINDOW_S = 10.0


# Label, unit, inclusive minimum, inclusive maximum. See gui/README.md for sources.
FIELDS = {
    "noise_sigma": ("Gaussian noise", "grey levels", 0.0, 20.0),
    "salt_pepper": ("Impulse noise", "fraction", 0.0, 0.10),
    "scint_rytov": ("Turbulence", "Rytov variance", 0.0, 3.806),
    "platform_px": ("Platform vibration", "px/frame", 0.0, 20.0),
    "jitter_px": ("Camera jitter", "px/frame", 0.0, 20.0),
    "speed": ("Target speed", "x nominal", 0.25, 2.0),
    "fov_x": ("Horizontal FOV", "deg", 2.0, 8.0),
    "slew": ("Slew limit", "deg/s", 5.0, 10.0),
}


# TASK-B16: the disturbances a live run can change, by Scenario field. The range is the annexure's,
# read from core/scenario_io.py's own table so it cannot drift from it; the key is what a scenario
# file and the log call the same thing; the step is how finely the window sets it. The fifth,
# atmosphere, is a choice among fs.ATMOSPHERE.
LIVE_NOTE = "custom: changed during the run"
# TASK-A39: a scenario built in the window's builder, or given a fresh seed, is never a preset's number
CUSTOM_PREFIX = "Custom: "
CUSTOM_NOTE = "custom: built in the scenario builder"
LIVE_KEYS = ("noise_sigma", "salt_pepper", "jitter_px", "platform_px", "atmosphere",
             "contrast_gain", "brightness_offset")
_TABLE = {attr: (key, rng) for _, key, attr, _, rng, _ in scenario_io.FIELDS}
LIVE_NAME = {attr: _TABLE[attr][0] for attr in LIVE_KEYS}
LIVE_RANGE = {attr: _TABLE[attr][1] for attr in LIVE_KEYS if attr != "atmosphere"}
LIVE_STEP = {"noise_sigma": 0.1, "salt_pepper": 0.001, "jitter_px": 0.1, "platform_px": 0.1,
             "contrast_gain": 0.01, "brightness_offset": 1.0}
_PROBE_PX = 20.0    # the rate core's own platform setup is asked for, to read its phase per px/frame


@dataclass(frozen=True)
class Settings:
    scenario: fs.Scenario
    speed: float = 1.0
    fov_x: float = fs.FOV_X_DEG
    slew: float = fs.MAX_SLEW_DEG_S

    @property
    def deg_per_px(self):
        return self.fov_x / self.scenario.width      # TASK-A39: the scenario's sensor; 640 for every preset

    @classmethod
    def parse(cls, scenario, values):
        # TASK-A15: which spot detector runs, core's choice by name. Not in FIELDS, which are
        # numbers with ranges; a run that uses the learned scorer says so in its name, which is
        # the name its performance log carries.
        detector = values.get("detector", "classical")
        if detector not in fs.DETECTORS:
            raise ValueError(f"Detector: choose {' or '.join(fs.DETECTORS)}.")
        parsed = {}
        for key, (label, unit, low, high) in FIELDS.items():
            try:
                value = float(values[key])
            except (ValueError, TypeError, KeyError):
                raise ValueError(f"{label}: enter a number from {low:g} to {high:g} {unit}.") from None
            if not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f"{label}: use {low:g} to {high:g} {unit}.")
            parsed[key] = value
        camera = {key: parsed.pop(key) for key in ("speed", "fov_x", "slew")}
        if scenario.searches and camera["fov_x"] != scenario.fov_x_deg:
            # TASK-A14: its search draws the screen at the 12.5 deg search field, and this window's
            # FOV control rescales geometry only, so the two are not combined
            raise ValueError(f"Horizontal FOV: {scenario.name} searches at 12.5 deg and tracks "
                             f"at its own {scenario.fov_x_deg:g} deg; leave it at {scenario.fov_x_deg:g}.")
        changes = [f"{key}={value:g}" for key, value in parsed.items()
                   if value != getattr(scenario, key)]
        changes += [f"{key}={value:g}" for key, value in camera.items()
                    if value != {"speed": 1.0, "fov_x": scenario.fov_x_deg,
                                 "slew": scenario.max_slew_deg_s}[key]]
        if detector != "classical":
            changes.append(f"detector={detector}")
        name = scenario.name + (" [custom: " + ", ".join(changes) + "]" if changes else "")
        return cls(replace(scenario, name=name, detector=detector, **parsed), **camera)


def default_values(scenario):
    return {key: str({"speed": 1.0, "fov_x": scenario.fov_x_deg,
                      "slew": scenario.max_slew_deg_s}[key] if key in ("speed", "fov_x", "slew")
                     else getattr(scenario, key)) for key in FIELDS}


class ConfiguredSource(fs.SceneFrameSource):
    """Adapt geometry and trajectory time, using core's renderer and truth function.

    At default settings every call follows core's exact path. Custom target speed
    changes trajectory time only: dropout, atmosphere and vibration retain real
    simulation time. Random motion uses interpolation on the same seeded walk.
    FOV is a geometric experiment; no new optical/noise model is implied.
    """

    def __init__(self, settings):
        super().__init__(settings.scenario)
        self.settings = settings
        self._time = 0.0
        self._speed_state = {"az": 0.0, "el": 0.0, "vaz": 0.0, "vel": 0.0,
                             "rng": np.random.default_rng(self.sc.seed + 1)}
        self._walk = []
        self._plat = None    # TASK-B16: (phase, time, phase per frame) once the platform rate is changed

    def set_live(self, attr, value, t):
        """TASK-B16: draw every frame from time t on with this disturbance value.

        core reads a scenario's disturbances once per frame, at the top of its frame(), so putting
        the new value on the scenario between two frames is the whole change for four of the five.
        The platform's path is a phase that grows at its rate, so a new rate must carry on from the
        phase the platform has reached: rebuilt from the new rate alone, the platform would jump
        to wherever that rate puts it at time t. Until a control moves, none of this runs and every
        frame is core's own."""
        if attr == "platform_px":
            self._retime_platform(value, t)
        changes = {attr: value}
        if attr == "atmosphere":
            changes.update(contrast_gain=None, brightness_offset=None)
        self.sc = replace(self.sc, **changes)

    def _retime_platform(self, px, t):
        if self._plat is None:
            phase = self._plat_phase_per_frame * t * fs.FPS_NOMINAL
            # core sets the path up for a nonzero rate only; ask it for one instead of copying it
            probe = fs.SceneFrameSource(replace(self.sc, platform_px=_PROBE_PX))
            self._plat_coeffs, self._plat_rate = probe._plat_coeffs, probe._plat_phase_per_frame / _PROBE_PX
        else:
            phase = self._plat[0] + self._plat[2] * (t - self._plat[1]) * fs.FPS_NOMINAL
        self._plat = (phase, t, px * self._plat_rate)

    def frame(self, t, pan, tilt):
        self._time = t
        if self._plat is not None:
            phase = self._plat[0] + self._plat[2] * (t - self._plat[1]) * fs.FPS_NOMINAL
            self._plat_phase_per_frame = phase / (t * fs.FPS_NOMINAL) if t else 0.0
        return super().frame(t, pan, tilt)

    def _world_to_px(self, az, el, pan, tilt):
        settings = self.settings
        if settings.speed != 1.0:
            target_t = self._time * settings.speed
            if self.sc.motion == "random":
                tick = target_t * fs.FPS_NOMINAL
                i = int(tick)
                while len(self._walk) <= i + 1:
                    self._walk.append(fs.beacon_truth(len(self._walk) * fs.DT,
                                                      "random", self._speed_state))
                fraction = tick - i
                az, el = (a + fraction * (b - a)
                          for a, b in zip(self._walk[i], self._walk[i + 1]))
            else:
                az, el = fs.beacon_truth(target_t, self.sc.motion, self._speed_state)
            az, el = self._place(az, el)    # TASK-A14: through the start, if it was not given
        if settings.fov_x == self.sc.fov_x_deg:
            return super()._world_to_px(az, el, pan, tilt)
        return ((az - pan) / settings.deg_per_px + self.sc.width / 2.0,
                (el - tilt) / settings.deg_per_px + self.sc.height / 2.0)


class Session:
    """The orchestration of core.run(), advanced one frame per Tk callback.

    No detector/filter/controller math is reimplemented here. Snapshot positions
    precede ego compensation, so overlays belong to the frame actually displayed.
    Simulation time is frame based, independent of GUI delays and pause duration.
    """

    def __init__(self, settings, source=None, profile=None):
        self.profile = profile
        self.settings = settings
        self.scenario = settings.scenario
        self.source = source if source is not None else ConfiguredSource(settings)
        self.is_video = not self.source.steerable and hasattr(self.source, "fps")
        self.dt = 1.0 / float(getattr(self.source, "fps", fs.FPS_NOMINAL))
        # core's one detector decision (A8), so the window runs what run() runs, the learned
        # scorer included when the scenario asks for it (A15)
        self.detector = fs.make_detector(self.scenario)
        # core's one tracker decision (TASK-A30), so the simulator runs what run() runs, the reversal
        # restart included; a video keeps fs.Tracker, as core/fullscreen_video.py does for the video records
        self.tracker = fs.Tracker(dt=self.dt) if self.is_video else fs.make_tracker(self.scenario, self.dt)
        self.controller = fs.Controller(max_slew=settings.slew, deg_per_px=self.scenario.deg_per_px)   # TASK-A39: the scenario's scale; DEG_PER_PX for every preset
        # TASK-A14: core's search, the one run() and trace() call, for a target whose start the
        # system is not told; None for the twelve. The window's Slew limit is its cap too.
        self.searcher = (fs.make_acquisition(self.scenario, self.dt, self.detector, settings.slew)
                         if self.source.steerable else None)
        self.limits = self.scenario.pointing_limit_deg
        self.pan = self.tilt = 0.0
        self.index = self.locked_frames = 0
        self.total_frames = int(getattr(self.source, "n_frames", self.scenario.duration_s / self.dt))
        if self.total_frames < 1:
            raise ValueError("A run must contain at least one frame.")
        self.errors = []
        self.boresight_offsets = []
        self.chart_samples = deque()  # every source frame within the displayed window
        self.chart_previous_state = None
        self.rows = []
        self.acquisition = self.reacquisition = self.loss_started = None
        self.post_acquisition_frames = 0
        self.was_locked = False
        self.compute_seconds = 0.0
        # TASK-A24: loss on visible frames and re-acquisition from reappearance, core's counter,
        # stepped where run() steps it
        self.visible = fs.VisibleFrames(fs.visibility(self.source))
        self.last = None
        # TASK-B16: what the window has changed while the run was live, from the scenario's own
        # values; only the simulator's disturbances can be changed, a video's cannot
        self.live_capable = isinstance(self.source, ConfiguredSource)
        preset_gain, preset_offset, _ = fs.ATMOSPHERE[self.scenario.atmosphere]
        self.live = {attr: getattr(self.scenario, attr) for attr in LIVE_KEYS}
        self.live["contrast_gain"] = self.scenario.contrast_gain if self.scenario.contrast_gain is not None else preset_gain
        self.live["brightness_offset"] = self.scenario.brightness_offset if self.scenario.brightness_offset is not None else preset_offset
        self.live_changes = []
        self.playback_slowest = 1.0      # TASK-A38: the slowest pace the window played this run at

    def note_playback(self, speed):
        """TASK-A38: the window's playback speed, 1.0 being real time. Slow motion stretches the
        wall-clock wait between frames and nothing else, so no frame, detection or track changes;
        the slowest pace the run was shown at is what its log records."""
        self.playback_slowest = min(self.playback_slowest, float(speed))

    @property
    def done(self):
        return self.index >= self.total_frames

    def step(self):
        if self.done:
            raise StopIteration("The run is complete.")
        t = self.index * self.dt
        acq = self.searcher
        if acq is not None and not acq.done:
            return self._record(self._search(t))
        started = time.perf_counter()
        img = self.source.frame(t, self.pan, self.tilt)
        if self.profile is not None:
            self.profile.record("video_decode" if self.is_video else "simulation", started)
        started = time.perf_counter()
        predicted = self.tracker.pos if self.tracker.locked else None
        detection = self.detector.detect(img, predict=predicted)
        z = (detection[0], detection[1]) if detection else None
        self.tracker.step(z, detection[2] if detection else 0.0)
        self.compute_seconds += time.perf_counter() - started
        if self.profile is not None:
            self.profile.record("detection_tracking", started)
        return self._record(self._account(t, img, detection))

    def display_image(self, snapshot):
        """The frame as the window draws it (A37). A frame at the search field carries the study's
        sky radiometry, 176 counts of background where the tracking field has 18, so drawn as it
        is the camera panel flashes light grey for the first second of every run and then snaps
        dark. The window takes that pedestal's extra counts off the search field's frames and
        draws every other frame as it is. Display only: the detector was handed the frame in the
        snapshot, unchanged."""
        img = snapshot["image"]
        if self.searcher is None or snapshot.get("stage") not in ("search", "handover"):
            return img
        ratio = self.searcher.search_deg_per_px / self.scenario.deg_per_px
        sky = fs.SEARCH_SKY_FRACTION
        wide = min(254.0, 18.0 * (1.0 - sky) + 18.0 * sky * ratio * ratio)   # as fsoc_spike draws it
        return np.clip(img.astype(np.float32) - (wide - 18.0) * self.live["contrast_gain"],
                       0, 255).astype(np.uint8)

    def _record(self, snapshot):
        sample = (snapshot["time"], snapshot["error"], snapshot["lock"])
        self.chart_samples.append(sample)
        cutoff = sample[0] - CHART_WINDOW_S
        while self.chart_samples and self.chart_samples[0][0] < cutoff - 1e-9:
            self.chart_previous_state = self.chart_samples.popleft()[2]
        return snapshot

    def set_live(self, attr, value):
        """TASK-B16: change one disturbance from the next frame on, and record it: the time of the
        first frame that carries it, the control, its old value and its new one. Plain values in,
        so the caller keeps every window object on its own thread. None when it is no change."""
        if not self.live_capable or attr not in LIVE_KEYS:
            raise ValueError(f"{attr}: a live run of the simulator can change {', '.join(LIVE_KEYS)}.")
        if attr == "atmosphere":
            if value not in fs.ATMOSPHERE:
                raise ValueError(f"atmosphere: choose {', '.join(fs.ATMOSPHERE)}.")
        else:
            low, high = LIVE_RANGE[attr]
            if not (math.isfinite(value) and low <= value <= high):
                raise ValueError(f"{LIVE_NAME[attr]}: use {low:g} to {high:g}.")
        old = self.live[attr]
        if value == old:
            return None
        t = self.index * self.dt
        self.source.set_live(attr, value, t)
        self.live[attr] = value
        if attr == "atmosphere":
            self.live["contrast_gain"], self.live["brightness_offset"], _ = fs.ATMOSPHERE[value]
        self.live_changes.append({"time_s": t, "control": LIVE_NAME[attr], "old": old, "new": value})
        return self.live_changes[-1]

    def _search(self, t):
        """One frame of core's search (TASK-A14): drawn at the stage's field, the camera moved by
        the component. On the frame it locks at the tracking field, the run continues as any
        other, on the tracker the search hands over."""
        acq = self.searcher
        started = time.perf_counter()
        img = acq.frame(self.source, t, self.pan, self.tilt)
        if self.profile is not None:
            self.profile.record("simulation", started)
        started = time.perf_counter()
        self.pan, self.tilt = acq.step(img, self.pan, self.tilt)
        self.compute_seconds += time.perf_counter() - started
        if self.profile is not None:
            self.profile.record("detection_tracking", started)
        detection = acq.detection
        if acq.done:
            self.tracker = acq.tracker
            return self._account(t, img, detection)
        z = (detection[0], detection[1]) if detection else None
        self.last = {
            "image": img, "time": t, "truth": self.source.truth(t),
            "position": acq.tracker.pos, "detection": z, "error": None,
            "snr": float(detection[2]) if detection else None,
            "lock": "searching", "pan": self.pan, "tilt": self.tilt, "stage": acq.drawn,
        }
        self.index += 1
        return self.last

    def _account(self, t, img, detection):
        """A frame at the tracking field: acquisition, loss, error and pointing, as run() does."""
        z = (detection[0], detection[1]) if detection else None
        locked = self.tracker.locked
        if locked and self.acquisition is None:
            self.acquisition = t
        if self.acquisition is not None:
            self.post_acquisition_frames += 1
        if self.was_locked and not locked:
            self.loss_started = t
        if not self.was_locked and locked and self.loss_started is not None and self.reacquisition is None:
            self.reacquisition = t - self.loss_started
        self.was_locked = locked
        self.visible.step(t, locked)
        truth = self.source.truth(t)
        position = self.tracker.pos
        error = None
        boresight_offset = None
        if truth is not None:
            boresight_offset = math.hypot(truth[0] - self.scenario.width / 2.0, truth[1] - self.scenario.height / 2.0)
            if self.acquisition is not None:     # the run's statistics start at the first lock
                self.boresight_offsets.append(boresight_offset)
        if locked:
            self.locked_frames += 1
            if truth is not None:
                error = math.hypot(position[0] - truth[0], position[1] - truth[1])
                self.errors.append(error)
        self.last = {
            "image": img, "time": t, "truth": truth, "position": position,
            "detection": z, "error": error, "boresight_offset": boresight_offset,
            "snr": float(detection[2]) if detection else None,
            "lock": "locked" if locked else ("lost" if self.acquisition is not None else "searching"),
            "pan": self.pan, "tilt": self.tilt,
            "stage": "tracking" if self.searcher is not None else None,
        }
        if self.is_video:
            self.rows.append({"frame": self.index, "time_s": t, "locked": locked,
                              "snr": self.last["snr"],
                              "centroid": tuple(float(v) for v in z) if z is not None else None,
                              "track": tuple(float(v) for v in position) if locked else None,
                              "truth": None, "error_px": None})
        started = time.perf_counter()
        if locked and self.source.steerable:
            # Convert through the existing controller's pixel scale. This preserves
            # the angular slew cap and the tracker coordinate system for custom FOV.
            scale = self.settings.deg_per_px / self.scenario.deg_per_px
            dx, dy = self.controller.update((position[0] - self.scenario.width / 2.0) * scale,
                                             (position[1] - self.scenario.height / 2.0) * scale)
            pan = max(-self.limits[0], min(self.limits[0], self.pan + dx))
            tilt = max(-self.limits[1], min(self.limits[1], self.tilt + dy))
            self.tracker.ego_shift((pan - self.pan) / scale, (tilt - self.tilt) / scale)
            self.pan, self.tilt = pan, tilt
        if self.profile is not None:
            self.profile.record("control", started)
        self.index += 1
        return self.last

    def close(self):
        close = getattr(self.source, "close", None)
        if close is not None:
            close()

    def result(self):
        if not self.done:
            raise ValueError("Only completed runs can be exported.")
        errors = np.asarray(self.errors)
        out = {
            "scenario": self.scenario.name, "atmosphere": fs.atmosphere_settings(getattr(self.source, "sc", self.scenario)),
            "frames": self.index,
            "acq_s": self.acquisition, "reacq_s": self.reacquisition,
            "err_mean_px": float(np.mean(errors)) if errors.size else float("nan"),
            "err_max_px": float(np.max(errors)) if errors.size else float("nan"),
            "err_p95_px": float(np.percentile(errors, 95)) if errors.size else float("nan"),
            "loss_pct": 100.0 * (1.0 - self.locked_frames / self.index),
            "fps": self.index / self.compute_seconds if self.compute_seconds else float("inf"),
            "sat_pct": 100.0 * self.controller.saturated_frames / max(1, self.locked_frames),
            **self.visible.result(),
        }
        start = fs.initial_target_px(self.scenario)
        if start is not None:
            out["scene"] = reporting.scene(self.scenario, start)   # TASK-A14: where it started
        if self.live_changes:
            # TASK-B16: a run that was changed while it ran is a custom run and says so in its name,
            # as one whose settings were edited before it does; never a preset's published number
            out["scenario"] = f"{self.scenario.name} [{LIVE_NOTE}]"
        return out


def default_outdir():
    if getattr(sys, "frozen", False):
        # PyInstaller extracts to a temporary directory: logs must outlive that.
        base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
        return base / "BeaconBench" / "reporting" / "out"
    return reporting.DEFAULT_OUTDIR


def live_changes_text(changes):
    """TASK-B16: the summary's block for a run that was changed while it ran."""
    lines = ["", LIVE_NOTE.upper() + ". This is not a published preset's number.",
             f"  {'time s':>8}  {'control':<30}{'old':>10}{'new':>10}"]
    lines += [f"  {c['time_s']:8.3f}  {c['control']:<30}{c['old']!s:>10}{c['new']!s:>10}" for c in changes]
    return "\n".join(lines) + "\n"


def playback_text(speed):
    """TASK-A38: the summary's block for a run that was shown in slow motion."""
    return (f"\nSLOW MOTION PLAYBACK, {speed:g}x. Only the wait between frames was stretched: every frame, "
            "detection and tracking value is the real-time run's. A display rate read in this run is a "
            "playback rate, not a real-time one.\n")


def export_session(session, outdir=None):
    """Use the reporting module's writer and schema, correcting its fixed camera metadata only.

    The reporting module currently hardcodes 4x3 in build_log(). Reuse its serializer/summary;
    do not silently label a custom-camera result as the published geometry.
    """
    if session.is_video:
        if not session.done:
            raise ValueError("Only completed runs can be exported.")
        destination = Path(outdir or default_outdir())
        destination.mkdir(parents=True, exist_ok=True)
        return (reporting.write_frame_log({"rows": session.rows}, destination / "video_centroids.csv"),)
    jp, sp = reporting.write_performance_log([session.result()], outdir or default_outdir())
    settings = session.settings
    scenario = session.scenario
    if (settings.fov_x != fs.FOV_X_DEG or settings.slew != fs.MAX_SLEW_DEG_S
            or (scenario.width, scenario.height) != (fs.W, fs.H)):
        log = json.loads(jp.read_text(encoding="utf-8"))
        urad = math.radians(settings.deg_per_px) * 1e6
        log["geometry"].update(
            sensor_px=[scenario.width, scenario.height],
            fov_deg=[settings.fov_x, settings.fov_x * scenario.height / scenario.width],
            deg_per_px=settings.deg_per_px, urad_per_px=round(urad, 2),
            slew_cap_deg_s=settings.slew)
        log["target_in_angle"]["tracking_error_10px_mrad"] = round(10 * urad / 1000, 3)
        for run in log["runs"]:
            mean = run["mean_tracking_error_px"]
            run["mean_tracking_error_mrad"] = mean * urad / 1000 if mean is not None else None
        jp.write_text(json.dumps(log, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        sp.write_text(reporting.summarise(log), encoding="utf-8")
    if scenario.name.startswith(CUSTOM_PREFIX):
        # TASK-A39: built in the scenario builder, or given a fresh seed: marked custom, with the seed
        # that replays it (the builder's Seed field), in the name and here
        log = json.loads(jp.read_text(encoding="utf-8"))
        log["runs"][0]["custom_run"] = CUSTOM_NOTE
        log["runs"][0]["seed"] = scenario.seed
        jp.write_text(json.dumps(log, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    if session.live_changes:
        # TASK-B16: every change, in both artefacts, under the run's own entry
        log = json.loads(jp.read_text(encoding="utf-8"))
        log["runs"][0]["custom_run"] = LIVE_NOTE
        log["runs"][0]["live_changes"] = session.live_changes
        jp.write_text(json.dumps(log, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        sp.write_text(reporting.summarise(log) + live_changes_text(session.live_changes), encoding="utf-8")
    if session.playback_slowest < 1.0:
        # TASK-A38: a run shown in slow motion says so, so a rate read from it is never a real-time one
        log = json.loads(jp.read_text(encoding="utf-8"))
        log["runs"][0]["playback"] = {"mode": "slow motion", "speed": session.playback_slowest,
                                      "note": "wall-clock pacing only; no tracking value differs from real time"}
        jp.write_text(json.dumps(log, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        sp.write_text(reporting.summarise(log) + (live_changes_text(session.live_changes) if session.live_changes else "")
                      + playback_text(session.playback_slowest), encoding="utf-8")
    return jp, sp
