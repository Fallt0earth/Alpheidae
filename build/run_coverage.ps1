# Run the test suite with coverage and produce both terminal-missing and
# HTML reports.
#
# Usage (from anywhere):
#   pwsh -File "E:\code4fun\Facehard 2.0\build\run_coverage.ps1"
# Or from the project root:
#   .\build\run_coverage.ps1
#
# Behavior:
#   * Switches to the project root regardless of CWD.
#   * Uses the project venv's python explicitly (no need to activate first).
#   * Runs the full suite once with branch coverage enabled.
#   * Prints a missing-line report to the terminal.
#   * Writes an HTML report to build\htmlcov\ (gitignored). Open
#     build\htmlcov\index.html in a browser for the per-file deep dive.
#
# Coverage settings (omit list, branch=true, exclude_lines, etc.) live in
# pyproject.toml under [tool.coverage.*]. Edit them there, not here.
#
# Optional flags:
#   -InstallDeps  : run `pip install -e .[dev]` first (covers a fresh
#                   checkout where pytest-cov isn't installed yet).
#   -OpenHtml     : open the HTML report in the default browser when done.
#
# Exit codes: 0 on success (regardless of coverage percent - there is no
# fail-under threshold; this is an investigative tool, not a gate),
# non-zero on any test failure.

[CmdletBinding()]
param(
    [switch]$InstallDeps,
    [switch]$OpenHtml
)

$ErrorActionPreference = "Stop"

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

    & $VenvPython -c "import pytest_cov" 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "pytest-cov not installed in the venv. Re-run with -InstallDeps."
    }

    # GUI smokes need an offscreen Qt platform. Set in-session so the
    # invocation is reproducible whether or not the user has it exported.
    $env:QT_QPA_PLATFORM = "offscreen"

    Write-Host "==> Running pytest with coverage..." -ForegroundColor Cyan
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    & $VenvPython -m pytest `
        --cov=alpheidae `
        --cov-report=term-missing:skip-covered `
        --cov-report=html `
        --cov-branch
    $exit = $LASTEXITCODE
    $sw.Stop()

    if ($exit -ne 0) {
        throw "pytest failed (exit $exit) - test failure, not a coverage threshold."
    }

    $htmlIndex = Join-Path $ProjectRoot "build\htmlcov\index.html"
    Write-Host ""
    Write-Host "==> Coverage run OK ($($sw.Elapsed.TotalSeconds.ToString('0.0'))s)" -ForegroundColor Green
    Write-Host "    Terminal report: above (skip-covered: only files with gaps are shown)"
    Write-Host "    HTML report:     $htmlIndex"

    if ($OpenHtml -and (Test-Path $htmlIndex)) {
        Start-Process $htmlIndex
    }
}
finally {
    Pop-Location
}
