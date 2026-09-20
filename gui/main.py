"""BeaconBench desktop entry point: python gui/main.py."""

import argparse
from collections import deque
import json
from pathlib import Path
import sys
import time
import tkinter as tk
from tkinter import ttk
import traceback

from PIL import Image, ImageTk

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import fsoc_spike as fs
from gui.session import FIELDS, Session, Settings, default_outdir, default_values, export_session
from reporting.performance_log import scenarios

BG = "#101820"
PANEL = "#1a2530"
TEXT = "#e7edf2"
MUTED = "#a3b3c2"
ACCENT = "#58dfc3"
WARNING = "#ffc370"


class BeaconApp:
    def __init__(self, root, *, scenario_index=0, outdir=None, autostart=True,
                 diagnostics=None, exit_on_complete=False):
        self.root = root
        self.catalog = scenarios()
        self.outdir = Path(outdir) if outdir else default_outdir()
        self.diagnostics = Path(diagnostics) if diagnostics else None
        self.exit_on_complete = exit_on_complete
        self.session = None
        self.phase = "ready"
        self.timer = None
        self.image = None
        self.frame_times = deque(maxlen=60)
        self.active_seconds = 0.0
        self.segment_start = None
        self.displayed_frames = 0
        self.paths = None
        self.error_message = None
        self.started = time.perf_counter()
        self.window_ready_seconds = None
        self.variables = {key: tk.StringVar(root) for key in FIELDS}
        self.metrics = {key: tk.StringVar(root, "—") for key in (
            "fps", "time", "acq", "current", "mean", "max", "lock", "compute", "pointing")}
        self.status = tk.StringVar(root, "Ready — configure the next run, then press Start.")
        self.message = tk.StringVar(root, "")
        self.scenario_name = tk.StringVar(root, self.catalog[scenario_index].name)
        self._build()
        self.load_scenario()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.report_callback_exception = self.callback_error
        self.ready_timer = self.root.after_idle(self._ready)
        if autostart:
            self.timer = self.root.after(250, self.start)

    def _build(self):
        root = self.root
        root.title("BeaconBench — FSOC tracking lab")
        root.configure(bg=BG)
        root.minsize(1120, 960)
        root.geometry("1120x960")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("Title.TLabel", font=("Segoe UI", 23, "bold"))
        style.configure("Panel.TLabel", background=PANEL)
        style.configure("Metric.TLabel", background=PANEL, font=("Consolas", 18, "bold"))
        style.configure("TButton", padding=(12, 8), font=("Segoe UI", 10))
        style.configure("Accent.TButton", background=ACCENT, foreground=BG)
        style.map("Accent.TButton", background=[("active", "#83f2d9"), ("disabled", "#314c50")])
        style.configure("TEntry", fieldbackground="#263746", foreground=TEXT, padding=4)
        style.configure("TCombobox", fieldbackground="#263746", foreground=TEXT, padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", "#263746")],
                  foreground=[("readonly", TEXT)])
        style.configure("Horizontal.TProgressbar", troughcolor=PANEL, background=ACCENT)

        header = ttk.Frame(root, padding=(24, 12, 24, 8))
        header.pack(fill="x")
        ttk.Label(header, text="BEACONBENCH", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="FSOC TRACKING LAB  /  SIH 26169", style="Muted.TLabel").pack(side="right")
        body = ttk.Frame(root, padding=(24, 0, 24, 0))
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="n")
        right = ttk.Frame(body, padding=(24, 0, 0, 0))
        right.grid(row=0, column=1, sticky="new")
        right.columnconfigure(0, weight=1)

        caption = ttk.Frame(left)
        caption.pack(fill="x", pady=(0, 10))
        ttk.Label(caption, text="CAMERA VIEW  /  640 × 480 px").pack(side="left")
        self.lock_label = ttk.Label(caption, textvariable=self.metrics["lock"], foreground=ACCENT)
        self.lock_label.pack(side="right")
        self.canvas = tk.Canvas(left, width=fs.W, height=fs.H, bg="#050b10", highlightthickness=0)
        self.canvas.pack()
        self.canvas.create_text(fs.W / 2, fs.H / 2, text="Ready to acquire", fill=MUTED,
                                font=("Segoe UI", 18), tags="placeholder")
        self.image_item = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.create_line(308, 240, 332, 240, fill="#526576")
        self.canvas.create_line(320, 228, 320, 252, fill="#526576")
        self.detection_item = self.canvas.create_rectangle(-20, -20, -10, -10, outline=WARNING, width=2)
        self.track_item = self.canvas.create_oval(-20, -20, -10, -10, outline=ACCENT, width=2)
        self.truth_item = self.canvas.create_line(-20, -20, -10, -10, fill="#80bfff", width=2)
        legend = ttk.Frame(left)
        legend.pack(fill="x", pady=(8, 8))
        for text, color in (("□ Detection", WARNING), ("○ Filter estimate", ACCENT),
                            ("+ Simulated truth", "#80bfff")):
            ttk.Label(legend, text=text, foreground=color).pack(side="left", padx=(0, 20))
        self.progress = ttk.Progressbar(left, maximum=100)
        self.progress.pack(fill="x", pady=(0, 10))
        tiles = ttk.Frame(left)
        tiles.pack(fill="x")
        for i, (key, label) in enumerate((("fps", "DISPLAY FPS"), ("time", "SIMULATION TIME"),
                                         ("mean", "MEAN ERROR / LOCKED"))):
            tile = ttk.Frame(tiles, style="Panel.TFrame", padding=12)
            tile.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            tiles.columnconfigure(i, weight=1)
            ttk.Label(tile, text=label, style="Panel.TLabel", font=("Segoe UI", 8)).pack(anchor="w")
            ttk.Label(tile, textvariable=self.metrics[key], style="Metric.TLabel").pack(anchor="w", pady=(6, 0))
        ttk.Label(left, text="20 s at 30 FPS nominal · Classical detector · Forced dropout near 10 s",
                  style="Muted.TLabel").pack(anchor="w", pady=(10, 2))
        ttk.Label(left, text="In-FOV tracking demo; acquisition here is not the full-screen search benchmark.",
                  style="Muted.TLabel", wraplength=640).pack(anchor="w")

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
            cell = ttk.Frame(fields, padding=(0, 0, 10 if i % 2 == 0 else 0, 4))
            cell.grid(row=i // 2, column=i % 2, sticky="ew")
            ttk.Label(cell, text=label, font=("Segoe UI", 9)).pack(anchor="w")
            entry = ttk.Entry(cell, textvariable=self.variables[key], width=12)
            entry.pack(fill="x", pady=(3, 0))
            ttk.Label(cell, text=f"{low:g}–{high:g} {unit}", style="Muted.TLabel",
                      font=("Segoe UI", 8)).pack(anchor="w")
            self.entries.append(entry)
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
        for row, (label, key) in enumerate((("Acquisition time", "acq"), ("Current error", "current"),
                                           ("Maximum error", "max"), ("Processing rate", "compute"),
                                           ("Camera pan / tilt", "pointing"))):
            ttk.Label(stats, text=label, style="Panel.TLabel").grid(row=row, column=0, sticky="w", pady=2)
            ttk.Label(stats, textvariable=self.metrics[key], style="Panel.TLabel",
                      font=("Consolas", 10)).grid(row=row, column=1, sticky="e", padx=(8, 0))
        ttk.Label(right, text="Display FPS includes rendering. Processing rate measures detection + tracking only.",
                  style="Muted.TLabel", wraplength=370, font=("Segoe UI", 9)).grid(row=7, sticky="w", pady=(8, 0))
        footer = ttk.Frame(root, padding=(24, 10, 24, 16))
        footer.pack(fill="x")
        ttk.Label(footer, textvariable=self.status, wraplength=1050).pack(anchor="w")

    def _ready(self):
        self.ready_timer = None
        self.window_ready_seconds = time.perf_counter() - self.started
        self._write_diagnostics()

    def load_scenario(self, event=None):
        if self.phase != "ready":
            return
        sc = next(sc for sc in self.catalog if sc.name == self.scenario_name.get())
        for key, value in default_values(sc).items():
            self.variables[key].set(value)
        self.preset_details.configure(text=f"{sc.motion} · {sc.atmosphere} · {sc.spot_px:g} px spot"
                                      + (" · Poisson noise" if sc.poisson else ""))
        self.message.set("")

    def _controls(self, editable):
        self.picker.configure(state="readonly" if editable else "disabled")
        for entry in self.entries:
            entry.configure(state="normal" if editable else "disabled")

    def start(self):
        if self.phase not in ("ready", "paused"):
            return
        self._cancel_timer()
        if self.phase == "ready":
            sc = next(sc for sc in self.catalog if sc.name == self.scenario_name.get())
            try:
                settings = Settings.parse(sc, {k: v.get() for k, v in self.variables.items()})
                self.session = Session(settings)
            except ValueError as error:
                self.message.set(str(error))
                return
            warnings = []
            if settings.fov_x != fs.FOV_X_DEG:
                warnings.append("Custom FOV changes geometry only; sky background and pixel spot size stay fixed.")
            if settings.scenario.scint_rytov > 1:
                warnings.append("Rytov > 1 pushes the log-normal model beyond weak turbulence.")
            self.message.set(" ".join(warnings))
            self._controls(False)
        self.phase = "running"
        self.frame_times.clear()
        self.segment_start = time.perf_counter()
        self.start_button.configure(state="disabled", text="Start")
        self.pause_button.configure(state="normal")
        self.status.set("Running — Pause freezes simulation time; Reset discards this run and restores its seed.")
        self.timer = self.root.after(1, self._tick)

    def _tick(self):
        self.timer = None
        if self.phase != "running":
            return
        started = time.perf_counter()
        try:
            snapshot = self.session.step()
            self.draw(snapshot)
            self.displayed_frames += 1
            self.frame_times.append(time.perf_counter())
            self.update_metrics(snapshot)
            if self.session.done:
                self.finish()
            else:
                remaining_ms = int(1000 * (fs.DT - (time.perf_counter() - started)))
                self.timer = self.root.after(max(1, remaining_ms), self._tick)
        except Exception as error:
            self._stop_clock()
            self.phase = "error"
            self.pause_button.configure(state="disabled")
            self.error_message = str(error)
            self.status.set(f"Run failed: {error}. Reset to try again.")
            self._write_diagnostics()
            if self.exit_on_complete:
                self.root.after(100, self.close)

    def draw(self, snapshot):
        self.canvas.delete("placeholder")
        self.image = ImageTk.PhotoImage(Image.fromarray(snapshot["image"]), master=self.root)
        self.canvas.itemconfigure(self.image_item, image=self.image)
        for item, point, radius in ((self.detection_item, snapshot["detection"], 12),
                                    (self.track_item, snapshot["position"], 7)):
            if point is not None:
                x, y = point
                self.canvas.coords(item, x - radius, y - radius, x + radius, y + radius)
                self.canvas.itemconfigure(item, state="normal")
            else:
                self.canvas.itemconfigure(item, state="hidden")
        if snapshot["truth"] is not None:
            x, y = snapshot["truth"]
            self.canvas.coords(self.truth_item, x - 4, y, x + 4, y, x, y, x, y - 4, x, y + 4)
            self.canvas.itemconfigure(self.truth_item, state="normal")
        else:
            self.canvas.itemconfigure(self.truth_item, state="hidden")

    def update_metrics(self, snapshot):
        session = self.session
        recent = self.frame_times
        fps = (len(recent) - 1) / (recent[-1] - recent[0]) if len(recent) > 1 else 0
        self.metrics["fps"].set(f"{fps:.1f} FPS")
        self.metrics["time"].set(f"{session.index * fs.DT:.2f} s")
        self.metrics["acq"].set("Not acquired" if session.acquisition is None else f"{session.acquisition:.3f} s")
        self.metrics["current"].set("—" if snapshot["error"] is None else f"{snapshot['error']:.2f} px")
        self.metrics["mean"].set(f"{sum(session.errors) / len(session.errors):.2f} px" if session.errors else "—")
        self.metrics["max"].set(f"{max(session.errors):.2f} px" if session.errors else "—")
        self.metrics["lock"].set(snapshot["lock"].upper())
        self.lock_label.configure(foreground=ACCENT if snapshot["lock"] == "locked" else WARNING)
        self.metrics["compute"].set(f"{session.index / session.compute_seconds:.1f} FPS")
        self.metrics["pointing"].set(f"{snapshot['pan']:+.2f} / {snapshot['tilt']:+.2f} deg")
        self.progress["value"] = session.index / session.total_frames * 100

    def _stop_clock(self):
        if self.segment_start is not None:
            self.active_seconds += time.perf_counter() - self.segment_start
            self.segment_start = None

    def pause(self):
        if self.phase != "running":
            return
        self._cancel_timer()
        self._stop_clock()
        self.phase = "paused"
        self.start_button.configure(state="normal", text="Resume")
        self.pause_button.configure(state="disabled")
        self.metrics["fps"].set("Paused")
        self.status.set(f"Paused at {self.session.index * fs.DT:.2f} s — Resume continues; Reset starts from frame zero.")

    def reset(self):
        self._cancel_timer()
        self._stop_clock()
        self.phase = "ready"
        self.session = None
        self.paths = None
        self.error_message = None
        self.active_seconds = 0.0
        self.displayed_frames = 0
        self.frame_times.clear()
        self._controls(True)
        self.start_button.configure(state="normal", text="Start", command=self.start)
        self.pause_button.configure(state="disabled")
        self.canvas.itemconfigure(self.image_item, image="")
        self.image = None
        for item in (self.detection_item, self.track_item, self.truth_item):
            self.canvas.itemconfigure(item, state="hidden")
        self.canvas.delete("placeholder")
        self.canvas.create_text(fs.W / 2, fs.H / 2, text="Ready to acquire", fill=MUTED,
                                font=("Segoe UI", 18), tags="placeholder")
        for metric in self.metrics.values():
            metric.set("—")
        self.progress["value"] = 0
        self.message.set("")
        self.status.set("Reset — time, camera, filter and random seed cleared. Parameters retained; press Start.")

    def finish(self):
        self._stop_clock()
        self.phase = "complete"
        self.pause_button.configure(state="disabled")
        try:
            self.paths = export_session(self.session, self.outdir)
            self.error_message = None
            result = self.session.result()
            self.status.set(f"Complete · {fs.verdict(result)[0]}/5 targets · Log saved: {self.paths[0]} · Reset for another run.")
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
            "window_ready_seconds": self.window_ready_seconds,
            "python": sys.version, "frozen": bool(getattr(sys, "frozen", False)),
            "log_paths": [str(path) for path in self.paths] if self.paths else [],
            "error": self.error_message,
        }
        self.diagnostics.parent.mkdir(parents=True, exist_ok=True)
        self.diagnostics.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def _cancel_timer(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None

    def callback_error(self, exception_type, value, tb):
        self._cancel_timer()
        self._stop_clock()
        self.phase = "error"
        self.error_message = "".join(traceback.format_exception_only(exception_type, value)).strip()
        self.status.set(f"{self.error_message} — Reset to recover.")
        self._write_diagnostics()

    def close(self):
        self._cancel_timer()
        if self.ready_timer is not None:
            self.root.after_cancel(self.ready_timer)
            self.ready_timer = None
        self._stop_clock()
        self.root.destroy()


def main(argv=None):
    parser = argparse.ArgumentParser(description="BeaconBench FSOC desktop tracking demo")
    parser.add_argument("--scenario", type=int, choices=range(11), default=0, metavar="0..10")
    parser.add_argument("--outdir", type=Path, help="Performance log destination")
    parser.add_argument("--no-autostart", action="store_true", help="Open ready to configure")
    parser.add_argument("--diagnostics", type=Path, help="Write GUI timing evidence separately from the performance log")
    parser.add_argument("--exit-on-complete", action="store_true", help="Close after one run (build smoke test)")
    args = parser.parse_args(argv)
    root = tk.Tk()
    app = BeaconApp(root, scenario_index=args.scenario, outdir=args.outdir,
                    autostart=not args.no_autostart, diagnostics=args.diagnostics,
                    exit_on_complete=args.exit_on_complete)
    root.mainloop()
    return 1 if app.error_message else 0


if __name__ == "__main__":
    sys.exit(main())
