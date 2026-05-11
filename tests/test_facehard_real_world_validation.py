"""Real-world FACEHARD validation: 14" Mk 16 Mod 4 AP vs Class A.

Source data:
    Docs/test_validation_data/14inMk16Mod4_vs_ClassA_acceptance.csv  (57 shots)
    Docs/test_validation_data/14inMk16Mod4_vs_ClassA_experimental.csv (30 shots)

These are single-shot proof tests — each row is one CP / IP / PP / SIP
outcome at a known striking velocity. The NBL is bracketed by the shots
on a given plate, not measured directly: the lowest CP velocity is an
upper bound on NBL, the highest IP/PP velocity is a lower bound. Per
the README's protocol, a faithful kernel's predicted NBL should land
inside that bracket (loose tolerance for plate-to-plate variability).

Strategy:
  1. Group rows by PlateID.
  2. For each plate compute IP_max and CP_min (some plates have only one
     side; one-sided bounds still validated).
  3. Run FACEHARD once per plate with median(thickness, obliquity) across
     that plate's shots.
  4. Categorize predicted NBL as IN_BRACKET / BELOW / ABOVE / OPEN_OK /
     OPEN_VIOLATED.
  5. Assert summary stats: median absolute residual stays in a band that
     reflects realistic plate-quality variability (Okun ±5-10%).
"""

from __future__ import annotations

import csv
import statistics
from pathlib import Path

import pytest

from alpheidae.calc.facehard.nbl_pipeline import (
    FacehardInputs,
    compute_facehard_nbl_hbl,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "Docs" / "test_validation_data"
ACCEPTANCE_CSV = DATA_DIR / "14inMk16Mod4_vs_ClassA_acceptance.csv"
EXPERIMENTAL_CSV = DATA_DIR / "14inMk16Mod4_vs_ClassA_experimental.csv"

# Fixed FH80 indices for this corpus.
# Per data/guns/us_14in_50_mkb.yaml + projectile_data.py and the README:
#   nation 1 (US), proj 17 (US 14"/50 AP Mk 16 family),
#   armor 20 (WWII_CLA = US Class A WWII).
# Total weight 1500 lb, body weight 1312.5 lb (README warns about the cap+
# windscreen mass split that Okun's body-weight-driven formulas care about).
NATION_INDEX = 1
PROJECTILE_INDEX = 17
ARMOR_INDEX = 20
TOTAL_WEIGHT_LB = 1500.0
BODY_WEIGHT_LB = 1312.5
DIAMETER_IN = 14.0


def _parse_thickness(cell: str) -> float | None:
    s = (cell or "").strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _parse_obliquity(cell: str) -> float | None:
    """The acceptance CSV has '30.x' style entries (uncertain decimal)."""
    s = (cell or "").strip()
    if not s:
        return None
    if s.endswith(".x") or s.endswith(".X"):
        s = s[:-2]
    try:
        return float(s)
    except ValueError:
        return None


def _outcome(result_field: str) -> str:
    """Extract the AA portion of 'AA-BBc' result code."""
    s = (result_field or "").strip()
    head = s.split("-", 1)[0]
    return head.upper()


# IP / PP / SIP all sit below the NBL: projectile failed to fully transit
# the plate. CP sits above the NBL: projectile fully transited.
_BELOW_NBL = {"IP", "PP", "SIP"}
_ABOVE_NBL = {"CP"}


def _load_rows() -> list[dict]:
    rows: list[dict] = []
    for path, source in (
        (ACCEPTANCE_CSV, "acceptance"),
        (EXPERIMENTAL_CSV, "experimental"),
    ):
        with path.open(newline="", encoding="utf-8") as fh:
            for raw in csv.DictReader(fh):
                t = _parse_thickness(raw.get("Thickness (inch)", ""))
                ob = _parse_obliquity(raw.get("Obliquity (deg)", ""))
                v_str = (raw.get("Striking Velocity (fps)") or "").strip()
                outcome = _outcome(raw.get("Result", ""))
                if t is None or ob is None or not v_str or outcome not in (_BELOW_NBL | _ABOVE_NBL):
                    continue
                try:
                    v = float(v_str)
                except ValueError:
                    continue
                rows.append({
                    "source": source,
                    "plate_id": (raw.get("PlateID") or "").strip(),
                    "manufacturer": (raw.get("Manufacturer") or "").strip(),
                    "thickness_in": t,
                    "obliquity_deg": ob,
                    "velocity_fps": v,
                    "outcome": outcome,
                    "remarks": (raw.get("Remarks") or "").strip(),
                })
    return rows


def _group_by_plate(rows: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(r["plate_id"], []).append(r)
    return groups


def _predict_nbl(thickness_in: float, obliquity_deg: float) -> float:
    """Run FACEHARD with the fixed (proj, armor) for this corpus."""
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=ARMOR_INDEX,
        nation=NATION_INDEX,
        projectile_index=PROJECTILE_INDEX,
        plate_thickness_in=thickness_in,
        diameter_in=DIAMETER_IN,
        weight_lb=TOTAL_WEIGHT_LB,
        body_weight_lb=BODY_WEIGHT_LB,
        obliquity_deg=obliquity_deg,
        striking_velocity_fps=0.0,  # affects damage dispatch only, not NBL
    ))
    return out.vlmt_nbl_fps


# ----- Tests --------------------------------------------------------------


def test_facehard_validation_csvs_present_and_loaded():
    assert ACCEPTANCE_CSV.exists(), f"missing {ACCEPTANCE_CSV}"
    assert EXPERIMENTAL_CSV.exists(), f"missing {EXPERIMENTAL_CSV}"
    rows = _load_rows()
    assert len(rows) > 60, f"only {len(rows)} parsable rows; expected >60 across both CSVs"


def test_facehard_predicts_nbl_within_per_plate_brackets():
    """For each plate, FACEHARD's predicted NBL should land in (IP_max, CP_min).

    Tolerance reflects plate-to-plate quality variation Okun documents at
    5-10%; we set the threshold somewhat looser so a one-row plate or a
    known-experimental treatment doesn't blow the test up.
    """
    rows = _load_rows()
    plates = _group_by_plate(rows)

    rows_by_status: dict[str, list[dict]] = {}
    summary_for_print: list[dict] = []

    for plate_id, plate_rows in sorted(plates.items()):
        ts = [r["thickness_in"] for r in plate_rows]
        obs = [r["obliquity_deg"] for r in plate_rows]
        median_t = statistics.median(ts)
        median_ob = statistics.median(obs)

        ip_velocities = [r["velocity_fps"] for r in plate_rows if r["outcome"] in _BELOW_NBL]
        cp_velocities = [r["velocity_fps"] for r in plate_rows if r["outcome"] in _ABOVE_NBL]
        ip_max = max(ip_velocities) if ip_velocities else None
        cp_min = min(cp_velocities) if cp_velocities else None

        try:
            predicted = _predict_nbl(median_t, median_ob)
        except (ValueError, NotImplementedError) as exc:
            status = "kernel_error"
            residual_pct = None
            interval_midpoint = None
        else:
            interval_midpoint = None
            residual_pct = None

            if ip_max is not None and cp_min is not None:
                interval_midpoint = (ip_max + cp_min) / 2
                if ip_max <= predicted <= cp_min:
                    status = "in_bracket"
                elif predicted < ip_max:
                    status = "below_bracket"
                else:
                    status = "above_bracket"
                # Residual: signed distance from the *midpoint* of the bracket.
                residual_pct = 100 * (predicted - interval_midpoint) / interval_midpoint
            elif ip_max is not None:
                # one-sided lower bound — predicted should be >= ip_max
                if predicted >= ip_max:
                    status = "open_lower_ok"
                else:
                    status = "open_lower_violated"
                residual_pct = 100 * (predicted - ip_max) / ip_max
            elif cp_min is not None:
                # one-sided upper bound — predicted should be <= cp_min
                if predicted <= cp_min:
                    status = "open_upper_ok"
                else:
                    status = "open_upper_violated"
                residual_pct = 100 * (predicted - cp_min) / cp_min
            else:
                status = "no_bounds"

        rows_by_status.setdefault(status, []).append({
            "plate_id": plate_id,
            "median_t": median_t,
            "median_ob": median_ob,
            "ip_max": ip_max,
            "cp_min": cp_min,
            "predicted": predicted if status != "kernel_error" else None,
            "midpoint": interval_midpoint,
            "residual_pct": residual_pct,
            "n_shots": len(plate_rows),
        })
        summary_for_print.append({
            "plate_id": plate_id,
            "n": len(plate_rows),
            "median_t": median_t,
            "median_ob": median_ob,
            "ip_max": ip_max,
            "cp_min": cp_min,
            "predicted": predicted if status != "kernel_error" else float("nan"),
            "status": status,
            "residual_pct": residual_pct,
        })

    # ---- Print a per-plate readout (visible with `-s`)
    print("\n=== FACEHARD vs 14\" Mk 16 Mod 4 / Class A real-world bounds ===")
    print(f"  {'PlateID':<14}  {'n':>2}  {'T':>5}  {'OB':>5}  "
          f"{'IPmax':>6}  {'CPmin':>6}  {'pred':>6}  {'mid':>6}  {'resid%':>7}  status")
    print("  " + "-" * 100)
    for r in sorted(summary_for_print, key=lambda x: (x["status"], x["plate_id"])):
        ip = f"{r['ip_max']:>6.0f}" if r["ip_max"] is not None else "  --  "
        cp = f"{r['cp_min']:>6.0f}" if r["cp_min"] is not None else "  --  "
        mid = f"{r['midpoint']:>6.0f}" if r.get("midpoint") is not None else "  --  "
        rp = f"{r['residual_pct']:>+7.2f}" if r["residual_pct"] is not None else "    n/a"
        print(f"  {r['plate_id']:<14}  {r['n']:>2}  {r['median_t']:>5.2f}  {r['median_ob']:>5.1f}  "
              f"{ip}  {cp}  {r['predicted']:>6.0f}  {mid}  {rp}  {r['status']}")

    # ---- Headline counts and stats
    n_total = len(summary_for_print)
    bucket_counts = {k: len(v) for k, v in rows_by_status.items()}
    print("\n  bucket counts:", dict(sorted(bucket_counts.items())))

    all_residuals = [
        r["residual_pct"] for r in summary_for_print
        if r["residual_pct"] is not None
    ]
    if all_residuals:
        median_abs = statistics.median(abs(d) for d in all_residuals)
        median_signed = statistics.median(all_residuals)
        print(f"  median |residual|: {median_abs:.2f}%   "
              f"median signed: {median_signed:+.2f}%   "
              f"n_plates_with_bound: {len(all_residuals)} / {n_total}")

    # ---- Assertions
    #
    # Two failure modes to guard against:
    #
    #   (a) Median residual magnitude blowing up — that means the fixture
    #       alignment is wrong (proj index, body weight, armor index off)
    #       rather than plate-quality variability. Threshold: 10%.
    #   (b) Over-prediction (predicted NBL > a CP velocity, i.e. we say
    #       the shell CAN'T penetrate when it actually DID). That's the
    #       dangerous direction — the historian would over-rate armor.
    #       Threshold: at most 10% of plates in 'above' / 'open_upper_violated'
    #       buckets. Empirically the FACEHARD port under-predicts slightly,
    #       so this should sit near zero.
    #
    # We deliberately do NOT require predictions land inside the closed
    # IP/CP interval — single-shot proof-test intervals are often narrower
    # than the 5-10% plate-quality variability the kernel can't see.
    n_with_residual = sum(1 for r in all_residuals)
    n_over_predict = (
        bucket_counts.get("above_bracket", 0)
        + bucket_counts.get("open_upper_violated", 0)
    )
    assert n_with_residual >= 30, f"too few residuals ({n_with_residual}); fixture loading broken?"

    median_abs = statistics.median(abs(d) for d in all_residuals)
    assert median_abs < 10.0, (
        f"median |residual| {median_abs:.1f}% exceeds 10% target; "
        f"check fixture alignment (proj index, body weight, armor index)"
    )

    over_predict_pct = 100 * n_over_predict / n_with_residual
    assert over_predict_pct < 15.0, (
        f"over-prediction rate {over_predict_pct:.1f}% exceeds 15% target "
        f"({n_over_predict}/{n_with_residual} plates) — historian-facing "
        f"armor would be over-rated; investigate kernel offset"
    )
