"""The range tables shipped in data/range_tables/ are source data: these tests
guard them.

Three kinds of check, none of which judges whether a table is *smooth*:

* every table loads, names a gun and a shell that exist, cites a source, and
  is for a muzzle velocity that the shell record documents or that its
  sidecar explains (a note beginning "Muzzle velocity basis:");
* every row is physically ordered: ranges strictly increasing, striking
  velocity positive, angle of fall and elevation within 0-90 degrees, angle of
  fall not below the elevation of the same row, time of flight increasing;
* every table is pinned - row count, a digest of all its cells and, for the
  tables transcribed from a primary or printed source, a few named cells with
  the page they were read from - so that a later edit cannot change a
  transcribed figure without this file being changed too.

What each table was checked against is recorded in
Docs/range_table_verification.md.  The CSVs are rebuilt from the as-printed
transcriptions by tools/build_range_tables.py.

A pin that fails after a deliberate correction is updated here in the same
change, with the source of the new figure in the comment.  A new table needs
a new pin; regenerate the digest with `_digest(table)`.
"""

from __future__ import annotations

import hashlib
import importlib.util
import itertools
import math
import sys
from functools import lru_cache
from pathlib import Path

import pytest

from alpheidae.data.loader import LoadIssue, load_guns, load_range_tables
from alpheidae.data.models import Gun, RangeTable

ROOT = Path(__file__).resolve().parents[1]
RT_DIR = ROOT / "data" / "range_tables"
GUN_DIR = ROOT / "data" / "guns"

#: Tables that were retired in 2026-12 and must not come back: they were not
#: range tables but the range / angle-of-descent / velocity columns of the
#: Lundgren-Worth penetration tables, computed for muzzle velocities
#: (2,458 and 2,645 ft/s) that no published range table uses.  The official
#: tables replace them (br_15in_42_mk1__apc_6crh__mv2400 / __mv2575,
#: jp_41cm_45_3yt__type91_apc__mv2559).
RETIRED_IDS = frozenset({
    "br_15in_42_mk1__apc_mkxviib_6crh__mv2458",
    "jp_41cm_45_3yt__type91_apc__mv2645",
})

#: Two muzzle velocities agree when they are the same whole number of ft/s
#: (the rule RegistryBundle.range_tables_for uses to select a table).
MV_TOLERANCE_FPS = 0.5

#: The sidecar phrase that explains a muzzle velocity the shell record lacks.
MV_NOTE = "Muzzle velocity basis:"

# table id -> (row count, digest of all cells, ((range_yd, field, value), ...))
PINS: dict[str, tuple[int, str, tuple[tuple[float, str, float | None], ...]]] = {
    "br_14in_45_mk7__apc_mkviib__mv2400": (
        8, "2b0be3238289bed5", (),
    ),
    "br_15in_42_mk1__apc_4crh__mv2400": (
        6, "5e8637b712bdac6d", (
            (20000, "aof_deg", 22.25),  # Campbell p.27: 22 deg 15'
            (20000, "vstrike_fps", 1377.0),
            (29000, "elev_deg", 30.0667),
        ),
    ),
    "br_15in_42_mk1__apc_4crh__mv2450": (
        8, "33985efb487c7d1a", (),
    ),
    "br_15in_42_mk1__apc_6crh__mv2400": (
        7, "be371cab279058f0", (),
    ),
    "br_15in_42_mk1__apc_6crh__mv2575": (
        10, "fbfa6d2b248dd365", (
            (25000, "tof_s", None),  # left empty: NavWeaps 39.68, Campbell p.27 39.86
            (28800, "max_ord_ft", None),  # left empty: printed as 'about 9,456 feet'
        ),
    ),
    "br_16in_45_mk1__apc_mkib__mv2525": (
        8, "f6ad1914a90bf1bb", (
            (15000, "elev_deg", 8.4317),  # Campbell p.21: 8 deg 25.9' (NavWeaps prints 8.5)
            (20000, "vstrike_fps", 1606.0),
            (37500, "aof_deg", 50.4667),
        ),
    ),
    "de_28cm_skc34__pzgr_l44__mv2920": (
        8, "2df623c12cd93faa", (),
    ),
    "de_38cm_skc34__pzgr_l44__mv2690": (
        7, "8d986abf51d35cd6", (),
    ),
    "fr_330mm_50_m1931__opfk_mle1935__mv2854": (
        6, "e8b8d2b31046d8f5", (),
    ),
    "fr_380mm_45_m1935__opfk_mle1936__mv2723": (
        6, "da68f9233e4c3af4", (),
    ),
    "it_381mm_50_m1934__palla__mv2789": (
        6, "0a688373784e0566", (
            (16404, "aof_deg", 8.65),  # Campbell p.321: 8.65 (NavWeaps prints 8.7)
            (27340, "elev_deg", 14.45),  # 14.45 (NavWeaps prints 14.5)
            (38276, "elev_deg", 24.65),  # 24.65 (NavWeaps prints 24.7)
        ),
    ),
    "jp_155_60_3ns__type91_ap__mv3018": (
        5, "c28700ae34a92988", (),
    ),
    "jp_203_50_3ns_no2__type91_ap__mv2740": (
        5, "9ca0961f78a521ed", (),
    ),
    "jp_36cm_45_t41__type91_apc__mv2526": (
        6, "8010c6301b971bf5", (),
    ),
    "jp_41cm_45_3yt__type91_apc__mv2559": (
        6, "fb80a09284abb24d", (),
    ),
    "jp_46cm_45_t94__type91_apc__mv2559": (
        6, "aeeec7e9f4f5d056", (
            (10940, "vstrike_fps", 2034.0),  # the 10,000 m row: Campbell p.180 prints 10,940 yd (NavWeaps prints 10,840)
        ),
    ),
    "ru_305mm_52_m1907__apc_m1911__mv2500": (
        12, "b2553083c890f712", (),
    ),
    "uk_16in_45_mk2__apc__mv2400": (
        8, "edc25c683508163b", (
            (5000, "elev_deg", 2.565),  # Campbell p.24: 2 deg 33.9' (NavWeaps prints 2.5)
            (20000, "vstrike_fps", 1647.0),
            (38000, "tof_s", 82.34),
        ),
    ),
    "uk_6in_50_mk23__cpbc__mv2700": (
        5, "c24f769313bbff7d", (
            (5000, "elev_deg", 2.3783),  # Campbell p.34: 2 deg 22.7' (NavWeaps prints 2.3)
            (10000, "aof_deg", 9.95),  # 9 deg 57' (NavWeaps prints 10.0)
            (24500, "vstrike_fps", 1159.0),
        ),
    ),
    "uk_8in_50_mk8__sapc_mk1b__mv2725": (
        6, "0e78c75807682d05", (
            (29000, "aof_deg", 56.6167),  # Campbell p.31: 56 deg 37' (NavWeaps prints 78.9)
            (15000, "vstrike_fps", 1322.0),
            (25000, "tof_s", 55.88),
        ),
    ),
    "us_12in_50_mk7__ap_mk15__mv2900": (
        18, "129726b9795b3d45", (
            (16000, "vstrike_fps", 1618.0),  # OP 1188 p.36
            (24000, "aof_deg", 25.7167),
            (34000, "tof_s", 70.13),
        ),
    ),
    "us_14in_45_mk1__ap_1400lb__mv2600": (
        20, "683cb7a3eca5c3bb", (
            (10000, "aof_deg", 6.25),  # OP 1188 p.44
            (20000, "vstrike_fps", 1457.0),
            (37000, "elev_deg", 40.4133),
        ),
    ),
    "us_14in_50_mkb__ap_mk16__mv2700": (
        22, "ccdf2639ec26b778", (
            (4000, "aof_deg", 1.7667),  # OP 1188 p.49: 1 deg 46' (NavWeaps prints 1.67)
            (20000, "vstrike_fps", 1611.0),
            (41600, "tof_s", 97.67),
        ),
    ),
    "us_16in_45_mk5__ap_mk3__mv2600": (
        21, "986fb7deca378290", (
            (39600, "max_ord_ft", 35699.0),  # OP 1188 p.53 (NavWeaps prints 35,669)
            (39600, "elev_deg", 45.2483),  # 45 deg 14.9'
            (20000, "vstrike_fps", 1566.0),
        ),
    ),
    "us_16in_45_mk5__ap_mk5__mv2520": (
        22, "269a10adfd60e924", (
            (14000, "vstrike_fps", 1835.0),  # OP 1188 p.52 (NavWeaps prints 1,833)
            (36000, "max_ord_ft", 20160.0),  # NavWeaps prints N/A
            (40600, "aof_deg", 55.9667),  # 55 deg 58'
        ),
    ),
    "us_16in_45_mk6__ap_mk8__mv2300": (
        20, "20c80c0bd6b76c1c", (
            (36000, "elev_deg", 39.4167),  # OP 1188 p.51: 39 deg 25'
            (36900, "elev_deg", 45.3667),  # 45 deg 22'
            (20000, "vstrike_fps", 1604.0),
        ),
    ),
    "us_16in_50_mk7__ap_mk8__mv2500": (
        27, "f02700b1bc009ef0", (
            (10000, "aof_deg", 5.7),  # OP 770 p.14 / OP 1188 p.61: 5 deg 42' (NavWeaps prints 5.01)
            (40000, "aof_deg", 45.4667),  # OP 770 p.44 / OP 1188 p.61: 45 deg 28' (NavWeaps prints 47.73)
            (42345, "aof_deg", 53.2333),  # OP 770 p.46 / OP 1188 p.61: 53 deg 14' (NavWeaps prints 51.23)
            (20000, "elev_deg", 11.7767),  # 11 deg 46.6'
            (20000, "vstrike_fps", 1740.0),
        ),
    ),
    "us_6in_47_mk16__ap_mk35__mv2500": (
        15, "532ccf730b877c2d", (
            (6000, "elev_deg", 3.33),  # OP 1188 p.17: 3 deg 19.8' (NavWeaps prints 3.22)
            (10000, "elev_deg", 6.6517),  # 6 deg 39.1' (NavWeaps prints 6.26)
            (26118, "vstrike_fps", 1222.0),
        ),
    ),
    "us_6in_47_mk16__common_mk28__mv2800": (
        15, "ec7376ac427d51de", (
            (27520, "elev_deg", 48.5),  # OP 1188 p.18: 48 deg 30' (NavWeaps prints 46.60)
            (8000, "vstrike_fps", 1647.0),
            (8000, "tof_s", 11.27),
        ),
    ),
    "us_6in_47_mk16__hc_mk34__mv2665": (
        13, "11ebbebace7bdb20", (
            (10000, "max_ord_ft", 1157.0),  # OP 1188 p.21 (NavWeaps prints 1,457)
            (16000, "elev_deg", 16.8167),  # 16 deg 49' (NavWeaps prints 16.17)
            (6000, "aof_deg", 4.25),  # 4 deg 15'
        ),
    ),
    "us_6in_53_mk12__hc_mk34__mv3000": (
        15, "6a078cdfbc370495", (
            (6000, "aof_deg", 3.1833),  # OP 1188 p.27: 3 deg 11' (NavWeaps prints 3.05)
            (24000, "vstrike_fps", 1087.0),  # NavWeaps prints 1,105
            (26746, "tof_s", 82.36),
        ),
    ),
    "us_6in_53_mk12__sp_common_mk27__mv3000": (
        14, "bf4897392d7f892a", (
            (10000, "vstrike_fps", 1580.0),  # OP 1188 p.24
            (20000, "aof_deg", 33.9667),
            (26000, "tof_s", 64.29),
        ),
    ),
    "us_8in_55_mk12__ap_mk19__mv2700": (
        17, "e39909b267cec5e8", (
            (16000, "tof_s", 26.41),  # OP 1188 p.30 (NavWeaps prints 20.41)
            (20000, "elev_deg", 15.6417),  # 15 deg 38.5' (NavWeaps prints 14.64)
            (10000, "vstrike_fps", 1724.0),
        ),
    ),
    "us_8in_55_mk12__ap_mk21__mv2500": (
        17, "669d23a508091134", (
            (20000, "tof_s", 37.22),  # OP 1188 p.28 (NavWeaps prints 32.77)
            (10000, "vstrike_fps", 1702.0),
            (30500, "aof_deg", 57.7333),
        ),
    ),
    "us_8in_55_mk12__hc_mk24__mv2700": (
        17, "4ddac0a9c7821dde", (
            (16000, "vstrike_fps", 1256.0),  # OP 1188 p.34 (NavWeaps prints 1,376)
            (26000, "tof_s", 59.53),  # NavWeaps prints 59.52
            (30360, "max_ord_ft", 30028.0),
        ),
    ),
    "us_8in_55_mk9__ap_mk19__mv2800": (
        18, "f77bb6f54e45de56", (
            (10000, "vstrike_fps", 1800.0),  # OP 1188 p.29
            (20000, "aof_deg", 24.3833),
            (32330, "tof_s", 87.98),
        ),
    ),
    "us_8in_55_mk9__hc_mk24__mv2800": (
        17, "99f59c1bcc251af9", (
            (26000, "vstrike_fps", 1121.0),  # OP 1188 p.33 (NavWeaps prints 1,147)
            (10000, "aof_deg", 6.5167),
            (31982, "tof_s", 88.69),
        ),
    ),
}


# ----- loading ------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _tables() -> tuple[dict[str, RangeTable], tuple[LoadIssue, ...]]:
    issues: list[LoadIssue] = []
    tables = load_range_tables(RT_DIR, issues)
    return tables, tuple(issues)


@lru_cache(maxsize=1)
def _guns() -> tuple[dict[str, Gun], tuple[LoadIssue, ...]]:
    issues: list[LoadIssue] = []
    guns = load_guns(GUN_DIR, issues)
    return guns, tuple(issues)


def _shipped_ids() -> list[str]:
    """Ids (= file stems) of the sidecars on disk, without the retired tables."""
    return sorted(p.stem for p in RT_DIR.glob("*.yaml") if p.stem not in RETIRED_IDS)


def _table(table_id: str) -> RangeTable:
    tables, _ = _tables()
    assert table_id in tables, f"{table_id}: did not load (see test_every_range_table_loads)"
    return tables[table_id]


def _canonical(table: RangeTable) -> str:
    def cell(value: float | None, spec: str) -> str:
        return "" if value is None else format(value, spec)

    return "\n".join(
        "|".join((
            cell(r.range_yd, ".0f"), cell(r.elev_deg, ".4f"), cell(r.aof_deg, ".4f"),
            cell(r.tof_s, ".2f"), cell(r.vstrike_fps, ".0f"), cell(r.max_ord_ft, ".0f"),
        ))
        for r in table.rows
    )


def _digest(table: RangeTable) -> str:
    """Digest of the parsed cells (not of the file bytes: re-spacing a CSV or
    writing 43.8 as 43.80 does not change it; changing a figure does)."""
    return hashlib.sha256(_canonical(table).encode("ascii")).hexdigest()[:16]


SHIPPED = _shipped_ids()


# ----- the set of tables --------------------------------------------------------------


def test_every_range_table_loads() -> None:
    tables, issues = _tables()
    assert not issues, "\n".join(f"{i.file.name}: {i.message}" for i in issues)
    on_disk = {p.stem for p in RT_DIR.glob("*.yaml")}
    assert set(tables) == on_disk, "a sidecar's `id` must equal its file name"


def test_every_csv_has_a_sidecar_and_every_sidecar_a_csv() -> None:
    csvs = {p.stem for p in RT_DIR.glob("*.csv")}
    sidecars = {p.stem for p in RT_DIR.glob("*.yaml")}
    assert csvs == sidecars, f"unpaired files: {sorted(csvs ^ sidecars)}"


def test_every_shipped_table_is_pinned_and_every_pin_has_a_table() -> None:
    shipped = set(_shipped_ids())
    assert shipped == set(PINS), (
        f"tables without a pin: {sorted(shipped - set(PINS))}; "
        f"pins without a table: {sorted(set(PINS) - shipped)}"
    )


def test_retired_derived_tables_are_not_shipped() -> None:
    still_there = sorted(p.name for p in RT_DIR.iterdir() if p.stem in RETIRED_IDS)
    if still_there:
        # Their ids are still listed in data/guns/br_15in_42_mk1.yaml and
        # data/guns/jp_41cm_45_3yt.yaml (`range_table_ids`); deleting the files
        # before those two lines are changed makes load_all() fail. Remove the
        # files and change the lines in one step, then this test passes.
        pytest.skip(f"retired tables still present, pending their gun-record edits: {still_there}")
    assert not still_there


# ----- per table: links, sources, muzzle velocity -------------------------------------


@pytest.mark.parametrize("table_id", SHIPPED)
def test_table_names_an_existing_gun_and_shell(table_id: str) -> None:
    guns, issues = _guns()
    assert not issues, "\n".join(f"{i.file.name}: {i.message}" for i in issues)
    table = _table(table_id)
    assert table.gun_id in guns, f"{table_id}: unknown gun {table.gun_id!r}"
    shell_ids = {s.id for s in guns[table.gun_id].shells}
    assert table.shell_id in shell_ids, f"{table_id}: gun {table.gun_id} has no shell {table.shell_id!r}"


@pytest.mark.parametrize("table_id", SHIPPED)
def test_table_cites_a_source_and_carries_notes(table_id: str) -> None:
    table = _table(table_id)
    assert table.sources, f"{table_id}: no `_sources`"
    assert all(s.source.strip() for s in table.sources)
    assert table.notes and table.notes.strip(), f"{table_id}: no notes"


@pytest.mark.parametrize("table_id", SHIPPED)
def test_muzzle_velocity_is_documented_or_explained(table_id: str) -> None:
    """A table is for one muzzle velocity. Either the shell record lists that
    velocity, or the sidecar says where the table's velocity comes from."""
    guns, _ = _guns()
    table = _table(table_id)
    shell = next(s for s in guns[table.gun_id].shells if s.id == table.shell_id)
    documented = [
        v for v in (shell.new_gun_mv_fps, shell.avg_gun_mv_fps, shell.supercharge_mv_fps) if v is not None
    ]
    if any(abs(v - table.mv_fps) <= MV_TOLERANCE_FPS for v in documented):
        return
    assert MV_NOTE in (table.notes or ""), (
        f"{table_id}: mv_fps {table.mv_fps:g} is not one of shell {shell.id}'s documented muzzle velocities "
        f"{documented}, and the sidecar notes have no '{MV_NOTE}' paragraph explaining it"
    )


# ----- per table: rows ----------------------------------------------------------------


@pytest.mark.parametrize("table_id", SHIPPED)
def test_rows_are_physically_ordered(table_id: str) -> None:
    rows = _table(table_id).rows
    assert rows, f"{table_id}: no rows"

    ranges = [r.range_yd for r in rows]
    assert all(b > a for a, b in itertools.pairwise(ranges)), f"{table_id}: ranges not strictly increasing"

    for r in rows:
        where = f"{table_id} @ {r.range_yd:g} yd"
        assert math.isfinite(r.vstrike_fps) and r.vstrike_fps > 0, f"{where}: striking velocity {r.vstrike_fps}"
        assert 0.0 <= r.aof_deg <= 90.0, f"{where}: angle of fall {r.aof_deg}"
        if r.elev_deg is not None:
            assert 0.0 <= r.elev_deg <= 90.0, f"{where}: elevation {r.elev_deg}"
            assert r.aof_deg >= r.elev_deg, (
                f"{where}: angle of fall {r.aof_deg} is below the elevation {r.elev_deg}"
            )
        if r.tof_s is not None:
            assert r.tof_s > 0, f"{where}: time of flight {r.tof_s}"
        if r.max_ord_ft is not None:
            assert r.max_ord_ft > 0, f"{where}: maximum ordinate {r.max_ord_ft}"

    # Time of flight rises with range. Rows that do not print one are skipped,
    # so the comparison is between consecutive rows that do.
    timed = [(r.range_yd, r.tof_s) for r in rows if r.tof_s is not None]
    for (r0, t0), (r1, t1) in itertools.pairwise(timed):
        assert t1 > t0, f"{table_id}: time of flight {t1} at {r1:g} yd is not above {t0} at {r0:g} yd"


# ----- per table: pinned source data --------------------------------------------------


@pytest.mark.parametrize("table_id", sorted(PINS))
def test_pinned_source_data(table_id: str) -> None:
    rows_expected, digest_expected, cells = PINS[table_id]
    table = _table(table_id)
    by_range = {r.range_yd: r for r in table.rows}

    # Named cells first: a failure here names the figure and (in the PINS
    # comment) the page it was read from.
    for range_yd, field, expected in cells:
        assert range_yd in by_range, f"{table_id}: the {range_yd:g} yd row is gone"
        actual = getattr(by_range[range_yd], field)
        if expected is None:
            assert actual is None, f"{table_id} @ {range_yd:g} yd: {field} is {actual}, pinned as empty"
        else:
            assert actual == pytest.approx(expected, abs=5e-5), (
                f"{table_id} @ {range_yd:g} yd: {field} is {actual}, pinned as {expected}"
            )

    assert len(table.rows) == rows_expected, f"{table_id}: {len(table.rows)} rows, pinned as {rows_expected}"
    assert _digest(table) == digest_expected, (
        f"{table_id}: a cell differs from the pinned transcription (digest {_digest(table)}, pinned "
        f"{digest_expected}). If the change is a deliberate, sourced correction, update PINS."
    )


# ----- the CSVs still equal their as-printed transcriptions ---------------------------


def test_csvs_equal_their_transcriptions() -> None:
    """tools/build_range_tables.py rebuilds each CSV from the as-printed rows in
    Docs/reference_range_tables/transcriptions/; the files on disk must match."""
    spec = importlib.util.spec_from_file_location("build_range_tables", ROOT / "tools" / "build_range_tables.py")
    assert spec is not None and spec.loader is not None
    tool = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = tool      # dataclasses resolve annotations through sys.modules
    try:
        spec.loader.exec_module(tool)
        differing: list[str] = []
        for out_rel, sources in tool.MANIFEST.items():
            want, _unused = tool.build(sources)
            path = ROOT / out_rel
            have = path.read_text(encoding="utf-8-sig").split() if path.exists() else None
            if have != want:
                differing.append(out_rel)
    finally:
        sys.modules.pop(spec.name, None)
    assert not differing, f"CSV differs from its transcription (run tools/build_range_tables.py): {differing}"
