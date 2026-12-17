"""FACEHD80's results screens, line for line.

FACEHARD 8.0 answers a shot with two screens: "USUAL RESULTS" — what
happened to plate and projectile — and, if the user says Y to its question,
"CALCULATED HOLING, NAVY, AND EFFECTIVE BALLISTIC LIMITS". This module ports
the QuickBASIC code that prints them, statement by statement:

    results_page    FH80MAIN.BAS:576 (header) and RESULTSPRINT's first
                    display, FH80MAIN.BAS:1573-1649, with
                      PENPRINT        FH80SBM2.BAS:772-825
                      NSBDYDAMPRNT    FH80SBM2.BAS:638-751
                      IMPACTPRNT      FH80SBM2.BAS:409-446
                      PROJMOTIONPRNT  FH80SBM1.BAS:1090-1114
                      SPLNTRPRNT      FH80SBM2.BAS:1201-1220
                      REMVELPRNT      FH80SBM2.BAS:972-1152
    limits_prompt   FH80MAIN.BAS:1653-1655
    limits_page     SCPGPRNT, FH80SBM1.BAS:1242-1276, with the strings of
                    LMTSTRINGS (FH80SBM1.BAS:950-975) and FOURKCHK
                    (FH80MAIN.BAS:1707-1717, 1909-1917)
    report_lines    the three together, as one FACEHD80 session shows them

The functions return the lines FACEHD80 prints, exactly: Nathan Okun's
wording, spelling and spacing (including "Nose Pieces & Upper Body= 643
ft/sec", where the BAS string lacks its trailing space), QuickBASIC's number
format with its leading and trailing space ("Plate Type = 2 "), and the
places where a PRINT item no longer fits on the 80-column line and starts a
new one.

Nothing is computed here except what the print code itself computes: the
two-decimal and one-decimal rounding of the printed values and REMVELPRNT's
VTOTAL. Everything else is read from the port's outputs — the ballistic-
limit pipeline (`FacehardOutputs`) and the damage chain (`DamageOutputs`,
which must have been given `markers=limits.markers`). The effective-limit
line and its notes are the ones effective_velocity.py renders.

Scope. One fresh run of the program, as the port models it. In a FACEHD80
session that answers "ANOTHER RUN? Y", a few print variables keep their
values from the previous shot (DAMAGESETUP's NSFLG, and the variables reset
at FH80MAIN.BAS:596-616); that carry-over is not reproduced.

Reference. The line-width behaviour (qb.PrintStream) is FACEHD80.EXE's with
its output redirected to a file under DOSBox-Staging — the way the reference
screens were captured (every result screen in tests/fixtures/facehard/bulk,
and 60 more in tests/fixtures/facehard/report_text_extra.jsonl.gz for the
rare branches)
and against which tests/test_facehard_report_text.py compares these
functions character for character. How the same items wrap on the program's
interactive 80 x 43 text screen has not been established.

Unreachable text. Five branches of REMVELPRNT can never be taken in FACEHD80
and are ported for the sake of the source mapping only. The two `PENTP = 2`
sentences (FH80SBM2.BAS:990-992, 1041-1043) and the `PENTP = 3` sentence at
45 degrees or more (:1044-1047, "Entire Projectile ricochets off of plate.")
sit behind REMVELPRNT's `VDPLUG < 0` test, and PENVRVPLGCALC gives exactly
those cases VDPLUG = -1 (:879-886). The two `VDPLUG <> VR` branches of an
unshattered complete penetration below 45 degrees (:1016-1023, 1028-1030)
cannot arise because PENVRVPLGCALC sets VDPLUG = VR there (:910-911).

With gratitude to Nathan Okun for sharing his work; the text printed here is
his.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from alpheidae.calc.facehard.damage import PENTYP_LINES
from alpheidae.calc.facehard.qb import PrintStream, f32, qb_num, qb_str

if TYPE_CHECKING:
    from alpheidae.calc.facehard.damage import DamageOutputs
    from alpheidae.calc.facehard.nbl_pipeline import FacehardOutputs

__all__ = [
    "limits_page", "limits_prompt", "report_lines", "results_page",
]

_POINT05 = f32(0.05)        # the SINGLE literal `.05`


@dataclass(frozen=True, slots=True)
class _Vars:
    """The BAS variables the print code reads, under their BAS names."""

    ARMR: int
    NATION: int
    PROJ: int
    TA: float
    TEFF: float
    D: float
    VS: float
    OB: float
    WTSAVE: float
    WT: float
    WB: float
    WD: float
    CMT: float
    MTLBACK: float
    NBK: int
    BTP: int
    BKEFF: float
    CART: int
    SHAT: int
    HARD: int
    SHATPRT: int
    CAPHD: int
    APCAP: int
    LTCASE: int
    SHATRES: int
    CMPND: int
    PENTP: int
    PENFLG: int
    NSBRK: int
    BRK: int
    BDYDM: int
    EX: float
    OBDF: float
    NORMPLUGWT: float
    DELTAPLUGWT: float
    VNPLUG: float
    VDPLUG: float
    VR: float
    VHSHAT: float


def _vars(limits: FacehardOutputs, damage: DamageOutputs) -> _Vars:
    """Collect the printed variables from the port's outputs.

    NSBRK / BRK / BDYDM are the final values, after RESULTSPRINT's rule at
    FH80MAIN.BAS:1569-1571; WT is the weight at impact; NORMPLUGWT is the
    variable as it stands after FINALRESULTS.
    """
    im = limits.intermediates
    dm = damage.intermediates
    if "WB" not in im:
        raise ValueError(
            "FACEHD80 prints the projectile's body weight (WB) and chooses its "
            "nose-covering sentence from it (FH80SBM2.BAS:421-442); no body "
            "weight was given for this shot"
        )
    return _Vars(
        ARMR=int(im["ARMR"]), NATION=int(im["NATION"]), PROJ=int(im["PROJ"]),
        TA=im["TA"], TEFF=im["TEFF"], D=im["D"], VS=im["VS"], OB=im["OB"],
        WTSAVE=im["WTSAVE"], WT=im["WT_IMPACT"], WB=im["WB"],
        WD=im["WD"], CMT=im["CMT"], MTLBACK=im["MTLBACK"],
        NBK=int(im["NBK"]), BTP=int(im["BTP"]),
        BKEFF=im["BKEFF"], CART=int(im["CART"]),
        SHAT=int(im["SHAT"]), HARD=int(im["HARD"]), SHATPRT=int(im["SHATPRT"]),
        CAPHD=int(im["CAPHD"]), APCAP=limits.projectile.apcap,
        LTCASE=limits.projectile.ltcase, SHATRES=limits.projectile.shatres,
        CMPND=limits.armor_params.cmpnd,
        PENTP=damage.pentyp, PENFLG=damage.penflg,
        NSBRK=int(dm["NSBRK"]), BRK=int(dm["BRK"]), BDYDM=int(dm["BDYDM"]),
        EX=damage.ex_deg, OBDF=damage.obdf_deg,
        NORMPLUGWT=dm["NORMPLUGWT_PRINT"], DELTAPLUGWT=damage.deltaplugwt_lb,
        VNPLUG=damage.vnplug_fps, VDPLUG=damage.vdplug_fps, VR=damage.vr_fps,
        VHSHAT=im["VHSHAT"],
    )


def _rounded(x: float, scale: int) -> float:
    """`INT(scale * X + .5) / scale`, stored in a SINGLE (e.g. TAPRNT)."""
    return f32(math.floor(scale * x + 0.5) / scale)


# ---------------------------------------------------------------------------
# PENPRINT (FH80SBM2.BAS:772-825)
# ---------------------------------------------------------------------------


def _penprint(out: PrintStream, v: _Vars) -> tuple[str, str]:
    """Port of FH80SBM2.BAS:772-825 SUB PENPRINT.

    Prints PEN1$ / PEN2$ / PEN3$ for the penetration type and returns the
    two words it prepares for NSBDYDAMPRNT: ND$ and BD1$. (It also clears the
    strings the later print SUBs fill, which a fresh run does not need.)
    """
    if v.SHAT == 1:                                             # :774-780
        nd = "shattered"
    elif v.NSBRK == 8:
        nd = "deformed"
    else:
        nd = "broken"
    if v.SHAT == 1:                                             # :782-787
        bd1 = " at least "
        if v.BRK == 0:
            bd1 = " about "                     # nose-only shatter
    else:
        bd1 = " up to "
    for text in PENTYP_LINES[v.PENTP]:                          # :793-821
        out.line(text)
    return nd, bd1


# ---------------------------------------------------------------------------
# NSBDYDAMPRNT (FH80SBM2.BAS:638-751)
# ---------------------------------------------------------------------------


def _nsbdydamprnt(out: PrintStream, v: _Vars, nd: str, bd1: str) -> None:
    """Port of FH80SBM2.BAS:638-751 SUB NSBDYDAMPRNT — the shatter-logic
    line and the nose / body damage sentences."""
    bdydm1 = bdydm2 = bdydm3 = bdydm4 = bdydm5 = ""
    nsbrk1 = ""
    noprnt = 0

    if v.SHATPRT == 0:                                          # :650-663
        if v.SHAT == 1 and v.HARD == 2:
            out.line("SPECIAL 155mm & 203mm JAP TYPE 91 AP PROJ W/CAP HEAD SHATTER LOGIC USED")
        else:
            out.line("STANDARD SHATTER LOGIC USED")
    elif v.SHATPRT == 1:
        out.line("PLATE TOO THIN TO SHATTER PROJECTILE AT THIS OBLIQUITY")
    elif v.SHATPRT == 2:
        out.line("HARVEY ARMOR WILL NOT SHATTER THIS PROJECTILE")
    elif v.SHATPRT == 3:
        out.line("COMPOUND ARMOR WILL NOT SHATTER THIS PROJECTILE")

    if v.BDYDM == 0:                                            # :665-698
        if v.PENFLG == 2:
            # complete penetration
            if v.NSBRK == 8:
                bdydm1 = "Projectile nose upset and deformed, but little lower body damage from impact."
                bdydm2 = " It is still 'effective' and intact, other than losing nose coverings."
            elif v.NSBRK > 0 and v.NSBRK < 8:
                bdydm1 = "Projectile nose " + nd + " by impact, but lower body undamaged."
                bdydm2 = " It is only 'effective' if this nose damage does not reach explosive cavity."
                if nd != "deformed":
                    bdydm3 = " Nose loses" + bd1 + "33% body weight and what's left is much weaker."
            else:
                bdydm1 = "Neither projectile nose nor lower body damaged by impact."
                bdydm2 = " It is still 'effective' and intact other than losing nose coverings."
        else:
            # either no hole or only a hole made
            if v.NSBRK == 8:
                bdydm1 = "Projectile nose upset & deformed; usually only insignificant lower body damage."
            elif v.NSBRK > 0 and v.NSBRK < 8:
                bdydm1 = "Projectile nose " + nd + " so 50% chance of major internal lower body damage."
                if nd != "deformed":
                    bdydm3 = " Nose loses" + bd1 + "33% body weight and what's left is much weaker."
            else:
                bdydm1 = "Projectile nose intact so usually insignificant lower body damage occurs."
            bdydm2 = " It is still 'effective' unless lower body damage is major internal damage or if"
            bdydm4 = "  nose damage reaches explosive cavity, then projectile will not be effective."
            bdydm5 = " 'Major internal'=base plug/fuze broken, deep cracks or base pieces snapped off."
    elif v.BDYDM == 1:                                          # :699-718
        if v.NSBRK == 0:
            bdydm1 = "Projectile nose undamaged, but lower body damaged by impact."
        elif v.NSBRK == 8:
            bdydm1 = "Projectile nose upset and deformed and lower body damaged by impact."
        else:
            bdydm1 = "Projectile nose " + nd + " and lower body damaged by impact."
            if nd != "deformed":
                bdydm3 = " Nose loses" + bd1 + "33% body weight and what's left is much weaker."
        if (v.SHATRES > 0 and v.CMPND == 0) or (v.SHATRES == 2 and v.CMPND == 1):
            bdydm2 = " It is not 'effective' and lower body is always broken apart by impact."
            bdydm3 = ""                         # nose damage not important here
            noprnt = 1
        else:
            bdydm2 = " It is not 'effective' and lower body always suffers major internal damage."
            bdydm5 = " 'Major internal'=base plug/fuze broken, deep cracks or base pieces snapped off."
            noprnt = 1
    elif v.BDYDM == 2:                                          # :719-722
        bdydm1 = "Projectile nose " + nd + " and lower body damaged by impact."
        bdydm2 = " It is not 'effective' and lower body is always broken apart by impact."
        noprnt = 1

    # check for nose damage                                       :727-735
    if v.NSBRK == 0 or v.NSBRK == 8:
        nsbrk1 = "If any, only projectile nose coverings stripped off. Nose still in one piece."
    elif v.NSBRK < 8 and noprnt == 0:
        if v.LTCASE > 0:
            nsbrk1 = " Projectile's large explosive cavity is 'ineffective' due to major nose damage."
        else:
            nsbrk1 = " Projectile's small explosive cavity rarely affected by any nose breakage."

    out.line(bdydm1)                                            # :741-747
    out.line(bdydm2)
    if bdydm4 != "":
        out.line(bdydm4)
    if bdydm5 != "":
        out.line(bdydm5)
    if nsbrk1 != "":
        out.line(nsbrk1)
    if bdydm3 != "":
        out.line(bdydm3)


# ---------------------------------------------------------------------------
# IMPACTPRNT (FH80SBM2.BAS:409-446)
# ---------------------------------------------------------------------------


def _impactprnt(out: PrintStream, v: _Vars) -> None:
    """Port of FH80SBM2.BAS:409-446 SUB IMPACTPRNT — calibre, velocity,
    angles, what nose coverings were left, and the three weights."""
    out.line("Projectile Diameter (Caliber)   =", qb_num(v.D), "inches -- Nation =",
             qb_num(v.NATION), "& Type =", qb_num(v.PROJ))          # :413
    out.line("Projectile Striking Velocity    =", qb_num(v.VS), "ft/sec")
    obprnt = _rounded(v.OB, 100)                                   # :415
    exprnt = _rounded(v.EX, 100)
    out.put("Angles, degrees:  Obliquity     =", qb_num(obprnt), "& Exit =")
    if v.EX >= 0:                                                  # :417
        out.line(qb_num(exprnt))
    else:
        out.line(" NOT DEFINED")

    # nose covering loss info                                       :421-438
    if v.WB == v.WTSAVE:
        remv = "Projectile does not use any nose coverings by design."
    elif v.WT == v.WTSAVE:
        remv = "All projectile nose coverings intact and in place on impact."
    elif v.WT == v.WB:
        remv = "All projectile nose coverings stripped off by prior impact."
    elif v.CAPHD > 0:
        # weight above WB but below the original weight, shell has a cap head
        remv = "Windscreen and Cap Head stripped off by prior impact.  AP cap intact."
    else:
        cap = "  Hood intact." if v.APCAP < 0 else "  AP cap intact."
        remv = "Windscreen stripped off by prior impact." + cap
    out.line(remv)

    wtsvprnt = _rounded(v.WTSAVE, 100)                             # :440-442
    wtprnt = _rounded(v.WT, 100)
    wbprnt = _rounded(v.WB, 100)
    out.line("Projectile Weights, pounds: Original=", qb_num(wtsvprnt), "*Impact=",
             qb_num(wtprnt), "*Body=", qb_num(wbprnt))


# ---------------------------------------------------------------------------
# PROJMOTIONPRNT (FH80SBM1.BAS:1090-1114)
# ---------------------------------------------------------------------------


def _projmotionprnt(out: PrintStream, v: _Vars) -> None:
    """Port of FH80SBM1.BAS:1090-1114 SUB PROJMOTIONPRNT — how the
    projectile moves after a complete penetration."""
    wbl1 = wbl2 = wbl3 = wbl4 = ""
    wblg = "wobbling or tumbling "
    dfl = "change in direction."
    dmg = "damage."
    if v.OBDF > 45:
        wbl1 = wblg
        wbl2 = "due to extreme "
        wbl3 = dfl
    elif v.OBDF > 30 and v.NSBRK == 0 and v.BDYDM == 0:
        wbl1 = "has est. 67% chance of wobbling due to "
        wbl2 = dfl
    elif v.OBDF > 15 and v.NSBRK == 0 and v.BDYDM == 0:
        wbl1 = "has est. 33% chance of wobbling due to "
        wbl2 = dfl
    elif v.OBDF > 30 and (v.NSBRK > 0 or v.BDYDM > 0):
        wbl1 = wblg
        wbl2 = "due to "
        wbl3 = dmg
    elif v.OBDF > 15 and (v.NSBRK > 0 or v.BDYDM > 0):
        wbl1 = "has est. 67% chance of "
        wbl2 = wblg
        wbl3 = "due to "
        wbl4 = dmg
    elif v.NSBRK > 0 or v.BDYDM > 0:
        wbl1 = "has est. 33% chance of "
        wbl2 = wblg
        wbl3 = "due to "
        wbl4 = dmg
    else:
        wbl1 = "is almost always moving nose-first with little or no wobble."
    out.line("Projectile ", wbl1, wbl2, wbl3, wbl4)                # :1111


# ---------------------------------------------------------------------------
# SPLNTRPRNT (FH80SBM2.BAS:1201-1220)
# ---------------------------------------------------------------------------


def _splntrprnt(out: PrintStream, v: _Vars) -> None:
    """Port of FH80SBM2.BAS:1201-1220 SUB SPLNTRPRNT — splinters thrown from
    the plate back when no plug is ejected."""
    flake = ""
    if v.NORMPLUGWT <= _POINT05:
        if v.BKEFF == 0:
            if v.CART > 0:
                flake = "Many dangerous splinters thrown from plate back likely due to impact shock."
            else:
                flake = "Few dangerous splinters thrown from plate back due to impact shock."
        else:
            flake = "Backing material stops splinters thrown from plate back due to impact shock."
    if flake != "":
        out.line(flake)


# ---------------------------------------------------------------------------
# REMVELPRNT (FH80SBM2.BAS:972-1152)
# ---------------------------------------------------------------------------


def _remvelprnt(out: PrintStream, v: _Vars) -> None:
    """Port of FH80SBM2.BAS:972-1152 SUB REMVELPRNT — the remaining-velocity
    lines: which pieces of the projectile get through, and how fast.

    VDPLUG and VR name different pieces from case to case (BSNS1$ / BSNS2$),
    so they are only meaningful with the words printed beside them. A
    remaining velocity FACEHD80 has no number for arrives here as -1, like
    the BAS's own "not defined" value, and takes the first branch.

    Two behaviours of the BAS a reader may not expect, reproduced as they
    are (FACEHD80.EXE prints the same):

    * VTOTAL, the one-piece velocity, is only worked out when VDPLUG and VR
      differ (:981-984). When they are equal it is still the 0 PENPRINT set
      (:781), so a shot at 45 degrees or more whose body is damaged but all
      at one velocity prints, e.g., "Proj Remaining Velocity: Entire
      Projectile & Delta Plug = 404 ft/sec" and under it "If Proj not broken,
      it & Delta Plug have VERY SLOW Remaining Velocity".
    * With VR = -1 (no second piece) and VDPLUG >= 0, VTOTAL is computed
      from both all the same: SQR((VDPLUG ^ 2 + 1) / 2), e.g. 701 ft/sec
      beside a VDPLUG of 992.
    """
    remvel = "Proj Remaining Velocity: "       # PENPRINT (SBM2:781) sets these
    onepc = ""                                 # three for every shot
    vtotal = 0.0
    bsns1 = bsns2 = bsns3 = ""
    dplg = ""

    if v.VDPLUG < 0:                                               # :975-977
        out.line("Projectile Remaining Velocity NOT DEFINED")      # no partial or complete pen
        return

    # average remaining velocity for a one-piece damaged projectile  :981-984
    if v.VDPLUG != v.VR:
        vtmp = f32((v.VDPLUG ** 2 + v.VR ** 2) / 2)
        vtemp = f32(math.sqrt(vtmp))
        vtotal = float(math.floor(vtemp + 0.5))
    if v.DELTAPLUGWT > _POINT05:                                   # :985
        dplg = "& Delta Plug "

    if v.SHAT == 0 or v.PENTP == 3:                                # :987
        # unshattered projectile (and the type 3 holing of a shattered one)
        if v.OB < 45:
            if v.PENTP == 2:
                bsns3 = "No Part of Projectile completely penetrates plate."
            if v.PENTP == 3:
                if v.SHAT == 1 or (v.SHAT == 0 and (v.NSBRK > 0 and v.NSBRK < 8)):
                    bsns1 = "Nose Pieces "
                    bsns3 = "Projectile Body up to forward bourrelet fails to completely penetrate."
                else:
                    bsns3 = "No Part of Projectile completely penetrates plate."
            if v.PENTP == 5:
                if v.NSBRK == 0 or v.NSBRK == 8:
                    bsns1 = "Nose & Upper Body "
                else:
                    bsns1 = "Nose Pieces & Upper Body"     # no trailing space in the BAS
                if v.BDYDM < 2:
                    bsns3 = "Projectile Lower Body fails to completely penetrate."
                    onepc = "If Projectile Body not broken up, No Part of Projectile completely penetrates."
                else:
                    bsns3 = "Projectile Lower Body Pieces fail to completely penetrate."
            if v.PENTP == 6:
                if v.BDYDM == 1:
                    if v.VDPLUG != v.VR:
                        if v.NSBRK == 0 or v.NSBRK == 8:
                            bsns1 = "Nose & Upper Body "
                        else:
                            bsns1 = "Nose Pieces & Upper Body "
                        bsns2 = "Lower Body "
                        onepc = "If Proj not broken, it "   # only if deformed, not broken
                    else:
                        bsns1 = "Entire Projectile "
                elif v.BDYDM == 2:
                    if v.VDPLUG != v.VR:
                        bsns1 = "Nose & Upper Body Pieces "
                        bsns2 = "Lower Body Pieces "
                    else:
                        bsns1 = "All Projectile Pieces "
                else:
                    # no projectile damage
                    bsns1 = "Entire Projectile "
        else:
            # OB >= 45 degrees                                       :1039-1083
            if v.PENTP == 2:
                bsns3 = "No Part of Projectile completely penetrates plate."
            if v.PENTP == 3:
                # only nose damage occurs (above forward bourrelet)
                bsns3 = "Entire Projectile ricochets off of plate."
            if v.PENTP == 4:
                if v.NSBRK == 0 or v.NSBRK == 8:
                    bsns1 = "Lower Body "
                    bsns3 = "Projectile Nose & Upper Body ricochet off of plate."
                else:
                    bsns1 = "Lower Body & Some Nose Pieces "
                    bsns3 = "Most of Projectile Nose & Upper Body Pieces ricochet off of plate."
                onepc = "If Projectile Body not broken up, All of Projectile ricochets off of plate."
            if v.PENTP == 6:
                if v.BDYDM == 1:
                    if v.VDPLUG != v.VR:
                        if v.NSBRK == 0 or v.NSBRK == 8:
                            bsns2 = "Nose & Upper Body "
                        else:
                            bsns2 = "Nose Pieces & Upper Body "
                        bsns1 = "Lower Body "
                    else:
                        bsns1 = "Entire Projectile "
                    onepc = "If Proj not broken, it "
                elif v.BDYDM == 2:
                    if v.VDPLUG != v.VR:
                        bsns1 = "Lower Body Pieces "
                        bsns2 = "Nose & Upper Body Pieces "
                    else:
                        bsns1 = "All Pieces "
                else:
                    # no projectile damage
                    bsns1 = "Entire Projectile "
    else:
        # shatter (SHAT = 1), except the type 3 holing above           :1084-1113
        if v.OB < 45:
            bsns1 = "All Nose Pieces "
            if v.VR >= 0:
                if v.VDPLUG != v.VR:
                    bsns2 = "Body Pieces "
                else:
                    bsns1 = "All Pieces "
            else:
                if v.VS >= v.VHSHAT:
                    bsns3 = "Projectile Body does not completely penetrate."
        else:
            # OB >= 45 degrees
            bsns1 = "Body & Some Nose Pieces "
            if v.VR >= 0:
                if v.VDPLUG != v.VR:
                    bsns2 = "Most Nose Pieces "
                else:
                    bsns1 = "All Pieces "
            else:
                bsns3 = "Most Projectile Nose Pieces do not completely penetrate."

    if bsns1 != "":                                                # :1115-1122
        out.put(remvel, bsns1, dplg)
        if v.VDPLUG >= 25:
            out.line("=", qb_num(v.VDPLUG), "ft/sec")
        else:
            out.line("ARE VERY SLOW")
    if bsns2 != "":                                                # :1123-1130
        out.put(remvel, bsns2)
        if v.VR >= 25:
            out.line("=", qb_num(v.VR), "ft/sec")
        else:
            out.line("ARE VERY SLOW")
    if onepc != "":                                                # :1131-1147
        if v.PENFLG == 2:
            out.put(onepc, dplg)
            if dplg == "":
                out.put("has")
            else:
                out.put("have")
            if vtotal >= 25:
                out.line(" Remaining Velocity =", qb_num(vtotal), "ft/sec")
            else:
                out.line(" VERY SLOW Remaining Velocity")
            if bsns3 != "":
                out.line(bsns3)
        else:
            if bsns3 != "":
                out.line(bsns3)
            out.line(onepc)
    else:
        if bsns3 != "":
            out.line(bsns3)


# ---------------------------------------------------------------------------
# RESULTSPRINT (FH80MAIN.BAS:1559-1668)
# ---------------------------------------------------------------------------

# BKPRT1$..BKPRT5$ = BKNGTn$ + BKNGQn$ (SUB BACKPRINT, FH80SBM2.BAS:48-57)
_BKPRT = {
    1: "Wrought Iron" + " (Q = 0.6)",
    2: "Mild (Medium) Steel thru WWI" + " (Q = 0.7)",
    3: "High Tensile Steel thru WWI, Nickel Steel, Post-WWI Mild Steel" + " (Q = 0.8)",
    4: "Post-WWI High Tensile Steel & British/Japanese Ducol (D) Steel" + " (Q = 0.9)",
    5: "All Special Treatment (homogeneous Krupp-armor grade) Steels" + " (Q = 1.0)",
}

# CALC$ (FH80MAIN.BAS:1653)
_CALC = "CALCULATED HOLING, NAVY, AND EFFECTIVE BALLISTIC LIMITS"


def results_page(limits: FacehardOutputs, damage: DamageOutputs) -> list[str]:
    """The "USUAL RESULTS" screen: the lines FACEHD80 prints from its header
    (FH80MAIN.BAS:576) through REMVELPRNT (RESULTSPRINT, FH80MAIN.BAS:
    1573-1649), exactly.

    `damage` must be the damage chain's result for the same shot as
    `limits`. Raises ValueError when the shot was computed without a body
    weight, which FACEHD80 always has and prints.
    """
    v = _vars(limits, damage)
    out = PrintStream()

    out.spc(30)                                                    # MAIN:576
    out.line("USUAL RESULTS")

    nd, bd1 = _penprint(out, v)                                    # MAIN:1579
    _nsbdydamprnt(out, v, nd, bd1)                                 # MAIN:1581

    taprnt = _rounded(v.TA, 100)                                   # MAIN:1583
    teffprnt = _rounded(v.TEFF, 100)
    out.line("Plate Type =", qb_num(v.ARMR))
    out.line("Plate Thickness, inches: Actual =", qb_num(taprnt),
             "& Effective ('Q'+backing) =", qb_num(teffprnt))
    out.put("Backing Thickness, inches: ")                         # MAIN:1586
    if v.WD == 0 and v.CMT == 0 and v.MTLBACK == 0:
        out.line("NONE USED.")
    else:
        amper = ""
        if v.WD > 0:                                               # MAIN:1590
            out.put("WOOD =", qb_num(f32(100 * v.WD)))
            amper = "& "
        if v.CMT > 0:                                              # MAIN:1591
            out.put("CEMENT =", qb_num(f32(25 * v.CMT)))
            amper = "& "
        if v.MTLBACK == 0:
            out.line()                          # no metal back support plates
        else:
            s = ""                                                 # MAIN:1595-1598
            if v.NBK > 1:
                s = "s"
            pltnmbr = qb_str(v.NBK).lstrip(" ")
            mtlprnt = " (" + pltnmbr + " plate" + s + ")"
            out.line(amper, "METAL =", qb_num(v.MTLBACK), mtlprnt)
            out.line("*TYPE: ", _BKPRT[v.BTP])                     # MAIN:1599-1611

    _impactprnt(out, v)                                            # MAIN:1617

    if v.PENFLG >= 2:                                              # MAIN:1619
        _projmotionprnt(out, v)

    # armor plug weights                                           MAIN:1629-1634
    npwprnt = _rounded(v.NORMPLUGWT, 10)
    dpwprnt = _rounded(v.DELTAPLUGWT, 10)
    if v.NORMPLUGWT <= _POINT05:
        out.line("No plugs ejected from plate.")
    else:
        out.line("Plug Weights, pounds: Normal =", qb_num(npwprnt), "& Delta =", qb_num(dpwprnt))

    _splntrprnt(out, v)                                            # MAIN:1638

    if v.NORMPLUGWT > _POINT05:                                    # MAIN:1640
        out.line("Normal Plug Velocity =", qb_num(v.VNPLUG), "ft/sec")

    if v.BDYDM > 0:                                                # MAIN:1642-1645
        out.line("IF PROJECTILE BODY BREAKS, ASSUME 50% OF BODY WEIGHT IN UPPER AND LOWER HALVES.")

    _remvelprnt(out, v)                                            # MAIN:1649
    return out.lines


def limits_prompt(answer: str = "Y") -> str:
    """The question that follows the results screen, with the key the user
    pressed echoed after it (FH80MAIN.BAS:1653-1655: `PRINT "DISPLAY ";
    CALC$; "? (Y/N) ";` then `PRINT YS$`). FACEHD80 accepts Y, y, N or n and
    shows the limits screen for Y or y."""
    if answer not in ("Y", "y", "N", "n"):
        raise ValueError("FACEHD80 waits for Y or N here (FH80SBM2.BAS:1594-1596)")
    out = PrintStream()
    out.put("DISPLAY ", _CALC, "? (Y/N) ")
    out.line(answer)
    return out.lines[0]


# ---------------------------------------------------------------------------
# SCPGPRNT (FH80SBM1.BAS:1242-1276) and its strings
# ---------------------------------------------------------------------------

# LMTSTRINGS (FH80SBM1.BAS:950-975)
_RESNOTE = " BL USED FOR PENETRATION MARKED BY '-!-'/BL USED FOR POST-IMPACT LOGIC BY '-#-'"
_NBL1 = "N1> Navy BL w/o shatter, but all other damage & given AP cap ="
_NBL2 = "N2> Navy BL w/  shatter  and all other damage & given AP cap ="
_NBL3 = "(Worst (maximum) NBL at low OB; replaces N1 when OB <= 45 deg and N2 < N1)"
_NBL4 = "N3> Navy BL w/  shatter, but no  other damage & given AP cap ="
_NBL5 = "(Replaces N2 (& N1/N4 if N2 does) @ NBL or VS if no    shatter-changing damage)"
_NBL6 = "N4> Navy BL if unshattered/undeformed body and given AP cap  ="
_NBL7 = "(Best (minimum) NBL; replaces N1 @ NBL or VS if no penetration-changing damage)"
_HBL1 = "H1> Holing BL without shatter using given AP cap             ="
_HBL2 = "(Unshattered HBL if < H2 and non-shatter damage reduces penetration @ HBL)"
_HBL3 = "(Includes Japanese uncapped Type 91 AP projectile w/cap head in place)"
_HBL4 = "H2> Holing BL with shatter (AP cap, if any, did not work)    ="
_HBL5 = "(Replaces H1 if H2 <= H1 (smaller hole) or other damage adds to shatter @ HBL)"
_HBL6 = "H3> Holing BL with shatter, but no other kind of damage      ="
_HBL7 = "(Best high-OB HBL; replaces H2 @ HBL or VS if no     shatter-changing damage)"
_HBL8 = "H4> Holing BL if unshattered/undeformed body & given AP cap  ="
_HBL9 = "(Best low -OB HBL; replaces H1 @ HBL or VS if no penetration-changing damage)"

# EBL$ (SUB EFFVELINIT, FH80SBM1.BAS:791)
_EBL = "'Effective' Ballistic Limit ="

#: The eight rows of the limits page in print order (SUB SCPGPRNT,
#: FH80SBM1.BAS:1243-1252): the marker key, the limit's key in
#: `FacehardOutputs.intermediates`, the row string, and the explanatory
#: line(s) printed under it (SUB LMTSTRINGS, FH80SBM1.BAS:956-972). For views
#: that lay the page out as a table instead of showing `limits_page`.
LIMIT_ROWS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("N1", "VLTRU", _NBL1, ()),
    ("N2", "VLSHAT", _NBL2, (_NBL3,)),
    ("N3", "VLSHATMAX", _NBL4, (_NBL5,)),
    ("N4", "VLND", _NBL6, (_NBL7,)),
    ("H1", "VHTRU", _HBL1, (_HBL2, _HBL3)),
    ("H2", "VHSHAT", _HBL4, (_HBL5,)),
    ("H3", "VHSHATMAX", _HBL6, (_HBL7,)),
    ("H4", "VHND", _HBL8, (_HBL9,)),
)

#: FOURKCHK's threshold and text (FH80MAIN.BAS:1707-1717): FACEHD80 gives no
#: number for a limit velocity above 4000 ft/sec.
VELOCITY_CEILING_FPS = 4000.0
ABOVE_CEILING_TEXT = ">4000 ft/sec"


def _fourkchk(vel: float) -> str:
    """Port of FOURKCHK (FH80MAIN.BAS:1707-1717): VEL$, the text of a limit
    velocity — `STR$(VEL) + " ft/sec"`, or ">4000 ft/sec"."""
    ftsc = " ft/sec"
    if vel > 4000:
        return ">4000 ft/sec"
    return qb_str(vel) + ftsc


def limits_page(limits: FacehardOutputs, damage: DamageOutputs) -> list[str]:
    """The "CALCULATED HOLING, NAVY, AND EFFECTIVE BALLISTIC LIMITS" screen
    (SUB SCPGPRNT, FH80SBM1.BAS:1242-1276): the eight limits with their
    `-!-` / `-#-` / `-!#-` markers and the effective ballistic limit with
    its notes, exactly as FACEHD80 prints them.

    The markers are `damage.limit_markers` — the dispatch's markers after
    DOCRTGOOD's moves — so `damage` must come from
    `compute_facehard_damage(..., markers=limits.markers)`.
    """
    im = limits.intermediates
    mk = damage.limit_markers
    if not mk:
        raise ValueError(
            "the limits screen needs the row markers: call "
            "compute_facehard_damage(..., markers=limits.markers)"
        )
    # SETUPSECPG's eight strings (FH80MAIN.BAS:1909-1917)
    velltru = _fourkchk(im["VLTRU"])
    vellshat = _fourkchk(im["VLSHAT"])
    vellshatmax = _fourkchk(im["VLSHATMAX"])
    vellnd = _fourkchk(im["VLND"])
    velhtru = _fourkchk(im["VHTRU"])
    velhshat = _fourkchk(im["VHSHAT"])
    velhshatmax = _fourkchk(im["VHSHATMAX"])
    velhnd = _fourkchk(im["VHND"])

    out = PrintStream()
    out.spc(12)                                                    # SBM1:1245
    out.line(_CALC)
    out.line(_RESNOTE)
    out.line(_NBL1, velltru, " ", mk["N1"])
    out.line(_NBL2, vellshat, " ", mk["N2"])
    out.line(_NBL3)
    out.line(_NBL4, vellshatmax, " ", mk["N3"])
    out.line(_NBL5)
    out.line(_NBL6, vellnd, " ", mk["N4"])
    out.line(_NBL7)
    out.line(_HBL1, velhtru, " ", mk["H1"])
    out.line(_HBL2)
    out.line(_HBL3)
    out.line(_HBL4, velhshat, " ", mk["H2"])
    out.line(_HBL5)
    out.line(_HBL6, velhshatmax, " ", mk["H3"])
    out.line(_HBL7)
    out.line(_HBL8, velhnd, " ", mk["H4"])
    out.line(_HBL9)

    # Effective ballistic limit (SBM1:1256-1267). effective_velocity.py has
    # rendered what follows EBL$ — EFFVEL$ [PAND$, new line, SPC(29)] and
    # then HBLTONBL$ or EFFPRINT1$ EFFPRINT2$ [OBCRIT] — as one text. The
    # only place where the 80-column rule acts between two of those items is
    # straight after the 29-character EBL$ (the 53-character "RARELY
    # EFFECTIVE..." EFFPRINT1$ does not fit and starts a new line), so that
    # text goes out as one item.
    first, _, rest = damage.ebl_line.partition("\n")
    if not first.startswith(_EBL):
        raise ValueError(f"not an effective-limit line: {damage.ebl_line!r}")
    out.put(_EBL)
    out.line(first[len(_EBL):])
    if rest != "":
        out.line(rest)
    # NOTE1$..NOTE5$ (SBM1:1269-1273)
    for note in damage.ebl_notes:
        out.line(note)
    return out.lines


def report_lines(
    limits: FacehardOutputs, damage: DamageOutputs, *, show_limits: bool = True,
) -> list[str]:
    """Everything FACEHD80 prints for one shot, from "USUAL RESULTS" to the
    last line before "ANOTHER RUN? (Y/N)": the results screen, the question
    about the limits screen with the answer echoed, and — for the answer Y —
    the limits screen."""
    lines = results_page(limits, damage)
    lines.append(limits_prompt("Y" if show_limits else "N"))
    if show_limits:
        lines.extend(limits_page(limits, damage))
    return lines
