"""TASK-A39: the "Build a scenario..." dialog and the "New random start" button.

The dialog is generated from `core.scenario_io.FIELDS`, the table every scenario file is read
against, so it offers every parameter a file can carry, with the range the loader enforces, and
cannot drift from the file format: a field added to FIELDS appears here with no change to this
file. Nothing here validates a value. What is typed goes into the file-format dict and is read
back by `scenario_io.from_dict`, so a rejected value is rejected with the loader's own message.

The conversions and rules come first and need no display. The Tk classes follow, and every Tk
object here belongs to the Tk thread: no thread is started.
"""

import math
import re
import time
from dataclasses import replace
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk
from typing import NamedTuple

from core import fsoc_spike as fs
from core.scenario_io import (FIELDS, FORMAT_VERSION, OPTIONAL_WITH_DEFAULT, SECTIONS,
                              ScenarioFileError, dump, from_dict, load, read_path_csv, to_dict)
from gui import session
from gui.session import CUSTOM_NOTE, CUSTOM_PREFIX

BG, PANEL, MUTED, ACCENT, WARNING, ERROR = "#101820", "#1a2530", "#a3b3c2", "#58dfc3", "#ffc370", "#f16d75"
TITLES = {"target": "Target", "disturbances": "Disturbances", "camera": "Camera", "run": "Run",
          "scene": "Scene"}
XY = "x, y"                  # the start location's third choice, beside the loader's named ones

# What a key's own name says about its unit, longest suffix first, and the units it does not say.
_SUFFIX_UNITS = (("_px_per_frame", "px/frame"), ("_deg_s", "deg/s"), ("_px", "px"), ("_deg", "deg"),
                 ("_s", "s"))
_UNITS = {"noise_std_dev": "grey levels", "brightness_offset": "grey levels",
          "salt_pepper_fraction": "fraction of the image", "scintillation_rytov_variance": ""}
# Where a key's own name reads badly as a label. Every other label is made from the key.
_LABELS = {"path_waypoints": "Path waypoints (CSV)", "match_gaussian_flux": "Square carries the Gaussian's signal",
           "user_defined_csv": "User-defined motion CSV", "noise_std_dev": "Gaussian noise",
           "salt_pepper_fraction": "Salt and pepper", "platform_motion_px_per_frame": "Platform motion rate",
           "scintillation_rytov_variance": "Scintillation (Rytov variance)", "fov_x_deg": "Horizontal field of view",
           "screen_width_px": "Sensor width", "screen_height_px": "Sensor height",
           "max_pan_tilt_speed_deg_s": "Max pan/tilt speed", "world_width_px": "Scene width",
           "world_height_px": "Scene height", "induce_loss_at_s": "Forced loss at (negative: none)"}
# The window's own eight settings are narrower than the file format for two of these, and the window
# refuses what is outside them; this names the window's key for a Scenario attribute when it differs.
_WINDOW_KEY = {"fov_x_deg": "fov_x", "max_slew_deg_s": "slew"}
SEED_FLOOR = 1000            # above every seed a study used (tuning 0 to 9, reports 200 to 319)


class Spec(NamedTuple):
    """One row of scenario_io.FIELDS, with what a control needs: a label, a unit and its range."""
    section: str
    key: str
    attr: str
    kind: str
    limit: object
    note: str
    label: str
    unit: str
    low: object
    high: object


def _fmt(value):
    """A number as text that reads back to the same number, without a trailing .0."""
    text = repr(float(value)) if isinstance(value, float) else str(value)
    return text[:-2] if text.endswith(".0") else text


def _spec(row):
    section, key, attr, kind, limit, note = row
    unit, stem = _UNITS.get(key), key
    for suffix, name in _SUFFIX_UNITS:
        if key.endswith(suffix):
            unit, stem = (name if unit is None else unit), key[:-len(suffix)]
            break
    label = _LABELS.get(key, stem.replace("_", " ").capitalize())
    low = high = None
    if kind in ("float", "int"):
        low, high = limit
        narrower = session.FIELDS.get(_WINDOW_KEY.get(attr, attr))
        if narrower is not None:
            low, high = max(low, narrower[2]), min(high, narrower[3])
            if (low, high) != tuple(limit):
                note += ("" if note.endswith(".") else ".") + f" This window runs {_fmt(low)} to {_fmt(high)}."
    return Spec(section, key, attr, kind, limit, note, label, unit or "", low, high)


# Every field the loader reads, in its order, by section. Generated: never a list typed here.
SPECS = tuple(_spec(row) for row in FIELDS)


# ----------------------------------------------------------------------------
# From what is typed to a Scenario, and back
# ----------------------------------------------------------------------------
def _number(text):
    """A typed number, or the text itself when it is not one, so the loader names it."""
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        return text
    try:
        return float(str(text).strip())
    except ValueError:
        return str(text)


def dict_from_values(name, raw):
    """The file-format dict for what the dialog holds, `raw` keyed by (section, key).

    A number is a string the user may have typed anything into, a bool a bool, a choice a string,
    a location (mode, x, y), waypoints a tuple of rows or None. An optional field left blank is left
    out, so the loader's default applies, and waypoints go with motion "path" only.
    """
    out = {"format_version": FORMAT_VERSION, "name": name, **{s: {} for s in SECTIONS}}
    for spec in SPECS:
        value = raw[(spec.section, spec.key)]
        optional = (spec.section, spec.key) in OPTIONAL_WITH_DEFAULT
        if spec.kind in ("float", "int"):
            if optional and not str(value).strip():
                continue
            value = _number(value)
        elif spec.kind == "location":
            mode, x, y = value
            value = mode if mode in spec.limit else [_number(x), _number(y)]
        elif spec.kind == "waypoints":
            if value is None or raw[("target", "motion")] != "path":
                continue
            value = [list(row) for row in value]
        out[spec.section][spec.key] = value
    return out


def custom_name(base_name):
    """The name a scenario built from `base_name` carries: "Custom: <base preset>"."""
    return base_name if base_name.startswith(CUSTOM_PREFIX) else CUSTOM_PREFIX + base_name


def build(base, name, raw):
    """The Scenario for what the dialog holds, or a ScenarioFileError from the loader.

    Left as it was opened, with its default name, it is `base` itself, the preset, not a copy
    that happens to be equal: a run of it is then the published run. Any other scenario carries
    the "Custom: " prefix, so no number of a changed scenario is read as a preset's.
    """
    name = name.strip() or custom_name(base.name)
    if not name.startswith(CUSTOM_PREFIX):
        name = CUSTOM_PREFIX + name
    sc = from_dict(dict_from_values(name, raw), source="scenario")
    if name == custom_name(base.name) and replace(sc, name=base.name) == base:
        return base
    return sc


def values_from_scenario(sc):
    """What the dialog holds for `sc`: the inverse of dict_from_values."""
    body, raw = to_dict(sc), {}
    for spec in SPECS:
        value = body[spec.section].get(spec.key)
        if spec.kind == "bool":
            value = bool(value)
        elif spec.kind == "waypoints":
            value = None if value is None else tuple(tuple(row) for row in value)
        elif spec.kind == "location":
            value = (value, "", "") if isinstance(value, str) else (XY, _fmt(value[0]), _fmt(value[1]))
        elif spec.kind in ("float", "int"):
            value = "" if value is None else _fmt(value)
        elif value is None:
            value = ""
        raw[(spec.section, spec.key)] = value
    return raw


def _step(spec):
    """How far a spinbox arrow moves a number, and the decimals it shows: about 1% of the range."""
    exponent = round(math.log10((spec.high - spec.low) / 100))
    if spec.kind == "int":
        return 10 ** max(0, exponent), 0
    return min(1.0, 10.0 ** exponent), max(0, -exponent)


# ----------------------------------------------------------------------------
# New random start
# ----------------------------------------------------------------------------
_seeds = {"issued": set()}
_SEED_STEM = re.compile(r"^(?:Custom: )?(?:seed \d+, )?")


def fresh_seed():
    """A seed from the clock, within scenario_io's own range and never one already issued."""
    top = next(spec.limit[1] for spec in SPECS if spec.attr == "seed")
    seed = SEED_FLOOR + time.time_ns() // 1000 % (top - SEED_FLOOR)
    while seed in _seeds["issued"]:
        seed += 1
        if seed > top:
            seed = SEED_FLOOR
    _seeds["issued"].add(seed)
    return seed


def restart_name(base_name, seed):
    """"Custom: seed N, <the preset's name>": the seed reads first, where the picker does not clip it."""
    return f"{CUSTOM_PREFIX}seed {seed}, {_SEED_STEM.sub('', base_name, count=1)}"


def caption_text(text, sc):
    """The window's captions and notes quote the default geometry; this gives them the scenario's own.

    A no-op for a scenario at the defaults (640 x 480 over 4 x 3 deg, a 2000 x 2000 screen): every
    replacement writes the text it finds.
    """
    tracking_h = sc.fov_x_deg * sc.height / sc.width
    search_h = fs.SEARCH_FOV_X_DEG * sc.height / sc.width
    return (text.replace("640 × 480", f"{sc.width} × {sc.height}")
                .replace("12.5 x 9.4", f"{fs.SEARCH_FOV_X_DEG:g} x {search_h:.1f}")
                .replace("4 x 3 deg", f"{sc.fov_x_deg:g} x {tracking_h:g} deg")
                .replace("2000 x 2000", f"{sc.world_width_px} x {sc.world_height_px}"))


# ----------------------------------------------------------------------------
# The window's side: what the two buttons do to the app
# ----------------------------------------------------------------------------
def _selected(app):
    return next(sc for sc in app.catalog if sc.name == app.scenario_name.get())


def _idle(app):
    """True when the window can take a new scenario; a finished run is reset, a live one is not touched."""
    if app.video_path is not None:
        app.message.set("Choose Use simulator first: a video has no scenario to build.")
        return False
    if app.phase in ("running", "paused"):
        app.message.set("Reset the run first, then build a scenario.")
        return False
    return True


def adopt(app, sc):
    """Select `sc` in the window and start it, as Start would. The reason it cannot run, or None.

    The window's own rules are asked first (its settings are narrower than a file's for the field of
    view and the turbulence, and it will not search at a field it does not track at), so a scenario
    the window would refuse is refused here, before anything changes.
    """
    try:
        session.Settings.parse(sc, session.default_values(sc))
    except ValueError as error:
        return str(error)
    if app.phase != "ready":
        app.reset()
    if not any(c is sc for c in app.catalog):         # a preset opened and run unchanged is in the list
        app.catalog = [c for c in app.catalog if c.name != sc.name] + [sc]
        app.picker.configure(values=[c.name for c in app.catalog])
    app.detector_name.set(sc.detector)                # start() reads the window's detector, not the scenario's
    app.scenario_name.set(sc.name)
    app.load_scenario()
    app.start()
    if app.session is None and not app.pending_start:
        return app.message.get() or "The run could not start."
    if sc.name.startswith(CUSTOM_PREFIX):
        app._show_mark(CUSTOM_NOTE)                   # begin() cleared the line under the name
    return None


def new_random_start(app):
    """The "New random start" button: the selected scenario under a fresh seed, run as a custom run.
    A run in progress is reset first, as pressing Reset and then Start would.

    Only the seed changes. A random start is drawn from it, so the target starts somewhere new, and
    the seed is in the scenario's name, the window and the performance log: entering it in the
    builder's Seed field replays the run. The default scenario keeps seed 0.
    """
    if app.video_path is not None:
        app.message.set("Choose Use simulator first: a video has no scenario to build.")
        return None
    base, seed = _selected(app), fresh_seed()
    error = adopt(app, replace(base, name=restart_name(base.name, seed), seed=seed))
    if error:
        app.message.set(error)
    elif base.initial_target_location != "random":
        app.message.set(f"Seed {seed}: this scenario's start is not random, so only its noise changes.")
    return seed if error is None else None


def open_builder(app):
    """The "Build a scenario..." button: the dialog, on the scenario selected now."""
    if not _idle(app):
        return None
    return ScenarioBuilder(app.root, _selected(app), lambda sc: adopt(app, sc))


BUTTONS = (("Build a scenario...", open_builder), ("New random start", new_random_start))


# ----------------------------------------------------------------------------
# The dialog
# ----------------------------------------------------------------------------
class _Scrolled(ttk.Frame):
    """A tab whose content scrolls, so the dialog fits a screen shorter than its fields."""

    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = ttk.Frame(self.canvas, padding=(14, 10, 14, 6))
        item = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._region)
        self.canvas.bind("<Configure>", lambda e: (self.canvas.itemconfigure(item, width=e.width), self._region()))
        self.inner.columnconfigure(0, minsize=210)

    def _region(self, event=None):
        """The scroll region is the content, or the view when the content is shorter: then nothing scrolls."""
        self.canvas.configure(scrollregion=(0, 0, self.inner.winfo_reqwidth(),
                                            max(self.inner.winfo_reqheight(), self.canvas.winfo_height())))


class ScenarioBuilder:
    """The dialog. `on_run(scenario)` returns the reason it cannot run, or None: then it closes."""

    def __init__(self, parent, base, on_run):
        self.base, self.on_run = base, on_run
        self.top = top = tk.Toplevel(parent)
        top.title("Build a scenario")
        top.configure(bg=BG)
        ttk.Style(top).configure("TSpinbox", fieldbackground="#263746", foreground="#e7edf2", background=PANEL,
                                 arrowcolor=MUTED, insertcolor="#e7edf2", padding=3)
        top.transient(parent)
        self.vars, self.controls, self.labels, self.tab_of = {}, {}, {}, {}
        self.waypoints = None
        self.name = tk.StringVar(top)
        self.message = tk.StringVar(top)
        self.waypoint_text = tk.StringVar(top)

        head = ttk.Frame(top, padding=(16, 12, 16, 2))
        head.pack(fill="x")
        ttk.Label(head, text="BUILD A SCENARIO", font=("Segoe UI", 13, "bold")).pack(side="left")
        ttk.Label(head, text=f"starts from: {base.name}", style="Muted.TLabel").pack(side="right")
        ttk.Label(top, text="Every parameter of the scenario file, set here. Ranges are ISRO's where the "
                            "annexure gives one. Run starts it in the window; Save writes the file.",
                  style="Muted.TLabel", wraplength=640).pack(anchor="w", padx=16, pady=(0, 6))
        naming = ttk.Frame(top, padding=(16, 0, 16, 6))
        naming.pack(fill="x")
        ttk.Label(naming, text="Name").pack(side="left")
        ttk.Entry(naming, textvariable=self.name).pack(side="left", fill="x", expand=True, padx=(8, 0))

        footer = ttk.Frame(top, padding=(16, 6, 16, 12))
        footer.pack(fill="x", side="bottom")
        for text, command in (("Reset to preset", self.reset), ("Open...", self.open_file), ("Save...", self.save)):
            ttk.Button(footer, text=text, command=command).pack(side="left", padx=(0, 8))
        ttk.Button(footer, text="Run", command=self.run, style="Accent.TButton").pack(side="right")
        ttk.Button(footer, text="Cancel", command=self.close).pack(side="right", padx=8)
        self.notice = tk.Label(top, textvariable=self.message, bg=BG, fg=WARNING, anchor="nw", justify="left",
                               height=3, wraplength=640, font=("Segoe UI", 9))
        self.notice.pack(fill="x", side="bottom", padx=16)

        self.notebook = ttk.Notebook(top)
        self.notebook.pack(fill="both", expand=True, padx=16)
        self.tabs = {}
        for section in SECTIONS:
            self.tabs[section] = _Scrolled(self.notebook)
            self.notebook.add(self.tabs[section], text=TITLES[section])
        rows = dict.fromkeys(SECTIONS, 0)
        for spec in SPECS:
            self._add(self.tabs[spec.section].inner, spec, rows[spec.section])
            self.tab_of[(spec.section, spec.key)] = SECTIONS.index(spec.section)
            rows[spec.section] += 2

        self.reset()
        top.bind("<MouseWheel>", self._wheel)
        top.bind("<Escape>", lambda event: self.close())
        top.protocol("WM_DELETE_WINDOW", self.close)
        self._fit(parent)
        try:
            top.grab_set()          # the window behind it waits; refused only while it is not shown
        except tk.TclError:
            pass

    # -- building the controls -------------------------------------------------
    def _add(self, frame, spec, row):
        key = (spec.section, spec.key)
        text = f"{spec.label} ({spec.unit})" if spec.unit else spec.label
        self.labels[key] = ttk.Label(frame, text=text, font=("Segoe UI", 9, "bold"))
        self.labels[key].grid(row=row, column=0, sticky="w", pady=(6, 0))
        control = self._control(frame, spec)
        control.grid(row=row, column=1, sticky="w", padx=(8, 12), pady=(6, 0))
        if spec.kind in ("float", "int"):
            hint = f"{_fmt(spec.low)} to {_fmt(spec.high)}" + ("  (blank: the default)" if key in OPTIONAL_WITH_DEFAULT else "")
        elif spec.kind == "location":
            hint = f"{', '.join(spec.limit)} or x, y"
        else:
            hint = {"choice": "choose one", "bool": "on or off", "waypoints": "t_s, x_px, y_px",
                    "str": "a CSV file"}[spec.kind]
        ttk.Label(frame, text=hint, style="Muted.TLabel", font=("Segoe UI", 8)).grid(row=row, column=2, sticky="w")
        ttk.Label(frame, text=spec.note, style="Muted.TLabel", font=("Segoe UI", 8), wraplength=600,
                  justify="left").grid(row=row + 1, column=0, columnspan=3, sticky="w", pady=(0, 2))

    def _control(self, frame, spec):
        key = (spec.section, spec.key)
        if spec.kind == "bool":
            self.vars[key] = tk.BooleanVar(self.top)
            self.controls[key] = [ttk.Checkbutton(frame, variable=self.vars[key], text="on")]
            return self.controls[key][0]
        if spec.kind == "choice":
            self.vars[key] = tk.StringVar(self.top)
            box = ttk.Combobox(frame, textvariable=self.vars[key], values=list(spec.limit), state="readonly", width=18)
            box.bind("<<ComboboxSelected>>", lambda event: self._sync())
            box.bind("<MouseWheel>", self._wheel)          # a closed list scrolls the tab, never steps
            self.controls[key] = [box]
            return box
        if spec.kind in ("float", "int"):
            self.vars[key] = tk.StringVar(self.top)
            step, decimals = _step(spec)
            box = ttk.Spinbox(frame, textvariable=self.vars[key], from_=spec.low, to=spec.high, increment=step,
                              format=f"%.{decimals}f", width=16)
            box.bind("<MouseWheel>", self._wheel)
            self.controls[key] = [box]
            return box
        holder = ttk.Frame(frame)
        if spec.kind == "str":
            self.vars[key] = tk.StringVar(self.top)
            widgets = [ttk.Entry(holder, textvariable=self.vars[key], width=24),
                       ttk.Button(holder, text="Browse...", command=self.pick_offsets)]
        elif spec.kind == "waypoints":
            widgets = [ttk.Label(holder, textvariable=self.waypoint_text, width=24),
                       ttk.Button(holder, text="Browse...", command=self.pick_path),
                       ttk.Button(holder, text="Clear", command=self.clear_path)]
        else:                                                     # the start location
            mode, x, y = (tk.StringVar(self.top) for _ in range(3))
            self.vars[key] = (mode, x, y)
            box = ttk.Combobox(holder, textvariable=mode, values=list(spec.limit) + [XY], state="readonly", width=10)
            box.bind("<<ComboboxSelected>>", lambda event: self._sync())
            box.bind("<MouseWheel>", self._wheel)
            widgets = [box, ttk.Label(holder, text="x"), ttk.Entry(holder, textvariable=x, width=6),
                       ttk.Label(holder, text="y"), ttk.Entry(holder, textvariable=y, width=6)]
        for widget in widgets:
            widget.pack(side="left", padx=(0, 4))
        self.controls[key] = widgets
        return holder

    def _set_state(self, key, on):
        for widget in self.controls[key]:
            widget.state(["!disabled" if on else "disabled"])

    def _sync(self):
        """What goes with what: a path with motion path, offsets with user-defined, the flux match with a
        square, and a path's own start. The loader rejects the others; these are not offered."""
        motion = self.vars[("target", "motion")].get()
        self._set_state(("target", "path_waypoints"), motion == "path")
        self._set_state(("target", "user_defined_csv"), motion == "user-defined")
        self._set_state(("target", "match_gaussian_flux"), self.vars[("target", "shape")].get() == "square")
        where = ("scene", "initial_target_location")
        if motion == "path":
            self.vars[where][0].set("trajectory")
        self._set_state(where, motion != "path")
        for widget in self.controls[where][2::2]:                # x and y only with "x, y"
            widget.state(["!disabled" if motion != "path" and self.vars[where][0].get() == XY else "disabled"])

    def _wheel(self, event):
        """The wheel scrolls the tab under the pointer, over a closed list or a number too."""
        tab = self.tabs[SECTIONS[self.notebook.index("current")]]
        tab.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
        return "break"

    def _fit(self, parent):
        """Size to the fields, never past the screen: a shorter screen scrolls the tab."""
        top = self.top
        top.update_idletasks()
        need = max(tab.inner.winfo_reqheight() for tab in self.tabs.values())
        width = max(tab.inner.winfo_reqwidth() for tab in self.tabs.values()) + 60
        for tab in self.tabs.values():
            tab.canvas.configure(height=min(need, max(160, top.winfo_screenheight() - top.winfo_pixels("300p"))),
                                 width=width)
        top.update_idletasks()
        available = top.winfo_screenheight() - top.winfo_pixels("60p")
        height = min(top.winfo_reqheight(), available)
        width = top.winfo_reqwidth()
        top.minsize(width, min(height, 420))
        top.geometry(f"{width}x{height}+{max(0, (top.winfo_screenwidth() - width) // 2)}+{max(0, (available - height) // 2)}")

    # -- reading and filling ---------------------------------------------------
    def values(self):
        """What the dialog holds, `raw` for dict_from_values."""
        raw = {}
        for spec in SPECS:
            key = (spec.section, spec.key)
            if spec.kind == "waypoints":
                raw[key] = self.waypoints
            elif spec.kind == "location":
                raw[key] = tuple(v.get() for v in self.vars[key])
            else:
                raw[key] = self.vars[key].get()
        return raw

    def fill(self, sc):
        raw = values_from_scenario(sc)
        for spec in SPECS:
            key, value = (spec.section, spec.key), raw[(spec.section, spec.key)]
            if spec.kind == "waypoints":
                self.waypoints = value
                self.waypoint_text.set("none" if value is None else f"{len(value)} waypoints, to {value[-1][0]:g} s")
            elif spec.kind == "location":
                for var, part in zip(self.vars[key], value):
                    var.set(part)
            else:
                self.vars[key].set(value)
        self._sync()

    def scenario(self):
        """The Scenario for what is held, or None with the loader's message shown."""
        try:
            raw = self.values()
            key = ("target", "user_defined_csv")
            if raw.get(key) and str(raw[key]).strip():
                resolved = str(Path(str(raw[key]).strip()).absolute())
                raw[key] = resolved
                if key in self.vars:
                    self.vars[key].set(resolved)
            return build(self.base, self.name.get().strip(), raw)
        except ScenarioFileError as error:
            self.fail(str(error))
            return None

    def fail(self, text):
        """Show a message, and mark the field it names: its tab is brought forward, its label reddened."""
        for label in self.labels.values():
            label.configure(foreground="")
        self.message.set(text)
        self.notice.configure(fg=WARNING)
        named = [k for k in self.labels if f"{k[0]}.{k[1]}" in text]
        if named:
            first = min(named, key=lambda k: text.index(f"{k[0]}.{k[1]}"))
            self.notebook.select(self.tab_of[first])
            self.labels[first].configure(foreground=ERROR)

    def note(self, text):
        for label in self.labels.values():
            label.configure(foreground="")
        self.message.set(text)
        self.notice.configure(fg=ACCENT)

    # -- the buttons -----------------------------------------------------------
    def reset(self):
        """Every field back to the preset the dialog opened on."""
        self.fill(self.base)
        self.name.set(custom_name(self.base.name))
        self.note("")

    def run(self):
        sc = self.scenario()
        if sc is None:
            return
        error = self.on_run(sc)
        if error:
            self.fail(error)
        else:
            self.close()

    def save(self, path=None):
        sc = self.scenario()
        if sc is None:
            return
        if path is None:
            path = filedialog.asksaveasfilename(
                parent=self.top, title="Save scenario file", defaultextension=".json",
                initialfile=re.sub(r"[^a-z0-9]+", "-", sc.name.lower()).strip("-") + ".json",
                filetypes=[("Scenario file", "*.json")])
        if not path:
            return
        try:
            dump(sc, path)
        except OSError as error:
            self.fail(f"Could not save {path}: {error}")
        else:
            self.note(f"Saved {path}")

    def open_file(self, path=None):
        if path is None:
            path = filedialog.askopenfilename(parent=self.top, title="Open scenario file",
                                              filetypes=[("Scenario file", "*.json")])
        if not path:
            return
        try:
            sc = load(path)
        except ScenarioFileError as error:
            self.fail(str(error))
            return
        self.fill(sc)
        self.name.set(sc.name)
        self.note(f"Opened {Path(path).name}")

    def pick_path(self, path=None):
        """The target's waypoints from a CSV, read by the loader's own reader; motion becomes path."""
        if path is None:
            path = filedialog.askopenfilename(parent=self.top, title="Target path", filetypes=[("Path CSV", "*.csv")])
        if not path:
            return
        try:
            rows = read_path_csv(path)
        except ScenarioFileError as error:
            self.fail(str(error))
            return
        self.waypoints = rows
        self.waypoint_text.set(f"{len(rows)} waypoints, to {rows[-1][0]:g} s")
        self.vars[("target", "motion")].set("path")
        self._sync()
        self.note("")

    def clear_path(self):
        self.waypoints = None
        self.waypoint_text.set("none")

    def pick_offsets(self, path=None):
        """The per-frame offsets CSV of the annexure's user-defined motion; motion becomes user-defined."""
        if path is None:
            path = filedialog.askopenfilename(parent=self.top, title="Motion offsets", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        self.vars[("target", "user_defined_csv")].set(str(path))
        self.vars[("target", "motion")].set("user-defined")
        self._sync()

    def close(self):
        if self.top is None:
            return
        self.on_run = None                 # the callback holds the app; let it go with the window
        for table in (self.vars, self.controls, self.labels):
            table.clear()
        try:
            self.top.grab_release()
        except tk.TclError:
            pass
        self.top.destroy()
        self.top = None
