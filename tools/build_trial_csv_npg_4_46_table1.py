#!/usr/bin/env python3
"""Build npg_4-46_table1_projectile_data_selected.csv: selected rows of TABLE I "PROJECTILE DATA",
NPG Report No. 4-46 (1 April 1946), "Ballistic Summary - Part II. The Scale Effect and the Ogive Effect"
(DTIC AD0310002, 63 pp.; archive.org mirror of the DTIC copy), PDF pp.26-27.

Rows selected for the research request: the 3-in projectiles of NPG 2-46 Table I and of NPG 6-44 / 12-44
(P1 item 3), and every US AP / Special Common shell that P5.7 and P6.1 ask body weights for.
The table defines (p.27): % Cap = Weight of Cap or Hood / Total Weight x 100; % WS = Weight of
Windshield / Total Weight x 100.  FACEHARD's body weight (total less cap less windscreen) is therefore
DERIVED as Mass x (1 - %Cap/100 - %WS/100), only where all three cells are read without doubt.

Cells are typed literals as read from a 1-bit scan: [a|b] = two readings (first used), '?' = unreadable.
Standard library only.  Usage: python3 build_trial_csv_npg_4_46_table1.py [out_dir]
"""
import csv
import os
import sys

URL = "https://apps.dtic.mil/sti/pdfs/AD0310002.pdf"
ARCHIVE_URL = "https://archive.org/download/DTIC_AD0310002/DTIC_AD0310002.pdf"

# (pdf_page, projectile, mfr, mass, pct_charge, pct_cap, pct_ws, cap_hardness, note)
ROWS = [
    (26, '3" Comm Mk 3-5', "AF", "13.0", "", "none", "none", "", "P1 item 3: projectile of NPG 2-46 Table I, first page."),
    (26, '3" Comm Mk 3-7', "A[F|?]", "13.0", "", "none", "none", "", "P1 item 3. Mfr. code damaged (second letter)."),
    (26, '3" AP Type A', "CS", "14.1", "1.4", "11.1", "none", "54 Rc", "P1 item 3: projectile of NPG 2-46 Table I, first page."),
    (26, '3" AP Type A-1', "BS", "14.1", "1.4", "11.3", "none", "", "P1 item 3."),
    (26, '3" AP M61 (Dw DA301)', "CS BS", "14.[6|8]", "", "14.3", "2.3", "47 Rc", "The projectile of NPG 6-44 (its photo captions print 14.99 lb and 14.2 lb for the lots fired)."),
    (26, '3" AP M62', "BS", "14.8", "", "13.9", "2.3", "53 Rc", ""),
    (26, '3" AP M62', "CHEV", "14.[8|6]", "", "13.9", "2.3", "58 Rc", ""),
    (26, '3" AP M79', "LT FA", "15.0", "none", "none", "none", "", "P1 item 3: the M79 shot's mass, printed."),
    (26, '6" Comm Mk 27-1', "BS", "105", "2.1", "4.0", "5.1", "", "P6.1: US 6-in Special Common Mk 27."),
    (26, '6" Comm Mk 27-2', "CS", "105", "-", "", "5.4", "", "Charge printed as a dash; the cap cell carries only a faint mark."),
    (26, '6" Comm Mk 27-3', "MS", "105", "2.1", "6.5", "5.1", "", ""),
    (26, '6" Comm Mk 27-4', "MS", "105", "2.1", "6.5", "5.1", "", ""),
    (26, '6" Comm Mk 27-5', "CS", "105", "2.4", "5.2", "5.5", "", ""),
    (26, '6" Comm Mk 27-6', "MS", "105", "2.1", "5.7", "5.0", "", "Faint print."),
    (26, '6" Comm Mk 27-7', "CS", "105", "2.1", "5.2", "5.1", "", "Faint print."),
    (26, '6" Comm Mk 27-8 (Dw DA607)', "BS", "105", "2.1", "4.0", "5.1", "", ""),
    (26, '6" AP Mk 35-1', "CS", "130", "1.5", "15.6", "2.2", "", "P6.1: US 6-in AP Mk 35. Faint print."),
    (26, '6" AP Mk 35-2', "MS", "130", "1.5", "10.0", "[2|3].5", "", "Faint print."),
    (26, '6" AP Mk 35-3', "BS", "130", "1.5", "19.1", "2.5", "", ""),
    (26, '6" AP Mk 35-4', "BS", "130", "1.5", "20.6", "2.5", "", "Faint print; a drawing number follows the name, not legible."),
    (26, '6" AP Mk 35-5', "MS", "130", "1.5", "20.0", "2.5", "53 Rc", "Faint print."),
    (26, '6" AP Mk 35-6', "CS", "130", "1.5", "19.8", "2.1", "", ""),
    (26, '6" AP Mk 35-7', "BS", "130", "1.5", "20.6", "2.5", "53 Rc", ""),
    (27, '8" AP Mk 19-1', "CS", "260", "1.4", "12.2", "4.6", "", "P5.7 / P6.1: US 8-in AP Mk 19."),
    (27, '8" AP Mk 19-2', "MS", "260", "1.4", "12.3", "4.5", "", ""),
    (27, '8" AP Mk 19-3', "BS", "260", "1.6", "16.[5|3]", "5.1", "", ""),
    (27, '8" AP Mk 19-4', "CS", "260", "1.4", "16.7", "[5|9].3", "", ""),
    (27, '8" AP Mk 19-5', "MS", "260", "1.4", "17.2", "[5|3].0", "", ""),
    (27, '8" AP Mk 19-6', "CS", "260", "1.4", "16.7", "[5|6].3", "", ""),
    (27, '8" AP Mk 21-1', "CS", "33[5|3]", "1.5", "17.[3|5]", "2.3", "53 Rc", "P5.7: US 8-in AP Mk 21 Mods 1-4 (Mods 1-3 printed)."),
    (27, '8" AP Mk 21-2', "BS", "335", "1.5", "17.0", "1.4", "53 Rc", ""),
    (27, '8" AP Mk 21-3', "C?", "335", "1.5", "17.3", "1.3", "53 Rc", "Mfr. code damaged."),
    (27, '12" AP Mk 15-6', "-", "870", "2.6", "[6|8].2", "0.6", "", "P6.1 'wanted first': US 12-in AP Mk 15 Mod 6 (870 lb)."),
    (27, '12" AP Mk 18-1', "CS", "1140", "1.5", "10.9", "1.2", "", "Cross-check with NPG 3-47 Table I (body 1002.3 lb)."),
    (27, '14" AP Mk 16-2', "MS", "1500", "1.5", "[8|6].5", "2.1", "", "P5.7: 14-in Mk 16 Mods 1-6 (Mods 2, 3, 4 printed)."),
    (27, '14" AP Mk 16-3', "BS", "1[8|5]00", "1.5", "[6|8].5", "2.1", "", "Mass glyph damaged."),
    (27, '14" AP Mk 16-4', "MS", "1500", "1.5", "10.0", "2.0", "", ""),
    (27, '14" AP Mk 16-7', "BS", "1500", "1.5", "10.1", "2.1", "", ""),
    (27, '14" AP Mk 16-8', "CS", "1500", "1.5", "10.2", "2.3", "", "Cross-check with NPG 3-47 Table I (body 1312.5 lb)."),
    (27, '14" AP Mk 16-9', "MS", "1[3|5]00", "1.5", "11.[6|8]", "2.4", "", "Mass glyph damaged."),
    (27, '14" AP Mk 16-10', "MS", "1500", "1.5", "12.2", "2.3", "", ""),
    (27, '16" AP Mk 5-4', "BS", "2240", "1.5", "10.6", "2.2", "", "P5.7 / P6.1: US 16-in AP Mk 5."),
    (27, '16" AP Mk 8-1', "CS", "2700", "1.5", "9.7", "1.[8|6]", "", "P5.7 / P6.1: US 16-in AP Mk 8 Mods 1-5."),
    (27, '16" AP Mk 8-2', "BS", "2700", "1.5", "7.6", "1.7", "", ""),
    (27, '16" AP Mk 8-3', "MS", "2700", "1.5", "11.0", "1.[8|6]", "", ""),
    (27, '16" AP Mk 8-4', "CS", "2700", "1.5", "9.8", "1.8", "", ""),
    (27, '16" AP Mk 8-5', "BS", "2700", "1.5", "9.3", "1.7", "", ""),
    (27, '16" AP Mk 8-6', "BS", "2700", "1.5", "11.6", "1.2", "", "Cross-check with NPG 3-47 Table I (body 2355.6 lb)."),
]

# Second, independent keying (a reader who did not see ROWS) and the reconciliation, cell by cell.
# Rule (as for NPG 2-46): both readings clear and equal -> kept; one clear and the other an ambiguous set that contains
# it -> the clear reading is used and the cell is flagged; anything else -> left unresolved as the union [a|b|...].
# Key: (projectile, field) -> (second keying as read, value used).  Fields not listed agreed exactly.
RECON = {
    ('3" Comm Mk 3-7', "mfr"): ("AF", "AF"),
    ('3" AP M62#CHEV', "mass"): ("14.[6|5]", "14.[8|6|5]"),
    ('6" Comm Mk 27-2', "cap"): ("-", "-"),
    ('6" AP Mk 35-2', "mass"): ("13?", "130"),
    ('6" AP Mk 35-2', "ws"): ("2.[3|5]", "[2|3].[5|3]"),
    ('6" AP Mk 35-5', "ws"): ("2.3", "2.[5|3]"),
    ('6" AP Mk 35-5', "hard"): ("5[3|7] Rc", "53 Rc"),
    ('6" AP Mk 35-7', "hard"): ("5[1|3] Rc", "53 Rc"),
    ('8" AP Mk 19-1', "mass"): ("[2|8]60", "260"),
    ('8" AP Mk 19-2', "mass"): ("[2|8]60", "260"),
    ('8" AP Mk 19-2', "chg"): ("1.[6|4]", "1.4"),
    ('8" AP Mk 19-2', "ws"): ("4.[8|5]", "4.5"),
    ('8" AP Mk 19-3', "mass"): ("[8|2]60", "260"),
    ('8" AP Mk 19-3', "chg"): ("1.[6|4]", "1.6"),
    ('8" AP Mk 19-3', "cap"): ("16.3", "16.3"),
    ('8" AP Mk 19-3', "ws"): ("[8|5].1", "5.1"),
    ('8" AP Mk 19-4', "ws"): ("[8|9].3", "[5|9|8].3"),
    ('8" AP Mk 19-5', "mass"): ("[2|8]60", "260"),
    ('8" AP Mk 19-5', "ws"): ("[9|8].0", "[5|3|9|8].0"),
    ('8" AP Mk 19-6', "mass"): ("[2|8]60", "260"),
    ('8" AP Mk 19-6', "cap"): ("1[8|6].7", "16.7"),
    ('8" AP Mk 19-6', "ws"): ("[6|8].3", "[5|6|8].3"),
    ('8" AP Mk 21-1', "mass"): ("33[3|5]", "33[5|3]"),
    ('8" AP Mk 21-1', "cap"): ("17.3", "17.3"),
    ('8" AP Mk 21-2', "mfr"): ("[B|M]S", "BS"),
    ('12" AP Mk 15-6', "mass"): ("[8|6]70", "870"),
    ('12" AP Mk 15-6', "chg"): ("2.[8|6]", "2.6"),
    ('12" AP Mk 15-6', "ws"): ("0.[6|8]", "0.6"),
    ('14" AP Mk 16-2', "mass"): ("1[5|8]00", "1500"),
    ('14" AP Mk 16-2', "cap"): ("8.5", "8.5"),
    ('14" AP Mk 16-7', "mass"): ("1[5|8]00", "1500"),
    ('14" AP Mk 16-8', "mass"): ("1[6|5]00", "1500"),
    ('14" AP Mk 16-9', "cap"): ("11.[8|6]", "11.[6|8]"),
    ('16" AP Mk 5-4', "cap"): ("10.[6|8]", "10.6"),
    ('16" AP Mk 8-1', "chg"): ("1.[5|8]", "1.5"),
    ('16" AP Mk 8-2', "cap"): ("7.[6|8]", "7.6"),
    ('16" AP Mk 8-4', "mass"): ("?700", "2700"),
    ('16" AP Mk 8-4', "cap"): ("9.[8|6]", "9.8"),
    ('16" AP Mk 8-4', "ws"): ("1.[8|6]", "1.8"),
}
FIELD_POS = {"mfr": 2, "mass": 3, "chg": 4, "cap": 5, "ws": 6, "hard": 7}


def reconciled_rows(rows=ROWS):
    out = []
    for r in rows:
        r = list(r)
        k0 = r[1] + ("#CHEV" if r[2] == "CHEV" else "")
        diffs = []
        for f, pos in FIELD_POS.items():
            hit = RECON.get((k0, f))
            if hit:
                second, used = hit
                diffs.append("%s: first keying %s, second keying %s -> %s" % (f, r[pos] or "(blank)", second, used))
                r[pos] = used
        r.append("; ".join(diffs))
        out.append(tuple(r))
    return out


# Body weights (total less cap less windscreen) that NPG Report 3-47 Table I gives (README of the bundle).
NPG_3_47 = {'12" AP Mk 18-1': 1002.3, '14" AP Mk 16-8': 1312.5, '16" AP Mk 8-6': 2355.6}

COLS = ["source_id", "page_or_table", "projectile_as_printed", "mfr_as_printed", "mass_lb_as_printed",
        "pct_charge_as_printed", "pct_cap_as_printed", "pct_ws_as_printed", "cap_hardness_as_printed",
        "DERIVED_body_weight_lb", "check_body_rests_on_one_clear_reading", "DERIVED_cap_plus_ws_lb", "check_npg_3_47_body_lb", "check_body_minus_npg_3_47_lb",
        "second_keying_differences", "legibility_note", "url", "archive_url"]


def clean(v):
    """A cell is usable for arithmetic only if read without doubt."""
    if v in ("none",):
        return 0.0
    if not v or "[" in v or "?" in v or v in ("-",):
        return None
    try:
        return float(v)
    except ValueError:
        return None


def build(out_dir, rows=None):
    rows = reconciled_rows() if rows is None else rows
    out = []
    for (pg, proj, mfr, mass, chg, cap, ws, hard, note, sk) in rows:
        m, c, w = clean(mass), clean(cap), clean(ws)
        body = cw = ""
        if m is not None and c is not None and w is not None and not (cap == "none" and ws == "none" and "M79" not in proj and "Comm Mk 3" not in proj):
            body = "%.1f" % (m * (1 - c / 100.0 - w / 100.0))
            cw = "%.1f" % (m * (c + w) / 100.0)
        k0 = proj + ("#CHEV" if mfr == "CHEV" else "")
        # An input rests on one clear reading when the two keyings differ and the value used is clear (it came from the
        # one reader who read it clearly; the other reader's ambiguous set contained it).
        weak = body and any(((k0, f) in RECON and clean(RECON[(k0, f)][1]) is not None) for f in ("mass", "cap", "ws"))
        ref = NPG_3_47.get(proj)
        out.append({
            "source_id": "NPG_4-46", "page_or_table": "Table I 'Projectile Data', PDF p.%d" % pg,
            "projectile_as_printed": proj, "mfr_as_printed": mfr, "mass_lb_as_printed": mass,
            "pct_charge_as_printed": chg, "pct_cap_as_printed": cap, "pct_ws_as_printed": ws,
            "cap_hardness_as_printed": hard, "DERIVED_body_weight_lb": body,
            "check_body_rests_on_one_clear_reading": ("yes" if weak else ("no" if body else "")),
            "DERIVED_cap_plus_ws_lb": cw,
            "check_npg_3_47_body_lb": "" if ref is None else ref,
            "check_body_minus_npg_3_47_lb": "" if (ref is None or not body) else "%.1f" % (float(body) - ref),
            "second_keying_differences": sk, "legibility_note": note, "url": URL, "archive_url": ARCHIVE_URL,
        })
    path = os.path.join(out_dir, "npg_4-46_table1_projectile_data_selected.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=COLS, lineterminator="\n")
        wr.writeheader()
        wr.writerows(out)
    return path, out


if __name__ == "__main__":
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Docs", "test_validation_data")
    p, rows = build(out_dir)
    print(p, len(rows), "rows")
    for r in rows:
        print(r["projectile_as_printed"].ljust(28), r["mass_lb_as_printed"].ljust(9), r["pct_cap_as_printed"].ljust(9), r["pct_ws_as_printed"].ljust(8), r["DERIVED_body_weight_lb"].rjust(8), r["check_body_minus_npg_3_47_lb"])
