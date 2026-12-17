#!/usr/bin/env python3
"""Build the NPG Report 6-44 CSVs (3-in Class "A" plate vs 3-in M61 AP, 20 degrees).

Source: U.S. Naval Proving Ground, Dahlgren, Report No. 6-44, "A Metallurgical
Investigation of the Uniformity of 3" Class "A" Armor Plate", 4 March 1944.
DTIC AD0309984 (59 pp.), read from the archive.org mirror of the DTIC copy.

Every printed value below is a typed literal, read by eye from the page images.
Nothing in ROWS / CAPTION_ONLY / LIMITS is computed. The check_* and DERIVED_*
columns are computed here and are never source data.

Standard library only.  Usage:  python3 build_trial_csv_npg_6_44.py [out_dir]
"""
import csv
import math
import os
import sys

SOURCE_ID = "NPG_6-44"
URL = "https://apps.dtic.mil/sti/pdfs/AD0309984.pdf"
ARCHIVE_URL = "https://archive.org/download/DTIC_AD0309984/309984.pdf"
PROJECTILE_AS_PRINTED = 'Beth. M61 (Group D); 3" M61 AP projectiles manufactured by Bethlehem Steel Co. (Beth. Dwg. No. DA-301)'
D_IN = 3.0

# Plate groups as headed in Appendix A, with what the photo caption of the plate prints.
PLATES = {
    "278": dict(header='Midvale No. 7226-2', mfr_no="7226-2", maker="Midvale",
                caption_photo="1048", caption_plate_desc='Midvale 3" Class A No. 7226-2',
                caption_projectile='Beth. 14.99 lb. 3" M61 capped AP projectiles at 20\u00b0 obliquity',
                weight="14.99", cap='capped', date="2-3 September 1943"),
    "209": dict(header='Carnegie-Illinois No. EE-630', mfr_no="EE630", maker="Carnegie-Illinois",
                caption_photo="1301", caption_plate_desc='Carn.-Ill. 3" Class "A" No. EE630',
                caption_projectile='Beth. 14.2 lb. 3" M61 capped AP projectiles at 20\u00b0 obliquity',
                weight="14.2", cap='capped', date="15-16 January 1943"),
    "275": dict(header='Carnegie-Illinois No. JJ256', mfr_no="JJ256", maker="Carnegie-Illinois",
                caption_photo="1060", caption_plate_desc='Carn.-Ill. 3" Class "A" No. JJ256',
                caption_projectile='Beth. 14.99 lb. 3" M61 AP projectiles at 20\u00b0 obliquity',
                weight="14.99", cap='', date="9-10 September 1943"),
    "290": dict(header='Carnegie-Illinois No. JJ256', mfr_no="JJ256", maker="Carnegie-Illinois",
                caption_photo="1076", caption_plate_desc='Carn.-Ill. 3" Class "A" No. JJ256',
                caption_projectile='Beth.14.99 lb. 3" M61 AP capped projectiles at 20\u00b0 obliquity',
                weight="14.99", cap='capped', date="17-18 September 1943"),
    "279": dict(header='Carnegie - Illinois No. JJ298', mfr_no="JJ298", maker="Carnegie-Illinois",
                caption_photo="1052", caption_plate_desc='Carn.-Ill. 3" Class A No. JJ298',
                caption_projectile='Beth. 14.99 lb. 3" M61 AP projectiles at 20\u00b0 obliquity',
                weight="14.99", cap='', date="3 September 1943"),
    "289": dict(header='Carnegie - Illinois No. JJ298', mfr_no="JJ298", maker="Carnegie-Illinois",
                caption_photo="1080", caption_plate_desc='Carn.-Ill. 3" Class A No. JJ298',
                caption_projectile='Beth. 14.99 lb. 3" M61 AP projectiles at 20\u00b0',
                weight="14.99", cap='', date="16 September 1943"),
    "280": dict(header='Carnegie-Illinois No. JJ654', mfr_no="JJ654", maker="Carnegie-Illinois",
                caption_photo="1066", caption_plate_desc='Carn.-Ill. 3" Class "A" No. JJ654',
                caption_projectile='Beth. 14.99 lb. 3" M61 capped AP projectiles at 20\u00b0 obliquity',
                weight="14.99", cap='capped', date="10 September 1943"),
    "288": dict(header='Carnegie-Illinois No. JJ654', mfr_no="JJ654", maker="Carnegie-Illinois",
                caption_photo="1084", caption_plate_desc='Carn.-Ill. 3" Class A No. JJ654',
                caption_projectile='Beth. 14.99 lb. 3" M61 capped AP projectiles at 20\u00b0 obliquity',
                weight="14.99", cap='capped', date="15-16 September 1943"),
}

# Appendix A, "Ballistic Results", report pp. 9-10 (PDF pp. 17-18), in printed order.
# Fields: page, row, plate (APL, the group's), plate_as_printed (blank where the cell is blank),
# bi_as_printed, e_as_printed, theta_as_printed, theta_deg, theta_min, sv_as_read, sv, pene, cond, pct,
# then the photo caption's printing of the same impact (None where the caption does not list it):
# (cap_bi, cap_e, cap_theta, cap_sv, cap_pct, cap_pene, cap_cond), then legibility note.
ROWS = [
    # ---- report p.9 (PDF p.17) ----
    ("p.9", 1, "278", "278", "1737 APL", '3".20', "20\u00b010'", 20, 10, "1777", 1777, "Inc.", "Eff.Base dent. Nose intact.", "103",
     ("1737", '3".20', "20\u00b010'", "1777", "103", "Inc.", "Eff. Bent. Heavy base dent. Nose intact."), ""),
    ("p.9", 2, "278", "278", "1738 APL", '3".20', "20\u00b020'", 20, 20, "1807", 1807, '1-3/4"', "Ineff. Shattered.", "104",
     ("1738", '3".20', "20\u00b020'", "1807", "104", "Inc.", "Ineff. Shattered."), ""),
    ("p.9", 3, "278", "278", "1739 APL", '3".20', "20\u00b010'", 20, 10, "1834", 1834, "Comp.", "Eff. Base dent. Nose intact.", "106",
     ("1739", '3".20', "20\u00b010'", "1843", "106", "Comp.", "Eff. Heavy base dent. Body scarred. Nose intact."),
     "[1834|1843]: Appendix A prints 1834 (clear), the photo caption prints 1843 (clear); both give 106 % (105.6 / 106.1), so the percentage does not settle it. 1834 used."),
    ("p.9", 4, "278", "278", "1736 APL", '3".20', "19\u00b030'", 19, 30, "1857", 1857, "Comp.", "Eff. Base dent. Nose intact.", "108",
     ("1736 APL", '3".20', "19\u00b030'", "1857", "108", "Comp.", "Eff. Base and body scarred. Nose intact."), ""),
    ("p.9", 5, "209", "209", "1211 APL", '3".22', "19\u00b045'", 19, 45, "1771", 1771, "Inc.", "Ineff.Shattered", "99",
     ("1211", '3".22', "19\u00b045'", "1771", "99", '7/8"', "Ineffective - Shattered."), ""),
    ("p.9", 6, "209", "", "1212 APL", '3".21', "19\u00b025'", 19, 25, "1874", 1874, "Inc.", "Ineff.Shattered", "106",
     ("1212", '3".21', "19\u00b025'", "1874", "106", '1-1/4"', "Ineffective - Shattered."), ""),
    ("p.9", 7, "209", "", "1210 APL", '3".23', "20\u00b010'", 20, 10, "1924", 1924, "Comp.", "Eff,Whole", "108",
     ("1210", '3".23', "20\u00b010'", "1924", "108", "Comp.", "Effective - Whole."), "Proj. Cond. printed with a comma after 'Eff' and a damaged W."),
    ("p.9", 8, "209", "", "1209 APL", '3".18', "20\u00b020'", 20, 20, "2045", 2045, "Comp.", "Eff.Whole", "116",
     ("1209 APL", '3".18', "20\u00b020'", "2045", "116", "Comp.", "Effective - Whole."), ""),
    ("p.9", 9, "275", "275", "1766 APL", '3".21', "19\u00b040'", 19, 40, "2014", 2014, "Inc.", "Ineff.Shattered", "116",
     ("1766 APL", '3".21', "19\u00b040'", "2014", "116", "Inc.", "Ineff. Shattered."), ""),
    ("p.9", 10, "275", "", "1767 APL", '3".21', "19\u00b040'", 19, 40, "2087", 2087, "Comp.", "Ineff. Nose broken", "121",
     ("1767", '3".21', "19\u00b040'", "2087", "121", "Ineff.", "Nose gone."),
     "Caption prints 'Ineff.' in its Pene. column for this impact (no penetration entry); Appendix A prints Comp."),
    ("p.9", 11, "275", "", "1768 APL", '3".21', "19\u00b030'", 19, 30, "2169", 2169, "Comp.", "Ineff. Split into cavity.", "126",
     ("1768", '3".21', "19\u00b030'", "2169", "126", "Ineff.", "Split in two."),
     "Caption prints 'Ineff.' in its Pene. column for this impact (no penetration entry); Appendix A prints Comp."),
    ("p.9", 12, "290", "290", "1805 APL", '3".42', "20\u00b000'", 20, 0, "19[9|5]8", 1998, "Inc.", "Ineff. Shattered.", "109",
     ("1805", '3".42', "20\u00b000'", "1998", "109", '1-3/4"', "Ineff. Shattered."),
     "Appendix A S.V. third digit damaged (shape nearer 9). Settled 1998: the caption prints 1998 clearly, and the printed 109 % with rows 1803 and 1805(2nd) at the same e and theta requires 1972-2006 (1958 would print 107)."),
    ("p.9", 13, "290", "", "1802 APL", '3".42', "20\u00b010'", 20, 10, "20[3|8]8", 2088, "Par.", "Ineff. Nose shattered.", "114",
     ("1802 APL", '3".42', "20\u00b010'", "2088", "114", "Partial", "Ineff.Nose shattered. Body cracked into cavity."),
     "Appendix A S.V. third digit reads as 3 by shape (left side of the glyph open; a damaged 8 looks the same). Settled 2088: the caption prints 2088 clearly, and the printed 114 % gives 113.8 with 2088 against 111.1 with 2038."),
    ("p.9", 14, "290", "", "1803 APL", '3".42', "20\u00b000'", 20, 0, "2157", 2157, "Comp.", "Ineff.Nose off", "118",
     ("1803", '3".42', "20\u00b000'", "2157", "118", "Comp.", "Ineff. Nose wiped off. Cavity exposed."), ""),
    ("p.9", 15, "290", "", "1804 APL", '3".42', "19\u00b050'", 19, 50, "2177", 2177, "Comp.", "Eff.Nose off.", "119",
     ("1804", '3".42', "19\u00b050'", "2177", "119", "Comp.", "Eff. Nose wiped off."), ""),
    ("p.9", 16, "290", "", "1805 APL", '3".42', "20\u00b000'", 20, 0, "2226", 2226, "Comp.", "Prob. Ineff. Nose off.", "122",
     ("1806", '3".42', "20\u00b000'", "2226", "122", "Comp.", "Probably ineff. Nose wiped off. Body cracks."),
     "B.I. No. 1805 is printed twice on plate 290 in Appendix A (this row and the plate's first row). The caption gives this impact (2226 f.s., 122 %) as 1806. Kept as printed."),
    # ---- report p.10 (PDF p.18) ----
    ("p.10", 1, "279", "279", "1740 APL", '3".15', "20\u00b000'", 20, 0, "1887", 1887, "Inc.", "Ineff.Shattered.", "111",
     ("1740 APL", '3".15', "20\u00b000'", "18?7", "111", "Inc.", "Ineff. Shattered."),
     "Caption S.V. overstruck, third digit unreadable (18?7); Appendix A 1887 is clear. Recheck gives 110.2 % against the printed 111 (both printings)."),
    ("p.10", 2, "279", "", "1742 APL", '3".15', "20\u00b000'", 20, 0, "1983", 1983, "SIP", "Ineff. Nose split into cavity.", "116",
     ("1742", '3".15', "20\u00b000'", "19?3", "116", "SIP", "Ineff. Nose split into cavity."),
     "Caption S.V. third digit filled in by heavy type (looks like 6 or 8); Appendix A 1983 is clear and the printed 116 % gives 115.8 (1963 would give 114.6)."),
    ("p.10", 3, "279", "", "1741 APL", '3".15', "20\u00b000'", 20, 0, "2050", 2050, "Comp.", "Eff.Intact", "120",
     ("1741", '3".15', "20\u00b000'", "2050", "120", "CP", "Eff. Base chipped. Body scarred. Nose intact."), ""),
    ("p.10", 4, "289", "289", "1801 APL", '3".18', "20\u00b030'", 20, 30, "1886", 1886, "Inc.", "Ineff.Shattered.", "109",
     ("1801", '3".18', "20\u00b030'", "1886", "109", "Inc.", "Ineff. Shattered."), ""),
    ("p.10", 5, "289", "", "1800 APL", '3".18', "20\u00b000'", 20, 0, "1953", 1953, "Comp.", "Effective. Whole.", "114",
     ("1800", '3".18', "20\u00b000'", "1953", "114", "Comp.", "Eff. Nose cracked."), ""),
    ("p.10", 6, "289", "", "1799 APL", '3".18', "20\u00b010'", 20, 10, "1993", 1993, "Comp.", "Effective. Whole", "116",
     ("1799 APL", '3".18', "20\u00b010'", "1993", "116", "Comp.", "Eff. Nose slightly cracked."), ""),
    ("p.10", 7, "280", "280", "1769 APL", '3".12', "19\u00b030'", 19, 30, "1963", 1963, "Par.", "Ineff. Shattered.", "116",
     ("1769 APL", '3".12', "19\u00b030'", "1963", "116", "Partial", "Ineff. Shattered."), ""),
    ("p.10", 8, "280", "", "1770 APL", '3".11', "19\u00b050'", 19, 50, "2032", 2032, "CP", "Not recovered", "120",
     ("1770", '3".11', "19\u00b050'", "2032", "120", "Comp.", "Not recovered."), ""),
    ("p.10", 9, "280", "", "1771 APL", '3".13', "19\u00b040'", 19, 40, "2023", 2023, "Par.", "Ineff. Shattered.", "120",
     ("1771", '3".13', "19\u00b040'", "2023", "120", "Partial", "Ineff. Shattered."), ""),
    ("p.10", 10, "280", "", "1772 APL", '3".12', "19\u00b030'", 19, 30, "2113", 2113, "Comp.", "Ineff. Shattered.", "125",
     ("1772", '3".12', "19\u00b030'", "2113", "125", "Comp.", "Shattered."), ""),
    ("p.10", 11, "288", "288", "1798 APL", '3".13', "20\u00b020'", 20, 20, "1858", 1858, "Inc.", "Ineff. Shattered.", "109",
     None, "Not in the photo caption, which refers impacts 1796-8 to NPG Photo No. 1085 (not in the report). Single printing."),
    ("p.10", 12, "288", "", "1794 APL", '3".15', "19\u00b040'", 19, 40, "1915", 1915, "Par.", "Ineff. Shattered.", "113",
     ("1794", '3".15', "19\u00b040'", "1915", "113", "Partial", "Ineff. Shattered."), ""),
    ("p.10", 13, "288", "", "1793 APL", '3".15', "19\u00b040'", 19, 40, "1973", 1973, "Comp.", "Ineff. Nose shattered.", "116",
     ("1793 APL", '3".15', "19\u00b040'", "1973", "116", "Comp.", "Ineff. Nose shattered. Split into cavity."), ""),
    ("p.10", 14, "288", "", "1795 APL", '3".15', "19\u00b040'", 19, 40, "2003", 2003, "Comp.", "Eff.Nose broken", "118",
     ("1795", '3".15', "19\u00b040'", "2003", "118", "Comp.", "Eff. Nose chipped. Body cracked."), ""),
    ("p.10", 15, "288", "", "1796 APL", '3".13', "20\u00b000'", 20, 0, "2049", 2049, "Comp.", "Eff.Nose broken", "121",
     None, "Not in the photo caption (impacts 1796-8 are on NPG Photo No. 1085, not in the report). Single printing. Third S.V. digit faint, reads 4 by shape; the recheck gives 120.3 % against the printed 121."),
]

# An impact printed only in a photo caption (NPG Photo No. 1052, plate 279), not in Appendix A.
CAPTION_ONLY = [
    ("Appendix B, NPG Photo No. 1052 caption (PDF p.24)", 4, "279", "1743", '3".15', "20\u00b010'", 20, 10,
     "(est)1920", 1920, "SIP", "Prob. Eff. Nose chewed off.", "118 (est.)",
     "Caption only; not in Appendix A or in the plate's limit. Velocity printed '(est)1920' and the percentage with '(est.)' under it. Recheck gives 112.0 % for 1920 f.s., not 118."),
]

# Per-plate limits as printed: Appendix A limit lines, the report p.1 summary, the report p.4 table.
# (plate, appendix_a_line, p1_pen, p1_eff, p4_pen, p4_chill, p4_hard, p4_maxRc, p4_group,
#  F_pen, F_pen_pm, pct_pen, pct_pen_pm, F_eff, F_eff_pm, pct_eff, pct_eff_pm, note)
LIMITS = [
    ("278", "Beth. M61 (Group D) Est.Limit F = 51,500\u00b1400(105\u00b11%)", "105\u00b11", "105\u00b11",
     "105\u00b12", "33", "9", "53", "A", 51500, 400, 105, 1, None, None, None, None,
     "Appendix A calls this an 'Est.Limit'; p.1 and p.4 give the penetration limit as 105\u00b11 and 105\u00b12."),
    ("209", "Beth. M61 (Group D)Limit-F = 52,300\u00b1500(107\u00b11%)", "107\u00b11", "107\u00b11",
     "107\u00b12", "32", "12", "52", "A", 52300, 500, 107, 1, None, None, None, None,
     "p.1 \u00b11, p.4 \u00b12. Shots fired 15-16 January 1943 with 14.2-lb projectiles (caption); the plate had earlier impacts (caption: NPG Photo No. 614)."),
    ("275", "Beth. M61 (Group D)Limit-F =58,000\u00b11000(118\u00b12%)", "118\u00b12", "above 126",
     "118\u00b12", "44", "18", "59", "B", 58000, 1000, 118, 2, None, None, None, None,
     "p.1 prints 'above' between the two limit columns on this row; read as the effective limit being above 126 % (the highest shot, 126 %, was ineffective). The plate had earlier impacts (caption: NPG Photos 1025-26)."),
    ("290", "Beth. M61 (Group D)Limit F = 58,000\u00b1100(116\u00b12%)", "116\u00b12", "120\u00b12",
     "116\u00b12", "34", "17", "58", "B", 58000, 100, 116, 2, None, None, None, None,
     "Appendix A prints \u00b1100 against \u00b12 %; every other \u00b12 % line has \u00b11000 or \u00b1800. Kept as printed."),
    ("279", "Beth. M61 (Group D) Limit F= 57,000\u00b11000(118\u00b12%) (Effective Penetration at 120%)", "118\u00b12", "118\u00b12",
     "118\u00b12", "41", "18", "58.5", "B", 57000, 1000, 118, 2, None, None, None, None,
     "Appendix A adds '(Effective Penetration at 120%)' (impact 1741); p.1 gives the effective limit as 118\u00b12."),
    ("289", "Beth. M61 (Group D) Limit -F = 54,500\u00b11000 1(112\u00b12%)", "112\u00b12", "112\u00b12",
     "112\u00b12", "32", "11", "57", "A", 54500, 1000, 112, 2, None, None, None, None,
     "A stray '1' is typed between '\u00b11000' and '(112\u00b12%)'. Kept as printed."),
    ("280", "Beth. M61 (Group D) Limit F = 58,200\u00b11000(120\u00b12%)", "120\u00b12", "above 125",
     "120\u00b12", "50", "18", "58", "B", 58200, 1000, 120, 2, None, None, None, None,
     "p.1 prints 'above' between the two limit columns on this row; read as the effective limit being above 125 %."),
    ("288", "Beth. M61 (Group D) Penetration Limit F = 55,800\u00b1800(115\u00b12%) Effective Limit F = 57,000\u00b1500(117\u00b11%)", "115\u00b12", "117\u00b11",
     "115\u00b12", "45", "19", "57.5", "B", 55800, 800, 115, 2, 57000, 500, 117, 1,
     "The penetration limit's second digit after the comma reads 8 (55,800); 55,300 would give 114 %."),
]


def f_sketch(e, d, theta_deg):
    """BuOrd Sk. 78841 standard F, as NPG Report 5-47 p.2 prints it."""
    return 6.0 * (e / d - 0.45) * (theta_deg ** 2 + 2000.0) + 40000.0


def v_sketch(e, d, m, theta_deg):
    return f_sketch(e, d, theta_deg) * math.sqrt(e) * d / (41.57 * math.sqrt(m) * math.cos(math.radians(theta_deg)))


def e_value(e_as_printed):
    return float(e_as_printed.replace('"', ''))


def build(out_dir):
    shots_path = os.path.join(out_dir, "npg_6-44_3in_classA_m61_shots.csv")
    limits_path = os.path.join(out_dir, "npg_6-44_3in_classA_m61_limits.csv")
    shot_cols = [
        "source_id", "page_or_table", "row_on_page", "test_date", "plate_id", "plate_id_as_printed",
        "plate_group_header_as_printed", "plate_maker", "mfr_plate_no", "plate_type_as_printed",
        "plate_thickness_in", "e_as_printed", "plate_hardness_or_notes",
        "projectile_as_printed", "projectile_diameter_in", "projectile_weight_lb", "projectile_weight_source",
        "cap_as_printed", "impact_no", "impact_no_as_printed", "obliquity_as_printed", "obliquity_deg_from_normal",
        "striking_velocity_fps", "striking_velocity_as_read", "penetration_as_printed", "pct_of_sketch_as_printed",
        "outcome_as_printed", "plate_est_limit_as_printed",
        "caption_photo_no", "caption_impact_no_as_printed", "caption_e_as_printed", "caption_obliquity_as_printed",
        "caption_sv_as_printed", "caption_pct_as_printed", "caption_pene_as_printed", "caption_proj_cond_as_printed",
        "check_caption_numbers_differ_in", "remarks", "legibility_note",
        "check_weight_lb_used", "check_VL100_fps_recomputed", "check_pct_recomputed", "check_pct_minus_printed",
        "url", "archive_url",
    ]
    limit_line = {p[0]: p[1] for p in LIMITS}
    rows_out = []
    for r in ROWS:
        (page, row, plate, plate_pr, bi_pr, e_pr, th_pr, th_d, th_m, sv_read, sv, pene, cond, pct, cap, note) = r
        pl = PLATES[plate]
        e = e_value(e_pr)
        th = th_d + th_m / 60.0
        page_or_table = "Appendix A 'Ballistic Results', report %s (PDF p.%d)" % (page, 17 if page == "p.9" else 18)
        if cap is not None:
            c_bi, c_e, c_th, c_sv, c_pct, c_pene, c_cond = cap
            diffs = []
            if c_bi.split()[0] != bi_pr.split()[0]:
                diffs.append("impact no. (%s / %s)" % (bi_pr.split()[0], c_bi.split()[0]))
            if c_e != e_pr:
                diffs.append("e (%s / %s)" % (e_pr, c_e))
            if c_th != th_pr:
                diffs.append("obliquity (%s / %s)" % (th_pr, c_th))
            if c_sv != sv_read:
                diffs.append("S.V. (%s / %s)" % (sv_read, c_sv))
            if c_pct != pct:
                diffs.append("%% (%s / %s)" % (pct, c_pct))
            agree = "none" if not diffs else "; ".join(diffs)
            weight = pl["weight"]
            wsrc = "caption of NPG Photo No. %s (APL)" % pl["caption_photo"]
            date = pl["date"]
            cap_text = pl["cap"]
        else:
            c_bi = c_e = c_th = c_sv = c_pct = c_pene = c_cond = ""
            agree = ""
            weight = ""
            wsrc = "not printed for this impact (check uses the 14.99 lb of the plate's other caption)"
            date = ""
            cap_text = ""
        m_used = float(weight) if weight else 14.99
        vl = v_sketch(e, D_IN, m_used, th)
        pct_calc = 100.0 * sv / vl
        rows_out.append({
            "source_id": SOURCE_ID, "page_or_table": page_or_table, "row_on_page": row, "test_date": date,
            "plate_id": "APL " + plate, "plate_id_as_printed": plate_pr,
            "plate_group_header_as_printed": pl["header"], "plate_maker": pl["maker"], "mfr_plate_no": pl["mfr_no"],
            "plate_type_as_printed": pl["caption_plate_desc"], "plate_thickness_in": "%.2f" % e, "e_as_printed": e_pr,
            "plate_hardness_or_notes": "see npg_6-44_3in_classA_m61_limits.csv (chill, hard depth, max face Rc)",
            "projectile_as_printed": PROJECTILE_AS_PRINTED, "projectile_diameter_in": "3",
            "projectile_weight_lb": weight, "projectile_weight_source": wsrc, "cap_as_printed": cap_text,
            "impact_no": bi_pr.split()[0], "impact_no_as_printed": bi_pr,
            "obliquity_as_printed": th_pr, "obliquity_deg_from_normal": "%.4f" % th,
            "striking_velocity_fps": sv, "striking_velocity_as_read": sv_read,
            "penetration_as_printed": pene, "pct_of_sketch_as_printed": pct, "outcome_as_printed": cond,
            "plate_est_limit_as_printed": limit_line[plate],
            "caption_photo_no": pl["caption_photo"] if cap is not None else "",
            "caption_impact_no_as_printed": c_bi, "caption_e_as_printed": c_e, "caption_obliquity_as_printed": c_th,
            "caption_sv_as_printed": c_sv, "caption_pct_as_printed": c_pct, "caption_pene_as_printed": c_pene,
            "caption_proj_cond_as_printed": c_cond,
            "check_caption_numbers_differ_in": agree,
            "remarks": "", "legibility_note": note,
            "check_weight_lb_used": "%g" % m_used, "check_VL100_fps_recomputed": "%.1f" % vl,
            "check_pct_recomputed": "%.2f" % pct_calc, "check_pct_minus_printed": "%.2f" % (pct_calc - float(pct)),
            "url": URL, "archive_url": ARCHIVE_URL,
        })
    for c in CAPTION_ONLY:
        (where, row, plate, bi, e_pr, th_pr, th_d, th_m, sv_pr, sv, pene, cond, pct_pr, note) = c
        pl = PLATES[plate]
        e = e_value(e_pr)
        th = th_d + th_m / 60.0
        m_used = float(pl["weight"])
        vl = v_sketch(e, D_IN, m_used, th)
        pct_calc = 100.0 * sv / vl
        rows_out.append({
            "source_id": SOURCE_ID, "page_or_table": where, "row_on_page": row, "test_date": pl["date"],
            "plate_id": "APL " + plate, "plate_id_as_printed": "",
            "plate_group_header_as_printed": "", "plate_maker": pl["maker"], "mfr_plate_no": pl["mfr_no"],
            "plate_type_as_printed": pl["caption_plate_desc"], "plate_thickness_in": "%.2f" % e, "e_as_printed": e_pr,
            "plate_hardness_or_notes": "see npg_6-44_3in_classA_m61_limits.csv (chill, hard depth, max face Rc)",
            "projectile_as_printed": PROJECTILE_AS_PRINTED, "projectile_diameter_in": "3",
            "projectile_weight_lb": pl["weight"], "projectile_weight_source": "caption of NPG Photo No. %s (APL)" % pl["caption_photo"],
            "cap_as_printed": pl["cap"], "impact_no": bi, "impact_no_as_printed": bi,
            "obliquity_as_printed": th_pr, "obliquity_deg_from_normal": "%.4f" % th,
            "striking_velocity_fps": sv, "striking_velocity_as_read": sv_pr,
            "penetration_as_printed": pene, "pct_of_sketch_as_printed": pct_pr, "outcome_as_printed": cond,
            "plate_est_limit_as_printed": "",
            "caption_photo_no": pl["caption_photo"], "caption_impact_no_as_printed": bi, "caption_e_as_printed": e_pr,
            "caption_obliquity_as_printed": th_pr, "caption_sv_as_printed": sv_pr, "caption_pct_as_printed": pct_pr,
            "caption_pene_as_printed": pene, "caption_proj_cond_as_printed": cond,
            "check_caption_numbers_differ_in": "", "remarks": "velocity estimated (printed '(est)')",
            "legibility_note": note,
            "check_weight_lb_used": "%g" % m_used, "check_VL100_fps_recomputed": "%.1f" % vl,
            "check_pct_recomputed": "%.2f" % pct_calc, "check_pct_minus_printed": "%.2f" % (pct_calc - 118.0),
            "url": URL, "archive_url": ARCHIVE_URL,
        })
    with open(shots_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=shot_cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows_out)

    # limits: one row per plate
    lim_cols = [
        "source_id", "page_or_table", "plate_id", "mfr_plate_no", "plate_maker", "nominal_plate_thickness_in",
        "appendix_a_limit_line_as_printed", "p1_penetration_limit_pct_as_printed", "p1_effective_limit_pct_as_printed",
        "p4_penetration_limit_pct_as_printed", "p4_pct_chill_depth_Rc35_as_printed", "p4_pct_hard_depth_Rc50_as_printed",
        "p4_max_face_hardness_Rc_as_printed", "p4_group_as_printed",
        "penetration_limit_F", "penetration_limit_F_plus_minus", "penetration_limit_pct_sk78841", "penetration_limit_pct_plus_minus",
        "effective_limit_F", "effective_limit_F_plus_minus", "effective_limit_pct_sk78841", "effective_limit_pct_plus_minus",
        "obliquity_deg_from_normal_nominal", "projectile_weight_lb", "DERIVED_e_in_min_of_impacts", "DERIVED_e_in_max_of_impacts",
        "check_pct_from_F_at_e_min", "check_pct_from_F_at_e_max",
        "check_eff_pct_from_F_at_e_min", "check_eff_pct_from_F_at_e_max",
        "DERIVED_penetration_VL_fps_at_e_min", "DERIVED_penetration_VL_fps_at_e_max", "note", "url", "archive_url",
    ]
    e_by_plate = {}
    for r in ROWS:
        e_by_plate.setdefault(r[2], []).append(e_value(r[5]))
    lim_out = []
    for L in LIMITS:
        (plate, line, p1p, p1e, p4p, p4c, p4h, p4r, grp, F, Fpm, pc, pcpm, Fe, Fepm, pce, pcepm, note) = L
        pl = PLATES[plate]
        es = e_by_plate[plate]
        emin, emax = min(es), max(es)
        m = float(pl["weight"])
        chk_min = 100.0 * F / f_sketch(emin, D_IN, 20.0)
        chk_max = 100.0 * F / f_sketch(emax, D_IN, 20.0)
        vl_min = F * math.sqrt(emin) * D_IN / (41.57 * math.sqrt(m) * math.cos(math.radians(20.0)))
        vl_max = F * math.sqrt(emax) * D_IN / (41.57 * math.sqrt(m) * math.cos(math.radians(20.0)))
        lim_out.append({
            "source_id": SOURCE_ID,
            "page_or_table": "Appendix A limit lines (report pp.9-10, PDF pp.17-18); summary tables report p.1 (PDF p.9) and p.4 (PDF p.12)",
            "plate_id": "APL " + plate, "mfr_plate_no": pl["mfr_no"], "plate_maker": pl["maker"],
            "nominal_plate_thickness_in": "3",
            "appendix_a_limit_line_as_printed": line, "p1_penetration_limit_pct_as_printed": p1p,
            "p1_effective_limit_pct_as_printed": p1e, "p4_penetration_limit_pct_as_printed": p4p,
            "p4_pct_chill_depth_Rc35_as_printed": p4c, "p4_pct_hard_depth_Rc50_as_printed": p4h,
            "p4_max_face_hardness_Rc_as_printed": p4r, "p4_group_as_printed": grp,
            "penetration_limit_F": F, "penetration_limit_F_plus_minus": Fpm,
            "penetration_limit_pct_sk78841": pc, "penetration_limit_pct_plus_minus": pcpm,
            "effective_limit_F": "" if Fe is None else Fe, "effective_limit_F_plus_minus": "" if Fepm is None else Fepm,
            "effective_limit_pct_sk78841": "" if pce is None else pce,
            "effective_limit_pct_plus_minus": "" if pcepm is None else pcepm,
            "obliquity_deg_from_normal_nominal": "20", "projectile_weight_lb": pl["weight"],
            "DERIVED_e_in_min_of_impacts": "%.2f" % emin, "DERIVED_e_in_max_of_impacts": "%.2f" % emax,
            "check_pct_from_F_at_e_min": "%.2f" % chk_min, "check_pct_from_F_at_e_max": "%.2f" % chk_max,
            "check_eff_pct_from_F_at_e_min": "" if Fe is None else "%.2f" % (100.0 * Fe / f_sketch(emin, D_IN, 20.0)),
            "check_eff_pct_from_F_at_e_max": "" if Fe is None else "%.2f" % (100.0 * Fe / f_sketch(emax, D_IN, 20.0)),
            "DERIVED_penetration_VL_fps_at_e_min": "%.0f" % vl_min, "DERIVED_penetration_VL_fps_at_e_max": "%.0f" % vl_max,
            "note": note, "url": URL, "archive_url": ARCHIVE_URL,
        })
    with open(limits_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=lim_cols, lineterminator="\n")
        w.writeheader()
        w.writerows(lim_out)
    return shots_path, limits_path, rows_out, lim_out


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Docs", "test_validation_data")
    s, l, rows, lims = build(out)
    print(s, len(rows), "rows")
    print(l, len(lims), "rows")
    for r in rows:
        print(r["impact_no"], r["plate_id"], r["striking_velocity_fps"], r["pct_of_sketch_as_printed"], r["check_pct_recomputed"], r["check_pct_minus_printed"], "|", r["check_caption_numbers_differ_in"])
    for L in lims:
        print(L["plate_id"], L["penetration_limit_pct_sk78841"], L["check_pct_from_F_at_e_min"], L["check_pct_from_F_at_e_max"], L["check_eff_pct_from_F_at_e_min"], L["DERIVED_penetration_VL_fps_at_e_min"], L["DERIVED_penetration_VL_fps_at_e_max"])
