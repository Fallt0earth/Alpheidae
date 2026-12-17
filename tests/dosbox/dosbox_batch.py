"""Run many redirected runs of one of Okun's DOS programs in ONE DOSBox session.

The capture scripts next to this file start DOSBox once per case (seconds
each). For differential testing — thousands of inputs compared against the
port — that is too slow, so this module writes one stdin script per case,
lets a single DOSBox-Staging session run them all from a batch file with
stdin/stdout redirected, and returns each run's screen text. Throughput is
roughly 20 cases per second.

How the original programs read input (matters when building a script):

- ``INPUT`` prompts read a line: answer text + CR LF.
- Y/N prompts read one keystroke with ``INKEY$``: a bare ``Y`` or ``N`` with
  NO line ending. A stray CR LF is consumed by the next ``INPUT`` as an empty
  answer ("repeat previous value"), silently shifting every later answer.
- End every script with a long tail of ``N`` so a script that has drifted out
  of step still terminates ("Another run? N") instead of hanging DOSBox.

DOSBox-Staging needs a real window (its dummy video driver has no OpenGL), so
on Windows the window is started minimised and without taking focus.

Not a pytest module: it needs DOSBox-Staging installed and the original
EXEs, neither of which is available on CI. It is imported by the
``*_differential.py`` tools in this directory.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from alpheidae.data.packaging import find_dosbox_exe

FACEHARD_EXE = REPO_ROOT / "Docs" / "facehard" / "FACEHD80.EXE"
M79APCLC_EXE = REPO_ROOT / "Docs" / "M79APCLC" / "M79apclc.exe"
M79LPRNT_EXE = REPO_ROOT / "Docs" / "M79APCLC" / "M79lprnt.exe"
# QuickBASIC 4.5 run-time module; all three programs need it beside them.
BRUN45_EXE = REPO_ROOT / "Docs" / "facehard" / "BRUN45.EXE"

# Safety tail appended by `script()`: answers "N" to whatever is being asked.
SAFETY_TAIL = b"N" * 60


def key(ch: str) -> bytes:
    """One INKEY$ keystroke (Y/N prompt)."""
    if len(ch) != 1:
        raise ValueError("an INKEY$ answer is exactly one character")
    return ch.encode("ascii")


def line(text: str) -> bytes:
    """One INPUT answer (empty string = RETURN = "repeat previous value")."""
    return text.encode("ascii") + b"\r\n"


def number(x: float) -> str:
    """Shortest decimal text that VAL() reads back as the same value."""
    return str(int(x)) if float(x).is_integer() else repr(float(x))


def script(*parts: bytes) -> bytes:
    """Join answers and append the safety tail."""
    return b"".join(parts) + SAFETY_TAIL


def _conf(work: Path) -> str:
    return f"""[sdl]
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


def run_batch(
    exe: Path,
    inputs: list[bytes],
    *,
    timeout_s: int = 900,
    minimised: bool = True,
) -> list[str | None]:
    """Run `exe` once per stdin script; return each run's stdout text.

    An entry is None when the run produced no output file (DOSBox was killed
    by the timeout before reaching it). Output is decoded as ASCII with
    replacement, exactly as captured.
    """
    dosbox = find_dosbox_exe()
    if dosbox is None:
        raise RuntimeError(
            "DOSBox-Staging not found. Install it or set ALPHEIDAE_DOSBOX_EXE "
            "to the absolute path of dosbox.exe."
        )
    if not exe.exists():
        raise FileNotFoundError(exe)
    with tempfile.TemporaryDirectory(prefix="okun_batch_") as tmp:
        work = Path(tmp)
        shutil.copy(exe, work / "PROG.EXE")
        shutil.copy(BRUN45_EXE, work / "BRUN45.EXE")
        bat = []
        for i, data in enumerate(inputs):
            (work / f"I{i:05d}.TXT").write_bytes(data)
            bat.append(f"PROG.EXE < I{i:05d}.TXT > O{i:05d}.TXT")
        (work / "RUN.BAT").write_text(
            "@echo off\r\n" + "\r\n".join(bat) + "\r\n", newline="")
        (work / "dosbox.conf").write_text(_conf(work))
        startupinfo = None
        if minimised and os.name == "nt":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 7  # SW_SHOWMINNOACTIVE
        try:
            subprocess.run(
                [str(dosbox), "-conf", str(work / "dosbox.conf"), "-exit"],
                capture_output=True, timeout=timeout_s, check=False,
                startupinfo=startupinfo,
            )
        except subprocess.TimeoutExpired:
            pass
        out: list[str | None] = []
        for i in range(len(inputs)):
            p = work / f"O{i:05d}.TXT"
            out.append(
                p.read_text(encoding="ascii", errors="replace") if p.exists() else None)
        return out
