"""Check a release executable against the scored baseline on a second machine.

Usage: python packaging/release_smoke.py BeaconBench.exe OUTDIR [--video 2000x2000.mp4]
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


REPO = Path(__file__).resolve().parents[1]
BASELINE = REPO / "baseline" / "scenario_baseline.json"
SCENARIOS = (
    ("scenario-12", ("--scenario", "12"), None),
    ("scenario-3", ("--scenario", "3"), "random walk, lowlight"),
    ("scenario-10", ("--scenario", "10"), "WORST CASE all-max"),
    ("scenario-0", ("--scenario", "0"), "baseline clear circular"),
    *((f"scenario-0-{name}", ("--scenario", "0", "--detector", name), None)
      for name in ("classical", "learned", "cnn", "verifier")),
)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def check_scenario(outdir, baseline_name, baseline):
    path = outdir / "performance_log.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    run = data["runs"][0]
    mean = float(run["mean_tracking_error_px"])
    fps = float(run["frames_per_second"])
    marks = run["targets_met"]
    failures = []
    if marks != "5/5" or run.get("verdict") != "PASS":
        failures.append(f"targets={marks}, verdict={run.get('verdict')}")
    if baseline_name is not None:
        expected = float(baseline[baseline_name]["err"])
        if f"{mean:.2f}" != f"{expected:.2f}":
            failures.append(f"mean={mean:.2f} px, baseline={expected:.2f} px")
    return marks, f"{mean:.2f}", f"{fps:.2f}", failures


def check_video(outdir):
    info = json.loads((outdir / "diagnostics.json").read_text(encoding="utf-8"))
    dimensions = info["video_info"]
    with (outdir / "video_centroids.csv").open(newline="", encoding="utf-8") as stream:
        rows = sum(1 for _ in csv.DictReader(stream))
    failures = []
    if info["phase"] != "complete" or rows != info["frames_processed"] or rows == 0:
        failures.append(f"phase={info['phase']}, rows={rows}, processed={info['frames_processed']}")
    if (dimensions["width"], dimensions["height"]) != (2000, 2000):
        failures.append(f"video={dimensions['width']}x{dimensions['height']}, expected=2000x2000")
    return f"{rows} rows", "N/A", f"{info['processing_fps']:.2f}", failures


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path, help="Release BeaconBench.exe")
    parser.add_argument("outdir", type=Path, help="Fresh evidence directory")
    parser.add_argument("--video", type=Path, help="Optional 2000 x 2000 MP4")
    args = parser.parse_args(argv)
    exe = args.exe.resolve(strict=True)
    video = args.video.resolve(strict=True) if args.video else None
    outdir = args.outdir.resolve()
    if outdir.exists() and any(outdir.iterdir()):
        parser.error("OUTDIR must be empty so previous logs cannot satisfy this run")
    outdir.mkdir(parents=True, exist_ok=True)
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))["scenarios"]
    digest = sha256(exe)
    results = []
    specs = list(SCENARIOS)
    if video:
        specs.append(("video-2000x2000", ("--video", str(video)), None))

    for name, flags, baseline_name in specs:
        run_dir = outdir / name
        run_dir.mkdir(parents=True, exist_ok=True)
        command = [str(exe), *flags, "--exit-on-complete", "--outdir", str(run_dir),
                   "--diagnostics", str(run_dir / "diagnostics.json")]
        start = time.perf_counter()
        try:
            completed = subprocess.run(command, cwd=outdir, capture_output=True, text=True,
                                       timeout=300, check=False)
            code = completed.returncode
            error = (completed.stderr or completed.stdout).strip().replace("\n", " ")[:160]
        except subprocess.TimeoutExpired:
            code, error = 124, "timeout after 300 s"
        wall = time.perf_counter() - start
        marks, mean, fps = "N/A", "N/A", "N/A"
        failures = [f"exit={code}" if code else ""]
        failures = [item for item in failures if item]
        if code == 0:
            try:
                marks, mean, fps, checks = (check_video(run_dir) if name == "video-2000x2000"
                                             else check_scenario(run_dir, baseline_name, baseline))
                failures.extend(checks)
            except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
                failures.append(f"result: {exc}")
        if error and failures:
            failures.append(error)
        status = "FAIL" if failures else "PASS"
        details = "; ".join(failures)
        line = (f"{name}: {status} exit={code} wall={wall:.2f}s targets={marks} "
                f"mean={mean}px fps={fps}" + (f" reason={details}" if details else ""))
        print(line, flush=True)
        results.append((name, status, code, wall, marks, mean, fps, details, command))

    report = ["# BeaconBench release smoke", "", f"Executable: `{exe}`",
              f"SHA-256: `{digest}`", f"Baseline: `{BASELINE}`", "",
              "| Run | Result | Exit | Wall s | Targets | Mean px | FPS | Detail |",
              "| --- | --- | ---: | ---: | --- | ---: | ---: | --- |"]
    for name, status, code, wall, marks, mean, fps, details, _ in results:
        report.append(f"| {name} | {status} | {code} | {wall:.2f} | {marks} | {mean} | {fps} | {details.replace('|', '/')} |")
    report.extend(("", "## Commands", ""))
    for name, _, _, _, _, _, _, _, command in results:
        report.append(f"- `{name}`: `{' '.join(command)}`")
    path = outdir / "release_smoke.md"
    path.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"SHA256={digest} REPORT={path}")
    return 1 if any(row[1] == "FAIL" for row in results) else 0


if __name__ == "__main__":
    sys.exit(main())
