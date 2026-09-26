# Recording notes for the demo video

**Lane C made no recording.** `SUBMISSION-CHECKLIST.md` gives the video to Nilay and the lane A
session: the shot list (A2), Nilay's recording session with Xbox Game Bar window capture (N4,
Fri 25), the silent cut (A5) and the narration (A7), all kept outside the repository in
`sih-2026/video/`. This file records what lane C verified on the executable those shots can use,
so the facts file can cite it.

| | |
|---|---|
| build | main `082c224`, `BeaconBench.exe`, 59,040,808 bytes, SHA-256 `514a8728...5d81365`; the scenario run again on main `2f51696` after TASK-A12, 59,054,413 bytes, SHA-256 `51a82d82...a7a01` (full hashes and build command in `README.md`) |
| capture tool used for the stills | `PIL.ImageGrab`, window rectangle at native resolution, every 0.5 s |
| video run | `BeaconBench.exe --video simulated-beacon-640x480.mp4 --outdir centroid-log`: 600 frames, 20 s at 30 FPS, then `video_centroids.csv` written. The file is our render, not ISRO's; `README.md` gives the command that regenerates it and its hash |
| scenario run | `BeaconBench.exe --scenario 5 --outdir scenario-log`: salt and pepper 10%, 600 frames, 20 s, forced dropout near 10 s; on the `2f51696` build completed at 0.14 px, 4.33% loss and 0.80 s re-acquisition, the baseline's values since TASK-A12, and met all 5 ISRO targets on this laptop, throughput included (8.22 px, 0.83% loss on `082c224`). An executable built before `2f51696` still shows the old numbers on this scenario, on random walk lowlight and on the worst case |
| duration on screen | each run fills 20 s once the window is up. Launch to the window ready, one-file extraction included, measured by `smoke.ps1`: 3.68 s in its video run, 9.81 s in its simulator run, which shared the CPU with a video encode |

Rules the recording keeps, from TASK-B6 part 1 and the checklist: real screen capture of the
real application only; tools may trim, caption or add a voice, and never generate footage or
anything presented as the prototype or a result; the video stays out of git; every number
on screen is in the facts file, which copies from the freeze table.
