"""What atmospheric turbulence actually does at PS 26169's specified sensor.

This script exists because it is the argument behind a design decision, and an argument a
jury can ask about should be runnable rather than asserted.

The annexure specifies a 640 x 480 sensor over a 4 x 3 degree field, which fixes the angular
size of one pixel. Every angular consequence of turbulence scales against that number. Run
this and the conclusion falls out: at this configuration turbulence is sub-pixel in angle and
dominant in intensity, so the effect worth modelling is scintillation, not blur.

    python atmosphere_scales.py

Dependencies: numpy, via turbulence.py. No plotting, no external data.
"""

import math

import turbulence as tb
from fsoc_spike import DEG_PER_PX, W, H

# Telecom C-band. A mobile FSOC terminal works here because the components exist and are
# eye-safer at a given power than the 800 nm band.
WAVELENGTH_M = 1550e-9

# Receive aperture. 100 mm is a reasonable small gimballed terminal; the table sweeps it so
# the conclusion does not rest on one choice.
APERTURE_M = 0.10

URAD_PER_PX = DEG_PER_PX * math.pi / 180.0 * 1e6

# Cn^2 in m^-2/3. 1e-16 is weak (night, over water), 1e-15 typical daytime at altitude,
# 1e-14 strong near-ground daytime heating. Path lengths bracket a short cross-campus link
# and a long horizontal one.
CN2_CASES = (1e-16, 1e-15, 1e-14)
PATHS_M = (1000.0, 5000.0)


def tilt_sigma_urad(r0_m, aperture_m=APERTURE_M, wavelength_m=WAVELENGTH_M):
    """One-axis angle-of-arrival (tilt) jitter.

    sigma ~ 0.43 (D/r0)^(5/6) (lambda/D), the standard single-aperture tilt result. It is the
    part of the wavefront a tracking loop could in principle chase, so it is the part that
    matters for a pointing system rather than for image quality.
    """
    return 0.43 * (aperture_m / r0_m) ** (5.0 / 6.0) * (wavelength_m / aperture_m) * 1e6


def main():
    print(__doc__.strip().split("\n\n")[0])
    print()
    print(f"sensor            {W} x {H} px over {W * DEG_PER_PX:.0f} x {H * DEG_PER_PX:.0f} deg")
    print(f"one pixel         {DEG_PER_PX} deg = {URAD_PER_PX:.1f} microradians")
    print(f"wavelength        {WAVELENGTH_M * 1e9:.0f} nm")
    print()

    print("Diffraction limit, lambda/D:")
    print(f"  {'aperture':>10}{'lambda/D':>12}{'pixels':>10}")
    for d in (0.05, 0.10, 0.20):
        diff = WAVELENGTH_M / d * 1e6
        print(f"  {d * 1000:>7.0f} mm{diff:>10.1f} u{diff / URAD_PER_PX:>10.2f}")
    print()

    print(f"Turbulence, aperture {APERTURE_M * 1000:.0f} mm:")
    print(f"  {'Cn2':>9}{'path':>8}{'r0':>9}{'D/r0':>7}{'seeing':>10}{'px':>7}"
          f"{'tilt':>9}{'px':>7}{'Rytov':>9}")
    worst_angular_px = 0.0
    max_rytov = 0.0
    for cn2 in CN2_CASES:
        for L in PATHS_M:
            r0 = tb.r0_from_cn2(cn2, WAVELENGTH_M, L)
            seeing = WAVELENGTH_M / r0 * 1e6
            tilt = tilt_sigma_urad(r0)
            ryt = tb.rytov_variance(cn2, WAVELENGTH_M, L)
            worst_angular_px = max(worst_angular_px, seeing / URAD_PER_PX)
            max_rytov = max(max_rytov, ryt)
            print(f"  {cn2:>9.0e}{L / 1000:>6.0f} km{r0 * 100:>8.1f}cm"
                  f"{APERTURE_M / r0:>7.2f}{seeing:>9.1f}u{seeing / URAD_PER_PX:>7.2f}"
                  f"{tilt:>8.1f}u{tilt / URAD_PER_PX:>7.3f}{ryt:>9.3f}")
    print()

    print("Conclusion")
    print(f"  Largest angular effect anywhere in the table is {worst_angular_px:.2f} px,")
    print(f"  against a {URAD_PER_PX:.0f} microradian pixel. Turbulence is SUB-PIXEL in angle")
    print("  at this configuration, so blurring or displacing the beacon to represent it")
    print("  would model something a centroider cannot see.")
    print()
    print(f"  Rytov variance reaches {max_rytov:.2f}, which is strong scintillation.")
    print("  Intensity, not geometry, is what turbulence does to this system.")
    print()
    print("  That is why the annexure specifies atmospheric disturbance as a 'reduction in")
    print("  contrast and brightness' rather than a blur kernel, and why the scintillation")
    print("  model in fsoc_spike.py modulates beacon intensity rather than its shape.")

    return worst_angular_px, max_rytov


if __name__ == "__main__":
    main()
