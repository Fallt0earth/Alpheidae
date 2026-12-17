"""Persistence layer for user-defined guns and armors (v1.5 Item 10c).

Writes validated `Gun` and `Armor` instances out as YAML into the
per-user data directory. Path-safety: the YAML filename is derived from
the model's `id` field after sanitization (alnum, underscore, hyphen,
dot only). Atomic writes via tempfile + os.replace so a crash mid-write
cannot leave a corrupt YAML.

An existing entry is never replaced silently. `save_user_gun` /
`save_user_armor` raise `UserEntryExistsError` when a file for the entry is
already there (compared without regard to upper/lower case, so the result is
the same on Windows and on case-sensitive file systems), unless the caller
passes `overwrite=True`. `find_user_entry_conflict` is the check to make
BEFORE asking the user to confirm a new entry: it also knows the ids already
in the registry and gives the reason in words the dialogs can show.

The simulator's loader picks these files up on next `load_all()` call.
The GUI calls `reload_registry()` after save to refresh dropdowns
without an app restart.
"""

from __future__ import annotations

import contextlib
import os
import re
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import yaml

from alpheidae.data.models import Armor, Gun
from alpheidae.data.packaging import user_data_root

# Allow alnum + underscore + dot + hyphen. Anything else (slashes, dotdot,
# null bytes, spaces) becomes a single underscore. This rejects
# path-traversal attempts; the loader's failure mode is "user file
# warning, app keeps running" so even a sanitized name that happens to
# collide cannot break startup.
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

#: Longest id accepted for a user entry. The id becomes a file name; this
#: keeps the name (and the temporary file written beside it) well inside the
#: 255-character limit of a file name and leaves room for the folder path
#: under Windows' 260-character path limit.
MAX_USER_ID_LENGTH = 100

# kind (the sub-folder of the user-data directory) -> word used in messages
_KIND_NOUN = {"guns": "gun", "armors": "armor"}


class UserDataPathError(ValueError):
    """Raised when an id cannot be turned into a safe file name."""


class UserEntryExistsError(ValueError):
    """Raised when saving would replace a user entry that is already on disk."""


def safe_filename_for(model_id: str) -> str:
    """Return a safe filename stem for the given model id.

    Raises `UserDataPathError` if the id is empty, too long, sanitizes to
    nothing usable (e.g. "/", ".." or an id with no ASCII letter or digit),
    starts with a dot (which would create a hidden file) or is a Windows
    reserved device name. The message says what to change.
    """
    if not model_id:
        raise UserDataPathError("The ID is empty.")
    if len(model_id) > MAX_USER_ID_LENGTH:
        raise UserDataPathError(
            f"The ID is {len(model_id)} characters long; the limit is "
            f"{MAX_USER_ID_LENGTH} (the ID becomes the file name)."
        )
    sanitized = _SAFE_FILENAME_RE.sub("_", model_id)
    if not sanitized.strip("._-"):
        raise UserDataPathError(
            f"ID {model_id!r} has no letter A-Z or digit in it. The ID "
            "becomes the file name, which is built from the letters A-Z "
            "(without accents), digits, '.', '_' and '-'; every other "
            "character is replaced by '_'."
        )
    if sanitized.startswith("."):
        raise UserDataPathError(
            f"ID {model_id!r} starts with a dot, which would create a hidden "
            "file. Start the ID with a letter or digit."
        )
    # Windows reserved device names: match case-insensitively against the
    # stem before the first dot (e.g. "con", "Com1.backup" both target
    # device names when a suffix is appended).
    stem = sanitized.split(".", 1)[0].upper()
    reserved = {"CON", "PRN", "AUX", "NUL"} | {
        f"{base}{n}" for base in ("COM", "LPT") for n in range(1, 10)
    }
    if stem in reserved:
        raise UserDataPathError(
            f"ID {model_id!r} cannot be used: {stem} is a device name "
            "reserved by Windows and cannot name a file. Choose another ID."
        )
    return sanitized


def _kind_dir(kind: str, root: Path | None) -> Path:
    if kind not in _KIND_NOUN:
        raise ValueError(f"unknown user-entry kind {kind!r}; expected one of {sorted(_KIND_NOUN)}")
    return (root if root is not None else user_data_root()) / kind


def user_entry_path(kind: str, model_id: str, root: Path | None = None) -> Path:
    """Where a NEW entry with this id would be written: <root>/<kind>/<safe-id>.yaml.

    `kind` is "guns" or "armors". Raises `UserDataPathError` for an id that
    cannot be turned into a file name.
    """
    return _kind_dir(kind, root) / f"{safe_filename_for(model_id)}.yaml"


def find_user_entry_file(kind: str, model_id: str, root: Path | None = None) -> Path | None:
    """The file (or folder) already occupying this id's place on disk, if any.

    The name is compared without regard to upper/lower case, whatever the
    file system: `UK_8in_Mk8.yaml` occupies the place of `uk_8in_mk8`.
    Raises `UserDataPathError` for an id that cannot name a file, and
    `OSError` if the folder cannot be listed.
    """
    wanted = f"{safe_filename_for(model_id)}.yaml".casefold()
    directory = _kind_dir(kind, root)
    if not directory.is_dir():
        return None
    for entry in sorted(directory.iterdir()):
        if entry.name.casefold() == wanted:
            return entry
    return None


def _same_file_name(a: str, b: str) -> bool:
    """True when two ids would be stored under the same file name."""
    try:
        return safe_filename_for(a).casefold() == safe_filename_for(b).casefold()
    except UserDataPathError:
        return False


def _ids_in_user_files(directory: Path) -> list[tuple[Path, str]]:
    """(file, id) for every readable YAML mapping with a string `id` in `directory`.

    Used only to spot an id that is already taken by a file whose NAME differs
    from its id (a hand-renamed file). Files that cannot be read or parsed are
    skipped here; their file names are still protected by
    `find_user_entry_file`, and the loader reports them.
    """
    found: list[tuple[Path, str]] = []
    if not directory.is_dir():
        return found
    for path in sorted(directory.glob("*.yaml")):
        try:
            with path.open("r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f)
        except (OSError, ValueError, yaml.YAMLError):
            continue
        if isinstance(loaded, dict) and isinstance(loaded.get("id"), str):
            found.append((path, loaded["id"]))
    return found


def find_user_entry_conflict(
    kind: str,
    model_id: str,
    existing_ids: Iterable[str] = (),
    root: Path | None = None,
) -> str | None:
    """Why `model_id` cannot be used for a NEW user entry, or None if it can.

    `kind` is "guns" or "armors"; `existing_ids` are the ids of that kind
    already in the registry (curated and user). The answer is a sentence for
    the person typing the id. An id is refused when

    - it cannot be turned into a file name (`safe_filename_for`);
    - it equals an existing id, differs from one only in upper/lower case, or
      would be stored under the same file name as one (`UK 8in Mk8` and
      `UK_8in_Mk8` both become `UK_8in_Mk8.yaml`);
    - a file for it is already in the user-data folder — including a file
      the loader could not read, which is therefore not in the registry;
    - a file in that folder, whatever its name, already holds that id.

    Nothing is written. A folder that cannot be listed is reported as the
    reason (saving there would fail too).
    """
    noun = _KIND_NOUN.get(kind)
    if noun is None:
        raise ValueError(f"unknown user-entry kind {kind!r}; expected one of {sorted(_KIND_NOUN)}")
    try:
        safe_filename_for(model_id)
    except UserDataPathError as e:
        return str(e)

    folded = model_id.casefold()
    existing = sorted(existing_ids)
    if model_id in existing:
        return (
            f"ID {model_id!r} is already used by another {noun} "
            "(curated or user). Choose a different ID."
        )
    for other in existing:
        if other.casefold() == folded:
            return (
                f"ID {model_id!r} differs only in upper/lower case from the "
                f"existing {noun} ID {other!r}. Choose a different ID."
            )
    for other in existing:
        if _same_file_name(other, model_id):
            return (
                f"ID {model_id!r} is too close to the existing {noun} ID "
                f"{other!r}: once the characters a file name cannot hold are "
                f"replaced, both give {safe_filename_for(other)}.yaml "
                "(upper/lower case aside). Choose a different ID."
            )

    directory = _kind_dir(kind, root)
    try:
        if directory.exists() and not directory.is_dir():
            return (
                f"The user {noun} folder {directory} is a file, not a folder; "
                "nothing can be saved there until it is removed or renamed."
            )
        occupied = find_user_entry_file(kind, model_id, root)
        if occupied is not None:
            return (
                f"A user {noun} file named {occupied.name} already exists in "
                f"{directory}; saving ID {model_id!r} would replace it. "
                "Choose a different ID, or remove that file first (Data > "
                "Manage User Entries)."
            )
        for path, file_id in _ids_in_user_files(directory):
            if file_id.casefold() == folded or _same_file_name(file_id, model_id):
                return (
                    f"The user {noun} file {path.name} in {directory} already "
                    f"holds the ID {file_id!r}. Choose a different ID, or "
                    "remove that file first (Data > Manage User Entries)."
                )
    except OSError as e:
        return f"The user {noun} folder {directory} cannot be read ({e.strerror or e})."
    return None


def _atomic_write_yaml(path: Path, data: dict[str, Any]) -> None:
    """Write `data` as YAML to `path`, atomically.

    Uses a tempfile in the same directory + os.replace so the destination
    file either exists with the new content or is unchanged. UTF-8
    encoded; lines wrapped at 100 chars; sorts keys False (insertion
    order preserved for human-readable output).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_str = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent),
    )
    tmp_path = Path(tmp_str)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True, width=100)
        os.replace(tmp_path, path)
    except Exception:
        with contextlib.suppress(OSError):
            tmp_path.unlink(missing_ok=True)
        raise


def _file_holds(path: Path, payload: dict[str, Any]) -> bool:
    """True when `path` is a YAML file whose content equals `payload`."""
    try:
        with path.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f) == payload
    except (OSError, ValueError, yaml.YAMLError):
        return False


def _save_user_entry(
    kind: str, model: Gun | Armor, root: Path | None, overwrite: bool,
) -> Path:
    noun = _KIND_NOUN[kind]
    # exclude_unset: only what the entry's author stated is written. A field
    # that was left out stays out of the file instead of being frozen at the
    # model's default value (`cap_type: none`, `windscreen: false`, ...).
    payload = model.model_dump(
        by_alias=True, exclude_none=True, exclude_unset=True, mode="json",
    )
    out_path = user_entry_path(kind, model.id, root)
    occupied = find_user_entry_file(kind, model.id, root)
    if occupied is not None:
        if _file_holds(occupied, payload):
            return occupied  # this very entry is already saved: nothing to do
        if not overwrite:
            raise UserEntryExistsError(
                f"A user {noun} file named {occupied.name} already exists in "
                f"{occupied.parent}; saving {model.id!r} would replace it. "
                "Nothing was written."
            )
        out_path = occupied
    _atomic_write_yaml(out_path, payload)
    return out_path


def save_user_gun(gun: Gun, root: Path | None = None, *, overwrite: bool = False) -> Path:
    """Persist a user-defined gun to <root>/guns/<safe-id>.yaml; return the path.

    Never replaces an existing file unless `overwrite=True`: if a file for
    this id is already there (names compared without regard to case)
    `UserEntryExistsError` is raised and nothing is written. Saving an entry
    that is already stored with exactly the same content is not a
    replacement: the existing path is returned and the file is left alone, so
    a save may safely be repeated.

    Only the fields that were given when the gun was built are written
    (`exclude_unset`); optional fields left unset do not appear in the file.

    Raises `UserDataPathError` for an id that cannot name a file and
    `OSError` if the folder or file cannot be written.
    """
    return _save_user_entry("guns", gun, root, overwrite)


def save_user_armor(armor: Armor, root: Path | None = None, *, overwrite: bool = False) -> Path:
    """Persist a user-defined armor to <root>/armors/<safe-id>.yaml; return the path.

    Same rules as `save_user_gun`.
    """
    return _save_user_entry("armors", armor, root, overwrite)


def list_user_guns(root: Path | None = None) -> list[Path]:
    """Return paths of all user-saved gun YAMLs, sorted by name."""
    target_root = root if root is not None else user_data_root()
    guns_dir = target_root / "guns"
    if not guns_dir.exists():
        return []
    return sorted(p for p in guns_dir.glob("*.yaml") if p.is_file())


def list_user_armors(root: Path | None = None) -> list[Path]:
    """Return paths of all user-saved armor YAMLs, sorted by name."""
    target_root = root if root is not None else user_data_root()
    armors_dir = target_root / "armors"
    if not armors_dir.exists():
        return []
    return sorted(p for p in armors_dir.glob("*.yaml") if p.is_file())


def delete_user_gun(gun_id: str, root: Path | None = None) -> bool:
    """Delete a user-saved gun file. Returns True if a file was removed."""
    target_root = root if root is not None else user_data_root()
    stem = safe_filename_for(gun_id)
    path = target_root / "guns" / f"{stem}.yaml"
    if path.exists():
        path.unlink()
        return True
    return False


def delete_user_armor(armor_id: str, root: Path | None = None) -> bool:
    """Delete a user-saved armor file. Returns True if a file was removed."""
    target_root = root if root is not None else user_data_root()
    stem = safe_filename_for(armor_id)
    path = target_root / "armors" / f"{stem}.yaml"
    if path.exists():
        path.unlink()
        return True
    return False
