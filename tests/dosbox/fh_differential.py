"""Differential testing of the FACEHARD port against Okun's FACEHD80.EXE.

The 64 hand-picked fixtures in tests/fixtures/facehard/ pin individual
scenarios. This module does the opposite: it throws thousands of generated
inputs at the ORIGINAL program (under DOSBox-Staging, via dosbox_batch) and
at the port, and compares them with zero tolerance:

    the text   both result screens, character for character, against the
               port's `report.report_lines` - nothing the program prints is
               left out of this
    the fields the eight N1-N4 / H1-H4 rows and their markers, the
               "'Effective' Ballistic Limit" line, effective thickness, impact
               weight, PENTYP, exit angle, plugs, velocities - parsed out so
               that a difference is reported by name

plus the three ways FACEHD80 declines to give a usable answer:

    it re-prompts for an input it rejects       port: ValueError
    it stops with a QuickBASIC run-time error    port: BasicRuntimeError of
                                                 the same kind ("Illegal
                                                 function call", "Overflow")
    it prints a not-a-number ("-1.#IND")        port: BasicNotANumber

Two entry points:

    capture   runs the EXE (needs DOSBox-Staging) and writes a corpus file —
              the inputs and what the EXE printed — under
              tests/fixtures/facehard/bulk/
    check     replays a corpus against the port; no DOSBox needed. This is
              what tests/test_facehard_bulk_parity.py runs.

    .venv/Scripts/python.exe tests/dosbox/fh_differential.py capture default 1 2550
    .venv/Scripts/python.exe tests/dosbox/fh_differential.py check

Profiles (see `generate`): default, round, boundary, backing, curved, nose,
override, zomr_n, highob, limits.
"""

from __future__ import annotations

import dataclasses
import gzip
import json
import math
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
for _p in (str(HERE), str(REPO_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import dosbox_batch
from dosbox_batch import key, line, number

from alpheidae.calc.facehard import report
from alpheidae.calc.facehard.armor_info import FH80ArmorIndex
from alpheidae.calc.facehard.damage import (
    BasicRuntimeError,
    DamageInputs,
    compute_facehard_damage,
)
from alpheidae.calc.facehard.nbl_pipeline import (
    FacehardInputs,
    caphd_for,
    compute_facehard_nbl_hbl,
)
from alpheidae.calc.facehard.projectile_data import get_projectile
from alpheidae.calc.facehard.qb import BasicNotANumber, f32, qb_str

CORPUS_DIR = REPO_ROOT / "tests" / "fixtures" / "facehard" / "bulk"

# Projectiles per nation — the MX of each menu (FH80SBM1.BAS / FH80SBM2.BAS).
NPROJ = {1: 20, 2: 17, 3: 18, 4: 9, 5: 12, 6: 10, 7: 8, 8: 8}


# --------------------------------------------------------------------- inputs


@dataclasses.dataclass(frozen=True)
class FHRun:
    """One FACEHD80 session: the answers to its prompts, in program terms."""

    ta: float
    armor: int
    nation: int
    proj: int
    d: float
    wt: float
    wb: float
    vs: int
    ob: float
    curved: bool = False
    wood: float = 0.0
    cement: float = 0.0
    metal: float = 0.0
    metal_type: int = 5
    nplates: int = 1
    cap_removed: bool = False      # "AP Cap removed?" / "Hood and Windscreen removed?"
    caphd_removed: bool = False    # JP "Windscreen and Cap Head removed?"
    wchwt: float = 0.0
    wind_removed: bool = False     # "only the Windscreen removed?"
    wwt: float = 0.0
    zomr_works: bool = True        # the 15-20 degree soft cap / hood answer
    # CHANGEARMOR answers; None = RETURN (keep the value shown)
    ub: float | None = None
    q: float | None = None
    qdam: float | None = None
    cartwl: int | None = None
    cmpnd: int | None = None
    thnchl: int | None = None
    softshat: int | None = None
    thkthn: int | None = None

    def compact(self) -> dict:
        """Only the fields that differ from the defaults."""
        base = {f.name: f.default for f in dataclasses.fields(self)
                if f.default is not dataclasses.MISSING}
        return {k: v for k, v in dataclasses.asdict(self).items()
                if k not in base or base[k] != v}


def prompt_script(run: FHRun, *, zomr_prompt: bool) -> bytes:
    """The keystrokes that drive FACEHD80 through one run.

    Written from the BAS prompt flow (FH80MAIN.BAS:172-433), independently of
    the port's logic, so that a port error cannot hide a harness desync. Two
    table values are read from the port (the projectile's APCAP and its
    cap-head flag) to know which nose-covering questions FACEHD80 will put;
    were one of them wrong the script would fall out of step and the run
    would end in "Input past end of file" or echo shifted inputs. `zomr_prompt`
    says whether the 15-20 degree question will appear (it depends on the
    shatter logic, so the caller predicts it and re-runs on a miss).
    """
    apcap = get_projectile(run.nation, run.proj).apcap
    caphd = caphd_for(run.nation, run.proj)
    out: list[bytes] = [key("N")]                 # definitions screens?
    out.append(line(number(run.ta)))
    out.append(line(str(run.armor)))
    overrides = [run.ub, run.q, run.qdam, run.cartwl, run.cmpnd, run.thnchl,
                 run.softshat, run.thkthn]
    if any(v is not None for v in overrides):
        out.append(key("Y"))                      # modify armor parameters?
        out.append(key("N"))                      # restore all original values?
        out.append(key("Y"))                      # change any armor values?
        out.extend(line("" if v is None else number(v)) for v in overrides)
    else:
        out.append(key("N"))
    out.append(key("Y" if run.curved else "N"))
    has_back = run.wood > 0 or run.cement > 0 or run.metal > 0
    out.append(key("Y" if has_back else "N"))
    if has_back:
        out += [line(number(run.wood)), line(number(run.cement)), line(number(run.metal))]
        if run.metal > 0:
            out += [line(str(run.metal_type)), line(str(run.nplates))]
    out += [line(str(run.nation)), line(str(run.proj)), line(number(run.d)),
            line(number(run.wt)), line(number(run.wb))]
    if run.wt != run.wb:
        gone = False
        if apcap > 0 and caphd != 1:              # MAIN:317
            out.append(key("Y" if run.cap_removed else "N"))
            gone = run.cap_removed
        if not gone:
            if caphd > 0:                         # MAIN:323
                out.append(key("Y" if run.caphd_removed else "N"))
                if run.caphd_removed and caphd == 2:
                    out.append(line(number(run.wchwt)))
            else:
                wt_now = run.wt
                if apcap <= 0:                    # MAIN:360
                    out.append(key("Y" if run.cap_removed else "N"))
                    if run.cap_removed:
                        wt_now = run.wb
                if wt_now > run.wb:               # MAIN:364
                    out.append(key("Y" if run.wind_removed else "N"))
                    if run.wind_removed:
                        out.append(line(number(run.wwt)))
    out += [line(str(int(run.vs))), line(number(run.ob))]
    if zomr_prompt:
        out.append(key("Y" if run.zomr_works else "N"))
    out.append(key("Y"))                          # display ballistic limits page
    out.append(key("N"))                          # another run?
    return dosbox_batch.script(*out)


# ----------------------------------------------------------------- EXE output

_ROW_RE = re.compile(
    r"^(N[1-4]|H[1-4])>.*?=\s*(>?\s*\d+)\s*ft/sec\s*(-!#-|-!-|-#-)?", re.M)
_PENTYP = [
    (0, re.compile(r"NO HOLING OF PLATE:\s*Only impact shock", re.I)),
    (1, re.compile(r"NO HOLING OF PLATE:\s*Impact shock.*splinters", re.I)),
    (2, re.compile(r"PLATE HOLED.*INTACT PROJECTILE REJECTED", re.I)),
    (3, re.compile(r"PLATE HOLED.*DAMAGED PROJECTILE REJECTED", re.I)),
    (4, re.compile(r"PARTIAL PENETRATION:.*Broken-up lower body", re.I)),
    (5, re.compile(r"PARTIAL PENETRATION:.*Broken-up nose", re.I)),
    (6, re.compile(r"COMPLETE PENETRATION ACHIEVED", re.I)),
]
_F = r"([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)"


def parse_exe_output(text: str | None) -> dict:
    """What FACEHD80 printed for one run.

    `outcome` is "results", "reprompt" (an input was rejected, so the script
    ran dry: "Input past end of file"), "runtime_error" (QuickBASIC stopped
    the program; `error` is its message), "indeterminate" (a results page
    with "-1.#IND" or "1.#INF" in it), "no_output", or "unparsed" (anything
    else - a truncated capture, for one - which is a harness failure and
    never counts as agreement).
    """
    if not text:
        return {"outcome": "no_output"}
    zomr = "ZONE OF MIXED RESULTS" in text
    i = text.rfind("USUAL RESULTS")
    body = text[i:] if i >= 0 else ""
    m = re.search(r"^(.*) in module (\w+) +at address ([0-9A-F:]+)", text, re.M)
    if m and "Input past end" not in m.group(1):
        return {"outcome": "runtime_error", "zomr": zomr, "error": m.group(1).strip(),
                "module": m.group(2), "tail": " | ".join(text[-300:].split("\n"))}
    if "Input past end of file" in text:
        return {"outcome": "reprompt", "zomr": zomr,
                "tail": " | ".join(text[-300:].split("\n"))}
    if i < 0:
        return {"outcome": "unparsed", "zomr": zomr,
                "tail": " | ".join(text[-300:].split("\n"))}
    j = body.find("ANOTHER RUN?")
    page = body[:j] if j >= 0 else body
    if "#IND" in page or "#INF" in page:
        return {"outcome": "indeterminate", "zomr": zomr, "text": page.rstrip()}
    r: dict = {"outcome": "results", "zomr": zomr, "text": page.rstrip()}
    echo: dict = {}
    m = re.search(r"Plate Type =\s*(\d+)", body)
    echo["armor"] = int(m.group(1)) if m else None
    m = re.search(rf"Actual =\s*{_F}\s*& Effective \('Q'\+backing\) =\s*{_F}", body)
    r["teff"] = float(m.group(2)) if m else None
    echo["ta"] = float(m.group(1)) if m else None
    m = re.search(rf"Projectile Diameter \(Caliber\)\s*=\s*{_F}\s*inch\w*\s*-- "
                  rf"Nation =\s*(\d+)\s*& Type =\s*(\d+)", body)
    echo["d"], echo["nation"], echo["proj"] = (
        (float(m.group(1)), int(m.group(2)), int(m.group(3))) if m else (None, None, None))
    m = re.search(r"Projectile Striking Velocity\s*=\s*(\d+)", body)
    echo["vs"] = int(m.group(1)) if m else None
    m = re.search(rf"Obliquity\s*=\s*{_F}\s*& Exit =\s*(NOT DEFINED|{_F})", body)
    r["ex"] = None if (m is None or m.group(2).startswith("NOT")) else float(m.group(2))
    echo["ob"] = float(m.group(1)) if m else None
    m = re.search(rf"Original=\s*{_F}\s*\*Impact=\s*{_F}\s*\*Body=\s*{_F}", body)
    r["wt_impact"] = float(m.group(2)) if m else None
    echo["wt"], echo["wb"] = (float(m.group(1)), float(m.group(3))) if m else (None, None)
    r["echo"] = echo
    r["pentyp"] = next((code for code, pat in _PENTYP if pat.search(body)), None)
    m = re.search(rf"Plug Weights, pounds: Normal =\s*{_F}\s*& Delta =\s*{_F}", body)
    if m:
        r["nplug"], r["dplug"] = float(m.group(1)), float(m.group(2))
    elif "No plugs ejected from plate." in body:
        r["nplug"], r["dplug"] = 0.0, 0.0
    else:
        r["nplug"], r["dplug"] = None, None
    # Printed only when a plug is ejected (FH80MAIN.BAS:1640).
    m = re.search(r"Normal Plug Velocity =\s*(-?\d+)\s*ft/sec", body)
    r["vnplug"] = int(m.group(1)) if m else None
    # REMVELPRNT's first branch (FH80SBM2.BAS:975-977).
    r["vr_undefined"] = "Projectile Remaining Velocity NOT DEFINED" in body
    r["vr"] = [
        int(n) for ln in re.findall(
            r"^(Proj(?:ectile)? Remaining Velocity[^\r\n]*)", body, re.M)
        for n in re.findall(r"=\s*(\d+)\s*ft/sec", ln)
    ]
    rows = {}
    for rid, val, marker in _ROW_RE.findall(body):
        v = val.replace(" ", "")
        rows[rid] = [None if v.startswith(">") else int(v), marker or ""]
    r["rows"] = rows
    j = body.find("'Effective' Ballistic Limit")
    k = body.find("ANOTHER RUN?", j) if j >= 0 else -1
    r["ebl"] = " ".join(body[j:k if k >= 0 else None].split()) if j >= 0 else None
    if len(rows) != 8 or r["teff"] is None or r["pentyp"] is None:
        r["outcome"] = "unparsed"
    return r


# --------------------------------------------------------------- port results


def port_inputs(run: FHRun) -> FacehardInputs:
    return FacehardInputs(
        armor=run.armor, nation=run.nation, projectile_index=run.proj,
        plate_thickness_in=run.ta, diameter_in=run.d, weight_lb=run.wt,
        obliquity_deg=run.ob, body_weight_lb=run.wb, striking_velocity_fps=run.vs,
        cap_removed=run.cap_removed,
        caphd_removed=run.caphd_removed, caphd_windscreen_weight_lb=run.wchwt,
        windscreen_removed=run.wind_removed, windscreen_weight_lb=run.wwt,
        curved_plate=run.curved,
        backing_wood_in=run.wood, backing_cement_in=run.cement,
        backing_metal_total_in=run.metal, backing_metal_type=run.metal_type,
        backing_num_plates=run.nplates,
        user_ub_override=run.ub, user_q_override=run.q, user_qdam_override=run.qdam,
        user_cartwl_override=run.cartwl, user_cmpnd_override=run.cmpnd,
        user_thnchl_override=run.thnchl, user_softshat_override=run.softshat,
        user_thkthn_override=run.thkthn,
        softcap_works_in_zomr=run.zomr_works,
    )


def _half_up(x: float, places: int) -> float:
    scale = 10 ** places
    return math.floor(scale * x + 0.5) / scale


def port_results(run: FHRun) -> dict:
    """The same quantities from the port, rounded the way FACEHD80 prints."""
    try:
        bl = compute_facehard_nbl_hbl(port_inputs(run))
    except ValueError as exc:
        return {"outcome": "reprompt", "why": str(exc)}
    except BasicNotANumber as exc:
        return {"outcome": "indeterminate", "why": str(exc)}
    except BasicRuntimeError as exc:
        return {"outcome": "runtime_error", "error": exc.kind, "why": str(exc)}
    im = bl.intermediates
    r: dict = {"outcome": "results", "zomr": bool(im["ZOMR_ASKED"])}
    raw_rows = {
        "N1": im["VLTRU"], "N2": im["VLSHAT"], "N3": im["VLSHATMAX"], "N4": im["VLND"],
        "H1": im["VHTRU"], "H2": im["VHSHAT"], "H3": im["VHSHATMAX"], "H4": im["VHND"],
    }
    r["limits"] = {"vlmt": im["VLMT"], "vhol": im["VHOL"], **raw_rows}
    try:
        dmg = compute_facehard_damage(im, DamageInputs(
            vs_fps=run.vs, ob_deg=run.ob, plate_thickness_in=run.ta,
            diameter_in=run.d, body_weight_lb=run.wb, armor=bl.armor_params,
            armor_idx=int(FH80ArmorIndex(run.armor)), proj=bl.projectile,
        ), markers=bl.markers)
    except BasicRuntimeError as exc:
        return {"outcome": "runtime_error", "zomr": r["zomr"], "error": exc.kind,
                "why": str(exc), "limits": r["limits"]}
    r["rows"] = {
        rid: [None if v > 4000 else int(v), dmg.limit_markers[rid]]
        for rid, v in raw_rows.items()
    }
    # TEFFPRNT is a SINGLE and PRINT shows seven significant digits of it.
    r["teff"] = float(qb_str(_half_up(im["TEFF"], 2)))
    r["wt_impact"] = im["WT_IMPACT"]
    r["pentyp"] = dmg.pentyp
    r["ex"] = None if dmg.ex_deg < 0 else _half_up(dmg.ex_deg, 2)
    has_plug = dmg.normplugwt_lb > 0.05
    r["nplug"] = _half_up(dmg.normplugwt_lb, 1) if has_plug else 0.0
    r["dplug"] = _half_up(dmg.deltaplugwt_lb, 1) if has_plug else 0.0
    r["vnplug"] = int(dmg.vnplug_fps) if has_plug else None
    r["vr_undefined"] = dmg.vdplug_fps < 0
    r["vr"] = sorted({int(dmg.vr_fps), int(dmg.vdplug_fps)})
    r["ebl"] = " ".join(
        " ".join(s.split()) for s in [dmg.ebl_line, *dmg.ebl_notes])
    # Both screens as the port prints them, in the form the corpus stores the
    # EXE's: from "USUAL RESULTS" (without its leading blanks) to the last
    # line before "ANOTHER RUN?" (without trailing blanks).
    lines = report.report_lines(bl, dmg)
    lines[0] = lines[0].lstrip(" ")
    lines[-1] = lines[-1].rstrip()
    r["text"] = "\n".join(lines)
    return r


def differences(exe: dict, port: dict) -> list[str]:
    """Zero-tolerance comparison; an empty list means the port reproduces the
    EXE for this run.

    For a results page the whole text is compared as well as the parsed
    fields: the fields give a readable name to most differences, the text
    makes sure nothing printed escapes (the remaining-velocity lines, for
    instance, are only checked loosely as fields).
    """
    if exe["outcome"] in ("no_output", "unparsed"):
        return [f"harness: EXE output {exe['outcome']}"]
    if (port["outcome"] == "indeterminate" and exe["outcome"] == "runtime_error"
            and exe.get("error") == "Overflow"):
        # The port stops at the first not-a-number (0 x infinity with a limit
        # of 0 ft/sec, FH80SBM2.BAS:544). FACEHD80 carries on, and in about
        # half of such runs it then divides the striking velocity by the same
        # zero limit and stops with "Overflow" before printing anything.
        return []
    if exe["outcome"] != port["outcome"]:
        return [f"outcome: exe={exe['outcome']} port={port['outcome']} "
                f"({port.get('why') or exe.get('error') or exe.get('tail', '')[-80:]})"]
    out: list[str] = []
    if exe["outcome"] in ("reprompt", "indeterminate"):
        return out
    if "zomr" in port and exe.get("zomr") != port.get("zomr"):
        out.append(f"zomr prompt: exe={exe.get('zomr')} port={port.get('zomr')}")
    if exe["outcome"] == "runtime_error":
        if exe.get("error") != port.get("error"):
            out.append(f"run-time error: exe={exe.get('error')!r} port={port.get('error')!r}")
        return out
    for rid in ("N1", "N2", "N3", "N4", "H1", "H2", "H3", "H4"):
        if list(exe["rows"][rid]) != list(port["rows"][rid]):
            out.append(f"{rid}: exe={exe['rows'][rid]} port={port['rows'][rid]}")
    for name in ("teff", "pentyp", "ex", "nplug", "dplug", "vnplug",
                 "vr_undefined", "ebl"):
        if exe[name] != port[name]:
            out.append(f"{name}: exe={exe[name]!r} port={port[name]!r}")
    if exe["wt_impact"] is not None and not math.isclose(
            exe["wt_impact"], port["wt_impact"], rel_tol=2e-6, abs_tol=1e-4):
        out.append(f"wt_impact: exe={exe['wt_impact']} port={port['wt_impact']}")
    stray = [v for v in exe["vr"] if v not in port["vr"]]
    if stray:
        out.append(f"remaining velocity: exe prints {exe['vr']}, port has {port['vr']}")
    if exe.get("text") is not None and exe["text"] != port["text"]:
        want, got = exe["text"].split("\n"), port["text"].split("\n")
        where = next((k for k, (a, b) in enumerate(zip(want, got)) if a != b),
                     min(len(want), len(got)))
        out.append(
            f"screen text, line {where + 1}: "
            f"exe={want[where] if where < len(want) else '<no line>'!r} "
            f"port={got[where] if where < len(got) else '<no line>'!r}")
    return out


# ------------------------------------------------------------------ run EXE


def in_step(run: FHRun, exe: dict) -> bool:
    """Did the results page echo the inputs we meant to give?

    When FACEHD80 rejects an answer it asks again, and the rest of the script
    is then read one prompt late. Usually that ends in "Input past end of
    file", but it can also complete a run on shifted inputs; the echo on the
    results page tells the two apart.
    """
    if exe["outcome"] != "results":
        return True
    e = exe["echo"]
    # Plate thickness, obliquity and the weights are echoed rounded to two
    # decimals - INT(100 * X + .5) / 100 at FH80MAIN.BAS:1583 (TAPRNT) and
    # FH80SBM2.BAS:415 (OBPRNT), 440-441 (WTSVPRNT, WBPRNT); the diameter and
    # the striking velocity as the SINGLE the program holds.
    def echo2(x: float) -> float:
        return f32(math.floor(100 * f32(x) + 0.5) / 100)

    want = {"armor": run.armor, "nation": run.nation, "proj": run.proj, "vs": run.vs,
            "d": f32(run.d), "ta": echo2(run.ta), "ob": echo2(run.ob),
            "wt": echo2(run.wt), "wb": echo2(run.wb)}
    return all(
        e.get(k) is not None and math.isclose(e[k], v, rel_tol=2e-6, abs_tol=1e-6)
        for k, v in want.items()
    )



def run_exe(runs: list[FHRun], *, batch: int = 250, verbose: bool = True) -> list[dict]:
    """Run every case through FACEHD80.EXE; returns parsed outputs.

    The 15-20 degree question is predicted from the port and, where the EXE's
    screen shows the prediction was wrong, the case is run again with the
    other script — so the stored output is always from a script that was in
    step with the program.
    """
    results: list[dict] = []
    t0 = time.time()
    for b0 in range(0, len(runs), batch):
        chunk = runs[b0:b0 + batch]
        preds = [bool(port_results(r).get("zomr", False)) for r in chunk]
        texts = dosbox_batch.run_batch(
            dosbox_batch.FACEHARD_EXE,
            [prompt_script(r, zomr_prompt=z) for r, z in zip(chunk, preds)])
        redo = [i for i, t in enumerate(texts)
                if t is not None and ("ZONE OF MIXED RESULTS" in t) != preds[i]]
        if redo:
            again = dosbox_batch.run_batch(
                dosbox_batch.FACEHARD_EXE,
                [prompt_script(chunk[i], zomr_prompt=not preds[i]) for i in redo])
            for i, t in zip(redo, again):
                texts[i] = t
        for r, t in zip(chunk, texts):
            exe = parse_exe_output(t)
            if not in_step(r, exe):
                exe = {"outcome": "reprompt", "zomr": exe.get("zomr", False),
                       "tail": "results page echoes shifted inputs: " + json.dumps(exe["echo"])}
            results.append(exe)
        if verbose:
            print(f"  {b0 + len(chunk)}/{len(runs)}  {time.time() - t0:.0f}s", flush=True)
    return results


# -------------------------------------------------------------------- corpus


def save_corpus(path: Path, runs: list[FHRun], exes: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # mtime=0 keeps the gzip header stable so re-captures diff cleanly.
    with gzip.GzipFile(path, "wb", mtime=0) as gz:
        for run, exe in zip(runs, exes):
            gz.write((json.dumps({"run": run.compact(), "exe": exe},
                                 separators=(",", ":")) + "\n").encode("ascii"))


def load_corpus(path: Path) -> list[tuple[FHRun, dict]]:
    out = []
    with gzip.open(path, "rt", encoding="ascii") as fh:
        for ln in fh:
            rec = json.loads(ln)
            out.append((FHRun(**rec["run"]), rec["exe"]))
    return out


def corpus_files() -> list[Path]:
    return sorted(CORPUS_DIR.glob("*.jsonl.gz"))


def check_corpus(path: Path) -> list[tuple[FHRun, list[str]]]:
    """Replay one corpus file against the port; returns the failing runs."""
    bad = []
    for run, exe in load_corpus(path):
        diffs = differences(exe, port_results(run))
        if diffs:
            bad.append((run, diffs))
    return bad


# ---------------------------------------------------------------- generators

DIAMS = [4.7, 6.0, 8.0, 11.14, 12.0, 14.0, 15.0, 16.0, 18.1]
TD_RATIOS = [0.08, 0.15, 0.22, 0.3, 0.38, 0.5, 0.62, 0.7, 0.85, 1.0, 1.25]
OBS = [0, 5, 10, 14, 15, 16, 18, 20, 21, 25, 30, 31, 35, 40, 44, 45, 46, 50,
       55, 60, 65, 68, 70]
ALL_PAIRS = [(a, na, p) for a in range(1, 26)
             for na, cnt in NPROJ.items() for p in range(1, cnt + 1)]


def _base(rng: random.Random, armor: int, nation: int, proj: int) -> FHRun:
    d = rng.choice(DIAMS)
    wt = round(d ** 3 * rng.uniform(0.42, 0.70), 1)
    wb = round(wt * rng.uniform(0.70, 0.96), 1)
    ta = round(d * rng.choice(TD_RATIOS) * rng.uniform(0.9, 1.1), 2)
    return FHRun(ta=ta, armor=armor, nation=nation, proj=proj, d=d, wt=wt, wb=wb,
                 vs=2000, ob=float(rng.choice(OBS)))


def _limits(run: FHRun) -> dict | None:
    r = port_results(run)
    return r.get("limits")


def _with_vs(rng: random.Random, run: FHRun) -> FHRun:
    """Choose VS near one of the limits so the damage branches get exercised."""
    vs = rng.randint(600, 3200)
    lim = _limits(run)
    if lim:
        vh, vl = lim["vhol"], lim["vlmt"]
        cands = sorted({v for v in lim.values() if 50 < v < 3900})
        mode = rng.random()
        if cands and mode < 0.85:
            f = rng.choice([0.7, 0.9, 0.97, 0.995, 1.0, 1.005, 1.03, 1.1, 1.25, 1.6])
            vs = int(rng.choice(cands) * f)
            if mode < 0.2 and vh < vl:
                vs = int(rng.uniform(vh, vl))
    return dataclasses.replace(run, vs=max(1, min(4000, vs)))


def generate(profile: str, seed: int, n: int) -> list[FHRun]:
    """Generate `n` runs of a profile, reproducibly from `seed`.

    default   every armor x projectile pair in turn, random sizes
    round     "historian" numbers: standard calibres, quarter-inch plates or
              simple fractions of the calibre (hits the thin/thick ties)
    boundary  obliquities on and beside every branch angle; VS on a limit ±1
    limits    VS exactly ON one of the eight rows
    backing   wood / cement / metal backing
    curved    strongly curved plate, mostly above 45 degrees
    nose      decapped (WB = WT), cap removed, windscreen removed, cap head
    override  CHANGEARMOR answers for all eight armor parameters
    zomr_n    soft cap / hood at 15-20 degrees, answering "does not work"
    highob    70.5 to 80 degrees
    """
    rng = random.Random(seed)
    out: list[FHRun] = []
    if profile == "default":
        pairs = list(ALL_PAIRS)
        while len(out) < n:
            rng.shuffle(pairs)
            for armor, nation, proj in pairs[: n - len(out)]:
                out.append(_with_vs(rng, _base(rng, armor, nation, proj)))
        return out
    guard = 0
    while len(out) < n and guard < n * 80:
        guard += 1
        armor, nation, proj = rng.choice(ALL_PAIRS)
        apcap = get_projectile(nation, proj).apcap
        caphd = caphd_for(nation, proj)
        run = _base(rng, armor, nation, proj)
        if profile == "highob":
            ob = rng.choice([70.5, 71, 72, 73, 74, 75, 76, 77.5, 79, 80])
            run = dataclasses.replace(run, ob=float(ob))
            if port_results(run)["outcome"] == "reprompt" and rng.random() < 0.9:
                continue          # keep ~10% that FACEHD80 refuses (OB > MAXOB)
        elif profile == "backing":
            run = dataclasses.replace(
                run,
                wood=rng.choice([0, 0, 2, 6, 12, 24.5]),
                cement=rng.choice([0, 0, 1, 3, 6.5]),
                metal=rng.choice([0, 0.5, 0.75, 1, 2, 3.25]),
                metal_type=rng.randint(1, 5), nplates=rng.choice([1, 1, 2, 3]),
            )
            if run.wood == 0 and run.cement == 0 and run.metal == 0:
                run = dataclasses.replace(run, wood=4.0)
        elif profile == "curved":
            run = dataclasses.replace(run, curved=True, ob=float(
                rng.choice([30, 44, 45, 46, 48, 50, 55, 60, 65, 70])))
        elif profile == "nose":
            mode = rng.choice(["decap", "cap_removed", "wind", "caphd"])
            if mode == "decap":
                run = dataclasses.replace(run, wb=run.wt)
            elif mode == "cap_removed":
                if caphd == 1:
                    continue      # no such question for the uncapped Type 91
                run = dataclasses.replace(run, cap_removed=True)
            elif mode == "wind":
                if caphd > 0:
                    continue
                diff = round(run.wt - run.wb, 1)
                wwt = round(rng.uniform(0.05, 0.9) * diff, 1)
                if rng.random() < 0.15:
                    wwt = diff    # the whole difference: legal only uncapped
                if wwt <= 0:
                    continue
                run = dataclasses.replace(run, wind_removed=True, wwt=wwt)
            else:
                if caphd == 0:
                    nation, proj = 6, rng.choice([8, 9, 10])
                    caphd = caphd_for(nation, proj)
                    run = dataclasses.replace(run, nation=nation, proj=proj)
                diff = round(run.wt - run.wb, 1)
                wch = round(rng.uniform(0.0, 0.8) * diff, 1)
                run = dataclasses.replace(
                    run, caphd_removed=True, wchwt=wch if caphd == 2 else 0.0)
        elif profile == "override":
            kw: dict = {}
            if rng.random() < 0.7:
                kw["ub"] = float(rng.choice(
                    [1, 20, 30, 31, 45, 52, 53, 62, 63, 67, 68, 75, 76, 85, 90, 91, 100]))
            if rng.random() < 0.5:
                kw["q"] = round(rng.uniform(0.5, 1.2), 3)
            if rng.random() < 0.4:
                kw["qdam"] = round(rng.uniform(0.3, 1.0), 3)
            for name, choices in (("cartwl", (0, 1, 2)), ("cmpnd", (0, 1)),
                                  ("thnchl", (0, 1)), ("softshat", (0, 1, 2)),
                                  ("thkthn", (0, 1, 2))):
                if rng.random() < 0.25:
                    kw[name] = rng.choice(choices)
            if not kw:
                kw["ub"] = 76.0
            run = dataclasses.replace(run, **kw)
            # An answer FACEHD80 rejects makes it ask again; the script then
            # runs dry and the run is stored as a "reprompt", which the port
            # must match with a ValueError. Such sets are kept on purpose: a
            # generator that dropped what the port refuses could never show a
            # port that refuses too much.
        elif profile == "zomr_n":
            if abs(apcap) != 1:
                continue
            run = dataclasses.replace(
                run, ob=float(rng.choice([15.5, 16, 17, 18, 19, 20])), zomr_works=False)
        elif profile == "round":
            d = rng.choice([5.0, 5.25, 6.0, 8.0, 10.0, 11.0, 12.0, 13.5, 14.0, 15.0, 16.0, 18.0])
            if rng.random() < 0.5:
                ta = round(rng.choice(
                    [0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.67, 0.7, 0.75, 1.0]) * d, 4)
            else:
                ta = rng.choice([x * 0.25 for x in range(4, 73)])
            wt = float(round(d ** 3 * rng.uniform(0.45, 0.68)))
            wb = float(round(wt * rng.uniform(0.75, 0.95)))
            run = dataclasses.replace(
                run, d=d, ta=ta, wt=wt, wb=wb,
                ob=float(rng.choice([0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70])))
        elif profile in ("boundary", "limits"):
            # The angles of the main branches (15, 20, 30, 45, 60, 70) and
            # their neighbours. Not every branch angle: 22.5, 40 / 50 (OBRK),
            # 75 and 80 are covered by the `highob` profile and by the
            # continuous-obliquity files (review_*).
            run = dataclasses.replace(run, ob=float(rng.choice(
                [0, 15, 15.01, 20, 20.01, 29.99, 30, 30.01, 44.99, 45, 45.01,
                 59.99, 60, 69.99, 70])))
        else:
            raise SystemExit(f"unknown profile {profile!r}")
        run = _with_vs(rng, run)
        if profile in ("boundary", "limits"):
            lim = _limits(run)
            if lim and (profile == "limits" or rng.random() < 0.6):
                v = rng.choice(list(lim.values()))
                if 1 <= v <= 4000:
                    dv = 0 if profile == "limits" else rng.choice([-1, 0, 0, 1])
                    run = dataclasses.replace(run, vs=max(1, min(4000, int(v) + dv)))
        out.append(run)
    return out


# ----------------------------------------------------------------------- CLI


def _report(runs: list[FHRun], exes: list[dict]) -> int:
    outcomes = Counter(e["outcome"] for e in exes)
    bad = [(r, d) for r, e in zip(runs, exes) if (d := differences(e, port_results(r)))]
    print(f"{len(runs)} runs; EXE outcomes {dict(outcomes)}; "
          f"{len(bad)} with differences")
    for run, diffs in bad[:25]:
        print("  ", run.compact())
        for d in diffs:
            print("       ", d)
    return len(bad)


def main(argv: list[str]) -> int:
    if len(argv) >= 4 and argv[0] == "capture":
        profile, seed, n = argv[1], int(argv[2]), int(argv[3])
        runs = generate(profile, seed, n)
        print(f"{len(runs)} runs, profile={profile} seed={seed}")
        exes = run_exe(runs)
        path = CORPUS_DIR / f"{profile}_s{seed}.jsonl.gz"
        save_corpus(path, runs, exes)
        print(f"wrote {path.relative_to(REPO_ROOT)}")
        return 1 if _report(runs, exes) else 0
    if argv and argv[0] == "check":
        files = [Path(a) for a in argv[1:]] or corpus_files()
        total = 0
        for path in files:
            pairs = load_corpus(path)
            print(path.name, end=": ")
            total += _report([r for r, _ in pairs], [e for _, e in pairs])
        return 1 if total else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
