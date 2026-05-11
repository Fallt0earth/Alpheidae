"""Solve form factors for the 8 published range tables in `data/range_tables/`.

Run from the project root:

    .venv/Scripts/python.exe tools/fit_form_factor.py --all
    .venv/Scripts/python.exe tools/fit_form_factor.py us_16in_50_mk7__ap_mk8__mv2500

Each range-table row defines a (target_range_yd, departure_qe_deg) pair
under known MV. We invert the trajectory integrator at each row to solve
for the form factor that lands the shell at the published range. Healthy
form-factor traces are flat-ish across the table (~±5% scatter); large
scatter indicates either a wrong drag-table choice (try KD7 vs KD8) or
a wrong atmosphere model.

Output is a plain-text report on stdout; nothing is written back into
the gun YAMLs (deliberately — the historian decides which value to
adopt and may want to capture the per-elevation curve rather than a
single number).
"""

from __future__ import annotations

import argparse
import math
import statistics
import sys
from pathlib import Path

# Ensure src/ is importable when the script is run from the repo root
HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from alpheidae.ballistics.kd import (  # noqa: E402
    AtmosphereModel,
    FiringConditions,
    Projectile,
    load_drag_table,
    solve_form_factor_for_range,
)
from alpheidae.ballistics.kd.form_factor import FormFactorOutOfRange  # noqa: E402
from alpheidae.data.loader import load_all  # noqa: E402

YD_PER_M = 1.0 / 0.9144
FPS_PER_MPS = 3.280839895013123


def _atmosphere_default_for_nation(nation: str) -> AtmosphereModel:
    """Best-guess atmosphere by source-nation convention."""
    nation = nation.upper()
    if nation == "US":
        return AtmosphereModel.US_PRE_1945
    if nation in ("UK", "BR"):
        return AtmosphereModel.BRITISH
    return AtmosphereModel.ICAO


def fit_one_table(
    range_table_id: str,
    drag_table_name: str = "KD8",
    atmosphere: AtmosphereModel | None = None,
) -> dict[str, object]:
    registry = load_all()
    if range_table_id not in registry.range_tables:
        raise SystemExit(
            f"unknown range table {range_table_id!r}; "
            f"available: {sorted(registry.range_tables)}"
        )
    rt = registry.range_tables[range_table_id]
    gun = registry.guns[rt.gun_id]
    shell = registry.shell(rt.gun_id, rt.shell_id)
    drag = load_drag_table(drag_table_name)

    atmos = atmosphere if atmosphere is not None else _atmosphere_default_for_nation(gun.nation)

    proj_template = Projectile(
        mass_kg=shell.weight_kg,
        caliber_mm=gun.caliber_mm,
        form_factor=1.0,  # overridden by the solver
        drag_table=drag.name,
    )
    mv_mps = rt.mv_fps / FPS_PER_MPS

    solved: list[dict[str, float | None]] = []
    for row in rt.rows:
        if row.elev_deg is None:
            solved.append({
                "range_yd": row.range_yd,
                "qe_deg": None,
                "form_factor": None,
                "skipped_reason": "row has no elev_deg",
            })
            continue
        target_m = row.range_yd / YD_PER_M
        fire = FiringConditions(
            muzzle_velocity_mps=mv_mps,
            departure_angle_deg=row.elev_deg,
            altitude_m=0.0,
            atmosphere=atmos,
        )
        try:
            ff = solve_form_factor_for_range(proj_template, fire, drag, target_m)
            solved.append({
                "range_yd": row.range_yd,
                "qe_deg": row.elev_deg,
                "form_factor": ff,
            })
        except FormFactorOutOfRange as exc:
            solved.append({
                "range_yd": row.range_yd,
                "qe_deg": row.elev_deg,
                "form_factor": None,
                "skipped_reason": str(exc),
            })

    valid_ffs = [s["form_factor"] for s in solved if s["form_factor"] is not None]
    summary: dict[str, object] = {
        "range_table_id": range_table_id,
        "gun_id": rt.gun_id,
        "gun_name": gun.name,
        "shell_id": rt.shell_id,
        "shell_type": shell.type.value,
        "drag_table": drag.name,
        "atmosphere": atmos.value,
        "rows": solved,
        "median_ff": statistics.median(valid_ffs) if valid_ffs else None,
        "mean_ff": statistics.mean(valid_ffs) if valid_ffs else None,
        "scatter_pct": (
            100 * (max(valid_ffs) - min(valid_ffs)) / statistics.median(valid_ffs)
            if valid_ffs else None
        ),
    }
    return summary


def _print_report(summary: dict[str, object]) -> None:
    print(f"\n=== {summary['range_table_id']} ===")
    print(f"  gun:     {summary['gun_id']} ({summary['gun_name']})")
    print(f"  shell:   {summary['shell_id']} ({summary['shell_type']})")
    print(f"  drag:    {summary['drag_table']}    atmosphere: {summary['atmosphere']}")
    print()
    print(f"  {'range (yd)':>10}  {'QE (deg)':>9}  {'form factor':>11}")
    print(f"  {'-'*10:>10}  {'-'*9:>9}  {'-'*11:>11}")
    for r in summary["rows"]:  # type: ignore[union-attr]
        if r["form_factor"] is None:
            reason = r.get("skipped_reason", "skipped")
            print(f"  {r['range_yd']:>10.0f}  {r['qe_deg'] or 0.0:>9.2f}  {'(skipped)':>11}  {reason}")
        else:
            print(f"  {r['range_yd']:>10.0f}  {r['qe_deg']:>9.2f}  {r['form_factor']:>11.4f}")
    print()
    if summary["median_ff"] is not None:
        print(
            f"  median FF = {summary['median_ff']:.4f}    "
            f"mean FF = {summary['mean_ff']:.4f}    "
            f"scatter = {summary['scatter_pct']:.2f}%"
        )
        if math.isnan(float(summary["scatter_pct"])):  # type: ignore[arg-type]
            pass
        elif float(summary["scatter_pct"]) > 8.0:  # type: ignore[arg-type]
            print(
                "  WARNING: scatter > 8% — review atmosphere choice or try alternate drag table."
            )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=(
            "Fit per-row KD form factors against published range tables. "
            "See Docs/exterior_ballistics_provenance.md for the math."
        )
    )
    p.add_argument(
        "table_id",
        nargs="?",
        help="single range-table id; omit + use --all to process all 8 tables",
    )
    p.add_argument("--all", action="store_true", help="process every range table")
    p.add_argument(
        "--drag-table",
        default="KD8",
        choices=["KD1", "KD7", "KD8"],
        help="drag function to fit against (default: KD8 — modern hood-cap AP)",
    )
    p.add_argument(
        "--atmosphere",
        default=None,
        choices=["us_pre_1945", "british", "icao"],
        help="override the gun-nation default atmosphere",
    )
    args = p.parse_args(argv)

    atmos = AtmosphereModel(args.atmosphere) if args.atmosphere else None

    if args.all:
        registry = load_all()
        ids = sorted(registry.range_tables)
        for rt_id in ids:
            try:
                summary = fit_one_table(rt_id, args.drag_table, atmos)
            except SystemExit as e:
                print(str(e), file=sys.stderr)
                continue
            _print_report(summary)
        return 0

    if not args.table_id:
        p.error("specify a range table id, or pass --all")
        return 2

    summary = fit_one_table(args.table_id, args.drag_table, atmos)
    _print_report(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
