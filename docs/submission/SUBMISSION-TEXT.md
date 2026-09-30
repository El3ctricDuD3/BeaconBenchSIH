# SIH 2026 national stage, idea submission text. PS 26169, team Mastaadmi6

Draft 3, 2026-09-24, TASK-C10 part 3: TASK-A9's numbers and decision 8's worst case, the
checklist's stale claims 1 to 3. Every number below comes from a committed file on main and
is traced to `file:line` in `FREEZE-TABLE.md`, re-resolved at each freeze pass. Checklist K3
added TASK-A10's speed result (#39), 39.00 FPS. TASK-A15 (#46, #48,
Fri 25) made the learned scorer an option in the loop and the app window: three sentences and
slide 4's AI row changed, and no number. The screening review's low-risk point, Fri 25: the
internal task codes (A9 to A15) are gone from slide 4 and the description, in plain words, and
the description's planned A12 line names what A12 pre-registered. TASK-A12 (#52, Fri 25)
then fixed low light and impulse noise on held-out seeds, jitter not, and moved the compound
worst case to 53.25 px, 27.83% loss and 66.1% saturation: the
checklist's stale claim 5, carried into both blocks, slides 3 and 4 and the freeze table, with
slide 3's screenshot re-captured from an executable built on that commit. Draft 1 quoted the
technical report at `7aded40`; its claims were later removed or revised
(`JUDGE-REPORT.md` sections 3, 4 and 8) or moved by A11, and they are gone: "8 of 11 with AI",
"platform motion at the annexure maximum", acquisition quoted from scenes where the beacon
starts in view, and anything implying all four mandatory motions pass. Mon 28: #68 carried the
re-measured video speed and the held-out accuracy, #74 (TASK-A19) moved jitter and the worst case,
and the pass after it made the AI sentences and the list of fixes agree with them. The portal
textareas are plain text, so the blocks carry no markdown and no characters outside ASCII.

**The PDF carries the argument; the description carries the evidence.** Detail cut from the
deck to meet its word budget is in block 3.

## Budget

| field | cap | target | measured |
|---|---|---|---|
| 1. Idea Title | 100 characters | 95 or fewer | 95, option A, final |
| 2. Abstract / Summary | 10,000 characters | 2,500 to 3,500 | 4,242 on Mon 28: 742 over our target since the A12 to A19 sentences and A16's, far inside the cap |
| 3. Idea Description | 50,000 characters | 8,000 to 15,000: it now carries what the deck cut | 17,442 on Mon 28: 2,442 over our target since the A12 to A19 results and A16's, far inside the cap |
| 4. PDF | 6 slides including title | **at most 150 words per content slide, one visual on each** | 148, 149, 150, 147, 147 (`check_freeze.py`, Mon 28) |

Character counts are measured, not estimated. The command skips its own fence, which is
tagged, and prints the title, the abstract and the description in that order:

```bash
python -c "import sys; f=chr(96)*3; t=open(sys.argv[1],encoding='utf-8').read(); [print(len(b)-2) for b in t.split(f)[1::2] if b[0]=='\n']" docs/submission/SUBMISSION-TEXT.md
```

Slide words are TASK-C10's own command, run on `SIH2026-IDEA-PS26169-BeaconBench-national.pptx`.
It counts text boxes only; counting the chart's title and labels too, slide 6 is 145.

---

## BLOCK 1. IDEA TITLE (max 100 characters)

Option A, decided by Nilay on Thu 24 September (`SUBMISSION-CHECKLIST.md`, decision 1), and
final. It does not say "AI": when it was chosen the learned scorer was not in the shipped loop,
and the audit's advice was to keep the word out of the title until it was. Since A15 (#46) it is,
as an option; the title stays final under decision 1. Options B and C are in git history.

```
BeaconBench: Virtual Camera Tracking for FSOC Coarse Alignment, Measured Against ISRO's Targets
```

---

## BLOCK 2. ABSTRACT / SUMMARY (max 10,000 characters)

```
BeaconBench is a software testbed for the coarse pointing, acquisition and tracking stage of a mobile free-space optical link. It simulates the camera, the beacon and the disturbances the problem statement specifies, closes a detect, track and point loop around them, with an AI verifier checking detections in low light by default and an opt-in learned (AI) spot scorer, and grades simulated runs against ISRO's five published targets: acquisition within 2 s, tracking error within 10 px, target loss under 5%, re-acquisition within 1 s, and at least 20 frames per second.

What sets BeaconBench apart: 1,134 of 1,200 random-start runs (100 on each of 12 scenarios) meet all four targets on visible-frame loss, the scored measure, with a 95% range of 92.83 to 96.00%, calculated by bootstrapping whole starts, and the window's Run 100 starts button runs the same protocol on fresh seeds on any scenario; from a random start on ISRO's default scenario, with no cue, acquisition is 80 of 80 within 2 s at 10 degrees per second; a separate identity experiment, given a bearing hint, reduces locked frames on an identical decoy from the standard tracker's 44.28% to 0.00%; the camera is tied to the link: the window reads out the pointing error in microradians and the pass's computed point-ahead angle, and a simulated pass measures the hand-over to fine pointing; and every number is re-checked by a gate and every limit is published beside the stage that closes it.

It runs on an ordinary laptop with no GPU, no cloud service and no network connection. All twelve disturbance scenarios meet all four machine-independent targets, counting target loss on the frames where the beacon is visible and re-acquisition from its reappearance, as the verdict scores them; counting loss over all frames, eleven do. ISRO's default target, a square, is one click in the window: at the round spot's peak brightness it has lower mean error than the round spot on 11 of 12 scenarios and meets all four targets on 11 of 12 on visible-frame loss (11 of 12 over all frames), the compound worst case being a stage 1 item. In those scenarios the beacon starts in view, so acquisition is measured separately, below. The best mean tracking error is 0.09 px, about 10 microradians against a 10 px limit of 1.091 milliradians, and re-acquisition after a forced dropout takes 0.80 s.

In the window a user builds a scenario from ISRO's parameters within the window's limits, runs a batch of random starts to see how often each target is met, with its range, watches the search in slow motion on a schematic 3D view, and reads the link's pointing loss live.

Three results go beyond the tracking loop, each measured. First, search wide and track narrow: over random spawns on the annexure's 2000 px screen, searching with the 4 degree tracking field at 5 degrees per second acquires within 2 s in 29.8% of 500 spawns, while searching at a 12.5 degree field at 10 degrees per second, then handing over to the tracking field, does so in 89.2% of 120. The application now runs that search from a random start on the annexure's default screen: on 20 held-out starts, each run on the four mandatory motions, all 80 runs acquire within 2 s at 10 degrees per second, and 74 of 80 at the default 5, where 16 of 20 starts do so on every motion, six runs exceed 2 s at the default 5 deg/s, a stage 1 item. Second, it identifies the designated target: with an identical distractor on screen, the stock tracker spent 44.28% of its locked frames on the wrong target, and a separate identity experiment, given a bearing hint (an estimate of the target's direction that we supply), brings that to 0.00%. Third, it is honest about supplied video: a recording carries no ground truth, so on a supplied .mp4 the software exports the per-frame centroid track for comparison against the values ISRO holds, and invents no error figure. Our truth-file check makes that comparison: on our recorded 2000 x 2000 seed 11 video without a dropout, the raw centroid RMSE is 0.158 px over 300 frames. In our own H.264 round trip at CRF 18, the mean tracking error is 0.363 px.

We publish our limits, each with its number. In the compound worst case (fog, noise, jitter and platform motion at their maxima), the mean error is 3.88 px, target loss is 5.83% of all frames, over the 5% limit (1.93% of the frames where the beacon is visible), and the controller is saturated 36.5% of the time. That is one fixed run; over 100 random starts of the same scenario on today's code, all four targets are met in 62 on visible-frame loss (95% Wilson range 52.21% to 70.90%) and in 0 of 100 counting every frame, a stage 1 item. On a full-screen 2000 x 2000 video, after a 0.9 s dropout the worst error in the 2 s after the beacon returns is 21.77 to 47.13 px across 5 held-out videos, and lock is reported on 5 of the 27 frames without a beacon. The limits closed this week hold on data never used for tuning: 159 of 161 held-out cells over all frames (160 on visible-frame loss), including every low light run at both noise levels and salt and pepper noise on 40 of 40; random motion in clear air on all 10 report seeds, with a thin margin; linear platform motion at 20 px/frame now tracks at 1.00 px; and on a 2000 x 2000 video, a pre-registered protocol records a 61.58 FPS median and 54.41 FPS slowest run. The random-motion fix made 20 px/frame jitter worse, 11.04 to 14.06 px, and a jitter fix that broke random motion was not shipped; a second, whose trigger stayed off on every tuning run without 20 px/frame jitter, holds 20 px/frame jitter on 39 of 40 held-out runs.

In low light the default detector asks the AI verifier, a small neural network, whether a candidate is the beacon before trusting it; in TASK-A28's comparison a control without the network holds the same 159 of 161 held-out cells, and 2 cells differ from the verifier-gated mode, with a maximum mean-error difference of 0.032 px at three-decimal reporting precision, so we claim no gain from the network itself. The learned spot scorer runs inside the tracking loop as an option, chosen by the scenario field run.detector; in the A/B regenerated before TASK-A30 it meets all four targets on 11 of 12 scenarios against the classical detector's 12 of 12 on visible-frame loss (11 of 12 each over all frames), so the classical detector stays the default. Security at this stage means pointing at the right terminal, which the separate identity experiment measures; coarse alignment carries no user data, so data encryption belongs to the link layer.

Our plan of action takes BeaconBench in five stages, from before the finale to about 24 months after it, from today's simulation, where 1,134 of 1,200 random-start runs (100 on each of the 12 fixed scenarios) meet all four machine-independent targets on visible-frame loss, 64 counting every frame, to the reference bench on which ISRO and Indian teams qualify optical pointing before flight. Stage 1, before the finale, closes today's limits in simulation: a learned search order to take random-start acquisition at ISRO's default 5 degrees per second from 74 of 80 to 80 of 80 within 2 s, the square beacon's compound worst case through its pre-registered fix, video dropout recovery to 10 px or less, tested on full-black challenge clips, and a replay package so that an outside team can rerun every published result. Stage 2 puts a machine-vision camera on a desk to film an LED beacon on a rotation stage, until the simulator predicts each real run's error within a stated margin: a calibrated digital twin. Stage 3 closes the loop on a real pan-tilt head, with acquisition cued by a satellite pass prediction and two terminals searching for each other at once, as real links do. Stage 4 opens a national benchmark for pointing, acquisition and tracking: any algorithm is scored on ISRO's five targets and performance log, the scenarios and truth videos are released as a public dataset with a leaderboard, and Indian universities and startups qualify algorithms before hardware. Stage 5, with a partner lab, hands over to fine pointing through a fast steering mirror, puts point-ahead in the loop, adds daytime sky and sun-in-view backgrounds, and times the code on a single core and on edge hardware toward flight computers. Every exit is measured on a new pre-registered held-out set and published whatever it shows, and the same bench serves drone-to-ground and disaster-relief optical links.

Scenarios load from files written in the annexure's parameter names, and a verification gate reruns all twelve on every change and matches every result to the last decimal, on Windows and on a Linux CI runner. All five deliverables the annexure names exist: a standalone executable with a GUI, modular source, a technical report, a user manual and an automatically generated performance log for simulated runs. Everything is measured in simulation, the environment the problem statement asks for.
```

---

## BLOCK 3. IDEA DESCRIPTION (max 50,000 characters)

```
THE PROBLEM, IN ISRO'S WORDS

A free-space optical terminal must first find the remote terminal and hold it inside its camera's field of view before fine pointing can begin. The specification annexure for this problem states the constraint directly: "Developing and testing such algorithms on real hardware requires expensive cameras, pan-tilt mechanisms, and optical components & equipment. A software based virtual camera tracking provides an inexpensive and accessible platform for algorithm development and learning."

It then publishes five numeric targets and a four-band marking scheme: Functional Verification 20%, Benchmark Performance-1 30% on supplied scenarios, Benchmark Performance-2 30% on supplied .mp4 video, and Technical Evaluation 20%. BeaconBench is designed against that scheme, band by band.


1. PROPOSED SOLUTION

What sets us apart
What sets us apart: proof at scale, with 1,134 of 1,200 random-start runs (100 on each of 12 scenarios) meeting all four targets on visible-frame loss, the scored measure (95% range 92.83 to 96.00%, calculated by bootstrapping whole starts), and a Run 100 starts button that runs the same protocol on fresh seeds in the window; random-start acquisition on ISRO's default scenario with no cue, 80 of 80 within 2 s at 10 deg/s; a separate identity experiment, given a bearing hint, reduces locked frames on an identical decoy from the standard tracker's 44.28% to 0.00%; and a camera tied to the link: the pointing error in microradians and the pass's computed point-ahead angle on screen, and the hand-over to fine pointing measured on a simulated pass. Every number is re-checked by a gate, and every limit is published with the stage that closes it.

What it is
BeaconBench is a working software testbed for FSOC coarse alignment. A virtual camera with pan and tilt looks at a configurable sky. A beacon moves along the annexure's motion profiles while its disturbances are applied: Gaussian, Poisson and salt-and-pepper noise, camera jitter, platform motion, and five atmospheric conditions. The system detects the beacon, tracks it with a filter and drives the camera to keep it centred, while logging ISRO's named performance fields for simulated runs.

What the window shows
- Build a scenario: every scenario field on five tabs, checked against the window's limits (field of view, turbulence); save or open scenario files, or press New random start for a fresh random start.
- A schematic 3D view of the search and camera cone, with zoom, orbit, pan and Scene settings. Quantitative pointing is checked in the 2D view and exported CSV.
- Playback at 1x, 0.5x, 0.25x or 0.1x: the run is paced slower on the wall clock, while the simulation step and the logged tracking values stay identical.
- Run 20, 100 or 200 random starts: how many meet acquisition, tracking error, visible-frame loss and re-acquisition, and all four together, each with its Wilson 95% range, and an acquisition histogram.
- A link readout: pointing error in microradians, the share of frames after first lock inside an assumed 50 microradian hand-over range, Gaussian-beam pointing loss in dB, and the point-ahead angle for an assumed 550 km pass.
- The 3D view renders in its own process; tracking does not wait for a completed render. Display speed still depends on machine load.

How it addresses the problem statement
- Every clause of the expected solution maps to a module: configurable environment, moving target, movable camera, automatic detection, continuous tracking, camera control, injected disturbances, and live statistics.
- It grades simulated runs against the five published targets. Supplied video exports centroid CSV for independent truth comparison; complete video performance logging remains a stage 1 item.
- Benchmark Performance-2 was designed in from the first commit. The tracker cannot tell whether its frames come from the virtual camera or from a file, so opening a supplied .mp4 only swaps the frame source. The loop then runs open, because a recording cannot be steered.
- Benchmark Performance-1 says each team will be given scenarios. A scenario is a file written in the annexure's own parameter names, and a malformed one is refused with the field and its allowed range named, for example "disturbances.noise_std_dev must be 0.0 to 20.0, got 35".

What is new: three things, each measured
1. Search wide, track narrow. The annexure's 2000 x 2000 px screen is about thirteen fields of view of the 4 x 3 degree tracking camera, so acquisition is a search problem before it is a detection one. Searching the whole screen with the tracking field meets 2 s in 29.8% of 500 random spawns at the default 5 degrees per second, median 3.750 s, and in 49.4% at 10 degrees per second, median 2.033 s. The annexure makes the field of view user-defined, so the coarse stage may search at 12.5 degrees, where the screen's full width is one frame, at 10 degrees per second, then hand over to the 4 degree tracking field. Timed as the lock after handover, that meets 2 s in 89.2% of 120 spawns, median 0.167 s. One spawn in nine still takes longer than 2 s, every one starting beyond that first view, which is 9.4 degrees tall. The application now runs the search itself on the annexure's default scenario, a random start with the camera at the screen's centre: it looks at the two bands beyond the first view next, and hands over to the tracking field once its estimate of the target is inside it. On 20 held-out starts across the four mandatory motions it acquires all 80 runs within 2 s at 10 degrees per second, median 0.55 s, slowest 1.167 s, and 74 of 80 at 5 degrees per second, median 0.95 s, slowest 2.1 s; six runs exceed 2 s at the default 5 deg/s, a stage 1 item.
2. A separate identity experiment, given a bearing hint, identifies which target is designated. The functional objective says the system "identifies" and tracks a "designated" target. With one distractor identical in brightness and size on screen, at five separations from 0.15 to 1.20 degrees, the stock tracker spent 44.28% of its locked frames on the wrong target. The identity detector, which picks the candidate nearest a bearing hint, an estimate of the target's direction that we supply, and then nearest the predicted position, holds the designated one at 0.00% at every separation. It is a separate experiment, so the twelve published scenarios keep the plain detector and stay comparable.
3. It reports honestly on a recording. A supplied video has no ground truth, so on that path the software exports the per-frame centroid track and omits the error column entirely, rather than inventing one. A truth-file check, reporting/compare_truth.py, compares that track with a file of predefined values and reports the mean, RMSE, p95 and maximum error; on our recorded 2000 x 2000 seed 11 video without a dropout, H.264 at quality 23, the raw centroid RMSE is 0.158 px over 300 frames. In our own round trip, our renderer at 640 x 480 written through H.264 at quality 18 and read back, the mean tracking error is 0.363 px against 0.362 px mean tracking error on in-memory arrays. At CRF 28, this run measured 7.309 px mean tracking error, 37.071 px RMSE and 225.507 px maximum, so accuracy on a supplied file depends on how that file was encoded.

Security
What coarse alignment must secure is the pointing itself: a separate identity experiment, given a bearing hint, identifies the designated terminal among identical distractors, and wrong-target frames fall from 44.28% to 0.00%. Coarse alignment carries no user data, so data encryption belongs to another layer of the link, outside PS 26169, and BeaconBench adds none.


2. TECHNICAL APPROACH

Technologies
Python 3, NumPy and Pillow on the tracking path. PyAV, which bundles its own ffmpeg, only for reading .mp4 input and imported inside one function, so everything else runs without it. Tkinter for the desktop interface. PyInstaller for the standalone executable. No GPU, no cloud service, no network access, no external dataset and no downloaded model.

Pipeline
1. Frame source. Either the simulated scene, a 640 x 480 monochrome sensor over a 4 x 3 degree field by default at 109 microradians per pixel, so the 10 px target is 1.091 milliradians, with sensor size, field of view, slew rate, target shape and size set per scenario; or a supplied .mp4, read frame by frame, which cannot be steered.
2. Detection. A median and MAD adaptive threshold after 3 x 3 smoothing against impulse noise, then a windowed centre of gravity for sub-pixel position. On a frame with heavy impulse noise a 3 x 3 median runs twice first, and on a dark frame whose noise is clipped at zero the noise level is taken from the unclipped half. In low light a weak detection is trusted only once a small neural verifier accepts it. Once locked, the search is confined to a window around the prediction. A flat-topped square target is centred on its plateau rather than its first bright pixel.
3. Tracking. A constant-acceleration Kalman filter with innovation gating, in a frame compensated for the camera's own motion. Lock needs three consecutive accepted detections. When the target turns and rejected detections agree on a straight line, the track restarts on them instead of coasting; it also restarts on a fast reversal, and on video at the returning beacon after a gap.
4. Control. Proportional-integral pan and tilt with integral anti-windup, rate-limited to the slew cap and clamped to the travel limit.
5. Logging. Every simulated run writes the annexure's performance fields, a per-frame centroid log and RMSE. Supplied-video runs export the centroid log; a truth-file check reports RMSE when predefined values are available.

Measured results, all in simulation (errors are averaged over locked frames; target loss counts the rest)
- All twelve disturbance scenarios meet all four machine-independent targets: acquisition, error, loss and re-acquisition, with loss counted on the frames where the beacon is visible and re-acquisition from its reappearance, as the verdict scores them; with loss over all frames, eleven do. In these the beacon starts in view, so their acquisition time is not evidence of search; acquisition is measured separately, above.
- Best mean tracking error 0.09 px, on a straight line through haze.
- ISRO's default target, a square, one click in the window: at the round spot's peak brightness its mean error is lower than the round spot's on 11 of 12 scenarios and it meets all four targets on 11 of 12 on visible-frame loss (11 of 12 over all frames); in the compound worst case its loss on visible frames is 8.76% (round spot 1.93%), and a fix is identified for stage 1. Dimmed to the round spot's total light, on 11 of 12, where only the compound worst case misses, on loss (9.81% of visible frames). The published figures use the round spot.
- Re-acquisition after a forced dropout: 0.80 s against 1 s.
- Salt and pepper at 10%, the annexure maximum: 0.14 px mean tracking error, 0.35% visible-frame loss and 4.33% all-frame loss; all four scored targets are met.
- Linear platform motion at 20 px/frame, the annexure's mandatory motion at its maximum: 1.00 px mean error with a p95 of 0.34 px, since the tracker restarts on a fast reversal; before that, each turn cost a few frames. When first fixed it held on all 20 report seeds from 5 to 20 px/frame, against 0 of 20 before. "Linear" is our reading, constant speed turning back after 200 px, because the annexure gives a rate and no range.
- Random motion in clear air at default settings, one of the annexure's mandatory motions: 0 of 20 seeds held before this week's fix; after it, all 10 report seeds, held out from tuning, meet 10 px and 5% loss, every mean inside the target by 0.85 to 3.20 px. The fix was found after four pre-registered hypotheses were refuted, and it made 20 px/frame jitter worse, 11.04 to 14.06 px.
- Supplied video, our own H.264 round trip: at CRF 18, 0.363 px mean tracking error; at CRF 28, 7.309 px mean tracking error, 37.071 px RMSE and 225.507 px maximum.
- Scintillation at Rytov variance 3.81: accuracy holds at 0.504 px, but target loss reaches 7.00% against a 5% target.
- Throughput depends on the machine: on a 2000 x 2000 video, a pre-registered protocol records a 61.58 FPS median and 54.41 FPS slowest run; the protocol also measured 55.61 FPS on videos with a 0.9 s dropout. A heavily loaded laptop measured 13.8 FPS.

Where AI is used, and where it is not
The annexure says AI methods may be used. Two run in the loop, each measured against the classical detector. In low light the default detector trusts a weak detection only once an AI verifier, a small NumPy neural network, accepts it. In the committed held-out-frame record, on 10,800 held-out frames the verifier picks the beacon on all 10,324 where it is among the candidates, and a wrong spot on 2, as the classical score does. In TASK-A28's comparison, a control without the network holds the same 159 of 161 held-out cells; 2 cells differ from the verifier-gated mode, with a maximum mean-error difference of 0.032 px at three-decimal reporting precision, so we claim no gain from the network, only that it runs. A learned spot scorer, a logistic classifier on 21 x 21 pixel patches trained on 16,000 simulated patches (accuracy 0.997 on those and 0.9965 on 8,000 new ones it never trained on), re-ranks detection candidates in an A/B against the classical detector on the same twelve scenarios. In the A/B regenerated before TASK-A30, on visible-frame loss, the classical loop meets all four targets on 12 of 12 and the scorer on 11 (11 each over all frames): on the compound worst case it declines to lock, 76.80 px at 93.67% loss, which we report as abstention, not accuracy, and on held-out frames it picks a wrong spot on 29 frames. It runs inside the shipped loop as an option, chosen in a scenario file (run.detector: learned) or in the app window, and is not the default.


3. FEASIBILITY AND VIABILITY

What already exists
The complete loop runs, packaged as a standalone Windows executable with a GUI. The executable and the command line both open a supplied .mp4 and export the centroid track. A verification gate reruns all twelve scenarios and compares every value against a committed baseline to the last decimal, on Windows and on a Linux CI runner, and runs every command the README and user manual document, the video ones where PyAV is installed, so a documented command that crashes stops the gate.

Work in progress, each limit with its number
- Low light under random motion, which was 10.84 px, now meets every target at 7.30 px. 20 px/frame jitter reached 14.06 px and 6.67% loss, worse than 11.04 px before the random-motion fix, and a first jitter fix held on tuning seeds but broke random motion in clear air, so it was not shipped. A second, whose trigger stayed off on every tuning run without 20 px/frame jitter, holds jitter on 39 of 40 held-out runs and brings the published scenario to 0.92 px at 4.33% loss. On held-out seeds, 159 of 161 cells hold over all frames (160 on visible-frame loss): low light on 40 of 40 runs at each of two noise levels, salt and pepper at 10% on 40 of 40, from 10, and jitter on 39 of 40; 2% salt and pepper in rain reads 2.93 px, from 25.36.
- On a supplied 2000 x 2000 video the filter starts at rest, so the first locked frames err by up to 39.45 px, and after a 0.9 s dropout the tracker restarts at the returning beacon: the worst error in the 2 s after it returns is 21.77 to 47.13 px across 5 held-out videos, with lock reported on 5 of the 27 frames that have no beacon. Stage 1: velocity initialised from the first detections, and lock only with a measurement.
- From a random start at the default 5 degrees per second, 6 of 80 held-out runs take longer than 2 s, and 16 of 20 starts pass on every motion. Because target loss counts every frame of the search, 7 of 80 runs meet all four targets over all frames, and 73 of 80 on the scored pair (loss from the first lock, re-acquisition from the beacon's return).
- Fixed this week, each measured above: linear platform motion, random motion in clear air, found short by our own blind review, low light and impulse noise on held-out seeds, 20 px/frame jitter, and 2000 x 2000 video speed.

The two published limits
- Full-screen acquisition within 2 s, in the studies: 29.8% of 500 random spawns at a 5 degree per second slew, and 89.2% of 120 when the search runs at a 12.5 degree field at 10 degrees per second. In the application, from 20 held-out random starts, it is met on every run at 10 degrees per second and missed on 6 of 80 at the default 5, a stage 1 item.
- The compound worst case, every disturbance at its annexure maximum at once, linear 20 px/frame platform motion included: 3.88 px mean error, 5.83% target loss over all frames (1.93% of the frames where the beacon is visible), and the controller saturated 36.5% of the time, so the gimbal is at its slew cap more than one frame in three. That is one fixed run; over 100 random starts of the same scenario on today's code, all four targets are met in 62 on visible-frame loss (95% range 52.21% to 70.90%), loss in 67, error in 91, acquisition in 95 and re-acquisition in 89 from reappearance; counting every frame, all four in 0 of 100, a stage 1 item. It is over the 5% limit on loss over all frames; before the jitter fix it measured 53.25 px.

Risks, each measured
1. Search, not detection, limits acquisition, as above. Strategy: search wide, then track narrow, which the annexure's user-defined field of view permits outright.
2. Rate saturation at the disturbance maxima, as in the compound worst case. Strategy: state the boundary with its measurement, and measure whether a faster loop lowers saturation without lowering error, which would point at the detector instead.
3. Impulse noise below the annexure maximum, in combination with rain, Poisson noise and jitter: 2% salt and pepper read 25.36 px. This week's detector change, measured on the same scenario before adoption, brings it to 2.93 px.
4. Encoder quality of supplied video: at CRF 28 this run measured 7.309 px mean tracking error, 37.071 px RMSE and 225.507 px maximum, with 0.50% loss, because the tracker holds lock on compression artefacts. Strategy: signal-to-noise is logged beside every centroid, so a degraded file shows up as the cause.
5. Throughput depends on the machine, so a slow evaluation machine can fall short of the 20 FPS target on scenarios that pass everywhere else. The four machine-independent targets are reported apart from throughput for that reason.

Our own record
Two acquisition figures in our 2 September deck were wrong, one of them in our favour. Search waypoints outside the gimbal's travel made 169 of 500 spawns time out, and the median then quoted covered only the spawns that finished. Both are corrected in the technical report, with the defect that caused them. Published measurements are backed by committed records. The fixed synthetic baseline reproduces at its published precision; video and candidate-frame results depend on the recorded assets, generation environment and evaluation revision.

Plan of action
On 12 of 12 fixed scenarios it meets all four of ISRO's machine-independent targets, counting target loss on the frames where the beacon is visible (11 of 12 over all frames), and over 100 random starts on each of the 12 scenarios on today's code, 1,134 of 1,200 runs meet all four on the same measure (95% range 92.83 to 96.00%, calculated by bootstrapping whole starts), 64 over all frames. The problem statement leaves the milestones open, so these are ours. The end state is the reference bench on which ISRO and Indian teams qualify optical pointing before flight. Five things stay fixed at every stage, so every result is comparable with today's: ISRO's five targets, ISRO's performance log, the per-frame centroid file, the truth-file check, and a written trial plan before each measurement. Every exit is measured on a new pre-registered held-out set and published whatever it shows.
- Stage 1, before the finale: close the limits in simulation. At ISRO's default 5 deg/s, 74 of 80 random-start runs are acquired within 2 s; the farthest possible start is 8.63 deg from the centre; slewing the boresight to it takes 1.73 s by geometry alone. This is not a minimum acquisition time, since the target can enter the field sooner. Planned: a learned search order to take that to 80 of 80 within 2 s; the square beacon's compound worst case through its pre-registered fix (the square meets every target on 11 of 12 scenarios, at equal peak and dimmed to the round spot's total light, and the compound worst case is the one to close); and video dropout recovery, where after a 0.9 s gap the worst error in the next 2 s is 21.77 to 47.13 px today. The compound worst case (fog, noise, jitter and platform motion at their maxima) meets all four targets in 62 of 100 random starts on today's code, on visible-frame loss (Wilson 95% range 52.21% to 70.90%; 0 of 100 over all frames). A planted decoy at a mirror point can capture one restart path; our tests use one distractor and a bearing hint with a given error. This stage also commits to three things. First, a supplied video gets ISRO's named performance-log fields too, with the fields that need a truth file marked not available when none is given; it is done when a video run passes the same field check as a simulated run. Second, video dropout recovery gets a written rule that keeps three things apart, whether the tracker claims lock, whether the beacon is visible and how far off the position is, and a set of full-black challenge clips, since today a nearly black frame can leave the tracker locked on a stray pixel in a corner; it is done when the tracker drops lock on a black frame and re-acquires the returning beacon on every challenge clip. Third, every published video and held-out-frame result gets a replay package holding the encoded video, the truth file, the tracker output, file hashes, the code revision and the codec version; it is done when a fresh machine reproduces the result from the package alone. Exit: 80 of 80 within 2 s at 5 deg/s; at most 10 px worst error in the 2 s after a gap; the square at 12 of 12 flux-matched; the hardest scenario's range above 70.90%, with loss on visible frames under 5% in every start as the exit we can promise; no capture by three distractors or by one brighter than the target, with the bearing hint taken from an ephemeris or a prior acquisition; ISRO's own scenarios and videos run live; no existing number worse. Cost: no new hardware.
- Stage 2, 1 to 3 months after the finale: desk hardware-in-the-loop. Our synthetic videos already go through the video input and truth-file check at 0.154 px pooled RMSE. Planned: a monochrome machine-vision camera first films our own scenes on a monitor, where every beacon position is known and the monitor's own error is measured separately, then a real LED beacon moved by a rotation stage, where only the sensor has changed. Exit: on all four mandatory motions, the four machine-independent targets scored open loop against the truth file, as ISRO's video benchmark bypasses the pan-tilt, with 20 FPS or more; and the simulator predicts each real run's error within a margin stated before the runs, which makes it a calibrated digital twin of the rig. The closed-loop targets wait for stage 3. Cost: the camera, US $556.50, from the institute's lab or prize money.
- Stage 3, 3 to 6 months after the finale: the closed loop on a real pan-tilt head. Planned: our controller drives the head, and we measure its delay and backlash and feed them into the simulator's gimbal model; acquisition is cued by a satellite pass prediction, an ephemeris, in place of the bearing hint whose error stage 1 tests; and two terminals acquire each other with both ends searching at once, as real links do. Exit: 80 random-start runs on hardware scored on ISRO's five targets, and a simulator that predicts, for each of those runs, whether each target is met; cued and mutual acquisition scored on the same targets. Cost: the pan-tilt head, US $949.99 at 20 deg/s, from the institute's lab or prize money.
- Stage 4, 6 to 12 months after the finale: an open national benchmark for optical pointing, acquisition and tracking. Planned: the plug-in interface grown from the first version that runs today (a tracker module plugs in and is scored over random starts on ISRO's targets with ISRO's performance log, python -m core.bench), so that any detector, tracker or pointing law is scored the same way; the scenario suite and truth videos released as a public dataset, with an unpublished held-out set kept back for scoring; and a leaderboard. Indian universities and startups qualify algorithms on it before hardware. The suite holds our fixed and random-start scenarios, the real clips from stages 2 and 3 and, once turbulence phase screens are added, scenarios from flown missions. A sham control keeps the scores honest: our own unchanged tracker is submitted through the plug-in path and must reproduce our own score on every scenario and random start, so that any difference an outside algorithm shows is its own; it is done when the sham matches. Exit: an algorithm written outside our team runs the whole suite with no change to our code; we publish the suite and invite one outside team, and the stage closes when that team runs it unchanged and publishes its own score.
- Stage 5, 12 to 24 months after the finale, with a partner lab: hand-over to fine pointing and the conditions of a real pass. Planned: a fast steering mirror behind our coarse camera; point-ahead in the loop; daytime sky and sun-in-view backgrounds; and single-core and edge timing toward flight computers. In our simulated 550 km pass, 98.67% of a 20 s window's frames stay inside the 50 microradian range a fine stage can capture (an assumed range, forced blackout off); a published small-satellite terminal reaches 50 microradians rms with its coarse stage alone. Exit: that fraction measured on hardware; the four machine-independent targets on the daytime and sun-in-view backgrounds; and the frame rate on a single core and on an edge board reported against the 20 FPS target, each published whatever it shows.
End state: the reference bench on which ISRO and Indian teams qualify optical pointing before flight; the same bench serves drone-to-ground and disaster-relief optical links, where coarse pointing also comes first.
Why this order: sensor effects before mount effects, and real data before the benchmark ranks anything. We do not promise a link margin, flight hardware or fine-pointing performance of our own, and we expect larger errors on hardware than in simulation; the plan exists to measure by how much. ISRO's Space Applications Centre demonstrated a 300 m free-space quantum link in 2021 and was reported in 2023 to have signed an agreement covering pointing, acquisition and tracking. Every such terminal needs coarse pointing; a shared bench on ISRO's own targets lets its centres, universities and companies compare that work before buying optics.


4. IMPACT AND BENEFITS

- For ISRO engineers and students, pointing, acquisition and tracking algorithms can be developed and regression-tested on a laptop in minutes, keeping optical benches for what only hardware can prove.
- The economic case is the sponsor's own: the annexure names the cameras, pan-tilt mechanisms and optics that a software testbed stands in for during algorithm development.
- Coarse alignment comes first on satellite, aircraft and ground terminals alike, so one testbed serves more than one programme. ISRO LEOS lists optical communication among its next-generation technologies, and MeitY and ERNET run a free-space optical connectivity pilot at Kohima.
- Because it emits the annexure's own performance report automatically, it can serve as a standing benchmark that any future algorithm is scored against in the same way.
- Its source is modular and documented, with a user manual and a technical report, so it can be taught from as well as used.


5. RESEARCH AND REFERENCES

- PS 26169 specification annexure, ISRO / Department of Space: parameter table, five performance targets, four-band marking scheme. Reached from the problem statement's dataset link on the SIH portal: drive.google.com/file/d/1AWRWChSMKU8FI38XxfFyQJfCRp3gqkF6
- Wang, Su, Li, Zheng and Gao, High-accuracy pointing and sub-second acquisition in a space optical communication terminal with ground-based verification method, 2025. arXiv:2508.08950
- Moon, Chae, Wong and Alouini, Pointing-and-Acquisition for Optical Wireless in 6G: From Algorithms to Performance Evaluation, 2023. arXiv:2309.10999
- Liu, Bashir and Alouini, Lidar-Assisted Acquisition of Mobile Airborne FSO Terminals in a GPS-Denied Environment, 2023. arXiv:2304.02804
- Nguyen, Riesing, Kingsbury and Cahoy, Development of a pointing, acquisition, and tracking system for a CubeSat optical communication module (MIT NODE), 2015. Proc. SPIE 9354, 93540O
- Kolmogorov phase structure function, D(r) = 6.88 (r/r0)^(5/3), used as the acceptance test for our phase-screen generator: fitted exponent 1.652 against the theoretical 5/3. At this sensor every angular effect of turbulence is sub-pixel, at most 0.48 px for Cn2 1e-14 over 5 km, so the loop models scintillation instead of blur.
- ISRO LEOS, optical communication among next-generation technologies. isro.gov.in/LEOS.html
- ERNET / MeitY free-space optical connectivity pilot, Kohima. ernet.in/projects/fsoc.html
- Plan of action, prices and figures read 29 September: Edmund Optics BFS-U3-16S2M-CS monochrome camera, US $556.50 (edmundoptics.com); Cinetics Lynx pan and tilt kit, US $949.99, 20 deg/s (cinetics.com/lynx-pan-tilt-kit); LaserCube, a small-satellite terminal whose coarse stage alone gives 50 microradians rms, AIAA Journal, DOI 10.2514/1.J062325; ISRO SAC, free-space quantum link over 300 m, March 2021 (isro.gov.in); the 2023 agreement as reported by science.newsbharati.com, 12 October 2023.
```

---

## Decisions for Nilay, and where they stand

1. **Title**: option A, decided Thu 24 September (checklist decision 1). Final.
2. **Technology Bucket**: AI/ML, Cloud Computing, Blockchain. Decided by lane A for Nilay, Tue 29
   September 19:20 (#59): ISRO titles this problem "AI-Based ...", and the loop runs an AI verifier
   by default. Nilay selects it on the portal (checklist N1).
3. **Team ID on slide 1**: 163605, from Nilay (checklist N3, Thu 24 September). Nothing
   automated compares it with the portal: Nilay confirms it by hand before submitting, a line
   of the checklist's submit gate (N8).
4. **AI assistance**: no statement in the submission, decided Thu 24 September as a
   deliberate choice (checklist decision 2).
5. **The encryption answer lost one sentence for want of a source.** TASK-C10's draft had,
   after "what this stage secures is the pointing itself": *"An optical link's resistance to
   interception depends on a narrow beam aimed at the right partner [source needed]"*. It is
   cut from the deck and from both text blocks rather than asserted. With a source, it goes
   back in all three places, with the reference added to slide 6 and block 3.
6. **Prototype screenshots.** Slide 3 now shows the real executable,
   `prototype/s2-scenario-live.png` from TASK-C10 step 4b (#41), in place of rendered frames.
   Slide 2's title is title A, in the template's IDEA TITLE placeholder.
7. **Reference links** in block 3 and on slide 6 were fetched on 2026-09-01 for the internal
   round and are carried over, not re-fetched. They are re-checked at the freeze.
8. **The compound worst case (fog, noise, jitter and platform motion at their maxima).** Decision 8 (#35) moved its
   platform motion from the 20 px wobble to linear 20 px/frame, so both blocks name fog, noise, jitter and platform motion at their maxima and quote the updated compound-case result.
   TASK-A12 (#52, Fri 25) moved it again, to 53.25 px, 27.83% loss and 66.1%, which both blocks
   and slide 4 now quote; the description records the current measured result.

## The figures the deck uses

| file | what it shows | made by |
|---|---|---|
| `acquisition-cdf.png` | slide 4: acquisition over the full 2000 px screen | drawn from `baseline/acquisition_cdf.json` and `baseline/wide_fov_acquisition.json`; unchanged by A11, which re-measured both |
| `prototype/s2-scenario-live.png` | slide 3: the executable running salt and pepper 10%, the annexure maximum | a real screen capture of `BeaconBench.exe` built from `2f51696`, re-captured after TASK-A12; `prototype/README.md` has the run and the build |
| slide 6 chart | angular turbulence effects in pixels | native PowerPoint chart; values from `docs/sources/atmosphere-scales.txt`, the 1e-14, 5 km row |

`panel-fixed.png`, draft 1's slide 3 figure, is deleted: its labels quoted "classical 11.7 px,
AI 3.6 px" and "420 px", both superseded by A11. `tracked-frames.png`, draft 2's, is deleted too:
it was rendered at `c625f79`, before A9 changed the tracker and decision 8 the worst case it
showed, and the real executable now takes its place.
