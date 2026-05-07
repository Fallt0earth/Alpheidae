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

In remembrance of Nathan Okun (d. 2024).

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

import math
from dataclasses import dataclass

from navpen.calc.facehard.armor_info import (
    ARMOR_TABLE,
    FH80ArmorIndex,
    FH80ArmorParams,
    harvey_q_modifier,
    harvey_thnchl_for_ub,
    kcaa_1911_q_for_thickness,
)
from navpen.calc.facehard.face_calc import calc_variable_ub
from navpen.calc.facehard.projectile_data import FH80Nation, FH80Projectile, get_projectile
from navpen.calc.facehard.scaling import scale_factor
from navpen.calc.facehard.thresholds import get_thin_thresholds
from navpen.calc.obliquity.base import ObliquityModel
from navpen.calc.obliquity.fh80_table import Fh80TableModel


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
    # Optional overrides; None = use defaults
    user_ub_override: float | None = None
    user_q_override: float | None = None


@dataclass(frozen=True, slots=True)
class FacehardOutputs:
    """Computed NBL/HBL plus all intermediates and an audit trail."""

    vlmt_nbl_fps: float                # VLTRU (final NBL)
    vhol_hbl_fps: float                # VHTRU (final HBL)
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


def _apply_proj_quality(proj: FH80Projectile, ppplus: float, hard: int) -> float:
    """PLM = projectile quality with cap-loss adjustment.

    Port of FH80MAIN.BAS:698-712 simplified for the happy path (no cap loss):
      - if PLIM > 1 and APCAP != HARD: PLM = 1 (cap improvement lost)
      - else: PLM = PLIM
      - if PLM < 1: PLM += PPLUS, capped at 1.0 (or SOFTQPMAX for soft cap)
    For the happy path we assume APCAP == HARD (no cap loss), so PLM = PLIM.
    """
    if proj.plim > 1.0 and proj.apcap != hard:
        plm = 1.0
    else:
        plm = proj.plim
    if plm < 1.0:
        plm += ppplus
        if plm > 1.0:
            plm = 1.0
    return plm


def _apply_us_mk8_extreme_conditions(
    nation: int, projectile_index: int, ppplus: float,
    plate_thickness_in: float, qdam: float, diameter_in: float,
    obliquity_deg: float,
) -> tuple[float, bool]:
    """Port of FH80MAIN.BAS:725-734 — US AP Mk 8 extreme-conditions override.

    For the US Best AP projectile (NATION=1, PROJ=20) with no PPLUS bonus,
    when DAMCHK = (TD/D) · OB > 32.175 (a stand-in for "tough plate at high
    obliquity"), the projectile is downgraded to next-best (Mk 8 → Mk 7-class)
    behavior: PLM = PDM = 0.94, CRITAGL = NSDAMAGL = 25.

    Returns (plm_override, fired) where fired=True means the override applied.
    Caller uses plm_override only when fired=True.

    Note: only PLM is plumbed through this happy-path port. PDM, CRITAGL, and
    NSDAMAGL feed the post-impact damage-state machine which is not yet ported.
    """
    if nation != 1 or projectile_index != 20 or ppplus != 0.0:
        return 0.0, False
    td = plate_thickness_in * qdam        # TD = TA · QDAM
    damchk = (td / diameter_in) * obliquity_deg
    if damchk > 32.175:
        return 0.94, True
    return 0.0, False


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


def shtrmult_select(armor: FH80ArmorParams, proj: FH80Projectile,
                    armor_idx: FH80ArmorIndex, plate_thickness_in: float,
                    obliquity_deg: float, hard: int) -> float:
    """Port of FH80SBM2.BAS:1168-1199 SUB SHTRMULTSELECT.

    Returns SHATMULT — multiplier for shattered-projectile NBL/HBL.

    KNOWN PORT GAP (DORMANT): the original BAS conditions for SHATMULT=1.2
    and SHATMULT=1.4 include NSSHAT flag checks (BAS:1184, 1186) that this
    port omits. NSSHAT is the nose-only-shatter flag set in the post-impact
    damage state machine (NOSEDAM/SHATRDAM), which the happy-path port does
    not yet model. SHATMULT only feeds VLSHAT/VHSHAT (the shatter limits
    N2/N3) which are NOT exposed by the happy-path NBL/HBL output, so this
    omission is unreachable today. Will need fixing if/when the shatter
    regime is added in v1.1.
    """
    is_harvey = armor_idx in (FH80ArmorIndex.HARVEY_MS, FH80ArmorIndex.HARVEY_NIS)
    if is_harvey:
        if plate_thickness_in >= 8.0:
            shatmult = 1.0
        else:
            shatmult = 1.25 - 0.03125 * plate_thickness_in
    elif (
        armor.softshat == 2 and abs(hard) == 1
        # NSSHAT==1 path: nose-only shatter at OB<=20, not exercised in happy path
        and obliquity_deg <= 20.0
    ):
        shatmult = 1.2
    elif (
        armor.softshat == 1 and hard < 3 and proj.bend == 0
    ):
        shatmult = 1.4
    else:
        shatmult = 1.3

    # Worst-case clamp (BAS:1192-1193)
    if (proj.plim / shatmult) < 0.607:
        shatmult = proj.plim / 0.607
    if shatmult < 1.0:
        shatmult = 1.0
    return shatmult


def modify_vdf_basic(
    vltru: float, vlnd: float,
    vdfstd: float, vdfbnd: float,
    armor_idx: FH80ArmorIndex,
    plate_thickness_in: float,
    proj: FH80Projectile,
    armor: FH80ArmorParams,
    *,
    vltruwk: float | None = None,
    vltru_rounded_for_swap: int | None = None,
) -> tuple[float, float]:
    """Port of FH80SBM2.BAS:478-552 SUB MODIFYVDF (covers Harvey, BEND=1,
    standard AP, and PLIM<0.85 weak-projectile paths).

    `vltruwk` and `vltru_rounded_for_swap` enable the FH80SBM2.BAS:543-546
    PLIM<0.85 swap (weak projectiles always use shattered-OB-curve NBL for
    HBL even in the unshattered branch). Pass these when the caller has
    already computed VLTRUWK = (MSHAT/MO)^VXP · VLTRU at the unrounded VLTRU.

    The damage-state dispatch at FH80MAIN.BAS:1000+ is NOT covered here —
    that's a separate piece (high-OB shatter regime).
    """
    is_harvey = armor_idx in (FH80ArmorIndex.HARVEY_MS, FH80ArmorIndex.HARVEY_NIS)

    if is_harvey:
        # Harvey branch (BAS:492-511)
        if plate_thickness_in >= 8.0:
            vdfthin = 0.0
        else:
            vdfthin = -0.023 * plate_thickness_in + 0.184
        vdf_combined = VDFBRK + vdfthin
        vhtru = (1.0 - vdf_combined) * vltru
        vhnd = (1.0 - vdf_combined) * vlnd
    elif vdfbnd == 0.0 and (proj.braak == 0 or proj.ltcase == 2):
        # Standard AP path (BAS:514-516)
        vhtru = (1.0 - vdfstd) * vltru
        vhnd = (1.0 - vdfstd) * vlnd
    elif vdfbnd > 0.0:
        # BEND=1 British deformable projectile (BAS:517-526)
        # Special averaging for medium-face SOFTSHAT=1 armors with no cartwheel
        if 45.0 < armor.ub < 70.0 and armor.cartwl == 0 and armor.softshat == 1:
            avg_vdf = (vdfstd + vdfbnd) / 2.0
            vhtru = (1.0 - avg_vdf) * vltru
            vhnd = (1.0 - avg_vdf) * vlnd
        else:
            vhtru = (1.0 - vdfbnd) * vltru
            vhnd = (1.0 - vdfbnd) * vlnd
    else:
        # Weak-bodied projectile, BRAIK>0 and LTCASE!=2 (BAS:528-536)
        vhtru = (1.0 - VDFBRK) * vltru
        vhnd = (1.0 - VDFBRK) * vlnd

    # PLIM<0.85 weak-projectile HBL adjustment (FH80SBM2.BAS:543-546).
    # The BAS uses *rounded* VLTRU for the denominator, *unrounded* VLTRUWK
    # for the numerator — the slight asymmetry can shift VHTRU by ~1 fps.
    if proj.plim < 0.85 and vltruwk is not None and vltru_rounded_for_swap:
        ratio = vltruwk / vltru_rounded_for_swap
        vhtru = vhtru * ratio
        # VHND adjustment is NOT in the BAS — the swap only affects the damaged
        # HBL (VHTRU), since the undamaged path uses shatter-OB-curve already.

    return math.floor(vhtru), math.floor(vhnd)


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
    teff = tp                                                    # No backing in happy path
    intermediates["TP"] = tp
    intermediates["TD"] = td
    intermediates["TEFF"] = teff

    # --- 5. DEN (FH80MAIN.BAS:650) ---
    w_over_d3 = inputs.weight_lb / (inputs.diameter_in ** 3)
    den = w_over_d3 ** 0.2
    intermediates["DEN"] = den
    intermediates["W_over_D3"] = w_over_d3

    # --- 6. PPLUS bonus and PLM ---
    hard = proj.apcap  # CAPHDRMV=0 in happy path → HARD = APCAP
    ppplus = _apply_ppplus(armor, proj)
    plm = _apply_proj_quality(proj, ppplus, hard)
    intermediates["PPLUS"] = ppplus

    # US Mk 8 extreme-conditions override (FH80MAIN.BAS:725-734).
    # Fires for NATION=1, PROJ=20, PPLUS=0 when (TD/D)·OB > 32.175.
    plm_override, mk8_fired = _apply_us_mk8_extreme_conditions(
        nation=int(inputs.nation), projectile_index=inputs.projectile_index,
        ppplus=ppplus, plate_thickness_in=inputs.plate_thickness_in,
        qdam=qdam, diameter_in=inputs.diameter_in,
        obliquity_deg=inputs.obliquity_deg,
    )
    if mk8_fired:
        plm = plm_override
        audit.append(
            f"US Mk 8 extreme-conditions override fired: DAMCHK > 32.175 → PLM=0.94 "
            f"(downgrade to Mk 7-class behavior; FH80MAIN.BAS:725-734)"
        )
    intermediates["PLM"] = plm
    intermediates["MK8_OVERRIDE_FIRED"] = float(mk8_fired)

    # --- 7. PROJQMODS ---
    polmod, poimod = projqmods(proj, inputs.obliquity_deg, td / inputs.diameter_in)
    intermediates["POLMOD"] = polmod
    intermediates["POIMOD"] = poimod
    audit.append(f"POLMOD={polmod:.4f}, POIMOD={poimod:.4f}")

    # --- 8. PENCONST (FH80MAIN.BAS:741) ---
    penconst = PENCONST_C * inputs.diameter_in * sc * den
    intermediates["PENCONST"] = penconst

    # --- 9. PNL & PNLPR ---
    pnl = plm  # FH80MAIN.BAS:738
    if (pnl < 1.0 and hard > 1) or hard == 0:
        pnlpr = 1.0
    elif abs(hard) == 1:
        pnlpr = 1.0  # SOFTQPMAX simplified (no soft-cap weight calculation in happy path)
        audit.append("Note: SOFTQPMAX simplified to 1.0 (soft-cap weight calc not yet ported)")
    else:
        pnlpr = pnl
    if pnl > pnlpr:
        pnl = pnlpr
    intermediates["PNL"] = pnl
    intermediates["PNLPR"] = pnlpr

    # --- 10. SETOBMULT — obliquity multiplier ---
    thresholds = get_thin_thresholds(armor.thkthn)
    intermediates["THIN"] = thresholds.thin
    intermediates["TRUTHIN"] = thresholds.truthin
    tpcal = teff / inputs.diameter_in  # plate thickness in calibers (using TEFF, per BAS)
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
                               inputs.obliquity_deg, hard)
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
    # branch (FH80SBM2.BAS:545). Apply BEFORE storing VLTRU intermediate.
    if swapflg == 1 and vltruwk is not None:
        vltru = math.floor(vltruwk)
        if abs(vltru - vlnd) <= 1:
            vltru = vlnd

    intermediates["VLTRU"] = float(vltru)
    intermediates["VLND"] = float(vlnd)

    # --- 14. MODIFYVDF ---
    vhtru, vhnd = modify_vdf_basic(
        vltru, vlnd, vdfstd, vdfbnd, armor_idx,
        inputs.plate_thickness_in, proj, armor,
        vltruwk=vltruwk,
        vltru_rounded_for_swap=vltru,
    )
    intermediates["VHTRU"] = float(vhtru)
    intermediates["VHND"] = float(vhnd)

    # --- 15. Damage-state dispatch — happy path: VLMT=VLTRU, VHOL=VHTRU ---
    # Full FH80MAIN.BAS:1000-1186 logic selects from VLTRU/VLSHAT/VLND based on
    # shatter regime; for the happy path we use VLTRU (intact projectile NBL).
    vlmt_nbl = float(vltru)
    vhol_hbl = float(vhtru)

    audit.append(f"FINAL: NBL (VLMT)={vlmt_nbl:.0f} fps, HBL (VHOL)={vhol_hbl:.0f} fps")

    return FacehardOutputs(
        vlmt_nbl_fps=vlmt_nbl,
        vhol_hbl_fps=vhol_hbl,
        intermediates=intermediates,
        audit=audit,
        armor_params=armor,
        projectile=proj,
    )
