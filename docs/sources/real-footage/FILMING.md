# Filming the real-camera clips (Mon 28 Sept)

About 10 minutes. Goal: a small real light, filmed by a still phone, that BeaconBench's .mp4 path
tracks. It stands in for the beacon; the phone stands in for the terminal's camera.

## What you need
- **The light, best first:**
  1. a laser pointer, aimed at the wall (never at eyes, never into the phone's lens);
  2. a small LED (a keychain light, a bike light on steady, a power bank's LED);
  3. a phone torch with tape over it and a pinhole in the tape.
  A bare phone torch aimed at the camera is too big and blooms.
- A phone to film with, propped still against books or on a stand. It must not move during a take.
- A dark room: lights off, curtains closed, no screens or windows in view.

## Phone settings (once)
- Video at **1080p, 30 fps**, no zoom (the 1x lens).
- iPhone only: Settings, Camera, Formats, **Most Compatible**, so the file is H.264.
- Turn off HDR video, night mode and action or super-stabilisation if the phone has them.
- Before recording, **lock exposure and focus** on the light's area: iPhone, press and hold on the screen until "AE/AF LOCK"; Android, tap and hold, or Pro mode. Then drag the exposure down until the room looks black and the light is a small bright spot, not a big glow.

## Setup
- Phone about **2 m** from the wall or the light, pointing straight at it, with the light's whole path inside the frame.
- One person moves the light; the other starts and stops the recording without touching the phone in between (or use the phone's timer).

## Three takes, about 35 s each, same order every time
1. **0 to 3 s:** the light still, near the centre.
2. **3 to 25 s:** slow moves, about one frame-width in 4 to 5 s. Take 1: left and right. Take 2: slow circles. Take 3: a random wander.
3. **About 15 s in:** cover the light with a hand for about **1 second**, then uncover it. This matches ISRO's dropout.
4. **25 to 35 s:** one or two faster moves, still inside the frame.

## Also, if you can
- One **photo of the setup** with the lights on: phone, light and wall. It can go in the deck.
- If a take goes wrong (the phone moved, the light left the frame), just record it again.

## Hand-off
- Copy the .mp4 files to `C:\Users\toshn\sih-2026\real-footage\` as `take1.mp4`, `take2.mp4`, `take3.mp4` (and `setup.jpg`), then run the analysis.
- Lane A runs them through the .mp4 path and reports lock retention, re-acquisition after the hand, and an overlay you can watch. Nothing goes into the deck or video unless the tracker holds on it.
