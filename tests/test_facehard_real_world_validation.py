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
  3. Run FACEHARD for each shot of the plate, with median(thickness,
     obliquity) across the plate's shots and that shot's recorded striking
     velocity (the program requires one: a whole number of ft/sec,
     FH80MAIN.BAS:421-427).
  4. Categorize predicted NBL as IN_BRACKET / BELOW / ABOVE / OPEN_OK /
     OPEN_VIOLATED.
  5. Assert summary stats against what the port achieves on this corpus.

Quantity compared: the DISPATCHED Navy ballistic limit (`vlmt_nbl_fps`, the
row FACEHD80 marks -!#- / -!-). The N1-N4 / H1-H4 rows do not depend on the
striking velocity; the dispatch can. On this corpus it does not: every shot
of a plate gives the same value, and it is the N1 row - both are asserted.

Projectile class: the shell is the 14-in AP Mk 16 Mod 4, which the U.S. menu
of FACEHARD names in entry 19, "14-in Mk 16-1-6 (to 1943)"
(FH80SBM2.BAS:1356-1357). Until the fh-tables audit this module used entry
17, which the menu gives as "8-in Mk 19-4-6 APC". Statistics over the 57
plates (87 shots), same data, same method:

                                   class 17    class 19    class 20
                                   (8-in Mk 19) (this test) (Mk 16-7-11)
  median |residual|                  2.28 %      1.02 %      5.21 %
  median signed residual            -2.17 %     -0.47 %     -5.02 %
  mean |residual|                    3.27 %      2.32 %      5.36 %
  largest |residual|                16.59 %     17.60 %     19.33 %
  numbers over-predicted              7          14          10
  numbers under-predicted            39          29          40

("Over-predicted": the limit is above a velocity at which a shot of that
plate number did penetrate; "under-predicted": below one at which a shot did
not. A number can be both.) Class 19 is closer on 45 plates and further off
on 12; what it does worse than the old class is over-prediction, 14 numbers
instead of 7. All of this pools the shots of a plate number at their median
thickness and obliquity, which mixes conditions on 16 numbers; the
shot-by-shot test at the end of this file does not pool.
"""

from __future__ import annotations

import csv
import statistics
from pathlib import Path

from alpheidae.calc.facehard import projectile_menu
from alpheidae.calc.facehard.nbl_pipeline import (
    FacehardInputs,
    compute_facehard_nbl_hbl,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "Docs" / "test_validation_data"
ACCEPTANCE_CSV = DATA_DIR / "14inMk16Mod4_vs_ClassA_acceptance.csv"
EXPERIMENTAL_CSV = DATA_DIR / "14inMk16Mod4_vs_ClassA_experimental.csv"

# Fixed FH80 indices for this corpus.
#   nation 1 (US), projectile 19 = the menu entry naming "14-in Mk 16-1-6
#   (to 1943)" (FH80SBM2.BAS:1356-1357; Mods 7-11 are entry 20),
#   armor 20 (WWII_CLA = US Class A WWII).
# Total weight 1500 lb, body weight 1312.5 lb (README warns about the cap+
# windscreen mass split that Okun's body-weight-driven formulas care about).
NATION_INDEX = 1
PROJECTILE_INDEX = 19
PROJECTILE_MENU_TEXT = "14-in Mk 16-1-6 (to 1943)"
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


def _run_facehard(thickness_in: float, obliquity_deg: float, striking_velocity_fps: float):
    """Run FACEHARD with the fixed (proj, armor) for this corpus at one shot's
    recorded striking velocity (whole ft/sec, as the program requires)."""
    return compute_facehard_nbl_hbl(FacehardInputs(
        armor=ARMOR_INDEX,
        nation=NATION_INDEX,
        projectile_index=PROJECTILE_INDEX,
        plate_thickness_in=thickness_in,
        diameter_in=DIAMETER_IN,
        weight_lb=TOTAL_WEIGHT_LB,
        body_weight_lb=BODY_WEIGHT_LB,
        obliquity_deg=obliquity_deg,
        striking_velocity_fps=float(round(striking_velocity_fps)),
    ))


def _predict_nbl(thickness_in: float, obliquity_deg: float, shot_velocities_fps: list[float]) -> float:
    """Dispatched NBL of a plate, evaluated at each of its shots' velocities.

    The dispatch is the only part of the Navy limit that can depend on the
    striking velocity. On this corpus it does not, and the dispatched value
    is the N1 row; both facts are asserted so that the statistics below keep
    meaning what the module docstring says.
    """
    outs = [_run_facehard(thickness_in, obliquity_deg, v) for v in shot_velocities_fps]
    values = {out.vlmt_nbl_fps for out in outs}
    assert len(values) == 1, (
        f"dispatched NBL depends on the striking velocity for T={thickness_in} "
        f"OB={obliquity_deg}: {sorted(values)} - evaluate this plate shot by shot"
    )
    for out in outs:
        assert out.vlmt_nbl_fps == out.intermediates["VLTRU"], "dispatched NBL is not the N1 row"
    return outs[0].vlmt_nbl_fps


# ----- Tests --------------------------------------------------------------


def test_projectile_class_is_the_one_the_menu_names_for_the_mk16_mod4():
    label = projectile_menu.menu_label(NATION_INDEX, PROJECTILE_INDEX)
    assert PROJECTILE_MENU_TEXT in label, label
    assert projectile_menu.menu_entry_citation(NATION_INDEX, PROJECTILE_INDEX) == "FH80SBM2.BAS:1356-1357"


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
            predicted = _predict_nbl(median_t, median_ob, [r["velocity_fps"] for r in plate_rows])
        except (ValueError, NotImplementedError):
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
                status = "open_lower_ok" if predicted >= ip_max else "open_lower_violated"
                residual_pct = 100 * (predicted - ip_max) / ip_max
            elif cp_min is not None:
                # one-sided upper bound — predicted should be <= cp_min
                status = "open_upper_ok" if predicted <= cp_min else "open_upper_violated"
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
    # The bounds are what the port achieves with the menu-named class (see
    # the table in the module docstring), with a little headroom:
    #
    #   (a) median |residual| 1.02 % and median signed residual -0.47 %.
    #       Bounds 1.5 % and +/-1.0 %. They separate this class from its
    #       neighbours: class 17 gives 2.28 % / -2.17 %, class 20 gives
    #       5.21 % / -5.02 %, so a wrong projectile index fails here.
    #   (b) Over-prediction (the port's limit above a velocity at which the
    #       shell DID get through - the direction in which a historian would
    #       over-rate armor): 14 of the 57 plate numbers (24.6 %).
    #       Under-prediction (the limit below a velocity at which it did
    #       not): 29. Seven numbers show both, because on 9 of the 17 numbers
    #       with shots on both sides a failed shot is FASTER than a
    #       penetrating one: the plates' own scatter, and the pooling done
    #       here - 16 of the 20 numbers with several shots mix thicknesses or
    #       obliquities, and "8915" is two plates by two makers. These are
    #       pinned as measured, not bounded. (Until December 2026 this test
    #       counted only the buckets "above_bracket" and "open_upper_violated"
    #       - 7 - and asserted "under 15 %", which the definition above does
    #       not meet.) The shot-by-shot test below does not pool.
    #
    # We deliberately do NOT require predictions land inside the closed
    # IP/CP interval - single-shot proof-test intervals are often narrower
    # than the 5-10% plate-quality variability the kernel can't see.
    assert "kernel_error" not in bucket_counts, rows_by_status["kernel_error"]
    n_with_residual = sum(1 for r in all_residuals)
    over = [r for r in summary_for_print
            if r["cp_min"] is not None and r["predicted"] > r["cp_min"]]
    under = [r for r in summary_for_print
             if r["ip_max"] is not None and r["predicted"] < r["ip_max"]]
    inverted = [r for r in summary_for_print
                if r["ip_max"] is not None and r["cp_min"] is not None
                and r["ip_max"] > r["cp_min"]]
    assert n_with_residual == n_total >= 55, (
        f"{n_with_residual} residuals for {n_total} plates; fixture loading broken?"
    )

    median_abs = statistics.median(abs(d) for d in all_residuals)
    assert median_abs < 1.5, (
        f"median |residual| {median_abs:.2f}% exceeds 1.5% (achieved: 1.02%); "
        f"check fixture alignment (proj index, body weight, armor index)"
    )
    median_signed = statistics.median(all_residuals)
    assert abs(median_signed) < 1.0, (
        f"median signed residual {median_signed:+.2f}% is outside +/-1.0% (achieved: -0.47%)"
    )

    assert n_total == 57
    assert (len(over), len(under), len(inverted)) == (14, 29, 9), (
        "the port's limit against the pooled plate numbers has moved: "
        f"{len(over)} above a penetrating shot, {len(under)} below a failed one, "
        f"{len(inverted)} numbers with a failed shot faster than a penetrating one"
    )
    assert sum(1 for r in over if r in under) == 7


def test_facehard_shot_by_shot_against_the_mk16_trials():
    """Each of the 87 shots at its OWN thickness and obliquity, no pooling.

    A measurement, pinned: these are acceptance and experimental shots fired
    close to the limit of plates whose quality varies by several per cent,
    so the side of the limit a shot falls on is nearly a coin toss and the
    margin is what counts. The port's limit is on the side the outcome
    requires for 37 shots. Of the other 50, 38 are within 2 % of the limit;
    35 are shots that FAILED at or above the port's limit (median 0.8 %
    above, at most 7.9 %) and 15 are shots that got THROUGH below it (median
    1.3 % below, at most 10.0 %): on this corpus the port under-rates the
    plate more often than it over-rates it.
    """
    rows = _load_rows()
    right_side = close = 0
    failed_high: list[float] = []
    penetrated_low: list[float] = []
    for r in rows:
        limit = _run_facehard(
            r["thickness_in"], r["obliquity_deg"], r["velocity_fps"]).vlmt_nbl_fps
        v = round(r["velocity_fps"])
        penetrated = r["outcome"] in _ABOVE_NBL
        if penetrated == (v >= limit):
            right_side += 1
            continue
        (penetrated_low if penetrated else failed_high).append(100 * abs(limit - v) / v)
        close += abs(v - limit) <= 0.02 * limit
    assert len(rows) == 87
    assert (right_side, len(failed_high), len(penetrated_low), close) == (37, 35, 15, 38)
    assert (round(statistics.median(failed_high), 1), round(max(failed_high), 1)) == (0.8, 7.9)
    assert (round(statistics.median(penetrated_low), 1), round(max(penetrated_low), 1)) == (1.3, 10.0)
