"""FACEHD80's results screens, character for character.

alpheidae.calc.facehard.report ports the code that prints FACEHARD 8.0's two
screens ("USUAL RESULTS" and "CALCULATED HOLING, NAVY, AND EFFECTIVE
BALLISTIC LIMITS"). Here its output is compared with what the ORIGINAL
program printed:

  * every run with outcome "results" in tests/fixtures/facehard/bulk/
    (21,191 screens captured from FACEHD80.EXE under DOSBox-Staging by
    tests/dosbox/fh_differential.py) — line lists must be EQUAL;
  * tests/fixtures/facehard/report_text_extra.jsonl.gz — 60 more runs of
    the EXE, captured the same way (fh_differential.run_exe) for the print
    branches and number formats the bulk corpus does not reach (see
    `EXTRA_RUNS_COVER`);
  * the 64 hand-picked fixtures in tests/fixtures/facehard/*.json, whose
    `raw_output_tail` holds the same screens with their leading and trailing
    blanks intact.

Together these 21,315 screens show every string the print port can emit except
one that FACEHD80 itself can never print (`NEVER_PRINTED_BY_FACEHD80`).

Normalisation applied to the bulk comparison — all of it, and why:

  1. The harness stores the EXE's text from the words "USUAL RESULTS", so
     the 30 blanks FACEHD80 prints before them (`PRINT SPC(30); "USUAL
     RESULTS"`, FH80MAIN.BAS:576) are missing from the corpus: the port's
     first line is compared without its leading blanks.
  2. The harness strips trailing whitespace from the END of the stored text,
     so the port's LAST line is compared without trailing blanks. (Trailing
     blanks of every other line are compared.)

Neither applies to the 64 legacy fixtures, which therefore check both the
30 blanks and the last line's trailing blank. Every corpus run answered "Y"
to "DISPLAY CALCULATED ... LIMITS? (Y/N)"; the port prints the same echo.

A third check ties the wording to the source: every string the print port
can emit must occur verbatim in FH80MAIN.BAS / FH80SBM1.BAS / FH80SBM2.BAS.
"""

from __future__ import annotations

import ast
import functools
import gzip
import json
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_DOSBOX_DIR = _TESTS / "dosbox"
if str(_DOSBOX_DIR) not in sys.path:
    sys.path.insert(0, str(_DOSBOX_DIR))

import fh_differential as fd  # noqa: E402

from alpheidae.calc.facehard import report  # noqa: E402
from alpheidae.calc.facehard.armor_info import FH80ArmorIndex  # noqa: E402
from alpheidae.calc.facehard.damage import (  # noqa: E402
    PENTYP_LABELS,
    PENTYP_LINES,
    DamageInputs,
    compute_facehard_damage,
)
from alpheidae.calc.facehard.nbl_pipeline import (  # noqa: E402
    FacehardInputs,
    compute_facehard_nbl_hbl,
)

pytestmark = pytest.mark.facehard_parity

_REPO = _TESTS.parent
_FIXTURES = _TESTS / "fixtures" / "facehard"
_EXTRA = _FIXTURES / "report_text_extra.jsonl.gz"
_BAS_FILES = ("FH80MAIN.BAS", "FH80SBM1.BAS", "FH80SBM2.BAS")

# Screens in the bulk corpus (outcome "results"). Pinned so that a truncated
# corpus cannot pass by having less to compare; update together with
# EXPECTED_RUNS in test_facehard_bulk_parity.py when the corpus is recaptured.
BULK_RESULT_SCREENS = 21191


def _port(inputs: FacehardInputs):
    """The port's two results for one shot, wired the way report.py needs."""
    limits = compute_facehard_nbl_hbl(inputs)
    damage = compute_facehard_damage(
        limits.intermediates,
        DamageInputs(
            vs_fps=inputs.striking_velocity_fps, ob_deg=inputs.obliquity_deg,
            plate_thickness_in=inputs.plate_thickness_in,
            diameter_in=inputs.diameter_in,
            body_weight_lb=inputs.body_weight_lb,
            armor=limits.armor_params,
            armor_idx=int(FH80ArmorIndex(inputs.armor)),
            proj=limits.projectile,
        ),
        markers=limits.markers,
    )
    return limits, damage


def _port_lines_as_stored(run: fd.FHRun) -> list[str]:
    """report.report_lines for a corpus run, with the two normalisations the
    corpus format needs (module docstring)."""
    lines = report.report_lines(*_port(fd.port_inputs(run)))
    lines[0] = lines[0].lstrip(" ")
    lines[-1] = lines[-1].rstrip()
    return lines


def _mismatches(pairs: list[tuple[fd.FHRun, dict]]) -> tuple[int, list[str]]:
    compared = 0
    bad: list[str] = []
    for run, exe in pairs:
        if exe["outcome"] != "results":
            continue
        compared += 1
        want = exe["text"].split("\n")
        got = _port_lines_as_stored(run)
        if got != want:
            where = next(
                (i for i, (a, b) in enumerate(zip(want, got, strict=False)) if a != b),
                min(len(want), len(got)),
            )
            bad.append(
                f"{run.compact()}: line {where + 1}\n"
                f"      exe : {want[where] if where < len(want) else '<no line>'!r}\n"
                f"      port: {got[where] if where < len(got) else '<no line>'!r}"
            )
    return compared, bad


def _name(path: Path) -> str:
    return path.name.removesuffix(".jsonl.gz")


_BULK_FILES = fd.corpus_files()


@functools.cache
def _bulk(path: Path) -> list[tuple[fd.FHRun, dict]]:
    return fd.load_corpus(path)


@pytest.mark.parametrize("path", _BULK_FILES, ids=_name)
def test_port_prints_what_facehd80_printed(path: Path) -> None:
    pairs = _bulk(path)
    compared, bad = _mismatches(pairs)
    assert compared == sum(1 for _, exe in pairs if exe["outcome"] == "results")
    assert compared > 0
    assert not bad, (
        f"{len(bad)} of {compared} screens differ from FACEHD80.EXE; first:\n  "
        + "\n  ".join(bad[:5])
    )


def test_every_bulk_results_screen_is_compared() -> None:
    total = sum(
        1 for path in _BULK_FILES for _, exe in _bulk(path)
        if exe["outcome"] == "results"
    )
    assert total == BULK_RESULT_SCREENS


# ----- print branches outside the bulk corpus --------------------------------

# What each labelled group of extra EXE runs is there for. The runs were found
# by searching the PORT for inputs that take the branch (the number-format
# ones were chosen by hand), then captured from FACEHD80.EXE with
# fh_differential.run_exe. The file holds one JSON object per line,
# {"label", "run": FHRun.compact(), "exe": run_exe's record}; to capture it
# again, or to add a run, pass `FHRun(**record["run"])` to run_exe and write
# the records back the same way (gzip, mtime 0).
EXTRA_RUNS_COVER = {
    "has_wrap": 'ONEPC$ + "has" fills the line, " Remaining Velocity =" starts a new one',
    "ftsec_wrap": '"ft/sec" does not fit after a four-digit VDPLUG and starts a new line',
    "it_has": '"If Proj not broken, it has Remaining Velocity" (no delta plug)',
    "wobble67": '"has est. 67% chance of wobbling due to change in direction."',
    "e_notation": "backing thicknesses QuickBASIC prints in E-notation",
    "number_wrap": "a number is kept or moved to the next line with both its blanks",
    "print_single": "PRINT of a SINGLE: half-up at 7 digits, fixed-point up to 7 digits",
    "deformed_nose": "a deformed, unbroken nose on holing only (Harvey plate given CMPND = 1)",
    "one_piece_very_slow": 'ONEPC$ with VDPLUG = VR: "VERY SLOW" under the real velocity',
    "all_pieces": '"All Pieces" for an unshattered body at OB >= 45 and a shattered one below',
    "nsbrk7": "NOSEBROKE's last rule: nose broken above 45 degrees whatever NDAP says",
}


@functools.cache
def _load_extra() -> list[tuple[str, fd.FHRun, dict]]:
    out = []
    with gzip.open(_EXTRA, "rt", encoding="ascii") as fh:
        for ln in fh:
            rec = json.loads(ln)
            out.append((rec["label"], fd.FHRun(**rec["run"]), rec["exe"]))
    return out


def test_extra_runs_cover_the_rare_print_branches() -> None:
    extra = _load_extra()
    assert {label for label, _, _ in extra} == set(EXTRA_RUNS_COVER)
    assert all(exe["outcome"] == "results" for _, _, exe in extra)
    compared, bad = _mismatches([(run, exe) for _, run, exe in extra])
    assert compared == len(extra)
    assert not bad, "\n  ".join(bad[:5])

    def exe_lines(label: str) -> list[str]:
        return [ln for lab, _, exe in extra if lab == label
                for ln in exe["text"].split("\n")]

    # The EXE really did print the shapes these runs are filed under.
    assert any(ln.endswith("ricochets off of plate.has") for ln in exe_lines("has_wrap"))
    assert any(ln.startswith(" Remaining Velocity =") for ln in exe_lines("has_wrap"))
    assert "ft/sec" in exe_lines("ftsec_wrap")
    assert any(ln.startswith("If Proj not broken, it has Remaining Velocity =")
               for ln in exe_lines("it_has"))
    assert ("Projectile has est. 67% chance of wobbling due to change in direction."
            in exe_lines("wobble67"))
    assert any("E-0" in ln or "E+0" in ln for ln in exe_lines("e_notation"))
    assert ("Projectile nose upset & deformed; usually only insignificant lower body damage."
            in exe_lines("deformed_nose"))
    assert ("No Part of Projectile completely penetrates plate."
            in exe_lines("deformed_nose"))
    # REMVELPRNT only works out VTOTAL when the two velocities differ
    # (FH80SBM2.BAS:981-984); otherwise it is still the 0 PENPRINT gave it
    # (FH80SBM2.BAS:781) and the one-piece line says "VERY SLOW" right under
    # the velocity itself.
    slow = exe_lines("one_piece_very_slow")
    assert "Proj Remaining Velocity: Entire Projectile & Delta Plug = 404 ft/sec" in slow
    assert slow.count(
        "If Proj not broken, it & Delta Plug have VERY SLOW Remaining Velocity") == 6
    # FH80SBM2.BAS:596-597 (damage.py's `nsbrk = 7`), which no bulk run takes:
    # the plate is only holed, NDAP is not exceeded, and the nose is broken
    # all the same because the obliquity is above 45 degrees.
    broken = [exe["text"].split("\n") for lab, _, exe in extra if lab == "nsbrk7"]
    assert len(broken) == 4
    assert all(any(ln.startswith("Projectile nose broken ") for ln in lines)
               for lines in broken)
    pieces = {(run.ob < 45, ln) for lab, run, exe in extra if lab == "all_pieces"
              for ln in exe["text"].split("\n") if "All Pieces" in ln}
    assert pieces == {
        (False, "Proj Remaining Velocity: All Pieces & Delta Plug = 75 ft/sec"),
        (True, "Proj Remaining Velocity: All Pieces & Delta Plug = 90 ft/sec"),
        (True, "Proj Remaining Velocity: All Pieces & Delta Plug = 111 ft/sec"),
    }
    # A number whose trailing blank would be column 81 goes to the next line
    # whole; one that ends in column 80 stays and the next item moves.
    assert " 12  (1 plate)" in exe_lines("number_wrap")
    assert any(ln.endswith("& METAL = 12 ") and len(ln) == 80
               for ln in exe_lines("number_wrap"))
    # FACEHD80 prints the metal backing thickness as typed: the EXE's own
    # PRINT of a SINGLE at a rounding tie and at the fixed / E-notation edge.
    printed = {run.metal: ln.split("METAL =")[1].split("(")[0]
               for lab, run, exe in extra if lab == "print_single"
               for ln in exe["text"].split("\n")
               if ln.startswith("Backing Thickness, inches: METAL =")}
    assert printed == {
        1234566.5: " 1234567  ", 1234567.5: " 1234568  ", 1234565.5: " 1234566  ",
        1000000.5: " 1000001  ", 123456.75: " 123456.8  ", 9999999.0: " 9999999  ",
        99999.99: " 99999.99  ", 999999.9: " 999999.9  ",
        0.1234567: " .1234567  ", 0.12345675: " .1234567  ",
        1e-06: " .000001  ", 1e-07: " .0000001  ", 1.2e-07: " 1.2E-07  ",
        1.2345e-06: " 1.2345E-06  ", 0.00012207031: " 1.220703E-04  ",
        0.012345678: " 1.234568E-02  ", 0.0012345678: " 1.234568E-03  ",
    }


# ----- the 64 legacy fixtures ---------------------------------------------------


def _legacy_fixtures() -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(_FIXTURES.glob("*.json"))]


def _legacy_screen(raw: str) -> list[str] | None:
    """The EXE's lines from the "USUAL RESULTS" header to the line before
    "ANOTHER RUN?", untouched; None when the stored tail starts later."""
    lines = raw.replace("\r\n", "\n").split("\n")
    start = next((i for i, ln in enumerate(lines) if ln.strip() == "USUAL RESULTS"), None)
    end = next((i for i, ln in enumerate(lines) if ln.startswith("ANOTHER RUN?")), None)
    if start is None or end is None:
        return None
    return lines[start:end]


def _legacy_inputs(fixture: dict) -> FacehardInputs:
    inp = fixture["inputs"]
    return FacehardInputs(
        armor=inp["armor_index"], nation=inp["nation_index"],
        projectile_index=inp["projectile_index"],
        plate_thickness_in=inp["plate_thickness_in"],
        diameter_in=inp["diameter_in"], weight_lb=inp["weight_lb"],
        obliquity_deg=inp["obliquity_deg"],
        body_weight_lb=inp.get("body_weight_lb"),
        striking_velocity_fps=inp.get("striking_velocity_fps", 0.0),
        caphd_removed=inp.get("caphd_removed", False),
        curved_plate=inp.get("curved_plate", False),
    )


_LEGACY = _legacy_fixtures()


@pytest.mark.parametrize("fixture", _LEGACY, ids=[f["name"] for f in _LEGACY])
def test_legacy_fixture_screens(fixture: dict) -> None:
    want = _legacy_screen(fixture.get("raw_output_tail", ""))
    if want is None:
        pytest.skip("fixture's raw_output_tail does not contain the whole screen")
    assert report.report_lines(*_port(_legacy_inputs(fixture))) == want


def test_legacy_fixtures_all_carry_their_screen() -> None:
    assert len(_LEGACY) == 64
    assert all(_legacy_screen(f.get("raw_output_tail", "")) is not None for f in _LEGACY)


# ----- wording comes from the BAS -----------------------------------------------

# Functions of report.py that hold FACEHD80's text. (`_vars` only reads the
# port's outputs; its keys are not program text.)
_PRINT_FUNCTIONS = {
    "_penprint", "_nsbdydamprnt", "_impactprnt", "_projmotionprnt",
    "_splntrprnt", "_remvelprnt", "results_page", "limits_prompt",
    "limits_page", "_fourkchk",
}
# String literals inside those functions that are not program text.
_NOT_PROGRAM_TEXT = {
    # keys of the port's outputs
    "VLTRU", "VLSHAT", "VLSHATMAX", "VLND", "VHTRU", "VHSHAT", "VHSHATMAX", "VHND",
    "N1", "N2", "N3", "N4", "H1", "H2", "H3", "H4",
    # str.partition / lstrip arguments
    "\n", " ",
}


def _program_text_literals() -> dict[str, str]:
    """Every string literal report.py can print, mapped to where it stands."""
    tree = ast.parse(Path(report.__file__).read_text(encoding="utf-8"))
    found: dict[str, str] = {}

    def collect(node: ast.AST, where: str) -> None:
        skip: set[int] = set()
        for n in ast.walk(node):
            # messages of the exceptions the port raises are not program text
            if isinstance(n, ast.Raise):
                skip.update(id(c) for c in ast.walk(n))
        for n in ast.walk(node):
            if (isinstance(n, ast.Constant) and isinstance(n.value, str)
                    and id(n) not in skip and n.value not in _NOT_PROGRAM_TEXT
                    and n.value != ""):
                found.setdefault(n.value, where)

    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in _PRINT_FUNCTIONS:
            body = node.body
            if ast.get_docstring(node) is not None:
                body = body[1:]
            for stmt in body:
                collect(stmt, node.name)
        elif isinstance(node, ast.Assign):
            target = node.targets[0]
            if (isinstance(target, ast.Name) and target.id.startswith("_")
                    and target.id.lstrip("_")[:1].isupper()):
                collect(node.value, target.id)      # _BKPRT, _CALC, _NBL1, ...
    for pentyp, lines in PENTYP_LINES.items():
        for text in lines:
            found.setdefault(text, f"PENTYP_LINES[{pentyp}]")
    return found


def test_every_printed_string_is_in_the_bas_sources() -> None:
    bas = "".join(
        (_REPO / "Docs" / "facehard" / name).read_text(encoding="latin-1")
        for name in _BAS_FILES
    )
    literals = _program_text_literals()
    assert len(literals) > 150
    # the collector sees the text, whichever function or table holds it
    for sample in ("USUAL RESULTS", "Nose Pieces & Upper Body", " (Q = 0.6)",
                   "& Delta Plug ", "ARE VERY SLOW", ">4000 ft/sec",
                   "STANDARD SHATTER LOGIC USED", " at least ",
                   "N1> Navy BL w/o shatter, but all other damage & given AP cap ="):
        assert sample in literals
    # ... and none of the port's own messages or output keys
    assert not any("FACEHD80" in text or "WT_IMPACT" in text for text in literals)
    missing = {text: where for text, where in literals.items() if text not in bas}
    assert not missing, f"wording not found in the BAS sources: {missing}"


# REMVELPRNT sets this for a penetration type 3 at 45 degrees or more
# (FH80SBM2.BAS:1044-1047), but PENVRVPLGCALC gives that case VDPLUG = -1
# (FH80SBM2.BAS:879-880), which takes REMVELPRNT's first branch ("NOT
# DEFINED") before the sentence can be chosen. It is ported, and unreachable.
NEVER_PRINTED_BY_FACEHD80 = {"Entire Projectile ricochets off of plate."}


def test_every_printed_string_was_seen_on_an_exe_screen() -> None:
    """Each string the port can print occurs on at least one screen the real
    program produced. (For a whole sentence that is proof it was checked; a
    fragment such as "has" or "broken" proves little by itself — the
    statement-level test below is the one that covers those.)"""
    screens = [exe["text"] for path in _BULK_FILES for _, exe in _bulk(path)
               if exe["outcome"] == "results"]
    screens += [exe["text"] for _, _, exe in _load_extra()]
    screens += ["\n".join(_legacy_screen(f["raw_output_tail"])) for f in _LEGACY]
    everything = "\n".join(screens)
    unseen = {text for text in _program_text_literals() if text not in everything}
    assert unseen == NEVER_PRINTED_BY_FACEHD80


# Statements of report.py that run for none of the 9,477 EXE screens, in file
# order. All ten belong to the five branches of REMVELPRNT that FACEHD80
# cannot take either (report.py, "Unreachable text"): PENTP = 2 below and
# above 45 degrees, PENTP = 3 above, and VDPLUG <> VR for an unshattered
# complete penetration below 45 degrees with BDYDM = 1 and with BDYDM = 2.
# Anything else turning up here is a print branch that no EXE screen checks:
# find a run that takes it (fh_differential.run_exe) and add it to
# report_text_extra.jsonl.gz.
STATEMENTS_NO_EXE_SCREEN_RUNS = [
    "bsns3 = 'No Part of Projectile completely penetrates plate.'",
    "if v.NSBRK == 0 or v.NSBRK == 8",
    "bsns1 = 'Nose & Upper Body '",
    "bsns1 = 'Nose Pieces & Upper Body '",
    "bsns2 = 'Lower Body '",
    "onepc = 'If Proj not broken, it '",
    "bsns1 = 'Nose & Upper Body Pieces '",
    "bsns2 = 'Lower Body Pieces '",
    "bsns3 = 'No Part of Projectile completely penetrates plate.'",
    "bsns3 = 'Entire Projectile ricochets off of plate.'",
]


def test_every_print_statement_runs_for_some_exe_screen() -> None:
    """Every statement of the print port — not only every string — is
    executed while reproducing at least one screen that the equality tests
    above compare with FACEHD80.EXE, except the branches the program cannot
    take. (The port's own `raise` statements are left out.)"""
    source = Path(report.__file__).read_text(encoding="utf-8")
    hit: set[int] = set()

    def local_trace(frame, event, arg):
        if event == "line":
            hit.add(frame.f_lineno)
        return local_trace

    def trace(frame, event, arg):
        if frame.f_code.co_filename != report.__file__:
            return None
        hit.add(frame.f_lineno)
        return local_trace

    shots = [fd.port_inputs(run) for path in _BULK_FILES for run, exe in _bulk(path)
             if exe["outcome"] == "results"]
    shots += [fd.port_inputs(run) for _, run, _ in _load_extra()]
    shots += [_legacy_inputs(f) for f in _LEGACY]
    previous = sys.gettrace()
    try:
        for inputs in shots:
            limits, damage = _port(inputs)
            sys.settrace(trace)
            report.report_lines(limits, damage)
            sys.settrace(previous)
    finally:
        sys.settrace(previous)

    never: list[tuple[int, str]] = []
    for function in ast.parse(source).body:
        if not isinstance(function, ast.FunctionDef):
            continue
        for node in ast.walk(function):
            if (not isinstance(node, ast.stmt) or node is function
                    or isinstance(node, ast.Raise) or node.lineno in hit):
                continue
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                continue                                    # a docstring
            text = (f"if {ast.unparse(node.test)}" if isinstance(node, ast.If)
                    else ast.unparse(node))
            never.append((node.lineno, text))
    assert [text for _, text in sorted(never)] == STATEMENTS_NO_EXE_SCREEN_RUNS


def test_pentyp_labels_are_okuns_lines_run_together() -> None:
    assert set(PENTYP_LINES) == set(PENTYP_LABELS) == set(range(7))
    for pentyp, lines in PENTYP_LINES.items():
        assert PENTYP_LABELS[pentyp] == "".join(lines)
        assert len(lines) == (3 if pentyp in (2, 3, 5) else 2)
        assert all(ln.startswith(" ") for ln in lines[1:])


# ----- quirks worth a named test ------------------------------------------------


def _find(predicate) -> tuple[fd.FHRun, list[str]]:
    for path in _BULK_FILES:
        for run, exe in _bulk(path):
            if exe["outcome"] == "results" and predicate(exe["text"]):
                return run, exe["text"].split("\n")
    raise AssertionError("no corpus run shows this text")


def test_missing_blank_before_the_equals_sign_is_reproduced() -> None:
    """FH80SBM2.BAS:1005 — BSNS1$ = "Nose Pieces & Upper Body" has no
    trailing blank, so FACEHD80 prints "...Upper Body= 643 ft/sec"."""
    run, want = _find(lambda t: "Nose Pieces & Upper Body= " in t)
    assert _port_lines_as_stored(run) == want


def test_sentence_about_an_unbroken_body_wraps_above_70_degrees() -> None:
    """Above 70 degrees without shatter (HF = 1) a penetration type 4 can come
    with PENFLG = 2. REMVELPRNT then prints the 75-character ONEPC$ and goes
    on with "& Delta Plug have Remaining Velocity ..." — which no longer fits
    and starts a new line (FH80SBM2.BAS:1131-1139)."""
    run, want = _find(lambda t: "\n& Delta Plug have Remaining Velocity =" in t)
    assert run.ob > 70
    i = next(i for i, ln in enumerate(want) if ln.startswith("& Delta Plug have"))
    assert want[i - 1] == (
        "If Projectile Body not broken up, All of Projectile ricochets off of plate.")
    assert _port_lines_as_stored(run) == want


def test_rarely_effective_starts_a_new_line() -> None:
    """SCPGPRNT: the 53-character EFFPRINT1$ does not fit after the
    29-character EBL$ (FH80SBM1.BAS:1257-1266)."""
    run, want = _find(lambda t: "\n RARELY EFFECTIVE." in t)
    i = next(i for i, ln in enumerate(want) if ln.startswith(" RARELY EFFECTIVE."))
    assert want[i - 1] == "'Effective' Ballistic Limit ="
    assert _port_lines_as_stored(run) == want


def test_results_page_needs_the_body_weight() -> None:
    inputs = FacehardInputs(
        armor=20, nation=1, projectile_index=20, plate_thickness_in=12.0,
        diameter_in=16.0, weight_lb=2700.0, obliquity_deg=30.0,
        striking_velocity_fps=2000.0,
    )
    limits = compute_facehard_nbl_hbl(inputs)          # hard cap: WB not needed
    damage = compute_facehard_damage(
        limits.intermediates,
        DamageInputs(
            vs_fps=2000.0, ob_deg=30.0, plate_thickness_in=12.0, diameter_in=16.0,
            body_weight_lb=2000.0, armor=limits.armor_params, armor_idx=20,
            proj=limits.projectile,
        ),
        markers=limits.markers,
    )
    with pytest.raises(ValueError, match="body weight"):
        report.results_page(limits, damage)
    # the limits screen prints no weight and is still available
    assert report.limits_page(limits, damage)[0] == (
        " " * 12 + "CALCULATED HOLING, NAVY, AND EFFECTIVE BALLISTIC LIMITS")


def test_limits_page_needs_the_markers() -> None:
    inputs = FacehardInputs(
        armor=20, nation=1, projectile_index=20, plate_thickness_in=12.0,
        diameter_in=16.0, weight_lb=2700.0, body_weight_lb=2000.0,
        obliquity_deg=30.0, striking_velocity_fps=2000.0,
    )
    limits = compute_facehard_nbl_hbl(inputs)
    damage = compute_facehard_damage(
        limits.intermediates,
        DamageInputs(
            vs_fps=2000.0, ob_deg=30.0, plate_thickness_in=12.0, diameter_in=16.0,
            body_weight_lb=2000.0, armor=limits.armor_params, armor_idx=20,
            proj=limits.projectile,
        ),
    )
    with pytest.raises(ValueError, match="markers"):
        report.limits_page(limits, damage)


def test_limits_prompt_echoes_the_key() -> None:
    q = "DISPLAY CALCULATED HOLING, NAVY, AND EFFECTIVE BALLISTIC LIMITS? (Y/N) "
    assert report.limits_prompt() == q + "Y"
    assert report.limits_prompt("n") == q + "n"
    with pytest.raises(ValueError):
        report.limits_prompt("x")
    limits, damage = _port(FacehardInputs(
        armor=20, nation=1, projectile_index=20, plate_thickness_in=12.0,
        diameter_in=16.0, weight_lb=2700.0, body_weight_lb=2000.0,
        obliquity_deg=30.0, striking_velocity_fps=2000.0,
    ))
    page1 = report.results_page(limits, damage)
    assert report.report_lines(limits, damage, show_limits=False) == [*page1, q + "N"]
    assert report.report_lines(limits, damage) == [
        *page1, q + "Y", *report.limits_page(limits, damage)]
