"""Python transcription of Jurens's 1984 three-pass predictor-corrector.

TEST REFERENCE, NOT PRODUCT CODE. This module exists so the scipy/RK45
solver in ``src/alpheidae/ballistics/kd/kd_solver.py`` can be tested against
Jurens's *own* program. Clarity of correspondence to the listing beats
Python elegance: BAS variable names are kept verbatim, statements are
transcribed in BAS order, and every block cites its BASIC line range.

Authoritative source (per project rule, the BAS file is ground truth):
    Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS
    (W. J. Jurens, "Exterior Ballistics with MICROCOMPUTERS",
     Warship International No. 1, 1984 - an Applesoft BASIC listing)

Transcription covers BAS lines 130-200 (the drag arrays), 220-240
(constants), 720-740 (setup), 750-1760 (the stepped three-pass
predictor-corrector loop), 1770-1820 (the three density-function GOSUBs)
and 1830-2160 (the terminal 3-point Lagrange interpolation to altitude 0).

HOW THIS TRANSCRIPTION IS ITSELF CHECKED. tests/test_kd_bas_verbatim.py
runs the listing's text through an Applesoft interpreter
(tests/kd_reference/applesoft.py) and requires this module to return the
same RL / SL / AL / TL to 12 significant digits for every fixture; and it
requires both to print, digit for digit, the published runs listed in
PUBLISHED_RUNS below.

NOTHING HERE READS THE PRODUCT'S DATA. The drag arrays are parsed from the
listing's own text (KD8, lines 140-200) or, for the two article tables the
listing does not carry, from the fragments article_kd1_lines_140_200.bas and
article_kd7_lines_140_200.bas next to this file. data/drag_tables/*.csv is
the code under test and is compared WITH these, never used BY them.

Deliberately-transcribed quirks (do NOT "fix" these - they ARE the reference):

* BAS:190-200 never assign M(37..40) / K(37..40); Applesoft leaves them 0.
  With the search loop at BAS:940-970 this makes KD = 0.104 * KK / 2.75 for
  2.5 < KK <= 2.75 (0.0946 just above Mach 2.5, 0.104 at 2.75).
* BAS:940-970 below M(0): the loop stops at X = 1 and line 970 extrapolates
  the first segment. Above the last assigned Mach the loop runs out with
  X = 51 and line 970 stops with ?BAD SUBSCRIPT ERROR (BasicError here).
* BAS:990 ``Y = A1 + AO`` - the density altitude for the FIRST retardation
  guess uses ``A1``, which at that point still holds the *previous*
  iteration's second-prediction altitude increment (set at BAS:1130).
  On the first pass A1 = 0 (Applesoft zero-init). Stale-variable reuse,
  transcribed as-is.
* BAS:870 ``Y = AO`` is a dead store (overwritten at BAS:990 before any
  read) - represented here only as a comment.
* BAS:890 sound speed CS is computed once per interval from the interval's
  starting altitude AO and reused for all three Mach computations
  (BAS:930/1190/1420), even though the second and third drag evaluations
  use densities at end-of-interval altitude estimates.
* BAS:1100/1330/1560 use ``ATN(Y/X)`` (single-argument arctangent), not a
  two-argument form - transcribed as ``math.atan``.
* BAS:1690-1700 track the max velocity-prediction error by comparing the
  PREVIOUS step's ``VE`` before updating it - off-by-one, transcribed as-is.
* BAS:1750 rounds accumulated time to milliseconds every step
  (``TT = INT(1000*(TT+LI)+0.5)/1000``).
* BAS:1640-1670 auto-set interval logic uses three SEQUENTIAL IFs, so the
  ``* 0.8`` shrink and the ``/ 2`` halving can both fire on one step.
* BAS:750 skips the history push on the first pass, so the launch state is
  never recorded: a flight of fewer than three intervals interpolates
  through all-zero history rows (BAS:1840-1960).
* Termination (BAS:830) checks ``AO < 0`` at the top of the loop AFTER the
  history push, so history slot 1 holds the first below-ground state; the
  terminal conditions are 3-point-Lagrange-interpolated (BAS:2040-2160)
  in *altitude* to altitude 0 across the last three recorded states.
* BAS:2010 prints ``AL * RD`` - the angle of fall as a NEGATIVE number
  (L3 < 0 on the descending branch). ``Jurens3PassResult.aof_deg`` negates
  it to the positive-down convention of ``TrajectoryResult``;
  ``bas_printed()`` gives the value the listing prints.

Differences from the listing that remain (none changes a number):
* BAS:740 recomputes C on every pass from unchanged inputs; hoisted.
* PRINT statements, the YE line-spacing counter (BAS:840-850) and the
  "ERROR TOLERANCE EXCEEDED" message (BAS:1670) are omitted.
* Numbers are IEEE doubles, not Applesoft 5-byte reals (measured effect on
  terminal results: under 1 part in 10^8).
* ``max_steps`` is a fuse the listing does not have.

Run standalone to (re)generate the parity fixtures:

    .venv/Scripts/python.exe tests/kd_reference/jurens_3pass.py

writes ``tests/fixtures/kd_solver/jurens_3pass_*.json``.
"""

# BAS variable names are kept verbatim, including the interval `I`.
# ruff: noqa: E741

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

ORIGINAL_BAS = (
    REPO_ROOT / "Docs" / "Jurens_Ballistics" / "Ballistics_Jurens_1984_Original.BAS"
)
# Article tables typed as BAS:140-200 assignments (see the fragments' REMs).
ARTICLE_TABLE_FRAGMENTS = {
    "KD1": HERE / "article_kd1_lines_140_200.bas",
    "KD7": HERE / "article_kd7_lines_140_200.bas",
}

FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures" / "kd_solver"


class BasicError(Exception):
    """An error the Applesoft interpreter would stop the listing with."""


# ----- Constants, BAS lines 220-240 ---------------------------------------

RD = 57.295779513  # BAS:220  deg/rad conversion
DF = 1.2250        # BAS:230  sea-level air density, kg/m^3
Z4 = 1.34279408e-18   # BAS:240  ICAO std-atmosphere polynomial terms
Z3 = -9.87941429e-14
Z2 = 3.90848966e-9
Z1 = -9.69888125e-5

BAS_DIM = 50  # BAS:130  DIM M(50): DIM K(50)


# ----- Drag arrays, BAS lines 130-200 -------------------------------------

_ASSIGNMENT = re.compile(r"([MK])\s*\(\s*(\d+)\s*\)\s*=\s*([0-9.]+)")


def parse_mk_assignments(basic_text: str) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Read ``M(n) = x`` / ``K(n) = y`` assignments into DIM-50 arrays.

    Returns (M, K), each 51 slots, 0.0 in every slot the text does not
    assign - which is what Applesoft holds after BAS:130 ``DIM M(50): DIM
    K(50)``. REM text is ignored. A slot assigned twice is an error.
    """
    M = [0.0] * (BAS_DIM + 1)
    K = [0.0] * (BAS_DIM + 1)
    seen: set[tuple[str, int]] = set()
    for raw in basic_text.splitlines():
        m = re.match(r"\s*\d+\s?(.*)$", raw)
        if not m:
            continue
        body = m.group(1)
        if body.lstrip().upper().startswith("REM"):
            continue
        body = re.split(r":\s*REM\b", body, maxsplit=1, flags=re.IGNORECASE)[0]
        for a in _ASSIGNMENT.finditer(body):
            arr, n, val = a.group(1), int(a.group(2)), float(a.group(3))
            if n > BAS_DIM:
                raise BasicError(f"?BAD SUBSCRIPT ERROR {arr}({n}), DIM {BAS_DIM}")
            if (arr, n) in seen:
                raise ValueError(f"{arr}({n}) assigned twice")
            seen.add((arr, n))
            (M if arr == "M" else K)[n] = val
    return tuple(M), tuple(K)


def listing_lines(first: int, last: int, path: Path = ORIGINAL_BAS) -> str:
    """The listing's lines numbered first..last, as text."""
    out = []
    for raw in path.read_text(encoding="latin-1").splitlines():
        m = re.match(r"\s*(\d+)", raw)
        if m and first <= int(m.group(1)) <= last:
            out.append(raw)
    return "\n".join(out)


def load_bas_table(drag_table: str) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """The M()/K() arrays the listing would hold for a drag function.

    "KD8": BAS:140-200 of the listing itself. "KD1" / "KD7": the article's
    columns (p. 68) as typed into lines 140-200 by the fragments beside this
    module. Never the product's CSVs.
    """
    name = drag_table.upper()
    if name == "KD8":
        return parse_mk_assignments(listing_lines(140, 200))
    if name in ARTICLE_TABLE_FRAGMENTS:
        return parse_mk_assignments(
            ARTICLE_TABLE_FRAGMENTS[name].read_text(encoding="ascii")
        )
    raise KeyError(f"no reference table for {drag_table!r}")


def table_fragment_text(drag_table: str) -> str | None:
    """BASIC text to substitute for BAS:140-200 (None = the listing's own KD8)."""
    name = drag_table.upper()
    if name == "KD8":
        return None
    return ARTICLE_TABLE_FRAGMENTS[name].read_text(encoding="ascii")


# ----- Density-function GOSUBs, BAS lines 1770-1820 -------------------------


def _density_us_pre_1945(Y: float) -> float:
    """Transcription of BAS:1770 - LL = 10 ^ - (0.000045 * Y)."""
    return 10.0 ** -(0.000045 * Y)


def _density_british(Y: float) -> float:
    """Transcription of BAS:1790 - LL = 0.1 ^ (0.141 * (Y / 3048))."""
    return 0.1 ** (0.141 * (Y / 3048))


def _density_icao(Y: float) -> float:
    """Transcription of BAS:1810 - 4th-order ICAO polynomial."""
    return Z4 * Y ** 4 + Z3 * Y ** 3 + Z2 * Y ** 2 + Z1 * Y + 1


# BAS:440-480 selector PW: 1 = US pre-1945, 2 = British, 3 = ICAO,
# dispatched at BAS:1000-1020 (and again at 1150-1170, 1380-1400).
_DENSITY_BY_PW = {1: _density_us_pre_1945, 2: _density_british, 3: _density_icao}

# Fixture-facing atmosphere names (AtmosphereModel values) -> BAS PW selector.
ATMOSPHERE_TO_PW = {"us_pre_1945": 1, "british": 2, "icao": 3}


# ----- Drag interpolation, BAS lines 940-970 --------------------------------


def _kd_interp(KK: float, M: tuple[float, ...], K: tuple[float, ...]) -> float:
    """Transcription of BAS:940-970 (repeated at 1200-1230, 1430-1460).

        940 FOR X = 1 TO 50
        950 IF KK = < M(X) THEN GOTO 970
        960 NEXT X
        970 KD = (KK - M(X - 1)) / (M(X) - M(X-1)) * (K(X) - K(X-1)) + K(X-1)

    M and K are the DIM-50 arrays (51 slots, 0.0 where unassigned). When no
    slot satisfies line 950 the FOR ends with X = 51 and line 970 indexes
    M(51): ?BAD SUBSCRIPT ERROR.
    """
    X = 1
    while True:                      # 940 FOR X = 1 TO 50
        # 950 IF KK = < M(X) THEN GOTO 970   (operand order kept as written)
        if KK <= M[X]:  # noqa: SIM300
            break
        X = X + 1                    # 960 NEXT X
        if X > BAS_DIM:
            raise BasicError(f"?BAD SUBSCRIPT ERROR M({X}), DIM {BAS_DIM} (KK = {KK})")
    # 970
    return (KK - M[X - 1]) / (M[X] - M[X - 1]) * (K[X] - K[X - 1]) + K[X - 1]


# ----- Terminal 3-point Lagrange interpolation, BAS lines 2040-2160 --------


def _lagrange3_at_zero(X_arr: tuple[float, float, float],
                       Y_arr: tuple[float, float, float]) -> float:
    """Transcription of BAS:2040-2160 (the '3 POINT ROUTINE').

    Evaluates the 3-point Lagrange polynomial through (X(J), Y(J)) at
    A = 0 (BAS:2070). Called with X = the last three recorded altitudes
    and Y = the quantity to interpolate to ground level (BAS:1840-1960).
    """
    A = 0.0  # BAS:2070
    B = 0.0  # BAS:2060
    for J in range(3):          # BAS:2080  FOR J = 1 TO P (P = 3)
        T = 1.0                 # BAS:2090
        for I in range(3):      # BAS:2100  FOR I = 1 TO P
            if I == J:          # BAS:2110
                continue
            den = X_arr[J] - X_arr[I]
            if den == 0:
                raise BasicError("?DIVISION BY ZERO ERROR (BAS:2120)")
            T = T * (A - X_arr[I]) / den   # BAS:2120
        B = B + T * Y_arr[J]    # BAS:2140
    return B


# ----- Main loop, BAS lines 720-1760 ----------------------------------------


@dataclass(frozen=True)
class Jurens3PassResult:
    """Terminal conditions per BAS:1870-1960, at full precision.

    The listing does not print these as they are; ``bas_printed`` applies
    its display arithmetic (BAS:1980-2020).
    """

    range_m: float          # RL, BAS:1870
    vstrike_mps: float      # SL, BAS:1900
    aof_deg: float          # -(AL*RD): positive below the horizontal
    tof_s: float            # TL, BAS:1960
    steps: int              # number of completed integration intervals
    max_vel_error_mps: float  # ME, BAS:1690 (see off-by-one quirk note)


def bas_printed(res: Jurens3PassResult) -> dict[str, float]:
    """The four numbers the listing prints, with its own rounding.

        1980 PRINT "RANGE = "; INT (RL);" METERS"
        2000 PRINT "VELOCITY = "; INT (10 * SL + 0.5) / 10;" METERS/SEC."
        2010 PRINT "ANGLE OF FALL = "; AL * RD;" DEGREES"
        2020 PRINT "TIME = "; INT (TL * 100 + 0.5) / 100;" SECONDS"

    The angle is printed unrounded (Applesoft shows 9 significant digits)
    and NEGATIVE.
    """
    return {
        "range_m": float(math.floor(res.range_m)),
        "velocity_mps": math.floor(10 * res.vstrike_mps + 0.5) / 10,
        "angle_of_fall_deg": -res.aof_deg,
        "time_s": math.floor(res.tof_s * 100 + 0.5) / 100,
    }


def run_jurens_3pass(
    VO: float,
    LD: float,
    DS: float,
    M_mass: float,
    FF: float,
    I: float,
    AD: float = 1.0,
    AO: float = 0.0,
    PW: int = 1,
    drag_table: str = "KD8",
    IC: bool = False,
    ET: float | None = None,
    max_steps: int = 2_000_000,
) -> Jurens3PassResult:
    """Transcription of Ballistics_Jurens_1984_Original.BAS:720-1760.

    Arguments mirror the BAS INPUT prompts (BAS:250-480):
        VO      initial velocity, m/s               (BAS:250)
        LD      angle of departure, DEGREES         (BAS:270)
        DS      projectile caliber, mm              (BAS:290)
        M_mass  projectile mass, kg                 (BAS:320; BAS name M -
                renamed because Python cannot hold a scalar M beside the
                array M(), as Applesoft does)
        FF      form factor                         (BAS:340)
        I       integration interval, seconds       (BAS:360)
        IC      auto-set intervals? (BAS IC$="Y")   (BAS:380)
        ET      error tolerance, m/s - the listing asks for it only when
                IC$ = "Y" (BAS:390); required here in that case
        AD      air density factor                  (BAS:400)
        AO      initial altitude, meters            (BAS:420)
        PW      density-function selector 1/2/3     (BAS:440-480)

    Runs the stepped three-pass predictor-corrector until altitude goes
    negative, then Lagrange-interpolates terminal conditions to altitude 0
    (BAS:830 -> GOSUB 1840). Raises BasicError where the listing would
    stop with an Applesoft error.
    """
    if IC and ET is None:
        raise ValueError('ET is required when IC is true (BAS:390 asks for it)')
    M, K = load_bas_table(drag_table)   # BAS:130-200

    density = _DENSITY_BY_PW[PW]

    LD = LD / RD          # BAS:720  convert degrees to radians for calcs
    D = DS / 10           # BAS:300  cal must be in centimeters
    # BAS:740 - C = M / (FF * AD * D ^ 2), ballistic coefficient. The BAS
    # recomputes this every trip through the loop (740 is the GOTO target);
    # all inputs are constant, so we hoist it - no behavior change.
    C = M_mass / (FF * AD * D ** 2)

    RG = 0.0  # total range (Applesoft zero-init)
    TT = 0.0  # total time
    # History arrays, BAS:780-820 (zero-init like Applesoft numerics):
    P1 = P2 = P3 = 0.0  # range
    Q1 = Q2 = Q3 = 0.0  # velocity
    S1 = S2 = S3 = 0.0  # angle (radians; stores L3)
    T1 = T2 = T3 = 0.0  # time
    U1 = U2 = U3 = 0.0  # altitude
    L3 = 0.0  # last corrected angle (only read after first assignment)
    A1 = 0.0  # QUIRK carrier: read at BAS:990 before being set at BAS:1130
    VE = 0.0  # velocity-prediction error, BAS:1700
    ME = 0.0  # max velocity-prediction error, BAS:1690
    steps = 0

    while True:  # loop head is BAS:740 (GOTO target from BAS:1760)
        # BAS:750 - IF TT = 0 THEN GOTO 830 (skip print + history push
        # on the very first pass; the initial state is never recorded).
        if TT != 0:
            # BAS:760 prints the running state - omitted (display only).
            P3, P2, P1 = P2, P1, RG  # BAS:780  range array
            Q3, Q2, Q1 = Q2, Q1, VO  # BAS:790  velocity array
            S3, S2, S1 = S2, S1, L3  # BAS:800  angle array
            T3, T2, T1 = T2, T1, TT  # BAS:810  time array
            U3, U2, U1 = U2, U1, AO  # BAS:820  altitude array

        if AO < 0:  # BAS:830 - GOSUB 1840 (never returns; BAS:2030 ENDs)
            # BAS:1840-1870 - interpolate range vs altitude to altitude 0
            RL = _lagrange3_at_zero((U3, U2, U1), (P3, P2, P1))
            # BAS:1880-1900 - velocity
            SL = _lagrange3_at_zero((U3, U2, U1), (Q3, Q2, Q1))
            # BAS:1910-1930 - angle (radians)
            AL = _lagrange3_at_zero((U3, U2, U1), (S3, S2, S1))
            # BAS:1940-1960 - time
            TL = _lagrange3_at_zero((U3, U2, U1), (T3, T2, T1))
            return Jurens3PassResult(
                range_m=RL,
                vstrike_mps=SL,
                aof_deg=-(AL * RD),  # BAS:2010 prints AL*RD (negative)
                tof_s=TL,
                steps=steps,
                max_vel_error_mps=ME,
            )

        # BAS:840-860 - YE print-formatting counter: omitted (display only).
        # BAS:870 - Y = AO: dead store, overwritten at BAS:990 before use.
        G = 9.80665 - (0.0000030665 * AO)  # BAS:880  accel of gravity
        CS = 344 - (0.004 * AO)            # BAS:890  sound speed (m/sec);
        #                                    computed once per interval, reused
        #                                    at BAS:930/1190/1420
        XO = VO * math.cos(LD)             # BAS:900  horz component
        YO = VO * math.sin(LD)             # BAS:910  vert component

        # -- First prediction: compute retardation, BAS:920-1100 --
        KK = VO / CS                       # BAS:930  Mach no.
        KD = _kd_interp(KK, M, K)          # BAS:940-970
        RO = KD * (DF / 10000) * VO ** 2   # BAS:980  retardation in m/sec^2
        Y = A1 + AO                        # BAS:990  QUIRK: A1 is stale from
        #                                    the PREVIOUS iteration's BAS:1130
        #                                    (0 on the first pass)
        DO = density(Y)                    # BAS:1000-1030 (DO = LL)
        EO = RO / (C / DO)                 # BAS:1040  actual retardation
        HO = EO * math.cos(LD)             # BAS:1050  1st guess horiz ret.
        JO = EO * math.sin(LD) + G         # BAS:1060  1st guess vert ret.
        X1 = XO - (HO * I)                 # BAS:1070  1st pred of horiz vel
        Y1 = YO - (JO * I)                 # BAS:1080  1st pred of vert vel
        V1 = math.sqrt(X1 ** 2 + Y1 ** 2)  # BAS:1090
        L1 = math.atan(Y1 / X1)            # BAS:1100  ATN(Y1/X1), 1-arg atan

        # -- Second prediction, BAS:1110-1330 --
        M1 = (YO + Y1) / 2                 # BAS:1120  est. mean vert velocity
        A1 = (M1 * I)                      # BAS:1130  est. altitude at end of
        #                                    interval (persists to next
        #                                    iteration's BAS:990 - the quirk)
        Y = A1 + AO                        # BAS:1140
        D1 = density(Y)                    # BAS:1150-1180 (D1 = LL)
        KK = V1 / CS                       # BAS:1190  (CS from BAS:890)
        KD = _kd_interp(KK, M, K)          # BAS:1200-1230
        R1 = KD * (DF / 10000) * V1 ** 2   # BAS:1240
        E1 = R1 / (C / D1)                 # BAS:1250
        H1 = E1 * math.cos(L1)             # BAS:1260  2nd guess horiz ret.
        J1 = E1 * math.sin(L1) + G         # BAS:1270  2nd guess vert ret.
        H2 = (HO + H1) / 2                 # BAS:1280  3rd est horiz ret.
        J2 = (JO + J1) / 2                 # BAS:1290  3rd est vert ret.
        X2 = XO - (H2 * I)                 # BAS:1300  2nd pred horiz vel
        Y2 = YO - (J2 * I)                 # BAS:1310  2nd pred vert vel
        V2 = math.sqrt(X2 ** 2 + Y2 ** 2)  # BAS:1320
        L2 = math.atan(Y2 / X2)            # BAS:1330

        # -- Third prediction, BAS:1340-1620 --
        M2 = (YO + Y2) / 2                 # BAS:1350  2nd est mean vert vel
        A2 = M2 * I                        # BAS:1360
        Y = A2 + AO                        # BAS:1370
        D2 = density(Y)                    # BAS:1380-1410 (D2 = LL)
        KK = V2 / CS                       # BAS:1420
        KD = _kd_interp(KK, M, K)          # BAS:1430-1460
        R2 = KD * (DF / 10000) * V2 ** 2   # BAS:1470
        E2 = R2 / (C / D2)                 # BAS:1480
        H3 = E2 * math.cos(L2)             # BAS:1490  4th guess horiz ret.
        J3 = E2 * math.sin(L2) + G         # BAS:1500  4th guess vert ret.
        H4 = (HO + H3) / 2                 # BAS:1510  5th est horiz ret.
        J4 = (JO + J3) / 2                 # BAS:1520  5th est vert ret.
        X3 = XO - (H4 * I)                 # BAS:1530  3rd pred horiz vel
        Y3 = YO - (J4 * I)                 # BAS:1540  3rd pred vert vel
        V3 = math.sqrt(X3 ** 2 + Y3 ** 2)  # BAS:1550  3rd pred final velocity
        L3 = math.atan(Y3 / X3)            # BAS:1560  3rd pred final angle
        M3 = (YO + Y3) / 2                 # BAS:1570  3rd est mean vert vel
        M4 = (XO + X3) / 2                 # BAS:1580  3rd est mean horiz vel
        FH = M4 * I                        # BAS:1590  final horiz posn
        FV = M3 * I                        # BAS:1600  final vert posn
        LI = I                             # BAS:1610  scratch interval BEFORE
        #                                    auto-set can change I

        # -- Auto-set of interval, BAS:1630-1670 (three SEQUENTIAL IFs;
        #    the *0.8 shrink and the /2 halving can both fire) --
        if IC:                             # BAS:1640  IF IC$ <> "Y" skip
            if abs(V3 - V2) < 0.5 * ET:    # BAS:1650
                I = I * 1.2
            if abs(V3 - V2) > 0.8 * ET:    # BAS:1660
                I = I * 0.8
            if abs(V3 - V2) > ET:          # BAS:1670  (warning print omitted)
                I = I / 2

        # -- Setup to loop back, BAS:1680-1760 --
        if VE > ME:                        # BAS:1690  QUIRK: compares the
            ME = VE                        #   previous step's VE (updated below)
        VE = abs(V2 - V3)                  # BAS:1700
        VO = V3                            # BAS:1710
        LD = L3                            # BAS:1720
        AO = AO + FV                       # BAS:1730  final altitude
        RG = RG + FH                       # BAS:1740  sum total range
        # BAS:1750 - round accumulated time to ms each step ("correct
        # interpreter roundoff error"); INT() on a positive value == trunc.
        TT = int(1000 * (TT + LI) + 0.5) / 1000

        steps += 1
        if steps > max_steps:  # safety fuse, not in the BAS
            raise RuntimeError(
                f"no ground impact after {max_steps} steps "
                f"(AO={AO:.1f} m, VO={VO:.1f} m/s, TT={TT:.1f} s)"
            )
        # BAS:1760 - GOTO 740


# ----- Published runs --------------------------------------------------------
#
# Numbers that came out of Jurens's program and were printed somewhere other
# than this repository's own tooling. They are the only anchors that tie the
# transcription (and the interpreter) to the real program. `inputs` uses the
# fixture field names; `printed` is what the listing's PRINT statements
# showed (BAS:1980-2020), with the angle's sign dropped as the sources give it.

PUBLISHED_RUNS: list[dict] = [
    {
        "name": "forum_colorado_16in45_qe30",
        "source": (
            "NavWeaps forum run quoted in Docs/v1.7-exterior-ballistics-prompt.md "
            "('Test 1'): 768 m/s, 30 deg, 406 mm, 1016 kg, FF 0.925, AD 1.0, US "
            "pre-1945, altitude 0 -> 32,857 m / 450.0 m/s / 40.79 deg / 68.46 s."
        ),
        "settings_note": (
            "The quote does not record the interval settings. I = 0.01 s with "
            "auto-set 'Y' and tolerance 0.005 m/s is the only combination on a "
            "grid of 16 intervals x (fixed + 13 tolerances) that prints all four "
            "values; the same settings print the KwK 40 run below."
        ),
        "inputs": {
            "muzzle_velocity_mps": 768.0, "departure_angle_deg": 30.0,
            "caliber_mm": 406.0, "mass_kg": 1016.0, "form_factor": 0.925,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.01, "auto_set": True,
            "error_tolerance_mps": 0.005,
        },
        "printed": {"range_m": 32857, "velocity_mps": 450.0,
                    "angle_of_fall_deg": 40.79, "time_s": 68.46},
        "exact": True,
    },
    {
        "name": "forum_kwk40_75mm_qe0p5",
        "source": (
            "NavWeaps forum run quoted in Docs/v1.7-exterior-ballistics-prompt.md "
            "('Test 2', 7.5 cm KwK 40 Pzgr.39): 790 m/s, 0.5 deg, 75 mm, 6.8 kg, "
            "FF 0.925, ICAO -> 1032 m / 701.8 m/s / 1.39 s (no angle quoted)."
        ),
        "settings_note": (
            "Settings not recorded; I = 0.01 s, auto-set 'Y', tolerance 0.005 m/s "
            "(the settings that reproduce the Colorado run) print all three values."
        ),
        "inputs": {
            "muzzle_velocity_mps": 790.0, "departure_angle_deg": 0.5,
            "caliber_mm": 75.0, "mass_kg": 6.8, "form_factor": 0.925,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "icao", "drag_table": "KD8",
            "integration_interval_s": 0.01, "auto_set": True,
            "error_tolerance_mps": 0.005,
        },
        "printed": {"range_m": 1032, "velocity_mps": 701.8,
                    "angle_of_fall_deg": None, "time_s": 1.39},
        "exact": True,
    },
    {
        "name": "article_colorado_16in45_max_range_ff0p9868",
        "source": (
            "Jurens 1984, pp. 61-62 ('Examples of Actual Use of the Program'): "
            "1016.057 kg, 768.096 m/s, 406.4 mm, 46.4166 deg, drag function type "
            "8, US standard density, auto-set with tolerance .01 m/s, air density "
            "factor 1.00, altitude 0, interval .10 s, form factor .9868 -> "
            "'Computed' range 37116 m, terminal velocity 481.4 m/s, angle of fall "
            "56.391 deg, time of flight 97.27 s."
        ),
        "settings_note": (
            "All settings are stated in the article. The article warns (p. 61) "
            "that its examples 'were run on an earlier version of the program "
            "than the one listed', so the listing is not expected to print "
            "exactly these digits; it prints 37120 / 481.6 / 56.404 / 97.27."
        ),
        "inputs": {
            "muzzle_velocity_mps": 768.096, "departure_angle_deg": 46.4166,
            "caliber_mm": 406.4, "mass_kg": 1016.057, "form_factor": 0.9868,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.10, "auto_set": True,
            "error_tolerance_mps": 0.01,
        },
        "printed": {"range_m": 37116, "velocity_mps": 481.4,
                    "angle_of_fall_deg": 56.391, "time_s": 97.27},
        "exact": False,
    },
]


# ----- Fixture generation ---------------------------------------------------

# Two classes of scenario:
#
#   "fixed_interval"  IC$ = "N" at I = 0.05 s. At that interval the listing's
#       first-order step error is 0.01-0.03 % in range, so these compare
#       with the RK45 product solver at a +/-0.1 % gate.
#   "auto_set"        IC$ = "Y". The interval stretches to seconds and the
#       step error grows to +0.1 ... +1.2 % in range. These pin what the
#       program PRINTS in the mode its author used; the product solver is
#       compared with them only through an explicit, stated gap.
SCENARIOS: list[dict] = [
    {
        "name": "colorado_16in45_mk5_qe15_us",
        "class": "fixed_interval",
        "description": "Colorado-class 16in/45 Mk 5 AP at QE 15 deg, "
                       "US pre-1945 atmosphere (parameters of the forum run)",
        "inputs": {
            "muzzle_velocity_mps": 768.0, "departure_angle_deg": 15.0,
            "caliber_mm": 406.0, "mass_kg": 1016.0, "form_factor": 0.925,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    {
        "name": "colorado_16in45_mk5_qe30_us",
        "class": "fixed_interval",
        "description": "Colorado-class 16in/45 Mk 5 AP at QE 30 deg, "
                       "US pre-1945 atmosphere - the forum run's inputs at a "
                       "FIXED 0.05 s interval (the forum run itself, auto-set, "
                       "is colorado_16in45_mk5_qe30_us_autoset)",
        "inputs": {
            "muzzle_velocity_mps": 768.0, "departure_angle_deg": 30.0,
            "caliber_mm": 406.0, "mass_kg": 1016.0, "form_factor": 0.925,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    {
        "name": "us_6in47_ap_qe20_us",
        "class": "fixed_interval",
        "description": "US 6in/47 firing 130 lb AP Mk 35 (59 kg, 152.4 mm, "
                       "2500 fps = 762 m/s) at QE 20 deg, US pre-1945 "
                       "atmosphere",
        "inputs": {
            "muzzle_velocity_mps": 762.0, "departure_angle_deg": 20.0,
            "caliber_mm": 152.4, "mass_kg": 59.0, "form_factor": 0.90,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    {
        "name": "us_8in55_ap_qe35_us",
        "class": "fixed_interval",
        "description": "US 8in/55 firing 335 lb AP Mk 21 (152 kg, 203.2 mm, "
                       "2500 fps = 762 m/s) at QE 35 deg, US pre-1945 "
                       "atmosphere",
        "inputs": {
            "muzzle_velocity_mps": 762.0, "departure_angle_deg": 35.0,
            "caliber_mm": 203.2, "mass_kg": 152.0, "form_factor": 0.90,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    {
        "name": "rn_15in42_apc_qe25_british",
        "class": "fixed_interval",
        "description": "RN 15in/42 firing 1938 lb APC (879 kg, 381 mm, "
                       "749 m/s) at QE 25 deg, BRITISH standard atmosphere "
                       "(exercises the BAS:1790 density GOSUB)",
        "inputs": {
            "muzzle_velocity_mps": 749.0, "departure_angle_deg": 25.0,
            "caliber_mm": 381.0, "mass_kg": 879.0, "form_factor": 0.95,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "british", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    {
        "name": "iowa_16in50_mk8_qe21_icao",
        "class": "fixed_interval",
        "description": "Iowa 16in/50 Mk 7 firing 2700 lb AP Mk 8 "
                       "(1224.7 kg, 406.4 mm, 2500 fps = 762 m/s) at "
                       "QE 21.11 deg, ICAO atmosphere (exercises the BAS:1810 "
                       "polynomial GOSUB)",
        "inputs": {
            "muzzle_velocity_mps": 762.0, "departure_angle_deg": 21.11,
            "caliber_mm": 406.4, "mass_kg": 1224.7, "form_factor": 0.92,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "icao", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    # ---- KD8 above Mach 2.5: through the unassigned slots 37-40 -------------
    {
        "name": "de_28cm_skc34_qe20_icao_mach2p59",
        "class": "fixed_interval",
        "description": "German 28 cm SK C/34 (330 kg, 283 mm, 2920 fps = "
                       "890.016 m/s) at QE 20 deg, ICAO. Leaves the muzzle at "
                       "Mach 2.587, INSIDE the band where BAS:190-200 leave "
                       "M(37..40)/K(37..40) unassigned (KD = 0.104*KK/2.75), "
                       "and decelerates through the step at Mach 2.5.",
        "inputs": {
            "muzzle_velocity_mps": 890.016, "departure_angle_deg": 20.0,
            "caliber_mm": 283.0, "mass_kg": 330.0, "form_factor": 1.0,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "icao", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    {
        "name": "de_15cm60_skc25_qe10_icao_mach2p79",
        "class": "fixed_interval",
        "description": "German 15 cm/60 SK C/25 (45.5 kg, 149.1 mm, 3150 fps "
                       "= 960.12 m/s) at QE 10 deg, ICAO. Leaves the muzzle at "
                       "Mach 2.791, ABOVE the unassigned band, and passes "
                       "through all of it (Mach 2.75 down to 2.5).",
        "inputs": {
            "muzzle_velocity_mps": 960.12, "departure_angle_deg": 10.0,
            "caliber_mm": 149.1, "mass_kg": 45.5, "form_factor": 1.0,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "icao", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    {
        "name": "us_12in50_mk7_qe15_us_mach2p57",
        "class": "fixed_interval",
        "description": "US 12in/50 Mk 7 firing AP Mk 15 (394.6 kg, 305 mm, "
                       "2900 fps = 883.92 m/s) at QE 15 deg, US pre-1945. "
                       "Muzzle Mach 2.570, inside the unassigned band.",
        "inputs": {
            "muzzle_velocity_mps": 883.92, "departure_angle_deg": 15.0,
            "caliber_mm": 305.0, "mass_kg": 394.6, "form_factor": 1.0,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    # ---- air density factor != 1 and launch altitude != 0 -------------------
    {
        "name": "us_5in38_qe40_icao_ad0p95_alt30",
        "class": "fixed_interval",
        "description": "US 5in/38 (55 lb = 24.95 kg, 127 mm, 2600 fps = "
                       "792.48 m/s) at QE 40 deg, ICAO, air density factor "
                       "0.95, launched 30 m above the plane of impact, form "
                       "factor 1.1 (synthetic conditions: exercises AD and AO)",
        "inputs": {
            "muzzle_velocity_mps": 792.48, "departure_angle_deg": 40.0,
            "caliber_mm": 127.0, "mass_kg": 24.95, "form_factor": 1.1,
            "air_density_factor": 0.95, "altitude_m": 30.0,
            "atmosphere": "icao", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    {
        "name": "us_8in55_depressed_qe_minus1_alt200_us",
        "class": "fixed_interval",
        "description": "US 8in/55 (152 kg, 203.2 mm, 762 m/s) fired 1 deg "
                       "BELOW the horizontal from 200 m, US pre-1945, air "
                       "density factor 1.05 (synthetic: negative departure "
                       "angle, no vertex)",
        "inputs": {
            "muzzle_velocity_mps": 762.0, "departure_angle_deg": -1.0,
            "caliber_mm": 203.2, "mass_kg": 152.0, "form_factor": 0.90,
            "air_density_factor": 1.05, "altitude_m": 200.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    # ---- article tables KD1 and KD7 (not in the listing) --------------------
    {
        "name": "kd7_8in_qe25_icao",
        "class": "fixed_interval",
        "description": "Article table KD7 typed into BAS:140-200: 203 mm, "
                       "118 kg, 840 m/s at QE 25 deg, ICAO (synthetic shell; "
                       "exercises the KD7 anchors that are off the 0.05-Mach "
                       "grid)",
        "inputs": {
            "muzzle_velocity_mps": 840.0, "departure_angle_deg": 25.0,
            "caliber_mm": 203.0, "mass_kg": 118.0, "form_factor": 1.0,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "icao", "drag_table": "KD7",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    {
        "name": "kd1_12in_qe15_british",
        "class": "fixed_interval",
        "description": "Article table KD1 (Gavre) typed into BAS:140-200: "
                       "305 mm, 386 kg, 780 m/s at QE 15 deg, British "
                       "atmosphere (synthetic shell)",
        "inputs": {
            "muzzle_velocity_mps": 780.0, "departure_angle_deg": 15.0,
            "caliber_mm": 305.0, "mass_kg": 386.0, "form_factor": 1.0,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "british", "drag_table": "KD1",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    {
        "name": "kd1_subsonic_below_first_anchor_us",
        "class": "fixed_interval",
        "description": "Article table KD1, whole flight below its first "
                       "anchor (Mach 0.5): 100 mm, 10 kg, 150 m/s at QE 30 "
                       "deg, US pre-1945. BAS:970 at X = 1 EXTRAPOLATES the "
                       "first segment here (KD 0.0795 at Mach 0.5 falling "
                       "with Mach) - there is no clamp in the listing.",
        "inputs": {
            "muzzle_velocity_mps": 150.0, "departure_angle_deg": 30.0,
            "caliber_mm": 100.0, "mass_kg": 10.0, "form_factor": 1.0,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD1",
            "integration_interval_s": 0.05, "auto_set": False,
            "error_tolerance_mps": None,
        },
    },
    # ---- auto-set intervals: the three published runs -----------------------
    {
        "name": "colorado_16in45_mk5_qe30_us_autoset",
        "class": "auto_set",
        "description": "The forum Colorado run: I = 0.01 s, auto-set 'Y', "
                       "tolerance 0.005 m/s. Prints 32857 / 450 / -40.7889 / "
                       "68.46 (see PUBLISHED_RUNS).",
        "inputs": PUBLISHED_RUNS[0]["inputs"],
    },
    {
        "name": "kwk40_75mm_qe0p5_icao_autoset",
        "class": "auto_set",
        "description": "The forum 7.5 cm KwK 40 run: I = 0.01 s, auto-set "
                       "'Y', tolerance 0.005 m/s. Prints 1032 / 701.8 / 1.39 "
                       "(see PUBLISHED_RUNS).",
        "inputs": PUBLISHED_RUNS[1]["inputs"],
    },
    {
        "name": "article_colorado_16in45_qe46_us_autoset",
        "class": "auto_set",
        "description": "The article's worked example (pp. 61-62) at form "
                       "factor .9868: I = 0.10 s, auto-set 'Y', tolerance "
                       "0.01 m/s (see PUBLISHED_RUNS).",
        "inputs": PUBLISHED_RUNS[2]["inputs"],
    },
]


def run_scenario(inputs: dict) -> Jurens3PassResult:
    """Map a fixture ``inputs`` dict onto the BAS argument names and run."""
    return run_jurens_3pass(
        VO=inputs["muzzle_velocity_mps"],
        LD=inputs["departure_angle_deg"],
        DS=inputs["caliber_mm"],
        M_mass=inputs["mass_kg"],
        FF=inputs["form_factor"],
        I=inputs["integration_interval_s"],
        AD=inputs["air_density_factor"],
        AO=inputs["altitude_m"],
        PW=ATMOSPHERE_TO_PW[inputs["atmosphere"]],
        drag_table=inputs["drag_table"],
        IC=inputs["auto_set"],
        ET=inputs["error_tolerance_mps"],
    )


def build_fixture(scenario: dict) -> dict:
    res = run_scenario(scenario["inputs"])
    return {
        "name": scenario["name"],
        "class": scenario["class"],
        "description": scenario["description"],
        "provenance": (
            "Generated by tests/kd_reference/jurens_3pass.py - a Python "
            "transcription of Docs/Jurens_Ballistics/"
            "Ballistics_Jurens_1984_Original.BAS lines 130-200 and 720-2160 "
            "(three-pass predictor-corrector). Drag arrays are parsed from the "
            "listing's own text (KD8) or from the article-table fragments in "
            "tests/kd_reference/ (KD1, KD7), never from data/drag_tables/. "
            "tests/test_kd_bas_verbatim.py checks these numbers against the "
            "listing executed as text."
        ),
        "inputs": scenario["inputs"],
        "expected": {
            "range_m": res.range_m,
            "vstrike_mps": res.vstrike_mps,
            "aof_deg": res.aof_deg,
            "tof_s": res.tof_s,
        },
        "bas_printed": bas_printed(res),
        "reference_run": {
            "steps": res.steps,
            "max_vel_error_mps": res.max_vel_error_mps,
        },
    }


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    wanted = set()
    for scenario in SCENARIOS:
        fixture = build_fixture(scenario)
        out = FIXTURES_DIR / f"jurens_3pass_{scenario['name']}.json"
        wanted.add(out.name)
        out.write_text(json.dumps(fixture, indent=2) + "\n", encoding="utf-8")
        e = fixture["expected"]
        print(
            f"{scenario['name']}: range={e['range_m']:.1f} m  "
            f"vstrike={e['vstrike_mps']:.2f} m/s  aof={e['aof_deg']:.3f} deg  "
            f"tof={e['tof_s']:.3f} s  ({fixture['reference_run']['steps']} steps)  "
            f"-> {out.name}"
        )
    stale = sorted(p.name for p in FIXTURES_DIR.glob("jurens_3pass_*.json")
                   if p.name not in wanted)
    if stale:
        print("NOTE: fixtures with no scenario (delete by hand if retired):", stale)


if __name__ == "__main__":
    main()
