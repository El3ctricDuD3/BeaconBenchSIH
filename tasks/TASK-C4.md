# TASK-C4: user manual

Lane C. Blocked by TASK-C2 and TASK-B3.

## Goal

A manual that lets someone who has never seen this software install it, run it, configure
it, and read its output.

## Why it matters

"The user manual with the description of installation of software, application operation,
parameter configuration, GUI description, etc." is one of the five mandatory deliverables.

## Definition of done

- `docs/user-manual.md` covers: installation, running the application, every configurable
  parameter with its unit and valid range, a description of each GUI element, and how to read
  the performance log.
- Installation instructions are verified by following them on a clean environment, not
  written from memory.
- The GUI section describes the interface as TASK-B3 actually merged it, not as planned.

## Verification checks the pull request must show

1. `python verify.py --lane c` ending in `RESULT: PASS`.
2. A statement that you followed your own installation instructions on a clean environment,
   naming what that environment was.
3. The parameter table, pasted, with units and ranges.
4. Confirmation that the GUI section matches the merged state of `gui/`, with the commit
   hash of the GUI you documented.

## You own

`reporting/`, `docs/`.

## Do not touch

`core/`, `gui/`, `baseline/`.

## Notes

Write everything except the GUI section first. That section is the only part blocked on lane
B, so it should not hold up the rest.
