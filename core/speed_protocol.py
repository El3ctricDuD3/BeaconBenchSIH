"""TASK-A18: the pre-registered timing protocol for the 2000 x 2000 video path, as one command.

    python core/speed_protocol.py            # the protocol: 3 runs, main against BRANCH_REF
    python core/speed_protocol.py --quick    # SMOKE: seed 11 only, 1 run, 1 pass; never quoted

tasks/TASK-A18.md states the rules and was committed with this file, before any run of it; so were
its amendments of Mon 28 Sept to sections 4.1, 4.2 and 4.4 (the blind review of #67). The
constants below are those rules; none may change once a result has been seen. It:

1. extracts two arms from git into a temporary folder, `main` at d8579dc and `branch` pinned at
   BRANCH_REF, this PR's last commit that changes measured code, so both run committed code from
   clean trees and a run from main after other merges still times this PR's code only;
2. checks the ten report videos against the SHA-256 pinned below;
3. before each run, waits for a quiet machine: AC power, battery saver off, power mode and plan
   read, no other python process doing work, and 60 s of CPU load averaging under 10%;
4. times each video in both arms back to back, the order alternating from video to video and
   run to run, each arm in a fresh process running its own fullscreen_video.measure() and
   summarise() exactly as fullscreen_video.py does (3 passes, median);
5. applies the void rules per invocation, checks every tracking field against the A10 baseline,
   saves every number, void ones included, to one JSON file after every invocation, and prints
   no timing number before the figures at the end.

An execution counts once its first invocation returns, and is then entered in LEDGER. While the
ledger holds one, the runner refuses to start unless given --restart N --reason "<why>", allowed
once and only after an execution that stopped part way; N and the reason are recorded. --quick
never counts and never reads the ledger, so a smoke cannot block the protocol.

Windows only: the machine state is read through the Windows API. stdlib only here; the arms need
numpy and av, as fullscreen_video.py does. Exit codes: 0 done (three valid runs, or a smoke that
ran end to end); 1 ended without three valid runs (no figure); 2 a tracking field differed (no
figure); 3 blocked, the machine never reached the required state (the message says whether any
invocation had returned: if none had, this execution does not count, so run the command again);
4 stopped part way by Ctrl+C or an error (the run in progress saved, every number void, and the
message says whether the execution counts); 5 refused before starting (the restart rule, or the
output file exists). A hard kill cannot be caught: the file then holds every invocation that
returned, so at most the one in progress is lost.
"""

import argparse
import ctypes
import hashlib
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import traceback
import uuid
import zipfile
from collections import deque
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---- the pre-registered rules (tasks/TASK-A18.md); do not edit after a result is seen ----
MAIN_REF = "d8579dc20f5d4289375dc5f4a49d0ffc860b7eb3"
BRANCH_REF = "a216507baed06ff96f2727c482e2940f8e1c3b6c"   # 4.2 as amended: the D1 fix, pinned
SEEDS = (11, 12, 13, 14, 15)
W, H, DURATION_S, CRF = 2000, 2000, 10.0, 23
RUNS, PASSES = 3, 3
IDLE_WINDOW_S, IDLE_LOAD_PCT, IDLE_WAIT_S = 60, 10.0, 15 * 60   # R1, before every run
PAIR_WINDOW_S, PAIR_WAIT_S = 5, 5 * 60                          # R2, before every pair
OTHER_LOAD_PCT = 10.0      # V3: CPU used by everything but the measurement, share of all CPUs
PY_BUSY_S = 0.5            # R1, R2, V4: CPU seconds that make another python process "working"
SPREAD = 0.25              # V5: the 3 passes' end-to-end FPS range over their median (A10's rule)
PAIR_RERUNS, RUN_PAIR_RERUNS, RUN_REPLACEMENTS = 2, 6, 2
RESTARTS = 1               # 4.4 as amended: one restart in all, only after a stopped execution
LEDGER = ROOT.parent / "a9-measurements" / "a18-protocol-executions.jsonl"   # counted executions
TARGET_FPS, MARGIN_FPS = 20.0, 25.0
MP4_SHA256 = {
    (11, False): "e3ffe83738ac6fb3551a9375d84df584fa285b73ac4ac3377e005403e286bb55",
    (12, False): "6a1d83f0c50354cc83e57d0aea31191e63e1615dcce4809953af31e0294dd6eb",
    (13, False): "34427cf9d068a74a51bfb307fd813963548d3b0637b47882935505c4b6229179",
    (14, False): "f0f19e545cbb3cd3e505e9fd0c74f28a1a5ae650c47073505732076954791c3f",
    (15, False): "97ddbdb9998ba9b96047bd31a2160e8629906630d79f9afecdb51868eac185ab",
    (11, True): "0b03f5858ea1a8ef451cedda474843a139ed6d4b953f669934c873c56f256cb7",
    (12, True): "2fac4f14c0f31bc4113efd2a484c2a4269244f8f782dc76e83aa93dc35b63d06",
    (13, True): "51d9585869be759daada1dc07711f8010951ec1d748229192d046e3bc75e074f",
    (14, True): "3ec8af392985b861f637880586838a7d289039565c79cc85c40956603e2ed1e8",
    (15, True): "2498466d25020331e356c341be0bb7dbf6fa097d6edce1ede318e48b093442d8",
}
TRUTH_SHA256 = "701c71a1f236851665c7308ea4f64ca469b83622f02e76c4de98d68e831f6d08"  # all ten
TIMING = {"end_to_end_fps", "detect_track_fps", "decode_ms_per_frame", "timing_passes"}
MODES = {"961cc777-2547-4f9d-8174-7d86181b8a7a": "best power efficiency",
         "00000000-0000-0000-0000-000000000000": "balanced",
         "3af9b8d9-7c97-431d-ad78-34a8bfea439f": "better performance",
         "ded574b5-45a0-4f42-8737-46345c09c238": "best performance"}
PLANS = {"381b4222-f694-41f0-9685-ff5bb260df2e": "Balanced",
         "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": "High performance",
         "a1841308-3541-4fab-bc81-f71556f20b4a": "Power saver",
         "e9a42b02-d5df-448d-aa00-03f14749eb61": "Ultimate performance"}


def video_name(seed, dropout):
    return f"fullscreen-{W}x{H}-seed{seed}-{DURATION_S:g}s-crf{CRF}{'-dropout' if dropout else ''}.mp4"


# ---- the measurement, in a fresh process with one arm's core/ first on the path ----
def drive(arm, seed, dropout, passes, videos, out):
    """fullscreen_video.main()'s per-video body, for one video, from the arm's own code."""
    sys.path.insert(0, str(arm))
    import numpy as np

    import core.fullscreen_video as fv
    assert Path(fv.__file__).resolve().is_relative_to(Path(arm).resolve()), fv.__file__
    path = Path(videos) / video_name(seed, dropout)
    assert path.is_file() and path.with_suffix(".truth.json").is_file(), path  # never re-encode
    fv.SCENE["seed"] = seed
    sc = fv.scenario(W, H, dropout, DURATION_S)
    truths = fv.make_video(sc, path, CRF, reuse=True)
    runs = [fv.measure(path, sc, truths) for _ in range(passes)]
    rows = runs[0][0]
    assert all([r["err"] for r in x] == [r["err"] for r in rows] for x, _ in runs), "not deterministic"
    timing = {k: float(np.median([tm[k] for _, tm in runs])) for k in runs[0][1]}
    row = {"width": W, "height": H, "dropout": dropout, **fv.summarise(rows, timing),
           "timing_passes": [{k: round(v, 3) for k, v in tm.items()} for _, tm in runs]}
    Path(out).write_text(json.dumps({"row": row, "numpy": np.__version__, "av": fv.decoder_version(),
                                     "fullscreen_video": str(fv.__file__)}), encoding="utf-8")


# ---- machine state through the Windows API ----
class FILETIME(ctypes.Structure):
    _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


class GUID(ctypes.Structure):
    _fields_ = [("b", ctypes.c_ubyte * 16)]


class PPI(ctypes.Structure):   # PROCESSOR_POWER_INFORMATION
    _fields_ = [(n, wintypes.ULONG) for n in
                ("Number", "MaxMhz", "CurrentMhz", "MhzLimit", "MaxIdleState", "CurrentIdleState")]


K32 = ctypes.WinDLL("kernel32", use_last_error=True) if os.name == "nt" else None
if K32:
    K32.OpenProcess.restype = wintypes.HANDLE
    K32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    K32.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(FILETIME),) * 4
    K32.CloseHandle.argtypes = (wintypes.HANDLE,)
    K32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    K32.Process32FirstW.argtypes = K32.Process32NextW.argtypes = (
        wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W))


def _s(ft):
    return ((ft.hi << 32) | ft.lo) * 1e-7


def system_times():
    """(all CPUs' seconds, busy seconds) since boot, summed over every logical CPU."""
    idle, kern, user = FILETIME(), FILETIME(), FILETIME()
    if not K32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user)):
        raise OSError(ctypes.get_last_error(), "GetSystemTimes")
    total = _s(kern) + _s(user)          # kernel time includes idle time
    return total, total - _s(idle)


def handle_cpu_s(handle):
    t = [FILETIME() for _ in range(4)]
    if not K32.GetProcessTimes(handle, *[ctypes.byref(x) for x in t]):
        return None
    return _s(t[2]) + _s(t[3])


def pid_cpu_s(pid):
    h = K32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        return handle_cpu_s(h)
    finally:
        K32.CloseHandle(h)


def processes():
    snap = K32.CreateToolhelp32Snapshot(0x2, 0)   # TH32CS_SNAPPROCESS
    if snap in (None, wintypes.HANDLE(-1).value):
        raise OSError(ctypes.get_last_error(), "CreateToolhelp32Snapshot")
    e, out = PROCESSENTRY32W(), {}
    e.dwSize = ctypes.sizeof(e)
    try:
        ok = K32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out[e.th32ProcessID] = (e.szExeFile, e.th32ParentProcessID)
            ok = K32.Process32NextW(snap, ctypes.byref(e))
    finally:
        K32.CloseHandle(snap)
    return out


def other_pythons():
    """{pid: CPU seconds} for every python process outside this runner's own process tree."""
    procs, me = processes(), os.getpid()
    mine = {me}
    grew = True
    while grew:                                    # descendants: the measurement processes
        new = {p for p, (_, pp) in procs.items() if pp in mine and p not in mine}
        grew, mine = bool(new), mine | new
    p = procs.get(me, ("", None))[1]
    while p in procs and p not in mine:            # ancestors: whatever started the runner
        mine.add(p)
        p = procs[p][1]
    return {p: pid_cpu_s(p) for p, (name, _) in procs.items()
            if name.lower().startswith("python") and p not in mine}


def python_work(a, b):
    """Other python processes that used more than PY_BUSY_S of CPU between snapshots a and b."""
    out = {}
    for pid, cpu in b.items():
        used = None if cpu is None else cpu - (a.get(pid) or 0.0)
        if used is not None and used > PY_BUSY_S:
            out[str(pid)] = round(used, 2)
    return out


def power_mode():
    out = {"plan": "unreadable", "mode": "unreadable"}
    try:
        pp = ctypes.WinDLL("powrprof")
        ptr = ctypes.POINTER(GUID)()
        if pp.PowerGetActiveScheme(None, ctypes.byref(ptr)) == 0:
            g = str(uuid.UUID(bytes_le=bytes(ptr.contents.b)))
            K32.LocalFree(ptr)
            out["plan"] = f"{PLANS.get(g, 'unnamed')} {g}"
        g = GUID()
        if hasattr(pp, "PowerGetEffectiveOverlayScheme") and \
                pp.PowerGetEffectiveOverlayScheme(ctypes.byref(g)) == 0:
            g = str(uuid.UUID(bytes_le=bytes(g.b)))
            out["mode"] = f"{MODES.get(g, 'unnamed')} {g}"
    except Exception as exc:                      # recorded, never fatal: "if readable"
        out["error"] = repr(exc)
    return out


def cpu_mhz():
    n = os.cpu_count() or 1
    buf = (PPI * n)()
    try:
        st = ctypes.WinDLL("powrprof").CallNtPowerInformation(11, None, 0, buf, ctypes.sizeof(buf))
        if st != 0:
            return {"unreadable": st}
        cur, lim = [p.CurrentMhz for p in buf], [p.MhzLimit for p in buf]
        return {"max_mhz": max(p.MaxMhz for p in buf), "current_mhz": [min(cur), max(cur)],
                "limit_mhz": [min(lim), max(lim)]}
    except Exception as exc:
        return {"unreadable": repr(exc)}


def machine_state():
    s = SYSTEM_POWER_STATUS()
    K32.GetSystemPowerStatus(ctypes.byref(s))
    return {"time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "ac": {0: "offline", 1: "online"}.get(s.ACLineStatus, "unknown"),
            "battery_saver": bool(s.SystemStatusFlag & 1), "battery_pct": s.BatteryLifePercent,
            **power_mode(), "cpu_recorded_only": cpu_mhz()}


def controlled(st):
    """The part of the machine state that must not change during the protocol."""
    return {k: st.get(k) for k in ("ac", "battery_saver", "plan", "mode")}


def state_problems(st, ref):
    bad = []
    if st["ac"] != "online":
        bad.append(f"AC power {st['ac']}")
    if st["battery_saver"]:
        bad.append("battery saver on")
    if st["mode"].startswith("best power efficiency"):
        bad.append("power mode is best power efficiency")
    if ref is not None and controlled(st) != ref:
        bad.append(f"state {controlled(st)} differs from the protocol's reference {ref}")
    return bad


def python_cmdlines():
    """Best effort, for the record only: who the other python processes are."""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | "
                            "Select-Object ProcessId,ParentProcessId,CommandLine | "
                            "ConvertTo-Json -Compress"], capture_output=True, text=True, timeout=60)
        v = json.loads(r.stdout or "[]")
        return v if isinstance(v, list) else [v]
    except Exception as exc:
        return f"unreadable: {exc!r}"


def wait_quiet(window_s, wait_s):
    """Slide a window of 1 s load samples until its mean is under IDLE_LOAD_PCT and no other
    python process worked over it, or until wait_s passes. Every sample is returned."""
    t_end = time.monotonic() + wait_s
    load, py = deque(maxlen=window_s), deque(maxlen=window_s + 1)
    prev = system_times()
    py.append(other_pythons())
    while True:
        time.sleep(1.0)
        cur = system_times()
        tot, busy = cur[0] - prev[0], cur[1] - prev[1]
        prev = cur
        load.append(100.0 * busy / tot if tot > 0 else 0.0)
        py.append(other_pythons())
        if len(load) == window_s:
            mean, work = sum(load) / window_s, python_work(py[0], py[-1])
            done = mean < IDLE_LOAD_PCT and not work
            if done or time.monotonic() > t_end:
                return {"ok": done, "window_s": window_s, "mean_load_pct": round(mean, 2),
                        "max_load_pct": round(max(load), 2),
                        "samples_pct": [round(x, 1) for x in load],
                        "other_python_working": work, "other_python_pids": sorted(py[-1])}
        elif time.monotonic() > t_end + window_s:
            return {"ok": False, "window_s": window_s, "samples_pct": [round(x, 1) for x in load]}


def invoke(arm_root, seed, dropout, passes, videos, work, tag, ref, base_row):
    """One arm, one video, `passes` timed passes in a fresh process; its voids and its check."""
    out = work / f"{tag}.json"
    before, py0 = machine_state(), other_pythons()
    s0, t0 = system_times(), time.perf_counter()
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    p = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--drive", str(arm_root),
                          str(seed), str(int(dropout)), str(passes), str(videos), str(out)],
                         env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        log, _ = p.communicate()
    except BaseException:           # Ctrl+C or an error here: the measurement must not outlive it
        p.kill()
        p.wait()
        raise
    wall = time.perf_counter() - t0
    s1, child = system_times(), handle_cpu_s(wintypes.HANDLE(int(p._handle)))
    py1, after = other_pythons(), machine_state()
    tot, busy = s1[0] - s0[0], s1[1] - s0[1]
    other = None if (child is None or tot <= 0) else 100.0 * (busy - child) / tot
    got = json.loads(out.read_text(encoding="utf-8")) if (p.returncode == 0 and out.is_file()) else None
    row = got["row"] if got else None
    voids = []
    if row is None:
        voids.append(f"V1 the measurement failed, exit {p.returncode}: {log.strip()[-600:]}")
    if state_problems(before, ref) or state_problems(after, ref):
        voids.append(f"V2 machine state: before {state_problems(before, ref)}, "
                     f"after {state_problems(after, ref)}")
    if other is None or other > OTHER_LOAD_PCT:
        voids.append(f"V3 other load {other if other is None else round(other, 2)}% of all CPUs")
    work_py = python_work(py0, py1)
    if work_py:
        voids.append(f"V4 other python processes worked (CPU s by pid): {work_py}")
    spread = None
    if row and passes > 1:
        e = [tp["end_to_end_fps"] for tp in row["timing_passes"]]
        spread = (max(e) - min(e)) / statistics.median(e)
        if spread > SPREAD:
            voids.append(f"V5 the {passes} passes spread by {100 * spread:.1f}% of their median")
    diff = None
    if row:
        keys = (set(row) | set(base_row)) - TIMING
        diff = {k: [base_row.get(k), row.get(k)] for k in sorted(keys) if row.get(k) != base_row.get(k)}
    return {"tag": tag, "wall_s": round(wall, 2), "child_cpu_s": None if child is None else round(child, 2),
            "other_load_pct": None if other is None else round(other, 2),
            "pass_spread_pct": None if spread is None else round(100 * spread, 2),
            "before": before, "after": after,
            "versions": {k: got[k] for k in ("numpy", "av")} if got else None,
            "row": row, "tracking_diff": diff, "voids": voids}


class TrackingDiffers(Exception):
    pass


def run_once(run, arms, videos, work, base, passes, ref, strict, hook, pair_wait=PAIR_WAIT_S):
    """One run, filled in place: `run` is already in the record, a pair enters it before its first
    invocation and each result the moment it returns, and hook() runs after every invocation (the
    save and the ledger). No timing number is printed (section 4.1 as amended)."""
    r = run["run"]
    for v, (seed, drop) in enumerate(videos["set"]):
        order = ("main", "branch") if (v + r) % 2 == 0 else ("branch", "main")
        for attempt in range(PAIR_RERUNS + 1):
            pre = wait_quiet(PAIR_WINDOW_S, pair_wait)
            if strict and not pre["ok"]:
                run["void"] = f"R2 not met before seed {seed} dropout={drop}: {pre}"
                return run
            pair = {"seed": seed, "dropout": drop, "order": list(order), "attempt": attempt,
                    "r2": pre, "counted": False}
            run["pairs"].append(pair)
            for a in order:
                tag = f"run{r}-seed{seed}{'-dropout' if drop else ''}-{a}-{attempt}"
                pair[a] = {"tag": tag, "status": "started, never returned: the execution stopped"}
                pair[a] = invoke(arms[a], seed, drop, passes, videos["dir"], work, tag, ref,
                                 base[(seed, drop)])
                hook()
                print(f"  run {r}, video {v + 1} of {len(videos['set'])} (seed {seed}"
                      f"{', dropout' if drop else ''}), {a}, attempt {attempt}: "
                      f"{'measured' if pair[a]['row'] else 'failed'}; void rules: "
                      f"{' '.join(x[:2] for x in pair[a]['voids']) or 'none'}", flush=True)
            for a in order:
                if pair[a]["tracking_diff"]:
                    raise TrackingDiffers(f"{a} seed {seed} dropout={drop}: {pair[a]['tracking_diff']}")
            if not (pair["main"]["voids"] or pair["branch"]["voids"]) or not strict:
                pair["counted"] = True
                break
            run["pair_reruns"] += 1
            if run["pair_reruns"] > RUN_PAIR_RERUNS:
                run["void"] = f"more than {RUN_PAIR_RERUNS} pair reruns in one run"
                return run
        if not pair["counted"]:
            run["void"] = f"seed {seed} dropout={drop} still void after {PAIR_RERUNS} reruns"
            return run
    run["end"] = time.strftime("%Y-%m-%d %H:%M:%S")
    return run


def figures(valid, videos):
    out = {}
    for arm in ("main", "branch"):
        fps = {vid: [] for vid in videos}
        for run in valid:
            for pair in run["pairs"]:
                if pair["counted"]:
                    fps[(pair["seed"], pair["dropout"])].append(pair[arm]["row"]["end_to_end_fps"])
        per_run = {d: [statistics.median(fps[vid][i] for vid in videos if vid[1] == d)
                       for i in range(len(valid))] for d in (False, True)}
        mins = {f"seed{s}{'-dropout' if d else ''}": min(v) for (s, d), v in fps.items()}
        worst = min(mins, key=mins.get)
        out[arm] = {"no_dropout_median_of_run_medians": statistics.median(per_run[False]),
                    "dropout_median_of_run_medians": statistics.median(per_run[True]),
                    "run_medians": {"no_dropout": per_run[False], "dropout": per_run[True]},
                    "per_video_min": mins, "worst_video": worst, "worst_fps": mins[worst],
                    "per_video_all_runs": {f"seed{s}{'-dropout' if d else ''}": v
                                           for (s, d), v in fps.items()}}
    ratios = [p["branch"]["row"]["end_to_end_fps"] / p["main"]["row"]["end_to_end_fps"]
              for run in valid for p in run["pairs"] if p["counted"]]
    out["paired_ratio_branch_over_main"] = {"median": statistics.median(ratios),
                                            "min": min(ratios), "pairs": len(ratios)}
    out["target_20_fps_every_video_every_run"] = out["branch"]["worst_fps"] >= TARGET_FPS
    out["margin_25_fps_every_video_every_run"] = out["branch"]["worst_fps"] >= MARGIN_FPS
    return out


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def extract(ref, dest):
    zp = dest.with_suffix(".zip")
    git("archive", "--format=zip", "-o", str(zp), ref, "core", "baseline")
    with zipfile.ZipFile(zp) as z:
        z.extractall(dest)
    return dest


def processor_name():
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                             r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    except Exception:
        return platform.processor()


def executions():
    """The ledger as {execution: {"start": event, "end": event}} (section 4.4 as amended)."""
    past = {}
    if LEDGER.is_file():
        for line in LEDGER.read_text(encoding="utf-8").splitlines():
            if line.strip():
                e = json.loads(line)
                past.setdefault(e["execution"], {})[e["event"]] = e
    return past


def ledger(event):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with open(LEDGER, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, default=str) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def refusal(args, out, past):
    """Why this execution may not start, or None (sections 4.1 and 4.4 as amended)."""
    if out.exists():
        return f"{out} exists, and an output file is never overwritten"
    if args.quick or not past:
        return None if args.restart is None else (
            "--restart applies to the protocol only; a smoke never counts" if args.quick else
            f"--restart {args.restart}, but the ledger {LEDGER} holds no execution to restart")
    n, last = max(past), past[max(past)]
    seen = (f"the ledger {LEDGER} holds {len(past)} counted execution(s); the last, number {n}, "
            f"started {last['start']['started']} writing {last['start']['out']}")
    if len(past) > RESTARTS:
        return f"{seen}. The protocol allows {RESTARTS} restart, and it has been used"
    if "end" in last and last["end"]["exit"] in (0, 1, 2):
        return (f"{seen} and ended with exit {last['end']['exit']} ({last['end']['status']}). "
                "That is the protocol's outcome, and it is never rerun")
    if args.restart != len(past) or not (args.reason or "").strip():
        return (f"{seen} and stopped part way. A rerun needs --restart {len(past)} "
                "--reason \"<why it stopped>\"")
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--quick", action="store_true",
                    help="SMOKE: seed 11 only, 1 run, 1 pass, rules recorded but not enforced; "
                         "never counts as an execution")
    ap.add_argument("--videos", type=Path, default=ROOT.parent / "a10-videos-report")
    ap.add_argument("--out", type=Path, help="default: ../a9-measurements/a18-protocol-<date>-"
                                             "<hhmmss>.json; an existing file is refused")
    ap.add_argument("--restart", type=int, metavar="N",
                    help="only after an execution that stopped part way: the number of executions "
                         "counted so far, so 1 (tasks/TASK-A18.md 4.4)")
    ap.add_argument("--reason", help="with --restart: why the earlier execution stopped")
    ap.add_argument("--drive", nargs=6, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.drive:
        arm, seed, drop, passes, videos, out = args.drive
        return drive(arm, int(seed), bool(int(drop)), int(passes), videos, out)
    if os.name != "nt":
        sys.exit("speed_protocol.py reads the machine state through the Windows API: Windows only")

    strict = not args.quick
    seeds, runs, passes = ((11,), 1, 1) if args.quick else (SEEDS, RUNS, PASSES)
    idle_window, idle_wait = (5, 60) if args.quick else (IDLE_WINDOW_S, IDLE_WAIT_S)
    video_set = [(s, d) for s in seeds for d in (False, True)]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = args.out or ROOT.parent / "a9-measurements" / (
        f"{'SMOKE-' if args.quick else ''}a18-protocol-{stamp}.json")
    past = {} if args.quick else executions()
    refused = refusal(args, out, past)
    if refused:
        print(f"REFUSED, nothing was run: {refused}")
        return 5
    n = len(past) + 1                   # this execution's number, once it counts
    out.parent.mkdir(parents=True, exist_ok=True)
    head = git("rev-parse", "HEAD")
    record = {"what": ("SMOKE: a check that the runner works, on whatever machine state there was. "
                       "Not a result; never quote it.") if args.quick else
              "TASK-A18 timing protocol (tasks/TASK-A18.md), run as pre-registered",
              "command": " ".join([Path(sys.executable).name] + sys.argv),
              "main": MAIN_REF, "branch": BRANCH_REF, "checkout_head": head,
              "core_diff_branch_to_head": git("diff", "--stat", BRANCH_REF, "HEAD", "--", "core"),
              "uncommitted_in_checkout": git("status", "--porcelain"),
              "machine": f"{processor_name()} / {platform.platform()}", "logical_cpus": os.cpu_count(),
              "python": platform.python_version(), "rules": {
                  k: globals()[k] for k in (
                      "MAIN_REF", "BRANCH_REF", "SEEDS", "W", "H", "DURATION_S", "CRF", "RUNS", "PASSES",
                      "IDLE_WINDOW_S", "IDLE_LOAD_PCT", "IDLE_WAIT_S", "PAIR_WINDOW_S", "PAIR_WAIT_S",
                      "OTHER_LOAD_PCT", "PY_BUSY_S", "SPREAD", "PAIR_RERUNS", "RUN_PAIR_RERUNS",
                      "RUN_REPLACEMENTS", "RESTARTS", "TARGET_FPS", "MARGIN_FPS", "TRUTH_SHA256")},
              "effective": {"seeds": list(seeds), "runs": runs, "passes": passes,
                            "idle_window_s": idle_window, "idle_wait_s": idle_wait,
                            "rules_enforced": strict},
              "started": time.strftime("%Y-%m-%d %H:%M:%S"), "ledger": None if args.quick else str(LEDGER),
              "execution": None, "restart": args.restart, "restart_reason": args.reason,
              "timed_invocations": 0, "inputs": {}, "attempts": [],
              "status": "running (if the execution is over, it was killed: every number here is void)"}

    def save():
        """Written whole and then renamed, so a hard kill never leaves half a file."""
        text = json.dumps(record, indent=1, default=str) + "\n"
        part = out.with_name(out.name + ".part")
        part.write_text(text, encoding="utf-8")
        for _ in range(40):
            try:
                return os.replace(part, out)
            except PermissionError:     # a reader holding the file for a moment (Windows)
                time.sleep(0.25)
        os.replace(part, out)

    def hook():
        """After every invocation: count it, enter the ledger on the first, and save."""
        record["timed_invocations"] += 1
        if strict and record["execution"] is None:
            record["execution"] = n
            ledger({"execution": n, "event": "start", "started": record["started"],
                    "counted_from": time.strftime("%Y-%m-%d %H:%M:%S"), "out": str(out),
                    "main": MAIN_REF, "branch": record["branch"], "restart": args.restart,
                    "reason": args.reason})
        save()

    def stopped(why):
        """The status of an execution that stops part way, and whether it counts (4.4 as amended)."""
        t = record["timed_invocations"]
        if not strict:
            return f"{why}, after {t} invocations: a smoke, never a result"
        if record["execution"] is None:
            return (f"{why}, before any invocation returned: nothing timed was lost, and this "
                    "execution does not count, so run the same command again")
        record["every_number_void"] = True
        return (f"{why}, after {t} timed invocations: execution {n} counts and every number in "
                "this file is void; " + (f"a rerun needs --restart {n} --reason \"<why>\""
                                         if n <= RESTARTS else
                                         "the protocol's one restart is used, so it ends with no figure"))

    for seed, drop in video_set:
        mp4 = args.videos / video_name(seed, drop)
        got = [sha256(mp4) if mp4.is_file() else "missing",
               sha256(mp4.with_suffix(".truth.json")) if mp4.with_suffix(".truth.json").is_file() else "missing"]
        record["inputs"][video_name(seed, drop)] = got
        if got != [MP4_SHA256[(seed, drop)], TRUTH_SHA256]:
            record["status"] = stopped(f"blocked: {mp4} is missing or not the pinned file")
            save()
            print(record["status"])
            return 3
    work = Path(tempfile.mkdtemp(prefix="a18-"))
    code = None
    try:
        arms = {"main": extract(MAIN_REF, work / "main"), "branch": extract(BRANCH_REF, work / "branch")}
        base = {}
        for run in json.loads((arms["branch"] / "baseline" / "fullscreen_video.json").read_text(
                encoding="utf-8"))["report_set"]["runs"]:
            for row in run["rows"]:
                base[(run["seed"], row["dropout"])] = row
        print(f"{record['what']}\nmain {MAIN_REF[:7]} against branch {BRANCH_REF[:7]} (checkout at "
              f"{head[:7]}); writing {out}"
              + (f"\nrestart {args.restart}: {args.reason}" if args.restart else ""))
        valid, ref, replaced = [], None, 0
        while len(valid) < runs:
            cmdlines = python_cmdlines()
            print(f"waiting for a quiet machine ({idle_window} s under {IDLE_LOAD_PCT}% load) ...",
                  flush=True)
            quiet, st = wait_quiet(idle_window, idle_wait), machine_state()
            problems = state_problems(st, ref) + ([] if quiet["ok"] else ["R1 load or python work"])
            if problems and strict:
                record["status"] = stopped(f"blocked before run {len(record['attempts']) + 1}: {problems}")
                record["blocked_state"] = {"state": st, "quiet": quiet}
                code = 3
                break
            ref = ref or controlled(st)
            record["reference_state"] = ref
            r = len(record["attempts"]) + 1
            print(f"run {r}: {st['ac']} AC, mode {st['mode']}, plan {st['plan']}; "
                  f"load {quiet.get('mean_load_pct')}%", flush=True)
            run = {"run": r, "start": time.strftime("%Y-%m-%d %H:%M:%S"), "pairs": [],
                   "pair_reruns": 0, "void": None, "r1_state": st, "r1_quiet": quiet,
                   "r1_problems": problems, "python_processes_at_start": cmdlines}
            record["attempts"].append(run)
            save()
            run_once(run, arms, {"set": video_set, "dir": args.videos}, work, base, passes, ref,
                     strict, hook, PAIR_WAIT_S if strict else 0)
            save()
            if run["void"] is None:
                valid.append(run)
            else:
                print(f"run {r} VOID: {run['void']}")
                replaced += 1
                if replaced > RUN_REPLACEMENTS:
                    record["status"] = f"ended with {len(valid)} valid runs of {runs}: no figure"
                    code = 1
                    break
        else:
            record["figures"] = figures(valid, video_set)
            record["valid_runs"] = [run["run"] for run in valid]
            code = 0
    except TrackingDiffers as exc:
        record["status"] = f"STOPPED: a tracking field differs from the A10 baseline, {exc}"
        code = 2
    except KeyboardInterrupt:
        record["status"], code = stopped("interrupted by Ctrl+C"), 4
    except Exception as exc:
        record["status"], code = stopped(f"stopped by an error, {exc!r}"), 4
        record["traceback"] = traceback.format_exc()
    finally:
        if code is None:                # anything else that ends the process part way
            record["status"], code = stopped("stopped part way"), 4
        if code == 0:
            record["status"] = "smoke ran end to end" if args.quick else "complete"
        if code == 4 and record["attempts"] and "end" not in record["attempts"][-1]:
            record["attempts"][-1]["void"] = record["attempts"][-1]["void"] or record["status"]
        save()
        if record["execution"] is not None:
            ledger({"execution": n, "event": "end", "ended": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "exit": code, "status": record["status"]})
        shutil.rmtree(work, ignore_errors=True)
    print(record["status"])
    if code == 0 and not args.quick:
        f = record["figures"]
        for arm in ("main", "branch"):
            a = f[arm]
            print(f"{arm:<7} median of run medians: {a['no_dropout_median_of_run_medians']:.2f} FPS "
                  f"without the dropout, {a['dropout_median_of_run_medians']:.2f} with it; "
                  f"slowest video {a['worst_video']} at {a['worst_fps']:.2f} FPS")
            print("        per-video minimum over 3 runs: " +
                  ", ".join(f"{k} {v:.2f}" for k, v in a["per_video_min"].items()))
        pr = f["paired_ratio_branch_over_main"]
        print(f"branch / main, paired: median {pr['median']:.2f}x, min {pr['min']:.2f}x "
              f"over {pr['pairs']} pairs")
        print(f"target, every video >= {TARGET_FPS:.0f} FPS in every run: "
              f"{'MET' if f['target_20_fps_every_video_every_run'] else 'NOT MET'}; "
              f"margin, >= {MARGIN_FPS:.0f} FPS: "
              f"{'MET' if f['margin_25_fps_every_video_every_run'] else 'NOT MET'}")
    elif args.quick:
        v = [x for run in record["attempts"] for p in run["pairs"] for a in ("main", "branch")
             for x in p.get(a, {}).get("voids", [])]
        print(f"SMOKE: {record['timed_invocations']} invocations ran; tracking fields checked "
              f"against the baseline; {len(v)} void rules would apply on this machine state. "
              f"Numbers are in {out.name} and are not a result.")
    return code


if __name__ == "__main__":
    sys.exit(main())
