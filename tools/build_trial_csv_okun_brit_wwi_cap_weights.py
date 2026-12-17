#!/usr/bin/env python3
"""Build okun_british_wwi_apc_cap_windscreen_weights.csv from Okun's NavWeaps RTF
"BRITISH WWI-ERA APC SHELL AP CAP & WINDSCREEN WEIGHTS" (transcribed by Nathan Okun, 8/25/2018),
which he says is taken from a page in TNA ADM 186/169 (document title unknown) and from
C.B. 01303, "Final Report of the President, Projectile Committee, 1917".

One row per Mark and maker, as the table stands, with its footnote markers. Every printed
value is a typed literal; check_* and DERIVED_* columns are computed here.
Okun's footnote *** says the cap / windscreen split is his estimate (windscreen to the nearest
0.5 % of total weight); the COMBINED weight is the documentary figure.
Standard library only.  Usage: python3 build_trial_csv_okun_brit_wwi_cap_weights.py [out_dir]
"""
import csv
import os
import sys

URL = "https://www.navweaps.com/index_nathan/British%20WWI%20APC%20Cap%20Weights.rtf"
COPYRIGHT = "Copyright Nathan Okun; reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps"

# Column headings as printed: (diameter heading, mark heading, projectile weight as printed)
COLUMNS = [
    ('15"', "IA", "1920"), ('15"', "IIIA*", "1910"),
    ('14"**', "IA", "1586"), ('14"**', "IIIA*", "1595"),
    ('13.5"(Heavy)', "IA", "1400"), ('13.5"(Heavy)', "IIIA*", "1410"),
    ('13.5"(Light)', "IIA", "1286.5"), ('13.5"(Light)', "IVA*", "1257"),
    ('12"', "VI", "850"), ('12"', "VIA****", "859.7"), ('12"', "VIIA*", "854"),
]
# Per maker: combined weight and "% CAP/WS***" for each column, in column order; "N/A" and "" as printed.
MAKERS = {
    "HADFIELD": (["145", "213.5", "118.5", "N/A", "78.8", "148", "49", "147", "73", "34.8", "98"],
                 ["6.6/1", "8.7/2.5", "6.5/1", "", "4.6/1", "8/2.5", "3.8/0", "9.2/2.5", "8.6/0", "4/0", "9/3"]),
    "FIRTH": (["158.5", "201.8", "N/A", "N/A", "75.6", "155.5", "52.7", "152.7", "78.8", "30", "N/A"],
              ["7.3/1", "8.1/2.5", "", "", "4.4/1", "8.5/2.5", "3.1/1", "9.6/2.5", "9.3/0", "2.5/1", ""]),
    "VICKERS": (["158.5", "221.8", "N/A", "N/A", "88.5", "153.8", "42.3", "155", "78", "29.7", "106.7"],
                ["7.3/1", "9.1/2.5", "", "", "5.3/1", "8.4/2.5", "2.3/1", "9.8/2.5", "9.2/0", "2.4/1", "9.5/3"]),
    "E.O.C.": (["159", "233.5", "127", "177.5", "77", "167.8", "46.7", "167", "N/A", "30", "107.7"],
               ["7.3/1", "9.7/2.5", "8/1", "8.6/2.5", "4.5/1", "9.4/2.5", "2.6/1", "10.8/2.5", "", "2.5/1", "9.6/3"]),
    "CAMMEL LAIRD": (["N/A", "228.5", "N/A", "N/A", "88.5", "171.5", "41.8", "150", "81.5", "35", "98.7"],
                     ["", "12/0", "", "", "6.3/0", "12.1/0", "3.2/0", "11.9/0", "9.6/0", "4.1/0", "11.6/0"]),
}
FOOTNOTES = {
    "*": "Greenboy Post-Jutland Shell (the 1920s 15\" Mark VA APC shell was an improved version of this).",
    "**": "HMS CANADA only.  Later 14\" Mark IB and VIIIB APC projectiles were totally new post-1930 designs.",
    "***": "Windscreen percentages use C.B. 01303 and other projectile pictures/diagrams (such as similar WWI-era US Navy AP shells) to estimate it and thus also the AP Cap percentage.  Windscreen percent estimate is to the nearest 0.5% of total projectile weight, so this is also true of AP Cap.",
    "****": "Note that this shell had a totally redesigned, lighter-weight AP Cap and, finally, a Windscreen, compared to the previous, very blunt, heavy-AP-Cap-only Mark VI APC high-drag nose (this varied with manufacturer).",
}

COLS = ["source_id", "page_or_table", "shell_diameter_heading_as_printed", "mark_as_printed", "maker_as_printed",
        "projectile_weight_lb_as_printed", "combined_cap_and_windscreen_wt_lb_as_printed", "pct_cap_ws_as_printed",
        "DERIVED_body_weight_lb", "DERIVED_pct_combined_of_total", "check_pct_cap_plus_ws", "check_pct_difference",
        "footnotes_applying", "url", "archive_url", "copyright"]


def footnotes_for(*labels):
    out = []
    for lab in labels:
        stars = len(lab) - len(lab.rstrip("*"))
        if stars:
            out.append(FOOTNOTES["*" * stars])
    return " | ".join(out)


def build(out_dir):
    rows = []
    for maker, (wts, pcts) in MAKERS.items():
        for (diam, mark, tot), wt, pct in zip(COLUMNS, wts, pcts):
            d_body = d_pct = chk = diff = ""
            if wt not in ("N/A", ""):
                d_body = "%.1f" % (float(tot) - float(wt))
                d_pct = "%.2f" % (100.0 * float(wt) / float(tot))
                if pct:
                    a, b = pct.split("/")
                    chk = "%.1f" % (float(a) + float(b))
                    diff = "%.2f" % (100.0 * float(wt) / float(tot) - float(a) - float(b))
            rows.append({
                "source_id": "OKUN_BRIT_WWI_CAP_WT_2018", "page_or_table": "the single table of the RTF",
                "shell_diameter_heading_as_printed": diam, "mark_as_printed": mark, "maker_as_printed": maker,
                "projectile_weight_lb_as_printed": tot, "combined_cap_and_windscreen_wt_lb_as_printed": wt,
                "pct_cap_ws_as_printed": pct, "DERIVED_body_weight_lb": d_body,
                "DERIVED_pct_combined_of_total": d_pct, "check_pct_cap_plus_ws": chk, "check_pct_difference": diff,
                "footnotes_applying": footnotes_for(diam, mark, "***" if pct else ""),
                "url": URL, "archive_url": "", "copyright": COPYRIGHT,
            })
    path = os.path.join(out_dir, "okun_british_wwi_apc_cap_windscreen_weights.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path, rows


if __name__ == "__main__":
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Docs", "test_validation_data")
    p, rows = build(out_dir)
    print(p, len(rows), "rows")
    for r in rows:
        if r["check_pct_difference"]:
            print(r["maker_as_printed"].ljust(13), r["shell_diameter_heading_as_printed"].ljust(14), r["mark_as_printed"].ljust(8), r["projectile_weight_lb_as_printed"].rjust(7), r["combined_cap_and_windscreen_wt_lb_as_printed"].rjust(6), r["pct_cap_ws_as_printed"].ljust(8), r["DERIVED_pct_combined_of_total"], r["check_pct_cap_plus_ws"], r["check_pct_difference"], "body", r["DERIVED_body_weight_lb"])
