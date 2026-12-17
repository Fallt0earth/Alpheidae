"""RegistryBundle lookups: which range tables apply to a gun, shell and
muzzle velocity, and in which order.

The registries are built from model objects here, not loaded from disk, so
the tests state exactly the situation they are about.
"""

from __future__ import annotations

import pytest

from alpheidae.data.models import Gun, RangeTable, RangeTableRow
from alpheidae.data.registry import MV_MATCH_TOLERANCE_FPS, RegistryBundle


def _gun(gun_id: str, *shell_ids: str, range_table_ids: tuple[str, ...] = ()) -> Gun:
    return Gun.model_validate({
        "id": gun_id, "nation": "ZZ", "name": gun_id,
        "caliber_mm": 355.6, "caliber_in": 14.0, "barrel_calibers": 45,
        "shells": [
            {"id": s, "type": "APCBC", "weight_lb": 1590.0, "weight_kg": 721.0}
            for s in shell_ids
        ],
        "range_table_ids": list(range_table_ids),
    })


def _table(table_id: str, gun_id: str, shell_id: str, mv_fps: float) -> RangeTable:
    return RangeTable(
        id=table_id, gun_id=gun_id, shell_id=shell_id, mv_fps=mv_fps,
        rows=[RangeTableRow(range_yd=10000, aof_deg=6.5, vstrike_fps=1900)],
    )


def _registry(guns: list[Gun], tables: list[RangeTable], **kwargs) -> RegistryBundle:
    return RegistryBundle(
        guns={g.id: g for g in guns},
        range_tables={t.id: t for t in tables},
        **kwargs,
    )


def _ids(tables: list[RangeTable]) -> list[str]:
    return [t.id for t in tables]


# ----- selection by muzzle velocity ------------------------------------------


@pytest.fixture
def kgv() -> RegistryBundle:
    """The case that prompted the filter: a 14-inch gun whose only range table
    is for the average-gun muzzle velocity 2400 ft/s, while the shell's
    new-gun muzzle velocity is 2475 ft/s."""
    gun = _gun("BR14", "APC", range_table_ids=("br14__mv2400",))
    return _registry([gun], [_table("br14__mv2400", "BR14", "APC", 2400.0)])


def test_table_for_another_muzzle_velocity_is_not_returned(kgv) -> None:
    assert kgv.range_tables_for("BR14", "APC", mv_fps=2475.0) == []
    assert _ids(kgv.range_tables_for("BR14", "APC", mv_fps=2400.0)) == ["br14__mv2400"]


def test_other_mv_helper_names_the_tables_left_out_with_their_mv(kgv) -> None:
    [left_out] = kgv.range_tables_for_other_mv("BR14", "APC", 2475.0)
    assert (left_out.id, left_out.mv_fps) == ("br14__mv2400", 2400.0)
    # what a view can say with it
    assert (
        f"range table {left_out.id} is for MV {left_out.mv_fps:.0f} ft/s - not used"
        == "range table br14__mv2400 is for MV 2400 ft/s - not used"
    )
    assert kgv.range_tables_for_other_mv("BR14", "APC", 2400.0) == []


def test_matching_and_other_mv_tables_partition_the_tables_of_the_shell() -> None:
    gun = _gun("G", "S", range_table_ids=("t2500", "t2425"))
    reg = _registry([gun], [
        _table("t2425", "G", "S", 2425.0),
        _table("t2500", "G", "S", 2500.0),
        _table("t2500_user", "G", "S", 2500.0),
    ])
    for mv in (2500.0, 2425.0, 2300.0):
        matching = _ids(reg.range_tables_for("G", "S", mv))
        other = _ids(reg.range_tables_for_other_mv("G", "S", mv))
        assert sorted(matching + other) == ["t2425", "t2500", "t2500_user"]
        assert not set(matching) & set(other)
    assert _ids(reg.range_tables_for("G", "S", 2500.0)) == ["t2500", "t2500_user"]
    assert _ids(reg.range_tables_for("G", "S", 2300.0)) == []


def test_mv_tolerance_is_half_a_foot_per_second() -> None:
    assert MV_MATCH_TOLERANCE_FPS == 0.5
    reg = _registry([_gun("G", "S")], [_table("t", "G", "S", 2458.0)])
    for mv, expected in (
        (2458.0, ["t"]), (2458.5, ["t"]), (2457.5, ["t"]), (2458.4, ["t"]),
        (2458.51, []), (2457.49, []), (2459.0, []), (2400.0, []),
    ):
        assert _ids(reg.range_tables_for("G", "S", mv)) == expected, mv
        assert _ids(reg.range_tables_for_other_mv("G", "S", mv)) == (
            [] if expected else ["t"]
        ), mv


def test_no_mv_given_means_no_mv_filter() -> None:
    """mv_fps=None lists a gun's tables whatever they are for; it is not a
    lookup for a shot."""
    reg = _registry([_gun("G", "S")], [
        _table("a", "G", "S", 2400.0), _table("b", "G", "S", 2500.0),
    ])
    assert _ids(reg.range_tables_for("G", "S")) == ["a", "b"]
    assert _ids(reg.range_tables_for("G", "S", None)) == ["a", "b"]


# ----- selection by gun and shell --------------------------------------------


def test_tables_are_selected_by_their_own_gun_and_shell_ids() -> None:
    reg = _registry(
        [_gun("G", "S1", "S2"), _gun("H", "S1")],
        [
            _table("g_s1", "G", "S1", 2500.0),
            _table("g_s2", "G", "S2", 2500.0),
            _table("h_s1", "H", "S1", 2500.0),
        ],
    )
    assert _ids(reg.range_tables_for("G", "S1")) == ["g_s1"]
    assert _ids(reg.range_tables_for("G", "S2")) == ["g_s2"]
    assert _ids(reg.range_tables_for("G")) == ["g_s1", "g_s2"]       # every shell
    assert _ids(reg.range_tables_for("H", "S1")) == ["h_s1"]
    assert reg.range_tables_for("G", "S3") == []
    assert reg.range_tables_for("NO_SUCH_GUN", "S1") == []
    assert reg.range_tables_for_other_mv("NO_SUCH_GUN", "S1", 2500.0) == []


def test_a_table_for_an_unknown_gun_is_still_found_by_its_gun_id() -> None:
    """The lookup goes by the table's own fields; it does not need the gun
    record (the loader warns about such a table separately)."""
    reg = _registry([], [_table("t", "GHOST", "S", 2500.0)])
    assert _ids(reg.range_tables_for("GHOST", "S", 2500.0)) == ["t"]


# ----- order: the gun's range_table_ids first --------------------------------


def test_tables_listed_by_the_gun_come_first_in_the_listed_order() -> None:
    """An unlisted table whose id sorts first must not be tried before the
    tables the gun record names."""
    gun = _gun("G", "S", range_table_ids=("zz_primary", "mm_second"))
    reg = _registry([gun], [
        _table("aa_unlisted", "G", "S", 2500.0),
        _table("mm_second", "G", "S", 2500.0),
        _table("zz_primary", "G", "S", 2500.0),
    ])
    assert _ids(reg.range_tables_for("G", "S")) == ["zz_primary", "mm_second", "aa_unlisted"]
    assert _ids(reg.range_tables_for("G", "S", 2500.0)) == ["zz_primary", "mm_second", "aa_unlisted"]


def test_unlisted_tables_follow_in_registry_order() -> None:
    reg = _registry([_gun("G", "S", range_table_ids=("listed",))], [
        _table("curated_b", "G", "S", 2500.0),
        _table("curated_a", "G", "S", 2500.0),
        _table("listed", "G", "S", 2500.0),
        _table("user_x", "G", "S", 2500.0),
    ])
    # registry (dict) order of the unlisted ones is kept: the loader puts
    # curated tables before user tables, each sorted by file name
    assert _ids(reg.range_tables_for("G", "S")) == ["listed", "curated_b", "curated_a", "user_x"]


def test_listing_does_not_attach_another_guns_table() -> None:
    """A gun that lists a table belonging to another gun does not get it."""
    reg = _registry(
        [_gun("G", "S", range_table_ids=("h_table", "missing")), _gun("H", "S")],
        [_table("h_table", "H", "S", 2500.0)],
    )
    assert reg.range_tables_for("G", "S") == []
    assert _ids(reg.range_tables_for("H", "S")) == ["h_table"]


def test_a_table_listed_twice_is_returned_once() -> None:
    reg = _registry(
        [_gun("G", "S", range_table_ids=("t", "t"))], [_table("t", "G", "S", 2500.0)],
    )
    assert _ids(reg.range_tables_for("G", "S")) == ["t"]


# ----- the rest of the bundle ---------------------------------------------------


def test_shell_lookup_and_user_flags() -> None:
    reg = _registry(
        [_gun("G", "S1", "S2")], [_table("t", "G", "S1", 2500.0)],
        user_gun_ids=frozenset({"G"}), user_range_table_ids=frozenset({"t"}),
        user_data_warnings=("w",), curated_data_warnings=("c",),
    )
    assert reg.shell("G", "S2").id == "S2"
    with pytest.raises(KeyError, match="shell 'S9' not in gun 'G'"):
        reg.shell("G", "S9")
    assert reg.is_user_gun("G") and not reg.is_user_gun("H")
    assert reg.is_user_range_table("t") and not reg.is_user_armor("a")
    assert reg.user_data_warnings == ("w",)
    assert reg.curated_data_warnings == ("c",)
    assert RegistryBundle().curated_data_warnings == ()


def test_data_warnings_for_matches_whole_ids_only() -> None:
    reg = RegistryBundle(
        curated_data_warnings=("about table t1", "about table t10"),
        user_data_warnings=("about gun G and table t1", "about nothing in particular"),
        warning_record_ids=(
            ("about table t1", ("t1",)),
            ("about table t10", ("t10",)),
            ("about gun G and table t1", ("G", "t1")),
        ),
    )
    assert reg.data_warnings_for("t1") == ["about table t1", "about gun G and table t1"]
    assert reg.data_warnings_for("t10") == ["about table t10"]
    assert reg.data_warnings_for("G", "t10") == ["about table t10", "about gun G and table t1"]
    assert reg.data_warnings_for("t") == []
    assert reg.data_warnings_for() == []
    assert RegistryBundle().data_warnings_for("anything") == []
