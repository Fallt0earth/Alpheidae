"""Resource-path helpers for both dev runs, PyInstaller-frozen builds, and
the per-user data directory used by Item 10 (user-defined guns/armors)."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def data_root() -> Path:
    """Return the absolute path to the project's curated `data/` directory.

    In a PyInstaller --onefile build, data/ is unpacked into sys._MEIPASS at runtime.
    In a dev checkout, it lives at <repo>/data alongside src/.
    """
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass is None:
            raise RuntimeError("frozen build but _MEIPASS not set")
        return Path(meipass) / "data"

    # src/facehard2/data/packaging.py -> repo root is parents[3]
    return Path(__file__).resolve().parents[3] / "data"


def find_dosbox_exe() -> Path | None:
    """Locate dosbox.exe across common install paths. v1.5 Item 9 (cut corner #5).

    Search order:
      1. `$FACEHARD2_DOSBOX_EXE` environment variable (explicit override)
      2. `$DOSBOX_EXE` environment variable (general convention)
      3. Standard DOSBox-Staging install locations on Windows
      4. `dosbox` / `dosbox-staging` on $PATH (Linux/macOS package managers)

    Returns the first path that exists, or None if nothing is found. The
    capture scripts raise SystemExit with a useful message in that case
    rather than crashing on an obviously-missing binary.
    """
    # 1 & 2 — environment override
    for env_var in ("FACEHARD2_DOSBOX_EXE", "DOSBOX_EXE"):
        if (env := os.environ.get(env_var)):
            p = Path(env)
            if p.exists():
                return p

    # 3 — Windows standard locations
    if sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA")
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        candidates = [
            Path(local_app) / "Programs" / "DOSBox Staging" / "dosbox.exe"
            if local_app else None,
            Path(program_files) / "DOSBox Staging" / "dosbox.exe",
            Path(program_files_x86) / "DOSBox Staging" / "dosbox.exe",
            Path(program_files) / "DOSBox-X" / "dosbox-x.exe",
        ]
        for p in candidates:
            if p is not None and p.exists():
                return p

    # 4 — Linux / macOS PATH
    import shutil
    for name in ("dosbox-staging", "dosbox"):
        if (resolved := shutil.which(name)):
            return Path(resolved)

    return None


def user_data_root() -> Path:
    """Return the absolute path to the per-user Facehard 2.0 data directory.

    Platform-specific:
      - Windows: %APPDATA%\\facehard2\\user_data
      - macOS: ~/Library/Application Support/facehard2/user_data
      - Linux/other: $XDG_DATA_HOME/facehard2/user_data, defaulting to
        ~/.local/share/facehard2/user_data

    The directory is NOT created here — the loader treats a missing
    user_data_root() as "no user entries", and the GUI Save action
    creates subdirectories on demand. This way pytest sessions that
    do not exercise user data leave no filesystem trace.
    """
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        xdg = os.environ.get("XDG_DATA_HOME")
        base = Path(xdg) if xdg else (Path.home() / ".local" / "share")
    return base / "facehard2" / "user_data"
