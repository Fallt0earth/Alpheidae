"""Port of FH80SBM1.BAS:48-512 SUB ALLPROJDATA.

Projectile parameter tables for all 8 nations (US, UK, DE, FR, IT, JP, AH, RU):
102 projectile classes (20/17/18/9/12/10/8/8 per nation — the MX selection
limits of FH80MAIN.BAS:1831-1900) spanning 1860-1945. WHICH historical shells
each index stands for is stated only by the BAS menu text, ported verbatim in
`projectile_menu.py`; the short labels in the comments below are reading aids,
not the authority.

With gratitude to Nathan Okun for sharing his work.

Field reference (from BAS comments at FH80SBM1.BAS:56-117):
  PLIM, PDAM     — projectile penetration / damage quality factors. PDAM = -1
                   (US 5, 6, 8-20: FH80SBM1.BAS:172, 177) is the BAS's own
                   "universal no-op" value and is stored as -1 here: the BL
                   pipeline turns PDM < 0 into PNI = PNL (FH80MAIN.BAS:799)
  SHATRES        — shatter resistance: 0=resists, 1=easily, 2=cast iron
  APCAP          — AP cap type: -1=hood, 0=none, 1=soft, 2=hard, 3=tough/thin
  LTCASE         — light case: 0=normal, 1=large cavity, 2=extra-large
  CRITAGL        — critical deflection angle (signed; negative = BEND-projectile rule)
  NSDAMAGL       — max nose deflection before breaking
  BRAAK          — weak projectile flag: 0=strong, 1=weak, 2=very weak
  CARDONALD      — special-projectile flag: 0=normal, 1=Cardonald, 2=Midvale Unbreakable
  BEND           — deformable: 0=rigid, 1=British deformable, 2=Midvale soft
  ALD, BLD, CLD  — lower-limit (NBL) damage coefficients: POLMOD = 1 + CLD·OB - ALD·TCAL·OB^BLD
  AED, BED, CED  — effective-limit (EBL) damage coefficients (-1 means not used)
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class FH80Nation(IntEnum):
    """Nation index matching FH80MAIN.BAS NATION variable."""

    US = 1
    BRITAIN = 2
    GERMANY = 3
    FRANCE = 4
    ITALY = 5
    JAPAN = 6
    AUSTRO_HUNGARY = 7
    RUSSIA = 8


@dataclass(frozen=True, slots=True)
class FH80Projectile:
    """All FH80 per-projectile parameters set by SUB ALLPROJDATA.

    `caphd` is the Japanese cap-head flag (FH80SBM2.BAS:344-352 GETPROJDWTWB:
    set for NATION=6, PROJ >= 8 only). Values:
      - 0 — no cap-head logic (all non-Japanese projectiles and JP 1-7).
      - 1 — uncapped 15.5/20.3cm Type 91 AP (JP #10). With the cap head
            still in place and HARD=2, the projectile always shatters
            (FH80MAIN.BAS:519-521: "cap head protection ... very
            limited"). When the shell reaches the plate with nothing on
            its nose (WT = WB), the BAS replaces this table row by the
            parameters hard-coded at FH80MAIN.BAS:392-397 (its comment says
            "DEFAULT #3", but the values are not those of DEFAULT3) and
            sets HARD = 0. That replacement is run-time logic of the BL
            pipeline (`nbl_pipeline.py`), not part of this table: the row
            below is what SUB ALLPROJDATA itself assigns.
      - 2 — capped Type 88/91/1 APC (JP #8, #9). When the GUI's
            `caphd_removed` checkbox is set, CAPHDLOSS =
            0.045·cos²(2·(OB-45°)) (0.045 flat below 45°) is subtracted
            from PLM and PDM (FH80MAIN.BAS:442-448).
    """

    plim: float
    pdam: float
    shatres: int
    apcap: int
    ltcase: int
    critagl: float
    nsdamagl: float
    braak: int
    cardonald: int
    bend: int
    ald: float
    bld: float
    cld: float
    aed: float
    bed: float
    ced: float
    caphd: int = 0  # default: no AP-cap-loss modeling


# ---------------------------------------------------------------------------
# DEFAULT templates (FH80SBM1.BAS:469-509)
# ---------------------------------------------------------------------------

# DEFCMN1 + DEFAULT3/4 base — Average uncapped/capped pre-WWI steel AP/APC
_DEFCMN1_BASE = dict(
    plim=0.7, pdam=0.616,
    ald=0.0004301, bld=1.845, cld=0.0027,
    aed=0.03322, bed=1.172, ced=0.02222,
    critagl=0.0, cardonald=0, braak=2,
    shatres=1, nsdamagl=15.0,
    bend=0,
)

# DEFCMN3 + DEFCMN2 base
_DEFCMN3_BASE = dict(
    ald=0.000143, bld=2.249, cld=0.00267,
    critagl=0.0, braak=1, cardonald=0, bend=0,
)

DEFAULT1 = FH80Projectile(  # Pre-1900 uncapped chilled cast iron (Palliser/Gruson)
    plim=0.6, pdam=0.5,
    shatres=2, apcap=0, ltcase=1, nsdamagl=5.0,
    aed=-1.0, bed=-1.0, ced=-1.0,
    **_DEFCMN3_BASE,
)

DEFAULT2 = FH80Projectile(  # Soft-capped chilled cast iron APC (US Coast Defense ~1900)
    plim=0.6, pdam=0.5,
    shatres=2, apcap=1, ltcase=1, nsdamagl=5.0,
    aed=0.000247, bed=2.129, ced=0.00172,
    **_DEFCMN3_BASE,
)

DEFAULT3 = FH80Projectile(  # 1890-1910 uncapped steel AP (0-6% black powder)
    apcap=0, ltcase=1, **_DEFCMN1_BASE,
)

DEFAULT4 = FH80Projectile(  # 1897-1910 soft-capped steel APC (0-6% filler)
    apcap=1, ltcase=1, **_DEFCMN1_BASE,
)

DEFAULT5 = FH80Projectile(  # German WWII hooded base-fuzed common ('Grundring')
    plim=0.86, pdam=0.768, ltcase=0,
    shatres=1, apcap=-1, nsdamagl=15.0,
    aed=0.000247, bed=2.129, ced=0.00172,
    **_DEFCMN3_BASE,
)

DEFAULT6 = FH80Projectile(  # German WWII thin-capped 38cm/40.6cm base-fuzed common
    plim=0.86, pdam=0.768, ltcase=0,
    shatres=1, apcap=3, nsdamagl=15.0,
    aed=0.000247, bed=2.129, ced=0.00172,
    **_DEFCMN3_BASE,
)

DEFAULT7 = FH80Projectile(  # Skoda c.1910 tough-capped steel AP/Common
    plim=0.795, pdam=0.7,
    shatres=1, apcap=3, nsdamagl=15.0, ltcase=0,
    aed=0.000247, bed=2.129, ced=0.00172,
    **_DEFCMN3_BASE,
)


# ---------------------------------------------------------------------------
# Common-data helpers (UCMN, BCMN, GCMN, JCMN, AHCMN, RCMN families)
# ---------------------------------------------------------------------------


def _us_uncmn(  # noqa: PLR0913
    *, critagl: float, braak: int, shatres: int, apcap: int,
    nsdamagl: float, plim: float, ltcase: int, cardonald: int = 0,
) -> FH80Projectile:
    """UCMN/UCMN1/UCMN2 helpers (FH80SBM1.BAS:168-173).

    UCMN1: CARDONALD=2 (best uncapped/soft-capped sheath-hardened)
    UCMN2: ALD/BLD/CLD=0, AED/BED/CED=-1, BEND=0, PDAM=-1
    """
    # FH80SBM1.BAS:172 `BEND = 0: PDAM = -1` — "'PDAM' IS UNIVERSAL NO-OP
    # HERE". The value is kept as the BAS assigns it: PDM = PDAM - CAPHDLOSS
    # stays negative (FH80MAIN.BAS:720), no PPLUS bonus is added (:722 needs
    # PDM > 0) and PNI falls back to PNL (:799 `PNI < 0`).
    return FH80Projectile(
        plim=plim, pdam=-1.0,
        shatres=shatres, apcap=apcap, ltcase=ltcase,
        critagl=critagl, nsdamagl=nsdamagl,
        braak=braak, cardonald=cardonald, bend=0,
        ald=0.0, bld=0.0, cld=0.0,
        aed=-1.0, bed=-1.0, ced=-1.0,
    )


def _us_ucmn3_midvale_5_6(*, apcap: int) -> FH80Projectile:
    """UPR5 & UPR6 (Midvale tough-steel) common-data branch UCMN3.

    UCMN3 (FH80SBM1.BAS:175-179): ALD/BLD/CLD=0, AED/BED/CED=-1, BEND=2,
    PDAM=-1 (the BAS no-op value, kept as assigned — see `_us_uncmn`),
    CARDONALD=0.
    """
    return FH80Projectile(
        plim=0.7, pdam=-1.0,
        shatres=0, apcap=apcap, ltcase=0,
        critagl=5.0, nsdamagl=15.0,
        braak=1, cardonald=0, bend=2,
        ald=0.0, bld=0.0, cld=0.0,
        aed=-1.0, bed=-1.0, ced=-1.0,
    )


def _br_bcmn1(*, apcap: int, plim: float, pdam: float,
              ltcase: int, braak: int, cardonald: int) -> FH80Projectile:
    """BCMN1 family — BPR3/4/6/7 common data (FH80SBM1.BAS:199-202)."""
    return FH80Projectile(
        plim=plim, pdam=pdam,
        shatres=1, apcap=apcap, ltcase=ltcase,
        critagl=0.0, nsdamagl=15.0,
        braak=braak, cardonald=cardonald, bend=0,
        ald=0.0004301, bld=1.845, cld=0.0027,
        aed=0.03322, bed=1.172, ced=0.02222,
    )


def _br_bcmn2(*, plim: float, pdam: float, critagl: float,
              ald: float, bld: float, cld: float,
              aed: float = 0.03322, bed: float = 1.172,
              ced: float = 0.02222) -> FH80Projectile:
    """BCMN2 family — BPR8/9/10/13 (FH80SBM1.BAS:215-217).

    AED/BED/CED are per-projectile (set at BPR8/9/13, not in BCMN2);
    the defaults here are the values shared by 8, 9, and 13. BPR10 sets
    the -1 sentinels (FH80SBM1.BAS:212-213: POIMOD formula not used).
    """
    return FH80Projectile(
        plim=plim, pdam=pdam,
        shatres=0, apcap=2, ltcase=0,
        critagl=critagl, nsdamagl=20.0,
        braak=0, cardonald=0, bend=0,
        ald=ald, bld=bld, cld=cld,
        aed=aed, bed=bed, ced=ced,
    )


def _br_bcmn3(*, plim: float, pdam: float, shatres: int, apcap: int,
              ltcase: int, critagl: float, cardonald: int,
              ald: float, bld: float, cld: float) -> FH80Projectile:
    """BCMN3 family — BPR11/12/14-17 (FH80SBM1.BAS:243-244)."""
    return FH80Projectile(
        plim=plim, pdam=pdam,
        shatres=shatres, apcap=apcap, ltcase=ltcase,
        critagl=critagl, nsdamagl=25.0,
        braak=0, cardonald=cardonald, bend=1,
        ald=ald, bld=bld, cld=cld,
        aed=-1.0, bed=-1.0, ced=-1.0,
    )


# ---------------------------------------------------------------------------
# US projectile table (FH80SBM1.BAS:120-179)
# ---------------------------------------------------------------------------

US_PROJECTILES: dict[int, FH80Projectile] = {
    1: DEFAULT1,
    2: DEFAULT2,
    3: DEFAULT3,
    4: DEFAULT4,
    5: _us_ucmn3_midvale_5_6(apcap=0),  # Midvale tough-steel AP
    6: _us_ucmn3_midvale_5_6(apcap=1),  # Midvale tough-steel soft-capped APC
    7: FH80Projectile(  # 7/12/14" RR-gun WWI bombardment / WWII Class B HE
        plim=0.65, pdam=0.6, ltcase=2,
        critagl=0.0, braak=2, shatres=1, apcap=0,
        nsdamagl=15.0, cardonald=0, bend=0,
        ald=0.0004301, bld=1.845, cld=0.0027,
        aed=0.03322, bed=1.172, ced=0.02222,
    ),
    # UPR8: soft-capped non-Midvale post-1911 APC (UCMN1 → CARDONALD=2)
    8: _us_uncmn(critagl=5.0, braak=1, shatres=0, apcap=1, nsdamagl=15.0,
                 plim=0.89, ltcase=0, cardonald=2),
    9: _us_uncmn(critagl=5.0, braak=0, shatres=0, apcap=1, nsdamagl=15.0,
                 plim=1.0, ltcase=0, cardonald=2),
    10: _us_uncmn(critagl=10.0, braak=0, shatres=0, apcap=2, nsdamagl=15.0,
                  plim=0.94, ltcase=0, cardonald=0),  # UCMN
    11: _us_uncmn(critagl=20.0, braak=0, shatres=0, apcap=2, nsdamagl=20.0,
                  plim=0.94, ltcase=0, cardonald=2),  # UCMN1
    12: _us_uncmn(critagl=10.0, braak=0, shatres=1, apcap=0, nsdamagl=15.0,
                  plim=0.85, ltcase=1, cardonald=2),  # UCMN1
    13: _us_uncmn(critagl=15.0, braak=0, shatres=1, apcap=-1, nsdamagl=15.0,
                  plim=0.9, ltcase=0, cardonald=2),  # UCMN1
    14: _us_uncmn(critagl=20.0, braak=0, shatres=0, apcap=-1, nsdamagl=20.0,
                  plim=0.95, ltcase=0, cardonald=0),  # UCMN
    15: _us_uncmn(critagl=15.0, braak=0, shatres=1, apcap=2, nsdamagl=15.0,
                  plim=0.9, ltcase=0, cardonald=0),  # UCMN
    16: _us_uncmn(critagl=15.0, braak=0, shatres=0, apcap=2, nsdamagl=15.0,
                  plim=0.94, ltcase=0, cardonald=0),  # UCMN
    17: _us_uncmn(critagl=20.0, braak=0, shatres=0, apcap=2, nsdamagl=15.0,
                  plim=0.96, ltcase=0, cardonald=0),  # UCMN
    18: _us_uncmn(critagl=20.0, braak=0, shatres=0, apcap=2, nsdamagl=20.0,
                  plim=0.9, ltcase=0, cardonald=0),  # UCMN
    19: _us_uncmn(critagl=25.0, braak=0, shatres=0, apcap=2, nsdamagl=25.0,
                  plim=0.94, ltcase=0, cardonald=0),  # UCMN
    20: _us_uncmn(critagl=30.0, braak=0, shatres=0, apcap=2, nsdamagl=30.0,
                  plim=1.0, ltcase=0, cardonald=0),  # AP Mk 8 — UCMN
}

# ---------------------------------------------------------------------------
# British projectile table (FH80SBM1.BAS:182-244)
# ---------------------------------------------------------------------------

BR_PROJECTILES: dict[int, FH80Projectile] = {
    1: DEFAULT1,
    2: DEFAULT3,
    3: _br_bcmn1(apcap=0, plim=0.728, pdam=0.5, ltcase=2, braak=2, cardonald=0),
    4: _br_bcmn1(apcap=1, plim=0.728, pdam=0.5, ltcase=2, braak=2, cardonald=0),
    5: DEFAULT4,
    6: _br_bcmn1(apcap=1, plim=0.985, pdam=0.985, ltcase=0, braak=1, cardonald=0),
    # BPR7: 13.5"-15" forged-steel APC 1913-18 (CARDONALD=2 set by BPR7 before BCMN1)
    7: _br_bcmn1(apcap=1, plim=1.0, pdam=1.0, ltcase=0, braak=0, cardonald=2),
    8: _br_bcmn2(plim=1.0, pdam=1.0, critagl=0.0,
                 ald=0.0004301, bld=1.845, cld=0.0027),
    9: _br_bcmn2(plim=1.02, pdam=1.02, critagl=0.0,
                 ald=0.000454554, bld=2.08917437, cld=0.00514125),
    10: _br_bcmn2(plim=1.02, pdam=1.02, critagl=15.0,
                  ald=0.0, bld=0.0, cld=0.0,
                  aed=-1.0, bed=-1.0, ced=-1.0),  # BPR10 (FH80SBM1.BAS:212-213)
    11: _br_bcmn3(plim=0.9, pdam=0.9, shatres=1, apcap=-1, ltcase=1,
                  critagl=-33.0, cardonald=0,
                  ald=0.000184977, bld=2.46, cld=0.02549452),
    12: _br_bcmn3(plim=0.93, pdam=0.93, shatres=0, apcap=2, ltcase=0,
                  critagl=-33.0, cardonald=0,
                  ald=0.000000122, bld=3.84, cld=0.001118),
    13: _br_bcmn2(plim=1.0, pdam=0.99, critagl=15.0,
                  ald=0.0004301, bld=1.845, cld=0.0027),
    14: _br_bcmn3(plim=1.06, pdam=1.06, shatres=0, apcap=2, ltcase=0,
                  critagl=-41.0, cardonald=0,
                  ald=0.000232273, bld=2.00692, cld=0.00096671),
    15: _br_bcmn3(plim=1.01, pdam=1.01, shatres=0, apcap=2, ltcase=0,
                  critagl=-38.0, cardonald=0,
                  ald=0.000184977, bld=2.46, cld=0.02549452),
    16: _br_bcmn3(plim=1.05, pdam=1.05, shatres=0, apcap=2, ltcase=0,
                  critagl=-38.0, cardonald=0,
                  ald=0.000184977, bld=2.46, cld=0.02549452),
    17: _br_bcmn3(plim=1.05, pdam=1.05, shatres=0, apcap=2, ltcase=0,
                  critagl=-38.0, cardonald=1,  # Cardonald = 1!
                  ald=0.000184977, bld=2.46, cld=0.02549452),
}

# ---------------------------------------------------------------------------
# German projectile table (FH80SBM1.BAS:247-306)
# ---------------------------------------------------------------------------


def _de_gcmn1(*, plim: float, pdam: float, shatres: int, apcap: int,
              braak: int, ltcase: int) -> FH80Projectile:
    """GCMN1 — GPR2-7 common (FH80SBM1.BAS:264-268)."""
    return FH80Projectile(
        plim=plim, pdam=pdam,
        shatres=shatres, apcap=apcap, ltcase=ltcase,
        critagl=0.0, nsdamagl=10.0,
        braak=braak, cardonald=0, bend=0,
        ald=0.000143, bld=2.249, cld=0.00267,
        aed=0.000247, bed=2.129, ced=0.00172,
    )


def _de_gcmn2(*, plim: float, pdam: float) -> FH80Projectile:
    """GCMN2 — GPR13-18 common (FH80SBM1.BAS:302-306)."""
    return FH80Projectile(
        plim=plim, pdam=pdam,
        shatres=0, apcap=2, ltcase=0,
        critagl=0.0, nsdamagl=25.0,
        braak=1, cardonald=0, bend=0,
        ald=0.00006891, bld=2.26, cld=0.00333,
        aed=0.0000971, bed=2.283, ced=0.0035,
    )


DE_PROJECTILES: dict[int, FH80Projectile] = {
    1: DEFAULT1,
    2: _de_gcmn1(plim=0.703, pdam=0.655, shatres=0, apcap=0, braak=2, ltcase=1),
    3: _de_gcmn1(plim=0.65, pdam=0.6, shatres=1, apcap=0, braak=2, ltcase=1),
    4: _de_gcmn1(plim=0.65, pdam=0.6, shatres=1, apcap=1, braak=2, ltcase=1),
    5: _de_gcmn1(plim=0.703, pdam=0.655, shatres=0, apcap=1, braak=2, ltcase=1),
    6: _de_gcmn1(plim=0.794, pdam=0.754, shatres=0, apcap=1, braak=2, ltcase=1),
    7: _de_gcmn1(plim=0.695, pdam=0.645, shatres=0, apcap=1, braak=2, ltcase=1),
    8: FH80Projectile(  # GPR8 — 28.3-38cm L/3,2-3,5 PSGR.M.K. (1911-1918)
        plim=0.877, pdam=0.754,
        shatres=0, apcap=3, ltcase=0,
        critagl=0.0, nsdamagl=15.0,
        braak=1, cardonald=0, bend=0,
        ald=0.00006, bld=2.249, cld=0.00267,
        aed=0.000247, bed=2.129, ced=0.00172,
    ),
    9: DEFAULT5,
    10: DEFAULT6,
    11: FH80Projectile(  # GPR11 — 15cm L/3,7 (1925)
        plim=0.759, pdam=0.709,
        shatres=0, apcap=2, ltcase=1,
        critagl=0.0, nsdamagl=15.0,
        braak=1, cardonald=0, bend=0,
        ald=0.0000243, bld=2.477, cld=0.00307,
        aed=0.000247, bed=2.129, ced=0.00172,
    ),
    12: FH80Projectile(  # GPR12 — 28.3cm L/3,7 (1928)
        plim=0.794, pdam=0.754,
        shatres=0, apcap=2, ltcase=0,
        critagl=0.0, nsdamagl=15.0,
        braak=1, cardonald=0, bend=0,
        ald=0.000143, bld=2.249, cld=0.00267,
        aed=0.000247, bed=2.129, ced=0.00172,
    ),
    13: _de_gcmn2(plim=0.99, pdam=0.972),
    14: _de_gcmn2(plim=0.979, pdam=0.926),  # Scharnhorst 28.3cm L/4,4
    15: _de_gcmn2(plim=0.988, pdam=0.977),  # Bismarck 38cm L/4,4
    16: _de_gcmn2(plim=0.929, pdam=0.881),  # 40.6cm L/4,4 H-class
    17: _de_gcmn2(plim=0.86, pdam=0.8),     # Lightweight long-range coastal
    18: _de_gcmn2(plim=0.9, pdam=0.86),     # Projected 53cm Gerat 36
}

# ---------------------------------------------------------------------------
# French (FH80SBM1.BAS:309-336)
# ---------------------------------------------------------------------------


def _fr_fcmn(*, ald: float, bld: float, cld: float, critagl: float) -> FH80Projectile:
    """FCMN — FPR7 & FPR8 common (FH80SBM1.BAS:325-329)."""
    return FH80Projectile(
        plim=1.0, pdam=1.0,
        shatres=0, apcap=2, ltcase=0,
        critagl=critagl, nsdamagl=20.0,
        braak=1, cardonald=0, bend=0,
        ald=ald, bld=bld, cld=cld,
        aed=-1.0, bed=-1.0, ced=-1.0,
    )


FR_PROJECTILES: dict[int, FH80Projectile] = {
    1: DEFAULT1,
    2: DEFAULT2,
    3: DEFAULT3,
    4: DEFAULT4,
    5: DEFAULT7,
    6: DEFAULT5,
    7: _fr_fcmn(ald=0.00335, bld=2.13, cld=0.08701, critagl=15.0),  # 33cm SAPC
    8: _fr_fcmn(ald=0.00336, bld=1.418, cld=0.0091701, critagl=20.0),  # 38cm 1940 APC
    9: FH80Projectile(  # 38cm US Crucible Steel for Richelieu
        plim=1.0, pdam=1.0,
        shatres=0, apcap=2, ltcase=0,
        critagl=30.0, nsdamagl=30.0,
        braak=0, cardonald=0, bend=0,
        ald=0.0, bld=0.0, cld=0.0,
        aed=-1.0, bed=-1.0, ced=-1.0,
    ),
}

# ---------------------------------------------------------------------------
# Italian (FH80SBM1.BAS:339-358) — mostly delegates to British/default
# ---------------------------------------------------------------------------

IT_PROJECTILES: dict[int, FH80Projectile] = {
    1: DEFAULT1,
    2: DEFAULT3,
    3: DEFAULT4,
    4: BR_PROJECTILES[3],
    5: BR_PROJECTILES[4],
    6: BR_PROJECTILES[6],
    7: BR_PROJECTILES[7],
    8: BR_PROJECTILES[8],
    9: BR_PROJECTILES[9],
    10: DEFAULT5,
    11: DEFAULT6,
    12: FH80Projectile(  # IPR12 — Italian post-1930 15-38cm APC
        plim=1.02, pdam=1.02,
        shatres=0, apcap=2, ltcase=0,
        critagl=25.0, nsdamagl=20.0,
        braak=0, cardonald=0, bend=0,
        ald=0.0081984, bld=1.119507, cld=0.005032,
        aed=-1.0, bed=-1.0, ced=-1.0,
    ),
}

# ---------------------------------------------------------------------------
# Japanese (FH80SBM1.BAS:361-399)
# ---------------------------------------------------------------------------


def _jp_jcmn1(*, apcap: int, braak: int, ltcase: int, plim: float,
              pdam: float) -> FH80Projectile:
    """JCMN1 — JPR4-6 common (FH80SBM1.BAS:373-377)."""
    return FH80Projectile(
        plim=plim, pdam=pdam,
        shatres=1, apcap=apcap, ltcase=ltcase,
        critagl=0.0, nsdamagl=15.0,
        braak=braak, cardonald=0, bend=0,
        ald=0.0004301, bld=1.845, cld=0.0027,
        aed=0.03322, bed=1.172, ced=0.02222,
    )


def _jp_jcmn2(*, plim: float, pdam: float, caphd: int = 0) -> FH80Projectile:
    """JCMN2 — JPR7 & JPR8 common (FH80SBM1.BAS:387-389).

    `caphd` is set by GETPROJDWTWB (FH80SBM2.BAS:344-352), not ALLPROJDATA:
    CAPHD=2 for NATION=6 PROJ>=8, so JPR8 carries 2 and JPR7 stays 0.
    """
    return FH80Projectile(
        plim=plim, pdam=pdam,
        shatres=0, apcap=2, ltcase=0,
        critagl=15.0, nsdamagl=20.0,
        braak=1, cardonald=0, bend=0,
        ald=0.0081984, bld=1.119507, cld=0.005032,
        aed=0.03322, bed=1.172, ced=0.02222,
        caphd=caphd,
    )


JP_PROJECTILES: dict[int, FH80Projectile] = {
    1: DEFAULT1,
    2: DEFAULT3,
    3: DEFAULT4,
    4: _jp_jcmn1(apcap=0, braak=2, ltcase=2, plim=0.728, pdam=0.5),
    5: _jp_jcmn1(apcap=1, braak=2, ltcase=2, plim=0.728, pdam=0.5),
    6: _jp_jcmn1(apcap=1, braak=1, ltcase=0, plim=0.985, pdam=0.985),
    7: _jp_jcmn2(plim=1.02, pdam=1.01),  # 14" British Mk 5 (Japanese copy)
    8: _jp_jcmn2(plim=1.02, pdam=1.01, caphd=2),  # 20cm/36cm/41cm Mk 6/Type 88 APC (CAPHD=2, FH80SBM2.BAS:351)
    9: FH80Projectile(  # JPR9 — Capped Type 91 AP (APC) - Yamato/Nagato class
        plim=0.945, pdam=0.85,
        shatres=0, apcap=2, ltcase=0,
        critagl=0.0, nsdamagl=15.0,
        braak=1, cardonald=0, bend=0,
        ald=0.00336, bld=1.418, cld=0.0091701,
        aed=0.00104, bed=1.773, ced=0.00823,
        caphd=2,  # Type 91 diving-shell AP cap; CAPHDLOSS active when removed
    ),
    10: FH80Projectile(  # JPR10 — Uncapped Type 91 AP (SAP)
        plim=0.945, pdam=0.945,
        shatres=1, apcap=2, ltcase=1,
        critagl=15.0, nsdamagl=20.0,
        braak=1, cardonald=0, bend=0,
        ald=0.00336, bld=1.418, cld=0.0091701,
        aed=-1.0, bed=-1.0, ced=-1.0,
        # CAPHD=1 (FH80SBM2.BAS:347-348): uncapped Type 91 with cap head in
        # place always shatters vs FH plate when HARD=2 (FH80MAIN.BAS:519-521);
        # CAPHDLOSS never applies (that is a CAPHD=2 effect).
        caphd=1,
    ),
}

# ---------------------------------------------------------------------------
# Austro-Hungarian (FH80SBM1.BAS:402-430)
# ---------------------------------------------------------------------------

AH_PROJECTILES: dict[int, FH80Projectile] = {
    1: DEFAULT1,
    2: DEFAULT2,
    3: DEFAULT3,
    4: DEFAULT4,
    5: FH80Projectile(  # APR5 — Skoda British-type CP (uncapped) AHCMN1
        plim=0.728, pdam=0.5,
        shatres=1, apcap=0, ltcase=2,
        critagl=0.0, nsdamagl=15.0,
        braak=2, cardonald=0, bend=0,
        ald=0.0004301, bld=1.845, cld=0.0027,
        aed=0.03322, bed=1.172, ced=0.02222,
    ),
    6: DEFAULT6,
    7: FH80Projectile(  # APR7 — Skoda British-type CPC (tough-capped) AHCMN1
        plim=0.728, pdam=0.5,
        shatres=1, apcap=3, ltcase=2,
        critagl=0.0, nsdamagl=15.0,
        braak=2, cardonald=0, bend=0,
        ald=0.0004301, bld=1.845, cld=0.0027,
        aed=0.03322, bed=1.172, ced=0.02222,
    ),
    8: FH80Projectile(  # APR8 — Skoda WWI tough-capped APC (P.Gr.)
        plim=0.83, pdam=0.78,
        shatres=0, apcap=3, ltcase=0,
        critagl=0.0, nsdamagl=15.0,
        braak=1, cardonald=0, bend=0,
        ald=0.000143, bld=2.24, cld=0.00267,
        aed=0.000247, bed=2.129, ced=0.00172,
    ),
}

# ---------------------------------------------------------------------------
# Russian (FH80SBM1.BAS:433-465)
# ---------------------------------------------------------------------------

RU_PROJECTILES: dict[int, FH80Projectile] = {
    1: DEFAULT1,
    2: DEFAULT2,
    3: DEFAULT3,
    4: DEFAULT4,
    5: FH80Projectile(  # RPR5 — Uncapped M190X-quality steel AP shell (RCMN1)
        plim=1.02, pdam=1.02,
        shatres=1, apcap=0, ltcase=0,
        critagl=0.0, nsdamagl=20.0,
        braak=0, cardonald=0, bend=0,
        ald=0.000454554, bld=2.08917437, cld=0.00514125,
        aed=0.03322, bed=1.172, ced=0.02222,
    ),
    6: FH80Projectile(  # RPR6 — Tough-capped M190X steel APC (RCMN1)
        plim=1.02, pdam=1.02,
        shatres=0, apcap=3, ltcase=0,
        critagl=0.0, nsdamagl=20.0,
        braak=0, cardonald=0, bend=0,
        ald=0.000454554, bld=2.08917437, cld=0.00514125,
        aed=0.03322, bed=1.172, ced=0.02222,
    ),
    7: FH80Projectile(  # RPR7 — Uncapped M190X common (RCMN2)
        plim=0.728, pdam=0.5,
        shatres=1, apcap=0, ltcase=2,
        critagl=0.0, nsdamagl=15.0,
        braak=1, cardonald=0, bend=0,
        ald=0.0004301, bld=1.845, cld=0.0027,
        aed=0.03322, bed=1.172, ced=0.02222,
    ),
    8: FH80Projectile(  # RPR8 — Tough-capped M190X common (RCMN2)
        plim=0.728, pdam=0.5,
        shatres=0, apcap=3, ltcase=2,
        critagl=0.0, nsdamagl=15.0,
        braak=1, cardonald=0, bend=0,
        ald=0.0004301, bld=1.845, cld=0.0027,
        aed=0.03322, bed=1.172, ced=0.02222,
    ),
}


_NATION_TABLES: dict[FH80Nation, dict[int, FH80Projectile]] = {
    FH80Nation.US: US_PROJECTILES,
    FH80Nation.BRITAIN: BR_PROJECTILES,
    FH80Nation.GERMANY: DE_PROJECTILES,
    FH80Nation.FRANCE: FR_PROJECTILES,
    FH80Nation.ITALY: IT_PROJECTILES,
    FH80Nation.JAPAN: JP_PROJECTILES,
    FH80Nation.AUSTRO_HUNGARY: AH_PROJECTILES,
    FH80Nation.RUSSIA: RU_PROJECTILES,
}


def get_projectile(nation: FH80Nation | int, index: int) -> FH80Projectile:
    """Look up the FH80Projectile for (nation, projectile-index).

    Direct port of `ON NATN GOSUB ...` and per-nation `ON PRJTL GOTO ...` in
    SUB ALLPROJDATA (FH80SBM1.BAS:48-512).
    """
    nation_enum = FH80Nation(nation)
    table = _NATION_TABLES[nation_enum]
    if index not in table:
        raise KeyError(
            f"FH80 projectile index {index} not in {nation_enum.name} table "
            f"(valid: {sorted(table.keys())})"
        )
    return table[index]
