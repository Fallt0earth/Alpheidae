"""Plate-class thresholds: THIN and TRUTHIN per FH80SBM2.BAS THINSELECT/THINPRINT.

THIN  — boundary between thick-plate and thin-plate logic (in calibers, T/D)
TRUTHIN — true-thin threshold (below which MSHATTHIN is used directly)

Set by THKTHN flag from ARMORINFO:
  THKTHN=1 (most ductile): THIN=0.35, TRUTHIN=0.25
  THKTHN=2 (more ductile): THIN=0.45, TRUTHIN=0.35
  THKTHN=0 (older brittle): THIN=0.55, TRUTHIN=0.45

The values for THIN come from FH80SBM2.BAS:1274-1280 (SUB THINSELECT) and
TRUTHIN from FH80SBM2.BAS:1226-1232 (SUB THINPRINT — but we extract just the
threshold logic, no printing).

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

from typing import NamedTuple

from alpheidae.calc.facehard.qb import f32


class ThinThresholds(NamedTuple):
    thin: float
    truthin: float


def get_thin_thresholds(thkthn: int) -> ThinThresholds:
    if thkthn == 1:
        return ThinThresholds(thin=f32(0.35), truthin=f32(0.25))
    if thkthn == 2:
        return ThinThresholds(thin=f32(0.45), truthin=f32(0.35))
    return ThinThresholds(thin=f32(0.55), truthin=f32(0.45))
