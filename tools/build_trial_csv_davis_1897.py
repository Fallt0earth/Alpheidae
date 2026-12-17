#!/usr/bin/env python3
"""Build davis_1897_us_face_hardened_uncapped_spread1.csv.

Source: Ensign Cleland Davis, USN, "On the Perforation of Face-Hardened Armor",
Proceedings of the United States Naval Institute, Vol. XXIII, No. 2 (1897), article
pp. 283-299, followed by unnumbered table pages. This file holds the FIRST spread of the
table "Experiments on Face-Hardened Armor in the United States" (two facing pages,
SIM copy leaves 98-99 / Google copy PDF pp. 102-103) - 36 rows. The later spreads
("... Continued", "Capped Projectiles against Face-Hardened Armor" and its continuation,
and "Results of Recent Experiments with Krupp Face-Hardened Armor") are NOT transcribed.

Every printed cell is a typed literal as read. Ditto marks are kept as the double-quote
character. '?' = digit not legible in either copy; [a|b] = two readings, neither chosen: the
numeric column is left blank for both. Okun's transcription (NavWeaps apShellVsArmor.php) is carried in
separate okun_* columns for the row-by-row comparison; it is never used to fill a cell.

Standard library only.  Usage: python3 build_trial_csv_davis_1897.py [out_dir]
"""
import csv
import math
import os
import re
import sys

SOURCE_ID = "DAVIS_1897_USNIP_23_2"
URL = "https://archive.org/details/sim_united-states-naval-institute-proceedings_1897_23_2"
ARCHIVE_URL = "https://archive.org/details/proceedingsunit41instgoog"
OKUN_URL = "https://www.navweaps.com/index_nathan/apShellVsArmor.php"
OKUN_COPY = "Copyright Nathan Okun; reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps"
OKUN_SCOPE = ("Davis's printed cells are public domain (published 1897). The okun_* and check_*_from_okun columns, and any Okun "
              "value quoted in legibility_note, are from Okun's table on NavWeaps (" + OKUN_URL + ").")
PAGE = "Table 'Experiments on Face-Hardened Armor in the United States', first spread (left page: SIM leaf 98 / Google PDF p.102; right page: SIM leaf 99 / Google PDF p.103)"

# (row, maker_kind, date, place, length, width, thickness, shape, cal, wt, vel_as_read, vel_used,
#  impact_no_as_read, kind_of_projectile, penetration, effect_on_projectile, effects_on_plate,
#  okun_row, legibility_note)
D = '"'
ROWS = [
    (1, 'Carnegie, nickel steel. (Mass. 8" B. L. R. Barbette)', "April 2, '94.", "Indian Head.", "21' 8\" .5", "5' 3\" .5", '6"', "Curved rad., 9' 7\"", '6"', "100", "2110", 2110,
     "1", "Carpenter special.", '18" into backing.', "Broke up.", "Uncracked.", 9, "Vel. read in the Google copy; in the 400-ppi copy it is in the gutter."),
    (2, D + " " + D + " " + D, D, D, "No. 6", "without", "b'ki'g.", "...............", '6"', "100", "2000", 2000,
     "2", D, "Through.", D, "No cracks, one fragment of shell fell through hole.", 10,
     "The three dimension cells of this line read across as 'No. 6 without b'ki'g.' Vel. read 2000 in the Google copy (Okun 2030)."),
    (3, D + " " + D + " " + D, D, D, "7", D, D, "...............", '6"', "100", "1800", 1800,
     "3", D, '4" Estimated.', D, "One through crack.", 11, ""),
    (4, 'Bethlehem, nickel steel. (Mass. 18" B. L. R. Barbette)', "June 12, '94.", D, "22' 1\"", "7' 7\"", '17"', "Curved rad., 15' 10\"", '12"', "850", "18[5|3]8", None,
     "1", D, '15" ' + D, D, "One fine crack to edge.", 116,
     "Third Vel. digit is an old-style 5 or 3 (both descend); reads 5 in the Google copy, gutter in the other. Okun 1838."),
    (5, 'Carnegie, nickel steel. (Mass. 8" B. L. R. Barbette)', "May 10, '94.", D, "21' 8\"", "5' 3\" .5", '6"', D + " 8' 9\"", '6"', "100", "1800", 1800,
     "1", D, '2" .7', D, "Uncracked.", 12, ""),
    (6, D + " " + D + " " + D, "Oct. 2, '94.", D, "21' 8\"", "5' 3\" .5", '6"', D + " " + D, '6"', "100", "2000", 2000,
     "2", D, '4"', D, D, 13, ""),
    (7, D + " " + D + " " + D, D, D, "21' 8\"", "5' 3\" .5", '6"', D + " " + D, '6"', "100", "2000", 2000,
     "3", D, '4" .5', D, "Uncracked, back bulge broken out.", 14, ""),
    (8, D + " " + D + " " + D, D, D, "21' 8\"", "5' 3\" .5", '6"', D + " " + D, '6"', "100", "1800", 1800,
     "4", "Wheeler-Sterling special.", '4"', D, "Uncracked.", 15, ""),
    (9, D + " " + D + " " + D, D, D, "21' 8\" .5", "5' 3\" .5", '6"', D + " " + D, '6"', "100", "2100", 2100,
     "1", "Wheeler-Sterling special.", "Through.", D, "Old cracks opened.", 16, ""),
    (10, "Bethlehem, nickel steel. (Maine's turret)", D, D, "15' 2\"", "5' 3\" .75", '8"', D + " 11' 9\"", '8"', "250", "2004", 2004,
     "1", "St. Chamond.", '2" into backing.', D, "Cracked into four pieces.", None,
     "No row of Okun's Harvey tables matches this impact (St. Chamond, 8-in 250 lb, 2004 f.s., 8-in Bethlehem plate)."),
    (11, "Carnegie, nickel steel. (Oregon's 13\" B. L. R. Barbette)", "July 12, '94.", D, "13' 1\"", "8' 8\"", '17"', D + " 15' 10\"", '12"', "850", "1858", 1858,
     "1", "Wheeler-Sterling.", "Through all.", "Point abraded.", "Uncracked.", 113,
     "Okun has two candidate rows (110: W-S. AP Shell, 113: W-S. AP, both 1858 CP); 113 taken."),
    (12, "Carnegie, nickel steel. (Oregon's 2d 13\" Barbette)", "Dec. 15, '94.", D, "12' 1\"", "8' 5\"", '17"', D, '12"', "850", "1858", 1858,
     "1", D + " " + D, '9" .5', "Broke up.", "Cracked through from each impact to upper edge.", 114, ""),
    (13, D + " " + D + " " + D, D, D, "12' 1\"", "8' 5\"", '17"', D, '12"', "850", "1858", 1858,
     "2", "Carpenter.", '9" .5', D, "Cracked through horizontally from No. 1 to lower edge.", 115, ""),
    (14, "Carnegie, nickel steel. (Experimental reforged)", "Feb. 24, '95.", D, '179"', '102"', '14"', "Flat.", '10"', "500", "1930", 1930,
     "1", D, '9" .5 Estimated.', "Head held in plate, remainder rebounded in fragments.", 'Flaked to diam. 24".', 93, ""),
    (15, D + " " + D + " ....", D, D, '179"', '102"', '14"', D, '12"', "850", "1858", 1858,
     "2", "Wheeler-Sterling.", "Through plate and backing.", 'Recovered whole, 1" of point gone.', "Slight flaking, hole smooth.", 94, ""),
    (16, D + " " + D + " ....", D, D, D, D, D, D, '12"', "850", "1858", 1858,
     "3", "Carpenter.", D + " " + D + " " + D, "Broke up", 'Diam. of hole 14" .5, plate cracked from top to bottom.', 95, ""),
    (17, D + " " + D + " ....", "Mar. 29, '95.", D, D, D, D, D, '12"', "850", "2037", 2037,
     "4", "Wheeler-Sterling.", D + " " + D + " " + D, D, "Shot hole clear and smooth.", 96, ""),
    (18, D + " " + D + " ....", "April 1, '95.", D, D, D, D, D, '12"', "850", "2000", 2000,
     "5", D + " " + D, D + " " + D + " " + D, D, "Cracked through.", 97, ""),
    (19, "Carnegie, nickel steel. (Oregon's side)", "Oct. 8, '95.", D, '90\u215d"', '42"', '18" for 4\' to 8" at bot.', "Rectangular, tapered.", '12"', "845", "1926", 1926,
     "1", "Johnson solid steel, without cap.", '9" Estimated.', "Broke up, head of shot fused and imbedded in shot hole.", "Through cracks to top of impact, Nos. 1 and 2.", 118,
     "Davis prints the maker as Carnegie; Okun's row 118 gives Beth."),
    (20, "Bethlehem, nickel steel. (Oregon's 13\" turret, and Iowa's diagonal)", "May 13, '95.", D, "21' 8\"", "7' 2\"", '12" at top to 7" at bot.', "Plain rectangular, tapered.", '13"', "1100", "1810", 1810,
     "1", "Carpenter.", "Through plate and backing.", "Recovered entire.", 'Dished 2", cracked through.', 76, ""),
    (21, D + " " + D + " ....", D, D, D, D, D, D, '13"', "1100", "147[5|3]", None,
     "2", D, '9" Estimated.', "Broke up into large number of pieces, head welded in hole.", "Left end broke off, cracked, splashed and flaked.", 74,
     "Last Vel. digit reads 5 in the Google copy (old-style 5 and 3 look alike); Okun 1473."),
    (22, D + " " + D + " ....", D, D, D, D, D, D, '13"', "1100", "1650", 1650,
     "3", D, '8" ' + D, "Broke up.", "Left hand upper portion broken away, through cracks.", 75, ""),
    (23, "Bethlehem, nickel steel. (Mass. side)", "Sep. 23, '95.", D, "21' 8\"", "7' 2\"", '14" .4 at imp.', "Rect. tapered.", '13"', "1100", "1800", 1800,
     "1", D, "Through plate and backing.", "Fragments lodged in sand butt.", "Cracked from top to bottom.", 100, ""),
    (24, "", "", "", "", "", '14" .4 at imp.', D, '13"', "1100", "1800", 1800,
     "2", D, D + " " + D + " " + D, D + " " + D + " " + D, "", 101, ""),
    (25, 'Carnegie, nickel steel. (Experimental reforged.) Iowa\'s 8" B. L. R. Barbette', "April 27, '95.", D, "17' 3\"", "4' 8\"", '6"', "Unbacked, flat rectangular.", '6"', "100", "2100", 2100,
     "1", "Wheeler-Sterling.", "Point just through.", "Broke up.", "Uncracked.", 17, ""),
    (26, 'Carnegie, nickel steel. (Experimental reforged.) Iowa\'s 8" B. L. R. Barbette', "............", D, D, D, D, D, '6"', "100", "2100", 2100,
     "2", "Carpenter.", '4" Estimated.', "Broke up into small pieces, head remained in plate.", "Through crack to impact No. 1. Back bulge broken out and smashed into sand butt.", 18, ""),
    (27, "Carnegie, nickel steel. (Oregon's side, 2d half", "May 17, '95.", D, "........", "........", '18"', "Rect. tapered.", '13"', "1100", "194?", None,
     "1", "Wheeler-Sterling.", '10" to 12"', "Broke up, all pieces passing through backing, recovered in sand butt.",
     "Probably gave way before penetration was complete, right hand portion of plate and backing completely wrecked, all armor bolts displaced.", 73,
     "Last Vel. digit illegible in both copies (Okun 1942). Okun codes this impact CP / Thru; Davis prints 10\" to 12\" and 'probably gave way before penetration was complete'."),
    (28, "", "", "", "frag", "ment of at point", "plate of im", '16" thick pact.', '13"', "1100", "194?", None,
     "2", "Wheeler-Sterling, common shell.", '7" Estimated.', "Broke up in small pieces, welded in hole.", "This fragment broke into four pieces, separated from backing, and thrown to ground.", 106,
     "The four dimension/shape cells read across as 'fragment of plate 16\" thick at point of impact.' Last Vel. digit illegible in both copies (Okun 1942)."),
    (29, "Carnegie, nickel steel. (Comparative test of two plates similar to competition test, plate sent to Russia)", "May 25, '95.", D, "8'", "5'", '10"', "Flat rectangular.", '8"', "251", "1[9|5]50", None,
     "1", "Holtzer.", '6" .5 ' + D, "Broke up, head fused into impact.", "Right hand plate flaked and dished, cracked from impact to top.", 67,
     "Second Vel. digit blurred in both copies (9 or 5); Okun 1950."),
    (30, "", "", "", "Left", "hand", "Frag", "ment.", '8"', "251", "2080", 2080,
     "2", "Wheeler-Sterling.", '7" .25 ' + D, "Broke up into small pieces, head welded into impact.", "Through crack to left edge, flaked.", 68,
     "The dimension/shape cells read across as 'Left hand Fragment.' Vel. blurred; read 2080 in the Google copy (Okun 2080)."),
    (31, "", "", "", "", "", "", "", '8"', "250", "2064", 2064,
     "3", "Carpenter.", '7" .25 ' + D, "Broke up, head welded into plate.", "Left hand plate, through crack to bottom.", 69,
     "Vel. blurred; read 2064 in the Google copy (Okun 2064)."),
    (32, "Carnegie, nickel steel. Iowa's side armor, also of simplified and shorter bolts and section of framing representing Iowa's side.", "Sept. 4, '95.", D, "16' 0\"", "7' 5\u215c\"", '14"', "Flat tapered.", '12"', "850", "1800", 1800,
     "1", "Wheeler-Sterling.", '17" Point through plate.', "Broke up below bourrelet.", "Through cracked from top to bottom through impact, other cracks not through.", 98, ""),
    (33, "Carnegie, nickel steel. (Iowa's side armor)", "Sept. 17, '95.", D, D, D, D, D, '13"', "1100", "1800", 1800,
     "?", D + " " + D, "Through plate and backing.", "Point fused, but projectile otherwise entire.", "Uncracked.", 99, "Impact number not legible (gutter)."),
    (34, "Carnegie, nickel steel. (Iowa's 8\" turret)", "Feb. 12, '96.", D, "19' 2\"", "4' 8\"", '7"', "Curved.", '6"', "100", "2100", 2100,
     "3?", D + " " + D, '3" .75', "Broke up, head welded in plate.", "Through crack in left side of plate, splashed and flaked.", 40,
     "Projectile kind is a ditto of Wheeler-Sterling and Wt. is 100 on this line. Okun gives 3.75 to a Johnson 103-lb shot (his row 38) and 5.4 to the W-S 100-lb (row 40): the penetrations of rows 34 and 36 here are swapped against Okun's projectiles."),
    (35, "", "", "", "", "", "", "", '6"', "103", "????", None,
     "4", "Johnson solid steel, without cap.", '4" .5 Estimated.', D + " " + D + " " + D, "Practically same effect as in previous round.", 39,
     "Vel. illegible in both copies (gutter; Okun 2100)."),
    (36, "", "", "", "", "", "", "", '6"', "103", "????", None,
     "5", D + " " + D, '5\u215c"', D + " " + D + " " + D, "Further through cracks, flaked.", 38,
     "Vel. illegible in both copies (gutter; Okun 2100). See row 34 on the pairing with Okun's rows 38/40."),
]

# Okun's rows as he prints them (NavWeaps apShellVsArmor.php, read 17 Dec 2026), for the comparison columns only.
OKUN = {
    9: ("Carp. Special", 6, 100, 2110, "PP", "Thru"), 10: ("Carp. Special", 6, 100, 2030, "PP", "Thru"),
    11: ("Carp. Special", 6, 100, 1800, "IP", "4"), 12: ("Carp. Special", 6, 100, 1800, "IP", "2.7"),
    13: ("Carp. Special", 6, 100, 2000, "IP", "4"), 14: ("Carp. Special", 6, 100, 2000, "IP", "4.5"),
    15: ("W-S. Special", 6, 100, 1800, "IP", "4"), 16: ("W-S. Special", 6, 100, 2100, "Hole", "Thru"),
    17: ("W-S. AP", 6, 100, 2100, "PP", "Thru"), 18: ("Carp. AP", 6, 100, 2100, "IP", "4"),
    38: ("John. AP Shot", 6, 103, 2100, "IP", "3.75"), 39: ("John. AP Shot", 6, 103, 2100, "IP", "~4.5"),
    40: ("W-S. AP", 6, 100, 2100, "IP", "5.4"),
    67: ("Holt. AP", 8, 251, 1950, "IP", "~6.5"), 68: ("W-S. AP", 8, 251, 2080, "IP", "~7.3"),
    69: ("Carp. AP", 8, 250, 2064, "IP", "~7.3"), 73: ("W-S. AP", 13, 1100, 1942, "CP", "Thru"),
    74: ("Carp. AP", 13, 1100, 1473, "IP", "~9"), 75: ("Carp. AP", 13, 1100, 1650, "IP", "~8"),
    76: ("Carp. AP", 13, 1100, 1810, "CP", "Thru"), 93: ("Carp. AP", 10, 500, 1930, "IP", "~9.5"),
    94: ("W-S. AP", 12, 850, 1858, "CP", "Thru"), 95: ("Carp. AP", 12, 850, 1858, "CP", "Thru"),
    96: ("W-S. AP", 12, 850, 2037, "CP", "Thru"), 97: ("W-S. AP", 12, 850, 2000, "CP", "Thru"),
    98: ("W-S. AP", 12, 850, 1800, "Hole", "17"), 99: ("W-S. AP", 13, 1100, 1800, "CP", "Thru"),
    100: ("Carp. AP", 13, 1100, 1800, "CP", "Thru"), 101: ("Carp. AP", 13, 1100, 1800, "CP", "Thru"),
    106: ("W-S. Common", 13, 1100, 1942, "IP", "~7"), 113: ("W-S. AP", 12, 850, 1858, "CP", "Thru"),
    114: ("W-S. AP", 12, 850, 1858, "IP", "9.5"), 115: ("Carp. AP", 12, 850, 1858, "IP", "9.5"),
    116: ("Carp. AP", 12, 850, 1838, "IP", "15"), 118: ("John. AP Shot", 12, 845, 1926, "IP", "~9"),
}

COLS = ["source_id", "page_or_table", "row_on_page", "maker_and_kind_of_metal_as_printed", "date_of_trial_as_printed",
        "place_of_trial_as_printed", "length_as_printed", "width_as_printed", "thickness_as_printed", "shape_as_printed",
        "projectile_cal_as_printed", "projectile_wt_lb_as_printed", "velocity_fs_as_read", "striking_velocity_fps",
        "impact_no_as_read", "kind_of_projectile_as_printed", "penetration_as_printed", "effect_on_projectile_as_printed",
        "effects_on_plate_as_printed", "obliquity_deg_from_normal", "legibility_note",
        "okun_row_no", "okun_projectile", "okun_wt_lb", "okun_velocity_fps", "okun_pen_type", "okun_depth",
        "check_wt_differs_from_okun", "check_velocity_differs_from_okun", "url", "archive_url", "copyright", "copyright_scope"]


def build(out_dir):
    path = os.path.join(out_dir, "davis_1897_us_face_hardened_uncapped_spread1.csv")
    out = []
    for r in ROWS:
        (row, mk, date, place, ln, wd, th, shp, cal, wt, vread, vused, imp, kind, pen, eproj, eplate, okr, note) = r
        ok = OKUN.get(okr) if okr else None
        wdiff = vdiff = ""
        if ok:
            wdiff = "no" if float(wt) == float(ok[2]) else "yes (%s / %s)" % (wt, ok[2])
            if vused is None:
                alts = [vread.replace(m.group(0), x) for m in [re.search(r"\[([0-9])\|([0-9])\]", vread)] if m for x in m.groups()]
                if alts:
                    which = [i for i, a in enumerate(alts) if a == str(ok[3])]
                    tail = ("; Okun's value is the %s reading" % ("first" if which[0] == 0 else "second")) if which else "; Okun's value is neither reading"
                else:
                    tail = ""
                vdiff = "not settled (as read %s / Okun %s%s)" % (vread, ok[3], tail)
            else:
                vdiff = "no" if vused == ok[3] else "yes (%s / %s)" % (vread, ok[3])
        out.append({
            "source_id": SOURCE_ID, "page_or_table": PAGE, "row_on_page": row,
            "maker_and_kind_of_metal_as_printed": mk, "date_of_trial_as_printed": date, "place_of_trial_as_printed": place,
            "length_as_printed": ln, "width_as_printed": wd, "thickness_as_printed": th, "shape_as_printed": shp,
            "projectile_cal_as_printed": cal, "projectile_wt_lb_as_printed": wt, "velocity_fs_as_read": vread,
            "striking_velocity_fps": "" if vused is None else vused, "impact_no_as_read": imp,
            "kind_of_projectile_as_printed": kind, "penetration_as_printed": pen,
            "effect_on_projectile_as_printed": eproj, "effects_on_plate_as_printed": eplate,
            "obliquity_deg_from_normal": "0" if row != 0 else "", "legibility_note": note,
            "okun_row_no": "" if not ok else okr, "okun_projectile": "" if not ok else ok[0],
            "okun_wt_lb": "" if not ok else ok[2], "okun_velocity_fps": "" if not ok else ok[3],
            "okun_pen_type": "" if not ok else ok[4], "okun_depth": "" if not ok else ok[5],
            "check_wt_differs_from_okun": wdiff, "check_velocity_differs_from_okun": vdiff,
            "url": URL, "archive_url": ARCHIVE_URL,
            "copyright": OKUN_COPY if ok else "Public domain (published 1897)",
            "copyright_scope": OKUN_SCOPE if ok else "",
        })
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    return path, out


def davis_constant_check():
    """Okun's constants against the log-inverse constants Davis prints (p.292, p.298)."""
    unc = 0.75 * math.log10(1.0 / 0.000034661)   # V = a^1/2 e^3/4 / p^1/2 * 10^c  <=> Okun's uncapped form
    cap = 0.8 * math.log10(1.0 / 0.000085822)    # V = a^1/2 e^4/5 / p^1/2 * 10^c  <=> Okun's capped form
    return unc, cap


if __name__ == "__main__":
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Docs", "test_validation_data")
    p, rows = build(out_dir)
    print(p, len(rows), "rows")
    for r in rows:
        print(r["row_on_page"], r["projectile_wt_lb_as_printed"], r["velocity_fs_as_read"], "| okun", r["okun_row_no"], r["okun_wt_lb"], r["okun_velocity_fps"], "| w", r["check_wt_differs_from_okun"], "| v", r["check_velocity_differs_from_okun"])
    u, c = davis_constant_check()
    print("uncapped constant from Okun's K: %.5f (Davis prints 3.34512)" % u)
    print("capped constant from Okun's K:   %.5f (Davis prints 3.25312)" % c)
