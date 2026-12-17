#!/usr/bin/env python3
"""Build the NPG Report 12-44 CSVs (Tables I and II): limit F, limit velocity and %Sk.78841
for the 3-in M79 AP shot (15.0 lb) and 3-in flat-nosed projectiles against homogeneous plate.

Source: U.S. Naval Proving Ground, Dahlgren, Report No. 12-44, "Penetration of Homogeneous
Plate by 3" Flat Nosed Projectiles - Partial Report" (DTIC AD0310001, 49 pp.; archive.org
mirror of the DTIC copy). Table I report pp.4-5 (PDF pp.11-12), Table II report p.6 (PDF p.13).

The M79 rows go to one file and the flat-nosed rows to another (research request P3.4).
Every printed cell is a typed literal; check_* columns are computed here.
Standard library only.  Usage: python3 build_trial_csv_npg_12_44.py [out_dir]
"""
import csv
import math
import os
import sys

SOURCE_ID = "NPG_12-44"
URL = "https://apps.dtic.mil/sti/pdfs/AD0310001.pdf"
ARCHIVE_URL = "https://archive.org/download/DTIC_AD0310001/DTIC_AD0310001.pdf"
D_IN = 3.0

# (table, page, heading, theta, e_d, gauge, projectile, weight_lb, F_as_printed, VL_as_printed, pct_as_printed, cond, note)
# e_d / gauge blank = the cell is blank (the row belongs to the e/d and gauge printed above it).
ROWS = [
    # Table I, report p.4 (PDF p.11)
    ("I", "p.4", "0\u00b0 Obliquity", 0, "0.20", '0".6', "M79", 15.0, "34,300\u00b1200", "494", "93", "E", ""),
    ("I", "p.4", "0\u00b0 Obliquity", 0, "", "", "Flat-Nose (No cap)", 15.0, "35,000\u00b1200", "504", "94", "D", ""),
    ("I", "p.4", "0\u00b0 Obliquity", 0, "0.49", '1".5', "M79", 15.0, "46;500\u00b1200", "1050", "115", "", "Proj. Cond. cell blank."),
    ("I", "p.4", "0\u00b0 Obliquity", 0, "", "", "Flat-Nose (No cap", 15.0, "28,500\u00b1200", "644", "71", "D", "Closing parenthesis not printed."),
    ("I", "p.4", "0\u00b0 Obliquity", 0, "0.67", '2".0', "M79", 15.0, "46,100\u00b1400", "1210", "108", "E", ""),
    ("I", "p.4", "0\u00b0 Obliquity", 0, "", "", "Flat-Nose (No cap)", 15.0, "28,600\u00b1500", "748", "67", "D", ""),
    ("I", "p.4", "0\u00b0 Obliquity", 0, "0.80", '2".4', "M79", 15.0, "47,900\u00b1800", "1378", "108", "E", ""),
    ("I", "p.4", "0\u00b0 Obliquity", 0, "", "", "Flat-Nose (No cap)", 15.0, "41,000\u00b11000", "1190", "93", "D", ""),
    ("I", "p.4", "0\u00b0 Obliquity", 0, "1.1", '3".2', "M79", 15.0, "48;100\u00b1300", "1598", "103", "E", ""),
    ("I", "p.4", "0\u00b0 Obliquity", 0, "", "", "Flat-Nose (No cap)", 15.0, ">49,300", ">1642", ">104", "X", ""),
    ("I", "p.4", "0\u00b0 Obliquity", 0, "", "", "Flat-Nose (15% welded cap)", 15.0, ">41,500", ">1396", ">88", "X", ""),
    ("I", "p.4", "0\u00b0 Obliquity", 0, "", "", "Flat-Nose (15% slotted cap)", 15.0, ">42,200", ">1392", ">89", "X", ""),
    ("I", "p.4", "20\u00b0 Obliquity", 20, "0.67", '2".0', "M79", 15.0, "44;000\u00b1300", "1229", "102", "E", ""),
    ("I", "p.4", "20\u00b0 Obliquity", 20, "", "", "Flat-Nose (No cap)", 15.0, "37,800\u00b1500", "1056", "88", "D", ""),
    ("I", "p.4", "20\u00b0 Obliquity", 20, "", "", "Flat-Nose (15% welded cap", 15.0, ">38,900.", ">1085", ">90", "D", "A dot is typed after 38,900; closing parenthesis not printed."),
    ("I", "p.4", "20\u00b0 Obliquity", 20, "", "", "Flat-Nose (15% slotted nose", 15.0, ">38,900", ">1077", ">90", "D", "Printed 'slotted nose' (elsewhere 'slotted cap'); closing parenthesis not printed."),
    ("I", "p.4", "30\u00b0 Obliquity", 30, "0.5", '1".5', "M79", 15.0, "41;200\u00b1300", "1082", "101", "E", "e/d printed with one decimal: 0.5."),
    ("I", "p.4", "30\u00b0 Obliquity", 30, "", "", "Flat-Nose (No cap)", 15.0, "30,100\u00b1300", "791", "74", "D", ""),
    ("I", "p.4", "30\u00b0 Obliquity", 30, "", "", "Flat-Nose (5% welded cap)", 15.0, ">33,700", ">866", ">83", "NC", ""),
    ("I", "p.4", "30\u00b0 Obliquity", 30, "", "", "Flat-Nose (5% slotted cap)", 15.0, ">33,900", ">872", ">83", "NC", ""),
    # Table I continued, report p.5 (PDF p.12)
    ("I", "p.5", "30\u00b0 Obliquity (Cont'd.)", 30, "", "", "Flat-Nose (15% welded cap)", 15.0, ">35,000", ">902", ">86", "NC", "Continues the 0.5 / 1\".5 group of p.4."),
    ("I", "p.5", "30\u00b0 Obliquity (Cont'd.)", 30, "", "", "Flat-Nose (15% slotted cap)", 15.0, ">33,600", ">866", ">83", "NC", "Continues the 0.5 / 1\".5 group of p.4."),
    ("I", "p.5", "30\u00b0 Obliquity (Cont'd.)", 30, "0.67", '2".0', "M79", 15.0, "42,100\u00b1200", "1276", "96", "D", ""),
    ("I", "p.5", "30\u00b0 Obliquity (Cont'd.)", 30, "", "", "Flat-Nose (No cap)", 15.0, "39,200\u00b1200", "1188", "90", "D", ""),
    ("I", "p.5", "40\u00b0 Obliquity", 40, "0.67", '2".0', "M79", 15.0, "47[;|,]400\u00b1800", "1625", "106", "D", "Thousands separator doubtful: a dot sits right of the comma head, offset from the usual semicolon position."),
    ("I", "p.5", "40\u00b0 Obliquity", 40, "", "", "Flat-Nose (No cap)", 15.0, "48,000\u00b1500", "1645", "108", "D", ""),
    ("I", "p.5", "45\u00b0 Obliquity", 45, "0.20", '0".6', "M79", 15.0, "35,000\u00b1300", "712", "94", "E", ""),
    ("I", "p.5", "45\u00b0 Obliquity", 45, "", "", "Flat-Nose (No cap)", 15.0, ">23,600", ">480", ">69", "D", ""),
    ("I", "p.5", "45\u00b0 Obliquity", 45, "0.5", '1".5', "M79", 15.0, ">45;500", ">1464", ">110", "X", ""),
    ("I", "p.5", "45\u00b0 Obliquity", 45, "", "", "Flat-Nose (No cap)", 15.0, "32,600\u00b1200", "1049", "79", "D", ""),
    ("I", "p.5", "60\u00b0 Obliquity", 60, "0.20", '0".6', "M79", 15.0, "34;700\u00b1300", "999", "110", "E", ""),
    ("I", "p.5", "60\u00b0 Obliquity", 60, "0.5", '1".5', "M79", 15.0, ">50;000", ">2274", ">120", "X", ""),
    ("I", "p.5", "60\u00b0 Obliquity", 60, "", "", "Flat-Nose (No cap)", 15.0, "31,000\u00b1500", "1411", "75", "D", ""),
    ("I", "p.5", "Deck Structure: 3/8\", 1\".5 and 1/4\" STS plates spaced 2 feet apart in the order named at 30\u00b0 obliquity.", 30, ".70", "2.10", "M79", 15.0, "36[,|;]400", "1130", "82", "E",
     "Spaced three-plate structure, not a single plate: e/d and gauge are the structure's printed totals. Thousands separator doubtful: a faint speck sits above the comma, where a semicolon's dot would be."),
    ("I", "p.5", "Deck Structure: 3/8\", 1\".5 and 1/4\" STS plates spaced 2 feet apart in the order named at 30\u00b0 obliquity.", 30, "", "", "Flat-Nose (No cap)", 15.0, "28,400", "880", "64", "D",
     "Spaced three-plate structure, not a single plate."),
    # Table II, report p.6 (PDF p.13): "Summary of Results Reported in Reference (1)"
    ("II", "p.6", "0\u00b0 Obliquity", 0, "0.24", '0".73', "M79", 15.0, "37[;|,]100\u00b1200", "589", "99", "E", "Table II reprints results of the report's Reference (1). Thousands separator doubtful: only a faint speck above the comma."),
    ("II", "p.6", "0\u00b0 Obliquity", 0, "", "", "11-lb.Flat-nose", 11.0, "35,800\u00b1400", "663", "91", "D", "Table II reprints results of the report's Reference (1)."),
    ("II", "p.6", "0\u00b0 Obliquity", 0, "0.45", '1".36', "M79", 15.0, "46,000\u00b1400", "996", "115", "E", "Table II reprints results of the report's Reference (1)."),
    ("II", "p.6", "0\u00b0 Obliquity", 0, "", "", "11-lb.Flat-Nose", 11.0, "30,500\u00b1300", "771", "76", "D", "Table II reprints results of the report's Reference (1)."),
    ("II", "p.6", "0\u00b0 Obliquity", 0, "", "", "15-lb.Flat-Nose", 15.0, "26,600\u00b1300", "576", "67", "D", "Table II reprints results of the report's Reference (1)."),
    ("II", "p.6", "30\u00b0 Obliquity", 30, "0.45", '1".36', "M79", 15.0, "40[;|,]900\u00b1300", "1023", "102", "E", "Table II reprints results of the report's Reference (1). Thousands separator doubtful: only a faint speck above the comma; the 9 is faint."),
    ("II", "p.6", "30\u00b0 Obliquity", 30, "", "", "11-lb.Flat-Nose", 11.0, "31,000\u00b1300", "905", "78", "D", "Table II reprints results of the report's Reference (1)."),
    ("II", "p.6", "60\u00b0 Obliquity", 60, "0.24", '0".73', "M79", 15.0, "43;600\u00b1400", "1384", "133", "E", "Table II reprints results of the report's Reference (1)."),
    ("II", "p.6", "60\u00b0 Obliquity", 60, "", "", "11-lb.Flat-Nose", 11.0, "20,300\u00b1300", "644", "62", "D", "Table II reprints results of the report's Reference (1)."),
]

PDF_PAGE = {"p.4": 11, "p.5": 12, "p.6": 13}


def parse_num(s):
    for mark in ("[;|,]", "[,|;]"):
        s = s.replace(mark, "")
    s = s.replace(",", "").replace(";", "").replace(">", "").strip().rstrip(".")
    if "\u00b1" in s:
        a, b = s.split("\u00b1")
        return float(a), float(b)
    return float(s), None


def f_sketch(e_d, theta):
    return 6.0 * (e_d - 0.45) * (theta ** 2 + 2000.0) + 40000.0


def vl_from_f(F, e, m, theta):
    return F * math.sqrt(e) * D_IN / (41.57 * math.sqrt(m) * math.cos(math.radians(theta)))


COLS = ["source_id", "table", "page_or_table", "obliquity_heading_as_printed", "obliquity_deg_from_normal",
        "e_over_d_as_printed", "plate_gauge_as_printed", "DERIVED_e_over_d", "DERIVED_plate_gauge_in",
        "projectile_as_printed", "projectile_diameter_in", "projectile_weight_lb", "F_as_printed", "F_value", "F_plus_minus",
        "VL_fps_as_printed", "pct_sk78841_as_printed", "proj_cond_as_printed", "measured_limit_type",
        "check_VL_from_F_at_gauge", "check_VL_minus_printed", "check_pct_from_F", "check_pct_minus_printed",
        "legibility_note", "url", "archive_url"]


def build(out_dir):
    m79, flat = [], []
    last_ed, last_gauge = None, None
    for r in ROWS:
        (table, page, heading, th, ed, gauge, proj, m, F_pr, VL_pr, pct_pr, cond, note) = r
        if ed:
            last_ed, last_gauge = ed, gauge
        ed_use = float(last_ed)
        g_use = float(last_gauge.replace('"', ''))
        F, pm = parse_num(F_pr)
        bound = F_pr.strip().startswith(">")
        vl = vl_from_f(F, g_use, m, th)
        vl_pr = parse_num(VL_pr)[0]
        pct = 100.0 * F / f_sketch(ed_use, th)
        pct_pr_v = parse_num(pct_pr)[0]
        row = {
            "source_id": SOURCE_ID, "table": table,
            "page_or_table": "Table %s, report %s (PDF p.%d)" % (table, page, PDF_PAGE[page]),
            "obliquity_heading_as_printed": heading, "obliquity_deg_from_normal": th,
            "e_over_d_as_printed": ed, "plate_gauge_as_printed": gauge,
            "DERIVED_e_over_d": last_ed, "DERIVED_plate_gauge_in": "%g" % g_use,
            "projectile_as_printed": proj, "projectile_diameter_in": "3", "projectile_weight_lb": "%g" % m,
            "F_as_printed": F_pr, "F_value": "%d" % F, "F_plus_minus": "" if pm is None else "%d" % pm,
            "VL_fps_as_printed": VL_pr, "pct_sk78841_as_printed": pct_pr, "proj_cond_as_printed": cond,
            "measured_limit_type": "lower bound (printed '>')" if bound else ("limit" if pm is not None else "limit (no \u00b1 printed)"),
            "check_VL_from_F_at_gauge": "%.1f" % vl, "check_VL_minus_printed": "%.1f" % (vl - vl_pr),
            "check_pct_from_F": "%.2f" % pct, "check_pct_minus_printed": "%.2f" % (pct - pct_pr_v),
            "legibility_note": note, "url": URL, "archive_url": ARCHIVE_URL,
        }
        (m79 if proj == "M79" else flat).append(row)
    p1 = os.path.join(out_dir, "npg_12-44_tables1-2_3in_m79_vs_homogeneous.csv")
    p2 = os.path.join(out_dir, "npg_12-44_tables1-2_3in_flatnose_vs_homogeneous.csv")
    for p, rows in ((p1, m79), (p2, flat)):
        with open(p, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=COLS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    return (p1, m79), (p2, flat)


if __name__ == "__main__":
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Docs", "test_validation_data")
    for p, rows in build(out_dir):
        print(p, len(rows), "rows")
        for r in rows:
            print("  ", r["table"], r["obliquity_deg_from_normal"], r["DERIVED_e_over_d"], r["DERIVED_plate_gauge_in"], r["projectile_as_printed"][:28].ljust(28), r["F_as_printed"].ljust(12), r["VL_fps_as_printed"].ljust(6), r["check_VL_from_F_at_gauge"].rjust(7), r["check_VL_minus_printed"].rjust(6), "|", r["pct_sk78841_as_printed"].ljust(5), r["check_pct_from_F"], r["check_pct_minus_printed"])
