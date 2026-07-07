"""Direct Python transcription of Jurens's 1984 three-pass predictor-corrector.

TEST REFERENCE, NOT PRODUCT CODE. This module exists so the scipy/RK45
solver in ``src/alpheidae/ballistics/kd/kd_solver.py`` can be parity-tested
against Jurens's *own* integration scheme rather than only against a single
forum-sourced regression case. Clarity of correspondence to the BAS listing
beats Python elegance: BAS variable names are kept verbatim, statements are
transcribed in BAS order, and every block cites its BAS label range.

Authoritative source (per project rule, the BAS file is ground truth):
    Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS
    (W. J. Jurens, "Exterior Ballistics with MICROCOMPUTERS",
     Warship International No. 1, 1984 — copyright header labels 30-90)

Transcription covers BAS labels 220-240 (constants), 720-740 (setup),
750-1760 (the stepped three-pass predictor-corrector loop), 1770-1820
(the three density-function GOSUBs), and 1830-2160 (the terminal 3-point
Lagrange interpolation to altitude 0).

Deliberately-transcribed quirks (do NOT "fix" these — they ARE the reference):

* BAS:990 ``Y = A1 + AO`` — the density altitude for the FIRST retardation
  guess uses ``A1``, which at that point still holds the *previous*
  iteration's second-prediction altitude increment (set at BAS:1130).
  On the first pass A1 = 0 (Applesoft zero-init). Stale-variable reuse,
  transcribed as-is.
* BAS:870 ``Y = AO`` is a dead store (overwritten at BAS:990 before any
  read) — represented here only as a comment.
* BAS:890 sound speed CS is computed once per interval from the interval's
  starting altitude AO and reused for all three Mach computations
  (BAS:930/1190/1420), even though the second and third drag evaluations
  use densities at mid-interval altitude estimates.
* BAS:1100/1330/1560 use ``ATN(Y/X)`` (single-argument arctangent), not a
  two-argument form — transcribed as ``math.atan``.
* BAS:1690-1700 track the max velocity-prediction error by comparing the
  PREVIOUS step's ``VE`` before updating it — off-by-one, transcribed as-is.
* BAS:1750 rounds accumulated time to milliseconds every step
  (``TT = INT(1000*(TT+LI)+0.5)/1000``) to fight Applesoft roundoff.
* BAS:1640-1670 auto-set interval logic uses three SEQUENTIAL IFs, so the
  ``* 0.8`` shrink and the ``/ 2`` halving can both fire on one step.
* Termination (BAS:830) checks ``AO < 0`` at the top of the loop AFTER the
  history push, so history slot 1 holds the first below-ground state; the
  terminal conditions are 3-point-Lagrange-interpolated (BAS:2040-2160)
  in *altitude* to altitude 0 across the last three recorded states.
* BAS:2010 prints ``AL * RD`` — the angle of fall as a NEGATIVE number
  (L3 < 0 on the descending branch). ``Jurens3PassResult.aof_deg`` negates
  it to the positive-down from-horizontal convention used by
  ``TrajectoryResult.angle_of_fall_deg`` so fixtures compare directly.

Drag-table note: the BAS embeds the KD8 arrays M(0..46)/K(0..46) at labels
130-200 with slots M(37..40)/K(37..40) UNINITIALIZED (a documented latent
bug — see Docs/exterior_ballistics_provenance.md §4.1). This transcription
instead loads the shipped CSVs (``data/drag_tables/*.csv``) via
``alpheidae.ballistics.kd.drag_tables.load_drag_table``; kd8.csv carries the
article values 0.109/0.108/0.106/0.105 at Mach 2.55-2.70. This is a
deliberate choice so both the reference and the product solver interpolate
the SAME table — the parity target is the integrator, not the known data bug.

Run standalone to (re)generate the parity fixtures:

    .venv/Scripts/python.exe tests/kd_reference/jurens_3pass.py

writes ``tests/fixtures/kd_solver/jurens_3pass_*.json``.
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# Same pattern as tests/dosbox/capture_facehard.py:24-25 — make `alpheidae`
# importable when this file runs standalone (pytest runs get it from the
# venv's editable install; the insert is then a harmless no-op duplicate).
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from alpheidae.ballistics.kd.drag_tables import load_drag_table  # noqa: E402

FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures" / "kd_solver"

# ----- Constants, BAS labels 220-240 -------------------------------------

RD = 57.295779513  # BAS:220  deg/rad conversion
DF = 1.2250        # BAS:230  sea-level air density, kg/m^3
Z4 = 1.34279408e-18   # BAS:240  ICAO std-atmosphere polynomial terms
Z3 = -9.87941429e-14
Z2 = 3.90848966e-9
Z1 = -9.69888125e-5


# ----- Density-function GOSUBs, BAS labels 1770-1820 ----------------------


def _density_us_pre_1945(Y: float) -> float:
    """Transcription of Ballistics_Jurens_1984_Original.BAS label 1770.

    LL = 10 ^ -(0.000045 * Y) — US pre-1945 standard. No negative-altitude
    clamp in the BAS (density > 1 just below sea level); none here either.
    """
    return 10.0 ** -(0.000045 * Y)


def _density_british(Y: float) -> float:
    """Transcription of BAS label 1790: LL = 0.1 ^ (0.141 * (Y / 3048))."""
    return 0.1 ** (0.141 * (Y / 3048))


def _density_icao(Y: float) -> float:
    """Transcription of BAS label 1810: 4th-order ICAO polynomial."""
    return Z4 * Y ** 4 + Z3 * Y ** 3 + Z2 * Y ** 2 + Z1 * Y + 1


# BAS:440-480 selector PW: 1 = US pre-1945, 2 = British, 3 = ICAO,
# dispatched at BAS:1000-1020 (and again at 1150-1170, 1380-1400).
_DENSITY_BY_PW = {1: _density_us_pre_1945, 2: _density_british, 3: _density_icao}

# Fixture-facing atmosphere names (AtmosphereModel values) -> BAS PW selector.
ATMOSPHERE_TO_PW = {"us_pre_1945": 1, "british": 2, "icao": 3}


# ----- Drag interpolation, BAS labels 940-970 ------------------------------


def _kd_interp(KK: float, M: tuple[float, ...], K: tuple[float, ...]) -> float:
    """Transcription of BAS labels 940-970 (repeated at 1200-1230, 1430-1460).

    FOR X = 1 TO 50: IF KK <= M(X) THEN GOTO 970: NEXT X
    970  KD = (KK - M(X-1)) / (M(X) - M(X-1)) * (K(X) - K(X-1)) + K(X-1)

    Scans for the first anchor with KK <= M(X), then linearly interpolates
    between anchors X-1 and X. Below M(0) this extrapolates off the first
    segment (flat at 0.0825 for KD8, where K(0) == K(1)). Above the last
    anchor the BAS would walk into uninitialized/out-of-DIM array slots —
    we raise instead of silently reproducing an interpreter crash.
    """
    for X in range(1, len(M)):
        if KK <= M[X]:
            return (KK - M[X - 1]) / (M[X] - M[X - 1]) * (K[X] - K[X - 1]) + K[X - 1]
    raise ValueError(
        f"Mach {KK:.3f} above last drag-table anchor {M[-1]}; the BAS "
        f"(labels 940-960) would read past the DIMmed array here"
    )


# ----- Terminal 3-point Lagrange interpolation, BAS labels 2040-2160 -------


def _lagrange3_at_zero(X_arr: tuple[float, float, float],
                       Y_arr: tuple[float, float, float]) -> float:
    """Transcription of BAS labels 2040-2160 (the '3 POINT ROUTINE').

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
            T = T * (A - X_arr[I]) / (X_arr[J] - X_arr[I])  # BAS:2120
        B = B + T * Y_arr[J]    # BAS:2140
    return B


# ----- Main loop, BAS labels 720-1760 --------------------------------------


@dataclass(frozen=True)
class Jurens3PassResult:
    """Terminal conditions per BAS labels 1970-2020 (full precision, not
    the BAS's display rounding: BAS prints INT(RL), INT(10*SL+0.5)/10,
    AL*RD, INT(TL*100+0.5)/100)."""

    range_m: float          # RL, BAS:1870/1980
    vstrike_mps: float      # SL, BAS:1900/2000
    aof_deg: float          # -(AL*RD): BAS:2010 prints AL*RD, negative on
    #                         descent; negated here to positive-down.
    tof_s: float            # TL, BAS:1960/2020
    steps: int              # number of completed integration intervals
    max_vel_error_mps: float  # ME, BAS:1690 (see off-by-one quirk note)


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
    ET: float = 0.0,
    max_steps: int = 2_000_000,
) -> Jurens3PassResult:
    """Transcription of Ballistics_Jurens_1984_Original.BAS labels 720-1760.

    Arguments mirror the BAS INPUT prompts (labels 250-480):
        VO      initial velocity, m/s               (BAS:250)
        LD      angle of departure, DEGREES         (BAS:270)
        DS      projectile caliber, mm              (BAS:290)
        M_mass  projectile mass, kg                 (BAS:320; BAS name M —
                renamed to avoid clashing with the drag-table Mach array M())
        FF      form factor                         (BAS:340)
        I       integration interval, seconds       (BAS:360)
        IC      auto-set intervals? (BAS IC$="Y")   (BAS:380)
        ET      error tolerance, m/s (auto-set)     (BAS:390)
        AD      air density factor                  (BAS:400)
        AO      initial altitude, meters            (BAS:420)
        PW      density-function selector 1/2/3     (BAS:440-480)

    Runs the stepped three-pass predictor-corrector until altitude goes
    negative, then Lagrange-interpolates terminal conditions to altitude 0
    (BAS:830 -> GOSUB 1840). ``max_steps`` is a safety fuse absent from the
    BAS (an Apple II would just run forever).
    """
    table = load_drag_table(drag_table)
    M = table.mach  # BAS M() array (labels 130-200; here: shipped CSV — see
    K = table.cd    # module docstring on the KD8 M(37..40) bug)

    density = _DENSITY_BY_PW[PW]

    LD = LD / RD          # BAS:720  convert degrees to radians for calcs
    D = DS / 10           # BAS:300  cal must be in centimeters
    # BAS:740 — C = M / (FF * AD * D ^ 2), ballistic coefficient. The BAS
    # recomputes this every trip through the loop (740 is the GOTO target);
    # all inputs are constant, so we hoist it — no behavior change.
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
        # BAS:750 — IF TT = 0 THEN GOTO 830 (skip print + history push
        # on the very first pass; the initial state is never recorded).
        if TT != 0:
            # BAS:760 prints the running state — omitted (display only).
            P3, P2, P1 = P2, P1, RG  # BAS:780  range array
            Q3, Q2, Q1 = Q2, Q1, VO  # BAS:790  velocity array
            S3, S2, S1 = S2, S1, L3  # BAS:800  angle array
            T3, T2, T1 = T2, T1, TT  # BAS:810  time array
            U3, U2, U1 = U2, U1, AO  # BAS:820  altitude array

        if AO < 0:  # BAS:830 — GOSUB 1840 (never returns; BAS:2030 ENDs)
            # BAS:1840-1870 — interpolate range vs altitude to altitude 0
            RL = _lagrange3_at_zero((U3, U2, U1), (P3, P2, P1))
            # BAS:1880-1900 — velocity
            SL = _lagrange3_at_zero((U3, U2, U1), (Q3, Q2, Q1))
            # BAS:1910-1930 — angle (radians)
            AL = _lagrange3_at_zero((U3, U2, U1), (S3, S2, S1))
            # BAS:1940-1960 — time
            TL = _lagrange3_at_zero((U3, U2, U1), (T3, T2, T1))
            return Jurens3PassResult(
                range_m=RL,
                vstrike_mps=SL,
                aof_deg=-(AL * RD),  # BAS:2010 prints AL*RD (negative)
                tof_s=TL,
                steps=steps,
                max_vel_error_mps=ME,
            )

        # BAS:840-860 — YE print-formatting counter: omitted (display only).
        # BAS:870 — Y = AO: dead store, overwritten at BAS:990 before use.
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
        #                                    iteration's BAS:990 — the quirk)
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
        # BAS:1750 — round accumulated time to ms each step ("correct
        # interpreter roundoff error"); INT() on a positive value == trunc.
        TT = int(1000 * (TT + LI) + 0.5) / 1000

        steps += 1
        if steps > max_steps:  # safety fuse, not in the BAS
            raise RuntimeError(
                f"no ground impact after {max_steps} steps "
                f"(AO={AO:.1f} m, VO={VO:.1f} m/s, TT={TT:.1f} s)"
            )
        # BAS:1760 — GOTO 740


# ----- Fixture generation ---------------------------------------------------

# Scenario envelope: realistic naval parameter sets (mass/caliber/MV lifted
# from tests/test_kd_solver.py and standard USN/RN gun data), spanning
# QE 15-35 deg, 6"-16" calibers, and all three BAS atmosphere models.
# integration_interval_s = 0.05 fixed (IC$="N"): fine enough that the
# three-pass scheme's O(I) quirks stay small against the parity tolerances.
SCENARIOS: list[dict] = [
    {
        "name": "colorado_16in45_mk5_qe15_us",
        "description": "Colorado-class 16in/45 Mk 5 AP at QE 15 deg, "
                       "US pre-1945 atmosphere (params per "
                       "tests/test_kd_solver.py Colorado regression)",
        "inputs": {
            "muzzle_velocity_mps": 768.0, "departure_angle_deg": 15.0,
            "caliber_mm": 406.0, "mass_kg": 1016.0, "form_factor": 0.925,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
        },
    },
    {
        "name": "colorado_16in45_mk5_qe30_us",
        "description": "Colorado-class 16in/45 Mk 5 AP at QE 30 deg, "
                       "US pre-1945 atmosphere — same case as "
                       "test_colorado_16in_mk5_regression (expected "
                       "~32857 m / ~450 m/s / ~40.8 deg / ~68.5 s)",
        "inputs": {
            "muzzle_velocity_mps": 768.0, "departure_angle_deg": 30.0,
            "caliber_mm": 406.0, "mass_kg": 1016.0, "form_factor": 0.925,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
        },
    },
    {
        "name": "us_6in47_ap_qe20_us",
        "description": "US 6in/47 firing 130 lb AP Mk 35 (59 kg, 152.4 mm, "
                       "2500 fps = 762 m/s) at QE 20 deg, US pre-1945 "
                       "atmosphere",
        "inputs": {
            "muzzle_velocity_mps": 762.0, "departure_angle_deg": 20.0,
            "caliber_mm": 152.4, "mass_kg": 59.0, "form_factor": 0.90,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
        },
    },
    {
        "name": "us_8in55_ap_qe35_us",
        "description": "US 8in/55 firing 335 lb AP Mk 21 (152 kg, 203.2 mm, "
                       "2500 fps = 762 m/s) at QE 35 deg, US pre-1945 "
                       "atmosphere",
        "inputs": {
            "muzzle_velocity_mps": 762.0, "departure_angle_deg": 35.0,
            "caliber_mm": 203.2, "mass_kg": 152.0, "form_factor": 0.90,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "us_pre_1945", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
        },
    },
    {
        "name": "rn_15in42_apc_qe25_british",
        "description": "RN 15in/42 firing 1938 lb APC (879 kg, 381 mm, "
                       "749 m/s) at QE 25 deg, BRITISH standard atmosphere "
                       "(exercises the BAS:1790 density GOSUB)",
        "inputs": {
            "muzzle_velocity_mps": 749.0, "departure_angle_deg": 25.0,
            "caliber_mm": 381.0, "mass_kg": 879.0, "form_factor": 0.95,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "british", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
        },
    },
    {
        "name": "iowa_16in50_mk8_qe21_icao",
        "description": "Iowa 16in/50 Mk 7 firing 2700 lb AP Mk 8 "
                       "(1224.7 kg, 406.4 mm, 2500 fps = 762 m/s) at "
                       "QE 21.11 deg (the 30 kyd row of the BuOrd range "
                       "table), ICAO atmosphere (exercises the BAS:1810 "
                       "polynomial GOSUB)",
        "inputs": {
            "muzzle_velocity_mps": 762.0, "departure_angle_deg": 21.11,
            "caliber_mm": 406.4, "mass_kg": 1224.7, "form_factor": 0.92,
            "air_density_factor": 1.0, "altitude_m": 0.0,
            "atmosphere": "icao", "drag_table": "KD8",
            "integration_interval_s": 0.05, "auto_set": False,
        },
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
    )


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    for scenario in SCENARIOS:
        res = run_scenario(scenario["inputs"])
        fixture = {
            "name": scenario["name"],
            "description": scenario["description"],
            "provenance": (
                "Generated by tests/kd_reference/jurens_3pass.py — a direct "
                "Python transcription of Docs/Jurens_Ballistics/"
                "Ballistics_Jurens_1984_Original.BAS labels 720-2160 "
                "(three-pass predictor-corrector, fixed interval). Drag "
                "table read from data/drag_tables/ (article values; see "
                "module docstring re: the BAS KD8 M(37..40) gap)."
            ),
            "inputs": scenario["inputs"],
            "expected": {
                "range_m": res.range_m,
                "vstrike_mps": res.vstrike_mps,
                "aof_deg": res.aof_deg,
                "tof_s": res.tof_s,
            },
            "reference_run": {
                "steps": res.steps,
                "max_vel_error_mps": res.max_vel_error_mps,
            },
        }
        out = FIXTURES_DIR / f"jurens_3pass_{scenario['name']}.json"
        out.write_text(json.dumps(fixture, indent=2) + "\n", encoding="utf-8")
        print(
            f"{scenario['name']}: range={res.range_m:.1f} m  "
            f"vstrike={res.vstrike_mps:.2f} m/s  aof={res.aof_deg:.3f} deg  "
            f"tof={res.tof_s:.3f} s  ({res.steps} steps)  -> {out.name}"
        )


if __name__ == "__main__":
    main()
