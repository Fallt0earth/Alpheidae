"""DOSBox capture: Okun's FACEHD80.EXE on the conditions of the 14" Mk 16 Mod 4
vs Class A real-world corpus, compared with the port.

One FACEHD80 run per distinct condition of the corpus (87 shots):

  * the thickness and obliquity of the shot's own row, at the shot's
    recorded striking velocity  - what tools/export_facehard_validation.py
    evaluates; and
  * the plate's median thickness and obliquity, at each of its shots'
    velocities                  - what
    tests/test_facehard_real_world_validation.py evaluates.

Fixed inputs: armor 20 (WWII Class A), nation 1, projectile class 19 - the
U.S. menu entry that names "14-in Mk 16-1-6 (to 1943)"
(FH80SBM2.BAS:1356-1357) - diameter 14 in, 1500 lb total, 1312.5 lb body.

All runs go through ONE DOSBox-Staging session (tests/dosbox/dosbox_batch.py,
its own temporary directory). The prompt script, the screen parser and the
comparison are those of tests/dosbox/fh_differential.py, so the answers are
given the way the program reads them (INKEY$ keystrokes for Y/N, lines for
INPUT) and a run whose results page does not echo the intended inputs is
reported, not used.

Compared for every run, with zero tolerance:

  * the eight rows N1-N4 / H1-H4 and their -!#- / -!- / -#- markers;
  * the DISPATCHED limits: the N row and the H row that FACEHD80 marks
    -!#- or -!-, against the port's VLMT / VHOL.  (N1 is the Navy limit of
    the undamaged-nose case; it is the dispatched value only when it carries
    the marker - on this corpus it always does.)
  * everything else FACEHD80 prints that the port computes: effective plate
    thickness, penetration type, exit angle, plug weights and velocities,
    remaining velocities, and the 'Effective' Ballistic Limit text.

Run from the project root (needs DOSBox-Staging; about 15 s):

    .venv/Scripts/python.exe tools/capture_mk16mod4_fh80_validation.py

Output: Docs/test_validation_data/facehard_mk16mod4_port_vs_fh80.csv
(one row per run; the fh80_* columns record which class produced it).
Exit status 1 if any run differs or did not produce a results page.
"""

from __future__ import annotations

import csv
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
for _p in (str(REPO_ROOT / "src"), str(REPO_ROOT / "tests" / "dosbox")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import fh_differential  # noqa: E402  (tests/dosbox)

from alpheidae.calc.facehard import projectile_menu  # noqa: E402

DATA_DIR = REPO_ROOT / "Docs" / "test_validation_data"
ACCEPTANCE_CSV = DATA_DIR / "14inMk16Mod4_vs_ClassA_acceptance.csv"
EXPERIMENTAL_CSV = DATA_DIR / "14inMk16Mod4_vs_ClassA_experimental.csv"
OUTPUT_CSV = DATA_DIR / "facehard_mk16mod4_port_vs_fh80.csv"

# Fixture constants - the same as tests/test_facehard_real_world_validation.py.
NATION_INDEX = 1
PROJECTILE_INDEX = 19
PROJECTILE_MENU_TEXT = "14-in Mk 16-1-6 (to 1943)"
ARMOR_INDEX = 20
TOTAL_WEIGHT_LB = 1500.0
BODY_WEIGHT_LB = 1312.5  # body weight per the corpus README
DIAMETER_IN = 14.0

ROW_IDS = ("N1", "N2", "N3", "N4", "H1", "H2", "H3", "H4")
_DISPATCH_MARKERS = ("-!#-", "-!-")


def _parse_float(cell: str) -> float | None:
    s = (cell or "").strip()
    if s.lower().endswith(".x"):        # "30.x" = uncertain decimal in the source
        s = s[:-2]
    try:
        return float(s)
    except ValueError:
        return None


def load_shots() -> list[dict]:
    """Every corpus row that has a thickness, an obliquity and a velocity."""
    shots: list[dict] = []
    for path, source in ((ACCEPTANCE_CSV, "acceptance"), (EXPERIMENTAL_CSV, "experimental")):
        with path.open(newline="", encoding="utf-8") as fh:
            for raw in csv.DictReader(fh):
                t = _parse_float(raw.get("Thickness (inch)", ""))
                ob = _parse_float(raw.get("Obliquity (deg)", ""))
                v = _parse_float(raw.get("Striking Velocity (fps)", ""))
                if t is None or ob is None or v is None:
                    continue
                shots.append({
                    "plate_id": (raw.get("PlateID") or "").strip(),
                    "source": source,
                    "thickness_in": t,
                    "obliquity_deg": ob,
                    "velocity_fps": v,
                    "outcome": (raw.get("Result") or "").strip().split("-", 1)[0].upper(),
                })
    return shots


def build_cases(shots: list[dict]) -> list[dict]:
    """Distinct (T, OB, VS) conditions, each tagged with what uses it."""
    by_plate: dict[str, list[dict]] = {}
    for s in shots:
        by_plate.setdefault(s["plate_id"], []).append(s)
    cases: dict[tuple, dict] = {}

    def add(t: float, ob: float, shot: dict, basis: str) -> None:
        vs = round(shot["velocity_fps"])      # the program takes whole ft/sec
        case = cases.setdefault((t, ob, vs), {
            "thickness_in": t, "obliquity_deg": ob, "vs": vs,
            "plates": [], "outcomes": [], "basis": [],
        })
        if shot["plate_id"] not in case["plates"]:
            case["plates"].append(shot["plate_id"])
        if shot["outcome"] not in case["outcomes"]:
            case["outcomes"].append(shot["outcome"])
        if basis not in case["basis"]:
            case["basis"].append(basis)

    for plate_shots in by_plate.values():
        median_t = statistics.median(s["thickness_in"] for s in plate_shots)
        median_ob = statistics.median(s["obliquity_deg"] for s in plate_shots)
        for s in plate_shots:
            add(s["thickness_in"], s["obliquity_deg"], s, "shot_row")
            add(median_t, median_ob, s, "plate_median")
    return [cases[k] for k in sorted(cases)]


def _run_for(case: dict) -> fh_differential.FHRun:
    return fh_differential.FHRun(
        ta=case["thickness_in"], armor=ARMOR_INDEX, nation=NATION_INDEX, proj=PROJECTILE_INDEX,
        d=DIAMETER_IN, wt=TOTAL_WEIGHT_LB, wb=BODY_WEIGHT_LB, vs=case["vs"], ob=case["obliquity_deg"],
    )


def _dispatched(rows: dict, block: str) -> tuple[str, int | None] | None:
    """The row of block 'N' or 'H' that carries the -!#- or -!- marker."""
    for rid in ROW_IDS:
        if rid.startswith(block) and rows[rid][1] in _DISPATCH_MARKERS:
            return rid, rows[rid][0]
    return None


def _show(value: int | None) -> str:
    return ">4000" if value is None else str(value)


def main() -> int:
    label = projectile_menu.menu_label(NATION_INDEX, PROJECTILE_INDEX)
    if PROJECTILE_MENU_TEXT not in label:
        print(f"projectile class {PROJECTILE_INDEX} is not the Mk 16 Mod 4 class: {label}", file=sys.stderr)
        return 2
    for p in (ACCEPTANCE_CSV, EXPERIMENTAL_CSV):
        if not p.exists():
            print(f"missing {p}", file=sys.stderr)
            return 2

    shots = load_shots()
    cases = build_cases(shots)
    runs = [_run_for(c) for c in cases]
    print(f"{len(shots)} shots -> {len(cases)} distinct FACEHD80 runs "
          f"(US #{PROJECTILE_INDEX}: {label})")
    exes = fh_differential.run_exe(runs)

    rows_out: list[dict[str, str]] = []
    n_identical = 0
    n_dispatch_checked = 0
    for case, run, exe in zip(cases, runs, exes, strict=True):
        port = fh_differential.port_results(run)
        diffs = fh_differential.differences(exe, port)
        out = {
            "PlateID": "; ".join(case["plates"]),
            "basis": "; ".join(case["basis"]),
            "thickness_in": f"{case['thickness_in']:g}",
            "obliquity_deg": f"{case['obliquity_deg']:g}",
            "striking_velocity_fps": str(case["vs"]),
            "shot_outcome": "; ".join(case["outcomes"]),
            "fh80_armor_index": str(ARMOR_INDEX),
            "fh80_nation_index": str(NATION_INDEX),
            "fh80_projectile_index": str(PROJECTILE_INDEX),
            "fh80_projectile_menu_text": label,
            "total_weight_lb": f"{TOTAL_WEIGHT_LB:g}",
            "body_weight_lb": f"{BODY_WEIGHT_LB:g}",
            "exe_outcome": exe["outcome"],
        }
        have_rows = exe["outcome"] == "results" and port.get("outcome") == "results"
        for rid in ROW_IDS:
            out[f"exe_{rid}_fps"] = _show(exe["rows"][rid][0]) if have_rows else ""
        out["exe_markers"] = (
            " ".join(f"{rid}{exe['rows'][rid][1]}" for rid in ROW_IDS if exe["rows"][rid][1])
            if have_rows else "")
        for rid in ROW_IDS:
            out[f"port_{rid}_fps"] = _show(port["rows"][rid][0]) if have_rows else ""
        out["port_markers"] = (
            " ".join(f"{rid}{port['rows'][rid][1]}" for rid in ROW_IDS if port["rows"][rid][1])
            if have_rows else "")
        for block, name, limit in (("N", "NBL", "vlmt"), ("H", "HBL", "vhol")):
            marked = _dispatched(exe["rows"], block) if have_rows else None
            out[f"exe_dispatched_{name}_row"] = marked[0] if marked else ""
            out[f"exe_dispatched_{name}_fps"] = _show(marked[1]) if marked else ""
            port_limit = int(port["limits"][limit]) if have_rows else None
            out[f"port_dispatched_{name}_fps"] = "" if port_limit is None else str(port_limit)
            if have_rows:
                if marked is None:
                    diffs.append(f"dispatched {name}: FACEHD80 marks no {block} row")
                elif marked[1] != port_limit:
                    diffs.append(f"dispatched {name}: exe {marked[0]}={marked[1]} port={port_limit}")
                else:
                    n_dispatch_checked += 1
        out["identical"] = "yes" if not diffs else "no"
        out["differences"] = " | ".join(diffs)
        n_identical += not diffs
        rows_out.append(out)

    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows_out[0].keys()))
        writer.writeheader()
        writer.writerows(rows_out)
    print(f"Wrote {len(rows_out)} rows to {OUTPUT_CSV}")

    outcomes: dict[str, int] = {}
    for exe in exes:
        outcomes[exe["outcome"]] = outcomes.get(exe["outcome"], 0) + 1
    print(f"  FACEHD80 outcomes: {dict(sorted(outcomes.items()))}")
    print(f"  port identical to FACEHD80 on {n_identical} of {len(rows_out)} runs "
          f"(all eight rows with markers, both dispatched limits, page-1 quantities); "
          f"dispatched limits compared: {n_dispatch_checked}")
    for out in rows_out:
        if out["identical"] != "yes":
            print(f"  DIFFERS  T={out['thickness_in']} OB={out['obliquity_deg']} "
                  f"VS={out['striking_velocity_fps']}: {out['differences']}")
    return 0 if n_identical == len(rows_out) else 1


if __name__ == "__main__":
    raise SystemExit(main())
