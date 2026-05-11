"""Capture M79APCLC.EXE outputs via DOSBox-Staging for regression-test fixtures.

Drives Okun's original M79apclc.exe with scripted inputs, parses the printed
NBL value, and writes one fixture per case to tests/fixtures/m79apclc/.

Run manually:
    .venv/Scripts/python.exe tests/dosbox/capture_m79apclc.py

This is a one-shot fixture-generation tool, not a pytest test. The fixtures it
produces are consumed by tests/test_m79apclc.py (parity gate).
"""

from __future__ import annotations

import dataclasses
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# v1.5 Item 9: path discovery via env var > standard install locations.
import sys as _sys
_sys.path.insert(0, str(REPO_ROOT / "src"))
from alpheidae.data.packaging import find_dosbox_exe  # noqa: E402

DOSBOX_EXE = find_dosbox_exe()
if DOSBOX_EXE is None:
    raise SystemExit(
        "Could not locate dosbox.exe. Set $NAVPEN_DOSBOX_EXE to the absolute "
        "path, or install DOSBox-Staging in a standard location."
    )
M79_EXE = REPO_ROOT / "Docs" / "M79APCLC" / "M79apclc.exe"
BRUN45_EXE = REPO_ROOT / "Docs" / "facehard" / "BRUN45.EXE"
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures" / "m79apclc"
FIXTURES_DIR.mkdir(parents=True, exist_ok=True)


@dataclasses.dataclass(frozen=True)
class M79Case:
    """One M79APCLC scenario. Inputs match the BAS prompt order."""

    name: str
    diameter_in: float
    weight_lb: float
    plate_thickness_in: float
    plate_quality_factor: float
    obliquity_deg: float
    striking_velocity_fps: float
    pct_elongation: float


# Diverse spread of cases to cover the input space.
CASES: list[M79Case] = [
    # 1. BAS defaults — sanity baseline (NBL ~= 1583)
    M79Case("default", 3.0, 15.0, 3.0, 1.0, 0.0, 1500.0, 25.0),
    # 2. Reference 3" M79 vs STS at higher obliquity
    M79Case("m79_3in_30deg", 3.0, 15.0, 3.0, 1.0, 30.0, 1500.0, 25.0),
    M79Case("m79_3in_60deg", 3.0, 15.0, 3.0, 1.0, 60.0, 1500.0, 25.0),
    # 3. Iowa AP Mk 8 vs US Class B WWII (homogeneous)
    M79Case("iowa_classB_normal", 16.0, 2700.0, 12.0, 1.0, 0.0, 2000.0, 25.0),
    M79Case("iowa_classB_30deg", 16.0, 2700.0, 12.0, 1.0, 30.0, 2000.0, 25.0),
    M79Case("iowa_classB_45deg", 16.0, 2700.0, 12.0, 1.0, 45.0, 2000.0, 25.0),
    # 4. Bismarck 38 cm vs hypothetical homogeneous plate
    M79Case("bismarck_homog_normal", 14.96, 1764.0, 14.0, 1.0, 0.0, 2200.0, 25.0),
    M79Case("bismarck_homog_30deg", 14.96, 1764.0, 14.0, 1.0, 30.0, 2200.0, 25.0),
    # 5. Wotan Hart scale-effect penalty (D=14.96, PE=18 < 25)
    M79Case("bismarck_wotanhart_pe18", 14.96, 1764.0, 14.0, 1.0, 0.0, 2200.0, 18.0),
    # 6. Thin plate at high obliquity
    M79Case("thin_plate_high_ob", 8.0, 300.0, 3.0, 1.0, 60.0, 2200.0, 25.0),
    # 7. Italian armor PQF=0.98
    M79Case("italian_pqf098", 12.0, 1500.0, 10.0, 0.98, 20.0, 2000.0, 17.0),
    # 8. Lower obliquity, smaller projectile, thin plate
    M79Case("8in_thin_normal", 8.0, 335.0, 4.0, 1.0, 0.0, 2400.0, 25.0),
]


def build_input_script(case: M79Case) -> bytes:
    """Build the CRLF-terminated input script for one M79APCLC run.

    Order: D, W, T, QA, OB, VS, PE, then three "N" answers for printer prompts.
    QuickBASIC INPUT consumes one line per prompt; INKEY$ consumes one byte for YESNO.
    """
    lines = [
        f"{case.diameter_in}",
        f"{case.weight_lb}",
        f"{case.plate_thickness_in}",
        f"{case.plate_quality_factor}",
        f"{case.obliquity_deg}",
        f"{case.striking_velocity_fps}",
        f"{case.pct_elongation}",
        "N",  # Print copy on printer
        "N",  # Print header page
        "N",  # Another run
    ]
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def build_dosbox_conf(work_dir: Path) -> str:
    """DOSBox config that mounts work dir as C: and runs the capture pipeline."""
    return f"""[sdl]
fullscreen = false
output = texture
windowresolution = 800x600

[render]
aspect = false

[cpu]
core = auto

[autoexec]
mount C "{work_dir}"
mount D "{work_dir}"
C:
M79APCLC.EXE < D:\\INPUT.TXT > D:\\OUTPUT.TXT
exit
"""


_NBL_RE = re.compile(r"Navy Ballistic Limit\s*=\s*(\d+)\s*feet/second", re.IGNORECASE)


def run_case(case: M79Case) -> dict:
    """Execute one case in DOSBox and return the parsed result."""
    with tempfile.TemporaryDirectory(prefix="m79capture_") as tmp:
        work = Path(tmp)
        shutil.copy(M79_EXE, work / "M79APCLC.EXE")
        shutil.copy(BRUN45_EXE, work / "BRUN45.EXE")
        (work / "INPUT.TXT").write_bytes(build_input_script(case))
        conf_path = work / "dosbox.conf"
        conf_path.write_text(build_dosbox_conf(work))

        result = subprocess.run(
            [str(DOSBOX_EXE), "-conf", str(conf_path), "-exit"],
            capture_output=True,
            timeout=60,
            check=False,
        )

        out_path = work / "OUTPUT.TXT"
        if not out_path.exists():
            raise RuntimeError(
                f"DOSBox produced no OUTPUT.TXT for case {case.name!r}; "
                f"stderr tail:\n{result.stderr.decode(errors='replace')[-500:]}"
            )
        text = out_path.read_text(encoding="ascii", errors="replace")

    match = _NBL_RE.search(text)
    if not match:
        raise RuntimeError(
            f"Case {case.name!r}: could not parse NBL from output:\n{text[:500]}"
        )
    nbl_fps = int(match.group(1))

    return {
        "name": case.name,
        "inputs": dataclasses.asdict(case),
        "expected_nbl_fps": nbl_fps,
        "raw_output": text,
    }


def main() -> None:
    if not DOSBOX_EXE.exists():
        raise SystemExit(f"DOSBox-Staging not found at {DOSBOX_EXE}")
    if not M79_EXE.exists():
        raise SystemExit(f"M79APCLC.EXE not found at {M79_EXE}")
    if not BRUN45_EXE.exists():
        raise SystemExit(f"BRUN45.EXE not found at {BRUN45_EXE}")

    print(f"Capturing {len(CASES)} M79APCLC fixtures via DOSBox-Staging...")

    summary = []
    for i, case in enumerate(CASES, 1):
        print(f"  [{i:2d}/{len(CASES)}] {case.name:30s} ", end="", flush=True)
        try:
            result = run_case(case)
        except Exception as e:
            print(f"FAILED: {e}")
            continue
        out_file = FIXTURES_DIR / f"{case.name}.json"
        out_file.write_text(json.dumps(result, indent=2))
        # Also save the raw output for human inspection
        (FIXTURES_DIR / f"{case.name}.txt").write_text(result["raw_output"])
        print(f"NBL = {result['expected_nbl_fps']:5d} fps  ->  {out_file.name}")
        summary.append(result)

    print(f"\nCaptured {len(summary)} / {len(CASES)} fixtures.")
    print(f"Fixtures saved to: {FIXTURES_DIR}")


if __name__ == "__main__":
    main()
