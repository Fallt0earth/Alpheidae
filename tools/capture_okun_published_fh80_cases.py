"""Run Okun's own published FACEHARD 8.0 cases through FACEHD80.EXE itself.

Nathan Okun quotes FACEHARD 8.0 outputs in two late documents (the 2018
"Comparison of Two Experimental Japanese VH Plates ..." RTF and the 2019
"HMS HOOD: British 1919 Tests ..." PDF); they are transcribed in
Docs/test_validation_data/okun_published_facehard80_predictions.csv. He does
not print every input he typed (never the striking velocity or body weight
for the VH cases, never the backing-material menu number for the HOOD
cases), so a difference between his printed number and the port can have
three causes: a port defect, an input he did not state, or a slip in the
published text. Running the ORIGINAL program on the same inputs separates
the first cause from the other two.

Each case below is one FACEHD80 session. `reading` says how its inputs
relate to Okun's text:

    stated      every input that can change the printed quantity is in the
                text (selection numbers, thickness, diameter, weight,
                obliquity)
    inferred    one or more inputs are NOT in the text and were chosen here;
                `note` says which and why
    alternative another plausible reading of the same unstated input, run so
                that the choice is visible instead of hidden

Run from the project root (needs DOSBox-Staging; see CLAUDE.md):

    .venv/Scripts/python.exe tools/capture_okun_published_fh80_cases.py

Output: Docs/test_validation_data/okun_published_facehard80_exe_recheck.csv
(one row per case: the inputs, what FACEHD80.EXE printed, and whether the
port prints the same). tests/test_real_world_trials.py replays the port
against this file without DOSBox.

The FACEHD80 driver (prompt script, output parser, port replay) is the
differential-test harness in tests/dosbox/fh_differential.py; this script
only supplies the cases.

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

import csv
import dataclasses
import datetime
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
for _p in (REPO_ROOT / "src", REPO_ROOT / "tests" / "dosbox"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import fh_differential as fhd  # noqa: E402

OUTPUT_CSV = (REPO_ROOT / "Docs" / "test_validation_data"
              / "okun_published_facehard80_exe_recheck.csv")

RTF = "Okun 2018 VH-plates RTF, section III"
HOOD = "Okun 2019 HOOD PDF"


@dataclasses.dataclass(frozen=True)
class Case:
    case_id: str
    source: str
    printed_rows: str      # row numbers (0-based) in okun_published_facehard80_predictions.csv
    reading: str           # stated / inferred / alternative
    note: str
    run: fhd.FHRun


def _vh(case_id, rows, reading, note, armor, nation, proj, ta, d, wt, wb, vs):
    return Case(case_id, RTF, rows, reading, note,
                fhd.FHRun(ta=ta, armor=armor, nation=nation, proj=proj, d=d,
                          wt=wt, wb=wb, vs=vs, ob=30.0))


def _hood(case_id, rows, reading, note, nation, proj, ta, d, wt, wb, vs, ob, **kw):
    return Case(case_id, HOOD, rows, reading, note,
                fhd.FHRun(ta=ta, armor=12, nation=nation, proj=proj, d=d,
                          wt=wt, wb=wb, vs=vs, ob=ob, **kw))


# 1 inch of WWI high-tensile steel behind the plate with 1 inch of cement
# between: Okun's description of the HOOD upper-belt mounting (PDF p.22). The
# backing-material menu (FH80SBM2.BAS:47-59) has five metal types; type 3 is
# "High Tensile Steel thru WWI, Nickel Steel, Post-WWI Mild Steel", type 4
# "Post-WWI High Tensile Steel & British/Japanese Ducol (D) Steel".
BACK3 = dict(cement=1.0, metal=1.0, metal_type=3, nplates=1)
BACK4 = dict(cement=1.0, metal=1.0, metal_type=4, nplates=1)
BACK3_NO_CEMENT = dict(metal=1.0, metal_type=3, nplates=1)

_VS_NOTE = ("Striking velocity is not printed by Okun; the printed limit is used "
            "(the eight N/H rows do not depend on it). ")
_WB_NOTE = ("Body weight is not printed by Okun; FACEHD80 must be given one, and "
            "the limits page of a hard-capped shell with its nose coverings in "
            "place does not depend on it (see the paired case). ")

CASES: list[Case] = [
    # --- VH-plates RTF: 7.22-in experimental VH plate modelled as KC n/A -----
    _vh("vh_a10_us19_mk21mod3", "0,1", "stated",
        _VS_NOTE + _WB_NOTE + "WB 272.6 lb = 335 - 58 (cap) - 1.3 % windshield, NPG "
        "Report 3-47 Table I (8-in Mk 21-5; the Mod 3 cap is of identical weight per Okun).",
        10, 1, 19, 7.22, 8.0, 335.0, 272.6, 1742),
    _vh("vh_a10_us19_mk21mod3_wb300", "0,1", "stated",
        "Same case with a different body weight, to show the limits page does not move.",
        10, 1, 19, 7.22, 8.0, 335.0, 300.0, 1742),
    _vh("vh_a10_us20_mk21mod5", "2,3", "stated", _VS_NOTE + _WB_NOTE,
        10, 1, 20, 7.22, 8.0, 335.0, 272.6, 1656),
    _vh("vh_a20_us20_mk21mod5", "4", "inferred",
        _VS_NOTE + "Okun writes 'average quality early-WWII Class A armor' without the "
        "selection number; menu item 20 is 'U.S. average 1935-1943 Class A (original)'.",
        20, 1, 20, 7.22, 8.0, 335.0, 272.6, 1693),
    _vh("vh_a21_us20_mk21mod5", "4", "alternative",
        "Menu item 21, 'U.S. average 1944-1950 Class A (improved)', for the same sentence.",
        21, 1, 20, 7.22, 8.0, 335.0, 272.6, 1693),
    _vh("vh_a20_us19_mk21mod3", "5", "inferred",
        _VS_NOTE + "Armor selection number not printed (item 20 by description).",
        20, 1, 19, 7.22, 8.0, 335.0, 272.6, 1782),
    _vh("vh_a21_us19_mk21mod3", "5", "alternative",
        "Menu item 21 for the same sentence.",
        21, 1, 19, 7.22, 8.0, 335.0, 272.6, 1782),
    # --- VH-plates RTF: 15-in experimental VH plate #3109 vs 15-in Mk 17B ---
    _vh("vh_a10_gb16_15in", "6,7", "stated",
        _VS_NOTE + _WB_NOTE + "WB 1166.4 lb is 0.6 x WT, an arbitrary value inside the "
        "accepted range WT/2..WT, NOT a property of the shell.",
        10, 2, 16, 15.0, 15.0, 1944.0, 1166.4, 1657),
    _vh("vh_a10_gb16_15in_wb1749p6", "6,7", "stated",
        "Same case with WB = 0.9 x WT, to show the limits page does not move.",
        10, 2, 16, 15.0, 15.0, 1944.0, 1749.6, 1657),
    _vh("vh_a14_gb16_15in", "8,9", "stated", _VS_NOTE + _WB_NOTE + "WB = 0.6 x WT as above.",
        14, 2, 16, 15.0, 15.0, 1944.0, 1166.4, 1706),
    # --- HOOD PDF: British 15-in Greenboy vs the 7-in upper belt ------------
    _hood("hood_7in_gb9_back3_cement", "11,12", "inferred",
          "Text gives 7-in WWI CA, 1910/1719 lb, 40 deg, 1430 ft/sec, '1\" HT back and a 1\" "
          "cement layer'. NOT printed: the armor selection number (12 is named on p.26 for "
          "'standard quality British late WWI CA'), the projectile selection number (9 = "
          "'13.5(Heavy)/14/15-in Mark 5A GREEN BOY APC' by description) and the backing "
          "metal type (3 = 'High Tensile Steel thru WWI' by description).",
          2, 9, 7.0, 15.0, 1910.0, 1719.0, 1430, 40.0, **BACK3),
    _hood("hood_7in_gb9_back4_cement", "11,12", "alternative",
          "Backing metal type 4 ('Post-WWI High Tensile Steel').",
          2, 9, 7.0, 15.0, 1910.0, 1719.0, 1430, 40.0, **BACK4),
    _hood("hood_7in_gb9_back3_no_cement", "11,12", "alternative",
          "1-in HT backing without the cement layer.",
          2, 9, 7.0, 15.0, 1910.0, 1719.0, 1430, 40.0, **BACK3_NO_CEMENT),
    _hood("hood_whatif_6in_plate", "13,14", "inferred",
          "Okun: 'If we drop the plate quality to that of a 6\" plate, with a 0.857 "
          "quality'. He does not say what he typed. Reading used here: the plate entered "
          "as 6 in thick (6/7 = 0.857), everything else as the case above.",
          2, 9, 6.0, 15.0, 1910.0, 1719.0, 1430, 40.0, **BACK3),
    _hood("hood_whatif_q_0p857", "13,14", "alternative",
          "Reading: CHANGEARMOR with Q typed as 0.857 (QDAM left at 0.85).",
          2, 9, 7.0, 15.0, 1910.0, 1719.0, 1430, 40.0, q=0.857, **BACK3),
    _hood("hood_whatif_q_scaled", "13,14", "alternative",
          "Reading: CHANGEARMOR with Q = QDAM = 0.857 x 0.85 = 0.72845.",
          2, 9, 7.0, 15.0, 1910.0, 1719.0, 1430, 40.0, q=0.72845, qdam=0.72845, **BACK3),
    # --- HOOD PDF: BISMARCK 38-cm scenarios ---------------------------------
    _hood("hood_s1_7in_21p8_back3_cement", "15,16", "inferred",
          "Scenario 1 prints ARMOR SELECTION #12, GERMAN PROJECTILE SELECTION #15, 14.96 in, "
          "1764/1500 lb, 1913 ft/sec, 21.8 deg. Backing is NOT stated for the scenario; "
          "the upper-belt mounting of the trial section (1-in HT + 1-in cement) is used.",
          3, 15, 7.0, 14.96, 1764.0, 1500.0, 1913, 21.8, **BACK3),
    _hood("hood_s1_7in_21p8_no_backing", "15,16", "alternative",
          "Scenario 1 with no backing material.",
          3, 15, 7.0, 14.96, 1764.0, 1500.0, 1913, 21.8),
    _hood("hood_s2_12in_49_back3_cement", "17", "inferred",
          "Scenario 2: 12-in WWI CA at 49 deg; backing not stated, as Scenario 1.",
          3, 15, 12.0, 14.96, 1764.0, 1500.0, 1913, 49.0, **BACK3),
    _hood("hood_s2_12in_49_no_backing", "17", "alternative",
          "Scenario 2 with no backing material.",
          3, 15, 12.0, 14.96, 1764.0, 1500.0, 1913, 49.0),
    _hood("hood_s4_7in_49_back3_cement", "18,19", "inferred",
          "Scenario 4: 7-in CA at the Scenario 2 obliquity (49 deg, by context: '45 degrees "
          "Target Angle and 12-degree minimum tilt'); backing not stated, as Scenario 1.",
          3, 15, 7.0, 14.96, 1764.0, 1500.0, 1913, 49.0, **BACK3),
    _hood("hood_s4_7in_49_no_backing", "18,19", "alternative",
          "Scenario 4 with no backing material.",
          3, 15, 7.0, 14.96, 1764.0, 1500.0, 1913, 49.0),
]

ROW_IDS = ("N1", "N2", "N3", "N4", "H1", "H2", "H3", "H4")

FIELDS = [
    "case_id", "source", "printed_rows", "reading", "note",
    "plate_thickness_in", "armor_selection", "nation_selection", "projectile_selection",
    "diameter_in", "total_weight_lb", "body_weight_lb", "striking_velocity_fps",
    "obliquity_deg", "backing_cement_in", "backing_metal_in", "backing_metal_type",
    "backing_plates", "q_override", "qdam_override",
    "exe_outcome", "exe_effective_thickness_in",
    *[f"exe_{r}_fps" for r in ROW_IDS],
    "exe_markers", "exe_dispatched_NBL_fps", "exe_dispatched_HBL_fps",
    "exe_pentyp", "exe_exit_angle_deg", "exe_remaining_velocity_fps",
    "exe_effective_ballistic_limit_line", "port_vs_exe", "captured_on", "program",
]


def _dispatched(rows: dict, prefix: str) -> str:
    """The value on the row of this family that carries -!- or -!#-."""
    hit = [v for rid, (v, marker) in rows.items()
           if rid.startswith(prefix) and marker in ("-!-", "-!#-")]
    if len(hit) != 1:
        return ""
    return ">4000" if hit[0] is None else str(hit[0])


def main() -> None:
    runs = [c.run for c in CASES]
    exes = fhd.run_exe(runs, verbose=False)
    today = datetime.date.today().isoformat()
    n_diff = 0
    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for case, exe in zip(CASES, exes, strict=True):
            run = case.run
            row = {
                "case_id": case.case_id, "source": case.source,
                "printed_rows": case.printed_rows, "reading": case.reading,
                "note": case.note,
                "plate_thickness_in": run.ta, "armor_selection": run.armor,
                "nation_selection": run.nation, "projectile_selection": run.proj,
                "diameter_in": run.d, "total_weight_lb": run.wt,
                "body_weight_lb": run.wb, "striking_velocity_fps": run.vs,
                "obliquity_deg": run.ob, "backing_cement_in": run.cement,
                "backing_metal_in": run.metal,
                "backing_metal_type": run.metal_type if run.metal > 0 else "",
                "backing_plates": run.nplates if run.metal > 0 else "",
                "q_override": "" if run.q is None else run.q,
                "qdam_override": "" if run.qdam is None else run.qdam,
                "exe_outcome": exe["outcome"], "captured_on": today,
                "program": "FACEHD80.EXE (Docs/facehard) under DOSBox-Staging",
            }
            if exe["outcome"] == "results":
                rows = exe["rows"]
                row["exe_effective_thickness_in"] = exe["teff"]
                for rid in ROW_IDS:
                    v = rows[rid][0]
                    row[f"exe_{rid}_fps"] = ">4000" if v is None else v
                row["exe_markers"] = ";".join(
                    f"{rid}:{rows[rid][1]}" for rid in ROW_IDS if rows[rid][1])
                row["exe_dispatched_NBL_fps"] = _dispatched(rows, "N")
                row["exe_dispatched_HBL_fps"] = _dispatched(rows, "H")
                row["exe_pentyp"] = exe["pentyp"]
                row["exe_exit_angle_deg"] = "NOT DEFINED" if exe["ex"] is None else exe["ex"]
                row["exe_remaining_velocity_fps"] = (
                    "NOT DEFINED" if exe["vr_undefined"]
                    else "/".join(str(v) for v in exe["vr"]))
                row["exe_effective_ballistic_limit_line"] = exe["ebl"]
            else:
                row["exe_effective_ballistic_limit_line"] = exe.get("tail", "")
            diffs = fhd.differences(exe, fhd.port_results(run))
            row["port_vs_exe"] = "identical" if not diffs else " | ".join(diffs)
            n_diff += bool(diffs)
            w.writerow(row)
            print(f"{case.case_id:34s} {exe['outcome']:8s} "
                  f"NBL {row.get('exe_dispatched_NBL_fps', '')!s:>5} "
                  f"HBL {row.get('exe_dispatched_HBL_fps', '')!s:>5} "
                  f"exit {row.get('exe_exit_angle_deg', '')!s:>11} "
                  f"Vr {row.get('exe_remaining_velocity_fps', '')!s:>11}  "
                  f"port: {row['port_vs_exe']}")
    print(f"\n{len(CASES)} cases -> {OUTPUT_CSV}")
    print(f"port differs from FACEHD80.EXE on {n_diff} case(s)")


if __name__ == "__main__":
    main()
