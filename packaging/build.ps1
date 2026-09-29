param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$buildPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$versionInfo = Join-Path $PSScriptRoot 'version_info.txt'
$splash = Join-Path $PSScriptRoot 'splash.png'
$modelData = @(Get-ChildItem -LiteralPath (Join-Path $repoRoot 'core') -Filter '*.npz' -File |
    Sort-Object Name | ForEach-Object { '--add-data'; "$($_.FullName);core" })
Push-Location $repoRoot
try {
    if (-not (Test-Path -LiteralPath $buildPython)) {
        & $Python -m venv (Join-Path $PSScriptRoot '.venv')
        if ($LASTEXITCODE -ne 0) { throw 'Could not create build virtual environment.' }
    }
    & $buildPython -m pip install -r packaging/requirements-build.txt
    if ($LASTEXITCODE -ne 0) { throw 'Build dependency installation failed.' }
    & $buildPython -m PyInstaller --noconfirm --clean --onefile --windowed --name BeaconBench --version-file $versionInfo --splash $splash --hidden-import pyi_splash @modelData --paths . --distpath packaging/dist --workpath packaging/build --specpath packaging/build gui/main.py
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }
    $binary = Get-Item -LiteralPath (Join-Path $PSScriptRoot 'dist\BeaconBench.exe')
    Write-Output ('Built {0}: {1} bytes ({2:F2} MB)' -f $binary.FullName, $binary.Length, ($binary.Length / 1000000))
    & $buildPython --version
    Get-FileHash -LiteralPath $binary.FullName -Algorithm SHA256
} finally {
    Pop-Location
}
