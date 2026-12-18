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
#       -Smoke           : run the built exe's unattended self-check
#                          (`Alpheidae.exe --self-check <file>`: loads the
#                          data, calculates the start-up shot, draws the two
#                          charts, runs the trajectory estimator, exits) and
#                          compare its report with the same check run from
#                          source. The two must agree line for line.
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

    # The licence notices of what gets frozen in; the spec bundles the file.
    & $VenvPython (Join-Path $ProjectRoot "tools\make_third_party_notices.py")
    if ($LASTEXITCODE -ne 0) { throw "make_third_party_notices.py failed (exit $LASTEXITCODE)" }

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
        Write-Host "==> Self-check of the built program..." -ForegroundColor Cyan
        $Stem = Join-Path ([System.IO.Path]::GetTempPath()) ("alpheidae-self-check-" + [System.Guid]::NewGuid().ToString("N"))
        $BuiltReport  = "$Stem-built.txt"
        $SourceReport = "$Stem-source.txt"
        try {
            # A windowed program: Start-Process, and keep the handle so that
            # the exit code can be read afterwards.
            $proc = Start-Process -FilePath $DistExe -ArgumentList "--self-check", "`"$BuiltReport`"" -PassThru
            $null = $proc.Handle
            if (-not $proc.WaitForExit(120000)) {
                Stop-Process -Id $proc.Id -Force
                throw "Self-check FAILED - the program did not finish within 120 s (it may be showing an error dialog). Launch $DistExe by hand to see it."
            }
            if (-not (Test-Path $BuiltReport)) {
                throw "Self-check FAILED - the program exited with code $($proc.ExitCode) and wrote no report (it did not get as far as its own code: a missing DLL or import error). Set console=True in the spec and rebuild to see the traceback."
            }
            $built = Get-Content $BuiltReport
            if ($proc.ExitCode -ne 0) {
                throw "Self-check FAILED (exit $($proc.ExitCode)):`n$($built -join "`n")"
            }

            & $VenvPython -m alpheidae --self-check $SourceReport
            $source = if (Test-Path $SourceReport) { Get-Content $SourceReport } else { @() }
            if ($LASTEXITCODE -ne 0) {
                throw "The same self-check run from source failed (exit $LASTEXITCODE):`n$($source -join "`n")"
            }

            # The lines that say how the program was run ("packaged build:", "package
            # identity:", "package user data:") may differ; every other line must agree.
            $differ = Compare-Object ($built | Where-Object { $_ -notmatch '^package(d build| identity| user data):' }) ($source | Where-Object { $_ -notmatch '^package(d build| identity| user data):' })
            if ($differ) {
                throw "Self-check FAILED - the built program and a run from source disagree:`n$(($differ | Out-String).Trim())"
            }
            $built | ForEach-Object { Write-Host "    $_" }
            Write-Host "    Identical to a run from source." -ForegroundColor Green
        }
        finally {
            Remove-Item $BuiltReport, $SourceReport -Force -ErrorAction SilentlyContinue
        }
    }
}
finally {
    Pop-Location
}
