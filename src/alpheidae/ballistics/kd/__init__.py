"""KD-table exterior ballistics — v1.7 Item 1.

Pure point-mass trajectory integrator using the public-domain US Navy
KD drag function families (KD1 / KD7 / KD8 shipped this cycle), faithful
to W. R. Jurens, "Exterior Ballistics with MICROCOMPUTERS",
Warship International No. 1, 1984. See `Docs/exterior_ballistics_provenance.md`
for the full provenance and license trail.

Public API:

    from alpheidae.ballistics.kd import (
        AtmosphereModel,
        DragTable, Projectile, FiringConditions, TrajectoryResult,
        load_drag_table, available_tables,
        integrate_trajectory,
        solve_form_factor_for_range, solve_qe_for_range,
    )
"""

from __future__ import annotations

from alpheidae.ballistics.kd.atmosphere import (
    SEA_LEVEL_DENSITY_KG_M3,
    density_factor,
    gravity_mps2,
    sound_speed_mps,
)
from alpheidae.ballistics.kd.drag_tables import available_tables, load_drag_table
from alpheidae.ballistics.kd.form_factor import (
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
    Projectile,
    TrajectoryResult,
)

__all__ = [
    "AtmosphereModel",
    "DragTable",
    "FiringConditions",
    "KdSweepPoint",
    "Projectile",
    "SEA_LEVEL_DENSITY_KG_M3",
    "TrajectoryResult",
    "available_tables",
    "density_factor",
    "gravity_mps2",
    "integrate_trajectory",
    "kd_sweep_v_strike_aof",
    "load_drag_table",
    "solve_form_factor_for_range",
    "solve_qe_for_range",
    "sound_speed_mps",
]
