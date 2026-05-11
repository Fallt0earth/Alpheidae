"""One-shot DOSBox capture: run FH80 on the exact (T, OB) combos used in
the 14" Mk 16 Mod 4 vs Class A real-world dataset, and compare FH80's
N1 (NBL with-damage, the dispatched value) to our port's vlmt_nbl_fps.

FH80 prints four ballistic-limit values:
  N1 = NBL with body damage    — what FH80 dispatches as the realistic NBL
  N4 = NBL undamaged            — theoretical ideal (no proj damage)
  H1, H4 — same split for the holing limit

Our port's `vlmt_nbl_fps` is the dispatched (post-VLMT) value, the N1
equivalent — it's the realistic prediction the kernel exposes to the GUI
and to the real-world-shot validation. N1 and N4 differ by ~3% in the
FACEHARD algorithm by design (cap shear + projectile damage cost).
Comparing port-NBL against N4 would always show a ~3% gap that is NOT
a port bug. So we compare against N1.

If FH80 N1 and our port agree to within ~1 fps then the prediction-vs-
shot consistency rate (~44%) is a property of FACEHARD's algorithm
itself against real plate-quality variability — NOT a port defect.
If they diverge, we have a port bug worth investigating.

Run from project root:

    .venv/Scripts/python.exe tools/capture_mk16mod4_fh80_validation.py

Output: Docs/test_validation_data/facehard_mk16mod4_port_vs_fh80.csv

Each row carries: t / ob / projectile body weight / FH80 N4 / our NBL /
delta_fps / delta_pct / plus the original shot velocity + outcome for
context.

Capture takes ~10-30 s per case (one DOSBox boot per scenario).
"""

from __future__ import annotations

import csv
import dataclasses
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from alpheidae.calc.facehard.nbl_pipeline import (  # noqa: E402
    FacehardInputs,
    compute_facehard_nbl_hbl,
)
from alpheidae.data.packaging import find_dosbox_exe  # noqa: E402

DATA_DIR = REPO_ROOT / "Docs" / "test_validation_data"
ACCEPTANCE_CSV = DATA_DIR / "14inMk16Mod4_vs_ClassA_acceptance.csv"
EXPERIMENTAL_CSV = DATA_DIR / "14inMk16Mod4_vs_ClassA_experimental.csv"
OUTPUT_CSV = DATA_DIR / "facehard_mk16mod4_port_vs_fh80.csv"

FH_EXE = REPO_ROOT / "Docs" / "facehard" / "FACEHD80.EXE"
BRUN45_EXE = REPO_ROOT / "Docs" / "facehard" / "BRUN45.EXE"

# Fixture constants — match the validation-test choices exactly.
NATION_INDEX = 1
PROJECTILE_INDEX = 17
ARMOR_INDEX = 20
TOTAL_WEIGHT_LB = 1500.0
BODY_WEIGHT_LB = 1312.5  # 87.5% body fraction per the corpus README
DIAMETER_IN = 14.0


# ----- Representative subset of Mk 16 Mod 4 conditions ------------------
#
# Picked to span (a) thickness range from 9.5"-18.8" and (b) obliquity range
# from 14.5° to 35.5° — the full conditions seen in the acceptance +
# experimental files. Each entry is keyed by "PlateID" so we can rejoin
# the FH80 capture back to the source rows for the side-by-side CSV.
#
# Strategy: pick one representative plate per thickness/obliquity bin
# spanning the corpus, plus multi-shot plates so the IP/CP brackets are
# meaningful.

SUBSET = [
    # (PlateID, thickness_in, obliquity_deg)  — median values from rows
    ("6B190A1",  17.43, 29.5),   # large barbette, 3 shots
    ("8915",     17.30, 29.5),   # multi-shot plate with wide velocity spread
    ("1B385A1",  17.29, 28.5),   # large barbette, 2 shots
    ("4441",     13.50, 29.8),   # BTC experimental, 2 shots
    ("4053",     13.50, 30.0),   # BTC single CP
    ("5A306A1",  11.37, 30.0),   # 4 shots at multiple OB
    ("3B642A1",   9.74, 35.0),   # thin, 3 shots
    ("EE537",     9.66, 34.0),   # thin, single IP
    ("4A279A1",  17.08, 30.0),   # large, 2 shots (one with 30.x)
    ("EE125",    15.26, 32.0),   # mid, single CP
]


@dataclasses.dataclass(frozen=True)
class CaptureCase:
    plate_id: str
    thickness_in: float
    obliquity_deg: float


def _build_input(t: float, ob: float) -> bytes:
    """Mirror tests/dosbox/capture_facehard.py:build_input_script."""
    lines = [
        "N",                                     # definitions
        f"{t}",                                  # plate thickness
        f"{ARMOR_INDEX}",                        # armor 20 = WWII_CLA
        "N", "N", "N",                           # modify, curved, backing
        f"{NATION_INDEX}",                       # nation 1 = US
        f"{PROJECTILE_INDEX}",                   # proj 17 = US 14" Mk 16
        f"{DIAMETER_IN}",
        f"{TOTAL_WEIGHT_LB}",
        f"{BODY_WEIGHT_LB}",
        "N", "N",                                # cap removed, windscreen removed
        "2200",                                  # striking velocity (arbitrary; affects damage page only)
        f"{ob}",
        "Y",                                     # display BL
        "N",                                     # another run?
    ]
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def _build_conf(work_dir: Path) -> str:
    return f"""[sdl]
fullscreen = false
output = texture

[autoexec]
mount C "{work_dir}"
mount D "{work_dir}"
C:
FACEHD80.EXE < D:\\INPUT.TXT > D:\\OUTPUT.TXT
exit
"""


_N1_RE = re.compile(r"N1>.*?=\s*(\d+)\s*ft/sec", re.IGNORECASE)
_N4_RE = re.compile(r"N4>.*?=\s*(\d+)\s*ft/sec", re.IGNORECASE)
_H1_RE = re.compile(r"H1>.*?=\s*(\d+)\s*ft/sec", re.IGNORECASE)
_H4_RE = re.compile(r"H4>.*?=\s*(\d+)\s*ft/sec", re.IGNORECASE)


def _capture_fh80(dosbox_exe: Path, t: float, ob: float) -> tuple[int, int, int, int]:
    """Run FH80 in DOSBox and return (N1, N4, H1, H4) in fps."""
    with tempfile.TemporaryDirectory(prefix="mk16val_") as tmp:
        work = Path(tmp)
        shutil.copy(FH_EXE, work / "FACEHD80.EXE")
        shutil.copy(BRUN45_EXE, work / "BRUN45.EXE")
        (work / "INPUT.TXT").write_bytes(_build_input(t, ob))
        (work / "dosbox.conf").write_text(_build_conf(work))

        subprocess.run(
            [str(dosbox_exe), "-conf", str(work / "dosbox.conf"), "-exit"],
            capture_output=True,
            timeout=90,
            check=False,
        )
        out_path = work / "OUTPUT.TXT"
        if not out_path.exists():
            raise RuntimeError(f"DOSBox produced no OUTPUT.TXT for t={t} ob={ob}")
        text = out_path.read_text(encoding="ascii", errors="replace")

    n1 = _N1_RE.search(text)
    n4 = _N4_RE.search(text)
    h1 = _H1_RE.search(text)
    h4 = _H4_RE.search(text)
    if not (n1 and n4 and h1 and h4):
        raise RuntimeError(
            f"Could not parse N1/N4/H1/H4 from FH80 output for t={t} ob={ob}\n"
            f"Tail:\n{text[-500:]}"
        )
    return int(n1.group(1)), int(n4.group(1)), int(h1.group(1)), int(h4.group(1))


def _port_predict(t: float, ob: float) -> tuple[float, float]:
    """Our Python port — (vlmt_nbl_fps, vhol_hbl_fps)."""
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=ARMOR_INDEX, nation=NATION_INDEX, projectile_index=PROJECTILE_INDEX,
        plate_thickness_in=t, diameter_in=DIAMETER_IN,
        weight_lb=TOTAL_WEIGHT_LB, body_weight_lb=BODY_WEIGHT_LB,
        obliquity_deg=ob,
    ))
    return out.vlmt_nbl_fps, out.vhol_hbl_fps


def main() -> int:
    dosbox = find_dosbox_exe()
    if dosbox is None:
        print("DOSBox not found via find_dosbox_exe(); cannot capture FH80.", file=sys.stderr)
        return 2
    for p in (FH_EXE, BRUN45_EXE):
        if not p.exists():
            print(f"missing {p}", file=sys.stderr)
            return 2

    print(f"Capturing {len(SUBSET)} FH80 runs at the Mk 16 Mod 4 corpus conditions...")
    rows_out: list[dict[str, str]] = []
    deltas: list[float] = []

    for idx, (plate_id, t, ob) in enumerate(SUBSET, 1):
        print(f"  [{idx:2d}/{len(SUBSET)}] {plate_id:8s} T={t:.2f} OB={ob:.1f} ...", end="", flush=True)
        try:
            n1, n4, h1, h4 = _capture_fh80(dosbox, t, ob)
        except Exception as exc:  # noqa: BLE001
            print(f" FAILED: {exc}")
            continue
        try:
            our_nbl, our_hbl = _port_predict(t, ob)
        except Exception as exc:  # noqa: BLE001
            print(f" port FAILED: {exc}")
            continue

        # Compare port to FH80 N1 — both are the dispatched (with-damage) NBL.
        delta_nbl_fps = our_nbl - n1
        delta_nbl_pct = 100 * delta_nbl_fps / n1
        delta_hbl_fps = our_hbl - h1
        delta_hbl_pct = 100 * delta_hbl_fps / h1

        deltas.append(delta_nbl_pct)
        print(f"  FH80 N1={n1} N4={n4} H1={h1} | port {our_nbl:.0f}/{our_hbl:.0f} | "
              f"d_NBL={delta_nbl_fps:+.0f} ({delta_nbl_pct:+.2f}%)")
        rows_out.append({
            "PlateID": plate_id,
            "thickness_in": f"{t:.2f}",
            "obliquity_deg": f"{ob:.2f}",
            "total_weight_lb": f"{TOTAL_WEIGHT_LB:.1f}",
            "body_weight_lb": f"{BODY_WEIGHT_LB:.1f}",
            "fh80_N1_NBL_with_damage_fps": str(n1),
            "fh80_N4_NBL_undamaged_fps": str(n4),
            "fh80_H1_HBL_with_damage_fps": str(h1),
            "fh80_H4_HBL_undamaged_fps": str(h4),
            "port_NBL_fps": f"{our_nbl:.0f}",
            "port_HBL_fps": f"{our_hbl:.0f}",
            "delta_NBL_vs_N1_fps": f"{delta_nbl_fps:+.1f}",
            "delta_NBL_vs_N1_pct": f"{delta_nbl_pct:+.3f}",
            "delta_HBL_vs_H1_fps": f"{delta_hbl_fps:+.1f}",
            "delta_HBL_vs_H1_pct": f"{delta_hbl_pct:+.3f}",
        })

    if rows_out:
        cols = list(rows_out[0].keys())
        with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=cols)
            writer.writeheader()
            writer.writerows(rows_out)
        print(f"\nWrote {len(rows_out)} rows to {OUTPUT_CSV}")
        if deltas:
            abs_max = max(abs(d) for d in deltas)
            median_abs = statistics.median(abs(d) for d in deltas)
            print(
                f"  port vs FH80 N1 (with-damage): median |delta|={median_abs:.3f}%   "
                f"max |delta|={abs_max:.3f}%   n={len(deltas)}"
            )
            if abs_max < 0.2:
                print(
                    "  PORT IS FAITHFUL to FH80 N1 — the 43.7% real-world "
                    "prediction-consistent-with-shot rate is FACEHARD's own "
                    "algorithmic limitation against plate-quality variability, "
                    "NOT a port defect."
                )
            else:
                print("  PORT DIVERGES from FH80 N1 — investigate the case(s) above.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
