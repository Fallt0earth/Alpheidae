"""The comparison harness itself (tests/dosbox/fh_differential.py).

The bulk parity test is only as good as `parse_exe_output`, `in_step` and
`differences`: a field that is skipped, a refusal that is assumed, or an echo
check that is too strict or too loose would let a wrong port pass - or throw
away good EXE runs. These tests feed them stored FACEHD80 output and
deliberately wrong port values. No DOSBox is needed.
"""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

import pytest

_DOSBOX_DIR = Path(__file__).resolve().parent / "dosbox"
if str(_DOSBOX_DIR) not in sys.path:
    sys.path.insert(0, str(_DOSBOX_DIR))

import fh_differential as fd  # noqa: E402

pytestmark = pytest.mark.facehard_parity


def _stored(name: str) -> list[tuple[fd.FHRun, dict]]:
    return fd.load_corpus(fd.CORPUS_DIR / f"{name}.jsonl.gz")


@pytest.fixture(scope="module")
def result_runs() -> list[tuple[fd.FHRun, dict, dict]]:
    """A spread of stored result runs with the port's answer for each."""
    pairs = [(run, exe) for run, exe in _stored("default_s1") if exe["outcome"] == "results"]
    return [(run, exe, fd.port_results(run)) for run, exe in pairs[::17]]


# ------------------------------------------------------------------ differences


def test_the_port_reproduces_the_sample(result_runs) -> None:
    assert len(result_runs) == 150
    assert all(fd.differences(exe, port) == [] for _, exe, port in result_runs)


def _mutations(port: dict):
    """(name, wrong port answer) for everything `differences` compares."""
    for rid in ("N1", "N4", "H1", "H3"):
        value, marker = port["rows"][rid]
        m = copy.deepcopy(port)
        m["rows"][rid] = [None if value is None else value + 1, marker]
        if value is not None:
            yield f"{rid} value", m
        m = copy.deepcopy(port)
        m["rows"][rid] = [value, "-!-" if marker != "-!-" else "-#-"]
        yield f"{rid} marker", m
    for name, wrong in (
        ("teff", port["teff"] + 0.01), ("pentyp", (port["pentyp"] + 1) % 7),
        ("ex", 0.0 if port["ex"] is None else port["ex"] + 0.01),
        ("nplug", port["nplug"] + 0.1), ("dplug", port["dplug"] + 0.1),
        ("vnplug", 0 if port["vnplug"] is None else port["vnplug"] + 1),
        ("vr_undefined", not port["vr_undefined"]),
        ("ebl", port["ebl"] + " x"), ("zomr", not port["zomr"]),
        ("wt_impact", port["wt_impact"] + 0.5),
    ):
        m = copy.deepcopy(port)
        m[name] = wrong
        yield name, m
    m = copy.deepcopy(port)
    m["text"] = m["text"].replace("ft/sec", "ft/sek", 1)
    yield "screen text", m
    # A remaining velocity wrong in the text alone: the field check on it is
    # one-way and unlabelled, the text comparison is what catches this.
    wrong = re.sub(r"(Remaining Velocity[^\n]*?= *)(\d+)",
                   lambda mm: mm.group(1) + str(int(mm.group(2)) + 7), port["text"], count=1)
    if wrong != port["text"]:
        m = copy.deepcopy(port)
        m["text"] = wrong
        yield "remaining velocity in the text", m


def test_every_compared_quantity_is_really_compared(result_runs) -> None:
    """Mutation check: each field, wrong by the smallest step, in every
    sample run. A mutation that passes is a hole in the comparison."""
    tried: dict[str, int] = {}
    missed: list[str] = []
    for run, exe, port in result_runs:
        for name, wrong in _mutations(port):
            tried[name] = tried.get(name, 0) + 1
            if not fd.differences(exe, wrong):
                missed.append(f"{name}: {run.compact()}")
    assert missed == []
    assert tried["screen text"] == 150 and tried["N1 marker"] == 150
    assert tried["remaining velocity in the text"] >= 50
    assert len(tried) >= 20


def test_outcomes_must_agree_and_run_time_errors_by_kind() -> None:
    results = {"outcome": "results"}
    assert fd.differences({"outcome": "reprompt"}, {"outcome": "reprompt"}) == []
    assert fd.differences({"outcome": "reprompt", "tail": "..."}, results)
    assert fd.differences({"outcome": "unparsed"}, {"outcome": "reprompt"}) == [
        "harness: EXE output unparsed"]
    assert fd.differences({"outcome": "no_output"}, results) == ["harness: EXE output no_output"]

    illegal = {"outcome": "runtime_error", "error": "Illegal function call", "zomr": False}
    same = {"outcome": "runtime_error", "error": "Illegal function call", "zomr": False}
    other = {"outcome": "runtime_error", "error": "Overflow", "zomr": False}
    assert fd.differences(illegal, same) == []
    assert fd.differences(illegal, other) == [
        "run-time error: exe='Illegal function call' port='Overflow'"]

    # After a not-a-number FACEHD80 may carry on to an "Overflow" stop; the
    # port stops at the not-a-number. Accepted in that direction only.
    ind = {"outcome": "indeterminate"}
    overflow = {"outcome": "runtime_error", "error": "Overflow", "zomr": False}
    assert fd.differences(overflow, ind) == []
    assert fd.differences(ind, ind) == []
    assert fd.differences(illegal, ind)             # another kind of stop
    assert fd.differences(ind, overflow)            # the port claiming a stop
    assert fd.differences({"outcome": "results"}, ind)


def test_stored_stops_and_not_a_number_pages_match_the_port() -> None:
    """The corpus rows behind the rules in qb.py, each against the port."""
    kinds: dict[tuple[str, str], int] = {}
    for run, exe in _stored("review_thin"):
        port = fd.port_results(run)
        assert fd.differences(exe, port) == []
        if exe["outcome"] in ("runtime_error", "indeterminate"):
            key = (exe.get("error", "-1.#IND"), port["outcome"])
            kinds[key] = kinds.get(key, 0) + 1
    assert kinds == {
        ("-1.#IND", "indeterminate"): 102,
        ("Overflow", "indeterminate"): 96,
        ("Overflow", "runtime_error"): 69,
    }
    stops = [(exe["error"], fd.port_results(run).get("error"))
             for name in ("edge_cases", "review_fuzz_s101", "review_zomr")
             for run, exe in _stored(name) if exe["outcome"] == "runtime_error"]
    assert stops == [("Illegal function call", "Illegal function call")] * 4


# ----------------------------------------------------------------- parse_exe_output


def test_parse_classifies_what_facehd80_printed() -> None:
    run, exe = next((r, e) for r, e in _stored("default_s1") if e["outcome"] == "results")
    page = "preamble\n" + exe["text"] + "\nANOTHER RUN? (Y/N) N\n"
    parsed = fd.parse_exe_output(page)
    assert parsed["outcome"] == "results"
    assert parsed["text"] == exe["text"] and parsed["rows"] == exe["rows"]

    assert fd.parse_exe_output(None) == {"outcome": "no_output"}
    assert fd.parse_exe_output("")["outcome"] == "no_output"
    dry = "Plate thickness?\nInput past end of file in module FH80SBM2 at address 0A1B:0123\n"
    assert fd.parse_exe_output(dry)["outcome"] == "reprompt"
    stop = "x\nIllegal function call in module FH80MAIN  at address 07F2:3A11\n"
    parsed = fd.parse_exe_output(stop)
    assert (parsed["outcome"], parsed["error"], parsed["module"]) == (
        "runtime_error", "Illegal function call", "FH80MAIN")
    # A capture cut short - no results page, no known ending - is a harness
    # failure. It used to be read as "FACEHD80 re-prompted".
    assert fd.parse_exe_output("Plate thickness?\nNation?")["outcome"] == "unparsed"
    # A page with a not-a-number in it is its own outcome, text kept.
    ind = page.replace("=", "=-1.#IND", 1)
    parsed = fd.parse_exe_output(ind)
    assert parsed["outcome"] == "indeterminate" and "-1.#IND" in parsed["text"]


# ----------------------------------------------------------------------- in_step


def _echo_of(run: fd.FHRun, **changed) -> dict:
    """A results page that echoes `run` the way FACEHD80 prints it."""
    def two(x: float) -> float:
        return float(f"{x + 1e-9:.2f}")
    echo = {"armor": run.armor, "nation": run.nation, "proj": run.proj, "vs": run.vs,
            "d": run.d, "ta": two(run.ta), "ob": two(run.ob), "wt": two(run.wt),
            "wb": two(run.wb)}
    echo.update(changed)
    return {"outcome": "results", "echo": echo}


def test_in_step_reads_two_decimal_echoes() -> None:
    """FACEHD80 echoes plate thickness, obliquity and both weights rounded
    to two decimals (FH80MAIN.BAS:1583; FH80SBM2.BAS:415, 440-441). The check
    used to demand the obliquity and weights exactly and so threw away every
    good run whose obliquity had a third decimal (110 of 560 in one batch)."""
    base = dict(armor=20, nation=1, proj=20, d=16.0, vs=1740)
    fine = fd.FHRun(ta=12.125, ob=27.337, wt=2700.004, wb=2355.556, **base)
    assert fd.in_step(fine, _echo_of(fine))
    assert _echo_of(fine)["echo"]["ob"] == 27.34
    tiny = fd.FHRun(ta=12.0, ob=0.0051, wt=2700.0, wb=2000.0, **base)
    assert fd.in_step(tiny, _echo_of(tiny, ob=0.01))       # EXE: "Obliquity = .01"

    plain = fd.FHRun(ta=12.0, ob=30.0, wt=2700.0, wb=2000.0, **base)
    assert fd.in_step(plain, _echo_of(plain))
    # A run that completed on SHIFTED answers echoes something else.
    for wrong in (dict(ob=30.01), dict(wt=2000.0), dict(wb=2700.0), dict(ta=12.01),
                  dict(vs=1741), dict(d=16.1), dict(proj=19), dict(armor=21),
                  dict(ob=None)):
        assert not fd.in_step(plain, _echo_of(plain, **wrong)), wrong
    # Refusals and stops have no echo to check.
    assert fd.in_step(plain, {"outcome": "reprompt"})
    assert fd.in_step(plain, {"outcome": "runtime_error", "error": "Overflow"})


def test_in_step_accepts_every_stored_result() -> None:
    """The stored echoes are FACEHD80's own; none may read as out of step."""
    for name in ("review_fuzz_s101", "review_gates", "round_s21"):
        runs = [(run, exe) for run, exe in _stored(name) if exe["outcome"] == "results"]
        assert runs
        assert all(fd.in_step(run, exe) for run, exe in runs), name
