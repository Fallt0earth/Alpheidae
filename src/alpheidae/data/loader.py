"""Filesystem -> validated pydantic objects.

Curated data (the `data/` directory shipped with the program):

- Every problem in every file is collected and raised together as one
  `DataValidationError`, so all of them are seen in one shot rather than
  fixed one at a time. That includes a file that cannot be read.
- A curated data directory that is not there at all raises
  `DataRootMissingError` (a `DataValidationError`); it never yields an empty
  registry.
- Findings that do not make the data unusable are returned on
  `RegistryBundle.curated_data_warnings` instead of raised: a range table
  that matches no gun and shell, and a range-table row whose angle of fall is
  below its angle of elevation.

User data (the per-user directory written by the Add Gun / Add Armor
dialogs, or by hand):

- Nothing in it can stop the program from starting. A malformed or
  unreadable file, an id that collides with a curated one, a broken
  reference: each becomes one line on `RegistryBundle.user_data_warnings`.

Cross-references (gun.range_table_ids, armor pqf_neighbors, range-table
gun_id / shell_id) are checked after the individual records load: first over
the curated data alone, then over the merged curated + user registry for the
user entries.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import ValidationError

from alpheidae.data.models import (
    Armor,
    Gun,
    RangeTable,
    RangeTableRow,
    Shell,
)
from alpheidae.data.packaging import (
    DATA_DIR_ENV_VAR,
    data_root,
    describe_data_root_source,
    user_data_root,
)


@dataclass(frozen=True)
class LoadIssue:
    file: Path
    message: str


class DataValidationError(Exception):
    """The curated data could not be loaded. `str()` is the text to show."""

    def __init__(self, issues: list[LoadIssue], message: str | None = None):
        self.issues = issues
        if message is None:
            body = "\n".join(f"  {i.file}: {i.message}" for i in issues)
            message = f"{len(issues)} data validation issue(s):\n{body}"
        super().__init__(message)


class DataRootMissingError(DataValidationError):
    """The curated data directory, or its `armors` / `guns` folder, is absent.

    A subclass of `DataValidationError` so that one `except` clause covers
    every way the curated data can fail to load.
    """

    def __init__(self, root: Path, missing: list[Path], looked_because: str):
        self.root = root
        self.missing = missing
        missing_lines = "\n".join(f"    {p}" for p in missing)
        message = (
            "Alpheidae could not find its data files.\n"
            f"  Looked in: {root}\n"
            f"    ({looked_because})\n"
            f"  Not found, or not readable:\n{missing_lines}\n"
            "\n"
            "Alpheidae reads its armors, guns and range tables from a `data` "
            "folder. The folder is found automatically when the program runs "
            "from a source checkout (including an editable install, "
            "`pip install -e .`) or as the packaged Alpheidae.exe. A plain "
            "`pip install` without `-e` does not include the data. To point "
            f"the program at a data folder by hand, set the environment "
            f"variable {DATA_DIR_ENV_VAR} to its path."
        )
        super().__init__(
            [LoadIssue(p, "folder not found or not readable") for p in missing],
            message,
        )


# ----- Reading single files ------------------------------------------------------------

# Everything that can go wrong with ONE data file. OSError covers a file that
# exists but cannot be opened (no permission, locked by another program, or a
# folder that happens to be named `x.yaml`); ValueError covers a bad encoding
# (UnicodeDecodeError) and pydantic's ValidationError.
_FILE_ERRORS = (ValueError, yaml.YAMLError, OSError, csv.Error)


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        loaded = yaml.safe_load(f)
    if not isinstance(loaded, dict):
        raise ValueError(
            "the file must hold `key: value` lines (a YAML mapping); it is "
            "empty or holds something else"
        )
    return loaded


def _validation_messages(err: ValidationError) -> list[str]:
    out: list[str] = []
    for e in err.errors():
        loc = ".".join(str(p) for p in e["loc"])
        # pydantic prefixes a ValueError raised by one of our own validators.
        msg = e["msg"].removeprefix("Value error, ")
        out.append(f"{loc}: {msg}" if loc else msg)
    return out


def _error_messages(err: Exception) -> list[str]:
    """One or more plain lines for an exception from `_FILE_ERRORS`."""
    if isinstance(err, ValidationError):
        return _validation_messages(err)
    if isinstance(err, OSError):
        return [f"cannot be read ({err.strerror or err})"]
    return [str(err)]


def _yaml_files(directory: Path, issues: list[LoadIssue]) -> list[Path]:
    try:
        return sorted(directory.glob("*.yaml"))
    except OSError as e:
        issues.append(LoadIssue(directory, f"folder cannot be listed ({e.strerror or e})"))
        return []


# ----- Armors, guns, range tables -------------------------------------------------------


def load_armors(armor_dir: Path, issues: list[LoadIssue]) -> dict[str, Armor]:
    out: dict[str, Armor] = {}
    defined_in: dict[str, Path] = {}
    for path in _yaml_files(armor_dir, issues):
        try:
            armor = Armor.model_validate(_read_yaml(path))
        except _FILE_ERRORS as e:
            issues.extend(LoadIssue(path, m) for m in _error_messages(e))
            continue
        if armor.id in out:
            issues.append(LoadIssue(
                path,
                f"duplicate armor id {armor.id!r} "
                f"(also defined in {defined_in[armor.id].name})",
            ))
            continue
        out[armor.id] = armor
        defined_in[armor.id] = path
    return out


def _load_shells(shell_dicts: list[Any], path: Path, issues: list[LoadIssue]) -> list[Shell]:
    shells: list[Shell] = []
    for position, s in enumerate(shell_dicts, start=1):
        try:
            shells.append(Shell.model_validate(s))
        except ValidationError as e:
            shell_id = s.get("id") if isinstance(s, dict) else None
            label = f"shell {shell_id!r}" if shell_id else f"shell #{position}"
            for m in _validation_messages(e):
                issues.append(LoadIssue(path, f"{label}: {m}"))
    return shells


def load_guns(gun_dir: Path, issues: list[LoadIssue]) -> dict[str, Gun]:
    out: dict[str, Gun] = {}
    defined_in: dict[str, Path] = {}
    for path in _yaml_files(gun_dir, issues):
        try:
            raw = _read_yaml(path)
        except _FILE_ERRORS as e:
            issues.extend(LoadIssue(path, m) for m in _error_messages(e))
            continue

        # Shells may be a top-level list under `shells:`; validate each independently
        # for better error messages, then validate the gun as a whole.
        shells_raw = raw.get("shells", [])
        if not isinstance(shells_raw, list):
            issues.append(LoadIssue(path, "`shells:` must be a list"))
            continue
        shells = _load_shells(shells_raw, path, issues)
        if shells_raw and not shells:
            # Every shell was refused (each with its own message above). Say
            # that, instead of letting the Gun validator claim the file
            # "lists no shells".
            issues.append(LoadIssue(
                path, "none of the gun's shells is valid, so the gun is left out",
            ))
            continue
        try:
            gun = Gun.model_validate({**raw, "shells": [s.model_dump(by_alias=True) for s in shells]})
        except ValidationError as e:
            for m in _validation_messages(e):
                issues.append(LoadIssue(path, m))
            continue
        if gun.id in out:
            issues.append(LoadIssue(
                path,
                f"duplicate gun id {gun.id!r} "
                f"(also defined in {defined_in[gun.id].name})",
            ))
            continue
        out[gun.id] = gun
        defined_in[gun.id] = path
    return out


def _optional_float(cell: str | None) -> float | None:
    return float(cell) if cell else None


def _load_range_table_csv(csv_path: Path) -> list[RangeTableRow]:
    rows: list[RangeTableRow] = []
    # utf-8-sig: Excel-saved CSVs carry a BOM that would otherwise stick to
    # the first header name ("﻿range_yd") and fail every lookup.
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for raw_row in reader:
            where = f"{csv_path.name} line {reader.line_num}"
            # A short row makes DictReader fill missing keys with None —
            # normalize to "" so the error surfaces as a LoadIssue (via the
            # KeyError/ValueError below) instead of an AttributeError that
            # would escape load_all() and abort startup.
            cleaned = {
                k.strip(): (v.strip() if isinstance(v, str) else "")
                for k, v in raw_row.items()
                if k
            }
            try:
                row = RangeTableRow(
                    range_yd=float(cleaned["range_yd"]),
                    elev_deg=_optional_float(cleaned.get("elev_deg")),
                    aof_deg=float(cleaned["aof_deg"]),
                    tof_s=_optional_float(cleaned.get("tof_s")),
                    vstrike_fps=float(cleaned["vstrike_fps"]),
                    max_ord_ft=_optional_float(cleaned.get("max_ord_ft")),
                )
            except KeyError as e:
                raise ValueError(f"{where}: column {e.args[0]!r} is missing") from e
            except ValidationError as e:
                raise ValueError(
                    f"{where}: " + "; ".join(_validation_messages(e))
                ) from e
            except ValueError as e:
                raise ValueError(f"{where}: row parsing error: {e}") from e
            # Angle of fall is measured downward from the horizontal. A value
            # outside 0-90 means another convention (from the vertical, or a
            # signed angle) or a typing error, and every kernel downstream
            # would take it at face value.
            if not (math.isfinite(row.aof_deg) and 0.0 <= row.aof_deg <= 90.0):
                raise ValueError(
                    f"{where} (range {row.range_yd:g} yd): angle of fall "
                    f"{row.aof_deg:g} is outside 0-90 degrees (aof_deg is "
                    "measured downward from the horizontal)"
                )
            rows.append(row)
    return rows


def load_range_tables(rt_dir: Path, issues: list[LoadIssue]) -> dict[str, RangeTable]:
    """Each range table is a sidecar pair: <stem>.csv (rows) + <stem>.yaml (metadata)."""
    out: dict[str, RangeTable] = {}
    defined_in: dict[str, Path] = {}
    for yaml_path in _yaml_files(rt_dir, issues):
        csv_path = yaml_path.with_suffix(".csv")
        try:
            if not csv_path.exists():
                issues.append(LoadIssue(yaml_path, f"missing companion CSV at {csv_path}"))
                continue
            meta = _read_yaml(yaml_path)
            rows = _load_range_table_csv(csv_path)
            rt = RangeTable.model_validate({**meta, "rows": [r.model_dump() for r in rows]})
        except _FILE_ERRORS as e:
            issues.extend(LoadIssue(yaml_path, m) for m in _error_messages(e))
            continue
        if rt.id in out:
            issues.append(LoadIssue(
                yaml_path,
                f"duplicate range_table id {rt.id!r} "
                f"(also defined in {defined_in[rt.id].name})",
            ))
            continue
        out[rt.id] = rt
        defined_in[rt.id] = yaml_path
    return out


def range_table_row_warnings(rt: RangeTable) -> list[str]:
    """Findings about a table's rows that do not stop it from loading.

    Angle of fall below angle of elevation: air drag slows the projectile all
    the way, so it comes down more steeply than it went up — a row that says
    otherwise does not describe a trajectory and should be checked against
    its source. Reported, not refused: the row may be a faithful copy of a
    printed table, and the correction belongs to whoever holds the source.
    """
    out: list[str] = []
    for row in rt.rows:
        if row.elev_deg is None:
            continue
        if row.aof_deg < row.elev_deg:
            out.append(
                f"range table {rt.id!r}, row at {row.range_yd:g} yd: angle of "
                f"fall {row.aof_deg:g}° is below the angle of elevation "
                f"{row.elev_deg:g}°, which air drag does not allow; check the "
                "row against its source"
            )
    return out


# ----- Cross-references -----------------------------------------------------------------


@dataclass(frozen=True)
class _ReferenceProblem:
    owner_kind: str   # "armor" | "gun" | "range_table"
    owner_id: str     # the record the problem is reported against
    message: str
    # True: a reference that points nowhere (an error in curated data).
    # False: a range table nothing can reach (never used, otherwise harmless).
    broken: bool


def _reference_problems(
    armors: dict[str, Armor],
    guns: dict[str, Gun],
    range_tables: dict[str, RangeTable],
) -> list[_ReferenceProblem]:
    problems: list[_ReferenceProblem] = []

    for armor in armors.values():
        for block in (armor.pqf_facehard, armor.pqf_m79apclc):
            if block is None or block.is_sourced or not block.pqf_neighbors:
                continue
            for nb in block.pqf_neighbors:
                if nb.id not in armors:
                    problems.append(_ReferenceProblem(
                        "armor", armor.id,
                        f"unknown pqf_neighbor armor id {nb.id!r}", True,
                    ))

    for gun in guns.values():
        shell_ids = {s.id for s in gun.shells}
        for rt_id in gun.range_table_ids:
            rt = range_tables.get(rt_id)
            if rt is None:
                problems.append(_ReferenceProblem(
                    "gun", gun.id, f"unknown range_table id {rt_id!r}", True,
                ))
                continue
            if rt.gun_id != gun.id:
                problems.append(_ReferenceProblem(
                    "gun", gun.id,
                    f"range_table {rt_id!r} declares gun_id {rt.gun_id!r}", True,
                ))
            if rt.shell_id not in shell_ids:
                problems.append(_ReferenceProblem(
                    "gun", gun.id,
                    f"range_table {rt_id!r} references unknown shell {rt.shell_id!r}",
                    True,
                ))

    for rt in range_tables.values():
        gun = guns.get(rt.gun_id)
        if gun is None:
            problems.append(_ReferenceProblem(
                "range_table", rt.id,
                f"is for gun {rt.gun_id!r}, which is not in the registry; "
                "the table is never used",
                False,
            ))
        elif all(s.id != rt.shell_id for s in gun.shells):
            problems.append(_ReferenceProblem(
                "range_table", rt.id,
                f"is for shell {rt.shell_id!r}, which gun {rt.gun_id!r} does "
                "not have; the table is never used",
                False,
            ))

    return problems


def cross_check(
    armors: dict[str, Armor],
    guns: dict[str, Gun],
    range_tables: dict[str, RangeTable],
    issues: list[LoadIssue],
) -> None:
    """Append the broken cross-references across the three registries to `issues`."""
    for p in _reference_problems(armors, guns, range_tables):
        if p.broken:
            issues.append(LoadIssue(Path(f"<{p.owner_kind} {p.owner_id}>"), p.message))


# ----- Entry point ----------------------------------------------------------------------


def _is_dir(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


class _Warnings:
    """Collects warning texts together with the ids of the records each is about."""

    def __init__(self) -> None:
        self._items: list[tuple[str, tuple[str, ...]]] = []

    def add(self, message: str, *record_ids: str) -> None:
        self._items.append((message, record_ids))

    @property
    def messages(self) -> tuple[str, ...]:
        return tuple(message for message, _ in self._items)

    @property
    def attributed(self) -> tuple[tuple[str, tuple[str, ...]], ...]:
        """(message, record ids) for the warnings that name at least one record."""
        return tuple(item for item in self._items if item[1])


def load_all(
    root: Path | None = None,
    user_root: Path | Literal[False] | None = None,
) -> RegistryBundle:
    """Load curated data from `root`, optionally merge user data from `user_root`.

    - `root`: curated `data/` directory; defaults to `packaging.data_root()`.
      Raises `DataRootMissingError` if it, or its `armors` or `guns` folder,
      is not there.
    - `user_root`:
        * `None` (default) — use the platform user-data directory if it exists.
        * `False` — skip user-data loading entirely (used by parity tests).
        * `Path(...)` — use this exact path (used by integration tests).

    Curated data is loaded first; any problem in it raises
    `DataValidationError`. User data is then loaded into staging dicts and
    merged in: ID collisions favor curated and emit a non-fatal warning on
    `RegistryBundle.user_data_warnings`. Malformed or unreadable user files,
    and broken references between user entries, likewise warn rather than
    abort startup, so a corrupt user entry can never lock the historian out
    of the app.
    """
    if root is None:
        root = data_root()
        looked_because = describe_data_root_source()
    else:
        looked_because = "the folder given to load_all()"
    missing = [d for d in (root / "armors", root / "guns") if not _is_dir(d)]
    if missing:
        raise DataRootMissingError(root, missing, looked_because)

    issues: list[LoadIssue] = []
    armors = load_armors(root / "armors", issues)
    guns = load_guns(root / "guns", issues)
    rt_dir = root / "range_tables"
    range_tables = load_range_tables(rt_dir, issues) if _is_dir(rt_dir) else {}

    curated_warnings = _Warnings()
    for p in _reference_problems(armors, guns, range_tables):
        if p.broken:
            issues.append(LoadIssue(Path(f"<{p.owner_kind} {p.owner_id}>"), p.message))
        else:
            curated_warnings.add(f"range table {p.owner_id!r} {p.message}", p.owner_id)

    if issues:
        # Curated-data validation issues are still fatal — these come from
        # the dev team's commit, not the historian's input.
        raise DataValidationError(issues)

    for rt in range_tables.values():
        for warning in range_table_row_warnings(rt):
            curated_warnings.add(warning, rt.id)

    # ----- Merge user-data directory (Item 10) -----
    user_armor_ids: set[str] = set()
    user_gun_ids: set[str] = set()
    user_rt_ids: set[str] = set()
    user_warnings = _Warnings()

    if user_root is False:
        resolved_user_root: Path | None = None
    elif user_root is None:
        resolved_user_root = user_data_root()
    else:
        resolved_user_root = user_root

    if resolved_user_root is not None:
        _merge_user_data(
            resolved_user_root,
            armors=armors, guns=guns, range_tables=range_tables,
            user_armor_ids=user_armor_ids, user_gun_ids=user_gun_ids,
            user_rt_ids=user_rt_ids, warnings=user_warnings,
        )
        _check_user_references(
            armors=armors, guns=guns, range_tables=range_tables,
            user_armor_ids=user_armor_ids, user_gun_ids=user_gun_ids,
            user_rt_ids=user_rt_ids, warnings=user_warnings,
        )

    return RegistryBundle(
        armors=armors, guns=guns, range_tables=range_tables,
        user_armor_ids=frozenset(user_armor_ids),
        user_gun_ids=frozenset(user_gun_ids),
        user_range_table_ids=frozenset(user_rt_ids),
        user_data_warnings=user_warnings.messages,
        curated_data_warnings=curated_warnings.messages,
        warning_record_ids=curated_warnings.attributed + user_warnings.attributed,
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
    warnings: _Warnings,
) -> None:
    """Best-effort merge of user-data subdirectories into curated dicts.

    Each malformed or unreadable user file and each ID collision becomes a
    single warning. Successful entries are added to the registry dicts and
    tracked in the user_*_ids sets so the GUI can flag them. A missing
    user-data directory, or a missing subdirectory, is not a problem: it
    means there are no user entries of that kind.
    """
    try:
        if not user_root.exists():
            return
        if not user_root.is_dir():
            warnings.add(
                f"user data path {user_root} is a file, not a folder; no "
                "user entries were loaded"
            )
            return
    except OSError as e:
        warnings.add(
            f"user data folder {user_root} cannot be read ({e.strerror or e}); "
            "no user entries were loaded"
        )
        return

    def subdirectory(name: str, label: str) -> Path | None:
        sub = user_root / name
        try:
            if not sub.exists():
                return None
            if not sub.is_dir():
                warnings.add(
                    f"user {label} path {sub} is a file, not a folder; no "
                    f"user {label}s were loaded"
                )
                return None
        except OSError as e:
            warnings.add(
                f"user {label} folder {sub} cannot be read "
                f"({e.strerror or e}); no user {label}s were loaded"
            )
            return None
        return sub

    armor_dir = subdirectory("armors", "armor")
    if armor_dir is not None:
        local_issues: list[LoadIssue] = []
        loaded = load_armors(armor_dir, local_issues)
        for issue in local_issues:
            warnings.add(f"user armor {issue.file.name}: {issue.message}")
        for aid, armor in loaded.items():
            if aid in armors:
                warnings.add(
                    f"user armor {aid!r} collides with curated entry; curated wins", aid,
                )
                continue
            armors[aid] = armor
            user_armor_ids.add(aid)

    gun_dir = subdirectory("guns", "gun")
    if gun_dir is not None:
        local_issues = []
        loaded_g = load_guns(gun_dir, local_issues)
        for issue in local_issues:
            warnings.add(f"user gun {issue.file.name}: {issue.message}")
        for gid, gun in loaded_g.items():
            if gid in guns:
                warnings.add(
                    f"user gun {gid!r} collides with curated entry; curated wins", gid,
                )
                continue
            guns[gid] = gun
            user_gun_ids.add(gid)

    rt_dir = subdirectory("range_tables", "range_table")
    if rt_dir is not None:
        local_issues = []
        loaded_rt = load_range_tables(rt_dir, local_issues)
        for issue in local_issues:
            warnings.add(f"user range_table {issue.file.name}: {issue.message}")
        for rt_id, rt in loaded_rt.items():
            if rt_id in range_tables:
                warnings.add(
                    f"user range_table {rt_id!r} collides with curated entry; curated wins",
                    rt_id,
                )
                continue
            range_tables[rt_id] = rt
            user_rt_ids.add(rt_id)


def _check_user_references(
    *,
    armors: dict[str, Armor],
    guns: dict[str, Gun],
    range_tables: dict[str, RangeTable],
    user_armor_ids: set[str],
    user_gun_ids: set[str],
    user_rt_ids: set[str],
    warnings: _Warnings,
) -> None:
    """Cross-check the merged registry and report what concerns user entries.

    The curated data was checked on its own before the merge, so every
    problem found here is owned by a user entry. The entry stays in the
    registry (an armor whose neighbor is unknown still loads; the kernels
    then report that no bound could be computed) — the warning says why it
    will not behave as its author expects.
    """
    user_ids = {
        "armor": user_armor_ids,
        "gun": user_gun_ids,
        "range_table": user_rt_ids,
    }
    for p in _reference_problems(armors, guns, range_tables):
        if p.owner_id not in user_ids[p.owner_kind]:
            continue
        if p.owner_kind == "range_table":
            warnings.add(f"user range_table {p.owner_id!r} {p.message}", p.owner_id)
        else:
            warnings.add(f"user {p.owner_kind} {p.owner_id!r}: {p.message}", p.owner_id)
    for rt_id in sorted(user_rt_ids):
        for warning in range_table_row_warnings(range_tables[rt_id]):
            warnings.add(f"user {warning}", rt_id)


# Forward-import dance: registry imports loader for `load_all` re-export, but Registry
# (the dataclass) lives in registry.py. We expose RegistryBundle here as a local name.
from alpheidae.data.registry import RegistryBundle  # noqa: E402  (forward import on purpose)
