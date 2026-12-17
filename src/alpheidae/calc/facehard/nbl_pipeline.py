"""Faithful Python port of the FACEHARD 8.0 NBL/HBL calculation pipeline.

Ports the calculation flow from FH80MAIN.BAS:637-905 (CALCBL block) plus the
following SUBs: PROJQMODS (FH80SBM1.BAS:1146), CALCVDF (FH80SBM1.BAS:709),
SHTRMULTSELECT (FH80SBM2.BAS:1168), MODIFYVDF (FH80SBM2.BAS:478).

Master FACEHARD NBL formula (FH80MAIN.BAS:883):
    VLTRU = (TEFF · MO / (PENCONST · PNL · POLMOD))^VXP

where:
    TEFF      = TP + WD + CMT + BKEFF      (effective plate thickness incl. backing)
    TP        = TA · Q                     (plate thickness × armor quality)
    MO        = unshattered obliquity multiplier (from SETOBMULT)
    PENCONST  = 1.9822e-6 · D · SC · DEN   (FH80MAIN.BAS:741)
    SC        = scale factor (from SCALEFACTOR)
    DEN       = (W/D³)^0.2                 (FH80MAIN.BAS:650)
    PNL       = projectile penetration quality (PLM with cap-loss adjustment)
    POLMOD   = projectile lower-limit damage modifier (PROJQMODS)
    VXP       = 1/1.21 ≈ 0.826              (FH80SBM1.BAS:885)

With gratitude to Nathan Okun for sharing his work.

SCOPE
- Everything FACEHD80 computes for its "ballistic limits" page: the eight
  rows N1-N4 / H1-H4 (VLTRU, VLSHAT, VLSHATMAX, VLND and the matching
  holing limits), SHAT / NSSHAT detection, and the BLPLUSEX dispatch that
  picks VLMT / VHOL / VLDAM / VHDAM and sets the row markers.
- Plate inputs: all 25 armors, the CHANGEARMOR parameter overrides,
  curved plate, wood / cement / metal backing (ARMORBACK).
- Projectile inputs: all 102 entries, and the nose-covering questions of
  FH80MAIN.BAS:286-402 (cap removed, cap head / windscreen removed, hood
  removed, windscreen only removed) plus the 15-20 degree "zone of mixed
  results" answer.
- Obliquity 0 to MAXOB (75 degrees, or 80 when TPCAL < THIN), as the BAS
  accepts it.
The post-impact chain (deflection, damage flags, plugs, remaining velocity,
effective limit) lives in damage.py and effective_velocity.py.

NUMERICS
FACEHD80 is compiled QuickBASIC 4.5: every variable without a `#` suffix is
SINGLE precision. Expressions are evaluated at higher precision and rounded
when stored. Where a stored value is later compared with a threshold or fed
to INT(), that rounding decides the outcome on exact ties (6 in of 0.90-
quality plate against a 12 in shell is TPCAL = .45 = THIN exactly), so each
assignment below is rounded with `f32()` the way the BAS variable is.
`PENCONST#` is the one DOUBLE variable in the chain.
"""

from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass

from alpheidae.calc.facehard.armor_info import (
    ARMOR_TABLE,
    FH80ArmorIndex,
    FH80ArmorParams,
    harvey_q_modifier,
    harvey_thnchl_for_ub,
    kcaa_1911_q_for_thickness,
)
from alpheidae.calc.facehard.face_calc import calc_variable_ub
from alpheidae.calc.facehard.projectile_data import FH80Nation, FH80Projectile, get_projectile
from alpheidae.calc.facehard.qb import BasicNotANumber, f32
from alpheidae.calc.facehard.scaling import scale_factor
from alpheidae.calc.facehard.thresholds import get_thin_thresholds
from alpheidae.calc.obliquity.base import ObliquityModel
from alpheidae.calc.obliquity.fh80_table import Fh80TableModel

# --- Module constants from FH80SBM1.BAS:885-890 (SUB INITVALHDR) ----------

# All of these are SINGLE variables / literals in the BAS, so they carry
# single-precision values (see qb.f32). `VXP = 1 / 1.21` divides by the
# SINGLE constant 1.21 and stores the quotient in a SINGLE.
VXP = f32(1.0 / f32(1.21))     # = 0.8264462351799011
VDFHARVEY = f32(0.13)
VDFSTDWW1 = f32(0.1256839)
VDFSTDWW2 = f32(0.09)
VDFBRK = f32(0.02)
PENCONST_C = f32(1.9822e-6)    # FH80MAIN.BAS:741
_POINT67 = f32(0.67)           # `.67` SINGLE literal (TD/D thresholds)
_RAD = f32(57.29578)           # degrees per radian, as written in the BAS


# --- Inputs and outputs --------------------------------------------------


@dataclass(frozen=True, slots=True)
class FacehardInputs:
    """Everything FACEHD80 asks for before it prints the ballistic limits.

    The fields mirror the program's prompts; an input the program would
    reject (it re-prompts) raises ValueError here.
    """

    armor: FH80ArmorIndex | int
    nation: FH80Nation | int
    projectile_index: int
    plate_thickness_in: float          # TA — actual plate thickness, > 0
    diameter_in: float                 # D, > 0
    # WT as typed at the prompt: the TOTAL weight with every nose covering
    # the shell was fired with (FH80SBM2.BAS:331-343). Coverings lost before
    # impact are described by the *_removed answers below, not by lowering
    # this number.
    weight_lb: float
    obliquity_deg: float               # OB, 0 .. MAXOB (75; 80 on thin plate)
    # WB — body weight without AP cap / hood / windscreen (FH80SBM2.BAS:
    # 359-367): WT/2 <= WB <= WT, and WB = WT means "no nose coverings".
    # None is accepted only where the program's answer provably does not
    # depend on WB: a hard-capped or uncapped projectile with every nose
    # question answered "no". A soft cap or hood needs it (SOFTQPMAX).
    body_weight_lb: float | None = None
    # VS — a whole number 1..4000 ft/sec (FH80MAIN.BAS:421-427). It does not
    # change the eight N/H rows; it does select the nose-only-shatter state
    # (MINSHVEL) and several dispatch lids, hence VLMT/VHOL and the markers.
    striking_velocity_fps: float = 0.0
    # "Has the AP Cap (and all other nose coverings) been removed?"
    # (FH80MAIN.BAS:317-320, asked for a capped shell) or "Have both Hood, if
    # any, and Windscreen been removed?" (MAIN:360-362, asked for a hooded or
    # uncapped one). Yes means WT = WB and no cap.
    cap_removed: bool = False
    # "Have the Windscreen and Cap Head been removed?" (MAIN:323-352) —
    # Japanese Type 88 / 91 / 1 only. For the capped types (CAPHD = 2) the
    # program then asks the combined weight of windscreen and cap head
    # (WCHWT, 0 <= WCHWT < WT - WB) and applies CAPHDLOSS; for the uncapped
    # 15.5 / 20.3 cm Type 91 (CAPHD = 1) it sets WT = WB.
    caphd_removed: bool = False
    caphd_windscreen_weight_lb: float = 0.0
    # "Has only the Windscreen, if any, been removed?" (MAIN:364-385) and its
    # weight WWT (0 <= WWT <= WT - WB; equality only for an uncapped shell).
    windscreen_removed: bool = False
    windscreen_weight_lb: float = 0.0
    # CURV input (FH80MAIN.BAS:226-230) — strongly curved plate (dome,
    # cylinder, ellipse, turret face). Drives CRVFLAG (BAS:978-979):
    # CRVFLAG=1 ⇔ CURV=1 ∧ OB>45° ∧ SHATRES<2. The curved-plate rule
    # then propagates into the post-impact damage chain (CRVRL=1 when
    # PENFLG=1) and into the dispatch (suppresses body damage for strong
    # steel projs at OB>45°).
    curved_plate: bool = False
    # ARMORBACK chain (FH80MAIN.BAS:241-263) — backing materials behind the
    # face-hardened plate that add to TEFF (effective penetration thickness)
    # but do not modify projectile damage. Default zero = no backing.
    backing_wood_in: float = 0.0
    backing_cement_in: float = 0.0
    backing_metal_total_in: float = 0.0
    backing_metal_type: int = 5  # 1-5 per BACKPRINT (Q=0.6/0.7/0.8/0.9/1.0)
    backing_num_plates: int = 1
    # CHANGEARMOR (FH80MAIN.BAS:1719-1772): "Do you want to modify armor
    # plate's parameters?" None = keep the table value. Accepted ranges are
    # SETVALUE's (FH80SBM1.BAS:1350-1400): UB 1..100, truncated to a whole
    # number, and THNCHL is then re-derived as UB > 75; Q >= .1;
    # .1 <= QDAM <= Q; CARTWL / SOFTSHAT / THKTHN in {0, 1, 2}; CMPND /
    # THNCHL in {0, 1}.
    user_ub_override: float | None = None
    user_q_override: float | None = None
    user_qdam_override: float | None = None
    user_cartwl_override: int | None = None
    user_cmpnd_override: int | None = None
    user_thnchl_override: int | None = None
    user_softshat_override: int | None = None
    user_thkthn_override: int | None = None
    # Answer to the "INSIDE SOFT AP CAP & HOOD 15-20 DEGREE SHATTER ZONE OF
    # MIXED RESULTS ... Do you wish the projectile's SOFT AP cap or HOOD to
    # work?" prompt (FH80MAIN.BAS:536-545). Only consulted when the BAS would
    # ask it (15 < OB <= 20 with a soft cap or hood).
    softcap_works_in_zomr: bool = True


@dataclass(frozen=True, slots=True)
class FacehardOutputs:
    """Computed NBL/HBL plus all intermediates and an audit trail.

    `vlmt_nbl_fps` and `vhol_hbl_fps` are the dispatched ballistic limits
    VLMT / VHOL (BLPLUSEX, FH80MAIN.BAS:994-1193): the rows marked `-!-` or
    `-!#-` on FACEHD80's limits page. They equal VLTRU / VHTRU in the plain
    unshattered case and one of the shatter or undamaged rows otherwise. The
    eight rows themselves are in `intermediates` — N1..N4 = VLTRU, VLSHAT,
    VLSHATMAX, VLND; H1..H4 = VHTRU, VHSHAT, VHSHATMAX, VHND.
    """

    vlmt_nbl_fps: float                # VLMT — final dispatched NBL
    vhol_hbl_fps: float                # VHOL — final dispatched HBL
    intermediates: dict[str, float]
    audit: list[str]
    # Selected armor and projectile for downstream display
    armor_params: FH80ArmorParams
    projectile: FH80Projectile
    # Page-2 row markers as set by BLPLUSEX (FH80MAIN.BAS:975-1190), keyed
    # "N1".."N4", "H1".."H4": "-!#-" / "-!-" / "-#-" / "".
    markers: dict[str, str] = dataclasses.field(default_factory=dict)


# --- Subroutine ports ----------------------------------------------------


def _apply_ppplus(armor: FH80ArmorParams, proj: FH80Projectile) -> float:
    """Compute PPLUS bonus — FH80MAIN.BAS:659-694.

    Weak-plate bonus to projectile quality:
      - COMPOUND armor: +0/+0.1/+0.1/+0.2 by projectile shatres/braak/bend
      - Thin-chill armor: +0/+0/+0/+0.1 similarly
      - Otherwise 0
    """
    if armor.cmpnd == 1:
        if proj.shatres == 2:
            return 0.0
        if proj.braak == 2:
            return f32(0.1)
        if proj.bend == 2:
            return f32(0.1)
        return f32(0.2)
    if armor.thnchl == 1:
        if proj.shatres == 2 or proj.braak == 2 or proj.bend == 2:
            return 0.0
        return f32(0.1)
    return 0.0


def compute_caphdloss(caphd: int, caphd_removed: bool, ob_deg: float) -> float:
    """Port of FH80MAIN.BAS:442-448 — CAPHDLOSS for JAP Type 88/91/1 cap-head.

    CAPHDLOSS only fires when the projectile carries CAPHD=2 (Japanese Type
    88/91/1 family) AND the user has flagged the cap-head as removed
    (post-water-entry or impact-stripped scenarios).

    Formula:
      OB <  45° : CAPHDLOSS = 0.045
      OB >= 45° : CAPHDLOSS = 0.045 · cos²(2·(OB - 45°))

    The pipeline calls it once and threads the value into PLM (BAS:703) and
    PDM (BAS:720). It is 0 unless CAPHD = 2 (capped Japanese Type 88 / 91 /
    1, Japan 8-9) and the cap head was declared removed (CAPHDRMV = 1).
    """
    if caphd != 2 or not caphd_removed:
        return 0.0
    loss = f32(0.045)
    if ob_deg >= 45.0:
        loss = f32(loss * math.cos(2.0 * (ob_deg - 45.0) / _RAD) ** 2)
    return loss


def compute_softqpmax(weight_lb: float, body_weight_lb: float) -> float:
    """Port of FH80SBM2.BAS:370-372 SOFTQPMAX computation.

    `SOFTQPMAX = 1 - (1.1·(WT-WB)/WT - 0.0268)` with INT(1000·x + .5)/1000
    rounding and a 1.0 ceiling. Models the energy loss when a soft AP cap
    or hood is stripped from the projectile body on impact.

    With no nose covering to lose (WT = WB) this returns 1.0 (no penalty).
    """
    wt = f32(weight_lb)
    wb = f32(body_weight_lb)
    softqp_tmp = f32(1.0 - (f32(1.1) * ((wt - wb) / wt) - f32(0.0268)))
    softqpmax = f32(math.floor(1000.0 * softqp_tmp + 0.5) / 1000.0)
    if softqpmax > 1.0:
        softqpmax = 1.0
    return softqpmax


def _apply_proj_quality(proj: FH80Projectile, ppplus: float, hard: int,
                        softqpmax: float, caphdloss: float = 0.0) -> float:
    """PLM = projectile quality with cap-loss adjustment.

    Port of FH80MAIN.BAS:698-712:
      - if PLIM > 1 and APCAP != HARD: PLM = 1 (cap improvement lost)
      - else: PLM = PLIM - CAPHDLOSS
      - if PLM < 1: PLM += PPLUS, capped at SOFTQPMAX (HARD=±1) or 1.0 else.
    """
    if proj.plim > 1.0 and proj.apcap != hard:
        plm = 1.0
    else:
        plm = f32(proj.plim - caphdloss)
    if plm < 1.0:
        plm = f32(plm + ppplus)
        # MAXPLM = SOFTQPMAX for soft cap or hood; 1.0 otherwise (BAS:709)
        maxplm = softqpmax if abs(hard) == 1 else 1.0
        if plm > maxplm:
            plm = maxplm
    return plm


def _apply_pdm_quality(proj: FH80Projectile, ppplus: float, hard: int,
                       caphdloss: float = 0.0) -> float:
    """PDM = projectile damage-resistance quality with cap-loss adjustment.

    Port of FH80MAIN.BAS:716-722:
      IF (PLIM > 1) AND (APCAP <> HARD): PDM = PDAM * (1 - (PLIM-1)/PLIM)
      ELSE                              : PDM = PDAM - CAPHDLOSS
      IF (PDM > 0) AND (PDM < 1)        : PDM = PDM + PPLUS

    CAPHDLOSS comes from `compute_caphdloss`; 0 in the common case.
    """
    if proj.plim > 1.0 and proj.apcap != hard:
        pdm = f32(proj.pdam * (1.0 - (proj.plim - 1.0) / proj.plim))
    else:
        pdm = f32(proj.pdam - caphdloss)
    if 0.0 < pdm < 1.0:
        pdm = f32(pdm + ppplus)
    return pdm


def _apply_us_mk8_extreme_conditions(
    nation: int, projectile_index: int, ppplus: float,
    td_over_d: float, obliquity_deg: float,
) -> tuple[float, float, float, float, bool]:
    """Port of FH80MAIN.BAS:725-734 — "SPECIAL BEST U.S. PROJ LOGIC FOR
    IMPACT EXTREME CONDITIONS AGAINST TOUGH PLATES".

    For US projectile class 20 (the last-Mod WWII AP shells) with no PPLUS
    bonus, when DAMCHK = (TD/D) · OB > 32.175 the BAS says "USE NEXT-BEST
    PROJ (= 19)": PLM = PDM = .94, CRITAGL = NSDAMAGL = 25 — class 19's
    values. DAMCHK is a SINGLE variable compared with a SINGLE literal, so a
    product that is a hair above 32.175 in double precision still ties.

    Returns (plm_override, pdm_override, critagl_override, nsdamagl_override,
    fired). Caller uses overrides only when fired=True.
    """
    if nation != 1 or projectile_index != 20 or ppplus != 0.0:
        return 0.0, 0.0, 0.0, 0.0, False
    damchk = f32(td_over_d * obliquity_deg)   # DAMCHK is a SINGLE variable
    if damchk > f32(32.175):
        return f32(0.94), f32(0.94), 25.0, 25.0, True
    return 0.0, 0.0, 0.0, 0.0, False


def projqmods(
    proj: FH80Projectile,
    obliquity_deg: float,
    td_over_d: float,  # TCAL = TD/D where TD = TA·QDAM
) -> tuple[float, float]:
    """Port of FH80SBM1.BAS:1146-1173 SUB PROJQMODS.

    Computes POLMOD (lower-limit / NBL projectile damage modifier) and POIMOD
    (effective-limit / EBL modifier) from projectile damage coefficients
    ALD/BLD/CLD and AED/BED/CED, plus light-case (LTCASE=2) effects.
    """
    lcdam = 0.5 if (proj.ltcase == 2 and td_over_d > _POINT67) else 0.0
    oprime = min(obliquity_deg, 60.0)  # cap at 60° per BAS:1153

    lcmod = f32(lcdam * (td_over_d - _POINT67))
    polmod = f32(1.0 + proj.cld * oprime - proj.ald * td_over_d * (oprime ** proj.bld) - lcmod)
    if polmod > 1.0:
        polmod = 1.0
    if polmod < f32(0.1):
        polmod = f32(0.1)

    if proj.aed < 0:
        poimod = polmod  # no-op when AED<0
    else:
        poimod = f32(1.0 + proj.ced * oprime - proj.aed * td_over_d * (oprime ** proj.bed) - lcmod)
        if poimod > 1.0:
            poimod = 1.0
        elif poimod < f32(0.095):
            poimod = f32(0.095)

    return polmod, poimod


def calc_vdf(armor: FH80ArmorParams, proj: FH80Projectile,
             armor_idx: FH80ArmorIndex, hard: int,
             obliquity_deg: float) -> tuple[float, float]:
    """Port of FH80SBM1.BAS:709-760 SUB CALCVDF.

    Returns (VDFSTD, VDFBND) — velocity holing differential constants.
    """
    is_harvey = armor_idx in (FH80ArmorIndex.HARVEY_MS, FH80ArmorIndex.HARVEY_NIS)

    # VDFSTD selection (BAS:730-742)
    if armor.thkthn > 0 or (proj.braak > 0 and proj.ltcase == 2 and abs(hard) == 1):
        vdfstd = VDFSTDWW2
    elif is_harvey:
        vdfstd = VDFHARVEY
    else:
        vdfstd = VDFSTDWW1

    # VDFBND for British deformable non-Cardonald projectiles (BAS:746-757).
    # Port of:
    #   IF ((BEND = 1) AND (CARDONALD = 0)) THEN
    #     OBVDF = OB; IF OB < 22.5 THEN OBVDF = 22.5; IF OB > 45 THEN OBVDF = 45
    #     VDFVAL = (π/2) · (2·(OBVDF-22.5)/22.5 + 1)
    #     VDFBND = (VDFUSED/(DIF1+DIF2)) · (DIF1·(1 - sin(VDFVAL))/2 + DIF2)
    if proj.bend == 1 and proj.cardonald == 0:
        vdfused = vdfstd  # CALCVDF sets VDFUSED = VDFSTD as default for non-deforming
        obvdf = obliquity_deg
        if obvdf < 22.5:
            obvdf = 22.5
        if obvdf > 45.0:
            obvdf = 45.0
        ninetydeg = f32(90.0 / _RAD)
        vdfval_rad = f32(ninetydeg * (2.0 * ((obvdf - 22.5) / 22.5) + 1.0))
        dif1 = f32(0.08)
        dif2 = f32(0.01)
        vdfbnd = f32((vdfused / (dif1 + dif2)) * (
            dif1 * (1.0 - math.sin(vdfval_rad)) / 2.0 + dif2
        ))
    else:
        vdfbnd = 0.0

    return vdfstd, vdfbnd


def compute_pnlshat_pshmax(
    proj: FH80Projectile, pnl: float,
    weight_lb: float, body_weight_lb: float,
    obliquity_deg: float, lcmod: float,
    softqpmax: float = 1.0,
) -> tuple[float, float]:
    """Port of FH80MAIN.BAS:805-835 — PNLSHAT / PSHMAX.

    PNLSHAT is the projectile-quality factor applied in shatter-regime
    velocity calcs; PSHMAX is the max allowable PNLSHAT (clamped by
    soft-cap energy loss).

    Returns (pnlshat, pshmax).
    """
    if proj.ltcase > 0 or proj.braak > 0:
        pnlshat = pnl
        if proj.ltcase == 2:
            pnlshat = f32(pnlshat * (1.0 - lcmod))
        # Soft AP cap or hood (APCAP = ±1) WITH a windscreen layer (WT != WB)
        # steals extra energy; otherwise capped at 1.0.
        if abs(proj.apcap) == 1 and weight_lb != body_weight_lb:
            pshmax = softqpmax
        else:
            pshmax = 1.0
        if pnlshat < f32(0.095):
            pnlshat = f32(0.095)
        if pnlshat > pshmax:
            pnlshat = pshmax
    else:
        pnlshat = 1.0
        pshmax = 1.0

    # BEND=1 transition: PNLSHAT ramps to PSHMAX between OB=15 and OB=30
    # (FH80MAIN.BAS:829-835) — bending-damage failure mode swaps to shatter.
    if proj.bend == 1 and pnlshat < 1.0:
        if obliquity_deg >= 30.0:
            pnlshat = pshmax
        elif obliquity_deg > 15.0:
            pnlshat = f32(pnlshat + (pshmax - pnlshat) * (obliquity_deg - 15.0) / 15.0)

    return pnlshat, pshmax


def compute_shatvdf(vdfstd: float, obliquity_deg: float) -> float:
    """Port of FH80MAIN.BAS:856-863 — SHATVDF.

    Defines the shatter HBL-to-NBL gap multiplier:
      OB <= 45: SHATVDF = 1 / (1 - VDFSTD)
      OB >  45: SHATVDF = 1 / (1 - VDFSTD * cos(2·(OB-45°))^8) — gap narrows
    """
    if obliquity_deg <= 45.0:
        return f32(1.0 / (1.0 - vdfstd))
    return f32(1.0 / (1.0 - (vdfstd * math.cos(2.0 * (obliquity_deg - 45.0) / _RAD) ** 8)))


def compute_shatter_velocities(
    teff: float, mshat: float, penconst: float,
    shatmult: float, pshmax: float, pnlshat: float,
    shatvdf: float,
) -> tuple[int, int, int, int]:
    """Port of FH80MAIN.BAS:868-879 — VLSHAT / VLSHATMAX / VHSHAT / VHSHATMAX.

    Returns (vlshat, vhshat, vlshatmax, vhshatmax) all rounded to int via floor.
    """
    # A check of the port's own, not a BAS statement (FH80MAIN.BAS:868-879
    # has none) and never true with FACEHD80's tables: MSHAT >= 1 for every
    # accepted obliquity (FH80SBM1.BAS:1313-1345), PSHMAX is 1 or SOFTQPMAX
    # >= .477 because WB >= WT/2 (FH80MAIN.BAS:808-812, FH80SBM2.BAS:366-372),
    # and PNLSHAT is clamped to [.095, PSHMAX] (FH80MAIN.BAS:815-817). It
    # turns a broken table or caller into an error instead of four zeros.
    if mshat <= 0 or pshmax <= 0 or pnlshat <= 0:
        raise ArithmeticError(
            "FACEHARD: a shatter term (MSHAT, PSHMAX or PNLSHAT) is not "
            "positive, which FACEHD80's own tables cannot produce")

    # VHSHATMAX: best-possible shatter HBL (perfect projectile, normal OB MSHAT)
    vhshatmax = f32((teff * shatmult * mshat / (penconst * pshmax)) ** VXP)
    vhshatmax = math.floor(vhshatmax)
    # VLSHATMAX: best-possible shatter NBL derived from VHSHATMAX
    vlshatmax = math.floor(f32(shatvdf * vhshatmax))

    # VHSHAT: actual shatter HBL with damage-quality PNLSHAT
    vhshat = f32((teff * shatmult * mshat / (penconst * pnlshat)) ** VXP)
    vhshat = math.floor(vhshat)
    # Rounding-error fix (BAS:877)
    if abs(vhshat - vhshatmax) <= 1:
        vhshat = vhshatmax
    # VLSHAT: shatter NBL derived from VHSHAT
    vlshat = math.floor(f32(shatvdf * vhshat))

    return vlshat, vhshat, vlshatmax, vhshatmax


def shtrmult_select(armor: FH80ArmorParams, proj: FH80Projectile,
                    armor_idx: FH80ArmorIndex, plate_thickness_in: float,
                    obliquity_deg: float, hard: int, nsshat: int = 0) -> float:
    """Port of FH80SBM2.BAS:1168-1199 SUB SHTRMULTSELECT.

    Returns SHATMULT — multiplier for shattered-projectile NBL/HBL.

    NSSHAT (FH80SBM2.BAS:1184, 1186) is the nose-only-shatter flag from
    detect_shat_state (FH80MAIN.BAS:455-567):
      - NSSHAT=1: nose-only shatter, soft-cap/SOFTSHAT rule
        (BAS:1184 1.2 case fires only here)
      - NSSHAT=0: complete shatter; NSSHAT=2: nose-only shatter via the
        low-velocity MINSHVEL rule (BAS:1186 1.4 case fires for 0/2 —
        or anytime OB > 20°)

    BAS scoping quirk, faithfully reproduced: the two worst-case clamps
    at FH80SBM2.BAS:1192-1193 sit between ELSE and END IF, so in
    QuickBASIC they execute ONLY in the ELSE (SHATMULT=1.3) branch —
    never after the Harvey / 1.2 / 1.4 assignments. Okun's comment at
    :1191 ("WORST CASE ... IS PLIM = .85 & SHATMULT = 1.4") suggests he
    intended them globally, but the code as written scopes them, and the
    BAS code is ground truth.
    """
    is_harvey = armor_idx in (FH80ArmorIndex.HARVEY_MS, FH80ArmorIndex.HARVEY_NIS)
    if is_harvey:
        if plate_thickness_in >= 8.0:
            shatmult = 1.0
        else:
            shatmult = f32(1.25 - 0.03125 * f32(plate_thickness_in))
    elif (
        armor.softshat == 2 and abs(hard) == 1
        and nsshat == 1
        and obliquity_deg <= 20.0
    ):
        # BAS:1184 — 1.2 bonus for improved British WWI plates with regular
        # soft-capped proj at OB ≤ 20° AND NSSHAT=1 (nose-only shatter).
        # Ported for the source mapping; FACEHD80 can never take this arm.
        # NSSHAT = 1 is set only at FH80MAIN.BAS:526-527, for a soft cap
        # (HARD = 1) with SHAT = 1 at OB <= 20, and FH80MAIN.BAS:513 gives
        # such a cap SHAT = 1 only when SOFTSHAT = 1 - never 2. (Checked over
        # all 16,796,160 combinations of the shatter logic's discrete inputs.)
        shatmult = f32(1.2)
    elif (
        armor.softshat == 1 and hard < 3 and proj.bend == 0
        and (nsshat == 0 or nsshat == 2 or obliquity_deg > 20.0)
    ):
        # BAS:1186 — 1.4 bonus for best-SOFTSHAT plates when proj has either
        # complete shatter (NSSHAT=0/2) or nose-only shatter at OB > 20°.
        shatmult = f32(1.4)
    else:
        shatmult = f32(1.3)
        # Worst-case clamp (BAS:1192-1193) — inside the ELSE arm only;
        # see the scoping-quirk note in the docstring.
        if (proj.plim / shatmult) < f32(0.607):
            shatmult = f32(proj.plim / f32(0.607))
        if shatmult < 1.0:
            shatmult = 1.0
    return shatmult


@dataclass(frozen=True, slots=True)
class ShatState:
    """Result of FH80 SHAT/NSSHAT detection (FH80MAIN.BAS:455-567)."""

    shat: int          # 0 = no shatter, 1 = shatter
    nsshat: int        # 0 = none, 1/4 = soft-cap or hood nose-only-shatter rule,
                       # 2 = nose-only by low-velocity, 3 = curved-plate-rule
    cart: int          # working cartwheel flag (0 if SHAT=1, else CARTWL)
    hf: int            # high-flag: 1 if SHAT=0 AND OB>70° (no complete pen)
    minshvel: float    # min velocity for full (vs nose-only) shatter
    shatprt: int       # informational flag for "no shatter" reason printout
    zomr_asked: int = 0  # 1 when FACEHD80 would put the 15-20° question


def detect_shat_state(
    proj: FH80Projectile, armor: FH80ArmorParams,
    armor_idx: FH80ArmorIndex,
    hard: int, td_over_d: float,
    ob_deg: float, vs_fps: float,
    caphd: int = 0,
    softcap_works_in_zomr: bool = True,
) -> ShatState:
    """Port of FH80MAIN.BAS:455-567 — SHAT / NSSHAT / CART / HF detection.

    Determines whether the projectile shatters on impact and the cap-related
    nose-only-shatter sub-state. Outputs flow into:
      - dispatch (SHAT=1 sub-trees at FH80MAIN.BAS:998-1012, 1180-1193)
      - SHATRDAM (FH80SBM2.BAS:1154-1166) for damage-flag wiring
      - shtrmult_select (NSSHAT picks the 1.2 / 1.4 shatter multipliers)
      - PLUGCALC (CART=0 if SHAT=1; SHAT enlarges plug)

    Inputs are the SINGLE values the BAS holds (OB, VS) and the unrounded
    quotient TD / D, which the BAS compares without storing it.

    The 15 < OB <= 20 "zone of mixed results" question for soft caps and
    hoods (BAS:536-545) is interactive in the BAS; `softcap_works_in_zomr`
    is the answer (Y = the cap or hood works, the default), and `zomr_asked`
    in the result says whether FACEHD80 would have asked.

    `caphd` is the Japanese cap-head flag (FH80SBM2.BAS:344-353): 1 for the
    uncapped 15.5 / 20.3 cm Type 91, 2 for the capped Type 88 / 91 / 1.
    """
    shat = 0
    nsshat = 0
    cart = armor.cartwl
    shatprt = 0

    obrad = f32(ob_deg / _RAD)
    cos_ob = math.cos(obrad)

    # TOTHNFLG — plate too thin to damage steel proj much (BAS:464-465).
    tothnflg = 0
    if cos_ob > 0 and (td_over_d / cos_ob) < 0.25:
        tothnflg = 1

    skipshtr = 0  # 0 = continue, 1 = skip (no shatter), 2 = check ZOMR

    # First-tier check chain (BAS:466-498)
    cond1 = (proj.shatres != 2) or (
        proj.shatres == 2 and hard == 1 and ob_deg < 20.0
    )
    if cond1 and tothnflg == 1:
        if armor.cmpnd == 1:
            skipshtr = 2
        else:
            skipshtr = 1
            shatprt = 1
    elif proj.shatres != 2 and armor_idx in (
        FH80ArmorIndex.HARVEY_MS, FH80ArmorIndex.HARVEY_NIS,
    ):
        # Harvey vs steel proj: only weakest projectiles can shatter
        if proj.braak < 2 or proj.bend == 2:
            skipshtr = 1
            shatprt = 2
    elif armor.cmpnd == 1:
        # Compound armor logic (BAS:480-497)
        skipshtr = 2  # default — check ZOMR
        if proj.shatres == 2:
            # Chilled cast iron projectile
            if hard == 0:
                shat = 1
                cart = 0
                skipshtr = 1
        else:
            # Steel proj vs compound — never shatters
            skipshtr = 1
            shatprt = 3

    # SKIPSHTR dispatch (BAS:499-500):
    #   SKIPSHTR=1 → GOTO IRONPROJ — skips the regular shatter logic,
    #     the NSSHAT rules, the CASTIRONCMPND ZOMR prompt AND the
    #     MINSHVEL block (IRONPROJ label is at BAS:569, past all of them).
    #   SKIPSHTR=2 → GOTO CASTIRONCMPND — skips only the regular shatter
    #     + NSSHAT logic; ZOMR and MINSHVEL still run.
    minshvel = 0.0   # stays 0 when GOTO IRONPROJ skips MAIN:562
    zomr_asked = 0
    if skipshtr != 1:
        # Regular shatter logic (BAS:508-533) — only when not skipped
        if skipshtr == 0:
            toothick = 1 if td_over_d >= _POINT67 else 0

            if hard == 0 or hard == -1:
                # No cap or hood vs most FH armor → shatter
                shat = 1
            elif hard == 1:
                # Soft cap: works only at OB ≤ 20° AND not vs SOFTSHAT=1 armor
                if ob_deg > 20.0 or armor.softshat == 1:
                    shat = 1
            elif hard == 3:
                # Tough cap: shatters only on softshat=1 + thick + high-OB
                if armor.softshat == 1 and toothick == 1 and ob_deg > 30.0:
                    shat = 1
            elif caphd == 1 and hard == 2:
                # JAP Type 91 with cap head still attached
                shat = 1

            # NSSHAT detection (BAS:526-532)
            if shat == 1:
                if hard == 1 and (
                    (armor.softshat == 2 and proj.cardonald < 2)
                    or armor.softshat == 1
                ) and ob_deg <= 20.0:
                    nsshat = 1
                elif (
                    hard == -1 and armor.softshat == 0
                    and proj.shatres < 2 and ob_deg <= 20.0
                ):
                    nsshat = 4

        # CASTIRONCMPND label — Z-O-M-R prompt at OB ∈ (15°, 20°] with soft
        # cap (BAS:536-545). User chooses; default = soft cap works.
        if 15.0 < ob_deg <= 20.0 and abs(hard) == 1:
            zomr_asked = 1
            if not softcap_works_in_zomr:
                shat = 1
                cart = 0
                nsshat = 0

        # MINSHVEL — nose-only-shatter velocity cutoff (BAS:562-567).
        minshvel = 1.0
        if shat == 1 and nsshat == 0:
            if proj.nsdamagl > 0 and ob_deg <= 15.0:
                vnoshatmax = 1170.0
                nsvalue = f32(proj.nsdamagl / 20.0)
                minshvel = f32(1.0 + math.sqrt(nsvalue) * vnoshatmax * cos_ob)
                if vs_fps < minshvel:
                    nsshat = 2

    # IRONPROJ label — final adjustments (BAS:569-575)
    if shat == 1:
        cart = 0
    hf = 1 if (shat == 0 and ob_deg > 70.0) else 0

    return ShatState(
        shat=shat, nsshat=nsshat, cart=cart, hf=hf,
        minshvel=minshvel, shatprt=shatprt, zomr_asked=zomr_asked,
    )


def modify_vdf_basic(
    vltru: float, vlnd: float,
    vdfstd: float, vdfbnd: float,
    armor_idx: FH80ArmorIndex,
    plate_thickness_in: float,
    proj: FH80Projectile,
    armor: FH80ArmorParams,
    vlshat: int, vlshatmax: int,
    vhshat: int, vhshatmax: int,
    *,
    shatvdf: float = 0.0,
    vltruwk: float | None = None,
    vltru_rounded_for_swap: int | None = None,
    cart: int | None = None,
) -> tuple[float, float, int, int, float, float]:
    """Port of FH80SBM2.BAS:478-552 SUB MODIFYVDF (covers Harvey, BEND=1,
    standard AP, and PLIM<0.85 weak-projectile paths).

    `cart` is the WORKING cartwheel flag (zeroed when SHAT=1 at
    FH80MAIN.BAS:571) — the BEND=1 averaging condition at FH80SBM2.BAS:518
    tests CART, not the raw armor-table CARTWL. Defaults to armor.cartwl
    when not supplied (correct only for SHAT=0).

    Also reassigns VHSHAT/VHSHATMAX in the Harvey (BAS:508-509) and
    weak-bodied (BAS:533-534) branches — both apply the same VDF factor as
    the corresponding VHTRU/VHND lines. In other branches the caller's
    incoming vhshat/vhshatmax pass through unchanged.

    `vltruwk` and `vltru_rounded_for_swap` enable the FH80SBM2.BAS:543-546
    PLIM<0.85 swap (weak projectiles always use shattered-OB-curve NBL for
    HBL even in the unshattered branch). Pass these when the caller has
    already computed VLTRUWK = (MSHAT/MO)^VXP · VLTRU at the unrounded VLTRU.

    The damage-state dispatch at FH80MAIN.BAS:1000+ is NOT covered here —
    that's a separate piece (high-OB shatter regime).

    Returns (vhtru, vhnd, vhshat, vhshatmax, vdfusedpr, shatvdfpr). The
    VDFUSEDPR/SHATVDFPR pair (BAS:490, 510-511, 521, 525, 535-536) drives
    the post-impact energy-chain TOPVEL formula in FINALRESULTS — the
    damage state machine consumes them.
    """
    is_harvey = armor_idx in (FH80ArmorIndex.HARVEY_MS, FH80ArmorIndex.HARVEY_NIS)
    cart_working = armor.cartwl if cart is None else cart

    # Defaults (BAS:490): VDFUSEDPR = SHATVDFPR = VDFUSED (= VDFSTD)
    vdfusedpr = vdfstd
    shatvdfpr = vdfstd

    if is_harvey:
        # Harvey branch (BAS:492-511) — applies VDFBRK+VDFTHIN to VHTRU/VHND
        # AND VHSHAT/VHSHATMAX (lines 505-509).
        if plate_thickness_in >= 8.0:
            vdfthin = 0.0
        else:
            vdfthin = f32(f32(-0.023) * f32(plate_thickness_in) + f32(0.184))
        vdf_combined = VDFBRK + vdfthin      # expression, never stored
        vhtru = f32((1.0 - vdf_combined) * vltru)
        vhnd = f32((1.0 - vdf_combined) * vlnd)
        vhshat = math.floor(f32((1.0 - vdf_combined) * vlshat))
        vhshatmax = math.floor(f32((1.0 - vdf_combined) * vlshatmax))
        # BAS:510-511
        vdfusedpr = f32(vdf_combined)
        if vdf_combined < shatvdf:
            shatvdfpr = f32(vdf_combined)
    elif vdfbnd == 0.0 and (proj.braak == 0 or proj.ltcase == 2):
        # Standard AP path (BAS:514-516) — VHSHAT/VHSHATMAX unchanged.
        # VDFUSEDPR / SHATVDFPR stay at VDFSTD default.
        vhtru = f32((1.0 - vdfstd) * vltru)
        vhnd = f32((1.0 - vdfstd) * vlnd)
    elif vdfbnd > 0.0:
        # BEND=1 British deformable projectile (BAS:517-526) — VHSHAT/VHSHATMAX
        # unchanged. Special averaging for medium-face SOFTSHAT=1 armors with
        # no cartwheel.
        # BAS:518 tests the working CART flag, not raw CARTWL.
        if 45.0 < armor.ub < 70.0 and cart_working == 0 and armor.softshat == 1:
            avg_vdf = (vdfstd + vdfbnd) / 2.0   # expression, never stored
            vhtru = f32((1.0 - avg_vdf) * vltru)
            vhnd = f32((1.0 - avg_vdf) * vlnd)
            vdfusedpr = f32(avg_vdf)  # BAS:521
        else:
            vhtru = f32((1.0 - vdfbnd) * vltru)
            vhnd = f32((1.0 - vdfbnd) * vlnd)
            vdfusedpr = vdfbnd  # BAS:525
    else:
        # Weak-bodied projectile, BRAIK>0 and LTCASE!=2 (BAS:528-536) — applies
        # VDFBRK to VHTRU/VHND AND VHSHAT/VHSHATMAX (lines 530-534).
        vhtru = f32((1.0 - VDFBRK) * vltru)
        vhnd = f32((1.0 - VDFBRK) * vlnd)
        vhshat = math.floor(f32((1.0 - VDFBRK) * vlshat))
        vhshatmax = math.floor(f32((1.0 - VDFBRK) * vlshatmax))
        # BAS:535-536
        vdfusedpr = VDFBRK
        if VDFBRK < shatvdf:
            shatvdfpr = VDFBRK

    # PLIM<0.85 weak-projectile HBL adjustment (FH80SBM2.BAS:543-546):
    # VHTRU = VHTRU * (VLTRUWK / VLTRU), with VLTRU the rounded value as it
    # stands before line 545's swap and VLTRUWK unrounded.
    if proj.plim < f32(0.85) and vltruwk is not None:
        if not vltru_rounded_for_swap:
            # VLTRU has truncated to 0 ft/sec (a plate a few thousandths of an
            # inch thick), so VHTRU is 0 too and line 544 is 0 * (VLTRUWK / 0).
            # FACEHD80 does not stop: it prints "H1> ... =-1.#IND ft/sec" and
            # goes on comparing that not-a-number (EXE-observed, qb.py).
            raise BasicNotANumber(
                "FACEHD80 prints '-1.#IND' for the H1 row here: the Navy "
                "limit truncates to 0 ft/sec for this plate and "
                "FH80SBM2.BAS:544 then computes 0 x (VLTRUWK / 0)"
            )
        vhtru = f32(vhtru * (vltruwk / vltru_rounded_for_swap))
        # VHND adjustment is NOT in the BAS — the swap only affects the damaged
        # HBL (VHTRU), since the undamaged path uses shatter-OB-curve already.

    return math.floor(vhtru), math.floor(vhnd), vhshat, vhshatmax, vdfusedpr, shatvdfpr


@dataclass(frozen=True, slots=True)
class DispatchResult:
    """Output of the FH80MAIN.BAS:994-1178 SHAT=0 damage-state dispatch."""

    vlmt: int          # selected NBL for impact-pen decision
    vhol: int          # selected HBL for impact-pen decision
    vldam: int         # NBL for post-impact damage logic
    vhdam: int         # HBL for post-impact damage logic
    n1_marker: str
    n2_marker: str
    n3_marker: str
    n4_marker: str
    h1_marker: str
    h2_marker: str
    h3_marker: str
    h4_marker: str


def dispatch_shat0(
    *, vltru: int, vlnd: int, vhtru: int, vhnd: int,
    vlshat: int, vlshatmax: int, vhshat: int, vhshatmax: int,
    obliquity_deg: float, proj: FH80Projectile,
    vs_fps: float, vitru: int, vscrit: int, obcrit: float,
) -> DispatchResult:
    """Port of FH80MAIN.BAS:994-1178 (the SHAT=0 sub-tree, where the
    projectile did NOT shatter on impact).

    Selects VLMT/VHOL (the limits used for penetration, marked "-!-") and
    VLDAM/VHDAM (the limits used for the post-impact logic, marked "-#-";
    "-!#-" when one row serves both) from {VLTRU, VLSHAT, VLSHATMAX, VLND}
    and their holing counterparts, according to which shatter-regime "lids"
    apply at the given OB. The shattered cases are dispatch_shat1_hard2
    (BAS:998-1012) and dispatch_shat1_other (BAS:1180-1193).

    `vs_fps`, `vitru`, `vscrit` and `obcrit` matter: through VSCHECK /
    VSCHKFLG they decide which lid branch is taken, hence VLMT/VHOL,
    VLDAM/VHDAM and the markers.
    """
    # Default values (BAS:1017-1018) — VLMT=VLTRU, VHOL=VHTRU, "-!#-"
    vlmt = vltru
    vldam = vltru
    vhol = vhtru
    vhdam = vhtru
    n1, n2, n3, n4 = "-!#-", "", "", ""
    h1, h2, h3, h4 = "-!#-", "", "", ""

    # VSCHECK setup (BAS:1019-1031) — for British deformable / Cardonald proj
    if proj.bend == 1 and proj.cardonald == 0 and obliquity_deg >= obcrit:
        vscheck = 9999.0
    elif proj.cardonald == 1 and obliquity_deg >= obcrit:
        vscheck = float(vscrit)
    elif proj.bend == 1 and obliquity_deg < obcrit:
        vscheck = 0.0
    else:
        vscheck = -1.0

    if vltru == vlnd:
        # Damage doesn't change penetration (BAS:1032-1035)
        vlmt = vlnd
        vldam = vlnd
        n1, n4 = "", "-!#-"
        vhol = vhnd
        vhdam = vhnd
        h1, h4 = "", "-!#-"
    else:
        # VSCHKFLG logic (BAS:1037-1045)
        vschkflg = 0
        if vscheck == -1.0 and vltru > vlnd and vitru >= 0 and vs_fps >= vitru:
            vschkflg = 1
        if vscheck > 0.0 and vs_fps >= vscheck:
            vschkflg = 2
        if vscheck == 0.0:
            vschkflg = 3
        if vschkflg != 0:
            vldam = vlnd
            vhdam = vhnd
            n1, n4 = "-!-", "-#-"
            h1, h4 = "-!-", "-#-"

    # OB <= 45 lid (BAS:1050-1133) — covers BOTH NBL and HBL
    if obliquity_deg <= 45.0 and proj.bend == 0:
        # NBL lid: when VLMT >= VLSHAT, replace with VLSHATMAX or VLSHAT
        if (n4 == "-!#-" or (n4 == "-#-" and vlshat == vlshatmax)) and vlmt >= vlshat:
            # Best case: undamaged + shatter limit equals max (BAS:1054-1059)
            vlmt = vlshatmax
            vldam = vlshatmax
            n1, n2, n4 = "", "", ""
            n3 = "-!#-"
            vhol = vhshatmax
            vhdam = vhshatmax
            h1, h2, h4 = "", "", ""
            h3 = "-!#-"
        elif n4 == "-#-" and vlmt >= vlshat:
            # BAS:1060-1065
            vlmt = vlshat
            vldam = vlshatmax
            n1, n4 = "", ""
            n2, n3 = "-!-", "-#-"
            vhol = vhshat
            vhdam = vhshatmax
            h1, h4 = "", ""
            h2, h3 = "-!-", "-#-"
        elif vlmt >= vlshat:
            # BAS:1066-1088 — VLTRU != VLND case
            vlmt = vlshat
            vldam = vlshat
            vhol = vhshat
            vhdam = vhshat
            if n1 == "-!#-":
                # Both impact and post-impact lid (BAS:1071-1078)
                n1, n3, n4 = "", "", ""
                n2 = "-!#-"
                h1, h3, h4 = "", "", ""
                h2 = "-!#-"
                if vlshat == vlshatmax:
                    n2, n3 = "", "-!#-"
                    h2, h3 = "", "-!#-"
            else:
                # Post-impact uses VLND (BAS:1080-1087).
                # Ported for the source mapping; FACEHD80 can never get here.
                # This arm needs N4$ = "" with N1$ <> "-!#-", but before the
                # lid the markers are in one of three states only -
                # N1$/N4$ = "-!#-"/"" (BAS:1017), ""/"-!#-" (BAS:1034) or
                # "-!-"/"-#-" (BAS:1043) - and the one with N4$ = "" has
                # N1$ = "-!#-". (Checked over every ordering of the dispatch
                # inputs, 2,985,984 calls; so are the three arms marked the
                # same way in the two HBL lids below.)
                n1, n4 = "", ""
                n2, n3 = "-!-", "-#-"
                h1, h4 = "", ""
                h2, h3 = "-!-", "-#-"
                if vlshat == vlshatmax:
                    n2, n3 = "", "-!#-"
                    h2, h3 = "", "-!#-"
        elif vhol >= vhshat:
            # HBL-only lid for non-British proj at OB <= 45 (BAS:1089-1132)
            vhol, vhdam, h1, h2, h3, h4 = _hbl_lid(
                vhol, vhdam, vhshat, vhshatmax, vlshat, vlshatmax,
                n4, h1, h2, h3, h4,
            )
    else:
        # OB > 45 OR BEND = 1 — HBL lid only (BAS:1135-1178)
        if vhol >= vhshat:
            vhol, vhdam, h1, h2, h3, h4 = _hbl_lid_oblique(
                vhol, vhdam, vhshat, vhshatmax, vlshat, vlshatmax,
                h1, h2, h3, h4,
            )

    return DispatchResult(
        vlmt=int(vlmt), vhol=int(vhol),
        vldam=int(vldam), vhdam=int(vhdam),
        n1_marker=n1, n2_marker=n2, n3_marker=n3, n4_marker=n4,
        h1_marker=h1, h2_marker=h2, h3_marker=h3, h4_marker=h4,
    )


def dispatch_shat1_hard2(
    *, vltru: int, vhtru: int,
    vlshat: int, vlshatmax: int, vhshat: int, vhshatmax: int,
) -> DispatchResult:
    """Port of FH80MAIN.BAS:998-1012 — SHAT=1 + HARD=2 sub-tree.

    JAP uncapped Type 91 with cap-head still attached: shatter occurred
    but the hard cap-head allows the projectile to use unshattered HBL
    logic. The cap doesn't prevent shatter, only changes which limit
    governs the post-impact path.

    Logic:
      VLMT = VLDAM = VLSHAT (shattered NBL governs penetration)
      VHOL = VHDAM = VHTRU (unshattered HBL governs holing — initially)
      IF VHOL >= VHSHAT: VHOL = VHDAM = VHSHAT (regular high-OB shatter HBL)
      IF VHSHAT == VHSHATMAX: best-case markers shift to N3/H3
    """
    vlmt = vlshat
    vldam = vlshat
    vhol = vhtru
    vhdam = vhtru
    n1, n2, n3, n4 = "", "-!#-", "", ""
    h1, h2, h3, h4 = "-!#-", "", "", ""

    if vhol >= vhshat:
        vhol = vhshat
        vhdam = vhshat
        h1 = ""
        h2 = "-!#-"

    if vhshat == vhshatmax:
        # Best-possible shatter result (BAS:1008-1011)
        n2 = ""
        n3 = "-!#-"
        if h2 == "-!#-":
            h2 = ""
            h3 = "-!#-"

    return DispatchResult(
        vlmt=int(vlmt), vhol=int(vhol),
        vldam=int(vldam), vhdam=int(vhdam),
        n1_marker=n1, n2_marker=n2, n3_marker=n3, n4_marker=n4,
        h1_marker=h1, h2_marker=h2, h3_marker=h3, h4_marker=h4,
    )


def dispatch_shat1_other(
    *, vlshat: int, vlshatmax: int, vhshat: int, vhshatmax: int,
) -> DispatchResult:
    """Port of FH80MAIN.BAS:1180-1193 — SHAT=1 + HARD≠2 sub-tree.

    Normal shatter case (most historical SHAT=1 fixtures). The shatter
    velocities VLSHAT/VHSHAT govern both penetration and holing. There's
    no lid logic at all — the projectile broke up on impact, so it
    cannot use any unshattered limit.

    Logic:
      VLMT = VLDAM = VLSHAT, VHOL = VHDAM = VHSHAT
      IF VHSHAT == VHSHATMAX: best-case markers shift to N3/H3
    """
    vlmt = vlshat
    vldam = vlshat
    vhol = vhshat
    vhdam = vhshat
    n1, n2, n3, n4 = "", "-!#-", "", ""
    h1, h2, h3, h4 = "", "-!#-", "", ""

    if vhshat == vhshatmax:
        n2 = ""
        n3 = "-!#-"
        h2 = ""
        h3 = "-!#-"

    return DispatchResult(
        vlmt=int(vlmt), vhol=int(vhol),
        vldam=int(vldam), vhdam=int(vhdam),
        n1_marker=n1, n2_marker=n2, n3_marker=n3, n4_marker=n4,
        h1_marker=h1, h2_marker=h2, h3_marker=h3, h4_marker=h4,
    )


def _hbl_lid(
    vhol: int, vhdam: int, vhshat: int, vhshatmax: int,
    vlshat: int, vlshatmax: int,
    n4: str, h1: str, h2: str, h3: str, h4: str,
) -> tuple[int, int, str, str, str, str]:
    """Port of FH80MAIN.BAS:1089-1132 — HBL-only lid at OB <= 45°."""
    if vhdam < vhol:
        if vhdam > vhshatmax:
            vhdam = vhshatmax
            xdam = 1
        else:
            xdam = 2
    else:
        xdam = 0

    if n4 == "-!#-" or (n4 == "-#-" and vlshat == vlshatmax):
        vhol = vhshatmax
        if xdam == 2:
            # The test is reached (edge cases 124-125) and is always false:
            # XDAM = 2 needs VHDAM < VHOL (BAS:1091), which only BAS:1043-1044
            # produce, and those set N4$ = "-#-", never "-!#-". Body ported
            # for the source mapping (BAS:1104).
            if n4 == "-!#-":
                h1, h2 = "", ""
                h3 = "-!-"
                h4 = "-#-"
        else:
            vhdam = vhshatmax
            h1, h2, h4 = "", "", ""
            h3 = "-!#-"
    elif n4 == "-#-":
        vhol = vhshat
        if xdam < 2:
            vhdam = vhshatmax
            h1, h4 = "", ""
            h2 = "-!-"
            h3 = "-#-"
    else:
        # BAS:1117-1132 — VLTRU != VLND ditto
        vhol = vhshat
        vhdam = vhshat
        if h1 == "-!#-":
            h1, h3, h4 = "", "", ""
            h2 = "-!#-"
            if vhshat == vhshatmax:
                h2, h3 = "", "-!#-"
        else:
            # BAS:1125-1130. Never taken: this ELSE of BAS:1100 / 1110 is
            # entered only with N4$ = "" (the state of BAS:1017-1018), where
            # H1$ = "-!#-", so the test above always succeeds.
            h1, h4 = "", ""
            h2 = "-!-"
            h3 = "-#-"
            if vhshat == vhshatmax:
                h2, h3 = "", "-!#-"
    return vhol, vhdam, h1, h2, h3, h4


def _hbl_lid_oblique(
    vhol: int, vhdam: int, vhshat: int, vhshatmax: int,
    vlshat: int, vlshatmax: int,
    h1: str, h2: str, h3: str, h4: str,
) -> tuple[int, int, str, str, str, str]:
    """Port of FH80MAIN.BAS:1135-1178 — HBL lid for OB > 45 or BEND=1."""
    if vhdam < vhol:
        if vhdam > vhshatmax:
            vhdam = vhshatmax
            xdam = 1
        else:
            xdam = 2
    else:
        xdam = 0

    if h4 == "-!#-" or (h4 == "-#-" and vlshat == vlshatmax):
        vhol = vhshatmax
        if xdam == 2:
            h1, h2 = "", ""
            h3 = "-!-"
            h4 = "-#-"
        else:
            vhdam = vhshatmax
            h1, h2, h4 = "", "", ""
            h3 = "-!#-"
    elif h4 == "-#-":
        vhol = vhshat
        if xdam < 2:
            vhdam = vhshatmax
            h1, h4 = "", ""
            h2 = "-!-"
            h3 = "-#-"
    else:
        vhol = vhshat
        vhdam = vhshat
        if h1 == "-!#-":
            h1, h3, h4 = "", "", ""
            h2 = "-!#-"
            if vhshat == vhshatmax:
                h2, h3 = "", "-!#-"
        elif h1 == "-!-":
            # BAS:1169-1174. Never taken: this ELSE of BAS:1146 / 1154 is
            # entered only with H4$ = "" (the default state), where
            # H1$ = "-!#-"; H1$ = "-!-" exists only together with H4$ = "-#-"
            # (BAS:1044), which BAS:1146 or 1154 has already taken.
            h1, h4 = "", ""
            h2 = "-!-"
            h3 = "-#-"
            if vhshat == vhshatmax:
                h2, h3 = "", "-!#-"
    return vhol, vhdam, h1, h2, h3, h4


# --- Main pipeline -------------------------------------------------------


_PROJ_SINGLE_FIELDS = (
    "plim", "pdam", "ald", "bld", "cld", "aed", "bed", "ced",
    "critagl", "nsdamagl",
)


def _as_single(proj: FH80Projectile) -> FH80Projectile:
    """The projectile parameters as the BAS holds them: SINGLE variables
    assigned from SINGLE literals (SUB ALLPROJDATA, FH80SBM1.BAS:48-512)."""
    return dataclasses.replace(
        proj, **{name: f32(getattr(proj, name)) for name in _PROJ_SINGLE_FIELDS})


def caphd_for(nation: int, projectile_index: int) -> int:
    """CAPHD (FH80SBM2.BAS:344-353): 2 for the capped Japanese Type 88 / 91
    / 1 shells (JP 8-9), 1 for the uncapped 15.5 / 20.3 cm Type 91 with a
    cap head (JP 10), 0 for everything else."""
    if int(nation) == 6 and projectile_index >= 8:
        return 1 if projectile_index == 10 else 2
    return 0


@dataclass(frozen=True, slots=True)
class NoseCoverings:
    """Outcome of the nose-covering questions (FH80MAIN.BAS:286-402)."""

    weight_lb: float        # working WT at impact
    hard: int               # HARD — cap type still on the shell (0 once WT = WB)
    caphdrmv: int           # CAPHDRMV — cap head removed (answer Y at MAIN:329)
    capgone: bool           # WT = WB at CAPGONE (MAIN:391)
    asked: tuple[str, ...]  # the questions FACEHD80 would have put, in order


def resolve_nose_coverings(
    apcap: int, caphd: int, wt: float, wb: float | None, *,
    cap_removed: bool = False,
    caphd_removed: bool = False,
    caphd_windscreen_weight_lb: float = 0.0,
    windscreen_removed: bool = False,
    windscreen_weight_lb: float = 0.0,
) -> NoseCoverings:
    """Port of FH80MAIN.BAS:286-402 (SAMEPROJ .. CAPGONE).

    FACEHD80 asks, in this order and only when the question applies:
      MAIN:317  capped shell (APCAP > 0, not the uncapped Type 91):
                "Has the AP Cap (and all other nose coverings) been removed?"
      MAIN:323  Japanese cap-head shells (CAPHD > 0):
                "Have the Windscreen and Cap Head been removed?" (+ WCHWT)
      MAIN:360  hooded / uncapped shell (APCAP <= 0):
                "Have both Hood, if any, and Windscreen been removed?"
      MAIN:364  "Has only the Windscreen, if any, been removed?" (+ WWT)
    and none of them when WT = WB. `cap_removed` answers both the first and
    the third question (they are never both asked).

    `wt` is the weight as typed, `wb` the body weight; both SINGLE. With
    `wb` unknown no covering can be declared removed.
    """
    if wb is None:
        if cap_removed or caphd_removed or windscreen_removed:
            raise ValueError(
                "a nose covering is declared removed but no body weight (WB) "
                "is given; FACEHARD needs WB to know what is left "
                "(FH80MAIN.BAS:300-385)"
            )
        # Not a FACEHD80 state - the program always has a body weight
        # (FH80SBM2.BAS:359-366 loops until WT/2 <= WB <= WT). This is the
        # port's limits-only entry for a caller without one: for a
        # hard-capped or uncapped class the eight limit rows and their
        # markers do not depend on WB (edge cases 141-142 give the same rows
        # on the EXE at WB = .55 WT and .95 WT).
        return NoseCoverings(wt, apcap, 0, False, ())

    asked: list[str] = []
    caphdrmv = 0
    capgone = wt == wb                                    # MAIN:300-304
    if not capgone and apcap > 0 and caphd != 1:          # MAIN:317
        asked.append("cap_removed")
        if cap_removed:
            wt = wb                                       # MAIN:320
            capgone = True
    if not capgone:
        if caphd > 0:                                     # MAIN:323
            asked.append("caphd_removed")
            if caphd_removed:
                caphdrmv = 1
                if caphd == 1:
                    wt = wb                               # MAIN:336
                else:
                    wtdiff = f32(wt - wb)
                    wchwt = f32(caphd_windscreen_weight_lb)
                    if wchwt < 0 or wchwt >= wtdiff:      # MAIN:345-350
                        raise ValueError(
                            "windscreen + cap head weight must be >= 0 and "
                            f"less than WT - WB = {wtdiff:g} lb (FH80MAIN.BAS:345-350)"
                        )
                    wt = f32(wt - wchwt)                  # MAIN:352
        else:
            if apcap <= 0:                                # MAIN:360
                asked.append("cap_removed")
                if cap_removed:
                    wt = wb                               # MAIN:362
            if wt > wb:                                   # MAIN:364
                asked.append("windscreen_removed")
                if windscreen_removed:
                    wwt = f32(windscreen_weight_lb)
                    if (
                        wwt < 0 or wwt > (wt - wb)
                        or (apcap != 0 and wwt == (wt - wb))
                    ):                                    # MAIN:375-383
                        raise ValueError(
                            "windscreen weight must be >= 0 and at most WT - WB "
                            f"= {wt - wb:g} lb, and less than that for a capped "
                            "or hooded shell (FH80MAIN.BAS:375-383)"
                        )
                    wt = f32(wt - wwt)                    # MAIN:384
    capgone = wt == wb                                    # CAPGONE, MAIN:391
    hard = 0 if capgone else apcap                        # MAIN:399-401
    return NoseCoverings(wt, hard, caphdrmv, capgone, tuple(asked))


def _resolve_armor(
    inputs: FacehardInputs, armor_idx: FH80ArmorIndex, ta: float, audit: list[str],
) -> FH80ArmorParams:
    """ARMORINFO's thickness-dependent values (FH80SBM1.BAS:555-631, FACECALC,
    FH80MAIN.BAS:195-210) followed by the CHANGEARMOR overrides
    (FH80MAIN.BAS:1719-1772, input rules of SETVALUE FH80SBM1.BAS:1350-1400).
    Q and QDAM come back as the SINGLE values the BAS holds."""
    base = ARMOR_TABLE[armor_idx]
    q = f32(base.q)
    qdam = f32(base.qdam)
    ub = base.ub
    thnchl = base.thnchl
    cartwl, cmpnd, softshat, thkthn = base.cartwl, base.cmpnd, base.softshat, base.thkthn

    if armor_idx is FH80ArmorIndex.KCAA_1911:
        q = kcaa_1911_q_for_thickness(ta)
        qdam = q
        audit.append(f"KCAA1911 thickness-dependent Q: {q:.3f}")

    if base.needs_facecalc:
        ub_calc = calc_variable_ub(armor_idx, ta)
        audit.append(f"FACECALC computed UB={ub_calc:g} (table default {ub:g})")
        ub = ub_calc

    if armor_idx in (FH80ArmorIndex.HARVEY_MS, FH80ArmorIndex.HARVEY_NIS):
        # Q = QBASE * .982 * QVELHMULT ^ (1 / 1.21): QDAM = .864 * Q
        # (FH80SBM1.BAS:587, 593)
        harvey_mod = harvey_q_modifier(ta)
        q = f32(f32(base.q) * harvey_mod)
        qdam = f32(f32(0.864) * q)
        thnchl = harvey_thnchl_for_ub(ub)
        audit.append(f"Harvey Q modifier: {harvey_mod:.4f} → Q={q:.4f}, QDAM={qdam:.4f}")

    overrides = (
        inputs.user_ub_override, inputs.user_q_override, inputs.user_qdam_override,
        inputs.user_cartwl_override, inputs.user_cmpnd_override,
        inputs.user_thnchl_override, inputs.user_softshat_override,
        inputs.user_thkthn_override,
    )
    if any(v is not None for v in overrides):
        if inputs.user_ub_override is not None:
            new_ub = f32(inputs.user_ub_override)
            if new_ub > 100 or new_ub < 1:
                raise ValueError("UB override must be 1..100 (FH80SBM1.BAS:1364)")
            ub = float(math.floor(new_ub))                # "rounded DOWN"
        thnchl = 1 if ub > 75 else 0                      # MAIN:1765
        if inputs.user_q_override is not None:
            q = f32(inputs.user_q_override)
            if q < f32(0.1):
                raise ValueError("Q override must be >= 0.1 (FH80SBM1.BAS:1377)")
        if inputs.user_qdam_override is not None:
            qdam = f32(inputs.user_qdam_override)
        if qdam > q or qdam < f32(0.1):
            raise ValueError(
                "QDAM must lie between 0.1 and Q — after lowering Q a new QDAM "
                "has to be given (FH80SBM1.BAS:1379-1389)"
            )
        for name, value, allowed in (
            ("CARTWL", inputs.user_cartwl_override, (0, 1, 2)),
            ("CMPND", inputs.user_cmpnd_override, (0, 1)),
            ("THNCHL", inputs.user_thnchl_override, (0, 1)),
            ("SOFTSHAT", inputs.user_softshat_override, (0, 1, 2)),
            ("THKTHN", inputs.user_thkthn_override, (0, 1, 2)),
        ):
            if value is not None and value not in allowed:
                raise ValueError(
                    f"{name} override must be one of {allowed} (FH80SBM1.BAS:1367-1397)")
        if inputs.user_cartwl_override is not None:
            cartwl = int(inputs.user_cartwl_override)
        if inputs.user_cmpnd_override is not None:
            cmpnd = int(inputs.user_cmpnd_override)
        if inputs.user_thnchl_override is not None:
            thnchl = int(inputs.user_thnchl_override)
        if inputs.user_softshat_override is not None:
            softshat = int(inputs.user_softshat_override)
        if inputs.user_thkthn_override is not None:
            thkthn = int(inputs.user_thkthn_override)
        audit.append(
            f"CHANGEARMOR overrides applied: UB={ub:g} Q={q:.4f} QDAM={qdam:.4f} "
            f"CARTWL={cartwl} CMPND={cmpnd} THNCHL={thnchl} SOFTSHAT={softshat} "
            f"THKTHN={thkthn}"
        )

    return FH80ArmorParams(
        q=q, qdam=qdam, ub=ub, cartwl=cartwl, cmpnd=cmpnd, softshat=softshat,
        thkthn=thkthn, thnchl=thnchl, needs_facecalc=base.needs_facecalc,
    )


#: SUB BACKPRINT's table of backing metals (FH80SBM2.BAS:43-64), the BKPRTn$
#: strings: entry n - 1 is backing type n, whose quality is QBK = .5 + n / 10
#: (FH80MAIN.BAS:958).
BACKING_METAL_TYPES: tuple[str, ...] = (
    "Wrought Iron (Q = 0.6)",
    "Mild (Medium) Steel thru WWI (Q = 0.7)",
    "High Tensile Steel thru WWI, Nickel Steel, Post-WWI Mild Steel (Q = 0.8)",
    "Post-WWI High Tensile Steel & British/Japanese Ducol (D) Steel (Q = 0.9)",
    "All Special Treatment (homogeneous Krupp-armor grade) Steels (Q = 1.0)",
)


def body_weight_problem(weight_lb: float, body_weight_lb: float) -> str | None:
    """Why FACEHD80 would ask for the body weight again, or None if it takes
    it: BODYWT loops until WT/2 <= WB <= WT (FH80SBM2.BAS:359-366), on the
    SINGLE values the program holds. The pipeline applies this gate; a view
    can call it to say the same thing at the input field."""
    wt = f32(weight_lb)
    wb = f32(body_weight_lb)
    if wb < (wt / 2) or wb > wt:
        return (
            "body weight must lie between half the total weight and the "
            f"total weight (FH80SBM2.BAS:366); got WB={wb:g}, WT={wt:g}"
        )
    return None

#: Every FacehardInputs field that is a number typed at one of FACEHD80's
#: prompts (None = "not given" for the optional ones).
_NUMERIC_INPUT_FIELDS = (
    "plate_thickness_in", "diameter_in", "weight_lb", "body_weight_lb",
    "obliquity_deg", "striking_velocity_fps",
    "caphd_windscreen_weight_lb", "windscreen_weight_lb",
    "backing_wood_in", "backing_cement_in", "backing_metal_total_in",
    "backing_metal_type", "backing_num_plates",
    "user_ub_override", "user_q_override", "user_qdam_override",
    "user_cartwl_override", "user_cmpnd_override", "user_thnchl_override",
    "user_softshat_override", "user_thkthn_override",
)


def compute_facehard_nbl_hbl(
    inputs: FacehardInputs,
    obliquity_model: ObliquityModel | None = None,
) -> FacehardOutputs:
    """Compute FACEHD80's ballistic-limits page for one shot.

    Port of FH80MAIN.BAS:172-264 (plate), 286-402 (nose coverings), 434-575
    (obliquity gate, CAPHDLOSS, SHAT / NSSHAT detection), 637-932 (CALCBL)
    and 975-1193 (BLPLUSEX dispatch), with the SUBs they call.

    Raises ValueError for an input FACEHD80 would refuse and re-prompt for.
    """
    obliquity_model = obliquity_model or Fh80TableModel()
    audit: list[str] = []
    intermediates: dict[str, float] = {}

    # --- 0. The inputs as SINGLE variables, and FACEHD80's input gates ---
    # FACEHD80 reads numbers with VAL(), which cannot yield a not-a-number or
    # an infinity; through this API they would slip past the `<` / `>` tests
    # below (every comparison with a NaN is false), so they are refused here.
    for name in _NUMERIC_INPUT_FIELDS:
        value = getattr(inputs, name)
        if value is not None and not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number; got {value!r}")
    ta = f32(inputs.plate_thickness_in)              # TA
    d = f32(inputs.diameter_in)                      # D
    wtsave = f32(inputs.weight_lb)                   # WT as typed (= WTSAVE)
    ob = f32(inputs.obliquity_deg)                   # OB
    vs = f32(inputs.striking_velocity_fps)           # VS
    if not ta > 0:
        raise ValueError("plate thickness must be > 0 (FH80SBM2.BAS:309)")
    if not d > 0:
        raise ValueError("projectile diameter must be > 0 (FH80SBM2.BAS:329)")
    if not wtsave > 0:
        raise ValueError("projectile weight must be > 0 (FH80SBM2.BAS:342)")
    if not (1 <= vs <= 4000) or vs != math.floor(vs):
        raise ValueError(
            "striking velocity must be a whole number from 1 to 4000 ft/sec "
            f"(FH80MAIN.BAS:421-427); got {inputs.striking_velocity_fps!r}"
        )
    wb: float | None = None
    if inputs.body_weight_lb is not None:
        wb = f32(inputs.body_weight_lb)
        problem = body_weight_problem(inputs.weight_lb, inputs.body_weight_lb)
        if problem is not None:
            raise ValueError(problem)

    # --- 1. Resolve armor and projectile ---
    armor_idx = FH80ArmorIndex(inputs.armor)
    armor_base = ARMOR_TABLE[armor_idx]
    proj = _as_single(get_projectile(inputs.nation, inputs.projectile_index))
    caphd = caphd_for(int(inputs.nation), inputs.projectile_index)
    audit.append(f"Armor: {armor_idx.name} (table Q={armor_base.q}, UB={armor_base.ub})")
    audit.append(
        f"Projectile: nation={FH80Nation(inputs.nation).name} idx={inputs.projectile_index} "
        f"(PLIM={proj.plim:.3f}, APCAP={proj.apcap}, BEND={proj.bend})"
    )
    # The inputs as FACEHD80 holds them (SINGLE variables), under their BAS
    # names. report.py prints the results screens from these. WB is absent
    # when no body weight was given.
    intermediates["ARMR"] = float(int(armor_idx))
    intermediates["NATION"] = float(int(inputs.nation))
    intermediates["PROJ"] = float(inputs.projectile_index)
    intermediates["TA"] = ta
    intermediates["D"] = d
    intermediates["WTSAVE"] = wtsave
    if wb is not None:
        intermediates["WB"] = wb
    intermediates["VS"] = vs
    intermediates["OB"] = ob

    # --- 1b. Nose coverings (FH80MAIN.BAS:286-402) ---
    if wb is None and abs(proj.apcap) == 1:
        raise ValueError(
            "this projectile class has a soft AP cap or hood, for which "
            "FACEHARD needs the body weight WB: the cap weight sets SOFTQPMAX "
            "(FH80SBM2.BAS:370)"
        )
    nose = resolve_nose_coverings(
        proj.apcap, caphd, wtsave, wb,
        cap_removed=inputs.cap_removed,
        caphd_removed=inputs.caphd_removed,
        caphd_windscreen_weight_lb=inputs.caphd_windscreen_weight_lb,
        windscreen_removed=inputs.windscreen_removed,
        windscreen_weight_lb=inputs.windscreen_weight_lb,
    )
    wt = nose.weight_lb                              # working WT at impact
    decapped = nose.capgone
    for flag, given in (
        ("cap_removed", inputs.cap_removed),
        ("caphd_removed", inputs.caphd_removed),
        ("windscreen_removed", inputs.windscreen_removed),
    ):
        if given and flag not in nose.asked:
            audit.append(
                f"{flag}=True ignored: FACEHARD does not put that question "
                "for this projectile in this state"
            )
    if decapped and caphd == 1 and inputs.projectile_index == 10:
        # Uncapped Type 91 AP that loses its cap head reverts to modified
        # pre-WWI uncapped AP parameters (FH80MAIN.BAS:392-397).
        proj = _as_single(dataclasses.replace(
            proj,
            shatres=1, apcap=0, nsdamagl=5.0, plim=0.795, pdam=0.7,
            ald=0.000143, bld=2.249, cld=0.00267, critagl=0.0, braak=2,
            ltcase=0, aed=0.000247, bed=2.129, ced=0.00172, bend=0,
            cardonald=0,
        ))
        audit.append(
            "Decap (WT=WB) on uncapped Type 91: swapped to modified DEFAULT3 "
            "parameters (FH80MAIN.BAS:392-397)"
        )
    elif decapped:
        audit.append("Decap (WT=WB): HARD=0, no cap remaining (FH80MAIN.BAS:399)")
    if wt != wtsave:
        audit.append(
            f"Nose covering lost before impact: WT {wtsave:g} → {wt:g} lb "
            "(SOFTQPMAX keeps the weight as fired)"
        )

    # --- 2. ARMORINFO adjustments (Harvey, KCAA1911, FACECALC) + CHANGEARMOR ---
    armor = _resolve_armor(inputs, armor_idx, ta, audit)
    q, qdam, ub = armor.q, armor.qdam, armor.ub

    # --- 3. SCALEFACTOR ---
    is_harvey = armor_idx in (FH80ArmorIndex.HARVEY_MS, FH80ArmorIndex.HARVEY_NIS)
    sc = scale_factor(d, ub, is_harvey)
    intermediates["SC"] = sc
    audit.append(f"SCALEFACTOR: SC={sc:.4f} at D={d:g}, UB={ub:g}")

    # --- 4. Effective thicknesses (FH80MAIN.BAS:224-225) ---
    tp = f32(ta * q)                                 # TP — pen effective thickness
    td = f32(ta * qdam)                              # TD — proj-damage effective
    # ARMORBACK chain (FH80MAIN.BAS:233-263, SUB ARMORBACK FH80SBM1.BAS:
    # 514-553). Wood counts 1/100 and cement 1/25 of its thickness; metal
    # backing uses the spaced-plate formula
    #   QBK = .5 + (BTP / 10)                              (MAIN:958)
    #   BKEFF = .5 * (NBK * (MTLBACK * QBK / NBK) ^ 1.4) ^ .714286   (MAIN:261)
    wd = f32(inputs.backing_wood_in / 100.0)
    cmt = f32(inputs.backing_cement_in / 25.0)
    mtlback = f32(inputs.backing_metal_total_in)
    if wd < 0 or cmt < 0 or mtlback < 0:
        raise ValueError(
            "backing thicknesses cannot be negative (FH80SBM1.BAS:527, 538, 549)")
    if mtlback > 0:
        btp = inputs.backing_metal_type
        nbk = inputs.backing_num_plates
        if btp not in (1, 2, 3, 4, 5):
            raise ValueError("backing metal type must be 1..5 (FH80MAIN.BAS:956)")
        if nbk < 1 or nbk != int(nbk):
            raise ValueError(
                "number of backing plates must be a whole number >= 1 (FH80MAIN.BAS:258)")
        qbk = f32(f32(0.5) + (btp / 10))
        bkeff = f32(f32(0.5) * (nbk * (mtlback * qbk / nbk) ** f32(1.4)) ** f32(0.714286))
    else:
        btp = nbk = 0                                # MAIN:246
        bkeff = 0.0
    teff = f32(tp + wd + cmt + bkeff)                # TEFF (MAIN:263)
    # Backing as the BAS variables hold it (WD = inches / 100, CMT = inches /
    # 25) — RESULTSPRINT prints 100 * WD, 25 * CMT, MTLBACK, NBK and the
    # metal type BTP (FH80MAIN.BAS:1586-1612).
    intermediates["WD"] = wd
    intermediates["CMT"] = cmt
    intermediates["MTLBACK"] = mtlback
    intermediates["NBK"] = float(nbk)
    intermediates["BTP"] = float(btp)
    intermediates["TP"] = tp
    intermediates["TD"] = td
    intermediates["BKEFF"] = bkeff
    intermediates["TEFF_BACKING"] = teff - tp
    intermediates["TEFF"] = teff

    # --- 4b. Obliquity gate (FH80MAIN.BAS:434, SUB OBINPUT FH80SBM1.BAS:1023) ---
    thresholds = get_thin_thresholds(armor.thkthn)
    tpcal = f32(tp / d)                              # TPCAL — WITHOUT backing
    maxob = 80.0 if tpcal < thresholds.thin else 75.0
    intermediates["TPCAL"] = tpcal
    intermediates["THIN"] = thresholds.thin
    intermediates["TRUTHIN"] = thresholds.truthin
    intermediates["MAXOB"] = maxob
    if not (0 <= ob <= maxob):
        raise ValueError(
            f"obliquity must be 0 to {maxob:.0f} degrees for this plate — "
            "FACEHARD's maximum is 75, or 80 when the plate is 'thin' "
            f"(TPCAL={tpcal:.3f} vs THIN={thresholds.thin:.2f}) "
            f"(FH80MAIN.BAS:434, FH80SBM1.BAS:1023); got {inputs.obliquity_deg!r}"
        )

    # --- 5. DEN (FH80MAIN.BAS:650) — uses the weight at impact ---
    den = f32((wt / (d ** 3)) ** f32(0.2))
    intermediates["DEN"] = den
    intermediates["W_over_D3"] = wt / (d ** 3)
    intermediates["WT_IMPACT"] = wt

    # --- 6. PPLUS bonus, PLM, PDM, SOFTQPMAX, CAPHDLOSS ---
    # HARD = APCAP, except a fully decapped shell (WT=WB) has HARD=0
    # (FH80MAIN.BAS:399: "NO CAP REMAINING ON SHELL").
    hard = 0 if decapped else proj.apcap
    intermediates["HARD"] = float(hard)
    ppplus = _apply_ppplus(armor, proj)
    # SOFTQPMAX is fixed from the weights AS TYPED (FH80SBM2.BAS:370), before
    # any covering is removed. Without WB it is undefined — and unused, since
    # only a soft cap or hood reads it (refused above).
    softqpmax = compute_softqpmax(wtsave, wb) if wb is not None else float("nan")
    # CAPHDLOSS (FH80MAIN.BAS:442-448) — capped Japanese Type 88 / 91 / 1
    # (CAPHD = 2) that lost windscreen and cap head (CAPHDRMV = 1): diving
    # shells after water entry. A shell with no cap left never reaches the
    # question (GOTO CAPGONE at MAIN:304/320), so CAPHDRMV stays 0 for it.
    caphdloss = compute_caphdloss(caphd, nose.caphdrmv == 1, ob)
    plm = _apply_proj_quality(proj, ppplus, hard, softqpmax, caphdloss)
    pdm = _apply_pdm_quality(proj, ppplus, hard, caphdloss)
    intermediates["PPLUS"] = ppplus
    intermediates["SOFTQPMAX"] = softqpmax
    intermediates["CAPHDLOSS"] = caphdloss
    intermediates["CAPHD"] = float(caphd)
    intermediates["CAPHDRMV"] = float(nose.caphdrmv)

    # --- 6b. SHAT/NSSHAT detection (FH80MAIN.BAS:455-575) ---
    # Whether the projectile shatters on impact, the nose-only-shatter
    # subtype (NSSHAT), the working cartwheel flag (cleared by SHAT=1) and
    # HF (SHAT=0 above 70 degrees: no complete penetration possible).
    shat_state = detect_shat_state(
        proj=proj, armor=armor, armor_idx=armor_idx,
        hard=hard, td_over_d=td / d,
        ob_deg=ob,
        vs_fps=vs,
        caphd=caphd,
        softcap_works_in_zomr=inputs.softcap_works_in_zomr,
    )
    intermediates["SHAT"] = float(shat_state.shat)
    intermediates["NSSHAT"] = float(shat_state.nsshat)
    intermediates["CART"] = float(shat_state.cart)
    intermediates["HF"] = float(shat_state.hf)
    intermediates["MINSHVEL"] = shat_state.minshvel
    intermediates["SHATPRT"] = float(shat_state.shatprt)
    intermediates["ZOMR_ASKED"] = float(shat_state.zomr_asked)

    # US Mk 8 extreme-conditions override (FH80MAIN.BAS:725-734).
    # Fires for NATION=1, PROJ=20, PPLUS=0 when (TD/D)·OB > 32.175.
    plm_override, pdm_override, critagl_override, nsdamagl_override, mk8_fired = (
        _apply_us_mk8_extreme_conditions(
            nation=int(inputs.nation), projectile_index=inputs.projectile_index,
            ppplus=ppplus, td_over_d=td / d,
            obliquity_deg=ob,
        )
    )
    if mk8_fired:
        plm = plm_override
        pdm = pdm_override
        # Replace the projectile so the downstream damage chain (NOSEDAM uses
        # NSDAMAGL, DOCRTGOOD/CRTAPR uses CRITAGL) sees the lowered values.
        proj = dataclasses.replace(
            proj, critagl=critagl_override, nsdamagl=nsdamagl_override,
        )
        audit.append(
            "US Mk 8 extreme-conditions override fired: DAMCHK > 32.175 → "
            "PLM=PDM=0.94, CRITAGL=NSDAMAGL=25 — \"USE NEXT-BEST PROJ (= 19)\" "
            "(FH80MAIN.BAS:725-734)"
        )
    intermediates["PLM"] = plm
    intermediates["PDM"] = pdm
    intermediates["MK8_OVERRIDE_FIRED"] = float(mk8_fired)

    # --- 7. PROJQMODS ---
    tcal = f32(td / d)                      # TCAL (FH80SBM1.BAS:1150)
    polmod, poimod = projqmods(proj, ob, tcal)
    intermediates["POLMOD"] = polmod
    intermediates["POIMOD"] = poimod
    audit.append(f"POLMOD={polmod:.4f}, POIMOD={poimod:.4f}")

    # --- 8. PENCONST (FH80MAIN.BAS:741) — PENCONST# is a DOUBLE variable ---
    penconst = PENCONST_C * d * sc * den
    intermediates["PENCONST"] = penconst

    # --- 9. PNL & PNLPR & PNI (FH80MAIN.BAS:786-799) ---
    pnl = plm  # FH80MAIN.BAS:738
    if (pnl < 1.0 and hard > 1) or hard == 0:
        pnlpr = 1.0
    elif abs(hard) == 1:
        pnlpr = softqpmax  # BAS:792 — soft cap or hood max quality
    else:
        pnlpr = pnl
    if pnl > pnlpr:
        pnl = pnlpr
    # PNI = PDM with PNL clamp (FH80MAIN.BAS:799). PNI < 0 sentinel forces
    # PNI = PNL (PDAM = -1 projectiles use this).
    pni = pdm
    if pni < 0 or pni > pnl:
        pni = pnl
    intermediates["PNL"] = pnl
    intermediates["PNLPR"] = pnlpr
    intermediates["PNI"] = pni

    # --- 10. SETOBMULT — obliquity multiplier ---
    # TPCAL (with THIN / TRUTHIN) is pen-effective thickness WITHOUT backing.
    # TEFF (with backing) is used only in the velocity formulas
    # (BAS:844/868/873/883/919), never in the thin/thick MSHAT selection.
    ob_mult = obliquity_model.multiplier(
        ob_deg=ob,
        plate_thickness_caliber=tpcal,
        thin_threshold_caliber=thresholds.thin,
        truthin_caliber=thresholds.truthin,
    )
    mo = ob_mult.mo
    mshat = ob_mult.mshat
    intermediates["MO"] = mo
    intermediates["MSHAT"] = mshat
    audit.extend(ob_mult.audit)

    # --- 11. CALCVDF ---
    vdfstd, vdfbnd = calc_vdf(armor, proj, armor_idx, hard, ob)
    intermediates["VDFSTD"] = vdfstd
    intermediates["VDFBND"] = vdfbnd

    # --- 12. SHTRMULTSELECT ---
    shatmult = shtrmult_select(armor, proj, armor_idx, ta, ob, hard,
                               nsshat=shat_state.nsshat)
    intermediates["SHATMULT"] = shatmult

    # --- 13. Shatter velocities (FH80MAIN.BAS:805-879) ---
    # Computed before MODIFYVDF, whose Harvey / weak-bodied branches reassign
    # VHSHAT/VHSHATMAX from VLSHAT/VLSHATMAX (FH80SBM2.BAS:508-509, 533-534).
    lcdam = 0.5 if (proj.ltcase == 2 and tcal > _POINT67) else 0.0
    lcmod = f32(lcdam * (tcal - _POINT67))  # LCMOD (FH80SBM1.BAS:1155)
    pnlshat, pshmax = compute_pnlshat_pshmax(
        proj, pnl, wt, wb if wb is not None else float("nan"), ob, lcmod,
        softqpmax=softqpmax,
    )
    # FH80MAIN.BAS:836 — with SHAT=1 the effective limit uses PNLSHAT.
    if shat_state.shat == 1:
        pni = pnlshat
        intermediates["PNI"] = pni
    intermediates["PNLSHAT"] = pnlshat
    intermediates["PSHMAX"] = pshmax

    # VLND — undamaged-projectile NBL (FH80MAIN.BAS:844)
    # A check of the port's own (no BAS statement): PENCONST, PNL, POLMOD
    # and PNLPR are all positive with FACEHD80's tables, by the bounds given
    # in compute_shatter_velocities.
    if penconst <= 0 or pnl <= 0 or polmod <= 0 or pnlpr <= 0:
        raise ArithmeticError(
            "FACEHARD: a term of the limit formula (PENCONST, PNL, POLMOD or "
            "PNLPR) is not positive, which FACEHD80's own tables cannot produce")
    vlnd = math.floor(f32((teff * mo / (penconst * pnlpr)) ** VXP))

    shatvdf = compute_shatvdf(vdfstd, ob)
    vlshat, vhshat, vlshatmax, vhshatmax = compute_shatter_velocities(
        teff, mshat, penconst, shatmult, pshmax, pnlshat, shatvdf,
    )
    intermediates["SHATVDF"] = shatvdf
    intermediates["VLSHAT"] = float(vlshat)
    intermediates["VLSHATMAX"] = float(vlshatmax)

    # --- 14. Master NBL formula (FH80MAIN.BAS:883-905) ---
    vltru_unrounded = f32((teff * mo / (penconst * pnl * polmod)) ** VXP)

    # PLIM < .85 weak projectile: NBL on the shattered-projectile obliquity
    # curve (FH80MAIN.BAS:887-901), from the UNROUNDED VLTRU.
    swapflg = 0
    vltruwk: float | None = None
    if proj.plim < f32(0.85):
        vltruwk = f32(((mshat / mo) ** VXP) * vltru_unrounded)
        # SWAPFLG: the weak projectile breaks up like a shattered one even
        # where it does not shatter (FH80MAIN.BAS:895).
        if (
            (armor.softshat != 1 and armor.cmpnd == 0 and armor.thnchl == 0)
            or (armor.cmpnd == 1 and ppplus < f32(0.2))
            or (armor.thnchl == 1 and ppplus < f32(0.1))
        ):
            swapflg = 1
        intermediates["VLTRUWK"] = vltruwk
    intermediates["SWAPFLG"] = float(swapflg)

    # MAIN:903-905 — round, then snap to VLND when within 1 ft/sec.
    vltru = math.floor(vltru_unrounded)
    if abs(vltru - vlnd) <= 1:
        vltru = vlnd

    # --- 15. MODIFYVDF (FH80SBM2.BAS:478-552) ---
    # Takes VLTRU as it stands here (rounded, before any swap): line 544
    # scales VHTRU by VLTRUWK / VLTRU and only then does line 545 replace
    # VLTRU by INT(VLTRUWK) when SWAPFLG = 1.
    vhtru, vhnd, vhshat, vhshatmax, vdfusedpr, shatvdfpr = modify_vdf_basic(
        vltru, vlnd, vdfstd, vdfbnd, armor_idx,
        ta, proj, armor,
        vlshat, vlshatmax, vhshat, vhshatmax,
        shatvdf=shatvdf,
        vltruwk=vltruwk,
        vltru_rounded_for_swap=vltru,
        cart=shat_state.cart,
    )
    if swapflg == 1 and vltruwk is not None:
        # FH80SBM2.BAS:545: VLTRU = VLTRUWK: VLTRU = INT(VLTRU). The ±1 snap
        # to VLND is not repeated — it exists only at MAIN:905.
        vltru = math.floor(vltruwk)

    intermediates["VLTRU"] = float(vltru)
    intermediates["VLND"] = float(vlnd)
    intermediates["VHTRU"] = float(vhtru)
    intermediates["VHND"] = float(vhnd)
    intermediates["VHSHAT"] = float(vhshat)
    intermediates["VHSHATMAX"] = float(vhshatmax)
    intermediates["VDFUSEDPR"] = vdfusedpr
    intermediates["SHATVDFPR"] = shatvdfpr

    # --- 15b. VITRU (FH80MAIN.BAS:915-922) — effective-limit velocity ---
    # VITRU = -1 sentinel when PNL=PNI AND CRITAGL≠0 (DOCRTGOOD owns body
    # damage in that case). Otherwise
    #   VITRU = INT((TEFF·MO / (PENCONST·PNI·POIMOD))^VXP), not below VLTRU.
    if pnl == pni and proj.critagl != 0.0:
        vitru = -1
    else:
        vitru = math.floor(f32((teff * mo / (penconst * pni * poimod)) ** VXP))
        if vitru < vltru:
            vitru = vltru
    intermediates["VITRU"] = float(vitru)

    # VSCRIT (FH80MAIN.BAS:925-926) — average critical velocity of a British
    # "Cardonald" projectile; read by the dispatch only for CARDONALD = 1.
    vscrit = math.floor(f32(vhshat / (1.0 - f32(0.83) * vdfstd)))
    intermediates["VSCRIT"] = float(vscrit)

    # CRVFLAG (FH80MAIN.BAS:978-979) — curved-plate rule activation gate.
    # CRVFLAG=1 ⇔ user said "strongly curved" AND OB > 45° AND projectile is
    # not extremely brittle (SHATRES < 2, so neither cast iron nor brittle
    # cast steel). The flag propagates into the damage chain (CRVRL=1 when
    # PENFLG=1) and into the effective-limit chain, where the OB > OBRK
    # branch sets MINEV4 (BAS:2018-2028) — see effective_velocity.py.
    crvflag = 1 if (
        inputs.curved_plate
        and ob > 45.0
        and proj.shatres < 2
    ) else 0
    intermediates["CRVFLAG"] = float(crvflag)

    # --- 16. Damage-state dispatch (FH80MAIN.BAS:994-1178, SHAT=0 sub-tree) ---
    # OBCRIT — port of FH80MAIN.BAS:763-775. The +6 (brittle non-compound) and
    # +12 (compound) bonuses kick in only for BEND=1 against armors that satisfy
    # (SOFTSHAT=0 OR CART>0) AND THNCHL=0 — CART being the working flag, which
    # MAIN:571 zeroes once the projectile shatters.
    if proj.bend == 1:
        obcrit = abs(proj.critagl)
        if (armor.softshat == 0 or shat_state.cart > 0) and armor.thnchl == 0:
            obcrit += 12.0 if armor.cmpnd == 1 else 6.0
    else:
        obcrit = -1.0
    intermediates["OBCRIT"] = float(obcrit)

    # Dispatch routing per FH80MAIN.BAS:994 outer IF:
    #   SHAT=0 OR (SHAT=1 AND HARD=2)  → SHAT=0 sub-tree (or HARD=2 sub-tree)
    #   SHAT=1 AND HARD!=2             → SHAT=1 normal-shatter sub-tree
    if shat_state.shat == 1 and hard == 2:
        # JAP uncapped Type 91 with cap-head (BAS:998-1012)
        dispatch = dispatch_shat1_hard2(
            vltru=vltru, vhtru=vhtru,
            vlshat=vlshat, vlshatmax=vlshatmax,
            vhshat=vhshat, vhshatmax=vhshatmax,
        )
    elif shat_state.shat == 1:
        # Normal shatter (BAS:1180-1193)
        dispatch = dispatch_shat1_other(
            vlshat=vlshat, vlshatmax=vlshatmax,
            vhshat=vhshat, vhshatmax=vhshatmax,
        )
    else:
        # SHAT=0 (most common path; BAS:1013-1178)
        dispatch = dispatch_shat0(
            vltru=vltru, vlnd=vlnd, vhtru=vhtru, vhnd=vhnd,
            vlshat=vlshat, vlshatmax=vlshatmax,
            vhshat=vhshat, vhshatmax=vhshatmax,
            obliquity_deg=ob,
            proj=proj,
            vs_fps=vs,
            vitru=vitru, vscrit=vscrit, obcrit=obcrit,
        )
    vlmt_nbl = float(dispatch.vlmt)
    vhol_hbl = float(dispatch.vhol)
    intermediates["VLMT"] = vlmt_nbl
    intermediates["VHOL"] = vhol_hbl
    intermediates["VLDAM"] = float(dispatch.vldam)
    intermediates["VHDAM"] = float(dispatch.vhdam)

    if shat_state.shat == 1:
        # Which rows those are is in `markers` (for the Japanese Type 91 with
        # its cap head in place the holing limit stays on the unshattered H1
        # row, FH80MAIN.BAS:1001-1003), so the line does not name them.
        audit.append(
            f"Projectile shatters (SHAT=1, NSSHAT={shat_state.nsshat}): "
            f"VLMT={vlmt_nbl:.0f}, VHOL={vhol_hbl:.0f}"
        )
    else:
        if vlmt_nbl != vltru:
            audit.append(
                f"Dispatch lid fired: VLMT={vlmt_nbl:.0f} (N1 VLTRU={vltru})"
            )
        if vhol_hbl != vhtru:
            audit.append(
                f"Dispatch lid fired: VHOL={vhol_hbl:.0f} (H1 VHTRU={vhtru})"
            )

    audit.append(f"FINAL: NBL (VLMT)={vlmt_nbl:.0f} fps, HBL (VHOL)={vhol_hbl:.0f} fps")

    return FacehardOutputs(
        vlmt_nbl_fps=vlmt_nbl,
        vhol_hbl_fps=vhol_hbl,
        intermediates=intermediates,
        audit=audit,
        armor_params=armor,
        projectile=proj,
        markers={
            "N1": dispatch.n1_marker, "N2": dispatch.n2_marker,
            "N3": dispatch.n3_marker, "N4": dispatch.n4_marker,
            "H1": dispatch.h1_marker, "H2": dispatch.h2_marker,
            "H3": dispatch.h3_marker, "H4": dispatch.h4_marker,
        },
    )
