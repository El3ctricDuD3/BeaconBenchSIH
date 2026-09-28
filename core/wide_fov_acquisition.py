"""Two-stage acquisition: search wide, track narrow.

The annexure lists Camera FOV as "User-defined" with a 4 x 3 degree default, so nothing
stops the search stage using a wider field than the tracking stage. That is the standard
answer to a search problem: a wide field sees most of the screen at once, so acquisition
mostly stops being a search and becomes a detection, and the system then narrows to the
tracking field for the accuracy the 10 px error target needs. Not all of it: on the 4:3
sensor a 12.5 deg field is 9.4 deg tall, so 23% of the start band lies outside the first
view, and every one of this study's 13 misses of 120 starts there (TASK-A14, --reproduce).

It is not free, and the cost is why TASK-A4 was held until the radiometry was written down
rather than guessed.

WHAT CHANGES WHEN THE FIELD WIDENS, at fixed sensor and fixed aperture

1. Angular scale. deg_per_px = FOV_x / W, so a 12.5 deg field over 640 px gives 0.01953
   deg/px against the tracking field's 0.00625. Every angular quantity scales with it.

2. The beacon shrinks in pixels. The annexure specifies target size in pixels at the default
   field (10 x 10 default, 5 to 20 range), which corresponds to a fixed angular size of
   10 * 0.00625 = 0.0625 deg. Widen the field and the same angle covers fewer pixels. A
   floor of 0.7 px sigma is kept: a point source cannot image smaller than roughly a pixel.

3. The beacon gets BRIGHTER per pixel. Same aperture collects the same photons; a smaller
   image concentrates them. Peak scales as 1/sigma^2 with total flux conserved, clipped at
   the sensor's 255-count saturation.

4. The sky gets brighter per pixel too, and this is the cost. Sky radiance is per unit solid
   angle, and pixel solid angle grows with the square of the field ratio. At 12.5 against
   4 degrees that is 9.77x.

5. Dark current and read noise do not scale. They are properties of the sensor, not of how
   much sky each pixel sees.

THE UNKNOWN, AND WHY IT IS SWEPT RATHER THAN GUESSED

The spike's 18-count pedestal is not split into sky and dark anywhere, and inventing a split
would produce an acquisition number that collapses the moment someone asks where it came
from. So `sky_fraction` is a parameter and the runner sweeps it from 0 to 1. If the
conclusion holds across the whole range, the unknown does not matter and that can be said
plainly. If it does not, the honest output is the range, not a single number.

    python wide_fov_acquisition.py

Dependencies: numpy, PIL. Writes wide_fov_acquisition.json.
"""

import json
import math

import numpy as np

from fsoc_spike import (W, H, DEG_PER_PX, DT, FPS_NOMINAL, Acquisition, Detector, Tracker,
                        Controller)
from acquisition_cdf import HALF_DEG, TIMEOUT_S, TARGET_S, SPAWN_MARGIN_DEG

TRACK_FOV_X = W * DEG_PER_PX          # 4.0, the annexure default
BEACON_ANG_DEG = 10.0 * DEG_PER_PX    # 0.0625, the default 10 px target at the default field
PEDESTAL = 18.0                        # the spike's background level, sky + dark combined
SAT = 255.0                            # 8-bit sensor saturation
BASE_SIGMA_PX = max(0.7, 10.0 / 4.0) + 0.8      # 3.3 px at the tracking field
BASE_PEAK = 210.0
TOTAL_FLUX = BASE_PEAK * 2.0 * math.pi * BASE_SIGMA_PX ** 2


class FovScene:
    """The acquisition scene at an arbitrary camera field of view."""

    def __init__(self, seed, fov_x_deg, sky_fraction, noise_sigma=6.0):
        self.rng = np.random.default_rng(seed)
        self.fov_x = fov_x_deg
        self.deg_per_px = fov_x_deg / W
        ratio = self.deg_per_px / DEG_PER_PX          # >1 when the field is wider

        # beacon: fixed angular size, so fewer pixels at a wider field
        spot_px = BEACON_ANG_DEG / self.deg_per_px
        self.sigma = max(0.7, spot_px / 4.0) + 0.8 / ratio
        # flux conserved, concentrated into fewer pixels, clipped at saturation
        self.peak = min(SAT - PEDESTAL, TOTAL_FLUX / (2.0 * math.pi * self.sigma ** 2))

        # background: the sky part scales with pixel solid angle, dark and bias do not
        sky = PEDESTAL * sky_fraction
        dark = PEDESTAL * (1.0 - sky_fraction)
        self.background = min(SAT - 1.0, dark + sky * ratio * ratio)
        self.noise_sigma = noise_sigma

        lim = HALF_DEG - SPAWN_MARGIN_DEG
        self.az0 = float(self.rng.uniform(-lim, lim))
        self.el0 = float(self.rng.uniform(-lim, lim))
        ang = float(self.rng.uniform(0, 2 * math.pi))
        self.vaz, self.vel = 0.15 * math.cos(ang), 0.15 * math.sin(ang)
        yy, xx = np.mgrid[0:H, 0:W]
        self._xx, self._yy = xx.astype(np.float32), yy.astype(np.float32)

    def snr(self):
        """Usable contrast over noise, after saturation clipping.

        Not peak/noise. The sensor clips at 255, so when a bright sky pedestal and a bright
        beacon both rise, what a detector actually sees is the headroom left between the
        background and saturation. At a 12.5 degree field with an all-sky pedestal the
        background alone reaches 176 counts, leaving 79 counts of usable contrast rather
        than the 237 the unclipped peak would suggest. Reporting peak/noise there would
        overstate detectability by a factor of three.
        """
        usable = min(SAT, self.background + self.peak) - self.background
        return usable / self.noise_sigma

    def beacon(self, t):
        lim = HALF_DEG - SPAWN_MARGIN_DEG
        az, el = self.az0 + self.vaz * t, self.el0 + self.vel * t
        az = lim - abs((az + lim) % (4 * lim) - 2 * lim) if abs(az) > lim else az
        el = lim - abs((el + lim) % (4 * lim) - 2 * lim) if abs(el) > lim else el
        return az, el

    def frame(self, t, pan, tilt):
        az, el = self.beacon(t)
        cx = (az - pan) / self.deg_per_px + W / 2.0
        cy = (el - tilt) / self.deg_per_px + H / 2.0
        img = np.full((H, W), self.background, dtype=np.float32)
        s = self.sigma
        x0, x1 = int(max(0, cx - 6 * s)), int(min(W, cx + 6 * s + 1))
        y0, y1 = int(max(0, cy - 6 * s)), int(min(H, cy + 6 * s + 1))
        if x1 > x0 and y1 > y0:
            sx, sy = self._xx[y0:y1, x0:x1] - cx, self._yy[y0:y1, x0:x1] - cy
            img[y0:y1, x0:x1] += self.peak * np.exp(-(sx * sx + sy * sy) / (2 * s * s))
        img += self.rng.normal(0, self.noise_sigma, img.shape).astype(np.float32)
        return np.clip(img, 0, 255).astype(np.uint8)


def run_two_stage(seed, search_fov_deg, sky_fraction, slew_cap=10.0):
    """Search at `search_fov_deg`, then hand over to the 4 deg tracking field.

    Returns the time at which the target is locked IN THE TRACKING CONFIGURATION, because
    that is what handover to fine pointing actually requires. A lock at the wide field that
    cannot be reproduced once narrowed is not an acquisition.

    The search, the handover and the confirmation are fsoc_spike.Acquisition since TASK-A14, the
    one component the application's loops share. This study runs it in the setting it was
    measured in: its own module-default Detector, Tracker and Controller at both fields, and the
    camera re-pointed in the one frame of the search lock, which the application instead slews at
    the cap. `--reproduce` checks this against baseline/wide_fov_acquisition.json.
    """
    wide = FovScene(seed, search_fov_deg, sky_fraction)
    narrow = None
    acq = Acquisition(search_fov_deg, W, H, slew_cap, (HALF_DEG, HALF_DEG),
                      lambda field: (Detector(), Tracker(), Controller()), instant_handover=True)
    pan = tilt = 0.0
    for i in range(int(TIMEOUT_S * FPS_NOMINAL)):
        t = i * DT
        if acq.wide:
            img = wide.frame(t, pan, tilt)
        else:
            if narrow is None:        # the same spawn, drawn again from the same seed
                narrow = FovScene(seed, TRACK_FOV_X, sky_fraction)
            img = narrow.frame(t, pan, tilt)
        pan, tilt = acq.step(img, pan, tilt)
        if acq.done:
            return t, True           # locked in the tracking configuration
    return None, acq.stage != "search"


def main(n_runs=120, write=True, per_seed=None):
    # The committed file's design: 120 seeds on 9 cells. At the 4 deg tracking field the
    # pixel-solid-angle ratio is 1, so sky_fraction cannot change the background, and its three
    # rows are a control that it does not. Until TASK-A14 this ran 60 seeds on 7 cells and did not
    # regenerate baseline/wide_fov_acquisition.json; `per_seed`, a dict, collects every time.
    cases = [(f, s) for f in (4.0, 8.0, 12.5) for s in (0.0, 0.5, 1.0)]
    print(__doc__.strip().split("\n\n")[0])
    print()
    print(f"  {'search FOV':>11}{'deg/px':>9}{'spot sig':>10}{'peak':>8}{'bg':>8}"
          f"{"contrast SNR":>13}{'sky frac':>10}{'<=2 s':>8}{'median':>9}{'timeout':>9}")
    print("  " + "-" * 98)

    rows = []
    for fov, sky in cases:
        if True:
            probe = FovScene(0, fov, sky)
            times, fails = [], 0
            for seed in range(n_runs):
                t, _ = run_two_stage(seed, fov, sky)
                if per_seed is not None:
                    per_seed[(fov, sky, seed)] = t
                if t is None:
                    fails += 1
                else:
                    times.append(t)
            a = np.array(sorted(times))
            within = float((a <= TARGET_S).sum()) / n_runs if len(a) else 0.0
            med = float(np.median(a)) if len(a) else None
            rows.append({"search_fov_deg": fov, "sky_fraction": sky,
                         "deg_per_px": round(probe.deg_per_px, 6),
                         "spot_sigma_px": round(probe.sigma, 3),
                         "peak_counts": round(probe.peak, 1),
                         "background_counts": round(probe.background, 1),
                         "peak_snr": round(probe.snr(), 1),
                         "runs": n_runs, "acquired": len(a), "timeouts": fails,
                         "fraction_within_2s": round(within, 4),
                         "median_s": round(med, 3) if med is not None else None})
            print(f"  {fov:>9.1f} d{probe.deg_per_px:>9.5f}{probe.sigma:>10.2f}"
                  f"{probe.peak:>8.0f}{probe.background:>8.0f}{probe.snr():>8.1f}"
                  f"{sky:>10.1f}{within * 100:>7.1f}%"
                  f"{(f'{med:.3f}' if med is not None else 'n/a'):>9}"
                  f"{fails / n_runs * 100:>8.1f}%", flush=True)

    if not write:
        return rows
    with open("wide_fov_acquisition.json", "w") as f:
        json.dump({"note": (
            "Two-stage: search at the wide field, hand over to the 4 deg tracking field, and "
            "the reported time is the lock in the TRACKING configuration. sky_fraction is the "
            "unknown split of the 18-count pedestal between sky (scales with pixel solid "
            "angle) and dark plus read (does not). It is swept rather than assumed. 120 seeds per "
            "cell. An earlier 60-seed run of the same code reported 91.7% at the 12.5 deg field; "
            "that run used seeds 0..59, a strict subset of these, so it is superseded rather than "
            "replicated and 89.2% is the figure to quote."),
            "tracking_fov_deg": TRACK_FOV_X, "target_s": TARGET_S,
            "slew_cap_deg_s": 10.0, "rows": rows}, f, indent=1)
    print("\nwrote wide_fov_acquisition.json")
    return rows


def reproduce():
    """R1 of tasks/TASK-A14.md: the committed file, regenerated through fsoc_spike.Acquisition.

    Every field of every row must equal baseline/wide_fov_acquisition.json. Then, for the 12.5 deg
    cells, every spawn that missed 2 s with where it started: the report's open question, "where
    that last ninth goes", and prediction 2 of the pre-registration.
    """
    from pathlib import Path
    committed = json.loads((Path(__file__).resolve().parent.parent / "baseline"
                            / "wide_fov_acquisition.json").read_text())["rows"]
    times = {}
    rows = main(write=False, per_seed=times)
    same = 0
    for want, got in zip(committed, rows):
        if want == got:
            same += 1
            continue
        print(f"DIFFERS  {want['search_fov_deg']} deg, sky {want['sky_fraction']}: "
              + ", ".join(f"{k} {want[k]!r} -> {got.get(k)!r}"
                          for k in want if want[k] != got.get(k)))
    print(f"\n{same} of {len(committed)} rows identical to baseline/wide_fov_acquisition.json"
          + ("" if len(rows) == len(committed) else f" ({len(rows)} rows regenerated)"))
    first_view = (12.5 * H / W) / 2.0          # the first search view's half-height, deg
    for sky in (0.0, 0.5, 1.0):
        miss = sorted((seed, t) for (f, s, seed), t in times.items()
                      if f == 12.5 and s == sky and (t is None or t > TARGET_S))
        above = [seed for seed, _ in miss if FovScene(seed, 12.5, sky).el0 > first_view]
        print(f"12.5 deg, sky {sky}: {len(miss)} of 120 miss 2 s; {len(above)} of them start above "
              f"{first_view:.2f} deg elevation, beyond the first search view on the side the "
              f"waypoint ring reaches fourth")
        print("   seed  time s   az deg   el deg")
        for seed, t in miss:
            sp = FovScene(seed, 12.5, sky)
            shown = "never" if t is None else f"{t:.3f}"
            print(f"   {seed:>4} {shown:>7} {sp.az0:>8.3f} {sp.el0:>8.3f}")
    return 0 if same == len(committed) == len(rows) else 1


if __name__ == "__main__":
    import argparse
    import sys
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--quick", action="store_true",
                    help="smoke test on the smallest input; writes nothing")
    ap.add_argument("--reproduce", action="store_true",
                    help="regenerate the committed file's rows and compare them field by field; "
                         "writes nothing")
    args = ap.parse_args()
    # --quick: one spawn per field. Proves the script runs and writes nothing;
    # the numbers mean nothing.
    if args.quick:
        main(n_runs=1, write=False)
    elif args.reproduce:
        sys.exit(reproduce())
    else:
        main()
