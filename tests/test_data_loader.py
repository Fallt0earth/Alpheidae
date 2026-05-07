"""Loader smoke test: verify the bundled YAML/CSV files load cleanly."""

from __future__ import annotations

from pathlib import Path

import pytest

from navpen.data.loader import DataValidationError, load_all
from navpen.data.models import ArmorType, ShellType


@pytest.fixture
def data_root() -> Path:
    """Repo root data dir (not the PyInstaller _MEIPASS path)."""
    return Path(__file__).resolve().parents[1] / "data"


def test_load_all_succeeds(data_root) -> None:
    """All bundled YAML/CSV files validate cleanly with no aggregated errors."""
    registry = load_all(data_root)
    assert len(registry.armors) >= 6, "expected at least 6 priority armors"
    assert len(registry.guns) >= 5, "expected at least 5 priority guns"
    assert len(registry.range_tables) >= 1, "expected at least Iowa range table"


def test_us_class_a_loads_with_facehard_mapping(data_root) -> None:
    registry = load_all(data_root)
    armor = registry.armors["US_ClassA_WWII"]
    assert armor.type is ArmorType.FACE_HARDENED
    assert armor.fh80_armor_index == 20
    assert armor.pqf_facehard is not None
    assert armor.pqf_facehard.is_sourced is True
    assert armor.pqf_facehard.value == 1.00


def test_unsourced_russian_armor_loads_with_neighbors(data_root) -> None:
    registry = load_all(data_root)
    armor = registry.armors["RU_legacy_homog_unsourced"]
    assert armor.pqf_m79apclc is not None
    assert armor.pqf_m79apclc.is_sourced is False
    assert armor.pqf_m79apclc.pqf_neighbors is not None
    assert any(nb.id == "US_STS_ClassB_WWII" for nb in armor.pqf_m79apclc.pqf_neighbors)


def test_iowa_gun_has_ap_mk8_with_fh80_mapping(data_root) -> None:
    registry = load_all(data_root)
    gun = registry.guns["US_16in_50_Mk7"]
    assert gun.caliber_in == 16.0
    assert "Iowa" in gun.ships
    shell = registry.shell("US_16in_50_Mk7", "US_AP_Mk8")
    assert shell.weight_lb == 2700.0
    assert shell.fh80_nation_index == 1
    assert shell.fh80_projectile_index == 20
    assert shell.type is ShellType.APCBC


def test_iowa_range_table_loads_with_correct_rows(data_root) -> None:
    registry = load_all(data_root)
    rt = registry.range_tables["us_16in_50_mk7__ap_mk8__mv2500"]
    assert rt.gun_id == "US_16in_50_Mk7"
    assert rt.shell_id == "US_AP_Mk8"
    assert len(rt.rows) == 9  # 5kyd .. 42345yd from BuOrd OP 770
    # Spot-check row 5 (20000 yd)
    row_20k = next(r for r in rt.rows if r.range_yd == 20000)
    assert row_20k.aof_deg == 14.92
    assert row_20k.vstrike_fps == 1740


def test_cross_reference_gun_links_range_table(data_root) -> None:
    registry = load_all(data_root)
    gun = registry.guns["US_16in_50_Mk7"]
    assert "us_16in_50_mk7__ap_mk8__mv2500" in gun.range_table_ids
    # And the linked range_table actually exists
    rt_id = gun.range_table_ids[0]
    assert rt_id in registry.range_tables
