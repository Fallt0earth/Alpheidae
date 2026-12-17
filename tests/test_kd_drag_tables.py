"""Drag tables: the shipped CSVs against the listing's own text, and the lookup
against the listing executed as text.

Nothing here trusts a hand-typed expectation where the BAS can be asked:

* KD8's 51 array slots are parsed out of
  Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS (lines 140-200)
  and compared with data/drag_tables/kd8.csv slot for slot.
* `DragTable.cd_at` is compared, over a dense Mach sweep, with lines 940-970
  of the listing run by the Applesoft interpreter in tests/kd_reference.
* KD1 / KD7 are article tables that the listing does not carry; the CSVs are
  compared with an independent typing of the article columns
  (tests/kd_reference/article_kd*_lines_140_200.bas).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from alpheidae.ballistics.kd import KdOutOfRange
from alpheidae.ballistics.kd.drag_tables import (
    available_tables,
    load_drag_table,
    parse_drag_table_csv,
)
from alpheidae.ballistics.kd.models import BAS_DIM, DragTable
from tests.kd_reference.applesoft import BasicError, Interp, listing_with_table
from tests.kd_reference.jurens_3pass import load_bas_table, table_fragment_text

REPO_ROOT = Path(__file__).resolve().parents[1]
ORIGINAL_BAS = (
    REPO_ROOT / "Docs" / "Jurens_Ballistics" / "Ballistics_Jurens_1984_Original.BAS"
)
KD8_CSV = REPO_ROOT / "data" / "drag_tables" / "kd8.csv"


# ----- the listing's arrays, read here independently of everything else -----


def _listing_arrays() -> tuple[list[float], list[float]]:
    """M(0..50), K(0..50) as BAS:130-200 leave them (0.0 where unassigned)."""
    M = [0.0] * (BAS_DIM + 1)
    K = [0.0] * (BAS_DIM + 1)
    for raw in ORIGINAL_BAS.read_text(encoding="latin-1").splitlines():
        m = re.match(r"\s*(\d+)\s(.*)$", raw)
        if not m or not 140 <= int(m.group(1)) <= 200:
            continue
        for arr, n, val in re.findall(r"([MK])\s*\(\s*(\d+)\s*\)\s*=\s*([0-9.]+)", m.group(2)):
            (M if arr == "M" else K)[int(n)] = float(val)
    return M, K


# ----- loading ---------------------------------------------------------------


def test_three_tables_available():
    # KD2 is omitted (the article's KD2 column duplicates its KD8 column -
    # see Docs/exterior_ballistics_provenance.md section 5.1).
    assert set(available_tables()) >= {"KD1", "KD7", "KD8"}


@pytest.mark.parametrize("name", ["KD1", "KD7", "KD8"])
def test_load_returns_the_arrays_at_dim_50(name: str):
    t = load_drag_table(name)
    assert isinstance(t, DragTable)
    assert t.name == name
    # BAS:130 DIM M(50): DIM K(50) -> 51 slots each, whatever the table length
    assert len(t.mach) == len(t.cd) == BAS_DIM + 1 == 51
    assert t.citation


def test_load_case_insensitive():
    assert load_drag_table("KD8") is load_drag_table("kd8")  # cached


def test_load_unknown_raises():
    with pytest.raises(FileNotFoundError):
        load_drag_table("KD99")


# ----- KD8 is the listing, slot for slot ---------------------------------------


def test_kd8_equals_the_listing_in_all_51_slots():
    """data/drag_tables/kd8.csv == BAS:130-200, every slot, exactly.

    Includes the slots the listing never assigns: 37-40 (the hole between
    BAS:190 `M(36) = 2.5` and BAS:200 `M(41) = 2.75`) and 47-50 (the unused
    end of DIM 50), all of which Applesoft holds at 0.
    """
    M, K = _listing_arrays()
    kd8 = load_drag_table("KD8")
    for n in range(BAS_DIM + 1):
        assert kd8.mach[n] == M[n], f"slot {n}: CSV Mach {kd8.mach[n]} != listing M({n}) = {M[n]}"
        assert kd8.cd[n] == K[n], f"slot {n}: CSV KD {kd8.cd[n]} != listing K({n}) = {K[n]}"


def test_listing_leaves_exactly_slots_37_to_40_and_47_to_50_unassigned():
    M, K = _listing_arrays()
    assert [n for n in range(BAS_DIM + 1) if K[n] == 0] == [37, 38, 39, 40, 47, 48, 49, 50]
    assert [n for n in range(BAS_DIM + 1) if M[n] == 0] == [37, 38, 39, 40, 47, 48, 49, 50]
    # the anchors either side of the hole and at the two ends, as printed
    assert (M[0], K[0]) == (0.3, 0.0825)
    assert (M[36], K[36]) == (2.5, 0.111)
    assert (M[41], K[41]) == (2.75, 0.104)
    assert (M[46], K[46]) == (4.4, 0.0735)


def test_kd8_csv_writes_the_unassigned_slots_out():
    """The hole is in the file as explicit `n,0,0` rows, not as missing rows."""
    rows = [
        line.strip() for line in KD8_CSV.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    assert rows[0] == "slot,mach,kd"
    assert rows[1 + 36] == "36,2.5,0.111"
    assert rows[1 + 37:1 + 41] == ["37,0,0", "38,0,0", "39,0,0", "40,0,0"]
    assert rows[1 + 41] == "41,2.75,0.104"
    assert rows[-1] == "46,4.4,0.0735"
    kd8 = load_drag_table("KD8")
    assert kd8.unassigned_gap_slots == (37, 38, 39, 40)
    assert len(kd8.assigned_slots) == 43
    assert kd8.mach_max == 4.4


def test_reference_parser_agrees_with_this_files_parser():
    """The oracle's table loader and the parser above read the same arrays."""
    M, K = _listing_arrays()
    Mo, Ko = load_bas_table("KD8")
    assert list(Mo) == M and list(Ko) == K


# ----- KD1 / KD7: article tables, not in the listing ---------------------------


@pytest.mark.parametrize(
    "name,n_anchors,first,last",
    [
        ("KD7", 24, (0.5, 0.046), (4.5, 0.0603)),
        ("KD1", 48, (0.5, 0.0795), (3.2, 0.2)),
    ],
)
def test_article_tables_match_an_independent_typing_of_the_article(
    name, n_anchors, first, last
):
    """CSV == tests/kd_reference/article_<name>_lines_140_200.bas, slot for slot.

    Both were typed from the scan of journal p. 68; they are two
    transcriptions, so a slip in either shows up here. The counts and end
    anchors are the article's (KD7: 24 rows .5-4.5; KD1: 28 + 20 rows .5-3.2).
    """
    t = load_drag_table(name)
    M, K = load_bas_table(name)
    assert list(t.mach) == list(M)
    assert list(t.cd) == list(K)
    assert t.assigned_slots == tuple(range(n_anchors))
    assert t.unassigned_gap_slots == ()          # no hole in an article table
    assert (t.mach[0], t.cd[0]) == first
    assert (t.mach[n_anchors - 1], t.cd[n_anchors - 1]) == last
    assert t.mach_max == last[0]


# ----- the lookup against BAS:940-970 executed as text --------------------------


def _verbatim_lookup(table_fragment: str | None) -> Interp:
    """A program made only of the listing's own lines: 130-200 load the table
    (or the article fragment in their place), 940-970 look a Mach number up."""
    text = listing_with_table(table_fragment)
    by_number: dict[int, str] = {}
    for raw in text.splitlines():
        m = re.match(r"\s*(\d+)", raw)
        if m:
            by_number[int(m.group(1))] = raw
    program = [by_number[n] for n in sorted(by_number) if 130 <= n <= 209]
    program += ["215 END", "930 KK = QQ"]
    program += [by_number[n] for n in (940, 950, 960, 970)]
    program += ["975 END"]
    it = Interp("\n".join(program))
    it.run()                      # DIM + table assignments, stops at 215
    return it


def _verbatim_kd(it: Interp, mach: float) -> float:
    it.scal["QQ"] = mach
    it.run(start=930)
    return it.scal["KD"]


def _mach_sweep(t: DragTable) -> list[float]:
    """0 .. mach_max in 0.005 steps, plus every anchor and a hair either side."""
    xs = [i * 0.005 for i in range(int(t.mach_max / 0.005) + 1)]
    for n in t.assigned_slots:
        xs += [t.mach[n], t.mach[n] - 1e-9, t.mach[n] + 1e-9]
    return sorted(x for x in xs if 0.0 <= x <= t.mach_max)


@pytest.mark.parametrize("name", ["KD8", "KD7", "KD1"])
def test_cd_at_equals_the_listing_lookup_over_the_whole_mach_range(name: str):
    """`cd_at(m)` == KD from BAS:940-970 run as text, for every m the listing
    accepts - bit for bit, since the port evaluates line 970 in the same order.

    For KD8 this covers the first-segment extrapolation below Mach 0.3, the
    step at Mach 2.5 and the 0.104 * KK / 2.75 ramp through the unassigned
    slots; for KD1 the non-flat extrapolation below Mach 0.5.
    """
    t = load_drag_table(name)
    it = _verbatim_lookup(table_fragment_text(name))
    sweep = _mach_sweep(t)
    assert len(sweep) > 500
    for mach in sweep:
        assert t.cd_at(mach) == _verbatim_kd(it, mach), f"{name} at Mach {mach}"


@pytest.mark.parametrize("name", ["KD8", "KD7", "KD1"])
def test_above_the_last_entry_the_listing_stops_and_the_port_refuses(name: str):
    t = load_drag_table(name)
    it = _verbatim_lookup(table_fragment_text(name))
    last = t.assigned_slots[-1]
    assert t.cd_at(t.mach_max) == pytest.approx(t.cd[last], abs=1e-15)
    for mach in (t.mach_max + 1e-9, t.mach_max + 0.5, 10.0):
        with pytest.raises(BasicError, match="BAD SUBSCRIPT"):
            _verbatim_kd(it, mach)
        with pytest.raises(KdOutOfRange, match="BAD SUBSCRIPT"):
            t.cd_at(mach)


def test_kd8_hole_numbers():
    """What BAS:190-200 + 940-970 give between Mach 2.5 and 2.75, in numbers.

    The article's table (p. 67) prints .109 / .108 / .106 / .105 at Mach
    2.55 / 2.6 / 2.65 / 2.7. The listing never loads them, and the port
    reproduces the listing.
    """
    kd8 = load_drag_table("KD8")
    assert kd8.cd_at(2.5) == pytest.approx(0.111, abs=1e-15)        # still slot 36
    for mach in (2.5 + 1e-9, 2.55, 2.6, 2.65, 2.7, 2.75):
        assert kd8.cd_at(mach) == pytest.approx(0.104 * mach / 2.75, rel=1e-14)
    assert kd8.cd_at(2.5 + 1e-9) == pytest.approx(0.0945454545, abs=1e-9)   # the step
    assert kd8.cd_at(2.6) == pytest.approx(0.0983272727, abs=1e-9)
    assert kd8.cd_at(2.75) == pytest.approx(0.104, abs=1e-15)
    # not the article values, and never zero or negative
    for mach, article in ((2.55, 0.109), (2.6, 0.108), (2.65, 0.106), (2.7, 0.105)):
        assert kd8.cd_at(mach) < article - 0.002
        assert kd8.cd_at(mach) > 0.09
    # back on the tabulated segments above the hole
    assert kd8.cd_at(2.775) == pytest.approx(0.1035, abs=1e-12)


def test_below_the_first_anchor_line_970_extrapolates():
    """BAS:970 at X = 1: no clamp. Flat for KD8/KD7, falling for KD1."""
    kd8, kd7, kd1 = (load_drag_table(n) for n in ("KD8", "KD7", "KD1"))
    for mach in (0.0, 0.1, 0.29):
        assert kd8.cd_at(mach) == pytest.approx(0.0825, abs=1e-15)
        assert kd7.cd_at(mach) == pytest.approx(0.046, abs=1e-15)
    # KD1: slope (0.085 - 0.0795) / (0.7 - 0.5) carried below Mach 0.5
    assert kd1.cd_at(0.5) == pytest.approx(0.0795, abs=1e-15)
    assert kd1.cd_at(0.3) == pytest.approx(0.0740, abs=1e-12)
    assert kd1.cd_at(0.0) == pytest.approx(0.06575, abs=1e-12)


def test_on_an_anchor_and_between_anchors():
    kd8 = load_drag_table("KD8")
    for n in kd8.assigned_slots[1:]:
        assert kd8.cd_at(kd8.mach[n]) == pytest.approx(kd8.cd[n], abs=1e-15)
    # halfway between Mach 1.5 (0.1535) and 1.55 (0.151)
    assert kd8.cd_at(1.525) == pytest.approx(0.15225, abs=1e-12)


# ----- the model and the file format reject what the lookup cannot run on -----


def test_dragtable_pads_short_arrays_to_dim_50():
    t = DragTable(name="T", mach=(0.5, 1.0, 2.0), cd=(0.1, 0.2, 0.15), citation="test")
    assert len(t.mach) == 51 and t.mach[3:] == (0.0,) * 48 and t.cd[3:] == (0.0,) * 48
    assert t.assigned_slots == (0, 1, 2)
    assert t.mach_max == 2.0
    with pytest.raises(KdOutOfRange):
        t.cd_at(2.0001)


@pytest.mark.parametrize(
    "mach,cd,why",
    [
        (tuple(0.1 * i for i in range(1, 53)), (0.1,) * 52, "more than 51 slots"),
        ((0.5, 1.0), (0.1,), "M and K lengths differ"),
        ((0.5, 1.0, 0.9), (0.1, 0.2, 0.3), "Mach not increasing"),
        ((0.5, 1.0, 1.5), (0.1, 0.0, 0.3), "half-assigned slot (Mach without KD)"),
        ((0.0, 0.0, 1.5), (0.0, 0.0, 0.3), "slots 0 and 1 unassigned"),
        ((0.5, 1.0, float("nan")), (0.1, 0.2, 0.3), "NaN"),
        ((0.5, 1.0, 1.5), (0.1, 0.2, -0.3), "negative KD"),
    ],
)
def test_dragtable_rejects_inconsistent_arrays(mach, cd, why):
    with pytest.raises(ValidationError):
        DragTable(name="T", mach=mach, cd=cd, citation=why)


def _write(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "t.csv"
    p.write_text(body, encoding="utf-8")
    return p


def test_parse_accepts_a_hole_written_out(tmp_path: Path):
    p = _write(tmp_path, "# c1\n# c2\nslot,mach,kd\n0,0.5,0.1\n1,1,0.2\n2,0,0\n3,2,0.15\n")
    t = parse_drag_table_csv(p, "T")
    assert t.unassigned_gap_slots == (2,)
    assert t.citation == "c1 | c2"
    # the hole behaves like the listing's: a ramp from (0, 0) to slot 3
    assert t.cd_at(1.5) == pytest.approx(0.15 * 1.5 / 2.0)


@pytest.mark.parametrize(
    "body,match",
    [
        ("mach,cd\n0.5,0.1\n1,0.2\n", "header"),
        ("slot,mach,kd\n0,0.5,0.1\n2,1,0.2\n", "slot 1 is expected"),
        ("slot,mach,kd\n0,0.5,0.1\n1,1\n", "malformed row"),
        ("slot,mach,kd\n0,0.5,0.1\n1,1,abc\n", "bad number"),
        ("slot,mach,kd\n0,0.5,0.1\n1,1,2.5\n", "implausible"),
        ("slot,mach,kd\n0,0.5,0.1\n", ">= 2 slots"),
        ("slot,mach,kd\n0,0.5,0.1\n1,1,0.2\n2,0,0\n", "unassigned"),
        ("slot,mach,kd\n0,0.5,0.1\n1,1,0.2\n2,0.9,0.3\n", "not increasing"),
        ("slot,mach,kd\n0,0.5,0.1\n1,1,0.2\n2,1.5,0\n3,2,0.3\n", "unassigned slot is 0,0"),
        ("# only comments\n", "header"),
    ],
)
def test_parse_rejects_malformed_files(tmp_path: Path, body: str, match: str):
    with pytest.raises(ValueError, match=match):
        parse_drag_table_csv(_write(tmp_path, body), "T")


def test_parse_rejects_more_rows_than_the_dim(tmp_path: Path):
    rows = "".join(f"{n},{0.1 * (n + 1):.1f},0.1\n" for n in range(52))
    with pytest.raises(ValueError, match="does not exist"):
        parse_drag_table_csv(_write(tmp_path, "slot,mach,kd\n" + rows), "T")
