# Plan of action: the sources of its outside figures

The plan of action in docs/submission/SUBMISSION-TEXT.md (the description's "Plan of action" section and the abstract) quotes these
figures from outside this repository. Each was read on the page named, on Tue 29 September 2026 (IST), by lane A's plan research, by
Codex's read-only check (JOB 13, lane C) or by both. A figure without a primary page was dropped: the mounted 850 nm LED at US $434.72,
a second pan-tilt head at US $975.00 (its 6 deg/s minimum speed is above ISRO's 5 deg/s default) and a flown terminal's 2 and 0.5 deg/s.

| Figure | Value | Page | Quoted on the page |
|---|---|---|---|
| Machine-vision camera, BFS-U3-16S2M-CS monochrome | US $556.50 | https://www.edmundoptics.com/p/bfs-u3-16s2m-cs-usb3-blackflyreg-s-monochrome-camera/40163/ | "$556.50 each", Qty 1+ |
| Motorised pan-tilt head, Cinetics Lynx pan and tilt kit | US $949.99 | https://cinetics.com/lynx-pan-tilt-kit/ | "Now: $949.99" |
| The same head's speed | 20 deg/s | https://cinetics.com/lynx-pan-tilt-kit/ | 20 deg/s, re-read by lane A |
| Coarse stage alone, a small-satellite terminal (LaserCube) | 50 microradians rms | https://research.unipd.it/handle/11577/3461118 (DOI 10.2514/1.J062325) | "alone can provide 50 [micro]rad rms pointing accuracy" |
| SAC Ahmedabad's free-space quantum link | 300 m | https://www.isro.gov.in/Quantum%20Key%20Distribution%20(QKD).html | "over a distance of 300 m" |
| The same demonstration's date | 2021 | https://www.isro.gov.in/Archives.html | "Mar 22,2021" |
| Reported only: an agreement covering pointing, acquisition and tracking | 2023 | https://science.newsbharati.com/Encyc/2023/10/12/ISRO-looking-to-use-optical-communications-on-future-satellites.html | secondary report, dated 12 October 2023 |

Derived in this repository, not measured: the farthest possible start at ISRO's defaults is 8.63 deg from the centre,
sqrt(2) x (2000 / 2 - 24) px x (4 deg / 640 px) = 8.6267 deg (`W, H` and `DEG_PER_PX`, `core/fsoc_spike.py:41` to `:43`; `WORLD_PX`, `:109`; `SPAWN_MARGIN_PX`, `:116`), and slewing
there at 5 deg/s takes 1.73 s (8.6267 / 5 = 1.7253 s) by geometry alone; it is not a measured acquisition time.
