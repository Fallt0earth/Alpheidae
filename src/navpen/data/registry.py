"""In-memory registry of all loaded data. Constructed once at app startup."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from navpen.data.models import Armor, Gun, RangeTable, Shell


@dataclass(frozen=True, slots=True)
class RegistryBundle:
    armors: dict[str, Armor] = field(default_factory=dict)
    guns: dict[str, Gun] = field(default_factory=dict)
    range_tables: dict[str, RangeTable] = field(default_factory=dict)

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
