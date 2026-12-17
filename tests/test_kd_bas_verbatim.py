"""The 1984 listing executed as text, and what that proves.

Two questions the rest of the KD tests rest on:

1. Is tests/kd_reference/jurens_3pass.py (the "oracle" the product solver is
   compared with) really the listing? Here the listing's text is run by an
   Applesoft interpreter (tests/kd_reference/applesoft.py) that knows
   nothing about ballistics, and the transcription has to return the same
   terminal values to 12 significant digits for every fixture.

2. Is the interpreter running the program Jurens ran? The only outside
   evidence is numbers the original program printed: two runs quoted from the
   NavWeaps forum, which both references reproduce digit for digit, and the
   worked example in the article itself (pp. 61-62), which they reproduce as
   closely as the article says to expect ("run on an earlier version of the
   program than the one listed").

Also checked here, because they decide whether a transcription CAN be
literal: no two variable names in the listing collide under Applesoft's
two-significant-character rule, and every GOTO/GOSUB target exists.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pytest

from tests.kd_reference.applesoft import (
    BasicError,
    Interp,
    read_listing,
    run_listing,
    tokenize_line,
)
from tests.kd_reference.jurens_3pass import (
    ATMOSPHERE_TO_PW,
    PUBLISHED_RUNS,
    bas_printed,
    run_scenario,
    table_fragment_text,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures" / "kd_solver"
EXTRA_BAS = (
    REPO_ROOT / "Docs" / "Jurens_Ballistics" / "Ballistics_Jurens_1984_Extra_Tables.BAS"
)

_FIXTURES = [json.loads(p.read_text(encoding="utf-8"))
             for p in sorted(FIXTURES_DIR.glob("jurens_3pass_*.json"))]


def _run_verbatim(inp: dict, **kw) -> Interp:
    return run_listing(
        VO=inp["muzzle_velocity_mps"], LD=inp["departure_angle_deg"],
        DS=inp["caliber_mm"], M=inp["mass_kg"], FF=inp["form_factor"],
        I=inp["integration_interval_s"], PW=ATMOSPHERE_TO_PW[inp["atmosphere"]],
        AD=inp["air_density_factor"], AO=inp["altitude_m"],
        IC="Y" if inp["auto_set"] else "N", ET=inp["error_tolerance_mps"],
        table_fragment=table_fragment_text(inp["drag_table"]), **kw,
    )


# ----- 0. Applesoft facts about the listing ------------------------------------


@pytest.mark.parametrize("path", [None, EXTRA_BAS], ids=["original", "extra_tables"])
def test_no_two_names_in_the_listing_collide(path):
    """Applesoft keeps only the first two characters of a name. Every name in
    both Jurens files is at most two characters long, so nothing aliases and
    a name-for-name transcription is safe. (Scalars, arrays and strings are
    separate name spaces: M / M(), X / X(), Y / Y() are distinct variables.)"""
    it = Interp(read_listing(path) if path else read_listing())
    assert it.names_seen, "no names found - tokenizer broken?"
    for spellings in it.names_seen.values():
        assert len(spellings) == 1, f"{sorted(spellings)} are one variable in Applesoft"
        (spelling,) = spellings
        assert len(spelling.rstrip("($%")) <= 2, f"{spelling} is longer than two characters"
    scalars = {k for k in it.names_seen if not k.endswith(("(", "$"))}
    arrays = {k[:-1] for k in it.names_seen if k.endswith("(")}
    assert arrays == {"M", "K", "X", "Y"}
    assert arrays & scalars == {"M", "X", "Y"}        # used both ways, separately
    assert len(scalars) == 96


def test_tokenizer_handles_the_listings_awkward_spots():
    # reserved words are found with no spaces, and inside "names"
    assert [t[1] for t in tokenize_line("IFVE>METHENME=VE")] == \
        ["IF", "VE", ">", "ME", "THEN", "ME", "=", "VE"]
    assert tokenize_line("PRINT TT TAB(8)")[:3] == [("KW", "PRINT"), ("ID", "TT"), ("KW", "TAB(")]
    # "E - 18" is an exponent: Applesoft ignores the spaces (BAS:240)
    assert tokenize_line("Z4 = 1.34279408E - 18")[-1] == ("NUM", 1.34279408e-18)
    # ATN is not AT + N; =< is one relational operator
    assert ("KW", "ATN") in tokenize_line("L1 = ATN (Y1 / X1)")
    assert [t[1] for t in tokenize_line("IF KK = < M(X) THEN GOTO 970")][:4] == ["IF", "KK", "=", "<"]


def test_every_jump_target_in_the_original_listing_exists():
    it = Interp(read_listing())
    for ln in it.order:
        toks = it.toks[ln]
        for i, t in enumerate(toks):
            if t in (("KW", "GOTO"), ("KW", "GOSUB"), ("KW", "THEN")) \
                    and i + 1 < len(toks) and toks[i + 1][0] == "NUM":
                assert int(toks[i + 1][1]) in it.index, f"line {ln}: target missing"


def test_applesoft_semantics_the_listing_depends_on():
    """Small programs pinning the interpreter rules the listing relies on."""
    it = Interp("\n".join([
        "10 A = 10 ^ - 2: B = - 2 ^ 2: C = INT ( - 1.5)",       # ^ vs unary minus; INT floors
        "20 FOR X = 1 TO 3: NEXT X",                            # X ends one past the limit
        "30 IF A = 5 THEN D = 1: E = 1",                        # false IF skips the whole line
        "40 F = Q(3) + Z9",                                      # undimensioned array, unset scalar
        "50 VELO = 7: G = VEXX",                                 # two significant characters
        "60 H = (1 = < 2) + (2 < > 2)",
    ])).run()
    s = it.scal
    assert s["A"] == 0.01 and s["B"] == -4.0 and s["C"] == -2.0
    assert s["X"] == 4.0
    assert "D" not in s and "E" not in s
    assert s["F"] == 0.0 and len(it.arrs["Q"]) == 11
    assert s["G"] == 7.0
    assert s["H"] == 1.0
    with pytest.raises(BasicError, match="BAD SUBSCRIPT"):
        Interp("10 DIM M(50)\n20 A = M(51)").run()
    with pytest.raises(BasicError, match="DIVISION BY ZERO"):
        Interp("10 A = 1 / B").run()
    with pytest.raises(BasicError, match="UNDEF'D STATEMENT"):
        Interp("10 GOTO 180").run()


# ----- 1. the transcription is the listing ------------------------------------------


def test_fixture_corpus_is_there():
    assert len(_FIXTURES) >= 17


@pytest.mark.parametrize("fixture", _FIXTURES, ids=[f["name"] for f in _FIXTURES])
def test_transcription_equals_the_listing_executed_as_text(fixture: dict):
    """RL, SL, AL, TL (BAS:1870-1960) from the interpreter == the transcription.

    Covers fixed and auto-set intervals, all three density laws, AD != 1, a
    raised and a depressed launch, the KD8 arrays with their unassigned
    slots, and KD1 / KD7 typed into lines 140-200.
    """
    inp = fixture["inputs"]
    s = _run_verbatim(inp).scal
    res = run_scenario(inp)
    assert res.range_m == pytest.approx(s["RL"], rel=1e-12)
    assert res.vstrike_mps == pytest.approx(s["SL"], rel=1e-12)
    assert res.aof_deg == pytest.approx(-s["AL"] * s["RD"], rel=1e-12)
    assert res.tof_s == pytest.approx(s["TL"], rel=1e-12)


def test_applesoft_precision_does_not_matter_here():
    """Rounding every arithmetic result to Applesoft's 32-bit mantissa moves
    the terminal values by less than 1 part in 10^7 - far below a printed
    digit - so IEEE doubles are an adequate stand-in for 5-byte reals."""
    inp = next(f for f in _FIXTURES if f["name"] == "colorado_16in45_mk5_qe30_us")["inputs"]
    a = _run_verbatim(inp).scal
    b = _run_verbatim(inp, mbf32=True).scal
    for k in ("RL", "SL", "AL", "TL"):
        assert b[k] == pytest.approx(a[k], rel=1e-7)
        assert b[k] != a[k]          # the rounding really was applied


def test_listing_step_table_starts_and_ends_as_the_listing_prints_it():
    inp = next(f for f in _FIXTURES if f["name"] == "colorado_16in45_mk5_qe30_us")["inputs"]
    out = _run_verbatim(inp).out
    assert "TIME RANGE HEIGHT ANGLE VELOCITY" in out
    assert out[-1].strip() == "FINISHED WITH PROBLEM"
    assert "RANGE = 32732 METERS" in out
    assert "HEIGHT = 0 METERS" in out


# ----- 2. the listing prints what its author's program printed -------------------------


@pytest.mark.parametrize("run", PUBLISHED_RUNS, ids=[r["name"] for r in PUBLISHED_RUNS])
def test_published_runs(run: dict):
    """The numbers the original program printed, from both references.

    exact=True (the two forum runs): every printed value matches to the last
    digit shown. Their interval settings are not on record; see the run's
    `settings_note` for how I = 0.01 s / auto-set / 0.005 m/s was arrived at.

    exact=False (the article's example): the article warns its examples came
    from an earlier program version, so "very close to being identical" is
    the claim - here within 0.02 % in range, 0.25 m/s, 0.02 deg and 0.01 s
    (the listing prints 37120 m / 481.6 m/s / -56.404 deg / 97.27 s against
    the article's 37116 / 481.4 / 56.391 / 97.27).
    """
    inp = run["inputs"]
    want = run["printed"]
    it = _run_verbatim(inp)
    s = it.scal
    listing = {
        "range_m": float(math.floor(s["RL"])),                       # 1980 INT (RL)
        "velocity_mps": math.floor(10 * s["SL"] + 0.5) / 10,         # 2000
        "angle_of_fall_deg": s["AL"] * s["RD"],                      # 2010 (negative)
        "time_s": math.floor(s["TL"] * 100 + 0.5) / 100,             # 2020
    }
    transcription = bas_printed(run_scenario(inp))
    for key in ("range_m", "velocity_mps", "time_s"):
        assert transcription[key] == listing[key]
    assert transcription["angle_of_fall_deg"] == pytest.approx(listing["angle_of_fall_deg"], rel=1e-12)

    if run["exact"]:
        assert listing["range_m"] == want["range_m"]
        assert listing["velocity_mps"] == want["velocity_mps"]
        assert listing["time_s"] == want["time_s"]
        if want["angle_of_fall_deg"] is not None:
            # quoted without its sign and rounded to 0.01 deg
            assert round(-listing["angle_of_fall_deg"], 2) == want["angle_of_fall_deg"]
        # and the text the program writes on the screen
        assert f"RANGE = {want['range_m']} METERS" in it.out
        assert f"TIME = {want['time_s']:g} SECONDS" in it.out
    else:
        assert listing["range_m"] == pytest.approx(want["range_m"], rel=2e-4)
        assert listing["velocity_mps"] == pytest.approx(want["velocity_mps"], abs=0.25)
        assert -listing["angle_of_fall_deg"] == pytest.approx(want["angle_of_fall_deg"], abs=0.02)
        assert listing["time_s"] == pytest.approx(want["time_s"], abs=0.01)
        # and, so a change in either reference is noticed, what the listing prints
        assert (listing["range_m"], listing["velocity_mps"], listing["time_s"]) == \
            (37120.0, 481.6, 97.27)
        assert listing["angle_of_fall_deg"] == pytest.approx(-56.4038, abs=1e-4)


def test_article_example_first_two_runs():
    """pp. 61-62: form factor 1.00 gives "about 36893 Meters", .95 gives
    37774 Meters. The listing gives 36902 and 37744 (0.02 % and 0.08 % off;
    earlier program version, as the article warns)."""
    base = dict(PUBLISHED_RUNS[2]["inputs"])
    got = {}
    for ff in (1.00, 0.95):
        got[ff] = math.floor(_run_verbatim({**base, "form_factor": ff}).scal["RL"])
    assert got == {1.00: 36902, 0.95: 37744}
    assert got[1.00] == pytest.approx(36893, rel=3e-4)
    assert got[0.95] == pytest.approx(37774, rel=1e-3)


def test_forum_colorado_run_uses_multi_second_intervals():
    """Why the published numbers differ from a converged solution: with
    auto-set on, BAS:1650 stretches the interval by 1.2x per step. The
    forum Colorado run covers its 68 s in 52 intervals, the last ones over
    2 s long."""
    it = _run_verbatim(PUBLISHED_RUNS[0]["inputs"])
    rows = [ln.split() for ln in it.out if re.match(r"^[0-9.]", ln)]
    times = [float(r[0]) for r in rows if len(r) == 5]
    assert len(times) == 53                       # launch row + 52 intervals
    assert times[1] - times[0] == pytest.approx(0.01)     # starts at the I typed in
    assert times[-1] - times[-2] > 2.0                    # ends on 2 s+ intervals


# ----- 3. where the listing stops ---------------------------------------------------------


def test_listing_trace_through_the_unassigned_slots():
    """BAS:940-970 at Mach 2.587 (890.016 m/s): line 950 is false for
    X = 1..40 - slots 37-40 hold 0 - so the loop leaves X = 41 and line 970
    uses slot 40 = (0, 0) and slot 41 = (2.75, 0.104)."""
    seen: dict[str, float] = {}

    class _Stop(Exception):
        pass

    def hook(it: Interp, ln: int) -> None:
        if ln == 980:
            seen.update(X=it.scal["X"], KK=it.scal["KK"], KD=it.scal["KD"],
                        M40=it.arrs["M"][40], K40=it.arrs["K"][40],
                        M41=it.arrs["M"][41], K41=it.arrs["K"][41])
            raise _Stop

    inp = next(f for f in _FIXTURES if f["name"] == "de_28cm_skc34_qe20_icao_mach2p59")["inputs"]
    with pytest.raises(_Stop):
        _run_verbatim(inp, line_hook=hook)
    assert seen["X"] == 41
    assert (seen["M40"], seen["K40"], seen["M41"], seen["K41"]) == (0.0, 0.0, 2.75, 0.104)
    assert seen["KK"] == pytest.approx(890.016 / 344, rel=1e-15)
    assert seen["KD"] == pytest.approx(0.104 * seen["KK"] / 2.75, rel=1e-15)
    assert seen["KD"] == pytest.approx(0.097845, abs=1e-6)


def test_listing_stops_above_mach_4p4_and_at_zero_elevation():
    base = dict(next(f for f in _FIXTURES if f["name"] == "colorado_16in45_mk5_qe30_us")["inputs"])
    # Mach 4.42: FOR X = 1 TO 50 runs out, line 970 indexes M(51)
    with pytest.raises(BasicError, match=r"BAD SUBSCRIPT ERROR M\(51\)"):
        _run_verbatim({**base, "muzzle_velocity_mps": 1520.0})
    # zero elevation from altitude 0: the 3-point routine divides by zero
    with pytest.raises(BasicError, match="DIVISION BY ZERO"):
        _run_verbatim({**base, "departure_angle_deg": 0.0})


def test_extended_listing_searches_only_the_first_51_of_its_121_slots():
    """Ballistics_Jurens_1984_Extra_Tables.BAS (2018) widens the tables to
    DIM 120 on a 0.05-Mach grid but keeps `FOR X = 1 TO 50`, so above Mach
    2.5 its lookup falls out of the loop at X = 51 and extrapolates the
    2.50-2.55 segment. Documented in Docs/exterior_ballistics_provenance.md;
    it is NOT what the port follows (the port follows the 1984 listing)."""
    text = EXTRA_BAS.read_text(encoding="latin-1")
    lines = {int(m.group(1)): raw for raw in text.splitlines()
             if (m := re.match(r"\s*(\d+)", raw))}
    assert "DIM M(120)" in lines[128]
    assert lines[940].strip() == "940 FOR X = 1 TO 50"
    program = ["127 T = 3", lines[128], lines[145], "215 END", "930 KK = QQ",
               lines[940], lines[950], lines[960], lines[970], "975 END"]
    it = Interp("\n".join(program))
    it.run()
    it.scal["QQ"] = 2.6
    it.run(start=930)
    assert it.scal["X"] == 51
    assert it.scal["KD"] == pytest.approx(0.111 - 0.028 * 0.1, abs=1e-12)   # 0.1082
