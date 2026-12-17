"""Build the two NPG Report 5-47 CSVs (Japanese heavy armor plate, Dahlgren 1946).

Run from the project root:

    .venv/Scripts/python.exe tools/build_trial_csv_npg_5_47.py [OUTDIR]

Output: npg_5-47_japanese_heavy_armor_shots.csv (33 shots) and
npg_5-47_limits_and_reference_plates.csv (36 limit rows).

Every printed value is a typed literal below, exactly as read by eye from the
DTIC scan ADA955281 (figure captions of Figures 1-25, Table I, Table II and
pages 3-6 of the report); nothing is fetched or parsed. The check_* columns
are RE-COMPUTATIONS, not source data, using the formula the report itself
prints on p.2:

    VL = F*sqrt(e)*d / (41.57*sqrt(m)*cos(theta))
    F  = 6*(e/d - .45)*(theta^2 + 2000) + 40,000

The CSV(s) land in Docs/test_validation_data/ (or in OUTDIR when given);
their provenance notes are the .md files beside them. Re-running must
reproduce the committed CSVs byte for byte.
"""
import csv
import math
import os
import sys

SRC = 'NPG-5-47'
CITE = ('U.S. Naval Proving Ground, Dahlgren, Va., NPG Report No. 5-47, "Ballistic Tests and Metallurgical Examination of '
        'Japanese Heavy Armor Plate", November 1947 (DTIC AD-A955 281)')
URL = 'https://apps.dtic.mil/sti/tr/pdf/ADA955281.pdf'
URL_ARCHIVE = 'https://web.archive.org/web/20260318154147/https://apps.dtic.mil/sti/tr/pdf/ADA955281.pdf'

DEFAULT_OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'Docs', 'test_validation_data')

# projectile -> (diameter in, weight lb, cap note). Weights are NOT printed in the 5-47 shot tables; they are the
# standard weights (NPG Report 3-47 Table I for 8"/12"/14"/16"; BuOrd O.S. 696 for 6" Mk 35) and reproduce the
# printed %VL values.
PROJ = {
    '8" AP Mk 21-3': (8.0, 335.0, 'AP cap (standard hardness); per NPG 3-47 the Mk 21-5 cap is the 683 BHN triple-alloy cap, Mk 21-3 the earlier cap'),
    '8" AP Mk 21-5': (8.0, 335.0, 'AP cap, triple-alloy super-hard (max cap hardness 683 BHN per NPG Report 3-47 Table I)'),
    '14" AP Mk 16-8': (14.0, 1500.0, 'AP cap (max cap hardness 578 BHN per NPG Report 3-47 Table I)'),
    '16" AP Mk 8-6': (16.0, 2700.0, 'AP cap (max cap hardness 555 BHN per NPG Report 3-47 Table I)'),
    '6" AP Mk 35-5': (6.0, 130.0, 'AP cap (standard; weight 130 lb per BuOrd O.S. 696)'),
    '12" AP Mk 18-1': (12.0, 1140.0, 'AP cap (max cap hardness 578 BHN per NPG Report 3-47 Table I)'),
}

# plate -> (gauge as printed in Table I, class, analysis type from Table II, figure title thickness, test date,
#           figures, pdf pages, est. limit as printed, test condition)
PLATES = {
    'JE-50-3133': ('7-1/4"', 'A', 'VH', '7.25" Class A Japanese Plate', '26 September 1946', 'Figs 1-2', 'pdf pp.46-47'),
    'JE-50-3124': ('13"', 'A', 'VH', '13" Class A Japanese Plate', '3 October 1946', 'Figs 3-4', 'pdf pp.48-49'),
    'JE-50-3113': ('15"', 'A', 'VH', '15" Class A Japanese Plate', '9 October 1946', 'Figs 5-6', 'pdf pp.50-51'),
    'Turret Face Plate': ('26"', 'A', 'VH', '26" Class A Japanese Turret Face Plate', '16 and 23 October 1946', 'Figs 7-9', 'pdf pp.52-54'),
    'JE-50-3114': ('3-1/4"', 'B', 'CNC1', '3.25" Class B Japanese Plate', '26 September 1946', 'Figs 10-11', 'pdf pp.55-56'),
    'JE-50-3116': ('3"', 'B', 'CNC1 (basic open hearth)', '3" Class B Japanese Plate', '12 September 1946', 'Figs 12-13', 'pdf pp.57-58'),
    'JE-50-3120': ('3-1/4"', 'B', 'NVNC', '3.25" Class B Japanese Plate', '19 September 1946', 'Figs 14-15', 'pdf pp.59-60'),
    'JE-50-3122': ('6"', 'B', 'MNC', '6" Class B Japanese Plate', '15 October 1946', 'Figs 16-17', 'pdf pp.61-62'),
    'JE-50-3123': ('6"', 'B', 'NVNC', '6" Class B Japanese Plate', '19 September 1946', 'Figs 18-19', 'pdf pp.63-64'),
    'JE-50-3128': ('7"', 'B', 'MNC', '7" Class B Japanese Plate', '9 October 1946', 'Figs 20-21', 'pdf pp.65-66'),
    'JE-50-3118': ('9" (Table I) / 9.75" (figure title and p.6)', 'B', 'MNC', '9.75" Japanese Class B Plate', '3 October 1946', 'Figs 22-23', 'pdf pp.67-68'),
    'JE-50-3108': ('12"', 'B', 'NVNC', '12" Class B Japanese Plate', '12 September 1946', 'Figs 24-25', 'pdf pp.69-70'),
}

# shots: plate, projectile, impact no, obliquity "deg-min", thickness in, S.V. f.s., Pene., %VL, remarks, legibility note
SHOTS = [
    ('JE-50-3133', '8" AP Mk 21-5', '33396', '29-40', '7.22', '1627', 'Inc.', '104.6', 'Proj. effective - nose chewed off - base slapped.', ''),
    ('JE-50-3133', '8" AP Mk 21-5', '33398', '29-30', '7.21', '1787', 'Comp.', '115.4', 'Proj. effective with side slightly gouged.', ''),
    ('JE-50-3133', '8" AP Mk 21-5', '33399', '30-00', '7.22', '1706', 'Inc.', '109.3', 'Proj. effective - nose chewed off - 1/3 base ring off.', ''),
    ('JE-50-3133', '8" AP Mk 21-5', '33401', '30-20', '7.21', '1748', 'Comp.', '111.6', 'Proj. effective with side gouged and nose cracked.', ''),
    ('JE-50-3133', '8" AP Mk 21-3', '33402', '29-40', '7.21', '1808', 'Inc.', '116.4', 'Proj. effective - nose chewed off - base slapped and body upset.', ''),
    ('JE-50-3133', '8" AP Mk 21-3', '33403', '29-30', '7.21', '1867', 'Comp.', '120.5', 'Proj. not effective. Nose chewed off - body extruded - 3/4 base off from forward edge of band score back.', ''),
    ('JE-50-3124', '14" AP Mk 16-8', '33413', '29-40', '13.22', '1580', 'Comp.', '89.4', 'Proj. effective with side gouged. Nose cracked after recovery.',
     'S.V. third digit degraded in scan in both views (reads 15?0); 1580 agrees with recomputation from printed %VL. Back-view caption words the remark "nose cracked off after recovery".'),
    ('JE-50-3124', '14" AP Mk 16-8', '33414', '30-20', '13.10', '1512', 'Inc.', '85.5', 'Proj. effective with side slightly gouged.', '%VL first digit degraded in scan (reads ?5.5); 85.5 agrees with recomputation.'),
    ('JE-50-3113', '14" AP Mk 16-8', '33423', '30-00', '14.94', '1739', 'Comp.', '88.7', 'Proj. effective - nose cracked off.',
     '%VL first digit degraded in scan in both views (reads ?8.7); 88.7 inferred (recomputation gives 88.3; all three shots on this plate print about 0.4 above the formula).'),
    ('JE-50-3113', '14" AP Mk 16-8', '33424', '29-30', '14.95', '1555', 'Inc.', '79.8', 'Proj. not effective - nose chewed off - body split longitudinally from nose to base.', ''),
    ('JE-50-3113', '14" AP Mk 16-8', '33426', '30-20', '14.95', '1657', 'Comp.', '84.1', 'Proj. effective with side gouged and nose cracked.', '%VL first digit degraded in scan (reads ?4.1); 84.1 consistent with est. limit 82+-1 and recomputation 83.7.'),
    ('Turret Face Plate', '16" AP Mk 8-6', '33443', '0-20', '25.99', '1992', 'Comp.', '97.5', 'Proj. not recovered - plate broke into two pieces at impact point.', ''),
    ('Turret Face Plate', '16" AP Mk 8-6', '33459', '0-30', '25.98', '1707', '20"', '83.6', 'Proj. effective and intact. Body slightly bent - plate broke into two pieces at impact point.',
     'Pene. column prints a depth, read as 20" (second digit degraded; Okun\'s NavWeaps tech-040 summary of this report gives 21"). Thickness last digit degraded (25.9?); 25.98 agrees with Okun tech-040 and recomputation. Impact fired 23 October 1946 (33443 on 16 October).'),
    ('JE-50-3114', '6" AP Mk 35-5', '33395', '29-40', '3.18', '1109', 'Inc.', '103.5', 'Proj. effective and intact', ''),
    ('JE-50-3114', '6" AP Mk 35-5', '33397', '29-40', '3.17', '1163', 'Comp.', '108.7', 'Proj. effective and intact', ''),
    ('JE-50-3114', '6" AP Mk 35-5', '33400', '29-40', '3.16', '1138', 'Comp.', '106.6', 'Proj. effective and intact', ''),
    ('JE-50-3116', '6" AP Mk 35-5', '33373', '29-00', '2.96', '1112', 'Comp.', '109.8', 'Proj. effective and intact', ''),
    ('JE-50-3116', '6" AP Mk 35-5', '33375', '29-10', '2.99', '1075', 'Inc.', '105.1', 'Proj. effective and intact', ''),
    ('JE-50-3120', '6" AP Mk 35-5', '33381', '29-40', '3.18', '1175', 'Comp.', '109.6', 'Proj. effective and intact', ''),
    ('JE-50-3120', '6" AP Mk 35-5', '33383', '30-00', '3.19', '1117', 'Comp.', '103.6', 'Proj. effective and intact', ''),
    ('JE-50-3120', '6" AP Mk 35-5', '33385', '30-00', '3.18', '1046', 'Inc.', '97.2', 'Proj. effective and intact - cap stuck in plate.', ''),
    ('JE-50-3120', '6" AP Mk 35-5', '33387', '30-40', '3.17', '1087', 'Inc.', '100.5', 'Proj. effective and intact', ''),
    ('JE-50-3122', '8" AP Mk 21-3', '33442', '35-00', '5.94', '1452', 'Comp.', '101.5', 'Proj. effective and intact.', ''),
    ('JE-50-3122', '8" AP Mk 21-3', '33444', '34-40', '5.95', '1366', 'Inc.', '95.8', 'Proj. effective and intact.', 'Thickness prints 5.95 in the face-view caption (Fig 16) but 5.94 in the back-view caption (Fig 17).'),
    ('JE-50-3123', '8" AP Mk 21-3', '33382', '35-30', '5.86', '1502', 'Comp.', '105.4', 'Proj. effective and intact', ''),
    ('JE-50-3123', '8" AP Mk 21-3', '33384', '35-30', '5.87', '1439', 'Comp.', '100.8', 'Proj. effective and intact', ''),
    ('JE-50-3123', '8" AP Mk 21-3', '33386', '34-40', '5.88', '1365', 'Inc.', '96.7', 'Proj. effective and intact', 'Thickness last digit degraded in face-view caption; 5.88 read from back-view caption (Fig 19).'),
    ('JE-50-3128', '8" AP Mk 21-3', '33422', '34-50', '6.99', '1659', 'Comp.', '101.7', 'Proj. not recovered', ''),
    ('JE-50-3128', '8" AP Mk 21-3', '33425', '34-40', '7.00', '1572', 'Comp.', '96.4', 'Proj. effective and intact', ''),
    ('JE-50-3128', '8" AP Mk 21-3', '33427', '34-40', '6.99', '1497', 'Inc.', '92.0', 'Proj. effective - base slapped', ''),
    ('JE-50-3118', '12" AP Mk 18-1', '33412', '34-20', '9.75', '1420', 'SIP', '93.6', 'Proj. effective and intact. Base of projectile flush with face of plate.',
     'Both captions are heavily degraded; 34-20 / 9.75 / 1420 / SIP / 93.6 read from the back-view caption (Fig 23) and agree with recomputation (93.6).'),
    ('JE-50-3108', '14" AP Mk 16-8', '33374', '30-00', '12.10', '1533', 'Comp.', '93.0', 'Proj. effective and intact.', ''),
    ('JE-50-3108', '14" AP Mk 16-8', '33376', '30-00', '12.10', '1459', 'Inc.', '88.5', 'Proj. not effective, broken into three pieces.', ''),
]

# limits (% of Ord. Sk. 78841) - Table I plus the comparison plates quoted on pp.3-6 of the report
LIMITS = [
    # plate / description, kind, gauge(in) for conversion, class, type, projectile, nominal obliquity, limit as printed, page
    ('Japanese Plate No. JE-50-3133', 'tested plate', 7.25, 'A', 'VH', '8" AP Mk 21-3', 30, '118+-1', 'Table I p.18; p.3; Figs 1-2'),
    ('Japanese Plate No. JE-50-3133', 'tested plate', 7.25, 'A', 'VH', '8" AP Mk 21-5', 30, '110-111', 'Table I p.18; p.3; Figs 1-2'),
    ('Average Quality U.S. Armor (Class A)', 'US average quoted for comparison', 7.25, 'A', 'US Class A', '8" AP Mk 21-3', 30, '112.8', 'Table I p.18; p.3'),
    ('U.S. Plate No. 1G469A1 (7.6" non cemented)', 'US comparison plate', 7.6, 'A', 'US Class A, non cemented', '8" AP Mk 21-3', 30, '116-117', 'p.3'),
    ('U.S. Plate No. RR324 (7"/3" cemented)', 'US comparison plate', None, 'A', 'US Class A, cemented (7"/3" as printed)', '8" AP Mk 21-3', 30, '117+-1', 'p.3'),
    ('Average Quality U.S. Armor (Class A)', 'US average quoted for comparison', 7.25, 'A', 'US Class A', '8" AP Mk 21-5', 30, '109.7', 'Table I p.18; p.3'),
    ('Highest U.S. Plate No. 1G469A1 (7.6" non cemented)', 'US comparison plate', 7.6, 'A', 'US Class A, non cemented', '8" AP Mk 21-5', 30, '112+-1', 'p.3'),
    ('German Plate No. 33032 (8-1/2")', 'German comparison plate', 8.5, 'A', 'German (KC n/A per NavWeaps britUSGermanArmorTests)', '8" AP Mk 21-5', 30, '113+-1', 'p.3'),
    ('Japanese Plate No. JE-50-3124', 'tested plate', 13.0, 'A', 'VH', '14" AP Mk 16-8', 30, '87+-1', 'Table I p.18; p.3 (text line misprints the plate as "3133"); Figs 3-4'),
    ('Average Quality U.S. Armor (Class A)', 'US average quoted for comparison', 13.0, 'A', 'US Class A', '14" AP Mk 16-8', 30, '89.7', 'Table I p.18; p.3'),
    ('Japanese Plate No. JE-50-3113', 'tested plate', 15.0, 'A', 'VH', '14" AP Mk 16-8', 30, '82+-1', 'Table I p.18; p.4; Figs 5-6'),
    ('Average Quality U.S. Armor (Class A)', 'US average quoted for comparison', 15.0, 'A', 'US Class A', '14" AP Mk 16-8', 30, '89.6', 'Table I p.18; p.4'),
    ('German Plate No. 34563 (15")', 'German comparison plate', 15.0, 'A', 'German (KC n/A per NavWeaps britUSGermanArmorTests)', '14" AP Mk 16-8', 30, '97-98', 'p.4'),
    ('Japanese 26" Turret Face Plate', 'tested plate', 26.0, 'A', 'VH', '16" AP Mk 8-6', 0, '90+-3', 'Table I p.18; p.4; Figs 7-9'),
    ('Japanese Plate No. JE-50-3114', 'tested plate', 3.25, 'B', 'CNC1', '6" AP Mk 35-5', 30, '104-105', 'Table I p.18; p.4; Figs 10-11'),
    ('Average Quality U.S. Armor (Class B)', 'US average quoted for comparison', 3.25, 'B', 'US Class B', '6" AP Mk 35-5', 30, '111.8', 'Table I p.18; pp.4-5'),
    ('Japanese Plate No. JE-50-3116', 'tested plate', 3.0, 'B', 'CNC1 (basic open hearth)', '6" AP Mk 35-5', 30, '107+-1', 'Table I p.18; p.5; Figs 12-13'),
    ('Average Quality U.S. Armor (Class B)', 'US average quoted for comparison', 3.0, 'B', 'US Class B', '6" AP Mk 35-5', 30, '110.6', 'Table I p.18; p.5'),
    ('Highest U.S. Plate No. 051664', 'US comparison plate', 3.0, 'B', 'US Class B (3")', '6" AP Mk 35-5', 30, '114+-1', 'p.5'),
    ('Lowest U.S. Plate No. 54E424133', 'US comparison plate', 3.0, 'B', 'US Class B (3")', '6" AP Mk 35-5', 30, '106-107', 'p.5'),
    ('Japanese Plate No. JE-50-3120', 'tested plate', 3.25, 'B', 'NVNC', '6" AP Mk 35-5', 30, '101-102', 'Table I p.18; p.5; Figs 14-15'),
    ('Japanese Plate No. JE-50-3122', 'tested plate', 6.0, 'B', 'MNC', '8" AP Mk 21-3', 35, '98+-1', 'Table I p.18; p.5; Figs 16-17'),
    ('Average Quality U.S. Armor (Class B)', 'US average quoted for comparison', 6.0, 'B', 'US Class B', '8" AP Mk 21-3', 35, '107.2', 'Table I p.18; p.5'),
    ('Japanese Plate No. JE-50-3123', 'tested plate', 6.0, 'B', 'NVNC', '8" AP Mk 21-3', 35, '98+-1', 'Table I p.18; p.5; Figs 18-19'),
    ('Japanese Plate No. JE-50-3128', 'tested plate', 7.0, 'B', 'MNC', '8" AP Mk 21-3', 35, '94+-1', 'Table I p.18; p.6; Figs 20-21'),
    ('Average Quality U.S. Armor (Class B)', 'US average quoted for comparison', 7.0, 'B', 'US Class B', '8" AP Mk 21-3', 35, '105.4', 'Table I p.18; p.6'),
    ('German Plate No. 42711 (7" Class B)', 'German comparison plate', 7.0, 'B', 'German (Wh per NavWeaps britUSGermanArmorTests)', '8" AP Mk 21-3', 35, '105+-1', 'p.6'),
    ('Japanese Plate No. JE-50-3118', 'tested plate', 9.75, 'B', 'MNC', '12" AP Mk 18-1', 35, '94-95', 'Table I p.18 (gauge printed 9"); p.6 (9.75"); Figs 22-23'),
    ('Average Quality U.S. Armor (Class B)', 'US average quoted for comparison', 9.75, 'B', 'US Class B', '12" AP Mk 18-1', 35, '96.3', 'Table I p.18; p.6'),
    ('Japanese Plate No. JE-50-3108', 'tested plate', 12.0, 'B', 'NVNC', '14" AP Mk 16-8', 30, '91+-1', 'Table I p.18; p.6; Figs 24-25'),
    ('Highest U.S. Plate No. TT200 (13.5")', 'US comparison plate', 13.5, 'B', 'US Class B', '14" AP Mk 16-8', 30, '96-97', 'p.6'),
    ('Lowest U.S. Plate No. 9535 (13.5")', 'US comparison plate', 13.5, 'B', 'US Class B', '14" AP Mk 16-8', 30, '93.5-94.5', 'p.6'),
    ('Highest U.S. Plate No. 10882 (10.5")', 'US comparison plate', 10.5, 'B', 'US Class B', '14" AP Mk 16-8', 30, '95-96', 'p.6'),
    ('Lowest U.S. Plate No. 35E130A1 (10.5")', 'US comparison plate', 10.5, 'B', 'US Class B', '14" AP Mk 16-8', 30, '95+-1', 'p.6'),
    ('Average Quality U.S. Armor (13.5") (Class B)', 'US average quoted for comparison', 13.5, 'B', 'US Class B', '14" AP Mk 16-8', 30, '95.1', 'Table I p.18 (listed against the 12" plate); p.6'),
    ('German Plate No. 42940 (12")', 'German comparison plate', 12.0, 'B', 'German (Wh per NavWeaps britUSGermanArmorTests)', '14" AP Mk 16-8', 30, '90+-1', 'p.6'),
]


def vl100(e, d, m, theta_deg):
    F = 6.0 * (e / d - 0.45) * (theta_deg ** 2 + 2000.0) + 40000.0
    return F * math.sqrt(e) * d / (41.57 * math.sqrt(m) * math.cos(math.radians(theta_deg)))


def dm(s):
    a, b = s.split('-')
    return int(a) + int(b) / 60.0


def lim_range(s):
    """'118+-1' -> (117,119); '110-111' -> (110,111); '112.8' -> (112.8,112.8)"""
    if '+-' in s:
        c, t = s.split('+-')
        return float(c) - float(t), float(c) + float(t)
    if '-' in s:
        a, b = s.split('-')
        return float(a), float(b)
    return float(s), float(s)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT
    with open(os.path.join(out, 'npg_5-47_japanese_heavy_armor_shots.csv'), 'w', newline='', encoding='utf-8') as f:
        cw = csv.writer(f)
        cw.writerow(['source_id', 'page_or_table', 'test_date', 'plate_id', 'plate_type_as_printed', 'plate_maker',
                     'plate_thickness_in', 'plate_gauge_as_printed', 'plate_hardness_or_notes', 'projectile_as_printed',
                     'projectile_diameter_in', 'projectile_weight_lb', 'projectile_weight_source', 'cap_as_printed',
                     'impact_no', 'obliquity_as_printed_deg_min', 'obliquity_deg_from_normal', 'striking_velocity_fps',
                     'penetration_as_printed', 'pct_VL_as_printed', 'outcome_as_printed', 'measured_limit_type',
                     'measured_limit_fps', 'plate_est_limit_pct_as_printed', 'remarks', 'legibility_note',
                     'check_VL100_fps_recomputed', 'check_pctVL_recomputed', 'url', 'archive_url'])
        est = {}
        for L in LIMITS:
            if L[1] == 'tested plate':
                pid = L[0].replace('Japanese Plate No. ', '').replace('Japanese 26" Turret Face Plate', 'Turret Face Plate')
                est[(pid, L[5])] = L[7]
        for (pid, proj, imp, ob, th, sv, pene, pct, rem, leg) in SHOTS:
            gauge, cls, typ, title, date, figs, pp = PLATES[pid]
            d, m, cap = PROJ[proj]
            theta = dm(ob)
            v100 = vl100(float(th), d, m, theta)
            cw.writerow([SRC, f'{figs} ({pp})', date, pid,
                         f'{title} (Class {cls}; analysis type {typ} per Table II)',
                         'Japanese (Kure Naval Arsenal / Kamegakubi Proving Ground stock, via US Naval Technical Mission to Japan)',
                         th, gauge,
                         'Class A = face-hardened (VH = Vickers hardened, non-cemented); Class B = homogeneous. Hardness surveys in Table VI of the report (not transcribed).',
                         proj.replace('Mk', 'Projectile Mark'), d, m,
                         'not printed in the shot tables; standard weight (NPG 3-47 Table I / BuOrd O.S. 696); reproduces printed %VL',
                         cap, imp, ob, f'{theta:.3f}', sv, pene, pct, rem,
                         'none for the single shot; plate limit is in plate_est_limit_pct_as_printed (see limits CSV)', '',
                         est.get((pid, proj), ''),
                         'US convention: obliquity measured from the plate normal. Comp. = complete penetration; Inc. = incomplete; SIP = stuck in plate.',
                         leg, f'{v100:.1f}', f'{100.0 * float(sv) / v100:.1f}', URL, URL_ARCHIVE])
    with open(os.path.join(out, 'npg_5-47_limits_and_reference_plates.csv'), 'w', newline='', encoding='utf-8') as f:
        cw = csv.writer(f)
        cw.writerow(['source_id', 'page_or_table', 'plate_as_printed', 'row_kind', 'plate_class_as_printed',
                     'plate_type_or_note', 'plate_gauge_in_used_for_conversion', 'projectile_as_printed',
                     'projectile_diameter_in', 'projectile_weight_lb', 'obliquity_deg_from_normal_nominal',
                     'measured_limit_type', 'limit_pct_of_OrdSk78841_as_printed',
                     'DERIVED_VL100_fps_at_nominal_gauge', 'DERIVED_limit_fps_low', 'DERIVED_limit_fps_high',
                     'derivation_note', 'url'])
        for (plate, kind, gauge, cls, typ, proj, ob, lim, page) in LIMITS:
            d, m, cap = PROJ[proj]
            if gauge is None:
                v100 = lo = hi = ''
                note = 'gauge at impact not unambiguous in source (7"/3" as printed) - no conversion attempted'
            else:
                v = vl100(gauge, d, m, float(ob))
                a, b = lim_range(lim)
                v100, lo, hi = f'{v:.0f}', f'{v * a / 100.0:.0f}', f'{v * b / 100.0:.0f}'
                note = ('DERIVED (not printed): limit % x VL100 from the report\'s formula (p.2) at the NOMINAL gauge and '
                        'nominal obliquity; for the tested Japanese plates prefer the per-shot thickness in the shots CSV')
            cw.writerow([SRC, page, plate, kind, f'Class {cls}', typ, '' if gauge is None else gauge,
                         proj.replace('Mk', 'Projectile Mark'), d, m, ob,
                         'Navy ballistic limit estimate (complete penetration, major portion of projectile through), expressed as % of Ord. Sk. 78841',
                         lim.replace('+-', '±'), v100, lo, hi, note, URL])
    print('shots:', len(SHOTS), 'limits:', len(LIMITS))
    # consistency report
    for (pid, proj, imp, ob, th, sv, _pene, pct, _rem, _leg) in SHOTS:
        d, m, cap = PROJ[proj]
        v100 = vl100(float(th), d, m, dm(ob))
        calc = 100.0 * float(sv) / v100
        flag = '' if abs(calc - float(pct)) <= 0.15 else '   <-- differs by %.2f' % (calc - float(pct))
        print(f'{pid:18s} {imp} ob={ob} e={th} V={sv} printed%={pct} recomputed%={calc:.2f}{flag}')


if __name__ == '__main__':
    main()
