"""TASK-B16: the Live disturbances panel, five controls that act on the run in progress.

Every Tk object here is built, read and written on the Tk thread. What goes to the session is a
plain float or string: the 3D view's worker thread once freed a Tk variable and took the window
down, so no variable, widget or callback of this panel is ever handed to another thread.
"""

import tkinter as tk
from tkinter import ttk

from core import fsoc_spike as fs
from gui.session import LIVE_KEYS, LIVE_NOTE, LIVE_RANGE, LIVE_STEP

# the window's own colours (gui/main.py), repeated because main imports this module
PANEL, TROUGH, ACCENT, WARNING = "#1a2530", "#263746", "#58dfc3", "#ffc370"

LABELS = {"noise_sigma": "Gaussian noise (0-20)", "salt_pepper": "Salt and pepper (0-0.10)",
          "jitter_px": "Camera jitter (0-20 px/frame)", "platform_px": "Platform motion (0-20 px/frame)",
          "atmosphere": "Atmosphere", "contrast_gain": "Contrast gain (0.10-1.00)",
          "brightness_offset": "Brightness offset (-50 to 50)"}
SHOWN = {name: name.replace("lowlight", "low light") for name in fs.ATMOSPHERE}   # core's name -> the list's
CORE = {shown: name for name, shown in SHOWN.items()}


class LivePanel:
    """The controls, the mark that a run was changed, and the hand-over to the session.

    A slider counts whole steps (0.1 of a grey level or pixel, 0.001 of the image), so the arrow keys
    move it by one step and what it says is what the session receives."""

    def __init__(self, parent, wheel, on_mark):
        self.wheel, self.on_mark = wheel, on_mark   # the body's wheel handler; the line under the scenario
        style = ttk.Style(parent)
        style.configure("Live.Horizontal.TScale", background=ACCENT, troughcolor=TROUGH)
        style.map("Live.Horizontal.TScale", background=[("disabled", "#3b4b58")])
        self.frame = ttk.Frame(parent, style="Panel.TFrame", padding=12)
        self.frame.columnconfigure(1, weight=1)
        head = ttk.Frame(self.frame, style="Panel.TFrame")
        head.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 6))
        ttk.Label(head, text="LIVE DISTURBANCES", style="Panel.TLabel",
                  font=("Segoe UI", 11, "bold")).pack(side="left")
        self.mark = tk.StringVar(parent, "")
        ttk.Label(head, textvariable=self.mark, style="Panel.TLabel", foreground=WARNING,
                  font=("Segoe UI", 9, "bold")).pack(side="right")
        self.vars, self.readouts, self.controls, self._seen = {}, {}, {}, {}
        for row, attr in enumerate(LIVE_KEYS, 1):
            ttk.Label(self.frame, text=LABELS[attr], style="Panel.TLabel",
                      font=("Segoe UI", 9)).grid(row=row, column=0, sticky="w", pady=2)
            if attr == "atmosphere":
                self.vars[attr] = tk.StringVar(parent)
                control = ttk.Combobox(self.frame, textvariable=self.vars[attr], state="disabled",
                                       values=list(SHOWN.values()), width=12)
                control.grid(row=row, column=1, columnspan=2, sticky="ew", padx=(8, 0), pady=2)
                control.bind("<MouseWheel>", self.wheel)   # a closed list never steps (TASK-B8b)
            else:
                self.vars[attr] = tk.DoubleVar(parent)
                self.readouts[attr] = tk.StringVar(parent)
                low, high = LIVE_RANGE[attr]
                control = ttk.Scale(self.frame, from_=0, to=round((high - low) / LIVE_STEP[attr]),
                                    orient="horizontal", variable=self.vars[attr], state="disabled",
                                    style="Live.Horizontal.TScale",
                                    command=lambda _value, attr=attr: self._moved(attr))
                control.grid(row=row, column=1, sticky="ew", padx=(8, 8), pady=2)
                ttk.Label(self.frame, textvariable=self.readouts[attr], style="Panel.TLabel",
                          font=("Consolas", 10), width=6, anchor="e").grid(row=row, column=2, sticky="e")
                control.bind("<ButtonPress-1>", lambda event: event.widget.focus_set(), add="+")
                control.bind("<MouseWheel>", lambda event, attr=attr: self._wheel(event, attr))
            self.controls[attr] = control
        ttk.Label(self.frame, text="Acts from the next frame. A run you change here is marked custom.",
                  style="Panel.TLabel", foreground="#a3b3c2", font=("Segoe UI", 8)).grid(
                      row=len(LIVE_KEYS) + 1, column=0, columnspan=3, sticky="w", pady=(6, 0))

    def close(self):
        """Let go of the app's bound methods: the app holds this panel, so holding them back is a
        reference cycle, and a closed window must be freed by reference counting on the Tk thread."""
        self.wheel = self.on_mark = None

    def load(self, scenario):
        """Each control at the loaded scenario's own value, and no mark."""
        values = {attr: getattr(scenario, attr) for attr in LIVE_KEYS}
        preset_gain, preset_offset, _ = fs.ATMOSPHERE[scenario.atmosphere]
        values["contrast_gain"] = scenario.contrast_gain if scenario.contrast_gain is not None else preset_gain
        values["brightness_offset"] = scenario.brightness_offset if scenario.brightness_offset is not None else preset_offset
        self._set(values)

    def begin(self, session):
        """A new run: each control at the value the run starts with, edited entries included."""
        self._set(session.live)

    def enable(self, live):
        for attr, control in self.controls.items():
            if attr == "atmosphere":
                control.configure(state="readonly" if live else "disabled")
            else:
                control.state(["!disabled" if live else "disabled"])

    def sync(self, session):
        """Before each frame: pass the session whatever moved since the last one, as plain values."""
        if not session.live_capable:
            return
        for attr in LIVE_KEYS:
            raw = self.vars[attr].get()
            if raw == self._seen[attr]:
                continue
            self._seen[attr] = raw
            value = CORE[raw] if attr == "atmosphere" else self._value(attr, raw)
            if attr != "atmosphere":
                self.readouts[attr].set(f"{value:g}")
            if session.set_live(attr, value):
                if attr == "atmosphere":
                    preset = fs.ATMOSPHERE[value]
                    for override, effective in zip(("contrast_gain", "brightness_offset"), preset[:2]):
                        if self.vars[override].get() != self._seen[override]:
                            continue   # moved after the atmosphere was chosen (while paused): keep that edit
                        low, _ = LIVE_RANGE[override]
                        position = (effective - low) / LIVE_STEP[override]
                        self.vars[override].set(position)
                        self.readouts[override].set(f"{effective:g}")
                        self._seen[override] = self.vars[override].get()
                self.mark.set(LIVE_NOTE)
                self.on_mark(LIVE_NOTE)

    def _set(self, values):
        for attr, value in values.items():
            if attr == "atmosphere":
                self.vars[attr].set(SHOWN[value])
            else:
                low, _ = LIVE_RANGE[attr]
                self.vars[attr].set((value - low) / LIVE_STEP[attr])
                self.readouts[attr].set(f"{value:g}")
            self._seen[attr] = self.vars[attr].get()
        self.mark.set("")
        self.on_mark("")

    def _value(self, attr, position):
        low, high = LIVE_RANGE[attr]
        return min(max(round(low + round(position) * LIVE_STEP[attr], 3), low), high)

    def _moved(self, attr):
        self.readouts[attr].set(f"{self._value(attr, self.vars[attr].get()):g}")

    @staticmethod
    def _focused(widget):
        return widget.tk.call("focus") == str(widget)

    def _wheel(self, event, attr):
        """The wheel moves a slider only while it has the focus. Anywhere else it scrolls the body
        and leaves the slider alone, so a slider under a resting pointer does not change."""
        scale = event.widget
        if not self._focused(scale) or not scale.instate(["!disabled"]):
            return self.wheel(event)
        position = round(self.vars[attr].get()) + (1 if event.delta > 0 else -1)
        self.vars[attr].set(min(max(position, 0), float(scale.cget("to"))))
        self._moved(attr)
        return "break"
