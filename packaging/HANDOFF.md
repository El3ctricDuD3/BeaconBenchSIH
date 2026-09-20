# Lane B handoff

The Windows application is `packaging/dist/BeaconBench.exe`. Double-click it; source
instructions are in `gui/README.md`, build instructions in `packaging/README.md`, and
task-by-task evidence in `gui/EVIDENCE.md`.

This workspace copy was made from the user-provided download. The original folder in
Downloads was not changed. Its local Git history begins with an import snapshot and is
not the private repository's actual history.

To submit to the team's existing repository:

1. Start from an authenticated, current checkout of the real repository.
2. Create a branch such as `lane-b/gui-packaging`.
3. Copy only the changed `gui/` and `packaging/` source/evidence files from this handoff.
   Do not copy `.git`, virtual environments, `build/`, `dist/` or generated `out/` folders.
4. Run `python -m unittest gui.test_session gui.test_gui -v` on a desktop with Tk, then
   `python verify.py --lane b` against the real `origin/main`.
5. Attach the executable as an artifact and use `gui/EVIDENCE.md` for the review description.
   Repository-owner review and merge remain outstanding.

The provided source ZIP contains tracked source and evidence; it excludes build outputs
and the executable, which is supplied separately. No root, core, reporting, docs, baseline
or task-board source was edited. This implementation does not grant repository access or
grant merge approval. The GitHub submission uses the team's real main history rather
than this download's local import history, and includes only `gui/` and `packaging/`.
