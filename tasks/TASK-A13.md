# TASK-A13: a coded beacon the terminal verifies before handover

Lane A. Round 3, task 7 of 8. About two days. **Blocked on research** that Nilay is arranging:
prior art on spoofed or authenticated acquisition beacons in optical links. Do not start the
design without it; the point is to build something that is right, not something that
sounds right.

## Why it exists

The internal hackathon judges asked **"what is the encryption aspect of the project?"** The
honest answer is that coarse alignment carries no user data, so data encryption belongs to
another layer and outside PS 26169. But there is a real security question at this layer:
**is the terminal pointing at the partner it thinks it is?** A decoy beacon of identical
brightness can capture a tracker. We already measured the benign version of that: with an
identical distractor on screen, the stock tracker was on the wrong target for 46.26% of its
locked frames, and the identity detector brings that to 0.00%, but only with a bearing hint.

A beacon carrying a code the receiving terminal knows would let it verify its partner before
handing over, and reject a spoofed beacon that does not carry the code. That is
**authentication of the pointing target. It is not encryption, and must never be called
encryption** in the code, the report or the deck.

## Design questions the research must answer first

- Has this been done for optical terminals, and how: on-off keying, amplitude keying,
  pseudo-random sequences, pulse position?
- What does modulation cost the detector? Switching fully off halves the duty cycle and can
  drop lock; keying between two amplitudes may not.
- Scintillation fades intensity with a coherence time of about 10 ms, shorter than a 33 ms
  frame, so chips will be misread. How long must the code be to survive the Rytov values we
  already model?

## Definition of done, once unblocked

1. A scenario option for a coded beacon, and a decoy of identical brightness with a wrong
   code or no code.
2. The tracker correlates a candidate's per-frame intensity against the known code over N
   frames before handover, and refuses to hand over to a candidate that fails.
3. **Measured:** false-accept rate against the decoy; false-reject rate on the true beacon
   across noise and the modelled Rytov values; the acquisition time it adds. At 30 fps a
   15-chip code costs 0.5 s of a 2 s budget; say what length was chosen and why.
4. The identity result without a bearing hint, beside the 46.26% and 0.00% already
   published.

## Then, in the same session

1. Mark TASK-A13 **DONE**.
2. Add to `TASK-C10.md` part 2 (c): the measured numbers, which it may then quote in the
   answer to the encryption question, and part 2 (b), where it may take an innovation slot.
   If the submission has already been made, put the same into `TASK-C11.md` for the finale.

## Chain

Next: `tasks/TASK-A15.md`.
