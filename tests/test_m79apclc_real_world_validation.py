"""M79APCLC against measured limits of CAPPED Navy shells: outside the program.

M79APCLC computes for "PROJECTILES LIKE WWII U.S. ARMY 3-INCH M79 AP SHOT"
with "no AP cap, hood, or windscreen, and no explosive filler cavity"
(M79apclc.bas:3-4, 13-14). The limits compared here are capped U.S. Navy AP
shells of 12 to 18 inches. So this file is

  * NOT a check of the port - that is the comparison with M79apclc.exe
    (tests/test_m79_exe_corpus.py), and
  * NOT a check of the program inside its own scope - that is the 3-inch M79
    data of NPG Report 2-46 (tests/test_real_world_trials.py).

It measures what a user of this application gets when the program is run for
a capped naval shell on homogeneous plate, which is how the application uses
it most often (decks, turret roofs, Class B belts), and it pins the figures
the kernel quotes in its scope caution
(`alpheidae.calc.m79apclc.CAPPED_NAVY_AP_COMPARISON`).

Source: `Docs/test_validation_data/bhnFormulaVsNBLResults.csv` - Okun's
collation of Dr. A. V. Hershey's Naval Proving Ground index cards: U.S. Navy
large-calibre AP against Class B / STS plate. 86 rows; the 40 whose limit is a
one-sided bound (`>` / `<`, a single shot) are not used here, leaving 46
measured Navy Ballistic Limits.

How each row is run - as the application runs a U.S. Class B / STS plate:
total projectile weight, plate quality 1.00, 25 % elongation. The row's
Brinell hardness is NOT used (Okun's BHN correction belongs to another
program, HCWCALC, whose own prediction the CSV prints in `NBL (HCWC)`).

Run with `-s` to print the per-row table:

    $env:QT_QPA_PLATFORM = "offscreen"
    .venv\\Scripts\\python.exe -m pytest tests/test_m79apclc_real_world_validation.py -v -s
"""

from __future__ import annotations

import csv
import statistics
from pathlib import Path

import pytest

from alpheidae.calc.m79apclc import (
    CAPPED_NAVY_AP_COMPARISON,
    m79apclc_navy_ballistic_limit,
)

CSV_PATH = (
    Path(__file__).resolve().parents[1]
    / "Docs"
    / "test_validation_data"
    / "bhnFormulaVsNBLResults.csv"
)


# Projectile identifier prefix -> (calibre in, total weight lb). The Mods of
# one Mark share the Mark's standard weight (14-in Mk 16 1,500 lb; 16-in Mk 8
# 2,700 lb; 12-in Mk 18 1,140 lb); the 18-in Type B weight is the one the
# CSV's own comment gives.
_PROJECTILE_LOOKUP: tuple[tuple[str, float, float], ...] = (
    ("US Mk 16",        14.0, 1500.0),
    ("US Mk 8",         16.0, 2700.0),
    ("US Mk 18",        12.0, 1140.0),
    ("US Type B",       18.0, 3850.0),
    ("Br. Mk IBNT APC", 14.0, 1590.0),
)


def _resolve_projectile(identifier: str) -> tuple[float, float] | None:
    for prefix, cal, wt in _PROJECTILE_LOOKUP:
        if identifier.startswith(prefix):
            return cal, wt
    return None


def _parse_nbl(cell: str) -> float | None:
    """The limit, or None where the cell is a one-sided bound (`>` / `<`)."""
    s = cell.strip()
    if not s or s.startswith(">") or s.startswith("<"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _read_csv() -> list[dict[str, str]]:
    with CSV_PATH.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _load_rows() -> list[dict]:
    rows: list[dict] = []
    for raw in _read_csv():
        obs = _parse_nbl(raw["NBL (fps)"])
        if obs is None:
            continue
        cal, wt = _resolve_projectile(raw["Pro. Identifier"])  # every row resolves (tested)
        t = float(raw["T (inch)"])
        ob = float(raw["Obliq. (deg)"])
        predicted = m79apclc_navy_ballistic_limit(
            plate_thickness_in=t, diameter_in=cal, weight_lb=wt, obliquity_deg=ob,
            plate_quality_factor=1.0, pct_elongation=25.0,
        )
        rows.append({
            "projectile": raw["Pro. Identifier"],
            "diameter_in": cal,
            "weight_lb": wt,
            "thickness_in": t,
            "obliquity_deg": ob,
            "observed_nbl_fps": obs,
            "predicted_nbl_fps": predicted,
            "delta_pct": 100.0 * (predicted - obs) / obs,
            "hcwc_nbl_fps": _parse_nbl(raw.get("NBL (HCWC)", "")),
            "bhn_raw": raw.get("Hrdns (BHN)", "?").strip(),
        })
    return rows


_VALIDATION_ROWS = _load_rows()

# The data fall into two groups with nothing between them: plates of 0.64 to
# 1.34 calibers struck at 0 to 35.5 degrees, and plates of 0.37 to 0.52
# calibers struck at 49.8 to 64.6 degrees.
_LOW_OBLIQUITY = [r for r in _VALIDATION_ROWS if r["obliquity_deg"] <= 40.0]
_HIGH_OBLIQUITY = [r for r in _VALIDATION_ROWS if r["obliquity_deg"] > 40.0]


def test_dataset_is_the_one_described() -> None:
    raw = _read_csv()
    assert len(raw) == 86
    assert all(_resolve_projectile(r["Pro. Identifier"]) is not None for r in raw)
    assert sum(_parse_nbl(r["NBL (fps)"]) is None for r in raw) == 40
    assert len(_VALIDATION_ROWS) == 46
    assert {r["diameter_in"] for r in _VALIDATION_ROWS} == {12.0, 14.0, 16.0, 18.0}
    assert len(_LOW_OBLIQUITY) == 36 and len(_HIGH_OBLIQUITY) == 10
    assert (min(r["obliquity_deg"] for r in _LOW_OBLIQUITY),
            max(r["obliquity_deg"] for r in _LOW_OBLIQUITY)) == (0.0, 35.5)
    assert (min(r["obliquity_deg"] for r in _HIGH_OBLIQUITY),
            max(r["obliquity_deg"] for r in _HIGH_OBLIQUITY)) == (49.8, 64.6)

    def calibers(rows: list[dict]) -> tuple[float, float]:
        ratios = [r["thickness_in"] / r["diameter_in"] for r in rows]
        return round(min(ratios), 2), round(max(ratios), 2)

    assert calibers(_LOW_OBLIQUITY) == (0.64, 1.34)
    assert calibers(_HIGH_OBLIQUITY) == (0.37, 0.52)


def _group(rows: list[dict]) -> dict[str, float]:
    deltas = [r["delta_pct"] for r in rows]
    return {
        "n": len(deltas),
        "median": statistics.median(deltas),
        "min": min(deltas),
        "max": max(deltas),
        "ob_low": round(min(r["obliquity_deg"] for r in rows)),
        "ob_high": round(max(r["obliquity_deg"] for r in rows)),
    }


def test_kernel_caution_quotes_the_measured_differences() -> None:
    """The sentence the M79APCLC kernel shows for a capped shell is rebuilt
    here from the data; a change of the port, of the CSV or of the sentence
    that makes them disagree fails."""
    low, high = _group(_LOW_OBLIQUITY), _group(_HIGH_OBLIQUITY)
    assert low["median"] < 0 < high["median"]
    calibres = sorted({r["diameter_in"] for r in _VALIDATION_ROWS})
    rebuilt = (
        f"On {len(_VALIDATION_ROWS)} measured limits of capped U.S. Navy AP "
        f"({calibres[0]:g} to {calibres[-1]:g} in) against Class B plate, this "
        f"program's limit was a median {-low['median']:.1f} % BELOW the measured "
        f"one at {low['ob_low']}-{low['ob_high']}° obliquity ({low['n']} limits, "
        f"{low['min']:+.1f} % to {low['max']:+.1f} %) and a median "
        f"{high['median']:.1f} % ABOVE it at {high['ob_low']}-{high['ob_high']}° "
        f"({high['n']} limits, {high['min']:+.1f} % to {high['max']:+.1f} %)."
    )
    assert rebuilt == CAPPED_NAVY_AP_COMPARISON


def test_m79apclc_vs_measured_limits_of_capped_navy_ap() -> None:
    """The whole comparison, pinned. These are what the program gives for
    this out-of-scope use; they are not accuracy targets, and a change means
    the port or the data moved."""
    deltas = [r["delta_pct"] for r in _VALIDATION_ROWS]
    vs_hcwc = [
        100.0 * (r["predicted_nbl_fps"] - r["hcwc_nbl_fps"]) / r["hcwc_nbl_fps"]
        for r in _VALIDATION_ROWS if r["hcwc_nbl_fps"]
    ]

    print("\n=== M79APCLC vs measured limits of capped U.S. Navy AP on Class B ===")
    print(f"  source: {CSV_PATH.relative_to(CSV_PATH.parents[2])}")
    print("  run as the application runs it: total weight, QA = 1.00, PE = 25 %\n")
    print(
        f"  {'projectile':<22} {'T (in)':>7} {'OB (deg)':>9} "
        f"{'BHN':>4} {'measured':>9} {'M79':>6} {'HCWCALC':>8} "
        f"{'M79-meas %':>10} {'M79-HCWC %':>10}"
    )
    print("  " + "-" * 96)
    for r in _VALIDATION_ROWS:
        hcwc = r["hcwc_nbl_fps"]
        hcwc_text = f"{hcwc:>8.0f}" if hcwc else "     n/a"
        d_hcwc = (f"{100.0 * (r['predicted_nbl_fps'] - hcwc) / hcwc:>+10.2f}"
                  if hcwc else "       n/a")
        print(
            f"  {r['projectile']:<22} {r['thickness_in']:>7.2f} "
            f"{r['obliquity_deg']:>9.1f} {r['bhn_raw']:>4} "
            f"{r['observed_nbl_fps']:>9.0f} {r['predicted_nbl_fps']:>6.0f} {hcwc_text} "
            f"{r['delta_pct']:>+10.2f} {d_hcwc}"
        )
    print("  " + "-" * 96)
    median_abs = statistics.median(abs(d) for d in deltas)
    print(
        f"  vs MEASURED : n={len(deltas):>3}  median |d|={median_abs:5.2f}%  "
        f"mean |d|={statistics.mean(abs(d) for d in deltas):5.2f}%  "
        f"median signed={statistics.median(deltas):+5.2f}%"
    )
    print(
        f"  vs HCWCALC  : n={len(vs_hcwc):>3}  "
        f"median |d|={statistics.median(abs(d) for d in vs_hcwc):5.2f}%  "
        f"median signed={statistics.median(vs_hcwc):+5.2f}%"
    )

    assert len(deltas) == 46 and len(vs_hcwc) == 46
    assert median_abs == pytest.approx(6.72, abs=0.005)
    assert statistics.mean(abs(d) for d in deltas) == pytest.approx(7.33, abs=0.005)
    assert statistics.median(deltas) == pytest.approx(-5.44, abs=0.005)
    assert max(abs(d) for d in deltas) == pytest.approx(20.69, abs=0.005)
    # Below 40 degrees the program is low on 33 of 36 limits; above, high on 9 of 10.
    assert sum(r["delta_pct"] < 0 for r in _LOW_OBLIQUITY) == 33
    assert sum(r["delta_pct"] > 0 for r in _HIGH_OBLIQUITY) == 9
    # Against Okun's own program for this case (HCWCALC, as printed in the CSV).
    assert statistics.median(abs(d) for d in vs_hcwc) == pytest.approx(11.88, abs=0.005)
    assert statistics.median(vs_hcwc) == pytest.approx(-11.88, abs=0.005)
