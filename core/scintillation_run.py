"""Scintillation scenarios: what turbulence actually does to this system.

Separate from fsoc_spike.py's eleven on purpose. Those eleven are the annexure's own
specified disturbance grid and are the scored baseline; changing that set would invalidate
every comparison made against it. These rows are additional, physically-derived, and reported
as their own thing.

Run `python atmosphere_scales.py` first for the argument behind modelling intensity rather
than blur. Short version: at the annexure's 640x480 over 4x3 deg, one pixel is 109
microradians and every angular effect of turbulence is sub-pixel, while the Rytov variance
reaches 3.8. Turbulence makes this beacon flicker, not smear.

    python scintillation_run.py

Dependencies: numpy, PIL. Writes scintillation_results.json.
"""

import json

import fsoc_spike as fs

# Rytov variances taken from atmosphere_scales.py at 1550 nm with a 100 mm aperture:
#   0.020  Cn2 1e-15 over 1 km    typical daytime, short link
#   0.199  Cn2 1e-14 over 1 km    strong near-ground turbulence, short link
#   0.381  Cn2 1e-15 over 5 km    typical turbulence, long horizontal link
#   3.806  Cn2 1e-14 over 5 km    strong and long; past the weak-fluctuation regime,
#                                 so the log-normal model is being pushed and the row
#                                 is labelled accordingly rather than quoted as gospel
CASES = [
    ("scint weak,     Rytov 0.02", 0.020, "Cn2 1e-15, 1 km"),
    ("scint moderate, Rytov 0.20", 0.199, "Cn2 1e-14, 1 km"),
    ("scint strong,   Rytov 0.38", 0.381, "Cn2 1e-15, 5 km"),
    ("scint severe,   Rytov 3.81", 3.806, "Cn2 1e-14, 5 km (beyond weak-fluctuation)"),
]

# Coherence times. 10 ms is the default; 40 ms is a slower atmosphere where a single fade
# spans more than one frame at 30 fps, which is the case that actually costs lock.
TAUS = (0.010, 0.040)


def main(cases=CASES, taus=TAUS, duration_s=20.0, write=True):
    print(__doc__.strip().split("\n\n")[0])
    print()
    print("Reference: the same scenario with scintillation off, from the annexure grid.")
    ref = fs.Scenario("clear, no scintillation", motion="circular", noise_sigma=6.0,
                      duration_s=duration_s)
    r0 = fs.run(ref)
    met0, _ = fs.verdict(r0)
    print(f"  {'clear, no scintillation':<34}err {r0['err_mean_px']:7.3f}px  "
          f"loss {r0['loss_pct']:5.2f}%  acq {r0['acq_s']}  [{met0}/5]")
    print()

    print(f"  {'scenario':<34}{'tau':>6}{'err mean':>11}{'err p95':>10}{'loss':>8}"
          f"{'reacq':>8}{'met':>6}")
    print("  " + "-" * 83)
    print("  loss and reacq above are strict, all frames; met scores loss on visible frames "
          "and re-acquisition from reappearance instead (CodeRabbit on #75)")

    rows = []
    for name, rytov, origin in cases:
        for tau in taus:
            sc = fs.Scenario(name, motion="circular", noise_sigma=6.0,
                             scint_rytov=rytov, scint_tau_s=tau, duration_s=duration_s)
            r = fs.run(sc)
            met, _ = fs.verdict(r)
            rows.append({"scenario": name, "rytov": rytov, "tau_s": tau,
                         "conditions": origin, "targets_met": met,
                         "err_mean_px": r["err_mean_px"], "err_p95_px": r["err_p95_px"],
                         "loss_pct": r["loss_pct"], "acq_s": r["acq_s"],
                         "reacq_s": r["reacq_s"],
                         # TASK-A24: the pair verdict(), and so targets_met, now scores
                         "loss_visible_pct": r["loss_visible_pct"],
                         "reacq_from_reappearance_s": r["reacq_from_reappearance_s"],
                         "fps": r["fps"]})
            reacq = "n/a" if r["reacq_s"] is None else f"{r['reacq_s']:.2f}"
            print(f"  {name:<34}{tau * 1000:>4.0f}ms{r['err_mean_px']:>11.3f}"
                  f"{r['err_p95_px']:>10.3f}{r['loss_pct']:>7.2f}%{reacq:>8}{met:>5}/5",
                  flush=True)

    out = {
        "note": ("Additional to the annexure's eleven, not a replacement. Rytov variances "
                 "from atmosphere_scales.py at 1550 nm, 100 mm aperture. Irradiance is "
                 "log-normal with mean preserved; log-amplitude evolves as an "
                 "Ornstein-Uhlenbeck process so fades have duration rather than being white."),
        "reference_no_scintillation": {
            "err_mean_px": r0["err_mean_px"], "loss_pct": r0["loss_pct"],
            "targets_met": met0,
            "loss_visible_pct": r0["loss_visible_pct"],     # TASK-A24
        },
        "rows": rows,
    }
    if not write:
        return out
    with open("scintillation_results.json", "w") as f:
        json.dump(out, f, indent=1)
    print("\nwrote scintillation_results.json")
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--quick", action="store_true",
                    help="smoke test on the smallest input; writes nothing")
    # --quick: one case, one coherence time, 2 s. Proves the script runs and writes nothing;
    # the numbers mean nothing.
    if ap.parse_args().quick:
        main(CASES[:1], TAUS[:1], duration_s=2.0, write=False)
    else:
        main()
