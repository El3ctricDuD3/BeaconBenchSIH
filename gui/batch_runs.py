"""TASK-A44: "Run N starts", the chance of meeting each of ISRO's targets from random starts.

One click runs the selected scenario from N random starting points, N = 20, 100 or 200, and shows
for each target how many of the N starts met it, with the Wilson 95% range, instead of one run's
pass or fail. It is core/scorecard.py's own measurement, called and not rewritten:
scorecard.measure() for each start (which reads the per-frame rows through visible_measures()),
scorecard.summarize() for the fractions and Wilson ranges, and the start is drawn the way
scorecard.main() draws it, dataclasses.replace(scenario, initial_target_location="random", seed=s).

The runs happen in worker processes (a ProcessPoolExecutor of min(4, cpus - 1)), fed the Scenario
and a seed, never a Tk object. The Tk thread only polls: BatchRunner.poll() looks at futures that
are already done and hands out more work; it never waits for one. Cancel stops handing out work,
lets the runs already started finish (a few seconds), then shuts the pool down.
"""

import dataclasses
import json
import os
import time
import tkinter as tk
from concurrent.futures import ProcessPoolExecutor
from tkinter import filedialog, ttk

from core import fsoc_spike as fs
from core import scorecard
from gui.session import Settings

CHOICES = (20, 100, 200)
DEFAULT_N = 100
TARGET_ROWS = (("acquisition", "Acquisition <= 2 s"),
               ("error", "Mean error <= 10 px"),
               ("loss", "Loss < 5% on visible frames"),
               ("reacquisition", "Re-acquisition <= 1 s"),
               ("all_four", "All four together"))
# Every seed range an earlier record ran or reserved as held out (tasks/TASK-A14, A16, A21) plus
# the tuning seeds and the study's dry run. A batch never draws from them.
KEPT_CLEAR = ((0, 10), (120, 140), (200, 220), (300, 320), (5000, 5100), (6000, 6024))
SEED_FLOOR = 1_000_000
SEED_SPAN = 8_000_000

BG, PANEL, TEXT, MUTED = "#101820", "#1a2530", "#e7edf2", "#a3b3c2"
ACCENT, WARNING = "#58dfc3", "#ffc370"
BAR_MISS = "#e0795a"


def fresh_base(now_ns=None):
    """A seed base from the clock, far above every seed in KEPT_CLEAR."""
    ns = time.time_ns() if now_ns is None else now_ns
    return SEED_FLOOR + (ns // 1_000_000) % SEED_SPAN


def check_seeds(base, n):
    """The list base .. base + n - 1, or ValueError if it touches a seed a record already used."""
    seeds = list(range(base, base + n))
    for lo, hi in KEPT_CLEAR:
        if base < hi and base + n > lo:
            raise ValueError(f"seed base {base} with {n} starts reaches {lo}..{hi - 1}, seeds an "
                             f"earlier record used; choose a base of {SEED_FLOOR:,} or more")
    return seeds


def workers_for(cpus=None):
    return max(1, min(4, (os.cpu_count() if cpus is None else cpus) - 1))


def start_scenario(scenario, seed):
    """The run for one start: scorecard.main()'s replace(), the scenario's own values otherwise."""
    return dataclasses.replace(scenario, initial_target_location="random", seed=seed)


def run_start(job):
    """One start in a worker process: plain data in (Scenario, seed), plain data out."""
    scenario, seed = job
    return scorecard.measure(start_scenario(scenario, seed))


def histogram(acq_s, width=0.25, top=6.0):
    """Acquisition times into bins of `width` s up to `top`: (counts, at or past top, never)."""
    bins = int(round(top / width))
    counts, over, never = [0] * bins, 0, 0
    for t in acq_s:
        if t is None:
            never += 1
        elif t >= top:
            over += 1
        else:
            counts[int(t / width)] += 1
    return counts, over, never


class BatchRunner:
    """N starts through a pool, polled without blocking. No Tk in here."""

    def __init__(self, scenario, seeds, executor_factory=None, workers=None, clock=time.monotonic):
        self.scenario, self.seeds, self.clock = scenario, list(seeds), clock
        self.workers = workers or workers_for()
        self.window = 2 * self.workers        # runs handed out ahead of the ones finishing
        self.factory = executor_factory or (lambda w: ProcessPoolExecutor(max_workers=w))
        self.executor, self.inflight, self.next, self.runs = None, {}, 0, []
        self.state, self.error = "idle", None
        self.t0 = self.elapsed_final = None

    @property
    def total(self):
        return len(self.seeds)

    @property
    def finished(self):
        return self.state in ("done", "cancelled", "error")

    def elapsed(self):
        if self.t0 is None:
            return 0.0
        return self.elapsed_final if self.elapsed_final is not None else self.clock() - self.t0

    def start(self):
        self.executor = self.factory(self.workers)
        self.t0, self.state = self.clock(), "running"
        self._top_up()

    def _top_up(self):
        while self.state == "running" and self.next < self.total and len(self.inflight) < self.window:
            seed = self.seeds[self.next]
            try:
                future = self.executor.submit(run_start, (self.scenario, seed))
            except Exception as error:      # a broken pool raises here, not on a future
                self.error, self.state = error, "error"
                self._close(cancel=True)
                return
            self.inflight[future] = seed
            self.next += 1

    def poll(self):
        """Collect the runs that are done, hand out more work, and return the state. Never waits:
        a future that is not done is left where it is."""
        if self.finished or self.executor is None:
            return self.state
        for future in [f for f in self.inflight if f.done()]:
            del self.inflight[future]
            if future.cancelled():
                continue
            if future.exception() is not None:
                self.error = future.exception()
                self.state = "error"
                break
            self.runs.append(future.result())     # done, so this returns at once
        if self.state == "error":
            self._close(cancel=True)
        elif self.state == "running":
            self._top_up()
            if len(self.runs) == self.total:
                self.state = "done"
                self._close()
        elif self.state == "cancelling" and not self.inflight:
            self.state = "cancelled"
            self._close()
        return self.state

    def cancel(self):
        """Stop handing out work. The runs already started finish; poll() closes the pool after."""
        if self.state == "running":
            self.state = "cancelling"
            for future in self.inflight:
                future.cancel()      # the ones queued behind the running starts; a running one refuses

    def _close(self, cancel=False):
        self.elapsed_final = self.clock() - self.t0
        self.executor.shutdown(wait=not cancel, cancel_futures=cancel)

    def close(self):
        """The window is closing: stop, do not wait."""
        if self.executor is not None and not self.finished:
            self.state = "cancelled"
            self.elapsed_final = self.clock() - self.t0
            self.executor.shutdown(wait=False, cancel_futures=True)

    def results(self):
        """The finished starts in seed order, so a repeat of the base gives the same list."""
        return sorted(self.runs, key=lambda m: m["seed"])


def result_document(scenario_name, base, runs, elapsed_s):
    """What Save results writes: scorecard.summarize()'s own fields for these starts."""
    return {"generator": "gui/batch_runs.py, over core/scorecard.py measure() and summarize()",
            "scenario": scenario_name, "seed_base": base, "n_starts": len(runs),
            "seeds": [m["seed"] for m in runs], "elapsed_s": round(elapsed_s, 1),
            "targets": {"acquisition_s": fs.TARGETS["acq_s"], "err_mean_px": fs.TARGETS["err_mean_px"],
                        "loss_pct": fs.TARGETS["loss_pct"], "reacq_s": fs.TARGETS["reacq_s"]},
            "summary": scorecard.summarize(runs),
            "runs": {"columns": list(scorecard.RUN_COLUMNS),
                     "rows": [[m[c] for c in scorecard.RUN_COLUMNS] for m in runs]}}


class ResultPanel:
    """The finished batch on its own window: k of N and the Wilson range per target, the four
    together, the acquisition histogram with the 2 s line, the seed base, Save results."""

    W, H = 640, 250

    def __init__(self, root, name, base, runs, elapsed_s, save):
        self.summary = scorecard.summarize(runs)
        self.top = tk.Toplevel(root)
        top = self.top
        top.title(f"Batch result: {len(runs)} starts")
        top.configure(bg=BG)
        screen_h = top.winfo_screenheight()
        canvas = tk.Canvas(top, bg=BG, highlightthickness=0)
        bar = ttk.Scrollbar(top, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)
        body = ttk.Frame(canvas, padding=(22, 16, 22, 16))
        item = canvas.create_window(0, 0, window=body, anchor="nw")

        def fit(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfigure(item, width=canvas.winfo_width())
            if body.winfo_reqheight() > canvas.winfo_height():
                bar.pack(side="right", fill="y")
            else:
                bar.pack_forget()

        body.bind("<Configure>", fit)
        canvas.bind("<Configure>", fit)
        top.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-1 * (e.delta // 120), "units"))

        ttk.Label(body, text=f"CHANCE OF MEETING EACH TARGET, {len(runs)} RANDOM STARTS",
                  font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(body, text=name, style="Muted.TLabel").pack(anchor="w", pady=(2, 10))
        grid = ttk.Frame(body, style="Panel.TFrame", padding=12)
        grid.pack(fill="x")
        for col, head in enumerate(("Target", "Starts meeting it", "Share", "Wilson 95% range")):
            ttk.Label(grid, text=head, style="Panel.TLabel", foreground=MUTED,
                      font=("Segoe UI", 9)).grid(row=0, column=col, sticky="w", padx=(0, 18))
        self.rows = {}
        for row, (key, label) in enumerate(TARGET_ROWS, 1):
            f = self.summary[key]
            lo, hi = f["wilson95"]
            bold = ("Segoe UI", 10, "bold") if key == "all_four" else ("Segoe UI", 10)
            cells = (label, f"{f['k']} of {f['n']}", f"{100 * f['rate']:.0f}%",
                     f"{100 * lo:.0f}% to {100 * hi:.0f}%")
            self.rows[key] = cells
            for col, text in enumerate(cells):
                ttk.Label(grid, text=text, style="Panel.TLabel", font=bold).grid(
                    row=row, column=col, sticky="w", padx=(0, 18), pady=2)
        ttk.Label(body, text="ACQUISITION TIME, ALL STARTS", style="Muted.TLabel",
                  font=("Segoe UI", 8)).pack(anchor="w", pady=(14, 2))
        self.chart = tk.Canvas(body, width=self.W, height=self.H, bg=PANEL, highlightthickness=0)
        self.chart.pack(anchor="w")
        self.draw_histogram([m["acq_s"] for m in runs])
        ttk.Label(body, text=f"Seed base {base} (seeds {base} to {base + len(runs) - 1}); "
                             f"{elapsed_s:.0f} s on this machine. Type the base into the seed box "
                             "to repeat the run.", style="Muted.TLabel",
                  wraplength=self.W).pack(anchor="w", pady=(10, 6))
        self.save_button = ttk.Button(body, text="Save results", command=save)
        self.save_button.pack(anchor="w")
        top.update_idletasks()
        height = min(body.winfo_reqheight() + 4, screen_h - 120)
        top.geometry(f"{body.winfo_reqwidth() + 20}x{height}+80+40")

    def draw_histogram(self, acq_s):
        c, W, H = self.chart, self.W, self.H
        counts, over, never = histogram(acq_s)
        bins = counts + [over]
        left, right, up, down = 42, 14, 14, 40
        peak = max(max(bins), max(never, 1))
        plot_w, plot_h = W - left - right, H - up - down
        slots = len(bins) + (1 if never else 0)
        slot = plot_w / slots
        target = fs.TARGETS["acq_s"]
        c.create_line(left, up, left, H - down, fill=MUTED)
        c.create_line(left, H - down, W - right, H - down, fill=MUTED)
        c.create_text(left - 6, up, text=str(peak), fill=MUTED, anchor="e", font=("Segoe UI", 8))
        c.create_text(left - 6, H - down, text="0", fill=MUTED, anchor="e", font=("Segoe UI", 8))
        c.create_text(12, up + plot_h / 2, text="starts", fill=MUTED, angle=90, font=("Segoe UI", 8))
        for i, n in enumerate(bins):
            lo_s = i * 0.25
            x0 = left + i * slot
            h = plot_h * n / peak
            c.create_rectangle(x0 + 1, H - down - h, x0 + slot - 1, H - down,
                               fill=ACCENT if lo_s < target else BAR_MISS, outline="")
        if never:
            x0 = left + len(bins) * slot
            c.create_rectangle(x0 + 1, H - down - plot_h * never / peak, x0 + slot - 1, H - down,
                               fill=BAR_MISS, outline="")
            c.create_text(x0 + slot / 2, H - down + 10, text="never", fill=MUTED, font=("Segoe UI", 8))
        for s in range(0, 7):
            x = left + s * 4 * slot
            c.create_line(x, H - down, x, H - down + 4, fill=MUTED)
            c.create_text(x, H - down + 14, text=f"{s}" if s < 6 else "6+", fill=MUTED,
                          font=("Segoe UI", 8))
        c.create_text(left + plot_w / 2 - (slot if never else 0) / 2, H - 8,
                      text="seconds from the start of the run", fill=MUTED, font=("Segoe UI", 8))
        x = left + (target / 0.25) * slot
        c.create_line(x, up, x, H - down, fill=WARNING, dash=(5, 3), width=2)
        c.create_text(x + 6, up + 6, text=f"{target:g} s target", fill=WARNING, anchor="w",
                      font=("Segoe UI", 9, "bold"))

    def close(self):
        self.top.destroy()


class BatchRuns:
    """The button, the N choice, Cancel and the progress line, and the poll that drives them.

    `app` is the BeaconApp; the only things read from it are its Tk root, phase, scenario name and
    field values, and its start button. main.py's hook is the construction, one guard in start()
    and close().
    """

    POLL_IDLE_MS, POLL_BUSY_MS = 250, 100

    def __init__(self, app, parent, row, executor_factory=None):
        self.app, self.root, self.factory = app, app.root, executor_factory
        self.runner = self.panel = self.timer = None
        self.seed_base = self.scenario_name = None
        self.saved_start_state = "normal"
        self.n = tk.StringVar(app.root, str(DEFAULT_N))
        self.seed_text = tk.StringVar(app.root, "")
        self.line = tk.StringVar(app.root, "")
        frame = ttk.Frame(parent)
        if row is not None:
            frame.grid(row=row, sticky="ew", pady=(10, 0))
        else:
            frame.pack(fill="x", pady=(10, 0))
        ttk.Label(frame, text="CHANCE OF MEETING THE TARGETS", font=("Segoe UI", 9, "bold"),
                  foreground=MUTED).grid(row=0, column=0, columnspan=4, sticky="w")
        self.picker = ttk.Combobox(frame, textvariable=self.n, values=[str(c) for c in CHOICES],
                                   state="readonly", width=5)
        self.picker.grid(row=1, column=0, pady=(4, 0))
        self.picker.bind("<<ComboboxSelected>>", self._relabel)
        self.button = ttk.Button(frame, text=f"Run {DEFAULT_N} starts", command=self.begin)
        self.button.grid(row=1, column=1, padx=6, pady=(4, 0), sticky="ew")
        self.cancel_button = ttk.Button(frame, text="Cancel", command=self.cancel, state="disabled")
        self.cancel_button.grid(row=1, column=2, pady=(4, 0))
        self.seed_entry = ttk.Entry(frame, textvariable=self.seed_text, width=9)
        self.seed_entry.grid(row=1, column=3, padx=(6, 0), pady=(4, 0))
        frame.columnconfigure(1, weight=1)
        ttk.Label(frame, textvariable=self.line, style="Muted.TLabel", font=("Segoe UI", 9),
                  wraplength=370).grid(row=2, column=0, columnspan=4, sticky="w", pady=(3, 0))
        ttk.Label(frame, text="starts   /   seed base (blank: new)", style="Muted.TLabel",
                  font=("Segoe UI", 8)).grid(row=3, column=0, columnspan=4, sticky="w")
        self.frame = frame
        self.timer = self.root.after(self.POLL_IDLE_MS, self._tick)

    @property
    def busy(self):
        return self.runner is not None and not self.runner.finished

    def _relabel(self, event=None):
        self.button.configure(text=f"Run {self.n.get()} starts")

    def _blocked(self):
        """Why a batch cannot start now, or None."""
        app = self.app
        if self.busy:
            return "A batch is already running."
        if app.phase in ("running", "paused"):
            return "A live run is in progress: Reset it, then run the starts."
        if app.video_path is not None:
            return "A video has one fixed start; batch runs are for the simulator."
        if app.detector_name.get() != "classical":
            return "Batch runs use the classical detector; choose it in the Detector box."
        return None

    def begin(self):
        app = self.app
        why = self._blocked()
        if why:
            self.line.set(why)
            return
        try:
            n = int(self.n.get())
            base = int(self.seed_text.get()) if self.seed_text.get().strip() else fresh_base()
            seeds = check_seeds(base, n)
            sc = next(sc for sc in app.catalog if sc.name == app.scenario_name.get())
            values = {k: v.get() for k, v in app.variables.items()}
            settings = Settings.parse(sc, values)   # its detector is classical, checked in _blocked
            if settings.scenario.motion == "path":
                raise ValueError("A loaded path has one fixed start; the batch varies the start.")
            if (settings.speed, settings.fov_x, settings.slew) != (1.0, sc.fov_x_deg, sc.max_slew_deg_s):
                raise ValueError("Batch runs use the scenario's own target speed, FOV and slew; "
                                 "set those three back to their defaults.")
        except (ValueError, StopIteration) as error:
            self.line.set(str(error))
            return
        self.close_panel()
        self.seed_base, self.scenario_name = base, settings.scenario.name
        self.runner = BatchRunner(settings.scenario, seeds, self.factory)
        self.saved_start_state = str(app.start_button.cget("state"))
        self.runner.start()
        self._set_busy(True)
        self._progress()

    def cancel(self):
        if self.busy:
            self.runner.cancel()
            self.cancel_button.configure(state="disabled")
            self.line.set("Cancelling: the starts already running finish first.")

    def _set_busy(self, busy):
        self.button.configure(state="disabled" if busy else "normal")
        self.cancel_button.configure(state="normal" if busy else "disabled")
        self.picker.configure(state="disabled" if busy else "readonly")
        self.seed_entry.configure(state="disabled" if busy else "normal")
        self.app.start_button.configure(state="disabled" if busy else self.saved_start_state)
        if busy:
            self.app.status.set("Running the starts in the background; Start is off until they finish.")

    def _progress(self):
        r = self.runner
        self.line.set(f"{len(r.runs)} of {r.total} starts, {r.elapsed():.0f} s")

    def _tick(self):
        self.timer = None
        if self.busy:
            state = self.runner.poll()
            if state == "running" or state == "cancelling":
                self._progress()
                # the live Start button is re-enabled by Reset; keep it off while the batch runs
                self.app.start_button.configure(state="disabled")
            else:
                self._finished(state)
        else:
            live = self.app.phase in ("running", "paused")
            self.button.configure(state="disabled" if live else "normal")
        self.timer = self.root.after(self.POLL_BUSY_MS if self.busy else self.POLL_IDLE_MS, self._tick)

    def _finished(self, state):
        r = self.runner
        self._set_busy(False)
        self.app.status.set("Batch finished. Press Start for a live run.")
        if state == "error":
            self.line.set(f"Batch stopped: {r.error}")
        elif state == "cancelled":
            self.line.set(f"Cancelled at {len(r.runs)} of {r.total} starts, {r.elapsed():.0f} s; "
                          "nothing is shown for a partial batch.")
        else:
            self.line.set(f"{r.total} of {r.total} starts in {r.elapsed():.0f} s, seed base {self.seed_base}")
            self.panel = ResultPanel(self.root, self.scenario_name, self.seed_base, r.results(),
                                     r.elapsed(), self.save)

    def save(self, path=None):
        """Write the summary JSON; `path` None asks where."""
        r = self.runner
        if r is None or r.state != "done":
            return None
        if path is None:
            path = filedialog.asksaveasfilename(
                parent=self.panel.top if self.panel else self.root, defaultextension=".json",
                initialdir=str(self.app.outdir), initialfile=f"batch_{self.seed_base}.json",
                filetypes=[("JSON", "*.json")])
            if not path:
                return None
        doc = result_document(self.scenario_name, self.seed_base, r.results(), r.elapsed())
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(doc, indent=1, allow_nan=False) + "\n")
        self.line.set(f"Saved {path}")
        return path

    def close_panel(self):
        if self.panel is not None:
            self.panel.close()
            self.panel = None

    def close(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        if self.runner is not None:
            self.runner.close()
        self.close_panel()
        self.app = None
