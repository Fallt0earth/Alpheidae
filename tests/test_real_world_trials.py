"""The ports beside real plates: proving-ground trials, specifications, and
Okun's own printed numbers.

Data: Docs/test_validation_data/ (see its README.md for where each file
came from and RESULTS.md for the full tables). Case construction:
tests/real_world_trials.py. Pinned port outputs:
tests/real_world_trials_pinned.py, regenerated only by
tools/export_real_world_trials_validation.py.

Run from the project root:

    QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest tests/test_real_world_trials.py -v

WHAT THESE TESTS ARE FOR. They measure; they do not grade. FACEHARD and
M79APCLC are ported line for line, so how far a prediction lies from a
measured plate is a property of Okun's model, and no test here fails
because a residual is large. The tests assert three things only:

  (a) the data files are the files that were transcribed: row counts, and
      the arithmetic that ties their columns together (NPG's percent-of-
      sketch values, Hershey's U);
  (b) the port's output for every row equals the value pinned when the
      tables were generated, so any change to the port, intended or not,
      shows up here as a diff against a real trial;
  (c) one loose sanity bound whose only job is to catch a unit or
      convention slip in the mapping (see SANITY below).

The exception is Okun's own printed FACEHARD 8.0 output, which the port
must reproduce: there the tests compare with the original program run on
the same inputs under DOSBox, to zero tolerance.

RESIDUALS AS GENERATED (port minus measured, % of measured; the pin file
and RESULTS.md are authoritative, this is a reading aid):

  FACEHARD, measured limits
    Japanese production VH (NPG 5-47), armor 16        n=3   -0.1 / -0.0 / +5.7
    US average Class A (NPG 5-47), armor 20            n=4   -1.2 .. +1.1
      the same rows as armor 21                        n=4   +0.9 .. +7.1
    WWII 13.5-in average (NPG 1183-45), armor 20       n=2   +1.3, -1.7
    experimental VH plate 3133, as VH (armor 16)       n=2   -14.8, -13.5
      the same plate as KC n/A (armor 10)              n=2   -5.5, -4.1
    experimental VH plate 3109 (British), as VH        n=4   -15.2 .. -23.3
      the same plate as KC n/A                         n=4   -7.9 .. -13.4
    German KC n/A plates, armor 10 / armor 9           n=2   -6.5, -3.3 / -11.4, -8.3
    US plate 1G469A1, armor 20 / armor 21              n=2   -2.1, -3.3 / -0.1, -1.2
    ex-OKLAHOMA Bethlehem plate, armor 19 / armor 22   n=1   +5.5 / -4.6
  FACEHARD, one-sided bounds satisfied
    O.S. 751 Rev K Class A (limit above)               100 of 104
    O.S. 696 Rev J vs Class A (limit below)            112 of 122
    ex-OKLAHOMA bracketing bounds                      5 of 7
    USNTMJ O-19 proof (3) and O-16 side armor (10)     13 of 13
  FACEHARD, single shots on the right side of the Navy limit
    NPG 5-47 Class A plates                            13 of 19
    ex-OKLAHOMA                                        9 of 14
    Vickers 12-in Mk VIIA, capped                      2 of 7 (armor 12), 3 of 7 (armor 13)
    Vickers 12-in Mk VIIA, cap removed                 11 of 13, 12 of 13
    HOOD 1919 / MONTANA 1942                           6 of 6 / 4 of 5
  M79APCLC vs the 3-in M79 shot (NPG 2-46, one page)
    limit from corrected F                             n=18  median +0.15, -0.7 .. +2.7
    limit from uncorrected F (plates as tested)        n=22  median +1.5,  -3.1 .. +9.2

Systematic, and said plainly: every one-off plate (the two experimental VH
plates, the two German plates, the best US plate) is stronger than the
port's class average, by up to 15 %; and for the capped British 12-in
Mk VIIA the port's limit is 11 to 19 % too low on 8-in KC plate (armor
entry 12; 7 to 15 % with entry 13). Rows the
model was fitted to (US averages, production VH, the M79 itself) agree to
about 2 %, which shows the port returns the fit, not that the fit predicts.
"""

from __future__ import annotations

import dataclasses
import math
import re
from pathlib import Path

import pytest

from alpheidae.calc.facehard.nbl_pipeline import FacehardInputs, compute_facehard_nbl_hbl
from alpheidae.calc.m79apclc import m79apclc_navy_ballistic_limit
from tests import real_world_trials as T
from tests import real_world_trials_pinned as PIN

REPO_ROOT = Path(__file__).resolve().parents[1]

# SANITY. Not a tolerance on the model. A predicted limit further than this
# factor from the measured limit or bound means the row was mapped wrongly.
# The window is set by the mistakes it has to catch, not by the residuals:
# feet for metres moves a velocity by 3.28; on the limit rows here an
# obliquity taken from the plate face instead of the normal moves FACEHARD's
# limit by a factor of 2.1 or more, and a thickness in centimetres read as
# inches by 2.2 or more (test_what_the_sanity_bound_can_catch). Okun's own
# expectation for a correctly described plate is 5-10 %.
# It does NOT catch pounds taken for kilograms in FACEHARD: a 2.2-fold
# weight error moves the limit only by 0.88 or 1.14. Weights are guarded
# elsewhere: NPG's printed percent-of-sketch goes as the square root of the
# weight, and the recheck tests above reproduce it to half a point.
SANITY_LOW, SANITY_HIGH = 0.70, 1.43
# Single shots are fired to bracket the limit, not at it, so the window on
# predicted limit / striking velocity is wider: a factor of two.
SHOT_LOW, SHOT_HIGH = 0.5, 2.0

RESULTS = [(c, T.predict(c)) for c in T.facehard_cases()]
DATASETS = sorted({c.dataset for c, _ in RESULTS})


def _dm(text: str) -> float:
    """'29-40' or 29°40' -> decimal degrees."""
    a, b = re.split(r"[-°]", text.replace("'", ""))[:2]
    return int(a) + int(b) / 60.0


# ============================================================== (a) the data


@pytest.mark.parametrize("name", sorted(T.EXPECTED_ROWS))
def test_data_file_row_count(name: str) -> None:
    rows = T.load(name)
    assert len(rows) == T.EXPECTED_ROWS[name]
    width = len(rows[0])
    assert all(len(r) == width and None not in r for r in rows), "ragged row"


def test_every_row_is_either_run_or_accounted_for() -> None:
    """Rows used by a case plus rows listed in EXCLUDED equal the file."""
    used: dict[str, set[int]] = {}
    source = {
        "npg547_limits": "npg_5-47_limits_and_reference_plates.csv",
        "npg547_shots": "npg_5-47_japanese_heavy_armor_shots.csv",
        "oklahoma_limits": "npg_1183-45_ex_oklahoma_classA_limits.csv",
        "oklahoma_shots": "npg_1183-45_ex_oklahoma_classA_shots.csv",
        "vickers12": "adm186-169_vickers_12in_mk7a_vs_kc_20deg.csv",
        "hood1919": "hood_1919_dno_trials.csv",
        "montana": "usn_1942_montana_20in_classA_barbette_plate_shots.csv",
        "vh3109": "uk_atc_1947_japanese_vh_plate_3109_limits.csv",
        "os751_classA": "buord_os751_revK_armor_acceptance_specs.csv",
        "os696_classA": "buord_os696_revJ_projectile_acceptance_specs.csv",
        "usntmj_o19_proof": "usntmj_o19_type91_projectile_proof_conditions.csv",
        "usntmj_o16_side": "usntmj_o16_japanese_armor_acceptance_spec.csv",
    }
    for c, _ in RESULTS:
        used.setdefault(source[c.dataset], set()).add(c.row)
    used["npg_2-46_table1_3in_m79_vs_homogeneous.csv"] = {
        c.row for c in T.m79_cases()}
    used["npg_12-44_tables1-2_3in_m79_vs_homogeneous.csv"] = {
        c.row for c in T.m79_cases_npg_12_44()}
    used["okun_published_facehard80_predictions.csv"] = set(T.PRINTED_ROWS)
    used["okun_published_facehard80_exe_recheck.csv"] = set(range(22))
    used["okun_apshell_formula_predictions.csv"] = {r["row"] for r in T.apshell_soft_rows()}
    excluded: dict[str, int] = {}
    for name, n, _why in T.EXCLUDED:
        excluded[name] = excluded.get(name, 0) + n
    for name, total in T.EXPECTED_ROWS.items():
        assert len(used.get(name, ())) + excluded.get(name, 0) == total, name


def test_npg_5_47_percent_of_sketch_recomputes() -> None:
    """The %VL printed beside each of the 33 shots follows from its
    thickness, obliquity and velocity by the formula the report prints on
    p.2 (standard projectile weights). All 33 agree within 0.41; 19 within
    0.15. The larger differences are constant per plate, i.e. a property of
    how NPG read its sketch, not of the transcription."""
    worst, close = 0.0, 0
    for r in T.load("npg_5-47_japanese_heavy_armor_shots.csv"):
        ob = _dm(r["obliquity_as_printed_deg_min"])
        assert ob == pytest.approx(float(r["obliquity_deg_from_normal"]), abs=6e-4)
        v100 = T.vl100(float(r["plate_thickness_in"]), float(r["projectile_diameter_in"]),
                       float(r["projectile_weight_lb"]), ob)
        calc = 100.0 * float(r["striking_velocity_fps"]) / v100
        assert f"{calc:.1f}" == r["check_pctVL_recomputed"]
        diff = abs(calc - float(r["pct_VL_as_printed"]))
        worst = max(worst, diff)
        close += diff <= 0.15
    assert worst <= 0.41
    assert close == 19


def test_npg_5_47_limit_conversion_is_the_sketch_formula() -> None:
    """The DERIVED ft/sec columns of the limits file are the printed
    percentage of the sketch velocity at the nominal gauge, nothing else."""
    n = 0
    for r in T.load("npg_5-47_limits_and_reference_plates.csv"):
        if not r["plate_gauge_in_used_for_conversion"]:
            assert r["DERIVED_limit_fps_low"] == ""
            continue
        v100 = T.vl100(float(r["plate_gauge_in_used_for_conversion"]),
                       float(r["projectile_diameter_in"]), float(r["projectile_weight_lb"]),
                       float(r["obliquity_deg_from_normal_nominal"]))
        lo, hi = T.band(r["limit_pct_of_OrdSk78841_as_printed"])
        assert r["DERIVED_VL100_fps_at_nominal_gauge"] == f"{v100:.0f}"
        assert r["DERIVED_limit_fps_low"] == f"{v100 * lo / 100.0:.0f}"
        assert r["DERIVED_limit_fps_high"] == f"{v100 * hi / 100.0:.0f}"
        n += 1
    assert n == 35


def test_ex_oklahoma_percent_nbl_recomputes() -> None:
    """Seven of the eight shots reproduce their printed %NBL within 0.2. The
    eighth, impact 29871, does not (81.5 against a printed 81.0, with the
    velocity and percentage of impact 29769 repeated): a slip in the
    transcription or the original, flagged in the file and in every table."""
    bad = []
    for r in T.load("npg_1183-45_ex_oklahoma_classA_shots.csv"):
        ob = _dm(r["obliquity_as_printed"])
        v100 = T.vl100(float(r["plate_thickness_in"]), 14.0, 1500.0, ob)
        calc = 100.0 * float(r["striking_velocity_fps"]) / v100
        if abs(calc - float(r["pct_NBL_as_printed"])) > 0.2:
            bad.append((r["impact_no"], round(calc, 1)))
            assert r["remarks"].startswith("INTERNAL INCONSISTENCY IN SOURCE")
    assert bad == [("29871", 81.5)]
    # Okun's bracketed ft/sec use 100 % = 1806 ft/sec at the nominal 13.5 in.
    assert round(T.vl100(13.5, 14.0, 1500.0, 30.0)) == 1806


def test_npg_2_46_u_column_recomputes() -> None:
    """U = (e/d) F^2 x 1e-8 reproduces the printed U of Hershey's Table I (F
    is the corrected coefficient where one is printed, the uncorrected one
    where that cell is blank). This is the identity that settles the '2' /
    '3' glyphs the scan leaves ambiguous, so it must hold on every row - and
    it does on all but seven, which are transcribed as printed: the five
    rows of plate 140037, whose U the page prints ten times too large, and
    two rows of the table's first page (see their legibility notes)."""
    agree = tenfold = unexplained = 0
    for name in ("npg_2-46_table1_3in_m79_vs_homogeneous.csv",
                 "npg_2-46_table1_3in_comm_mk3_ap_type_a_vs_homogeneous.csv"):
        for r in T.load(name):
            if not r["U_1e-8"]:
                assert not r["check_U_recomputed"]
                continue
            printed = r["U_1e-8"]
            f = float(r["F_corrected"] or r["F_uncorrected"])
            u = float(r["e_over_d"]) * f * f * 1e-8
            # The builder's own recomputation, to the decimals of the print
            # (at least two): the same number as here, to its last place.
            decimals = max(len(printed.split(".")[1]) if "." in printed else 0, 2)
            assert len(r["check_U_recomputed"].split(".")[1]) == decimals
            assert float(r["check_U_recomputed"]) == pytest.approx(u, abs=0.51 * 10 ** -decimals)
            if r["plate_number"] == "140037":
                assert float(printed) == pytest.approx(10.0 * u, rel=0.004)
                tenfold += 1
            elif (r["plate_number"], r["obliquity_deg_from_normal"]) in {
                    ("7404A", "2"), ("189679", "1")}:
                assert abs(u / float(printed) - 1.0) > 0.01
                unexplained += 1
            else:
                assert u == pytest.approx(float(printed), rel=0.004), (name, r["plate_number"])
                agree += 1
    assert (agree, tenfold, unexplained) == (159, 5, 2)


def test_npg_2_46_cosine_column_agrees_with_the_obliquity() -> None:
    """The printed cos(theta) is the cosine of the printed obliquity on every
    row that prints one: the identity that pins the obliquity digits."""
    n = 0
    for name in ("npg_2-46_table1_3in_m79_vs_homogeneous.csv",
                 "npg_2-46_table1_3in_comm_mk3_ap_type_a_vs_homogeneous.csv"):
        for r in T.load(name):
            if r["cos_theta_as_printed"]:
                cos = math.cos(math.radians(float(r["obliquity_deg_from_normal"])))
                assert cos == pytest.approx(float(r["cos_theta_as_printed"]), abs=0.0011)
                n += 1
    assert n == 166


def test_classes_are_okuns_menu_entries() -> None:
    """The class numbers used in tests/real_world_trials.py name what they
    are meant to name: checked against the menu text itself."""
    menu = pytest.importorskip("alpheidae.calc.facehard.projectile_menu")
    want = {
        (T.US, 16): ["3-in Mk 29-1/30-1", "8-in Mk 19-1-3"],
        (T.US, 17): ["8-in Mk 19-4-6"],
        (T.US, 18): ["6-in Mk 35-1-8", "16-in Mk 8-1-5"],
        (T.US, 19): ["8-in Mk 21-1-4", "14-in Mk 16-1-6", "16-in Mk 5-1-4", "Mk 5-6"],
        (T.US, 20): ["3-in Mk 29-2/30-2", "6-in Mk 35-9-11", "8-in Mk 21-5", "12-in Mk 18-1",
                     "14-in Mk 16-7-11", "16-in Mk 5-5", "Mk 8-6-8"],
        (T.GB, 8): ["12-in Mk 7A GREEN BOY"],
        (T.GB, 9): ["15-in Mark 5A GREEN BOY"],
        (T.GB, 16): ["non-Cardonald 17B"],
        (T.GB, 17): ["15-in Mk 17B 'Cardonald'"],
        (T.DE, 15): ["38cm L/4.4 APC (BISMARCK)"],
        (T.JP, 9): ["36, 41, & 46cm Type 91/1 APC"],
    }
    for (nation, index), needles in want.items():
        text = " ".join(menu.menu_text(nation, index).split())   # BAS pads with spaces
        for needle in needles:
            assert needle in text, (nation, index, needle, text)
    bas = (REPO_ROOT / "Docs" / "facehard" / "FH80SBM2.BAS").read_text(
        encoding="latin-1")
    for line in (
        "9. German Post-WWI KC 'n/A'",
        "10. German improved thick-plate KC n/A (1936-45)",
        "12. British average KC-type Armor manufactured 1912-21",
        "13. British average KC-type Armor manufactured 1922-30",
        "14. British average post-1930 Cemented Armor (CA)",
        "16. Japanese Vickers Hardened Armor (VH)",
        "17. U.S. Midvale Non-Cemented Class 'A' (1907-12",
        "19. U.S. average of all other (CKC, etc.) Class 'A' manufactured 1911-25",
        "20. U.S. average 1935-1943    Class 'A'",
        "21. U.S. average 1944-1950    Class 'A'",
        "22. Average of all other KC introduced before 1911",
        "4. Harveyized Nickel-Steel",
    ):
        assert line in bas, line
    # backing-material type 3 (SUB BACKPRINT)
    assert 'BKNGT3$ = "High Tensile Steel thru WWI' in bas


# ====================================================== (b) pinned predictions


@pytest.mark.parametrize("dataset", DATASETS)
def test_facehard_predictions_are_pinned(dataset: str) -> None:
    """The port's dispatched Navy and holing limits for every case of the
    dataset equal the values in tests/real_world_trials_pinned.py."""
    moved = []
    for c, p in RESULTS:
        if c.dataset != dataset:
            continue
        got = None if p.refused else (p.nbl, p.hbl)
        if got != PIN.FACEHARD[c.case_id]:
            moved.append(f"{c.case_id}: pinned {PIN.FACEHARD[c.case_id]}, port now {got}"
                         + (f" ({p.refused})" if p.refused else ""))
    assert not moved, "\n".join(moved)


def test_facehard_case_list_is_the_pinned_list() -> None:
    assert [c.case_id for c, _ in RESULTS] == list(PIN.FACEHARD)
    assert len(RESULTS) == 367


def test_no_case_is_refused() -> None:
    """Every row is an input FACEHD80 accepts. A ValueError here would mean
    "FACEHD80 would refuse this trial", which is worth knowing about."""
    assert [c.case_id for c, p in RESULTS if p.refused] == []


def test_summary_tables_are_pinned() -> None:
    """The residual, bound and confusion tables of RESULTS.md."""
    def keyed(table: dict) -> dict:
        return {" | ".join(k): v for k, v in table.items()}

    assert keyed(T.limit_table(RESULTS)) == PIN.LIMIT_TABLE
    assert keyed(T.bound_table(RESULTS)) == PIN.BOUND_TABLE
    assert keyed(T.shot_table(RESULTS)) == PIN.SHOT_TABLE


def test_counts_quoted_in_the_module_docstring() -> None:
    """The headline counts above, so that the docstring cannot quietly go
    stale. Counts only; no residual is asserted."""
    def bounds(dataset: str) -> tuple[int, int]:
        rows = [(c, p) for c, p in RESULTS if c.dataset == dataset and "bound" in c.kind]
        return (sum(T.bound_satisfied(c, p.value(c.quantity)) for c, p in rows), len(rows))

    def right_side(dataset: str, **match: object) -> tuple[int, int]:
        rows = [(c, p) for c, p in RESULTS if c.dataset == dataset and c.kind == "shot"
                and all(getattr(c, k) == v for k, v in match.items())]
        ok = sum((c.observed == "complete") == (c.measured >= p.nbl) for c, p in rows)
        return ok, len(rows)

    assert bounds("os751_classA") == (100, 104)
    assert bounds("os696_classA") == (112, 122)
    assert bounds("oklahoma_limits") == (5, 7)
    assert bounds("usntmj_o19_proof") == (3, 3)
    assert bounds("usntmj_o16_side") == (10, 10)
    assert right_side("npg547_shots") == (13, 19)
    assert right_side("oklahoma_shots") == (9, 14)
    assert right_side("vickers12", group="capped", armor=12) == (2, 7)
    assert right_side("vickers12", group="capped", armor=13) == (3, 7)
    assert right_side("vickers12", group="cap removed", armor=12) == (11, 13)
    assert right_side("vickers12", group="cap removed", armor=13) == (12, 13)
    assert right_side("hood1919") == (6, 6)
    assert right_side("montana") == (4, 5)


def test_os696_effective_limit_is_never_above_the_navy_limit() -> None:
    """O.S. 696 asks for a complete penetration "with no damage reducing
    explosive effectiveness". On every one of these rows FACEHD80's
    'Effective' Ballistic Limit is at or below its Navy limit (and does not
    depend on the body weight the specification does not give), so the Navy
    limit is the quantity the bound applies to."""
    for c, p in RESULTS:
        if c.dataset != "os696_classA":
            continue
        value, _line = T.effective_limit(c)
        assert value == PIN.OS696_EFFECTIVE[c.case_id], c.case_id
        assert value is not None and value <= p.nbl, c.case_id


# =========================================================== (c) sanity bound


def test_sanity_bound_on_limits_and_bounds() -> None:
    """See SANITY at the top of this module: a mapping check, not a grade."""
    for c, p in RESULTS:
        if c.kind == "shot":
            continue
        ratio = p.value(c.quantity) / c.measured
        assert SANITY_LOW <= ratio <= SANITY_HIGH, (c.case_id, round(ratio, 3))


def test_sanity_bound_on_shots() -> None:
    for c, p in RESULTS:
        if c.kind != "shot":
            continue
        ratio = p.nbl / c.measured
        assert SHOT_LOW <= ratio <= SHOT_HIGH, (c.case_id, round(ratio, 3))


def test_what_the_sanity_bound_can_catch() -> None:
    """The rationale of the sanity window, demonstrated on the 37 limit
    rows: a wrong obliquity convention or a thickness in the wrong unit
    throws every row out of the window; a pounds-for-kilograms slip does
    not (FACEHARD's limit goes as about the -1/6 power of the weight), which
    is why the weights are checked through NPG's percent-of-sketch instead."""
    limits = [(c, p.value(c.quantity)) for c, p in RESULTS if c.kind == "limit"]
    assert len(limits) == 37

    def moved(c: T.Case, base: float, **change: float) -> float:
        return T.predict(dataclasses.replace(c, **change)).value(c.quantity) / base

    for c, base in limits:
        if c.ob >= 20:
            assert moved(c, base, ob=90.0 - c.ob) > 2.0, c.case_id      # from the plate face
        assert moved(c, base, t=c.t * 2.54) > 2.0, c.case_id            # centimetres as inches
        assert 1.13 < moved(c, base, wt=c.wt / 2.20462) < 1.15, c.case_id   # kg as lb: not caught
        assert 0.87 < moved(c, base, wt=c.wt * 2.20462) < 0.89, c.case_id


# ========================================== M79APCLC: NPG Report 2-46 Table I


def test_m79apclc_predictions_are_pinned() -> None:
    """M79APCLC at its plate standard (quality 1.00, 25 % elongation) for
    every 3-in M79 row of Table I of NPG Report 2-46: the shot itself on
    homogeneous plate of e/d 0.08 to 1.68 at 0 to 49 degrees. The program is
    built on Hershey's analysis of this projectile, so the comparison (the
    next test, and section 6 of RESULTS.md) is the fit, not a prediction."""
    cases = T.m79_cases()
    assert len(cases) == 152
    assert [c.case_id for c in cases] == list(PIN.M79APCLC)
    for c in cases:
        v = T.predict_m79(c)
        assert v == pytest.approx(PIN.M79APCLC[c.case_id], abs=0.006), c.case_id
        for measured in (c.vl_uncorrected, c.vl_corrected):
            if measured is not None:
                assert SANITY_LOW <= v / measured <= SANITY_HIGH, c.case_id


def test_m79apclc_against_hersheys_table_as_reported() -> None:
    """The figures RESULTS.md and the checkpoint quote for M79APCLC against
    the 3-in M79: per cent, port minus measured, on plates the table does not
    mark as brittle or laminated. A quoted figure that moves fails here."""
    cases = [(c, T.predict_m79(c)) for c in T.m79_cases()]
    marked = [c for c, _ in cases if not c.standard_plate]
    assert sorted({c.footnote for c in marked}) == ["Brittle plate", "Laminated Plate"]
    assert len(marked) == 8
    corrected = [T.pct(v, c.vl_corrected) for c, v in cases
                 if c.standard_plate and c.vl_corrected is not None]
    uncorrected = [T.pct(v, c.vl_uncorrected) for c, v in cases if c.standard_plate]
    assert T.summary(corrected) == {
        "n": 106, "median": 0.18, "mean": 0.45, "min": -5.8, "max": 12.8, "max_abs": 12.8}
    assert T.summary(uncorrected) == {
        "n": 144, "median": 1.04, "mean": 1.69, "min": -6.64, "max": 17.52, "max_abs": 17.52}

    def median_of(low: float, high: float) -> tuple[int, float]:
        band = [T.pct(v, c.vl_corrected) for c, v in cases
                if c.standard_plate and c.vl_corrected is not None and low <= c.ob < high]
        return len(band), round(T.summary(band)["median"], 2)

    # Level to 35 degrees, high above: the bands of RESULTS.md section 6.
    assert [median_of(*b) for b in ((0, 5), (5, 25), (25, 35), (35, 50))] == [
        (42, 0.12), (24, 0.06), (26, 0.16), (14, 2.65)]


def test_m79apclc_against_npg_12_44_as_reported() -> None:
    """NPG Report 12-44 prints the M79's limit VELOCITY, and its weight, on
    single plates out to 60 degrees. Pinned as measured. The summary takes
    the rows where the limit is measured and the shot undeformed (the
    report's code E, or no code); the deformed, shattered and lower-bound
    rows are run and listed but kept out of it."""
    cases = T.m79_cases_npg_12_44()
    assert len(cases) == 17 and all(c.weight_lb == 15.0 for c in cases)
    assert [c.case_id for c in cases] == list(PIN.M79APCLC_NPG_12_44)
    residual = {}
    for c in cases:
        v = T.predict_m79_printed(c)
        assert v == pytest.approx(PIN.M79APCLC_NPG_12_44[c.case_id], abs=0.006), c.case_id
        residual[c.case_id] = T.pct(v, c.vl_printed)
    summary = [residual[c.case_id] for c in cases if c.in_summary]
    assert T.summary(summary) == {
        "n": 13, "median": 0.05, "mean": -2.29, "min": -16.63, "max": 3.23, "max_abs": 16.63}
    # Up to 30 degrees the port is within 4 %; the two large misses are thin
    # plate at 45 and 60 degrees, where this report and NPG 2-46 disagree
    # (RESULTS.md section 6).
    low = [residual[c.case_id] for c in cases if c.in_summary and c.ob <= 30.0]
    assert len(low) == 10 and max(abs(d) for d in low) < 4.1
    assert sorted(round(residual[c.case_id], 1) for c in cases
                  if c.in_summary and c.ob > 30.0) == [-16.6, -12.7, 0.5]


def test_npg_12_44_limit_velocity_follows_from_its_f() -> None:
    """The report's own definition, V = F sqrt(e) d / (41.57 sqrt(m) cos(theta)),
    ties the printed F and limit velocity of every M79 row: the print is
    0.2 to 0.5 % below the recomputed value on 17 rows of 18 and 1.05 %
    below on one (its e/d of 0.49 gives the printed figure with e = 1.47 in)."""
    worst = []
    for r in T.load("npg_12-44_tables1-2_3in_m79_vs_homogeneous.csv"):
        gauge = float(r["DERIVED_plate_gauge_in"])
        ob = float(r["obliquity_deg_from_normal"])
        recomputed = (float(r["F_value"]) * math.sqrt(gauge) * 3.0
                      / (41.57 * math.sqrt(float(r["projectile_weight_lb"]))
                         * math.cos(math.radians(ob))))
        worst.append(100.0 * (float(r["VL_fps_as_printed"].lstrip(">")) - recomputed) / recomputed)
    assert len(worst) == 18
    assert sum(1 for d in worst if -0.5 < d < -0.2) == 17
    assert min(worst) == pytest.approx(-1.05, abs=0.01)


def test_npg_4_46_body_weights_follow_from_the_printed_percentages() -> None:
    """NPG Report 4-46, Table I: body weight = mass x (1 - %cap - %windshield),
    given only where all three are read without doubt; the three shells it
    shares with NPG Report 3-47 agree within the rounding of the percentages;
    and the 3-in M79 is printed at 15.0 lb with no cap and no windshield."""
    rows = T.load("npg_4-46_table1_projectile_data_selected.csv")
    given = 0
    for r in rows:
        clear = all("[" not in r[k] and "?" not in r[k] and r[k] not in ("", "-")
                    for k in ("mass_lb_as_printed", "pct_cap_as_printed", "pct_ws_as_printed"))
        if not r["DERIVED_body_weight_lb"]:
            assert not clear, r["projectile_as_printed"]
            continue
        assert clear, r["projectile_as_printed"]
        pct = sum(0.0 if r[k] == "none" else float(r[k])
                  for k in ("pct_cap_as_printed", "pct_ws_as_printed"))
        body = float(r["mass_lb_as_printed"]) * (1.0 - pct / 100.0)
        assert float(r["DERIVED_body_weight_lb"]) == pytest.approx(body, abs=0.051)
        given += 1
    assert given == 34
    by_name = {r["projectile_as_printed"]: r for r in rows}
    for name, npg_3_47 in (('12" AP Mk 18-1', 1002.3), ('14" AP Mk 16-8', 1312.5),
                           ('16" AP Mk 8-6', 2355.6)):
        assert float(by_name[name]["DERIVED_body_weight_lb"]) == pytest.approx(npg_3_47, abs=1.3)
    m79 = by_name['3" AP M79']
    assert (m79["mass_lb_as_printed"], m79["pct_cap_as_printed"], m79["pct_ws_as_printed"]) == (
        "15.0", "none", "none")
    assert T.M79_W_LB == 15.0


def test_m79apclc_comparison_does_not_depend_on_the_assumed_weight() -> None:
    """The page does not print the shot's weight; 15 lb is assumed. The
    measured velocity (from F) and the predicted one scale with weight in
    the same way, so the residuals do not depend on the assumption."""
    c = T.m79_cases()[5]
    ratios = []
    for w in (14.0, 15.0, 16.0):
        measured = (42800.0 * math.sqrt(c.t) * 3.0
                    / (41.57 * math.sqrt(w) * math.cos(math.radians(c.ob))))
        ratios.append(m79apclc_navy_ballistic_limit(c.t, 3.0, w, c.ob, 1.0, 25.0) / measured)
    assert max(ratios) - min(ratios) < 1e-5


# =================================== Okun's own printed FACEHARD 8.0 numbers


def test_port_equals_facehd80_on_okuns_published_cases() -> None:
    """All 22 runs of okun_published_facehard80_exe_recheck.csv: the eight
    limit rows, the dispatched limits, the exit angle and the remaining
    velocity the original program printed are what the port computes."""
    rows = T.load("okun_published_facehard80_exe_recheck.csv")
    assert all(r["exe_outcome"] == "results" for r in rows)
    assert all(r["port_vs_exe"] == "identical" for r in rows)   # as captured
    for r in rows:
        assert T.recheck_port(r) == T.recheck_exe(r), r["case_id"]


def test_okuns_printed_numbers() -> None:
    """Okun's printed value, the original program and the port, row by row.

    Where his text states every input that can move the number, the port
    must reproduce it within 1 ft/sec. It does, on seven of the eight such
    rows. The eighth (row 0, a holing limit printed as 1424 ft/sec) is not
    reproduced by FACEHD80.EXE either, which prints 1585: recorded here as
    the exception, not waived.

    Where an input is not in his text (rows marked 'inferred'), nothing is
    required; the comparison is pinned and reported. With the readings
    listed in the recheck file, ten of those eleven numbers are exact; the
    eleventh is a deflection printed as 9.22 degrees where the program's
    exit angle gives 9.12.
    """
    got = {r["row"]: (r["printed"], r["exe"], r["port"], r["status"])
           for r in T.printed_comparison()}
    assert got == PIN.OKUN_PRINTED
    stated = [r for r in T.printed_comparison() if r["tier"] == "stated"]
    assert len(stated) == 8
    not_reproduced = [r["row"] for r in stated if abs(r["diff"]) > 1.0]
    assert not_reproduced == [0]
    statuses = [r["status"] for r in T.printed_comparison()]
    assert statuses.count("exact") == 15
    assert statuses.count("within 1 ft/sec") == 2
    assert statuses.count("NOT REPRODUCED") == 2


def test_okun_row_0_is_on_no_limits_page() -> None:
    """The printed pair of row 0 and row 1 is HL 1424 / NBL 1742 for a
    7.22-in plate, an 8-in 335-lb shell, 30 degrees. No armor entry and US
    projectile entry puts both numbers on one limits page, so 1424 is not a
    mis-selected menu item."""
    hits = []
    for armor in range(1, 26):
        for proj in range(1, 21):
            try:
                out = compute_facehard_nbl_hbl(FacehardInputs(
                    armor=armor, nation=T.US, projectile_index=proj,
                    plate_thickness_in=7.22, diameter_in=8.0, weight_lb=335.0,
                    obliquity_deg=30.0, body_weight_lb=272.6,
                    striking_velocity_fps=1742.0))
            except ValueError:
                continue
            page = {int(out.intermediates[k]) for k in T.ROW_KEYS}
            if any(abs(v - 1424) <= 1 for v in page) and any(abs(v - 1742) <= 1 for v in page):
                hits.append((armor, proj))
    assert hits == []


def test_limits_of_a_hard_capped_shell_do_not_depend_on_body_weight() -> None:
    """Okun does not print the body weights he typed for the VH-plate cases.
    The recheck file runs two of them at two body weights each: FACEHD80's
    limits page is identical, and so is the port's."""
    rows = {r["case_id"]: r for r in T.load("okun_published_facehard80_exe_recheck.csv")}
    for a, b in (("vh_a10_us19_mk21mod3", "vh_a10_us19_mk21mod3_wb300"),
                 ("vh_a10_gb16_15in", "vh_a10_gb16_15in_wb1749p6")):
        assert rows[a]["body_weight_lb"] != rows[b]["body_weight_lb"]
        for source in (T.recheck_exe, T.recheck_port):
            ra, rb = source(rows[a]), source(rows[b])
            for key in (*T.ROW_IDS, "NBL", "HBL"):
                assert ra[key] == rb[key], (a, key)


# ===================== FACEHARD 6.8 rows of apShellVsArmor (soft check only)


def test_apshell_facehard_6_8_rows_soft_check() -> None:
    """Okun's FACEHARD 6.8 figures beside the port (FACEHARD 8.0) for the 54
    Harvey-table rows that print their weights. REPORT ONLY: the program
    version differs, so nothing is asserted about agreement; the port's
    values are pinned so that a change is noticed.

    As generated (port minus printed, % of printed, 17-18 rows each):
    APC, no shatter assumed vs H1/N1: median +1.6 %, +0.7 to +4.3;
    AP, shatter + max damage vs H2/N2: median +2.0 %, +0.7 to +4.3;
    AP, shatter only vs H3/N3: median -8.2 %, -9.5 to -6.1."""
    rows = T.apshell_soft_rows()
    assert len(rows) == 54
    assert {r["row"]: r["US 3 / 4"] for r in rows} == PIN.APSHELL_FH80
    # the two pre-1910 US projectile pairs give the same limit rows
    assert all(r["US 3 / 4"] == r["US 5 / 6"] for r in rows)
