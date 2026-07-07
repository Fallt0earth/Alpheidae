"""Filesystem -> validated pydantic objects.

Aggregates *all* validation errors into a single `DataValidationError` so the user
sees every issue in one shot rather than fixing them one at a time. Cross-references
(gun.range_table_ids, armor pqf_neighbors) are checked after individual records load.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from alpheidae.data.models import (
    Armor,
    Gun,
    RangeTable,
    RangeTableRow,
    Shell,
)
from alpheidae.data.packaging import data_root, user_data_root


@dataclass(frozen=True)
class LoadIssue:
    file: Path
    message: str


class DataValidationError(Exception):
    def __init__(self, issues: list[LoadIssue]):
        self.issues = issues
        body = "\n".join(f"  {i.file}: {i.message}" for i in issues)
        super().__init__(
            f"{len(issues)} data validation issue(s):\n{body}"
        )


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        loaded = yaml.safe_load(f)
    if not isinstance(loaded, dict):
        raise ValueError(f"{path}: top-level YAML must be a mapping")
    return loaded


def _validation_messages(err: ValidationError) -> list[str]:
    return [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in err.errors()]


def load_armors(armor_dir: Path, issues: list[LoadIssue]) -> dict[str, Armor]:
    out: dict[str, Armor] = {}
    for path in sorted(armor_dir.glob("*.yaml")):
        try:
            raw = _read_yaml(path)
            armor = Armor.model_validate(raw)
        except (ValidationError, ValueError, yaml.YAMLError) as e:
            if isinstance(e, ValidationError):
                for m in _validation_messages(e):
                    issues.append(LoadIssue(path, m))
            else:
                issues.append(LoadIssue(path, str(e)))
            continue
        if armor.id in out:
            issues.append(
                LoadIssue(path, f"duplicate armor id {armor.id!r} (also in {out[armor.id]!r})")
            )
            continue
        out[armor.id] = armor
    return out


def _load_shells(shell_dicts: list[dict[str, Any]], path: Path, issues: list[LoadIssue]) -> list[Shell]:
    shells: list[Shell] = []
    for s in shell_dicts:
        try:
            shells.append(Shell.model_validate(s))
        except ValidationError as e:
            for m in _validation_messages(e):
                issues.append(LoadIssue(path, f"shell: {m}"))
    return shells


def load_guns(gun_dir: Path, issues: list[LoadIssue]) -> dict[str, Gun]:
    out: dict[str, Gun] = {}
    for path in sorted(gun_dir.glob("*.yaml")):
        try:
            raw = _read_yaml(path)
        except (ValueError, yaml.YAMLError) as e:
            issues.append(LoadIssue(path, str(e)))
            continue

        # Shells may be a top-level list under `shells:`; validate each independently
        # for better error messages, then validate the gun as a whole.
        shells_raw = raw.get("shells", [])
        if not isinstance(shells_raw, list):
            issues.append(LoadIssue(path, "`shells:` must be a list"))
            continue
        shells = _load_shells(shells_raw, path, issues)
        try:
            gun = Gun.model_validate({**raw, "shells": [s.model_dump(by_alias=True) for s in shells]})
        except ValidationError as e:
            for m in _validation_messages(e):
                issues.append(LoadIssue(path, m))
            continue
        if gun.id in out:
            issues.append(LoadIssue(path, f"duplicate gun id {gun.id!r}"))
            continue
        out[gun.id] = gun
    return out


def _load_range_table_csv(csv_path: Path) -> list[RangeTableRow]:
    rows: list[RangeTableRow] = []
    # utf-8-sig: Excel-saved CSVs carry a BOM that would otherwise stick to
    # the first header name ("﻿range_yd") and fail every lookup.
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for raw_row in reader:
            # A short row makes DictReader fill missing keys with None —
            # normalize to "" so the error surfaces as a LoadIssue (via the
            # KeyError/ValueError below) instead of an AttributeError that
            # would escape load_all() and abort startup.
            cleaned = {
                k.strip(): (v.strip() if v is not None else "")
                for k, v in raw_row.items()
                if k
            }
            try:
                row = RangeTableRow(
                    range_yd=float(cleaned["range_yd"]),
                    elev_deg=float(cleaned["elev_deg"]) if cleaned.get("elev_deg") else None,
                    aof_deg=float(cleaned["aof_deg"]),
                    tof_s=float(cleaned["tof_s"]) if cleaned.get("tof_s") else None,
                    vstrike_fps=float(cleaned["vstrike_fps"]),
                    max_ord_ft=float(cleaned["max_ord_ft"]) if cleaned.get("max_ord_ft") else None,
                )
            except (KeyError, ValueError) as e:
                raise ValueError(f"row parsing error: {e}") from e
            rows.append(row)
    return rows


def load_range_tables(rt_dir: Path, issues: list[LoadIssue]) -> dict[str, RangeTable]:
    """Each range table is a sidecar pair: <stem>.csv (rows) + <stem>.yaml (metadata)."""
    out: dict[str, RangeTable] = {}
    for yaml_path in sorted(rt_dir.glob("*.yaml")):
        csv_path = yaml_path.with_suffix(".csv")
        if not csv_path.exists():
            issues.append(LoadIssue(yaml_path, f"missing companion CSV at {csv_path}"))
            continue
        try:
            meta = _read_yaml(yaml_path)
            rows = _load_range_table_csv(csv_path)
            rt = RangeTable.model_validate({**meta, "rows": [r.model_dump() for r in rows]})
        except (ValidationError, ValueError, yaml.YAMLError) as e:
            if isinstance(e, ValidationError):
                for m in _validation_messages(e):
                    issues.append(LoadIssue(yaml_path, m))
            else:
                issues.append(LoadIssue(yaml_path, str(e)))
            continue
        if rt.id in out:
            issues.append(LoadIssue(yaml_path, f"duplicate range_table id {rt.id!r}"))
            continue
        out[rt.id] = rt
    return out


def cross_check(
    armors: dict[str, Armor],
    guns: dict[str, Gun],
    range_tables: dict[str, RangeTable],
    issues: list[LoadIssue],
) -> None:
    """Cross-reference checks across the three registries."""
    for armor in armors.values():
        for block in (armor.pqf_facehard, armor.pqf_m79apclc):
            if block is None or block.is_sourced:
                continue
            if not block.pqf_neighbors:
                continue
            for nb in block.pqf_neighbors:
                if nb.id not in armors:
                    issues.append(
                        LoadIssue(
                            Path(f"<armor {armor.id}>"),
                            f"unknown pqf_neighbor armor id {nb.id!r}",
                        )
                    )

    for gun in guns.values():
        shell_ids = {s.id for s in gun.shells}
        for rt_id in gun.range_table_ids:
            if rt_id not in range_tables:
                issues.append(
                    LoadIssue(
                        Path(f"<gun {gun.id}>"),
                        f"unknown range_table id {rt_id!r}",
                    )
                )
                continue
            rt = range_tables[rt_id]
            if rt.gun_id != gun.id:
                issues.append(
                    LoadIssue(
                        Path(f"<gun {gun.id}>"),
                        f"range_table {rt_id!r} declares gun_id {rt.gun_id!r}",
                    )
                )
            if rt.shell_id not in shell_ids:
                issues.append(
                    LoadIssue(
                        Path(f"<gun {gun.id}>"),
                        f"range_table {rt_id!r} references unknown shell {rt.shell_id!r}",
                    )
                )


def load_all(
    root: Path | None = None,
    user_root: Path | None | bool = None,
) -> RegistryBundle:
    """Load curated data from `root`, optionally merge user data from `user_root`.

    - `root`: curated `data/` directory; defaults to project / frozen-bundle root.
    - `user_root`:
        * `None` (default) — use the platform user-data directory if it exists.
        * `False` — skip user-data loading entirely (used by parity tests).
        * `Path(...)` — use this exact path (used by integration tests).

    Curated data is loaded first. User data is then loaded into staging dicts
    and merged in: ID collisions favor curated and emit a non-fatal warning
    on `RegistryBundle.user_data_warnings`. Malformed user YAMLs likewise
    warn rather than abort startup so a corrupt user entry can never lock the
    historian out of the app.
    """
    root = root if root is not None else data_root()
    issues: list[LoadIssue] = []

    armor_dir = root / "armors"
    gun_dir = root / "guns"
    rt_dir = root / "range_tables"

    armors = load_armors(armor_dir, issues) if armor_dir.exists() else {}
    guns = load_guns(gun_dir, issues) if gun_dir.exists() else {}
    range_tables = load_range_tables(rt_dir, issues) if rt_dir.exists() else {}

    cross_check(armors, guns, range_tables, issues)

    if issues:
        # Curated-data validation issues are still fatal — these come from
        # the dev team's commit, not the historian's input.
        raise DataValidationError(issues)

    # ----- Merge user-data directory (Item 10) -----
    user_armor_ids: set[str] = set()
    user_gun_ids: set[str] = set()
    user_rt_ids: set[str] = set()
    user_warnings: list[str] = []

    if user_root is False:
        resolved_user_root: Path | None = None
    elif user_root is None:
        ur = user_data_root()
        resolved_user_root = ur if ur.exists() else None
    else:
        resolved_user_root = user_root

    if resolved_user_root is not None and resolved_user_root.exists():
        _merge_user_data(
            resolved_user_root,
            armors=armors, guns=guns, range_tables=range_tables,
            user_armor_ids=user_armor_ids, user_gun_ids=user_gun_ids,
            user_rt_ids=user_rt_ids, warnings=user_warnings,
        )

    return RegistryBundle(
        armors=armors, guns=guns, range_tables=range_tables,
        user_armor_ids=frozenset(user_armor_ids),
        user_gun_ids=frozenset(user_gun_ids),
        user_range_table_ids=frozenset(user_rt_ids),
        user_data_warnings=tuple(user_warnings),
    )


def _merge_user_data(
    user_root: Path,
    *,
    armors: dict[str, Armor],
    guns: dict[str, Gun],
    range_tables: dict[str, RangeTable],
    user_armor_ids: set[str],
    user_gun_ids: set[str],
    user_rt_ids: set[str],
    warnings: list[str],
) -> None:
    """Best-effort merge of user-data subdirectories into curated dicts.

    Each malformed user YAML and each ID collision becomes a single string
    appended to `warnings`. Successful entries are added to the registry
    dicts and tracked in the user_*_ids sets so the GUI can flag them.
    """
    armor_dir = user_root / "armors"
    if armor_dir.exists():
        local_issues: list[LoadIssue] = []
        loaded = load_armors(armor_dir, local_issues)
        for issue in local_issues:
            warnings.append(f"user armor {issue.file.name}: {issue.message}")
        for aid, armor in loaded.items():
            if aid in armors:
                warnings.append(
                    f"user armor {aid!r} collides with curated entry; curated wins"
                )
                continue
            armors[aid] = armor
            user_armor_ids.add(aid)

    gun_dir = user_root / "guns"
    if gun_dir.exists():
        local_issues = []
        loaded_g = load_guns(gun_dir, local_issues)
        for issue in local_issues:
            warnings.append(f"user gun {issue.file.name}: {issue.message}")
        for gid, gun in loaded_g.items():
            if gid in guns:
                warnings.append(
                    f"user gun {gid!r} collides with curated entry; curated wins"
                )
                continue
            guns[gid] = gun
            user_gun_ids.add(gid)

    rt_dir = user_root / "range_tables"
    if rt_dir.exists():
        local_issues = []
        loaded_rt = load_range_tables(rt_dir, local_issues)
        for issue in local_issues:
            warnings.append(f"user range_table {issue.file.name}: {issue.message}")
        for rt_id, rt in loaded_rt.items():
            if rt_id in range_tables:
                warnings.append(
                    f"user range_table {rt_id!r} collides with curated entry; curated wins"
                )
                continue
            range_tables[rt_id] = rt
            user_rt_ids.add(rt_id)


# Forward-import dance: registry imports loader for `load_all` re-export, but Registry
# (the dataclass) lives in registry.py. We expose RegistryBundle here as a local name.
from alpheidae.data.registry import RegistryBundle  # noqa: E402  (forward import on purpose)
