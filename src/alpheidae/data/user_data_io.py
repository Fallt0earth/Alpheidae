"""Persistence layer for user-defined guns and armors (v1.5 Item 10c).

Writes validated `Gun` and `Armor` instances out as YAML into the
per-user data directory. Path-safety: the YAML filename is derived from
the model's `id` field after sanitization (alnum, underscore, hyphen,
dot only). Atomic writes via tempfile + os.replace so a crash mid-write
cannot leave a corrupt YAML.

The simulator's loader picks these files up on next `load_all()` call.
The GUI calls `reload_registry()` after save to refresh dropdowns
without an app restart.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import yaml

from alpheidae.data.models import Armor, Gun
from alpheidae.data.packaging import user_data_root


# Allow alnum + underscore + dot + hyphen. Anything else (slashes, dotdot,
# null bytes, spaces) becomes a single underscore. This rejects
# path-traversal attempts; the loader's failure mode is "user file
# warning, app keeps running" so even a sanitized name that happens to
# collide cannot break startup.
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


class UserDataPathError(ValueError):
    """Raised when an id sanitizes to an empty or unsafe filename."""


def safe_filename_for(model_id: str) -> str:
    """Return a safe filename stem for the given model id.

    Raises `UserDataPathError` if the id sanitizes to empty (e.g. "/" or
    "..") or starts with a dot (which would create a hidden file).
    """
    if not model_id:
        raise UserDataPathError("empty id")
    sanitized = _SAFE_FILENAME_RE.sub("_", model_id)
    if not sanitized.strip("._-"):
        raise UserDataPathError(f"id {model_id!r} sanitizes to unsafe filename")
    if sanitized.startswith("."):
        raise UserDataPathError(f"id {model_id!r} would create a hidden file")
    # Windows reserved device names: match case-insensitively against the
    # stem before the first dot (e.g. "con", "Com1.backup" both target
    # device names when a suffix is appended).
    stem = sanitized.split(".", 1)[0].upper()
    reserved = {"CON", "PRN", "AUX", "NUL"} | {
        f"{base}{n}" for base in ("COM", "LPT") for n in range(1, 10)
    }
    if stem in reserved:
        raise UserDataPathError(f"id {model_id!r} is a Windows reserved name")
    return sanitized


def _atomic_write_yaml(path: Path, data: dict) -> None:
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
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def save_user_gun(gun: Gun, root: Path | None = None) -> Path:
    """Persist a user-defined gun to <root>/guns/<safe-id>.yaml.

    Returns the path written. Idempotent: re-saving with the same id
    overwrites the file (atomically).
    """
    target_root = root if root is not None else user_data_root()
    stem = safe_filename_for(gun.id)
    out_path = target_root / "guns" / f"{stem}.yaml"
    payload = gun.model_dump(by_alias=True, exclude_none=True, mode="json")
    _atomic_write_yaml(out_path, payload)
    return out_path


def save_user_armor(armor: Armor, root: Path | None = None) -> Path:
    """Persist a user-defined armor to <root>/armors/<safe-id>.yaml."""
    target_root = root if root is not None else user_data_root()
    stem = safe_filename_for(armor.id)
    out_path = target_root / "armors" / f"{stem}.yaml"
    payload = armor.model_dump(by_alias=True, exclude_none=True, mode="json")
    _atomic_write_yaml(out_path, payload)
    return out_path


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
