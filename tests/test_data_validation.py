"""Model-level validation: what a single armor, shell, gun or range-table
record must satisfy to load at all.

Checks across records and checks that are warnings live in the loader and
are tested in tests/test_data_loader.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from alpheidae.data import models
from alpheidae.data.loader import load_all
from alpheidae.data.models import Armor, Gun, RangeTable, RangeTableRow, Shell

DATA_ROOT = Path(__file__).resolve().parents[1] / "data"


def _armor(**overrides) -> dict:
    return {
        "id": "A", "nation": "ZZ", "name": "a", "type": "homogeneous",
        "years": [1900, 1945], "bhn": 250, "pct_elongation": 0.25,
        "pqf_m79apclc": {"is_sourced": True, "value": 1.0},
        **overrides,
    }


def _shell(**overrides) -> dict:
    return {"id": "S", "type": "AP", "weight_lb": 100.0, "weight_kg": 45.36, **overrides}


def _gun(shells: list[dict] | None = None, **overrides) -> dict:
    return {
        "id": "G", "nation": "ZZ", "name": "g",
        "caliber_mm": 152.4, "caliber_in": 6.0, "barrel_calibers": 50,
        "shells": [_shell()] if shells is None else shells,
        **overrides,
    }


def _message(excinfo) -> str:
    return "\n".join(e["msg"] for e in excinfo.value.errors())


# ----- FH80 selection limits ---------------------------------------------------


def test_fh80_limits_equal_the_ported_tables() -> None:
    """The data layer keeps the limits as plain numbers (it does not import
    the calc layer). They must stay equal to the tables ported from the BAS."""
    from alpheidae.calc.facehard import projectile_menu
    from alpheidae.calc.facehard.armor_info import ARMOR_TABLE, FH80ArmorIndex
    from alpheidae.calc.facehard.projectile_data import FH80Nation, get_projectile

    assert models.FH80_ARMOR_INDEX_MAX == len(FH80ArmorIndex) == len(ARMOR_TABLE) == 25
    assert [int(i) for i in FH80ArmorIndex] == list(range(1, 26))
    assert models.FH80_NATION_INDEX_MAX == len(FH80Nation) == 8
    assert dict(models.FH80_PROJECTILE_COUNTS) == dict(projectile_menu.PROJECTILE_COUNTS)
    assert dict(models.FH80_PROJECTILE_COUNTS) == {1: 20, 2: 17, 3: 18, 4: 9, 5: 12, 6: 10, 7: 8, 8: 8}
    for nation, count in models.FH80_PROJECTILE_COUNTS.items():
        get_projectile(nation, 1)
        get_projectile(nation, count)          # the last entry exists ...
        with pytest.raises(KeyError):
            get_projectile(nation, count + 1)  # ... and there is none after it


def test_fh80_limits_are_the_mx_values_of_the_bas() -> None:
    """Read the MX assignments straight from FH80MAIN.BAS (lines cited in models.py)."""
    lines = (
        Path(__file__).resolve().parents[1] / "Docs" / "facehard" / "FH80MAIN.BAS"
    ).read_text(encoding="latin-1").splitlines()

    def mx(line_no: int) -> int:
        text = lines[line_no - 1]
        assert text.startswith("MX = "), (line_no, text)
        return int(text.split("=")[1].split(":")[0])

    assert "ARMR = SEL" in lines[187 - 1] and mx(187) == models.FH80_ARMOR_INDEX_MAX
    assert "NATION = SEL" in lines[937 - 1] and mx(937) == models.FH80_NATION_INDEX_MAX
    per_nation = [mx(n) for n in (1834, 1843, 1852, 1861, 1870, 1879, 1888, 1897)]
    assert per_nation == [models.FH80_PROJECTILE_COUNTS[n] for n in range(1, 9)]


# ----- Armor -------------------------------------------------------------------


@pytest.mark.parametrize("value", [0.001, 0.10, 0.25, 1.0])
def test_pct_elongation_accepts_fractions(value) -> None:
    assert Armor.model_validate(_armor(pct_elongation=value)).pct_elongation == value


@pytest.mark.parametrize("value", [25, 18.0, 1.0001, 0, 0.0, -0.2, float("nan"), float("inf")])
def test_pct_elongation_refuses_anything_that_is_not_a_fraction(value) -> None:
    """25 (a percentage typed where a fraction belongs) would reach M79APCLC
    as PE = 2500."""
    with pytest.raises(ValidationError) as excinfo:
        Armor.model_validate(_armor(pct_elongation=value))
    assert "pct_elongation is a fraction above 0 and up to 1" in _message(excinfo)


@pytest.mark.parametrize("index", [1, 13, 25])
def test_fh80_armor_index_accepts_okuns_25_classes(index) -> None:
    assert Armor.model_validate(_armor(fh80_armor_index=index)).fh80_armor_index == index


@pytest.mark.parametrize("index", [0, 26, 99, -1])
def test_fh80_armor_index_outside_the_menu_is_refused(index) -> None:
    with pytest.raises(ValidationError) as excinfo:
        Armor.model_validate(_armor(fh80_armor_index=index))
    assert "fh80_armor_index must be 1-25" in _message(excinfo)
    assert "FH80MAIN.BAS:187" in _message(excinfo)


def test_fh80_armor_index_may_be_absent() -> None:
    assert Armor.model_validate(_armor()).fh80_armor_index is None
    assert Armor.model_validate(_armor(fh80_armor_index=None)).fh80_armor_index is None


# ----- Shell -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("nation", "last"),
    [(1, 20), (2, 17), (3, 18), (4, 9), (5, 12), (6, 10), (7, 8), (8, 8)],
)
def test_fh80_projectile_index_is_bounded_by_the_nations_menu(nation, last) -> None:
    for index in (1, last):
        shell = Shell.model_validate(_shell(fh80_nation_index=nation, fh80_projectile_index=index))
        assert (shell.fh80_nation_index, shell.fh80_projectile_index) == (nation, index)
    for index in (0, last + 1, 99):
        with pytest.raises(ValidationError) as excinfo:
            Shell.model_validate(_shell(fh80_nation_index=nation, fh80_projectile_index=index))
        message = _message(excinfo)
        assert f"fh80_projectile_index {index} is not in FACEHARD's projectile menu" in message
        assert f"nation {nation}" in message and f"1-{last}" in message


@pytest.mark.parametrize("nation", [0, 9, -1, 99])
def test_fh80_nation_index_outside_1_to_8_is_refused(nation) -> None:
    with pytest.raises(ValidationError) as excinfo:
        Shell.model_validate(_shell(fh80_nation_index=nation))
    assert "fh80_nation_index must be 1-8" in _message(excinfo)
    with pytest.raises(ValidationError):
        Shell.model_validate(_shell(fh80_nation_index=nation, fh80_projectile_index=1))


def test_fh80_projectile_index_needs_a_nation() -> None:
    with pytest.raises(ValidationError) as excinfo:
        Shell.model_validate(_shell(fh80_projectile_index=5))
    assert "without fh80_nation_index" in _message(excinfo)


def test_fh80_nation_without_a_projectile_class_is_allowed() -> None:
    """Shipped records use this for a shell whose nation is known but for
    which no class of Okun's menu is claimed."""
    shell = Shell.model_validate(_shell(fh80_nation_index=5))
    assert (shell.fh80_nation_index, shell.fh80_projectile_index) == (5, None)
    assert Shell.model_validate(_shell()).fh80_nation_index is None


@pytest.mark.parametrize("shell_id", ["", " ", "\t"])
def test_shell_id_must_not_be_blank(shell_id) -> None:
    with pytest.raises(ValidationError) as excinfo:
        Shell.model_validate(_shell(id=shell_id))
    assert "shell id must not be empty" in _message(excinfo)


# ----- Gun ---------------------------------------------------------------------


def test_gun_needs_at_least_one_shell() -> None:
    with pytest.raises(ValidationError) as excinfo:
        Gun.model_validate(_gun(shells=[]))
    assert "gun 'G' lists no shells" in _message(excinfo)


def test_gun_shell_ids_must_be_unique() -> None:
    """The GUI and RegistryBundle.shell() pick a shell by id: with two shells
    sharing one id the 1900-lb shell could not be selected at all."""
    with pytest.raises(ValidationError) as excinfo:
        Gun.model_validate(_gun(shells=[
            _shell(id="AP", weight_lb=2700.0),
            _shell(id="HC", weight_lb=1900.0),
            _shell(id="AP", weight_lb=1900.0),
            _shell(id="HC", weight_lb=1.0),
            _shell(id="AP", weight_lb=2.0),
        ]))
    message = _message(excinfo)
    assert "more than one shell with id 'AP', 'HC'" in message
    assert "unique within a gun" in message


def test_gun_with_distinct_shell_ids_is_fine() -> None:
    gun = Gun.model_validate(_gun(shells=[_shell(id="AP"), _shell(id="ap"), _shell(id="HC")]))
    assert [s.id for s in gun.shells] == ["AP", "ap", "HC"]


@pytest.mark.parametrize(
    ("model", "payload"),
    [
        (Gun, _gun(id=" ")),
        (Armor, _armor(id="")),
        (RangeTable, {"id": "", "gun_id": "g", "shell_id": "s", "mv_fps": 2500, "rows": []}),
    ],
)
def test_record_ids_must_not_be_blank(model, payload) -> None:
    with pytest.raises(ValidationError) as excinfo:
        model.model_validate(payload)
    assert "id must not be empty" in _message(excinfo)


# ----- RangeTable --------------------------------------------------------------


@pytest.mark.parametrize("mv", [0, -2500.0, float("nan")])
def test_range_table_muzzle_velocity_must_be_positive(mv) -> None:
    with pytest.raises(ValidationError):
        RangeTable.model_validate(
            {"id": "t", "gun_id": "g", "shell_id": "s", "mv_fps": mv, "rows": []}
        )


def test_range_table_row_model_does_not_bound_the_angle_of_fall() -> None:
    """The 0-90 degree check belongs to the loader, which reports the CSV
    line. The model itself still takes a non-finite cell: the range-table
    lookup has its own answer for a table that carries one
    (tests/test_range_table.py)."""
    assert RangeTableRow(range_yd=1000, aof_deg=120.0, vstrike_fps=2000).aof_deg == 120.0
    nan_row = RangeTableRow(range_yd=1000, aof_deg=float("nan"), vstrike_fps=2000)
    assert nan_row.aof_deg != nan_row.aof_deg


# ----- the shipped data satisfies all of the above -----------------------------


def test_shipped_data_passes_validation() -> None:
    registry = load_all(DATA_ROOT, user_root=False)
    for armor in registry.armors.values():
        assert 0.0 < armor.pct_elongation <= 1.0, armor.id
    for gun in registry.guns.values():
        ids = [s.id for s in gun.shells]
        assert ids and len(set(ids)) == len(ids), gun.id
    for table in registry.range_tables.values():
        assert table.mv_fps > 0, table.id
        for row in table.rows:
            assert 0.0 <= row.aof_deg <= 90.0, (table.id, row.range_yd)
