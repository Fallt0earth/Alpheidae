"""QuickBASIC's PRINT of a number and its line filling, as qb.py models them.

Every expectation marked EXE was read off FACEHD80.EXE's own output (the
bulk corpus, or tests/fixtures/facehard/report_text_extra.jsonl.gz, where
the program prints a metal-backing thickness exactly as typed); the same
fixtures are compared end to end in tests/test_facehard_report_text.py. The
rest follow from QuickBASIC's documented rule and are not printable by
FACEHD80.
"""

from __future__ import annotations

import math

import pytest

from alpheidae.calc.facehard.qb import PRINT_WIDTH, PrintStream, qb_num, qb_str

pytestmark = pytest.mark.facehard_parity


@pytest.mark.parametrize(
    ("value", "text"),
    [
        # whole numbers and plain decimals (EXE: every screen)
        (0, " 0"), (2, " 2"), (20, " 20"), (2000, " 2000"),
        (12.69, " 12.69"), (3913.2, " 3913.2"), (18.1, " 18.1"), (11.14, " 11.14"),
        (24.5, " 24.5"), (6.5, " 6.5"), (3.25, " 3.25"),
        # no zero before the decimal point (EXE)
        (0.05, " .05"), (0.5, " .5"), (0.75, " .75"), (0.06, " .06"), (0.0005, " .0005"),
        (0.0025, " .0025"),
        # seven digits, fixed-point (EXE)
        (4051078, " 4051078"), (9999999, " 9999999"), (99999.99, " 99999.99"),
        (999999.9, " 999999.9"), (0.1234567, " .1234567"),
        (0.000001, " .000001"), (0.0000001, " .0000001"),
        # an eighth digit that is exactly 5 rounds UP, also after an even digit (EXE)
        (1234566.5, " 1234567"), (1234565.5, " 1234566"), (1234567.5, " 1234568"),
        (1000000.5, " 1000001"), (123456.75, " 123456.8"), (6172893.5, " 6172894"),
        # more than seven digits needed: E-notation, two-digit exponent (EXE)
        (12345678, " 1.234568E+07"), (10000000, " 1E+07"),
        (0.00012345678, " 1.234568E-04"), (0.000123456, " 1.23456E-04"),
        (0.012345678, " 1.234568E-02"), (0.0012345678, " 1.234568E-03"),
        (0.00012207031, " 1.220703E-04"), (0.0000012345, " 1.2345E-06"),
        (0.00000012, " 1.2E-07"),
        # the single-precision value is what is printed (EXE: .12345675 -> .1234567)
        (0.12345675, " .1234567"),
        # documented, not printable by FACEHD80
        (1e-08, " 1E-08"), (-1, "-1"), (-12.5, "-12.5"), (-0.05, "-.05"),
    ],
)
def test_qb_str(value: float, text: str) -> None:
    assert qb_str(value) == text
    assert qb_num(value) == text + " "


def test_qb_str_rejects_what_is_not_a_number() -> None:
    for bad in (math.nan, math.inf, -math.inf):
        with pytest.raises(ValueError):
            qb_str(bad)


def test_print_items_run_together() -> None:
    out = PrintStream()
    out.line("Plate Type =", qb_num(2))
    out.put("Backing Thickness, inches: ")
    out.line("NONE USED.")
    out.spc(3)
    out.line("x", "", "y")
    out.line()
    assert out.lines == [
        "Plate Type = 2 ", "Backing Thickness, inches: NONE USED.", "   xy", ""]


def test_item_that_does_not_fit_starts_a_new_line() -> None:
    """EXE: SCPGPRNT's 53-character text after the 29-character EBL$."""
    out = PrintStream()
    out.put("'Effective' Ballistic Limit =")
    out.put(" RARELY EFFECTIVE.  EXCEEDS BREAKAGE ANGLE (DEGREES):", "")
    out.line(qb_num(38))
    assert out.lines == [
        "'Effective' Ballistic Limit =",
        " RARELY EFFECTIVE.  EXCEEDS BREAKAGE ANGLE (DEGREES): 38 ",
    ]


def test_a_full_line_is_not_followed_by_an_empty_one() -> None:
    """EXE: NSBDYDAMPRNT's two 80-character sentences."""
    text = " 'Major internal'=base plug/fuze broken, deep cracks or base pieces snapped off."
    assert len(text) == PRINT_WIDTH
    out = PrintStream()
    out.line(text)
    out.line("next")
    assert out.lines == [text, "next"]


def test_number_moves_with_both_its_blanks() -> None:
    """EXE (report_text_extra, label number_wrap): " 12 " after 77 columns
    would put its trailing blank in column 81, so the number starts the next
    line; after 76 columns it fills the line and the next item moves."""
    out = PrintStream()
    out.put("x" * 77)
    out.line(qb_num(12), " (1 plate)")
    assert out.lines == ["x" * 77, " 12  (1 plate)"]

    out = PrintStream()
    out.put("x" * 76)
    out.line(qb_num(12), " (1 plate)")
    assert out.lines == ["x" * 76 + " 12 ", " (1 plate)"]


def test_item_longer_than_a_line_is_cut_at_the_width() -> None:
    """QuickBASIC's rule for an over-long item; FACEHD80 has none."""
    out = PrintStream(width=10)
    out.put("abc")
    out.line("0123456789ABCDEF")
    assert out.lines == ["abc0123456", "789ABCDEF"]
