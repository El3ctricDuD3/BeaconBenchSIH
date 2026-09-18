# TASK-B3: parameter controls and run control

Lane B. Blocked by TASK-B2.

## Goal

An operator can choose a scenario, change the disturbance and camera parameters before a
run, and start, pause and reset it, without editing code.

## Why it matters

The annexure requires a "configurable virtual environment" and lists parameter
configuration as something the user manual must describe. A GUI that can only replay one
fixed scenario does not satisfy it.

## Definition of done

- A scenario picker offers all 11 scenarios that `core/fsoc_spike.py` defines.
- These parameters are editable before a run, each labelled with its unit and a valid range:
  noise level, turbulence strength, platform vibration amplitude, target speed, camera field
  of view, and slew rate limit.
- Start, pause and reset work, and reset genuinely restarts from a clean state rather than
  resuming.
- Invalid input is rejected with a visible message rather than crashing.
- When a run ends, it writes the performance log through whatever `reporting/` exposes at
  that time. If `reporting/` is still empty because lane C has not merged TASK-C1 yet, call
  the existing behaviour and leave a one-line comment naming the function you will switch to.
  **Do not invent a second log format.**
- The headless path is untouched.

## Verification checks the pull request must show

1. `python verify.py --lane b` ending in `RESULT: PASS`.
2. Screenshots of two different scenarios selected and run from the picker.
3. One screenshot of the invalid-input message.
4. A short recording showing pause and reset behaving differently from each other.

## You own

`gui/`, `packaging/`.

## Do not touch

`core/`, `reporting/`, `docs/`, `baseline/`.

## Notes

The parameter ranges are not yours to invent. Take them from the scenario definitions in
`core/fsoc_spike.py` and from the annexure's parameter table. If a range is not stated
anywhere, pick one, and say in the pull request which ones you picked and why.
