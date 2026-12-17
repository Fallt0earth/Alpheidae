"""Differential testing of the M79APCLC port against Okun's original EXEs.

Runs ``Docs/M79APCLC/M79apclc.exe`` (and ``M79lprnt.exe``) under
DOSBox-Staging on generated inputs, parses every number they print and
compares it with ``alpheidae.calc.m79apclc`` — exactly, not within a
tolerance. It also writes the corpus of real EXE outputs that
``tests/test_m79_exe_corpus.py`` replays without DOSBox.

Not a pytest module (needs DOSBox-Staging and the EXEs). From the repo root:

    # compare port and EXE on freshly generated cases
    .venv/Scripts/python.exe tests/dosbox/m79_differential.py run --profile default --n 1500 --seed 1
    .venv/Scripts/python.exe tests/dosbox/m79_differential.py run --program lprnt --profile table --n 800

    # compare the port with the stored corpus (no DOSBox needed)
    .venv/Scripts/python.exe tests/dosbox/m79_differential.py check

    # re-run the stored corpus inputs through the EXE and confirm the stored outputs
    .venv/Scripts/python.exe tests/dosbox/m79_differential.py verify

    # rebuild the stored corpora (all profiles, fixed seeds; imported case
    # lists already in a corpus are carried over and run again)
    .venv/Scripts/python.exe tests/dosbox/m79_differential.py build
    .venv/Scripts/python.exe tests/dosbox/m79_differential.py build --program lprnt

``--cases-from [LABEL=]FILE`` adds the cases of a JSON-lines file (objects
with the answer keys d, wt, ta, qa, ob, vs, pe, or with a "case" object
holding them) to ``run`` or ``build``; the corpus profiles ``fuzz_default_s1``
and ``fuzz_edges_s2`` came in that way from an earlier fuzzing session.

How the EXEs are driven
-----------------------
``dosbox_batch.run_batch`` feeds each run a stdin script: one line per INPUT
question, then single keystrokes for the Y/N questions. An answer the program
rejects makes it ask again; every later script line is then read one
question late. Such a run is recorded by the first question that was asked
twice and nothing it prints afterwards is used: M79apclc always ends it with
"Input past end of file", but M79lprnt can run to completion on the shifted
answers.

M79lprnt prints its table with LPRINT. DOSBox has no printer: BRUN45 stops
with "Device unavailable" because the BIOS data area lists no LPT1, and DOS
writes to LPT1 go nowhere. ``LPTCAP_COM`` below is a 121-byte resident
program, assembled here from its listing, that sets a non-zero LPT1 port in
the BIOS data area and redirects every DOS write on the printer handle to
standard output, so the table lands in the redirected output file in program
order. Each M79lprnt run here is a single table row (minimum thickness =
maximum thickness), which is what ``m79lprnt_row`` ports.

Profiles (M79apclc)
-------------------
default      log-uniform T/D, mixed obliquities, VS around the limits
edges        thickness and obliquity break points of the listing
highenergy   energy densities of 8,388,608 and up: the printed whole number is
             the SINGLE itself, so the ballistic limit is checked to its last bit
boundaries   VS (or QA) placed within one SINGLE step of a rounding boundary
             of VR, EX, DF, the nose-first limit, the energy limit and the NBL
gates        the input tests: T/D of .001 and 6, OB of 0 and 80, VS of 3500,
             PE of 10, zero and negative answers
rows         T/D exactly on a thickness-row bound with plate quality != 1
basefirst    thin plate, high obliquity: base-first region
realistic    shipped gun calibers, 0.01-inch thicknesses, shipped armor
             qualities and elongations
printties    T/D whose seven-digit print has to round an exact half

Profiles (M79lprnt)
-------------------
table        ordinary rows, base-first rows, rows on the thickness-row bounds,
             and energies of 8,388,608 and up
gates        that program's input tests (they differ from M79apclc's)
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import gzip
import json
import math
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_HERE = Path(__file__).resolve().parent
REPO_ROOT = _HERE.parents[1]
for _p in (str(REPO_ROOT / "src"), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import dosbox_batch as db  # noqa: E402

from alpheidae.calc.m79apclc import (  # noqa: E402
    M79InputRejected,
    _sng,
    m79apclc_run,
    m79lprnt_row,
)

FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures" / "m79apclc"
CORPUS_PATH = FIXTURES_DIR / "exe_corpus.jsonl.gz"
LPRNT_CORPUS_PATH = FIXTURES_DIR / "lprnt_exe_corpus.jsonl.gz"

# Order of the answers in a case, and of the printed values in a corpus row.
APCLC_INPUTS = ("d", "wt", "ta", "qa", "ob", "vs", "pe")
APCLC_FIELDS = (
    "max_thickness_in", "min_thickness_in", "t_over_d", "nbl_fps",
    "energy_density", "energy_normal", "nbl_nf_fps", "nbl_nf_ratio",
    "vs_nbl_ratio", "regime", "energy_nbl_fps", "energy_nbl_ratio", "vs_fps",
    "ob_deg", "outcome", "ex_deg", "df_deg", "vr_fps",
)
LPRNT_INPUTS = ("d", "wt", "ta", "qa", "pe", "ob")
LPRNT_FIELDS = (
    "thickness_in", "t_over_d", "nbl_fps", "energy_density", "energy_normal",
    "nbl_nf_fps", "energy_nf", "energy_nf_normal", "nbl_over_3500",
)

# The questions, in program order, with the BASIC variable each one sets.
APCLC_PROMPTS = (
    ("D", "Projectile Diameter (Inches): "),
    ("WT", "Projectile Total Weight (Pounds): "),
    ("TA", "Plate Thickness (Inches): "),
    ("QA", "Plate Quality Factor (Dimensionless): "),
    ("OB", "Obliquity (Degrees) (80 Degrees Maximum): "),
    ("VS", "Striking Velocity (Feet/Second) (3500 Feet/Second Maximum): "),
    ("PE", "Percent Elongation of Armor Metal Used (10% Minimum): "),
)
LPRNT_PROMPTS = (
    ("D", "Projectile Diameter (Inches): "),
    ("WT", "Projectile Total Weight (Pounds): "),
    ("MINT", "Minimum Plate Thickness (Inches): "),
    ("MAXT", "Maximum Plate Thickness (Inches): "),
    ("STEPT", "Thickness Step (Inches) (0.0001 minimum, if not zero): "),
    ("QA", "Plate Quality Factor (Dimensionless): "),
    ("PE", "Plate Percent Elongation (10% Minimum): "),
    ("OB", "Obliquity (Degrees) (80 Degrees Maximum): "),
)


# ---------------------------------------------------------------------------
# Parsing what the EXEs print
# ---------------------------------------------------------------------------

# A number as QuickBASIC PRINTs it: 336, .9358289, 1.234568E+07, and for a
# zero divisor 1.#INF / -1.#IND.
_NUM = r"([-+]?1\.#(?:INF|IND|QNAN)|[-+]?(?:\d+\.?\d*|\.\d+)(?:[ED][-+]?\d+)?)"


def _number(text: str | None) -> int | float | None:
    if text is None:
        return None
    text = text.strip().lstrip("%")   # "%" = PRINT USING field overflow
    if "#INF" in text:
        return -math.inf if text.startswith("-") else math.inf
    if "#IND" in text or "#QNAN" in text:
        return math.nan
    if re.fullmatch(r"[-+]?\d+", text):
        return int(text)
    return float(text.replace("D", "E"))


def _first_reprompt(text: str, prompts: tuple[tuple[str, str], ...]) -> str | None:
    """The variable whose question the program asked a second time first."""
    best: tuple[int, str] | None = None
    for var, prompt in prompts:
        first = text.find(prompt)
        if first < 0:
            continue
        second = text.find(prompt, first + len(prompt))
        if second >= 0 and (best is None or second < best[0]):
            best = (second, var)
    return None if best is None else best[1]


def parse_m79apclc(text: str | None) -> dict:
    """One M79apclc.exe run -> ``{"status": "ok", "printed": {...}}`` with the
    keys of `M79Run.printout()`, or ``{"status": "reprompt", "prompt": VAR}``
    when the program refused an answer, or ``{"status": "error", ...}``."""
    if not text:
        return {"status": "error", "detail": "no output"}

    def grab(pattern: str, group: int = 1) -> int | float | None:
        m = re.search(pattern, text)
        return _number(m.group(group)) if m else None

    # A question asked twice means an answer was refused. Whatever follows
    # was computed from script lines read one question late, so it is not a
    # result for this case even if the run happens to complete.
    var = _first_reprompt(text, APCLC_PROMPTS)
    if var is not None:
        return {"status": "reprompt", "prompt": var}
    if not re.search(rf"Navy Ballistic Limit =\s*{_NUM}\s*feet/second", text):
        return {"status": "error", "detail": text[-300:]}

    p: dict[str, object] = {}
    p["max_thickness_in"] = grab(rf"MAXIMUM ALLOWED PLATE THICKNESS IS 6 CALIBERS =\s*{_NUM}")
    p["min_thickness_in"] = grab(rf"MINIMUM ALLOWED PLATE THICKNESS IS \.001 CALIBER =\s*{_NUM}")
    p["t_over_d"] = grab(rf"PLATE THICKNESS IN CALIBERS =\s*{_NUM}")
    p["nbl_fps"] = grab(rf"Navy Ballistic Limit =\s*{_NUM}\s*feet/second")
    p["energy_density"] = grab(rf"Energy/Unit Hole Volume\s*=\s*{_NUM}")
    p["energy_normal"] = grab(rf"Energy Density X COS\(OB\)\^2\s*=\s*{_NUM}")
    m = re.search(
        rf"Navy B\.L\. \(Nose-First Penetration\) =\s*(?:NAVY B\.L\. \(Always Nose-First\)|{_NUM})",
        text)
    p["nbl_nf_fps"] = _number(m.group(1)) if m and m.group(1) else None
    m = re.search(
        rf"NBL\(N\.F\.\)/TRUE NBL RATIO =\s*{_NUM}\s*--- VS/TRUE NBL RATIO =\s*{_NUM}", text)
    p["nbl_nf_ratio"] = _number(m.group(1)) if m else None
    p["vs_nbl_ratio"] = _number(m.group(2)) if m else None
    if "ALL PENETRATIONS NOSE-FIRST AT OB <= 45" in text:
        p["regime"] = "nose_first_le_45"
    elif "BASE-FIRST PENETRATION AT OB > 45" in text:
        p["regime"] = "base_first_gt_45"
    elif "NOSE-FIRST PENETRATION AT OB > 45" in text:
        p["regime"] = "nose_first_gt_45"
    else:
        p["regime"] = None
    m = re.search(
        rf"ENERGY NBL =\s*{_NUM}\s*feet/second -- ENERGY NBL/TRUE NBL RATIO =\s*{_NUM}", text)
    p["energy_nbl_fps"] = _number(m.group(1)) if m else None
    p["energy_nbl_ratio"] = _number(m.group(2)) if m else None
    p["vs_fps"] = grab(rf"Striking Velocity \(VS\) =\s*{_NUM}")
    p["ob_deg"] = grab(rf"Obliquity Angle   \(OB\) =\s*{_NUM}")
    if "No complete penetration" in text:
        p["outcome"] = "no_penetration"
    elif "Base-First Penetration occurred" in text:
        p["outcome"] = "base_first"
    elif "Nose-First Penetration occurred" in text:
        p["outcome"] = "nose_first"
    else:
        p["outcome"] = None
    p["ex_deg"] = grab(rf"Exit Angle \(EX\)[^=]*=\s*{_NUM}")
    p["df_deg"] = grab(rf"Deflection Angle \(OB - EX\) =\s*{_NUM}")
    p["vr_fps"] = grab(rf"Remaining Velocity \(VR\) =\s*{_NUM}")
    return {"status": "ok", "printed": p}


def parse_m79lprnt(text: str | None) -> dict:
    """One single-row M79lprnt.exe run (printer text captured into stdout)."""
    if not text:
        return {"status": "error", "detail": "no output"}
    # As in parse_m79apclc: a question asked twice is a refused answer. Here
    # the run often completes all the same, on answers read one question
    # late (M79lprnt.bas:39 skips questions), which must not be mistaken
    # for a result.
    var = _first_reprompt(text, LPRNT_PROMPTS)
    if var is not None:
        return {"status": "reprompt", "prompt": var}
    header = "    T     T/D       NBL    ENERGY    ECOSOB^2     NBLNF   ENRGNF    ENFCOB^2"
    at = text.find(header)
    if at < 0:
        return {"status": "error", "detail": text[-300:]}
    # LPRINT starts a new line after 80 columns. A row with "%"-flagged
    # fields (a number too wide for its PRINT USING format) is longer than
    # that: a number runs on into the next line, possibly split in the
    # middle (a physical line of exactly 80 characters is joined to its
    # successor), and a string that no longer fits ("=ENRGY    =ECSOB^2")
    # is moved to the next line whole.
    rest = text[at + len(header):]
    lines = [ln.rstrip("\r") for ln in rest.split("\n")]
    tokens: list[str] = []
    row = ""
    i = 0
    while len(tokens) < 8 and i < len(lines):
        piece = lines[i]
        while len(lines[i]) == 80 and i + 1 < len(lines):
            i += 1
            piece += lines[i]
        i += 1
        if piece.startswith(("NBL > 3500", "Finished!")):
            break
        row += piece
        tokens += piece.split()
    if len(tokens) != 8:
        return {"status": "error", "detail": f"unexpected table row {row!r}"}
    p: dict[str, object] = {
        "thickness_in": _number(tokens[0]),
        "t_over_d": _number(tokens[1]),
        "nbl_fps": _number(tokens[2]),
        "energy_density": _number(tokens[3]),
        "energy_normal": _number(tokens[4]),
    }
    if tokens[5] == "=NBL":
        if tokens[6:] != ["=ENRGY", "=ECSOB^2"]:
            return {"status": "error", "detail": f"unexpected table row {row!r}"}
        p.update(nbl_nf_fps=None, energy_nf=None, energy_nf_normal=None)
    else:
        p.update(
            nbl_nf_fps=_number(tokens[5]),
            energy_nf=_number(tokens[6]),
            energy_nf_normal=_number(tokens[7]),
        )
    p["nbl_over_3500"] = "NBL > 3500:  TERMINATING RUN!" in rest
    return {"status": "ok", "printed": p}


# ---------------------------------------------------------------------------
# The port's answer in the same shape
# ---------------------------------------------------------------------------


def port_m79apclc(case: dict) -> dict:
    try:
        run = m79apclc_run(
            diameter_in=case["d"], weight_lb=case["wt"], plate_thickness_in=case["ta"],
            plate_quality_factor=case["qa"], obliquity_deg=case["ob"],
            striking_velocity_fps=case["vs"], pct_elongation=case["pe"],
        )
    except M79InputRejected as exc:
        return {"status": "reprompt", "prompt": exc.prompt}
    except (ArithmeticError, ValueError) as exc:
        return {"status": "error", "detail": f"{type(exc).__name__}: {exc}"}
    return {"status": "ok", "printed": run.printout()}


def port_m79lprnt(case: dict) -> dict:
    try:
        row = m79lprnt_row(
            diameter_in=case["d"], weight_lb=case["wt"], plate_thickness_in=case["ta"],
            plate_quality_factor=case["qa"], pct_elongation=case["pe"],
            obliquity_deg=case["ob"],
        )
    except M79InputRejected as exc:
        return {"status": "reprompt", "prompt": exc.prompt}
    except (ArithmeticError, ValueError) as exc:
        return {"status": "error", "detail": f"{type(exc).__name__}: {exc}"}
    return {"status": "ok", "printed": row.printout()}


def same_value(exe: object, port: object) -> bool:
    """Is the port's value the number the EXE printed?

    Whole numbers below 10,000,000 print in full and must be equal. Anything
    else is a SINGLE printed to 7 significant digits (or in E notation), so
    it is compared to that precision.
    """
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


def differences(exe: dict, port: dict, fields: tuple[str, ...]) -> list[str]:
    """Names of what differs between an EXE record and a port record."""
    if exe["status"] != port["status"]:
        return [f"status:exe={exe['status']},port={port['status']}"]
    if exe["status"] == "reprompt":
        if exe["prompt"] != port["prompt"]:
            return [f"reprompt:exe={exe['prompt']},port={port['prompt']}"]
        return []
    if exe["status"] != "ok":
        return []
    return [k for k in fields if not same_value(exe["printed"].get(k), port["printed"].get(k))]


# ---------------------------------------------------------------------------
# Running the EXEs
# ---------------------------------------------------------------------------


def apclc_script(case: dict) -> bytes:
    """D, W, T, QA, OB, VS, PE, then N to the three printer / another-run
    questions (M79apclc.bas:149-170)."""
    return db.script(
        *(db.line(db.number(case[k])) for k in APCLC_INPUTS),
        db.key("N"), db.key("N"), db.key("N"),
    )


def run_m79apclc(cases: list[dict], *, chunk: int = 300, progress: str = "") -> list[dict]:
    """Run M79apclc.exe on each case; one parsed record per case."""
    out: list[dict] = []
    t0 = time.time()
    for start in range(0, len(cases), chunk):
        part = cases[start:start + chunk]
        texts = db.run_batch(db.M79APCLC_EXE, [apclc_script(c) for c in part])
        out.extend(parse_m79apclc(t) for t in texts)
        if progress:
            print(f"  {progress}: {start + len(part)}/{len(cases)} "
                  f"({time.time() - t0:.0f} s)", flush=True)
    return out


def _assemble_lptcap() -> bytes:
    """LPTCAP.COM (ORG 100h). Listing:

        start:    jmp  install
        old21     dd   0                 ; previous INT 21h vector
        prnh      dw   0FFFFh            ; handle of the opened LPT device
        h21:      cmp  ah, 40h           ; DOS write?
                  jne  chk_open
                  cmp  bx, cs:[prnh]     ;   ... to the opened LPT handle
                  je   redirect
                  cmp  bx, 4             ;   ... or to STDPRN
                  jne  chain
        redirect: push bx
                  mov  bx, 1             ; write to STDOUT instead
                  pushf
                  call far cs:[old21]
                  pop  bx
                  sti
                  retf 2
        chk_open: cmp  ah, 3Dh           ; DOS open?
                  jne  chain
                  push si
                  mov  si, dx
                  cmp  word ptr [si], "LP"
                  jne  not_lpt
                  cmp  byte ptr [si+2], "T"
                  jne  not_lpt
                  pop  si
                  pushf
                  call far cs:[old21]
                  jc   open_done
                  mov  cs:[prnh], ax     ; remember the LPT handle
        open_done: sti
                  retf 2
        not_lpt:  pop  si
        chain:    jmp  far cs:[old21]
        install:  mov  ax, 3521h         ; old INT 21h vector -> ES:BX
                  int  21h
                  mov  [old21], bx
                  mov  [old21+2], es
                  xor  ax, ax
                  mov  es, ax
                  mov  word ptr es:[0408h], 0378h   ; BIOS data area: LPT1 port
                  mov  dx, offset h21
                  mov  ax, 2521h         ; set INT 21h vector
                  int  21h
                  mov  dx, offset install
                  int  27h               ; terminate, stay resident
    """
    org = 0x100

    def word(x: int) -> bytes:
        return bytes([x & 0xFF, (x >> 8) & 0xFF])

    def rel8(opcode: int, target: str):
        return lambda labels, addr: bytes([opcode, (labels[target] - (addr + 2)) & 0xFF])

    def absolute(prefix: bytes, target: str, offset: int = 0):
        return lambda labels, addr: prefix + word(labels[target] + offset)

    program = [
        ("start", lambda labels, addr: b"\xE9" + word(labels["install"] - (addr + 3))),
        ("old21", b"\x00\x00\x00\x00"),
        ("prnh", b"\xFF\xFF"),
        ("h21", b"\x80\xFC\x40"),
        (None, rel8(0x75, "chk_open")),
        (None, absolute(b"\x2E\x3B\x1E", "prnh")),
        (None, rel8(0x74, "redirect")),
        (None, b"\x83\xFB\x04"),
        (None, rel8(0x75, "chain")),
        ("redirect", b"\x53"),
        (None, b"\xBB\x01\x00"),
        (None, b"\x9C"),
        (None, absolute(b"\x2E\xFF\x1E", "old21")),
        (None, b"\x5B"),
        (None, b"\xFB"),
        (None, b"\xCA\x02\x00"),
        ("chk_open", b"\x80\xFC\x3D"),
        (None, rel8(0x75, "chain")),
        (None, b"\x56"),
        (None, b"\x8B\xF2"),
        (None, b"\x81\x3C\x4C\x50"),
        (None, rel8(0x75, "not_lpt")),
        (None, b"\x80\x7C\x02\x54"),
        (None, rel8(0x75, "not_lpt")),
        (None, b"\x5E"),
        (None, b"\x9C"),
        (None, absolute(b"\x2E\xFF\x1E", "old21")),
        (None, rel8(0x72, "open_done")),
        (None, absolute(b"\x2E\xA3", "prnh")),
        ("open_done", b"\xFB"),
        (None, b"\xCA\x02\x00"),
        ("not_lpt", b"\x5E"),
        ("chain", absolute(b"\x2E\xFF\x2E", "old21")),
        ("install", b"\xB8\x21\x35"),
        (None, b"\xCD\x21"),
        (None, absolute(b"\x89\x1E", "old21")),
        (None, absolute(b"\x8C\x06", "old21", 2)),
        (None, b"\x33\xC0"),
        (None, b"\x8E\xC0"),
        (None, b"\x26\xC7\x06\x08\x04\x78\x03"),
        (None, absolute(b"\xBA", "h21")),
        (None, b"\xB8\x21\x25"),
        (None, b"\xCD\x21"),
        (None, absolute(b"\xBA", "install")),
        (None, b"\xCD\x27"),
    ]
    dummy = {name: org for name, _ in program if name}
    labels: dict[str, int] = {}
    addr = org
    for name, item in program:
        if name:
            labels[name] = addr
        addr += len(item(dummy, addr)) if callable(item) else len(item)
    image = bytearray()
    addr = org
    for _, item in program:
        chunk = item(labels, addr) if callable(item) else item
        image += chunk
        addr += len(chunk)
    return bytes(image)


LPTCAP_COM = _assemble_lptcap()

_LPRNT_CONF = """[sdl]
fullscreen = false
output = texture

[dosbox]
startup_verbosity = quiet

[cpu]
core = auto
cycles = max

[mixer]
nosound = true

[autoexec]
mount C "{work}"
C:
call RUN.BAT
exit
"""


def run_printing_batch(
    exe: Path, inputs: list[bytes], *, timeout_s: int = 900,
) -> list[str | None]:
    """`dosbox_batch.run_batch` for a program that LPRINTs: LPTCAP.COM is
    loaded first, so printer text is part of each run's captured output."""
    dosbox = db.find_dosbox_exe()
    if dosbox is None:
        raise RuntimeError(
            "DOSBox-Staging not found. Install it or set ALPHEIDAE_DOSBOX_EXE "
            "to the absolute path of dosbox.exe.")
    if not exe.exists():
        raise FileNotFoundError(exe)
    with tempfile.TemporaryDirectory(prefix="okun_lprint_") as tmp:
        work = Path(tmp)
        shutil.copy(exe, work / "PROG.EXE")
        shutil.copy(db.BRUN45_EXE, work / "BRUN45.EXE")
        (work / "LPTCAP.COM").write_bytes(LPTCAP_COM)
        bat = ["LPTCAP.COM"]
        for i, data in enumerate(inputs):
            (work / f"I{i:05d}.TXT").write_bytes(data)
            bat.append(f"PROG.EXE < I{i:05d}.TXT > O{i:05d}.TXT")
        (work / "RUN.BAT").write_text(
            "@echo off\r\n" + "\r\n".join(bat) + "\r\n", newline="")
        (work / "dosbox.conf").write_text(_LPRNT_CONF.format(work=work))
        startupinfo = None
        if sys.platform == "win32":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 7  # SW_SHOWMINNOACTIVE
        with contextlib.suppress(subprocess.TimeoutExpired):
            subprocess.run(
                [str(dosbox), "-conf", str(work / "dosbox.conf"), "-exit"],
                capture_output=True, timeout=timeout_s, check=False,
                startupinfo=startupinfo,
            )
        out: list[str | None] = []
        for i in range(len(inputs)):
            p = work / f"O{i:05d}.TXT"
            out.append(
                p.read_text(encoding="ascii", errors="replace") if p.exists() else None)
        return out


def lprnt_question_flow(case: dict) -> tuple[bool, bool]:
    """What M79lprnt asks after the same thickness has been typed as minimum
    and as maximum (M79lprnt.bas:35-41): (skips the step, plate-quality and
    elongation questions, asks for a step).

    It skips them when the minimum was raised to .001 caliber above the
    maximum (:37, 39: ``THEN 100``); it asks for a step only when minimum
    and maximum were clamped differently at 6 calibers (:36, 40, 41).
    """
    d = _sng(case["d"])
    if not d > 0:
        return False, False
    mint = _sng(case["ta"])
    mind = _sng(mint / d)
    if mind >= 6.0:
        mint = _sng(_sng(5.99999) * d)
    if mind < _sng(0.001):
        mint = _sng(_sng(0.001) * d)
    maxt = _sng(case["ta"])
    maxd = _sng(maxt / d)
    if maxt < mint or maxd > _sng(6.0001):
        return True, False
    if maxd >= 6.0:
        maxt = _sng(_sng(5.999999) * d)
    return False, not (maxt - mint) < _sng(0.0001)


def lprnt_script(case: dict) -> bytes:
    """D, W, minimum T, maximum T (the same), [step 0], [QA, PE], OB, then N
    to "Another run?" (M79lprnt.bas:27-51, 123-125)."""
    t = db.number(case["ta"])
    parts = [db.line(db.number(case["d"])), db.line(db.number(case["wt"])),
             db.line(t), db.line(t)]
    skips, asks_step = lprnt_question_flow(case)
    if not skips:
        if asks_step:
            parts.append(db.line("0"))
        parts += [db.line(db.number(case["qa"])), db.line(db.number(case["pe"]))]
    parts += [db.line(db.number(case["ob"])), db.key("N")]
    return db.script(*parts)


def run_m79lprnt(cases: list[dict], *, chunk: int = 300, progress: str = "") -> list[dict]:
    out: list[dict] = []
    t0 = time.time()
    for start in range(0, len(cases), chunk):
        part = cases[start:start + chunk]
        texts = run_printing_batch(db.M79LPRNT_EXE, [lprnt_script(c) for c in part])
        out.extend(parse_m79lprnt(t) for t in texts)
        if progress:
            print(f"  {progress}: {start + len(part)}/{len(cases)} "
                  f"({time.time() - t0:.0f} s)", flush=True)
    return out


# ---------------------------------------------------------------------------
# Case generators
# ---------------------------------------------------------------------------

_DIAMETERS = (1.5, 3.0, 4.7, 6.0, 8.0, 11.14, 12.0, 14.0, 15.0, 16.0, 18.1)
# caliber_in of every gun shipped in data/guns/
_GUN_CALIBERS = (
    4.724, 5.0, 5.04, 5.12, 5.25, 5.3, 5.46, 5.5, 5.87, 6.0, 6.1, 7.087, 7.992,
    8.0, 11.14, 12.0, 12.6, 12.99, 13.4, 13.5, 14.0, 14.96, 15.0, 16.0, 16.14, 18.07,
)
# (plate quality, percent elongation) of the shipped homogeneous armors
_ARMORS = ((1.0, 25.0), (0.96, 18.0), (0.98, 17.1), (0.95, 22.0))
_ROW_BOUNDS = ("0.01156", "0.05", "0.075", "0.1", "0.2549", "0.47931", "1", "2", "3", "4")


def _run(case: dict):
    try:
        return m79apclc_run(
            diameter_in=case["d"], weight_lb=case["wt"], plate_thickness_in=case["ta"],
            plate_quality_factor=case["qa"], obliquity_deg=case["ob"],
            striking_velocity_fps=case["vs"], pct_elongation=case["pe"],
        )
    except (M79InputRejected, ArithmeticError, ValueError):
        return None


def _vs_near_limits(rng: random.Random, case: dict) -> float:
    run = _run(case)
    if run is not None:
        limits = [v for v in (run.nbl_fps, run.post.nbl_nf_fps, run.post.vmin_fps)
                  if 1 < v < 3400]
        if limits and rng.random() < 0.9:
            factor = rng.choice([0.8, 0.97, 1.0, 1.003, 1.03, 1.1, 1.3, 1.8])
            return float(max(1, min(3500, int(rng.choice(limits) * factor))))
    return float(rng.randint(300, 3500))


def gen_default(rng: random.Random, n: int) -> list[dict]:
    out: list[dict] = []
    while len(out) < n:
        d = rng.choice(_DIAMETERS)
        wt = round(d ** 3 * rng.uniform(0.40, 0.70), 2)
        td = math.exp(rng.uniform(math.log(0.0015), math.log(5.9)))
        ob = rng.choice([0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 46, 50, 55, 60, 62,
                         65, 66, 67.5, 68, 70, 72, 75, 78, 80])
        if rng.random() < 0.3:
            ob = round(rng.uniform(0, 80), 2)
        ta = round(td * d, 5)
        if not 0.001 <= ta / d <= 6.0:
            continue
        case = dict(
            d=d, wt=wt, ta=ta,
            qa=rng.choice([1.0, 1.0, round(rng.uniform(0.6, 1.25), 3)]),
            ob=float(ob), vs=1500.0,
            pe=rng.choice([25.0, 25.0, round(rng.uniform(10, 35), 1)]),
        )
        case["vs"] = _vs_near_limits(rng, case)
        out.append(case)
    return out


def gen_edges(rng: random.Random, n: int) -> list[dict]:
    out: list[dict] = []
    while len(out) < n:
        d = rng.choice(_DIAMETERS)
        wt = round(d ** 3 * rng.uniform(0.40, 0.70), 2)
        td = rng.choice([0.001, 0.01156, 0.0116, 0.05, 0.075, 0.1, 0.25, 0.5, 1.0, 1.5,
                         2.0, 3.0, 4.0, 6.0, 0.0999, 0.1001, 0.2499, 0.2501])
        ob = rng.choice([0, 30, 44.9, 45, 45.1, 50, 55, 60, 64.9, 65, 65.1, 67.4, 67.5,
                         67.6, 70, 75, 79.9, 80])
        ta = round(td * d, 5)
        if not 0.001 <= ta / d <= 6.0:
            continue
        case = dict(
            d=d, wt=wt, ta=ta,
            qa=rng.choice([1.0, 1.0, round(rng.uniform(0.6, 1.25), 3)]),
            ob=float(ob), vs=1500.0,
            pe=rng.choice([25.0, 25.0, round(rng.uniform(10, 35), 1)]),
        )
        case["vs"] = _vs_near_limits(rng, case)
        out.append(case)
    return out


def gen_highenergy(rng: random.Random, n: int) -> list[dict]:
    """A plate quality chosen so the energy density (or its COS^2 product)
    lies in [2^23, 10^7): PRINT then shows every bit of the SINGLE."""
    out: list[dict] = []
    while len(out) < n:
        d = rng.choice((*_DIAMETERS, 5.25, 13.4, 14.96))
        wt = round(d ** 3 * rng.uniform(0.35, 0.75), 2)
        td = math.exp(rng.uniform(math.log(0.002), math.log(5.9)))
        ob = rng.choice([0, 10, 20, 30, 40, 44.99, 45, 50, 60, 66, 70, 75, 79, 80,
                         round(rng.uniform(0, 80), 2), round(rng.uniform(0, 80), 3)])
        case = dict(
            d=d, wt=wt, ta=round(td * d, 4), qa=1.0, ob=float(ob), vs=3500.0,
            pe=rng.choice([25.0, 10.0, 17.1, 18.0, 22.0, round(rng.uniform(10, 30), 1)]),
        )
        run = _run(case)
        if run is None:
            continue
        energy = run.post.energy_density_ft_lbs_in3
        target = rng.uniform(8.6e6, 9.9e6)
        if rng.random() >= 0.7:
            target /= max(run.post.energy_normal_ft_lbs_in3 / energy, 1e-9)
        qa = round((target / energy) ** (1 / (2 * run.texp)), 4)
        if not 0.01 < qa < 1e6:
            continue
        case["qa"] = qa
        run = _run(case)
        if run is None:
            continue
        if not (2 ** 23 <= run.post.energy_density_ft_lbs_in3 < 9.99e6
                or 2 ** 23 <= run.post.energy_normal_ft_lbs_in3 < 9.99e6):
            continue
        case["vs"] = float(max(1, min(3500, int(run.nbl_fps * rng.choice([0.9, 1.0, 1.05, 1.3])))))
        out.append(case)
    return out


def _bisect(case: dict, key: str, getter, lo: float, hi: float, target: float):
    """Narrow [lo, hi] for case[key] until getter(run) crosses `target`
    between two neighbouring doubles' worth of SINGLE values."""
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        run = _run({**case, key: mid})
        if run is None:
            return None
        value = getter(run)
        if value is None or value != value:
            return None
        if value < target:
            lo = mid
        else:
            hi = mid
    return lo, hi


def gen_boundaries(rng: random.Random, n: int) -> list[dict]:
    """Cases one SINGLE step either side of a print-rounding boundary."""
    kinds = ("vr", "ex", "bf_vr", "bf_ex", "vmin", "nblnf", "nbl")
    out: list[dict] = []
    guard = 0
    while len(out) < n and guard < 200 * n:
        guard += 1
        kind = kinds[len(out) // 2 % len(kinds)]
        d = rng.choice([3.0, 4.7, 6.0, 8.0, 11.14, 12.0, 14.0, 14.96, 16.0, 18.1])
        wt = round(d ** 3 * rng.uniform(0.40, 0.70), 2)
        if kind in ("nblnf", "bf_ex", "bf_vr"):
            td = rng.uniform(0.02, 0.249)
            ob = rng.choice([66, 68, 70, 72.5, 75, 78, 79.9, 80, round(rng.uniform(65.2, 80), 2)])
        elif kind == "vmin":
            td = math.exp(rng.uniform(math.log(0.01), math.log(3.0)))
            ob = rng.choice([46, 50, 55, 60, 65, 70, 75, 80, round(rng.uniform(45.1, 80), 2)])
        else:
            td = math.exp(rng.uniform(math.log(0.01), math.log(3.0)))
            ob = rng.choice([0.004, 5, 10, 20, 30, 40, 45, 50, 60, 70,
                             round(rng.uniform(0, 80), 2)])
        case = dict(d=d, wt=wt, ta=round(td * d, 4), qa=rng.choice([1.0, 0.96, 0.9, 1.1]),
                    ob=float(ob), vs=1500.0, pe=rng.choice([25.0, 18.0, 22.0]))
        run = _run(case)
        if run is None or not 30 <= run.nbl_fps <= 3300:
            continue
        post = run.post
        if kind in ("vr", "ex", "bf_vr", "bf_ex"):
            if kind.startswith("bf"):
                if post.nbl_nf_printed_fps is None:
                    continue
                if post.nbl_nf_printed_fps - post.nbl_printed_fps < 3:
                    continue
                lo, hi = post.nbl_printed_fps + 0.6, post.nbl_nf_printed_fps - 0.6
            else:
                lo = max(post.nbl_printed_fps, round(post.nbl_nf_fps)) + 0.6
                hi = min(3500.0, 1.6 * run.nbl_fps)
            if hi - lo < 2:
                continue
            run_lo, run_hi = _run({**case, "vs": lo}), _run({**case, "vs": hi})
            if run_lo is None or run_hi is None:
                continue
            if not (run_lo.post.penetrated and run_hi.post.penetrated):
                continue
            if kind.endswith("vr"):
                a, b = run_lo.post.vr_fps, run_hi.post.vr_fps
                if b - a < 2:
                    continue
                target = math.floor(rng.uniform(a + 1, b - 1)) + 0.5
                found = _bisect(case, "vs", lambda r: r.post.vr_fps, lo, hi, target)
            else:
                a, b = run_lo.post.ex_deg, run_hi.post.ex_deg
                if b - a < 0.3:
                    continue
                target = (math.floor(10 * rng.uniform(a + 0.1, b - 0.1)) + 0.5) / 10
                found = _bisect(case, "vs", lambda r: r.post.ex_deg, lo, hi, target)
            if found is None:
                continue
            out.extend({**case, "vs": _sng(v)} for v in found)
        else:
            if kind == "vmin":
                if post.bfpen >= 0:
                    continue
                getter = lambda r: r.post.vmin_fps  # noqa: E731
            elif kind == "nblnf":
                if post.nbl_nf_printed_fps is None:
                    continue
                getter = lambda r: r.post.nbl_nf_fps  # noqa: E731
            else:
                getter = lambda r: r.nbl_fps  # noqa: E731
            v0 = getter(run)
            run1 = _run({**case, "qa": case["qa"] * 1.02})
            if run1 is None:
                continue
            v1 = getter(run1)
            target = math.floor(v0) + 0.5
            if not v0 < target < v1:
                target += 1.0
                if not v0 < target < v1:
                    continue
            found = _bisect(case, "qa", getter, case["qa"], case["qa"] * 1.02, target)
            if found is None:
                continue
            for qa in found:
                edge = {**case, "qa": _sng(qa)}
                edge_run = _run(edge)
                if edge_run is None:
                    continue
                factor = rng.choice([0.9, 1.0, 1.1, 1.4])
                edge["vs"] = float(max(1, min(3500, int(edge_run.nbl_fps * factor))))
                out.append(edge)
    return out[:n]


def gen_gates(rng: random.Random, n: int) -> list[dict]:
    """The input tests of M79apclc.bas:25-61. One doubtful answer per case."""
    base = dict(d=8.0, wt=300.0, ta=4.0, qa=1.0, ob=20.0, vs=1500.0, pe=25.0)
    out: list[dict] = []
    diameters = sorted(set(_GUN_CALIBERS) | set(_DIAMETERS) | {
        1.0, 2.0, 2.5, 3.5, 4.0, 4.5, 5.9, 7.0, 7.5, 9.0, 9.2, 10.0, 11.0, 13.0, 17.0, 18.0, 20.0})
    for d in diameters:
        wt = round(0.55 * d ** 3, 1)
        for factor in (1.0, 1.0000001, 1.000001, 0.9999999, 0.999999, 1.00001, 0.999):
            out.append({**base, "d": d, "wt": wt, "ta": float(f"{0.001 * d * factor:.9g}")})
        for td in (6.0, 6.000005, 6.00001, 6.0000101, 6.00002, 5.999999, 5.99999):
            out.append({**base, "d": d, "wt": wt, "ta": float(f"{td * d:.9g}"), "vs": 3500.0})
    for ob in (0.0, 0.004, 0.005, 0.0050001, 0.006, 44.99999, 45.0, 45.00001, 64.99999,
               65.0, 65.00001, 67.49999, 67.5, 67.50001, 79.9999, 79.99999, 79.999999,
               80.0, 80.000001, 80.00001, 80.001, 81.0, -0.001, -1.0):
        for ta, vs in ((4.0, 2400.0), (1.2, 1300.0), (0.6, 900.0)):
            out.append({**base, "ob": ob, "ta": ta, "vs": vs})
    for vs in (3500.0, 3500.0001, 3500.001, 3501.0, 0.0, -5.0, 0.4, 0.5, 0.6, 1.0, 1.4, 1.5):
        for ob in (20.0, 60.0):
            out.append({**base, "vs": vs, "ob": ob})
    for pe in (10.0, 9.999999, 9.9999999, 9.9, 0.0, 24.999999, 25.0, 25.000001, 100.0):
        for d in (8.0, 16.0):
            out.append({**base, "pe": pe, "d": d, "wt": round(0.55 * d ** 3, 1), "ta": 0.5 * d})
    for qa in (0.0, -1.0, 1e-6, 1e-3, 0.5, 2.0, 50.0):
        out.append({**base, "qa": qa})
    for d in (0.0, -3.0, 0.01, 100.0):
        out.append({**base, "d": d, "ta": max(d, 1.0) * 0.5})
    for wt in (0.0, -15.0, 0.001, 1e6):
        out.append({**base, "wt": wt})
    rng.shuffle(out)
    return out if n <= 0 else out[:n]


def gen_rows(rng: random.Random, n: int) -> list[dict]:
    """T/D on a thickness-row bound, exactly as a decimal and a hair to
    either side, with plate qualities other than 1."""
    from fractions import Fraction
    out: list[dict] = []
    diameters = sorted(set(_GUN_CALIBERS) | set(_DIAMETERS) | {4.5, 9.2, 13.4, 18.0})
    for d in diameters:
        for bound in _ROW_BOUNDS:
            exact = Fraction(bound) * Fraction(str(d))
            ta = float(exact)
            for scale in (1.0, 1.0 + 2e-7, 1.0 - 2e-7):
                t = float(f"{ta * scale:.9g}")
                if not 0.0011 < t / d < 5.9:
                    continue
                qa, pe = rng.choice((*_ARMORS[1:], (0.85, 25.0), (1.1, 25.0)))
                case = dict(d=d, wt=round(0.55 * d ** 3, 1), ta=t, qa=qa,
                            ob=rng.choice([0.0, 20.0, 30.0, 60.0]), vs=1500.0, pe=pe)
                case["vs"] = _vs_near_limits(rng, case)
                out.append(case)
    rng.shuffle(out)
    return out if n <= 0 else out[:n]


def gen_basefirst(rng: random.Random, n: int) -> list[dict]:
    out: list[dict] = []
    while len(out) < n:
        d = rng.choice(_DIAMETERS + _GUN_CALIBERS)
        case = dict(
            d=d, wt=round(d ** 3 * rng.uniform(0.40, 0.70), 2),
            ta=round(rng.uniform(0.002, 0.2499) * d, 4),
            qa=rng.choice([1.0, 1.0, 0.96, 0.9, 1.15]),
            ob=float(rng.choice([65.01, 66, 67.5, 67.51, 68, 70, 72.5, 75, 77.5, 79.9, 80,
                                 round(rng.uniform(65, 80), 2)])),
            vs=1500.0, pe=rng.choice([25.0, 18.0, 22.0]),
        )
        run = _run(case)
        if run is None:
            continue
        nbl, nf = run.post.nbl_printed_fps, round(run.post.nbl_nf_fps)
        vs = rng.choice([nbl - 1, nbl, nbl + 1, (nbl + nf) // 2, nf - 1, nf, nf + 1,
                         int(1.3 * nf), nbl + 0.4, nbl - 0.5, nf - 0.5])
        if not 0 < vs <= 3500:
            continue
        case["vs"] = float(vs)
        out.append(case)
    return out


def gen_realistic(rng: random.Random, n: int) -> list[dict]:
    """What the application can ask for: shipped calibers, thicknesses on the
    0.01-inch grid of its thickness box, shipped armor quality/elongation."""
    out: list[dict] = []
    while len(out) < n:
        d = rng.choice(_GUN_CALIBERS)
        ta = round(rng.uniform(0.1, min(50.0, 1.6 * d)), 2)
        qa, pe = rng.choice(_ARMORS)
        ob = round(rng.choice([rng.uniform(0, 45), rng.uniform(0, 80), rng.uniform(40, 80)]), 2)
        case = dict(d=d, wt=round(d ** 3 * rng.uniform(0.45, 0.68), 1), ta=ta, qa=qa,
                    ob=ob, vs=1500.0, pe=pe)
        run = _run(case)
        if run is None:
            continue
        if rng.random() < 0.5:
            case["vs"] = round(rng.uniform(600, 3000), rng.choice([0, 1, 2]))
        else:
            case["vs"] = _vs_near_limits(rng, case)
        out.append(case)
    return out


def gen_printties(rng: random.Random, n: int) -> list[dict]:
    """T/D that is, as a SINGLE, a number of exactly eight significant decimal
    digits ending in 5: "PLATE THICKNESS IN CALIBERS" (M79apclc.bas:38) is
    printed to seven digits, so PRINT has to round an exact half (it rounds
    up). Thicknesses on the 0.01-inch grid against diameters that make the
    quotient a short binary fraction (5.12 in is a shipped caliber)."""
    from decimal import Decimal

    pairs: list[tuple[float, float]] = []
    for d in (5.12, 2.56, 1.28, 6.4, 3.2, 12.8, 10.24, 16.0, 8.0, 4.0):
        for hundredths in range(1, 5000):
            ta = hundredths / 100.0
            if not 0.002 < ta / d < 5.9:
                continue
            digits = Decimal(_sng(_sng(ta) / _sng(d))).normalize().as_tuple().digits
            if len(digits) == 8 and digits[-1] == 5:
                pairs.append((d, ta))
    rng.shuffle(pairs)
    out: list[dict] = []
    for d, ta in pairs if n <= 0 else pairs[:n]:
        qa, pe = rng.choice(_ARMORS)
        case = dict(d=d, wt=round(0.55 * d ** 3, 1), ta=ta, qa=qa,
                    ob=float(rng.choice([0, 20, 30, 45, 60, 70])), vs=1500.0, pe=pe)
        case["vs"] = _vs_near_limits(rng, case)
        out.append(case)
    return out


def gen_lprnt_table(rng: random.Random, n: int) -> list[dict]:
    """Single-row M79lprnt runs: ordinary cases, base-first rows, energies
    large enough to print every bit, thicknesses on the row bounds."""
    out: list[dict] = []
    while len(out) < n:
        kind = rng.choice(["plain", "plain", "basefirst", "highenergy", "bound", "realistic"])
        d = rng.choice(_DIAMETERS + _GUN_CALIBERS)
        wt = round(d ** 3 * rng.uniform(0.40, 0.70), 2)
        qa = rng.choice([1.0, 1.0, 0.96, 0.95, 0.98, round(rng.uniform(0.6, 1.25), 3)])
        pe = rng.choice([25.0, 25.0, 18.0, 17.1, 22.0, 10.0, round(rng.uniform(10, 35), 1)])
        ob = float(rng.choice([0, 10, 20, 30, 40, 44.99, 45, 50, 60, 65, 66, 67.5, 68, 70,
                               75, 79.9, 80, round(rng.uniform(0, 80), 2)]))
        td = math.exp(rng.uniform(math.log(0.0015), math.log(5.9)))
        if kind == "basefirst":
            td = rng.uniform(0.002, 0.2499)
            ob = float(rng.choice([65.01, 66, 67.51, 68, 70, 72.5, 75, 79.9, 80]))
        elif kind == "bound":
            td = float(rng.choice((*_ROW_BOUNDS, "0.25", "0.899", "0.9", "0.15", "0.2")))
            td *= rng.choice([1.0, 1.0, 1.0 + 2e-7, 1.0 - 2e-7])
        ta = float(f"{td * d:.7g}")
        if kind == "realistic":
            ta = round(rng.uniform(0.1, min(50.0, 1.6 * d)), 2)
        if not 0.00101 < ta / d < 5.99:
            continue
        case = dict(d=d, wt=wt, ta=ta, qa=qa, pe=pe, ob=ob)
        if kind == "highenergy":
            # A plate quality that puts the ENERGY column (or ECOSOB^2) in
            # [2^23, 10^7), where PRINT USING shows every bit of the SINGLE.
            try:
                row = m79lprnt_row(
                    diameter_in=d, weight_lb=wt, plate_thickness_in=ta,
                    plate_quality_factor=1.0, pct_elongation=pe, obliquity_deg=ob)
                texp = m79apclc_run(
                    diameter_in=d, weight_lb=wt, plate_thickness_in=ta,
                    plate_quality_factor=1.0, obliquity_deg=ob,
                    striking_velocity_fps=1500.0, pct_elongation=pe).texp
            except (M79InputRejected, ArithmeticError, ValueError):
                continue
            target = rng.uniform(8.6e6, 9.9e6)
            if rng.random() < 0.3:
                target /= max(row.energy_normal_ft_lbs_in3 / row.energy_density_ft_lbs_in3, 1e-9)
            case["qa"] = round((target / row.energy_density_ft_lbs_in3) ** (1 / (2 * texp)), 4)
            if not 0.01 < case["qa"] < 1e6:
                continue
        out.append(case)
    return out


APCLC_PROFILES = {
    "default": gen_default,
    "edges": gen_edges,
    "highenergy": gen_highenergy,
    "boundaries": gen_boundaries,
    "gates": gen_gates,
    "rows": gen_rows,
    "basefirst": gen_basefirst,
    "realistic": gen_realistic,
    "printties": gen_printties,
}
def gen_lprnt_gates(rng: random.Random, n: int) -> list[dict]:
    """The input tests of M79lprnt.bas:28-51. One doubtful answer per case.

    Thicknesses just under .001 caliber are given with QA = 1 and PE = 25
    only: the program raises them to .001 caliber and then never asks for
    quality or elongation (M79lprnt.bas:37, 39), so no other row exists.
    """
    base = dict(d=8.0, wt=300.0, ta=4.0, qa=1.0, pe=25.0, ob=20.0)
    out: list[dict] = []
    diameters = sorted(set(_GUN_CALIBERS) | set(_DIAMETERS) | {
        1.0, 2.0, 2.5, 4.5, 9.2, 10.0, 13.0, 18.0})
    for d in diameters:
        wt = round(0.55 * d ** 3, 1)
        for factor in (1.0, 1.0000001, 1.000001, 0.9999999, 0.99995, 0.9999, 0.99989, 0.999):
            out.append({**base, "d": d, "wt": wt, "ta": float(f"{0.001 * d * factor:.9g}")})
        for td in (6.0, 6.000005, 6.00001, 6.0000101, 6.00002, 5.999999, 5.99999):
            qa, pe = rng.choice(_ARMORS)
            out.append({**base, "d": d, "wt": wt, "ta": float(f"{td * d:.9g}"),
                        "qa": qa, "pe": pe})
    for ob in (0.0, 44.99999, 45.0, 64.99999, 65.00001, 67.5, 67.50001, 79.9999, 79.99999,
               80.0, 80.000001, 80.00001, 80.001, 81.0, -0.001):
        for ta in (4.0, 1.2, 0.6):
            out.append({**base, "ob": ob, "ta": ta})
    for pe in (10.0, 9.999999, 9.9999999, 9.9, 0.0, 24.999999, 25.0, 25.000001, 100.0):
        for d in (8.0, 16.0):
            out.append({**base, "pe": pe, "d": d, "wt": round(0.55 * d ** 3, 1), "ta": 0.5 * d})
    for qa in (0.0, -1.0, 1e-6, 0.5, 2.0):
        out.append({**base, "qa": qa})
    for d in (0.0, -3.0):
        out.append({**base, "d": d})
    for wt in (0.0, -15.0):
        out.append({**base, "wt": wt})
    rng.shuffle(out)
    return out if n <= 0 else out[:n]


LPRNT_PROFILES = {"table": gen_lprnt_table, "gates": gen_lprnt_gates}

# (profile, seed, number of cases) of the stored corpora; 0 = all the profile makes.
APCLC_CORPUS_PLAN = (
    ("default", 1, 1500), ("edges", 2, 1200), ("highenergy", 101, 600),
    ("boundaries", 202, 1800), ("gates", 303, 0), ("rows", 404, 0),
    ("basefirst", 505, 800), ("realistic", 606, 1500), ("printties", 909, 300),
)
LPRNT_CORPUS_PLAN = (("table", 707, 2400), ("gates", 808, 0))


# ---------------------------------------------------------------------------
# Corpus files
# ---------------------------------------------------------------------------


def _encode(value: object) -> object:
    if isinstance(value, float) and not math.isfinite(value):
        return "nan" if math.isnan(value) else ("inf" if value > 0 else "-inf")
    return value


def _decode(value: object) -> object:
    if value in ("nan", "inf", "-inf"):
        return float(value)
    return value


def write_corpus(path: Path, program: str, inputs: tuple[str, ...], fields: tuple[str, ...],
                 rows: list[tuple[str, dict, dict]]) -> None:
    """rows: (profile, case, EXE record). One JSON object per line, gzipped:
    a header, then ``{"p": profile, "i": [answers], "o": [printed] | null,
    "r": reprompted variable}``."""
    header = {
        "format": 1,
        "program": program,
        "inputs": list(inputs),
        "fields": list(fields),
        "note": (
            "Real outputs of Okun's original EXE under DOSBox-Staging, parsed by "
            "tests/dosbox/m79_differential.py. 'p' is the profile that chose the "
            "inputs (a profile of that tool, or the label of an imported case "
            "list); 'i' the answers typed, in 'inputs' order; 'o' the numbers the "
            "program printed, in 'fields' order (null = it printed no number "
            "there; \"nan\"/\"inf\" = its -1.#IND/1.#INF); 'r' names the question "
            "it asked again instead of computing."
        ),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(path, "wb", mtime=0) as raw:
        raw.write((json.dumps(header) + "\n").encode("ascii"))
        for profile, case, exe in rows:
            row: dict[str, object] = {"p": profile, "i": [case[k] for k in inputs]}
            if exe["status"] == "ok":
                row["o"] = [_encode(exe["printed"].get(k)) for k in fields]
            elif exe["status"] == "reprompt":
                row["o"] = None
                row["r"] = exe["prompt"]
            else:
                raise ValueError(f"EXE run without a usable result: {case} -> {exe}")
            raw.write((json.dumps(row, separators=(",", ":")) + "\n").encode("ascii"))


def read_corpus(path: Path) -> tuple[dict, list[tuple[str, dict, dict]]]:
    """-> (header, [(profile, case, EXE record)])."""
    with gzip.open(path, "rt", encoding="ascii") as fh:
        header = json.loads(fh.readline())
        rows = []
        for line in fh:
            row = json.loads(line)
            case = dict(zip(header["inputs"], row["i"], strict=True))
            if row.get("o") is None:
                exe = {"status": "reprompt", "prompt": row["r"]}
            else:
                exe = {"status": "ok",
                       "printed": dict(zip(header["fields"], map(_decode, row["o"]),
                                           strict=True))}
            rows.append((row["p"], case, exe))
    return header, rows


# ---------------------------------------------------------------------------
# Comparison report
# ---------------------------------------------------------------------------


def report(rows: list[tuple[str, dict, dict]], port_fn, fields: tuple[str, ...],
           *, show: int = 5) -> int:
    """Print per-profile agreement; return the number of cases that differ."""
    by_profile: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    examples: dict[str, list] = collections.defaultdict(list)
    for profile, case, exe in rows:
        stats = by_profile[profile]
        stats["cases"] += 1
        if exe["status"] == "error":
            stats["EXE gave no usable output"] += 1
            if len(examples[profile]) < show:
                examples[profile].append((case, exe.get("detail", "")[-120:]))
            continue
        port = port_fn(case)
        stats["EXE computed" if exe["status"] == "ok" else "EXE asked again"] += 1
        diff = differences(exe, port, fields)
        if diff:
            stats["DIFFERENT"] += 1
            for name in diff:
                stats[f"  differs: {name}"] += 1
            if len(examples[profile]) < show:
                detail = [(k, exe["printed"].get(k), port["printed"].get(k))
                          for k in diff if exe["status"] == "ok" and port["status"] == "ok"]
                examples[profile].append((case, detail or diff))
        else:
            stats["identical"] += 1
    total_diff = 0
    for profile, stats in by_profile.items():
        total_diff += stats["DIFFERENT"] + stats["EXE gave no usable output"]
        print(f"[{profile}] " + ", ".join(f"{k}: {v}" for k, v in stats.items()))
        for example in examples[profile]:
            print("     ", example)
    cases = sum(s["cases"] for s in by_profile.values())
    same = sum(s["identical"] for s in by_profile.values())
    print(f"TOTAL: {cases} cases, {same} identical to the EXE in every printed "
          f"number, {total_diff} not")
    return total_diff


def _program(args) -> tuple:
    if args.program == "lprnt":
        return (LPRNT_PROFILES, run_m79lprnt, port_m79lprnt, LPRNT_FIELDS, LPRNT_INPUTS,
                LPRNT_CORPUS_PATH, LPRNT_CORPUS_PLAN, "M79lprnt.exe")
    return (APCLC_PROFILES, run_m79apclc, port_m79apclc, APCLC_FIELDS, APCLC_INPUTS,
            CORPUS_PATH, APCLC_CORPUS_PLAN, "M79apclc.exe")


def _cases_from_file(path: Path, inputs: tuple[str, ...]) -> list[dict]:
    """Cases from a JSON-lines file whose objects carry a "case" dict (or are
    the dict) with the input keys."""
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        case = obj.get("case", obj)
        cases.append({k: float(case[k]) for k in inputs})
    return cases


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["run", "check", "verify", "build"])
    parser.add_argument("--program", choices=["apclc", "lprnt"], default="apclc")
    parser.add_argument("--profile", action="append",
                        help="profile(s) for 'run' (default: all of the program); "
                             "for 'build', re-run only these and keep the other stored rows")
    parser.add_argument("--n", type=int, default=600, help="cases per profile for 'run'")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--cases-from", action="append", default=[], metavar="[LABEL=]FILE",
                        help="'run'/'build': also take cases from this JSON-lines file "
                             "and file them under LABEL (default: the file's name)")
    args = parser.parse_args(argv)
    profiles, run_exe, port_fn, fields, inputs, corpus_path, plan, program = _program(args)

    if args.command == "check":
        _, rows = read_corpus(corpus_path)
        print(f"{program}: port vs stored corpus {corpus_path.name}")
        return 1 if report(rows, port_fn, fields) else 0

    if args.command == "verify":
        _, rows = read_corpus(corpus_path)
        fresh = run_exe([case for _, case, _ in rows], progress=f"{program} corpus")
        changed = sum(
            1 for (_, _, stored), now in zip(rows, fresh, strict=True)
            if differences(stored, now, fields) or stored["status"] != now["status"])
        print(f"{program}: {len(rows)} stored runs repeated, {changed} gave a "
              "different result than the stored one")
        return 1 if changed else 0

    # (label, cases) to run
    batches: list[tuple[str, list[dict]]] = []
    kept: list[tuple[str, dict, dict]] = []   # stored rows a partial build leaves alone
    if args.command == "build":
        wanted = set(args.profile or [name for name, _, _ in plan])
        for name, seed, n in plan:
            if name in wanted:
                batches.append((name, profiles[name](random.Random(seed), n)))
        if corpus_path.exists():
            # Imported case lists already in the corpus are not regenerable
            # from a seed: a full build carries their inputs over and runs
            # them again. ``build --profile NAME`` re-runs only the named
            # profiles and keeps every other stored row as it is.
            carried: dict[str, list[dict]] = collections.defaultdict(list)
            for label, case, exe in read_corpus(corpus_path)[1]:
                if args.profile and label not in wanted:
                    kept.append((label, case, exe))
                elif label not in profiles:
                    carried[label].append(case)
            batches.extend(carried.items())
    else:
        for name in args.profile or list(profiles):
            batches.append((name, profiles[name](random.Random(args.seed), args.n)))
    for spec in args.cases_from:
        label, _, filename = spec.rpartition("=")
        path = Path(filename)
        label = label or path.stem
        batches = [b for b in batches if b[0] != label]
        kept = [row for row in kept if row[0] != label]
        batches.append((label, _cases_from_file(path, inputs)))

    rows: list[tuple[str, dict, dict]] = list(kept)
    for label, cases in batches:
        exes = run_exe(cases, progress=f"{program} {label}")
        rows.extend((label, case, exe) for case, exe in zip(cases, exes, strict=True))

    different = report(rows, port_fn, fields)
    if args.command == "build":
        unusable = [r for r in rows if r[2]["status"] == "error"]
        if unusable:
            print(f"NOT writing the corpus: {len(unusable)} EXE runs gave no usable output")
            return 1
        write_corpus(corpus_path, program, inputs, fields, rows)
        print(f"wrote {corpus_path} ({len(rows)} runs, {corpus_path.stat().st_size} bytes)")
    return 1 if different else 0


if __name__ == "__main__":
    raise SystemExit(main())
