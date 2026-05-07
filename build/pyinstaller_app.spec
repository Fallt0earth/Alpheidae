# PyInstaller spec for the Naval Penetration Simulator (one-file Windows .exe).
#
# Usage:
#   .venv/Scripts/python.exe -m PyInstaller build/pyinstaller_app.spec --clean
#
# Output: dist/NavalPenetration.exe (single file, no Python install required)

from pathlib import Path

# SPECPATH is provided by PyInstaller at parse time
PROJECT_ROOT = Path(SPECPATH).parent
DATA_DIR = PROJECT_ROOT / "data"

a = Analysis(
    [str(PROJECT_ROOT / "src" / "navpen" / "__main__.py")],
    pathex=[str(PROJECT_ROOT / "src")],
    binaries=[],
    datas=[
        (str(DATA_DIR / "armors"),        "data/armors"),
        (str(DATA_DIR / "guns"),          "data/guns"),
        (str(DATA_DIR / "range_tables"),  "data/range_tables"),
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
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="NavalPenetration",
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
)
