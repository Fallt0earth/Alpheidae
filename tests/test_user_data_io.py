"""Tests for v1.5 Item 10c — user-data persistence layer.

Covers safe_filename_for() path-traversal guard and round-trip save/load
of Gun and Armor models through YAML.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from alpheidae.data.loader import load_all
from alpheidae.data.models import Armor, Gun
from alpheidae.data.user_data_io import (
    UserDataPathError,
    delete_user_armor,
    delete_user_gun,
    safe_filename_for,
    save_user_armor,
    save_user_gun,
)


def _example_armor() -> Armor:
    return Armor.model_validate({
        "id": "TEST_ARMOR",
        "nation": "ZZ",
        "name": "Test Armor",
        "type": "homogeneous",
        "years": [1900, 1945],
        "bhn": 250,
        "pct_elongation": 0.25,
        "pqf_m79apclc": {
            "is_sourced": True,
            "value": 1.0,
            "uncertainty_low": 0.95,
            "uncertainty_high": 1.05,
            "_sources": [{"source": "test"}],
        },
        "_sources": [{"source": "test"}],
    })


def _example_gun() -> Gun:
    return Gun.model_validate({
        "id": "TEST_GUN",
        "nation": "ZZ",
        "name": "Test Gun",
        "caliber_mm": 152.4,
        "caliber_in": 6.0,
        "barrel_calibers": 50.0,
        "year_introduced": 1925,
        "ships": ["TestShip"],
        "shells": [{
            "id": "TEST_SHELL",
            "type": "APCBC",
            "weight_lb": 100.0,
            "weight_kg": 45.36,
            "_sources": [{"source": "test"}],
        }],
        "_sources": [{"source": "test"}],
    })


# ----- safe_filename_for ------------------------------------------------------


def test_safe_filename_passes_through_alnum() -> None:
    assert safe_filename_for("US_16in_50_Mk7") == "US_16in_50_Mk7"
    assert safe_filename_for("user_test.armor-1") == "user_test.armor-1"


def test_safe_filename_blocks_path_traversal() -> None:
    """Slashes collapse to underscores; leading-dot path-traversal attempts
    fail the hidden-file check rather than escape the user-data dir."""
    # Plain slash collapses to underscore — safe.
    assert safe_filename_for("a/b/c") == "a_b_c"
    # Leading dot from "../.." is rejected as a hidden file.
    with pytest.raises(UserDataPathError):
        safe_filename_for("../../etc/passwd")
    # An id that starts safely but contains slashes is rewritten safely.
    assert safe_filename_for("US/16in/MK7") == "US_16in_MK7"


def test_safe_filename_rejects_empty() -> None:
    with pytest.raises(UserDataPathError):
        safe_filename_for("")


def test_safe_filename_rejects_pure_punctuation() -> None:
    with pytest.raises(UserDataPathError):
        safe_filename_for("...")
    with pytest.raises(UserDataPathError):
        safe_filename_for("///")


def test_safe_filename_rejects_hidden_files() -> None:
    with pytest.raises(UserDataPathError):
        safe_filename_for(".hidden")


def test_safe_filename_rejects_windows_reserved() -> None:
    with pytest.raises(UserDataPathError):
        safe_filename_for("CON")
    with pytest.raises(UserDataPathError):
        safe_filename_for("NUL")


# ----- Round-trip save → load -------------------------------------------------


def test_save_armor_round_trips_through_loader(tmp_path) -> None:
    """Save an armor to user-data root, then load_all must surface it."""
    armor = _example_armor()
    written = save_user_armor(armor, root=tmp_path)
    assert written.exists()
    assert written.name == "TEST_ARMOR.yaml"

    data_root = Path(__file__).resolve().parents[1] / "data"
    registry = load_all(data_root, user_root=tmp_path)
    assert "TEST_ARMOR" in registry.armors
    assert registry.is_user_armor("TEST_ARMOR")
    loaded = registry.armors["TEST_ARMOR"]
    assert loaded.name == "Test Armor"
    assert loaded.bhn == 250


def test_save_gun_round_trips_through_loader(tmp_path) -> None:
    gun = _example_gun()
    written = save_user_gun(gun, root=tmp_path)
    assert written.exists()
    assert written.name == "TEST_GUN.yaml"

    data_root = Path(__file__).resolve().parents[1] / "data"
    registry = load_all(data_root, user_root=tmp_path)
    assert "TEST_GUN" in registry.guns
    assert registry.is_user_gun("TEST_GUN")
    loaded = registry.guns["TEST_GUN"]
    assert loaded.name == "Test Gun"
    assert len(loaded.shells) == 1
    assert loaded.shells[0].id == "TEST_SHELL"


def test_save_overwrites_existing(tmp_path) -> None:
    """Re-saving with the same id atomically overwrites."""
    armor1 = _example_armor()
    save_user_armor(armor1, root=tmp_path)

    armor2 = Armor.model_validate({
        **armor1.model_dump(by_alias=True, exclude_none=True, mode="json"),
        "name": "Renamed Armor",
    })
    save_user_armor(armor2, root=tmp_path)

    data_root = Path(__file__).resolve().parents[1] / "data"
    registry = load_all(data_root, user_root=tmp_path)
    assert registry.armors["TEST_ARMOR"].name == "Renamed Armor"


def test_delete_user_armor(tmp_path) -> None:
    armor = _example_armor()
    save_user_armor(armor, root=tmp_path)
    assert delete_user_armor("TEST_ARMOR", root=tmp_path) is True
    assert delete_user_armor("TEST_ARMOR", root=tmp_path) is False  # already gone


def test_delete_user_gun(tmp_path) -> None:
    gun = _example_gun()
    save_user_gun(gun, root=tmp_path)
    assert delete_user_gun("TEST_GUN", root=tmp_path) is True
    assert delete_user_gun("TEST_GUN", root=tmp_path) is False
