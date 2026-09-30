# BeaconBench demo video: script

Every caption shown on screen and every narrated line, beat by beat, written by the video's build (video/write_script.py from the timeline the build renders). The video's numbers are checked against their records by docs/submission/check_freeze.py through this file.

## b1: BeaconBench

- card: Finding and holding an optical beacon, in software
- card: SIH 2026, ISRO PS 26169, team Mastaadmi6
- caption: This is BeaconBench, our simulator for ISRO's beacon tracking problem.

Narration: This is BeaconBench, our simulator for ISRO's beacon tracking problem.

## b2: The task

- caption: The task
- caption: The beacon is somewhere on the screen. The camera sees only a small window of it, so it has to search, find the beacon and keep it centred.
- caption: the screen, 2000 x 2000 px
- caption: camera view, 4 x 3 deg: searching
- caption: beacon found
- caption: locked: tracking, beacon held in the centre
- caption: Here's the task. A beacon sits somewhere
- caption: on a 2000 by 2000 pixel screen,
- caption: and the camera sees only a small window of it.
- caption: It has to search, find the beacon,
- caption: and then keep it in the centre.

Narration: Here's the task. A beacon sits somewhere on a two thousand by two thousand pixel screen, and the camera sees only a small window of it. It has to search, find the beacon, and then keep it in the centre.

Spoken numbers: 2000, 2000

## b3: Search, hand-over, lock

- caption: Search, hand-over, lock
- caption: Seen from outside, slowed down ten times. The cone is the camera's field of view: wide to search, narrow to track.
- caption: 3D view, playback 0.1x
- caption: the camera's own view
- caption: the camera's own view
- caption: This is our 3D view, slowed down ten times.
- caption: The cone is what the camera sees. It starts wide,
- caption: spots the beacon, and steers onto it.
- caption: Then it narrows to the tracking field and locks.
- caption: In the camera's own view, the beacon now sits right in the centre.

Narration: This is our 3D view, slowed down ten times. The cone is what the camera sees. It starts wide, spots the beacon, and steers onto it. Then it narrows to the tracking field and locks. In the camera's own view, the beacon now sits right in the centre.

Spoken numbers: 10x

## b4: Five targets, graded live

- caption: Five targets, graded live
- caption: Acquisition time, tracking error, target loss, re-acquisition and processing speed, each marked PASS as the run goes.
- caption: 0.12 px mean error on this run; ISRO's limit is 10 px
- caption: Once locked, it tracks,
- caption: and grades itself live against ISRO's five targets, each marked PASS on screen.
- caption: Here the mean error settles at 0.12 pixels.

Narration: Once locked, it tracks, and grades itself live against ISRO's five targets, each marked PASS on screen. Here the mean error settles at zero point one two pixels.

Spoken numbers: 5, 0.12

## b5: Build a scenario

- caption: Build a scenario
- caption: ISRO's parameters in one dialog: target, disturbances, camera, run and scene. Here: the square beacon on a figure-of-eight path.
- caption: Build a scenario puts ISRO's parameters in one dialog:
- caption: target, disturbances, camera, run and scene.
- caption: We switch to ISRO's default square beacon,
- caption: make it fly a figure of eight, and press Run.

Narration: Build a scenario puts ISRO's parameters in one dialog: target, disturbances, camera, run and scene. We switch to ISRO's default square beacon, make it fly a figure of eight, and press Run.

Spoken numbers: 1, 8

## b6: New random start

- caption: New random start
- caption: One click puts the beacon somewhere new. The camera searches, finds it and locks again.
- caption: New random start drops the beacon somewhere new.
- caption: The camera searches, finds it, and locks again.

Narration: New random start drops the beacon somewhere new. The camera searches, finds it, and locks again.

## b7: 3D view and Scene settings

- caption: 3D view and Scene settings
- caption: Zoom, orbit and pan; presets, labels and the beacon's trail. The 3D view is a sketch of the scene; every number comes from the camera view.
- caption: In the 3D view you can zoom, orbit
- caption: and pan, and Scene settings changes the view and its labels.
- caption: It's a sketch of the scene. Every
- caption: number we report comes from the camera view.

Narration: In the 3D view you can zoom, orbit and pan, and Scene settings changes the view and its labels. It's a sketch of the scene. Every number we report comes from the camera view.

## b8: Scenarios and detectors

- caption: Scenarios and detectors
- caption: Any scenario, and one of four detectors. Here the AI verifier checks each candidate spot before the tracker trusts it.
- caption: You can pick any scenario, and any of four detectors.
- caption: Here we choose the AI verifier,
- caption: which checks each candidate spot before the tracker trusts it,
- caption: and it locks straight away.

Narration: You can pick any scenario, and any of four detectors. Here we choose the AI verifier, which checks each candidate spot before the tracker trusts it, and it locks straight away.

Spoken numbers: 4

## b9: Run 20 random starts

- caption: Run 20 random starts
- caption: One run can be lucky, so the window runs a batch and shows how often each target is met, with confidence ranges and a histogram.
- caption: 1,134 of 1,200 random starts over 12 scenarios meet all four scored targets, loss on visible frames
- caption: batch of 20 finished; the wait is cut from the video
- caption: batch of 20 finished; the wait is cut from the video
- caption: One run can be lucky, so we test in batches:
- caption: twenty random starts, one after another, and we cut the wait.
- caption: Across 12 scenarios, 1,134 of 1,200 random starts meet all four.

Narration: One run can be lucky, so we test in batches: twenty random starts, one after another, and we cut the wait. Across twelve scenarios, one thousand one hundred and thirty-four of one thousand two hundred random starts meet all four.

Spoken numbers: 1, 20, 1, 12, 1134, 1200, 4

## b10: Video input

- caption: Video input
- caption: A 2000 x 2000 MP4 goes through the same detector and tracker, and every centroid is saved to a CSV file.
- caption: BeaconBench takes video too.
- caption: It opens a 2000 by 2000 MP4,
- caption: tracks the beacon frame by frame,
- caption: and saves every centroid to a CSV file.

Narration: BeaconBench takes video too. It opens a two thousand by two thousand MP4, tracks the beacon frame by frame, and saves every centroid to a CSV file.

Spoken numbers: 2000, 2000

## b11: Live disturbances

- caption: Live disturbances
- caption: Haze, noise, camera jitter and platform motion, then contrast and brightness, changed while it runs.
- caption: Now we disturb it while it runs: haze, noise,
- caption: camera jitter and platform motion, then contrast and brightness.
- caption: The label switches to custom, and the tracker keeps its lock.

Narration: Now we disturb it while it runs: haze, noise, camera jitter and platform motion, then contrast and brightness. The label switches to custom, and the tracker keeps its lock.

## b12: Low light

- caption: Low light
- caption: A random walk in low light, one of the harder scenes.
- caption: 7.30 px mean error; ISRO's limit is 10 px
- caption: A random walk in low light, one of the harder scenes.
- caption: The mean error is 7.30 pixels, inside ISRO's 10 pixel limit.

Narration: A random walk in low light, one of the harder scenes. The mean error is seven point three zero pixels, inside ISRO's ten pixel limit.

Spoken numbers: 1, 7.30, 10

## b13: The compound worst case

- caption: The compound worst case
- caption: Our published hardest preset: fog, noise, jitter and platform motion at their maxima (turbulence not included), recorded at half speed so the live view keeps up. This run: 3.88 px, loss 1.93% of visible frames (5.83% of all frames).
- caption: 62 of 100 random starts meet all four scored targets; stage 1 raises it
- caption: And our hardest published case: fog, noise,
- caption: jitter and platform motion, all at their maximum.
- caption: This run's mean error is 3.88 pixels.
- caption: Over 100 random starts, 62 meet all four, and stage 1 raises that.

Narration: And our hardest published case: fog, noise, jitter and platform motion, all at their maximum. This run's mean error is three point eight eight pixels. Over a hundred random starts, sixty-two meet all four, and stage one raises that.

Spoken numbers: 3.88, 100, 62, 4, 1

## b14: Truth-file check

- caption: Truth-file check
- caption: One command compares our centroids with the known truth, frame by frame, on a test video without a dropout.
- caption: 0.158 px raw centroid RMSE over 300 frames; recorded seed 11, no dropout
- caption: One command checks our centroids against a truth file.
- caption: On a 2000 by 2000 test video with no dropout,
- caption: the raw centroid error is 0.158 pixels over 300 frames.

Narration: One command checks our centroids against a truth file. On a two thousand by two thousand test video with no dropout, the raw centroid error is zero point one five eight pixels over three hundred frames.

Spoken numbers: 1, 2000, 2000, 0.158, 300

## b15: Plug-in bench and performance log

- caption: Plug-in bench and performance log
- caption: Every simulated run writes ISRO's performance log. Any tracker plugs in: one command scores it over random starts on the same targets. Full logging for video input is a stage 1 item.
- caption: Every simulated run writes ISRO's performance log automatically.
- caption: And any tracker can plug in:
- caption: one command scores it over random starts on the same targets,
- caption: and writes the same log.

Narration: Every simulated run writes ISRO's performance log automatically. And any tracker can plug in: one command scores it over random starts on the same targets, and writes the same log.

Spoken numbers: 1

## b16: Real phone footage

- caption: Real phone footage
- caption: A phone, a small light, the same video path. Whole clip: lock asserted on 99.82%. Under a fully black cover (clip 4) it sat on a corner for 20.6 s; stage 1 fixes that.
- caption: 0 of 396 locked visible frames more than 10 px off; clip 3, 6.0 to 21.0 s
- caption: Finally, real phone footage of a small light.
- caption: In the part of the clip we measured,
- caption: none of the 396 frames where the light
- caption: is visible is more than 10 pixels off.
- caption: A fully black cover still loses it for now,
- caption: and stage 1 fixes that.

Narration: Finally, real phone footage of a small light. In the part of the clip we measured, none of the three hundred ninety-six frames where the light is visible is more than ten pixels off. A fully black cover still loses it for now, and stage one fixes that.

Spoken numbers: 0, 396, 10, 1

## b17: Our plan of action

- card: close today's limits in simulation
- card: before the finale: full acquisition at ISRO's default speed, recovery after a fully black frame, the square beacon
- card: a real camera on the desk
- card: a machine-vision camera films our scenes, then a real LED beacon
- card: the closed loop on a real pan-tilt head
- card: our controller drives the head; its delay and backlash go back into the simulator
- card: an open national benchmark
- card: any team's tracker plugs in and is scored on ISRO's targets
- card: hand-over to fine pointing, with a partner lab
- card: a fast steering mirror behind our camera, and the conditions of a real pass
- caption: Our plan has five stages.
- caption: First, we close today's limits in simulation, before the finale.
- caption: Then a real camera on the desk,
- caption: and our controller on a real pan-tilt head.
- caption: Then an open national benchmark that anyone can plug their own tracker into.
- caption: And finally, hand-over to fine pointing, with a partner lab.

Narration: Our plan has five stages. First, we close today's limits in simulation, before the finale. Then a real camera on the desk, and our controller on a real pan-tilt head. Then an open national benchmark that anyone can plug their own tracker into. And finally, hand-over to fine pointing, with a partner lab.

Spoken numbers: 5

## b18: BeaconBench

- card: team Mastaadmi6
- card: SIH 2026, ISRO PS 26169
- card: 12 of 12 fixed scenarios meet all four scored targets, loss on visible frames
- card: 1,134 of 1,200 random starts meet all four, loss on visible frames
- card: AI verifier, candidate ranking: AUC 1.0000 against 0.9842
- caption: That's BeaconBench, from team Mastaadmi6. Thank you for watching.

Narration: That's BeaconBench, from team Mastaadmi six. Thank you for watching.

Spoken numbers: 6
