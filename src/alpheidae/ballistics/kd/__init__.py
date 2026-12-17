"""KD-table exterior ballistics - estimates striking velocity and angle of fall.

A point-mass trajectory on the equations of W. J. Jurens's 1984 Applesoft
listing (Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS;
"Exterior Ballistics with MICROCOMPUTERS", Warship International No. 1,
1984). What is ported faithfully and what is not:

* Forces, constants, atmosphere laws and the drag-table lookup are the
  listing's, including the KD8 table's unassigned slots between Mach 2.5
  and 2.75 (`DragTable.cd_at`, data/drag_tables/kd8.csv).
* The stepping is scipy RK45, not the listing's three-pass
  predictor-corrector. It is the step-size limit of that scheme; results
  the original program printed in its usual auto-set-interval mode differ
  by its step error (range +0.1 % to +1.2 %). See `kd_solver`.
* KD1 and KD7 are tables from the article that the listing does not carry.

See Docs/exterior_ballistics_provenance.md for provenance and licence.

Public API:

    from alpheidae.ballistics.kd import (
        estimate_at_range, KdEstimate,            # gun + shell + range -> estimate
        estimate_sweep, KdSweepPoint,             # the same, over a range axis
        atmosphere_for_nation, DEFAULT_DRAG_TABLE, DEFAULT_FORM_FACTOR,
        KdOutOfRange,
        AtmosphereModel,
        DragTable, Projectile, FiringConditions, TrajectoryResult,
        load_drag_table, available_tables,
        integrate_trajectory,
        solve_form_factor_for_range, solve_qe_for_range,
    )

`estimate_at_range` is the entry point for "no range table covers this
shot": it holds the estimator's modelling choices (drag table, form factor,
density law by nation), does the unit conversions, solves the elevation and
flies the shot.

`KdOutOfRange` is the one exception to catch around any of these when a
fallback exists: every "the model cannot answer this" outcome raises it.
"""

from __future__ import annotations

from alpheidae.ballistics.kd.atmosphere import (
    SEA_LEVEL_DENSITY_KG_M3,
    density_factor,
    gravity_mps2,
    sound_speed_mps,
)
from alpheidae.ballistics.kd.drag_tables import available_tables, load_drag_table
from alpheidae.ballistics.kd.estimator import (
    DEFAULT_DRAG_TABLE,
    DEFAULT_FORM_FACTOR,
    KdEstimate,
    atmosphere_for_nation,
    estimate_at_range,
    estimate_sweep,
)
from alpheidae.ballistics.kd.form_factor import (
    FormFactorOutOfRange,
    solve_form_factor_for_range,
    solve_qe_for_range,
)
from alpheidae.ballistics.kd.kd_solver import (
    KdSweepPoint,
    integrate_trajectory,
    kd_sweep_v_strike_aof,
)
from alpheidae.ballistics.kd.models import (
    AtmosphereModel,
    DragTable,
    FiringConditions,
    KdOutOfRange,
    Projectile,
    TrajectoryResult,
)

__all__ = [
    "DEFAULT_DRAG_TABLE",
    "DEFAULT_FORM_FACTOR",
    "SEA_LEVEL_DENSITY_KG_M3",
    "AtmosphereModel",
    "DragTable",
    "FiringConditions",
    "FormFactorOutOfRange",
    "KdEstimate",
    "KdOutOfRange",
    "KdSweepPoint",
    "Projectile",
    "TrajectoryResult",
    "atmosphere_for_nation",
    "available_tables",
    "density_factor",
    "estimate_at_range",
    "estimate_sweep",
    "gravity_mps2",
    "integrate_trajectory",
    "kd_sweep_v_strike_aof",
    "load_drag_table",
    "solve_form_factor_for_range",
    "solve_qe_for_range",
    "sound_speed_mps",
]
