"""Real-world trial validation export: the ports beside measured plates.

Run from the project root:

    .venv/Scripts/python.exe tools/export_real_world_trials_validation.py

Outputs (all regenerated, never edited by hand):

    Docs/test_validation_data/facehard_real_world_trials_predictions_vs_observed.csv
        one row per FACEHARD case: the inputs, the class candidate, what the
        source measured and what the port predicts
    Docs/test_validation_data/m79apclc_npg_2-46_predictions_vs_observed.csv
        the 152 rows of the 3-in M79 in Table I of NPG Report 2-46 against M79APCLC
    Docs/test_validation_data/RESULTS.md
        the residual / bound / confusion tables and what they show
    tests/real_world_trials_pinned.py
        the port outputs pinned for tests/test_real_world_trials.py

The case construction (which CSV row becomes which FACEHARD input, and why)
lives in tests/real_world_trials.py and is shared with the test. Nothing
here judges accuracy; the tables are a measurement, not a gate.

When the port changes on purpose, re-run this script: the pin file and
RESULTS.md change with it, and the diff shows exactly which predictions
moved. Do not edit the pins to make a test pass.
"""

from __future__ import annotations

import csv
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
for _p in (REPO_ROOT / "src", REPO_ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from alpheidae.calc.m79apclc import CAPPED_NAVY_AP_COMPARISON  # noqa: E402
from tests import real_world_trials as T  # noqa: E402

DATA_DIR = REPO_ROOT / "Docs" / "test_validation_data"
FACEHARD_CSV = DATA_DIR / "facehard_real_world_trials_predictions_vs_observed.csv"
M79_CSV = DATA_DIR / "m79apclc_npg_2-46_predictions_vs_observed.csv"
RESULTS_MD = DATA_DIR / "RESULTS.md"
PIN_FILE = REPO_ROOT / "tests" / "real_world_trials_pinned.py"

SOURCE_FILE = {
    "npg547_limits": "npg_5-47_limits_and_reference_plates.csv",
    "npg547_shots": "npg_5-47_japanese_heavy_armor_shots.csv",
    "oklahoma_limits": "npg_1183-45_ex_oklahoma_classA_limits.csv",
    "oklahoma_shots": "npg_1183-45_ex_oklahoma_classA_shots.csv",
    "vickers12": "adm186-169_vickers_12in_mk7a_vs_kc_20deg.csv",
    "hood1919": "hood_1919_dno_trials.csv",
    "montana": "usn_1942_montana_20in_classA_barbette_plate_shots.csv",
    "vh3109": "uk_atc_1947_japanese_vh_plate_3109_limits.csv",
    "os751_classA": "buord_os751_revK_armor_acceptance_specs.csv",
    "os696_classA": "buord_os696_revJ_projectile_acceptance_specs.csv",
    "usntmj_o19_proof": "usntmj_o19_type91_projectile_proof_conditions.csv",
    "usntmj_o16_side": "usntmj_o16_japanese_armor_acceptance_spec.csv",
}
TITLE = {
    "npg547_limits": "NPG 5-47 limits",
    "npg547_shots": "NPG 5-47 shots",
    "oklahoma_limits": "ex-OKLAHOMA limits",
    "oklahoma_shots": "ex-OKLAHOMA shots",
    "vickers12": "Vickers 12-in Mk VIIA, 20 deg",
    "hood1919": "HOOD trials 1919",
    "montana": "MONTANA barbette plates",
    "vh3109": "VH plate 3109 (British)",
    "os751_classA": "O.S. 751 Rev K Class A",
    "os696_classA": "O.S. 696 Rev J vs Class A",
    "usntmj_o19_proof": "USNTMJ O-19 proof",
    "usntmj_o16_side": "USNTMJ O-16 side armor",
}


def fnum(x: float | None) -> str:
    return "" if x is None else f"{x:.0f}"


def spct(x: float) -> str:
    return f"{x:+.1f}"


# ----------------------------------------------------------------- exports


def write_facehard_csv(results: list[tuple[T.Case, T.Prediction]]) -> None:
    fields = [
        "case_id", "dataset", "source_file", "source_row", "group", "class_candidate",
        "label", "kind", "quantity", "armor", "nation", "projectile", "plate_thickness_in",
        "diameter_in", "total_weight_lb", "body_weight_lb", "obliquity_deg",
        "striking_velocity_given_fps", "other_inputs", "observed_fps",
        "observed_band_low_fps", "observed_band_high_fps", "observed_outcome",
        "predicted_NBL_fps", "predicted_HBL_fps", "port_refused",
        "predicted_minus_observed_pct", "bound_satisfied", "shot_direction_agrees", "note",
    ]
    with FACEHARD_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for c, p in results:
            v = None if p.refused else p.value(c.quantity)
            w.writerow({
                "case_id": c.case_id, "dataset": c.dataset,
                "source_file": SOURCE_FILE[c.dataset], "source_row": c.row,
                "group": c.group, "class_candidate": c.candidate, "label": c.label,
                "kind": c.kind, "quantity": c.quantity, "armor": c.armor,
                "nation": c.nation, "projectile": c.proj,
                "plate_thickness_in": f"{c.t:.4f}".rstrip("0").rstrip("."),
                "diameter_in": c.d, "total_weight_lb": c.wt,
                "body_weight_lb": "" if c.wb is None else c.wb,
                "obliquity_deg": f"{c.ob:.3f}".rstrip("0").rstrip("."),
                "striking_velocity_given_fps": c.vs,
                "other_inputs": "; ".join(f"{k}={val}" for k, val in c.extra),
                "observed_fps": f"{c.measured:.1f}",
                "observed_band_low_fps": f"{c.measured_lo:.1f}" if c.measured_lo else "",
                "observed_band_high_fps": f"{c.measured_hi:.1f}" if c.measured_hi else "",
                "observed_outcome": c.observed,
                "predicted_NBL_fps": fnum(p.nbl), "predicted_HBL_fps": fnum(p.hbl),
                "port_refused": p.refused,
                "predicted_minus_observed_pct":
                    "" if v is None else f"{T.pct(v, c.measured):.2f}",
                "bound_satisfied": ("" if v is None or "bound" not in c.kind
                                    else ("yes" if T.bound_satisfied(c, v) else "no")),
                "shot_direction_agrees": ("" if c.kind != "shot" or p.refused
                                          else ("yes" if T.shot_agrees(c, p) else "no")),
                "note": c.note,
            })


def write_m79_csv(m79: list[tuple[T.M79Case, float]]) -> None:
    with M79_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["case_id", "source_row", "label", "plate_thickness_in", "obliquity_deg",
                    "plate_tensile_strength_psi", "diameter_in", "weight_lb_ASSUMED",
                    "plate_quality_factor", "pct_elongation",
                    "observed_limit_fps_from_uncorrected_F",
                    "observed_limit_fps_from_corrected_F", "predicted_NBL_fps",
                    "predicted_minus_uncorrected_pct", "predicted_minus_corrected_pct"])
        for c, v in m79:
            w.writerow([c.case_id, c.row, c.label, f"{c.t:.3f}", c.ob, f"{c.tensile_psi:.0f}",
                        T.M79_D_IN, T.M79_W_LB, 1.0, 25.0, f"{c.vl_uncorrected:.1f}",
                        "" if c.vl_corrected is None else f"{c.vl_corrected:.1f}",
                        f"{v:.1f}", f"{T.pct(v, c.vl_uncorrected):.2f}",
                        "" if c.vl_corrected is None else f"{T.pct(v, c.vl_corrected):.2f}"])


# -------------------------------------------------------------------- pins


def key_text(k: T.Key) -> str:
    return " | ".join(k)


def os696_effective(results) -> dict[str, tuple[float | None, str]]:
    return {c.case_id: T.effective_limit(c) for c, _ in results if c.dataset == "os696_classA"}


def write_pins(results, m79, m79_1244, ebl, printed, apshell) -> None:
    lines = [
        '"""Port outputs pinned for tests/test_real_world_trials.py.',
        "",
        "GENERATED by tools/export_real_world_trials_validation.py - do not edit.",
        "",
        "These are what the port printed when the file was generated, not what",
        "is correct. A test that fails against this file means the port's answer",
        "for a real-world row has moved: find out why before regenerating.",
        '"""',
        "",
        "# case id -> (dispatched NBL, dispatched HBL), ft/sec; None = the port refused",
        "FACEHARD: dict[str, tuple[float, float] | None] = {",
    ]
    for c, p in results:
        val = "None" if p.refused else f"({p.nbl!r}, {p.hbl!r})"
        lines.append(f'    "{c.case_id}": {val},')
    lines += ["}", "",
              "# O.S. 696 case id -> 'Effective' Ballistic Limit in ft/sec (None: FACEHD80",
              "# prints a phrase, or the line depends on the unknown body weight)",
              "OS696_EFFECTIVE: dict[str, float | None] = {"]
    for cid, (v, _) in ebl.items():
        lines.append(f'    "{cid}": {v!r},')
    lines += ["}", "", "# NPG 2-46 Table I row -> M79APCLC Navy ballistic limit, ft/sec",
              "M79APCLC: dict[str, float] = {"]
    for c, v in m79:
        lines.append(f'    "{c.case_id}": {round(v, 2)!r},')
    lines += ["}", "", "# NPG 12-44 M79 row -> M79APCLC Navy ballistic limit, ft/sec",
              "M79APCLC_NPG_12_44: dict[str, float] = {"]
    for c, v in m79_1244:
        lines.append(f'    "{c.case_id}": {round(v, 2)!r},')
    lines += ["}", "",
              "# printed row of okun_published_facehard80_predictions.csv ->",
              "# (Okun's printed value, FACEHD80.EXE, port, status)",
              "OKUN_PRINTED: dict[int, tuple[float, float | None, float | None, str]] = {"]
    for r in printed:
        lines.append(f'    {r["row"]}: ({r["printed"]!r}, {r["exe"]!r}, {r["port"]!r}, '
                     f'"{r["status"]}"),')
    lines += ["}", "",
              "# row of okun_apshell_formula_predictions.csv -> port (HBL, NBL) of the",
              "# corresponding FACEHARD 8.0 row; identical for both pre-1910 US pairs",
              "APSHELL_FH80: dict[int, tuple[int, int]] = {"]
    for r in apshell:
        lines.append(f'    {r["row"]}: {r["US 3 / 4"]!r},')
    lines += ["}", "", "# summary tables, keyed 'dataset | group | candidate'",
              "LIMIT_TABLE: dict[str, dict[str, float]] = {"]
    for k, v in T.limit_table(results).items():
        lines.append(f'    "{key_text(k)}": {v!r},')
    lines += ["}", "", "BOUND_TABLE: dict[str, dict[str, float]] = {"]
    for k, v in T.bound_table(results).items():
        lines.append(f'    "{key_text(k)}": {v!r},')
    lines += ["}", "", "SHOT_TABLE: dict[str, dict[str, int]] = {"]
    for k, v in T.shot_table(results).items():
        lines.append(f'    "{key_text(k)}": {v!r},')
    lines += ["}", ""]
    PIN_FILE.write_text("\n".join(lines), encoding="utf-8", newline="\n")


# ----------------------------------------------------------------- markdown


def md_table(header: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def md_limit_rows(results) -> str:
    rows = []
    for c, p in results:
        if c.kind != "limit":
            continue
        v = p.value(c.quantity)
        lo_hi = (f"{c.measured_lo:.0f}-{c.measured_hi:.0f}"
                 if c.measured_hi - c.measured_lo > 0.5 else f"{c.measured:.0f}")
        rows.append([TITLE[c.dataset], c.label, c.candidate, c.quantity, lo_hi,
                     fnum(v), spct(T.pct(v, c.measured))])
    return md_table(["Dataset", "Row", "Classes", "Limit", "Measured ft/s",
                     "Port ft/s", "Port - measured %"], rows)


def md_limit_summary(results) -> str:
    rows = []
    for (ds, group, cand), s in T.limit_table(results).items():
        rows.append([TITLE[ds], group, cand, s["n"], spct(s["median"]), spct(s["mean"]),
                     spct(s["min"]), spct(s["max"])])
    return md_table(["Dataset", "Rows", "Classes", "n", "median %", "mean %", "min %",
                     "max %"], rows)


def md_bound_summary(results) -> str:
    rows = []
    for (ds, group, cand), s in T.bound_table(results).items():
        rows.append([TITLE[ds], group, cand, f"{s['satisfied']} of {s['n']}",
                     spct(s["median_margin"]), spct(s["min_margin"]), spct(s["max_margin"])])
    return md_table(["Dataset", "Rows [limit, side]", "Classes", "Bounds satisfied",
                     "margin median %", "min %", "max %"], rows)


def md_usntmj_claim(results) -> str:
    rows = []
    for c, p in results:
        if c.dataset != "usntmj_o19_proof":
            continue
        rows.append([c.label, f"{c.measured:.0f}", f"{c.measured_lo:.0f}", fnum(p.nbl),
                     spct(T.pct(p.nbl, c.measured_lo))])
    return md_table(["Proof condition", "Vs ft/s", "Claimed limit (Vs - 130, or - 200) ft/s",
                     "Port NBL ft/s", "Port - claimed %"], rows)


def md_bound_violations(results) -> str:
    rows = []
    for c, p in results:
        if "bound" not in c.kind or p.refused:
            continue
        v = p.value(c.quantity)
        if not T.bound_satisfied(c, v):
            rows.append([TITLE[c.dataset], c.label, c.candidate,
                         ("limit must be above" if c.kind == "lower_bound"
                          else "limit must be below") + f" {c.measured:.0f}",
                         fnum(v), spct(T.pct(v, c.measured))])
    return md_table(["Dataset", "Row", "Classes", "Bound ft/s", "Port ft/s",
                     "Port - bound %"], rows)


def md_shot_summary(results) -> str:
    rows = []
    for (ds, group, cand), s in T.shot_table(results).items():
        rows.append([TITLE[ds], group, cand, s["n"],
                     s["complete_pred_complete"], s["complete_pred_incomplete"],
                     s["incomplete_pred_complete"], s["incomplete_pred_incomplete"]])
    return md_table(["Dataset", "Rows", "Classes", "n", "complete, port says complete",
                     "complete, port says not", "not complete, port says complete",
                     "not complete, port says not"], rows)


def md_holing_summary(results) -> str:
    rows = []
    for (ds, group, cand), s in T.shot_table(results).items():
        if ds != "vickers12":
            continue
        rows.append([group, cand, s["n"], s["holed_pred_holed"], s["holed_pred_not"],
                     s["not_holed_pred_holed"], s["not_holed_pred_not"], s["agree"]])
    return md_table(["Shells", "Classes", "n", "holed, port says holed",
                     "holed, port says not", "not holed, port says holed",
                     "not holed, port says not",
                     "all three states right (not holed / holed / complete)"], rows)


def md_shot_misses(results) -> str:
    rows = []
    for c, p in results:
        if c.kind != "shot" or p.refused or c.dataset == "vickers12":
            continue
        obs_complete = c.observed == "complete"
        if obs_complete != (c.measured >= p.nbl):
            rows.append([TITLE[c.dataset], c.label, c.candidate, c.observed,
                         f"{c.measured:.0f}", fnum(p.nbl), spct(T.pct(p.nbl, c.measured)),
                         c.note[:60]])
    return md_table(["Dataset", "Shot", "Classes", "Observed", "Striking ft/s",
                     "Port NBL ft/s", "NBL - striking %", "Note"], rows)


def md_vickers_rows(results) -> str:
    rows = []
    for c, p in results:
        if c.dataset != "vickers12" or c.armor != 12:
            continue
        other = next(q for d, q in results
                     if d.dataset == "vickers12" and d.row == c.row and d.armor == 13)
        rows.append([c.label, f"{c.measured:.0f}", c.note.split(" | ")[0],
                     c.observed.replace("_", " "), f"{fnum(p.hbl)} / {fnum(p.nbl)}",
                     f"{fnum(other.hbl)} / {fnum(other.nbl)}"])
    return md_table(["Shot", "Striking ft/s", "Plate damage as printed", "Outcome",
                     "Port HBL / NBL, armor 12", "Port HBL / NBL, armor 13"], rows)


def md_printed(printed) -> str:
    recheck = {r["case_id"]: r for r in T.load("okun_published_facehard80_exe_recheck.csv")}
    rows = []
    for r in printed:
        unit = "ft/s" if r["quantity"] in ("NBL", "HBL", "VR") else "deg"
        rows.append([r["row"], r["quantity"], f"{r['printed']:g} {unit}", f"{r['exe']:g}",
                     f"{r['port']:g}", r["status"], r["tier"],
                     recheck[r["case_id"]]["case_id"]])
    return md_table(["Printed row", "Quantity", "Okun printed", "FACEHD80.EXE", "Port",
                     "Port vs printed", "Inputs", "Recheck case"], rows)


# Bands of the M79 comparison: [low, high) in degrees, in e/d, in 1000 psi.
# They were written down before the residuals in them were looked at and
# have not been moved since; do not tune them.
M79_OBLIQUITY_BANDS = ((0.0, 5.0), (5.0, 25.0), (25.0, 35.0), (35.0, 50.0))
M79_E_OVER_D_BANDS = ((0.0, 0.3), (0.3, 0.6), (0.6, 0.9), (0.9, 1.2), (1.2, 2.0))
M79_TENSILE_BANDS = ((80, 100), (100, 110), (110, 120), (120, 130), (130, 150))


def _m79_stat_row(label: str, values: list[float]) -> list[str]:
    if not values:
        return [label, "0", "", "", "", "", ""]
    st = T.summary(values)
    half = statistics.median(abs(v) for v in values)
    return [label, st["n"], spct(st["median"]), f"{half:.1f}", spct(st["mean"]),
            spct(st["min"]), spct(st["max"])]


def md_m79(m79) -> tuple[str, str, str]:
    """(row table, summary table, the one-sentence finding) for section 6."""
    rows = []
    for c, v in m79:
        rows.append([c.label, c.footnote, f"{c.tensile_psi / 1000:.0f}", f"{v:.0f}",
                     f"{c.vl_uncorrected:.0f}", spct(T.pct(v, c.vl_uncorrected)),
                     "" if c.vl_corrected is None else f"{c.vl_corrected:.0f}",
                     "" if c.vl_corrected is None else spct(T.pct(v, c.vl_corrected))])
    table = md_table(["Row", "The table's remark", "Plate tensile kpsi", "Port NBL ft/s",
                      "Measured (plate as tested) ft/s", "%",
                      "Measured (corrected to 115 kpsi, 15 C) ft/s", "%"], rows)

    std = [(c, v) for c, v in m79 if c.standard_plate]
    marked = [(c, v) for c, v in m79 if not c.standard_plate]
    cor = [(c, T.pct(v, c.vl_corrected)) for c, v in std if c.vl_corrected is not None]
    unc = [(c, T.pct(v, c.vl_uncorrected)) for c, v in std]
    ts = [c.tensile_psi / 1000 for c, _ in m79]
    out = [_m79_stat_row("**port vs limit from corrected F (the program's plate standard), "
                         "all obliquities and thicknesses**", [d for _, d in cor])]
    for lo, hi in M79_OBLIQUITY_BANDS:
        out.append(_m79_stat_row(f"- the same, obliquity {lo:g} to under {hi:g} degrees",
                                 [d for c, d in cor if lo <= c.ob < hi]))
    for lo, hi in M79_E_OVER_D_BANDS:
        out.append(_m79_stat_row(f"- the same, thickness {lo:g} to under {hi:g} caliber",
                                 [d for c, d in cor if lo <= c.t / T.M79_D_IN < hi]))
    out.append(_m79_stat_row(
        f"**port vs limit from uncorrected F (plates of {min(ts):.0f}-{max(ts):.0f} kpsi as "
        "tested)**", [d for _, d in unc]))
    for lo, hi in M79_TENSILE_BANDS:
        out.append(_m79_stat_row(f"- the same, tensile strength {lo} to under {hi} kpsi",
                                 [d for c, d in unc if lo <= c.tensile_psi / 1000 < hi]))
    out.append(_m79_stat_row(
        "plates the table marks as brittle or laminated, uncorrected F (not in the rows above)",
        [T.pct(v, c.vl_uncorrected) for c, v in marked]))
    n_ob, n_ed, n_ts = len(M79_OBLIQUITY_BANDS), len(M79_E_OVER_D_BANDS), len(M79_TENSILE_BANDS)
    assert sum(int(r[1]) for r in out[1:1 + n_ob]) == len(cor)             # every row in a band
    assert sum(int(r[1]) for r in out[1 + n_ob:1 + n_ob + n_ed]) == len(cor)
    assert sum(int(r[1]) for r in out[-1 - n_ts:-1]) == len(unc)
    summ = md_table(["Comparison", "n", "median %", "half the rows within %", "mean %",
                     "min %", "max %"], out)

    def med(values: list[float]) -> str:
        return spct(statistics.median(values))

    all_cor = [d for _, d in cor]
    low = [[d for c, d in cor if lo <= c.ob < hi] for lo, hi in M79_OBLIQUITY_BANDS]
    thin_under = M79_E_OVER_D_BANDS[0][1]
    thin = [d for c, d in cor if c.t / T.M79_D_IN < thin_under]
    all_unc = [d for _, d in unc]
    finding = (
        "**M79APCLC against the 3-inch M79 itself:** on the "
        f"{len(all_cor)} rows of Hershey's Table I that carry a coefficient corrected to the "
        f"program's plate standard, median {med(all_cor)} %, half of the rows within "
        f"{statistics.median(abs(d) for d in all_cor):.1f} %, range {spct(min(all_cor))} to "
        f"{spct(max(all_cor))} %. It is level up to {M79_OBLIQUITY_BANDS[2][1]:g} degrees "
        f"(medians {med(low[0])}, {med(low[1])} and {med(low[2])} % in the three bands below "
        f"that) and runs high above it (median {med(low[3])} %, n = {len(low[3])}, to "
        f"{max(c.ob for c, _ in cor):g} degrees) and on plates thinner than "
        f"{thin_under:g} caliber (median {med(thin)} %, n = {len(thin)}). Against the "
        f"plates as actually tested ({min(ts):.0f} to {max(ts):.0f} thousand psi, "
        f"{len(all_unc)} rows) the spread is {spct(min(all_unc))} to {spct(max(all_unc))} %, "
        "following tensile strength: the program has no input for it. The "
        f"{len(marked)} rows on plates the table marks as brittle or laminated are listed but "
        'kept out of these figures. See "Not independent".')
    return table, summ, finding


def md_apshell(apshell) -> str:
    rows = []
    for case, label in (
        ("capped (APC) - no shatter assumed", "APC Shell, no shatter assumed vs H1 / N1"),
        ("uncapped (AP) - shatter + max damage", "AP Shell, shatter + max damage vs H2 / N2"),
        ("uncapped (AP) - shatter only", "AP Shell, shatter only vs H3 / N3"),
    ):
        for q, name in ((0, "HBL"), (1, "NBL")):
            vals = [T.pct(r["US 3 / 4"][q], r[f"printed_{name}"]) for r in apshell
                    if r["case"] == case and not r["flags"]]
            s = T.summary(vals)
            rows.append([label, name, s["n"], spct(s["median"]), spct(s["mean"]),
                         spct(s["min"]), spct(s["max"])])
    return md_table(["Okun's FACEHARD 6.8 row vs port row", "Limit", "n", "median %",
                     "mean %", "min %", "max %"], rows)


def md_excluded() -> str:
    return md_table(["File", "Rows", "Why not run"],
                    [[f"`{f}`", n, why] for f, n, why in T.EXCLUDED])


def md_m79_npg_12_44(m79_1244, m79) -> tuple[str, str]:
    """(row table, text) for the NPG Report 12-44 part of section 6."""
    meaning = {"E": "undeformed", "D": "deformed", "X": "shattered", "NC": "nose chipped",
               "": "not printed"}
    rows = []
    for c, v in m79_1244:
        rows.append([c.label + (" (reprinted from an earlier report)" if c.reprinted else ""),
                     meaning.get(c.condition, c.condition),
                     f"{v:.0f}", (">" if c.is_lower_bound else "") + f"{c.vl_printed:.0f}",
                     spct(T.pct(v, c.vl_printed)), "yes" if c.in_summary else "no"])
    table = md_table(["Row (plate gauge, obliquity)", "Projectile after impact",
                      "Port NBL ft/s", "Printed limit ft/s", "%", "In the summary"], rows)
    used = [(c, T.pct(v, c.vl_printed)) for c, v in m79_1244 if c.in_summary]
    low = [d for c, d in used if c.ob <= 30.0]
    high = sorted((c.ob, c.t, d) for c, d in used if c.ob > 30.0)
    # The same plate and obliquity in NPG 2-46 (plate 125687, 45 degrees).
    twin = [T.pct(v, c.vl_uncorrected) for c, v in m79
            if "125687" in c.label and abs(c.ob - 45.0) < 0.01]
    assert len(twin) == 1
    text = (
        f"NPG Report 12-44 (1944) prints, for the same shot, the limit velocity itself and "
        f"the shot's weight (15.0 lb), on single plates out to 60 degrees: {len(m79_1244)} "
        f"rows, of which {len(used)} are measured limits with the projectile undeformed (the "
        "rest are lower bounds, or limits with the shot deformed or shattered, which is not "
        "what the program models; they are listed, not summarised). The plates are as "
        "tested, 116 to 127 thousand psi; the report does not say which plate of a gauge a "
        f"row used. Up to 30 degrees ({len(low)} rows) the port is within "
        f"{spct(min(low))} to {spct(max(low))} %, median {spct(statistics.median(low))} %. "
        "Above that there are three rows: "
        + "; ".join(f"{t:g} in at {ob:g} degrees, {spct(d)} %" for ob, t, d in high)
        + ". The two large misses are on thin plate, and there the two reports disagree with "
        "each other: at 45 degrees on the 0.6-inch plate this report prints F = 35,000 "
        "(and a percentage of the sketch value, 94, that does not follow from it), while "
        "Table I of NPG Report 2-46, two years later, prints 29,200 for plate 125687 at the "
        f"same obliquity - against which the port is {spct(twin[0])} %. The later table is "
        "the one the program was built on. Three of this report's plates are plates of "
        "that table (125687, X18305, 85187) and at least one limit is the same figure in "
        "both, so below 50 degrees this is not independent evidence; the 60-degree rows "
        "are new.")
    return table, text


def write_results_md(results, m79, m79_1244, ebl, printed, apshell) -> None:
    template = (HERE / "real_world_trials_results_template.md").read_text(encoding="utf-8")
    m79_rows, m79_summary, m79_finding = md_m79(m79)
    m79_1244_rows, m79_1244_text = md_m79_npg_12_44(m79_1244, m79)
    n_refused = sum(bool(p.refused) for _, p in results)
    nbl = {c.case_id: p.nbl for c, p in results}
    if any(v is None or v > nbl[cid] for cid, (v, _) in ebl.items()):
        raise SystemExit("an O.S. 696 row has an Effective BL above its Navy BL, or none: "
                         "the RESULTS.md note on 'complete and effective' no longer holds")
    counts = {
        "N_CASES": str(len(results)),
        "N_REFUSED": str(n_refused),
        "N_LIMIT": str(sum(c.kind == "limit" for c, _ in results)),
        "N_BOUND": str(sum("bound" in c.kind for c, _ in results)),
        "N_SHOT": str(sum(c.kind == "shot" for c, _ in results)),
        "N_APSHELL": str(len(apshell)),
        "LIMIT_SUMMARY": md_limit_summary(results),
        "LIMIT_ROWS": md_limit_rows(results),
        "BOUND_SUMMARY": md_bound_summary(results),
        "USNTMJ_CLAIM": md_usntmj_claim(results),
        "BOUND_VIOLATIONS": md_bound_violations(results),
        "SHOT_SUMMARY": md_shot_summary(results),
        "SHOT_MISSES": md_shot_misses(results),
        "HOLING_SUMMARY": md_holing_summary(results),
        "VICKERS_ROWS": md_vickers_rows(results),
        "PRINTED": md_printed(printed),
        "M79_SUMMARY": m79_summary,
        "M79_FINDING": m79_finding,
        "M79_1244_ROWS": m79_1244_rows,
        "M79_1244_TEXT": m79_1244_text,
        "N_M79": str(len(m79)),
        "M79_ROWS": m79_rows,
        # One source for the sentence: the kernel's own caution
        # (tests/test_m79apclc_real_world_validation.py rebuilds it from the data).
        "M79_CAPPED_COMPARISON": CAPPED_NAVY_AP_COMPARISON,
        "APSHELL": md_apshell(apshell),
        "EXCLUDED": md_excluded(),
    }
    for name, text in counts.items():
        marker = "{{" + name + "}}"
        if marker not in template:
            raise SystemExit(f"template has no {marker}")
        template = template.replace(marker, text)
    if "{{" in template:
        raise SystemExit("unfilled marker left in template")
    RESULTS_MD.write_text(template, encoding="utf-8", newline="\n")


def main() -> None:
    results = [(c, T.predict(c)) for c in T.facehard_cases()]
    m79 = [(c, T.predict_m79(c)) for c in T.m79_cases()]
    m79_1244 = [(c, T.predict_m79_printed(c)) for c in T.m79_cases_npg_12_44()]
    ebl = os696_effective(results)
    printed = T.printed_comparison()
    apshell = T.apshell_soft_rows()
    for r in apshell:
        if r["US 3 / 4"] != r["US 5 / 6"]:
            raise SystemExit(f"apShell row {r['row']}: the two US pairs differ")
    write_facehard_csv(results)
    write_m79_csv(m79)
    write_pins(results, m79, m79_1244, ebl, printed, apshell)
    write_results_md(results, m79, m79_1244, ebl, printed, apshell)
    print(f"{len(results)} FACEHARD cases ({sum(bool(p.refused) for _, p in results)} refused), "
          f"{len(m79)} M79APCLC rows, {len(printed)} printed rows, "
          f"{len(apshell)} apShell soft-check rows")
    for path in (FACEHARD_CSV, M79_CSV, RESULTS_MD, PIN_FILE):
        print("  wrote", path.relative_to(REPO_ROOT))


if __name__ == "__main__":
    main()
