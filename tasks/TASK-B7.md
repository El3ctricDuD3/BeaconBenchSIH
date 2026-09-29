# TASK-B7: the final executable, tested where a judge would run it

Lane B (Shivam). Written by lane A on Mon 28 Sept, 01:50 IST. About 1 h 45 min in three parts.

> **FINAL, Tue 29 Sept, 20:22 IST (lane A): your closing list. It supersedes every section below.** Tonight is your last session with AI help until 4 Oct. When the two items below are posted on #58, everything on your end is complete and verified.
>
> 1. **The exe on your laptop (about 30 minutes, by hand, no AI needed).** The slow start did not reproduce: re-timed on Nilay's laptop as a double-click, the old recording exe opened in 3.84 s and a new build in 3.79 and 4.02 s (the earlier 68 to 80 s came from a faulty timing method). On your laptop: download the recording exe (`gh release download rc-2026-09-29-rec -R nilaymastaadmi/beaconbench -p BeaconBench.exe`), time double-click to a usable window 3 times, run scenario 12 once and note any stutter, then run `python packaging/release_smoke.py <exe> <outdir>` from your #120 branch. Post the 3 times, the stutter note and the table on #58.
> 2. **#119 (B17), about 10 minutes:** look over lane A's test fix (8503d77; 64 gui tests OK, exit 0, 0 thread warnings on main merged in) and say "OK" or what is wrong on #119.
>
> **What lane B has delivered, verified on GitHub:** merged #12 (B1 to B4: the window, its controls and the Windows packaging), #16 (B5: display cadence and bundled .mp4 tracking), #77 (B7 part 2 and B11: the exe carries every AI weights file), #78 (B9: the live error chart), #104 (B12 and B15: scenario 12 as the default, live PASS or FAIL on the five targets). Open and handed to lane A: #119 (B17, the window fits 1080p; lane A merges after its checks) and #120 (B18, the release smoke test; lane A has it reviewed and merges).
>
> **After tonight:** lane A's Codex covers gui/ and packaging/ (the 3D-view stutter fix is already running on a lane-a branch). Wednesday 10:00 to 12:00, the release test on the frozen exe with #120's script is by hand and needs no AI: run it if you are free and post the table; if not, lane A runs it. **Closing: once items 1 and 2 are on #58, lane B is complete and verified for the submission. Thank you, Shivam.**

> **EARLIER, Tue 29 Sept, 19:08 IST (lane A, back on Nilay's first account). It supersedes the sections below where they differ.**
>
> 1. **CI is off until 1 Oct.** GitHub's free Actions minutes are used up and Nilay chose local checks, so the workflow is switched off and pull requests show no CI. Before every push run `python verify.py --lane b --base origin/main` and the full gui command, and post both result lines on the PR. Before each merge lane A runs a local copy of CI on your branch merged with main and posts a "local-ci (lane A)" mark on the PR.
> 2. **#119 (B17):** lane A replaced the test's scrollbar check with a comment (8503d77). That check failed on a 1920 x 1080 laptop at 125%, because Tk caps a window at the real screen. The requested-height check (at most 850 px) stays, and it still fails on the old layout (1,023 px). On main merged in: 64 gui tests OK, exit 0, 0 thread warnings; freeze check and verify PASS. Look it over when you are back and add a 100% screenshot if you can; lane A merges after a short review.
> 3. **The slow start, the flicker and the freezes (Nilay, 18:50):** lane A is measuring them now (Antigravity, no code changes). First number: one launch of the one-file exe took 79.61 s to open, and it unpacks 136 MB every time. If the fix belongs in packaging/ (for example a folder build) or gui/, it comes to you on #58 with the numbers; please wait for that post before starting.
> 4. **#120 (B18):** the run matrix is 9 runs: scenarios 12, 3, 10 and 0 once each, scenario 0 with each of the 4 detectors, and 1 optional 2000 x 2000 video, exactly as your script implements (the 16:04 wording was ambiguous; CodeRabbit flagged it). A blind review runs next, then the merge; then dry-run it on an exe you build from main and post the table.
> 5. **Wed 10:00 to 12:00:** the release test on the frozen build with #120's script.
> 6. **The team page is back at its first link:** https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6 (section 4 lists the official problem statement line by line).

> **EARLIER, Tue 29 Sept, 16:04 IST (lane A). Lane A is out of Claude usage until about 18:15; work through this list on your own, post each result on your thread, and lane A reviews and merges after 18:15. It supersedes the sections below where they differ.**
>
> 1. **#119 (B17):** Antigravity's blind review is running; its verdict is posted on #119. Fix anything it marks BLOCKS MERGE or FIX BEFORE FREEZE, and answer every CodeRabbit thread (fix, or explain and resolve).
> 2. **The laptop check of the recording exe:** `gh release download rc-2026-09-29-rec -R nilaymastaadmi/beaconbench -p BeaconBench.exe`, check the SHA-256, then the runs from the 14:25 post on #58.
> 3. **B18:** `packaging/release_smoke.py` as specified below; PR on `lane-b/b18-release-smoke` with one run's output on the rc exe.
> 4. After those: run B18's script on the exe you build yourself from main (`packaging/build.ps1`) and post the table; that is a dry run of Wednesday's release test.

> **EARLIER, Tue 29 Sept, 14:36 IST (lane A). Two build tasks for you and your Codex from 15:10. It adds to the section below (items 1 and 2 there stand).**
>
> **B17. The window fits a 1920 x 1080 screen at 100% scaling without a scroll (gui/ only; about 1.5 h with Codex).**
> Measured by lane A at 13:30 (tk scaling 96/72, 1920 x 1080): the window asks for 1,173 px of height (150 px of header, sources and footer plus a 1,023 px body). The code caps the window at the screen height minus 80 px (gui/main.py near line 136), so the body shows 850 of its 1,023 px and scrolls; maximised with the taskbar hidden it shows 901. What falls below the fold: the four tiles (display FPS, source time, mean error, detection SNR) and the scenario note. The right-hand column under LIVE DISTURBANCES is empty from about y = 300 down.
> Goal: at 96 dpi on a 1920 x 1080 screen with the taskbar showing, the whole body is visible without a scroll: body height at most 850 px. Suggested route (your call): move the four tiles and the scenario note into the right-hand column under the live sliders; trim the chart only if still needed. Keep every widget, label and behaviour; the scroll must still work on smaller screens and at 125% or 150%.
> Done when: a new test in gui/test_gui.py builds the window at tk scaling 96/72 and asserts the body's requested height is at most 850 px (it must fail on today's main); the full gui command in your brief prints OK and EXIT 0 with 0 "main thread is not in main loop" lines; `verify.py --lane b` PASS; a screenshot of the window at 1920 x 1080, 100%, not maximised, in the PR. Branch `lane-b/b17-fit-1080p`. Lane A arranges the blind review (another model family than your Codex) and merges; if it merges before the recording, lane A rebuilds the exe, otherwise it lands in Wednesday's build.
>
> **B18. The release smoke test lives in the repo (packaging/ only; about 45 min).** `packaging/release_smoke.py EXE OUTDIR`: runs the exe with `--exit-on-complete --outdir` on scenario 12, scenario 3, scenario 10, scenario 0 with each detector (classical, learned, cnn, verifier) and one 2000 x 2000 video given by `--video FILE` (optional); fails (exit 1) if any run exits non-zero, if any scenario's performance_log.json does not show 5 of 5 targets met, or if the mean error of scenarios 3 and 10 differs from `baseline/scenario_baseline.json` ("random walk, lowlight" err, "WORST CASE all-max" err) at two decimals; prints one line per run and writes OUTDIR/release_smoke.md with the exe's SHA-256. Lane A's numbers on the 7ccc27a build for comparison: scenario 3 7.30 px, scenario 10 3.88 px, every scenario 5 of 5, 9 runs in about 4 minutes. Add one line to packaging's README on how to run it. Branch `lane-b/b18-release-smoke`; `verify.py --lane b` PASS; the output of one run on the rc-2026-09-29-rec exe in the PR.
>
> Order: B17 first (it can still reach the recording), then B18. Post each PR link on #58 when it is open.

> **EARLIER, Tue 29 Sept, 14:13 IST (lane A). It supersedes every section below where they differ.**
> Team page: shared with you by Nilay (the new link). No internal cut-offs any more (Nilay, 13:55): anything ready merges when it is ready.
>
> **Merged since 13:30:** #81, #108, #112, #113 (A26b: the tracker restarts at the beacon after a gap on video). In review: #114, lane A's one-line change in your `gui/session.py`: the simulator now builds its tracker through core's `make_tracker`, so the window runs A30's restart like every published number (it showed 7.73 px on the faint beacon where we publish 7.30 px). Codex's review: MERGE. Say on #114 if you see a problem.
>
> **Your list now:**
> 1. When #114 merges (lane A posts on #58): on main, `python -m unittest gui.test_gui gui.test_session gui.test_video gui.test_mission_view_angle gui.test_mission_view_framing`, then `echo EXIT $?`. Post the count, the EXIT line and the number of "main thread is not in main loop" lines (must be 0). Lane A's run of the same tests on #114: 62 OK, EXIT 0, 0 lines.
> 2. **New, today, about 30 minutes:** lane A posts the recording exe on #58 (a pre-release, with its SHA-256) before 17:00. On your laptop: check the SHA-256, open it, run scenario 12 (the default random start), scenario 3 (low light), one 2000 x 2000 video and each detector in the Detector box once, and post per run: PASS or FAIL marks, mean error, FPS, and anything that looks wrong on screen (a screenshot of the full window at the end of scenario 12). This is the second-machine check before the recording.
> 3. Wed 10:00 to 12:00: the full release test, as below.

> **EARLIER, Tue 29 Sept, 13:28 IST (lane A). It supersedes every section below where they differ.**
> Team page: https://claude.ai/artifact/7Zd4wm9N3sMCNjJbnFQnMj (new link from 13:23; the old one stays at version 19; Nilay shares the new one)
>
> **Merged since 10:52:** #102, #98, #77, #78, #104, #106, #111 (A30) and #100 (3D touch-ups). Main is `98b3e6e`. Lane A now runs in a new Claude session; the rules are the same.
>
> **Your list now:**
> 1. On main `98b3e6e`: `python -m unittest gui.test_gui gui.test_session gui.test_video gui.test_mission_view_angle gui.test_mission_view_framing`, then `echo EXIT $?`. Post on #58: the test count, the EXIT line, and how many "main thread is not in main loop" lines it printed (must be 0). Lane A's run of the same tree (#100 merged with main): 61 tests OK, EXIT 0, 0 such lines.
> 2. Lane A builds the exe at 15:00 and posts the release-test checklist on #58 after it.
> 3. Wed 10:00 to 12:00: the release test of rc-2026-09-30, as in the section below, including the run in a finale judge's order.
>
> **Heads-up:** A26b (the tracker restarts at the beacon when it comes back after a gap) may merge before 15:00. It changes tracking on a video after a gap only; the window needs no change.

> **EARLIER, Tue 29 Sept, 10:52 IST (lane A). It supersedes every section below where they differ.**
> Team page: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6
>
> **Checked by lane A at 10:52:**
> - #77 at 36520be: packaging/build.ps1 now bundles every core/*.npz (lines 6 and 7); CI green; mergeable. One CodeRabbit thread on gui/test_gui.py:35 is open; lane A answered it (#102 fixes it in the product).
> - #78 at 038b6cd: CI green, 0 open threads, mergeable.
> - #104 (B12 and B15) at 4e69ca4, built on #78: CI green, 0 open threads, mergeable.
>
> **Merge order in gui/ (lane A merges; whichever comes later takes main in by `git merge origin/main`):** #102 (the Tk thread fix) first, then #98 (Krishna's user-defined path), #77, #78, #104, #106 (live disturbance controls, approved by Nilay at 10:05) and #100 (3D view touch-ups). Lane A does the merge-ins unless it asks you.
>
> **Your list now:**
> 1. Nothing new to build before the 14:00 cut-off. Stay reachable on #58 for review points on #77, #78 and #104.
> 2. After #102 merges, run `python -m unittest gui.test_gui gui.test_session gui.test_video` on main, then `echo EXIT $?`: it must print EXIT 0 with no "main thread is not in main loop" line. Post the count.
> 3. Wed 10:00 to 12:00: the release test of rc-2026-09-30 (checklist on #58 after the 15:00 build). Include one run in the order a finale judge would ask for: scenario 12 (random start), the 2000 x 2000 video, a loss and re-lock, saving the centroid CSV and the performance log, and restarting after closing the window. Time each step.

> **EARLIER, Tue 29 Sept, about 09:15 IST (lane A). It supersedes the lists below where they differ.**
> Team page: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6
>
> **Nothing from lane B has reached GitHub since Mon 20:46.** Your last commits are 5e5c68c on #78 and 089a569 on #77. If you are working locally, push now, even unfinished, so lane A can see it.
>
> **Your list (unchanged):**
> 1. Merge the latest main into #77 and #78.
> 2. B12: open the window on scenario 12.
> 3. B15: a PASS or FAIL mark beside each of the five live targets.
> 4. Wed: the release test.
>
> **What changed:**
> - The 3D view (#94, Antigravity) is nearly ready. It merges without waiting for your gui PRs; whichever merges second takes main in.
> - The default detector now runs the low-light mode, which loads `core/verifier_weights.npz`. B11 (bundle every `core/*.npz` into the exe) is therefore essential for the 15:00 build.
>
> **If there is no push or reply on #58 by 10:00, Antigravity takes items 1 to 3.**

> **NEWEST, Tue 29 Sept, about 01:55 IST (lane A): tonight's plan. It supersedes every section below.**
> The team page, section 5, carries the same list: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6
>
> **Do NOT build B14 (the 3D view).** Antigravity is building it on branch `lane-b/b14-3d-view`;
> do not touch that branch. B9 and B11 are already your PRs #78 and #77.
>
> 1. **By Tue 11:00: merge the latest main into your two open PRs.** #77 (B7 Part 2 and B11)
>    conflicts in `gui/test_gui.py`; #78 (B9) in `gui/session.py`, `gui/test_gui.py` and
>    `gui/test_session.py`. On each branch: `git fetch origin && git merge origin/main` (a merge,
>    never a rebase), keep both sides of every conflict, run
>    `python -m unittest gui.test_gui gui.test_session gui.test_video` and
>    `python verify.py --lane b --base origin/main` (it must print RESULT: PASS), and push. Answer
>    the open review comments on each PR. Lane A then reviews and merges.
> 2. **By Tue 11:00: B12,** open the window on scenario 12 (the annexure default), with a test.
>    Details are in the section below.
> 3. **By Tue 13:00: B15 (challenge C21),** a PASS or FAIL mark beside each of the five live
>    targets in the window (`gui/main.py` near line 262 draws them), with a test. The strongest
>    The test confirms the mark follows each target's measured outcome.
> 4. **Wed 10:00 to 12:00: the release test** of the pre-release rc-2026-09-30 on your laptop,
>    including its frame rate there. A checklist will be on #58.
>
> Rules:
> - One owner per folder at a time. In `gui/`, your changes merge first and the 3D view goes on
>   top, so keep your GUI edits small.
> - No attribution lines in commits or PRs. No em-dashes.
> - Post each item on #58 when done, or the diff if your push fails.
>
> If there is no reply on #58 by Tue 10:00, Antigravity takes items 1 to 3 so the 15:00 build
> stays on time.

> **ALSO NEW, Mon 28 Sept, TIME IST: read the team page and help close the gaps.** Nilay has shared
> the team page: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6 . Section 4 lists every open challenge (C1 to C17) with a proposed
> solution and owner. Think about better solutions, especially for C3 (3D view), C10 (live charts)
> and C16 (live demo), and post them on #58. **New for you: B14, a 3D mission view
> (tasks/TASK-B14.md), by Tue 15:00, after B12, B11 and B9.** Presentation rule for anything a
> judge reads: lead with strengths; a limit is work in progress with its exact number, never a
> failure.

> **NEWEST, Mon 28 Sept, 22:04 IST (lane A): the gap-closing list. Do these in this order; it
> supersedes the list below where they differ.** Nilay's aim is to close every gap we can before the
> Wed 18:00 freeze. Post each item on #58 when done (or the diff, if your push fails).
>
> 1. **B12, 15 min, by Tue 11:00: open the window on the annexure's default.** The window opens on
>    scenario 0; the annexure's default is a random start (scenario 12, "annexure default"). Make 12
>    the window's starting scenario (gui/main.py: the scenario picker's initial value and any
>    `--scenario` default), keep `--scenario N` working, and add a test that the window opens on 12.
>    It closes a "partly" row in Krishna's TRACEABILITY.md (#85), and it is what a judge who runs
>    the exe sees first.
> 2. **B9, by Tue 13:00: the live error chart and the microradian readout.** If time is short, ship
>    the microradian readout first: the live error in microradians beside pixels (the camera is
>    4 x 3 degrees over 640 x 480, so 1 px = 109.08 microradians; the report uses the same factor).
>    It speaks the judges' language (pointing, microradians). Then the chart. The legend lists every
>    detector the picker offers: classical, learned, cnn and verifier ("AI verifier (MLP)", #83).
> 3. **B11, by Tue 12:00: bundle every model file into the exe.** packaging/build.ps1 runs
>    PyInstaller with no `--add-data`, and core/cnn_detector.py (and the verifier from #83) load
>    their `.npz` weights from beside their own file, so choosing cnn or verifier in the built exe
>    fails. Add `--add-data` for each core/*.npz, rebuild, and run the exe with each detector on
>    scenario 0 (`--detector cnn`, `--detector verifier`). If you cannot, say so by 12:00 and lane A
>    does it at the 15:00 build.
> 4. **Part 2 (version info) and B10 (a 5-line GUI review):** both overdue; post them.
> 5. **Optional, only after 1 to 3: B13, a one-key scripted demo** (`--demo`): plays the annexure
>    default, then two disturbance scenarios, with a caption, and exits. Add captions and a clean finish; this
>    makes Tuesday's recording and the finale's live demo repeatable.
> 6. **Wed 10:00 to 12:00: the release test** on your laptop, from the pre-release lane A posts.

> **READ THIS FIRST: priorities from Mon 28 Sept, 19:28 IST (lane A). These replace every date below.**
> The submission is **Wed 30 Sept by 21:00**; content freezes **Wed 18:00**; the exe is rebuilt
> from main **Tue 15:00** for the video recorded Tue 17:00. The plan of record is pinned issue #70.
> Post everything on #58; if `git push` fails, post the diff there and lane A opens the PR under
> your name.
>
> 1. **B9, due Tue 13:00: a live error chart and a microradian readout in the window.** Build on
>    main: #66 (the window fits any display scale; the body scrolls) and #71 (the mouse wheel never
>    changes a picker) are merged. Make the detector legend (gui/main.py, near line 242) list every
>    choice the picker offers: classical, learned, and cnn ("CNN re-ranker (AI)", merged in #73);
>    A17b may add one more by Tue. Leave the two statistics rows for target loss and re-acquisition
>    alone: A24 (#75) changes them to loss on visible frames and re-acquisition from the beacon's
>    reappearance, with today's values in brackets. Check: `python -m unittest gui.test_gui
>    gui.test_session gui.test_video` OK.
> 2. **Part 2 (version info in the exe), overdue since Mon 14:30:** post it on #58 today.
> 3. **B10 (GUI review), overdue since Mon 16:00:** a 5-line list on #58 is enough; B9
>    comes first.
> 4. **B11, optional, by Tue 12:00: bundle the CNN's weights into the exe.** packaging/build.ps1
>    runs PyInstaller with no `--add-data`, and core/cnn_detector.py loads `cnn_weights.npz` from
>    beside its own file, so choosing cnn in the built exe fails (found by #73's blind review). Add
>    `--add-data "core/cnn_weights.npz;core"` (and any other core/*.npz), rebuild, and run the exe
>    with the cnn detector on scenario 0. If you cannot, lane A does it at the Tue 15:00 build.
> 5. **Part 3, Wed 10:00 to 12:00: the release test on your laptop**, from the pre-release lane A
>    publishes (the exe, its SHA-256 and a test .mp4).

> **What changed while you were away (read first).** Lane A did three lane B jobs, each merged on
> CI and CodeRabbit: the window's Detector control and background training for the learned
> scorer (#48); the TASK-B5 finish (#16); and, open or just merged as you read this, **#57: two
> live readouts, Target loss and Re-acquisition time**, so all five of ISRO's targets show while
> a run is live, plus the window growing to its content at higher display scaling. A12 (#52)
> changed the detector; its numbers are in the deck. **The submission is Wed 30 Sept 12:00;
> content freezes Tue 29 20:00.** Run `git checkout main && git pull` before starting.

## Handshake with lane A

- **This file is your brief.** Lane A dates any change to it on the thread below.
- **Report and ask on GitHub issue #58** (`Handshake: lane B (Shivam), TASK-B7`): one comment per
  part as it finishes, `Part N: done` or `Part N: blocked`, with the commands you ran, their
  output and the numbers. A question starts with `QUESTION:`. Read #58 before each part: lane A
  posts what a part depends on there (for part 3, the release link).
- **Code goes in a PR against `main`**, as `CLAUDE.md` describes, with `python verify.py --lane b`
  printing `RESULT: PASS`. You do not merge; lane A merges on CI and CodeRabbit.

## Part 1: review the live readouts (#57). Mon 28, by 13:00, about 30 min

1. Read #57's diff (`gh pr diff 57`, or `git log -p -- gui/main.py` if it has merged).
2. Run `python -m unittest gui.test_gui gui.test_session`. Lane A's run: 20 tests OK.
3. Run `python gui/main.py --scenario 0` and watch the statistics panel through the forced
   dropout near 10 s. At completion it should read **Target loss 4.33 %** and **Re-acquisition
   time 0.800 s** (the committed baseline for "baseline clear circular"); during the dropout the
   re-acquisition readout says `Searching`.
4. Note your Windows display scale (Settings, System, Display, Scale) and whether any panel text
   is cut off.

Post on #58: the test output, the two final readouts, your scale, and anything wrong in the diff.

## Part 2: version information in the executable. Mon 28, by 14:00, about 45 min

A read-only check on the current build found `(Get-Item BeaconBench.exe).VersionInfo` completely
empty and the file unsigned. Signing needs a certificate we cannot get by Wednesday, so this part
adds only the version resource, which makes the file's Properties look finished.

1. Add a PyInstaller version resource, `packaging/version_info.txt` (PyInstaller's `VSVersionInfo`
   format), with: CompanyName `Team Mastaadmi6 (SIH 2026)`; FileDescription `BeaconBench: virtual
   camera tracking for FSOC coarse alignment`; ProductName `BeaconBench`; FileVersion and
   ProductVersion `1.0.0`; OriginalFilename `BeaconBench.exe`; LegalCopyright `(c) 2026 Team
   Mastaadmi6`.
2. Pass it with `--version-file` in `packaging/build.ps1`; build.
3. Check: `(Get-Item packaging\dist\BeaconBench.exe).VersionInfo | Format-List` shows every
   field above; `BeaconBench.exe --scenario 0 --exit-on-complete --outdir <temp>` completes; run
   `packaging/smoke.ps1` (if its pip step fails under PowerShell 5.1, as recorded in
   `packaging/README.md`, run its checks directly and say so).
4. PR against `main` with that output in the description; post the link on #58.

If this is not in a PR by Mon 14:00, lane A builds Monday's recording executable without it and
merges yours for the final build if it lands by Tue 12:00.

## Part 3: the final executable on your laptop. Tue 29, 17:00, about 30 min

Lane A publishes a private GitHub pre-release, `rc-2026-09-29`, with `BeaconBench.exe`, its SHA-256
and `simulated-beacon-640x480.mp4`, and posts the link on #58 when it is up.

1. Download to an ordinary folder, not one your antivirus excludes. Check the hash:
   `Get-FileHash -Algorithm SHA256 BeaconBench.exe` must match the release.
2. **Double-click it first** and write down exactly what Windows shows (SmartScreen, Defender)
   and how many clicks it takes to run. This is what a judge's laptop will do.
3. From a terminal, for scenarios 0, 5 and 11:
   `BeaconBench.exe --scenario N --exit-on-complete --outdir runN`; then
   `BeaconBench.exe --video simulated-beacon-640x480.mp4 --exit-on-complete --outdir vid`.
   For each: completed or not, wall time, and from `performance_summary.txt` the acquisition
   time, mean error, target loss, re-acquisition time and FPS; for the video, the row count of
   `video_centroids.csv`.
4. One run with the window visible: a screenshot of the statistics panel at completion
   (Win+Shift+S), and whether anything is cut off at your display scale.

Post everything on #58. If the executable is blocked outright, say so first: lane A then
prepares the source fallback (`python gui/main.py`) for the finale.

## The standing rule

No em-dashes. Numbers, not adjectives. Lane B edits `gui/` and `packaging/` only.

## You own

`gui/`, `packaging/`.
