"""Combine the bhnFormulaVsNBLResults source CSV with our M79APCLC
predictions and the per-row error, write the result as a sibling CSV.

Run from the project root:

    .venv/Scripts/python.exe tools/export_m79apclc_validation.py

Output: Docs/test_validation_data/m79apclc_predictions_vs_observed.csv

Every original column is preserved verbatim; six new columns appended:
  - our_NBL_fps          (M79APCLC prediction at QA=1.00, PE=25%)
  - delta_vs_observed_fps  / delta_vs_observed_pct
  - delta_vs_HCWC_fps      / delta_vs_HCWC_pct
  - prediction_status    (`ok`, `proj_not_modeled`, `bad_thickness`, ...)

Rows whose projectile or geometry isn't modelable get a blank prediction
and a status code instead of a hard skip — this keeps the output in 1:1
correspondence with the input so a side-by-side diff is trivial.
"""

from __future__ import annotations

import csv
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from alpheidae.calc.m79apclc import m79apclc_navy_ballistic_limit  # noqa: E402

INPUT_CSV = (
    HERE.parent
    / "Docs" / "test_validation_data" / "bhnFormulaVsNBLResults.csv"
)
OUTPUT_CSV = (
    HERE.parent
    / "Docs" / "test_validation_data" / "m79apclc_predictions_vs_observed.csv"
)

# Same projectile lookup as the unit test — kept duplicated rather than
# imported so this script is freestanding (CSV exports often outlive their
# test-suite siblings).
_PROJECTILE_LOOKUP: tuple[tuple[str, float, float], ...] = (
    ("US Mk 16",        14.0, 1500.0),
    ("US Mk 8",         16.0, 2700.0),
    ("US Mk 18",        12.0, 1140.0),
    ("US Type B",       18.0, 3850.0),
    ("Br. Mk IBNT APC", 14.0, 1590.0),
)

NEW_COLUMNS = (
    "our_NBL_fps",
    "delta_vs_observed_fps",
    "delta_vs_observed_pct",
    "delta_vs_HCWC_fps",
    "delta_vs_HCWC_pct",
    "prediction_status",
)


def _resolve_projectile(identifier: str) -> tuple[float, float] | None:
    for prefix, cal, wt in _PROJECTILE_LOOKUP:
        if identifier.startswith(prefix):
            return cal, wt
    return None


def _parse_nbl(cell: str) -> tuple[float | None, str]:
    """Return (value, modifier) where modifier is '', '>', or '<'."""
    s = (cell or "").strip()
    if not s:
        return None, ""
    if s.startswith(">"):
        try:
            return float(s[1:].strip()), ">"
        except ValueError:
            return None, ""
    if s.startswith("<"):
        try:
            return float(s[1:].strip()), "<"
        except ValueError:
            return None, ""
    try:
        return float(s), ""
    except ValueError:
        return None, ""


def main() -> int:
    if not INPUT_CSV.exists():
        print(f"input CSV not found: {INPUT_CSV}", file=sys.stderr)
        return 2

    deltas_obs: list[float] = []
    deltas_hcwc: list[float] = []

    with INPUT_CSV.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        in_columns = list(reader.fieldnames or [])
        rows_in = list(reader)

    out_columns = in_columns + list(NEW_COLUMNS)
    rows_out: list[dict[str, str]] = []

    for raw in rows_in:
        out = dict(raw)
        for col in NEW_COLUMNS:
            out[col] = ""

        proj = _resolve_projectile(raw.get("Pro. Identifier", ""))
        if proj is None:
            out["prediction_status"] = "proj_not_modeled"
            rows_out.append(out)
            continue

        try:
            t = float(raw["T (inch)"])
            ob = float(raw["Obliq. (deg)"])
        except (ValueError, KeyError):
            out["prediction_status"] = "bad_geometry"
            rows_out.append(out)
            continue

        cal, wt = proj
        try:
            predicted = m79apclc_navy_ballistic_limit(
                plate_thickness_in=t,
                diameter_in=cal,
                weight_lb=wt,
                obliquity_deg=ob,
                plate_quality_factor=1.0,
                pct_elongation=25.0,
            )
        except Exception as exc:  # noqa: BLE001
            out["prediction_status"] = f"kernel_error: {exc}"
            rows_out.append(out)
            continue

        out["our_NBL_fps"] = f"{predicted:.0f}"

        observed, obs_mod = _parse_nbl(raw.get("NBL (fps)", ""))
        if observed is not None and observed > 0:
            d = predicted - observed
            d_pct = 100 * d / observed
            out["delta_vs_observed_fps"] = f"{d:+.0f}"
            out["delta_vs_observed_pct"] = f"{d_pct:+.2f}"
            if not obs_mod:  # only count rows with definite NBL in stats
                deltas_obs.append(d_pct)

        hcwc, hcwc_mod = _parse_nbl(raw.get("NBL (HCWC)", ""))
        if hcwc is not None and hcwc > 0:
            d = predicted - hcwc
            d_pct = 100 * d / hcwc
            out["delta_vs_HCWC_fps"] = f"{d:+.0f}"
            out["delta_vs_HCWC_pct"] = f"{d_pct:+.2f}"
            if not hcwc_mod:
                deltas_hcwc.append(d_pct)

        out["prediction_status"] = "ok"
        rows_out.append(out)

    # Use newline='' + lineterminator so Excel doesn't double-space on Windows
    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=out_columns)
        writer.writeheader()
        writer.writerows(rows_out)

    print(f"Wrote {len(rows_out)} rows to {OUTPUT_CSV}")

    def _summary(label: str, deltas: list[float]) -> None:
        if not deltas:
            print(f"  {label}: no rows with definite NBL to compare against")
            return
        median_abs = statistics.median(abs(d) for d in deltas)
        mean_abs = statistics.mean(abs(d) for d in deltas)
        median_signed = statistics.median(deltas)
        print(
            f"  {label} (n={len(deltas):>3}): "
            f"median |delta|={median_abs:5.2f}%   "
            f"mean |delta|={mean_abs:5.2f}%   "
            f"median signed={median_signed:+5.2f}%"
        )

    print()
    _summary("vs OBSERVED real-world NBL", deltas_obs)
    _summary("vs OKUN HCWC prediction  ", deltas_hcwc)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
