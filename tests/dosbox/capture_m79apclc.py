"""Capture M79apclc.exe / M79lprnt.exe outputs as named regression fixtures.

Runs Okun's original programs under DOSBox-Staging on the hand-picked cases
below and writes, per case, ``tests/fixtures/m79apclc/<name>.json`` (the
answers given, every number the program printed, the raw text) and
``<name>.txt`` (the raw text, for reading).

    .venv/Scripts/python.exe tests/dosbox/capture_m79apclc.py

A fixture-generation tool, not a pytest test; ``tests/test_m79apclc.py``
consumes the fixtures. The large generated corpus is separate: see
``tests/dosbox/m79_differential.py``.

Fixture JSON
------------
``inputs``           the answers, by name (prompt order is D, W, T, QA, OB, VS, PE
                     for M79apclc; D, W, T, QA, PE, OB for M79lprnt)
``printed``          every number / choice of sentence the EXE printed, keyed like
                     ``M79Run.printout()`` / ``M79lprntRow.printout()``; ``null``
                     when the program refused an answer; ``"nan"`` / ``"inf"``
                     stand for its ``-1.#IND`` / ``1.#INF``
``reprompt``         the BASIC variable whose question the program asked again
``expected_nbl_fps`` the printed Navy Ballistic Limit (kept from the first
                     generation of these fixtures)
``raw_output``       the program's text exactly as captured
"""

from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import dosbox_batch as db  # noqa: E402
import m79_differential as diff  # noqa: E402

FIXTURES_DIR = diff.FIXTURES_DIR
FIXTURES_DIR.mkdir(parents=True, exist_ok=True)


@dataclasses.dataclass(frozen=True)
class M79Case:
    """One M79APCLC scenario. Fields are in the program's prompt order."""

    name: str
    diameter_in: float
    weight_lb: float
    plate_thickness_in: float
    plate_quality_factor: float
    obliquity_deg: float
    striking_velocity_fps: float
    pct_elongation: float

    def as_case(self) -> dict:
        return dict(d=self.diameter_in, wt=self.weight_lb, ta=self.plate_thickness_in,
                    qa=self.plate_quality_factor, ob=self.obliquity_deg,
                    vs=self.striking_velocity_fps, pe=self.pct_elongation)


@dataclasses.dataclass(frozen=True)
class LprntCase:
    """One single-row M79LPRNT run (minimum = maximum plate thickness).
    Fields are in that program's prompt order."""

    name: str
    diameter_in: float
    weight_lb: float
    plate_thickness_in: float
    plate_quality_factor: float
    pct_elongation: float
    obliquity_deg: float

    def as_case(self) -> dict:
        return dict(d=self.diameter_in, wt=self.weight_lb, ta=self.plate_thickness_in,
                    qa=self.plate_quality_factor, pe=self.pct_elongation,
                    ob=self.obliquity_deg)


CASES: list[M79Case] = [
    # --- the original twelve ------------------------------------------------
    M79Case("default", 3.0, 15.0, 3.0, 1.0, 0.0, 1500.0, 25.0),
    M79Case("m79_3in_30deg", 3.0, 15.0, 3.0, 1.0, 30.0, 1500.0, 25.0),
    M79Case("m79_3in_60deg", 3.0, 15.0, 3.0, 1.0, 60.0, 1500.0, 25.0),
    M79Case("iowa_classB_normal", 16.0, 2700.0, 12.0, 1.0, 0.0, 2000.0, 25.0),
    M79Case("iowa_classB_30deg", 16.0, 2700.0, 12.0, 1.0, 30.0, 2000.0, 25.0),
    M79Case("iowa_classB_45deg", 16.0, 2700.0, 12.0, 1.0, 45.0, 2000.0, 25.0),
    M79Case("bismarck_homog_normal", 14.96, 1764.0, 14.0, 1.0, 0.0, 2200.0, 25.0),
    M79Case("bismarck_homog_30deg", 14.96, 1764.0, 14.0, 1.0, 30.0, 2200.0, 25.0),
    M79Case("bismarck_wotanhart_pe18", 14.96, 1764.0, 14.0, 1.0, 0.0, 2200.0, 18.0),
    M79Case("thin_plate_high_ob", 8.0, 300.0, 3.0, 1.0, 60.0, 2200.0, 25.0),
    M79Case("italian_pqf098", 12.0, 1500.0, 10.0, 0.98, 20.0, 2000.0, 17.0),
    M79Case("8in_thin_normal", 8.0, 335.0, 4.0, 1.0, 0.0, 2400.0, 25.0),
    # --- base-first region: nose-first limit above the ballistic limit --------
    # (M79apclc.bas:288-297, 75-77, 316, 324)
    M79Case("basefirst_8in_70deg_vs_between", 8.0, 300.0, 1.2, 1.0, 70.0, 1115.0, 25.0),
    M79Case("basefirst_8in_70deg_vs_above_nf", 8.0, 300.0, 1.2, 1.0, 70.0, 1270.0, 25.0),
    M79Case("basefirst_8in_70deg_vs_below", 8.0, 300.0, 1.2, 1.0, 70.0, 1010.0, 25.0),
    M79Case("basefirst_16in_72deg_thin", 16.0, 2700.0, 1.5, 1.0, 72.0, 794.0, 25.0),
    M79Case("basefirst_16in_66deg_vs_at_nbl", 16.0, 2700.0, 2.4, 1.0, 66.0, 885.0, 25.0),
    M79Case("basefirst_td0p1_exact_70deg", 8.0, 300.0, 0.8, 1.0, 70.0, 816.0, 25.0),
    # --- region edges -----------------------------------------------------------
    M79Case("edge_ob67p5_thin_plate", 16.0, 2700.0, 1.5, 1.0, 67.5, 799.0, 25.0),
    M79Case("edge_ob65_td0p15", 16.0, 2700.0, 2.4, 1.0, 65.0, 1023.0, 25.0),
    M79Case("edge_td0p25_ob70", 16.0, 2700.0, 4.0, 1.0, 70.0, 1960.0, 25.0),
    M79Case("edge_ob47p5_thick", 16.0, 2700.0, 12.0, 1.0, 47.5, 1906.0, 25.0),
    M79Case("ob80_taken_as_79p9999", 8.0, 300.0, 1.2, 1.0, 80.0, 2059.0, 25.0),
    M79Case("ob_0p004_exit_shortcut", 8.0, 335.0, 4.0, 1.0, 0.004, 2400.0, 25.0),
    # --- one case per thickness row (M79apclc.bas:177-187) ---------------------
    M79Case("row01_16in_t0p15", 16.0, 2700.0, 0.15, 1.0, 30.0, 67.0, 25.0),
    M79Case("row02_10in_t0p3", 10.0, 500.0, 0.3, 1.0, 30.0, 139.0, 25.0),
    M79Case("row03_10in_t0p6", 10.0, 500.0, 0.6, 1.0, 30.0, 210.0, 25.0),
    M79Case("row04_10in_t0p9", 10.0, 500.0, 0.9, 1.0, 30.0, 291.0, 25.0),
    M79Case("row05_10in_t2p0", 10.0, 500.0, 2.0, 1.0, 30.0, 625.0, 25.0),
    M79Case("row06_10in_t3p5", 10.0, 500.0, 3.5, 1.0, 30.0, 1044.0, 25.0),
    M79Case("row08_6in_t9", 6.0, 105.0, 9.0, 1.0, 10.0, 2611.0, 25.0),
    M79Case("row09_3in_t7p5", 3.0, 15.0, 7.5, 1.0, 0.0, 3416.0, 25.0),
    M79Case("row10_3in_t10p5", 3.0, 15.0, 10.5, 1.0, 0.0, 3500.0, 25.0),
    M79Case("row11_3in_t15", 3.0, 15.0, 15.0, 1.0, 0.0, 3500.0, 25.0),
    # --- plate quality / elongation ---------------------------------------------
    M79Case("pe10_d8_no_effect", 8.0, 335.0, 4.0, 1.0, 0.0, 2400.0, 10.0),
    M79Case("pe10_d16_largest_effect", 16.0, 2700.0, 12.0, 1.0, 30.0, 2000.0, 10.0),
    M79Case("pe20_iowa_30deg", 16.0, 2700.0, 12.0, 1.0, 30.0, 2000.0, 20.0),
    M79Case("qa085_ob75", 14.0, 1500.0, 5.0, 0.85, 75.0, 3207.0, 25.0),
    # --- no complete penetration just under the limit (no holing output) -----
    M79Case("iowa_30deg_vs_1200_no_penetration", 16.0, 2700.0, 12.0, 1.0, 30.0, 1200.0, 25.0),
    # --- rounded comparisons: VS at the rounded limit, below the limit itself -
    M79Case("vs_at_rounded_nbl_ob15", 16.0, 2700.0, 2.5, 1.0, 15.0, 336.0, 25.0),
    M79Case("vs_at_rounded_nbl_ob45", 16.0, 2700.0, 12.0, 1.0, 45.0, 1470.0, 25.0),
    # --- 7.72 / 5.12 is the SINGLE 1.5078125 exactly: PRINT shows 1.507813 ------
    M79Case("t_over_d_print_tie", 5.12, 83.3, 7.72, 0.96, 20.38, 1931.0, 18.0),
    # --- a limit of exactly 2274.5: printed INT(x + .5) = 2275, and VS = 2274
    #     is no penetration (round-half-even would say 2274) ---------------------
    M79Case("nbl_exactly_half_prints_up", 14.0, 1500.0, 8.05, 0.98, 60.0, 2274.0, 17.1),
    # --- thickness-row ties decided in single precision (QA != 1) -------------
    M79Case("row_tie_6p1in_3cal_qa095", 6.1, 125.0, 18.3, 0.95, 20.0, 3500.0, 22.0),
    M79Case("row_tie_13p4in_3cal_qa096", 13.4, 1323.0, 40.2, 0.96, 20.0, 3500.0, 18.0),
    M79Case("row_tie_13p4in_0p1cal_qa095", 13.4, 1323.0, 1.34, 0.95, 20.0, 1000.0, 22.0),
    # --- 6-caliber plate taken as 5.99999 calibers (M79apclc.bas:37) ----------
    M79Case("t6cal_3in_t18", 3.0, 15.0, 18.0, 1.0, 0.0, 3500.0, 25.0),
    M79Case("t6cal_6in_t36_energy", 6.0, 88.6, 36.0, 1.0, 77.72, 3500.0, 25.0),
    # --- the input tests (M79apclc.bas:36, 46, 54, 61) -------------------------
    M79Case("min_thickness_3in_asked_again", 3.0, 15.0, 0.003, 1.0, 0.0, 1500.0, 25.0),
    M79Case("min_thickness_8in_accepted", 8.0, 300.0, 0.008, 1.0, 0.0, 1500.0, 25.0),
    M79Case("thickness_above_6cal_asked_again", 3.0, 15.0, 18.0001, 1.0, 0.0, 1500.0, 25.0),
    M79Case("ob_above_80_asked_again", 8.0, 300.0, 4.0, 1.0, 80.001, 1500.0, 25.0),
    M79Case("vs_above_3500_asked_again", 8.0, 300.0, 4.0, 1.0, 20.0, 3500.001, 25.0),
    M79Case("pe_below_10_asked_again", 8.0, 300.0, 4.0, 1.0, 20.0, 1500.0, 9.9),
    # --- a limit that rounds to 0 ft/s: the EXE prints -1.#IND and 1.#INF ------
    M79Case("nbl_rounds_to_zero", 8.0, 300.0, 0.008, 0.000001, 0.0, 1500.0, 25.0),
]

LPRNT_CASES: list[LprntCase] = [
    LprntCase("lprnt_default", 3.0, 15.0, 3.0, 1.0, 25.0, 0.0),
    LprntCase("lprnt_iowa_30deg", 16.0, 2700.0, 12.0, 1.0, 25.0, 30.0),
    LprntCase("lprnt_bismarck_wh_pe18", 14.96, 1764.0, 14.0, 0.96, 18.0, 0.0),
    LprntCase("lprnt_basefirst_8in_70deg", 8.0, 300.0, 1.2, 1.0, 25.0, 70.0),
    LprntCase("lprnt_basefirst_16in_72deg", 16.0, 2700.0, 1.5, 1.0, 25.0, 72.0),
    LprntCase("lprnt_thin_80deg", 8.0, 300.0, 1.2, 1.0, 25.0, 80.0),
    LprntCase("lprnt_nbl_over_3500", 3.0, 15.0, 10.5, 1.0, 25.0, 0.0),
    LprntCase("lprnt_nf_rounds_to_nbl", 16.0, 2700.0, 1.76, 1.0, 25.0, 66.0),
]


def _typed(value: float) -> bytes:
    """An answer typed the way the first generation of these fixtures typed
    it ("3.0", "14.96"), so their captured text stays byte-identical."""
    return db.line(repr(float(value)))


def _apclc_script(case: M79Case) -> bytes:
    c = case.as_case()
    return db.script(*(_typed(c[k]) for k in diff.APCLC_INPUTS),
                     db.key("N"), db.key("N"), db.key("N"))


def _lprnt_script(case: LprntCase) -> bytes:
    """Minimum and maximum thickness are the same answer; for the plain
    cases captured here no step is asked for and no question is skipped
    (M79lprnt.bas:39, 41)."""
    c = case.as_case()
    assert diff.lprnt_question_flow(c) == (False, False), case
    return db.script(_typed(c["d"]), _typed(c["wt"]), _typed(c["ta"]), _typed(c["ta"]),
                     _typed(c["qa"]), _typed(c["pe"]), _typed(c["ob"]), db.key("N"))


def _jsonable(printed: dict | None) -> dict | None:
    if printed is None:
        return None
    return {k: diff._encode(v) for k, v in printed.items()}


def _write(name: str, inputs: dict, exe: dict, text: str | None) -> None:
    if exe["status"] == "error":
        raise RuntimeError(f"case {name!r}: no usable EXE output: {exe.get('detail')}")
    printed = exe.get("printed")
    record = {
        "name": name,
        "inputs": inputs,
        "expected_nbl_fps": None if printed is None else printed.get("nbl_fps"),
        "printed": _jsonable(printed),
        "reprompt": exe.get("prompt"),
        "raw_output": text,
    }
    (FIXTURES_DIR / f"{name}.json").write_text(json.dumps(record, indent=2))
    (FIXTURES_DIR / f"{name}.txt").write_text(text or "")


def main() -> None:
    print(f"Capturing {len(CASES)} M79apclc.exe fixtures via DOSBox-Staging...")
    texts = db.run_batch(db.M79APCLC_EXE, [_apclc_script(c) for c in CASES])
    for case, text in zip(CASES, texts, strict=True):
        exe = diff.parse_m79apclc(text)
        _write(case.name, dataclasses.asdict(case), exe, text)
        if exe["status"] == "ok":
            print(f"  {case.name:40s} NBL = {exe['printed']['nbl_fps']} fps")
        else:
            print(f"  {case.name:40s} program asked again for {exe['prompt']}")

    print(f"Capturing {len(LPRNT_CASES)} M79lprnt.exe fixtures (printer output captured)...")
    texts = diff.run_printing_batch(db.M79LPRNT_EXE, [_lprnt_script(c) for c in LPRNT_CASES])
    for lcase, text in zip(LPRNT_CASES, texts, strict=True):
        exe = diff.parse_m79lprnt(text)
        _write(lcase.name, dataclasses.asdict(lcase), exe, text)
        printed = exe["printed"]
        print(f"  {lcase.name:40s} NBL = {printed['nbl_fps']} fps, "
              f"NBLNF = {printed['nbl_nf_fps']}")

    print(f"Fixtures saved to: {FIXTURES_DIR}")


if __name__ == "__main__":
    main()
