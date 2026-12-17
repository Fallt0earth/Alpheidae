"""Port of FH80SBM1.BAS:555-631 SUB ARMORINFO.

With gratitude to Nathan Okun for sharing his work. Ports his FACEHARD 8.0 armor parameter
tables. Each armor's parameters are exactly what ARMORINFO sets in the BAS, with
the same defaults applied where a specific armor doesn't override them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from alpheidae.calc.facehard.qb import f32


class FH80ArmorIndex(IntEnum):
    """1-based armor index, in the order of `ON ARMOR GOTO` (FH80SBM1.BAS:579)."""

    GRUSON = 1
    COMPOUND = 2
    HARVEY_MS = 3
    HARVEY_NIS = 4
    KCAA_1892 = 5
    KCAA_1894 = 6
    KCAA_1906 = 7
    KCAA_1911 = 8
    KCNA_1 = 9
    KCNA_2 = 10
    AHKC = 11
    BR_WWI_KC = 12
    BR_1922_KC = 13
    CA = 14
    TERNI = 15
    VH = 16
    MNC = 17
    BTC = 18
    WWI_CLA = 19
    WWII_CLA = 20
    WWII_CLA2 = 21
    AVE_1898 = 22
    AVE_1911 = 23
    AVE_1922 = 24
    AVE_1930 = 25


@dataclass(frozen=True, slots=True)
class FH80ArmorParams:
    """Per-armor FH80 parameters, output of SUB ARMORINFO.

    Attributes mirror the BAS COMMON SHARED variables that ARMORINFO sets.
    """

    q: float           # Q — relative steel quality (US WWII = 1.00)
    qdam: float        # QDAM — projectile damage capability (often == Q)
    ub: float          # UB — unhardened back-layer % (1..100)
    cartwl: int        # CARTWL — cartwheel/back-spall flag (0, 1, or 2)
    cmpnd: int         # CMPND — compound (steel-faced wrought iron) flag (0/1)
    softshat: int      # SOFTSHAT — soft-cap shatter capability (0, 1, or 2)
    thkthn: int        # THKTHN — thick/thin plate boundary flag (0, 1, or 2)
    thnchl: int        # THNCHL — very thin face chill flag (0/1)
    needs_facecalc: bool  # True when UB is computed by SUB FACECALC (Gruson, Harvey, Terni)


# Defaults set by FH80SBM1.BAS line 572 prior to the ON ARMOR GOTO switch.
_DEFAULTS = dict(
    q=1.0, ub=65.0, cartwl=0, cmpnd=0, softshat=0, thkthn=0, thnchl=0,
)


def _params(**overrides) -> FH80ArmorParams:
    """Construct FH80ArmorParams using BAS defaults plus per-armor overrides.

    The `qdam` default is `q` per the QDAMEQLQ branch (BAS line 628).
    Set `needs_facecalc=True` for Gruson, Harvey-MS, Harvey-NiS, Terni — these
    have UB computed by FACECALC rather than a fixed value.
    """
    merged = {**_DEFAULTS, **overrides}
    if "qdam" not in merged:
        merged["qdam"] = merged["q"]
    if "needs_facecalc" not in merged:
        merged["needs_facecalc"] = False
    return FH80ArmorParams(**merged)


# AVE1930 branch shared parameters (BAS line 626): SOFTSHAT=1, THKTHN=1, plus
# the per-armor Q value. Used by KCNA2, AHKC, CA, TERNI, WWIICLA, WWIICLA2.
def _ave1930(q: float, ub: float | None = None, **extra) -> FH80ArmorParams:
    base = dict(q=q, softshat=1, thkthn=1)
    if ub is not None:
        base["ub"] = ub
    base.update(extra)
    return _params(**base)


# 25 armors, 1-indexed to match FH80MAIN.BAS ARMR variable.
# Each entry is the exact parameter set ARMORINFO would assign for that ARMR
# value. Where the BAS uses Q-modifying logic (Harvey thickness scaling), we
# expose the *base* Q here and apply the modifier in a separate function below
# (the formula needs TA, which is per-call).
ARMOR_TABLE: dict[FH80ArmorIndex, FH80ArmorParams] = {
    # 1 — GRUSON: Q=0.617, CARTWL=1; UB from FACECALC
    FH80ArmorIndex.GRUSON: _params(q=0.617, cartwl=1, needs_facecalc=True),
    # 2 — COMPOUND: UB=70, Q=0.575, QDAM=0.45, CMPND=1
    FH80ArmorIndex.COMPOUND: _params(q=0.575, qdam=0.45, ub=70.0, cmpnd=1),
    # 3 — HARVEY_MS: Q is computed via Harvey scaling (see harvey_q_modifier)
    FH80ArmorIndex.HARVEY_MS: _params(q=0.702, needs_facecalc=True),
    # 4 — HARVEY_NIS: Q computed via Harvey scaling (base 0.724)
    FH80ArmorIndex.HARVEY_NIS: _params(q=0.724, needs_facecalc=True),
    # 5 — KCAA1892: Q=0.632
    FH80ArmorIndex.KCAA_1892: _params(q=0.632),
    # 6 — KCAA1894: Q=0.712
    FH80ArmorIndex.KCAA_1894: _params(q=0.712),
    # 7 — KCAA1906: Q=0.828
    FH80ArmorIndex.KCAA_1906: _params(q=0.828),
    # 8 — KCAA1911: Q=0.828 (or 0.877 if TA<8.11; needs runtime adjust)
    FH80ArmorIndex.KCAA_1911: _params(q=0.828),
    # 9 — KCNA1: UB=59, Q=0.9, THKTHN=1 (no AVE1930 SOFTSHAT promotion)
    FH80ArmorIndex.KCNA_1: _params(q=0.9, ub=59.0, thkthn=1),
    # 10 — KCNA2: UB=59, Q=0.96, then AVE1930 (SOFTSHAT=1, THKTHN=1)
    FH80ArmorIndex.KCNA_2: _ave1930(q=0.96, ub=59.0),
    # 11 — AHKC: Q=0.947, then AVE1930
    FH80ArmorIndex.AHKC: _ave1930(q=0.947),
    # 12 — BR_WWI_KC: Q=0.85, SOFTSHAT=2, THKTHN=2
    FH80ArmorIndex.BR_WWI_KC: _params(q=0.85, softshat=2, thkthn=2),
    # 13 — BR_1922_KC: Q=0.9, SOFTSHAT=2, THKTHN=2
    FH80ArmorIndex.BR_1922_KC: _params(q=0.9, softshat=2, thkthn=2),
    # 14 — CA: UB=70, Q=0.928, then AVE1930
    FH80ArmorIndex.CA: _ave1930(q=0.928, ub=70.0),
    # 15 — TERNI: Q=0.98; UB from FACECALC; then AVE1930
    FH80ArmorIndex.TERNI: _ave1930(q=0.98, needs_facecalc=True),
    # 16 — VH: Q=0.839
    FH80ArmorIndex.VH: _params(q=0.839),
    # 17 — MNC: UB=18, Q=0.881, CARTWL=1, SOFTSHAT=1
    FH80ArmorIndex.MNC: _params(q=0.881, ub=18.0, cartwl=1, softshat=1),
    # 18 — BTC: UB=85, Q=0.889, QDAM=0.85, THNCHL=1
    FH80ArmorIndex.BTC: _params(q=0.889, qdam=0.85, ub=85.0, thnchl=1),
    # 19 — WWI_CLA: Q=0.889
    FH80ArmorIndex.WWI_CLA: _params(q=0.889),
    # 20 — WWII_CLA: UB=45, then AVE1930 (Q stays at default 1.0)
    FH80ArmorIndex.WWII_CLA: _ave1930(q=1.0, ub=45.0),
    # 21 — WWII_CLA2: Q=1.025, UB=45, then AVE1930
    FH80ArmorIndex.WWII_CLA2: _ave1930(q=1.025, ub=45.0),
    # 22 — AVE_1898: Q=0.787, CARTWL=2
    FH80ArmorIndex.AVE_1898: _params(q=0.787, cartwl=2),
    # 23 — AVE_1911: Q=0.85
    FH80ArmorIndex.AVE_1911: _params(q=0.85),
    # 24 — AVE_1922: Q=0.9
    FH80ArmorIndex.AVE_1922: _params(q=0.9),
    # 25 — AVE_1930: defaults plus AVE1930 promotion (no Q override; uses Q=1.0 default)
    FH80ArmorIndex.AVE_1930: _ave1930(q=1.0),
}

assert len(ARMOR_TABLE) == 25


def get_armor_params(armor_index: FH80ArmorIndex | int) -> FH80ArmorParams:
    """Look up the FH80ArmorParams for the given armor index (1-25).

    Direct port of `ON ARMOR GOTO` in SUB ARMORINFO (FH80SBM1.BAS:579).
    """
    idx = FH80ArmorIndex(armor_index)
    return ARMOR_TABLE[idx]


# ---------------------------------------------------------------------------
# Per-call adjustments (depend on plate thickness or other runtime state)
# ---------------------------------------------------------------------------


def harvey_q_modifier(plate_thickness_in: float) -> float:
    """Harvey-only Q modifier applied to base Q values (BAS lines 575-577).

    THARVEYMAX = min(TA, 20)
    QVELHTHICK = -0.027917·THARVEYMAX + 1.2525
    QVELHTHIN  = (-0.035·THARVEYMAX + 1.28) · QVELHTHICK

    QVELHMULT = QVELHTHIN if TA < 8 else QVELHTHICK
    Final Q in BAS:  Q = base · 0.982 · QVELHMULT^(1/1.21)

    NOTE: the BAS also sets `QDAM = 0.864 · Q` for Harvey armors
    (FH80SBM1.BAS:587/593) — the raw ARMOR_TABLE rows carry qdam = q for
    Harvey, so any consumer of `get_armor_params(HARVEY_*)` must apply
    BOTH this Q modifier and the 0.864 QDAM rule (the BL pipeline does
    this when building its runtime armor params).

    TA, THARVEYMAX, QVELHTHICK, QVELHTHIN and QVELHMULT are SINGLE; the
    returned factor `.982 * QVELHMULT ^ (1 / 1.21)` is the unrounded
    sub-expression of BAS:587/593 (the caller multiplies by QBASE and stores
    the SINGLE Q). `1 / 1.21` divides by the SINGLE constant 1.21.
    """
    ta = f32(plate_thickness_in)
    tharveymax = ta if ta <= 20 else 20.0
    qvelhthick = f32(f32(-0.027917) * tharveymax + f32(1.2525))
    qvelhthin = f32((f32(-0.035) * tharveymax + f32(1.28)) * qvelhthick)
    qvelhmult = qvelhthin if ta < 8 else qvelhthick
    return f32(0.982) * (qvelhmult ** (1.0 / f32(1.21)))


def kcaa_1911_q_for_thickness(plate_thickness_in: float) -> float:
    """KCAA1911 Q is 0.877 if TA < 8.11", else 0.828 (BAS line 603).

    TA, the literal 8.11 and Q are SINGLE."""
    return f32(0.877) if f32(plate_thickness_in) < f32(8.11) else f32(0.828)


def harvey_thnchl_for_ub(ub: float) -> int:
    """Harvey THNCHL is 1 if computed UB > 75, else 0 (BAS lines 590, 596)."""
    return 1 if ub > 75.0 else 0
