"""Okun M79APCLC — Python port of M79apclc.bas, faithful to M79apclc.exe.

Sources, kept in-repo and never edited:

- ``Docs/M79APCLC/M79apclc.bas`` (419 lines): Navy Ballistic Limit of an
  undamaged, uncapped AP shot with the nose of the U.S. Army 3-inch M79
  against homogeneous ductile armor, with energy densities, the nose-first
  limit, exit angle and remaining velocity.
- ``Docs/M79APCLC/M79lprnt.bas`` (245 lines): its printer/table companion. One
  table row is ported (`m79lprnt_row`); the thickness sweep around it is not.

Every function below cites the PHYSICAL LINE NUMBERS of those listings (not
the BASIC labels 10, 20, ... 1500 that also appear in them).

With gratitude to Nathan Okun for sharing his work. This port is undertaken in
gratitude for his decades of community contribution.

How the programs hold numbers
-----------------------------
Both programs are compiled QuickBASIC 4.5 (they need BRUN45.EXE). There is no
DEFxxx statement and no type suffix on any variable, so every variable is a
SINGLE:

- every assignment rounds the value to IEEE binary32 (`_sng`);
- inside one expression nothing is rounded: operands, the results of LOG /
  SIN / COS / ATN / SQR and of ``^`` stay at the coprocessor's working
  precision until the store (Python doubles here);
- un-suffixed and ``!`` literals are SINGLE constants, ``#`` literals DOUBLE;
- ``INT`` floors; there is no integer variable anywhere.

One statement is not compiled the way it reads. ``.5 * (WT / 32.186)`` in
M79apclc.bas:80 is a multiplication by one SINGLE constant, 0.5/32.186 (bytes
``46 85 7E 3C`` in M79apclc.exe's constant pool, which holds no 32.186 at
all); M79lprnt.exe holds 0.5/32.185 the same way for M79lprnt.bas:101 and 103.

These rules are not a reading of the manual: they were settled against the
original EXEs under DOSBox-Staging. ``tests/dosbox/m79_differential.py``
drives the EXEs and compares every number they print with this module;
``tests/fixtures/m79apclc/exe_corpus.jsonl.gz`` (12,177 M79apclc.exe runs) and
``lprnt_exe_corpus.jsonl.gz`` (3,042 M79lprnt.exe runs of one table row each)
store the EXE outputs so ``tests/test_m79_exe_corpus.py`` repeats the
comparison without DOSBox. The port agrees with every stored run in every
printed number, and refuses exactly the answers the EXE asked for again.

The discriminating runs are the 2,400 of the ``highenergy`` and
``boundaries`` profiles: energy densities of 8,388,608 and up (there the
printed whole number IS the SINGLE, so one unit in the last place of the
ballistic limit shows) and inputs placed within one SINGLE step of a
rounding boundary of VR, EX, DF, the nose-first limit, the energy limit and
the limit itself. Against those runs, rounding LOG/SIN/COS/ATN/SQR results to
SINGLE before use fails 269, rounding ``^`` results fails 621, and
M79apclc.bas:80 evaluated as written fails 100 of the 600 high-energy runs;
the rules above fail none (``tests/test_m79_exe_corpus.py`` keeps these
counter-checks running).

What this does NOT establish: expression values are carried in 53-bit
doubles here, while an 8087 carries 64-bit mantissas (how many bits DOSBox's
emulation carries was not determined). For one +, -, * or / of two SINGLEs
the stored result is the same either way. In a longer expression, or through
LOG / SIN / COS / ATN / ``^``, a value within about 1e-16 (relative) of a
SINGLE rounding tie could be stored one step differently — by that estimate
about one store in 10^8. No such case occurred in the stored runs.

Consequences a reader of the listing would not expect, all reproduced:

- M79apclc.bas:36 compares the unrounded quotient of two SINGLEs with the
  SINGLE literal .001, so a thickness of exactly .001 caliber is refused
  (the program asks again) for most diameters — 3 in and 0.003 in, say —
  and accepted for a few (8 in and 0.008 in).
- The thickness rows of M79apclc.bas:193 are chosen on SINGLE values. At a
  thickness exactly on a row bound that is not a power of two (0.05, 0.075,
  0.1, 3 calibers ...) the row can be the one above or below what decimal
  arithmetic suggests. Rows are chosen on T/D while the power law is
  applied to QA*T/D, so the two rows disagree there when the plate quality
  is not 1 — at a quality of 0.9 by 1.0 to 2.1 % at the bounds up to
  0.47931 caliber and by 0.2 % at 3 calibers — and the limit moves with the
  choice (13.4 in and 40.2 in: row 10; 6.1 in and 18.3 in: row 9).
- Rounded comparisons: penetration is decided on whole feet/second
  (M79apclc.bas:69, 71, 134), so a striking velocity up to half a foot/second
  below the limit still "penetrates", with VR = 0.
- A ballistic limit that rounds to 0 ft/s makes M79apclc.bas:96-98 divide by
  zero; the program does not stop, it prints ``-1.#IND`` and ``1.#INF``. The
  ratios are NaN / infinity here as well.

Damage in the listing
---------------------
``Docs/M79APCLC/M79apclc.bas`` is a re-wrapped copy of the source and does not
compile as it stands. It is left untouched; the port follows the EXE:

- lines 23-24: one IF statement broken after ``GOTO``;
- line 96: ``10000 * NBLRATMP0 .5`` — the ``+`` is missing;
- lines 97-98: one statement broken before ``+ .5``;
- lines 124-125: ``10000 *`` / ``VMINRATIO .5`` — broken, and the ``+`` is
  missing;
- lines 174-176 and 190-191: REM text wrapped onto lines without REM.

That all three ratios are rounded with ``+ .5`` is confirmed by the EXE
(every ratio it printed in the stored corpus agrees).

No holing limit
---------------
M79APCLC computes the Navy Ballistic Limit only. `Result.holing_limit_fps`
and everything derived from it are NaN; nothing is invented in their place.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Context, Decimal

from alpheidae.calc.kernels import (
    PenetrationKernel,
    ShotInputs,
    is_homogeneous,
    pqf_apply,
    unsourced_pqf_reason,
)
from alpheidae.calc.result import (
    Applicability,
    ApplicabilityNote,
    Result,
    ResultBracket,
    refused_result,
)
from alpheidae.citations import Citation
from alpheidae.data.models import Armor, CapType, Shell, ShellType

_NAN = float("nan")

_CITATION_M79APCLC = Citation(
    source="Okun, M79APCLC (Python port of M79apclc.bas / M79lprnt.bas, "
    "validated against M79apclc.exe and M79lprnt.exe). "
    "With gratitude to Nathan Okun for sharing his work.",
    url="http://navweaps.com/index_nathan/M79apdoc.php",
)


# ---------------------------------------------------------------------------
# SINGLE arithmetic
# ---------------------------------------------------------------------------

_SINGLE = struct.Struct("<f")


def _sng(x: float) -> float:
    """The value a QuickBASIC SINGLE variable holds after ``var = x``.

    IEEE binary32, round to nearest even, returned as the exactly equal
    Python float. A magnitude beyond the SINGLE range raises OverflowError.
    """
    return _SINGLE.unpack(_SINGLE.pack(x))[0]


def _int(x: float) -> int:
    """BASIC ``INT``: the floor. Raises for NaN / infinity."""
    return math.floor(x)


def _ieee_div(a: float, b: float) -> float:
    """Division with the coprocessor's masked-exception results.

    The EXE does not trap a zero divisor: it prints ``1.#INF`` for x/0 and
    ``-1.#IND`` for 0/0 (M79apclc.bas:96-98 with a limit that rounds to 0).
    """
    if b != 0:
        return a / b
    if a == 0 or a != a:
        return _NAN
    return math.copysign(math.inf, a) * math.copysign(1.0, b)


_SEVEN_DIGITS = Context(prec=7, rounding=ROUND_HALF_UP)


def _print_single(x: float) -> float:
    """The decimal number PRINT shows for a SINGLE: 7 significant digits,
    an exact half rounded up.

    7.72 / 5.12 is the SINGLE 1.5078125 exactly and M79apclc.exe prints
    1.507813 (fixture t_over_d_print_tie), where round-half-even would give
    1.507812.
    """
    if not math.isfinite(x):
        return x
    return float(_SEVEN_DIGITS.create_decimal(Decimal(x)))


def _ratio_as_printed(numerator: float, denominator: float) -> float:
    """``R0 = a / b: R1 = 10000 * R0 + .5: R = INT(R1) / 10000`` as printed.

    The pattern of M79apclc.bas:96, 97-98 and 124-125 (three SINGLE stores).
    """
    r0 = _sng(_ieee_div(numerator, denominator))
    r1 = _sng(10000 * r0 + 0.5)
    if not math.isfinite(r1):
        return r1
    return _print_single(_sng(_int(r1) / 10000))


# SINGLE constants of the listings (un-suffixed or "!" literals), named by
# their digits: _S_001 is .001, _S_1 is .1, _S_5_99999 is 5.99999.
_S_001 = _sng(0.001)          # M79apclc.bas:33, 36
_S_04 = _sng(0.04)            # :30
_S_5_99999 = _sng(5.99999)    # :37
_S_79_9999 = _sng(79.9999)    # :47
_S_57_29578 = _sng(57.29578)  # :197, 309, 321, 326, 327
_S_899 = _sng(0.899)          # :212
_S_05 = _sng(0.05)            # :213
_S_1 = _sng(0.1)              # :288, 289
_S_005 = _sng(0.005)          # :308
_S_RAD45 = _sng(0.78539816)   # :9  RAD45 = .78539816# stored in a SINGLE
# DOUBLE constants ("#" literals).
_D_PI = 3.1415927             # :48, 80
_D_6_00001 = 6.00001          # :36
# ``.5 * (WT / 32.186)`` as compiled (see the module docstring).
_S_HALF_OVER_G = _sng(0.5 / 32.186)   # :80

# M79lprnt.bas uses its own constants for the same quantities.
_L_S_HALF_OVER_G = _sng(0.5 / 32.185)  # M79lprnt.bas:101, 103
_L_D_PI = 3.141592654                  # :101, 103
_L_S_PI = _sng(3.141593)               # :152
_L_D_0009999 = 0.0009999               # :35


# ---------------------------------------------------------------------------
# Tables: M79apclc.bas:177-187 and 223-278 (identical in M79lprnt.bas:137-147
# and 173-223). The tuples are the decimal literals of the listing; the
# program stores each in a SINGLE array element, hence the *_S copies, which
# are 1-based like the BASIC arrays where the listing indexes them from 1.
# ---------------------------------------------------------------------------

# Thickness rows (M79apclc.bas:177-187): upper T/D of the row, NC, TCOEF and
# the Green's-function coefficients JA, JB, JC.
_TSLASHDMAX = (
    0.01156, 0.05, 0.075, 0.1, 0.2549, 0.47931, 1.0, 2.0, 3.0, 4.0, 6.0,
)
_NC = (
    335.25392, 516.85756, 902.41425, 1290.90181, 1687.6956,
    1361.41055, 1179.94178, 1179.94178, 1173.77728, 1201.73299, 1227.31234,
)
_TCOEF = (
    0.4336513, 0.5306597, 0.7166931, 0.8549115, 0.9713125,
    0.8141355, 0.619609, 0.6387357, 0.6462927, 0.6248678, 0.609576,
)
_JA = (
    0.0, -0.02, -0.01, 0.0, 0.0, 0.02, 0.0, 0.0, 0.0, 0.0, 0.0,
)
_JB = (
    0.0, 4682.6223, 7200.0, 0.0, 0.0, 802.10329, 0.0, 0.0, 0.0, 0.0, 0.0,
)
_JC = (
    0.0, 54.131113, 360.0, 0.0, 0.0, 204.45613, 0.0, 0.0, 0.0, 0.0, 0.0,
)

assert (
    len(_TSLASHDMAX) == len(_NC) == len(_TCOEF) == len(_JA) == len(_JB) == len(_JC) == 11
)

# MPLTBITE(0..18): M' for obliquity 0 to 45 degrees in 2.5-degree steps
# (M79apclc.bas:223-226).
_MPLTBITE = (
    1.000, 0.999, 0.998, 0.995, 0.991, 0.986, 0.981, 0.974, 0.966, 0.958,
    0.948, 0.937, 0.925, 0.912, 0.901, 0.889, 0.881, 0.879, 0.885,
)
assert len(_MPLTBITE) == 19

# MPTABLE(0..14, 0..18): M' for obliquity 45 to 80 degrees (2.5-degree rows)
# and T/D 0 to 0.9 caliber (0.05-caliber columns) (M79apclc.bas:231-275).
_MPTABLE = (
    # 45.0
    (0.885,) * 19,
    # 47.5
    (0.918, 0.916, 0.912, 0.906, 0.902, 0.901, 0.905, 0.909, 0.912, 0.914,
     0.914, 0.914, 0.914, 0.914, 0.914, 0.914, 0.914, 0.914, 0.914),
    # 50.0
    (0.968, 0.960, 0.949, 0.932, 0.922, 0.921, 0.928, 0.936, 0.944, 0.951,
     0.956, 0.960, 0.961, 0.961, 0.961, 0.961, 0.961, 0.961, 0.961),
    # 52.5
    (1.050, 1.028, 1.000, 0.970, 0.958, 0.952, 0.960, 0.968, 0.982, 0.995,
     1.005, 1.015, 1.021, 1.023, 1.023, 1.023, 1.023, 1.023, 1.023),
    # 55.0
    (1.153, 1.111, 1.057, 1.008, 0.992, 0.987, 0.993, 1.006, 1.024, 1.042,
     1.062, 1.076, 1.088, 1.094, 1.098, 1.098, 1.098, 1.098, 1.098),
    # 57.5
    (1.272, 1.203, 1.120, 1.053, 1.027, 1.021, 1.031, 1.049, 1.072, 1.094,
     1.120, 1.140, 1.154, 1.165, 1.172, 1.179, 1.182, 1.184, 1.184),
    # 60.0
    (1.376, 1.290, 1.178, 1.092, 1.058, 1.052, 1.067, 1.089, 1.116, 1.142,
     1.172, 1.197, 1.215, 1.231, 1.241, 1.250, 1.257, 1.260, 1.261),
    # 62.5
    (1.441, 1.354, 1.213, 1.119, 1.083, 1.079, 1.095, 1.119, 1.147, 1.178,
     1.211, 1.240, 1.262, 1.280, 1.294, 1.302, 1.310, 1.315, 1.316),
    # 65.0
    (1.500, 1.400, 1.232, 1.134, 1.099, 1.094, 1.111, 1.139, 1.165, 1.194,
     1.232, 1.262, 1.291, 1.313, 1.326, 1.339, 1.345, 1.351, 1.353),
    # 67.5
    (1.519, 1.414, 1.232, 1.130, 1.098, 1.092, 1.109, 1.138, 1.165, 1.195,
     1.232, 1.265, 1.295, 1.320, 1.337, 1.350, 1.360, 1.365, 1.370),
    # 70.0
    (1.498, 1.386, 1.200, 1.109, 1.075, 1.070, 1.087, 1.114, 1.140, 1.171,
     1.209, 1.240, 1.270, 1.293, 1.311, 1.325, 1.337, 1.344, 1.349),
    # 72.5
    (1.448, 1.326, 1.157, 1.064, 1.029, 1.020, 1.037, 1.064, 1.091, 1.119,
     1.156, 1.189, 1.217, 1.240, 1.257, 1.268, 1.280, 1.287, 1.292),
    # 75.0
    (1.360, 1.255, 1.087, 1.004, 0.968, 0.961, 0.977, 1.000, 1.026, 1.055,
     1.087, 1.112, 1.149, 1.170, 1.190, 1.202, 1.212, 1.218, 1.221),
    # 77.5
    (1.260, 1.167, 1.013, 0.932, 0.897, 0.891, 0.906, 0.929, 0.957, 0.980,
     1.012, 1.040, 1.066, 1.088, 1.109, 1.121, 1.132, 1.140, 1.145),
    # 80.0
    (1.153, 1.071, 0.933, 0.858, 0.826, 0.820, 0.837, 0.853, 0.881, 0.908,
     0.933, 0.961, 0.982, 1.007, 1.025, 1.039, 1.049, 1.055, 1.060),
)
assert len(_MPTABLE) == 15
assert all(len(row) == 19 for row in _MPTABLE)

# MPNF(0..5): M' of the nose-first limit; 0-2 are the 67.5-degree column
# values, 3-5 the 65-degree ones (M79apclc.bas:278).
_MPNF = (1.519, 1.414, 1.232, 1.134, 1.099, 1.094)
assert len(_MPNF) == 6


def _single_tuple(values: tuple[float, ...], *, one_based: bool = False) -> tuple[float, ...]:
    stored = tuple(_sng(v) for v in values)
    return (0.0, *stored) if one_based else stored


_TSLASHDMAX_S = _single_tuple(_TSLASHDMAX, one_based=True)
_NC_S = _single_tuple(_NC, one_based=True)
_TCOEF_S = _single_tuple(_TCOEF, one_based=True)
_JA_S = _single_tuple(_JA, one_based=True)
_JB_S = _single_tuple(_JB, one_based=True)
_JC_S = _single_tuple(_JC, one_based=True)
_MPLTBITE_S = _single_tuple(_MPLTBITE)
_MPTABLE_S = tuple(_single_tuple(row) for row in _MPTABLE)
_MPNF_S = _single_tuple(_MPNF)


# ---------------------------------------------------------------------------
# Input section — M79apclc.bas:22-61
# ---------------------------------------------------------------------------


class M79InputRejected(ValueError):
    """The original program does not take this input: it asks again.

    `prompt` is the BASIC variable being asked for (D, WT, TA, QA, OB, VS,
    PE); `bas_line` the line of M79apclc.bas (or M79lprnt.bas) that sends the
    program back to the question.
    """

    def __init__(self, prompt: str, bas_line: int, message: str) -> None:
        super().__init__(message)
        self.prompt = prompt
        self.bas_line = bas_line


@dataclass(frozen=True, slots=True)
class _Accepted:
    """The program's variables after its input section (all SINGLE)."""

    d: float
    wt: float
    ta: float        # after the 5.99999 * D substitution of M79apclc.bas:37
    qa: float
    ob: float        # after the 80 -> 79.9999 substitution of M79apclc.bas:47
    vs: float
    pe: float
    obrad: float     # M79apclc.bas:48
    csob: float
    csobsqd: float
    tslashd: float   # M79apclc.bas:50


def m79apclc_thickness_limits(diameter_in: float) -> tuple[float, float]:
    """Largest and smallest plate thickness the program announces, in inches.

    M79apclc.bas:32-33 print ``6 * D`` and ``.001 * D``. They are what the
    program says, not quite what it does: see `M79InputRejected` and
    M79apclc.bas:36 for the test actually applied.
    """
    d = _sng(diameter_in)
    return _print_single(_sng(6 * d)), _print_single(_sng(_S_001 * d))


def _accept_inputs(
    diameter_in: float,
    weight_lb: float,
    plate_thickness_in: float,
    plate_quality_factor: float | None,
    obliquity_deg: float,
    striking_velocity_fps: float | None,
    pct_elongation: float | None,
) -> _Accepted:
    """Port of M79apclc.bas:22-61: take the seven answers, or refuse one.

    Each answer is ``VAL`` of the typed text stored in a SINGLE. The tests are
    the program's own, evaluated the way the EXE evaluates them: line 36
    compares the quotient ``TA / D`` of the two SINGLEs, not rounded, with
    the SINGLE constant .001 and the DOUBLE constant 6.00001. An answer the
    program would ask for again raises `M79InputRejected`.

    `plate_quality_factor`, `striking_velocity_fps` and `pct_elongation` may
    be None for a caller that does not have them; that question is then
    skipped and the variable keeps the start-up value of M79apclc.bas:9.
    """
    d = _sng(diameter_in)                                           # :25
    if not d > 0:
        raise M79InputRejected(
            "D", 25,
            f"M79APCLC needs a projectile diameter above zero (got {diameter_in!r})",
        )
    wt = _sng(weight_lb)                                            # :29
    if not wt > 0:
        raise M79InputRejected(
            "WT", 29,
            f"M79APCLC needs a projectile weight above zero (got {weight_lb!r})",
        )

    ta = _sng(plate_thickness_in)                                   # :36
    quotient = ta / d      # not stored: compared at working precision
    if not (quotient >= _S_001 and quotient <= _D_6_00001):
        t_max, t_min = m79apclc_thickness_limits(d)
        if quotient < _S_001 and plate_thickness_in > 0 and quotient > 0.000999:
            detail = (
                f"T/D = {quotient:.12g} as the program computes it from its "
                f"single-precision T = {ta!r} and D = {d!r}, which is below "
                f"its single-precision .001 = {_S_001:.12g}"
            )
        else:
            detail = f"T/D = {quotient:.6g}"
        raise M79InputRejected(
            "TA", 36,
            "M79APCLC does not accept this plate thickness and asks for it "
            f"again (M79apclc.bas:36): {detail}. It takes .001 to 6.00001 "
            f"calibers — it announces {t_min:g} to {t_max:g} in for this "
            "projectile — and M79apclc.exe behaves the same way.",
        )
    if quotient >= 6.0:                                             # :37
        ta = _sng(_S_5_99999 * d)

    qa = 1.0                                                        # :9
    if plate_quality_factor is not None:
        qa = _sng(plate_quality_factor)                             # :42
        if not qa > 0:
            raise M79InputRejected(
                "QA", 42,
                "M79APCLC needs a plate quality factor above zero "
                f"(got {plate_quality_factor!r})",
            )

    ob = _sng(obliquity_deg)                                        # :46
    if not (ob >= 0 and ob <= 80.0):
        raise M79InputRejected(
            "OB", 46,
            "M79APCLC takes obliquities of 0 to 80 degrees from the normal "
            f"(got {obliquity_deg:.4g})",
        )
    if ob == 80.0:                                                  # :47
        ob = _S_79_9999
    obrad = _sng(ob * _D_PI / 180.0)                                # :48
    csob = _sng(math.cos(obrad))
    csobsqd = _sng(math.pow(csob, 2.0))
    tslashd = _sng(ta / d)                                          # :50

    vs = 1500.0                                                     # :9
    if striking_velocity_fps is not None:
        vs = _sng(striking_velocity_fps)                            # :54
        if not (vs > 0 and vs <= 3500.0):
            raise M79InputRejected(
                "VS", 54,
                "M79APCLC takes striking velocities above 0 and up to 3500 "
                f"feet/second (got {striking_velocity_fps:.6g})",
            )

    pe = 25.0                                                       # :9
    if pct_elongation is not None:
        pe = _sng(pct_elongation)                                   # :61
        if not pe >= 10:
            raise M79InputRejected(
                "PE", 61,
                "M79APCLC takes a percent elongation of 10 or more "
                f"(got {pct_elongation:.4g})",
            )

    return _Accepted(
        d=d, wt=wt, ta=ta, qa=qa, ob=ob, vs=vs, pe=pe,
        obrad=obrad, csob=csob, csobsqd=csobsqd, tslashd=tslashd,
    )


# ---------------------------------------------------------------------------
# Subroutines of M79apclc.bas
# ---------------------------------------------------------------------------


def _thickness_row(tslashd: float) -> int:
    """Port of M79apclc.bas:192-193: the row N (1..11) whose TSLASHDMAX
    bounds T/D from above.

    Both sides of the comparison are SINGLE: `tslashd` is the stored
    TSLASHD, the bounds are SINGLE array elements. T/D never exceeds the
    last bound: M79apclc.bas:36-37 keep it at or below 6.
    """
    n = 1
    while tslashd > _TSLASHDMAX_S[n]:
        n += 1
    return n


def _thickness_coefficients(
    tslashd: float, ta: float, d: float,
) -> tuple[int, float, float, float]:
    """Port of M79apclc.bas:192-199: row N, NUM, TEXP and Green's function J.

    J = 1 + JA*sin(JB*(TA/D) - JC) with a negative sine taken as zero; it
    differs from 1 only in rows 2, 3 and 6. The argument uses ``TA / D``
    afresh (not the stored TSLASHD) and the SINGLE constant 57.29578.
    """
    n = _thickness_row(tslashd)                                     # :192-193
    num = _NC_S[n]                                                  # :194
    texp = _TCOEF_S[n]
    jca = _JA_S[n]
    jcb = _JB_S[n]
    jcc = _JC_S[n]
    jsin = 0.0                                                      # :196
    if jca != 0:                                                    # :197
        jdeg = _sng(jcb * (ta / d) - jcc)
        jrad = _sng(jdeg / _S_57_29578)
        jsin = _sng(math.sin(jrad))
    if jsin < 0:                                                    # :198
        jsin = 0.0
    j = _sng(1.0 + jca * jsin)                                      # :199
    return n, num, texp, j


def _obliquity_multiplier(
    ob: float, tslashd: float, csob: float,
) -> tuple[float, float, int, float]:
    """Port of M79apclc.bas:203-219 and 283-284: M', MOBLIQUITY, T1, T2.

    Below 45 degrees M' is interpolated in MPLTBITE (2.5-degree steps); at
    45 degrees and above in MPTABLE, first along T/D (0.05-caliber steps,
    T/D held at .899 beyond that) in the two bracketing obliquity rows,
    then between the rows. MOBLIQUITY = M' / COS(OB).

    Each index is INT of a value first stored in a SINGLE (I1TMP, C1TMP,
    T1TMP). T1 and T2 are returned because M79apclc.bas:294-295 reuse them;
    below 45 degrees the program does not set them (they are only read
    above 65 degrees) and 0 is returned.

    `ob` is the obliquity after M79apclc.bas:47, so it is below 80 and the
    row index C1 + 1 stays within the table.
    """
    t1 = 0
    t2 = 0.0
    if ob >= 45.0:                                                  # :203
        c1tmp = _sng((ob - 45.0) / 2.5)                             # :211
        c1 = _int(c1tmp)
        c2 = _sng(((ob - 45.0) - 2.5 * c1) / 2.5)
        tslashdpr = tslashd                                         # :212
        if tslashd > _S_899:
            tslashdpr = _S_899
        t1tmp = _sng(tslashdpr / _S_05)                             # :213
        t1 = _int(t1tmp)
        t2 = _sng((tslashdpr - _S_05 * t1) / _S_05)
        row0 = _MPTABLE_S[c1]                                       # :214, 283-284
        mp0 = _sng(row0[t1] + t2 * (row0[t1 + 1] - row0[t1]))
        row1 = _MPTABLE_S[c1 + 1]                                   # :215, 283-284
        mp1 = _sng(row1[t1] + t2 * (row1[t1 + 1] - row1[t1]))
        mprime = _sng(mp0 + c2 * (mp1 - mp0))                       # :217
    else:
        i1tmp = _sng(ob / 2.5)                                      # :206
        i1 = _int(i1tmp)
        i2 = _sng((ob - 2.5 * i1) / 2.5)
        mprime = _sng(                                              # :207
            _MPLTBITE_S[i1] + i2 * (_MPLTBITE_S[i1 + 1] - _MPLTBITE_S[i1])
        )
    mobliquity = _sng(mprime / csob)                                # :219
    return mprime, mobliquity, t1, t2


def _nose_first_limit(
    tslashd: float, ob: float, t1: int, t2: float,
    mprime: float, nbl: float, nbl_rnded: int,
) -> tuple[float, int]:
    """Port of M79apclc.bas:288-297: NBLNF and NBLNFRNDED.

    The nose-first limit differs from the ballistic limit only for a thin
    plate at high obliquity — T/D above .1 and below .25 with OB above 65,
    or T/D up to .1 with OB above 67.5 — where the projectile gets through
    base first at the limit itself. There MPNF (the M' at 65 or 67.5
    degrees) is interpolated with the T1, T2 of M79apclc.bas:213 and faded
    toward M' in proportion to T/D over .25.
    """
    in_region = (
        (tslashd > _S_1 and tslashd < 0.25 and ob > 65)             # :288
        or (tslashd <= _S_1 and ob > 67.5)                          # :289
    )
    if not in_region:
        return nbl, nbl_rnded                                       # :291
    mprnf0 = _MPNF_S[t1]                                            # :294
    mprnf1 = _MPNF_S[t1 + 1]
    mprimemax = _sng(mprnf0 + t2 * (mprnf1 - mprnf0))               # :295
    mprimenf = _sng(mprimemax - (mprimemax - mprime) * (tslashd / 0.25))  # :296
    nblnf = _sng((mprimenf / mprime) * nbl)                         # :297
    return nblnf, _int(nblnf + 0.5)


def _penetration_regime(
    ob: float, vs_rnded: int, nbl_rnded: int, nblnf_rnded: int,
) -> int:
    """Port of M79apclc.bas:75-77: the flag BFPEN, set on rounded velocities.

    0: OB <= 45, always nose first. -1: OB > 45 and the nose-first limit
    rounds to the ballistic limit, always nose first. -2: OB > 45, the two
    limits differ and VS reaches the nose-first one. 1: otherwise — base
    first if the plate is penetrated at all.
    """
    if ob <= 45.0:                                                  # :75
        return 0
    if nblnf_rnded == nbl_rnded:                                    # :76
        return -1
    if vs_rnded >= nblnf_rnded:                                     # :77
        return -2
    return 1


def _energy_limit(ob: float, obrad: float, csob: float, nbl: float) -> tuple[float, int]:
    """Port of M79apclc.bas:301-304: VMIN ("ENERGY NBL") and VMINRNDED.

    Used for nose-first penetration above 45 degrees only:
    E1 = 1 + (OB-45)/45, E2 = 2 sin(OB) cos(OB), E3 = E1/E2,
    E4 = SQR(2 E3 - 1)/E3, VMIN = E4 * NBL.
    """
    e1 = _sng(1 + (ob - 45.0) / 45.0)                               # :301
    e2 = _sng(2 * math.sin(obrad) * csob)                           # :302
    e3 = _sng(e1 / e2)                                              # :303
    e4 = _sng(math.sqrt(2 * e3 - 1) / e3)
    vmin = _sng(e4 * nbl)                                           # :304
    vmintmp = _sng(vmin + 0.5)
    return vmin, _int(vmintmp)


def _exit_and_deflection(
    ob: float, obrad: float, csob: float, vs: float, vmin: float, bfpen: int,
) -> tuple[float, float, float, float, float]:
    """Port of M79apclc.bas:308-327: EX, EXRNDED, DF, DFRNDED, DFRAD.

    Called only when the plate is penetrated (M79apclc.bas:134). At OB up
    to .005 degree the program sets EX = 0 and DF = OB and leaves the
    rounded values at the 0 of M79apclc.bas:133. Otherwise the deflection
    follows from sin(DF) cos(DF) = SNCS / TMPVEL with
    TMPVEL = VRAT^2 + VRAT SQR(VRAT^2 - 1), VRAT = VS / VMIN held at 1 or
    more; SNCS is sin(OB) cos(OB), or sin(45) cos(45) with DF then scaled
    by 1 + (OB-45)/45 for a base-first penetration (BFPEN = 1).
    """
    if not ob > _S_005:                                             # :308
        return 0.0, 0.0, ob, 0.0, _sng(ob / _S_57_29578)            # :309
    vrat = _sng(vs / vmin)                                          # :311
    if vrat < 1:
        vrat = 1.0
    tmpv = _sng(math.pow(vrat, 2.0) - 1)                            # :312
    tmpvel = _sng(math.pow(vrat, 2.0) + vrat * math.sqrt(tmpv))
    sncstst = _sng(math.sin(obrad) * csob)                          # :313
    sncs = sncstst
    if bfpen == 1:                                                  # :316
        sncs = _sng(math.sin(_S_RAD45) * math.cos(_S_RAD45))
    tmpdf1 = _sng(sncs / tmpvel)                                    # :319
    tmpdf2 = _sng(1 - 4 * math.pow(tmpdf1, 2.0))
    tandf = _sng((1 - math.sqrt(tmpdf2)) / (2 * tmpdf1))            # :320
    df = _sng(math.atan(tandf) * _S_57_29578)                       # :321
    if sncs != sncstst:                                             # :324
        obm45 = _sng((ob - 45.0) / 45.0)
        df = _sng(df * (1 + obm45))
    dfrad = _sng(df / _S_57_29578)                                  # :326
    dftmp = _sng(10 * df + 0.5)
    dfrnded = _sng(_int(dftmp) / 10)
    ex = _sng(ob - df)                                              # :327
    extmp = _sng(10 * ex + 0.5)
    exrnded = _sng(_int(extmp) / 10)
    return ex, exrnded, df, dfrnded, dfrad


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------

# The three sentences of M79apclc.bas:108, 114 and 122, keyed by what they say.
_REGIME_TEXT = {
    "nose_first_le_45":
        "ALL PENETRATIONS NOSE-FIRST AT OB <= 45 SO VR = EX = 0 & ENERGY NBL = TRUE NBL.",
    "base_first_gt_45":
        "BASE-FIRST PENETRATION AT OB > 45 SO VR = EX = 0 & ENERGY NBL = TRUE NBL.",
    "nose_first_gt_45":
        "NOSE-FIRST PENETRATION AT OB > 45 SO VR > 0 & EX > 0 & ENERGY NBL < TRUE NBL.",
}
# M79apclc.bas:134, 138 and 139.
_OUTCOME_TEXT = {
    "no_penetration": "No complete penetration.  EX & VR are UNDEFINED.",
    "nose_first": "Nose-First Penetration occurred at given Striking Velocity.",
    "base_first": "Base-First Penetration occurred at given Striking Velocity.",
}


@dataclass(frozen=True, slots=True)
class M79PostImpact:
    """Everything M79apclc.bas works out once the ballistic limit is known
    (M79apclc.bas:69-146).

    Two kinds of field:

    - the program's own SINGLE variables, exact, as Python floats — velocities
      in feet/second, angles in degrees from the normal, energy densities in
      foot-pounds per cubic inch;
    - the ``*_printed`` fields: the numbers as M79apclc.exe prints them,
      rounded by the program's own statements (INT(x + .5) for velocities
      and energies, INT(10 x + .5) / 10 for angles, INT(10000 x + .5) / 10000
      for ratios). Display these; do not round the SINGLEs again.

    `bfpen` (M79apclc.bas:75-77): 0 — OB <= 45, nose first; -1 — OB > 45 and
    the nose-first limit rounds to the ballistic limit, nose first; -2 —
    OB > 45 and VS reaches a nose-first limit above the ballistic limit;
    1 — OB > 45 and VS below that nose-first limit: base first if the plate
    is penetrated at all.

    `penetrated` is the program's verdict (M79apclc.bas:134), taken on whole
    feet/second: NOT (VSRNDED < NAVYBLM79RNDED). Without penetration the
    program prints "EX & VR are UNDEFINED": `ex_deg`, `df_deg` and `vr_fps`
    are NaN and their printed values None.

    `ex_deg` is never negative. When VS does not exceed the limit the
    program's EX = OB - DF is zero in exact arithmetic and can come out one
    SINGLE step below zero; the program prints 0 for it (M79apclc.bas:327)
    and 0 is what is reported.
    """

    nbl_fps: float                    # NAVYBLM79 (:66, 68)
    nbl_nf_fps: float                 # NBLNF (:291, 297)
    vmin_fps: float                   # VMIN (:103, 304), before the :144 clamp
    bfpen: int                        # BFPEN (:75-77)
    penetrated: bool                  # :134
    ex_deg: float                     # EX (:309, 327)
    df_deg: float                     # DF (:309, 321, 324)
    vr_fps: float                     # VR (:145)
    energy_density_ft_lbs_in3: float  # ENERGYDENSITY (:80)
    energy_normal_ft_lbs_in3: float   # ENERGYCOSSQD (:83)

    nbl_printed_fps: int                   # NAVYBLM79RNDED (:69, printed :86)
    vs_printed_fps: int                    # VSRNDED (:71, printed :129)
    ob_printed_deg: float                  # OBRNDED (:128, printed :130)
    energy_density_printed: int            # ENERGYRNDED (:81, printed :87)
    energy_normal_printed: int             # ECSOBRNDED (:83-84, printed :88)
    nbl_nf_printed_fps: int | None         # NBLNFRNDED (:291, 297, printed :94);
                                           # None: "NAVY B.L. (Always Nose-First)" (:93)
    nbl_nf_ratio_printed: float            # NBLRATIO (:96, printed :99)
    vs_nbl_ratio_printed: float            # VSNBLRATIO (:97-98, printed :99)
    energy_nbl_printed_fps: int | None     # VMINRNDED (:304, printed :126); bfpen < 0 only
    energy_nbl_ratio_printed: float | None  # VMINRATRNDED (:124-125, printed :126)
    ex_printed_deg: float | None           # EXRNDED (:309, 327, printed :140)
    df_printed_deg: float | None           # DFRNDED (:326, printed :141)
    vr_printed_fps: int | None             # VRRNDED (:145, printed :146)

    @property
    def regime(self) -> str:
        """Which of the three sentences of M79apclc.bas:108, 114, 122 the
        program prints: ``nose_first_le_45``, ``base_first_gt_45`` or
        ``nose_first_gt_45``."""
        if self.bfpen == 0:
            return "nose_first_le_45"
        if self.bfpen == 1:
            return "base_first_gt_45"
        return "nose_first_gt_45"

    @property
    def regime_text(self) -> str:
        """The sentence itself, verbatim."""
        return _REGIME_TEXT[self.regime]

    @property
    def outcome(self) -> str:
        """``no_penetration``, ``nose_first`` or ``base_first``
        (M79apclc.bas:134, 138, 139)."""
        if not self.penetrated:
            return "no_penetration"
        return "base_first" if self.bfpen == 1 else "nose_first"

    @property
    def outcome_text(self) -> str:
        """The program's sentence for the outcome, verbatim."""
        return _OUTCOME_TEXT[self.outcome]


def _post_impact(a: _Accepted, nbl: float, mprime: float, t1: int, t2: float) -> M79PostImpact:
    """Port of M79apclc.bas:69-146, the part of the main program that follows
    the ballistic limit."""
    nbl_tmp = _sng(nbl + 0.5)                                       # :69
    nbl_rnded = _int(nbl_tmp)
    vs_tmp = _sng(a.vs + 0.5)                                       # :71
    vs_rnded = _int(vs_tmp)

    nblnf, nblnf_rnded = _nose_first_limit(                         # :72
        a.tslashd, a.ob, t1, t2, mprime, nbl, nbl_rnded)
    bfpen = _penetration_regime(a.ob, vs_rnded, nbl_rnded, nblnf_rnded)  # :75-77

    energy_density = _sng(                                          # :80
        _S_HALF_OVER_G * a.wt * math.pow(nbl, 2.0)
        / (_D_PI * a.ta * math.pow(a.d / 2, 2.0))
    )
    energy_tmp = _sng(energy_density + 0.5)                         # :81
    energy_rnded = _int(energy_tmp)
    energy_cos_sqd = _sng(energy_density * a.csobsqd)               # :83
    ec_tmp = _sng(energy_cos_sqd + 0.5)
    ecsob_rnded = _int(ec_tmp)                                      # :84

    nbl_ratio = _ratio_as_printed(nblnf_rnded, nbl_rnded)           # :96
    vs_nbl_ratio = _ratio_as_printed(vs_rnded, nbl_rnded)           # :97-98

    vmin = nbl                                                      # :103
    vmin_rnded = nbl_rnded
    vmin_ratio: float | None = None
    if bfpen < 0:                                                   # :104, 112
        vmin, vmin_rnded = _energy_limit(a.ob, a.obrad, a.csob, nbl)  # :121
        vmin_ratio = _ratio_as_printed(vmin_rnded, nbl_rnded)       # :124-125
    vmin_reported = vmin

    ob_tmp = _sng(10 * a.ob + 0.5)                                  # :128
    ob_rnded = _sng(_int(ob_tmp) / 10)

    penetrated = not vs_rnded < nbl_rnded                           # :134
    ex = df = vr = _NAN
    ex_printed: float | None = None
    df_printed: float | None = None
    vr_printed: int | None = None
    if penetrated:
        ex, ex_rnded, df, df_rnded, dfrad = _exit_and_deflection(   # :137
            a.ob, a.obrad, a.csob, a.vs, vmin, bfpen)
        if a.vs < vmin:                                             # :144
            vmin = a.vs
        vsvmin = _sng(math.pow(a.vs, 2.0) - math.pow(vmin, 2.0))    # :145
        vr = _sng(math.cos(dfrad) * math.sqrt(vsvmin))
        vr_tmp = _sng(vr + 0.5)
        vr_printed = _int(vr_tmp)
        ex_printed = _print_single(ex_rnded)
        df_printed = _print_single(df_rnded)
        if ex < 0:
            # One SINGLE step of rounding below the exact 0; printed as 0.
            ex = 0.0

    return M79PostImpact(
        nbl_fps=nbl,
        nbl_nf_fps=nblnf,
        vmin_fps=vmin_reported,
        bfpen=bfpen,
        penetrated=penetrated,
        ex_deg=ex,
        df_deg=df,
        vr_fps=vr,
        energy_density_ft_lbs_in3=energy_density,
        energy_normal_ft_lbs_in3=energy_cos_sqd,
        nbl_printed_fps=nbl_rnded,
        vs_printed_fps=vs_rnded,
        ob_printed_deg=_print_single(ob_rnded),
        energy_density_printed=energy_rnded,
        energy_normal_printed=ecsob_rnded,
        nbl_nf_printed_fps=None if bfpen in (0, -1) else nblnf_rnded,  # :93
        nbl_nf_ratio_printed=nbl_ratio,
        vs_nbl_ratio_printed=vs_nbl_ratio,
        energy_nbl_printed_fps=vmin_rnded if bfpen < 0 else None,
        energy_nbl_ratio_printed=vmin_ratio,
        ex_printed_deg=ex_printed,
        df_printed_deg=df_printed,
        vr_printed_fps=vr_printed,
    )


@dataclass(frozen=True, slots=True)
class M79Run:
    """One complete run of M79apclc.bas: the accepted inputs as the program
    stores them, the ballistic-limit chain, and `post` for what follows."""

    diameter_in: float          # D
    weight_lb: float            # WT
    thickness_in: float         # TA, after M79apclc.bas:37
    quality_factor: float       # QA
    obliquity_deg: float        # OB, after M79apclc.bas:47
    striking_velocity_fps: float  # VS
    pct_elongation: float       # PE
    t_over_d: float             # TSLASHD (:50)
    proj_density: float         # PROJDENSITY (:30)
    scale_factor: float         # SCALEFACTOR (:30)
    thickness_row: int          # N (:193), 1..11
    num: float                  # NUM (:194)
    texp: float                 # TEXP (:194)
    greens_j: float             # J (:199)
    m_prime: float              # MPRIME (:207, 217)
    m_obliquity: float          # MOBLIQUITY (:219)
    elongation_factor: float    # the multiplier of :68; 1.0 when the line does not apply
    nbl_fps: float              # NAVYBLM79 (:66, 68)
    post: M79PostImpact

    def printout(self) -> dict[str, object]:
        """Every number (and choice of sentence) M79apclc.exe prints for this
        run, in print order, keyed the way the stored EXE corpus is.

        Whole numbers are ints, other numbers the 7-significant-digit decimal
        the program prints, None where it prints no number.
        """
        p = self.post
        t_max, t_min = m79apclc_thickness_limits(self.diameter_in)
        return {
            "max_thickness_in": t_max,                              # :32
            "min_thickness_in": t_min,                              # :33
            "t_over_d": _print_single(_sng(self.thickness_in / self.diameter_in)),  # :38
            "nbl_fps": p.nbl_printed_fps,                           # :86
            "energy_density": p.energy_density_printed,             # :87
            "energy_normal": p.energy_normal_printed,               # :88
            "nbl_nf_fps": p.nbl_nf_printed_fps,                     # :93-94
            "nbl_nf_ratio": p.nbl_nf_ratio_printed,                 # :99
            "vs_nbl_ratio": p.vs_nbl_ratio_printed,                 # :99
            "regime": p.regime,                                     # :108, 114, 122
            "energy_nbl_fps": p.energy_nbl_printed_fps,             # :126
            "energy_nbl_ratio": p.energy_nbl_ratio_printed,         # :126
            "vs_fps": p.vs_printed_fps,                             # :129
            "ob_deg": p.ob_printed_deg,                             # :130
            "outcome": p.outcome,                                   # :134, 138, 139
            "ex_deg": p.ex_printed_deg,                             # :140
            "df_deg": p.df_printed_deg,                             # :141
            "vr_fps": p.vr_printed_fps,                             # :146
        }


def _ballistic_limit(a: _Accepted) -> tuple[float, dict[str, float]]:
    """Port of M79apclc.bas:30 and 63-68: NAVYBLM79.

    NAVYBLM79 = NUM * J * MOBLIQUITY * SCALEFACTOR * (QA * TSLASHD) ^ TEXP
    / PROJDENSITY ^ .5, then for PE < 25 and D > 8 times
    1 - (1 - SQR(PE / 25)) * (D - 8) / 8.

    The plate quality factor enters only here: the thickness row, the
    Green's function and M' are all taken on the plate's actual T/D
    (M79apclc.bas:50 says so).
    """
    proj_density = _sng(a.wt / math.pow(a.d, 3.0))                  # :30
    logtmp = _sng(a.d / 3.0)
    scale_factor = _sng(math.pow(1 - _S_04 * math.log(logtmp), 0.5))
    mprime, mobliquity, t1, t2 = _obliquity_multiplier(a.ob, a.tslashd, a.csob)  # :63
    n, num, texp, j = _thickness_coefficients(a.tslashd, a.ta, a.d)  # :64
    nbl = _sng(                                                     # :66
        num * j * mobliquity * scale_factor
        * math.pow(a.qa * a.tslashd, texp) / math.pow(proj_density, 0.5)
    )
    elongation_factor = 1.0
    if a.pe < 25 and a.d > 8:                                       # :68
        elongation_factor = 1 - (1 - math.sqrt(a.pe / 25)) * (a.d - 8) / 8
        nbl = _sng(nbl * elongation_factor)
    return nbl, {
        "proj_density": proj_density, "scale_factor": scale_factor,
        "mprime": mprime, "mobliquity": mobliquity, "t1": t1, "t2": t2,
        "n": n, "num": num, "texp": texp, "j": j,
        "elongation_factor": elongation_factor,
    }


def m79apclc_run(
    *,
    diameter_in: float,
    weight_lb: float,
    plate_thickness_in: float,
    plate_quality_factor: float,
    obliquity_deg: float,
    striking_velocity_fps: float,
    pct_elongation: float,
) -> M79Run:
    """One run of M79apclc.bas, its seven answers in the program's own order.

    Port of the main program, M79apclc.bas:22-146. Raises `M79InputRejected`
    for an answer the program would ask for again. Arithmetic the program
    itself cannot carry in a SINGLE (far outside any real plate or shell)
    raises ArithmeticError or ValueError.
    """
    a = _accept_inputs(
        diameter_in, weight_lb, plate_thickness_in, plate_quality_factor,
        obliquity_deg, striking_velocity_fps, pct_elongation,
    )
    nbl, c = _ballistic_limit(a)
    post = _post_impact(a, nbl, c["mprime"], int(c["t1"]), c["t2"])
    return M79Run(
        diameter_in=a.d,
        weight_lb=a.wt,
        thickness_in=a.ta,
        quality_factor=a.qa,
        obliquity_deg=a.ob,
        striking_velocity_fps=a.vs,
        pct_elongation=a.pe,
        t_over_d=a.tslashd,
        proj_density=c["proj_density"],
        scale_factor=c["scale_factor"],
        thickness_row=int(c["n"]),
        num=c["num"],
        texp=c["texp"],
        greens_j=c["j"],
        m_prime=c["mprime"],
        m_obliquity=c["mobliquity"],
        elongation_factor=c["elongation_factor"],
        nbl_fps=nbl,
        post=post,
    )


def m79apclc_navy_ballistic_limit(
    plate_thickness_in: float,
    diameter_in: float,
    weight_lb: float,
    obliquity_deg: float,
    plate_quality_factor: float,
    pct_elongation: float,
) -> float:
    """Navy Ballistic Limit in feet/second: the program's NAVYBLM79.

    Port of M79apclc.bas:22-68 without the striking-velocity question, which
    the limit does not depend on. The value is the SINGLE the program holds;
    the program prints it rounded to the whole foot/second
    (`M79PostImpact.nbl_printed_fps`).

    Inputs: T and D in inches with .001 <= T/D <= 6.00001 as the program
    tests it, total projectile weight in pounds, obliquity 0 to 80 degrees
    from the plate normal, plate quality factor (1.00 for U.S. STS / Class
    B), percent elongation of 10 or more (25 for STS).

    Raises `M79InputRejected` (a ValueError) for an input the program would
    ask for again.
    """
    a = _accept_inputs(
        diameter_in, weight_lb, plate_thickness_in, plate_quality_factor,
        obliquity_deg, None, pct_elongation,
    )
    return _ballistic_limit(a)[0]


def compute_m79_post_impact(
    *,
    nbl_fps: float,
    plate_thickness_in: float,
    diameter_in: float,
    weight_lb: float,
    obliquity_deg: float,
    striking_velocity_fps: float,
) -> M79PostImpact:
    """What M79apclc.bas does after the ballistic limit, for a given limit.

    Port of M79apclc.bas:69-146 with `nbl_fps` standing for NAVYBLM79 (stored
    in a SINGLE like the program's own). The plate quality and percent
    elongation act only through that limit. Use `m79apclc_run` to get the
    limit and this record together.
    """
    a = _accept_inputs(
        diameter_in, weight_lb, plate_thickness_in, None,
        obliquity_deg, striking_velocity_fps, None,
    )
    mprime, _, t1, t2 = _obliquity_multiplier(a.ob, a.tslashd, a.csob)
    return _post_impact(a, _sng(nbl_fps), mprime, t1, t2)


# ---------------------------------------------------------------------------
# M79lprnt.bas — one row of the printed table
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class M79lprntRow:
    """One row of the table M79lprnt.bas prints (M79lprnt.bas:93-112).

    M79lprnt is a separate program with its own constants (g = 32.185,
    pi = 3.141592654 for the energies, OB / 57.29578 for the angle), so its
    numbers are not those of M79apclc.bas to the last digit: its ENERGY
    column is larger by 1 part in 32,000. The columns are reported as that
    program computes and prints them.

    `nf_columns_printed` is the program's own test (M79lprnt.bas:108-109): the
    three nose-first columns are printed only when the rounded nose-first
    limit differs from the rounded ballistic limit; otherwise it prints
    ``=NBL``, ``=ENRGY`` and ``=ECSOB^2`` and the ``*_nf_*printed`` fields
    are None.

    The two ``*_normal_ft_lbs_in3`` values are the products with COSSQD that
    the program forms inside M79lprnt.bas:102 and 104; it stores them only
    with .5 already added, so they are not variables of the listing.
    """

    thickness_in: float                # TA (M79lprnt.bas:56), after :36-37
    t_over_d: float                    # TSLASHD (:93)
    nbl_fps: float                     # NAVYBL (:132, 134)
    nbl_nf_fps: float                  # NBLNF (:235, 241)
    energy_density_ft_lbs_in3: float   # ENERGYDENSITY (:101)
    energy_normal_ft_lbs_in3: float    # ENERGYDENSITY * COSSQD (:102)
    energy_nf_ft_lbs_in3: float        # ENDENNF (:103)
    energy_nf_normal_ft_lbs_in3: float  # ENDENNF * COSSQD (:104)
    nbl_over_3500: bool                # Z = -1 (:133): "NBL > 3500:  TERMINATING RUN!"

    thickness_printed_in: float        # TRNDED (:94, printed :106)
    t_over_d_printed: float            # TSLASHDRNDED (:93, printed :106)
    nbl_printed_fps: int               # NAVYBLRNDED (:96, printed :107)
    energy_density_printed: int        # ENERGYRNDED (:101, printed :107)
    energy_normal_printed: int         # ENERGYCOSRNDED (:102, printed :107)
    nf_columns_printed: bool           # NBLDIFF > .1 (:108-109)
    nbl_nf_printed_fps: int | None     # NBLNFRNDED (:98, printed :108)
    energy_nf_printed: int | None      # ENRGNFRNDED (:103, printed :110)
    energy_nf_normal_printed: int | None  # ENRGNFCOSRNDED (:104, printed :111)

    def printout(self) -> dict[str, object]:
        """The row as M79lprnt.exe prints it, keyed like the stored corpus."""
        return {
            "thickness_in": self.thickness_printed_in,
            "t_over_d": self.t_over_d_printed,
            "nbl_fps": self.nbl_printed_fps,
            "energy_density": self.energy_density_printed,
            "energy_normal": self.energy_normal_printed,
            "nbl_nf_fps": self.nbl_nf_printed_fps,
            "energy_nf": self.energy_nf_printed,
            "energy_nf_normal": self.energy_nf_normal_printed,
            "nbl_over_3500": self.nbl_over_3500,
        }


def m79lprnt_row(
    *,
    diameter_in: float,
    weight_lb: float,
    plate_thickness_in: float,
    plate_quality_factor: float,
    pct_elongation: float,
    obliquity_deg: float,
) -> M79lprntRow:
    """The first table row of a M79lprnt.bas run whose minimum plate
    thickness is `plate_thickness_in`.

    Port of M79lprnt.bas:27-57 (answers, for one thickness), 93-104 (the
    row) with its subroutines at :130-135, 150-152, 155-168, 227-228 and
    232-241, and the print tests of :108-112. The loop over thicknesses
    (:113-118) is not ported.

    Differences from M79apclc.bas, all the listing's own: the thickness test
    is on the stored quotient MIND against .0009999# and 6.00001#, and a
    quotient below .001 is raised to .001 caliber (:35-37); OB of 80 or more
    becomes 79.9999 (:56); OBRAD = OB / 57.29578 (:57); the Green's-function
    angle uses the SINGLE 3.141593 (:152); the table indexes are INT of an
    expression, not of a stored SINGLE (:158, 162, 164); ``+ .5`` is added
    before the product with COSSQD is stored (:102, 104).

    Raises `M79InputRejected` for an answer the program would ask for again,
    and for the one combination it cannot be given at all: a plate under
    .001 caliber with a quality other than 1 or an elongation other than 25
    (see the comment at :39 below).
    """
    d = _sng(diameter_in)                                           # :28
    if not d > 0:
        raise M79InputRejected("D", 28, "M79LPRNT needs a projectile diameter above zero")
    wt = _sng(weight_lb)                                            # :30
    if not wt > 0:
        raise M79InputRejected("WT", 30, "M79LPRNT needs a projectile weight above zero")
    proj_density = _sng(wt / math.pow(d, 3.0))                      # :31
    logtemp = _sng(d / 3.0)
    scale_factor = _sng(math.pow(1 - _S_04 * math.log(logtemp), 0.5))

    mint = _sng(plate_thickness_in)                                 # :35
    mind = _sng(mint / d)
    if not (mind >= _L_D_0009999 and mind <= _D_6_00001):
        raise M79InputRejected(
            "MINT", 35,
            "M79LPRNT does not accept this plate thickness and asks for it "
            f"again (M79lprnt.bas:35): T/D = {mind:.9g}; it takes .0009999 "
            "to 6.00001 calibers",
        )
    if mind >= 6.0:                                                 # :36
        mint = _sng(_S_5_99999 * d)
    if mind < _S_001:                                               # :37
        mint = _sng(_S_001 * d)
    # The same thickness given as the maximum (:39). If the minimum was
    # raised above it at :37 the program jumps to :48 without asking for the
    # plate quality or the elongation, which keep their start-up 1 and 25.
    if _sng(plate_thickness_in) < mint and not (
        plate_quality_factor == 1 and pct_elongation == 25
    ):
        raise M79InputRejected(
            "MAXT", 39,
            "M79LPRNT raises a thickness under .001 caliber to .001 caliber "
            "and then skips its plate-quality and elongation questions "
            "(M79lprnt.bas:37, 39): such a row exists only for QA = 1, PE = 25",
        )

    qa = _sng(plate_quality_factor)                                 # :45
    if not qa > 0:
        raise M79InputRejected("QA", 45, "M79LPRNT needs a plate quality factor above zero")
    pe = _sng(pct_elongation)                                       # :47
    if not pe >= 10:
        raise M79InputRejected("PE", 47, "M79LPRNT takes a percent elongation of 10 or more")
    if pe >= 25 or d <= 8:  # noqa: SIM108 — one branch per listing line (:48, :49)
        nblmod = 1.0
    else:
        nblmod = _sng(1 - (1 - math.sqrt(pe / 25)) * (d - 8) / 8)
    ob = _sng(obliquity_deg)                                        # :51
    if not (ob >= 0 and ob <= 80.0):
        raise M79InputRejected(
            "OB", 51, "M79LPRNT takes obliquities of 0 to 80 degrees from the normal")

    ta = mint                                                       # :56
    if ob >= 80.0:
        ob = _S_79_9999
    obrad = _sng(ob / _S_57_29578)                                  # :57
    csob = _sng(math.cos(obrad))
    cossqd = _sng(math.pow(csob, 2.0))

    tslashd = _sng(ta / d)                                          # :93
    tqaslashd = _sng(qa * tslashd)
    tsldtmp = _sng(tslashd * 10000 + 0.5)
    tslashd_rnded = _sng(_int(tsldtmp) / 10000)
    tatmp = _sng(ta * 10000 + 0.5)                                  # :94
    t_rnded = _sng(_int(tatmp) / 10000)

    # :95 -> :130 -> :155-168 (obliquity multiplier), :227-228
    t1 = 0
    t2 = 0.0
    if ob >= 45.0:                                                  # :155
        c1 = _int((ob - 45.0) / 2.5)                                # :162
        c2 = _sng(((ob - 45.0) - 2.5 * c1) / 2.5)
        tslashdpr = tslashd                                         # :163
        if tslashd > _S_899:
            tslashdpr = _S_899
        t1 = _int(tslashdpr / _S_05)                                # :164
        t2 = _sng((tslashdpr - _S_05 * t1) / _S_05)
        row0 = _MPTABLE_S[c1]                                       # :165, 227-228
        mp0 = _sng(row0[t1] + t2 * (row0[t1 + 1] - row0[t1]))
        row1 = _MPTABLE_S[c1 + 1]                                   # :166, 227-228
        mp1 = _sng(row1[t1] + t2 * (row1[t1 + 1] - row1[t1]))
        mprime = _sng(mp0 + c2 * (mp1 - mp0))                       # :167
    else:
        i1 = _int(ob / 2.5)                                         # :158
        i2 = _sng((ob - 2.5 * i1) / 2.5)
        mprime = _sng(                                              # :159
            _MPLTBITE_S[i1] + i2 * (_MPLTBITE_S[i1 + 1] - _MPLTBITE_S[i1])
        )
    mobliquity = _sng(mprime / csob)                                # :168

    # :131 -> :150-152 (thickness row and Green's function)
    n = _thickness_row(tslashd)                                     # :150-151
    num = _NC_S[n]
    texp = _TCOEF_S[n]
    jca = _JA_S[n]
    j = 1.0                                                         # :152
    if jca != 0:
        jdeg = _sng(_JB_S[n] * (ta / d) - _JC_S[n])
        jrad = _sng(jdeg * _L_S_PI / 180.0)
        jsin = _sng(math.sin(jrad))
        if not jsin <= 0:
            j = _sng(1.0 + jca * jsin)

    nbl = _sng(                                                     # :132
        nblmod * num * j * mobliquity * scale_factor
        * math.pow(tqaslashd, texp) / math.pow(proj_density, 0.5)
    )
    over_3500 = nbl > 3500                                          # :133
    nbltmp = _sng(nbl + 0.5)                                        # :96
    nbl_rnded = _int(nbltmp)

    # :97 -> :232-241 (nose-first limit)
    if (
        (tslashd > _S_1 and tslashd < 0.25 and ob > 65)             # :232
        or (tslashd <= _S_1 and ob > 67.5)                          # :233
    ):
        mprnf0 = _MPNF_S[t1]                                        # :238
        mprnf1 = _MPNF_S[t1 + 1]
        mprimemax = _sng(mprnf0 + t2 * (mprnf1 - mprnf0))           # :239
        mprimenf = _sng(mprimemax - (mprimemax - mprime) * (tslashd / 0.25))  # :240
        nblnf = _sng((mprimenf / mprime) * nbl)                     # :241
    else:
        nblnf = nbl                                                 # :235
    nblnftmp = _sng(nblnf + 0.5)                                    # :98
    nblnf_rnded = _int(nblnftmp)

    hole = _L_D_PI * ta * math.pow(d / 2, 2.0)
    energy = _sng(_L_S_HALF_OVER_G * wt * math.pow(nbl, 2.0) / hole)  # :101
    energy_rnded = _int(energy + 0.5)
    endencsqd = _sng(energy * cossqd + 0.5)                         # :102
    energy_cos_rnded = _int(endencsqd)
    endennf = _sng(_L_S_HALF_OVER_G * wt * math.pow(nblnf, 2.0) / hole)  # :103
    enrgnf_rnded = _int(endennf + 0.5)
    endennfcsqd = _sng(endennf * cossqd + 0.5)                      # :104
    enrgnf_cos_rnded = _int(endennfcsqd)

    nf_columns = abs(nblnf_rnded - nbl_rnded) > 0.1                 # :108-109

    return M79lprntRow(
        thickness_in=ta,
        t_over_d=tslashd,
        nbl_fps=nbl,
        nbl_nf_fps=nblnf,
        energy_density_ft_lbs_in3=energy,
        energy_normal_ft_lbs_in3=_sng(energy * cossqd),
        energy_nf_ft_lbs_in3=endennf,
        energy_nf_normal_ft_lbs_in3=_sng(endennf * cossqd),
        nbl_over_3500=over_3500,
        thickness_printed_in=_print_single(t_rnded),
        t_over_d_printed=_print_single(tslashd_rnded),
        nbl_printed_fps=nbl_rnded,
        energy_density_printed=energy_rnded,
        energy_normal_printed=energy_cos_rnded,
        nf_columns_printed=nf_columns,
        nbl_nf_printed_fps=nblnf_rnded if nf_columns else None,
        energy_nf_printed=enrgnf_rnded if nf_columns else None,
        energy_nf_normal_printed=enrgnf_cos_rnded if nf_columns else None,
    )


# ---------------------------------------------------------------------------
# Kernel adapter
# ---------------------------------------------------------------------------

# The obliquity band of the kernel's own bracket (see calc/uncertainty.py).
_OB_BAND_DEG = 2.5
_OB_MAX_DEG = 80.0   # M79apclc.bas:46

#: What the program says it computes: its title lines (M79apclc.bas:3-4) and
#: its opening notes (M79apclc.bas:13-14), quoted with the line breaks and
#: indentation of the PRINT statements closed up.
PROGRAM_SCOPE = (
    'M79APCLC is for "PROJECTILES LIKE WWII U.S. ARMY 3-INCH M79 AP SHOT" and '
    '"assumes no projectile damage ever occurs. The projectile has no AP cap, '
    'hood, or windscreen, and no explosive filler cavity, only a tracer" '
    "(M79apclc.bas:3-4, 13-14)"
)

#: How far the program is from MEASURED limits in the use this application
#: makes of it most often, a capped naval shell on homogeneous plate. The 46
#: limits are Hershey's Naval Proving Ground index cards as collated by Okun
#: (Docs/test_validation_data/bhnFormulaVsNBLResults.csv: U.S. 12-, 14-, 16-
#: and 18-in capped AP against Class B / STS of 0.37 to 1.34 calibers), each
#: run as the application would run it (total weight, QA = 1.00, PE = 25).
#: tests/test_m79apclc_real_world_validation.py recomputes every figure in
#: this sentence and fails if it goes stale.
CAPPED_NAVY_AP_COMPARISON = (
    "On 46 measured limits of capped U.S. Navy AP (12 to 18 in) against "
    "Class B plate, this program's limit was a median 6.6 % BELOW the "
    "measured one at 0-36° obliquity (36 limits, -12.8 % to +2.9 %) and a "
    "median 11.2 % ABOVE it at 50-65° (10 limits, -2.8 % to +20.7 %)."
)

_CAPPED_TYPES = frozenset({ShellType.APC, ShellType.APCBC, ShellType.SAPC})
_BALLISTIC_CAP_TYPES = frozenset({ShellType.APCBC, ShellType.SAPBC, ShellType.CPBC})
_FILLED_TYPES = frozenset({
    ShellType.SAP, ShellType.SAPC, ShellType.SAPBC, ShellType.CPBC,
    ShellType.COMMON, ShellType.HE, ShellType.HC, ShellType.AAC,
})


def scope_departures(shell: Shell) -> list[str]:
    """What the shell RECORD says it has that the program's projectile does
    not (M79apclc.bas:13-14: no AP cap, hood or windscreen, no filler cavity).

    Only recorded facts are listed: the cap, windscreen and burster fields,
    and where a field is silent, what the shell's type designation itself
    states (an APC shell is capped; an HE shell is filled). An empty list
    means the record shows nothing the program does not model - not that the
    shell is known to be a solid shot.
    """
    found: list[str] = []
    if shell.cap_type is CapType.SOFT:
        # The registry's `soft` stands for a soft AP cap and also for a hood
        # or ballistic-cap-only nose (a shell with no AP cap proper).
        found.append("a soft AP cap or hood")
    elif shell.cap_type is CapType.HARD:
        found.append("a hard AP cap")
    elif shell.type in _CAPPED_TYPES:
        found.append(f"an AP cap (shell type {shell.type.value})")
    if shell.windscreen:
        found.append("a windscreen")
    elif shell.type in _BALLISTIC_CAP_TYPES:
        found.append(f"a ballistic cap (shell type {shell.type.value})")
    if shell.burster_lb:
        found.append(f"a {shell.burster_lb:g} lb burster")
    elif shell.type in _FILLED_TYPES:
        found.append(f"an explosive filler (shell type {shell.type.value})")
    return found


def scope_warning(shell: Shell) -> str:
    """The caution shown when the shell is not the program's projectile, or
    "" when its record shows no departure. The numbers are not changed: the
    program asks only for a diameter and a total weight (M79apclc.bas:22-29)
    and computes the same for any projectile of that size and weight."""
    found = scope_departures(shell)
    if not found:
        return ""
    listed = found[0] if len(found) == 1 else ", ".join(found[:-1]) + " and " + found[-1]
    return (
        f"{PROGRAM_SCOPE}. {shell.id} is recorded with {listed}; the program "
        "is given only its diameter and total weight and computes as for a "
        f"solid shot of that size and weight. {CAPPED_NAVY_AP_COMPARISON}"
    )


class M79APCLCKernel(PenetrationKernel):
    """Okun M79APCLC kernel (homogeneous ductile armor only).

    The shot is mapped onto the program's seven answers as: D = projectile
    diameter, WT = TOTAL projectile weight (the program's own question),
    TA = actual plate thickness, QA = the armor's M79APCLC plate quality
    factor at that thickness, OB = net obliquity from the normal, VS =
    striking velocity, PE = the armor's percent elongation.

    Applicability is WARN for every shell whose record shows an AP cap, a
    windscreen or a filler: the program computes (it asks only for a
    diameter and a weight) but says of itself that it models none of them
    (`PROGRAM_SCOPE`, `scope_warning`).
    """

    name = "m79apclc"
    primary_target_class = "homogeneous"

    # -- inputs ------------------------------------------------------------

    @staticmethod
    def _quality_and_elongation(inputs: ShotInputs) -> tuple[float, float]:
        """QA and PE (in percent) for the shot's armor. Raises ValueError if
        the armor carries no usable M79APCLC quality."""
        block = inputs.armor.pqf_m79apclc
        if block is None:
            raise ValueError(f"armor {inputs.armor.id!r} has no pqf_m79apclc block")
        qa = pqf_apply(inputs.plate_thickness_in, block)
        # The model stores a fraction (0.25); the program asks for percent.
        return qa, inputs.armor.pct_elongation * 100.0

    def applicable(self, inputs: ShotInputs) -> ApplicabilityNote:
        if not is_homogeneous(inputs.armor):
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"M79APCLC is for homogeneous ductile plate only; "
                f"armor {inputs.armor.id!r} is type {inputs.armor.type.value}",
            )
        block = inputs.armor.pqf_m79apclc
        if block is None:
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"armor {inputs.armor.id!r} has no pqf_m79apclc block",
            )
        if not block.is_sourced:
            return ApplicabilityNote(
                Applicability.REFUSE,
                unsourced_pqf_reason(inputs.armor)
                or f"armor {inputs.armor.id!r} has no documented plate quality",
            )
        try:
            qa, pe_pct = self._quality_and_elongation(inputs)
            _accept_inputs(
                inputs.projectile_diameter_in, inputs.projectile_weight_lb,
                inputs.plate_thickness_in, qa, inputs.obliquity_deg,
                inputs.striking_velocity_fps, pe_pct,
            )
        except M79InputRejected as exc:
            message = str(exc)
            if "asks for it again" not in message:
                message += (
                    " — the original program asks for this answer again "
                    f"(M79apclc.bas:{exc.bas_line})"
                )
            return ApplicabilityNote(Applicability.REFUSE, message)
        except (ArithmeticError, ValueError, TypeError) as exc:
            return ApplicabilityNote(
                Applicability.REFUSE, f"M79APCLC cannot take these inputs: {exc}")
        warning = scope_warning(inputs.shell)
        if warning:
            return ApplicabilityNote(Applicability.WARN, warning)
        return ApplicabilityNote(Applicability.OK, "")

    def with_neighbor_quality(
        self, inputs: ShotInputs, neighbor: Armor,
    ) -> tuple[PenetrationKernel, ShotInputs] | str:
        """The same plate with `neighbor`'s documented quality factor.

        Only the M79APCLC plate-quality block is borrowed: the plate keeps
        its own percent elongation (PE is a property of the plate, and
        M79apclc.bas:68 uses it), thickness and everything else.
        """
        if not is_homogeneous(neighbor):
            return (
                f"neighbor {neighbor.id!r} is {neighbor.type.value} armor; "
                "M79APCLC needs a homogeneous neighbor"
            )
        block = neighbor.pqf_m79apclc
        if block is None or not block.is_sourced:
            return f"neighbor {neighbor.id!r} has no sourced pqf_m79apclc"
        plate = inputs.armor.model_copy(update={"pqf_m79apclc": block})
        return self, replace(inputs, armor=plate)

    # -- the program -------------------------------------------------------

    def run(self, inputs: ShotInputs) -> M79Run:
        """The M79apclc.bas run for this shot (see `m79apclc_run`).

        Raises as `m79apclc_run` does; `compute` turns those into refusals.
        """
        qa, pe_pct = self._quality_and_elongation(inputs)
        return m79apclc_run(
            diameter_in=inputs.projectile_diameter_in,
            weight_lb=inputs.projectile_weight_lb,
            plate_thickness_in=inputs.plate_thickness_in,
            plate_quality_factor=qa,
            obliquity_deg=inputs.obliquity_deg,
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_elongation=pe_pct,
        )

    def table_row(self, inputs: ShotInputs) -> M79lprntRow | None:
        """The M79lprnt.bas table row for this shot, or None where that
        program would not take the same answers (its thickness test differs
        from M79apclc's within a hair of 6.00001 calibers)."""
        try:
            qa, pe_pct = self._quality_and_elongation(inputs)
            return m79lprnt_row(
                diameter_in=inputs.projectile_diameter_in,
                weight_lb=inputs.projectile_weight_lb,
                plate_thickness_in=inputs.plate_thickness_in,
                plate_quality_factor=qa,
                pct_elongation=pe_pct,
                obliquity_deg=inputs.obliquity_deg,
            )
        except (ArithmeticError, ValueError, TypeError):
            return None

    def _refuse(self, inputs: ShotInputs, note: ApplicabilityNote) -> Result:
        return refused_result(
            self.name, inputs.striking_velocity_fps, note,
            citations=[_CITATION_M79APCLC],
            obliquity_breakdown=inputs.obliquity_breakdown,
        )

    def compute(self, inputs: ShotInputs) -> Result:
        applicability = self.applicable(inputs)
        if applicability.level is Applicability.REFUSE:
            return self._refuse(inputs, applicability)
        try:
            run = self.run(inputs)
            bracket = self._bracket(inputs, run)
        except (ArithmeticError, ValueError, TypeError) as exc:
            # Numbers no SINGLE can hold (or a NaN reaching INT): the
            # original prints 1.#INF / -1.#IND there, nothing usable.
            return self._refuse(inputs, ApplicabilityNote(
                Applicability.REFUSE,
                "M79APCLC's single-precision arithmetic gives no finite "
                f"result for these inputs ({type(exc).__name__}: {exc})",
            ))
        row = self.table_row(inputs)
        post = run.post
        nbl = run.nbl_fps

        notes = [
            "M79APCLC computes the Navy Ballistic Limit only; it has no "
            "holing limit (HBL is not modelled by this program).",
            "Numbers are those of M79apclc.exe: single-precision arithmetic, "
            "velocities and energies printed to the whole unit, angles to 0.1°.",
        ]
        if run.elongation_factor != 1.0:
            notes.append(
                f"Percent-elongation scaling applied (M79apclc.bas:68): factor "
                f"{run.elongation_factor:.4f} (D = {run.diameter_in:g} in, "
                f"PE = {run.pct_elongation:g}%)"
            )
        if run.thickness_in != _sng(inputs.plate_thickness_in):
            notes.append(
                f"Plate thickness taken as 5.99999 calibers = {run.thickness_in:g} in "
                "(M79apclc.bas:37 keeps it below the 6-caliber table edge)."
            )
        if run.obliquity_deg != _sng(inputs.obliquity_deg):
            notes.append("Obliquity of 80° taken as 79.9999° (M79apclc.bas:47).")
        notes.append(post.regime_text)
        if post.nbl_nf_printed_fps is None:
            notes.append("Navy B.L. (Nose-First Penetration) = NAVY B.L. (Always Nose-First)")
        else:
            notes.append(
                f"Navy B.L. (Nose-First Penetration) = {post.nbl_nf_printed_fps} feet/second")
        if post.energy_nbl_printed_fps is not None:
            notes.append(
                f"ENERGY NBL = {post.energy_nbl_printed_fps} feet/second "
                f"(ratio to the true NBL {post.energy_nbl_ratio_printed:g})"
            )
        notes.append(post.outcome_text)
        if post.penetrated:
            notes.append(
                f"Exit Angle (EX) = {post.ex_printed_deg:g}°, Deflection Angle "
                f"(OB - EX) = {post.df_printed_deg:g}°, Remaining Velocity (VR) = "
                f"{post.vr_printed_fps} feet/second"
            )
        notes.append(
            f"Energy/Unit Hole Volume = {post.energy_density_printed} ft-lbs/in^3; "
            f"Energy Density X COS(OB)^2 = {post.energy_normal_printed} ft-lbs/in^3"
        )
        if bracket.incomplete_reason:
            notes.append(
                "Obliquity bracket is INCOMPLETE — " + bracket.incomplete_reason)

        def _num(value: float | int | None) -> float:
            return _NAN if value is None else float(value)

        intermediates: dict[str, float] = {
            "QA": run.quality_factor,
            "PE_pct": run.pct_elongation,
            "T_over_D": run.t_over_d,
            "W_over_D3": run.proj_density,
            "scale_factor": run.scale_factor,
            "scale_penalty": run.elongation_factor,
            "thickness_row": float(run.thickness_row),
            "greens_J": run.greens_j,
            "M_prime": run.m_prime,
            "M_obliquity": run.m_obliquity,
            # The program's SINGLE values. NaN = "UNDEFINED" (no penetration).
            "NBL_NF": post.nbl_nf_fps,
            "VMIN": post.vmin_fps,
            "BFPEN": float(post.bfpen),
            "PENETRATED": 1.0 if post.penetrated else 0.0,
            "EX": post.ex_deg,
            "DF": post.df_deg,
            "VR": post.vr_fps,
            "EnergyDensity_ft_lbs_in3": post.energy_density_ft_lbs_in3,
            "EnergyNormal_ft_lbs_in3": post.energy_normal_ft_lbs_in3,
            # As M79apclc.exe prints them. NaN = the program prints no number.
            "NBL_printed": float(post.nbl_printed_fps),
            "VS_printed": float(post.vs_printed_fps),
            "OB_printed": post.ob_printed_deg,
            "NBL_NF_printed": _num(post.nbl_nf_printed_fps),
            "NBL_NF_ratio_printed": post.nbl_nf_ratio_printed,
            "VS_NBL_ratio_printed": post.vs_nbl_ratio_printed,
            "EnergyNBL_printed": _num(post.energy_nbl_printed_fps),
            "EnergyNBL_ratio_printed": _num(post.energy_nbl_ratio_printed),
            "EX_printed": _num(post.ex_printed_deg),
            "DF_printed": _num(post.df_printed_deg),
            "VR_printed": _num(post.vr_printed_fps),
            "EnergyDensity_printed": float(post.energy_density_printed),
            "EnergyNormal_printed": float(post.energy_normal_printed),
            # M79lprnt.bas table row (that program's own constants).
            "EnergyNF_ft_lbs_in3": _NAN if row is None else row.energy_nf_ft_lbs_in3,
            "EnergyNFNormal_ft_lbs_in3":
                _NAN if row is None else row.energy_nf_normal_ft_lbs_in3,
            "LPRNT_NF_columns_printed":
                _NAN if row is None else (1.0 if row.nf_columns_printed else 0.0),
            "LPRNT_NBL_printed": _NAN if row is None else float(row.nbl_printed_fps),
            "LPRNT_Energy_printed":
                _NAN if row is None else float(row.energy_density_printed),
            "LPRNT_EnergyNormal_printed":
                _NAN if row is None else float(row.energy_normal_printed),
            "LPRNT_NBL_NF_printed": _NAN if row is None else _num(row.nbl_nf_printed_fps),
            "LPRNT_EnergyNF_printed": _NAN if row is None else _num(row.energy_nf_printed),
            "LPRNT_EnergyNFNormal_printed":
                _NAN if row is None else _num(row.energy_nf_normal_printed),
        }

        return Result(
            kernel=self.name,
            naval_limit_fps=nbl,
            holing_limit_fps=_NAN,
            striking_velocity_fps=inputs.striking_velocity_fps,
            # The program's own "VS/TRUE NBL RATIO" (M79apclc.bas:97-99),
            # taken on the rounded velocities like its verdict.
            pct_nbl_of_strike=100.0 * post.vs_nbl_ratio_printed,
            pct_hbl_of_strike=_NAN,
            bracket=bracket,
            intermediates=intermediates,
            formula_used=(
                "M79APCLC (Okun, M79apclc.bas:66, 68): "
                "NBL = NUM·J·MOBLIQUITY·SCALEFACTOR·(QA·T/D)^TEXP / (W/D³)^.5"
                " [· (1 - (1 - √(PE/25))·(D - 8)/8) if PE < 25 and D > 8]"
            ),
            citations=[_CITATION_M79APCLC],
            applicability=applicability,
            obliquity_breakdown=inputs.obliquity_breakdown,
            notes=notes,
        )

    def _bracket(self, inputs: ShotInputs, run: M79Run) -> ResultBracket:
        """The ballistic limit at OB - 2.5° and OB + 2.5°.

        Below 0° the low side is evaluated at 0° — a negative obliquity is
        the same impact mirrored. Above 80° the program takes no answer
        (M79apclc.bas:46), so that side is left out and the bracket marked
        incomplete rather than evaluated at a different angle.
        """
        def limit(ob: float) -> float:
            return m79apclc_navy_ballistic_limit(
                plate_thickness_in=inputs.plate_thickness_in,
                diameter_in=inputs.projectile_diameter_in,
                weight_lb=inputs.projectile_weight_lb,
                obliquity_deg=ob,
                plate_quality_factor=run.quality_factor,
                pct_elongation=run.pct_elongation,
            )

        values = [run.nbl_fps, limit(max(0.0, inputs.obliquity_deg - _OB_BAND_DEG))]
        incomplete = ""
        high_ob = inputs.obliquity_deg + _OB_BAND_DEG
        if _sng(high_ob) > _OB_MAX_DEG:
            incomplete = (
                f"Ob+{_OB_BAND_DEG:g}° (= {high_ob:.4g}°) is beyond M79APCLC's "
                f"{_OB_MAX_DEG:g}° limit (M79apclc.bas:46); no value on that side"
            )
        else:
            values.append(limit(high_ob))
        return ResultBracket(
            nbl_low_fps=min(values),
            nbl_high_fps=max(values),
            hbl_low_fps=_NAN,
            hbl_high_fps=_NAN,
            incomplete_reason=incomplete,
        )
