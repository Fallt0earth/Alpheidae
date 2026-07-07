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

CURRENT SCOPE (the "happy path" — to be expanded incrementally):
- Intact AP/APC/APCBC projectile vs face-hardened plate
- Obliquity 0°-70° (above 70° unshattered penetration is impossible per BAS)
- No backing material (TEFF = TP)
- No curved plate
- No cap-head loss / mid-flight nose covering loss
- Returns VLTRU (NBL) and VHTRU (HBL); does not yet model VLSHAT (shatter limits)
- BEND-projectile logic ported but not yet exercised (CARDONALD recovery rules etc.)

NOT YET PORTED (exotic/special cases — refused with clear messages):
- Hood/cap-head removal (OBHDSAPCAP)
- BENDLOGIC post-impact recovery
- DAMAGESETUP / SHATRDAM / NOSEDAM / NOSEBROKE / PENVRVPLGCALC (post-impact damage state)
- THRESHOLDCALC (EBL — Effective Ballistic Limit, fit-to-burst threshold)
- PLUGCALC (plate plug weights)
- The damage-state dispatch at FH80MAIN.BAS:1000-1186 (selects which of
  VLTRU/VLSHAT/VLND becomes VLMT/VHOL based on shatter regime)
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
from alpheidae.calc.facehard.scaling import scale_factor
from alpheidae.calc.facehard.thresholds import get_thin_thresholds
from alpheidae.calc.obliquity.base import ObliquityModel
from alpheidae.calc.obliquity.fh80_table import Fh80TableModel


# --- Module constants from FH80SBM1.BAS:885-890 (SUB INITVALHDR) ----------

VXP = 1.0 / 1.21               # = 0.8264462809917355
VDFHARVEY = 0.13
VDFSTDWW1 = 0.1256839
VDFSTDWW2 = 0.09
VDFBRK = 0.02
PENCONST_C = 1.9822e-6         # FH80MAIN.BAS:741


# --- Inputs and outputs --------------------------------------------------


@dataclass(frozen=True, slots=True)
class FacehardInputs:
    """All inputs needed to compute NBL/HBL via the FACEHARD pipeline."""

    armor: FH80ArmorIndex | int
    nation: FH80Nation | int
    projectile_index: int
    plate_thickness_in: float          # TA — actual plate thickness
    diameter_in: float                 # D
    weight_lb: float                   # WT
    obliquity_deg: float               # OB (must be 0-70 for current happy path)
    body_weight_lb: float | None = None  # WB; defaults to weight_lb if not set
    striking_velocity_fps: float = 0.0   # VS — only affects dispatch markers
    # CAPHDRMV input (FH80MAIN.BAS:333) — JAP Type 88/91/1 cap-head removed
    # mid-flight or by water entry. Only activates CAPHDLOSS when the
    # projectile carries CAPHD=2 (Japanese Type 91 family). Default False.
    caphd_removed: bool = False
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
    # Optional overrides; None = use defaults
    user_ub_override: float | None = None
    user_q_override: float | None = None


@dataclass(frozen=True, slots=True)
class FacehardOutputs:
    """Computed NBL/HBL plus all intermediates and an audit trail.

    `vlmt_nbl_fps` and `vhol_hbl_fps` are the dispatched ballistic limits
    (post FH80MAIN.BAS:994-1178 SHAT=0 dispatch). For most happy-path cases
    they equal VLTRU / VHTRU; under high-OB or weak-projectile lids they
    can be replaced by VLSHAT / VHSHAT / VLSHATMAX / VHSHATMAX. Raw VLTRU /
    VHTRU live in `intermediates` (they're what FH80 prints on N1 / H1).
    """

    vlmt_nbl_fps: float                # VLMT — final dispatched NBL
    vhol_hbl_fps: float                # VHOL — final dispatched HBL
    intermediates: dict[str, float]
    audit: list[str]
    # Selected armor and projectile for downstream display
    armor_params: FH80ArmorParams
    projectile: FH80Projectile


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
            return 0.1
        if proj.bend == 2:
            return 0.1
        return 0.2
    if armor.thnchl == 1:
        if proj.shatres == 2 or proj.braak == 2 or proj.bend == 2:
            return 0.0
        return 0.1
    return 0.0


def compute_caphdloss(caphd: int, caphd_removed: bool, ob_deg: float) -> float:
    """Port of FH80MAIN.BAS:442-448 — CAPHDLOSS for JAP Type 88/91/1 cap-head.

    CAPHDLOSS only fires when the projectile carries CAPHD=2 (Japanese Type
    88/91/1 family) AND the user has flagged the cap-head as removed
    (post-water-entry or impact-stripped scenarios).

    Formula:
      OB <  45° : CAPHDLOSS = 0.045
      OB >= 45° : CAPHDLOSS = 0.045 · cos²(2·(OB - 45°))

    Closes cut corner #4. The helper is exposed for unit testing; the
    pipeline calls it once and threads the value into PLM (BAS:703) and
    PDM (BAS:720). For non-JAP projectiles or when CAPHDRMV is unset,
    the function returns 0.0 — the historical default.
    """
    if caphd != 2 or not caphd_removed:
        return 0.0
    if ob_deg < 45.0:
        return 0.045
    angle = 2.0 * math.radians(ob_deg - 45.0)
    return 0.045 * (math.cos(angle) ** 2)


def compute_softqpmax(weight_lb: float, body_weight_lb: float) -> float:
    """Port of FH80SBM2.BAS:370-372 SOFTQPMAX computation.

    `SOFTQPMAX = 1 - (1.1·(WT-WB)/WT - 0.0268)` with INT(1000·x + .5)/1000
    rounding and a 1.0 ceiling. Models the energy loss when a soft AP cap
    or hood is stripped from the projectile body on impact.

    For hard-capped projectiles (WT == WB) this returns 1.0 (no penalty).
    """
    softqp_tmp = 1.0 - (1.1 * (weight_lb - body_weight_lb) / weight_lb - 0.0268)
    softqpmax = math.floor(1000.0 * softqp_tmp + 0.5) / 1000.0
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
        plm = proj.plim - caphdloss
    if plm < 1.0:
        plm += ppplus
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

    CAPHDLOSS is now plumbed via `compute_caphdloss(caphd, caphd_removed,
    ob)` (cut corner #4 closed in v1.5 Item 9). Default 0.0 for the
    common case (CAPHDRMV=0 or non-JAP-Type-91).
    """
    if proj.plim > 1.0 and proj.apcap != hard:
        pdm = proj.pdam * (1.0 - (proj.plim - 1.0) / proj.plim)
    else:
        pdm = proj.pdam - caphdloss
    if 0.0 < pdm < 1.0:
        pdm = pdm + ppplus
    return pdm


def _apply_us_mk8_extreme_conditions(
    nation: int, projectile_index: int, ppplus: float,
    plate_thickness_in: float, qdam: float, diameter_in: float,
    obliquity_deg: float,
) -> tuple[float, float, float, float, bool]:
    """Port of FH80MAIN.BAS:725-734 — US AP Mk 8 extreme-conditions override.

    For the US Best AP projectile (NATION=1, PROJ=20) with no PPLUS bonus,
    when DAMCHK = (TD/D) · OB > 32.175 (a stand-in for "tough plate at high
    obliquity"), the projectile is downgraded to next-best (Mk 8 → Mk 7-class)
    behavior: PLM = PDM = 0.94, CRITAGL = NSDAMAGL = 25.

    Returns (plm_override, pdm_override, critagl_override, nsdamagl_override,
    fired). Caller uses overrides only when fired=True.
    """
    if nation != 1 or projectile_index != 20 or ppplus != 0.0:
        return 0.0, 0.0, 0.0, 0.0, False
    td = plate_thickness_in * qdam        # TD = TA · QDAM
    damchk = (td / diameter_in) * obliquity_deg
    if damchk > 32.175:
        return 0.94, 0.94, 25.0, 25.0, True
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
    lcdam = 0.5 if (proj.ltcase == 2 and td_over_d > 0.67) else 0.0
    oprime = min(obliquity_deg, 60.0)  # cap at 60° per BAS:1153

    lcmod = lcdam * (td_over_d - 0.67)
    polmod = 1.0 + proj.cld * oprime - proj.ald * td_over_d * (oprime ** proj.bld) - lcmod
    polmod = max(0.1, min(polmod, 1.0))

    if proj.aed < 0:
        poimod = polmod  # no-op when AED<0
    else:
        poimod = 1.0 + proj.ced * oprime - proj.aed * td_over_d * (oprime ** proj.bed) - lcmod
        poimod = max(0.095, min(poimod, 1.0))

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
        vdfval_rad = math.radians(90.0) * (2.0 * (obvdf - 22.5) / 22.5 + 1.0)
        dif1 = 0.08
        dif2 = 0.01
        vdfbnd = (vdfused / (dif1 + dif2)) * (
            dif1 * (1.0 - math.sin(vdfval_rad)) / 2.0 + dif2
        )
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
            pnlshat = pnlshat * (1.0 - lcmod)
        # Soft AP cap or hood (APCAP = ±1) WITH a windscreen layer (WT != WB)
        # steals extra energy; otherwise capped at 1.0.
        if abs(proj.apcap) == 1 and weight_lb != body_weight_lb:
            pshmax = softqpmax
        else:
            pshmax = 1.0
        if pnlshat < 0.095:
            pnlshat = 0.095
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
            pnlshat = pnlshat + (pshmax - pnlshat) * (obliquity_deg - 15.0) / 15.0

    return pnlshat, pshmax


def compute_shatvdf(vdfstd: float, obliquity_deg: float) -> float:
    """Port of FH80MAIN.BAS:856-863 — SHATVDF.

    Defines the shatter HBL-to-NBL gap multiplier:
      OB <= 45: SHATVDF = 1 / (1 - VDFSTD)
      OB >  45: SHATVDF = 1 / (1 - VDFSTD * cos(2·(OB-45°))^8) — gap narrows
    """
    if obliquity_deg <= 45.0:
        return 1.0 / (1.0 - vdfstd)
    angle = 2.0 * math.radians(obliquity_deg - 45.0)
    return 1.0 / (1.0 - vdfstd * math.cos(angle) ** 8)


def compute_shatter_velocities(
    teff: float, mshat: float, penconst: float,
    shatmult: float, pshmax: float, pnlshat: float,
    shatvdf: float,
) -> tuple[int, int, int, int]:
    """Port of FH80MAIN.BAS:868-879 — VLSHAT / VLSHATMAX / VHSHAT / VHSHATMAX.

    Returns (vlshat, vhshat, vlshatmax, vhshatmax) all rounded to int via floor.
    """
    if mshat <= 0 or pshmax <= 0 or pnlshat <= 0:
        return 0, 0, 0, 0

    # VHSHATMAX: best-possible shatter HBL (perfect projectile, normal OB MSHAT)
    vhshatmax = (teff * shatmult * mshat / (penconst * pshmax)) ** VXP
    vhshatmax = math.floor(vhshatmax)
    # VLSHATMAX: best-possible shatter NBL derived from VHSHATMAX
    vlshatmax = math.floor(shatvdf * vhshatmax)

    # VHSHAT: actual shatter HBL with damage-quality PNLSHAT
    vhshat = (teff * shatmult * mshat / (penconst * pnlshat)) ** VXP
    vhshat = math.floor(vhshat)
    # Rounding-error fix (BAS:877)
    if abs(vhshat - vhshatmax) <= 1:
        vhshat = vhshatmax
    # VLSHAT: shatter NBL derived from VHSHAT
    vlshat = math.floor(shatvdf * vhshat)

    return vlshat, vhshat, vlshatmax, vhshatmax


def shtrmult_select(armor: FH80ArmorParams, proj: FH80Projectile,
                    armor_idx: FH80ArmorIndex, plate_thickness_in: float,
                    obliquity_deg: float, hard: int, nsshat: int = 0) -> float:
    """Port of FH80SBM2.BAS:1168-1199 SUB SHTRMULTSELECT.

    Returns SHATMULT — multiplier for shattered-projectile NBL/HBL.

    The NSSHAT condition (FH80SBM2.BAS:1184, 1186) is now active —
    closes cut corner #2. NSSHAT is the nose-only-shatter flag from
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
            shatmult = 1.25 - 0.03125 * plate_thickness_in
    elif (
        armor.softshat == 2 and abs(hard) == 1
        and nsshat == 1
        and obliquity_deg <= 20.0
    ):
        # BAS:1184 — 1.2 bonus for improved British WWI plates with regular
        # soft-capped proj at OB ≤ 20° AND NSSHAT=1 (complete shatter).
        shatmult = 1.2
    elif (
        armor.softshat == 1 and hard < 3 and proj.bend == 0
        and (nsshat == 0 or nsshat == 2 or obliquity_deg > 20.0)
    ):
        # BAS:1186 — 1.4 bonus for best-SOFTSHAT plates when proj has either
        # complete shatter (NSSHAT=0/2) or nose-only shatter at OB > 20°.
        shatmult = 1.4
    else:
        shatmult = 1.3
        # Worst-case clamp (BAS:1192-1193) — inside the ELSE arm only;
        # see the scoping-quirk note in the docstring.
        if (proj.plim / shatmult) < 0.607:
            shatmult = proj.plim / 0.607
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
      - shtrmult_select NSSHAT condition (currently dropped — cut corner #2)
      - PLUGCALC (CART=0 if SHAT=1; SHAT enlarges plug)

    The OB=15-20° "Zone of Mixed Results" prompt for soft caps & hoods
    (BAS:536-545) is interactive in the BAS. Our happy-path port defaults to
    `softcap_works_in_zomr=True` (no SHAT override), matching how a user
    would normally answer.

    `caphd` is the JAP Type 91 cap-head flag (0 in our happy path; only
    fires for specific 8"/15.5cm IJN projectiles with the cap head still
    attached on impact).
    """
    shat = 0
    nsshat = 0
    cart = armor.cartwl
    shatprt = 0

    obrad = ob_deg / 57.29578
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
    minshvel = 1.0
    if skipshtr != 1:
        # Regular shatter logic (BAS:508-533) — only when not skipped
        if skipshtr == 0:
            toothick = 1 if td_over_d >= 0.67 else 0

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
        if 15.0 < ob_deg <= 20.0 and abs(hard) == 1 and not softcap_works_in_zomr:
            shat = 1
            cart = 0
            nsshat = 0

        # MINSHVEL — nose-only-shatter velocity cutoff (BAS:562-567).
        if shat == 1 and nsshat == 0:
            if proj.nsdamagl > 0 and ob_deg <= 15.0:
                vnoshatmax = 1170.0
                nsvalue = proj.nsdamagl / 20.0
                minshvel = 1.0 + math.sqrt(nsvalue) * vnoshatmax * cos_ob
                if vs_fps < minshvel:
                    nsshat = 2

    # IRONPROJ label — final adjustments (BAS:569-575)
    if shat == 1:
        cart = 0
    hf = 1 if (shat == 0 and ob_deg > 70.0) else 0

    return ShatState(
        shat=shat, nsshat=nsshat, cart=cart, hf=hf,
        minshvel=minshvel, shatprt=shatprt,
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
            vdfthin = -0.023 * plate_thickness_in + 0.184
        vdf_combined = VDFBRK + vdfthin
        vhtru = (1.0 - vdf_combined) * vltru
        vhnd = (1.0 - vdf_combined) * vlnd
        vhshat = math.floor((1.0 - vdf_combined) * vlshat)
        vhshatmax = math.floor((1.0 - vdf_combined) * vlshatmax)
        # BAS:510-511
        vdfusedpr = vdf_combined
        if vdf_combined < shatvdf:
            shatvdfpr = vdf_combined
    elif vdfbnd == 0.0 and (proj.braak == 0 or proj.ltcase == 2):
        # Standard AP path (BAS:514-516) — VHSHAT/VHSHATMAX unchanged.
        # VDFUSEDPR / SHATVDFPR stay at VDFSTD default.
        vhtru = (1.0 - vdfstd) * vltru
        vhnd = (1.0 - vdfstd) * vlnd
    elif vdfbnd > 0.0:
        # BEND=1 British deformable projectile (BAS:517-526) — VHSHAT/VHSHATMAX
        # unchanged. Special averaging for medium-face SOFTSHAT=1 armors with
        # no cartwheel.
        # BAS:518 tests the working CART flag, not raw CARTWL.
        if 45.0 < armor.ub < 70.0 and cart_working == 0 and armor.softshat == 1:
            avg_vdf = (vdfstd + vdfbnd) / 2.0
            vhtru = (1.0 - avg_vdf) * vltru
            vhnd = (1.0 - avg_vdf) * vlnd
            vdfusedpr = avg_vdf  # BAS:521
        else:
            vhtru = (1.0 - vdfbnd) * vltru
            vhnd = (1.0 - vdfbnd) * vlnd
            vdfusedpr = vdfbnd  # BAS:525
    else:
        # Weak-bodied projectile, BRAIK>0 and LTCASE!=2 (BAS:528-536) — applies
        # VDFBRK to VHTRU/VHND AND VHSHAT/VHSHATMAX (lines 530-534).
        vhtru = (1.0 - VDFBRK) * vltru
        vhnd = (1.0 - VDFBRK) * vlnd
        vhshat = math.floor((1.0 - VDFBRK) * vlshat)
        vhshatmax = math.floor((1.0 - VDFBRK) * vlshatmax)
        # BAS:535-536
        vdfusedpr = VDFBRK
        if VDFBRK < shatvdf:
            shatvdfpr = VDFBRK

    # PLIM<0.85 weak-projectile HBL adjustment (FH80SBM2.BAS:543-546).
    # The BAS uses *rounded* VLTRU for the denominator, *unrounded* VLTRUWK
    # for the numerator — the slight asymmetry can shift VHTRU by ~1 fps.
    if proj.plim < 0.85 and vltruwk is not None and vltru_rounded_for_swap:
        ratio = vltruwk / vltru_rounded_for_swap
        vhtru = vhtru * ratio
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

    Selects VLMT/VHOL from {VLTRU, VLSHAT, VLSHATMAX, VLND} based on
    whether shatter-regime "lids" (the bounding maximum-pen velocities)
    apply at the given OB. SHAT=1 (impact shatter) plus HARD≠2 plus
    high-OB cases are NOT covered — they raise NotImplementedError if
    relevant. SHAT is ALWAYS 0 in our happy path.

    `vscrit`, `vitru`, `obcrit`, `vs_fps` only affect markers (N1/H1
    "-!#-" vs "-!-" with N4/H4 "-#-"), NOT the velocities. We compute
    them so the audit trail explains why a given marker was chosen.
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
                # Post-impact uses VLND (BAS:1080-1087)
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
            h1, h4 = "", ""
            h2 = "-!-"
            h3 = "-#-"
            if vhshat == vhshatmax:
                h2, h3 = "", "-!#-"
    return vhol, vhdam, h1, h2, h3, h4


# --- Main pipeline -------------------------------------------------------


def compute_facehard_nbl_hbl(
    inputs: FacehardInputs,
    obliquity_model: ObliquityModel | None = None,
) -> FacehardOutputs:
    """Compute VLMT (NBL) and VHOL (HBL) for the given inputs.

    Direct port of FH80MAIN.BAS:637-905 (CALCBL block) for the happy-path
    scenario (intact AP/APC vs face-hardened plate, OB 0-70°, no backing).

    Raises NotImplementedError for cases that require the post-impact damage
    state machine (e.g., shatter regime, BEND projectiles below cap velocity).
    """
    obliquity_model = obliquity_model or Fh80TableModel()
    audit: list[str] = []
    intermediates: dict[str, float] = {}

    # --- 1. Resolve armor and projectile ---
    armor_idx = FH80ArmorIndex(inputs.armor)
    armor_base = ARMOR_TABLE[armor_idx]
    proj = get_projectile(inputs.nation, inputs.projectile_index)
    audit.append(f"Armor: {armor_idx.name} (Q={armor_base.q}, UB={armor_base.ub})")
    audit.append(
        f"Projectile: nation={FH80Nation(inputs.nation).name} idx={inputs.projectile_index} "
        f"(PLIM={proj.plim:.3f}, APCAP={proj.apcap}, BEND={proj.bend})"
    )

    # --- 1b. Full decap: WT = WB means no cap remains (FH80MAIN.BAS:391-399
    # CAPGONE). Detection requires an EXPLICIT body weight equal to the total
    # weight — body_weight_lb=None merely defaults WB to WT for the formulas
    # and must NOT read as a decapped shell.
    decapped = (
        inputs.body_weight_lb is not None
        and inputs.body_weight_lb >= inputs.weight_lb
    )
    if decapped and proj.caphd == 1 and inputs.projectile_index == 10:
        # Uncapped Type 91 AP that loses its cap head reverts to modified
        # pre-WWI uncapped AP parameters (FH80MAIN.BAS:392-397).
        proj = dataclasses.replace(
            proj,
            shatres=1, apcap=0, nsdamagl=5.0, plim=0.795, pdam=0.7,
            ald=0.000143, bld=2.249, cld=0.00267, critagl=0.0, braak=2,
            ltcase=0, aed=0.000247, bed=2.129, ced=0.00172, bend=0,
            cardonald=0,
        )
        audit.append(
            "Decap (WT=WB) on uncapped Type 91: swapped to modified DEFAULT3 "
            "parameters (FH80MAIN.BAS:392-397)"
        )
    elif decapped:
        audit.append("Decap (WT=WB): HARD=0, no cap remaining (FH80MAIN.BAS:399)")

    # --- 2. Apply per-call ARMORINFO adjustments (Harvey, KCAA1911, FACECALC) ---
    q = armor_base.q
    ub = armor_base.ub
    qdam = armor_base.qdam
    thnchl = armor_base.thnchl

    if armor_idx is FH80ArmorIndex.KCAA_1911:
        q = kcaa_1911_q_for_thickness(inputs.plate_thickness_in)
        qdam = q
        audit.append(f"KCAA1911 thickness-dependent Q: {q}")

    if armor_base.needs_facecalc:
        ub_calc = calc_variable_ub(armor_idx, inputs.plate_thickness_in)
        audit.append(f"FACECALC computed UB={ub_calc} (was {ub})")
        ub = ub_calc

    if armor_idx in (FH80ArmorIndex.HARVEY_MS, FH80ArmorIndex.HARVEY_NIS):
        harvey_mod = harvey_q_modifier(inputs.plate_thickness_in)
        q = armor_base.q * harvey_mod
        qdam = 0.864 * q
        thnchl = harvey_thnchl_for_ub(ub)
        audit.append(f"Harvey Q modifier: {harvey_mod:.4f} → Q={q:.4f}, QDAM={qdam:.4f}")

    # User overrides (e.g., from GUI)
    if inputs.user_ub_override is not None:
        ub = inputs.user_ub_override
    if inputs.user_q_override is not None:
        q = inputs.user_q_override

    armor = FH80ArmorParams(
        q=q, qdam=qdam, ub=ub, cartwl=armor_base.cartwl,
        cmpnd=armor_base.cmpnd, softshat=armor_base.softshat,
        thkthn=armor_base.thkthn, thnchl=thnchl,
        needs_facecalc=armor_base.needs_facecalc,
    )

    # --- 3. SCALEFACTOR ---
    is_harvey = armor_idx in (FH80ArmorIndex.HARVEY_MS, FH80ArmorIndex.HARVEY_NIS)
    sc = scale_factor(inputs.diameter_in, ub, is_harvey)
    intermediates["SC"] = sc
    audit.append(f"SCALEFACTOR: SC={sc:.4f} at D={inputs.diameter_in}, UB={ub}")

    # --- 4. Effective thicknesses ---
    tp = inputs.plate_thickness_in * q                           # TP — pen effective thickness
    td = inputs.plate_thickness_in * qdam                        # TD — proj-damage effective
    # ARMORBACK chain (FH80MAIN.BAS:241-263). Wood/cement enter as fractional
    # thickness (BAS stores them as inches/100 and inches/25 respectively, so
    # the addition to TEFF is `wood_in/100 + cement_in/25`). Metal backing
    # uses the De-Marre spaced-armor formula:
    #   QBK = 0.5 + (BTP / 10)
    #   BKEFF = 0.5 · (NBK · (MTLBACK · QBK / NBK)^1.4)^0.714286
    if inputs.backing_metal_total_in > 0.0:
        btp = max(1, min(5, inputs.backing_metal_type))
        qbk = 0.5 + btp / 10.0
        nbk = max(1, inputs.backing_num_plates)
        mtl = inputs.backing_metal_total_in
        bkeff = 0.5 * (nbk * (mtl * qbk / nbk) ** 1.4) ** 0.714286
    else:
        bkeff = 0.0
    teff_backing = (
        inputs.backing_wood_in / 100.0
        + inputs.backing_cement_in / 25.0
        + bkeff
    )
    teff = tp + teff_backing
    intermediates["TP"] = tp
    intermediates["TD"] = td
    intermediates["BKEFF"] = bkeff
    intermediates["TEFF_BACKING"] = teff_backing
    intermediates["TEFF"] = teff

    # --- 5. DEN (FH80MAIN.BAS:650) ---
    w_over_d3 = inputs.weight_lb / (inputs.diameter_in ** 3)
    den = w_over_d3 ** 0.2
    intermediates["DEN"] = den
    intermediates["W_over_D3"] = w_over_d3

    # --- 6. PPLUS bonus, PLM, PDM, SOFTQPMAX, CAPHDLOSS ---
    # HARD = APCAP, except a fully decapped shell (WT=WB) has HARD=0
    # (FH80MAIN.BAS:399: "NO CAP REMAINING ON SHELL").
    hard = 0 if decapped else proj.apcap
    intermediates["HARD"] = float(hard)
    ppplus = _apply_ppplus(armor, proj)
    body_weight_lb = inputs.body_weight_lb or inputs.weight_lb
    softqpmax = compute_softqpmax(inputs.weight_lb, body_weight_lb)
    # CAPHDLOSS (FH80MAIN.BAS:442-448) — JAP Type 91 cap-head removal.
    # Only fires when proj.caphd == 2 AND inputs.caphd_removed; otherwise 0.0.
    # Exercised by the JP Type 91 projectile family (JP proj 8-9) when the
    # historian sets the "Cap removed (diving shell)" checkbox on the
    # Calculation tab — models the Pearl Harbor / Force Z water-entry
    # cap-loss case. A fully decapped shell (WT=WB) skips the CAPHDRMV
    # question entirely in the BAS (GOTO CAPGONE at MAIN:304), so
    # CAPHDLOSS stays 0 in that case regardless of the checkbox.
    caphdloss = compute_caphdloss(
        proj.caphd, inputs.caphd_removed and not decapped, inputs.obliquity_deg,
    )
    plm = _apply_proj_quality(proj, ppplus, hard, softqpmax, caphdloss)
    pdm = _apply_pdm_quality(proj, ppplus, hard, caphdloss)
    intermediates["PPLUS"] = ppplus
    intermediates["SOFTQPMAX"] = softqpmax
    intermediates["CAPHDLOSS"] = caphdloss

    # --- 6b. SHAT/NSSHAT detection (FH80MAIN.BAS:455-567) ---
    # Detects whether the projectile shatters on impact, the nose-only-shatter
    # subtype (NSSHAT), the cartwheel flag (cleared by SHAT=1), and the
    # OB>70°+SHAT=0 high-flag HF. Hardcoded to SHAT=0 prior to v1.3 Phase 3.
    shat_state = detect_shat_state(
        proj=proj, armor=armor, armor_idx=armor_idx,
        hard=hard, td_over_d=td / inputs.diameter_in,
        ob_deg=inputs.obliquity_deg,
        vs_fps=inputs.striking_velocity_fps,
        caphd=proj.caphd,  # JAP Type 91 family carries caphd=2
    )
    intermediates["SHAT"] = float(shat_state.shat)
    intermediates["NSSHAT"] = float(shat_state.nsshat)
    intermediates["CART"] = float(shat_state.cart)
    intermediates["HF"] = float(shat_state.hf)
    intermediates["MINSHVEL"] = shat_state.minshvel

    # US Mk 8 extreme-conditions override (FH80MAIN.BAS:725-734).
    # Fires for NATION=1, PROJ=20, PPLUS=0 when (TD/D)·OB > 32.175.
    plm_override, pdm_override, critagl_override, nsdamagl_override, mk8_fired = (
        _apply_us_mk8_extreme_conditions(
            nation=int(inputs.nation), projectile_index=inputs.projectile_index,
            ppplus=ppplus, plate_thickness_in=inputs.plate_thickness_in,
            qdam=qdam, diameter_in=inputs.diameter_in,
            obliquity_deg=inputs.obliquity_deg,
        )
    )
    if mk8_fired:
        plm = plm_override
        pdm = pdm_override
        # Replace the projectile so downstream damage chain (NOSEDAM uses
        # NSDAMAGL, DOCRTGOOD/CRTAPR uses CRITAGL) sees the Mk 7-class values.
        proj = dataclasses.replace(
            proj, critagl=critagl_override, nsdamagl=nsdamagl_override,
        )
        audit.append(
            f"US Mk 8 extreme-conditions override fired: DAMCHK > 32.175 → "
            f"PLM=PDM=0.94, CRITAGL=NSDAMAGL=25 "
            f"(downgrade to Mk 7-class behavior; FH80MAIN.BAS:725-734)"
        )
    intermediates["PLM"] = plm
    intermediates["PDM"] = pdm
    intermediates["MK8_OVERRIDE_FIRED"] = float(mk8_fired)

    # --- 7. PROJQMODS ---
    polmod, poimod = projqmods(proj, inputs.obliquity_deg, td / inputs.diameter_in)
    intermediates["POLMOD"] = polmod
    intermediates["POIMOD"] = poimod
    audit.append(f"POLMOD={polmod:.4f}, POIMOD={poimod:.4f}")

    # --- 8. PENCONST (FH80MAIN.BAS:741) ---
    penconst = PENCONST_C * inputs.diameter_in * sc * den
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
    # PNI = PNL (PDAM = -1 projectiles like UCMN2 use this).
    pni = pdm
    if pni < 0 or pni > pnl:
        pni = pnl
    intermediates["PNL"] = pnl
    intermediates["PNLPR"] = pnlpr
    intermediates["PNI"] = pni

    # --- 10. SETOBMULT — obliquity multiplier ---
    thresholds = get_thin_thresholds(armor.thkthn)
    intermediates["THIN"] = thresholds.thin
    intermediates["TRUTHIN"] = thresholds.truthin
    # TPCAL = TP / D (FH80MAIN.BAS:434) — pen-effective thickness WITHOUT
    # backing. TEFF (with backing) is used only in the velocity formulas
    # (BAS:844/868/873/883/919), never in the thin/thick MSHAT selection.
    tpcal = tp / inputs.diameter_in
    intermediates["TPCAL"] = tpcal

    ob_mult = obliquity_model.multiplier(
        ob_deg=inputs.obliquity_deg,
        plate_thickness_caliber=tpcal,
        thin_threshold_caliber=thresholds.thin,
        truthin_caliber=thresholds.truthin,
    )
    mo = ob_mult.mo
    mshat = ob_mult.mshat
    intermediates["MO"] = mo
    intermediates["MSHAT"] = mshat
    audit.extend(ob_mult.audit)

    if mo >= 100.0:
        raise NotImplementedError(
            f"Obliquity {inputs.obliquity_deg}° is in unshattered-no-penetration "
            f"regime (OB > 70°). FACEHARD shatter-regime not yet ported."
        )

    # --- 11. CALCVDF ---
    vdfstd, vdfbnd = calc_vdf(armor, proj, armor_idx, hard, inputs.obliquity_deg)
    intermediates["VDFSTD"] = vdfstd
    intermediates["VDFBND"] = vdfbnd

    # --- 12. SHTRMULTSELECT ---
    shatmult = shtrmult_select(armor, proj, armor_idx,
                               inputs.plate_thickness_in,
                               inputs.obliquity_deg, hard,
                               nsshat=shat_state.nsshat)
    intermediates["SHATMULT"] = shatmult

    # --- 13. Master NBL formula (FH80MAIN.BAS:883) ---
    if penconst <= 0 or pnl <= 0 or polmod <= 0:
        raise ValueError("FACEHARD: zero/negative term in NBL denominator")
    vltru_unrounded = (teff * mo / (penconst * pnl * polmod)) ** VXP

    # VLND — undamaged-projectile NBL (FH80MAIN.BAS:844)
    vlnd = (teff * mo / (penconst * pnlpr)) ** VXP
    vlnd = math.floor(vlnd)

    # PLIM<0.85 weak-projectile shatter-OB-curve NBL (FH80MAIN.BAS:887-901).
    # Computed BEFORE VLTRU is rounded, since VLTRUWK uses unrounded VLTRU.
    swapflg = 0
    if proj.plim < 0.85 and mo > 0:
        vltruwk = ((mshat / mo) ** VXP) * vltru_unrounded
        # SWAPFLG: weak projectile breaks up like shatter even in unshattered
        # damage cases — fires for non-AVE1930 armors or compound/thin-chill
        # plates with low PPLUS bonuses (FH80MAIN.BAS:895).
        if (
            (armor.softshat != 1 and armor.cmpnd == 0 and armor.thnchl == 0)
            or (armor.cmpnd == 1 and ppplus < 0.2)
            or (armor.thnchl == 1 and ppplus < 0.1)
        ):
            swapflg = 1
        intermediates["VLTRUWK"] = vltruwk
        intermediates["SWAPFLG"] = float(swapflg)
    else:
        vltruwk = None

    # Round VLTRU to integer per BAS line 903
    vltru = math.floor(vltru_unrounded)
    if abs(vltru - vlnd) <= 1:
        vltru = vlnd

    # SWAPFLG=1: weak projectile uses VLTRUWK as VLTRU even in unshattered
    # branch (FH80SBM2.BAS:545: VLTRU = VLTRUWK: VLTRU = INT(VLTRU)).
    # Apply BEFORE storing VLTRU intermediate. NOTE: the BAS does NOT
    # re-apply the ±1 snap-to-VLND here — that snap exists only at
    # MAIN:905, before the swap.
    if swapflg == 1 and vltruwk is not None:
        vltru = math.floor(vltruwk)

    intermediates["VLTRU"] = float(vltru)
    intermediates["VLND"] = float(vlnd)

    # --- 14. Shatter velocities (FH80MAIN.BAS:805-879) ---
    # Computed BEFORE MODIFYVDF — Harvey/weak-bodied branches of MODIFYVDF
    # reassign VHSHAT/VHSHATMAX from VLSHAT/VLSHATMAX (FH80SBM2.BAS:508-509,
    # 533-534), so the shatter velocities must already exist at that point.
    body_weight_lb = inputs.body_weight_lb or inputs.weight_lb
    lcdam = 0.5 if (proj.ltcase == 2 and (td / inputs.diameter_in) > 0.67) else 0.0
    lcmod = lcdam * (td / inputs.diameter_in - 0.67)
    pnlshat, pshmax = compute_pnlshat_pshmax(
        proj, pnl, inputs.weight_lb, body_weight_lb, inputs.obliquity_deg, lcmod,
        softqpmax=softqpmax,
    )
    shatvdf = compute_shatvdf(vdfstd, inputs.obliquity_deg)
    vlshat, vhshat, vlshatmax, vhshatmax = compute_shatter_velocities(
        teff, mshat, penconst, shatmult, pshmax, pnlshat, shatvdf,
    )
    intermediates["PNLSHAT"] = pnlshat
    intermediates["PSHMAX"] = pshmax
    intermediates["SHATVDF"] = shatvdf
    intermediates["VLSHAT"] = float(vlshat)
    intermediates["VLSHATMAX"] = float(vlshatmax)

    # FH80MAIN.BAS:836 — SHAT=1 path replaces PNI with PNLSHAT (no separate
    # effective limit exists in the shatter regime). Always computed; only
    # affects VITRU when v1.4 Item 1 lights up the SHAT=1 dispatch.
    if shat_state.shat == 1:
        pni = pnlshat
        intermediates["PNI"] = pni

    # --- 15. MODIFYVDF (FH80SBM2.BAS:478-552) ---
    # Returns potentially-modified VHSHAT/VHSHATMAX in Harvey and weak-bodied
    # branches; pass-through in standard AP and BEND=1 branches. Also returns
    # VDFUSEDPR/SHATVDFPR which feed the post-impact damage TOPVEL formula.
    vhtru, vhnd, vhshat, vhshatmax, vdfusedpr, shatvdfpr = modify_vdf_basic(
        vltru, vlnd, vdfstd, vdfbnd, armor_idx,
        inputs.plate_thickness_in, proj, armor,
        vlshat, vlshatmax, vhshat, vhshatmax,
        shatvdf=shatvdf,
        vltruwk=vltruwk,
        vltru_rounded_for_swap=vltru,
        cart=shat_state.cart,
    )
    intermediates["VHTRU"] = float(vhtru)
    intermediates["VHND"] = float(vhnd)
    intermediates["VHSHAT"] = float(vhshat)
    intermediates["VHSHATMAX"] = float(vhshatmax)
    intermediates["VDFUSEDPR"] = vdfusedpr
    intermediates["SHATVDFPR"] = shatvdfpr

    # --- 15b. VITRU (FH80MAIN.BAS:915-922) — effective-limit velocity ---
    # VITRU = -1 sentinel when PNL=PNI AND CRITAGL≠0 (DOCRTGOOD owns body
    # damage in that case). Otherwise:
    #   VITRU = (TEFF · MO / (PENCONST · PNI · POIMOD))^VXP, INT-floored,
    #   clamped to ≥ VLTRU (you cannot penetrate intact if you cannot pen
    #   at all).
    if pnl == pni and proj.critagl != 0.0:
        vitru = -1
    else:
        vitru_unrounded = (teff * mo / (penconst * pni * poimod)) ** VXP
        vitru = math.floor(vitru_unrounded)
        if vitru < vltru:
            vitru = vltru
    intermediates["VITRU"] = float(vitru)

    # VSCRIT (FH80MAIN.BAS:925) — average critical British Cardonald proj
    # velocity. Used in dispatch only when proj.cardonald == 1 (BR proj 17).
    # For non-Cardonald projectiles VSCRIT has no effect (vscheck path
    # bypasses it), so the value here is exercised only on the rare
    # Cardonald path. Closes cut corner #8.
    if vdfstd > 0 and (1.0 - 0.83 * vdfstd) > 0:
        vscrit = math.floor(vhshat / (1.0 - 0.83 * vdfstd))
    else:
        vscrit = 0
    intermediates["VSCRIT"] = float(vscrit)

    # CRVFLAG (FH80MAIN.BAS:978-979) — curved-plate rule activation gate.
    # CRVFLAG=1 ⇔ user said "strongly curved" AND OB > 45° AND projectile is
    # not extremely brittle (SHATRES < 2, so neither cast iron nor brittle
    # cast steel). The flag propagates into the damage chain (CRVRL=1 when
    # PENFLG=1) and modifies dispatch in the OB > OBRK branch (BAS:2018-2028).
    # This port reaches CRVRL/SHATRDAM but does NOT yet fully implement the
    # SETMINEV dispatch alternative for curved plates — the dispatch tree
    # stays on the cosine-law NBL/HBL pair regardless. The body-damage
    # suppression for strong-steel projs at OB > 45° (the chief historian
    # value of CURV) is captured via the damage chain.
    crvflag = 1 if (
        inputs.curved_plate
        and inputs.obliquity_deg > 45.0
        and proj.shatres < 2
    ) else 0
    intermediates["CRVFLAG"] = float(crvflag)

    # --- 16. Damage-state dispatch (FH80MAIN.BAS:994-1178, SHAT=0 sub-tree) ---
    # OBCRIT — port of FH80MAIN.BAS:763-775. The +6 (brittle non-compound) and
    # +12 (compound) bonuses kick in only for BEND=1 against armors that satisfy
    # (SOFTSHAT=0 OR CARTWL>0) AND THNCHL=0.
    if proj.bend == 1:
        obcrit = abs(proj.critagl)
        if (armor.softshat == 0 or armor.cartwl > 0) and armor.thnchl == 0:
            obcrit += 12.0 if armor.cmpnd == 1 else 6.0
    else:
        obcrit = -1.0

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
            obliquity_deg=inputs.obliquity_deg,
            proj=proj,
            vs_fps=inputs.striking_velocity_fps,
            vitru=vitru, vscrit=vscrit, obcrit=obcrit,
        )
    vlmt_nbl = float(dispatch.vlmt)
    vhol_hbl = float(dispatch.vhol)
    intermediates["VLMT"] = vlmt_nbl
    intermediates["VHOL"] = vhol_hbl
    intermediates["VLDAM"] = float(dispatch.vldam)
    intermediates["VHDAM"] = float(dispatch.vhdam)

    if vlmt_nbl != vltru:
        audit.append(
            f"Dispatch lid fired: VLMT={vlmt_nbl:.0f} (was VLTRU={vltru})"
        )
    if vhol_hbl != vhtru:
        audit.append(
            f"Dispatch lid fired: VHOL={vhol_hbl:.0f} (was VHTRU={vhtru})"
        )

    audit.append(f"FINAL: NBL (VLMT)={vlmt_nbl:.0f} fps, HBL (VHOL)={vhol_hbl:.0f} fps")

    return FacehardOutputs(
        vlmt_nbl_fps=vlmt_nbl,
        vhol_hbl_fps=vhol_hbl,
        intermediates=intermediates,
        audit=audit,
        armor_params=armor,
        projectile=proj,
    )
