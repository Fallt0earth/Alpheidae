"""M79APCLC vs real-world US Navy proving-ground test firings.

Source: `Docs/test_validation_data/bhnFormulaVsNBLResults.csv` — Okun's
collation of US Navy Class B / STS plate-firing tests against multiple
US heavy AP projectiles (Mk 16 14\", Mk 8 16\", Mk 18 12\", Type B 18\")
plus one British Mk IBNT 14\" APC entry. Each row records the observed
NBL from a live firing.

This is a *real-world* validation, not a port-fidelity check:

  * The kernel runs at QA=1.0 / PE=25% (reference STS baseline) — it does
    NOT consume the per-row BHN to compute a hardness-corrected QA, since
    that BHN-to-QA mapping is the subject of Okun's "BHN Formula" paper
    and is out of v1 scope. So we expect deviations to be largest where
    the row's BHN is far from the ~210 STS baseline.
  * `?` BHN rows are kept (we use the same QA=1.0 default).
  * Rows whose observed NBL is a bound (`>` / `<`, single-shot result)
    are skipped — they tell you only one side of the limit.
  * Rows whose projectile identifier doesn't map to a known US/UK heavy
    AP geometry are skipped (none in the current corpus).

Run from the project root in PowerShell:

    $env:QT_QPA_PLATFORM = "offscreen"
    .venv\\Scripts\\python.exe -m pytest tests/test_m79apclc_real_world_validation.py -v -s

The `-s` flag is the important one — it disables pytest's stdout capture
so the per-row delta table prints directly to your terminal.
"""

from __future__ import annotations

import csv
import statistics
from pathlib import Path

import pytest

from alpheidae.calc.m79apclc import m79apclc_navy_ballistic_limit

CSV_PATH = (
    Path(__file__).resolve().parents[1]
    / "Docs"
    / "test_validation_data"
    / "bhnFormulaVsNBLResults.csv"
)


# Map projectile identifier prefix → (caliber_in, shell_weight_lb).
# All Mk 16 variants (-2/-3/-4/-7/-8/-9/-10/-7+) are heat-treatment
# revisions of the same 1500-lb 14"/50 AP shell; same for Mk 8 variants
# of the 16"/50 AP Mk 8.
_PROJECTILE_LOOKUP: tuple[tuple[str, float, float], ...] = (
    ("US Mk 16",        14.0, 1500.0),  # US 14"/50 AP Mk 16 family
    ("US Mk 8",         16.0, 2700.0),  # US 16"/50 AP Mk 8 family (Iowa)
    ("US Mk 18",        12.0, 1140.0),  # US 12"/50 AP Mk 18 (Alaska CB)
    ("US Type B",       18.0, 3850.0),  # US 18" AP — weight per CSV row 82 comment
    ("Br. Mk IBNT APC", 14.0, 1590.0),  # KGV/Hood-class British 14" APC
)


def _resolve_projectile(identifier: str) -> tuple[float, float] | None:
    for prefix, cal, wt in _PROJECTILE_LOOKUP:
        if identifier.startswith(prefix):
            return cal, wt
    return None


def _parse_nbl(cell: str) -> float | None:
    """Return float NBL or None if the cell is a single-shot bound (>/<)."""
    s = cell.strip()
    if not s or s.startswith(">") or s.startswith("<"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _load_rows() -> list[dict]:
    rows: list[dict] = []
    with CSV_PATH.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for raw in reader:
            obs = _parse_nbl(raw["NBL (fps)"])
            if obs is None:
                continue
            proj = _resolve_projectile(raw["Pro. Identifier"])
            if proj is None:
                continue
            try:
                t = float(raw["T (inch)"])
                ob = float(raw["Obliq. (deg)"])
            except (ValueError, KeyError):
                continue
            cal, wt = proj
            rows.append({
                "label": (
                    f"{raw['Pro. Identifier']:<22} "
                    f"T={t:>5.2f}\" OB={ob:>5.1f}deg"
                ),
                "projectile": raw["Pro. Identifier"],
                "diameter_in": cal,
                "weight_lb": wt,
                "thickness_in": t,
                "obliquity_deg": ob,
                "observed_nbl_fps": obs,
                "hcwc_nbl_fps": _parse_nbl(raw.get("NBL (HCWC)", "")),
                "bhn_raw": raw.get("Hrdns (BHN)", "?").strip(),
            })
    return rows


_VALIDATION_ROWS = _load_rows()


def test_m79apclc_validation_data_loaded():
    """Sanity: the CSV is present and produces at least 30 valid rows."""
    assert len(_VALIDATION_ROWS) >= 30, (
        f"Only {len(_VALIDATION_ROWS)} validation rows loaded from {CSV_PATH}; "
        "check the CSV path or _resolve_projectile()."
    )


def test_m79apclc_real_world_nbl_envelope():
    """Predict NBL for each real-world test row at QA=1.0/PE=25 and compare.

    Asserts:
      - Median |delta| < 15% across the corpus
      - No single row exceeds 40% delta (smoke check against pathological cases)

    The per-row table is printed via `print()` — invoke pytest with `-s`
    to see it (`pytest -v -s tests/test_m79apclc_real_world_validation.py`).
    """
    deltas_pct: list[float] = []
    deltas_vs_hcwc_pct: list[float] = []
    pathological: list[tuple[str, float]] = []

    print("\n=== M79APCLC predictions vs real-world Class B firings ===")
    print(f"  source: {CSV_PATH.relative_to(CSV_PATH.parents[2])}")
    print(f"  defaults: QA=1.00 (reference STS), PE=25%\n")
    print(
        f"  {'projectile':<22} {'T (in)':>7} {'OB (deg)':>9} "
        f"{'BHN':>4} {'observed':>9} {'us':>6} {'okun-HCWC':>10} "
        f"{'us-vs-obs%':>10} {'us-vs-HCWC%':>11}"
    )
    print("  " + "-" * 100)

    for r in _VALIDATION_ROWS:
        predicted = m79apclc_navy_ballistic_limit(
            plate_thickness_in=r["thickness_in"],
            diameter_in=r["diameter_in"],
            weight_lb=r["weight_lb"],
            obliquity_deg=r["obliquity_deg"],
            plate_quality_factor=1.0,
            pct_elongation=25.0,
        )
        observed = r["observed_nbl_fps"]
        d_obs = 100 * (predicted - observed) / observed
        deltas_pct.append(d_obs)
        if abs(d_obs) > 40.0:
            pathological.append((r["label"], d_obs))

        hcwc = r["hcwc_nbl_fps"]
        d_hcwc_str = "       n/a"
        if hcwc is not None and hcwc > 0:
            d_hcwc = 100 * (predicted - hcwc) / hcwc
            deltas_vs_hcwc_pct.append(d_hcwc)
            d_hcwc_str = f"{d_hcwc:>+10.2f}"

        hcwc_str = f"{hcwc:>10.0f}" if hcwc is not None else "       n/a"
        print(
            f"  {r['projectile']:<22} {r['thickness_in']:>7.2f} "
            f"{r['obliquity_deg']:>9.1f} {r['bhn_raw']:>4} "
            f"{observed:>9.0f} {predicted:>6.0f} {hcwc_str} "
            f"{d_obs:>+10.2f} {d_hcwc_str}"
        )

    print("  " + "-" * 100)
    median_abs = statistics.median(abs(d) for d in deltas_pct)
    mean_abs = statistics.mean(abs(d) for d in deltas_pct)
    median_signed = statistics.median(deltas_pct)
    print(
        f"  vs OBSERVED  : n={len(deltas_pct):>3}  "
        f"median |delta|={median_abs:5.2f}%  "
        f"mean |delta|={mean_abs:5.2f}%  "
        f"median signed delta={median_signed:+5.2f}%"
    )
    if deltas_vs_hcwc_pct:
        median_abs_hcwc = statistics.median(abs(d) for d in deltas_vs_hcwc_pct)
        mean_abs_hcwc = statistics.mean(abs(d) for d in deltas_vs_hcwc_pct)
        median_signed_hcwc = statistics.median(deltas_vs_hcwc_pct)
        print(
            f"  vs OKUN HCWC : n={len(deltas_vs_hcwc_pct):>3}  "
            f"median |delta|={median_abs_hcwc:5.2f}%  "
            f"mean |delta|={mean_abs_hcwc:5.2f}%  "
            f"median signed delta={median_signed_hcwc:+5.2f}%"
        )

    if pathological:
        print(f"\n  Rows exceeding ±40% delta vs observed (n={len(pathological)}):")
        for label, d in pathological:
            print(f"    {label}  delta={d:+.1f}%")

    # Asserts: tolerant envelope reflecting that we're using QA=1.0 against
    # a population of plates with varying BHN (~178-245). Tightening these
    # would require modeling the BHN -> QA mapping.
    assert median_abs < 15.0, (
        f"median absolute delta vs observed {median_abs:.1f}% exceeds 15% — "
        "either the kernel regressed, the projectile-weight lookup is wrong, "
        "or the validation envelope needs revisiting."
    )
    assert not pathological, (
        f"{len(pathological)} row(s) exceed ±40% delta vs observed; "
        "investigate before relaxing the threshold."
    )
