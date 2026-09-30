#!/usr/bin/env python3
"""
The one command. Run this before opening a pull request.

    python verify.py

It runs everything CI runs, in the same order, and prints PASS or FAIL per check.
If it is green locally it will be green in CI, because CI calls this same file.

Extra flags, mostly for CI:
    --fps-floor N      minimum acceptable FPS in any scenario (default 20, ISRO's target)
    --lane b|c         also check you only touched directories your lane owns
    --base REF         git ref to diff against for the lane check (default origin/main)
    --update-baseline  rewrite baseline/scenario_baseline.json from this run.
                       Only lane A does this, and only deliberately.

Why exact comparison works: the simulation is seeded and deterministic. The same eleven
scenarios produced identical error values on Windows and on an Ubuntu CI runner on
2026-09-18, to the last decimal place. So any drift at all is a real change, not noise.
FPS is the one exception and is checked against a floor, not an exact value.
"""

import argparse
import ast
import concurrent.futures
import dataclasses
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CORE = ROOT / "core"
BASELINE = ROOT / "baseline" / "scenario_baseline.json"

# Runtime imports allowed in shipped code. Adding to this list changes what we are
# allowed to say, so it is a conversation, not a commit.
#
# The list below is about third-party packages. Modules inside this repository are local
# and are skipped further down; that rule used to recognise a package at the root and a
# file beside the importer, but not a module at the root imported from a subdirectory,
# which is what `core/test_scenario_io.py` importing `verify` is. Widened on 2026-09-21 to
# cover it. It permits nothing that is not already in this repository.
#
# "av" was added by TASK-A5 on 2026-09-21, deliberately and with the claim corrected
# everywhere rather than quietly widened. Benchmark Performance-2 is 30% of the marks
# and supplies .mp4 files; NumPy and Pillow cannot decode video, so the choice was a
# decoder or a zero in that band. PyAV links its own ffmpeg (69.9 MB) instead of calling
# a system one, which matters because the finale is offline at a nodal centre where
# ffmpeg will not be on the PATH. It is imported inside a function in core/video_io.py
# and nowhere else, so the tracking path and all eleven simulated scenarios still run
# with nothing but NumPy and Pillow installed.
#
# What we can no longer say: "NumPy and Pillow only".
# What is still true, and is the part that carried the argument: no GPU, no cloud, no
# internet, no external dataset, no downloaded model.
ALLOWED_THIRD_PARTY = {"numpy", "PIL", "av"}
# Lane B may add exactly one UI toolkit. tkinter ships with Python and needs nothing.
ALLOWED_GUI = {"tkinter"}
# Analysis-time only, never on the tracking path. matplotlib draws the acquisition CDF
# inside a try block in core/acquisition_cdf.py and the script runs without it, so it
# does not contradict the runtime claim. Do not import these outside a guarded block.
ANALYSIS_ONLY = {"matplotlib"}

BANNED_ANYWHERE = {
    "requests", "urllib", "urllib3", "httpx", "aiohttp", "socket",
    "torch", "tensorflow", "jax", "cupy",
}

LANE_DIRS = {
    "a": None,                   # lane A owns everything
    "b": {"gui", "packaging"},
    "c": {"reporting", "docs"},
}

# Lanes B and C may also add notes to task files. Everything else outside their own
# directories is off limits, including every file at the repository root.
#
# This is deliberately strict, and the reason is concrete. An earlier version treated all
# root files as shared. A test branch on lane B then edited verify.py so that the "7 of 11"
# check always passed, and this script reported PASS on all 12 checks. A lane that can edit
# the thing that checks it is not being checked. So: verify.py, CLAUDE.md, AGENTS.md,
# CONTRIBUTING.md, TASKS.md, README.md, the CI workflows, core/ and baseline/ are lane A's.
ALSO_WRITABLE = {"tasks"}

SCEN_RE = re.compile(
    r"^(?P<name>.+?)\s{2,}"
    r"acq\s+(?P<acq>[\d.]+|None)s?\s+"
    r"err\s+(?P<err>[\d.]+)px\s+"
    r"\(p95\s+(?P<p95>[\d.]+),\s+max\s+(?P<max>[\d.]+)\)\s+"
    r"loss\s+(?P<loss_visible>[\d.]+|None)%\s+\((?P<loss>[\d.]+)%\)\s+"
    r"reacq\s+(?P<reacq_reappear>[\d.]+|None)s\s+\((?P<reacq>[\d.]+|None)s?\)\s+"
    r"(?P<fps>[\d.]+)\s+FPS\s+"
    r"sat\s+(?P<sat>[\d.]+)%\s+"
    r"\[(?P<met>\d)/5\]"
)

# Compared exactly. Every one of these reproduced to the last decimal across Windows and
# an Ubuntu CI runner, and across a loaded and an unloaded machine. FPS is deliberately
# absent, and so is the printed 5-target count, because both move with machine speed.
EXACT_FIELDS = ["acq", "err", "p95", "max", "loss", "reacq", "sat", "det_met"]
# TASK-A24's two measures, which the verdict scores: target loss on the frames where the beacon
# is visible, and re-acquisition from its reappearance after the forced blackout. "loss" and
# "reacq" above stay the strict ones, byte for byte.
EXACT_FIELDS += ["loss_visible", "reacq_reappear"]
NEW_FIELDS = ("loss_visible", "reacq_reappear")

# ISRO's five targets. The first four are machine-independent; throughput is not, so it is
# scored separately rather than folded into a count that then looks non-deterministic.
DETERMINISTIC_TARGETS = 4

# The published headline: scenarios in the grid meeting all four deterministic targets.
# Counted on the pair the verdict scores since TASK-A24, loss on visible frames and re-acquisition
# from reappearance (Nilay, 2026-09-28: "11 of 12, strict beside"): 12 of 12 since TASK-A28's low-light mode
# (11 before it), 11 of 12 counting the forced blackout (10 before).
HEADLINE = 12


def det_met(s):
    """How many of ISRO's four machine-independent targets this scenario meets.

    Loss and re-acquisition are scored as core's verdict() scores them since TASK-A24: on the
    frames where the beacon is visible and from its reappearance, and on the strict values only
    for a run that has neither (core/fsoc_spike.py, scored_loss and scored_reacq).
    """
    loss = s["loss"] if s.get("loss_visible") is None else s["loss_visible"]
    reacq = s["reacq"] if s.get("reacq_reappear") is None else s["reacq_reappear"]
    n = 0
    n += bool(s["acq"] is not None and s["acq"] <= 2.0)
    n += bool(s["err"] <= 10.0)
    n += bool(loss < 5.0)
    n += bool(reacq is None or reacq <= 1.0)
    return float(n)


def det_met_strict(s):
    """det_met on the strict pair: loss over all frames and re-acquisition from the loss declaration.
    Since TASK-A24 the compound worst case passes on the scored pair and is published as failing on
    this one (strict loss 5.83%), so the boundary check reads it here."""
    return det_met({**s, "loss_visible": None, "reacq_reappear": None})


results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if detail and not ok:
        for line in str(detail).splitlines():
            print(f"        {line}")
    return ok


def run_scenarios():
    print("\n[1/7] running the 11 disturbance scenarios")
    t0 = time.time()
    proc = subprocess.run(
        [sys.executable, "fsoc_spike.py"],
        cwd=CORE, capture_output=True, text=True, timeout=1800,
    )
    elapsed = time.time() - t0
    if proc.returncode != 0:
        check("scenario suite runs", False, proc.stderr[-2000:])
        return None, elapsed
    check("scenario suite runs", True)
    return proc.stdout, elapsed


def parse(out):
    scen = {}
    for line in out.splitlines():
        m = SCEN_RE.match(line.rstrip())
        if m:
            d = m.groupdict()
            name = d.pop("name").strip()
            s = {k: (None if v == "None" else float(v)) for k, v in d.items()}
            for k in NEW_FIELDS:    # after the strict fields, so the committed file only gains lines
                s[k] = s.pop(k)
            s["det_met"] = det_met(s)
            scen[name] = s
    return scen


def compare_to_baseline(scen):
    print("\n[2/7] comparing every scenario against the committed baseline")
    if not BASELINE.exists():
        return check("baseline exists", False,
                     f"{BASELINE} is missing. Lane A regenerates it with --update-baseline.")
    base = json.loads(BASELINE.read_text())["scenarios"]

    missing = sorted(set(base) - set(scen))
    added = sorted(set(scen) - set(base))
    ok = check("same set of scenarios", not missing and not added,
               f"missing: {missing}\nunexpected: {added}")

    drift = []
    for name, want in base.items():
        got = scen.get(name)
        if not got:
            continue
        for f in EXACT_FIELDS:
            if want.get(f) != got.get(f):
                drift.append(f"{name}: {f} baseline={want.get(f)} now={got.get(f)}")
    ok &= check(
        "no measured value moved", not drift,
        "\n".join(drift[:20]) + (
            "\n\nThese numbers are deterministic, so a change here is a real change.\n"
            "If you moved it on purpose, say so in the PR and update the baseline in the\n"
            "same PR. Never update the baseline to silence this." if drift else ""),
    )
    return ok


def check_claims(scen, out, fps_floor, enforce_fps):
    print("\n[3/7] checking the claims the deck makes")

    grid = [n for n in scen if "prerendered" not in n]
    passed = sum(1 for n in grid if scen[n]["det_met"] == DETERMINISTIC_TARGETS)
    # 7 of 11 until TASK-A11, which added the annexure's linear platform motion as a twelfth
    # scenario and a tracker change that let it and salt and pepper 10% meet all four; 9 of 12
    # until TASK-A19, whose white-jitter trigger let "jitter 20px/frame (max)" meet all four.
    check(f"headline is {HEADLINE} of {len(grid)}", passed == HEADLINE,
          f"got {passed} of {len(grid)}")

    ext = next((v for k, v in scen.items() if "prerendered" in k), None)
    check("external frame source path ran (30% of ISRO's marks)", ext is not None)
    if ext:
        check("external frame source meets every accuracy target",
              ext["det_met"] == DETERMINISTIC_TARGETS, f"got {ext['det_met']}/4")
        check("external frame source error under 10 px", ext["err"] <= 10.0,
              f"got {ext['err']} px")

    worst = next((v for k, v in scen.items() if "WORST CASE" in k), None)
    check("published failure boundary still reported", worst is not None,
          "The compound worst case is supposed to appear and to fail. If it vanished, the\n"
          "disturbances stopped being applied; that is not an improvement.")
    if worst:
        check("boundary still fails, as published",
              det_met_strict(worst) < DETERMINISTIC_TARGETS,
              f"worst case now meets {det_met_strict(worst)}/4 on the strict pair, so it stopped being "
              "the worst case")

    # Throughput. ISRO's target is 20 FPS. This is the one number that moves with machine
    # speed and background load, so locally it is reported and not enforced; CI runs on a
    # quiet machine and enforces it. Either way the numbers are always printed, because a
    # slow result is a task and a hidden one is a defect.
    fps = {k: v["fps"] for k, v in scen.items()}
    lo, hi = min(fps.values()), max(fps.values())
    slow = {k: v for k, v in fps.items() if v < fps_floor}
    print(f"        throughput this run: {lo:.1f} to {hi:.1f} FPS, ISRO target 20")
    if enforce_fps:
        check(f"every scenario at or above {fps_floor} FPS", not slow,
              json.dumps(slow, indent=2))
    elif slow:
        print(f"  WARN  {len(slow)} scenario(s) under {fps_floor} FPS on this machine: "
              f"{', '.join(sorted(slow))}")
        print("        Not failing the run: throughput depends on machine load. Close other")
        print("        programs and re-run if you want a clean number. CI enforces it.")
        print("        Report the number you measured in the pull request either way.")


def check_imports():
    print("\n[4/7] checking dependencies against the allowlist")
    offenders = []
    for py in sorted(ROOT.rglob("*.py")):
        rel = py.relative_to(ROOT)
        if ".venv" in rel.parts or "venv" in rel.parts:
            continue
        try:
            tree = ast.parse(py.read_text(encoding="utf-8"))
        except SyntaxError as e:
            offenders.append(f"{rel}: will not parse: {e}")
            continue
        mods = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                mods |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                mods.add(node.module.split(".")[0])
        for m in mods:
            if m in BANNED_ANYWHERE:
                offenders.append(f"{rel}: imports '{m}', which is banned "
                                 f"(no network, no GPU frameworks)")
            elif m in ALLOWED_THIRD_PARTY or m in ALLOWED_GUI or m in ANALYSIS_ONLY:
                continue
            elif (ROOT / m).exists() or (py.parent / f"{m}.py").exists() \
                    or (ROOT / f"{m}.py").exists():
                continue  # local module: a package at the root, a sibling, or a root module
            elif m in sys.stdlib_module_names:
                continue
            else:
                offenders.append(f"{rel}: imports '{m}', not on the allowlist "
                                 f"{sorted(ALLOWED_THIRD_PARTY | ALLOWED_GUI)}")
    check("no unapproved or banned imports", not offenders, "\n".join(offenders[:20]))


def check_agent_files_match():
    """CLAUDE.md and AGENTS.md must stay byte-identical.

    Claude Code auto-loads CLAUDE.md, Codex and others auto-load AGENTS.md. Keeping two
    copies means whichever tool a teammate uses finds the protocol; letting them drift
    means half the team silently follows an older one.
    """
    a, b = ROOT / "CLAUDE.md", ROOT / "AGENTS.md"
    if not a.exists() or not b.exists():
        return check("CLAUDE.md and AGENTS.md both exist", False,
                     f"CLAUDE.md: {a.exists()}, AGENTS.md: {b.exists()}. "
                     "Both are needed so the protocol loads whatever tool is used.")
    same = a.read_bytes().replace(b"\r\n", b"\n") == b.read_bytes().replace(b"\r\n", b"\n")
    check("CLAUDE.md and AGENTS.md are identical", same,
          "They have drifted. One tool would load a different protocol from the other.\n"
          "Copy one over the other: cp CLAUDE.md AGENTS.md")


def check_compiles():
    print("\n[5/7] compiling every file")
    proc = subprocess.run([sys.executable, "-m", "compileall", "-q", str(ROOT)],
                          capture_output=True, text=True)
    check("everything compiles", proc.returncode == 0,
          (proc.stdout + proc.stderr)[-2000:])


# Every command README.md and docs/user-manual.md tell a person to run, and how this check
# runs it. On 2026-09-23 an audit found two documented commands that crashed at HEAD,
# `python -m core.scenario_io --run` and `python ai_scorer.py`, with every check green: each
# had a test of some other path and none of the one people run. So this runs them all.
#
# The key is the command as the documentation writes it. A value is either the reason it is
# not run here, or a list of runs: (directory, arguments, expect, needs). `expect` is text
# stdout must contain, or, for a command that prints nothing, a "{tmp}/..." file it must
# write. `needs` is None, "av" or "display"; a run whose need is absent is skipped, loudly.
# "{tmp}" becomes a directory holding a 2 s scenario file and, when av is installed, a 1 s
# video. Slow scripts run with --quick, which runs the same code on the smallest input and
# writes nothing. Every flag the documentation shows must appear in some run, or in
# NOT_RUN_FLAGS with its reason, so a newly documented command or flag cannot escape.
DOCUMENTED_IN = ("README.md", "docs/user-manual.md")
DOC_COMMAND_RE = re.compile(
    r"(?<![\w-])(?:python3?|py(?:\s+-3(?:\.\d+)?)?)\s+(-m\s+[\w.]+|-c|[\w./-]+\.py)([^`\n|]*)")
SMOKE = {
    "verify.py": "this is the check",
    "fsoc_spike.py": "check [1/7] runs it in full",
    "-m venv": "environment setup, not this software",
    "-m pip": "environment setup, not this software",
    "-c": "an environment check typed by hand, not this software",
    "-m core.bench": [(".", ["-m", "core.bench", "--plugin", "core", "--scenario", "11", "--starts", "1", "--out", "{tmp}/bench"], "", None)],
    "-m core.scenario_io": [(".", ["-m", "core.scenario_io", "--run", "{tmp}/short.json"],
                             "error mean", None),
                            (".", ["-m", "core.scenario_io", "--check", "scenarios"],
                             "12 of 12 identical", None)],
    "atmosphere_scales.py": [("core", ["atmosphere_scales.py"], "sensor", None)],
    "test_finite_screen.py": [("core", ["test_finite_screen.py", "--quick"],
                              "finite-screen test", None)],
    "test_learned_in_loop.py": [("core", ["test_learned_in_loop.py"], "learned-in-loop checks passed",
                                 None)],
    "tune_subharmonics.py": [("core", ["tune_subharmonics.py", "--quick"],
                              "closest to unity", None)],
    "scintillation_run.py": [("core", ["scintillation_run.py", "--quick"], "Rytov", None)],
    "multi_target_run.py": [("core", ["multi_target_run.py", "--quick"], "wrong target", None)],
    "ai_scorer.py": [("core", ["ai_scorer.py", "--quick"], "quick run: nothing written", None)],
    "wide_fov_acquisition.py": [("core", ["wide_fov_acquisition.py", "--quick"], "search FOV",
                                 None)],
    "acquisition_cdf.py": [("core", ["acquisition_cdf.py", "--quick"], "within 2 s", None)],
    "annexure_default.py": [("core", ["annexure_default.py", "--quick"], "quick run: nothing written",
                             None)],
    "scorecard.py": [("core", ["scorecard.py", "--quick"],
                      "quick run: 3 s runs with the blackout at 1.5 s on tuning seed 0", None)],
    "envelope.py": [("core", ["envelope.py", "--quick"],
                     "quick run: 1 cell, 1 seed, 3 s run with the blackout at 1.5 s on tuning "
                     "seed 0", None)],
    "platform_boundary.py": [("core", ["platform_boundary.py", "--quick"], "holds", None)],
    "random_motion.py": [("core", ["random_motion.py", "--quick"], "tune seeds", None)],
    "random_motion_hypotheses.py": [("core", ["random_motion_hypotheses.py", "--quick"],
                                    "reflect", None)],
    "video_roundtrip.py": [("core", ["video_roundtrip.py", "--quick"], ".mp4 H.264", "av")],
    "fullscreen_video.py": [("core", ["fullscreen_video.py", "--quick"], "first 10 locked frames",
                             "av")],
    "shape_motion_results.py": [("core", ["shape_motion_results.py", "--quick"],
                                 "The Gaussian remains ours", None)],
    "make_evidence.py": [("core", ["make_evidence.py", "--quick"], "quick run", None)],
    "reporting/performance_log.py": [
        (".", ["reporting/performance_log.py", "--only", "baseline", "--outdir", "{tmp}/o1"],
         "wrote ", None),
        (".", ["reporting/performance_log.py", "--scenario", "{tmp}/short.json",
               "--outdir", "{tmp}/o2"], "wrote ", None),
        (".", ["reporting/performance_log.py", "--video", "{tmp}/short.mp4",
               "--outdir", "{tmp}/o3"], "wrote ", "av")],
    "gui/main.py": [(".", ["gui/main.py", "--scenario", "0", "--exit-on-complete",
                           "--outdir", "{tmp}/o4"], "{tmp}/o4/performance_log.json",
                    "display")],
    "docs/check_provenance.py": [(".", ["docs/check_provenance.py"], "RESULT: PASS", None),
                                 (".", ["docs/check_provenance.py", "--self-test"], "ok", None)],
    "docs/page_count.py": [(".", ["docs/page_count.py"], "RESULT: PASS", None)],
    # Not in the documents a person follows: the freeze table's own check, run here so a merge
    # that moves a cited line fails CI instead of passing unseen (it happened twice on Mon 28).
    "docs/submission/check_freeze.py": [
        (".", ["docs/submission/check_freeze.py"], "RESULT: PASS", None),
        (".", ["docs/submission/check_freeze.py", "--self-test"], "self-test: PASS", None)],
}
NOT_RUN_FLAGS = {("gui/main.py", "--no-autostart"): "opens a window and waits for a person"}


def documented_commands():
    """{command: set of flags} for every `python ...` in the documents a person follows."""
    found = {}
    for doc in DOCUMENTED_IN:
        text = (ROOT / doc).read_text(encoding="utf-8")
        # A command continued onto the next line keeps its flags there, so join first.
        text = re.sub(r"[\\^]\n\s*", " ", text)
        for line in text.splitlines():
            for m in DOC_COMMAND_RE.finditer(line):
                rest = m.group(2).split("#")[0]
                found.setdefault(" ".join(m.group(1).split()), set()).update(
                    re.findall(r"(?<!\S)--[\w-]+", rest))
    return found


def _missing_prerequisite(needs):
    if needs == "av":
        from core.video_io import decoder_available
        return None if decoder_available() else "the av package is not installed"
    if needs == "display":
        try:
            import tkinter
        except ImportError:
            return "tkinter is not installed"
        if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
            return "no display to open a window on"
    return None


def _smoke(cwd, args, expect, tmp):
    args = [a.replace("{tmp}", tmp) for a in args]
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable] + args, cwd=ROOT / cwd, capture_output=True,
                           text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return time.time() - t0, "timed out after 300 s"
    bad = None
    if p.returncode != 0 or "Traceback" in p.stderr:
        bad = f"exit {p.returncode}\n{p.stderr.strip()[-1500:]}"
    elif expect.startswith("{tmp}"):
        f = Path(expect.replace("{tmp}", tmp))
        if not f.is_file() or f.stat().st_size == 0:
            bad = f"exit 0 but it did not write {f.name}"
    elif expect not in p.stdout:
        bad = f"exit 0 but stdout lacks {expect!r}:\n{p.stdout.strip()[-800:]}"
    return time.time() - t0, bad


def check_documented_commands():
    print("\n[6/7] running every command the README and user manual document")
    problems = []
    for cmd, flags in sorted(documented_commands().items()):
        entry = SMOKE.get(cmd)
        if entry is None:
            problems.append(f"documented but not in verify.py's SMOKE list: python {cmd}")
            continue
        if isinstance(entry, str):
            continue
        exercised = {a for _, args, _, _ in entry for a in args}
        for fl in sorted(flags - exercised):
            if (cmd, fl) not in NOT_RUN_FLAGS:
                problems.append(f"documented flag never exercised: python {cmd} {fl}")
    if problems:
        return check("every documented command runs", False, "\n".join(problems))

    import core.fsoc_spike as fs
    from core.scenario_io import dump

    runs, skipped = [], []
    for cmd, entry in SMOKE.items():
        if isinstance(entry, str):
            print(f"       not run  python {cmd}: {entry}")
            continue
        for cwd, args, expect, needs in entry:
            why = _missing_prerequisite(needs)
            label = "python " + " ".join(args)
            if why:
                skipped.append(label)
                print(f"       SKIPPED  {label}: {why}")
            else:
                runs.append((label, cwd, args, expect))

    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        sc = dataclasses.replace(fs.scenarios()[0], duration_s=2.0)
        dump(sc, Path(tmp) / "short.json")
        if _missing_prerequisite("av") is None:
            from core.video_io import write_gray_mp4
            src = fs.SceneFrameSource(sc)
            write_gray_mp4(Path(tmp) / "short.mp4",
                           [src.frame(i * fs.DT, 0.0, 0.0) for i in range(30)])
        with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
            done = list(ex.map(lambda r: (r[0],) + _smoke(r[1], r[2], r[3], tmp), runs))
    for label, secs, bad in done:
        print(f"       {secs:5.1f} s  {'FAIL' if bad else 'ok  '}  {label}")
    failed = [f"{label}: {bad}" for label, _, bad in done if bad]
    print(f"       {len(done)} runs in {time.time() - t0:.1f} s wall, "
          f"{len(skipped)} skipped with the reason printed above")
    check("every documented command runs", not failed, "\n\n".join(failed))


def check_lane(lane, base_ref):
    print(f"\n[7/7] checking lane {lane.upper()} stayed inside its own directories")
    lane = lane.lower()
    if lane not in LANE_DIRS:
        return check("lane is known", False, f"lane must be one of {sorted(LANE_DIRS)}")
    allowed = LANE_DIRS[lane]
    if allowed is None:
        return check("lane A owns the whole repository", True)

    proc = subprocess.run(["git", "diff", "--name-only", f"{base_ref}...HEAD"],
                          cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        return check("lane boundary could be determined", False,
                     f"git diff against {base_ref} failed, so the boundary was NOT checked:\n"
                     f"{proc.stderr.strip()}\n"
                     "Fetch the base ref and re-run. A check that cannot run is not a pass.")

    writable = allowed | ALSO_WRITABLE
    trespass = [f for f in proc.stdout.split() if f.split("/")[0] not in writable]

    check(f"lane {lane.upper()} touched only {sorted(allowed)}", not trespass,
          "\n".join(trespass[:20]) + (
              "\n\nEverything at the repository root belongs to lane A, including this\n"
              "script, CLAUDE.md, AGENTS.md, CONTRIBUTING.md, TASKS.md and README.md.\n"
              "If you needed something another lane owns, open an issue naming the exact\n"
              "call or value. Do not edit across lanes, and never edit the checker."
              if trespass else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fps-floor", type=float, default=20.0)
    ap.add_argument("--enforce-fps", action="store_true",
                    help="fail on the FPS floor instead of warning. CI passes this.")
    ap.add_argument("--lane", default=None)
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--update-baseline", action="store_true")
    a = ap.parse_args()

    print("=" * 72)
    print("BeaconBench verification")
    print("=" * 72)

    out, elapsed = run_scenarios()
    if out is None:
        print("\nRESULT: FAIL (the suite did not run, nothing else was checked)")
        return 1

    scen = parse(out)
    if not scen:
        print("\nRESULT: FAIL (could not parse any scenario line from the output)")
        return 1
    print(f"       parsed {len(scen)} scenarios in {elapsed:.1f}s")

    if a.update_baseline:
        # The committed file carries no throughput: FPS is null and the printed 5-target
        # count ("met", which includes FPS) is absent, because both move with machine load.
        # This writer used to put both in, so every re-baseline would have committed this
        # machine's speed as if it were a result. Found by TASK-A11's relabel.
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(json.dumps(
            {"generated": time.strftime("%Y-%m-%d"),
             "note": "Exact per-scenario values. det_met counts ISRO's four "
                     "machine-independent targets (acquisition, error, loss, "
                     "re-acquisition). Throughput is excluded on purpose: it moves with "
                     "machine load and is checked against a floor.",
             "scenarios": {name: {**{k: v for k, v in s.items() if k != "met"}, "fps": None}
                           for name, s in scen.items()}}, indent=2) + "\n")
        print(f"\nbaseline rewritten: {BASELINE}")
        return 0

    compare_to_baseline(scen)
    check_claims(scen, out, a.fps_floor, a.enforce_fps)
    check_imports()
    check_agent_files_match()
    check_compiles()
    check_documented_commands()
    if a.lane:
        check_lane(a.lane, a.base)

    failed = [n for n, ok, _ in results if not ok]
    print("\n" + "=" * 72)
    if failed:
        print(f"RESULT: FAIL  ({len(failed)} of {len(results)} checks failed)")
        for n in failed:
            print(f"  - {n}")
        print("\nDo not open the pull request until this is green.")
        return 1
    print(f"RESULT: PASS  (all {len(results)} checks)")
    print("\nSafe to open the pull request. Paste this output into the description.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
