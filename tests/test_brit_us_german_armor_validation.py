"""Real-world cross-national validation: brit_US_German_armor_tests.csv.

Source: Docs/test_validation_data/brit_US_German_armor_tests.csv (30 rows).

USN Naval Proving Ground 1946-47 tests of captured German Krupp KC n/A
(face-hardened, ~ US Class A) and Wh (homogeneous, ~ US Class B / STS)
plates compared to US reference plates ("best" and "average" quality).

Two columns of the file are compared with, separately:

  * `NBL (fps)` - NOT a measurement: the US Navy F-formula value (Thompson
    1931), the "imaginary 100 % NBL" the test results are expressed against
    (corpus README).  test_brit_us_german_kernels_track_published_NBL.
  * `Impact Velocity (fps)` - the limit velocity found for the plate (the
    `% NBL` column is this velocity over the F-formula value); "Under" marks
    a one-sided result.  test_facehard_predictions_vs_measured_limit_velocity.

Dispatch:
  - Plate description containing 'Class A' or 'KC n/A'  -> FACEHARD
  - Plate description containing 'Class B' or 'Wh'      -> M79APCLC

The M79APCLC rows are OUTSIDE that program: it models an uncapped solid shot
(M79apclc.bas:3-4, 13-14) and these are capped Navy AP shells.  They are kept
as a record of what the application gives when the program is used that way
(the fuller record is tests/test_m79apclc_real_world_validation.py, 46
measured limits).  Each is run as the application runs it, with the SHIPPED
armor record's plate quality and elongation - `US_STS_ClassB_WWII` for every
Class B plate ("best" and "average" alike: the registry has one Class B
record) and `DE_Wotan_Hart` for Wh - not with qualities typed into this file.
On all eleven rows the program's limit is below the plate's limit velocity.

FACEHARD projectile classes - the entries of the U.S. projectile menu
(FH80SBM2.BAS:1337-1359) that name the shell AND the Mod of each row:

  - 8"  Mk 21 Mod 3  -> 19  "8-in Mk 21-1-4"     (rows are Class B / Wh only)
  - 8"  Mk 21 Mod 5  -> 20  "8-in Mk 21-5"
  - 12" Mk 18 Mod 1  -> 20  "12-in Mk 18-1"
  - 14" Mk 16 Mod 8  -> 20  "14-in Mk 16-7-11"

Until the fh-tables audit this module used class 2 ("Ave. capped Chilled
Cast Iron Army Coast Defense ... Shot") for the 12-in Mk 18 and class 17
("8-in Mk 19-4-6 APC") for the 14-in Mk 16 Mod 8, hid the 12-in rows behind
a skip-list because class 2 was about 100 % off, and left the 8-in rows out.
FACEHARD rows against the F-formula column, old classes -> menu classes:

                          old class                 menu class
  12" Mk 18 Mod 1 (n=8)   +97.9 .. +104.5 %         -2.05 .. +1.15 %  median |d| 1.54 %
  14" Mk 16 Mod 8 (n=9)   -8.85 .. -1.89 %          -11.89 .. -4.28 %
                          median |d| 5.91 %         median |d| 7.00 %   <- further from the F-formula
  8"  Mk 21 Mod 5 (n=2)   not evaluated             +5.69 %, +10.61 %

Against the measured limit velocities the menu classes give: 12-in Mk 18
median |d| 1.97 % (max 5.04 %), 14-in Mk 16 Mod 8 0.83 % (max 4.20 %; the one
"Under 1241" plate is predicted 13.5 % above its bound), 8-in Mk 21 Mod 5
1.26 % and 6.47 %.

Quantity compared for FACEHARD: the DISPATCHED Navy limit (`vlmt_nbl_fps`).
The N1-N4 rows do not depend on the striking velocity, the dispatch can; on
every row of this file the dispatched value is the N1 row (asserted).  The
file records limit velocities, not individual shots, so the striking
velocity given to FACEHARD is that limit velocity, in whole ft/sec.
"""

from __future__ import annotations

import csv
import re
import statistics
from pathlib import Path

import pytest

from alpheidae.calc.facehard import projectile_menu
from alpheidae.calc.facehard.armor_info import FH80ArmorIndex
from alpheidae.calc.facehard.nbl_pipeline import (
    FacehardInputs,
    compute_facehard_nbl_hbl,
)
from alpheidae.calc.kernels import pqf_apply
from alpheidae.calc.m79apclc import m79apclc_navy_ballistic_limit
from alpheidae.data.loader import load_all

DATA_DIR = Path(__file__).resolve().parents[1] / "Docs" / "test_validation_data"
CSV_PATH = DATA_DIR / "brit_US_German_armor_tests.csv"

# Projectile fixture: (caliber_in, total_weight_lb, body_weight_lb,
#                      fh80_nation_index, fh80_projectile_index, menu text).
# Total weights are those of the corpus README (335 / 1,140 / 1,500 lb).
# Body weights (projectile less cap and windscreen) are the derived column of
# Docs/test_validation_data/npg_3-47_table1_usn_ap_projectile_design_data.csv
# (NPG Report 3-47, Table I: 8-in Mk 21-5, 12-in Mk 18-1, 14-in Mk 16-8). That
# table has no Mk 21 Mod 3; its rows here are M79APCLC rows, which take no
# body weight. All these classes are hard-capped, for which FACEHARD's limits
# do not use the body weight (it is given as the program would be given it).
_PROJ_FIXTURES = {
    "8 / Mk 21 Mod 3":  (8.0,   335.0, None,   1, 19, "8-in Mk 21-1-4"),
    "8 / Mk 21 Mod 5":  (8.0,   335.0, 272.6,  1, 20, "8-in Mk 21-5"),
    "12 / Mk 18 Mod 1": (12.0, 1140.0, 1002.3, 1, 20, "12-in Mk 18-1"),
    "14 / Mk 16 Mod 8": (14.0, 1500.0, 1312.5, 1, 20, "14-in Mk 16-7-11"),
}

# What the port achieves on the FACEHARD rows with those classes, in percent
# of the reference: (rows, median |delta|, largest |delta|).  The assertions
# allow _HEADROOM_PP on top; a change of class or of the kernel that moves a
# figure further shows up here.
_HEADROOM_PP = 0.5
_FACEHARD_VS_F_FORMULA = {
    "8 / Mk 21 Mod 5":  (2, 8.15, 10.61),
    "12 / Mk 18 Mod 1": (8, 1.54, 2.05),
    "14 / Mk 16 Mod 8": (9, 7.00, 11.89),
}
_FACEHARD_VS_MEASURED_LIMIT = {      # rows with a two-sided limit velocity
    "8 / Mk 21 Mod 5":  (2, 3.86, 6.47),
    "12 / Mk 18 Mod 1": (8, 1.97, 5.04),
    "14 / Mk 16 Mod 8": (8, 0.83, 4.20),
}
# M79APCLC rows (Class B / Wh), an out-of-scope use (module docstring).
# Pinned as achieved against the plates' limit velocities: the nine two-sided
# rows as (median, min, max) of port - measured in percent, and the two
# "Under" rows by their bound being met.
_M79_ARMOR_ID = {"class b": "US_STS_ClassB_WWII", "wh": "DE_Wotan_Hart"}
_M79_VS_MEASURED_LIMIT = (9, -10.27, -17.93, -3.24)


def _proj_key(diameter: str, mod: str) -> str:
    return f"{diameter.strip()} / {mod.strip()}"


def _parse_velocity(cell: str) -> float | None:
    """Strip 'Under '/'Over ' prefixes; return None for unparseable cells."""
    s = (cell or "").strip()
    if not s:
        return None
    s = s.replace("Under ", "").replace("Over ", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _velocity_bound(cell: str) -> str | None:
    """'under' / 'over' for a one-sided limit velocity, None for a plain one."""
    s = (cell or "").strip().lower()
    return "under" if s.startswith("under") else "over" if s.startswith("over") else None


def _classify_plate(desc: str) -> tuple[str, int | None, float | str, str]:
    """Return (kernel, fh80_armor_index, qa_factor, plate_quality_label).

    `kernel` is 'facehard' or 'm79apclc'. `fh80_armor_index` is set for
    facehard rows and None for m79apclc. The third item is the registry id
    of the armor record an m79apclc row is run with (1.0, unused, for
    facehard rows).
    """
    d = desc.lower()
    is_best = "best plate" in d
    is_average = "average plate" in d

    if "class a" in d:
        # WWII_CLA2 ("best") = Q=1.025; WWII_CLA ("average") = Q=1.0
        idx = FH80ArmorIndex.WWII_CLA2 if is_best else FH80ArmorIndex.WWII_CLA
        label = "best" if is_best else ("average" if is_average else "ref")
        return "facehard", int(idx), 1.0, f"US Class A ({label})"

    if "kc n/a" in d:
        # KCNA_2: Q=0.96 + AVE1930 promotion (matches the modern Krupp plate
        # the 1946-47 tests fired at). KCNA_1 (Q=0.9) is the older variant.
        return "facehard", int(FH80ArmorIndex.KCNA_2), 1.0, "Krupp KC n/A"

    if "class b" in d:
        # One shipped Class B record; "best" and "average" plates are not
        # told apart by the application.
        label = "best" if is_best else ("average" if is_average else "ref")
        return "m79apclc", None, _M79_ARMOR_ID["class b"], f"US Class B ({label})"

    if "wh" in d:
        return "m79apclc", None, _M79_ARMOR_ID["wh"], "Krupp Wh"

    return "unknown", None, 1.0, desc


def _parse_thickness_in_from_desc(desc: str) -> float | None:
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*in", desc.lower())
    return float(m.group(1)) if m else None


def _load_rows() -> list[dict]:
    rows: list[dict] = []
    with CSV_PATH.open(newline="", encoding="utf-8") as fh:
        for raw in csv.DictReader(fh):
            proj_key = _proj_key(raw["Projectile (inch)"], raw["Projectile Mod"])
            kernel, armor_idx, qa, plate_label = _classify_plate(raw["Plate Description"])
            cell = raw.get("Impact Velocity (fps)", "")
            rows.append({
                "proj_key": proj_key,
                "thickness_in": _parse_thickness_in_from_desc(raw.get("Plate Description", "")),
                "obliquity_deg": float(raw["Obliquity (deg)"]),
                "impact_velocity_fps": _parse_velocity(cell),
                "impact_velocity_bound": _velocity_bound(cell),
                "published_nbl_fps": float(raw["NBL (fps)"]),
                "kernel": kernel,
                "facehard_armor_idx": armor_idx,
                "m79_armor_id": qa,
                "plate_label": plate_label,
                "test_label": raw.get("Test", "").strip(),
            })
    return rows


def _predict(row: dict) -> float:
    """Predicted Navy ballistic limit of one row.  A refusal by either kernel
    is an error here: every row of this file is inside both kernels' ranges."""
    cal, total_w, body_w, nation, proj, _text = _PROJ_FIXTURES[row["proj_key"]]
    if row["kernel"] == "facehard":
        out = compute_facehard_nbl_hbl(FacehardInputs(
            armor=row["facehard_armor_idx"],
            nation=nation,
            projectile_index=proj,
            plate_thickness_in=row["thickness_in"],
            diameter_in=cal,
            weight_lb=total_w,
            body_weight_lb=body_w,
            obliquity_deg=row["obliquity_deg"],
            # The row's limit velocity (the file has no single shots), whole ft/sec.
            striking_velocity_fps=float(round(row["impact_velocity_fps"])),
        ))
        assert out.vlmt_nbl_fps == out.intermediates["VLTRU"], "dispatched NBL is not the N1 row"
        return out.vlmt_nbl_fps
    assert row["kernel"] == "m79apclc", row
    armor = _registry().armors[row["m79_armor_id"]]
    return m79apclc_navy_ballistic_limit(
        plate_thickness_in=row["thickness_in"],
        diameter_in=cal,
        weight_lb=total_w,
        obliquity_deg=row["obliquity_deg"],
        plate_quality_factor=pqf_apply(row["thickness_in"], armor.pqf_m79apclc),
        pct_elongation=armor.pct_elongation * 100.0,
    )


_REGISTRY = None


def _registry():
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = load_all()
    return _REGISTRY


def _percent(predicted: float, reference: float) -> float:
    return 100 * (predicted - reference) / reference


def _assert_achieved(deltas_by_proj: dict[str, list[float]], achieved: dict, what: str) -> None:
    assert set(deltas_by_proj) == set(achieved), sorted(deltas_by_proj)
    for proj_key, (n, median_abs, max_abs) in achieved.items():
        deltas = deltas_by_proj[proj_key]
        assert len(deltas) == n, f"{proj_key}: {len(deltas)} rows, expected {n}"
        got_median = statistics.median(abs(d) for d in deltas)
        got_max = max(abs(d) for d in deltas)
        assert got_median <= median_abs + _HEADROOM_PP, (
            f"{proj_key} {what}: median |delta| {got_median:.2f}% (achieved before: {median_abs}%)")
        assert got_max <= max_abs + _HEADROOM_PP, (
            f"{proj_key} {what}: largest |delta| {got_max:.2f}% (achieved before: {max_abs}%)")


# ----- Tests --------------------------------------------------------------


@pytest.mark.parametrize("proj_key", sorted(_PROJ_FIXTURES))
def test_projectile_class_is_the_one_the_menu_names(proj_key: str) -> None:
    _cal, _wt, _wb, nation, proj, text = _PROJ_FIXTURES[proj_key]
    assert text in projectile_menu.menu_label(nation, proj)
    # the text really is this row's shell: calibre, Mark and Mod
    calibre, mark, mod = re.fullmatch(r"(\d+) / Mk (\d+) Mod (\d+)", proj_key).groups()
    named = re.fullmatch(rf"{calibre}-in Mk {mark}-(\d+)(?:-(\d+))?", text)
    assert named, text
    first, last = int(named.group(1)), int(named.group(2) or named.group(1))
    assert first <= int(mod) <= last


def test_brit_us_german_csv_loaded():
    assert CSV_PATH.exists(), f"missing {CSV_PATH}"
    rows = _load_rows()
    assert len(rows) == 30
    for r in rows:
        assert r["proj_key"] in _PROJ_FIXTURES, r["proj_key"]
        assert r["kernel"] in ("facehard", "m79apclc"), r["plate_label"]
        assert r["thickness_in"] is not None and r["impact_velocity_fps"] is not None
    assert sum(r["kernel"] == "facehard" for r in rows) == 19


def test_brit_us_german_kernels_track_published_NBL():
    """Predicted NBL against the F-formula column, per kernel and projectile."""
    rows = _load_rows()
    facehard: dict[str, list[float]] = {}
    m79_deltas: list[float] = []
    m79_vs_limit: list[float] = []
    m79_bounds_met: list[bool] = []
    print("\n=== Cross-national: predicted vs F-formula NBL and vs measured limit velocity ===")
    print(f"  {'gun / mod':<18}  {'plate':<22}  {'T':>5}  {'OB':>5}  {'F-NBL':>6}  "
          f"{'limit V':>10}  {'pred':>6}  {'d_F%':>7}  {'d_lim%':>7}  kernel")
    print("  " + "-" * 110)
    for r in rows:
        pred = _predict(r)
        d = _percent(pred, r["published_nbl_fps"])
        d_limit = _percent(pred, r["impact_velocity_fps"])
        if r["kernel"] == "facehard":
            facehard.setdefault(r["proj_key"], []).append(d)
        else:
            m79_deltas.append(d)
            if r["impact_velocity_bound"] is None:
                m79_vs_limit.append(d_limit)
            else:
                # "Under V": the plate's limit is below V.
                assert r["impact_velocity_bound"] == "under"
                m79_bounds_met.append(pred < r["impact_velocity_fps"])
        limit = f"{r['impact_velocity_bound'] or '':>5} {r['impact_velocity_fps']:.0f}"
        print(f"  {r['proj_key']:<18}  {r['plate_label']:<22}  {r['thickness_in']:>5.1f}  "
              f"{r['obliquity_deg']:>5.1f}  {r['published_nbl_fps']:>6.0f}  {limit:>10}  "
              f"{pred:>6.0f}  {d:>+7.2f}  {d_limit:>+7.2f}  {r['kernel']}")
    print()
    for proj_key, deltas in sorted(facehard.items()):
        print(f"  FACEHARD {proj_key:<17} (n={len(deltas)}): "
              f"median |d|={statistics.median(abs(d) for d in deltas):5.2f}%   "
              f"median signed={statistics.median(deltas):+5.2f}%   "
              f"range {min(deltas):+.2f} .. {max(deltas):+.2f}%")
    print(f"  M79APCLC, out of scope (n={len(m79_deltas)}): vs F-formula "
          f"median signed={statistics.median(m79_deltas):+5.2f}%;  vs measured limit "
          f"(n={len(m79_vs_limit)}) median={statistics.median(m79_vs_limit):+5.2f}%  "
          f"range {min(m79_vs_limit):+.2f} .. {max(m79_vs_limit):+.2f}%")

    _assert_achieved(facehard, _FACEHARD_VS_F_FORMULA, "vs F-formula NBL")
    assert len(m79_deltas) == 11
    n, median, low, high = _M79_VS_MEASURED_LIMIT
    assert len(m79_vs_limit) == n
    assert statistics.median(m79_vs_limit) == pytest.approx(median, abs=0.005)
    assert min(m79_vs_limit) == pytest.approx(low, abs=0.005)
    assert max(m79_vs_limit) == pytest.approx(high, abs=0.005)
    assert m79_bounds_met == [True, True]


def test_facehard_predictions_vs_measured_limit_velocity():
    """Predicted NBL against the limit velocity found for each plate."""
    two_sided: dict[str, list[float]] = {}
    one_sided: list[tuple[dict, float]] = []
    for r in _load_rows():
        if r["kernel"] != "facehard":
            continue
        pred = _predict(r)
        if r["impact_velocity_bound"] is None:
            two_sided.setdefault(r["proj_key"], []).append(_percent(pred, r["impact_velocity_fps"]))
        else:
            one_sided.append((r, pred))
    _assert_achieved(two_sided, _FACEHARD_VS_MEASURED_LIMIT, "vs measured limit velocity")
    # The one one-sided FACEHARD row: 14-in Mk 16 Mod 8 vs 10 in KC n/A, limit
    # "Under 1241" (a plate the source calls significantly inferior).  The
    # port predicts 1408 ft/sec, 13.5 % above that bound - a known miss.
    assert [(r["proj_key"], r["impact_velocity_bound"]) for r, _ in one_sided] == [
        ("14 / Mk 16 Mod 8", "under")]
    row, pred = one_sided[0]
    assert _percent(pred, row["impact_velocity_fps"]) <= 13.46 + _HEADROOM_PP
