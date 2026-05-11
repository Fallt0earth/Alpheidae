"""Resource-path helpers for both dev runs, PyInstaller-frozen builds, and
the per-user data directory used by Item 10 (user-defined guns/armors).

The package was renamed `facehard2` → `alpheidae` after v1.7 close. Two
back-compat shims live in this module so existing v1.7-era users do not
lose configuration on upgrade:

* `find_dosbox_exe()` still reads `$FACEHARD2_DOSBOX_EXE` after the new
  `$ALPHEIDAE_DOSBOX_EXE`.
* `migrate_legacy_user_data()` performs a one-shot copy of the v1.7
  `%APPDATA%\\facehard2\\user_data\\` directory contents into the new
  `%APPDATA%\\alpheidae\\user_data\\` location on first startup.
"""

from __future__ import annotations

import os
import shutil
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

    # src/alpheidae/data/packaging.py -> repo root is parents[3]
    return Path(__file__).resolve().parents[3] / "data"


def find_dosbox_exe() -> Path | None:
    """Locate dosbox.exe across common install paths. v1.5 Item 9 (cut corner #5).

    Search order:
      1. `$ALPHEIDAE_DOSBOX_EXE` environment variable (explicit override)
      2. `$FACEHARD2_DOSBOX_EXE` (legacy v1.7 alias — kept for back-compat;
         emits a `DeprecationWarning` when matched)
      3. `$DOSBOX_EXE` environment variable (general convention)
      4. Standard DOSBox-Staging install locations on Windows
      5. `dosbox` / `dosbox-staging` on $PATH (Linux/macOS package managers)

    Returns the first path that exists, or None if nothing is found. The
    capture scripts raise SystemExit with a useful message in that case
    rather than crashing on an obviously-missing binary.
    """
    # 1, 2, 3 — environment override (with legacy alias)
    for env_var in ("ALPHEIDAE_DOSBOX_EXE", "FACEHARD2_DOSBOX_EXE", "DOSBOX_EXE"):
        if (env := os.environ.get(env_var)):
            p = Path(env)
            if p.exists():
                if env_var == "FACEHARD2_DOSBOX_EXE":
                    import warnings
                    warnings.warn(
                        "FACEHARD2_DOSBOX_EXE is the legacy v1.7 env var; "
                        "rename to ALPHEIDAE_DOSBOX_EXE.",
                        DeprecationWarning,
                        stacklevel=2,
                    )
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
    """Return the absolute path to the per-user Alpheidae data directory.

    Platform-specific:
      - Windows: %APPDATA%\\alpheidae\\user_data
      - macOS: ~/Library/Application Support/alpheidae/user_data
      - Linux/other: $XDG_DATA_HOME/alpheidae/user_data, defaulting to
        ~/.local/share/alpheidae/user_data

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
    return base / "alpheidae" / "user_data"


def _legacy_user_data_root() -> Path:
    """Return the v1.7 (`facehard2`) per-user data path on this platform.

    Mirrors `user_data_root()` but with the legacy package name. Used only
    by `migrate_legacy_user_data()` so v1.7 users keep their saved guns
    and armors after the v1.7→v1.8 rename.
    """
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        xdg = os.environ.get("XDG_DATA_HOME")
        base = Path(xdg) if xdg else (Path.home() / ".local" / "share")
    return base / "facehard2" / "user_data"


_MIGRATION_MARKER = ".migrated_from_facehard2"


def migrate_legacy_user_data() -> str | None:
    """One-shot copy of v1.7 user data into the new alpheidae location.

    Idempotent: writes a marker file under the new dir so subsequent
    invocations do nothing. Returns a human-readable summary string when
    a migration ran (the GUI surfaces this as a status-bar message), or
    `None` when there was nothing to do.

    Conservative semantics: per-file `copy if missing` rather than a
    blanket `copytree` overwrite, so user edits in either dir are never
    clobbered.
    """
    new_root = user_data_root()
    legacy = _legacy_user_data_root()
    marker = new_root / _MIGRATION_MARKER

    if marker.exists():
        return None
    if not legacy.exists():
        # Mark as done so we don't keep stat()-ing the legacy path forever
        new_root.mkdir(parents=True, exist_ok=True)
        marker.touch()
        return None

    new_root.mkdir(parents=True, exist_ok=True)
    copied = 0
    for src_path in legacy.rglob("*"):
        if not src_path.is_file():
            continue
        rel = src_path.relative_to(legacy)
        dst_path = new_root / rel
        if dst_path.exists():
            continue
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(src_path, dst_path)
            copied += 1
        except OSError:
            # Permissions / file lock — skip individually rather than aborting
            continue
    marker.write_text(
        f"Migrated {copied} file(s) from {legacy} on first startup.\n",
        encoding="utf-8",
    )
    if copied == 0:
        return None
    return f"Migrated {copied} user-data file(s) from legacy {legacy}."
