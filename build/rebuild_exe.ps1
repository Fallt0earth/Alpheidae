# Rebuild dist\Alpheidae.exe via PyInstaller.
#
# Usage (from anywhere):
#   pwsh -File "E:\code4fun\Facehard 2.0\build\rebuild_exe.ps1"
# Or from the project root:
#   .\build\rebuild_exe.ps1
#
# Behavior:
#   * Switches to the project root regardless of CWD.
#   * Uses the project venv's python explicitly (no need to activate first).
#   * Removes the prior dist\Alpheidae.exe so a half-baked build can never
#     masquerade as success - the post-build check then proves a fresh exe
#     was written.
#   * Passes --clean so PyInstaller rebuilds the work dir from scratch.
#   * Prints elapsed time and the final artifact size.
#   * Optional flags:
#       -Smoke           : launch the built exe for ~6s and verify it does
#                          not exit immediately (catches startup crashes).
#       -InstallDeps     : run `pip install -e .[dev]` first (covers a
#                          fresh checkout where PyInstaller isn't installed
#                          yet).
#
# Exit codes: 0 on success, non-zero on any failure.

[CmdletBinding()]
param(
    [switch]$Smoke,
    [switch]$InstallDeps
)

$ErrorActionPreference = "Stop"

# Project root = parent of this script's directory.
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $ProjectRoot
try {
    $VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path $VenvPython)) {
        throw "venv python not found at $VenvPython. Create the venv with: python -m venv .venv"
    }

    if ($InstallDeps) {
        Write-Host "==> Refreshing editable install + dev deps..." -ForegroundColor Cyan
        & $VenvPython -m pip install -e ".[dev]"
        if ($LASTEXITCODE -ne 0) { throw "pip install failed (exit $LASTEXITCODE)" }
    }

    # Sanity: PyInstaller must be importable from the venv.
    & $VenvPython -c "import PyInstaller" 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller not installed in the venv. Re-run with -InstallDeps."
    }

    $SpecPath = Join-Path $ProjectRoot "build\pyinstaller_app.spec"
    $DistExe  = Join-Path $ProjectRoot "dist\Alpheidae.exe"

    # Force a clean artifact so the post-build existence check is meaningful.
    if (Test-Path $DistExe) {
        Write-Host "==> Removing stale $DistExe" -ForegroundColor DarkGray
        Remove-Item $DistExe -Force
    }

    Write-Host "==> Building Alpheidae.exe (this typically takes ~60s)..." -ForegroundColor Cyan
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    & $VenvPython -m PyInstaller $SpecPath --clean --noconfirm
    $sw.Stop()
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed (exit $LASTEXITCODE)" }

    if (-not (Test-Path $DistExe)) {
        throw "Build reported success but $DistExe was not produced."
    }

    $size = (Get-Item $DistExe).Length
    $sizeMB = [math]::Round($size / 1MB, 1)
    Write-Host ""
    Write-Host "==> Build OK  ($($sw.Elapsed.TotalSeconds.ToString('0.0'))s, $sizeMB MB)" -ForegroundColor Green
    Write-Host "    $DistExe"

    if ($Smoke) {
        Write-Host ""
        Write-Host "==> Smoke launch (6 s window)..." -ForegroundColor Cyan
        $proc = Start-Process -FilePath $DistExe -PassThru
        Start-Sleep -Seconds 6
        if ($proc.HasExited) {
            $code = $proc.ExitCode
            throw "Smoke launch FAILED - process exited early with code $code (likely missing-DLL or import error). Re-run from a console (console=True in the spec) to see the traceback."
        }
        Write-Host "    PID $($proc.Id) survived; killing." -ForegroundColor Green
        Stop-Process -Id $proc.Id -Force
    }
}
finally {
    Pop-Location
}
