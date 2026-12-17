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

Two things the bundle depends on, both checked by
tests/test_preservation_bundle.py:

* Every compiled program needs the QuickBASIC 4.5 run-time module BRUN45.EXE
  in its own folder: without it the program stops at once with "Error in
  loading RTM: BRUN45.EXE - Cannot find file in PATH". DOSBox mounts one
  program folder as drive C:, so each folder carries its own copy.
* The launchers must work whatever the current directory is. The Windows
  launcher first switches to its own folder (`pushd "%~dp0"`) and mounts the
  program folder by a relative name; the macOS / Linux launchers build every
  path from their own location and mount by absolute path. The DOSBox
  configuration files hold display settings only — no `mount`, which would
  depend on the directory DOSBox happened to be started from, and no
  [autoexec] at all: DOSBox-Staging 0.82 runs the `-c` commands BEFORE the
  [autoexec] lines (classic DOSBox runs them after), so anything split
  between the two would run in a different order on different DOSBoxes.

Checked by hand in December 2026 on Windows with DOSBox-Staging 0.82.2 (not by
the tests, which do not start DOSBox): the launcher text, started from another folder
with the bundle extracted into a path containing spaces and parentheses,
runs M79APCLC to its result and mounts the FACEHARD folder; each of the three
EXEs without BRUN45.EXE beside it prints the "Error in loading RTM" message.
The macOS and Linux launchers were only run under Git Bash with a stand-in
for DOSBox that recorded its arguments.
"""

from __future__ import annotations

import argparse
import os
import shutil
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BUILD_DIR = Path(__file__).resolve().parent
DOSBOX_LOCAL_DIR = BUILD_DIR / "dosbox-staging"
OUTPUT_DIR = REPO_ROOT / "dist"
OUTPUT_ZIP = OUTPUT_DIR / "Okun-Preservation-Bundle.zip"

_FACEHARD_DOCS = REPO_ROOT / "Docs" / "facehard"
_M79_DOCS = REPO_ROOT / "Docs" / "M79APCLC"

# The QuickBASIC 4.5 run-time module. One file in the repository; the bundle
# puts a copy beside each compiled program (see the module docstring).
BRUN45_EXE = _FACEHARD_DOCS / "BRUN45.EXE"

OKUN_FILES = {
    "facehard/FH80MAIN.BAS": _FACEHARD_DOCS / "FH80MAIN.BAS",
    "facehard/FH80SBM1.BAS": _FACEHARD_DOCS / "FH80SBM1.BAS",
    "facehard/FH80SBM2.BAS": _FACEHARD_DOCS / "FH80SBM2.BAS",
    "facehard/FACEHD80.EXE": _FACEHARD_DOCS / "FACEHD80.EXE",
    "facehard/BRUN45.EXE": BRUN45_EXE,
    "facehard/CHANGELOG.rtf": _FACEHARD_DOCS / "FACEHARD80CHNGDOC.rtf",
    "m79apclc/M79apclc.bas": _M79_DOCS / "M79apclc.bas",
    "m79apclc/M79apclc.exe": _M79_DOCS / "M79apclc.exe",
    "m79apclc/M79lprnt.bas": _M79_DOCS / "M79lprnt.bas",
    "m79apclc/M79lprnt.exe": _M79_DOCS / "M79lprnt.exe",
    "m79apclc/BRUN45.EXE": BRUN45_EXE,
}

# Display settings only. Deliberately no [autoexec]: the launchers pass the
# mount and the program name on the command line, with paths that do not
# depend on the current directory.
DOSBOX_CONF = """[sdl]
fullscreen = false
output = texture
windowresolution = 1024x768

[render]
aspect = false

[cpu]
core = auto
"""

DOSBOX_CONF_FACEHARD = DOSBOX_CONF
DOSBOX_CONF_M79APCLC = DOSBOX_CONF

# Launcher templates. Placeholders:
#   @TITLE@     program name for messages             FACEHARD 8.0
#   @CONF@      DOSBox configuration file             dosbox_facehard.conf
#   @FOLDER@    program folder inside the bundle      facehard
#   @HOST_EXE@  the program's file name in the zip    FACEHD80.EXE
#   @DOS_EXE@   the name DOS runs it by               FACEHD80.EXE
#   @DOS_NAME@  the same without extension            FACEHD80

_WIN_LAUNCHER = (
    "@echo off\r\n"
    "REM Launches Nathan Okun's @TITLE@ inside DOSBox-Staging.\r\n"
    "REM Works from any folder: it first switches to the folder this file is\r\n"
    "REM in, so the relative paths below never depend on where it was started.\r\n"
    "setlocal\r\n"
    'pushd "%~dp0"\r\n'
    'if not exist "@FOLDER@\\@HOST_EXE@" goto missing\r\n'
    'set "DBX=dosbox-staging\\windows\\dosbox.exe"\r\n'
    'if exist "%DBX%" goto run\r\n'
    'set "DBX=%LOCALAPPDATA%\\Programs\\DOSBox Staging\\dosbox.exe"\r\n'
    'if exist "%DBX%" goto run\r\n'
    "echo DOSBox-Staging not found.\r\n"
    "echo Install via:  winget install DOSBoxStaging.DOSBoxStaging\r\n"
    "echo or download from: https://dosbox-staging.github.io/\r\n"
    "pause\r\n"
    "popd\r\n"
    "exit /b 1\r\n"
    "\r\n"
    ":run\r\n"
    '"%DBX%" -conf "@CONF@" -c "mount C @FOLDER@" -c "C:" -c "@DOS_EXE@"'
    ' -c "echo." -c "echo Type EXIT to close DOSBox, or @DOS_NAME@ to run the program again."\r\n'
    "popd\r\n"
    "exit /b 0\r\n"
    "\r\n"
    ":missing\r\n"
    "echo @FOLDER@\\@HOST_EXE@ was not found next to this launcher.\r\n"
    "echo Extract the whole zip first, then start the launcher from the extracted folder.\r\n"
    "pause\r\n"
    "popd\r\n"
    "exit /b 1\r\n"
)

_POSIX_LAUNCHER_HEAD = """#!/bin/bash
# Launches Nathan Okun's @TITLE@ inside DOSBox-Staging on @OS@.
# Works from any folder: every path is built from this script's own location.
HERE="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
CONF="$HERE/@CONF@"

if [ ! -f "$HERE/@FOLDER@/@HOST_EXE@" ]; then
    echo "@FOLDER@/@HOST_EXE@ was not found next to this launcher."
    echo "Extract the whole zip first, then start the launcher from the extracted folder."
    read -r -p "Press Enter to exit..."
    exit 1
fi

# launch <dosbox command...>: mount the program folder by absolute path and run it.
launch() {
    "$@" -conf "$CONF" \\
        -c "mount C \\"$HERE/@FOLDER@\\"" -c "C:" -c "@DOS_EXE@" \\
        -c "echo." -c "echo Type EXIT to close DOSBox, or @DOS_NAME@ to run the program again."
}

"""

_MACOS_LAUNCHER = _POSIX_LAUNCHER_HEAD.replace("@OS@", "macOS") + """\
if [ -d "$HERE/dosbox-staging/macos/DOSBox-Staging.app" ]; then
    launch open -W -a "$HERE/dosbox-staging/macos/DOSBox-Staging.app" --args
elif command -v dosbox-staging >/dev/null 2>&1; then
    launch dosbox-staging
elif [ -d "/Applications/DOSBox-Staging.app" ]; then
    launch open -W -a "/Applications/DOSBox-Staging.app" --args
else
    echo "DOSBox-Staging not found."
    echo "Install via:  brew install --cask dosbox-staging"
    echo "or download from:  https://dosbox-staging.github.io/"
    read -r -p "Press Enter to exit..."
fi
"""

_LINUX_LAUNCHER = _POSIX_LAUNCHER_HEAD.replace("@OS@", "Linux") + """\
if [ -x "$HERE/dosbox-staging/linux/dosbox" ]; then
    launch "$HERE/dosbox-staging/linux/dosbox"
elif command -v dosbox-staging >/dev/null 2>&1; then
    launch dosbox-staging
elif command -v dosbox >/dev/null 2>&1; then
    launch dosbox
else
    echo "DOSBox-Staging not found."
    echo "Install via your package manager (apt/dnf/pacman) or:"
    echo "  https://dosbox-staging.github.io/"
    read -r -p "Press Enter to exit..."
fi
"""

_PROGRAMS = {
    "FACEHARD": {
        "@TITLE@": "FACEHARD 8.0",
        "@CONF@": "dosbox_facehard.conf",
        "@FOLDER@": "facehard",
        "@HOST_EXE@": "FACEHD80.EXE",
        "@DOS_EXE@": "FACEHD80.EXE",
        "@DOS_NAME@": "FACEHD80",
    },
    "M79APCLC": {
        "@TITLE@": "M79APCLC",
        "@CONF@": "dosbox_m79apclc.conf",
        "@FOLDER@": "m79apclc",
        "@HOST_EXE@": "M79apclc.exe",
        "@DOS_EXE@": "M79APCLC.EXE",
        "@DOS_NAME@": "M79APCLC",
    },
}


def _fill(template: str, program: str) -> str:
    text = template
    for placeholder, value in _PROGRAMS[program].items():
        text = text.replace(placeholder, value)
    return text


WIN_LAUNCHER_FACEHARD = _fill(_WIN_LAUNCHER, "FACEHARD")
WIN_LAUNCHER_M79APCLC = _fill(_WIN_LAUNCHER, "M79APCLC")
MACOS_LAUNCHER_FACEHARD = _fill(_MACOS_LAUNCHER, "FACEHARD")
MACOS_LAUNCHER_M79APCLC = _fill(_MACOS_LAUNCHER, "M79APCLC")
LINUX_LAUNCHER_FACEHARD = _fill(_LINUX_LAUNCHER, "FACEHARD")
LINUX_LAUNCHER_M79APCLC = _fill(_LINUX_LAUNCHER, "M79APCLC")

README_TXT = """OKUN PRESERVATION BUNDLE
========================

This zip preserves Nathan Okun's original FACEHARD 8.0 and M79APCLC
naval-armor-penetration calculation programs, together with what is needed
to run them under the DOSBox-Staging emulator on current Windows, macOS and
Linux systems.

Nathan Okun freely shared his decades of naval armor research
with the historian and wargaming communities. This bundle ensures his
methods remain accessible long after the original 16-bit DOS binaries can
no longer run natively on modern operating systems.

----- HOW TO USE -----

1. Extract this zip anywhere (Desktop, Documents, etc.). Extract ALL of it:
   the launchers need the folders next to them.

2. Make sure DOSBox-Staging is available. If this zip has a dosbox-staging/
   folder with a copy for your system, the launcher uses that copy and
   nothing needs to be installed. Otherwise install it:
   - Windows:  winget install DOSBoxStaging.DOSBoxStaging
               (or download from https://dosbox-staging.github.io/)
   - macOS:    brew install --cask dosbox-staging
   - Linux:    via your package manager, or build from source

3. Double-click the launcher for the program you want:
   - Run_FACEHARD.bat / .command / .sh   -> opens FACEHARD in DOSBox
   - Run_M79APCLC.bat / .command / .sh   -> opens M79APCLC in DOSBox
   The launchers can be started from any folder.

4. Use the program as Nathan Okun designed it. When you leave the program
   you are at the DOSBox prompt: type EXIT to close DOSBox.

----- WHAT'S IN THE BUNDLE -----

facehard/
  FACEHD80.EXE        Compiled FACEHARD 8.0 (face-hardened armor)
  BRUN45.EXE          QuickBASIC 4.5 run-time module. FACEHD80.EXE loads it
                      when it starts and stops with "Error in loading RTM"
                      if it is not in this folder.
  FH80MAIN.BAS        Original source - main program
  FH80SBM1.BAS        Original source - subroutines (module 1)
  FH80SBM2.BAS        Original source - subroutines (module 2)
  CHANGELOG.rtf       Okun's change history (FACEHARD 7.0 -> 8.0)

m79apclc/
  M79apclc.exe        Compiled M79APCLC (homogeneous ductile armor)
  M79apclc.bas        Original source
  M79lprnt.exe        Companion program: prints its table on a printer.
                      DOSBox has no printer attached, and the program stops
                      with "Device unavailable" when it starts to print, so
                      it has no launcher.
  M79lprnt.bas        Companion source
  BRUN45.EXE          QuickBASIC 4.5 run-time module, the same file as in
                      facehard/. M79apclc.exe and M79lprnt.exe load it when
                      they start and stop with "Error in loading RTM" if it
                      is not in this folder.

dosbox_facehard.conf  DOSBox-Staging display settings used by the FACEHARD launchers
dosbox_m79apclc.conf  Same for M79APCLC

Run_FACEHARD.{bat|command|sh}   Cross-platform launchers for FACEHARD
Run_M79APCLC.{bat|command|sh}   Cross-platform launchers for M79APCLC

ATTRIBUTION.txt                 Full source attribution and credits
README.txt                      This file

To start a program without a launcher, give DOSBox the program folder as
drive C: and run the EXE, for example:
    dosbox -c "mount C <path to this folder>/facehard" -c "C:" -c "FACEHD80.EXE"

----- WITH GRATITUDE -----

Nathan Okun gave the naval-history community the gift of his
research, freely and persistently. This bundle is a small attempt to
ensure that gift remains usable for future generations.

For an actively developed GUI tool built on Python ports of these two
programs, see Alpheidae — the open-source successor to Nathan Okun's
FACEHARD 8.0 — which ships alongside this preservation bundle. Its FACEHARD
port reproduces both screens FACEHD80.EXE prints - its results and its
ballistic-limits pages - character for character on more than 21,000
real runs of the original program (kept in the Alpheidae source
tree under tests/fixtures/facehard/bulk/ and replayed by
tests/dosbox/fh_differential.py).
"""

ATTRIBUTION_TXT = """ATTRIBUTION

This bundle redistributes Nathan Okun's original FACEHARD 8.0 and
M79APCLC programs unmodified, as he openly distributed them via:

- http://www.combinedfleet.com/gunarmor.htm  (FACEHARD)
- http://navweaps.com/index_nathan/M79apdoc.php  (M79APCLC)

Both programs were freely distributed by Mr. Okun for the benefit of the
naval-history and wargaming communities. They remain his work; this bundle
preserves them unmodified for continued accessibility.

BRUN45.EXE, which sits beside the compiled programs, is not Mr. Okun's
work: it identifies itself as "Microsoft (R) QuickBASIC Compiler Runtime
Version 4.50, (C) Copyright Microsoft Corporation, 1982-1988". The compiled
programs load it when they start and do not run without it.

The wrapper components (DOSBox-Staging configurations, launcher scripts,
README and attribution texts) are part of the Alpheidae project and are
released with it under the Creative Commons Attribution-NonCommercial 4.0
International license (CC BY-NC 4.0). They contain no Okun-authored
material.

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

# archive name -> text, for the files generated by this script.
GENERATED_FILES = {
    "dosbox_facehard.conf": DOSBOX_CONF_FACEHARD,
    "dosbox_m79apclc.conf": DOSBOX_CONF_M79APCLC,
    "Run_FACEHARD.bat": WIN_LAUNCHER_FACEHARD,
    "Run_M79APCLC.bat": WIN_LAUNCHER_M79APCLC,
    "Run_FACEHARD.command": MACOS_LAUNCHER_FACEHARD,
    "Run_M79APCLC.command": MACOS_LAUNCHER_M79APCLC,
    "Run_FACEHARD.sh": LINUX_LAUNCHER_FACEHARD,
    "Run_M79APCLC.sh": LINUX_LAUNCHER_M79APCLC,
    "README.txt": README_TXT,
    "ATTRIBUTION.txt": ATTRIBUTION_TXT,
}

# macOS .command and Linux .sh need the executable bit.
_EXECUTABLE_SUFFIXES = (".command", ".sh")


def _find_local_windows_dosbox() -> Path | None:
    """Locate a Windows DOSBox-Staging installation on this machine."""
    candidates = []
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        candidates.append(Path(local_appdata) / "Programs" / "DOSBox Staging")
    program_files = os.environ.get("ProgramFiles")  # noqa: SIM112 — Windows' own spelling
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


def build_bundle(output_zip: Path, *, include_dosbox: bool = True) -> int:
    """Write the bundle to `output_zip`, replacing a file already there.

    `include_dosbox=False` leaves the DOSBox-Staging payload out even when
    build/preservation_bundle/dosbox-staging/ is populated (the tests use it:
    the payload is tens of megabytes and has nothing to do with what they
    check). Returns the number of DOSBox-Staging files bundled.
    """
    missing = [k for k, v in OKUN_FILES.items() if not v.exists()]
    if missing:
        raise SystemExit(f"Missing Okun source files: {missing}")

    output_zip.parent.mkdir(parents=True, exist_ok=True)
    if output_zip.exists():
        output_zip.unlink()

    print(f"Building {output_zip} ...")
    with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        # Okun's original files (and the run-time module beside each program)
        for archive_path, source_path in OKUN_FILES.items():
            zf.write(source_path, archive_path)
            print(f"  + {archive_path} ({source_path.stat().st_size:,} bytes)")

        # DOSBox configs, launchers (three OS targets per program), texts
        for name, content in GENERATED_FILES.items():
            if name.endswith(_EXECUTABLE_SUFFIXES):
                # zipfile preserves the perm bits we set via ZipInfo
                info = zipfile.ZipInfo(name)
                info.external_attr = 0o100755 << 16  # rwxr-xr-x
                zf.writestr(info, content)
                print(f"  + {name} (executable)")
            else:
                zf.writestr(name, content)
                print(f"  + {name}")

        # Bundle DOSBox-Staging payload if present
        dbx_count = _bundle_dosbox_staging(zf) if include_dosbox else 0
        if dbx_count > 0:
            print(f"  + dosbox-staging/ ({dbx_count} files)")
    return dbx_count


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

    dbx_count = build_bundle(OUTPUT_ZIP)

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
