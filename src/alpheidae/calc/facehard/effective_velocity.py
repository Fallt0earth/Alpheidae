"""Effective Ballistic Limit (MINEV) — FH80's page-2 "EBL" summary.

Port of the SETUPSECPG minimum-effective-velocity chain:

  - EFFVELINIT           (FH80SBM1.BAS:785-812)  — init + MAXDIFF
  - MINEVSHATCALC        (FH80SBM2.BAS:448-474)  — SHAT=1 MINEV1 selection
  - non-shatter branches (FH80MAIN.BAS:1931-2043) — MINEV2..MINEV5
  - APCRITICALV          (FH80MAIN.BAS:1670-1681)
  - NSCRITICALV          (FH80MAIN.BAS:1682-1698)
  - THRESHOLDCALC        (FH80SBM2.BAS:1285-1329) — threshold-velocity solve
  - SETMINEV             (FH80SBM1.BAS:1278-1287) — MINEV = max of the five
  - FOURKCHK             (FH80MAIN.BAS:1707-1717) — ">4000 ft/sec" clamp
  - DAMAGESETUP          (FH80SBM2.BAS:94-216)   — EBL display + curved-plate
                                                    rule (the SETMINEV
                                                    "alternative dispatch")
  - SCPGPRNT (EBL part)  (FH80SBM1.BAS:1256-1273) — rendered line + notes

MINEV is the minimum striking velocity at which the projectile remains
EFFECTIVE (nose/body/filler intact enough to function) — printed by FH80
as "'Effective' Ballistic Limit = ...". The curved-plate rule
(DAMAGESETUP NOTEFLAG 2/3/4 branches) is the previously-unported
"SETMINEV dispatch alternative for curved plates above 45°" documented as
a limitation in damage.py since v1.6.

The rendered `ebl_line` and `notes` reproduce the BAS PRINT output
byte-for-byte (including QuickBASIC STR$'s leading space for positive
numbers) so parity tests can assert them against captured FACEHD80.EXE
page-2 output verbatim.

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from alpheidae.calc.facehard.qb import f32, qb_div, qb_sqr

DEG_PER_RAD = f32(57.29578)

_NOTE5A = ("USUALLY MINOR PROJ DAMAGE IF PLATE HOLED BELOW NBL; "
           "BREAKAGE LIKELY IF NO HOLE")
_NOTE5B = ("USUALLY MINOR PROJ DAMAGE IF PLATE HIT BELOW NBL, "
           "WITH OR WITHOUT A HOLE")


@dataclass(frozen=True, slots=True)
class EffectiveBLResult:
    """MINEV family + the rendered page-2 EBL display."""

    minev: float          # final effective BL velocity (0 = never/flagged)
    minev1: float         # SHAT=1 selection (-1 = complete-shatter flag)
    minev2: float         # LIGHTCASE threshold
    minev3: float         # body/nose critical-velocity threshold (-1 = flag)
    minev4: float         # OB > OBRK rule (VLMT unless curved plate)
    minev5: float         # weak-body (BRAIK) rule
    noteflag: int         # 0-4 per MINEVSHATCALC / DAMAGESETUP
    ebl_line: str         # exact "'Effective' Ballistic Limit = ..." line(s)
    notes: list[str] = field(default_factory=list)  # printed NOTE1..NOTE5


def _fourkchk(vel: float) -> str:
    """Port of FOURKCHK (FH80MAIN.BAS:1707-1717).

    QuickBASIC STR$ prefixes positive numbers with a space, so the normal
    case renders as " 1234 ft/sec"; above 4000 the BAS substitutes the
    un-prefixed ">4000 ft/sec".
    """
    if vel > 4000:
        return ">4000 ft/sec"
    return f" {int(vel)} ft/sec"


def _threshold_velocity(
    thval: float, ob_deg: float, shat: int,
    vlexrev: float, vhexrev: float,
    ob45: float, sncsmax: float, maxdiff: float,
    vlmt: float, vhol: float,
) -> float:
    """Port of FH80SBM2.BAS:1285-1329 SUB THRESHOLDCALC.

    Finds the striking velocity THSPD at which the deflection (OB - EX)
    exactly equals the critical angle THVAL, by inverting the EX velocity
    formula (above VLEXREV) or the linear EX ramp (below it).

    TEMP0..TEMP4 and THSPD are SINGLE variables (THSPD is COMMON SHARED with
    no type suffix, FH80MAIN.BAS:81); the caller's ceiling acts on the
    stored SINGLE. A zero divisor cannot occur here with the program's own
    tables (NDAP >= 5, and the critical-angle branch is gated on
    CRTAPR > 0); `qb_div` gives what FACEHD80's arithmetic would if it did.
    """
    where = "FH80SBM2.BAS:1304-1322 (THRESHOLDCALC)"
    thspd = 0.0
    if thval <= ob_deg:
        exth = ob_deg - thval
        if shat == 1 or (exth > 15.0 and ob_deg > 15.0):
            temp0 = f32(thval / DEG_PER_RAD)
            temp1 = f32(temp0 / (1.0 + ob45))
            temp2 = f32(math.sin(temp1) * math.cos(temp1))
            temp3 = f32(qb_div(sncsmax, temp2, where))
            temp4 = f32(2.0 * temp3 - 1.0)
            # The two corrections below (FH80SBM2.BAS:1310, 1312) are never
            # applied. THRESHOLDCALC is reached only for SHAT = 0
            # (FH80MAIN.BAS:1930-1957) and this arm only with OB > 15 and
            # OB - THVAL > 15 (FH80SBM2.BAS:1298); then EXMIN = 15 and
            # OB45 = (OB - 60) / 45 above 60 degrees, so TEMP1 stays below
            # MAXDF <= 45 degrees and TEMP3 >= 1: TEMP4 is never negative,
            # and THSPD / VLEXREV = TEMP3 / SQR(2 TEMP3 - 1) >= 1 because
            # (TEMP3 - 1)^2 >= 0. (Checked on 21,757,635 evaluations of this
            # arithmetic; the smallest TEMP3 and the smallest ratio are 1.)
            if temp4 < 0.0:
                temp4 = 0.0
            thspd = f32(qb_div(vlexrev * temp3, qb_sqr(temp4), where))
            if thspd < vlexrev:
                thspd = vlexrev
        else:
            if ob_deg <= 15.0:
                thvusd = thval
            else:
                thvusd = 15.0 - exth
            thspd = f32(
                vlexrev - qb_div(thvusd, maxdiff, where) * (vlexrev - vhexrev))
        # Round to exactly VLMT / VHOL if within display rounding (BAS:1325-1326)
        if abs(thspd - vlmt) < 0.5:
            thspd = vlmt
        if abs(thspd - vhol) < 0.5:
            thspd = vhol
    return thspd


def _ceil_bas(x: float) -> int:
    """BAS idiom `M = INT(X): IF (M < X) THEN M = M + 1` — ceiling."""
    m = math.floor(x)
    if m < x:
        m += 1
    return int(m)


def compute_effective_bl(
    *,
    shat: int, nsshat: int, ltcase: int, braik: int,
    cmpnd: int, shatres: int, hard: int, bend: int, cardonald: int,
    ob_deg: float, obcrit: float, crtapr: float, ndap: float, nsbrk: int,
    vitru: float, vscrit: float,
    vlmt: float, vhol: float, vlnd: float,
    ob45: float, sncsmax: float,
    crvflag: int = 0,
) -> EffectiveBLResult:
    """Compute MINEV + the rendered EBL display (SETUPSECPG chain).

    All inputs are the working values at page-2 time: `nsshat` is the
    post-rescue value (the damage chain can set 3), `hard` is the working
    HARD (0 when decapped), `nsbrk`/`crtapr`/`ndap` come from the damage
    flags, `vitru`/`vscrit` from the BL intermediates.
    """
    # --- EFFVELINIT (FH80SBM1.BAS:785-812) ---
    note1 = note2 = note3 = note4 = note5 = ""
    effvel = pand = hblto = effprint1 = effprint2 = ""
    minev = 0.0
    noteflag = nsflg = nvrflag = 0
    minev1 = minev2 = minev3 = minev4 = minev5 = 0.0
    if shat == 1:
        maxdiff = 0.0
    elif ob_deg > 15.0:
        maxdiff = 15.0
    else:
        maxdiff = ob_deg

    obrk = 50.0 if cmpnd == 1 else 40.0  # FH80MAIN.BAS:1299

    if shat == 1:
        # --- MINEVSHATCALC (FH80SBM2.BAS:448-474) ---
        if nsshat == 0 or (nsshat > 0 and ltcase > 1):
            minev1 = -1.0   # complete-shatter flag
        elif nsshat == 1:
            minev1 = vlmt
            noteflag = 1
        elif nsshat == 2:
            minev1 = vhol
        elif nsshat == 3:
            minev1 = -1.0   # complete shatter + curved-plate rule flag
        elif nsshat == 4:
            minev1 = vlmt
            noteflag = 1
    else:
        # --- Non-shatter branches (FH80MAIN.BAS:1931-2043) ---
        def _nscriticalv() -> float:
            """NSCRITICALV (MAIN:1683-1700): min no-nose-damage velocity."""
            nsv = _threshold_velocity(
                ndap, ob_deg, shat, vlmt, vhol,
                ob45, sncsmax, maxdiff, vlmt, vhol,
            )
            return vhol if vhol >= nsv else nsv

        # LIGHTCASE (MAIN:1932-1947)
        if ltcase > 0:
            if ltcase == 2:
                nsvel = _nscriticalv()
                minev2 = float(_ceil_bas(nsvel))
            else:
                minev2 = vlmt

        ntstv = ""
        if vitru == -1.0 and crtapr > 0:
            # APCRITICALV + NSCRITICALV 4-way selection (MAIN:1948-1990)
            critvel = _threshold_velocity(
                crtapr, ob_deg, shat, vlmt, vhol,
                ob45, sncsmax, maxdiff, vlmt, vhol,
            )
            mtmpcr = _ceil_bas(critvel)
            mtmpns = _ceil_bas(_nscriticalv())
            ntstv = f" {mtmpns}"  # STR$ leading space
            if mtmpns >= vlmt:
                mtmp = mtmpcr
            elif mtmpcr <= mtmpns:
                mtmp = mtmpcr
            elif mtmpcr < vlmt:
                mtmp = mtmpns
            else:
                mtmp = mtmpcr
                note5 = ("NO NOSE OR BODY DAMAGE IF VEL IS BETWEEN" + ntstv
                         + " FT/SEC (NOSE MAX) & NBL (BODY MIN)")
            minev3 = float(mtmp)
            if note5 == "" and vlmt == vlnd and braik == 0 and minev3 < vlmt:
                minev3 = vhol
                note5 = _NOTE5A if shatres > 0 else _NOTE5B
        elif vitru > -1.0:
            minev3 = vitru
            if vitru == vlnd and braik == 0:
                minev3 = vhol
                note5 = _NOTE5A if shatres > 0 else _NOTE5B
        elif bend == 1 and ob_deg >= obcrit:
            if cardonald == 1:
                minev3 = vscrit
                note5 = "BRITISH DEFORMING CARDONALD PROJECTILE"
            else:
                minev3 = -1.0  # special flag for curved-plate rule
                note5 = "BRITISH DEFORMING NON-CARDONALD PROJECTILE"

        # OB > OBRK rule (MAIN:2018-2028) — the curved-plate alternative:
        # above the max effective obliquity the effective BL is raised to
        # NBL, UNLESS the plate is curved (special logic in DAMAGESETUP).
        if ob_deg > obrk:
            minev4 = vlmt if crvflag == 0 else 0.0

        # Weak-bodied proj (MAIN:2029-2042)
        if braik > 0:
            if cmpnd == 1 and shatres < 2:
                minev5 = vhol
            else:
                minev5 = vlmt

    # --- SETMINEV (FH80SBM1.BAS:1278-1287) ---
    if minev1 >= 0 and minev < minev1:
        minev = minev1
    if minev < minev2:
        minev = minev2
    if minev3 > 0 and minev < minev3:
        minev = minev3
    if minev < minev4:
        minev = minev4
    if minev < minev5:
        minev = minev5

    vel_str = _fourkchk(minev)  # MAIN:2049: VEL = MINEV: GOSUB FOURKCHK

    # --- DAMAGESETUP (FH80SBM2.BAS:94-216) ---
    goto_softshat = goto_crvplate = ended = False

    if nsbrk == 8:
        # Harvey armor vs Midvale pre-Unbreakable tough-steel proj
        effprint1 = " HOLING BL (TOUGH PROJ VS HARVEY ARMOR)"
        ended = True

    if not ended:
        if crvflag == 1 and (minev <= 0 or minev >= vhol):
            # Curved-plate rule applies (SBM2:108-118)
            if minev == 0 or minev1 == -1.0 or minev3 == -1.0:
                minev = 0.0
                noteflag = 2
            elif vhol < minev <= vlmt:
                noteflag = 3
            elif minev > vlmt:
                noteflag = 4

        if ltcase > 0:
            if shat == 1:
                effprint1 = " NEVER (NOSE SHATTER REACHES CAVITY)"
                goto_softshat = True
            elif minev2 > 0 and minev == minev2:
                nsflg = 1
                noteflag = 0

        if not goto_softshat:
            if noteflag >= 2:
                if noteflag == 4:
                    effvel = vel_str
                    if vhol <= 4000:
                        pand = " *AND*"
                if noteflag in (2, 4) and vhol <= 4000:
                    hblto = " BETWEEN HOLING BL & NAVY BL (SEE BELOW)"
                    goto_crvplate = True

            if not goto_crvplate:
                if noteflag == 3:
                    minev = vhol
                elif minev == 0 and minev1 != -1.0 and minev3 != -1.0:
                    effprint1 = " USUALLY EFFECTIVE (CAVITY IMMUNE TO NOSE DAMAGE)"
                    goto_softshat = True

            if not goto_crvplate and not goto_softshat:
                if minev == 0 and minev1 == -1.0:
                    effprint1 = " NEVER (COMPLETE SHATTER)"
                    ended = True
                elif minev3 == -1.0:
                    nvrflag = 1
                    effprint1 = (" RARELY EFFECTIVE.  "
                                 "EXCEEDS BREAKAGE ANGLE (DEGREES):")
                    ended = True
                else:
                    if hard == -1 and shatres < 2 and minev <= vlmt:
                        effprint1 = " NAVY BL"
                        nvrflag = 0
                        nsflg = 1
                    elif minev != vlmt and minev > vhol:
                        effvel = vel_str
                    elif minev == vlmt:
                        effprint1 = " NAVY BL"
                    else:
                        effprint1 = " HOLING BL"
                        if noteflag == 3:
                            effprint2 = " (DUE TO CURVED PLATE) (SEE BELOW)"
                            goto_crvplate = True
                    if not goto_crvplate:
                        if nvrflag == 0 and nsflg == 1:
                            effprint2 = " (NOSE DAMAGE REACHES CAVITY)"
                        goto_softshat = True

        if goto_crvplate:
            # CRVPLATERULE (SBM2:186-202)
            note1 = "SPECIAL CURVED-PLATE RULE FOR BODY DAMAGE:"
            note2 = (" Strong steel projectiles frequently remain effective "
                     "against curved plates at")
            note3 = (" over 45 degrees obliquity if Striking Velocity is "
                     "between Holing BL & Navy BL.")
            if shat == 1:
                note4 = " Complete shatter of this projectile will occur otherwise."
            elif bend == 1 and ob_deg >= obcrit and cardonald == 0:
                note4 = " Complete breakup of this projectile will occur otherwise."
            elif minev == vhol:
                note4 = " Other effects keep projectile effective above Navy BL."
        elif goto_softshat:
            # SOFTSHATRULE (SBM2:204-213)
            if noteflag == 1:
                if hard == 1:
                    note1 = "SPECIAL SOFT CAP & EXTRA-TOUGH PLATE NOSE-ONLY SHATTER RULE:"
                else:
                    note1 = "SPECIAL HOOD & NOT-EXTRA-TOUGH PLATE NOSE-ONLY SHATTER RULE:"
                note2 = ("Nose-only shatter if Complete Penetration @ "
                         "OB<=15deg, sometimes if 15<OB<20deg.")
                note3 = ("Complete shatter of this projectile against this "
                         "armor will occur otherwise.")

    # --- SCPGPRNT EBL rendering (FH80SBM1.BAS:1256-1267) ---
    line = "'Effective' Ballistic Limit ="
    if effvel != "":
        line += effvel
        if vhol <= 4000 and pand != "":
            line += pand + "\n" + " " * 29
    if hblto != "":
        line += hblto
    else:
        line += effprint1 + effprint2
        if nvrflag == 1:
            # BASIC `PRINT OBCRIT` — leading space (positive) + trailing space
            ob_int = int(obcrit)
            ob_txt = str(ob_int) if ob_int == obcrit else f"{obcrit:g}"
            line += f" {ob_txt} "

    notes: list[str] = []
    if note1 != "":
        notes.append(note1)
        notes.append(note2)
    if note3 != "":
        notes.append(note3)
    if note4 != "":
        notes.append(note4)
    # NOTE5 print gate (FH80SBM1.BAS:1272)
    if note5 != "" and (bend == 1 or (bend == 0 and minev >= vhol)):
        notes.append(note5)

    return EffectiveBLResult(
        minev=minev, minev1=minev1, minev2=minev2, minev3=minev3,
        minev4=minev4, minev5=minev5, noteflag=noteflag,
        ebl_line=line, notes=notes,
    )
