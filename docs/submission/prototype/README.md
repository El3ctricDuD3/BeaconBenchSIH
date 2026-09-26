# Prototype screenshots: the packaged executable, running

TASK-C10 step 4b, which is TASK-B6 part 1 moved to lane C while Shivam is away. All three
images are **real screen captures of `BeaconBench.exe`**, the one-file executable, not of a
source run. Nothing in them is drawn, generated or composited.

## The build

| | |
|---|---|
| commit | `082c224814a73054d36f8e6a6e7fc2aded37b86e`, main on 2026-09-24, with TASK-B5 (#16), A9 (#38) and A10's speed half (#39) merged |
| command | `packaging/build.ps1`'s own PyInstaller line, run directly in `packaging/.venv` after `pip install -r packaging/requirements-build.txt` (NumPy 2.3.5, Pillow 12.3.0, PyAV 18.1.0, PyInstaller 6.22.3) |
| interpreter | Python 3.14.6. `packaging/README.md`'s historical build used 3.12.14 |
| result | `BeaconBench.exe`, 59,040,808 bytes, SHA-256 `514a872820aa213769ac40d79f35a50d7a1958cf4a53b8c78963d2dd75d81365` |
| smoke test | `./packaging/smoke.ps1 -Python python`: PASS, 600 frames, both performance logs written. With `-Video`: PASS, all 600 frames decoded and exported without an external ffmpeg. Both in `smoke.ps1`'s clean virtual environment, on a host that still has Python installed |
| machine | Intel Core Ultra 7 155H laptop, Windows 11, 1920 x 1080 display at 100% scaling |

**s2 was re-captured on Fri 25 September** from a build of
`2f51696ed07feceab5e3e0452f881380c0323e90`, main with TASK-A12 (#52), whose detector change
moved this scenario from 8.22 px to 0.14 px. Same PyInstaller line, packages and machine;
`BeaconBench.exe` 59,054,413 bytes, SHA-256
`51a82d82183e62076111045619c6dba06e171767e4240374eb8f623b611a7a01`;
`./packaging/smoke.ps1 -Python python -Executable <it>`: PASS, 600 frames, both performance logs
written. s1 and s3 are from the `082c224` build above and were not re-captured; neither is in
the deck.

## The images

Each was taken from a burst captured every 0.5 s through a whole run, and chosen from it.
The executable ran from a scratch folder with relative paths, so no user path appears on
screen.

| file | run | what the evaluator is meant to see |
|---|---|---|
| `s1-video-tracking.png` | `BeaconBench.exe --video simulated-beacon-640x480.mp4 --outdir centroid-log`, 14.87 s into the video | the video path: `VIDEO / 640 x 480 px`, LOCKED, the detection box on the beacon, detection SNR 99.3, current and maximum error **Unavailable** and mean error **N/A** because a recording has no ground truth, camera pan and tilt **Disabled (video)**, and every parameter field greyed out |
| `s2-scenario-live.png` | `BeaconBench.exe --scenario 5 --outdir scenario-log` on the `2f51696` build: salt and pepper 10%, the annexure maximum, 19.80 s into the 20 s run | the overlay holding the beacon through visibly heavy impulse noise, with the live statistics panel, the camera still steering, and the Detector control (#48) on its default, classical. The mean error tile is the running mean, 0.14 px at that moment. The completed run logged **0.14 px, 4.33% loss, 0.80 s re-acquisition, 2.84 px maximum, 5 of 5 targets**, identical to that row of `baseline/scenario_baseline.json` since TASK-A12. The `082c224` capture showed 8.38 px and logged 8.22 px, 0.83% loss |
| `s3-csv-export.png` | the end of the s1 run: `centroid-log/video_centroids.csv`, which the application exports when a video completes, opened in Excel beside the window | the per-frame centroid log: header row `frame, time_s, locked, snr, centroid_x_px, centroid_y_px, track_x_px, track_y_px`, one row per frame (600), **no truth or error column**, and no track coordinates on the two frames before lock. The window shows the run complete and where the log was saved |

The video is our own render, not an ISRO file: `python -m gui.make_test_video --out
simulated-beacon-640x480.mp4`, the repository's B5 fixture generator (a seeded core scene,
600 frames at 30 FPS, H.264 at crf 18), SHA-256 `7a8b221e07cbe82d89370fcd1a4fa5bedc290b323aa0aac1f8c702b723b0aaeb`.
It is not committed; `.gitignore` keeps every `.mp4` out.

## How they were captured

`PIL.ImageGrab` of the window's own rectangle at native resolution, with the window placed at
the top of the primary screen and kept above every other window for the burst, then cropped by
the 1 px frame Windows 11 draws translucent over whatever is behind it. For s3, Excel ran
full screen so that only its grid shows, because its title bar carries the Windows account's
name; its columns were auto-fitted for display and nothing was saved. The script is outside the
repository, in `beaconbench-deck-tools/capture_prototype.py`, because it drives Excel through
pywin32, which the runtime allowlist in `verify.py` rejects in repository code.

## Two things on screen that are the window's, not the run's

- The legend's **+ Simulated truth** entry is fixed. On a video no truth marker is drawn, as
  s1 shows; only the entry remains.
- The field labelled **Platform vibration** is the annexure's platform rate, px/frame, along a
  linear path since TASK-A11. The label predates that change (user manual, section 5.2).

Both are TASK-B6's to change when Shivam is back. The display FPS tiles are this laptop's.
