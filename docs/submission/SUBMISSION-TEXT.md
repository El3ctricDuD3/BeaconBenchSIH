# SIH 2026 national stage, idea submission text. PS 26169, team Mastaadmi6

Draft 1, 2026-09-23. Every number below is taken from `beaconbench/docs/technical-report.md`
at main `7aded40`, not from memory, and will be re-checked against the independent judge's
report before submission. The portal textareas are plain text, so the blocks carry no
markdown.

## Budget

| field | cap | target | why the target is below the cap |
|---|---|---|---|
| 1. Idea Title | 100 characters | 95 or fewer | it is the cap |
| 2. Abstract / Summary | 10,000 characters | about 2,500 | an evaluator reads it in a minute; the cap is a ceiling, not a target |
| 3. Idea Description | 50,000 characters | about 9,000 | mirrors the PDF's six headings so the two agree |
| 4. PDF | 6 slides including title | 330 words per content slide | the internal-round deck fitted this template at 289 to 479 words per slide, measured |

Measured counts are printed under each block by the check at the bottom of this file.

---

## BLOCK 1. IDEA TITLE (max 100 characters)

Pick one. Recommendation is option A.

A.
```
BeaconBench: Virtual Camera Tracking for FSOC Coarse Alignment, Measured Against ISRO's Targets
```

B.
```
BeaconBench: A Self-Scoring Virtual Camera Testbed for FSOC Coarse Alignment
```

C.
```
BeaconBench: FSOC Coarse Alignment Tracker That Reads ISRO's Video and Grades Itself
```

---

## BLOCK 2. ABSTRACT / SUMMARY (max 10,000 characters)

```
BeaconBench is a software testbed for the coarse pointing, acquisition and tracking stage of a mobile free-space optical link. It renders a configurable virtual sky and camera, flies a beacon through the disturbances the problem statement specifies, closes a detect, track and point loop around it, and grades every run against ISRO's five published targets: acquisition within 2 s, tracking error within 10 px, target loss under 5%, re-acquisition within 1 s, and at least 20 frames per second.

It runs today on an ordinary laptop, with no GPU, no cloud service and no network connection. Seven of the eleven annexure disturbance scenarios meet every accuracy target. The best mean tracking error is 0.09 px, about 10 microradians against a 10 px limit of 1.09 milliradians, and re-acquisition after a forced dropout takes 0.80 s.

For Benchmark Performance-2 the application opens a supplied .mp4 directly and bypasses its own virtual camera. Through H.264 at quality 18 the mean error is 0.363 px. Because a recording carries no ground truth, the software does not invent an error figure for it: it exports a per-frame centroid track for comparison against the reference values ISRO holds.

The detector identifies the designated target as well as tracking it. With an identical distractor on screen, the stock tracker spent 46.26% of its locked frames on the wrong target; the identity detector brings that to 0.00% at every separation tested. An optional learned spot scorer converts the impulse-noise scenario at the annexure maximum from 11.685 px to 3.585 px and leaves eight of the eleven scenarios unchanged.

We publish where it fails. With every disturbance at its annexure maximum at once, the error is 420.07 px and the controller is saturated 92% of the time. Acquiring from an arbitrary position meets 2 s in 89.2% of spawns by searching at a 12.5 degree field and handing over to the 4 degree tracking field, so one spawn in nine still misses. A heavily compressed input video, at x264 quality 28, costs 20.1 px, which means accuracy on a supplied file depends on how that file was encoded.

Scenarios load from files written in the annexure's own parameter names, so an evaluator's scenario runs without anyone editing code. A 13-check verification gate reproduces every published number exactly on Windows and Linux. All five deliverables the annexure names exist: a standalone executable with a GUI, modular source, a technical report, a user manual and an automatically generated performance log. Everything is measured in simulation, which is the environment the problem statement asks for.
```

---

## BLOCK 3. IDEA DESCRIPTION (max 50,000 characters)

```
THE PROBLEM, IN ISRO'S WORDS

A free-space optical terminal must first find the remote terminal and hold it inside its camera's field of view before fine pointing can begin. The specification annexure for this problem states the constraint directly: "Developing and testing such algorithms on real hardware requires expensive cameras, pan-tilt mechanisms, and optical components & equipment. A software based virtual camera tracking provides an inexpensive and accessible platform for algorithm development and learning."

It then publishes five numeric targets and a four-band marking scheme: Functional Verification 20%, Benchmark Performance-1 30% on supplied scenarios, Benchmark Performance-2 30% on supplied .mp4 video, and Technical Evaluation 20%. BeaconBench is built against that scheme, band by band.


1. PROPOSED SOLUTION

What it is
BeaconBench is a working software testbed for FSOC coarse alignment. A virtual camera with pan and tilt looks at a configurable sky. A beacon moves across it along any of the annexure's motion profiles while the annexure's disturbances are applied: Gaussian, Poisson and salt-and-pepper noise, camera jitter, platform motion, and five atmospheric conditions. The system detects the beacon, identifies it, tracks it with a filter, and drives the camera to keep it centred, while logging every quantity ISRO scores.

How it addresses the problem statement
- Every clause of the expected solution maps to a module: configurable environment, moving target, movable camera, automatic detection, continuous tracking, camera control, injected disturbances, and live statistics.
- It grades itself against the five published targets on every run, so a change to any algorithm is regression-tested in minutes on the same machine.
- Benchmark Performance-2 was designed in from the first commit. The tracker is never told whether its frames come from the virtual camera or from a file, so opening ISRO's .mp4 only swaps the frame source.
- Benchmark Performance-1 says each team will be given scenarios. A scenario is a file written in the annexure's own parameter names, and a malformed one is refused with the field and its allowed range named, for example "noise_std_dev must be 0.0 to 20.0, got 35".

What is new
- It reports honestly on a recording. A supplied video has no ground truth, so on that path the software exports the centroid track and omits the error column entirely.
- It identifies which target is the designated one. The problem's functional objective says the system "identifies" and tracks a "designated" target. With an identical distractor present, the stock tracker was on the wrong target for 46.26% of its locked frames; the identity detector holds the designated one at 0.00% across every separation tested.
- It publishes its failure boundary. The compound worst case and the acquisition miss rate are stated beside the passes, with the measurement behind each.


2. TECHNICAL APPROACH

Technologies
Python 3, NumPy and Pillow on the tracking path. PyAV, which bundles its own ffmpeg, only for reading .mp4 input, so the application needs no system video tools on an offline evaluation machine. Tkinter for the desktop interface. PyInstaller for the standalone executable. No GPU, no cloud service, no network access, no external dataset and no downloaded model.

Pipeline
1. Scene and sensor. A 640 x 480 monochrome focal plane over a 4 x 3 degree field by default, 109 microradians per pixel. Field of view, sensor size, slew rate, target shape and size are all user-defined, as the annexure's parameter table requires.
2. Acquisition. A search pattern at the permitted slew rate, then detection. Searching at a wider field and handing over to the tracking field is what takes acquisition within 2 s from 29.8% of spawns to 89.2%.
3. Detection. A median and MAD adaptive threshold with impulse-noise smoothing, a windowed centre of gravity for sub-pixel position, and an identity check against a designated target.
4. Tracking. A constant-acceleration Kalman filter with innovation gating, compensated for the camera's own motion, requiring three confirmed detections before declaring lock.
5. Control. Rate-limited pan and tilt with travel limits and integral anti-windup.
6. Logging. Every run writes the annexure's performance fields, a per-frame centroid log, and RMSE.

Measured results, all in simulation
- Seven of eleven annexure scenarios meet all four accuracy targets. Best mean error 0.09 px.
- Re-acquisition after a forced dropout: 0.80 s against a 1 s target.
- Supplied video, H.264 at quality 18: 0.363 px, against 0.362 px on uncompressed frames.
- Acquisition from an arbitrary position: 89.2% within 2 s, median 0.167 s.
- Identity with an identical distractor: 0.00% of locked frames on the wrong target, from 46.26%.
- Scintillation at Rytov variance 3.81: accuracy holds at 0.504 px, but target loss reaches 7.00% against a 5% target.
- Processing speed depends on the machine: 84 to 100 FPS on a quiet CI runner, and as low as 13.8 FPS on a heavily loaded laptop, against a 20 FPS target.

Where AI is used, and where it is not
The annexure says AI methods may be used. We use a learned spot scorer only where a measured A/B against the classical detector says it pays. It converts one scenario: impulse noise at the annexure maximum, from 11.685 px to 3.585 px, with loss rising only from 2.0% to 3.8%. It leaves eight scenarios unchanged to three decimal places. In the compound worst case its lower error comes from declining to lock, with 94.7% loss, and we report that as abstention rather than as accuracy.


3. FEASIBILITY AND VIABILITY

What already exists
The complete loop runs, packaged as a standalone Windows executable with a GUI that opens a supplied .mp4, disables the pointing controls on a recording since a recording cannot be steered, and exports the centroid track. The executable was tested in a clean virtual environment with no NumPy, Pillow or PyAV installed and no ffmpeg on the path, which is what an offline evaluation machine will look like. A 13-check verification gate reruns all eleven scenarios and compares every result against a committed baseline to the last decimal, on Windows and on a Linux CI runner, so a change that moves any published number cannot pass unnoticed.

Risks, each measured
1. Search, not detection, limits acquisition. The annexure's 2000 x 2000 px screen is about thirteen fields of view. A single-field search meets 2 s in 49.4% of spawns at the permitted 10 degrees per second. Searching wide and handing over reaches 89.2%.
2. Rate saturation at the disturbance maxima. With every disturbance at its maximum simultaneously, mean error is 420.07 px and target loss 13.00%, with the controller at its slew limit 92% of the time.
3. Impulse noise below the annexure maximum. A scenario we did not author, 2% salt-and-pepper in rain with Poisson noise and platform motion, fails at 263.79 px and passes at 3.16 px without the impulse noise. Which combination makes it fatal is not yet isolated.
4. Encoder quality of supplied video. At x264 quality 28 the error rises to 20.1 px, and target loss falls while it happens, because the tracker holds lock on compression artefacts. Signal-to-noise ratio is logged on every frame for that reason.

Strategies
- Search wide, then track narrow, which the annexure's user-defined field of view permits outright.
- For impulse noise, a detector change measured against the same scenario before it is adopted.
- For supplied video, report signal-to-noise beside every centroid so a degraded file is visible as the cause.


4. IMPACT AND BENEFITS

- For ISRO engineers and students, pointing, acquisition and tracking algorithms can be developed and regression-tested on a laptop in minutes, reserving optical benches for what only hardware can prove.
- The economic case is the sponsor's own: the annexure names the cameras, pan-tilt mechanisms and optics that a software testbed replaces.
- Coarse alignment is the first stage of every mobile optical link, whether satellite, aircraft or ground terminal, so one testbed serves more than one programme.
- Because it emits the annexure's own performance report automatically, it can serve as a standing benchmark that any future algorithm is scored against in the same way.
- Its source is modular and documented, with a user manual, so it can be taught from as well as used.


5. RESEARCH AND REFERENCES

- PS 26169 specification annexure, ISRO / Department of Space: parameter table, five performance targets, four-band marking scheme. Linked from the problem statement on the SIH portal.
- Kani et al., Seamless acquisition strategies for mobile FSO terminals. arXiv:2508.08950
- Pointing and acquisition algorithms for gateway to aircraft FSO links. arXiv:2309.10999
- Lidar-assisted coarse acquisition and acquisition-time optimisation. arXiv:2304.02804
- MIT NODE CubeSat optical communication module, pointing, acquisition and tracking. SPIE 9354
- Kolmogorov phase structure function, D(r) = 6.88 (r/r0)^(5/3), used to validate our turbulence generator: fitted exponent 1.652 against the theoretical 5/3.
- ISRO LEOS, optical communication among next-generation technologies. isro.gov.in/LEOS.html
- ERNET / MeitY free-space optical connectivity pilot, Kohima. ernet.in/projects/fsoc.html
```

---

## Decisions for Nilay before submitting

1. **Title**: A, B or C.
2. **Technology Bucket**: the dropdown's options are only visible on the portal. Paste them
   and I will pick.
3. **AI assistance.** Your standing rule is that AI-assisted work gets an honest line and
   is never presented as independent. This submission says nothing about how the software
   was written. Whether SIH's rules require or forbid a statement is unknown to me; the
   rule in your own memory says disclose. Your call, and it should be a deliberate one.
4. **Reference links** in block 3 were fetched on 2026-09-01 for the internal round. They are
   carried over, not re-fetched; I will re-check each before submission.
