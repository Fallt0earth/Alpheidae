"""QuickBASIC numeric-semantics helpers for the FACEHARD port.

FACEHD80.EXE is compiled QuickBASIC 4.5. Three of its habits decide printed
results and are reproduced here rather than "cleaned up":

- A variable without a type suffix is SINGLE precision. An expression is
  evaluated at higher precision and rounded when it is stored, so a stored
  value that is later compared with a threshold, or passed to INT(), can land
  on the other side of an exact tie from the same arithmetic done in double.
  `f32` is that store.
- A numeric literal without `#` is a SINGLE constant: `.67` is
  0.670000016689..., not 0.67.
- There is no ON ERROR handler (FH80MAIN.BAS:7), and the program does take
  SQR of negative energies in some corners. What then happens was
  established by running FACEHD80.EXE under DOSBox-Staging (the project's
  reference environment; tests/dosbox/fh_differential.py):
    * SQR of a negative number does NOT stop the program. It yields a value
      that is not a number.
    * The program stops with "Illegal function call" when such a value is
      next raised to a power with `^`. (Example: plate 2, 6 in, US projectile
      6, 12 in, 870 / 800 lb, 30 degrees, VS 715: `V1 = SQR(KE1 / ...)` at
      FH80MAIN.BAS:1478 with KE1 < 0, then `VSPR ^ 2` at MAIN:1484.)
    * A not-a-number that only reaches a `<` test behaves as if it were
      negative. (Same shot at VS 720-734: `VRPR = SQR(...)` at MAIN:1543 is
      negative, and REMVELPRNT's `IF (VDPLUG < 0)` prints "Projectile
      Remaining Velocity NOT DEFINED".)
    * A division by zero does NOT stop the program either. The quotient is
      infinite, and the program stops with "Overflow" when that value is
      next raised with `^`. (A plate a few thousandths of an inch thick has
      a ballistic limit of 0 ft/sec; DEFLECCALC then computes
      `VRAT = VRATVEL / VRATMIN` with a zero divisor and `VRAT ^ 2` at
      FH80SBM1.BAS:766-767: "Overflow in module FH80SBM1", 165 runs.)
    * Zero times infinity is not a number, which the program prints as
      "-1.#IND" and carries on with. (MODIFYVDF, FH80SBM2.BAS:544,
      `VHTRU = VHTRU * (VLTRUWK/VLTRU)` with VLTRU = 0 and so VHTRU = 0: the
      H1 row reads "=-1.#IND ft/sec", 102 runs. The port does not follow a
      not-a-number through the comparisons that come after it; it raises
      `BasicNotANumber` there.)
  `qb_sqr`, `qb_div` and `qb_pow` reproduce these; callers treat NaN as "not
  defined" where the BAS only compares it.
  Behaviour on period hardware, where the coprocessor's exceptions may be
  trapped differently, has not been established.
"""

from __future__ import annotations

import math
import struct
from decimal import ROUND_HALF_UP, Decimal


class BasicRuntimeError(ArithmeticError):
    """FACEHD80.EXE itself stops with a QuickBASIC run-time error here.

    `kind` is the program's own message: "Illegal function call" or
    "Overflow".
    """

    def __init__(self, message: str, kind: str = "Illegal function call"):
        super().__init__(message)
        self.kind = kind


class BasicNotANumber(ArithmeticError):
    """FACEHD80.EXE does not stop here: it carries on with a value that is
    not a number. The port stops instead of following that value through the
    comparisons the program makes next. What the program goes on to do was
    observed on 198 runs (plates of a few thousandths of an inch): in 102 it prints its
    results with "-1.#IND" in the H1 row, in 96 it reaches a division by the
    same zero limit and stops with "Overflow" before printing anything."""


def f32(x: float) -> float:
    """Round to IEEE-754 single precision (what a QB SINGLE variable holds).
    Not-a-number and infinity pass through.

    A finite value too large for a SINGLE is QuickBASIC's "Overflow" (its
    documented behaviour for an assignment; no FACEHD80 run reaches it with
    inputs the program accepts, so this case is not EXE-checked).
    """
    if x != x:
        return x
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]
    except OverflowError:
        raise BasicRuntimeError(
            "FACEHD80 stops with 'Overflow': a value too large for a "
            f"single-precision variable ({x:.6g})", kind="Overflow") from None


def qb_sqr(x: float) -> float:
    """SQR(x) as FACEHD80 behaves: not-a-number for a negative argument."""
    if x != x or x < 0:
        return float("nan")
    return math.sqrt(x)


def qb_pow(x: float, n: float, where: str) -> float:
    """x ^ n. In FACEHD80 a not-a-number base is "Illegal function call" and
    an infinite one "Overflow" (module docstring)."""
    if x != x:
        raise BasicRuntimeError(
            "FACEHD80 stops here with 'Illegal function call': the square "
            f"root of a negative energy is used at {where}"
        )
    if math.isinf(x):
        raise BasicRuntimeError(
            "FACEHD80 stops here with 'Overflow': a velocity divided by a "
            f"ballistic limit of 0 ft/sec is raised to a power at {where}",
            kind="Overflow",
        )
    return x ** n


def qb_div(a: float, b: float, where: str) -> float:
    """a / b as FACEHD80 computes it. A zero divisor does not stop the
    program: the quotient is infinite (not a number for 0 / 0) and the run
    goes on until that value meets `^` (see `qb_pow`). `where` names the BAS
    statement for the reader; it is not used."""
    if b == 0:
        if a == 0 or a != a:
            return float("nan")
        return math.copysign(math.inf, a) * math.copysign(1.0, b)
    return a / b


# ---------------------------------------------------------------------------
# PRINT / STR$ — how QuickBASIC writes a SINGLE, and how PRINT fills a line
# ---------------------------------------------------------------------------
#
# Used by report.py to reproduce FACEHD80's screens character for character.
# The rules below are QuickBASIC 4.5's documented ones; every one that a
# FACEHD80 results screen can exercise is checked against the EXE's own
# output in tests/test_facehard_report_text.py (every result screen of the
# bulk corpus, and tests/fixtures/facehard/report_text_extra.jsonl.gz, where the
# program was made to print rounding ties, E-notation and numbers at the
# right-hand edge by giving it such backing thicknesses).

_SINGLE_DIGITS = 7          # significant digits PRINT shows for a SINGLE
PRINT_WIDTH = 80            # FACEHD80 runs with WIDTH 80 (FH80MAIN.BAS:117)


def _seven_digits(x: float) -> tuple[str, int]:
    """|x| (a non-zero SINGLE) as `digits`, `exp10` with
    value = d1.d2...dn x 10^exp10, n <= 7, trailing zeros dropped.

    The single's exact binary value is rounded half-up to seven significant
    decimal digits. FACEHD80.EXE agrees wherever it was tried, exact ties
    included: it prints 1234566.5 as 1234567 and 1000000.5 as 1000001 (not
    the even neighbour), and .12345675 — a single just below that decimal —
    as .1234567.
    """
    exact = Decimal(x)
    exp10 = exact.adjusted()
    scaled = exact.scaleb(-exp10).quantize(
        Decimal(1).scaleb(-(_SINGLE_DIGITS - 1)), rounding=ROUND_HALF_UP)
    if scaled >= 10:                    # 9.9999995 -> 10.00000
        scaled = scaled.scaleb(-1).quantize(
            Decimal(1).scaleb(-(_SINGLE_DIGITS - 1)), rounding=ROUND_HALF_UP)
        exp10 += 1
    digits = str(scaled).replace(".", "").rstrip("0")
    return digits or "0", exp10


def qb_str(x: float) -> str:
    """STR$(x) for a SINGLE: a leading space for a non-negative number (the
    place of the sign), no trailing space.

    Up to seven significant digits. Fixed-point when that takes no more than
    seven digits — `.05`, `12.69`, `3913.2`, `1234567`, `.0000001` (no zero
    before the point) — otherwise `d.ddddddE+nn` (`1E+07`, `1.234568E+07`,
    `1E-08`).
    """
    x = f32(x)
    if x != x or x in (math.inf, -math.inf):
        raise ValueError("no QuickBASIC text for a value that is not a number")
    if x == 0:
        return " 0"
    sign = "-" if x < 0 else " "
    digits, exp10 = _seven_digits(abs(x))
    n = len(digits)
    if 0 <= exp10 < _SINGLE_DIGITS:
        whole = exp10 + 1                       # digits before the point
        padded = digits.ljust(whole, "0")
        fraction = padded[whole:]
        body = padded[:whole] + ("." + fraction if fraction else "")
    elif exp10 < 0 and (-exp10 - 1) + n <= _SINGLE_DIGITS:
        body = "." + "0" * (-exp10 - 1) + digits
    else:
        mantissa = digits[0] + ("." + digits[1:] if n > 1 else "")
        body = f"{mantissa}E{'+' if exp10 >= 0 else '-'}{abs(exp10):02d}"
    return sign + body


def qb_num(x: float) -> str:
    """A number as a PRINT list item: STR$(x) followed by one space."""
    return qb_str(x) + " "


class PrintStream:
    """The text a sequence of PRINT statements produces, as a list of lines.

    `put(a, b, ...)` is `PRINT a; b; ...;` (the cursor stays on the line),
    `line(a, b, ...)` is `PRINT a; b; ...` (ends the line). Each argument is
    one item of the PRINT list, already text: use `qb_num` for a number.

    Line width (this is what FACEHD80.EXE does when its output is redirected
    to a file, which is how every reference screen was captured):

    - An item that no longer fits on the current line starts a new line
      first. FACEHD80 shows this in several places: the 53-character "RARELY
      EFFECTIVE..." text after the 29-character "'Effective' Ballistic Limit
      =", "& Delta Plug " after the 75-character "If Projectile Body not
      broken up, All of Projectile ricochets off of plate.", " Remaining
      Velocity =" after the same sentence plus "has", and a lone "ft/sec"
      under a remaining-velocity line that a four-digit number has filled.
    - A number is one item together with its leading and trailing blank:
      " 12 " after 77 columns goes to the next line whole (its last blank
      would be column 81); after 76 columns it stays and fills the line.
    - A line that is exactly 80 characters long is not followed by an empty
      line (two of NSBDYDAMPRNT's sentences are 80 characters).
    - An item longer than a whole line fills the current line and continues
      on the next (QuickBASIC's rule; no FACEHD80 item is that long).
    """

    def __init__(self, width: int = PRINT_WIDTH) -> None:
        self.width = width
        self.lines: list[str] = []
        self._cur = ""

    def put(self, *items: str) -> None:
        for item in items:
            if not item:
                continue
            if len(self._cur) + len(item) > self.width:
                if len(item) <= self.width:
                    self._newline()
                else:
                    while len(self._cur) + len(item) > self.width:
                        room = self.width - len(self._cur)
                        self._cur += item[:room]
                        item = item[room:]
                        self._newline()
            self._cur += item

    def line(self, *items: str) -> None:
        self.put(*items)
        self._newline()

    def spc(self, n: int) -> None:
        """PRINT SPC(n);"""
        self.put(" " * n)

    def _newline(self) -> None:
        self.lines.append(self._cur)
        self._cur = ""
