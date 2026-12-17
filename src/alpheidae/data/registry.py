"""In-memory registry of all loaded data. Constructed once at app startup."""

from __future__ import annotations

from dataclasses import dataclass, field

from alpheidae.data.models import Armor, Gun, RangeTable, Shell

#: Two muzzle velocities are "the same" for range-table selection when they
#: differ by no more than this: half a foot/second, i.e. they agree as whole
#: numbers of ft/s, which is how range tables and shell records state them.
MV_MATCH_TOLERANCE_FPS = 0.5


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
    # malformed or unreadable user files, broken references between user
    # entries). Kept on the bundle so the GUI can surface them in a status
    # bar / dialog rather than failing app startup.
    user_data_warnings: tuple[str, ...] = field(default_factory=tuple)
    # Non-fatal findings about the CURATED data shipped with the program
    # (for example a range-table row whose angle of fall is below its angle
    # of elevation, or a range table that matches no gun and shell). Errors
    # in curated data still abort the load; these do not.
    curated_data_warnings: tuple[str, ...] = field(default_factory=tuple)
    # For each warning above that is about identifiable records: its text and
    # the ids of those records (armor, gun or range-table ids), curated
    # warnings first. A warning about a file that could not be read at all
    # names no record and is not listed. Read through `data_warnings_for`.
    warning_record_ids: tuple[tuple[str, tuple[str, ...]], ...] = field(default_factory=tuple)

    def shell(self, gun_id: str, shell_id: str) -> Shell:
        gun = self.guns[gun_id]
        for s in gun.shells:
            if s.id == shell_id:
                return s
        raise KeyError(f"shell {shell_id!r} not in gun {gun_id!r}")

    def data_warnings_for(self, *record_ids: str) -> list[str]:
        """The load warnings (curated and user) that are about any of these records.

        `record_ids` are armor, gun or range-table ids; the match is on the
        whole id, not on text. For a view that wants to say, next to a
        result, that the range table (or armor, or gun) it drew on carries a
        warning — for example a row whose angle of fall is below its angle of
        elevation.
        """
        wanted = set(record_ids)
        return [text for text, ids in self.warning_record_ids if wanted.intersection(ids)]

    def range_tables_for(
        self,
        gun_id: str,
        shell_id: str | None = None,
        mv_fps: float | None = None,
    ) -> list[RangeTable]:
        """The range tables for a gun, in the order they should be tried.

        A table belongs to a gun (and shell) through its own `gun_id` and
        `shell_id` fields. `shell_id=None` returns the tables of every shell
        of the gun.

        `mv_fps` selects by muzzle velocity. A range table is computed for
        one muzzle velocity, and its striking velocities and angles of fall
        are wrong for any other, so a caller that knows the muzzle velocity
        of the shot MUST pass it: only tables within
        `MV_MATCH_TOLERANCE_FPS` of it are returned. `mv_fps=None` applies no
        muzzle-velocity filter and is for listing a gun's tables, not for
        looking up a shot. `range_tables_for_other_mv` returns the tables the
        filter left out.

        Order: the tables named in the gun's `range_table_ids` come first, in
        the order listed there (the gun record's own statement of its
        tables); tables that name the gun but are not listed follow, in
        registry order (curated before user, each by file name). Unlisted
        tables are kept because that is the only way a user-added table can
        attach to a curated gun, whose file the user cannot edit.
        """
        gun = self.guns.get(gun_id)
        listed = list(gun.range_table_ids) if gun is not None else []
        ordered_ids = [rt_id for rt_id in listed if rt_id in self.range_tables]
        ordered_ids += [rt_id for rt_id in self.range_tables if rt_id not in listed]

        out: list[RangeTable] = []
        for rt_id in dict.fromkeys(ordered_ids):  # a doubly-listed id counts once
            rt = self.range_tables[rt_id]
            if rt.gun_id != gun_id:
                continue
            if shell_id is not None and rt.shell_id != shell_id:
                continue
            if mv_fps is not None and not _mv_matches(rt.mv_fps, mv_fps):
                continue
            out.append(rt)
        return out

    def range_tables_for_other_mv(
        self, gun_id: str, shell_id: str, mv_fps: float,
    ) -> list[RangeTable]:
        """The tables for this gun and shell that are for ANOTHER muzzle velocity.

        The complement of `range_tables_for(gun_id, shell_id, mv_fps)`: each
        returned table exists for the gun and shell but must not be used for
        a shot at `mv_fps`. Its own muzzle velocity is `table.mv_fps`, so a
        view can say "range table X is for MV 2400 ft/s - not used".
        """
        return [
            rt for rt in self.range_tables_for(gun_id, shell_id)
            if not _mv_matches(rt.mv_fps, mv_fps)
        ]

    def is_user_gun(self, gun_id: str) -> bool:
        return gun_id in self.user_gun_ids

    def is_user_armor(self, armor_id: str) -> bool:
        return armor_id in self.user_armor_ids

    def is_user_range_table(self, rt_id: str) -> bool:
        return rt_id in self.user_range_table_ids


def _mv_matches(table_mv_fps: float, mv_fps: float) -> bool:
    return abs(table_mv_fps - mv_fps) <= MV_MATCH_TOLERANCE_FPS
