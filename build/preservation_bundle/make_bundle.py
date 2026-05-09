"""Build the Okun Preservation Bundle: DOSBox-Staging + Okun's binaries.

Output: dist/Okun-Preservation-Bundle.zip

The bundle wraps Okun's original FACEHD80.EXE and M79apclc.exe inside a
portable DOSBox-Staging configuration with cross-platform launchers
(Windows .bat, macOS .command, Linux .sh). Users double-click a launcher
and Okun's tool runs in DOSBox without any DOS or QuickBASIC knowledge.

Run:
    .venv/Scripts/python.exe build/preservation_bundle/make_bundle.py

The script automatically bundles whatever it finds at
    build/preservation_bundle/dosbox-staging/{windows,macos,linux}/
into the zip. To populate the Windows binaries from a locally-installed
copy of DOSBox-Staging, pass `--copy-local-windows-dosbox`. To produce a
"DOSBox-not-included" bundle (relying on the launcher scripts to find a
system DOSBox install), simply run with no flags and an empty
dosbox-staging/ folder.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BUILD_DIR = Path(__file__).resolve().parent
DOSBOX_LOCAL_DIR = BUILD_DIR / "dosbox-staging"
OUTPUT_DIR = REPO_ROOT / "dist"
OUTPUT_ZIP = OUTPUT_DIR / "Okun-Preservation-Bundle.zip"

OKUN_FILES = {
    "facehard/FH80MAIN.BAS": REPO_ROOT / "Docs" / "facehard" / "FH80MAIN.BAS",
    "facehard/FH80SBM1.BAS": REPO_ROOT / "Docs" / "facehard" / "FH80SBM1.BAS",
    "facehard/FH80SBM2.BAS": REPO_ROOT / "Docs" / "facehard" / "FH80SBM2.BAS",
    "facehard/FACEHD80.EXE": REPO_ROOT / "Docs" / "facehard" / "FACEHD80.EXE",
    "facehard/BRUN45.EXE":   REPO_ROOT / "Docs" / "facehard" / "BRUN45.EXE",
    "facehard/CHANGELOG.rtf":REPO_ROOT / "Docs" / "facehard" / "FACEHARD80CHNGDOC.rtf",
    "m79apclc/M79apclc.bas": REPO_ROOT / "Docs" / "M79APCLC" / "M79apclc.bas",
    "m79apclc/M79apclc.exe": REPO_ROOT / "Docs" / "M79APCLC" / "M79apclc.exe",
    "m79apclc/M79lprnt.bas": REPO_ROOT / "Docs" / "M79APCLC" / "M79lprnt.bas",
    "m79apclc/M79lprnt.exe": REPO_ROOT / "Docs" / "M79APCLC" / "M79lprnt.exe",
}

DOSBOX_CONF_FACEHARD = """[sdl]
fullscreen = false
output = texture
windowresolution = 1024x768

[render]
aspect = false

[cpu]
core = auto

[autoexec]
mount C .\\facehard
C:
@echo off
echo.
echo ===========================================================
echo   Nathan Okun's FACEHARD 8.0 (8 August 2018)
echo   Run from inside the Okun Preservation Bundle.
echo   Type EXIT to close DOSBox when done.
echo ===========================================================
echo.
FACEHD80.EXE
"""

DOSBOX_CONF_M79APCLC = """[sdl]
fullscreen = false
output = texture
windowresolution = 1024x768

[render]
aspect = false

[cpu]
core = auto

[autoexec]
mount C .\\m79apclc
C:
@echo off
echo.
echo ===========================================================
echo   Nathan Okun's M79APCLC
echo   Run from inside the Okun Preservation Bundle.
echo   Type EXIT to close DOSBox when done.
echo ===========================================================
echo.
M79APCLC.EXE
"""

WIN_LAUNCHER_FACEHARD = (
    "@echo off\r\n"
    "REM Launches Okun's FACEHARD inside DOSBox-Staging.\r\n"
    'set HERE=%~dp0\r\n'
    'set CONF=%HERE%dosbox_facehard.conf\r\n'
    'set DBX_LOCAL=%HERE%dosbox-staging\\windows\\dosbox.exe\r\n'
    'set DBX_INSTALLED=%LOCALAPPDATA%\\Programs\\DOSBox Staging\\dosbox.exe\r\n'
    'if exist "%DBX_LOCAL%" (\r\n'
    '    "%DBX_LOCAL%" -conf "%CONF%"\r\n'
    ') else if exist "%DBX_INSTALLED%" (\r\n'
    '    "%DBX_INSTALLED%" -conf "%CONF%"\r\n'
    ') else (\r\n'
    '    echo DOSBox-Staging not found.\r\n'
    '    echo Install via:  winget install DOSBoxStaging.DOSBoxStaging\r\n'
    '    echo or download from: https://dosbox-staging.github.io/\r\n'
    '    pause\r\n'
    ')\r\n'
)

WIN_LAUNCHER_M79APCLC = WIN_LAUNCHER_FACEHARD.replace(
    "dosbox_facehard.conf", "dosbox_m79apclc.conf"
).replace("FACEHARD", "M79APCLC")


MACOS_LAUNCHER_FACEHARD = """#!/bin/bash
# Launches Okun's FACEHARD inside DOSBox-Staging on macOS.
HERE="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
CONF="$HERE/dosbox_facehard.conf"

if [ -d "$HERE/dosbox-staging/macos/DOSBox-Staging.app" ]; then
    open -W -a "$HERE/dosbox-staging/macos/DOSBox-Staging.app" --args -conf "$CONF"
elif command -v dosbox-staging >/dev/null 2>&1; then
    dosbox-staging -conf "$CONF"
elif [ -d "/Applications/DOSBox-Staging.app" ]; then
    open -W -a "/Applications/DOSBox-Staging.app" --args -conf "$CONF"
else
    echo "DOSBox-Staging not found."
    echo "Install via:  brew install --cask dosbox-staging"
    echo "or download from:  https://dosbox-staging.github.io/"
    read -p "Press Enter to exit..."
fi
"""

MACOS_LAUNCHER_M79APCLC = MACOS_LAUNCHER_FACEHARD.replace(
    "dosbox_facehard.conf", "dosbox_m79apclc.conf"
).replace("FACEHARD", "M79APCLC")

LINUX_LAUNCHER_FACEHARD = """#!/bin/bash
# Launches Okun's FACEHARD inside DOSBox-Staging on Linux.
HERE="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
CONF="$HERE/dosbox_facehard.conf"

if [ -x "$HERE/dosbox-staging/linux/dosbox" ]; then
    "$HERE/dosbox-staging/linux/dosbox" -conf "$CONF"
elif command -v dosbox-staging >/dev/null 2>&1; then
    dosbox-staging -conf "$CONF"
elif command -v dosbox >/dev/null 2>&1; then
    dosbox -conf "$CONF"
else
    echo "DOSBox-Staging not found."
    echo "Install via your package manager (apt/dnf/pacman) or:"
    echo "  https://dosbox-staging.github.io/"
    read -p "Press Enter to exit..."
fi
"""

LINUX_LAUNCHER_M79APCLC = LINUX_LAUNCHER_FACEHARD.replace(
    "dosbox_facehard.conf", "dosbox_m79apclc.conf"
).replace("FACEHARD", "M79APCLC")

README_TXT = """OKUN PRESERVATION BUNDLE
========================

This zip preserves Nathan Okun's original FACEHARD 8.0 and M79APCLC
naval-armor-penetration calculation programs in a form that runs on any
modern Windows / macOS / Linux system, indefinitely.

Nathan Okun (1949-2024) freely shared his decades of naval armor research
with the historian and wargaming communities. This bundle ensures his
methods remain accessible long after the original 16-bit DOS binaries can
no longer run natively on modern operating systems.

----- HOW TO USE -----

1. Extract this zip anywhere (Desktop, Documents, etc.).

2. Make sure DOSBox-Staging is installed:
   - Windows:  winget install DOSBoxStaging.DOSBoxStaging
               (or download from https://dosbox-staging.github.io/)
   - macOS:    brew install --cask dosbox-staging
   - Linux:    via your package manager, or build from source

3. Double-click the launcher for the program you want:
   - Run_FACEHARD.bat / .command / .sh   -> opens FACEHARD in DOSBox
   - Run_M79APCLC.bat / .command / .sh   -> opens M79APCLC in DOSBox

4. Use the program as Nathan Okun designed it. Type EXIT when done to
   close DOSBox.

----- WHAT'S IN THE BUNDLE -----

facehard/
  FACEHD80.EXE        Compiled FACEHARD 8.0 (face-hardened armor)
  BRUN45.EXE          QuickBASIC 4.5 runtime (required by FACEHD80.EXE)
  FH80MAIN.BAS        Original source - main program
  FH80SBM1.BAS        Original source - subroutines (module 1)
  FH80SBM2.BAS        Original source - subroutines (module 2)
  CHANGELOG.rtf       Okun's change history (FACEHARD 7.0 -> 8.0)

m79apclc/
  M79apclc.exe        Compiled M79APCLC (homogeneous ductile armor)
  M79apclc.bas        Original source
  M79lprnt.exe        Companion print routine
  M79lprnt.bas        Companion source

dosbox_facehard.conf  DOSBox-Staging config that auto-mounts and runs FACEHARD
dosbox_m79apclc.conf  Same for M79APCLC

Run_FACEHARD.{bat|command|sh}   Cross-platform launchers for FACEHARD
Run_M79APCLC.{bat|command|sh}   Cross-platform launchers for M79APCLC

ATTRIBUTION.txt                 Full source attribution and credits
README.txt                      This file

----- IN REMEMBRANCE -----

Nathan Okun (d. 2024) gave the naval-history community the gift of his
research, freely and persistently. This bundle is a small attempt to
ensure that gift remains usable for future generations.

For an active modernized GUI tool that uses faithful Python ports of
Okun's calculations (validated bit-for-bit against the binaries in this
bundle), see Facehard 2.0 — the open-source successor to Nathan Okun's
FACEHARD 8.0 — which ships alongside this preservation bundle.
"""

ATTRIBUTION_TXT = """ATTRIBUTION

This bundle redistributes Nathan Okun's original FACEHARD 8.0 and
M79APCLC programs unmodified, as he openly distributed them via:

- http://www.combinedfleet.com/gunarmor.htm  (FACEHARD)
- http://navweaps.com/index_nathan/M79apdoc.php  (M79APCLC)

Both programs were freely distributed by Mr. Okun for the benefit of the
naval-history and wargaming communities for approximately 25 years prior
to his passing in 2024. They remain his work; this bundle preserves them
unmodified for continued accessibility.

The wrapper components (DOSBox-Staging configurations, launcher scripts,
README and attribution texts) are released under the MIT License along
with the rest of the Facehard 2.0 project. They contain
no Okun-authored material.

DOSBox-Staging itself is GPLv2-licensed; consult its bundled LICENSE if
you redistribute the dosbox-staging/ subfolder.

For the methodology, see Mr. Okun's published works on navweaps.com,
including in particular:

- "Major Historical Naval Armor Penetration Formulae"
  http://navweaps.com/index_nathan/Hstfrmla.php
- "Table of Metallurgical Properties of Naval Armor"
  http://navweaps.com/index_nathan/metalprpsept2009.php
- "Homogeneous Armor Penetration Computer Program M79APCLC"
  http://navweaps.com/index_nathan/M79apdoc.php

In gratitude.
"""


def _find_local_windows_dosbox() -> Path | None:
    """Locate a Windows DOSBox-Staging installation on this machine."""
    candidates = []
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        candidates.append(Path(local_appdata) / "Programs" / "DOSBox Staging")
    program_files = os.environ.get("ProgramFiles")
    if program_files:
        candidates.append(Path(program_files) / "DOSBox Staging")
    for p in candidates:
        if (p / "dosbox.exe").is_file():
            return p
    return None


def _seed_local_windows_dosbox() -> None:
    """Copy the user's installed DOSBox-Staging into dosbox-staging/windows/."""
    src = _find_local_windows_dosbox()
    if src is None:
        raise SystemExit(
            "No local DOSBox-Staging install found. Searched %LOCALAPPDATA%\\"
            "Programs\\DOSBox Staging and %ProgramFiles%\\DOSBox Staging."
        )
    dst = DOSBOX_LOCAL_DIR / "windows"
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    print(f"Copying DOSBox-Staging from {src} -> {dst}")
    for item in src.rglob("*"):
        rel = item.relative_to(src)
        target = dst / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
    print(f"Seeded {dst} ({_count_files(dst)} files).")


def _count_files(path: Path) -> int:
    return sum(1 for p in path.rglob("*") if p.is_file())


def _bundle_dosbox_staging(zf: zipfile.ZipFile) -> int:
    """Recursively add build/preservation_bundle/dosbox-staging/ contents to zip.

    Returns the number of files added. 0 means no DOSBox payload was bundled
    and the launchers will fall back to a system-installed DOSBox.
    """
    if not DOSBOX_LOCAL_DIR.is_dir():
        return 0
    count = 0
    for item in DOSBOX_LOCAL_DIR.rglob("*"):
        if not item.is_file():
            continue
        rel = item.relative_to(BUILD_DIR)  # gives "dosbox-staging/..."
        # Preserve executable bit on macOS / Linux dosbox binaries
        info = zipfile.ZipInfo(str(rel).replace("\\", "/"))
        # Mark .so/.dylib/non-extension files in macos/ or linux/ as executable
        is_executable = (
            rel.parts[1] in ("macos", "linux")
            and (item.suffix == "" or item.name in {"dosbox", "DOSBox-Staging"})
        )
        info.external_attr = (0o100755 if is_executable else 0o100644) << 16
        with item.open("rb") as fh:
            zf.writestr(info, fh.read())
        count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument(
        "--copy-local-windows-dosbox",
        action="store_true",
        help=(
            "Before bundling, copy the user's installed DOSBox-Staging into "
            "build/preservation_bundle/dosbox-staging/windows/."
        ),
    )
    args = parser.parse_args()

    if args.copy_local_windows_dosbox:
        _seed_local_windows_dosbox()

    if not all(p.exists() for p in OKUN_FILES.values()):
        missing = [k for k, v in OKUN_FILES.items() if not v.exists()]
        raise SystemExit(f"Missing Okun source files: {missing}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if OUTPUT_ZIP.exists():
        OUTPUT_ZIP.unlink()

    print(f"Building {OUTPUT_ZIP} ...")
    with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        # Okun's original files
        for archive_path, source_path in OKUN_FILES.items():
            zf.write(source_path, archive_path)
            print(f"  + {archive_path} ({source_path.stat().st_size:,} bytes)")

        # DOSBox configs
        zf.writestr("dosbox_facehard.conf", DOSBOX_CONF_FACEHARD)
        zf.writestr("dosbox_m79apclc.conf", DOSBOX_CONF_M79APCLC)
        print("  + dosbox_facehard.conf, dosbox_m79apclc.conf")

        # Launchers — three OS targets per program
        zf.writestr("Run_FACEHARD.bat", WIN_LAUNCHER_FACEHARD)
        zf.writestr("Run_M79APCLC.bat", WIN_LAUNCHER_M79APCLC)
        # macOS .command and Linux .sh need executable bit; zipfile preserves
        # the perm bits we set via ZipInfo
        for name, content in [
            ("Run_FACEHARD.command", MACOS_LAUNCHER_FACEHARD),
            ("Run_M79APCLC.command", MACOS_LAUNCHER_M79APCLC),
            ("Run_FACEHARD.sh",      LINUX_LAUNCHER_FACEHARD),
            ("Run_M79APCLC.sh",      LINUX_LAUNCHER_M79APCLC),
        ]:
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100755 << 16  # rwxr-xr-x
            zf.writestr(info, content)
            print(f"  + {name} (executable)")

        zf.writestr("README.txt", README_TXT)
        zf.writestr("ATTRIBUTION.txt", ATTRIBUTION_TXT)
        print("  + README.txt, ATTRIBUTION.txt")

        # Bundle DOSBox-Staging payload if present
        dbx_count = _bundle_dosbox_staging(zf)
        if dbx_count > 0:
            print(f"  + dosbox-staging/ ({dbx_count} files)")

    size_kb = OUTPUT_ZIP.stat().st_size / 1024
    size_mb = size_kb / 1024
    print(
        f"\nDone. Bundle size: "
        f"{size_mb:.1f} MB ({size_kb:,.0f} KB) at {OUTPUT_ZIP}"
    )
    if dbx_count == 0:
        print(
            "\nNote: this bundle does NOT include DOSBox-Staging itself. "
            "Users install it separately (see README.txt). To ship a fully "
            "self-contained Windows bundle, run with --copy-local-windows-dosbox "
            "or drop portable releases into "
            "build/preservation_bundle/dosbox-staging/{windows|macos|linux}/ "
            "before re-running this script."
        )
    else:
        print(
            f"\nDOSBox-Staging payload included ({dbx_count} files). "
            "Bundle is self-contained on platforms with bundled binaries; "
            "launchers fall back to a system DOSBox install on the others."
        )


if __name__ == "__main__":
    main()
