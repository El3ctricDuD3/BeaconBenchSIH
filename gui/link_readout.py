import math
import tkinter as tk
from tkinter import ttk
import numpy as np

from core.mission_pass import HANDOVER_URAD, DIVERGENCE_URAD, EARTH_GM_KM3_S2, EARTH_RADIUS_KM, ALTITUDE_KM

# Speed of light in km/s
C_KM_S = 299792.458

def is_positive_finite(value):
    return math.isfinite(value) and value > 0


def tracking_error_summary(errors, urad_per_px):
    if not errors:
        return None
    errors_urad = np.asarray(errors) * urad_per_px
    return float(np.mean(errors_urad)), float(np.percentile(errors_urad, 95))


def point_ahead_urad(altitude_km=ALTITUDE_KM):
    """Closed form point-ahead angle for a circular orbit at zenith."""
    r = EARTH_RADIUS_KM + altitude_km
    v_t = math.sqrt(EARTH_GM_KM3_S2 / r)
    return 2 * v_t / C_KM_S * 1e6

class LinkReadout(ttk.Frame):
    def __init__(self, parent, bg, panel_bg, text_color, muted_color, accent_color, warning_color):
        super().__init__(parent, style="Panel.TFrame")
        self.configure(padding=14)
        
        self.accent_color = accent_color
        self.warning_color = warning_color
        self.muted_color = muted_color
        
        self.handover_var = tk.DoubleVar(master=self, value=HANDOVER_URAD)
        self.divergence_var = tk.DoubleVar(master=self, value=DIVERGENCE_URAD)
        self._last_valid_ho = HANDOVER_URAD
        self._last_valid_div = DIVERGENCE_URAD
        self.last_snapshot = None
        self.last_session = None
        
        self.live_tracking_urad = tk.StringVar(master=self, value="n/a")
        self.live_error_urad = tk.StringVar(master=self, value="n/a")
        self.mean_error_urad = tk.StringVar(master=self, value="n/a")
        
        self.handover_share = tk.StringVar(master=self, value="n/a")
        self.handover_live = tk.StringVar(master=self, value="n/a")
        
        self.loss_live_db = tk.StringVar(master=self, value="n/a")
        self.loss_mean_db = tk.StringVar(master=self, value="n/a")
        
        ttk.Label(self, text="LINK", style="Panel.TLabel", font=("Segoe UI", 11, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        
        r = 1
        ttk.Label(self, text="Pointing error (urad)", style="Panel.TLabel").grid(row=r, column=0, sticky="w", pady=1)
        ttk.Label(self, textvariable=self.live_error_urad, style="Panel.TLabel", font=("Consolas", 10)).grid(row=r, column=1, sticky="e", padx=(8, 0))
        
        r += 1
        ttk.Label(self, text="Tracking error (urad)", style="Panel.TLabel").grid(row=r, column=0, sticky="w", pady=1)
        ttk.Label(self, textvariable=self.live_tracking_urad, style="Panel.TLabel", font=("Consolas", 10)).grid(row=r, column=1, sticky="e", padx=(8, 0))
        
        r += 1
        ttk.Label(self, text="Mean / P95 (urad)", style="Panel.TLabel").grid(row=r, column=0, sticky="w", pady=1)
        ttk.Label(self, textvariable=self.mean_error_urad, style="Panel.TLabel", font=("Consolas", 10)).grid(row=r, column=1, sticky="e", padx=(8, 0))
        
        r += 1
        ttk.Label(self, text="share of frames after first lock inside hand-over range", style="Panel.TLabel").grid(row=r, column=0, sticky="w", pady=1)
        ttk.Label(self, textvariable=self.handover_share, style="Panel.TLabel", font=("Consolas", 10)).grid(row=r, column=1, sticky="e", padx=(8, 0))

        r += 1
        ttk.Label(self, text="Hand-over mark", style="Panel.TLabel").grid(row=r, column=0, sticky="w", pady=1)
        self.mark_lbl = ttk.Label(self, textvariable=self.handover_live, style="Panel.TLabel", font=("Consolas", 10))
        self.mark_lbl.grid(row=r, column=1, sticky="e", padx=(8, 0))
        
        r += 1
        ttk.Label(self, text="Pointing loss (live)", style="Panel.TLabel").grid(row=r, column=0, sticky="w", pady=1)
        ttk.Label(self, textvariable=self.loss_live_db, style="Panel.TLabel", font=("Consolas", 10)).grid(row=r, column=1, sticky="e", padx=(8, 0))

        r += 1
        ttk.Label(self, text="Pointing loss (mean)", style="Panel.TLabel").grid(row=r, column=0, sticky="w", pady=1)
        ttk.Label(self, textvariable=self.loss_mean_db, style="Panel.TLabel", font=("Consolas", 10)).grid(row=r, column=1, sticky="e", padx=(8, 0))
        
        r += 1
        ctrls = ttk.Frame(self, style="Panel.TFrame")
        ctrls.grid(row=r, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        
        ttk.Label(ctrls, text="Handover (assumed)", style="Panel.TLabel", font=("Segoe UI", 8)).grid(row=0, column=0, sticky="w")
        ttk.Spinbox(ctrls, textvariable=self.handover_var, from_=1.0, to=1000.0, width=6, font=("Segoe UI", 8)).grid(row=0, column=1, padx=4)
        
        ttk.Label(ctrls, text="Divergence (assumed)", style="Panel.TLabel", font=("Segoe UI", 8)).grid(row=1, column=0, sticky="w", pady=(4, 0))
        ttk.Spinbox(ctrls, textvariable=self.divergence_var, from_=1.0, to=1000.0, width=6, font=("Segoe UI", 8)).grid(row=1, column=1, padx=4, pady=(4, 0))

        def validate_ho(*args):
            try:
                val = self.handover_var.get()
                if is_positive_finite(val):
                    self._last_valid_ho = val
                    if self.last_snapshot and self.last_session:
                        self.update_metrics(self.last_snapshot, self.last_session)
                else:
                    self.handover_var.set(self._last_valid_ho)
            except tk.TclError:
                self.handover_var.set(self._last_valid_ho)

        def validate_div(*args):
            try:
                val = self.divergence_var.get()
                if is_positive_finite(val):
                    self._last_valid_div = val
                    if self.last_snapshot and self.last_session:
                        self.update_metrics(self.last_snapshot, self.last_session)
                else:
                    self.divergence_var.set(self._last_valid_div)
            except tk.TclError:
                self.divergence_var.set(self._last_valid_div)

        self._ho_trace_id = self.handover_var.trace_add("write", validate_ho)
        self._div_trace_id = self.divergence_var.trace_add("write", validate_div)
        
    def close(self):
        # the label holds this frame as its master: without this the pair is a cycle that keeps
        # the closed window alive until a garbage collection on whichever thread runs it
        self.mark_lbl = None
        self.handover_var.trace_remove("write", self._ho_trace_id)
        self.divergence_var.trace_remove("write", self._div_trace_id)

    def reset(self):
        self.last_snapshot = None
        self.last_session = None
        self.live_tracking_urad.set("n/a")
        self.live_error_urad.set("n/a")
        self.mean_error_urad.set("n/a")
        self.handover_share.set("n/a")
        self.handover_live.set("n/a")
        self.loss_live_db.set("n/a")
        self.loss_mean_db.set("n/a")
        self.mark_lbl.configure(foreground=self.muted_color)
        
    def update_metrics(self, snapshot, session):
        self.last_snapshot = snapshot
        self.last_session = session
        if session.is_video:
            return
            
        urad_per_px = math.radians(session.settings.deg_per_px) * 1e6
        factor_str = f"({urad_per_px:.1f} urad/px)"
        
        live_pointing_urad = None
        if snapshot.get("boresight_offset") is not None:
            live_pointing_urad = snapshot["boresight_offset"] * urad_per_px
            self.live_error_urad.set(f"{live_pointing_urad:.1f} {factor_str}")
        else:
            self.live_error_urad.set("n/a")

        if snapshot.get("error") is not None:
            live_tracking_urad = snapshot["error"] * urad_per_px
            self.live_tracking_urad.set(f"{live_tracking_urad:.1f}")
        else:
            self.live_tracking_urad.set("n/a")
            
        error_summary = tracking_error_summary(session.errors, urad_per_px)
        if error_summary is not None:
            mean_urad, p95_urad = error_summary
            self.mean_error_urad.set(f"{mean_urad:.1f} / {p95_urad:.1f}")
        else:
            self.mean_error_urad.set("n/a")

        try:
            ho = self.handover_var.get()
            if ho <= 0: ho = self._last_valid_ho
        except tk.TclError:
            ho = self._last_valid_ho

        if session.post_acquisition_frames > 0:
            if session.boresight_offsets:
                offsets_urad = np.array(session.boresight_offsets) * urad_per_px
                inside_count = np.count_nonzero(offsets_urad <= ho)
            else:
                inside_count = 0
            share = inside_count / session.post_acquisition_frames
            self.handover_share.set(f"{share * 100:.1f}%")
        else:
            self.handover_share.set("n/a")
            
        if live_pointing_urad is not None:
            inside = live_pointing_urad <= ho
            self.handover_live.set("inside hand-over range" if inside else "outside")
            self.mark_lbl.configure(foreground=self.accent_color if inside else self.warning_color)
        else:
            if session.acquisition is not None:
                self.handover_live.set("outside")
                self.mark_lbl.configure(foreground=self.warning_color)
            else:
                self.handover_live.set("n/a")
                self.mark_lbl.configure(foreground=self.muted_color)
            
        try:
            div = self.divergence_var.get()
            if div <= 0: div = self._last_valid_div
        except tk.TclError:
            div = self._last_valid_div

        if div > 0:
            if live_pointing_urad is not None:
                loss_db = 20 * math.log10(math.e) * (live_pointing_urad / div)**2
                self.loss_live_db.set(f"{loss_db:.2f} dB")
            else:
                self.loss_live_db.set("n/a")
                
            if session.boresight_offsets:
                offsets_urad = np.array(session.boresight_offsets) * urad_per_px
                loss_db_array = 20 * np.log10(math.e) * (offsets_urad / div)**2
                mean_loss_db = np.mean(loss_db_array)
                self.loss_mean_db.set(f"{mean_loss_db:.2f} dB")
            else:
                self.loss_mean_db.set("n/a")
        else:
            self.loss_live_db.set("n/a")
            self.loss_mean_db.set("n/a")
