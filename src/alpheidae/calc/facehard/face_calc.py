"""Port of FH80SBM2.BAS:257-293 SUB FACECALC.

Computes the variable back-layer thickness (UB) for armors that have
plate-thickness-dependent UB rather than a fixed value: Gruson, Harvey-MS,
Harvey-NiS, and Italian Terni Cemented.

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

import math

from alpheidae.calc.facehard.armor_info import FH80ArmorIndex
from alpheidae.calc.facehard.qb import f32


def calc_variable_ub(armor: FH80ArmorIndex | int, plate_thickness_in: float) -> float:
    """Compute UB for armors with thickness-dependent back-layer fraction.

    Direct port of SUB FACECALC. Should only be called for armors flagged
    `needs_facecalc=True` (Gruson, Harvey-MS, Harvey-NiS, Terni).

    TA, UBCALCTMP and FACE are SINGLE; `UBCALC = INT(UBCALCTMP)` rounds DOWN
    (toward minus infinity — a Harvey plate thinner than its 1.25 in face
    gives a negative UB, e.g. TA 1.2 → -5).
    """
    armor_idx = FH80ArmorIndex(armor)
    ta = f32(plate_thickness_in)

    if armor_idx is FH80ArmorIndex.GRUSON:
        # Gruson chilled cast iron domes (BAS:262-271)
        if ta <= 15.75:
            return 45.0
        if ta >= f32(33.07):
            return 67.0
        return float(math.floor(f32(45.0 + 22.0 * (ta - 15.75) / f32(17.32))))

    if armor_idx in (FH80ArmorIndex.HARVEY_MS, FH80ArmorIndex.HARVEY_NIS):
        # Harvey: fixed 1.25" face layer (BAS:272-275)
        return float(math.floor(f32(100.0 * (1.0 - (1.25 / ta)))))

    if armor_idx is FH80ArmorIndex.TERNI:
        # Terni Cemented (BAS:276-289)
        if ta < f32(6.2205):
            return 50.0
        if ta > f32(10.433):
            return 70.0
        face = f32(f32(3.1102) + f32(0.004682) * (ta - f32(6.2205)))
        return float(math.floor(f32(100.0 * (1.0 - (face / ta)))))

    raise ValueError(
        f"calc_variable_ub called for {armor_idx.name!r} which doesn't need FACECALC"
    )
