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

    # src/navpen/data/packaging.py -> repo root is parents[3]
    return Path(__file__).resolve().parents[3] / "data"


def user_data_root() -> Path:
    """Return the absolute path to the per-user navpen data directory.

    Platform-specific:
      - Windows: %APPDATA%\\navpen\\user_data
      - macOS: ~/Library/Application Support/navpen/user_data
      - Linux/other: $XDG_DATA_HOME/navpen/user_data, defaulting to
        ~/.local/share/navpen/user_data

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
    return base / "navpen" / "user_data"
