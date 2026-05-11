"""Drag-table loader tests — schema, BAS-byte parity for KD8, interpolation."""

from __future__ import annotations

import pytest

from alpheidae.ballistics.kd.drag_tables import available_tables, load_drag_table
from alpheidae.ballistics.kd.models import DragTable


def test_three_tables_available():
    # v1.7 ships KD1, KD7, KD8. KD2 omitted (typesetting error in 1984
    # article — see Docs/exterior_ballistics_provenance.md §5.1).
    assert set(available_tables()) >= {"KD1", "KD7", "KD8"}


@pytest.mark.parametrize("name", ["KD1", "KD7", "KD8"])
def test_load_returns_dragtable(name: str):
    t = load_drag_table(name)
    assert isinstance(t, DragTable)
    assert t.name == name
    assert len(t.mach) == len(t.cd)
    assert len(t.mach) >= 2
    assert t.citation  # non-empty


def test_load_case_insensitive():
    a = load_drag_table("KD8")
    b = load_drag_table("kd8")
    assert a is b  # cached


def test_load_unknown_raises():
    with pytest.raises(FileNotFoundError):
        load_drag_table("KD99")


def test_kd8_byte_parity_against_jurens_bas():
    """KD8 anchor points must match BAS:140-200 of Ballistics_Jurens_1984_Original.BAS.

    Spot-checks: subsonic floor, transonic peak, late-supersonic decay,
    plus the four entries (Mach 2.55-2.70) that the BAS leaves uninitialized
    but the article tabulates (we use the article values).
    """
    kd8 = load_drag_table("KD8")
    expected = {
        0.5: 0.0825,
        0.95: 0.094,
        1.0: 0.14,
        1.1: 0.175,    # supersonic peak
        1.5: 0.1535,
        2.0: 0.129,
        2.5: 0.111,
        # Article-only entries (BAS slot uninitialized):
        2.55: 0.109,
        2.6: 0.108,
        2.65: 0.106,
        2.7: 0.105,
        4.4: 0.0735,   # last entry
    }
    for mach, cd_expected in expected.items():
        i = kd8.mach.index(mach)
        assert kd8.cd[i] == pytest.approx(cd_expected, abs=1e-6), (
            f"KD8[{mach}] expected {cd_expected}, got {kd8.cd[i]}"
        )


def test_kd1_first_and_last_anchors():
    kd1 = load_drag_table("KD1")
    # First anchor and last anchor per article p.68
    assert kd1.mach[0] == 0.5 and kd1.cd[0] == pytest.approx(0.0795)
    assert kd1.mach[-1] == 3.2 and kd1.cd[-1] == pytest.approx(0.2)


def test_kd7_first_and_last_anchors():
    kd7 = load_drag_table("KD7")
    assert kd7.mach[0] == 0.5 and kd7.cd[0] == pytest.approx(0.046)
    assert kd7.mach[-1] == 4.5 and kd7.cd[-1] == pytest.approx(0.0603)


def test_linear_interp_at_grid_endpoints():
    kd8 = load_drag_table("KD8")
    # Below first / above last → clamp to endpoints
    assert kd8.cd_at(0.1) == kd8.cd[0]
    assert kd8.cd_at(10.0) == kd8.cd[-1]
    # Exactly on grid point → exact value
    assert kd8.cd_at(1.0) == pytest.approx(0.14)


def test_linear_interp_between_grid_points():
    kd8 = load_drag_table("KD8")
    # Halfway between Mach 1.5 (0.1535) and 1.55 (0.151) → 0.15225
    assert kd8.cd_at(1.525) == pytest.approx(0.15225, abs=1e-5)
