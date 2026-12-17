"""Export brit_US_German cross-national validation: per-row CSV combining
the source data with predicted NBL from FACEHARD or M79APCLC and the
deltas vs the two reference columns of the source.

Run from the project root:

    .venv/Scripts/python.exe tools/export_brit_us_german_validation.py

Output: Docs/test_validation_data/brit_us_german_predictions_vs_published.csv

Adds these columns to the source rows:
  - predicted_NBL_fps        FACEHARD (dispatched Navy limit, VLMT) or M79APCLC
  - delta_vs_published_fps   signed, vs `NBL (fps)` - the F-formula value
  - delta_vs_published_pct   (Thompson 1931), not a measurement
  - delta_vs_impact_velocity_pct
                             signed, vs `Impact Velocity (fps)`, the limit
                             velocity found for the plate ('Under' = one-sided)
  - kernel_used              facehard / m79apclc
  - kernel_status            ok / kernel_error: ...
  - fh80_nation_index, fh80_projectile_index, fh80_armor_index
                             the FACEHARD classes used (facehard rows)
  - m79_armor_record         the shipped armor record whose plate quality and
                             elongation an m79apclc row is run with

The m79apclc rows are OUTSIDE that program (it models an uncapped solid shot,
M79apclc.bas:3-4, 13-14; these are capped Navy AP). They show what the
application gives when it is used that way: total weight, and the shipped
`US_STS_ClassB_WWII` record for every Class B plate ("best" and "average"
alike) or `DE_Wotan_Hart` for Wh.

Same dispatch + fixture rules as tests/test_brit_us_german_armor_validation.py:
the projectile classes are the U.S. menu entries that name each shell and
Mod (FH80SBM2.BAS:1337-1359) - 8-in Mk 21 Mod 3 = 19, Mod 5 = 20; 12-in
Mk 18 Mod 1 = 20; 14-in Mk 16 Mod 8 = 20. The striking velocity given to
FACEHARD is the row's limit velocity in whole ft/sec (the file has no
single shots); the N1-N4 rows do not depend on it.
"""

from __future__ import annotations

import csv
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from alpheidae.calc.facehard.armor_info import FH80ArmorIndex  # noqa: E402
from alpheidae.calc.facehard.nbl_pipeline import (  # noqa: E402
    FacehardInputs,
    compute_facehard_nbl_hbl,
)
from alpheidae.calc.kernels import pqf_apply  # noqa: E402
from alpheidae.calc.m79apclc import m79apclc_navy_ballistic_limit  # noqa: E402
from alpheidae.data.loader import load_all  # noqa: E402

DATA_DIR = HERE.parent / "Docs" / "test_validation_data"
INPUT_CSV = DATA_DIR / "brit_US_German_armor_tests.csv"
OUTPUT_CSV = DATA_DIR / "brit_us_german_predictions_vs_published.csv"

# Same fixtures as tests/test_brit_us_german_armor_validation.py:
# (caliber_in, total_weight_lb, body_weight_lb, nation, projectile class).
# Body weights: derived column of npg_3-47_table1_usn_ap_projectile_design_data.csv
# (NPG Report 3-47, Table I); none for the Mk 21 Mod 3, whose rows are M79APCLC
# rows. The classes are hard-capped, for which FACEHARD's limits do not use it.
_PROJ_FIXTURES = {
    "8 / Mk 21 Mod 3":  (8.0,   335.0, None,   1, 19),   # "8-in Mk 21-1-4"
    "8 / Mk 21 Mod 5":  (8.0,   335.0, 272.6,  1, 20),   # "8-in Mk 21-5"
    "12 / Mk 18 Mod 1": (12.0, 1140.0, 1002.3, 1, 20),   # "12-in Mk 18-1"
    "14 / Mk 16 Mod 8": (14.0, 1500.0, 1312.5, 1, 20),   # "14-in Mk 16-7-11"
}

NEW_COLUMNS = (
    "predicted_NBL_fps",
    "delta_vs_published_fps",
    "delta_vs_published_pct",
    "delta_vs_impact_velocity_pct",
    "kernel_used",
    "kernel_status",
    "fh80_nation_index",
    "fh80_projectile_index",
    "fh80_armor_index",
    "m79_armor_record",
)


def _parse_velocity(cell: str) -> float | None:
    """Strip 'Under '/'Over ' prefixes; None for unparseable cells."""
    s = (cell or "").replace("Under ", "").replace("Over ", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _proj_key(diameter: str, mod: str) -> str:
    return f"{diameter.strip()} / {mod.strip()}"


def _parse_thickness_in_from_desc(desc: str) -> float | None:
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*in", (desc or "").lower())
    return float(m.group(1)) if m else None


def _classify_plate(desc: str) -> tuple[str, int | None, float | str, str]:
    d = (desc or "").lower()
    is_best = "best plate" in d
    is_average = "average plate" in d
    if "class a" in d:
        idx = FH80ArmorIndex.WWII_CLA2 if is_best else FH80ArmorIndex.WWII_CLA
        label = "best" if is_best else ("average" if is_average else "ref")
        return "facehard", int(idx), 1.0, f"US Class A ({label})"
    if "kc n/a" in d:
        return "facehard", int(FH80ArmorIndex.KCNA_2), 1.0, "Krupp KC n/A"
    if "class b" in d:
        label = "best" if is_best else ("average" if is_average else "ref")
        return "m79apclc", None, "US_STS_ClassB_WWII", f"US Class B ({label})"
    if "wh" in d:
        return "m79apclc", None, "DE_Wotan_Hart", "Krupp Wh"
    return "unknown", None, 1.0, desc or ""


def main() -> int:
    if not INPUT_CSV.exists():
        print(f"missing input CSV: {INPUT_CSV}", file=sys.stderr)
        return 2

    deltas_by_kernel: dict[str, list[float]] = {"facehard": [], "m79apclc": []}
    armors = load_all().armors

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

        proj_key = _proj_key(raw.get("Projectile (inch)", ""), raw.get("Projectile Mod", ""))
        if proj_key not in _PROJ_FIXTURES:
            out["kernel_status"] = "unmodeled_projectile"
            rows_out.append(out)
            continue

        try:
            ob = float(raw["Obliquity (deg)"])
            pub_nbl = float(raw["NBL (fps)"])
        except (KeyError, ValueError):
            out["kernel_status"] = "bad_published_NBL"
            rows_out.append(out)
            continue

        t = _parse_thickness_in_from_desc(raw.get("Plate Description", ""))
        if t is None:
            out["kernel_status"] = "bad_thickness"
            rows_out.append(out)
            continue

        kernel, armor_idx, qa, _label = _classify_plate(raw.get("Plate Description", ""))
        if kernel == "unknown":
            out["kernel_status"] = "unrecognized_plate_type"
            rows_out.append(out)
            continue

        cal, total_w, body_w, nation, proj = _PROJ_FIXTURES[proj_key]
        limit_v = _parse_velocity(raw.get("Impact Velocity (fps)", ""))

        predicted: float | None = None
        if kernel == "facehard":
            out["fh80_nation_index"] = str(nation)
            out["fh80_projectile_index"] = str(proj)
            out["fh80_armor_index"] = str(armor_idx)
            try:
                if limit_v is None:
                    raise ValueError("row has no impact velocity to give FACEHARD")
                fout = compute_facehard_nbl_hbl(FacehardInputs(
                    armor=armor_idx, nation=nation, projectile_index=proj,
                    plate_thickness_in=t, diameter_in=cal,
                    weight_lb=total_w, body_weight_lb=body_w,
                    obliquity_deg=ob,
                    striking_velocity_fps=float(round(limit_v)),
                ))
                predicted = fout.vlmt_nbl_fps
            except Exception as exc:
                out["kernel_used"] = "facehard"
                out["kernel_status"] = f"kernel_error: {exc}"
                rows_out.append(out)
                continue
        elif kernel == "m79apclc":
            out["m79_armor_record"] = str(qa)
            try:
                armor = armors[qa]
                predicted = m79apclc_navy_ballistic_limit(
                    plate_thickness_in=t, diameter_in=cal, weight_lb=total_w,
                    obliquity_deg=ob,
                    plate_quality_factor=pqf_apply(t, armor.pqf_m79apclc),
                    pct_elongation=armor.pct_elongation * 100.0,
                )
            except Exception as exc:
                out["kernel_used"] = "m79apclc"
                out["kernel_status"] = f"kernel_error: {exc}"
                rows_out.append(out)
                continue

        out["predicted_NBL_fps"] = f"{predicted:.0f}"
        d = predicted - pub_nbl
        d_pct = 100 * d / pub_nbl
        out["delta_vs_published_fps"] = f"{d:+.0f}"
        out["delta_vs_published_pct"] = f"{d_pct:+.2f}"
        if limit_v is not None:
            out["delta_vs_impact_velocity_pct"] = f"{100 * (predicted - limit_v) / limit_v:+.2f}"
        out["kernel_used"] = kernel
        out["kernel_status"] = "ok"
        deltas_by_kernel[kernel].append(d_pct)
        rows_out.append(out)

    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=out_columns)
        writer.writeheader()
        writer.writerows(rows_out)

    print(f"Wrote {len(rows_out)} rows to {OUTPUT_CSV}")
    for kernel in ("facehard", "m79apclc"):
        deltas = deltas_by_kernel[kernel]
        if not deltas:
            print(f"  {kernel}: no rows")
            continue
        print(
            f"  {kernel:>9} (n={len(deltas):>2}): "
            f"median |d|={statistics.median(abs(d) for d in deltas):5.2f}%   "
            f"median signed={statistics.median(deltas):+5.2f}%"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
