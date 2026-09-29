# SIH 2026 national stage, idea submission text. PS 26169, team Mastaadmi6

Draft 3, 2026-09-24, TASK-C10 part 3: TASK-A9's numbers and decision 8's worst case, the
checklist's stale claims 1 to 3. Every number below comes from a committed file on main and
is traced to `file:line` in `FREEZE-TABLE.md`, re-resolved at each freeze pass. Checklist K3
added TASK-A10's speed result (#39), 39.00 FPS, beside the audit's 5.44 FPS. TASK-A15 (#46, #48,
Fri 25) made the learned scorer an option in the loop and the app window: three sentences and
slide 4's AI row changed, and no number. The screening review's low-risk point, Fri 25: the
internal task codes (A9 to A15) are gone from slide 4 and the description, in plain words, and
the description's planned A12 line names what A12 pre-registered. TASK-A12 (#52, Fri 25)
then fixed low light and impulse noise on held-out seeds, jitter not, and moved the compound
worst case to 53.25 px, 27.83% loss and 66.1% saturation (449.33 px and 90.2% before): the
checklist's stale claim 5, carried into both blocks, slides 3 and 4 and the freeze table, with
slide 3's screenshot re-captured from an executable built on that commit. Draft 1 quoted the
technical report at `7aded40`; four of its claims were disproved by our own blind review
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
BeaconBench is a software testbed for the coarse pointing, acquisition and tracking stage of a mobile free-space optical link. It simulates the camera, the beacon and the disturbances the problem statement specifies, closes a detect, track and point loop around them, with an opt-in learned (AI) spot scorer in the detector, and grades every run against ISRO's five published targets: acquisition within 2 s, tracking error within 10 px, target loss under 5%, re-acquisition within 1 s, and at least 20 frames per second.

It runs on an ordinary laptop with no GPU, no cloud service and no network connection. Ten of twelve disturbance scenarios meet all four machine-independent targets. In those scenarios the beacon starts in view, so acquisition is measured separately, below. The best mean tracking error is 0.09 px, about 10 microradians against a 10 px limit of 1.091 milliradians, and re-acquisition after a forced dropout takes 0.80 s.

Three results go beyond the tracking loop, each measured. First, search wide and track narrow: over random spawns on the annexure's 2000 px screen, searching with the 4 degree tracking field at 5 degrees per second acquires within 2 s in 29.8% of 500 spawns, while searching at a 12.5 degree field at 10 degrees per second, then handing over to the tracking field, does so in 89.2% of 120. The application now runs that search from a random start on the annexure's default screen: on 20 held-out starts, each run on the four mandatory motions, all 80 runs acquire within 2 s at 10 degrees per second, and 74 of 80 at the default 5, where 16 of 20 starts do so on every motion, one short of the 17 we pre-registered. Second, it identifies the designated target: with an identical distractor on screen, the stock tracker spent 46.67% of its locked frames on the wrong target, and the opt-in identity detector brings that to 0.00%. Third, it is honest about supplied video: a recording carries no ground truth, so on a supplied .mp4 the software exports the per-frame centroid track for comparison against the values ISRO holds, and invents no error figure. In our own H.264 round trip the error is 0.363 px.

We publish where it fails. In the compound worst case, every disturbance at its annexure maximum at once, the mean error is 3.88 px, target loss is 5.83%, over the 5% limit, and the controller is saturated 36.5% of the time. Low light under random motion fails at 10.84 px, and on a full-screen 2000 x 2000 video the track is unreliable after a dropout. Five failures were fixed this week, each measured on held-out data: linear platform motion holds on all 20 report seeds from 5 to 20 px/frame, random motion in clear air on all 10, with a thin margin, low light and salt and pepper noise on 64 of 80 and 40 of 40 runs, and a 2000 x 2000 video runs at 26.80 frames per second end to end, median of 5 videos run once on one laptop, slowest 18.34, below the 20 target, against 5.44 in our own blind review. The random-motion fix made 20 px/frame jitter worse, 11.04 to 14.06 px, and a jitter fix that broke random motion was not shipped; a second, whose trigger stayed off on every tuning run without 20 px/frame jitter, holds 20 px/frame jitter on 39 of 40 held-out runs.

The learned spot scorer runs inside the tracking loop as an option, chosen by the scenario field run.detector, and the classical detector stays the default; in an A/B run before the jitter fix it met 10 of 12 against the classical detector's 9, the extra one at 4.5% loss against a 5% limit, and since that fix the classical detector meets 10 of 12 alone. Security at this stage means pointing at the right terminal, which the identity check measures; coarse alignment carries no user data, so data encryption belongs to the link layer.

Scenarios load from files written in the annexure's parameter names, and a verification gate reruns all twelve on every change and matches every result to the last decimal, on Windows and on a Linux CI runner. All five deliverables the annexure names exist: a standalone executable with a GUI, modular source, a technical report, a user manual and an automatically generated performance log. Everything is measured in simulation, the environment the problem statement asks for.
```

---

## BLOCK 3. IDEA DESCRIPTION (max 50,000 characters)

```
THE PROBLEM, IN ISRO'S WORDS

A free-space optical terminal must first find the remote terminal and hold it inside its camera's field of view before fine pointing can begin. The specification annexure for this problem states the constraint directly: "Developing and testing such algorithms on real hardware requires expensive cameras, pan-tilt mechanisms, and optical components & equipment. A software based virtual camera tracking provides an inexpensive and accessible platform for algorithm development and learning."

It then publishes five numeric targets and a four-band marking scheme: Functional Verification 20%, Benchmark Performance-1 30% on supplied scenarios, Benchmark Performance-2 30% on supplied .mp4 video, and Technical Evaluation 20%. BeaconBench is built against that scheme, band by band.


1. PROPOSED SOLUTION

What it is
BeaconBench is a working software testbed for FSOC coarse alignment. A virtual camera with pan and tilt looks at a configurable sky. A beacon moves along the annexure's motion profiles while its disturbances are applied: Gaussian, Poisson and salt-and-pepper noise, camera jitter, platform motion, and five atmospheric conditions. The system detects the beacon, tracks it with a filter and drives the camera to keep it centred, while logging every quantity ISRO scores.

How it addresses the problem statement
- Every clause of the expected solution maps to a module: configurable environment, moving target, movable camera, automatic detection, continuous tracking, camera control, injected disturbances, and live statistics.
- It grades itself against the five published targets on every run, so a change to any algorithm is regression-tested in minutes on the same machine.
- Benchmark Performance-2 was designed in from the first commit. The tracker cannot tell whether its frames come from the virtual camera or from a file, so opening a supplied .mp4 only swaps the frame source. The loop then runs open, because a recording cannot be steered.
- Benchmark Performance-1 says each team will be given scenarios. A scenario is a file written in the annexure's own parameter names, and a malformed one is refused with the field and its allowed range named, for example "disturbances.noise_std_dev must be 0.0 to 20.0, got 35".

What is new: three things, each measured
1. Search wide, track narrow. The annexure's 2000 x 2000 px screen is about thirteen fields of view of the 4 x 3 degree tracking camera, so acquisition is a search problem before it is a detection one. Searching the whole screen with the tracking field meets 2 s in 29.8% of 500 random spawns at the default 5 degrees per second, median 3.750 s, and in 49.4% at 10 degrees per second, median 2.033 s. The annexure makes the field of view user-defined, so the coarse stage may search at 12.5 degrees, where the screen's full width is one frame, at 10 degrees per second, then hand over to the 4 degree tracking field. Timed as the lock after handover, that meets 2 s in 89.2% of 120 spawns, median 0.167 s. One spawn in nine still takes longer than 2 s, every one starting beyond that first view, which is 9.4 degrees tall. The application now runs the search itself on the annexure's default scenario, a random start with the camera at the screen's centre: it looks at the two bands beyond the first view next, and hands over to the tracking field once its estimate of the target is inside it. On 20 held-out starts across the four mandatory motions it acquires all 80 runs within 2 s at 10 degrees per second, median 0.55 s, slowest 1.167 s, and 74 of 80 at 5 degrees per second, median 0.95 s, slowest 2.1 s; the 6 late runs all start in the band it reaches third, and each misses by 1 to 3 frames.
2. It identifies which target is the designated one. The functional objective says the system "identifies" and tracks a "designated" target. With one distractor identical in brightness and size on screen, at five separations from 0.15 to 1.20 degrees, the stock tracker spent 46.67% of its locked frames on the wrong target. The identity detector, which picks the candidate nearest a bearing hint and then nearest the predicted position, holds the designated one at 0.00% at every separation. It is opt-in, so the twelve published scenarios keep the plain detector and stay comparable.
3. It reports honestly on a recording. A supplied video has no ground truth, so on that path the software exports the per-frame centroid track and omits the error column entirely, rather than inventing one. In our own round trip, our renderer at 640 x 480 written through H.264 at quality 18 and read back, the error is 0.363 px against 0.362 px on uncompressed frames. At quality 28 the mean is 7.036 px but the RMSE is 35.996 px and the worst frame 227.315 px, so accuracy on a supplied file depends on how that file was encoded.

Security
What coarse alignment must secure is the pointing itself: BeaconBench identifies the designated terminal among identical distractors, and wrong-target frames fall from 46.67% to 0.00%. Coarse alignment carries no user data, so data encryption belongs to another layer of the link, outside PS 26169, and BeaconBench adds none.


2. TECHNICAL APPROACH

Technologies
Python 3, NumPy and Pillow on the tracking path. PyAV, which bundles its own ffmpeg, only for reading .mp4 input and imported inside one function, so everything else runs without it. Tkinter for the desktop interface. PyInstaller for the standalone executable. No GPU, no cloud service, no network access, no external dataset and no downloaded model.

Pipeline
1. Frame source. Either the simulated scene, a 640 x 480 monochrome sensor over a 4 x 3 degree field by default at 109 microradians per pixel, so the 10 px target is 1.091 milliradians, with sensor size, field of view, slew rate, target shape and size set per scenario; or a supplied .mp4, read frame by frame, which cannot be steered.
2. Detection. A median and MAD adaptive threshold after 3 x 3 smoothing against impulse noise, then a windowed centre of gravity for sub-pixel position. On a frame with heavy impulse noise a 3 x 3 median runs twice first, and on a dark frame whose noise is clipped at zero the noise level is taken from the unclipped half. Once locked, the search is confined to a window around the prediction. A flat-topped square target is centred on its plateau rather than its first bright pixel.
3. Tracking. A constant-acceleration Kalman filter with innovation gating, in a frame compensated for the camera's own motion. Lock needs three consecutive accepted detections. When the target turns and rejected detections agree on a straight line, the track restarts on them instead of coasting.
4. Control. Proportional-integral pan and tilt with integral anti-windup, rate-limited to the slew cap and clamped to the travel limit.
5. Logging. Every run writes the annexure's performance fields, a per-frame centroid log and RMSE.

Measured results, all in simulation (errors are averaged over locked frames; target loss counts the rest)
- Ten of twelve disturbance scenarios meet all four machine-independent targets: acquisition, error, loss and re-acquisition. In these the beacon starts in view, so their acquisition time is not evidence of search; acquisition is measured separately, above.
- Best mean tracking error 0.09 px, on a straight line through haze.
- Re-acquisition after a forced dropout: 0.80 s against 1 s.
- Salt and pepper at 10%, the annexure maximum: 0.14 px mean error at 4.33% loss, meeting all four. It was 8.22 px before this week's detector change, and failed at 11.68 px before this week's tracker changes.
- Linear platform motion at 20 px/frame, the annexure's mandatory motion at its maximum: 6.44 px mean error, with a p95 of 50.66 px because each turn still costs a few frames. It holds on all 20 report seeds from 5 to 20 px/frame, against 0 of 20 before the change. "Linear" is our reading, constant speed turning back after 200 px, because the annexure gives a rate and no range.
- Random motion in clear air at default settings, one of the annexure's mandatory motions: 0 of 20 seeds held before this week's fix; after it, all 10 report seeds, held out from tuning, meet 10 px and 5% loss, every mean inside the target by 0.85 to 3.20 px. The fix was found after four pre-registered hypotheses were refuted, and it made 20 px/frame jitter worse, 11.04 to 14.06 px.
- Supplied video, our own H.264 round trip: 0.363 px at quality 18; at quality 28 a 7.036 px mean but a 35.996 px RMSE.
- Scintillation at Rytov variance 3.81: accuracy holds at 0.504 px, but target loss reaches 7.00% against a 5% target.
- Throughput depends on the machine: 84 to 100 FPS at 640 x 480 on a quiet CI runner and as low as 13.8 FPS on a heavily loaded laptop. On a 2000 x 2000 video our own blind review measured 5.44 FPS end to end against the 20 FPS target; on the code as submitted it is 26.80 FPS, the median of 5 held-out videos, 20.53 with a 0.9 s dropout, on one laptop, with every tracking value unchanged. The slowest video ran at 18.34 FPS, below the target; a second run of the same protocol, made after we had seen the first, measured 30.58 FPS, and we publish the first.

Where AI is used, and where it is not
The annexure says AI methods may be used. The shipped loop is classical by default. A learned spot scorer, a logistic classifier on 21 x 21 pixel patches trained on 16,000 simulated patches (accuracy 0.997 on those and 0.9965 on 8,000 new ones it never trained on), re-ranks detection candidates in an A/B against the classical detector on the same twelve scenarios. Run before the jitter fix, the classical loop met 9 of 12 and the scorer 10: it brings random walk under low light from 10.84 px to 7.28 px, inside every target, but at 4.5% loss against a 5% limit. On the compound worst case it declined to lock, 76.80 px at 93.67% loss, where the classical detector then reached 53.25 px at 27.83%. Since the jitter fix the classical loop meets 10 of 12 alone; the A/B has not been rerun. We report that as abstention, not accuracy. The scorer now runs inside the shipped loop as an option, chosen in a scenario file (run.detector: learned) or in the app window; it is not the default because it wins on one scenario and abstains on the worst case.


3. FEASIBILITY AND VIABILITY

What already exists
The complete loop runs, packaged as a standalone Windows executable with a GUI. The executable and the command line both open a supplied .mp4 and export the centroid track. A 14-check verification gate reruns all twelve scenarios and compares every value against a committed baseline to the last decimal, on Windows and on a Linux CI runner, and runs every command the README and user manual document, the video ones where PyAV is installed, so a documented command that crashes fails the gate.

What fails today, and what is being done
- Low light under random motion (10.84 px) fails. 20 px/frame jitter failed at 14.06 px and 6.67% loss, worse than 11.04 px before the random-motion fix, and a first jitter fix held on tuning seeds but broke random motion in clear air, so it was not shipped. A second, whose trigger stayed off on every tuning run without 20 px/frame jitter, holds jitter on 39 of 40 held-out runs and brings the published scenario to 0.92 px at 4.33% loss. Since this week's detector change, low light and impulse noise otherwise hold on held-out seeds: low light on 64 of 80 runs, from 18, salt and pepper at 10% on 40 of 40, from 10, and 2% salt and pepper in rain at 2.93 px, from 25.36.
- On a supplied 2000 x 2000 video the filter starts at rest, so the first locked frames err by up to 39.45 px, and after a 0.9 s dropout the tracker restarts at the returning beacon: the worst error in the 2 s after it returns is 21.77 to 47.13 px across 5 held-out videos, with lock reported on 5 of the 27 frames that have no beacon. Next: velocity initialised from the first detections, and lock only with a measurement.
- From a random start at the default 5 degrees per second, 6 of 80 held-out runs take longer than 2 s, all starting in the band the search reaches third; 16 of 20 starts pass on every motion, against the 17 we pre-registered. Because target loss counts every frame of the search, 7 of 80 runs meet all four targets over all frames, and 73 of 80 counting loss from the first lock.
- Fixed this week, each measured above: linear platform motion, random motion in clear air, found failing by our own blind review, low light and impulse noise on held-out seeds, 20 px/frame jitter, and 2000 x 2000 video speed.

The two published failure boundaries
- Full-screen acquisition within 2 s, in the studies: 29.8% of 500 random spawns at a 5 degree per second slew, and 89.2% of 120 when the search runs at a 12.5 degree field at 10 degrees per second. In the application, from 20 held-out random starts, it is met on every run at 10 degrees per second and missed on 6 of 80 at the default 5.
- The compound worst case, every disturbance at its annexure maximum at once, linear 20 px/frame platform motion included: 3.88 px mean error, 5.83% target loss, and the controller saturated 36.5% of the time, so the gimbal is at its slew cap more than one frame in three. It still fails, on loss; it was 53.25 px before the jitter fix and 449.33 px before this week's detector change.

Risks, each measured
1. Search, not detection, limits acquisition, as above. Strategy: search wide, then track narrow, which the annexure's user-defined field of view permits outright.
2. Rate saturation at the disturbance maxima, as in the compound worst case. Strategy: state the boundary with its measurement, and measure whether a faster loop lowers saturation without lowering error, which would point at the detector instead.
3. Impulse noise below the annexure maximum, in combination with rain, Poisson noise and jitter: 2% salt and pepper failed at 25.36 px. This week's detector change, measured on the same scenario before adoption, brings it to 2.93 px.
4. Encoder quality of supplied video: at quality 28 the mean error stays inside the target, 7.036 px, but the RMSE reaches 35.996 px and the worst frame 227.315 px while target loss falls to 0.50%, because the tracker holds lock on compression artefacts. Strategy: signal-to-noise is logged beside every centroid, so a degraded file shows up as the cause.
5. Throughput depends on the machine, so a slow evaluation machine can fail the 20 FPS target on scenarios that pass everywhere else. The four machine-independent targets are reported apart from throughput for that reason.

Our own record
Two acquisition figures in our 2 September deck were wrong, one of them in our favour. Search waypoints outside the gimbal's travel made 169 of 500 spawns time out, and the median then quoted covered only the spawns that finished. Both are corrected in the technical report, with the defect that caused them. BeaconBench was built by the team with AI coding assistants; every number here is produced by the committed code and reproduces to the last decimal.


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
```

---

## Decisions for Nilay, and where they stand

1. **Title**: option A, decided Thu 24 September (checklist decision 1). Final.
2. **Technology Bucket**: the dropdown's options are only visible on the portal. Nilay pastes
   them and lane A recommends (checklist N1).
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
8. **The compound worst case is every annexure maximum again.** Decision 8 (#35) moved its
   platform motion from the 20 px wobble to linear 20 px/frame, so both blocks now say "every
   disturbance at its annexure maximum" and quote 449.33 px and 90.2%, not 411.60 px and 92.5%.
   TASK-A12 (#52, Fri 25) moved it again, to 53.25 px, 27.83% loss and 66.1%, which both blocks
   and slide 4 now quote; the description keeps 449.33 px as the value before A12.

## The figures the deck uses

| file | what it shows | made by |
|---|---|---|
| `acquisition-cdf.png` | slide 4: acquisition over the full 2000 px screen | drawn from `baseline/acquisition_cdf.json` and `baseline/wide_fov_acquisition.json`; unchanged by A11, which re-measured both |
| `prototype/s2-scenario-live.png` | slide 3: the executable running salt and pepper 10%, the annexure maximum | a real screen capture of `BeaconBench.exe` built from `2f51696`, re-captured after TASK-A12 moved this run from 8.22 px to 0.14 px; `prototype/README.md` has the run and the build |
| slide 6 chart | angular turbulence effects in pixels | native PowerPoint chart; values from `docs/sources/atmosphere-scales.txt`, the 1e-14, 5 km row |

`panel-fixed.png`, draft 1's slide 3 figure, is deleted: its labels quoted "classical 11.7 px,
AI 3.6 px" and "420 px", both superseded by A11. `tracked-frames.png`, draft 2's, is deleted too:
it was rendered at `c625f79`, before A9 changed the tracker and decision 8 the worst case it
showed, and the real executable now takes its place.
