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

#: Environment variable naming the curated data directory explicitly.
DATA_DIR_ENV_VAR = "ALPHEIDAE_DATA_DIR"


def data_root() -> Path:
    """Return the path of the curated `data/` directory (armors, guns, range
    tables, drag tables). The directory is not checked here: `load_all`
    raises `DataRootMissingError` if it is not there.

    Where the data is looked for, in this order:

    1. `$ALPHEIDAE_DATA_DIR`, when set and not empty: used as given.
    2. The PyInstaller one-file build (`Alpheidae.exe`): `<_MEIPASS>/data`,
       unpacked next to the program at start-up. The spec file
       `build/pyinstaller_app.spec` puts it there.
    3. A source checkout, run directly or through an editable install
       (`pip install -e .`): `<repo>/data`, three levels above this file.

    A regular, NON-editable `pip install` is not a supported way to run
    Alpheidae: `data/` is not part of the Python package, so the wheel does
    not contain it, and case 3 then points at a `data` folder inside the
    Python environment that does not exist. Such an install works only with
    `$ALPHEIDAE_DATA_DIR` set to a copy of the repository's `data/`
    directory. (Shipping the data inside the package would mean moving
    `data/` under `src/alpheidae/`; that has not been done.)
    """
    override = os.environ.get(DATA_DIR_ENV_VAR)
    if override:
        return Path(override)

    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass is None:
            raise RuntimeError("frozen build but _MEIPASS not set")
        return Path(meipass) / "data"

    # src/alpheidae/data/packaging.py -> repo root is parents[3]
    return Path(__file__).resolve().parents[3] / "data"


def describe_data_root_source() -> str:
    """One line saying which of the `data_root()` cases applies right now."""
    if os.environ.get(DATA_DIR_ENV_VAR):
        return f"the environment variable {DATA_DIR_ENV_VAR}"
    if getattr(sys, "frozen", False):
        return "the data unpacked by the Alpheidae program at start-up"
    return "the `data` folder of the source checkout this copy runs from"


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


# --- running as an installed MSIX / Microsoft Store package -----------------

_APPMODEL_ERROR_NO_PACKAGE = 15700
_ERROR_INSUFFICIENT_BUFFER = 122


def package_family_name() -> str | None:
    """The package family name when the program runs with MSIX package
    identity (installed from the Microsoft Store, or a registered package
    layout); None when it runs unpackaged or on another platform.

    Asks Windows itself (kernel32 `GetCurrentPackageFamilyName`), so it is
    true of the running PROCESS: Python from the Store has an identity too.
    """
    if sys.platform != "win32":
        return None
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        length = ctypes.c_uint32(0)
        rc = kernel32.GetCurrentPackageFamilyName(ctypes.byref(length), None)
        if rc != _ERROR_INSUFFICIENT_BUFFER or length.value == 0:
            return None                      # 15700: the process has no package
        buffer = ctypes.create_unicode_buffer(length.value)
        if kernel32.GetCurrentPackageFamilyName(ctypes.byref(length), buffer) != 0:
            return None
        return buffer.value or None
    except (AttributeError, OSError):        # no such export (before Windows 8)
        return None


def on_disk_path(path: Path) -> Path:
    """Where `path` really is, for handing to ANOTHER program or showing to
    the user. Inside the program keep using the path as it is.

    A packaged (Microsoft Store) program does not always write under
    %APPDATA% where it thinks it does. Measured on a registered package of
    this program (Windows 11, December 2026), looking from outside it:

    * a folder the program CREATES under %APPDATA% is made under
      `%LOCALAPPDATA%\\Packages\\<family>\\LocalCache\\Roaming\\` instead,
      and the program is shown a merged view - Explorer or a text editor
      started on the path the program sees would find nothing;
    * a folder that already existed for real (left by an unpackaged copy of
      the program) is written in place;
    * for a file that exists, Windows tells the program which it is: the
      final path (`Path.resolve`) is the redirected one in the first case
      and the real one in the second.

    So: unpackaged, `path` itself; a path that exists, its final path; a
    path that does not exist yet, the place its nearest existing folder
    puts it - or, when nothing of it exists below %APPDATA%, the package's
    LocalCache, where Windows will create it.
    """
    family = package_family_name()
    if family is None:
        return path
    path = Path(os.path.abspath(path))
    try:
        if path.exists():
            return path.resolve()
    except OSError:
        return path
    local = os.environ.get("LOCALAPPDATA")
    for env, redirected in (("APPDATA", "Roaming"), ("LOCALAPPDATA", "Local")):
        base = os.environ.get(env)
        if not base or not local:
            continue
        base_path = Path(os.path.abspath(base))
        try:
            relative = path.relative_to(base_path)
        except ValueError:
            continue
        if relative.parts[:1] == ("Packages",):
            return path                      # already a package location
        # The nearest folder that exists decides, unless that is the AppData
        # folder itself: what is created directly in it is redirected.
        for depth in range(len(relative.parts) - 1, 0, -1):
            ancestor = base_path.joinpath(*relative.parts[:depth])
            try:
                if ancestor.exists():
                    return ancestor.resolve().joinpath(*relative.parts[depth:])
            except OSError:
                break
        return Path(local) / "Packages" / family / "LocalCache" / redirected / relative
    return path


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
    invocations do nothing. Returns a message for the user (the GUI shows it
    in the status bar), or `None` when there is nothing to report:

    - a summary, when files were copied;
    - the reason, when the user-data directory could not be prepared (for
      example `%APPDATA%` points at a file, or is read-only). The migration
      is then not finished: no marker is written, so it is tried again at
      the next start (files already copied are left as they are). This
      function does not raise `OSError`: a legacy-data migration must never
      stop the program from starting.

    Conservative semantics: per-file `copy if missing` rather than a
    blanket `copytree` overwrite, so user edits in either dir are never
    clobbered.
    """
    new_root = user_data_root()
    try:
        return _migrate_legacy_user_data(new_root)
    except OSError as e:
        return (
            f"The user-data folder {new_root} cannot be used "
            f"({e.strerror or e}). Guns and armors you add cannot be saved "
            "until that is fixed; user data from an earlier version, if "
            "there is any, may not have been carried over."
        )


def _migrate_legacy_user_data(new_root: Path) -> str | None:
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
