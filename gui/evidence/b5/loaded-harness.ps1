param([Parameter(Mandatory = $true)][string]$Label, [int]$MaxWaitSeconds = 1200,
      [string]$Repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\..')).Path)
# One B5 measurement run: the packaged executable on the baseline simulator (scenario 0,
# 600 frames), opened with --no-autostart so the operator brings the window to the front
# and clicks Start. While it runs, once a second: total CPU, the foreground window's
# process, and every process's CPU time, so the load is recorded, not described.
#
# History. The three runs recorded on 2026-09-24 (commit 4ed14c8) used the first version
# of this script, which differed in four ways that review found: it hard-coded the
# checkout path; it took the end of the run as the moment its 1 s sampling loop noticed
# the exit, up to about 2 s late, so each run's window ran that far past the real end; its
# per-process CPU counted only processes alive at both ends of that window, which drops
# BeaconBench itself; and it did not check the run completed. Their display and
# processing FPS come from the application's own diag.json and are unaffected, and all
# three diag files show phase complete, 600 frames processed and no error. This version
# fixes all four; the recorded runs were not repeated with it.
$ErrorActionPreference = 'Stop'
$exe = Join-Path $Repo 'packaging\dist\BeaconBench.exe'
$out = Join-Path $Repo ('packaging\out\loaded\' + $Label)
if (-not (Test-Path -LiteralPath $exe)) { throw ('Build the executable first: ' + $exe) }
if (Test-Path -LiteralPath $out) { throw ('Output folder exists already: ' + $out) }
New-Item -ItemType Directory -Force -Path $out | Out-Null
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class FgWin {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
}
"@
function Get-ForegroundName {
    $h = [FgWin]::GetForegroundWindow()
    $fgPid = [uint32]0
    [void][FgWin]::GetWindowThreadProcessId($h, [ref]$fgPid)
    try { return (Get-Process -Id $fgPid -ErrorAction Stop).ProcessName } catch { return 'unknown' }
}
function Get-CpuTable {
    $t = @{}
    foreach ($p in Get-Process) { if ($null -ne $p.CPU) { $t[$p.Id] = @($p.ProcessName, [double]$p.CPU) } }
    return $t
}
$launchArgs = '--scenario 0 --profile --exit-on-complete --no-autostart --diagnostics diag.json --outdir logs'
$proc = Start-Process -FilePath $exe -WorkingDirectory $out -ArgumentList $launchArgs -PassThru
$samples = New-Object System.Collections.ArrayList
$tables = New-Object System.Collections.ArrayList
$clock = [System.Diagnostics.Stopwatch]::StartNew()
while (-not $proc.HasExited -and $clock.Elapsed.TotalSeconds -lt $MaxWaitSeconds) {
    $cpu = (Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 1).CounterSamples[0].CookedValue
    $now = Get-Date
    [void]$samples.Add([ordered]@{ t = $now.ToString('o'); cpu_total_pct = [math]::Round($cpu, 1); foreground = (Get-ForegroundName) })
    [void]$tables.Add(@{ t = $now; cpu = (Get-CpuTable) })
}
if (-not $proc.HasExited) { Stop-Process -Id $proc.Id; throw 'Timed out waiting for the run; the launched process was stopped.' }
$proc.WaitForExit()
$diag = Get-Content -LiteralPath (Join-Path $out 'diag.json') -Raw | ConvertFrom-Json
if ($proc.ExitCode -ne 0 -or $diag.phase -ne 'complete' -or $diag.frames_processed -ne 600 -or $null -ne $diag.error) {
    throw ('Run incomplete, not recorded: exit {0}, phase {1}, {2} frames processed, error {3}' -f $proc.ExitCode, $diag.phase, $diag.frames_processed, $diag.error)
}
# The run's window: the simulation's own wall time, ending when the process exited.
$exitTime = $proc.ExitTime
$activeStart = $exitTime.AddSeconds(-[double]$diag.active_wall_seconds)
$inRun = @($samples | Where-Object { [datetime]$_.t -ge $activeStart -and [datetime]$_.t -le $exitTime })
$runTables = @($tables | Where-Object { $_.t -ge $activeStart -and $_.t -le $exitTime })
$top = @()
if ($runTables.Count -ge 2) {
    $span = ($runTables[-1].t - $runTables[0].t).TotalSeconds
    $cores = (Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors
    $byName = @{}
    # Sum deltas between adjacent samples, so a process that starts or exits inside the
    # window still counts for the part of it where it was alive.
    for ($i = 1; $i -lt $runTables.Count; $i++) {
        $a = $runTables[$i - 1].cpu; $b = $runTables[$i].cpu
        foreach ($id in $b.Keys) {
            if ($a.ContainsKey($id) -and $a[$id][0] -eq $b[$id][0]) {
                $n = $b[$id][0]
                if (-not $byName.ContainsKey($n)) { $byName[$n] = 0.0 }
                $byName[$n] += $b[$id][1] - $a[$id][1]
            }
        }
    }
    $top = @($byName.GetEnumerator() | Sort-Object Value -Descending | Select-Object -First 12 | ForEach-Object {
        [ordered]@{ process = $_.Key; pct_of_machine = [math]::Round(100.0 * $_.Value / $span / $cores, 1) }
    })
}
$fgCount = @($inRun | Where-Object { $_.foreground -eq 'BeaconBench' }).Count
$cpuVals = @($inRun | ForEach-Object { $_.cpu_total_pct })
$result = [ordered]@{
    label = $Label
    measured_at = $exitTime.ToString('o')
    machine = (Get-CimInstance Win32_Processor).Name + ', ' + (Get-CimInstance Win32_ComputerSystem).Model + ', ' + (Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors + ' logical processors'
    executable_sha256 = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash
    command = 'BeaconBench.exe ' + $launchArgs
    exit_code = $proc.ExitCode
    display_fps = $diag.display_fps
    processing_fps = $diag.processing_fps
    frames_processed = $diag.frames_processed
    frames_displayed = $diag.frames_displayed
    active_wall_seconds = $diag.active_wall_seconds
    samples_in_run = $inRun.Count
    beaconbench_foreground_samples = $fgCount
    cpu_total_pct_in_run_mean = if ($cpuVals.Count) { [math]::Round((($cpuVals | Measure-Object -Average).Average), 1) } else { $null }
    cpu_total_pct_in_run_min = if ($cpuVals.Count) { ($cpuVals | Measure-Object -Minimum).Minimum } else { $null }
    cpu_total_pct_in_run_max = if ($cpuVals.Count) { ($cpuVals | Measure-Object -Maximum).Maximum } else { $null }
    top_processes_in_run = $top
    method = 'Once a second: total CPU (1 s counter sample), the foreground window process, and per-process CPU time; only samples between process exit minus active_wall_seconds and process exit are summarised, and per-process CPU sums deltas between adjacent samples. The sampler itself costs some CPU.'
    samples = $samples
}
$result | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $out 'monitor.json') -Encoding utf8
Write-Output ('{0}: display {1:F2} FPS, processing {2:F2} FPS, {3}/{4} processed/displayed, BeaconBench foreground {5} of {6} samples, CPU mean {7}%' -f $Label, $diag.display_fps, $diag.processing_fps, $diag.frames_processed, $diag.frames_displayed, $fgCount, $inRun.Count, $result.cpu_total_pct_in_run_mean)
$top | ForEach-Object { Write-Output ('  {0,-28} {1,5}%' -f $_.process, $_.pct_of_machine) }
