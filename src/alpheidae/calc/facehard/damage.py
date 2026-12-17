"""Post-impact damage state machine for FACEHARD.

Ports FACEHD80's "usual results" computation:
  - EX / PENFLG / OBDF   (FH80MAIN.BAS:976-988, 1194-1280; DEFLECCALC
                          FH80SBM1.BAS:762-783)
  - damage flags NSBRK / BRK / BDYDM / CRTGD (DAMAGECALC, FH80MAIN.BAS:
    1294-1411, with SHATRDAM, NOSEDAM, NOSEBROKE, DOCRTGOOD, BENDLOGIC)
  - plug weights          (PLUGCALC, FH80SBM1.BAS:1051-1088)
  - energy / momentum chain to the remaining velocities (FINALRESULTS,
    FH80MAIN.BAS:1441-1545)
  - PENTYP                (PENVRVPLGCALC, FH80SBM2.BAS:827-927)
  - the effective ballistic limit (SETUPSECPG — see effective_velocity.py)
  - RESULTSPRINT's final BRK / BDYDM rule (FH80MAIN.BAS:1569-1571)
  - the final page-2 row markers (DOCRTGOOD's moves, FH80SBM2.BAS:237-246)

All of it reads the SHAT / NSSHAT / CART / HF state, the dispatched limits
and the MODIFYVDF factors from the ballistic-limit pipeline's intermediates.

Numerics follow FACEHD80: SINGLE-precision stores (qb.f32), the literal
57.29578 for degrees per radian, and no error handler. In two corners the
BAS takes SQR of a negative energy; what the program then does (see qb.py)
is reproduced instead of clamping to zero: below the damage-state holing
limit it stops with "Illegal function call" (qb.BasicRuntimeError here), and
between the Navy limit and the damage-state Navy limit it prints "Projectile
Remaining Velocity NOT DEFINED".

With gratitude to Nathan Okun for sharing his work. This module ports the post-impact
mechanics of FACEHARD 8.0; the historian end-user gets ricochet/holing/
penetration outcomes, plug weights, residual velocities, and deflection
angles consistent with FH80's printed output.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from alpheidae.calc.facehard.armor_info import FH80ArmorParams
from alpheidae.calc.facehard.effective_velocity import compute_effective_bl
from alpheidae.calc.facehard.projectile_data import FH80Projectile
from alpheidae.calc.facehard.qb import BasicRuntimeError, f32, qb_div, qb_pow, qb_sqr

# Conversion: radians ↔ degrees — the BAS writes the SINGLE literal 57.29578
DEG_PER_RAD = f32(57.29578)

__all__ = [
    "PENTYP_LABELS",
    "PENTYP_LINES",
    "BasicRuntimeError",
    "DamageInputs",
    "DamageOutputs",
    "compute_facehard_damage",
]


# ---------------------------------------------------------------------------
# Output dataclasses
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class DamageOutputs:
    """All post-impact projectile / armor outcomes for one FACEHARD shot.

    Field semantics mirror FH80MAIN.BAS COMMON SHARED variables. Velocities
    in fps; weights in pounds; angles in degrees from-normal.

    A value of -1 for vr_fps / vdplug_fps / ex_deg / obdf_deg signals
    "not defined" per BAS convention (no pen, or below NBL where the
    quantity is undefined).
    """

    pentyp: int                 # 0..6 per FH80SBM2.BAS:793-818 SUB PENPRINT
    penflg: int                 # 0=no pen, 1=partial pen, 2=complete pen
    ex_deg: float               # EX — exit angle from the plate normal (degrees)
    obdf_deg: float             # OBDF = OB - EX — the deflection (degrees)
    ob45: float                 # Fraction of (OB - EXMIN) > 45° (0..1+)
    normplugwt_lb: float        # Normal plug weight (cylindrical/conical)
    deltaplugwt_lb: float       # Delta plug weight (additional from EX>0)
    totplugwt_lb: float         # Total ejected armor mass
    vnplug_fps: float           # Normal-plug velocity
    vdplug_fps: float           # Delta-plug / nose-piece velocity
    vr_fps: float               # Projectile remaining velocity (-1 if VS<NBL)
    pentyp_label: str           # Human-readable PENTYP description
    audit: list[str] = field(default_factory=list)
    intermediates: dict[str, float] = field(default_factory=dict)
    # Effective Ballistic Limit (page-2 MINEV chain, effective_velocity.py).
    # ebl_line reproduces FH80's "'Effective' Ballistic Limit = ..." print
    # byte-for-byte; ebl_notes the NOTE1..NOTE5 lines that follow it.
    ebl_line: str = ""
    ebl_notes: list[str] = field(default_factory=list)
    # Final page-2 row markers (after DOCRTGOOD's moves, FH80SBM2.BAS:237-246).
    limit_markers: dict[str, str] = field(default_factory=dict)


# What FACEHD80 prints for each penetration type: PEN1$, PEN2$ and (types 2,
# 3 and 5) PEN3$ of SUB PENPRINT, FH80SBM2.BAS:793-818, verbatim — one tuple
# entry per printed line. report.py prints these.
PENTYP_LINES: dict[int, tuple[str, ...]] = {
    0: (
        "NO HOLING OF PLATE: Only impact shock & plate distortion damage behind plate",
        " due to ductile plate &/or a plate backing layer (Projectile may be damaged)",
    ),
    1: (
        "NO HOLING OF PLATE: Impact shock & plate distortion & thrown splinters cause",
        " damage behind this brittle plate w/o any backing (Projectile may be damaged)",
    ),
    2: (
        "PLATE HOLED AND NORMAL PLUG PUNCHED OUT, BUT INTACT PROJECTILE REJECTED",
        " (No significant projectile damage suffered due to impact)",
        " Proj might imbed in plate near NBL. If so, filler may cause damage thru plate.",
    ),
    3: (
        "PLATE HOLED AND NORMAL PLUG PUNCHED OUT, BUT DAMAGED PROJECTILE REJECTED",
        " (If nose breaks up at OB<45 deg, part of nose (<= 33% body weight) penetrates)",
        " Proj might imbed in plate near NBL. If so, filler may cause damage thru plate.",
    ),
    4: (
        "PARTIAL PENETRATION: Broken-up lower body (= 50% body weight) penetrates, but",
        " projectile nose ricochets (Major damage behind plate if filler explodes/burns)",
    ),
    5: (
        "PARTIAL PENETRATION: Broken-up nose & upper body (= 50% body weight) penetrate,",
        " but projectile lower body rejected (Filler rarely has any effect behind plate)",
        " Proj might imbed in plate near NBL. If so, filler may cause damage thru plate.",
    ),
    6: (
        "COMPLETE PENETRATION ACHIEVED: If Exit Angle > 0, Delta Plug pieces ejected",
        " (If projectile is broken up, at least 80% of body weight exits plate back)",
    ),
}

# The same text as one string per type: FACEHD80's lines run together (its
# continuation lines begin with a space), nothing reworded.
PENTYP_LABELS: dict[int, str] = {
    pentyp: "".join(lines) for pentyp, lines in PENTYP_LINES.items()
}


# ---------------------------------------------------------------------------
# Helper: EXMIN and SNCSMAX (FH80MAIN.BAS:980-988)
# ---------------------------------------------------------------------------


def _exmin_and_sncsmax(
    ob_deg: float, vs_fps: float, vhshat: int, shat: int, hard: int,
) -> tuple[float, float]:
    """Compute EXMIN (minimum deflection angle) and SNCSMAX (max change-in-
    direction function used by the deflection formula).

    Port of FH80MAIN.BAS:980-988.
    """
    # EXMIN = 15° for OB > 15°, else = OB (BAS:980)
    exmin = 15.0 if ob_deg > 15.0 else float(ob_deg)
    # SHAT=1 with HARD≠2 and VS≥VHSHAT → no minimum deflection (BAS:984)
    if shat == 1 and hard != 2 and vs_fps >= vhshat:
        exmin = 0.0
    # MAXDFDEG = min(OB - EXMIN, 45) — formula is undefined past 45° (BAS:986)
    maxdfdeg = ob_deg - exmin
    if maxdfdeg > 45.0:
        maxdfdeg = 45.0
    maxdf_rad = f32(maxdfdeg / DEG_PER_RAD)                    # MAXDF (BAS:988)
    sncsmax = f32(math.sin(maxdf_rad) * math.cos(maxdf_rad))   # SNCSMAX
    return exmin, sncsmax


# ---------------------------------------------------------------------------
# DEFLECCALC (FH80SBM1.BAS:762-783)
# ---------------------------------------------------------------------------


def _deflection_calc(
    vratvel: float, vratmin: float, sncsmax: float,
    exmin_deg: float, ob_deg: float,
    shat: int, hard: int,
) -> tuple[float, float]:
    """Port of FH80SBM1.BAS:762-783 SUB DEFLECCALC.

    Computes TMPOBDF (the deflection OB - EX, degrees, already multiplied by
    (1 + OB45CALC) as at BAS:780) and OB45CALC (fraction of (OB-EXMIN) > 45°).
    Every name below is a SINGLE variable in the BAS and is stored as one.

    Returns (tmpobdf_deg, ob45calc).
    """
    where = "FH80SBM1.BAS:766-772 (DEFLECCALC)"
    vrat = f32(qb_div(vratvel, vratmin, where))
    # `VRAT ^ 2` (BAS:767): with a limit of 0 ft/sec VRAT is infinite and the
    # program stops here with "Overflow" (qb.py).
    vrat_sq = qb_pow(vrat, 2, where)
    tmpv = f32(vrat_sq - 1.0)
    tmpvel = f32(vrat_sq + vrat * qb_sqr(tmpv))
    tmpdf1 = f32(qb_div(sncsmax, tmpvel, where))
    tmpdf2 = f32(1.0 - 4.0 * qb_pow(tmpdf1, 2, where))

    # SHAT=1, HARD=2, OB≤15: no deflection at NBL (EXMIN=0, BAS:769-770)
    if ob_deg <= 15.0 and (shat == 1 and hard == 2):
        tmpobdf = 0.0
    else:
        # Tangent of OBDF via trig identity (BAS:772)
        tanobdf = f32(qb_div(1.0 - qb_sqr(tmpdf2), 2.0 * tmpdf1, where))
        tmpobdf = f32(math.atan(tanobdf) * DEG_PER_RAD)

    # OB45CALC — extra logic for (OB - EXMIN) > 45° (BAS:775-779)
    if (ob_deg - exmin_deg) > 45.0:
        ob45calc = f32(((ob_deg - exmin_deg) - 45.0) / 45.0)
    else:
        ob45calc = 0.0
    tmpobdf = f32(tmpobdf * (1.0 + ob45calc))
    return tmpobdf, ob45calc


# ---------------------------------------------------------------------------
# EX / PENFLG / OBDF (FH80MAIN.BAS:1190-1280)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _DeflectionState:
    penflg: int
    ex_deg: float
    obdf_deg: float
    ob45: float


def _compute_ex_and_penflg(
    vs_fps: float, vlmt: float, vhol: float, vhshat: float, vlshat: float,
    ob_deg: float, exmin_deg: float, sncsmax: float,
    shat: int, hard: int,
) -> _DeflectionState:
    """Port of FH80MAIN.BAS:1190-1280 — sets EX, OBDF, OB45, PENFLG.

    PENFLG semantics (BAS:971-972):
      - 0 = no large hole (VS < VHOL)
      - 1 = holing only (between HBL and NBL, or shatter-pen between
        VHSHAT and VLSHAT)
      - 2 = complete penetration (VS ≥ VLMT, default)

    EX = 0 at the HBL (the projectile leaves along the plate normal) and
    rises linearly to EXMIN as VS rises to the NBL (unshattered case). Above
    the NBL, EX → OB (no deflection) asymptotically via DEFLECCALC.
    """
    # VRATMIN — denominator in deflection ratio (BAS:1201-1202)
    vratmin = float(vlmt)
    if shat == 1 and hard != 2 and vs_fps >= vhshat:
        vratmin = float(vhol)

    # OB45 — fraction of (OB - EXMIN) > 45° (BAS:1207-1213, 1228-1234)
    if (ob_deg - exmin_deg) > 45.0:
        ob45 = f32(((ob_deg - exmin_deg) - 45.0) / 45.0)
    else:
        ob45 = 0.0

    # VS < VHOL: no penetration, EX undefined (BAS:1204-1216)
    if vs_fps < vhol:
        return _DeflectionState(penflg=0, ex_deg=-1.0, obdf_deg=-1.0, ob45=ob45)

    # Default PENFLG = 2 (complete pen, BAS:976)
    penflg = 2

    # Linear EX between HBL and NBL for unshattered (or HARD=2 SHAT=1
    # = JAP cap-head, BAS:1220-1240)
    if (shat == 0) or (shat == 1 and hard == 2):
        if vhol <= vs_fps < vlmt:
            penflg = 1
            ex_deg = f32(exmin_deg * (vs_fps - vhol) / (vlmt - vhol))   # BAS:1225
            obdf_deg = f32(ob_deg - ex_deg)
            return _DeflectionState(penflg=penflg, ex_deg=ex_deg,
                                    obdf_deg=obdf_deg, ob45=ob45)
    else:
        # SHAT=1 (non-JAP cap-head): between VHSHAT and VLSHAT → partial
        # shatter pen (BAS:1239)
        if vhshat <= vs_fps < vlshat:
            penflg = 1

    # Above NBL (or SHAT regime above HBL): use full deflection formula
    # (BAS:1243-1276)
    if shat == 1 or ob_deg > 15.0:
        if ob_deg <= f32(0.005):
            ex_deg = 0.0
        else:
            tmpobdf, ob45 = _deflection_calc(
                vs_fps, vratmin, sncsmax, exmin_deg, ob_deg, shat, hard,
            )                                   # OB45 = OB45CALC (BAS:1259)
            ex_deg = f32(ob_deg - tmpobdf)
    else:
        # No shatter, OB ≤ 15°: no deflection above NBL (BAS:1273-1276)
        ex_deg = ob_deg

    obdf_deg = f32(ob_deg - ex_deg)
    return _DeflectionState(penflg=penflg, ex_deg=ex_deg,
                            obdf_deg=obdf_deg, ob45=ob45)


# ---------------------------------------------------------------------------
# PLUGCALC (FH80SBM1.BAS:1051-1088)
# ---------------------------------------------------------------------------


def _compute_plug_weights(
    ta_in: float, d_in: float, ob_deg: float, ex_deg: float,
    vs_fps: float, vlmt: float, vlshat: float, vltru: float,
    tpcal: float, thin: float, truthin: float,
    shat: int, cart: int,
) -> tuple[float, float, float]:
    """Port of FH80SBM1.BAS:1051-1088 SUB PLUGCALC.

    Returns (normplugwt, deltaplugwt, totplugwt) in pounds.

    Plug-volume model: cylindrical core 1·D wide for first 67% of plate
    thickness, then 90° conical expansion to plate back. Iron density
    = 0.283 lb/in³; the 0.011 constant on BAS:1066 absorbs density and the
    cone-volume integration.
    """
    ta = f32(ta_in)
    d = f32(d_in)
    obrad = f32(ob_deg / DEG_PER_RAD)       # OBRAD
    exrad = f32(ex_deg / DEG_PER_RAD)       # EXRAD (BAS:1279)

    # PLUGMULT: hole-area multiplier (BAS:1055-1064)
    if shat == 1:
        plugmult = 1.5
    elif cart == 1:
        plugmult = 2.0
    elif cart == 2:
        plugmult = f32(1.0 / math.cos(obrad))
        if plugmult > 2.0:
            plugmult = 2.0
    else:
        plugmult = 1.0

    # RNDPLUGWT (BAS:1066): .011 · TA · (TA² + 4.5·D·TA + 20.25·D²) · PLUGMULT
    rndplugwt = f32(
        f32(0.011) * ta * (ta ** 2 + 4.5 * d * ta + 20.25 * d ** 2) * plugmult)

    # NORMPLUGWT: elongates at OB ≥ 45° (BAS:1068)
    normplugwt = rndplugwt
    if ob_deg >= 45.0:
        normplugwt = f32(normplugwt / math.cos(2.0 * (obrad - f32(0.7853981))))

    # DELTAPLUGWT: extra scoop from EX deflection (BAS:1069-1071)
    deltaplugwt = f32(rndplugwt * ((1.0 / math.cos(exrad)) - 1.0))
    # Only complete nose pen creates a delta plug (BAS:1071)
    if vs_fps < vlmt and ((shat == 1 and ob_deg >= 45.0) or shat == 0):
        deltaplugwt = 0.0

    # Base-slap: thin plate elongates hole if VS ≥ VLSHAT and VLTRU > VLSHAT
    # (BAS:1072-1084)
    if tpcal < thin and vs_fps >= vlshat and vltru > vlshat:
        npwtpr = f32(normplugwt / math.cos(obrad))
        if tpcal < thin and tpcal > truthin:
            npwtpr = f32((npwtpr + normplugwt) / 2.0)
        if npwtpr < 2.0 * normplugwt:
            normplugwt = f32(2.0 * normplugwt)
        else:
            normplugwt = npwtpr

    totplugwt = f32(normplugwt + deltaplugwt)
    return normplugwt, deltaplugwt, totplugwt


# ---------------------------------------------------------------------------
# Energy/momentum chain to VR (FH80MAIN.BAS:1471-1545)
# ---------------------------------------------------------------------------


def _compute_residual_velocity(
    vs_fps: float, ob_deg: float, ex_deg: float,
    wb_lb: float, vhdam: float, vldam: float, vlmt: float,
    normplugwt_lb: float, deltaplugwt_lb: float,
    vdfusedpr: float, shatvdfpr: float,
    shat: int, brk: int, nsbrk: int,
) -> tuple[float, float, float, float]:
    """Port of FH80MAIN.BAS:1471-1545 — energy/momentum to VR / VNPLUG / VRSHATNS.

    Models inelastic collision of projectile body + ejected normal plug,
    then deducts deflection energy (parallel-to-plate component) and
    NBL-to-HBL tearing energy. VRPR is defined only for VS ≥ NBL.

    Call only for VS >= VHOL (FINALRESULTS returns before this chain when the
    plate is not holed, BAS:1441-1454).

    Returns (vrpr, vnplug, vspr, vrshatns). VRPR = -1 if VS < NBL, and NaN
    where FACEHD80 has no number for it (BAS:1543 with a negative argument —
    printed as "NOT DEFINED"). Raises BasicRuntimeError where FACEHD80 stops
    with "Illegal function call" (VS below the damage-state holing limit).
    """
    wb = f32(wb_lb)
    obrad = f32(ob_deg / DEG_PER_RAD)
    exrad = f32(ex_deg / DEG_PER_RAD)

    # KETOTAL: total impact energy (BAS:1471). AP cap & windscreen don't pen,
    # so the body weight WB is used.
    ketotal = f32(0.5 * wb * vs_fps ** 2)
    # KEPUNCH: energy to punch out the normal plug at OB (BAS:1473)
    kepunch = f32(0.5 * wb * vhdam ** 2)
    ke1 = f32(ketotal - kepunch)
    # BAS:1478. KE1 < 0 when the damage-state holing limit VHDAM lies above
    # VS although the plate is holed (VHOL <= VS < VHDAM): V1 is then not a
    # number and FACEHD80 stops at `VSPR ^ 2` six lines on.
    v1 = f32(qb_sqr(ke1 / (0.5 * wb)))
    # VNPLUG: inelastic-collision result for proj + plug fused (BAS:1480)
    vnplug = f32(math.sqrt(wb / (wb + normplugwt_lb)) * v1 * math.cos(obrad))
    # VSPR: normal component of proj velocity at moment of plug ejection
    vspr = f32(vnplug / math.cos(obrad))
    # KEVSPR: proj energy prior to passing through plate (BAS:1484)
    vspr_sq = qb_pow(
        vspr, 2, "FH80MAIN.BAS:1478-1484 (VS is below the damage-state holing "
        "limit VHDAM)")
    kevspr = f32(0.5 * wb * vspr_sq)
    # KEOBMNSEX: energy lost to deflection (parallel-to-plate component)
    keobmnsex = f32(
        0.5 * wb * vspr_sq * (math.sin(obrad) ** 2 - math.sin(exrad) ** 2))
    ke2 = f32(kevspr - keobmnsex)
    v2 = f32(qb_sqr(ke2 / (0.5 * wb)))                       # BAS:1492

    # BFRACT (BAS:1495-1506) — fraction of body that penetrates
    if brk > 0:
        bfract = 0.5
    elif nsbrk > 0:
        bfract = f32(0.667)
    else:
        bfract = 1.0

    # VRSHATNS (BAS:1510): velocity of broken-up nose / lower-body pieces
    vrshatns = f32(v2 * math.sqrt(wb / (wb + (1.0 - bfract) * deltaplugwt_lb)))

    # VRPR — only defined for VS ≥ NBL (BAS:1512-1545)
    if vs_fps < vlmt:
        return -1.0, vnplug, vspr, vrshatns

    # NBL energy budget (BAS:1516-1543)
    vdfcalc = shatvdfpr if shat == 1 else vdfusedpr
    topvel = f32(qb_div(1.0, 1.0 - vdfcalc, "FH80MAIN.BAS:1520 (TOPVEL)") * vhdam)
    if vldam < topvel:
        topvel = vldam
    kenbl = f32(0.5 * wb * topvel ** 2)
    ke1nbl = f32(kenbl - kepunch)
    v1nbl = f32(qb_sqr(ke1nbl / (0.5 * wb)))                 # BAS:1526
    vnplugnbl = f32(math.sqrt(wb / (wb + normplugwt_lb)) * v1nbl * math.cos(obrad))
    vnblpr = f32(vnplugnbl / math.cos(obrad))
    vnblpr_sq = qb_pow(
        vnblpr, 2, "FH80MAIN.BAS:1526-1532 (the damage-state Navy limit lies "
        "below the damage-state holing limit)")
    kenblpr = f32(0.5 * wb * vnblpr_sq)
    kenome = f32(
        0.5 * wb * vnblpr_sq * (math.sin(obrad) ** 2 - math.sin(exrad) ** 2))
    ke2nbl = f32(kenblpr - kenome)
    v2nbl = f32(qb_sqr(ke2nbl / (0.5 * wb)))                 # BAS:1540

    # BAS:1543. The argument is negative when the energy needed at the
    # damage-state limit (TOPVEL) exceeds the energy at VS, i.e.
    # VLMT <= VS < TOPVEL. FACEHD80 then holds no number for VRPR and prints
    # "Projectile Remaining Velocity NOT DEFINED"; NaN is returned for that.
    vrpr = f32(qb_sqr(
        (wb / (wb + bfract * deltaplugwt_lb)) * (v2 ** 2 - v2nbl ** 2)))

    return vrpr, vnplug, vspr, vrshatns


# ---------------------------------------------------------------------------
# Damage-flag chain
# ---------------------------------------------------------------------------


def _compute_crtapr(
    proj: FH80Projectile, armor: FH80ArmorParams,
) -> float:
    """Port of FH80MAIN.BAS:744-762 — critical-deflection threshold CRTAPR.

    CRTAPR is used by DOCRTGOOD's combined CRITAGL/NSDAMAGL test. Negative
    CRITAGL values are British BEND-projectile sentinels that disable the
    test: with CRTAPR <= 0 DOCRTGOOD counts the test as FAILED
    (FH80SBM2.BAS:224, "'TEST FAILED").
    """
    if proj.critagl <= 0:
        crtapr = 0.0
    else:
        crtapr = float(proj.critagl)
    # Compound armor: +10° (BAS:752)
    if proj.critagl > 0 and armor.cmpnd == 1 and proj.shatres < 2:
        crtapr = float(proj.critagl) + 10.0
    # Thin-chill armor: +5° for strong steel projectiles (BAS:754-761)
    if proj.critagl > 0 and armor.thnchl == 1:
        if proj.braak == 2 or proj.shatres == 2:
            # No change for weakest steel / cast iron (both BAS arms are the
            # no-op CRTAPR = CRTAPR, FH80MAIN.BAS:754-758). Never taken with
            # FACEHD80's projectiles: it needs CRITAGL > 0 with BRAIK = 2 or
            # SHATRES = 2, and no parameter set has that.
            pass
        else:
            crtapr = float(proj.critagl) + 5.0
    return crtapr


def _nosedam(
    proj: FH80Projectile, armor: FH80ArmorParams,
    armor_idx: int, plate_thickness_in: float,
) -> float:
    """Port of FH80SBM2.BAS:606-636 SUB NOSEDAM.

    Modifies NDAP threshold (critical OB-EX for nose damage) based on armor
    weakness (compound +10°, thin-chill +5°, Harvey scaling) and toughness
    (SOFTSHAT=1 −10°, SOFTSHAT=2 −5°). Returns NDAP in degrees.
    """
    ndap = float(proj.nsdamagl)
    if armor.cmpnd == 1:
        ndap += 10.0
    elif armor_idx in (3, 4):  # HARVEY_MS / HARVEY_NIS
        if plate_thickness_in >= 8.0:
            ndap += 10.0
        else:
            if armor.thnchl == 1:
                # Linear ramp of bonus for thin-chill harvey under 8" (BAS:621)
                ndap += 5.0 + 5.0 * ((plate_thickness_in - 5.0) / 3.0)
    elif armor.thnchl == 1:
        ndap += 5.0
    if armor.softshat == 1:
        ndap -= 10.0
    elif armor.softshat == 2:
        ndap -= 5.0
    if ndap < 5.0 and proj.nsdamagl > 0:
        ndap = 5.0
    if ndap < 0.0:
        # FH80SBM2.BAS:632. Never taken: NDAP < 0 survives the floor at
        # FH80SBM2.BAS:631 only when NSDAMAGL <= 0, and every projectile has
        # NSDAMAGL from 5 to 30.
        ndap = 0.0
    return ndap


def _nosebroke(
    proj: FH80Projectile, armor: FH80ArmorParams,
    armor_idx: int, ob_deg: float, ex_deg: float, ndap: float,
    penflg: int, vlmt: float, vlnd: float, hard: int,
) -> int:
    """Port of FH80SBM2.BAS:554-604 SUB NOSEBROKE.

    Returns NSBRK code:
      0 = nose intact
      1 = weak-bodied → weak nose (BRAIK > 0)
      3 = NDAP exceeded ("nose broken" message)
      4 = HOOD on breakable body vs non-compound (KC-class)
      5 = HOOD/SOFT cap on extra-tough plate
      6 = hard-cap proj needs higher VS to hole → nose break suspected
      7 = OB > 45° fallback
      8 = HARVEY+BEND=2 Midvale tough → deformed (not broken)

    Note: BAS line 584 references undefined "ARMOR" variable (typo for ARMR);
    in QuickBASIC uninitialized vars default to 0 so the Harvey carve-out
    on that line is dead code. We replicate the BAS behavior literally,
    which means the (ARMR <> 3) (ARMR <> 4) Harvey carve-out is treated as
    always-true — i.e., the case 4 NSBRK fires for HARD=-1+SHATRES=1+CMPND=0
    regardless of armor.
    """
    nsbrk = 0
    if proj.braak > 0:
        if armor_idx in (3, 4) and proj.bend == 2:
            nsbrk = 8
        else:
            nsbrk = 1

    if nsbrk == 1:
        return nsbrk  # weak-body bypass — no further check (BAS:583)

    # Subsequent checks override case 8 only if the override matches
    # (BAS literal port: case 8 is set above, then this block runs except
    # if nsbrk==1)
    if hard == -1 and proj.shatres == 1 and armor.cmpnd == 0:
        # BAS:584 — undefined "ARMOR <> 3 ... ARMOR <> 4" reads as 0!=3 → True
        nsbrk = 4
    elif abs(hard) == 1 and armor.softshat == 1:
        nsbrk = 5
    elif abs(hard) == 1 and armor.softshat == 2 and proj.cardonald < 2:
        nsbrk = 5
    elif penflg == 0 and ob_deg >= ndap:
        nsbrk = 3
    elif penflg == 1 and (ob_deg - ex_deg) > ndap:
        nsbrk = 3
    elif hard > 1 and penflg == 0 and vlmt > vlnd and proj.cardonald == 0:
        nsbrk = 6
    elif ob_deg > 45.0:
        nsbrk = 7

    return nsbrk


def _bendlogic(
    proj: FH80Projectile, ob_deg: float, vs_fps: float,
    obcrit: float, vscrit: float,
    penflg: int, shat: int, brk_in: int,
) -> int:
    """Port of FH80SBM1.BAS:654-675 SUB BENDLOGIC.

    BEND=1 (British deformable proj) breakage rules. Returns updated BRK
    (overrides brk_in only when the BEND branches match).
    """
    if proj.bend != 1 or shat != 0:
        return brk_in
    if ob_deg >= obcrit:
        if proj.cardonald == 1:
            return 0 if vs_fps >= vscrit else 7
        return 8  # only Cardonald recovers from shatter-breakage above OBCRIT
    # Below OBCRIT
    if (proj.braak == 0 and penflg < 2) or penflg == 2:
        return 0  # Strong proj or complete pen → no breakage
    # Weak (BRAIK>0) proj body breaks if not complete pen (FH80SBM1.BAS:670).
    # Never taken with FACEHD80's projectiles: BRK = 9 needs BEND = 1 with
    # BRAIK > 0, and the six BEND = 1 projectiles (British 11, 12, 14-17) all
    # have BRAAK = 0 (BRAIK = BRAAK, FH80MAIN.BAS:450).
    return 9


def _shatrdam(
    crvrl: int, braik: int, penflg: int, nsshat: int,
) -> tuple[int, int, int]:
    """Port of FH80SBM2.BAS:1154-1166 SUB SHATRDAM.

    Sets NSBRK / BRK / BDYDM for shattered projectiles. Three branches
    based on whether shatter is nose-only (NSBRK=2 only, no body break),
    soft-shatter-then-break (PENFLG<2 with NSSHAT>0), or regular complete
    body shatter (most common).

    Returns (nsbrk, brk, bdydm).
    """
    # Nose-only shatter (BAS:1157-1158): curved-plate rule with strong proj,
    # OR complete pen with soft-cap NSSHAT (1/3/4), OR low-velocity NSSHAT=2
    if (
        (crvrl == 1 and braik == 0)
        or (penflg == 2 and nsshat > 0 and nsshat != 2)
        or nsshat == 2
    ):
        return 2, 0, 0
    # Below-NBL with NSSHAT > 0: nose shatter weakens proj → body breaks up
    if penflg < 2 and nsshat > 0:
        return 2, 2, 2
    # Regular complete-body shatter
    return 2, 1, 2


def _docrtgood(
    proj: FH80Projectile, ob_deg: float, ex_deg: float,
    nsbrk: int, penflg: int, shat: int, hard: int,
    crtapr: float,
    vhdam_in: float, vldam_in: float,
    vhnd: float, vlnd: float,
    vhshat: float, vhshatmax: float, vlshatmax: float,
) -> tuple[int, float, float, bool]:
    """Port of FH80SBM2.BAS:219-255 SUB DOCRTGOOD.

    Performs the combined CRITAGL/NSDAMAGL test. If passed:
      CRTGD = 1
      VHDAM = VHND (capped by VHSHATMAX)
      VLDAM = VLND (or VLSHATMAX if SHAT=1)
    If failed:
      CRTGD = 0 → caller sets BRK = 4 if PENFLG > 0

    Caller passes in the dispatch-selected VHDAM/VLDAM as `vhdam_in` /
    `vldam_in`. They pass through unchanged if the test fails.

    Returns (crtgd, vhdam, vldam).
    """
    vhdam = float(vhdam_in)
    vldam = float(vldam_in)

    if nsbrk > 0 or penflg == 2:
        # Test escape conditions (BAS:224)
        if (
            crtapr <= 0
            or (crtapr > 0 and (ob_deg - ex_deg) >= crtapr)
            or (shat == 1 and hard != 2)
        ):
            return 0, vhdam, vldam, False  # CRTGD = 0 (test failed)
        # Test passed
        crtgd = 1
        vhdam = float(vhnd)
        vldam = float(vlnd)
        # BAS SBM2:230-232 — unconditional clamp (the BL pipeline always
        # supplies a computed VHSHATMAX >= 1)
        if vhdam > vhshatmax:
            vhdam = float(vhshatmax)
        if shat == 1:
            vldam = float(vlshatmax)
        return crtgd, vhdam, vldam, True
    # PENFLG=0 + NSBRK=0 → test not done, default OK (BAS:248-249)
    return 1, vhdam, vldam, False


@dataclass(frozen=True, slots=True)
class _DamageFlags:
    nsbrk: int
    brk: int
    bdydm: int
    crvrl: int
    crtgd: int
    ndap: float
    crtapr: float
    vhdam: float
    vldam: float
    nsshat: int  # post-rescue NSSHAT (BAS:1392 can set 3)
    crt_passed: bool = False  # DOCRTGOOD test performed AND passed (markers move)


def _compute_damage_flags(
    proj: FH80Projectile, armor: FH80ArmorParams, armor_idx: int,
    plate_thickness_in: float, ob_deg: float, ex_deg: float, vs_fps: float,
    penflg: int, shat: int, hard: int,
    vlmt: float, vhol: float, vlnd: float, vhnd: float,
    vhshat: float, vhshatmax: float, vlshatmax: float,
    vhdam_initial: float, vldam_initial: float,
    obcrit: float, vscrit: float,
    crvflag: int = 0,
    vitru: float = -1.0,
    nsshat: int = 0,
) -> _DamageFlags:
    """Port of FH80MAIN.BAS:1294-1411 DAMAGECALC orchestration block.

    Returns DAMAGECALC's damage flags + the (potentially modified)
    VHDAM/VLDAM. (RESULTSPRINT's later BRK = 10 / BDYDM = 1 rule is applied
    by the caller, after the effective limit is known.)

    The `vitru` parameter is sourced from the BL pipeline VITRU intermediate
    (FH80MAIN.BAS:915-922): -1 sentinel when PNL=PNI AND CRITAGL≠0 (DOCRTGOOD
    owns body damage); otherwise the full effective-limit velocity used by the
    BAS:1377 "VITRU > VLMT break" check.
    """
    nsbrk = 0
    brk = 0
    bdydm = 0
    crvrl = 0
    crtgd = 0
    crt_passed = False
    ndap = 0.0
    crtapr = _compute_crtapr(proj, armor)
    # VHDAM/VLDAM enter at dispatch's selected row values (BAS:1000-1178 set
    # these alongside VLMT/VHOL). DOCRTGOOD may further override to VHND/VLND
    # if the CRITAGL+NSDAMAGL combined test passes.
    vhdam = float(vhdam_initial)
    vldam = float(vldam_initial)

    # OBRK (BAS:1299)
    obrk = 50.0 if armor.cmpnd == 1 else 40.0

    # CRVRL (BAS:1301)
    if penflg == 1 and crvflag == 1:
        crvrl = 1

    if shat == 1:
        # SHATRDAM (FH80SBM2.BAS:1154-1166). Uses BRAIK from projectile;
        # in our port BRAIK = BRAAK at runtime (FH80MAIN.BAS:450).
        nsbrk, brk, bdydm = _shatrdam(crvrl, proj.braak, penflg, nsshat)
    else:
        # NOSEDAM (BAS:1319) + nose-break logic
        ndap = _nosedam(proj, armor, armor_idx, plate_thickness_in)
        if penflg < 2:
            nsbrk = _nosebroke(
                proj, armor, armor_idx, ob_deg, ex_deg, ndap,
                penflg, vlmt, vlnd, hard,
            )
        else:
            # Complete pen: simpler nose-damage check (BAS:1335-1343)
            if (ob_deg - ex_deg) > ndap:
                nsbrk = 3
            elif armor_idx in (3, 4) and proj.bend == 2:
                nsbrk = 8

    # VITRU = -1 vs ≥ 0 split (BAS:1347-1362)
    if vitru == -1.0:
        # CRITAGL ≠ 0 + PNL=PNI: DOCRTGOOD + BENDLOGIC own body damage
        crtgd, vhdam, vldam, crt_passed = _docrtgood(
            proj, ob_deg, ex_deg, nsbrk, penflg, shat, hard, crtapr,
            vhdam, vldam, vhnd, vlnd, vhshat, vhshatmax, vlshatmax,
        )
        if penflg > 0 and crtgd == 0:
            brk = 4
        brk = _bendlogic(proj, ob_deg, vs_fps, obcrit, vscrit, penflg, shat, brk)
    else:
        # BAS:1360 — break proj on complete pen if VS < VITRU (regular logic)
        if vs_fps < vitru and brk == 0 and penflg == 2:
            brk = 3

    # Below-NBL break logic (BAS:1364-1381) — runs unless complete pen
    # already broke the proj
    if penflg < 2 and brk == 0:
        shtrsflg = 0
        if proj.shatres == 2 or (proj.shatres < 2 and penflg == 0):
            shtrsflg = 1
        if proj.braak > 0 and (
            armor.cmpnd == 0 or (armor.cmpnd == 1 and shtrsflg == 1)
        ):
            brk = 5
        elif ob_deg > obrk and (penflg == 0 or proj.shatres > 0):
            brk = 6
        elif vitru > vlmt:
            # BAS:1377 — VITRU > VLMT means effective limit has been exceeded
            # but penetration still failed; the proj breaks. Now reachable
            # since real VITRU can exceed dispatch-selected VLMT (e.g. when a
            # shatter lid lowers VLMT below the formula VITRU).
            brk = 3

    # BRK-rescue block (BAS:1386-1397) — runs for ALL SHAT values:
    # good projectiles do not break if they only hole a curved plate, or
    # under the soft-cap/hood nose-only-shatter rules, or under the
    # low-velocity nose-only-shatter rule.
    if nsshat == 2:
        brk = 0  # low-velocity nose-only shatter
    elif crvrl == 1 and proj.braak == 0:
        brk = 0  # only nose breaks if shatter with curved-plate rule
        nsshat = 3
    elif nsshat in (1, 4) and vs_fps >= vlmt:
        brk = 0  # hood or soft-cap nose-only-shatter rule

    # BRK > 0 → BDYDM cascade (BAS:1399-1409)
    if brk > 0:
        if proj.shatres == 2:
            if nsbrk == 0:
                nsbrk = 1
            bdydm = 2
        else:
            if bdydm == 0:
                bdydm = 1

    return _DamageFlags(
        nsbrk=nsbrk, brk=brk, bdydm=bdydm, crvrl=crvrl, crtgd=crtgd,
        ndap=ndap, crtapr=crtapr, vhdam=vhdam, vldam=vldam,
        nsshat=nsshat, crt_passed=crt_passed,
    )


# ---------------------------------------------------------------------------
# PENVRVPLGCALC (FH80SBM2.BAS:827-927) — final PENTYP determination
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _PentypResult:
    pentyp: int
    vr_fps: float
    vnplug_fps: float
    vdplug_fps: float
    totplugwt_lb: float
    deltaplugwt_lb: float


def _determine_pentyp(
    vs_fps: float, ob_deg: float,
    vlmt: float, vhol: float, vhshat: float, vlshat: float,
    vrpr: float, vrshatns: float, vnplug: float,
    normplugwt: float, deltaplugwt: float,
    shat: int, hard: int,
    brk: int, nsbrk: int, bdydm: int,
    hf: int = 0,
) -> _PentypResult:
    """Port of FH80SBM2.BAS:827-927 SUB PENVRVPLGCALC.

    Determines PENTYP (0..6) and final VR / VNPLUG / VDPLUG from the
    DAMAGECALC flags.

    HF flag (BAS:835): set when the projectile does not shatter above 70°,
    where an unshattered complete penetration is impossible.

    A VRPR that is not a number (BAS:1543 with a negative argument) comes out
    as -1 for both VR and VDPLUG — REMVELPRNT then prints "NOT DEFINED".
    """
    # Round velocities at the boundary per BAS:923 (ROUNDPLUG label)
    def _round(v: float) -> float:
        return float(math.floor(v)) if v >= 0 else -1.0

    # VS < NBL (or HF=1): no complete pen — holing-only or rejection paths.
    if hf == 1 or vs_fps < vlmt:
        if ob_deg < 45.0:
            # BAS:838-856 splits on unshattered-vs-shattered (SHAT=0, or
            # JAP cap-head below VHSHAT), but BOTH arms are identical:
            # BRK=0 → LTLPROJPEN, else PENTP=5. The split exists only for
            # the comments, so only BRK decides here.
            if brk == 0:
                # LTLPROJPEN: little-or-no proj penetrates (BAS:873-888)
                if nsbrk > 0:
                    pentyp = 3
                    vdplug = 0.0 if ob_deg < 45.0 else -1.0
                else:
                    pentyp = 2
                    vdplug = -1.0
                return _PentypResult(
                    pentyp=pentyp, vr_fps=-1.0,
                    vnplug_fps=_round(vnplug), vdplug_fps=_round(vdplug),
                    totplugwt_lb=normplugwt, deltaplugwt_lb=0.0,
                )
            # BRK > 0: PENTYP=5 (BAS:845-846, 854-855)
            return _PentypResult(
                pentyp=5, vr_fps=-1.0,
                vnplug_fps=_round(vnplug), vdplug_fps=_round(vrshatns),
                totplugwt_lb=normplugwt + deltaplugwt,
                deltaplugwt_lb=deltaplugwt,
            )
        # OB ≥ 45° (BAS:858-871)
        if brk > 0:
            return _PentypResult(
                pentyp=4, vr_fps=-1.0,
                vnplug_fps=_round(vnplug), vdplug_fps=_round(vrshatns),
                totplugwt_lb=normplugwt + deltaplugwt,
                deltaplugwt_lb=deltaplugwt,
            )
        # Only nose damage at high OB → little-pen path
        if nsbrk > 0:
            pentyp = 3
            vdplug = -1.0  # nothing penetrates at OB ≥ 45°
        else:
            pentyp = 2
            vdplug = -1.0
        return _PentypResult(
            pentyp=pentyp, vr_fps=-1.0,
            vnplug_fps=_round(vnplug), vdplug_fps=_round(vdplug),
            totplugwt_lb=normplugwt, deltaplugwt_lb=0.0,
        )

    # VS ≥ NBL: complete pen with delta plug (BAS:890-919)
    pentyp = 6
    if shat == 1:
        # Shattered: base pieces use VRPR; nose pieces use VRSHATNS
        vr = vrpr
        vdplug = vrshatns if vrshatns >= vr else vr
    else:
        if ob_deg < 45.0 or (ob_deg >= 45.0 and bdydm == 0):
            vr = vrpr
            vdplug = vr
        else:
            # OB ≥ 45° with body break: nose pieces and base pieces split
            vr = vrpr
            vdplug = vrshatns if vrshatns >= vr else vr
    return _PentypResult(
        pentyp=pentyp, vr_fps=_round(vr),
        vnplug_fps=_round(vnplug), vdplug_fps=_round(vdplug),
        totplugwt_lb=normplugwt + deltaplugwt,
        deltaplugwt_lb=deltaplugwt,
    )


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class DamageInputs:
    """Inputs to the damage state machine that aren't already in FacehardOutputs.

    Most state comes from the FacehardOutputs.intermediates dict; this is
    the additional impact-condition envelope.
    """

    vs_fps: float                    # Striking velocity
    ob_deg: float                    # Impact obliquity (from-normal, 0..MAXOB: 75, or 80 on thin plate)
    plate_thickness_in: float        # TA
    diameter_in: float               # D
    body_weight_lb: float            # WB
    armor: FH80ArmorParams           # provides cart, softshat etc.
    armor_idx: int                   # FH80 armor index 1..25 (Harvey checks need this)
    proj: FH80Projectile             # provides bend, braak, shatres etc.


def compute_facehard_damage(
    facehard_intermediates: dict[str, float],
    inputs: DamageInputs,
    markers: dict[str, str] | None = None,
) -> DamageOutputs:
    """Compute post-impact damage state from BL outputs + impact conditions.

    Consumes the `intermediates` dict produced by `compute_facehard_nbl_hbl`
    (which carries VLMT, VHOL, VLDAM, VHDAM, VLSHAT, VHSHAT, VLSHATMAX,
    VHSHATMAX, VDFSTD, VLTRU, TPCAL, THIN, TRUTHIN, MO, etc.) and the
    impact conditions in `inputs`.

    `markers` are the BLPLUSEX row markers (FacehardOutputs.markers); when
    given, `limit_markers` in the result holds them after DOCRTGOOD's moves.

    Raises BasicRuntimeError where FACEHD80 itself stops on the shot.
    """
    audit: list[str] = []
    intermediates: dict[str, float] = {}

    vs = f32(inputs.vs_fps)        # VS, OB are SINGLE variables
    ob = f32(inputs.ob_deg)

    vlmt = float(facehard_intermediates["VLMT"])
    vhol = float(facehard_intermediates["VHOL"])
    vldam_in = float(facehard_intermediates.get("VLDAM", vlmt))
    vhdam_in = float(facehard_intermediates.get("VHDAM", vhol))
    vlshat = float(facehard_intermediates.get("VLSHAT", 0.0))
    vhshat = float(facehard_intermediates.get("VHSHAT", 0.0))
    vlshatmax = float(facehard_intermediates.get("VLSHATMAX", 0.0))
    vhshatmax = float(facehard_intermediates.get("VHSHATMAX", 0.0))
    vltru = float(facehard_intermediates.get("VLTRU", vlmt))
    vlnd = float(facehard_intermediates.get("VLND", vlmt))
    vhnd = float(facehard_intermediates.get("VHND", vhol))
    vdfstd = float(facehard_intermediates.get("VDFSTD", 0.09))
    tpcal = float(facehard_intermediates.get("TPCAL", inputs.plate_thickness_in
                                              / inputs.diameter_in))
    thin = float(facehard_intermediates.get("THIN", 0.55))
    truthin = float(facehard_intermediates.get("TRUTHIN", 0.35))

    # SHAT/NSSHAT detected upstream by detect_shat_state and stored in
    # intermediates.
    shat = int(facehard_intermediates.get("SHAT", 0))
    nsshat = int(facehard_intermediates.get("NSSHAT", 0))
    # Working HARD from the BL pipeline (0 when fully decapped, WT=WB) —
    # falls back to APCAP only for legacy intermediates dicts.
    hard = int(facehard_intermediates.get("HARD", inputs.proj.apcap))

    # CART: WORKING cartwheel flag (zeroed when SHAT=1 at FH80MAIN.BAS:571).
    # Drives PLUGCALC's PLUGMULT and the FINALRESULTS PENTP=1 check.
    cart = int(facehard_intermediates.get("CART", inputs.armor.cartwl))
    # BKEFF: metal-backing effectiveness (FH80MAIN.BAS:261); backing stops
    # back-spall splinters in the FINALRESULTS PENTP=1 check (BAS:1449).
    bkeff = float(facehard_intermediates.get("BKEFF", 0.0))

    # OBCRIT (BEND=1) — FH80MAIN.BAS:763-775, for BENDLOGIC. The test at
    # BAS:766 reads the working CART (zeroed by shatter), not CARTWL.
    if inputs.proj.bend == 1:
        obcrit = abs(inputs.proj.critagl)
        if (inputs.armor.softshat == 0 or cart > 0) \
                and inputs.armor.thnchl == 0:
            obcrit += 12.0 if inputs.armor.cmpnd == 1 else 6.0
    else:
        obcrit = -1.0
    # VSCRIT (BAS:925) — sourced from BL intermediates. Affects dispatch only
    # for BR proj 17 (Cardonald 15"); for non-Cardonald projectiles VSCRIT
    # has no effect on the damage chain because BENDLOGIC's vscheck path is
    # gated on proj.cardonald==1 elsewhere.
    vscrit = float(facehard_intermediates.get("VSCRIT", 0.0))

    # 1. EXMIN / SNCSMAX setup
    exmin, sncsmax = _exmin_and_sncsmax(ob, vs, int(vhshat), shat, hard)
    intermediates["EXMIN"] = exmin
    intermediates["SNCSMAX"] = sncsmax

    # 2. EX / PENFLG / OBDF
    ex_state = _compute_ex_and_penflg(
        vs, vlmt, vhol, vhshat, vlshat, ob, exmin, sncsmax, shat, hard,
    )
    intermediates["PENFLG"] = float(ex_state.penflg)
    intermediates["EX"] = ex_state.ex_deg
    intermediates["OBDF"] = ex_state.obdf_deg
    intermediates["OB45"] = ex_state.ob45
    audit.append(
        f"EX/PENFLG: PENFLG={ex_state.penflg}, EX={ex_state.ex_deg:.2f}°, "
        f"OBDF={ex_state.obdf_deg:.2f}°"
    )

    # 3. Damage-flag chain (NSBRK / BRK / BDYDM / CRTGD + modified VHDAM/VLDAM)
    # VITRU comes from the BL pipeline (FH80MAIN.BAS:915-922):
    # -1 sentinel when PNL=PNI AND CRITAGL≠0 (DOCRTGOOD owns body damage),
    # else the full effective-limit velocity.
    vitru_sentinel = float(facehard_intermediates.get("VITRU", vlmt))
    flags = _compute_damage_flags(
        inputs.proj, inputs.armor,
        armor_idx=inputs.armor_idx,
        plate_thickness_in=inputs.plate_thickness_in,
        ob_deg=ob, ex_deg=ex_state.ex_deg, vs_fps=vs,
        penflg=ex_state.penflg, shat=shat, hard=hard,
        vlmt=vlmt, vhol=vhol, vlnd=vlnd, vhnd=vhnd,
        vhshat=vhshat, vhshatmax=vhshatmax, vlshatmax=vlshatmax,
        vhdam_initial=vhdam_in, vldam_initial=vldam_in,
        obcrit=obcrit, vscrit=vscrit,
        crvflag=int(facehard_intermediates.get("CRVFLAG", 0)),
        vitru=vitru_sentinel,
        nsshat=nsshat,
    )
    intermediates["NDAP"] = flags.ndap
    intermediates["CRTAPR"] = flags.crtapr
    intermediates["NSBRK"] = float(flags.nsbrk)
    intermediates["BRK"] = float(flags.brk)
    intermediates["BDYDM"] = float(flags.bdydm)
    intermediates["CRTGD"] = float(flags.crtgd)
    intermediates["NSSHAT_FINAL"] = float(flags.nsshat)
    intermediates["VHDAM_DAMAGE"] = flags.vhdam
    intermediates["VLDAM_DAMAGE"] = flags.vldam
    intermediates["OBCRIT"] = obcrit
    audit.append(
        f"Damage flags: NSBRK={flags.nsbrk}, BRK={flags.brk}, "
        f"BDYDM={flags.bdydm}, CRTGD={flags.crtgd} "
        f"(NDAP={flags.ndap:.1f}°, CRTAPR={flags.crtapr:.1f}°)"
    )

    vdfusedpr = float(facehard_intermediates.get("VDFUSEDPR", vdfstd))
    shatvdfpr = float(facehard_intermediates.get("SHATVDFPR", vdfstd))

    if vs < vhol:
        # FINALRESULTS, no holing (FH80MAIN.BAS:1441-1454): PENTP = 0, or 1
        # when a brittle plate (working CART > 0) with no metal backing
        # (BKEFF <= 0) throws splinters; every plug weight and velocity is
        # reset and the energy chain below is never reached.
        pentyp_no_pen = 1 if (bkeff <= 0.0 and cart > 0) else 0
        res = _PentypResult(
            pentyp=pentyp_no_pen, vr_fps=-1.0,
            vnplug_fps=-1.0, vdplug_fps=-1.0,
            totplugwt_lb=0.0, deltaplugwt_lb=0.0,
        )
        audit.append(f"VS<VHOL → no holing; PENTYP={pentyp_no_pen}")
        # NORMPLUGWT = 0 (FH80MAIN.BAS:1452) — see NORMPLUGWT_PRINT below.
        intermediates["NORMPLUGWT_PRINT"] = 0.0
    else:
        # 4. Plug weights (PLUGCALC) — from the dispatched VLMT, not the
        # damage-state VLDAM: the plug depends on the actual ballistic limits.
        normplugwt, deltaplugwt, totplugwt = _compute_plug_weights(
            inputs.plate_thickness_in, inputs.diameter_in, ob,
            ex_state.ex_deg, vs, vlmt, vlshat, vltru,
            tpcal, thin, truthin, shat, cart,
        )
        intermediates["PLUGCALC_NORMPLUGWT"] = normplugwt
        intermediates["PLUGCALC_DELTAPLUGWT"] = deltaplugwt
        intermediates["PLUGCALC_TOTPLUGWT"] = totplugwt
        # The SINGLE variable NORMPLUGWT exactly as RESULTSPRINT reads it
        # (FH80MAIN.BAS:1629-1640): PLUGCALC's value — PENVRVPLGCALC changes
        # only TOTPLUGWT and DELTAPLUGWT (FH80SBM2.BAS:876). report.py prints
        # from this rather than from the difference TOTPLUGWT - DELTAPLUGWT.
        intermediates["NORMPLUGWT_PRINT"] = normplugwt

        # 5. Residual velocity (energy/momentum chain) with the damage-state
        # VHDAM / VLDAM (DOCRTGOOD may have moved them) and the MODIFYVDF
        # factors VDFUSEDPR / SHATVDFPR. BFRACT reads DAMAGECALC's BRK / NSBRK.
        vrpr, vnplug, _vspr, vrshatns = _compute_residual_velocity(
            vs, ob, ex_state.ex_deg, inputs.body_weight_lb,
            flags.vhdam, flags.vldam, vlmt, normplugwt, deltaplugwt,
            vdfusedpr, shatvdfpr,
            shat=shat, brk=flags.brk, nsbrk=flags.nsbrk,
        )
        intermediates["VRPR"] = vrpr
        intermediates["VNPLUG_RAW"] = vnplug
        intermediates["VRSHATNS"] = vrshatns
        if vrpr != vrpr:
            audit.append(
                "Remaining velocity NOT DEFINED: VS is at or above the Navy "
                f"limit used for penetration ({vlmt:.0f}) but below the "
                f"damage-state limit used for the energy budget "
                f"(min(VHDAM/(1-VDF), VLDAM), VHDAM={flags.vhdam:.0f}, "
                f"VLDAM={flags.vldam:.0f}) — FH80MAIN.BAS:1543 has no real root"
            )

        # 6. PENTYP determination (PENVRVPLGCALC)
        res = _determine_pentyp(
            vs, ob, vlmt, vhol, vhshat, vlshat,
            vrpr, vrshatns, vnplug, normplugwt, deltaplugwt,
            shat=shat, hard=hard,
            brk=flags.brk, nsbrk=flags.nsbrk, bdydm=flags.bdydm,
            hf=int(facehard_intermediates.get("HF", 0)),
        )

    # The plug weights FACEHD80 prints (after PENVRVPLGCALC / FINALRESULTS).
    intermediates["NORMPLUGWT"] = res.totplugwt_lb - res.deltaplugwt_lb
    intermediates["DELTAPLUGWT"] = res.deltaplugwt_lb
    intermediates["TOTPLUGWT"] = res.totplugwt_lb
    audit.append(
        f"Plugs: NORMPLUGWT={res.totplugwt_lb - res.deltaplugwt_lb:.2f} lb, "
        f"DELTAPLUGWT={res.deltaplugwt_lb:.2f} lb"
    )

    audit.append(
        f"PENTYP={res.pentyp} ({PENTYP_LABELS.get(res.pentyp, '?')})"
    )

    # 7. Effective Ballistic Limit — the SETUPSECPG MINEV chain
    # (FH80MAIN.BAS:1904-2056 + DAMAGESETUP). Uses the post-rescue NSSHAT
    # and the damage-flag CRTAPR/NDAP/NSBRK values, exactly as FH80's
    # page-2 print does.
    ebl = compute_effective_bl(
        shat=shat, nsshat=flags.nsshat, ltcase=inputs.proj.ltcase,
        braik=inputs.proj.braak, cmpnd=inputs.armor.cmpnd,
        shatres=inputs.proj.shatres, hard=hard, bend=inputs.proj.bend,
        cardonald=inputs.proj.cardonald,
        ob_deg=ob, obcrit=obcrit, crtapr=flags.crtapr, ndap=flags.ndap,
        nsbrk=flags.nsbrk,
        vitru=vitru_sentinel, vscrit=vscrit,
        vlmt=vlmt, vhol=vhol, vlnd=vlnd,
        ob45=ex_state.ob45, sncsmax=sncsmax,
        crvflag=int(facehard_intermediates.get("CRVFLAG", 0)),
    )
    intermediates["MINEV"] = ebl.minev
    intermediates["MINEV1"] = ebl.minev1
    intermediates["MINEV2"] = ebl.minev2
    intermediates["MINEV3"] = ebl.minev3
    intermediates["MINEV4"] = ebl.minev4
    intermediates["MINEV5"] = ebl.minev5
    intermediates["EBL_NOTEFLAG"] = float(ebl.noteflag)
    audit.append(ebl.ebl_line)
    audit.extend(ebl.notes)

    # 8. RESULTSPRINT (FH80MAIN.BAS:1569-1571), right after GOSUB SETUPSECPG:
    #   IF ((PENFLG = 0) AND ((MINEV > VHOL) OR (NOTEFLAG = 3) OR (BRAIK > 0))) THEN
    #     BRK = 10: BDYDM = 1
    # FACEHD80 prints its damage description from these final values. The
    # DAMAGECALC values stay available: BFRACT above used them, as in the BAS.
    intermediates["BRK_DAMAGECALC"] = float(flags.brk)
    intermediates["BDYDM_DAMAGECALC"] = float(flags.bdydm)
    if ex_state.penflg == 0 and (
        ebl.minev > vhol or ebl.noteflag == 3 or inputs.proj.braak > 0
    ):
        intermediates["BRK"] = 10.0
        intermediates["BDYDM"] = 1.0
        audit.append(
            "No hole (PENFLG=0) → BRK=10, BDYDM=1 (FH80MAIN.BAS:1569-1571)")

    return DamageOutputs(
        pentyp=res.pentyp,
        penflg=ex_state.penflg,
        ex_deg=ex_state.ex_deg,
        obdf_deg=ex_state.obdf_deg,
        ob45=ex_state.ob45,
        normplugwt_lb=res.totplugwt_lb - res.deltaplugwt_lb,
        deltaplugwt_lb=res.deltaplugwt_lb,
        totplugwt_lb=res.totplugwt_lb,
        vnplug_fps=res.vnplug_fps,
        vdplug_fps=res.vdplug_fps,
        vr_fps=res.vr_fps,
        pentyp_label=PENTYP_LABELS.get(res.pentyp, "Unknown PENTYP"),
        audit=audit,
        intermediates=intermediates,
        ebl_line=ebl.ebl_line,
        ebl_notes=list(ebl.notes),
        limit_markers=_final_markers(markers, flags.crt_passed),
    )


def _final_markers(markers: dict[str, str] | None, crt_passed: bool) -> dict[str, str]:
    """Apply DOCRTGOOD's marker moves (FH80SBM2.BAS:237-246) to the BLPLUSEX
    markers. Only the strings move here — VHDAM/VLDAM were already set."""
    if not markers:
        return {}
    m = dict(markers)
    if crt_passed:
        if m["H1"] == "-!#-":
            m["H4"] = "-#-"
            m["H1"] = "-!-"
        elif m["H2"] == "-!#-":
            m["H3"] = "-#-"
            m["H2"] = "-!-"
        if m["N1"] == "-!#-":
            m["N4"] = "-#-"
            m["N1"] = "-!-"
        elif m["N2"] == "-!#-":
            m["N3"] = "-#-"
            m["N2"] = "-!-"
    return m
