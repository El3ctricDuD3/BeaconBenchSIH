"""BeaconBench desktop entry point: python gui/main.py."""

import argparse
from collections import deque
from dataclasses import replace
import importlib
import json
import math
import multiprocessing
from pathlib import Path
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, ttk
import traceback

from PIL import Image, ImageTk

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import ai_scorer, fsoc_spike as fs
from core.scenario_io import ScenarioFileError, path_scenario
from core.video_io import VideoFrameSource, decoder_available
from gui.session import FIELDS, Session, Settings, default_outdir, default_values, export_session
from gui.error_chart import ErrorStrip
from gui.profiling import FrameProfile
from reporting.performance_log import scenarios, write_frame_log
from gui.mission_view import MissionViewRenderer
from gui.mission_worker import MissionWorker
from gui.live_panel import LivePanel
from gui.batch_runs import BatchRuns
from gui.scene_settings import SceneSettingsDialog
from gui.scenario_builder import BUTTONS, caption_text

BG = "#101820"
PANEL = "#1a2530"
TEXT = "#e7edf2"
MUTED = "#a3b3c2"
ACCENT = "#58dfc3"
WARNING = "#ffc370"

# TASK-A14: what the camera is doing while it looks for a target whose start it is not told
STAGE_CAPTIONS = {
    "search": "SEARCHING / 12.5 x 9.4 deg field over the 2000 x 2000 screen",
    "handover": "HANDOVER / slewing onto the target at the 12.5 deg field",
    "confirm": "CONFIRMING / 4 x 3 deg tracking field",
    "tracking": "TRACKING / 4 x 3 deg field",
}

# TASK-A38: the playback speeds. Below 1x only the wall-clock wait between frames grows: the
# simulation's dt, every frame the detector sees and every tracking value stay the same.
PLAYBACK = {"1x": 1.0, "0.5x": 0.5, "0.25x": 0.25, "0.1x": 0.1}

# TASK-A38: the 3D view starts a render when the last one has finished and this long has passed.
# 1/15 s because a render at 640 x 480 takes about 20 ms (p95 27 ms) on the laptop; was 0.2 s (5 a second).
MISSION_REDRAW_INTERVAL = 1.0 / 15.0

# TASK-A40: the metrics text and the error chart change this often (10 a second) while a run plays;
# they are display only, the log keeps every frame, and pause and the end of a run show the last one.
STATS_INTERVAL = 0.1


def catalog():
    """The twelve published scenarios, then the annexure's default, `--scenario 12` (TASK-A14):
    a random start on the 2000 x 2000 screen that the run searches for."""
    return scenarios() + [fs.annexure_default()]


def _train_scorer(result):
    """Body of the training thread: plain data in and out, never the app. Tk belongs to the
    thread that made it: a Variable, a PhotoImage or the root released on another thread raises
    "main thread is not in main loop" and then aborts Python with "Tcl_AsyncDelete: async handler
    deleted by the wrong thread". A closure over the app, or a bound method of it, made this
    thread the last owner of every Tk object whenever the window closed during training."""
    try:
        ai_scorer.trained()
    except Exception as error:   # reported on the Tk thread by _await_training
        result["error"] = error


class BeaconApp:
    def __init__(self, root, *, scenario_index=12, outdir=None, autostart=True,
                 diagnostics=None, exit_on_complete=False, profile=False, video=None,
                 detector="classical", playback="1x"):
        self.profile = FrameProfile() if profile else None
        self.root = root
        self.catalog = catalog()
        self.outdir = Path(outdir) if outdir else default_outdir()
        self.diagnostics = Path(diagnostics) if diagnostics else None
        self.exit_on_complete = exit_on_complete
        self.session = None
        self.video_path = None
        self.video_info = None
        self.decoder_ready = decoder_available()
        self.phase = "ready"
        self.timer = None
        self.display_timer = None
        self.latest_snapshot = None
        self.last_displayed_index = 0
        self.next_process_at = self.next_display_at = None
        self.image = None
        self.mission_renderer = MissionViewRenderer(fs.W, fs.H)
        self.mission_image = None
        self.mission_worker = MissionWorker()     # TASK-A40: the 3D view renders in a process of its own
        self._mission_result = {}     # what the render process left, "image" or "error": plain data
        self.frame_times = deque(maxlen=60)
        self._stats_at = 0.0          # when the metrics text and the error chart were last brought up to date
        self._stage_shown = None      # the stage the camera caption names
        self.active_seconds = 0.0
        self.segment_start = None
        self.displayed_frames = 0
        self.paths = None
        self.error_message = None
        self.started = time.perf_counter()
        self.window_ready_seconds = None
        self.variables = {key: tk.StringVar(root) for key in FIELDS}
        self.metrics = {key: tk.StringVar(root, "—") for key in (
            "fps", "time", "acq", "current", "mean", "max", "lock", "loss", "reacq", "compute",
            "pointing", "snr", "centroid")}
        self.target_marks = {key: tk.StringVar(root, "—") for key in
                             ("acq", "mean", "loss", "reacq", "compute")}
        self.status = tk.StringVar(root, "Ready — configure the next run, then press Start.")
        self.message = tk.StringVar(root, "")
        self.scenario_name = tk.StringVar(root, self.catalog[scenario_index].name)
        self.detector_name = tk.StringVar(root, detector)
        self.playback = tk.StringVar(root, playback)      # TASK-A38: a key of PLAYBACK
        self.slow_mark = tk.StringVar(root, "")
        self.fps_title = tk.StringVar(root, "DISPLAY FPS")
        self.scene_dialog = None      # the Scene settings dialog, while it is open
        self._redraw_retry = None     # the poll that redraws the 3D view after a render in flight
        self.training = None          # the thread training the learned scorer, once per session
        self.pending_start = False    # Start pressed while it trains: start when it finishes
        self.training_timer = None    # the poll that watches it; cancelled on close
        self.training_result = {}     # the training thread's "error", if it raised: shown instead of "ready"
        self._build()
        self.load_scenario()
        self._playback_changed()
        # 1120 x 960 holds the panel at 100% display scaling; at 125-150% the same widgets need
        # more pixels, so grow the window to its content rather than clip the statistics, but
        # never past the screen (TASK-B8): past it, the body scrolls. The taskbar (48 px) and the
        # title bar (31 px) take 79 px at 100%. 60 points is 80 px at 96 dpi and Tk converts it at
        # its own scaling, so the allowance is in this window's pixels whether or not Windows
        # scales the process for it.
        self.root.update_idletasks()
        self._fit_body()
        self.root.update_idletasks()
        available = self.root.winfo_screenheight() - self.root.winfo_pixels("60p")
        height = min(max(960, self.root.winfo_reqheight()), available)
        width = max(1120, self.root.winfo_reqwidth() + self.scrollbar.winfo_reqwidth())
        # A37: the height is already the screen's (the body scrolls past it), so what decides whether
        # main() may open it maximized is the width the layout needs
        self.fits_width = width <= self.root.winfo_screenwidth()
        left, top = max(0, (self.root.winfo_screenwidth() - width) // 2), max(0, (available - height) // 2)
        # TASK-B8b: it can be made shorter by hand, down to the header, sources and footer over a
        # body that still shows 150 points (200 px at 100%) and scrolls the rest
        chrome = self.root.winfo_reqheight() - self.viewport.winfo_reqheight()
        self.root.minsize(width, min(height, chrome + self.root.winfo_pixels("150p")))
        self.root.geometry(f"{width}x{height}+{left}+{top}")
        if video is not None and not self.open_video(video):
            self.error_message = self.message.get()
            autostart = False
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.ready_timer = self.root.after_idle(self._ready)
        if self.error_message and self.exit_on_complete:
            self.root.after(250, self.close)
        if detector == "learned":
            self._prepare_detector()   # start training now, not when Start is pressed
        if autostart:
            self.timer = self.root.after(250, self.start)
        # last, after every step that can raise: this bound method ties the root to the app,
        # and only close() unties it, so an exception above must not leave the pair behind.
        # No Tk callback can run before mainloop, so nothing is missed by setting it here.
        self.root.report_callback_exception = self.callback_error

    def _build(self):
        root = self.root
        root.title("BeaconBench — FSOC tracking lab")
        root.configure(bg=BG)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("Title.TLabel", font=("Segoe UI", 23, "bold"))
        style.configure("Panel.TLabel", background=PANEL)
        style.configure("Metric.TLabel", background=PANEL, font=("Consolas", 18, "bold"))
        style.configure("TButton", padding=(12, 6), font=("Segoe UI", 10))
        style.configure("Accent.TButton", background=ACCENT, foreground=BG)
        style.map("Accent.TButton", background=[("active", "#83f2d9"), ("disabled", "#314c50")])
        style.configure("TEntry", fieldbackground="#263746", foreground=TEXT, padding=4)
        style.configure("TCombobox", fieldbackground="#263746", foreground=TEXT, padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", "#263746")],
                  foreground=[("readonly", TEXT)])
        style.configure("Horizontal.TProgressbar", troughcolor=PANEL, background=ACCENT)
        style.configure("Vertical.TScrollbar", background=PANEL, troughcolor=BG, bordercolor=BG,
                        arrowcolor=MUTED, lightcolor=PANEL, darkcolor=PANEL)

        header = ttk.Frame(root, padding=(24, 8, 24, 4))
        header.pack(fill="x")
        ttk.Label(header, text="BEACONBENCH", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="FSOC TRACKING LAB  /  SIH 26169", style="Muted.TLabel").pack(side="right")
        sources = ttk.Frame(root, padding=(24, 0, 24, 10))
        sources.pack(fill="x")
        self.open_button = ttk.Button(sources, text="Open MP4…", command=self.open_video,
                                      state="normal" if self.decoder_ready else "disabled")
        self.open_button.pack(side="left")
        self.sim_button = ttk.Button(sources, text="Use simulator", command=self.use_simulator)
        self.sim_button.pack(side="left", padx=8)
        # TASK-A39: "Build a scenario..." and "New random start", gui/scenario_builder.py's
        self.scenario_buttons = [ttk.Button(sources, text=text, command=lambda action=action: action(self))
                                 for text, action in BUTTONS]
        for button in self.scenario_buttons:
            button.pack(side="left", padx=(0, 8))
        # TASK-A38: below 1x only the wait between frames grows; the run and its numbers do not change
        ttk.Label(sources, text="Playback speed").pack(side="left", padx=(16, 4))
        self.playback_picker = ttk.Combobox(sources, textvariable=self.playback, state="readonly",
                                            values=list(PLAYBACK), width=6)
        self.playback_picker.pack(side="left")
        self.playback_picker.bind("<<ComboboxSelected>>", self._playback_changed)
        self.playback_picker.bind("<MouseWheel>", self._wheel)
        ttk.Label(sources, textvariable=self.slow_mark, foreground=WARNING,
                  font=("Segoe UI", 9, "bold")).pack(side="left", padx=10)
        self.export_button = ttk.Button(sources, text="Save centroid CSV…", command=self.save_centroids,
                                       state="disabled")
        self.export_button.pack(side="right")
        # TASK-B8: the body sits in a canvas, so it scrolls when the screen is shorter than it
        self.viewport = tk.Canvas(root, bg=BG, highlightthickness=0)
        self.viewport.pack(fill="both", expand=True)
        self.scrollbar = ttk.Scrollbar(root, orient="vertical", command=self.viewport.yview)
        self.viewport.configure(yscrollcommand=self.scrollbar.set)
        body = self.body = ttk.Frame(self.viewport, padding=(24, 0, 24, 0))
        self.body_item = self.viewport.create_window(0, 0, window=body, anchor="nw")
        body.bind("<Configure>", self._fit_body)
        self.viewport.bind("<Configure>", self._fit_body)
        root.bind("<MouseWheel>", self._wheel)
        body.columnconfigure(1, weight=1)
        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="n")
        right = ttk.Frame(body, padding=(24, 0, 0, 0))
        right.grid(row=0, column=1, sticky="new")
        self.config_panel = right
        right.columnconfigure(0, weight=1)

        caption = ttk.Frame(left)
        caption.pack(fill="x", pady=(0, 6))
        self.caption = ttk.Label(caption, text="CAMERA VIEW  /  640 × 480 px")
        self.caption.pack(side="left")
        self.lock_label = ttk.Label(caption, textvariable=self.metrics["lock"], foreground=ACCENT)
        self.lock_label.pack(side="right")
        self.notebook = ttk.Notebook(left)
        self.notebook.pack()
        self.camera_tab = ttk.Frame(self.notebook)
        self.mission_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.camera_tab, text="Camera View")
        self.notebook.add(self.mission_tab, text="3D Mission View")
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self.canvas = tk.Canvas(self.camera_tab, width=fs.W, height=fs.H, bg="#050b10", highlightthickness=0)
        self.canvas.pack()

        self.mission_controls = ttk.Frame(self.mission_tab)
        self.mission_controls.pack(fill="x", pady=2)
        self.auto_orbit_var = tk.BooleanVar(value=False)
        self.auto_orbit_cb = ttk.Checkbutton(self.mission_controls, text="Auto-orbit", variable=self.auto_orbit_var)
        self.auto_orbit_cb.pack(side="left", padx=5)
        self.reset_view_btn = ttk.Button(self.mission_controls, text="Reset View", command=self.reset_mission_view)
        self.reset_view_btn.pack(side="left", padx=5)
        self.scene_btn = ttk.Button(self.mission_controls, text="Scene settings...", command=self.open_scene_settings)
        self.scene_btn.pack(side="left", padx=5)
        ttk.Label(self.mission_controls, text="wheel zooms, drag orbits, right-drag pans",
                  style="Muted.TLabel", font=("Segoe UI", 8)).pack(side="left", padx=8)

        self.mission_canvas = tk.Canvas(self.mission_tab, width=fs.W, height=fs.H, bg="#050b10", highlightthickness=0)
        self.mission_canvas.pack()
        self.mission_image_item = self.mission_canvas.create_image(0, 0, anchor="nw")

        self.mission_canvas.bind("<ButtonPress-1>", self.on_mission_press)
        self.mission_canvas.bind("<B1-Motion>", self.on_mission_drag)
        self.mission_canvas.bind("<ButtonPress-3>", self.on_mission_press)
        self.mission_canvas.bind("<B3-Motion>", lambda event: self.on_mission_drag(event, pan=True))
        self.mission_canvas.bind("<MouseWheel>", self.on_mission_wheel)
        self.mission_last_x = 0
        self.mission_last_y = 0
        self.canvas.create_text(fs.W / 2, fs.H / 2, text="Ready to acquire", fill=MUTED,
                                font=("Segoe UI", 18), tags="placeholder")
        self.mission_canvas.delete("placeholder")
        from gui.link_readout import point_ahead_urad
        pa = point_ahead_urad()
        self.mission_canvas.create_text(fs.W / 2, fs.H / 2, text=f"Ready (point-ahead: {pa:.1f} urad)", fill=MUTED,
                                font=("Segoe UI", 18), tags="placeholder")
        self.image_item = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.create_line(308, 240, 332, 240, fill="#526576")
        self.canvas.create_line(320, 228, 320, 252, fill="#526576")
        self.detection_item = self.canvas.create_rectangle(-20, -20, -10, -10, outline=WARNING, width=2)
        self.track_item = self.canvas.create_oval(-20, -20, -10, -10, outline=ACCENT, width=2)
        self.truth_item = self.canvas.create_line(-20, -20, -10, -10, fill="#80bfff", width=2)
        legend = ttk.Frame(left)
        legend.pack(fill="x", pady=(4, 4))
        for text, color in (("□ Detection", WARNING), ("○ Filter estimate", ACCENT),
                            ("+ Simulated truth", "#80bfff")):
            ttk.Label(legend, text=text, foreground=color).pack(side="left", padx=(0, 20))
        ttk.Label(left, text="TRACKING ERROR  /  LAST 10 S", style="Muted.TLabel",
                  font=("Segoe UI", 8)).pack(anchor="w", pady=(0, 2))
        self.error_chart = ErrorStrip(left, bg=PANEL, muted=MUTED, accent=ACCENT)
        self.error_chart.pack(fill="x", pady=(0, 4))
        ttk.Label(left, text="State: amber searching  /  green locked  /  red lost  /  blue re-acquired",
                  style="Muted.TLabel", font=("Segoe UI", 8)).pack(anchor="w", pady=(0, 4))
        self.progress = ttk.Progressbar(left, maximum=100)
        self.progress.pack(fill="x", pady=(0, 4))
        # Keep the camera and error chart in one column. The summary uses the room below
        # Live Disturbances so a 1080p window shows every readout without scrolling.
        extra = ttk.Frame(body)
        summary = ttk.Frame(extra)
        tiles = ttk.Frame(summary)
        tiles.pack(fill="x")
        for i, (key, label) in enumerate((("fps", "DISPLAY FPS"), ("time", "SOURCE TIME"),
                                         ("mean", "MEAN ERROR"), ("snr", "DETECTION SNR"))):
            tile = ttk.Frame(tiles, style="Panel.TFrame", padding=12)
            tile.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            tiles.columnconfigure(i, weight=1)
            ttk.Label(tile, style="Panel.TLabel", font=("Segoe UI", 8),
                      **({"textvariable": self.fps_title} if key == "fps" else {"text": label})).pack(anchor="w")
            ttk.Label(tile, textvariable=self.metrics[key], style="Metric.TLabel").pack(anchor="w", pady=(6, 0))
        self.source_details = ttk.Label(summary, style="Muted.TLabel", wraplength=550)
        self.source_details.pack(anchor="w", pady=(10, 2))
        self.truth_notice = ttk.Label(summary, style="Muted.TLabel", wraplength=550)
        self.truth_notice.pack(anchor="w")

        ttk.Label(right, text="RUN CONFIGURATION", font=("Segoe UI", 11, "bold")).grid(row=0, sticky="w", pady=(0, 10))
        self.picker = ttk.Combobox(right, textvariable=self.scenario_name, state="readonly",
                                  values=[sc.name for sc in self.catalog], width=35)
        self.picker.grid(row=1, sticky="ew")
        self.picker.bind("<<ComboboxSelected>>", self.load_scenario)
        self.preset_details = ttk.Label(right, style="Muted.TLabel", wraplength=375)
        self.preset_details.grid(row=2, sticky="w", pady=(6, 12))
        fields = ttk.Frame(right)
        fields.grid(row=3, sticky="ew")
        fields.columnconfigure(0, weight=1)
        fields.columnconfigure(1, weight=1)
        self.entries = []
        for i, (key, (label, unit, low, high)) in enumerate(FIELDS.items()):
            cell = ttk.Frame(fields, padding=(0, 0, 10 if i % 2 == 0 else 0, 1))
            cell.grid(row=i // 2, column=i % 2, sticky="ew")
            ttk.Label(cell, text=label, font=("Segoe UI", 9)).pack(anchor="w")
            entry = ttk.Entry(cell, textvariable=self.variables[key], width=12)
            entry.pack(fill="x", pady=(3, 0))
            ttk.Label(cell, text=f"{low:g}–{high:g} {unit}", style="Muted.TLabel",
                      font=("Segoe UI", 8)).pack(anchor="w")
            self.entries.append(entry)
        # TASK-A15: core's detector choice, the classical detector or the learned spot scorer
        cell = ttk.Frame(fields, padding=(0, 0, 10, 1))
        cell.grid(row=(len(FIELDS) + 1) // 2, column=0, sticky="ew")
        ttk.Label(cell, text="Detector", font=("Segoe UI", 9)).pack(anchor="w")
        self.detector_picker = ttk.Combobox(cell, textvariable=self.detector_name, state="readonly",
                                            values=list(fs.DETECTORS), width=12)
        self.detector_picker.pack(fill="x", pady=(3, 0))
        self.detector_picker.bind("<<ComboboxSelected>>", self._prepare_detector)
        for picker in (self.picker, self.detector_picker):
            picker.bind("<MouseWheel>", self._wheel)    # TASK-B8b: runs before the combobox's own
        names = {"classical": "classical detector", "learned": "AI spot scorer",
                 "cnn": "CNN re-ranker (AI)"}
        self.detector_legend = ttk.Label(
            cell, text="  /  ".join(f"{name}: {names.get(name, name)}"
                                   for name in fs.DETECTORS), style="Muted.TLabel",
            wraplength=370, font=("Segoe UI", 8))
        self.detector_legend.pack(anchor="w")
        # TASK-A29: the annexure's user-defined motion, waypoints from a CSV, beside the Detector
        cell = ttk.Frame(fields, padding=(0, 0, 0, 1))
        cell.grid(row=(len(FIELDS) + 1) // 2, column=1, sticky="ew")
        ttk.Label(cell, text="Target path", font=("Segoe UI", 9)).pack(anchor="w")
        self.path_button = ttk.Button(cell, text="Load path...", command=self.load_path)
        self.path_button.pack(fill="x", pady=(3, 0))
        ttk.Label(cell, text="CSV: t_s, x_px, y_px", style="Muted.TLabel",
                  font=("Segoe UI", 8)).pack(anchor="w")
        self.feedback = ttk.Label(right, textvariable=self.message, foreground=WARNING,
                                  wraplength=370, font=("Segoe UI", 9))
        self.feedback.grid(row=4, sticky="ew", pady=(2, 4))
        buttons = ttk.Frame(right)
        buttons.grid(row=5, sticky="ew", pady=(4, 8))
        self.start_button = ttk.Button(buttons, text="Start", command=self.start, style="Accent.TButton")
        self.start_button.pack(side="left", expand=True, fill="x")
        self.pause_button = ttk.Button(buttons, text="Pause", command=self.pause, state="disabled")
        self.pause_button.pack(side="left", padx=6, expand=True, fill="x")
        ttk.Button(buttons, text="Reset", command=self.reset).pack(side="left", expand=True, fill="x")
        stats = ttk.Frame(right, style="Panel.TFrame", padding=14)
        stats.grid(row=6, sticky="ew")
        stats.columnconfigure(1, weight=1)
        # All five of ISRO's targets are on screen while a run is live: acquisition, error, loss,
        # re-acquisition and the processing rate.
        self.target_labels = {}
        for row, (label, key, target) in enumerate((("Acquisition time", "acq", "acq"),
                                                   ("Mean error", "mean", "mean"),
                                                   ("Current error", "current", None),
                                                   ("Maximum error", "max", None),
                                                   ("Target loss (visible; strict)", "loss", "loss"),
                                                   ("Re-acquisition (reappearance; strict)", "reacq", "reacq"),
                                                   ("Processing rate", "compute", "compute"),
                                                   ("Camera pan / tilt", "pointing", None),
                                                   ("Centroid (source px)", "centroid", None))):
            ttk.Label(stats, text=label, style="Panel.TLabel").grid(row=row, column=0, sticky="w", pady=1)
            ttk.Label(stats, textvariable=self.metrics[key], style="Panel.TLabel",
                      font=("Consolas", 10)).grid(row=row, column=1, sticky="e", padx=(8, 0))
            if target is not None:
                mark = ttk.Label(stats, textvariable=self.target_marks[target], style="Panel.TLabel",
                                 font=("Consolas", 9, "bold"), foreground=MUTED)
                mark.grid(row=row, column=2, sticky="e", padx=(8, 0))
                self.target_labels[target] = mark
        ttk.Label(right, text="Display FPS includes rendering. Processing rate measures detection + tracking only.",
                  style="Muted.TLabel", wraplength=370, font=("Segoe UI", 9)).grid(row=7, sticky="w", pady=(8, 0))
        # The third column holds live controls and the summary. On a narrow screen it moves
        # below the configuration, where the existing scroll behavior keeps it reachable.
        extra.grid(row=0, column=2, sticky="new", padx=(24, 0))
        from gui.link_readout import LinkReadout, point_ahead_urad
        self.link_readout = LinkReadout(extra, BG, PANEL, TEXT, MUTED, ACCENT, WARNING)
        self.link_readout.pack(fill="x", pady=(0, 12))
        self.live = LivePanel(extra, self._wheel, self._show_mark)
        self.live.frame.pack(fill="x")
        self.batch = BatchRuns(self, extra, row=None)      # TASK-A44: the chance of meeting each target
        summary.pack(fill="x", pady=(12, 0))
        self.extra_column = extra
        footer = ttk.Frame(root, padding=(24, 10, 24, 16))
        footer.pack(fill="x", side="bottom", before=self.viewport)   # the body gives way, not this
        ttk.Label(footer, textvariable=self.status, wraplength=1050).pack(anchor="w")

    def _on_tab_changed(self, event):
        if getattr(self, "_tab_retry", None) is not None:   # at most one retry waits for a render
            self.root.after_cancel(self._tab_retry)
            self._tab_retry = None
        if self.notebook.select() != str(self.mission_tab):
            return
        if not self.latest_snapshot:
            self.redraw_mission()          # TASK-A38: before a run, the scene as its settings have it
            return
        thread = getattr(self, "_mission_job", None)
        if thread is not None and thread.is_alive():   # a render is in flight: ask again when it ends
            self._tab_retry = self.root.after(50, self._on_tab_changed, None)
            return
        self._render_latest(force_mission=True)       # running, paused or complete
        if self.phase != "running":                   # no next frame will apply the image, so poll for it
            self.root.after(50, self._apply_mission_when_done, getattr(self, "_run_generation", 0))

    def _apply_mission_when_done(self, run):
        if run != getattr(self, "_run_generation", 0):   # Reset since: that render belongs to the old run
            return
        thread = getattr(self, "_mission_job", None)
        if thread is not None and thread.is_alive():
            self.root.after(50, self._apply_mission_when_done, run)
            return
        self._apply_mission_answer()   # shown only while the tab is visible; selecting it again asks anew

    def on_mission_press(self, event):
        self.mission_last_x = event.x
        self.mission_last_y = event.y

    def on_mission_drag(self, event, pan=False):
        dx = event.x - self.mission_last_x
        dy = event.y - self.mission_last_y
        self.mission_last_x = event.x
        self.mission_last_y = event.y
        renderer = self.mission_renderer
        if renderer:
            # TASK-A38: left-drag orbits; right-drag or shift-left-drag slides the scene
            (renderer.pan_view if pan or event.state & 0x0001 else renderer.orbit)(dx, dy)
            self._view_changed()

    def on_mission_wheel(self, event):
        """TASK-A38: the wheel zooms the 3D view; "break" keeps the body from scrolling under it."""
        if self.mission_renderer:
            self.mission_renderer.zoom(event.delta / 120.0)
            self._view_changed()
        return "break"

    def _view_changed(self):
        self.redraw_mission()
        if self.scene_dialog is not None:
            self.scene_dialog.sync()

    def set_mission_view(self, name):
        if self.mission_renderer:
            self.mission_renderer.set_view(name)
            self._view_changed()

    def set_mission_zoom(self, dist):
        if self.mission_renderer:
            self.mission_renderer.dist = dist
            self.redraw_mission()

    def reset_mission_view(self):
        # the same framing the view opens on: the mission pass has its own
        if self.mission_renderer:
            self.set_mission_view("mission" if self.mission_renderer.is_mission else "normal")

    def set_scene(self, **changes):
        """TASK-A38: a Scene settings change, plain values only; it places the illustration and
        never reaches the tracking."""
        if self.mission_renderer:
            self.mission_renderer.set_scene(**changes)
            self.redraw_mission()

    def clear_scene(self):
        if self.mission_renderer:
            self.mission_renderer.clear_scene()
            self._view_changed()

    def open_scene_settings(self):
        if not self.mission_renderer:
            return
        if self.scene_dialog is not None:
            self.scene_dialog.top.lift()
        else:
            self.scene_dialog = SceneSettingsDialog(self)

    def redraw_mission(self):
        """Show a changed setting or view now, unless a running frame will (TASK-A38): while a run
        is live the next redraw, at most 15 a second, carries it. Before any run the scene is drawn
        as it stands, the beacon dead ahead."""
        if not self.mission_renderer or self.phase == "running":
            return
        mission_visible = (self.notebook.select() == str(self.mission_tab))
        if not mission_visible:
            return
        thread = getattr(self, "_mission_job", None)
        if thread is not None and thread.is_alive():      # one render at a time: ask again when it ends
            if self._redraw_retry is None:
                self._redraw_retry = self.root.after(60, self._retry_redraw)
            return
        if self.latest_snapshot is not None:
            self._render_latest(force_mission=True)
        else:
            self._mission_result = {}
            self._mission_job = self.mission_worker.submit(
                self.mission_renderer, 0.0, 0.0, (fs.W / 2.0, fs.H / 2.0), fs.DEG_PER_PX,
                self._mission_result)
        self.root.after(50, self._apply_mission_when_done, getattr(self, "_run_generation", 0))

    def _retry_redraw(self):
        self._redraw_retry = None
        self.redraw_mission()

    def _playback_speed(self):
        return PLAYBACK[self.playback.get()]

    def _playback_changed(self, event=None):
        """TASK-A38: label a slowed window everywhere a wall-clock rate shows, and tell the session
        so its log says slow motion."""
        slow = self._playback_speed() < 1.0
        self.slow_mark.set(f"SLOW MOTION {self.playback.get()}: playback only, tracking unchanged" if slow else "")
        self.fps_title.set(f"PLAYBACK FPS ({self.playback.get()})" if slow else "DISPLAY FPS")
        if self.session is not None and self.phase in ("running", "paused"):
            self.session.note_playback(self._playback_speed())

    def _ready(self):
        self.ready_timer = None
        self.window_ready_seconds = time.perf_counter() - self.started
        self._write_diagnostics()

    def _fit_body(self, event=None):
        """TASK-B8: the scroll region follows the body, and the scrollbar shows only while the
        body is taller than the room the window leaves it."""
        width, height = self.body.winfo_reqwidth(), self.body.winfo_reqheight()
        self.viewport.configure(width=width, height=height, scrollregion=(0, 0, width, height))
        if self.viewport.winfo_height() <= 1:
            return                                  # not laid out yet
        self.viewport.itemconfigure(self.body_item, width=self.viewport.winfo_width())
        if height > self.viewport.winfo_height():
            if not self.scrollbar.winfo_manager():
                self.scrollbar.pack(side="right", fill="y", before=self.viewport)
        elif self.scrollbar.winfo_manager():
            self.scrollbar.pack_forget()
            self.viewport.yview_moveto(0)

    def _wheel(self, event):
        """The wheel scrolls the body while the scrollbar shows, over a closed picker too
        (TASK-B8b): bound on each picker as well, its "break" there stops the combobox's own
        binding, which would step the value. An open list is a toplevel of its own, outside
        both bindings, so Tk's list handling applies to it."""
        if self.scrollbar.winfo_manager():
            self.viewport.yview_scroll(-1 if event.delta > 0 else 1, "units")
        return "break"

    def load_scenario(self, event=None):
        if self.phase != "ready":
            return
        sc = next(sc for sc in self.catalog if sc.name == self.scenario_name.get())
        if hasattr(self, "mission_renderer") and self.mission_renderer is not None:
            self.mission_renderer.reset(sc.name, sc.motion)
            if self.scene_dialog is not None:
                self.scene_dialog.sync()
        for key, value in default_values(sc).items():
            self.variables[key].set(value)
        self.preset_details.configure(text=f"{sc.motion} · {sc.atmosphere} · {sc.spot_px:g} px spot"
                                      + (" · Poisson noise" if sc.poisson else ""))
        self.live.load(sc)          # TASK-B16: each live control at this scenario's value
        self.message.set("")
        self._source_labels()

    def _show_mark(self, note):
        """TASK-B16: the line under the scenario's name says when a run has been changed while it
        ran, so a number from it is never taken for the preset's published one."""
        details = self.preset_details.cget("text").partition("\n")[0]
        self.preset_details.configure(text=details + ("\n" + note if note else ""),
                                      foreground=WARNING if note else MUTED)

    def _source_labels(self):
        if self.video_path is not None:
            info = self.video_info
            self.caption.configure(text=f"VIDEO / {info['width']} × {info['height']} px · native tracking")
            self.source_details.configure(text=f"{self.video_path.name} · {info['fps']:.3f} FPS · {info['n_frames']} frames")
            self.truth_notice.configure(text="Error unavailable: video has no ground truth. Pointing is disabled. Low SNR or compression can make a locked track unreliable.")
            for key in ("current", "max", "pointing"):
                self.metrics[key].set("Unavailable" if key != "pointing" else "Disabled (video)")
            self.metrics["mean"].set("N/A")
        else:
            chosen = next(sc for sc in self.catalog if sc.name == self.scenario_name.get())
            self.caption.configure(text=caption_text("CAMERA VIEW / 640 × 480 px", chosen))
            detector = {"learned": "Learned spot scorer (AI)", "cnn": "CNN re-ranker (AI)",
                        "verifier": "AI verifier (MLP)"}.get(self.detector_name.get(), "Classical detector")
            self.source_details.configure(text=f"30 FPS nominal · {detector} · Forced dropout near 10 s")
            self.truth_notice.configure(text=caption_text((
                "Your path: the target starts at its first waypoint on the 2000 x 2000 screen and "
                "the camera at its centre. It searches at 12.5 deg, then hands over to the 4 x 3 "
                "deg field and follows the path; acquisition is the lock after handover."
                if chosen.motion == "path" else
                "The annexure's default: the target starts at a random point on the 2000 x 2000 "
                "screen and the camera at its centre. It searches at 12.5 deg, then hands over to "
                "the 4 x 3 deg field; acquisition is the lock after handover."
                if chosen.searches else
                "The target starts in view, so acquisition here is detection, not the search: "
                "the last entry, annexure default, searches."), chosen))
            if not self.decoder_ready:
                self.message.set("MP4 decoder unavailable. Install the optional PyAV dependency or use the bundled app.")
        self._place_extra()

    def _place_extra(self):
        """Measure the populated labels before deciding whether the third column fits."""
        extra = self.extra_column
        extra.grid(in_=self.body, row=0, column=2, sticky="new", padx=(24, 0))
        self.root.update_idletasks()
        if self.body.winfo_reqwidth() + self.scrollbar.winfo_reqwidth() > self.root.winfo_screenwidth():
            extra.grid(in_=self.config_panel, row=8, column=0, sticky="ew", padx=0,
                       pady=(10, 0))

    def open_video(self, path=None):
        if self.phase == "running":
            return False
        if path is None:
            path = filedialog.askopenfilename(parent=self.root, title="Open beacon video",
                                              filetypes=[("MP4 video", "*.mp4")])
        if not path:
            return False
        try:
            path = Path(path)
            if path.suffix.lower() != ".mp4":
                raise ValueError("Choose an .mp4 file.")
            with VideoFrameSource(path, scale="native") as source:
                info = dict(source.info)
                info["path"] = path.name
        except Exception as error:
            self.message.set(f"Could not open video: {error}")
            return False
        self.video_path, self.video_info = path, info
        self.reset()
        self.status.set("Video ready — press Start. Every frame is processed in source-pixel coordinates.")
        return True

    def use_simulator(self):
        if self.phase == "running":
            return
        self.video_path = self.video_info = None
        self.reset()

    def load_path(self, path=None):
        """TASK-A29: a CSV of t_s, x_px, y_px waypoints becomes the last entry of the scenario list,
        selected. A second path replaces the first. Start runs it like any other scenario."""
        if self.phase != "ready" or self.video_path is not None:
            return False
        if path is None:
            path = filedialog.askopenfilename(parent=self.root, title="Load target path",
                                              filetypes=[("Path CSV", "*.csv")])
        if not path:
            return False
        try:
            sc = path_scenario(path)
        except ScenarioFileError as error:
            self.message.set(f"Could not load path: {error}")
            return False
        self.catalog = [c for c in self.catalog if c.motion != "path"] + [sc]
        self.picker.configure(values=[c.name for c in self.catalog])
        self.scenario_name.set(sc.name)
        self.load_scenario()
        return True

    def save_centroids(self):
        if self.session is None or not self.session.is_video or not self.session.done:
            return
        path = filedialog.asksaveasfilename(parent=self.root, title="Save per-frame centroid log",
                                           defaultextension=".csv", initialfile="video_centroids.csv",
                                           filetypes=[("CSV log", "*.csv")])
        if path:
            try:
                write_frame_log({"rows": self.session.rows}, Path(path))
                self.status.set(f"Centroid CSV saved: {path}")
            except OSError as error:
                self.message.set(f"Could not save CSV: {error}")

    def _prepare_detector(self, event=None):
        """Train the learned scorer in the background the first time it is chosen.

        Training takes about 22 s on an i7-1360P, once per session (ai_scorer.trained()
        caches it). On the Tk thread it would freeze the window, so it runs on its own thread
        and Start waits for it.
        """
        self._source_labels()
        if self.detector_name.get() != "learned":
            # a Start deferred for training was a request for a learned run; classical needs none
            self.pending_start = False
            if self.phase == "ready":
                self.start_button.configure(state="normal")
            return
        if self.training is not None:
            return
        self.training_result = {}
        self.training = threading.Thread(target=_train_scorer, args=(self.training_result,), daemon=True)
        self.training.start()
        self.start_button.configure(state="disabled")
        self.message.set("Training the learned spot scorer on 16,000 simulated patches, "
                         "once per session: about 20 s.")
        self._await_training()

    def _await_training(self):
        if self.training_timer is not None:
            self.root.after_cancel(self.training_timer)
            self.training_timer = None
        if self.training.is_alive():
            self.training_timer = self.root.after(200, self._await_training)
            return
        error = self.training_result.get("error")
        if error is not None:
            # never report a scorer that failed as ready; choosing learned again retries
            self.message.set(f"Could not train the learned spot scorer: {error}")
            self.training = None
            self.pending_start = False
            if self.phase == "ready" and self.detector_name.get() == "classical":
                self.start_button.configure(state="normal")
            return
        if self.detector_name.get() == "learned":
            self.message.set("Learned spot scorer ready.")
        if self.phase == "ready":
            self.start_button.configure(state="normal")
        if self.pending_start:
            self.pending_start = False
            self.start()

    def _controls(self, editable):
        self.live.enable(not editable and self.video_path is None)   # TASK-B16: live only during a run
        self.open_button.configure(state="normal" if editable and self.decoder_ready else "disabled")
        self.sim_button.configure(state="normal" if editable else "disabled")
        self.detector_picker.configure(state="readonly" if editable else "disabled")
        editable = editable and self.video_path is None
        self.picker.configure(state="readonly" if editable else "disabled")
        self.path_button.configure(state="normal" if editable else "disabled")
        for entry in self.entries:
            entry.configure(state="normal" if editable else "disabled")

    def start(self):
        if self.phase not in ("ready", "paused"):
            return
        if self.batch.busy:     # TASK-A44: one thing at a time, and Reset re-enables this button
            self.message.set("A batch of starts is running; Cancel it or wait for it to finish.")
            return
        self._cancel_timer()
        if self.phase == "ready":
            if self.detector_name.get() == "learned" and (self.training is None or self.training.is_alive()):
                self.pending_start = True
                self._prepare_detector()
                return
            sc = next(sc for sc in self.catalog if sc.name == self.scenario_name.get())
            values = {k: v.get() for k, v in self.variables.items()}
            values["detector"] = self.detector_name.get()
            try:
                settings = (Settings(replace(sc, detector=values["detector"])) if self.video_path else
                            Settings.parse(sc, values))
                source = VideoFrameSource(self.video_path, scale="native") if self.video_path else None
                try:
                    self.session = Session(settings, source=source, profile=self.profile)
                except Exception:
                    if source is not None:
                        source.close()
                    raise
            except Exception as error:
                self.message.set(str(error))
                return
            warnings = []
            if settings.fov_x != fs.FOV_X_DEG:
                warnings.append("Custom FOV changes geometry only; sky background and pixel spot size stay fixed.")
            if settings.scenario.scint_rytov > 1:
                warnings.append("Rytov > 1 pushes the log-normal model beyond weak turbulence.")
            self.message.set(" ".join(warnings))
            self.live.begin(self.session)           # TASK-B16: from the values this run starts with
            self._controls(False)
        self.phase = "running"
        self.session.note_playback(self._playback_speed())     # TASK-A38
        self.frame_times.clear()
        self.segment_start = time.perf_counter()
        self.next_process_at = self.next_display_at = self.segment_start
        self.start_button.configure(state="disabled", text="Start")
        self.pause_button.configure(state="normal")
        self.status.set("Running — Pause freezes source time; Reset restarts from frame zero.")
        self.timer = self.root.after(1, self._tick)
        self.display_timer = self.root.after(1, self._display)

    def _tick(self):
        self.timer = None
        if self.phase != "running":
            return
        started = time.perf_counter()
        try:
            # Every source frame is processed. Display callbacks consume only the
            # latest snapshot, so a late repaint never creates a frame backlog.
            self.live.sync(self.session)        # TASK-B16: a control moved since the last frame
            self.latest_snapshot = self.session.step()
            if self.session.done:
                self._render_latest(stats=True)
                self.finish()
            else:
                self.next_process_at = max(self.next_process_at + self.session.dt / self._playback_speed(), started)
                self.timer = self.root.after(self._delay(self.next_process_at), self._tick)
        except Exception as error:
            self._cancel_timer()
            self._stop_clock()
            self.phase = "error"
            self.session.close()
            self.pause_button.configure(state="disabled")
            self.error_message = str(error)
            self.status.set(f"Run failed: {error}. Reset to try again.")
            self._write_diagnostics()
            if self.exit_on_complete:
                self.root.after(100, self.close)

    @staticmethod
    def _delay(deadline):
        return max(1, math.ceil(1000 * (deadline - time.perf_counter())))

    def _display(self):
        self.display_timer = None
        if self.phase != "running":
            return
        self._render_latest()
        self.next_display_at = max(self.next_display_at + fs.DT / self._playback_speed(), time.perf_counter())
        self.display_timer = self.root.after(self._delay(self.next_display_at), self._display)

    def _render_latest(self, force_mission=False, stats=False):
        if self.latest_snapshot is None:
            return
        if self.last_displayed_index == self.session.index and not force_mission:
            if stats:       # pause: the text and the chart catch up with the frame already on screen
                self._stats_at = time.perf_counter()
                self.update_metrics(self.latest_snapshot)
                self.error_chart.refresh(self.session)
            return
        is_new_frame = self.last_displayed_index != self.session.index

        self.draw(self.latest_snapshot, force_mission=force_mission)

        if is_new_frame:
            self.last_displayed_index = self.session.index
            self.displayed_frames += 1
            now = time.perf_counter()
            self.frame_times.append(now)
            stage = self.latest_snapshot.get("stage")      # every frame: a stage can last two of them
            if stage is not None and stage != self._stage_shown:
                self._stage_shown = stage
                self.caption.configure(text=caption_text(STAGE_CAPTIONS[stage], self.session.scenario))
            if stats or now - self._stats_at >= STATS_INTERVAL:   # the text and the chart, 10 a second
                self._stats_at = now
                self.update_metrics(self.latest_snapshot)
                self.error_chart.refresh(self.session)

    def draw(self, snapshot, force_mission=False):
        started = time.perf_counter()
        pixels = Image.fromarray(self.session.display_image(snapshot))
        # Track at native resolution; resize only the displayed copy and overlays.
        width, height = pixels.size
        ratio = min(fs.W / width, fs.H / height)
        display_size = (round(width * ratio), round(height * ratio))
        sx, sy = display_size[0] / width, display_size[1] / height
        ox, oy = (fs.W - display_size[0]) / 2, (fs.H - display_size[1]) / 2
        if display_size != pixels.size:
            pixels = pixels.resize(display_size, Image.Resampling.BILINEAR)
        if self.profile is not None:
            self.profile.record("array_to_image", started)
        started = time.perf_counter()
        self.canvas.delete("placeholder")
        self.canvas.coords(self.image_item, ox, oy)
        if self.image is None or (self.image.width(), self.image.height()) != pixels.size:
            self.image = ImageTk.PhotoImage(pixels, master=self.root)
            self.canvas.itemconfigure(self.image_item, image=self.image)
        else:
            self.image.paste(pixels)
        for item, point, radius in ((self.detection_item, snapshot["detection"], 12),
                                    (self.track_item, snapshot["position"], 7)):
            if point is not None:
                x, y = point
                x, y = ox + x * sx, oy + y * sy
                self.canvas.coords(item, x - radius, y - radius, x + radius, y + radius)
                self.canvas.itemconfigure(item, state="normal")
            else:
                self.canvas.itemconfigure(item, state="hidden")
        if snapshot["truth"] is not None:
            x, y = snapshot["truth"]
            x, y = ox + x * sx, oy + y * sy
            self.canvas.coords(self.truth_item, x - 4, y, x + 4, y, x, y, x, y - 4, x, y + 4)
            self.canvas.itemconfigure(self.truth_item, state="normal")
        else:
            self.canvas.itemconfigure(self.truth_item, state="hidden")
        if self.profile is not None:
            self.profile.record("tk_image_and_overlays", started)

        def _disable_mission_view(self, error):
            if getattr(self, "mission_renderer", None) is not None:
                print(f"Disabling mission view due to error: {error}")
                self.mission_renderer = None
                if hasattr(self, "mission_canvas"):
                    self.mission_canvas.delete("all")
                    self.mission_canvas.create_text(fs.W / 2, fs.H / 2, text="View disabled", fill=WARNING, font=("Segoe UI", 18), tags="placeholder")

        if not hasattr(self.__class__, "_disable_mission_view"):
            self.__class__._disable_mission_view = _disable_mission_view

        # Check pending render results from thread (on main thread)
        render_running = hasattr(self, "_mission_job") and self._mission_job.is_alive()
        mission_visible = (self.notebook.select() == str(self.mission_tab))
        self._apply_mission_answer(force_mission)

        # Render 3D mission view (at most 15 a second, one at a time, and only while its tab is visible)
        if hasattr(self, "mission_renderer") and self.mission_renderer is not None:
            now = time.perf_counter()
            if not hasattr(self, "last_mission_draw"):
                self.last_mission_draw = 0.0

            if not render_running and (force_mission or (mission_visible and now - self.last_mission_draw >= MISSION_REDRAW_INTERVAL)):
                if self.auto_orbit_var.get() and not force_mission:
                    self.mission_renderer.az += 0.02

                pan = snapshot["pan"]
                tilt = snapshot["tilt"]
                truth = snapshot["truth"]
                deg_per_px = self.session.settings.deg_per_px

                self._mission_started_t = time.perf_counter()
                self.last_mission_draw = now
                self._mission_result = {}     # a new answer each time: an unread old one is dropped
                self._mission_job = self.mission_worker.submit(
                    self.mission_renderer, pan, tilt, truth, deg_per_px, self._mission_result,
                    snapshot.get("stage"))

    def _apply_mission_answer(self, force_mission=False):
        """Show a finished 3D render, on the Tk thread; draw() and the after-run poll both call it."""
        answer = self._mission_result
        mission_visible = (self.notebook.select() == str(self.mission_tab))
        if answer.get("error") is not None:
            self._disable_mission_view(answer.pop("error"))
        elif answer.get("image") is not None:
            pending = answer.pop("image")
            if hasattr(self, "mission_renderer") and self.mission_renderer is not None and (mission_visible or force_mission):
                try:
                    self.mission_canvas.delete("placeholder")
                    self.mission_image = ImageTk.PhotoImage(pending, master=self.root)
                    self.mission_canvas.itemconfigure(self.mission_image_item, image=self.mission_image)
                    if self.profile is not None and getattr(self, "_mission_started_t", None):
                        self.profile.record("tk_mission_view", self._mission_started_t)
                except Exception as e:
                    self._disable_mission_view(e)

    def update_metrics(self, snapshot):
        started = time.perf_counter()
        session = self.session
        recent = self.frame_times
        fps = (len(recent) - 1) / (recent[-1] - recent[0]) if len(recent) > 1 else 0
        self.metrics["fps"].set(f"{fps:.1f} FPS")
        self.metrics["time"].set(f"{snapshot['time']:.2f} s")   # the frame shown, not the next
        self.metrics["acq"].set("Not acquired" if session.acquisition is None else f"{session.acquisition:.3f} s")
        self.metrics["current"].set("—" if snapshot["error"] is None else
                                    f"{snapshot['error']:.2f} px / "
                                    f"{math.radians(session.settings.deg_per_px) * 1e6 * snapshot['error']:.1f} µrad")
        self.metrics["mean"].set(f"{sum(session.errors) / len(session.errors):.2f} px" if session.errors else "—")
        self.metrics["max"].set(f"{max(session.errors):.2f} px" if session.errors else "—")
        self.metrics["lock"].set(snapshot["lock"].upper())
        # TASK-A24: the verdict's measures, loss on visible frames and re-acquisition from
        # reappearance, then in brackets the strict ones from the same counters and formula as
        # the exported log's loss_pct and reacq_s. n/a: this source cannot say when the beacon
        # is visible; -: nothing to measure yet.
        visible, none = session.visible.result(), "n/a" if session.visible.visible is None else "-"
        loss, reacq = visible["loss_visible_pct"], visible["reacq_from_reappearance_s"]
        strict = (f"{100.0 * (1.0 - session.locked_frames / session.index):.2f} %"
                  if session.index else "-")
        self.metrics["loss"].set(f"{none if loss is None else f'{loss:.2f} %'} ({strict})")
        if session.loss_started is not None and not session.was_locked:
            self.metrics["reacq"].set("Searching")   # lost now, even after an earlier re-acquisition
        elif session.reacquisition is not None or reacq is not None:
            strict = "no loss" if session.reacquisition is None else f"{session.reacquisition:.3f} s"
            self.metrics["reacq"].set(f"{none if reacq is None else f'{reacq:.3f} s'} ({strict})")
        else:
            self.metrics["reacq"].set("No loss yet")
        self.lock_label.configure(foreground=ACCENT if snapshot["lock"] == "locked" else WARNING)
        self.metrics["compute"].set(f"{session.index / session.compute_seconds:.1f} FPS")
        self.metrics["pointing"].set(f"{snapshot['pan']:+.2f} / {snapshot['tilt']:+.2f} deg")
        self.metrics["snr"].set(f"{snapshot['snr']:.1f}" if snapshot["snr"] is not None else "—")
        centroid = snapshot["detection"]
        self.metrics["centroid"].set(f"{centroid[0]:.1f}, {centroid[1]:.1f}" if centroid else "Not detected")
        if session.is_video:
            for key in ("current", "max"):
                self.metrics[key].set("Unavailable")
            self.metrics["mean"].set("N/A")
            self.metrics["pointing"].set("Disabled (video)")
        self._update_target_marks(snapshot)
        self.link_readout.update_metrics(snapshot, session)
        self.progress["value"] = session.index / session.total_frames * 100
        if self.profile is not None:
            self.profile.record("tk_metrics", started)

    def _update_target_marks(self, snapshot):
        """Show the five scored thresholds as each measure becomes available."""
        session = self.session
        targets = fs.TARGETS
        if session.done:
            result = session.result()
            checks = dict(acq=result["acq_s"] is not None and result["acq_s"] <= targets["acq_s"],
                          mean=result["err_mean_px"] <= targets["err_mean_px"],
                          loss=fs.scored_loss(result) < targets["loss_pct"],
                          reacq=fs.scored_reacq(result) is None or
                                 fs.scored_reacq(result) <= targets["reacq_s"],
                          compute=result["fps"] >= targets["fps"])
        else:
            visible = session.visible.result()
            mean = sum(session.errors) / len(session.errors) if session.errors else None
            loss = (100.0 * (1.0 - session.locked_frames / session.index)
                    if session.is_video and session.index else visible["loss_visible_pct"])
            reacq = (session.reacquisition if session.is_video else
                     visible["reacq_from_reappearance_s"])
            recovering = session.loss_started is not None and not session.was_locked
            since = (session.loss_started if session.is_video else session.visible.reappeared)
            checks = dict(acq=(session.acquisition <= targets["acq_s"] if session.acquisition is not None
                               else False if snapshot["time"] > targets["acq_s"] else None),
                          mean=None if mean is None else mean <= targets["err_mean_px"],
                          loss=None if loss is None else loss < targets["loss_pct"],
                          reacq=(False if recovering and since is not None and
                                 snapshot["time"] - since > targets["reacq_s"] else
                                 None if recovering or reacq is None else reacq <= targets["reacq_s"]),
                          compute=(session.index / session.compute_seconds >= targets["fps"]
                                   if session.compute_seconds else None))
        for key, passed in checks.items():
            # a video has no ground truth, so its mean error is not measured: neutral, not failed
            unavailable = session.is_video and key == "mean"
            self.target_marks[key].set("N/A" if unavailable else
                                       "…" if passed is None else "PASS" if passed else "FAIL")
            self.target_labels[key].configure(foreground=MUTED if unavailable or passed is None else
                                              ACCENT if passed else "#f16d75")

    def _stop_clock(self):
        if self.segment_start is not None:
            self.active_seconds += time.perf_counter() - self.segment_start
            self.segment_start = None

    def pause(self):
        if self.phase != "running":
            return
        self._cancel_timer()
        self._render_latest(stats=True)
        self._stop_clock()
        self.phase = "paused"
        self.start_button.configure(state="normal", text="Resume")
        self.pause_button.configure(state="disabled")
        self.metrics["fps"].set("Paused")
        shown = self.latest_snapshot["time"] if self.latest_snapshot else 0.0
        self.status.set(f"Paused at {shown:.2f} s. Resume continues; Reset starts from frame zero.")

    def reset(self):
        self._run_generation = getattr(self, "_run_generation", 0) + 1   # drops polls of the old run
        self._mission_result = {}   # a render still in flight writes to the old run's answer, never shown
        self._cancel_timer()
        self._stop_clock()
        self.phase = "ready"
        if self.session is not None:
            self.session.close()
        self.session = None
        self.paths = None
        self.error_message = None
        self.active_seconds = 0.0
        self.displayed_frames = 0
        self.latest_snapshot = None
        self.last_displayed_index = 0
        self._stats_at = 0.0
        self._stage_shown = None
        if self.profile is not None:
            self.profile = FrameProfile()
        self.frame_times.clear()
        self.error_chart.reset()
        self.pending_start = False     # Reset withdraws a Start that was waiting for training
        self._controls(True)
        self.start_button.configure(state="normal", text="Start", command=self.start)
        self.pause_button.configure(state="disabled")
        self.export_button.configure(state="disabled")
        self.canvas.itemconfigure(self.image_item, image="")
        self.image = None
        self.mission_canvas.itemconfigure(self.mission_image_item, image="")
        self.mission_image = None
        if hasattr(self, "mission_renderer") and self.mission_renderer is not None:
            self.mission_renderer.reset(self.scenario_name.get(),
                                        next(sc.motion for sc in self.catalog if sc.name == self.scenario_name.get()))
            if self.scene_dialog is not None:
                self.scene_dialog.sync()
        for item in (self.detection_item, self.track_item, self.truth_item):
            self.canvas.itemconfigure(item, state="hidden")
        self.canvas.delete("placeholder")
        self.canvas.create_text(fs.W / 2, fs.H / 2, text="Ready to acquire", fill=MUTED,
                                font=("Segoe UI", 18), tags="placeholder")
        self.mission_canvas.delete("placeholder")
        from gui.link_readout import point_ahead_urad
        pa = point_ahead_urad()
        self.mission_canvas.create_text(fs.W / 2, fs.H / 2, text=f"Ready (point-ahead: {pa:.1f} urad)", fill=MUTED,
                                font=("Segoe UI", 18), tags="placeholder")
        for metric in self.metrics.values():
            metric.set("—")
        for key, mark in self.target_marks.items():
            mark.set("—")
            self.target_labels[key].configure(foreground=MUTED)
        self.link_readout.reset()
        self.progress["value"] = 0
        self.live.load(next(sc for sc in self.catalog if sc.name == self.scenario_name.get()))
        self.message.set("")
        self._source_labels()
        self.status.set("Reset — time, camera, filter and random seed cleared. Parameters retained; press Start.")

    def finish(self):
        self._cancel_timer()
        self._stop_clock()
        self.phase = "complete"
        self.session.close()
        self.open_button.configure(state="normal" if self.decoder_ready else "disabled")
        self.sim_button.configure(state="normal")
        self.export_button.configure(state="normal" if self.session.is_video else "disabled")
        self.pause_button.configure(state="disabled")
        self.live.enable(False)
        try:
            self.paths = export_session(self.session, self.outdir)
            self.error_message = None
            result = self.session.result()
            score = "Error unavailable (no ground truth)" if self.session.is_video else f"{fs.verdict(result)[0]}/5 targets"
            score += f" ({self.live.mark.get()})" if self.live.mark.get() else ""
            score += f" · SLOW MOTION {self.session.playback_slowest:g}x playback" if self.session.playback_slowest < 1.0 else ""
            self.status.set(f"Complete · {score} · Log saved: {self.paths[0]} · Reset for another run.")
        except (OSError, ValueError) as error:
            self.error_message = f"Could not save the performance log: {error}"
            self.status.set(self.error_message)
            self.message.set("Run retained. Check output-folder permissions, then press Retry save.")
            self.start_button.configure(text="Retry save", state="normal", command=self.finish)
        self._write_diagnostics()
        if self.exit_on_complete:
            self.root.after(250, self.close)

    def _write_diagnostics(self):
        if self.diagnostics is None:
            return
        data = {
            "phase": self.phase, "frames_displayed": self.displayed_frames,
            "active_wall_seconds": self.active_seconds,
            "display_fps": self.displayed_frames / self.active_seconds if self.active_seconds else 0,
            "playback_speed": self._playback_speed(),       # TASK-A38: below 1, display_fps is a playback rate
            "slow_motion": self._playback_speed() < 1.0,
            "window_ready_seconds": self.window_ready_seconds,
            "python": sys.version, "frozen": bool(getattr(sys, "frozen", False)),
            "log_paths": [str(path) for path in self.paths] if self.paths else [],
            "error": self.error_message,
            "frames_processed": self.session.index if self.session else 0,
            "processing_fps": (self.session.index / self.session.compute_seconds
                               if self.session and self.session.compute_seconds else None),
            "frames_not_displayed": ((self.session.index if self.session else 0)
                                     - self.displayed_frames),
            "profile": self.profile.summary() if self.profile is not None else None,
            "source": "video" if self.video_path else "simulator",
            "video_info": self.video_info,
        }
        self.diagnostics.parent.mkdir(parents=True, exist_ok=True)
        self.diagnostics.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def _cancel_timer(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        if self.display_timer is not None:
            self.root.after_cancel(self.display_timer)
            self.display_timer = None

    def callback_error(self, exception_type, value, tb):
        self._cancel_timer()
        self._stop_clock()
        self.phase = "error"
        if self.session is not None:
            self.session.close()
        self.error_message = "".join(traceback.format_exception_only(exception_type, value)).strip()
        self.status.set(f"{self.error_message} — Reset to recover.")
        self._write_diagnostics()

    def close(self):
        self.batch.close()
        self._cancel_timer()
        if self._redraw_retry is not None:
            self.root.after_cancel(self._redraw_retry)
            self._redraw_retry = None
        if self.scene_dialog is not None:
            self.scene_dialog.close()
        if self.training_timer is not None:
            self.root.after_cancel(self.training_timer)
            self.training_timer = None
        if self.session is not None:
            self.session.close()
        if self.ready_timer is not None:
            self.root.after_cancel(self.ready_timer)
            self.ready_timer = None
        self._stop_clock()
        # __init__ made report_callback_exception a bound method of this app, and the app holds
        # the root: a cycle. A closed window left in a cycle is freed by the next garbage
        # collection, on whichever thread runs it, and the training thread allocates
        # enough to be that thread; there the root's Tcl interpreter dies on the wrong thread and
        # Python aborts (see _train_scorer). Without the cycle, reference counting frees the
        # window on the thread that lets go of the app, the Tk thread.
        vars(self.root).pop("report_callback_exception", None)
        self.live.close()       # TASK-B16: the panel holds bound methods of this app
        self.link_readout.close()   # TASK-A43: drops a widget cycle that holds the root
        self.mission_worker.close()     # TASK-A40: the render process ends with the window
        self.root.destroy()


def main(argv=None):
    parser = argparse.ArgumentParser(description="BeaconBench FSOC desktop tracking demo")
    count = len(catalog())
    parser.add_argument("--scenario", type=int, choices=range(count), default=12, metavar=f"0..{count - 1}")
    parser.add_argument("--detector", choices=fs.DETECTORS, default="classical",
                        help="learned runs the AI spot scorer (trains once, about 20 s)")
    parser.add_argument("--outdir", type=Path, help="Performance log destination")
    parser.add_argument("--no-autostart", action="store_true", help="Open ready to configure")
    parser.add_argument("--diagnostics", type=Path, help="Write GUI timing evidence separately from the performance log")
    parser.add_argument("--exit-on-complete", action="store_true", help="Close after one run (build smoke test)")
    parser.add_argument("--profile", action="store_true", help="Include per-stage timing in diagnostics")
    parser.add_argument("--video", type=Path, help="Open MP4 (also available through the file dialog)")
    parser.add_argument("--no-mission-view", action="store_true", help="Disable 3D mission view for benchmarking")
    parser.add_argument("--playback", choices=list(PLAYBACK), default="1x",
                        help="playback speed; below 1x is slow motion: only the wait between frames grows")
    args = parser.parse_args(argv)
    root = tk.Tk()
    root.withdraw()     # A37: build unseen; Windows paints a grey ghost of a window that is busy
    app = BeaconApp(root, scenario_index=args.scenario, outdir=args.outdir,
                    autostart=not args.no_autostart, diagnostics=args.diagnostics,
                    exit_on_complete=args.exit_on_complete, profile=args.profile, video=args.video,
                    detector=args.detector, playback=args.playback)
    if args.no_mission_view:
        app.mission_renderer = None
    # A37: shown once, complete: maximized on Windows when the screen is wide enough, else at
    # the size the constructor chose; then the first paint, then the packaged app's splash goes
    if sys.platform == "win32" and app.fits_width:
        root.state("zoomed")
    else:
        root.deiconify()
    root.update()
    try:
        # Bundled only by PyInstaller's --splash (packaging/build.ps1), so it is looked up by name:
        # a bootloader hook, not a runtime dependency for verify.py's import allowlist
        importlib.import_module("pyi_splash").close()
    except ImportError:
        pass
    root.mainloop()
    return 1 if app.error_message else 0


if __name__ == "__main__":
    multiprocessing.freeze_support()    # TASK-A40, A44: the packaged exe's render process and batch workers start here
    sys.exit(main())
