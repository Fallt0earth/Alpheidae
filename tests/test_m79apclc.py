"""Tests for the M79APCLC port (M79apclc.bas / M79lprnt.bas ->
src/alpheidae/calc/m79apclc.py).

Ground truth is Okun's original EXEs. Three layers:

1. Listing fidelity: every table literal of both BAS files against the
   module's tuples; the compiled constant of M79apclc.bas:80 against the
   EXE's bytes.
2. Named fixtures (``tests/fixtures/m79apclc/*.json``, captured by
   ``tests/dosbox/capture_m79apclc.py``): EVERY number the EXE printed for
   each case, and the cases where it asked for an answer again.
3. The kernel adapter: what a shot maps to, what is refused and how.

The bulk replay of generated EXE runs is in ``tests/test_m79_exe_corpus.py``.
"""

from __future__ import annotations

import json
import math
import re
import struct
from dataclasses import replace
from pathlib import Path

import pytest

from alpheidae.calc.kernels import ShotInputs
from alpheidae.calc.m79apclc import (
    _JA,
    _JB,
    _JC,
    _L_S_HALF_OVER_G,
    _MPLTBITE,
    _MPNF,
    _MPTABLE,
    _NC,
    _S_HALF_OVER_G,
    _TCOEF,
    _TSLASHDMAX,
    M79APCLCKernel,
    M79InputRejected,
    M79lprntRow,
    M79PostImpact,
    M79Run,
    _obliquity_multiplier,
    _penetration_regime,
    _print_single,
    _sng,
    _thickness_coefficients,
    _thickness_row,
    compute_m79_post_impact,
    m79apclc_navy_ballistic_limit,
    m79apclc_run,
    m79apclc_thickness_limits,
    m79lprnt_row,
)
from alpheidae.calc.result import Applicability
from alpheidae.data.models import (
    Armor,
    ArmorType,
    PqfBlock,
    PqfNeighbor,
    PqfNeighborRelationship,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
BAS_DIR = REPO_ROOT / "Docs" / "M79APCLC"
FIXTURES_DIR = Path(__file__).parent / "fixtures" / "m79apclc"


# ----- Listing fidelity ---------------------------------------------------------


_ASSIGN = re.compile(
    r"\b(MPLTBITE|MPTABLE|TSLASHDMAX|NC|TCOEF|JA|JB|JC|MPNF)"
    r"\(\s*(\d+)\s*(?:,\s*(\d+)\s*)?\)\s*=\s*([-+]?[0-9]*\.?[0-9]+)[#!]?"
)


def _table_assignments(path: Path) -> dict[tuple, float]:
    """Every ``ARRAY(i[, j]) = literal`` statement of a listing."""
    found: dict[tuple, float] = {}
    for line in path.read_text(encoding="latin-1").splitlines():
        code = re.split(r"\bREM\b", line)[0]
        for m in _ASSIGN.finditer(code):
            name, i, j, value = m.groups()
            key = (name, int(i)) if j is None else (name, int(i), int(j))
            assert key not in found, f"{path.name}: {key} assigned twice"
            found[key] = float(value)
    return found


def _module_tables() -> dict[tuple, float]:
    tables: dict[tuple, float] = {}
    for i, v in enumerate(_MPLTBITE):
        tables[("MPLTBITE", i)] = v
    for i, row in enumerate(_MPTABLE):
        for j, v in enumerate(row):
            tables[("MPTABLE", i, j)] = v
    for name, values in (("TSLASHDMAX", _TSLASHDMAX), ("NC", _NC), ("TCOEF", _TCOEF),
                         ("JA", _JA), ("JB", _JB), ("JC", _JC)):
        for i, v in enumerate(values, start=1):   # the listing indexes these from 1
            tables[(name, i)] = v
    for i, v in enumerate(_MPNF):
        tables[("MPNF", i)] = v
    return tables


@pytest.mark.parametrize("listing", ["M79apclc.bas", "M79lprnt.bas"])
def test_every_table_literal_matches_the_listing(listing: str) -> None:
    """All 376 array literals (M79apclc.bas:177-187, 223-278; M79lprnt.bas:
    137-147, 173-223) equal the module's tuples, and nothing else is there."""
    listed = _table_assignments(BAS_DIR / listing)
    assert len(listed) == 19 + 15 * 19 + 6 * 11 + 6 == 376
    assert listed == _module_tables()


def test_mptable_first_row_constant_at_45deg() -> None:
    """MPTABLE row 0 (45 degrees) is 0.885 in all 19 thickness columns, the
    last MPLTBITE value: M' is continuous where the tables meet."""
    assert all(v == 0.885 for v in _MPTABLE[0])
    assert _MPLTBITE[-1] == 0.885


def test_mpnf_repeats_the_67p5_and_65_degree_columns() -> None:
    """M79apclc.bas:278: MPNF(0-2) are the 67.5-degree M' at T/D 0, .05, .1 and
    MPNF(3-5) the 65-degree M' at .15, .2, .25, so the nose-first limit joins
    the ballistic limit at the edge of the base-first region."""
    assert _MPNF[:3] == _MPTABLE[9][:3]
    assert _MPNF[3:] == _MPTABLE[8][3:6]


def test_sng_is_ieee_single() -> None:
    assert _sng(0.1) == 0.10000000149011612
    assert _sng(16.0) == 16.0
    assert _sng(_sng(1 / 3)) == _sng(1 / 3)
    with pytest.raises(OverflowError):
        _sng(1e39)


def test_print_single_is_seven_significant_digits() -> None:
    """PRINT shows a SINGLE to 7 significant digits: 14 / 14.96 stored in a
    SINGLE prints as .9358289 (fixture bismarck_homog_normal). An exact half
    is rounded up: 7.72 / 5.12 is the SINGLE 1.5078125 and prints as
    1.507813 (fixture t_over_d_print_tie; 300 more in the corpus profile
    ``printties``)."""
    assert _print_single(_sng(_sng(14.0) / _sng(14.96))) == 0.9358289
    assert _print_single(_sng(35.6)) == 35.6
    tie = _sng(_sng(7.72) / _sng(5.12))
    assert tie == 1.5078125 and f"{tie:.7g}" == "1.507812"
    assert _print_single(tie) == 1.507813
    assert math.isnan(_print_single(math.nan)) and _print_single(math.inf) == math.inf


@pytest.mark.parametrize(
    "exe_name, constant, g",
    [("M79apclc.exe", _S_HALF_OVER_G, 32.186), ("M79lprnt.exe", _L_S_HALF_OVER_G, 32.185)],
)
def test_energy_constant_is_the_one_compiled_into_the_exe(
    exe_name: str, constant: float, g: float,
) -> None:
    """``.5 * (WT / g)`` is one SINGLE constant 0.5/g in the compiled program
    (M79apclc.bas:80; M79lprnt.bas:101, 103): the EXE holds those four bytes
    and holds g itself neither as a SINGLE nor as a DOUBLE."""
    exe = BAS_DIR / exe_name
    if not exe.exists():
        pytest.skip(f"{exe} not present")
    data = exe.read_bytes()
    assert constant == _sng(0.5 / g)
    assert data.count(struct.pack("<f", constant)) == 1
    assert struct.pack("<f", g) not in data
    assert struct.pack("<d", g) not in data


# ----- Subroutine ports --------------------------------------------------------


def test_thickness_row_bounds_are_inclusive() -> None:
    """M79apclc.bas:193 moves on while TSLASHD > TSLASHDMAX(N): a T/D equal to
    a bound stays in the lower row."""
    assert _thickness_row(_sng(0.001)) == 1
    assert _thickness_row(_sng(0.01156)) == 1
    assert _thickness_row(_sng(0.0116)) == 2
    assert _thickness_row(_sng(0.05)) == 2
    assert _thickness_row(_sng(0.5)) == 7
    assert _thickness_row(1.0) == 7
    assert _thickness_row(6.0) == 11


def test_thickness_row_is_chosen_on_single_values() -> None:
    """18.3 / 6.1 is 3.0000000000000004 in double arithmetic (row 10) but the
    program's SINGLE quotient is 3 exactly (row 9); 40.2 / 13.4 is 3.0 in
    double (row 9) but 3.0000002 as a SINGLE (row 10). Both EXE-verified
    (fixtures row_tie_*)."""
    assert 18.3 / 6.1 > 3.0
    common = dict(weight_lb=125.0, plate_quality_factor=0.95, obliquity_deg=20.0,
                  striking_velocity_fps=3500.0, pct_elongation=22.0)
    assert m79apclc_run(diameter_in=6.1, plate_thickness_in=18.3, **common).thickness_row == 9
    assert 40.2 / 13.4 == 3.0
    assert m79apclc_run(diameter_in=13.4, plate_thickness_in=40.2, **common).thickness_row == 10


def test_rows_join_at_quality_1_and_part_otherwise() -> None:
    """The rows of M79apclc.bas:177-187 meet at their bounds for QA = 1 (to
    2 parts in 10,000). The row is chosen on T/D but the power law is applied
    to QA * T/D (M79apclc.bas:66, 193), so for another quality the limit
    steps at each bound: at QA = 0.9 by 1.0 to 2.1 % up to 0.47931 caliber."""
    def step(bound_index: int, qa: float) -> float:
        bound = _TSLASHDMAX[bound_index]
        low = _NC[bound_index] * (qa * bound) ** _TCOEF[bound_index]
        high = _NC[bound_index + 1] * (qa * bound) ** _TCOEF[bound_index + 1]
        return high / low - 1        # J is 1 at both ends of a row
    for i in range(10):
        assert abs(step(i, 1.0)) < 2.1e-4
    thin = [abs(step(i, 0.9)) for i in range(6)]       # bounds .01156 ... .47931
    assert min(thin) > 0.0099 and max(thin) < 0.0208
    assert abs(step(8, 0.9)) == pytest.approx(0.0023, abs=0.0002)    # 3 calibers


def test_greens_function_only_in_rows_2_3_and_6() -> None:
    """M79apclc.bas:197-199: J = 1 + JA*sin(JB*T/D - JC), sine not below 0."""
    for td, row, relation in [
        (0.005, 1, "one"), (0.03, 2, "below"), (0.06, 3, "below"), (0.09, 4, "one"),
        (0.2, 5, "one"), (0.35, 6, "above"), (0.75, 7, "one"), (2.5, 9, "one"),
    ]:
        tslashd = _sng(td)
        n, _num, _texp, j = _thickness_coefficients(tslashd, tslashd, 1.0)
        assert n == row
        if relation == "one":
            assert j == 1.0
        elif relation == "below":
            assert 0.98 <= j < 1.0
        else:
            assert 1.0 < j <= 1.02
    # At a row's ends the sine is 0 (or a rounding hair below, taken as 0).
    for td in (0.05, 0.075, 0.47931):
        tslashd = _sng(td)
        assert abs(_thickness_coefficients(tslashd, tslashd, 1.0)[3] - 1.0) < 1e-6


def _multiplier(ob_deg: float, t_over_d: float) -> tuple[float, float]:
    ob = _sng(ob_deg)
    csob = _sng(math.cos(_sng(ob * 3.1415927 / 180.0)))
    m_prime, m_obliquity, _t1, _t2 = _obliquity_multiplier(ob, _sng(t_over_d), csob)
    return m_prime, m_obliquity


def test_obliquity_multiplier_at_table_points() -> None:
    assert _multiplier(0.0, 0.5) == (1.0, 1.0)                       # MPLTBITE(0)
    assert _multiplier(10.0, 0.5)[0] == _sng(0.991)                  # MPLTBITE(4)
    assert _multiplier(45.0, 0.5)[0] == _sng(0.885)                  # MPTABLE(0, *)
    assert _multiplier(60.0, 0.05)[0] == _sng(1.290)                 # MPTABLE(6, 1)
    assert _multiplier(44.99, 0.5)[0] == pytest.approx(0.885, abs=3e-5)


def test_obliquity_multiplier_holds_thickness_at_0p899() -> None:
    """M79apclc.bas:212: above .899 caliber M' no longer changes."""
    assert _multiplier(60.0, 0.899) == _multiplier(60.0, 0.95) == _multiplier(60.0, 3.0)
    assert _multiplier(60.0, 0.85) != _multiplier(60.0, 0.899)


def test_obliquity_just_under_80_stays_inside_the_table() -> None:
    """Only OB = 80 exactly is replaced (M79apclc.bas:47); the largest SINGLE
    below 80 still indexes rows 13 and 14."""
    just_under = struct.unpack("<f", struct.pack("<I", struct.unpack("<I", struct.pack("<f", 80.0))[0] - 1))[0]
    assert just_under < 80.0
    m_prime, _ = _multiplier(just_under, 0.05)
    assert m_prime == pytest.approx(1.071, abs=1e-5)                 # MPTABLE(14, 1)


# ----- The ballistic limit ------------------------------------------------------


def _nbl(**overrides: float) -> float:
    args = dict(plate_thickness_in=3.0, diameter_in=3.0, weight_lb=15.0, obliquity_deg=0.0,
                plate_quality_factor=1.0, pct_elongation=25.0)
    args.update(overrides)
    return m79apclc_navy_ballistic_limit(**args)


def test_nbl_at_the_program_defaults() -> None:
    """M79apclc.bas:9 defaults (D=3 W=15 T=3 OB=0 QA=1 PE=25): the EXE prints
    1583 (fixture default); the SINGLE it holds is 1583.0579833984375."""
    assert _nbl() == 1583.0579833984375
    assert _nbl() == _sng(_nbl())


def test_nbl_monotone_in_thickness() -> None:
    common = dict(diameter_in=12.0, weight_lb=1500.0, obliquity_deg=15.0)
    assert (_nbl(plate_thickness_in=4.0, **common) < _nbl(plate_thickness_in=8.0, **common)
            < _nbl(plate_thickness_in=14.0, **common))


def test_nbl_rises_with_plate_quality() -> None:
    """NBL goes as (QA * T/D) ^ TEXP (M79apclc.bas:66)."""
    common = dict(plate_thickness_in=10.0, diameter_in=12.0, weight_lb=1500.0,
                  obliquity_deg=10.0)
    assert _nbl(plate_quality_factor=0.85, **common) < _nbl(plate_quality_factor=1.05, **common)


def test_pe_scaling_matches_bas_line_68() -> None:
    """1 - (1 - SQR(PE/25)) * (D - 8) / 8 for PE < 25 and D > 8: 0.868 at
    D = 14.96, PE = 18 (the EXE prints 1310 against 1509: fixtures
    bismarck_wotanhart_pe18 / bismarck_homog_normal)."""
    common = dict(plate_thickness_in=14.0, diameter_in=14.96, weight_lb=1764.0)
    ratio = _nbl(pct_elongation=18.0, **common) / _nbl(pct_elongation=25.0, **common)
    assert ratio == pytest.approx(1 - (1 - math.sqrt(18 / 25)) * (14.96 - 8) / 8, rel=1e-6)
    assert ratio == pytest.approx(0.868, abs=0.001)


def test_pe_scaling_needs_a_projectile_over_8_inches() -> None:
    common = dict(plate_thickness_in=4.0, diameter_in=8.0, weight_lb=300.0)
    assert _nbl(pct_elongation=18.0, **common) == _nbl(pct_elongation=25.0, **common)


@pytest.mark.parametrize(
    "overrides, prompt",
    [
        (dict(diameter_in=0.0), "D"),
        (dict(diameter_in=-3.0), "D"),
        (dict(weight_lb=0.0), "WT"),
        (dict(plate_thickness_in=0.0), "TA"),
        (dict(plate_thickness_in=0.001, diameter_in=10.0), "TA"),     # T/D = .0001
        (dict(plate_thickness_in=70.0, diameter_in=10.0), "TA"),      # T/D = 7
        (dict(plate_quality_factor=0.0), "QA"),
        (dict(obliquity_deg=85.0), "OB"),
        (dict(obliquity_deg=-0.5), "OB"),
        (dict(pct_elongation=9.9), "PE"),
    ],
)
def test_answers_the_program_asks_for_again_are_rejected(overrides: dict, prompt: str) -> None:
    with pytest.raises(M79InputRejected) as info:
        _nbl(**overrides)
    assert info.value.prompt == prompt
    assert isinstance(info.value, ValueError)


def test_minimum_thickness_test_is_the_exes_not_the_announced_one() -> None:
    """M79apclc.bas:36 compares the unrounded quotient of two SINGLEs with the
    SINGLE .001: 0.003 in against a 3-in projectile is asked for again,
    0.008 in against an 8-in one is taken (fixtures
    min_thickness_3in_asked_again / min_thickness_8in_accepted)."""
    assert m79apclc_thickness_limits(3.0) == (18.0, 0.003)
    with pytest.raises(M79InputRejected) as info:
        _nbl(plate_thickness_in=0.003, diameter_in=3.0)
    assert info.value.prompt == "TA" and info.value.bas_line == 36
    assert "asks for it again" in str(info.value)
    assert _nbl(plate_thickness_in=0.008, diameter_in=8.0, weight_lb=300.0) > 0


def test_six_caliber_plate_is_taken_as_5p99999_calibers_everywhere() -> None:
    """M79apclc.bas:37 changes TA itself, so the energy lines divide by the
    reduced thickness too (fixture t6cal_3in_t18)."""
    run = m79apclc_run(diameter_in=3.0, weight_lb=15.0, plate_thickness_in=18.0,
                       plate_quality_factor=1.0, obliquity_deg=0.0,
                       striking_velocity_fps=3500.0, pct_elongation=25.0)
    assert run.thickness_in == _sng(_sng(5.99999) * 3.0) < 18.0
    assert run.t_over_d < 6.0 and run.thickness_row == 11
    hole = 3.1415927 * run.thickness_in * 1.5 ** 2
    expected = _sng(_S_HALF_OVER_G * 15.0 * run.nbl_fps ** 2 / hole)
    assert run.post.energy_density_ft_lbs_in3 == expected
    # T/D up to 6.00001 is taken the same way; beyond it the question repeats.
    assert _nbl(plate_thickness_in=18.00002) == _nbl(plate_thickness_in=18.0)
    with pytest.raises(M79InputRejected):
        _nbl(plate_thickness_in=18.0001)


def test_only_exactly_80_degrees_becomes_79p9999() -> None:
    """M79apclc.bas:47."""
    common = dict(diameter_in=8.0, weight_lb=300.0, plate_thickness_in=1.2,
                  plate_quality_factor=1.0, striking_velocity_fps=2059.0, pct_elongation=25.0)
    assert m79apclc_run(obliquity_deg=80.0, **common).obliquity_deg == _sng(79.9999)
    assert m79apclc_run(obliquity_deg=79.99995, **common).obliquity_deg == _sng(79.99995)
    assert (m79apclc_run(obliquity_deg=79.99995, **common).nbl_fps
            > m79apclc_run(obliquity_deg=80.0, **common).nbl_fps)


# ----- After the limit: M79apclc.bas:69-146 ------------------------------------


def _post(**overrides: float) -> M79PostImpact:
    args = dict(nbl_fps=1500.0, plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
                obliquity_deg=30.0, striking_velocity_fps=2000.0)
    args.update(overrides)
    return compute_m79_post_impact(**args)


def test_regime_flag_m79apclc_bas_75_77() -> None:
    assert _penetration_regime(0.0, 1500, 1200, 1200) == 0
    assert _penetration_regime(45.0, 2000, 1200, 1200) == 0
    assert _penetration_regime(60.0, 1500, 1200, 1200) == -1
    assert _penetration_regime(60.0, 1800, 1200, 1500) == -2
    assert _penetration_regime(60.0, 1500, 1200, 1500) == -2
    assert _penetration_regime(60.0, 1300, 1200, 1500) == 1
    assert _penetration_regime(60.0, 1000, 1200, 1500) == 1    # set whether or not it penetrates


def test_no_penetration_leaves_ex_and_vr_undefined() -> None:
    """M79apclc.bas:134: "No complete penetration.  EX & VR are UNDEFINED."."""
    post = _post(striking_velocity_fps=1000.0)
    assert post.penetrated is False
    assert math.isnan(post.ex_deg) and math.isnan(post.df_deg) and math.isnan(post.vr_fps)
    assert post.ex_printed_deg is None and post.df_printed_deg is None
    assert post.vr_printed_fps is None
    assert post.outcome == "no_penetration"
    assert post.outcome_text == "No complete penetration.  EX & VR are UNDEFINED."
    # The limit, the energies and the regime are printed all the same.
    assert post.nbl_printed_fps == 1500 and post.energy_density_printed > 0
    assert post.regime == "nose_first_le_45"


def test_penetration_above_the_limit() -> None:
    post = _post()
    assert post.penetrated is True and post.bfpen == 0
    assert post.vmin_fps == 1500.0 == post.nbl_fps == post.nbl_nf_fps
    assert post.nbl_nf_printed_fps is None            # "NAVY B.L. (Always Nose-First)"
    assert post.energy_nbl_printed_fps is None and post.energy_nbl_ratio_printed is None
    assert 0 < post.vr_fps < 2000.0
    assert post.outcome == "nose_first"
    assert post.ex_deg + post.df_deg == pytest.approx(30.0, abs=1e-5)
    assert post.vs_nbl_ratio_printed == 1.3333
    assert post.nbl_nf_ratio_printed == 1.0


def test_printed_values_are_the_programs_roundings_of_its_singles() -> None:
    post = _post(nbl_fps=1470.4, obliquity_deg=37.0, striking_velocity_fps=1999.5)
    assert post.nbl_fps == _sng(1470.4)
    assert post.nbl_printed_fps == 1470 and post.vs_printed_fps == 2000
    assert post.vr_printed_fps == math.floor(post.vr_fps + 0.5)
    assert post.ex_printed_deg == math.floor(10 * post.ex_deg + 0.5) / 10
    assert post.df_printed_deg == math.floor(10 * post.df_deg + 0.5) / 10
    assert post.energy_density_printed == math.floor(post.energy_density_ft_lbs_in3 + 0.5)
    assert post.energy_normal_printed == math.floor(post.energy_normal_ft_lbs_in3 + 0.5)
    assert post.ob_printed_deg == 37.0
    assert post.energy_normal_ft_lbs_in3 == pytest.approx(
        post.energy_density_ft_lbs_in3 * math.cos(math.radians(37.0)) ** 2, rel=1e-6)


def test_penetration_is_decided_on_whole_feet_per_second() -> None:
    """M79apclc.bas:69, 71, 134. Iowa shell, 12-in plate at 45 degrees: the
    limit is 1470.12; 1470 ft/s "penetrates" with VR = 0, EX = 0, DF = 45
    (fixture vs_at_rounded_nbl_ob45)."""
    run = m79apclc_run(diameter_in=16.0, weight_lb=2700.0, plate_thickness_in=12.0,
                       plate_quality_factor=1.0, obliquity_deg=45.0,
                       striking_velocity_fps=1470.0, pct_elongation=25.0)
    assert 1470.0 < run.nbl_fps < 1470.5
    assert run.post.penetrated is True
    assert (run.post.ex_printed_deg, run.post.df_printed_deg, run.post.vr_printed_fps) == (0.0, 45.0, 0)
    assert run.post.vr_fps == 0.0


def test_a_limit_of_exactly_one_half_prints_upward() -> None:
    """NAVYBLM79 = 2274.5 exactly: INT(x + .5) prints 2275 and VS = 2274 does
    not penetrate (fixture nbl_exactly_half_prints_up). Python's own
    rounding of 2274.5 would give 2274 — display `nbl_printed_fps`."""
    run = m79apclc_run(diameter_in=14.0, weight_lb=1500.0, plate_thickness_in=8.05,
                       plate_quality_factor=0.98, obliquity_deg=60.0,
                       striking_velocity_fps=2274.0, pct_elongation=17.1)
    assert run.nbl_fps == 2274.5
    assert run.post.nbl_printed_fps == 2275 and f"{run.nbl_fps:.0f}" == "2274"
    assert run.post.penetrated is False


def test_exit_angle_is_zero_never_negative_at_the_limit() -> None:
    """VS at the rounded limit but below the limit: VRAT is held at 1, EX is
    exactly 0 in principle and the EXE prints 0 (fixture
    vs_at_rounded_nbl_ob15). The reported EX is never a negative rounding
    crumb."""
    seen_zero = 0
    for d, wt in [(16.0, 2700.0), (14.0, 1500.0), (12.0, 1140.0), (8.0, 335.0), (6.0, 130.0)]:
        for t10 in range(10, 200, 15):
            for ob in (5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 45.0):
                t = t10 / 10.0
                if t / d > 6:
                    continue
                nbl = m79apclc_navy_ballistic_limit(t, d, wt, ob, 1.0, 25.0)
                vs = float(math.floor(nbl + 0.5))
                if not (vs < nbl and vs <= 3500):
                    continue
                run = m79apclc_run(diameter_in=d, weight_lb=wt, plate_thickness_in=t,
                                   plate_quality_factor=1.0, obliquity_deg=ob,
                                   striking_velocity_fps=vs, pct_elongation=25.0)
                assert run.post.penetrated
                assert run.post.ex_deg >= 0.0
                assert run.post.ex_printed_deg == 0.0
                assert run.post.vr_printed_fps == 0
                seen_zero += 1
    assert seen_zero > 100


def test_normal_impact_takes_the_shortcut_of_bas_309() -> None:
    """OB <= .005: EX = 0, DF = OB, and the printed DF stays the 0 of
    M79apclc.bas:133 (fixture ob_0p004_exit_shortcut)."""
    post = _post(obliquity_deg=0.004)
    assert post.ex_deg == 0.0 and post.df_deg == _sng(0.004)
    assert post.ex_printed_deg == 0.0 and post.df_printed_deg == 0.0


def test_a_limit_that_rounds_to_zero_gives_the_exes_inf_and_nan() -> None:
    """M79apclc.bas:96-98 divide by the rounded limit. The EXE does not stop:
    it prints -1.#IND and 1.#INF (fixture nbl_rounds_to_zero)."""
    run = m79apclc_run(diameter_in=8.0, weight_lb=300.0, plate_thickness_in=0.008,
                       plate_quality_factor=0.000001, obliquity_deg=0.0,
                       striking_velocity_fps=1500.0, pct_elongation=25.0)
    assert run.post.nbl_printed_fps == 0 and run.nbl_fps > 0
    assert math.isnan(run.post.nbl_nf_ratio_printed)
    assert run.post.vs_nbl_ratio_printed == math.inf
    assert run.post.vr_printed_fps == 1500


# ----- Every number the EXE printed (named fixtures) ----------------------------


def _decode(value: object) -> object:
    return float(value) if value in ("nan", "inf", "-inf") else value


def _same(exe: object, port: object) -> bool:
    """Whole numbers below 10,000,000 print in full; other numbers are
    SINGLEs printed to 7 significant digits."""
    if exe is None or port is None:
        return exe is None and port is None
    if isinstance(exe, (bool, str)) or isinstance(port, (bool, str)):
        return exe == port
    a, b = float(exe), float(port)
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    if math.isinf(a) or math.isinf(b):
        return a == b
    if a == int(a) and b == int(b) and abs(a) < 1e7 and abs(b) < 1e7:
        return a == b
    return abs(a - b) <= 6e-7 * max(abs(a), abs(b))


def _load_fixtures(lprnt: bool) -> list[dict]:
    if not FIXTURES_DIR.exists():
        return []
    return [
        json.loads(p.read_text())
        for p in sorted(FIXTURES_DIR.glob("*.json"))
        if p.name.startswith("lprnt_") == lprnt
    ]


_M79_FIXTURES = _load_fixtures(lprnt=False)
_LPRNT_FIXTURES = _load_fixtures(lprnt=True)


def test_fixture_sets_are_present() -> None:
    assert len(_M79_FIXTURES) >= 50, "run tests/dosbox/capture_m79apclc.py"
    assert len(_LPRNT_FIXTURES) >= 8
    assert sum(1 for f in _M79_FIXTURES if f["printed"] is None) >= 5
    outcomes = {f["printed"]["outcome"] for f in _M79_FIXTURES if f["printed"]}
    regimes = {f["printed"]["regime"] for f in _M79_FIXTURES if f["printed"]}
    assert outcomes == {"no_penetration", "nose_first", "base_first"}
    assert regimes == {"nose_first_le_45", "base_first_gt_45", "nose_first_gt_45"}


@pytest.mark.regression
@pytest.mark.facehard_parity
@pytest.mark.parametrize("fixture", _M79_FIXTURES, ids=[f["name"] for f in _M79_FIXTURES])
def test_m79apclc_parity_vs_exe(fixture: dict) -> None:
    """The port prints what M79apclc.exe printed — every number, the choice
    of every sentence — or refuses the answer the EXE asked for again."""
    inp = fixture["inputs"]
    kwargs = dict(
        diameter_in=inp["diameter_in"], weight_lb=inp["weight_lb"],
        plate_thickness_in=inp["plate_thickness_in"],
        plate_quality_factor=inp["plate_quality_factor"],
        obliquity_deg=inp["obliquity_deg"],
        striking_velocity_fps=inp["striking_velocity_fps"],
        pct_elongation=inp["pct_elongation"],
    )
    if fixture["printed"] is None:
        with pytest.raises(M79InputRejected) as info:
            m79apclc_run(**kwargs)
        assert info.value.prompt == fixture["reprompt"]
        return

    exe = {k: _decode(v) for k, v in fixture["printed"].items()}
    port = m79apclc_run(**kwargs).printout()
    assert list(port) == list(exe)
    wrong = {k: (exe[k], port[k]) for k in exe if not _same(exe[k], port[k])}
    assert not wrong, f"{fixture['name']}: (EXE, port) differ in {wrong}"
    assert port["nbl_fps"] == fixture["expected_nbl_fps"]


@pytest.mark.regression
@pytest.mark.facehard_parity
@pytest.mark.parametrize("fixture", _LPRNT_FIXTURES, ids=[f["name"] for f in _LPRNT_FIXTURES])
def test_m79lprnt_row_parity_vs_exe(fixture: dict) -> None:
    """The table row M79lprnt.exe printed (its LPRINT output, captured)."""
    inp = fixture["inputs"]
    exe = {k: _decode(v) for k, v in fixture["printed"].items()}
    port = m79lprnt_row(
        diameter_in=inp["diameter_in"], weight_lb=inp["weight_lb"],
        plate_thickness_in=inp["plate_thickness_in"],
        plate_quality_factor=inp["plate_quality_factor"],
        pct_elongation=inp["pct_elongation"], obliquity_deg=inp["obliquity_deg"],
    ).printout()
    assert list(port) == list(exe)
    wrong = {k: (exe[k], port[k]) for k in exe if not _same(exe[k], port[k])}
    assert not wrong, f"{fixture['name']}: (EXE, port) differ in {wrong}"


# ----- M79lprnt.bas row ---------------------------------------------------------


def _row(**overrides: float) -> M79lprntRow:
    args = dict(diameter_in=8.0, weight_lb=300.0, plate_thickness_in=1.2,
                plate_quality_factor=1.0, pct_elongation=25.0, obliquity_deg=70.0)
    args.update(overrides)
    return m79lprnt_row(**args)


def test_lprnt_uses_its_own_g_and_pi() -> None:
    """M79lprnt.bas:101 against M79apclc.bas:80: same limit, energy larger by
    32.186/32.185 (the EXEs print 95182 and 95179 for this plate)."""
    row = _row()
    run = m79apclc_run(diameter_in=8.0, weight_lb=300.0, plate_thickness_in=1.2,
                       plate_quality_factor=1.0, obliquity_deg=70.0,
                       striking_velocity_fps=1115.0, pct_elongation=25.0)
    assert row.nbl_printed_fps == run.post.nbl_printed_fps == 1110
    assert (row.energy_density_printed, run.post.energy_density_printed) == (95182, 95179)
    assert row.energy_density_ft_lbs_in3 / run.post.energy_density_ft_lbs_in3 == pytest.approx(
        32.186 / 32.185, rel=3e-7)


def test_lprnt_nose_first_columns_follow_the_rounded_limits() -> None:
    """M79lprnt.bas:108-109: the three NF columns are printed only when the
    rounded nose-first limit differs from the rounded limit."""
    inside = _row()
    assert inside.nf_columns_printed and inside.nbl_nf_printed_fps == 1120
    assert inside.energy_nf_printed == 96906 and inside.energy_nf_normal_printed == 11336
    # 701.2 and 701.3 ft/s both print as 701: "=NBL  =ENRGY  =ECSOB^2".
    edge = _row(diameter_in=16.0, weight_lb=2700.0, plate_thickness_in=1.76, obliquity_deg=66.0)
    assert edge.nbl_nf_fps > edge.nbl_fps
    assert not edge.nf_columns_printed
    assert edge.nbl_nf_printed_fps is None and edge.energy_nf_printed is None


def test_lprnt_thickness_test_differs_from_m79apclc() -> None:
    """M79lprnt.bas:35 tests the STORED quotient against .0009999#: a plate
    of exactly .001 caliber that M79apclc asks for again (3 in / 0.003 in)
    is taken here."""
    with pytest.raises(M79InputRejected):
        m79apclc_navy_ballistic_limit(0.003, 3.0, 15.0, 0.0, 1.0, 25.0)
    row = _row(diameter_in=3.0, weight_lb=15.0, plate_thickness_in=0.003, obliquity_deg=0.0)
    assert row.thickness_in == _sng(0.003) and row.t_over_d_printed == 0.001
    with pytest.raises(M79InputRejected) as info:
        _row(plate_thickness_in=0.0079)              # T/D = .0009875
    assert info.value.prompt == "MINT" and info.value.bas_line == 35


def test_lprnt_plate_under_one_thousandth_caliber() -> None:
    """M79lprnt.bas:37 raises the thickness to .001 caliber; the maximum
    (the same answer) is then below the minimum and :39 jumps past the
    plate-quality and elongation questions. The row exists for QA = 1,
    PE = 25 only (EXE-verified in the stored corpus, profile ``gates``)."""
    row = _row(plate_thickness_in=0.0079996, obliquity_deg=20.0)     # T/D = .00099995
    assert row.thickness_in == _sng(_sng(0.001) * 8.0)
    with pytest.raises(M79InputRejected) as info:
        _row(plate_thickness_in=0.0079996, obliquity_deg=20.0, plate_quality_factor=0.96)
    assert info.value.prompt == "MAXT" and info.value.bas_line == 39
    with pytest.raises(M79InputRejected):
        _row(plate_thickness_in=0.0079996, obliquity_deg=20.0, pct_elongation=18.0)


def test_lprnt_flags_a_limit_over_3500() -> None:
    assert _row(diameter_in=3.0, weight_lb=15.0, plate_thickness_in=10.5,
                obliquity_deg=0.0).nbl_over_3500
    assert not _row().nbl_over_3500


# ----- Kernel adapter ----------------------------------------------------------


def _shot(armor, shell, **overrides) -> ShotInputs:
    args = dict(
        projectile_diameter_in=16.0, projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None, striking_velocity_fps=2000.0,
        obliquity_deg=30.0, plate_thickness_in=12.0, armor=armor, shell=shell,
    )
    args.update(overrides)
    return ShotInputs(**args)


@pytest.fixture
def armor_homog_unsourced() -> Armor:
    """Homogeneous armor of undocumented quality, 20 % elongation."""
    return Armor(
        id="XX_homog_unsourced", nation="RU", name="undocumented homogeneous",
        type=ArmorType.HOMOGENEOUS, years=(1907, 1945), bhn=220.0, pct_elongation=0.20,
        pqf_m79apclc=PqfBlock(
            is_sourced=False,
            pqf_neighbors=[PqfNeighbor(id="US_STS_ClassB_WWII",
                                       relationship=PqfNeighborRelationship.UPPER)],
        ),
    )


def test_kernel_refuses_face_hardened(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    res = M79APCLCKernel().compute(_shot(armor_us_class_a_wwii, shell_us_ap_mk8))
    assert res.applicability.level is Applicability.REFUSE
    assert res.is_refused and math.isnan(res.naval_limit_fps)


def test_kernel_result_is_the_programs_run(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """D, TOTAL weight, actual thickness, the armor's QA and PE (in percent),
    net obliquity and VS go to the program unchanged."""
    kernel = M79APCLCKernel()
    inp = _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, projectile_body_weight_lb=2000.0)
    res = kernel.compute(inp)
    run = m79apclc_run(diameter_in=16.0, weight_lb=2700.0, plate_thickness_in=12.0,
                       plate_quality_factor=1.0, obliquity_deg=30.0,
                       striking_velocity_fps=2000.0, pct_elongation=25.0)
    assert res.applicability.level is Applicability.WARN   # capped shell: scope caution
    assert res.naval_limit_fps == run.nbl_fps
    assert isinstance(kernel.run(inp), M79Run) and kernel.run(inp) == run
    inter = res.intermediates
    assert inter["QA"] == 1.0 and inter["PE_pct"] == 25.0 and inter["T_over_D"] == 0.75
    assert inter["W_over_D3"] == _sng(2700.0 / 16.0 ** 3)
    assert inter["PENETRATED"] == 1.0 and inter["BFPEN"] == 0.0
    # iowa_classB_30deg fixture: 1255 / EX 24.5 / DF 5.5 / VR 1550 / 27363 / 20523
    assert inter["NBL_printed"] == 1255.0
    assert (inter["EX_printed"], inter["DF_printed"], inter["VR_printed"]) == (24.5, 5.5, 1550.0)
    assert (inter["EnergyDensity_printed"], inter["EnergyNormal_printed"]) == (27363.0, 20523.0)
    assert math.isnan(inter["NBL_NF_printed"]) and math.isnan(inter["EnergyNBL_printed"])
    assert inter["EX"] == run.post.ex_deg and inter["VR"] == run.post.vr_fps
    assert res.pct_nbl_of_strike == pytest.approx(159.36)     # the program's 1.5936
    assert inter["LPRNT_NF_columns_printed"] == 0.0
    assert inter["LPRNT_Energy_printed"] == 27364.0


def test_kernel_has_no_holing_limit(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """M79APCLC computes the Navy Ballistic Limit only: nothing is invented."""
    res = M79APCLCKernel().compute(
        _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, striking_velocity_fps=1200.0))
    assert res.naval_limit_fps == pytest.approx(1254.6, abs=0.1)
    assert math.isnan(res.holing_limit_fps) and math.isnan(res.pct_hbl_of_strike)
    assert math.isnan(res.bracket.hbl_low_fps) and math.isnan(res.bracket.hbl_high_fps)
    assert not res.models_holing_limit
    assert not res.penetrates_nbl and not res.penetrates_hbl
    assert res.intermediates["PENETRATED"] == 0.0
    assert math.isnan(res.intermediates["EX"]) and math.isnan(res.intermediates["VR_printed"])
    assert any("no holing limit" in note for note in res.notes)
    assert "No complete penetration.  EX & VR are UNDEFINED." in res.notes


def test_kernel_verdict_matches_the_programs(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """1470 ft/s against a limit of 1470.12: the program reports a completed
    penetration, and so does Result.penetrates_nbl."""
    res = M79APCLCKernel().compute(_shot(
        armor_us_sts_b_wwii, shell_us_ap_mk8, obliquity_deg=45.0,
        striking_velocity_fps=1470.0))
    assert res.naval_limit_fps > 1470.0
    assert res.intermediates["PENETRATED"] == 1.0 and res.penetrates_nbl
    assert res.intermediates["VR_printed"] == 0.0 and res.intermediates["EX"] == 0.0
    assert res.pct_nbl_of_strike == 100.0


def test_kernel_refuses_undocumented_quality(armor_homog_unsourced, shell_us_ap_mk8) -> None:
    res = M79APCLCKernel().compute(_shot(armor_homog_unsourced, shell_us_ap_mk8))
    assert res.applicability.level is Applicability.REFUSE
    assert "unsourced" in res.applicability.message
    assert math.isnan(res.naval_limit_fps)


def test_neighbor_quality_keeps_the_plates_own_elongation(
    armor_homog_unsourced, armor_us_sts_b_wwii, armor_us_class_a_wwii, shell_us_ap_mk8,
) -> None:
    """Only the quality factor is borrowed from the neighbor. With the
    plate's own 20 % elongation the 16-in limit is 1122 ft/s (fixture
    pe20_iowa_30deg), not the neighbor's 1255."""
    kernel = M79APCLCKernel()
    inp = _shot(armor_homog_unsourced, shell_us_ap_mk8)
    target = kernel.with_neighbor_quality(inp, armor_us_sts_b_wwii)
    assert not isinstance(target, str)
    sub_kernel, sub_inputs = target
    assert sub_kernel is kernel
    assert sub_inputs.armor.id == "XX_homog_unsourced"
    assert sub_inputs.armor.pct_elongation == 0.20
    assert sub_inputs.armor.pqf_m79apclc == armor_us_sts_b_wwii.pqf_m79apclc
    assert replace(sub_inputs, armor=inp.armor) == inp
    res = sub_kernel.compute(sub_inputs)
    assert res.applicability.level is Applicability.WARN   # capped shell: scope caution
    assert res.intermediates["NBL_printed"] == 1122.0
    assert res.intermediates["PE_pct"] == 20.0 and res.intermediates["QA"] == 1.0

    assert "homogeneous" in kernel.with_neighbor_quality(inp, armor_us_class_a_wwii)
    assert "no sourced pqf_m79apclc" in kernel.with_neighbor_quality(inp, armor_homog_unsourced)


@pytest.mark.parametrize(
    "overrides, fragment",
    [
        (dict(projectile_diameter_in=0.0), "diameter above zero"),
        (dict(projectile_diameter_in=-16.0), "diameter above zero"),
        (dict(projectile_weight_lb=0.0), "weight above zero"),
        (dict(plate_thickness_in=0.0), "asks for it again"),
        (dict(plate_thickness_in=97.0), "asks for it again"),
        (dict(projectile_diameter_in=3.0, projectile_weight_lb=15.0, plate_thickness_in=0.003),
         "single-precision"),
        (dict(obliquity_deg=80.5), "0 to 80 degrees"),
        (dict(striking_velocity_fps=3500.5), "up to 3500"),
        (dict(striking_velocity_fps=0.0), "above 0"),
    ],
)
def test_kernel_refuses_what_the_program_refuses(
    armor_us_sts_b_wwii, shell_us_ap_mk8, overrides: dict, fragment: str,
) -> None:
    """The program's own input tests (M79apclc.bas:25-61), as refusal frames:
    nothing raises."""
    kernel = M79APCLCKernel()
    inp = _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, **overrides)
    assert kernel.applicable(inp).level is Applicability.REFUSE
    res = kernel.compute(inp)
    assert res.is_refused and math.isnan(res.naval_limit_fps)
    assert fragment in res.applicability.message
    # every such refusal says the original asks again, and where
    assert "again" in res.applicability.message and "M79apclc.bas:" in res.applicability.message
    assert res.notes == [res.applicability.message]


def test_kernel_refuses_bad_armor_values_without_raising(
    armor_us_sts_b_wwii, shell_us_ap_mk8,
) -> None:
    zero_quality = armor_us_sts_b_wwii.model_copy(
        update={"pqf_m79apclc": PqfBlock(is_sourced=True, value=0.0)})
    res = M79APCLCKernel().compute(_shot(zero_quality, shell_us_ap_mk8))
    assert res.is_refused and "quality factor above zero" in res.applicability.message

    brittle = armor_us_sts_b_wwii.model_copy(update={"pct_elongation": 0.05})
    res = M79APCLCKernel().compute(_shot(brittle, shell_us_ap_mk8))
    assert res.is_refused and "percent elongation of 10 or more" in res.applicability.message

    # W / D^3 = 1e45 does not fit a SINGLE (M79apclc.bas:30): a refusal frame,
    # not an OverflowError.
    absurd = M79APCLCKernel().compute(_shot(
        armor_us_sts_b_wwii, shell_us_ap_mk8, projectile_diameter_in=1e-15,
        projectile_weight_lb=1.0, plate_thickness_in=1e-15))
    assert absurd.is_refused and "no finite result" in absurd.applicability.message


def test_kernel_accepts_the_edges_the_program_accepts(
    armor_us_sts_b_wwii, shell_us_ap_mk8,
) -> None:
    kernel = M79APCLCKernel()
    for overrides in (
        dict(obliquity_deg=80.0, plate_thickness_in=1.2),
        dict(obliquity_deg=0.0),
        dict(striking_velocity_fps=3500.0),
        dict(plate_thickness_in=96.0),                       # 6 calibers
        dict(projectile_diameter_in=8.0, plate_thickness_in=0.008),   # .001 caliber
    ):
        res = kernel.compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, **overrides))
        assert res.applicability.level is Applicability.WARN, overrides
        assert math.isfinite(res.naval_limit_fps)


def test_bracket_is_the_limit_at_ob_minus_and_plus_2p5(
    armor_us_sts_b_wwii, shell_us_ap_mk8,
) -> None:
    res = M79APCLCKernel().compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, obliquity_deg=15.0))
    limit = lambda ob: m79apclc_navy_ballistic_limit(12.0, 16.0, 2700.0, ob, 1.0, 25.0)  # noqa: E731
    assert res.bracket.nbl_low_fps == limit(12.5)
    assert res.bracket.nbl_high_fps == limit(17.5)
    assert res.bracket.nbl_low_fps < res.naval_limit_fps < res.bracket.nbl_high_fps
    assert res.bracket.incomplete_reason == ""
    assert res.bracket.perturbations == ("Ob±2.5°",)


def test_bracket_below_zero_is_the_mirror_image(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """OB - 2.5 below zero is evaluated at 0 (the same impact mirrored), not
    refused. Near the normal the limit falls slightly with obliquity (M' is
    .999 at 2.5 degrees, M79apclc.bas:223), so at 1 degree the limit itself
    is the low end and 3.5 degrees the high end."""
    limit = lambda ob: m79apclc_navy_ballistic_limit(12.0, 16.0, 2700.0, ob, 1.0, 25.0)  # noqa: E731
    res = M79APCLCKernel().compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, obliquity_deg=1.0))
    assert res.naval_limit_fps == limit(1.0) < limit(0.0) < limit(3.5)
    assert res.bracket.nbl_low_fps == limit(1.0)
    assert res.bracket.nbl_high_fps == limit(3.5)
    assert res.bracket.incomplete_reason == ""
    at_normal = M79APCLCKernel().compute(
        _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, obliquity_deg=0.0))
    assert at_normal.bracket.nbl_low_fps == limit(2.5) < limit(0.0) == at_normal.bracket.nbl_high_fps


def test_bracket_above_80_degrees_is_left_out_not_clamped(
    armor_us_sts_b_wwii, shell_us_ap_mk8,
) -> None:
    """OB + 2.5 beyond the program's 80 degrees: no value on that side, and
    the bracket says so instead of quoting the limit at 80 under a ±2.5° label."""
    shot = _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, obliquity_deg=79.0,
                 plate_thickness_in=1.2)
    res = M79APCLCKernel().compute(shot)
    assert res.applicability.level is Applicability.WARN   # capped shell: scope caution
    assert "beyond M79APCLC's 80° limit" in res.bracket.incomplete_reason
    assert res.bracket.nbl_high_fps == res.naval_limit_fps
    assert res.bracket.nbl_low_fps == m79apclc_navy_ballistic_limit(
        1.2, 16.0, 2700.0, 76.5, 1.0, 25.0)
    assert any("INCOMPLETE" in note for note in res.notes)
    # 77.5 + 2.5 is exactly 80: still inside.
    res = M79APCLCKernel().compute(replace(shot, obliquity_deg=77.5))
    assert res.bracket.incomplete_reason == ""


def test_kernel_reports_the_lprnt_table_row(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """Base-first region (T/D = .15, OB = 70): the M79lprnt.bas row with that
    program's own constants (fixture lprnt_basefirst_8in_70deg)."""
    kernel = M79APCLCKernel()
    shot = _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, projectile_diameter_in=8.0,
                 projectile_weight_lb=300.0, plate_thickness_in=1.2, obliquity_deg=70.0,
                 striking_velocity_fps=1115.0)
    res = kernel.compute(shot)
    inter = res.intermediates
    assert inter["BFPEN"] == 1.0 and inter["NBL_NF_printed"] == 1120.0
    assert inter["LPRNT_NF_columns_printed"] == 1.0
    assert inter["LPRNT_NBL_NF_printed"] == 1120.0
    assert inter["LPRNT_EnergyNF_printed"] == 96906.0
    assert inter["LPRNT_EnergyNFNormal_printed"] == 11336.0
    row = kernel.table_row(shot)
    assert row is not None and inter["EnergyNF_ft_lbs_in3"] == row.energy_nf_ft_lbs_in3
    assert "Base-First Penetration occurred at given Striking Velocity." in res.notes


# ----- What the program models (scope caution) --------------------------------


def _bas_print_text(first: int, last: int) -> str:
    """The text PRINTed by M79apclc.bas physical lines first..last, with the
    line breaks and indentation of the PRINT statements closed up."""
    listing = (Path(__file__).resolve().parents[1] / "Docs" / "M79APCLC"
               / "M79apclc.bas").read_text(encoding="latin-1").splitlines()
    quoted = [re.search(r'PRINT "([^"]*)"', line).group(1) for line in listing[first - 1:last]]
    return " ".join(" ".join(quoted).split())


def test_scope_statement_is_the_programs_own_text() -> None:
    """Every quotation in PROGRAM_SCOPE is on the BAS lines it cites."""
    from alpheidae.calc.m79apclc import PROGRAM_SCOPE

    title = _bas_print_text(3, 4)
    opening = _bas_print_text(13, 14)
    quotes = re.findall(r'"([^"]+)"', PROGRAM_SCOPE)
    assert quotes == [
        "PROJECTILES LIKE WWII U.S. ARMY 3-INCH M79 AP SHOT",
        "assumes no projectile damage ever occurs. The projectile has no AP cap, "
        "hood, or windscreen, and no explosive filler cavity, only a tracer",
    ]
    assert quotes[0] in title
    assert quotes[1] in opening
    assert "(M79apclc.bas:3-4, 13-14)" in PROGRAM_SCOPE


def test_capped_shell_gets_a_scope_warning_and_the_same_numbers(
    armor_us_sts_b_wwii, shell_us_ap_mk8,
) -> None:
    """The program asks only for a diameter and a weight, so the limit is
    computed; the caution says what the shell has that the program's
    projectile does not."""
    from alpheidae.calc.m79apclc import (
        CAPPED_NAVY_AP_COMPARISON,
        PROGRAM_SCOPE,
        scope_departures,
    )

    kernel = M79APCLCKernel()
    note = kernel.applicable(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8))
    assert note.level is Applicability.WARN
    assert scope_departures(shell_us_ap_mk8) == [
        "a hard AP cap", "a windscreen", "a 40.9 lb burster"]
    assert note.message == (
        f"{PROGRAM_SCOPE}. US_AP_Mk8 is recorded with a hard AP cap, a windscreen "
        "and a 40.9 lb burster; the program is given only its diameter and total "
        f"weight and computes as for a solid shot of that size and weight. "
        f"{CAPPED_NAVY_AP_COMPARISON}"
    )
    res = kernel.compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8))
    assert res.applicability == note
    assert res.naval_limit_fps == m79apclc_navy_ballistic_limit(
        12.0, 16.0, 2700.0, 30.0, 1.0, 25.0)


def test_scope_departures_use_only_what_the_record_states() -> None:
    from alpheidae.calc.m79apclc import scope_departures, scope_warning
    from alpheidae.data.models import CapType, Shell, ShellType

    def shell(**fields) -> Shell:
        base = dict(id="XX_test", type=ShellType.AP, weight_lb=15.0, weight_kg=6.8)
        base.update(fields)
        return Shell(**base)

    # A plain shot: nothing recorded that the program does not model.
    shot = shell()
    assert scope_departures(shot) == [] and scope_warning(shot) == ""
    assert scope_departures(shell(burster_lb=0.0)) == []
    # Recorded fields.
    assert scope_departures(shell(cap_type=CapType.SOFT)) == ["a soft AP cap or hood"]
    assert scope_departures(shell(windscreen=True)) == ["a windscreen"]
    assert scope_departures(shell(burster_lb=1.5)) == ["a 1.5 lb burster"]
    # Where a field is silent, the type designation speaks.
    assert scope_departures(shell(type=ShellType.APC)) == ["an AP cap (shell type APC)"]
    assert scope_departures(shell(type=ShellType.APCBC)) == [
        "an AP cap (shell type APCBC)", "a ballistic cap (shell type APCBC)"]
    assert scope_departures(shell(type=ShellType.HE)) == [
        "an explosive filler (shell type HE)"]
    assert scope_departures(shell(type=ShellType.COMMON, burster_lb=2.0)) == [
        "a 2 lb burster"]
    # One departure reads without a list.
    assert "is recorded with a windscreen; the program" in scope_warning(shell(windscreen=True))


def test_plain_shot_is_inside_the_program(armor_us_sts_b_wwii) -> None:
    """The M79 itself: 3 in, 15 lb, no cap, no windscreen, no filler."""
    from alpheidae.data.models import Shell, ShellType

    m79 = Shell(id="US_3in_M79_AP_shot", type=ShellType.AP, weight_lb=15.0,
                weight_kg=6.8, burster_lb=0.0)
    res = M79APCLCKernel().compute(_shot(
        armor_us_sts_b_wwii, m79, projectile_diameter_in=3.0, projectile_weight_lb=15.0,
        plate_thickness_in=3.0, obliquity_deg=0.0, striking_velocity_fps=1500.0))
    assert res.applicability.level is Applicability.OK
    assert res.applicability.message == ""


def test_every_shipped_shell_is_outside_the_programs_projectile() -> None:
    """The shipped registry holds naval shells only: each has a cap, a
    windscreen or a filler on record, so M79APCLC warns on every one."""
    from alpheidae.calc.m79apclc import scope_departures
    from alpheidae.data.loader import load_all

    shells = [shell for gun in load_all().guns.values() for shell in gun.shells]
    assert len(shells) > 80
    assert [shell.id for shell in shells if not scope_departures(shell)] == []
