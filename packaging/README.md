# Standalone Windows application — TASK-B4

The deliverable is `packaging/dist/BeaconBench.exe`. Double-click it to open the GUI
and start the baseline scenario. It includes Python, NumPy, Pillow, Tcl/Tk and PyAV. No network
connection is used by the application. Build and installation commands below need internet
only to obtain their build dependencies.

## Reproduce the build

Use Windows x64 and Python **3.12.14** with Tcl/Tk installed. From the repository root:

```powershell
python -m venv packaging/.venv
packaging/.venv/Scripts/python.exe -m pip install -r packaging/requirements-build.txt
$modelData = @(Get-ChildItem core -Filter '*.npz' -File | Sort-Object Name | ForEach-Object { '--add-data'; "$($_.FullName);core" })
packaging/.venv/Scripts/python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name BeaconBench --version-file (Resolve-Path packaging/version_info.txt).Path @modelData --paths . --distpath packaging/dist --workpath packaging/build --specpath packaging/build gui/main.py
```

Or run `./packaging/build.ps1 -Python python`, which executes the same steps, checks exit
codes and reports the file size and SHA-256 hash. The dependency file pins the versions
used for this build, including NumPy 2.3.5, Pillow 12.3.0 and PyInstaller 6.22.3.

PyInstaller's `--onefile` bundles the runtime into one executable; `--windowed` avoids
opening a console. See the [official command documentation](https://pyinstaller.org/en/stable/usage.html).
PyInstaller builds for the platform on which it runs; this is a Windows x64 build.

Generated `dist/`, `build/` and virtual environments are gitignored. Distribute the EXE
as an artifact, not as source committed to Git. No `.spec` edit is required.

`packaging/version_info.txt` supplies the Windows version resource: product and file
version `1.0.0`, company `Team Mastaadmi6 (SIH 2026)`, and original filename
`BeaconBench.exe`. Inspect it with
`(Get-Item packaging/dist/BeaconBench.exe).VersionInfo | Format-List`.
The version resource does not sign the executable.

The build bundles every `core/*.npz` beside its loader, including the CNN and verifier
weights, so `--detector cnn` and `--detector verifier` work in the one-file executable.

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

Run the release gate with `python packaging/release_smoke.py BeaconBench.exe OUTDIR --video 2000x2000.mp4` (omit `--video` if no 2000 x 2000 MP4 is available); it writes `OUTDIR/release_smoke.md`.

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

These are the historical B4 measurements, merged in PR #12. Display rate is a demo-quality
measurement, not the annexure's scored processing-speed requirement. TASK-B5 measurements
are in `gui/B5-EVIDENCE.md`; the smoke test now counts **processed** frames because a late
display update may legitimately skip an intermediate image.

## Bundled MP4 decoder (TASK-B5)

`requirements-build.txt` pins **PyAV 18.1.0** alongside the existing runtime and build
dependencies. PyInstaller's pinned hooks-contrib 2026.7 detects the lazy core import,
collects `av`, and bundles the FFmpeg shared libraries in `av.libs`. No external
`ffmpeg.exe` or network access is needed by the shipped application. Video completion
writes `video_centroids.csv`; the GUI also offers a Save As dialog. Simulation retains
the existing JSON and text reports.

```powershell
packaging/.venv/Scripts/python.exe -m gui.make_test_video
./packaging/smoke.ps1 -Video gui/out/b5-demo.mp4
```

Use `-Executable PATH` to validate a separately built EXE while keeping an earlier
measured build intact. Omit it to test `packaging/dist/BeaconBench.exe`.

The smoke test asserts that **PyAV, NumPy and Pillow are absent** from the clean venv
and that **ffmpeg is absent from the restricted child PATH**, then runs the EXE from
a separate working directory. Video checks require every frame, source-rate timestamps
and the truth-free CSV schema. This proves self-contained decoding in the clean-venv
fallback, while the host still has development Python installed. See B5 evidence for
the measured EXE size, startup and video display FPS.
