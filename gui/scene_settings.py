"""TASK-A38: the Scene settings dialog of the 3D Mission View.

Every widget and variable here lives on the Tk thread. What reaches the renderer, and so its render
thread, is a plain float, bool or string through `app.set_scene`. Nothing here touches the
tracking: the settings place the illustration around the beacon direction the simulation gives.
"""

import math
import tkinter as tk
from tkinter import ttk

from gui.mission_view import BEACON_TYPES, MARKER_COLORS, SCENE_RANGES, SWITCHES, VIEW_PRESETS

MUTED, WARNING = "#a3b3c2", "#ffc370"
LOG_STEPS = 1000        # the range slider counts steps along 0.1 to 1,000 km, four decades
ZOOM_STEPS = 100        # the zoom slider counts steps along 80 down to 2 scene units of distance
SWITCH_TEXT = {"labels": "Labels", "frustum": "Field-of-view frustum", "los": "Line of sight (beam)",
               "grid": "Ground grid, range rings", "trail": "Trail", "search_region": "Search region"}
PRESET_TEXT = {"front": "Front", "side": "Side", "top": "Top", "normal": "3/4 default", "mission": "Mission"}
CAMERA = (("cam_x", "X, left / right"), ("cam_y", "Y, height"), ("cam_z", "Z, toward the beacon"))
MISSION = (("altitude_km", "Orbit altitude (km)"), ("lat_deg", "Terminal latitude (deg)"),
           ("incl_deg", "Inclination (deg)"))


def km_from_step(step):
    return 0.1 * 10.0 ** (4.0 * step / LOG_STEPS)


def step_from_km(km):
    return LOG_STEPS * math.log10(max(0.1, km) / 0.1) / 4.0


def dist_from_step(step):
    return 80.0 * (2.0 / 80.0) ** (step / ZOOM_STEPS)


def step_from_dist(dist):
    return ZOOM_STEPS * math.log(80.0 / dist) / math.log(40.0)


def _km_text(km):
    return f"{km:.2f} km" if km < 10 else f"{km:.0f} km"


class SceneSettingsDialog:
    def __init__(self, app):
        self.app = app
        self._syncing = True            # building: setting a variable is not the user moving a control
        self._shows = {}                # slider key -> (how its value reads, step count to value or None)
        self.vars, self.readouts, self.controls = {}, {}, {}
        self.top = tk.Toplevel(app.root)
        self.top.title("Scene settings - 3D Mission View")
        self.top.transient(app.root)
        self.top.resizable(False, False)
        self.top.protocol("WM_DELETE_WINDOW", self.close)
        left = ttk.Frame(self.top, padding=(12, 10, 6, 10))
        right = ttk.Frame(self.top, padding=(6, 10, 12, 10))
        left.grid(row=0, column=0, sticky="n")
        right.grid(row=0, column=1, sticky="n")

        box = self._box(left, "CAMERA (TERMINAL) POSITION, SCENE UNITS")
        for row, (key, text) in enumerate(CAMERA, 1):
            self._slider(box, row, key, text, SCENE_RANGES[key], 0.1, lambda v: f"{v:+.1f}")

        box = self._box(left, "BEACON")
        ttk.Label(box, text="Represents", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        self.vars["beacon_type"] = tk.StringVar(self.top)
        picker = ttk.Combobox(box, textvariable=self.vars["beacon_type"], state="readonly", width=16,
                              values=[name for name, _ in BEACON_TYPES.values()])
        picker.grid(row=1, column=1, columnspan=2, sticky="ew", padx=(8, 0))
        picker.bind("<<ComboboxSelected>>", self._type_chosen)
        self.controls["beacon_type"] = picker
        self._slider(box, 2, "beacon_km", "Range (log scale)", (0, LOG_STEPS), 1, _km_text, to_value=km_from_step)
        self._slider(box, 3, "marker_size", "Marker size", SCENE_RANGES["marker_size"], 0.1, lambda v: f"{v:.1f}x")
        ttk.Label(box, text="Marker colour", style="Panel.TLabel").grid(row=4, column=0, sticky="w", pady=2)
        self.vars["marker_color"] = tk.StringVar(self.top)
        colour = ttk.Combobox(box, textvariable=self.vars["marker_color"], state="readonly", width=16,
                              values=list(MARKER_COLORS))
        colour.grid(row=4, column=1, columnspan=2, sticky="ew", padx=(8, 0))
        colour.bind("<<ComboboxSelected>>", lambda e: self._apply(marker_color=self.vars["marker_color"].get()))
        self.controls["marker_color"] = colour

        box = self._box(left, "SEARCH REGION")
        self._slider(box, 1, "search_deg", "Cone width (deg)", SCENE_RANGES["search_deg"], 0.5, lambda v: f"{v:.1f}")
        ttk.Label(box, text="The run searches 12.5 deg; this resizes the drawing only.\nNot drawn on a mission pass, which needs no search.", style="Panel.TLabel",
                  foreground=MUTED, font=("Segoe UI", 8)).grid(row=2, column=0, columnspan=3, sticky="w")

        box = self._box(right, "VIEW")
        presets = ttk.Frame(box, style="Panel.TFrame")
        presets.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(0, 4))
        for name in VIEW_PRESETS:
            ttk.Button(presets, text=PRESET_TEXT[name], width=9, padding=(2, 3),
                       command=lambda name=name: self.app.set_mission_view(name)).pack(side="left", padx=1)
        self._slider(box, 2, "zoom", "Zoom (distance)", (0, ZOOM_STEPS), 1, lambda v: f"{v:.0f}", to_value=dist_from_step)
        ttk.Button(box, text="Reset view", command=self.app.reset_mission_view).grid(
            row=3, column=0, sticky="w", pady=(4, 0))
        ttk.Label(box, text="Wheel zooms, left-drag orbits, right- or shift-drag pans.", style="Panel.TLabel",
                  foreground=MUTED, font=("Segoe UI", 8)).grid(row=4, column=0, columnspan=3, sticky="w")

        box = self._box(right, "MISSION PASS (MISSION MODE ONLY)")
        for row, (key, text) in enumerate(MISSION, 1):
            self._slider(box, row, key, text, SCENE_RANGES[key], 10 if key == "altitude_km" else 0.1,
                         lambda v: f"{v:g}")
        self.mission_note = ttk.Label(box, text="", style="Panel.TLabel", foreground=WARNING, font=("Segoe UI", 8))
        self.mission_note.grid(row=4, column=0, columnspan=3, sticky="w")

        box = self._box(right, "SHOW")
        for i, key in enumerate(SWITCHES):
            self.vars[key] = tk.BooleanVar(self.top)
            ttk.Checkbutton(box, text=SWITCH_TEXT[key], variable=self.vars[key],
                            command=lambda key=key: self._apply(**{key: self.vars[key].get()})
                            ).grid(row=1 + i // 2, column=i % 2, sticky="w", padx=(0, 8))

        buttons = ttk.Frame(right)
        buttons.pack(fill="x", pady=(2, 0))
        ttk.Button(buttons, text="Reset scene settings", command=self.reset_scene).pack(side="left")
        ttk.Button(buttons, text="Close", command=self.close).pack(side="right")
        ttk.Label(right, text="Settings change the drawing only. The beacon stays on the direction\n"
                  "the simulation gives, so this view never contradicts the camera view.",
                  style="Muted.TLabel", font=("Segoe UI", 8)).pack(anchor="w", pady=(6, 0))
        self._syncing = False
        self.sync()

    @staticmethod
    def _box(parent, title):
        box = ttk.Frame(parent, style="Panel.TFrame", padding=(10, 6, 10, 8))
        box.pack(fill="x", pady=(0, 8))
        box.columnconfigure(1, weight=1)
        ttk.Label(box, text=title, style="Panel.TLabel", font=("Segoe UI", 9, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 2))
        return box

    def _slider(self, box, row, key, text, span, resolution, show, to_value=None):
        """A labelled slider on grid row `row`. `to_value` turns a step count into the setting (the
        two log scales); without it the value is the slider's own, rounded to `resolution`."""
        self.vars[key] = tk.DoubleVar(self.top)
        self.readouts[key] = tk.StringVar(self.top)
        ttk.Label(box, text=text, style="Panel.TLabel").grid(row=row, column=0, sticky="w", pady=2)
        scale = ttk.Scale(box, from_=span[0], to=span[1], variable=self.vars[key], orient="horizontal",
                          length=150, command=lambda _v: self._moved(key, resolution))
        scale.grid(row=row, column=1, sticky="ew", padx=8)
        ttk.Label(box, textvariable=self.readouts[key], style="Panel.TLabel", font=("Consolas", 9),
                  width=9, anchor="e").grid(row=row, column=2, sticky="e")
        self.controls[key] = scale
        self._shows[key] = (show, to_value)

    def _moved(self, key, resolution):
        if self._syncing or self.app is None:
            return
        show, to_value = self._shows[key]
        raw = self.vars[key].get()
        value = to_value(raw) if to_value else round(raw / resolution) * resolution
        self.readouts[key].set(show(value))
        if key == "zoom":
            self.app.set_mission_zoom(value)
        else:
            self._apply(**{key: value})

    def _apply(self, **changes):
        if self._syncing or self.app is None:
            return
        self.app.set_scene(**changes)
        if "beacon_type" in changes or "altitude_km" in changes:
            self.sync()             # a type brings its own range, and the orbit sets the satellite's

    def _type_chosen(self, _event):
        shown = self.vars["beacon_type"].get()
        self._apply(beacon_type=next(k for k, (name, _) in BEACON_TYPES.items() if name == shown))

    def reset_scene(self):
        if self.app is not None:
            self.app.clear_scene()
            self.sync()

    def sync(self):
        """Show what the renderer holds: after a reset, a preset, a wheel step or a new scenario."""
        renderer = self.app.mission_renderer if self.app is not None else None
        if renderer is None:
            return
        self._syncing = True
        try:
            s = renderer.scene_settings()
            for key, (show, to_value) in self._shows.items():
                if key == "zoom":
                    value, raw = renderer.dist, step_from_dist(renderer.dist)
                elif key == "beacon_km":
                    value, raw = s[key], step_from_km(s[key])
                else:
                    value = raw = s[key]
                self.vars[key].set(raw)
                self.readouts[key].set(show(value))
            self.vars["beacon_type"].set(BEACON_TYPES[s["beacon_type"]][0])
            self.vars["marker_color"].set(s["marker_color"] if isinstance(s["marker_color"], str) else "white")
            for key in SWITCHES:
                self.vars[key].set(s[key])
            for key, _ in MISSION:
                self.controls[key].state(["!disabled"] if renderer.is_mission else ["disabled"])
            self.mission_note.configure(text="" if renderer.is_mission
                                        else "Greyed out: this scenario is not a mission pass.")
        finally:
            self._syncing = False

    def close(self):
        """Let go of the app: it holds this dialog, and a closed window is freed by reference counting."""
        app, self.app = self.app, None
        try:
            self.top.destroy()
        except tk.TclError:
            pass
        if app is not None:
            app.scene_dialog = None
