param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$cleanRoot = Join-Path $PSScriptRoot 'clean-test\venv'
$cleanPython = Join-Path $cleanRoot 'Scripts\python.exe'
$binary = Join-Path $PSScriptRoot 'dist\BeaconBench.exe'
$evidence = Join-Path $PSScriptRoot ('out\clean-smoke\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
if (-not (Test-Path -LiteralPath $binary)) { throw 'Build BeaconBench.exe first.' }
if (-not (Test-Path -LiteralPath $cleanPython)) {
    & $Python -m venv $cleanRoot
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the clean test virtual environment.' }
}
& $cleanPython -m pip install PyInstaller==6.22.3
if ($LASTEXITCODE -ne 0) { throw 'Could not install the build-only test dependency.' }
& $cleanPython -c "import importlib.util; assert importlib.util.find_spec('numpy') is None; assert importlib.util.find_spec('PIL') is None; print('Clean environment: NumPy and Pillow absent')"
if ($LASTEXITCODE -ne 0) { throw 'Test environment is not clean.' }
New-Item -ItemType Directory -Path $evidence -Force | Out-Null
& $cleanPython -m pip freeze | Set-Content -LiteralPath (Join-Path $evidence 'packages.txt')
$savedPath = $env:PATH
$savedPythonPath = $env:PYTHONPATH
$savedPythonHome = $env:PYTHONHOME
try {
    $env:PATH = (Join-Path $cleanRoot 'Scripts') + ';' + (Join-Path $env:SystemRoot 'System32')
    $env:PYTHONPATH = $null
    $env:PYTHONHOME = $null
    # Working directory is outside the source tree's import roots. The executable
    # must supply its own Python, NumPy, Pillow, Tcl/Tk and application modules.
    $startupClock = [System.Diagnostics.Stopwatch]::StartNew()
    $process = Start-Process -FilePath $binary -WorkingDirectory $evidence -WindowStyle Hidden -PassThru -ArgumentList '--scenario 0 --outdir logs --diagnostics smoke.json --exit-on-complete'
    $readyFile = Join-Path $evidence 'smoke.json'
    while (-not (Test-Path -LiteralPath $readyFile) -and -not $process.HasExited -and $startupClock.Elapsed.TotalSeconds -lt 60) {
        Start-Sleep -Milliseconds 25
    }
    $startupClock.Stop()
    if (-not (Test-Path -LiteralPath $readyFile)) { throw 'The executable did not publish its Tk-ready marker.' }
    [ordered]@{
        launch_to_tk_ready_seconds = $startupClock.Elapsed.TotalSeconds
        method = 'Process launch to first Tk idle callback, sampled every 25 ms; includes one-file extraction.'
    } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $evidence 'startup.json')
    if (-not $process.WaitForExit(180000)) {
        Stop-Process -Id $process.Id
        throw 'The executable did not complete its 20-second simulation within 180 seconds.'
    }
    if ($process.ExitCode -ne 0) { throw ('Executable exited with code ' + $process.ExitCode) }
    $data = Get-Content -LiteralPath (Join-Path $evidence 'smoke.json') -Raw | ConvertFrom-Json
    if ($data.phase -ne 'complete' -or $data.frames_displayed -ne 600 -or $data.error -or -not $data.frozen) {
        throw 'Executable smoke evidence failed its completion checks.'
    }
    $log = Get-Content -LiteralPath (Join-Path $evidence 'logs\performance_log.json') -Raw | ConvertFrom-Json
    if ($log.runs[0].frames -ne 600 -or [math]::Round($log.runs[0].mean_tracking_error_px, 2) -ne 0.12) {
        throw 'Executable result differs from the baseline clear circular scenario.'
    }
    Write-Output 'PASS: standalone completed 600 frames and wrote both performance logs.'
    Write-Output 'This is a clean-virtual-environment test on a host that still has Python installed.'
    Write-Output ('Display FPS: {0:F2}' -f $data.display_fps)
} finally {
    $env:PATH = $savedPath
    $env:PYTHONPATH = $savedPythonPath
    $env:PYTHONHOME = $savedPythonHome
}
