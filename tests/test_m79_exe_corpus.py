"""Bulk parity of the M79APCLC port with Okun's original EXEs — no DOSBox needed.

``tests/fixtures/m79apclc/exe_corpus.jsonl.gz`` and
``lprnt_exe_corpus.jsonl.gz`` hold real outputs of M79apclc.exe and
M79lprnt.exe under DOSBox-Staging: for each generated run the answers given
and every number the program printed, or the question it asked again instead
of computing. They are written by ``tests/dosbox/m79_differential.py build``
and can be re-confirmed against a live EXE with ``... verify``.

The port must reproduce every stored run exactly: the same refusal, or the
same printed numbers — whole numbers digit for digit, the other values to the
7 significant digits QuickBASIC prints. There is no ±1 allowance.

Profiles (how the inputs were chosen) are described in the tool's docstring;
the sensitive ones are ``highenergy`` (energy densities of 8,388,608 and up,
which print every bit of the SINGLE) and ``boundaries`` (inputs one SINGLE
step either side of a print-rounding boundary).
"""

from __future__ import annotations

import collections
import gzip
import json
import math
from pathlib import Path

import pytest

import alpheidae.calc.m79apclc as m79apclc_module
from alpheidae.calc.m79apclc import (
    M79InputRejected,
    _sng,
    m79apclc_run,
    m79lprnt_row,
)

_DIR = Path(__file__).parent / "fixtures" / "m79apclc"
APCLC_CORPUS = _DIR / "exe_corpus.jsonl.gz"
LPRNT_CORPUS = _DIR / "lprnt_exe_corpus.jsonl.gz"


def _decode(value: object) -> object:
    return float(value) if value in ("nan", "inf", "-inf") else value


def _load(path: Path) -> tuple[dict, dict[str, list[tuple[dict, dict | None, str | None]]]]:
    """-> header, {profile: [(answers, printed or None, re-asked variable)]}"""
    by_profile: dict[str, list] = collections.defaultdict(list)
    if not path.exists():
        return {}, by_profile
    with gzip.open(path, "rt", encoding="ascii") as fh:
        header = json.loads(fh.readline())
        for line in fh:
            row = json.loads(line)
            answers = dict(zip(header["inputs"], row["i"], strict=True))
            printed = None
            if row.get("o") is not None:
                printed = dict(zip(header["fields"], map(_decode, row["o"]), strict=True))
            by_profile[row["p"]].append((answers, printed, row.get("r")))
    return header, by_profile


def _same(exe: object, port: object) -> bool:
    """Whole numbers below 10,000,000 print in full and must be equal; other
    numbers are SINGLEs printed to 7 significant digits."""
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


def _apclc(answers: dict) -> dict:
    return m79apclc_run(
        diameter_in=answers["d"], weight_lb=answers["wt"],
        plate_thickness_in=answers["ta"], plate_quality_factor=answers["qa"],
        obliquity_deg=answers["ob"], striking_velocity_fps=answers["vs"],
        pct_elongation=answers["pe"],
    ).printout()


def _lprnt(answers: dict) -> dict:
    return m79lprnt_row(
        diameter_in=answers["d"], weight_lb=answers["wt"],
        plate_thickness_in=answers["ta"], plate_quality_factor=answers["qa"],
        pct_elongation=answers["pe"], obliquity_deg=answers["ob"],
    ).printout()


def _mismatches(rows: list, port_fn) -> list[str]:
    bad: list[str] = []
    for answers, printed, reasked in rows:
        try:
            port = port_fn(answers)
        except M79InputRejected as exc:
            if printed is not None:
                bad.append(f"{answers}: EXE computed, port refuses {exc.prompt}")
            elif exc.prompt != reasked:
                bad.append(f"{answers}: EXE re-asked {reasked}, port refuses {exc.prompt}")
            continue
        if printed is None:
            bad.append(f"{answers}: EXE re-asked {reasked}, port computes")
            continue
        wrong = {k: (printed[k], port.get(k)) for k in printed if not _same(printed[k], port.get(k))}
        if wrong:
            bad.append(f"{answers}: (EXE, port) differ in {wrong}")
    return bad


_APCLC_HEADER, _APCLC = _load(APCLC_CORPUS)
_LPRNT_HEADER, _LPRNT = _load(LPRNT_CORPUS)


def test_apclc_corpus_covers_what_it_claims() -> None:
    """Guards against a truncated or thinned-out corpus."""
    assert APCLC_CORPUS.exists(), "run tests/dosbox/m79_differential.py build"
    rows = [r for profile in _APCLC.values() for r in profile]
    printed = [p for _, p, _ in rows if p is not None]
    assert len(rows) >= 12000
    assert {"default", "edges", "highenergy", "boundaries", "gates", "rows", "basefirst",
            "realistic", "printties"} <= set(_APCLC)
    # the program asked again: every question it has is represented
    assert {r for _, p, r in rows if p is None} == {"D", "WT", "TA", "QA", "OB", "VS", "PE"}
    assert sum(1 for _, p, _ in rows if p is None) >= 300
    assert collections.Counter(p["outcome"] for p in printed)["base_first"] >= 300
    assert collections.Counter(p["regime"] for p in printed)["nose_first_gt_45"] >= 1500
    # energies that print the SINGLE itself
    assert sum(1 for p in printed if 2 ** 23 <= p["energy_density"] < 1e7) >= 400
    assert sum(1 for p in printed if p["nbl_nf_fps"] is not None) >= 800
    assert any(isinstance(p["vs_nbl_ratio"], float) and math.isinf(p["vs_nbl_ratio"])
               for p in printed)


@pytest.mark.regression
@pytest.mark.facehard_parity
@pytest.mark.parametrize("profile", sorted(_APCLC) or ["(no corpus)"])
def test_port_prints_what_m79apclc_exe_printed(profile: str) -> None:
    if not _APCLC:
        pytest.skip("no corpus — run tests/dosbox/m79_differential.py build")
    rows = _APCLC[profile]
    bad = _mismatches(rows, _apclc)
    assert not bad, (
        f"profile {profile!r}: {len(bad)} of {len(rows)} runs differ from "
        "M79apclc.exe, e.g.\n  " + "\n  ".join(bad[:5])
    )


def test_lprnt_corpus_covers_what_it_claims() -> None:
    assert LPRNT_CORPUS.exists(), "run tests/dosbox/m79_differential.py build --program lprnt"
    rows = [r for profile in _LPRNT.values() for r in profile]
    printed = [p for _, p, _ in rows if p is not None]
    assert {"table", "gates"} <= set(_LPRNT)
    assert len(rows) >= 3000 and len(printed) >= 2700
    assert {r for _, p, r in rows if p is None} == {"D", "WT", "MINT", "QA", "PE", "OB"}
    assert sum(1 for p in printed if p["nbl_nf_fps"] is not None) >= 300
    assert sum(1 for p in printed if p["nbl_over_3500"]) >= 100
    assert sum(1 for p in printed if 2 ** 23 <= p["energy_density"] < 1e7) >= 100


@pytest.mark.regression
@pytest.mark.facehard_parity
@pytest.mark.parametrize("profile", sorted(_LPRNT) or ["(no corpus)"])
def test_port_prints_the_table_row_m79lprnt_exe_printed(profile: str) -> None:
    if not _LPRNT:
        pytest.skip("no corpus — run tests/dosbox/m79_differential.py build --program lprnt")
    rows = _LPRNT[profile]
    bad = _mismatches(rows, _lprnt)
    assert not bad, (
        f"profile {profile!r}: {len(bad)} of {len(rows)} rows differ from "
        "M79lprnt.exe, e.g.\n  " + "\n  ".join(bad[:5])
    )


# ----- The corpus tells the readings of the compiled program apart -----------------
#
# The port's rules for where a value is rounded to SINGLE (module docstring of
# alpheidae.calc.m79apclc) were chosen because every other reading contradicts
# the EXE. These tests keep that evidence executable: each plausible wrong
# reading, swapped in, must fail a large number of the stored runs.


class _EarlyRounding:
    """Stands in for ``math`` inside the port and rounds to SINGLE what a
    wrong reading of the compiled program would round."""

    def __init__(self, *, functions: bool = False, powers: bool = False) -> None:
        self._functions = functions
        self._powers = powers

    def __getattr__(self, name: str):
        return getattr(math, name)

    def _fn(self, value: float) -> float:
        return _sng(value) if self._functions else value

    def sin(self, x: float) -> float:
        return self._fn(math.sin(x))

    def cos(self, x: float) -> float:
        return self._fn(math.cos(x))

    def atan(self, x: float) -> float:
        return self._fn(math.atan(x))

    def log(self, x: float) -> float:
        return self._fn(math.log(x))

    def sqrt(self, x: float) -> float:
        return self._fn(math.sqrt(x))

    def pow(self, a: float, b: float) -> float:
        value = math.pow(a, b)
        return _sng(value) if self._powers else value


def _sensitive_rows() -> list:
    return _APCLC["highenergy"] + _APCLC["boundaries"]


def test_sensitive_profiles_are_exact_with_the_ports_rules() -> None:
    if not _APCLC:
        pytest.skip("no corpus")
    assert len(_sensitive_rows()) == 2400
    assert _mismatches(_sensitive_rows(), _apclc) == []


@pytest.mark.parametrize(
    "reading, kwargs, at_least",
    [
        ("LOG/SIN/COS/ATN/SQR results rounded to SINGLE before use", dict(functions=True), 150),
        ("results of ^ rounded to SINGLE before use", dict(powers=True), 300),
    ],
)
def test_corpus_rejects_early_rounding(monkeypatch, reading: str, kwargs: dict,
                                       at_least: int) -> None:
    if not _APCLC:
        pytest.skip("no corpus")
    monkeypatch.setattr(m79apclc_module, "math", _EarlyRounding(**kwargs))
    wrong = len(_mismatches(_sensitive_rows(), _apclc))
    assert wrong >= at_least, f"{reading}: only {wrong} of 2400 sensitive runs disagree"


def test_corpus_rejects_bas_line_80_as_written(monkeypatch) -> None:
    """``.5 * (WT / 32.186)`` evaluated as written (a division by the SINGLE
    32.186) instead of the one compiled SINGLE constant 0.5/32.186."""
    if not _APCLC:
        pytest.skip("no corpus")
    as_written = 0.5 / _sng(32.186)
    assert as_written != m79apclc_module._S_HALF_OVER_G
    monkeypatch.setattr(m79apclc_module, "_S_HALF_OVER_G", as_written)
    wrong = len(_mismatches(_APCLC["highenergy"], _apclc))
    assert wrong >= 60, f"only {wrong} of 600 high-energy runs disagree"
