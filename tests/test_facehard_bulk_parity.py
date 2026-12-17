"""Bulk parity: the FACEHARD port against 22,344 runs of FACEHD80.EXE.

tests/fixtures/facehard/bulk/*.jsonl.gz hold the inputs and the screen
output of the ORIGINAL program, captured under DOSBox-Staging by
tests/dosbox/fh_differential.py. Eleven files come from its generator
profiles (every armor x projectile pair, "historian" round numbers,
branch-angle boundaries, VS exactly on a limit, backing, curved plate,
nose-covering questions, CHANGEARMOR overrides, the 15-20 degree soft-cap
answer, 70-80 degrees) and from a labelled list of edge cases. Six more
(`review_*`) were designed by an independent reviewer to sit OUTSIDE those
generators: every input gate at its edges, 798 CHANGEARMOR answers including
the ones FACEHD80 rejects, 5,112 nose-covering / backing combinations, 4,000
runs with continuous obliquities and log-uniform sizes, 1,800 in the 15-20
degree zone with overrides, and plates down to .0005 in.

For every run the port must give, with ZERO tolerance:

  * both result screens, character for character
  * the eight N1-N4 / H1-H4 limits and their -!#- / -!- / -#- markers
  * the "'Effective' Ballistic Limit" line and its notes
  * effective plate thickness, impact weight, PENTYP, exit angle, plug
    weights, plug velocity, remaining velocities (or "NOT DEFINED")
  * whether the 15-20 degree question is asked
  * the same refusal where FACEHD80 re-prompts for an input it rejects
    (ValueError), stops with a run-time error (BasicRuntimeError of the same
    kind), or prints a not-a-number (BasicNotANumber)

No DOSBox is needed here: the EXE's answers are in the corpus. To extend
it, see the module docstring of tests/dosbox/fh_differential.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_DOSBOX_DIR = Path(__file__).resolve().parent / "dosbox"
if str(_DOSBOX_DIR) not in sys.path:
    sys.path.insert(0, str(_DOSBOX_DIR))

import fh_differential as fd

pytestmark = pytest.mark.facehard_parity

# Runs per corpus file — pinned so a truncated or half-written corpus cannot
# pass by having less to compare.
EXPECTED_RUNS = {
    "backing_s11": 600,
    "boundary_s31": 700,
    "curved_s11": 600,
    "default_s1": 2550,
    "edge_cases": 143,
    "highob_s31": 600,
    "limits_s41": 700,
    "nose_s11": 800,
    "override_s31": 800,
    "review_fuzz_s101": 4000,
    "review_gates": 560,
    "review_nose_backing": 5112,
    "review_overrides": 798,
    "review_thin": 681,
    "review_zomr": 1800,
    "round_s21": 1500,
    "zomr_n_s31": 400,
}

# What FACEHD80 did, per file: complete results / re-prompted for a rejected
# input / stopped with a QuickBASIC run-time error / printed "-1.#IND".
EXPECTED_OUTCOMES = {
    "edge_cases": {"results": 137, "runtime_error": 2, "reprompt": 4},
    "nose_s11": {"results": 777, "reprompt": 23},
    "highob_s31": {"results": 589, "reprompt": 11},
    "review_fuzz_s101": {"results": 3904, "reprompt": 95, "runtime_error": 1},
    "review_gates": {"results": 542, "reprompt": 18},
    "review_nose_backing": {"results": 4552, "reprompt": 560},
    "review_overrides": {"results": 636, "reprompt": 162},
    "review_thin": {"results": 405, "runtime_error": 165, "indeterminate": 102,
                    "reprompt": 9},
    "review_zomr": {"results": 1799, "runtime_error": 1},
}


def _name(path: Path) -> str:
    return path.name.removesuffix(".jsonl.gz")


_FILES = fd.corpus_files()


def test_corpus_is_complete() -> None:
    assert {_name(p) for p in _FILES} == set(EXPECTED_RUNS)
    assert sum(EXPECTED_RUNS.values()) == 22344


@pytest.mark.parametrize("path", _FILES, ids=_name)
def test_port_reproduces_every_exe_run(path: Path) -> None:
    pairs = fd.load_corpus(path)
    name = _name(path)
    assert len(pairs) == EXPECTED_RUNS[name]

    outcomes: dict[str, int] = {}
    failures: list[str] = []
    for run, exe in pairs:
        outcomes[exe["outcome"]] = outcomes.get(exe["outcome"], 0) + 1
        diffs = fd.differences(exe, fd.port_results(run))
        if diffs:
            failures.append(f"{run.compact()}: " + "; ".join(diffs))

    assert outcomes == EXPECTED_OUTCOMES.get(name, {"results": EXPECTED_RUNS[name]})
    assert not failures, (
        f"{len(failures)} of {len(pairs)} runs differ from FACEHD80.EXE; first:\n  "
        + "\n  ".join(failures[:10])
    )


def test_every_armor_and_projectile_is_exercised() -> None:
    """The default profile walks all 25 armors x 102 projectile entries."""
    pairs = fd.load_corpus(fd.CORPUS_DIR / "default_s1.jsonl.gz")
    seen = {(run.armor, run.nation, run.proj) for run, _ in pairs}
    assert len(seen) == 25 * 102
    assert {a for a, _, _ in seen} == set(range(1, 26))


def test_edge_case_list_matches_its_corpus() -> None:
    """tests/dosbox/fh_edge_cases.json is the labelled source of the
    edge_cases corpus; they must not drift apart."""
    import json

    listed = json.loads(
        (_DOSBOX_DIR / "fh_edge_cases.json").read_text(encoding="utf-8"))
    pairs = fd.load_corpus(fd.CORPUS_DIR / "edge_cases.jsonl.gz")
    assert [e["run"] for e in listed] == [run.compact() for run, _ in pairs]
    assert all(e["label"] for e in listed)


def test_exe_run_time_error_and_not_defined_corner() -> None:
    """The corner that settled how FACEHD80 treats SQR of a negative energy
    (compound plate, 6 in, US projectile 6, 12 in, 870 / 800 lb, 30 degrees;
    N1 = 711, N4 = 735, H1 = 697, H4 = 720):

      VS 715, 719  below the damage-state holing limit 720 -> the program
                   stops with "Illegal function call"
      VS 720-734   at or above it but below the damage-state Navy limit ->
                   "Projectile Remaining Velocity NOT DEFINED"
      VS 735       a number again
    """
    pairs = {run.vs: (run, exe) for run, exe in fd.load_corpus(
        fd.CORPUS_DIR / "edge_cases.jsonl.gz")
        if (run.armor, run.nation, run.proj, run.ta) == (2, 1, 6, 6.0)}
    for vs in (715, 719):
        run, exe = pairs[vs]
        assert exe["outcome"] == "runtime_error"
        assert exe["error"] == "Illegal function call"
        assert fd.port_results(run)["outcome"] == "runtime_error"
    for vs in (720, 725, 734):
        run, exe = pairs[vs]
        assert exe["vr_undefined"] is True and exe["pentyp"] == 6
        port = fd.port_results(run)
        assert port["vr_undefined"] is True and port["pentyp"] == 6
    run, exe = pairs[735]
    assert exe["vr_undefined"] is False
    assert fd.port_results(run)["vr_undefined"] is False
