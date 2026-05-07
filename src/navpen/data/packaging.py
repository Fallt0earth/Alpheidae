"""Resource-path helper that works in both dev runs and PyInstaller-frozen builds."""

from __future__ import annotations

import sys
from pathlib import Path


def data_root() -> Path:
    """Return the absolute path to the project's `data/` directory.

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
