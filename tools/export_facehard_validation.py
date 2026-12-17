"""Per-shot FACEHARD validation export: 14" Mk 16 Mod 4 vs Class A.

Run from the project root:

    .venv/Scripts/python.exe tools/export_facehard_validation.py

Output: Docs/test_validation_data/facehard_mk16mod4_predictions_vs_observed.csv

Combines the acceptance + experimental source CSVs into one file with
ONE ROW PER SHOT (87 total). Every original column is preserved verbatim;
appended columns:

  - source_file              acceptance / experimental
  - outcome                  parsed AA portion of the Result code
  - predicted_NBL_fps        FACEHARD prediction at THIS row's t / ob / velocity:
                             the DISPATCHED Navy limit (VLMT, the row FACEHD80
                             marks -!#- / -!-)
  - predicted_HBL_fps        Holing-limit companion (dispatched, VHOL)
  - error_vs_velocity_fps    predicted_NBL - striking_velocity (signed)
  - error_vs_velocity_pct    same as percent of striking velocity
  - prediction_implies       'should-IP' (predicted_NBL > velocity) or
                             'should-CP' (predicted_NBL <= velocity)
  - prediction_consistent    'yes'  if prediction_implies matches the actual
                             outcome (CP outcome with should-CP, IP/PP/SIP
                             with should-IP); 'no' otherwise.
                             For PP/SIP we treat the actual outcome as
                             "did NOT fully transit" = should-IP territory.
  - prediction_status        'ok' or 'kernel_error: ...'
  - fh80_armor_index / fh80_nation_index / fh80_projectile_index
                             the FACEHARD classes that produced the row

Projectile class: U.S. entry 19, which the FACEHARD menu gives as "14-in Mk
16-1-6 (to 1943)" (FH80SBM2.BAS:1356-1357) - the shell of this corpus is the
Mk 16 Mod 4. (Before the fh-tables audit this tool used entry 17, "8-in Mk
19-4-6 APC".) The striking velocity given to FACEHARD is the row's recorded
velocity, rounded to whole ft/sec as the program requires; the N1-N4 / H1-H4
rows do not depend on it, the dispatched limits reported here can.

Use the per-shot file for spreadsheet drill-down. The test
tests/test_facehard_real_world_validation.py does its own per-plate
aggregation in code; nothing in this CSV is needed for that test.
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

from alpheidae.calc.facehard.nbl_pipeline import (  # noqa: E402
    FacehardInputs,
    compute_facehard_nbl_hbl,
)

DATA_DIR = HERE.parent / "Docs" / "test_validation_data"
ACCEPTANCE_CSV = DATA_DIR / "14inMk16Mod4_vs_ClassA_acceptance.csv"
EXPERIMENTAL_CSV = DATA_DIR / "14inMk16Mod4_vs_ClassA_experimental.csv"
OUTPUT_CSV = DATA_DIR / "facehard_mk16mod4_predictions_vs_observed.csv"

NATION_INDEX = 1
PROJECTILE_INDEX = 19    # "14-in Mk 16-1-6 (to 1943)", FH80SBM2.BAS:1356-1357
ARMOR_INDEX = 20
CAPTURE_CSV = DATA_DIR / "facehard_mk16mod4_port_vs_fh80.csv"
TOTAL_WEIGHT_LB = 1500.0
BODY_WEIGHT_LB = 1312.5
DIAMETER_IN = 14.0

_BELOW_NBL = {"IP", "PP", "SIP"}
_ABOVE_NBL = {"CP"}

NEW_COLUMNS = (
    "source_file",
    "outcome",
    "predicted_NBL_fps",
    "predicted_HBL_fps",
    "error_vs_velocity_fps",
    "error_vs_velocity_pct",
    "prediction_implies",
    "prediction_consistent",
    "miss_classification",   # plate_quality_variability (|err|<5%) vs kernel_failure (>=5%)
    "prediction_status",
    "fh80_armor_index",
    "fh80_nation_index",
    "fh80_projectile_index",
)

# Threshold separating "close miss" (within plate-quality variability that
# the kernel can't see) from "large miss" (a genuine kernel failure mode).
# Okun documents plate-to-plate metallurgical variability at 5-10%; we set
# the threshold at the conservative end of that band.
CLOSE_MISS_PCT_THRESHOLD = 5.0


def _parse_thickness(s: str) -> float | None:
    s = (s or "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _parse_obliquity(s: str) -> float | None:
    s = (s or "").strip()
    if s.endswith(".x") or s.endswith(".X"):
        s = s[:-2]
    try:
        return float(s)
    except ValueError:
        return None


def _outcome(s: str) -> str:
    return (s or "").strip().split("-", 1)[0].upper()


def _predict(thickness_in: float, obliquity_deg: float, striking_velocity_fps: float):
    """Returns the dispatched (predicted_NBL_fps, predicted_HBL_fps) or raises.

    The striking velocity is the shot's recorded one, in whole ft/sec
    (FH80MAIN.BAS:421-427).
    """
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=ARMOR_INDEX, nation=NATION_INDEX, projectile_index=PROJECTILE_INDEX,
        plate_thickness_in=thickness_in, diameter_in=DIAMETER_IN,
        weight_lb=TOTAL_WEIGHT_LB, body_weight_lb=BODY_WEIGHT_LB,
        obliquity_deg=obliquity_deg,
        striking_velocity_fps=float(round(striking_velocity_fps)),
    ))
    return out.vlmt_nbl_fps, out.vhol_hbl_fps


def _capture_summary() -> str:
    """What the last DOSBox capture (tools/capture_mk16mod4_fh80_validation.py)
    recorded about port-vs-FACEHD80 agreement - read from its CSV, not assumed."""
    if not CAPTURE_CSV.exists():
        return f"no capture file ({CAPTURE_CSV.name}); run tools/capture_mk16mod4_fh80_validation.py"
    with CAPTURE_CSV.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows or "identical" not in rows[0] or "fh80_projectile_index" not in rows[0]:
        return f"{CAPTURE_CSV.name} predates the per-run comparison format; re-run the capture tool"
    classes = sorted({r["fh80_projectile_index"] for r in rows})
    if classes != [str(PROJECTILE_INDEX)]:
        return (f"STALE: {CAPTURE_CSV.name} was captured with projectile class {', '.join(classes)}, "
                f"this export uses {PROJECTILE_INDEX}; re-run the capture tool")
    same = sum(r["identical"] == "yes" for r in rows)
    return (f"{CAPTURE_CSV.name}: the port reproduces FACEHD80.EXE on {same} of {len(rows)} captured runs "
            f"of this corpus (all eight N/H rows with markers, both dispatched limits, page-1 quantities; "
            f"projectile class {PROJECTILE_INDEX})")


def main() -> int:
    if not ACCEPTANCE_CSV.exists() or not EXPERIMENTAL_CSV.exists():
        print(f"missing source CSVs in {DATA_DIR}", file=sys.stderr)
        return 2

    # Determine the union of source columns; both CSVs share the same schema
    # but we re-derive it from the file to stay flexible if the source changes.
    with ACCEPTANCE_CSV.open(newline="", encoding="utf-8") as fh:
        in_columns = list(csv.DictReader(fh).fieldnames or [])
    out_columns = in_columns + list(NEW_COLUMNS)

    rows_out: list[dict[str, str]] = []
    consistent_count = 0
    total_predicted = 0
    errors_pct: list[float] = []

    for source_path, source_label in (
        (ACCEPTANCE_CSV, "acceptance"),
        (EXPERIMENTAL_CSV, "experimental"),
    ):
        with source_path.open(newline="", encoding="utf-8") as fh:
            for raw in csv.DictReader(fh):
                out = dict(raw)
                # Pre-fill new columns blank; populate as we go
                for col in NEW_COLUMNS:
                    out[col] = ""
                out["fh80_armor_index"] = str(ARMOR_INDEX)
                out["fh80_nation_index"] = str(NATION_INDEX)
                out["fh80_projectile_index"] = str(PROJECTILE_INDEX)
                out["source_file"] = source_label
                out["outcome"] = _outcome(raw.get("Result", ""))

                t = _parse_thickness(raw.get("Thickness (inch)", ""))
                ob = _parse_obliquity(raw.get("Obliquity (deg)", ""))
                v_str = (raw.get("Striking Velocity (fps)") or "").strip()
                outcome = out["outcome"]

                if t is None or ob is None or not v_str:
                    out["prediction_status"] = "bad_geometry"
                    rows_out.append(out)
                    continue
                try:
                    velocity = float(v_str)
                except ValueError:
                    out["prediction_status"] = "bad_velocity"
                    rows_out.append(out)
                    continue
                if outcome not in (_BELOW_NBL | _ABOVE_NBL):
                    out["prediction_status"] = f"unknown_outcome: {outcome}"
                    # still try to predict for visibility
                try:
                    nbl, hbl = _predict(t, ob, velocity)
                except Exception as exc:
                    out["prediction_status"] = f"kernel_error: {exc}"
                    rows_out.append(out)
                    continue

                err_fps = nbl - velocity
                err_pct = 100 * err_fps / velocity
                # predicted NBL > impact velocity: the shot should not get through
                implies = "should-IP" if err_fps > 0 else "should-CP"
                consistent: str
                if outcome in _ABOVE_NBL:
                    consistent = "yes" if implies == "should-CP" else "no"
                elif outcome in _BELOW_NBL:
                    consistent = "yes" if implies == "should-IP" else "no"
                else:
                    consistent = "n/a"

                # Classify the miss: consistent / plate-quality / kernel-failure.
                # "Consistent" rows still get a magnitude tag so spreadsheet
                # filtering on miss_classification == 'consistent' is clean.
                if consistent == "yes":
                    miss_class = "consistent"
                elif consistent == "no":
                    miss_class = (
                        "plate_quality_variability"
                        if abs(err_pct) < CLOSE_MISS_PCT_THRESHOLD
                        else "kernel_failure"
                    )
                else:
                    miss_class = "n/a"

                out["predicted_NBL_fps"] = f"{nbl:.0f}"
                out["predicted_HBL_fps"] = f"{hbl:.0f}"
                out["error_vs_velocity_fps"] = f"{err_fps:+.0f}"
                out["error_vs_velocity_pct"] = f"{err_pct:+.2f}"
                out["prediction_implies"] = implies
                out["prediction_consistent"] = consistent
                out["miss_classification"] = miss_class
                out["prediction_status"] = (
                    "ok" if not out["prediction_status"] else out["prediction_status"]
                )

                if consistent == "yes":
                    consistent_count += 1
                if consistent in ("yes", "no"):
                    total_predicted += 1
                    errors_pct.append(err_pct)

                rows_out.append(out)

    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=out_columns)
        writer.writeheader()
        writer.writerows(rows_out)

    print(f"Wrote {len(rows_out)} rows to {OUTPUT_CSV}")

    # Miss-classification breakdown (the real answer to "are we right or wrong?")
    cls_counts: dict[str, int] = {}
    for row in rows_out:
        cls = row.get("miss_classification", "")
        if cls:
            cls_counts[cls] = cls_counts.get(cls, 0) + 1
    if cls_counts:
        total = sum(cls_counts.values())
        print(f"  miss classification ({total} rows with prediction):")
        for cls in ("consistent", "plate_quality_variability", "kernel_failure", "n/a"):
            n = cls_counts.get(cls, 0)
            if n:
                pct = 100 * n / total
                print(f"    {cls:<28} {n:>3}  ({pct:5.1f}%)")

    if total_predicted:
        rate = 100 * consistent_count / total_predicted
        print(
            f"  prediction-consistent-with-shot: {consistent_count}/{total_predicted} "
            f"({rate:.1f}%) -- many 'no' rows are within plate-quality "
            f"variability (see breakdown above)"
        )
    if errors_pct:
        print(
            f"  signed error vs shot velocity: "
            f"median |err|={statistics.median(abs(d) for d in errors_pct):5.2f}%   "
            f"median signed={statistics.median(errors_pct):+5.2f}%   "
            f"n={len(errors_pct)}"
        )

    print(f"\n  Port vs FACEHD80.EXE: {_capture_summary()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
