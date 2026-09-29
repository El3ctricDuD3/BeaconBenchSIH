"""Tk display of the last ten seconds of per-frame tracking error."""

from collections import deque
import math
import tkinter as tk

from gui.session import CHART_WINDOW_S


class ErrorStrip(tk.Canvas):
    """Read session samples on repaint; never touch Tk from frame processing."""

    WIDTH = 640
    HEIGHT = 174
    WINDOW_S = CHART_WINDOW_S
    LEFT, RIGHT = 42, 628
    TOP, BOTTOM = 20, 116
    BAND_TOP, BAND_BOTTOM = 135, 151
    TARGET_PX = 10.0

    ABOVE_LIMIT = "#e9b65d"   # the limit line's amber
    STATE_COLORS = {
        "searching": "#ffc370",
        "locked": "#58dfc3",
        "lost": "#f16d75",
        "re-acquired": "#80bfff",
    }

    def __init__(self, parent, *, bg, muted, accent):
        super().__init__(parent, width=self.WIDTH, height=self.HEIGHT, bg=bg,
                         highlightthickness=0)
        self.muted = muted
        self.accent = accent
        self.samples = deque()
        self.render()

    def reset(self):
        self.samples.clear()
        self.render()

    def refresh(self, session):
        """Copy the bounded history, including frames skipped by image display."""
        self.samples.clear()
        self.samples.extend(session.chart_samples)
        self.render(previous_state=session.chart_previous_state, video=session.is_video)

    def render(self, *, previous_state=None, video=False):
        self.delete("chart")
        samples = list(self.samples)
        latest = samples[-1][0] if samples else 0.0
        start = max(0.0, latest - self.WINDOW_S)
        stop = start + self.WINDOW_S
        right_span = self.RIGHT - self.LEFT

        def x_at(t):
            return self.LEFT + (t - start) / self.WINDOW_S * right_span

        errors = [error for _, error, _ in samples if error is not None]
        ceiling = max(20, 10 * math.ceil(max(errors, default=0) / 10))

        def y_at(error):
            return self.BOTTOM - min(ceiling, error) / ceiling * (self.BOTTOM - self.TOP)

        target_y = y_at(self.TARGET_PX)
        for y, label in ((self.TOP, f"{ceiling:g}"), (target_y, "10"), (self.BOTTOM, "0")):
            self.create_line(self.LEFT, y, self.RIGHT, y, fill="#334553", dash=(3, 3),
                             tags="chart")
            self.create_text(self.LEFT - 6, y, anchor="e", text=label, fill=self.muted,
                             font=("Segoe UI", 8), tags="chart")
        self.create_line(self.LEFT, target_y, self.RIGHT, target_y, fill="#e9b65d",
                         dash=(5, 3), tags="chart")
        self.create_text(self.RIGHT, 8, anchor="ne", text="10 px: limit for the mean error", fill="#e9b65d",
                         font=("Segoe UI", 8), tags="chart")
        self.create_text(self.LEFT, 162, anchor="w", text=f"{start:.1f} s", fill=self.muted,
                         font=("Segoe UI", 8), tags="chart")
        self.create_text(self.RIGHT, 162, anchor="e", text=f"{stop:.1f} s", fill=self.muted,
                         font=("Segoe UI", 8), tags="chart")
        self.create_text(self.LEFT - 6, self.BAND_TOP, anchor="ne", text="STATE",
                         fill=self.muted, font=("Segoe UI", 7), tags="chart")
        if not samples:
            self.create_text((self.LEFT + self.RIGHT) / 2, 82, text="Run to plot error",
                             fill=self.muted, font=("Segoe UI", 10), tags="chart")
            return

        # One line object per continuous color run. Gaps stay blank, and a crossing
        # splits exactly at the target instead of coloring a below-target segment red.
        line = []
        color = None

        def flush():
            if len(line) >= 4:
                self.create_line(*line, fill=color, width=2, tags="chart")
            elif len(line) == 2:
                self.create_oval(line[0] - 2, line[1] - 2, line[0] + 2, line[1] + 2,
                                 fill=color, outline=color, tags="chart")

        previous_error = None
        previous_xy = None
        for t, error, _ in samples:
            if error is None:
                flush()
                line, color, previous_error, previous_xy = [], None, None, None
                continue
            point = (x_at(t), y_at(error))
            # above the line is amber, not the "lost" red: ISRO's target is on the mean error, so one
            # frame above 10 px is not a failure
            new_color = self.ABOVE_LIMIT if error > self.TARGET_PX else self.accent
            if previous_error is not None and new_color != color:
                fraction = (self.TARGET_PX - previous_error) / (error - previous_error)
                crossing = (previous_xy[0] + fraction * (point[0] - previous_xy[0]), target_y)
                line.extend(crossing)
                flush()
                line = [*crossing]
            elif color is None:
                line = []
            color = new_color
            line.extend(point)
            previous_error, previous_xy = error, point
        flush()

        # The lower band compresses consecutive frame states into a few rectangles.
        # The first locked frame after loss has a visible 4 px blue marker.
        runs = []
        prior = previous_state
        for i, (t, _, raw_state) in enumerate(samples):
            state = "re-acquired" if raw_state == "locked" and prior == "lost" else raw_state
            prior = raw_state
            min_width = 4 if state == "re-acquired" else 1
            x0 = max(self.LEFT, min(self.RIGHT - min_width, x_at(t)))
            next_t = samples[i + 1][0] if i + 1 < len(samples) else t + (samples[i][0] - samples[i - 1][0] if i else 1 / 30)
            x1 = min(self.RIGHT, max(x0 + min_width, x_at(next_t)))
            if runs and runs[-1][0] == state and x0 <= runs[-1][2] + 1:
                runs[-1] = (state, runs[-1][1], x1)
            else:
                runs.append((state, x0, x1))
        # Re-acquisition markers go last so the next locked interval cannot cover them.
        for state, x0, x1 in sorted(runs, key=lambda run: run[0] == "re-acquired"):
            self.create_rectangle(x0, self.BAND_TOP, x1, self.BAND_BOTTOM, width=0,
                                  fill=self.STATE_COLORS[state], tags="chart")
        if video:
            self.create_text((self.LEFT + self.RIGHT) / 2, 82,
                             text="Error unavailable for video without truth",
                             fill=self.muted, font=("Segoe UI", 9), tags="chart")
