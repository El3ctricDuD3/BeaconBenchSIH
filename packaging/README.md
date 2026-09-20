# Standalone Windows application — TASK-B4

The deliverable is `packaging/dist/BeaconBench.exe`. Double-click it to open the GUI
and start the baseline scenario. It includes Python, NumPy, Pillow and Tcl/Tk. No network
connection is used by the application. Build and installation commands below need internet
only to obtain their build dependencies.

## Reproduce the build

Use Windows x64 and Python **3.12.14** with Tcl/Tk installed. From the repository root:

```powershell
python -m venv packaging/.venv
packaging/.venv/Scripts/python.exe -m pip install -r packaging/requirements-build.txt
packaging/.venv/Scripts/python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name BeaconBench --paths . --distpath packaging/dist --workpath packaging/build --specpath packaging/build gui/main.py
```

Or run `./packaging/build.ps1 -Python python`, which executes the same steps, checks exit
codes and reports the file size and SHA-256 hash. The dependency file pins the versions
used for this build, including NumPy 2.3.5, Pillow 12.3.0 and PyInstaller 6.22.3.

PyInstaller's `--onefile` bundles the runtime into one executable; `--windowed` avoids
opening a console. See the [official command documentation](https://pyinstaller.org/en/stable/usage.html).
PyInstaller builds for the platform on which it runs; this is a Windows x64 build.

Generated `dist/`, `build/` and virtual environments are gitignored. Distribute the EXE
as an artifact, not as source committed to Git. No `.spec` edit is required.

## Logs and diagnostics

Default EXE logs persist in `%LOCALAPPDATA%/BeaconBench/reporting/out/`:

- `performance_log.json`
- `performance_summary.txt`

This avoids writing inside the one-file program's temporary extraction directory. The
application displays the destination after completion. A new completed run replaces the
previous current-run files, following the headless writer. `--outdir PATH` selects another
destination, including a separate directory for each run. A save failure is visible and
offers Retry save without rerunning the scenario.

```powershell
packaging/dist/BeaconBench.exe --scenario 5 --outdir packaging/out/salt --diagnostics packaging/out/salt-gui.json --exit-on-complete
```

## Standalone validation

```powershell
./packaging/smoke.ps1 -Python python
```

The script creates `packaging/clean-test/venv`, installs **only PyInstaller and its build
dependencies**, verifies that NumPy and Pillow are absent, restricts the child PATH to that
environment plus Windows System32, clears Python import environment variables, and launches
the EXE from a separate working directory. It checks that all 600 frames finish, the
baseline error is preserved, and the reports are written. Evidence goes to
`packaging/out/clean-smoke/`.

This is the task's allowed **clean-virtual-environment fallback**. The host still has Python
installed; this does **not** claim a test on a machine without Python or a clean Windows VM.

Measured build (2026-09-20): **30,749,162 bytes / 30.75 MB**, built with **Python 3.12.14**.
Launch to Tk-ready took **5.33 s**, including extraction. Foreground salt-and-pepper
display throughput was **21.17 FPS**. The hidden-start clean-venv run measured **12.90 FPS**,
below 20; both results are retained. The clean-venv test passed completion, accuracy,
bundled dependency and report-export checks.

Full measurements and acceptance evidence are in `gui/EVIDENCE.md`. The source snapshot
was supplied as a ZIP folder with no remote Git history; no GitHub PR or merge is claimed.
