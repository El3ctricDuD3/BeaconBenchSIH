# TASK-B5: display performance, with remaining acceptance work

Measured 2026-09-21 on the same HP OMEN 16-wd0xxx, Intel Core i5-13420H,
16 GB RAM, Windows 11 x64. Python 3.12.14, NumPy 2.3.5, Pillow 12.3.0,
Tk 8.6; executable built with PyInstaller 6.22.3.

**Status: complete, 2026-09-24.** The last row, the loaded-machine measurement, was taken
by lane A on a different machine and is **not a two-party video call**: Google Meet ran in
Chrome with the camera on and one participant in the meeting. See the last section, which
states the machine, the build and the load exactly.
Updated on 2026-09-22 to team main `926ba68e73e15b7efd6b0c8edc996ec79ffe5094`,
which includes A5 (PR #17) and C8 (PR #15). The earlier Part 1 measurements below
remain labelled as such; the decoder-enabled build is measured separately below.

## What changed and why

The first profile was committed before optimization. Array-to-Pillow conversion was
0.049 ms/frame; creating/transferring a new Tk image and updating its overlays cost
7.220 ms/frame. The optimization retains one PhotoImage and pastes fresh pixels into it.
All overlays remain. Processing and display now have independent Tk schedules, with
one latest-frame slot, no display backlog, and an explicit final-frame flush.
Every simulation frame, detection, tracking and control step still executes.
Both schedules stop on pause/reset/close. No worker accesses Tk and no threads were added.

Processing follows absolute deadlines, avoiding the accumulation of per-frame timer
lateness. A slow machine extends wall time rather than skipping processing frames.
The display can skip intermediate images; the GUI guide now documents this.

The annexure's 20 FPS processing speed and 20 Hz simulated-camera update interval
are **not Tk repaint requirements**. The old evidence's wording calling display rates
an ISRO target failure is corrected without altering any historical measurement.

## Before/after profile

Three matched 600-frame baseline pairs ran while the full headless verifier was active.
Order alternated before/after, after/before, before/after. These are medians of each
run's mean stage time, in milliseconds per stage invocation:

| Stage | Before | After |
|---|---:|---:|
| Simulation/source generation | 8.553 | 7.718 |
| Detection and tracking | 21.246 | 19.844 |
| Controller and ego compensation | 0.013 | 0.012 |
| Array-to-Pillow conversion | 0.047 | 0.046 |
| Tk image transfer and all overlays | 7.780 | 3.157 |
| Tk statistics and progress | 0.499 | 0.440 |

The code change targets Tk image allocation/transfer, not simulation or tracking.
Differences in unchanged stages reflect scheduling/background-load variation.
Tk rows measure synchronous image submission and widget calls, not physical monitor
scanout. Timer waits, OS paint work and remaining orchestration are included in the
wall-clock FPS, not misleadingly attributed to image conversion.

Raw profiles retain call counts, totals, means and p95 values:
[before 1](evidence/b5/before-1.json), [before 2](evidence/b5/before-2.json),
[before 3](evidence/b5/before-3.json), [after 1](evidence/b5/after-1.json),
[after 2](evidence/b5/after-2.json), [after 3](evidence/b5/after-3.json).
The first independent profile is [before-idle.json](evidence/b5/before-idle.json);
the first optimized run is [after-idle.json](evidence/b5/after-idle.json).

## Display rates and honest limits

| Requested context | Historical B4 FPS | Fresh B5 FPS | Status/context |
|---|---:|---:|---|
| Source baseline with full headless verification | 18.38 | **29.65 median** (28.89–29.68) | Three complete runs; before-change median in the same experiment was 22.70 |
| Source recording overlapping verification | 20.52 | **30.01** | Final build source, 600 processed/displayed; actual capture sequence, concurrent verifier workload |
| EXE baseline, hidden-start clean venv | 12.90 | **26.48** | Final decoder-enabled build, 600 processed; Part 1 build measured 28.46; old desktop-approval delay was not reproduced |
| EXE salt-and-pepper kept foreground | 21.17 | **29.99** | Final EXE, 600 processed/displayed; verifier stopped, foreground observed throughout sampled run |
| Foreground with browser and a real video call | Not measured | **29.96** (processing 74.58) | Measured 2026-09-24 on a different machine (i7-1360P), and not a two-party call: Google Meet in Chrome, camera on, one participant. Same-machine control without it: 30.02 (processing 77.93). See the last section |

The fresh baseline with no added headless workload measured **29.20 FPS**, against
24.87 before optimization. Background desktop applications were not shut down.
Historical rows are context, not controlled same-day before/after comparisons.
The earlier interrupted capture attempt (29.04 FPS) is retained in
[after-capture-interrupted.json](evidence/b5/after-capture-interrupted.json), not omitted
or relabelled as a completed recording test.

The final [recording](evidence/b5/final-recording.gif) contains 11 actual window captures
over 31.070 s, including the completed hold. Capture spacing is recorded in
[timestamps](evidence/b5/recording-timestamps.json): an initial tool-orchestration gap,
then approximately 2-second intervals. This reproduces the earlier screenshot-to-GIF
recording method, not a 30 FPS screen-recorder workload. The verifier was started as
background load and stopped after capture; the separate full verification below passed.
All inspected captures show BeaconBench unobscured. Raw timing:
[source recording](evidence/b5/final-source-recorded.json),
[foreground EXE](evidence/b5/final-exe-salt.json),
[EXE screenshot](evidence/b5/final-exe-salt.png). Their processing rates were respectively
**57.25** and **60.45 FPS**. Background desktop apps were not shut down; these are
observed contexts, not claims of a laboratory-idle machine.

Matched processing FPS (the existing detection/tracking timer):

| Pair | Before | After |
|---|---:|---:|
| 1 | 47.08 | 51.04 |
| 2 | 45.33 | 50.40 |
| 3 | 51.36 | 47.85 |
| Median | **47.08** | **50.40** |

Median processing throughput **did not fall** in this experiment (+7.1%); the third
pair and the first idle comparison did fall, so this is not a claim of universal
speedup or statistical proof. The GUI does not speed up the detection algorithm.
Every run processed all 600 frames; display skips affect neither results nor logs.
The full headless suite independently measured **44.6–56.6 processing FPS**.

## Validation and commands

```powershell
python -m unittest gui.test_session -q
python -m unittest gui.test_gui -v
python verify.py --lane b
python gui/main.py --profile --diagnostics gui/out/b5-after-idle.json --outdir gui/out/b5-after-idle --exit-on-complete
git worktree add --detach packaging/out/b5-reference 37299ec22be2c27f9e8d5d884aab0e36bba94edd
python -m gui.benchmark --reference packaging/out/b5-reference --label concurrent-full-verification --repeats 3
```

The matched harness ran concurrently with the verifier above. Nine session integration
tests and seven real Tk tests passed. New tests suppress repaint callbacks while
processing continues, verify the latest image/overlay snapshot and final frame, check
PhotoImage reuse, and exercise cancellation of both timers on pause/reset/completion.
The session suite matches all 11 presets' non-timing results against core.

Full verifier output: [verification.txt](evidence/b5/verification.txt). The 12 reported
scenarios reproduced their committed values exactly in 227.6 seconds:

```text
========================================================================
RESULT: PASS  (all 13 checks)

Safe to open the pull request. Paste this output into the description.
```

The historical full-screen result remains **30% within 2 s over 500 spawns**,
and the compound failure boundary then remained **420.07 px / 92.0% saturation**
(before TASK-A11; 449.33 px / 90.2% from 2026-09-23, and 53.25 px / 66.1% since TASK-A12 on 2026-09-25).
No core, reporting, baseline, task-board or shared-manual files were edited.

## Rebuilt standalone

```powershell
packaging/.venv/Scripts/python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name BeaconBench --paths . --distpath packaging/dist --workpath packaging/build --specpath packaging/build gui/main.py
./packaging/smoke.ps1 -Python <Python-3.12.14-executable>
```

- Before: **30,749,162 bytes**. After: **30,751,755 bytes** (30.752 MB), +2,593 bytes.
- SHA-256: `40ED98E1C23D1C59325ABB4CAC744254871E501CC23FA7541B5828087AAB9129`.
- Launch to first Tk-ready callback: **2.154 s**, including extraction, sampled every
  25 ms; not a human-double-click-to-visible-window stopwatch measurement.
- The clean venv contained PyInstaller/build dependencies and no NumPy or Pillow.
  The child had restricted PATH and cleared Python environment variables.
  This is the B4 **clean-venv fallback on a host with Python**, not a Python-free VM.
- Exit code 0; all **600 processed** frames, 598 displayed; baseline mean **0.12 px**;
  both reports written. The smoke assertion now counts processed frames.
- [Timing/profile](evidence/b5/after-exe-clean.json),
  [startup](evidence/b5/after-exe-startup.json),
  [baseline log](evidence/b5/after-exe-log.json).

That was the Part 1 build. The decoder-enabled Part 2 build follows.

## MP4 input and bundled decoder — 2026-09-22

The GUI opens `.mp4` through a standard Windows picker and uses A5's
`VideoFrameSource(scale="native")`. Its own FPS drives the tracker and source clock.
The preview is letterboxed to 640×480; detector input and CSV coordinates retain
native pixels. All simulator controls are disabled for video. Error is unavailable,
the no-ground-truth explanation is visible, and SNR has a large always-visible tile
alongside display FPS. Centroid and lock are shown without claiming accurate lock.

At completion the GUI writes `video_centroids.csv` with C8's `write_frame_log` and
enables **Save centroid CSV…**. The export has every processed frame and omits truth
and error columns. Video is not passed through the simulator's target verdict/report,
which would misleadingly assign error targets a failure when truth is unavailable.

Reproduction:

```powershell
python -m gui.make_test_video
python -m unittest gui.test_session gui.test_gui gui.test_video -v
./packaging/build.ps1
./packaging/smoke.ps1 -Video gui/out/b5-demo.mp4
./packaging/smoke.ps1
```

The fixture is generated from the project's renderer (seed 7, 600 frames at 30 FPS,
640×480, x264 CRF 18), with no external dataset or truth sidecar. The encoded file is
gitignored; `gui/make_test_video.py` regenerates it. Tests also decode 1280×720 at
25 FPS with a centroid beyond x=640, preserve 30000/1001 timing, compare the video
session to core's runner, verify letterboxing, reset/reopen and release the decoder.

PyAV **18.1.0** is pinned. Build output confirmed `hook-av.py` and the `av.libs` DLL
search directory using hooks-contrib **2026.7**. No direct `av` import was added outside
core's existing lazy function.

- Executable: **58,155,487 bytes** (58.16 MB), versus Part 1 **30,751,755 bytes**:
  **+27,403,732 bytes**. This is the compressed one-file size, not installed library size.
- SHA-256: `07CB3C7233A132A04183C828F555D00694903EC9FC443C89D940326F2BF66A27`.
- Clean-video launch to Tk-ready: **4.636 s**, including one-file extraction.
- Clean-video display: **24.01 FPS**; detection/tracking: **36.30 FPS**;
  **600 processed / 600 displayed**, complete, no error, truth-free CSV saved.
- The final build's clean simulator run: **26.48 display FPS / 44.21 processing FPS**,
  **600 processed / 598 displayed**, and the same **0.12 px** baseline error.

The clean venv contains only PyInstaller/build dependencies: **no av, NumPy or Pillow**.
The executable runs from a separate working directory with Python import variables
cleared and PATH restricted to that venv and Windows System32. The smoke script asserts
**ffmpeg is absent from this PATH** before launching. No external ffmpeg was available
to the tested executable; its bundled FFmpeg shared libraries decoded the video.
The host still has development Python installed: this is explicitly the permitted
clean-venv fallback, not a clean Windows VM or a claim that the whole laptop lacks Python.

Raw evidence: [video timing](evidence/b5/video-exe-clean.json),
[startup](evidence/b5/video-exe-startup.json),
[environment](evidence/b5/video-clean-environment.txt),
[all 600 CSV rows](evidence/b5/video-centroids.csv),
[final simulator smoke](evidence/b5/final-exe-clean.json).

The same MP4 was opened through the actual Windows picker in the source GUI:
[tracking screenshot](evidence/b5/video-gui.png),
[source timing](evidence/b5/video-source.json) (**28.19 display / 56.86 processing FPS**).
The screenshot shows the active track, SNR, centroid, disabled pointing and unavailable
error. This source run overlapped other validation work; the clean EXE measurement above
is a different context and is not presented as a matched performance comparison.

Final [GUI/video test output](evidence/b5/video-tests.txt): **20 tests passed**.
Final [repository verification](evidence/b5/video-verification.txt): **all 13 checks pass**,
**no measured value moved**, with **43.8–55.6 processing FPS**. The final simulator
adapter still matches core on every preset; the native-video adapter matches core's
frame count, acquisition, reacquisition, loss and open-loop saturation results.

![MP4 tracking with truth-free statistics](evidence/b5/video-gui.png)

## Handoff

Before publishing, integrated main `c959dbeaa360603e12cd68eb37a86b6edab2e488`
(including A6 and C9 Part 1) without changing any upstream files. All 20 GUI/video
tests passed again: [current-main tests](evidence/b5/current-main-tests.txt).
The full [current-main verification](evidence/b5/current-main-verification.txt) passed
all 13 checks, with no measured value moved (37.4–58.6 processing FPS).
The timed profiles, screenshots and executable hash above are the recorded build
on `926ba68`; they are retained as measurements of that build, not relabelled as
measurements of the newer upstream code.

A separate current-main EXE was also rebuilt and smoke-tested without overwriting
the earlier measured binary: `packaging/dist/current-main/BeaconBench.exe`,
**58,156,460 bytes**, SHA-256
`4E07EA144C725DC370D9BD37572067C1FC641E4478C895DDF79410B7D67B03A1`.
Both clean-environment tests passed again with no external ffmpeg or installed av,
NumPy or Pillow. Both processed 600 frames and displayed 598:

- [Video](evidence/b5/current-main-video-clean.json): **28.90 display / 44.63 processing FPS**.
- [Simulator](evidence/b5/current-main-simulator-clean.json): **27.91 / 45.18 FPS**,
  baseline error still **0.12 px**.
- [Video startup timing](evidence/b5/current-main-video-startup.json) is retained separately.

Commands for this separate build and the two smoke runs:

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed --name BeaconBench --paths . --distpath packaging/dist/current-main --workpath packaging/build/current-main --specpath packaging/build/current-main gui/main.py
./packaging/smoke.ps1 -Executable packaging/dist/current-main/BeaconBench.exe -Video gui/out/b5-demo.mp4
./packaging/smoke.ps1 -Executable packaging/dist/current-main/BeaconBench.exe
```

Keep the PR draft until the browser-plus-real-call row is collected. The user agreed
to start a real call when the rebuilt app was ready and has been notified; no confirmed
live-call run has yet occurred. A browser video or synthetic workload is not substituted.
Lane C's shared manual should incorporate the display-skipping and FPS clarification
when TASK-C9 integrates the new GUI behavior.

## September 23 CSV audit correction

Integrated main `c625f79243cbe31c3b6e5ffceeb4eb4ec6de95fb` (A8 and A11 included).
The fixed build is local commit `123e08ef979b9a45c9e14a9b0aa6da387c84b0e6`.
Only CSV serialization changed: centroid/track components become Python floats and
unlocked rows have empty track coordinates, matching the command-line schema.
Detection and tracking computations are unchanged.

The strengthened real-MP4 regression was run **before** the fix. It failed with two
`ValueError` results parsing `np.float64(...)` track cells and an assertion because an
unlocked frame's track was not empty. After the fix it passed. The complete
[GUI/video suite](evidence/b5/csv-fix-tests.txt) passed all 20 tests.
The packaged smoke test now parses every nonempty CSV cell and checks empty track
coordinates on every unlocked row too.

The [600-row CSV](evidence/b5/video-centroids.csv) was regenerated by the fixed
executable. It replaces the malformed evidence CSV; the historical timings above
remain measurements of their original builds.

`packaging/dist/b5-csv-fixed/BeaconBench.exe`: **58,177,982 bytes**; SHA-256
`2543B112CD28EE5EFF6319875B9CB6D599B754EA981FD100ABC90B0DDD82D014`.
Both clean-environment smoke tests passed (host still has development Python;
test environment lacks NumPy, Pillow and PyAV; ffmpeg absent from test PATH).
These are validation runs while repository verification was running, **not** the
pending foreground browser + real-call measurement:

| Fixed executable validation run | Display FPS | Processing FPS | Processed / displayed |
|---|---:|---:|---:|
| MP4, 640 x 480 | 30.02 | 61.11 | 600 / 600 |
| Baseline simulator | 30.00 | 57.13 | 600 / 600 |

Raw evidence: [video](evidence/b5/csv-fixed-video-clean.json),
[simulator](evidence/b5/csv-fixed-simulator-clean.json),
[launch-to-Tk-ready 4.459 s](evidence/b5/csv-fixed-video-startup.json).
The simulator still writes `performance_log.json` with baseline error **0.12 px**.

```powershell
python -m unittest gui.test_video.VideoTests.test_native_rate_geometry_truth_free_export_and_core_parity -v
python -m unittest gui.test_session gui.test_gui gui.test_video -v
python -m PyInstaller --noconfirm --clean --onefile --windowed --name BeaconBench --paths . --distpath packaging/dist/b5-csv-fixed --workpath packaging/build/b5-csv-fixed --specpath packaging/build/b5-csv-fixed gui/main.py
./packaging/smoke.ps1 -Executable packaging/dist/b5-csv-fixed/BeaconBench.exe -Video gui/out/b5-demo.mp4
./packaging/smoke.ps1 -Executable packaging/dist/b5-csv-fixed/BeaconBench.exe
python verify.py --lane b
```

The rebuilt app is ready for the foreground browser + real-call measurement.
That row remains pending until the user confirms the call is running (or says a
real call cannot be arranged). B5 is not marked ready, and B6's chain has not
started. Its next step is the real executable screenshots and recording, followed
by scenario controls, the detector factory, and the available platform-motion work.
Video-lock/search integration and the final 2000 x 2000 rebuild still depend on
unfinished lane A tasks; see the current board before each B6 step.

## September 24 loaded-machine measurement, taken by lane A

Shivam is away until 27 September, so lane A took the last measurement and finishes #16.

**Machine: not the one above.** Nilay's laptop: 13th Gen Intel Core i7-1360P, model
750QFG, 16 logical processors, Windows 11. Every earlier row in this file was measured on
the HP OMEN (i5-13420H), so these rows compare with each other, not with those.

**Build.** Rebuilt on that laptop from this branch with main `ddee418` merged in
(`d2a789a`), using `packaging/requirements-build.txt` in `packaging/.venv`: Python
**3.13.5** (the builds above used 3.12.14), PyInstaller 6.22.3, hooks-contrib 2026.7, PyAV
18.1.0, NumPy 2.3.5, Pillow 12.3.0. The build step is `build.ps1`'s PyInstaller command,
run directly, because `build.ps1` under Windows PowerShell 5.1 stopped on pip's stderr
notice once its output was redirected. **57,555,362 bytes**, SHA-256
`39E50B3430AEFC6A58E841F93F9400724C8BEEA1FDB76FD466AFF46AA6526D40`.
Both clean-environment smoke tests pass on it (`smoke.ps1 -Executable`): simulator 600
processed / 600 displayed, 30.02 display / 75.20 processing FPS, launch to Tk-ready
3.474 s; MP4 600 / 600, 30.01 / 68.29 FPS, all 600 CSV rows parse, ffmpeg absent from the
test PATH, 2.951 s. The host still has development Python: the clean-venv fallback, as above.
`python verify.py --lane b` on the merged tree: **RESULT: PASS (all 14 checks)**, no
measured value moved.

**The load, stated exactly. A two-party video call was not measured.** The loaded run had
Google Meet running in Chrome with the camera on and **one participant in the meeting**
(no remote party), with BeaconBench in front. It is not claimed equivalent to a call with
someone on the other end. The load it added was small: over the run's window, Chrome used
**0.9%** of the machine's CPU.

Three runs of the same executable and command on the same machine, within 5 minutes; each
time the window was brought to the front by hand and Start clicked:

| Run | Load | Display FPS | Processing FPS | Processed / displayed | BeaconBench in front | Total CPU, mean (range) |
|---|---|---:|---:|---|---|---|
| 1 | none added: browser idle, no call | 30.02 | 77.93 | 600 / 600 | 18 of 20 samples | 12.6% (7.0 to 24.2) |
| 2 | none added. Meant as the loaded run, but no call was running, so it is a second control | 30.02 | 78.07 | 600 / 600 | 19 of 20 | 10.4% (6.8 to 12.9) |
| 3 | Google Meet in Chrome, camera on, one participant | **29.96** | **74.58** | 600 / 599 | 19 of 20 | 13.1% (9.4 to 20.0) |

Run 3's processing rate is **4.3 to 4.5% below** the two controls (74.58 against 77.93 and 78.07),
whose own spread is 0.2%; it is one run per condition, so that is a measured difference,
not an estimate of its size. Display stays at the display schedule's 30 FPS and dropped 1
frame of 600. The scored Processing Speed target is 20 FPS; the slowest run is 3.7 times it.
In each run the samples without BeaconBench in front are the last 1 or 2. The harness that
recorded these runs ended each run's window when its 1 s sampling loop noticed the exit, up to
about 2 s after the real end, so those samples fall after BeaconBench had closed; for the same
reason BeaconBench is missing from each run's per-process list, and the CPU figures cover a
window about that much later than the run. Review found this and three smaller defects; the
committed harness is the corrected version and its header says what differed. The FPS
figures come from the application's own diag files, which all show phase complete, 600
frames processed and no error, and are unaffected.

Command: `BeaconBench.exe --scenario 0 --profile --exit-on-complete --no-autostart
--diagnostics diag.json --outdir logs`. A harness launched it and, once a second, sampled
total CPU, the process owning the foreground window and every process's CPU time; only
samples inside the run are summarised, and the sampler itself costs some CPU. Harness:
[loaded-harness.ps1](evidence/b5/loaded-harness.ps1). Raw evidence, a `diag` (the app's own
timing and profile) and a `monitor` (the load) per run:
[run 1 diag](evidence/b5/loaded-run1-control-diag.json),
[run 1 monitor](evidence/b5/loaded-run1-control-monitor.json),
[run 2 diag](evidence/b5/loaded-run2-second-control-diag.json),
[run 2 monitor](evidence/b5/loaded-run2-second-control-monitor.json),
[run 3 diag](evidence/b5/loaded-run3-meet-alone-diag.json),
[run 3 monitor](evidence/b5/loaded-run3-meet-alone-monitor.json); smoke tests
[simulator](evidence/b5/loaded-build-simulator-clean.json) and
[video](evidence/b5/loaded-build-video-clean.json); [verification](evidence/b5/loaded-verification.txt).

The executable itself is not committed (`dist/` is ignored), as before.

**After review (CodeRabbit on #16), same day.** Two GUI defects fixed test-first: the SOURCE
TIME tile and the pause message showed the next frame's time, not the displayed frame's
(0.48 s against 0.44 s at the end of the 12-frame, 25 FPS test video; 0.04 s against 0.00 s
when paused after one frame). Two assertions in `gui/test_video.py` failed on the old code and
pass now; all 20 GUI tests pass. The executable measured above was built before that fix; it
changes the text of one tile and one status line, not the processing or display schedule, so
the executable was not rebuilt for it. `gui/README.md` no longer says the GUI has no MP4
decoder, and its worst-case reference was then the current 449.33 px and 90.2% (53.25 px and 66.1% since TASK-A12, 2026-09-25).
