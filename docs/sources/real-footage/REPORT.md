# Real footage through BeaconBench's video path, Tue 29 Sept 2026 (22:40 IST)

**About this record:** Nilay's phone clips of a small light through the unchanged video path on main 6415fbe (29 Sept). The "within 12 px" and "beyond 10 px" reference was judged by the per-frame distance from the tracker position to the independent centroid of the light's brightest blob (the centroid of the pixels at or above half the frame maximum inside an 81 x 81 px window around the brightest pixel, each weighted by its excess over that half-maximum; analyze2.py). The demo video's insert is clip3 6.0 to 21.0 s.
*Note: The original video clips were at `real-footage/clips` (not committed here), so the analysis scripts retain their hard-coded absolute paths to `C:\Users\toshn\sih-2026\real-footage`.*

Clips: Nilay's phone originals IMG_4559 to IMG_4562 (clip1 to clip4.mov), 1920 x 1080, 30.00 fps, H.264, 36 to 38 s, a small light at night with a hand cover near 15 to 20 s. Main 6415fbe, unchanged video path, no truth file (judged by eye on 6 overlay frames per clip plus per-frame distance from the light's brightest point). Analysis: analyze.py and analyze2.py, compare2.py, overlays2.py; lane A saved this report from the agent's final message.

| Clip | Frames | Lock share | First lock | Hand cover | Mark within 12 px of the light (locked visible frames) | Verdict |
|---|---|---|---|---|---|---|
| clip1 | 1072 | 99.81% | 0.067 s | dimmed (peak 50 of 255), 20.57 to 23.50 s; lock never lost | 939 of 982 (95.6%); 5 frames over 25 px (max 46 px), all on fast moves (median 449 px/s) | HOLDS |
| clip2 | 1132 | 99.82% | 0.067 s | dimmed (peak 13), 20.47 to 22.97 s; lock never lost | 1048 of 1051 (99.7%); max 14 px | HOLDS |
| clip3 | 1141 | 99.82% | 0.067 s | near black (peak 2), 17.90 to 19.67 s; followed the glow, lock never lost | 1084 of 1085 (99.9%); max 14 px | HOLDS |
| clip4 | 1107 | 99.55% | 0.067 s | fully black (max pixel 1), 15.73 to 18.43 s | Recorded: 470 of 1025 (45.9%); compare2.json records 1023 locked-visible frames. Denominator reconciliation pending. | FAILS |

Processing speed: 98.9, 94.7, 89.5 and 93.3 FPS wall clock including decode (target 20).

**Why clip4 fails (a real limit, found on real footage):** on a fully black frame the detector's noise estimate collapses (noise floor 1.5e-6), so a single level-1 pixel passes as a beacon (SNR 2.0e6). The unlocked search picked the top-left corner (2, 2), locked there at 16.27 s and stayed for 619 frames (20.6 s) while the real light was 626 to 1699 px away and bright again from 18.47 s; it never re-acquired. lock_suspect flagged only 5 frames (16.00 to 16.13 s). The simulated scenes always carry noise, which is why this never appeared in testing. Location: Detector.detect in core/fsoc_spike.py. Nothing was changed.

**Insert for the demo video:** clip3, 6.0 to 21.0 s: 0 of 396 locked visible frames beyond 10 px, excluding the 54 hidden frames (17.90 to 19.67 s); lock remained asserted during those frames, and 'followed the glow' is a visual observation, not a distance measurement. Caption it as holding through a dimmed light, not as re-acquisition (clips 1 to 3 never lost lock; clip4, the only true dropout, fails).

**A refilm would:** cover the light with an opaque card for exactly 1 s; lock exposure lower (every clip saturates at 255 with a bloom halo); keep moves under about 300 px/s.

Outputs: compare2.json, clipN_look.jpg, clipN_metrics.csv in this folder.
