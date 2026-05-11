"""Validation: KD8 estimator vs published range tables, row by row.

Run from the project root:

    .venv/Scripts/python.exe tools/validate_kd_vs_range_tables.py
    .venv/Scripts/python.exe tools/validate_kd_vs_range_tables.py us_16in_50_mk7__ap_mk8__mv2500
    .venv/Scripts/python.exe tools/validate_kd_vs_range_tables.py --all --json out.json

For each row in each published range table that carries an elev_deg, we
run the Jurens-1984 KD8 trajectory integrator at the same MV / QE / mass
/ caliber and compare predicted V_strike, AoF, ToF against the published
values in two modes:

  * FF=1.0 (out-of-the-box default)
  * FF fitted to the median across the table (best-case after a one-time
    primary-source fit)

The "fitted" mode tells us what KD8 *can* do for that gun if the
historian invests in fitting a form factor; the "raw" mode tells us
what the GUI fallback delivers today with no per-shell calibration.

The atmosphere is selected by gun nation (US → us_pre_1945, UK/BR →
british, else → ICAO) — same convention as the GUI estimator.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from alpheidae.ballistics.kd import (  # noqa: E402
    AtmosphereModel,
    FiringConditions,
    Projectile,
    integrate_trajectory,
    load_drag_table,
    solve_form_factor_for_range,
)
from alpheidae.ballistics.kd.form_factor import FormFactorOutOfRange  # noqa: E402
from alpheidae.data.loader import load_all  # noqa: E402

YD_PER_M = 1.0 / 0.9144
FPS_PER_MPS = 3.280839895013123


def _atmos_for_nation(nation: str) -> AtmosphereModel:
    n = (nation or "").upper()
    if n == "US":
        return AtmosphereModel.US_PRE_1945
    if n in ("UK", "BR"):
        return AtmosphereModel.BRITISH
    return AtmosphereModel.ICAO


def _validate_row(
    proj: Projectile,
    fire: FiringConditions,
    drag,
    expected_range_m: float,
    expected_vstrike_mps: float,
    expected_aof_deg: float,
    expected_tof_s: float | None,
) -> dict[str, float | None]:
    """Run the integrator at the given conditions and return deltas vs published."""
    traj = integrate_trajectory(proj, fire, drag)
    out: dict[str, float | None] = {
        "predicted_range_m": traj.range_m,
        "range_delta_pct": 100 * (traj.range_m - expected_range_m) / expected_range_m,
        "predicted_vstrike_mps": traj.impact_velocity_mps,
        "vstrike_delta_fps": (traj.impact_velocity_mps - expected_vstrike_mps) * FPS_PER_MPS,
        "vstrike_delta_pct": 100 * (traj.impact_velocity_mps - expected_vstrike_mps) / expected_vstrike_mps,
        "predicted_aof_deg": traj.angle_of_fall_deg,
        "aof_delta_deg": traj.angle_of_fall_deg - expected_aof_deg,
        "predicted_tof_s": traj.time_of_flight_s,
    }
    if expected_tof_s is not None:
        out["tof_delta_s"] = traj.time_of_flight_s - expected_tof_s
        out["tof_delta_pct"] = 100 * (traj.time_of_flight_s - expected_tof_s) / expected_tof_s
    else:
        out["tof_delta_s"] = None
        out["tof_delta_pct"] = None
    return out


def _fit_form_factor_against_table(
    proj_template: Projectile,
    drag,
    rt_rows: list,
    mv_mps: float,
    atmos: AtmosphereModel,
) -> tuple[float | None, list[float]]:
    """Solve FF at every row that has an elev_deg, return (median_ff, all_ffs)."""
    ffs: list[float] = []
    for row in rt_rows:
        if row.elev_deg is None or row.range_yd <= 0:
            continue
        target_m = row.range_yd / YD_PER_M
        fire = FiringConditions(
            muzzle_velocity_mps=mv_mps,
            departure_angle_deg=row.elev_deg,
            atmosphere=atmos,
        )
        try:
            ff = solve_form_factor_for_range(proj_template, fire, drag, target_m)
            ffs.append(ff)
        except FormFactorOutOfRange:
            continue
    if not ffs:
        return None, []
    return statistics.median(ffs), ffs


def validate_table(rt_id: str, registry) -> dict:
    rt = registry.range_tables[rt_id]
    gun = registry.guns[rt.gun_id]
    shell = registry.shell(rt.gun_id, rt.shell_id)
    drag = load_drag_table("KD8")
    atmos = _atmos_for_nation(gun.nation)
    mv_mps = rt.mv_fps / FPS_PER_MPS

    proj_ff1 = Projectile(
        mass_kg=shell.weight_kg,
        caliber_mm=gun.caliber_mm,
        form_factor=1.0,
        drag_table="KD8",
    )

    # First: solve a per-table median form factor (excluding short-range
    # rows that under-determine FF — < 30% of max range).
    ff_template = Projectile(
        mass_kg=shell.weight_kg,
        caliber_mm=gun.caliber_mm,
        form_factor=1.0,
        drag_table="KD8",
    )
    rmax = max((r.range_yd for r in rt.rows), default=0)
    long_rows = [r for r in rt.rows if r.range_yd >= 0.3 * rmax]
    median_ff, all_ffs = _fit_form_factor_against_table(
        ff_template, drag, long_rows, mv_mps, atmos
    )
    proj_fitted = (
        Projectile(
            mass_kg=shell.weight_kg,
            caliber_mm=gun.caliber_mm,
            form_factor=median_ff,
            drag_table="KD8",
        )
        if median_ff is not None else None
    )

    rows_out = []
    for row in rt.rows:
        if row.elev_deg is None:
            rows_out.append({
                "range_yd": row.range_yd,
                "qe_deg": None,
                "skipped_reason": "row has no elev_deg",
            })
            continue

        expected_range_m = row.range_yd / YD_PER_M
        expected_vstrike_mps = row.vstrike_fps / FPS_PER_MPS
        fire = FiringConditions(
            muzzle_velocity_mps=mv_mps,
            departure_angle_deg=row.elev_deg,
            atmosphere=atmos,
        )

        try:
            raw = _validate_row(
                proj_ff1, fire, drag,
                expected_range_m, expected_vstrike_mps,
                row.aof_deg, row.tof_s,
            )
        except Exception as exc:  # noqa: BLE001
            raw = {"error": str(exc)}

        if proj_fitted is not None:
            try:
                fitted = _validate_row(
                    proj_fitted, fire, drag,
                    expected_range_m, expected_vstrike_mps,
                    row.aof_deg, row.tof_s,
                )
            except Exception as exc:  # noqa: BLE001
                fitted = {"error": str(exc)}
        else:
            fitted = {"skipped_reason": "no fitted FF available"}

        rows_out.append({
            "range_yd": row.range_yd,
            "qe_deg": row.elev_deg,
            "expected": {
                "vstrike_fps": row.vstrike_fps,
                "aof_deg": row.aof_deg,
                "tof_s": row.tof_s,
            },
            "raw_ff1": raw,
            "fitted_ff": fitted,
        })

    def _abs_median(rows: list[dict], key: str) -> float | None:
        vals = []
        for r in rows:
            v = r.get(key)
            if v is None:
                continue
            vals.append(abs(v))
        return statistics.median(vals) if vals else None

    raw_dicts = [r["raw_ff1"] for r in rows_out
                  if isinstance(r.get("raw_ff1"), dict) and "vstrike_delta_pct" in r["raw_ff1"]]
    fit_dicts = [r["fitted_ff"] for r in rows_out
                  if isinstance(r.get("fitted_ff"), dict) and "vstrike_delta_pct" in r["fitted_ff"]]

    summary = {
        "median_fitted_ff": median_ff,
        "form_factor_scatter_pct": (
            100 * (max(all_ffs) - min(all_ffs)) / median_ff
            if all_ffs and median_ff else None
        ),
        "raw_ff1": {
            "median_abs_vstrike_pct": _abs_median(raw_dicts, "vstrike_delta_pct"),
            "median_abs_aof_deg": _abs_median(raw_dicts, "aof_delta_deg"),
            "median_abs_tof_pct": _abs_median(raw_dicts, "tof_delta_pct"),
        },
        "fitted_ff": {
            "median_abs_vstrike_pct": _abs_median(fit_dicts, "vstrike_delta_pct"),
            "median_abs_aof_deg": _abs_median(fit_dicts, "aof_delta_deg"),
            "median_abs_tof_pct": _abs_median(fit_dicts, "tof_delta_pct"),
        },
    }

    return {
        "range_table_id": rt_id,
        "gun_id": rt.gun_id,
        "gun_name": gun.name,
        "shell_id": rt.shell_id,
        "shell_type": shell.type.value,
        "mass_kg": shell.weight_kg,
        "caliber_mm": gun.caliber_mm,
        "mv_fps": rt.mv_fps,
        "atmosphere": atmos.value,
        "drag_table": "KD8",
        "rows": rows_out,
        "summary": summary,
    }


def _print_report(rep: dict) -> None:
    print(f"\n=== {rep['range_table_id']} ===")
    print(f"  {rep['gun_name']} ({rep['gun_id']})  /  {rep['shell_id']} ({rep['shell_type']})")
    print(f"  caliber={rep['caliber_mm']} mm  mass={rep['mass_kg']} kg  "
          f"MV={rep['mv_fps']} fps  atm={rep['atmosphere']}")
    s = rep["summary"]
    print()
    print(f"  Fitted FF (median across long-range rows): "
          f"{s['median_fitted_ff']:.4f}" if s['median_fitted_ff'] else
          "  Fitted FF: (insufficient data)")
    if s.get("form_factor_scatter_pct"):
        print(f"  FF scatter across rows: {s['form_factor_scatter_pct']:.1f}%")
    print()
    print("  Per-row deltas (RAW = FF=1.0; FIT = FF fitted to table median):")
    print(f"  {'rng (yd)':>9}  {'QE':>6}  {'V published':>11}  "
          f"{'V raw d%':>9}  {'V fit d%':>9}  "
          f"{'AoF d raw':>10}  {'AoF d fit':>10}")
    print("  " + "-" * 86)
    for r in rep["rows"]:
        if r.get("qe_deg") is None:
            continue
        exp = r["expected"]
        raw = r.get("raw_ff1", {}) or {}
        fit = r.get("fitted_ff", {}) or {}
        v_raw = f"{raw.get('vstrike_delta_pct', float('nan')):+8.2f}" if "vstrike_delta_pct" in raw else "    n/a "
        v_fit = f"{fit.get('vstrike_delta_pct', float('nan')):+8.2f}" if "vstrike_delta_pct" in fit else "    n/a "
        a_raw = f"{raw.get('aof_delta_deg', float('nan')):+9.2f}deg" if "aof_delta_deg" in raw else "     n/a "
        a_fit = f"{fit.get('aof_delta_deg', float('nan')):+9.2f}deg" if "aof_delta_deg" in fit else "     n/a "
        print(f"  {r['range_yd']:>9.0f}  {r['qe_deg']:>6.2f}  "
              f"{exp['vstrike_fps']:>11.0f}  "
              f"{v_raw:>9}  {v_fit:>9}  {a_raw:>10}  {a_fit:>10}")

    print()
    print("  Median |error|:")
    raw = s["raw_ff1"]
    fit = s["fitted_ff"]
    def _fmt(v, suffix=""):
        return f"{v:.2f}{suffix}" if v is not None else "(n/a)"
    print(f"    raw FF=1.0:   V_strike {_fmt(raw['median_abs_vstrike_pct'], '%'):>7}   "
          f"AoF {_fmt(raw['median_abs_aof_deg'], 'deg'):>7}   "
          f"ToF {_fmt(raw['median_abs_tof_pct'], '%'):>7}")
    print(f"    fitted FF:    V_strike {_fmt(fit['median_abs_vstrike_pct'], '%'):>7}   "
          f"AoF {_fmt(fit['median_abs_aof_deg'], 'deg'):>7}   "
          f"ToF {_fmt(fit['median_abs_tof_pct'], '%'):>7}")


def _print_overall(reports: list[dict]) -> None:
    print("\n" + "=" * 90)
    print("OVERALL SUMMARY across all tables")
    print("=" * 90)
    print(f"  {'table':<46}  {'V raw %':>8}  {'V fit %':>8}  "
          f"{'AoF raw deg':>9}  {'AoF fit deg':>9}")
    print("  " + "-" * 86)
    raw_v_all, fit_v_all, raw_a_all, fit_a_all = [], [], [], []
    for rep in reports:
        s = rep["summary"]
        rv = s["raw_ff1"]["median_abs_vstrike_pct"]
        fv = s["fitted_ff"]["median_abs_vstrike_pct"]
        ra = s["raw_ff1"]["median_abs_aof_deg"]
        fa = s["fitted_ff"]["median_abs_aof_deg"]
        if rv is not None: raw_v_all.append(rv)
        if fv is not None: fit_v_all.append(fv)
        if ra is not None: raw_a_all.append(ra)
        if fa is not None: fit_a_all.append(fa)
        def _f(v, sfx=""):
            return f"{v:.2f}{sfx}" if v is not None else "(n/a)"
        print(f"  {rep['range_table_id']:<46}  "
              f"{_f(rv, '%'):>8}  {_f(fv, '%'):>8}  "
              f"{_f(ra, 'deg'):>9}  {_f(fa, 'deg'):>9}")
    print("  " + "-" * 86)
    if raw_v_all:
        print(f"  {'cross-table median':<46}  "
              f"{statistics.median(raw_v_all):>7.2f}%  "
              f"{statistics.median(fit_v_all):>7.2f}%  "
              f"{statistics.median(raw_a_all):>8.2f}deg  "
              f"{statistics.median(fit_a_all):>8.2f}deg")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    p.add_argument("table_id", nargs="?", help="single range-table id; or omit + --all")
    p.add_argument("--all", action="store_true", help="process every range table")
    p.add_argument("--json", help="write per-table reports as JSON to this path")
    args = p.parse_args(argv)

    registry = load_all()
    if args.all or not args.table_id:
        ids = sorted(registry.range_tables)
    else:
        if args.table_id not in registry.range_tables:
            print(f"unknown range table {args.table_id!r}", file=sys.stderr)
            return 2
        ids = [args.table_id]

    reports = []
    for rt_id in ids:
        rep = validate_table(rt_id, registry)
        reports.append(rep)
        _print_report(rep)

    if len(reports) > 1:
        _print_overall(reports)

    if args.json:
        Path(args.json).write_text(
            json.dumps(reports, indent=2, default=str), encoding="utf-8"
        )
        print(f"\nWrote {len(reports)} table reports to {args.json}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
