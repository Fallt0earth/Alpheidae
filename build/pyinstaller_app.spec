# PyInstaller spec for Alpheidae (one-file Windows .exe).
#
# Usage:
#   .venv/Scripts/python.exe -m PyInstaller build/pyinstaller_app.spec --clean
#
# Output: dist/Alpheidae.exe (single file, no Python install required)
#
# With ALPHEIDAE_BUILD_LAYOUT=onedir in the environment the same analysis is
# written as a FOLDER, <distpath>/Alpheidae/Alpheidae.exe beside its DLLs.
# That is the layout the Microsoft Store package (build/make_msix.py) wraps:
# nothing is unpacked to %TEMP% at every start, and the Qt libraries stay
# separate files.

import os
from pathlib import Path

ONEDIR = os.environ.get("ALPHEIDAE_BUILD_LAYOUT", "onefile").lower() == "onedir"

# SPECPATH is provided by PyInstaller at parse time
PROJECT_ROOT = Path(SPECPATH).parent
DATA_DIR = PROJECT_ROOT / "data"
ICON_DIR = PROJECT_ROOT / "src" / "alpheidae" / "resources"
APP_ICON = ICON_DIR / "alpheidae.ico"

a = Analysis(
    [str(PROJECT_ROOT / "src" / "alpheidae" / "__main__.py")],
    pathex=[str(PROJECT_ROOT / "src")],
    binaries=[],
    datas=[
        (str(DATA_DIR / "armors"),        "data/armors"),
        (str(DATA_DIR / "guns"),          "data/guns"),
        (str(DATA_DIR / "range_tables"),  "data/range_tables"),
        (str(DATA_DIR / "drag_tables"),   "data/drag_tables"),
        # Bundle icons next to the package so importlib.resources finds them
        # at runtime (matches the editable-install layout).
        (str(ICON_DIR / "alpheidae.ico"), "alpheidae/resources"),
        (str(ICON_DIR / "alpheidae.png"), "alpheidae/resources"),
        # Third-party licence notices (tools/make_third_party_notices.py).
        *([(str(ICON_DIR / "THIRD-PARTY-NOTICES.txt"), "alpheidae/resources")]
          if (ICON_DIR / "THIRD-PARTY-NOTICES.txt").is_file() else []),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "PyQt5", "IPython", "jupyter", "notebook", "test"],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    *(() if ONEDIR else (a.binaries, a.zipfiles, a.datas)),
    [],
    exclude_binaries=ONEDIR,
    name="Alpheidae",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                       # UPX disabled for debuggability
    runtime_tmpdir=None,
    console=False,                   # GUI mode — no console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(APP_ICON),              # multi-resolution Windows .ico
)

if ONEDIR:
    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=False,
        upx=False,
        name="Alpheidae",
    )
