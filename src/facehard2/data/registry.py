"""In-memory registry of all loaded data. Constructed once at app startup."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from facehard2.data.models import Armor, Gun, RangeTable, Shell


@dataclass(frozen=True, slots=True)
class RegistryBundle:
    armors: dict[str, Armor] = field(default_factory=dict)
    guns: dict[str, Gun] = field(default_factory=dict)
    range_tables: dict[str, RangeTable] = field(default_factory=dict)
    # IDs that came from the user-data directory (Item 10). Empty when no
    # user data dir exists. Used by the GUI to flag user entries with a
    # `(user)` suffix in dropdowns and to gate edit/delete actions.
    user_armor_ids: frozenset[str] = field(default_factory=frozenset)
    user_gun_ids: frozenset[str] = field(default_factory=frozenset)
    user_range_table_ids: frozenset[str] = field(default_factory=frozenset)
    # Non-fatal issues encountered while loading user data (id collisions,
    # malformed user YAMLs). Kept on the bundle so the GUI can surface them
    # in a status bar / dialog rather than failing app startup.
    user_data_warnings: tuple[str, ...] = field(default_factory=tuple)

    def shell(self, gun_id: str, shell_id: str) -> Shell:
        gun = self.guns[gun_id]
        for s in gun.shells:
            if s.id == shell_id:
                return s
        raise KeyError(f"shell {shell_id!r} not in gun {gun_id!r}")

    def range_tables_for(self, gun_id: str, shell_id: str | None = None) -> Iterable[RangeTable]:
        for rt in self.range_tables.values():
            if rt.gun_id != gun_id:
                continue
            if shell_id is not None and rt.shell_id != shell_id:
                continue
            yield rt

    def is_user_gun(self, gun_id: str) -> bool:
        return gun_id in self.user_gun_ids

    def is_user_armor(self, armor_id: str) -> bool:
        return armor_id in self.user_armor_ids

    def is_user_range_table(self, rt_id: str) -> bool:
        return rt_id in self.user_range_table_ids
