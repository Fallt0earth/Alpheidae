"""Build the small hand-transcribed trial, specification and prediction CSVs.

Run from the project root:

    .venv/Scripts/python.exe tools/build_trial_csv_small_sets.py [OUTDIR]

Output (one function each):
  oklahoma             npg_1183-45_ex_oklahoma_classA_shots.csv / _limits.csv
  hood                 hood_1919_dno_trials.csv
  vickers12            adm186-169_vickers_12in_mk7a_vs_kc_20deg.csv
  montana              usn_1942_montana_20in_classA_barbette_plate_shots.csv
  vh_and_predictions   uk_atc_1947_japanese_vh_plate_3109_limits.csv and
                       okun_published_facehard80_predictions.csv
  usntmj               usntmj_o16_japanese_armor_acceptance_spec.csv,
                       usntmj_o19_type91_projectile_proof_conditions.csv,
                       usntmj_o19_table18_type91_penetrating_capabilities.csv,
                       usntmj_o16_20cm_type91_limit_FM_vs_obliquity.csv,
                       usntmj_type91_projectile_data.csv
  npg347               npg_3-47_table1_usn_ap_projectile_design_data.csv

All values are typed literals, exactly as printed in the cited sources;
nothing is fetched or parsed. DERIVED / CONVERTED / check_* columns are
labelled as such and are not source data.

The CSV(s) land in Docs/test_validation_data/ (or in OUTDIR when given);
their provenance notes are the .md files beside them. Re-running must
reproduce the committed CSVs byte for byte.
"""
import csv
import math
import os
import sys

OKUN = 'Copyright Nathan Okun; reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps'
PD = 'US Government work (public domain)'

DEFAULT_OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'Docs', 'test_validation_data')


def vl100(e, d, m, theta_deg):
    """NPG 'Ord. Sk. 78841' 100% velocity (formula printed in NPG Report 5-47 p.2)."""
    F = 6.0 * (e / d - 0.45) * (theta_deg ** 2 + 2000.0) + 40000.0
    return F * math.sqrt(e) * d / (41.57 * math.sqrt(m) * math.cos(math.radians(theta_deg)))


def dm(s):
    a, b = s.replace("'", '').split('°')
    return int(a) + int(b) / 60.0


def w(out, name, header, rows):
    with open(os.path.join(out, name), 'w', newline='', encoding='utf-8') as f:
        cw = csv.writer(f)
        cw.writerow(header)
        cw.writerows(rows)
    print(name, len(rows), 'rows')


def oklahoma(out):
    src = 'NPG-EDM-1183-45'
    url = 'http://www.navweaps.com/index_nathan/Oklahoma_Armor_plate.zip'
    page = 'Enclosure (A) TABLE I "Ex-OKLAHOMA Armor -- Summary of Ballistic Test Results" (Okun transcription, 2nd revision 8/10/2018)'
    plates = {
        '2753': ('Midvale Non-Cemented', 'The Midvale Company', '11/24/1944',
                 'C .55; surface Rc 49.5, max Rc 49.5; none >Rc 50; 51% >Rc 35; 18% unaffected back (back Rc 10.5-12.0) [Table II]'),
        '126-929-B1': ('Bethlehem CL. "A"', 'Bethlehem Steel Corporation', '11/25/1944',
                       'C .39; surface Rc 42, max Rc 57; 18% >Rc 50; 40% >Rc 35; 33% unaffected back (back Rc 8.5-14.0) [Table II]'),
        '128-559-B1': ('Bethlehem CL. "A"', 'Bethlehem Steel Corporation', '12/9/1944',
                       'C .41; surface Rc 48, max Rc 51.5; 7% >Rc 50; 32.5% >Rc 35; 18% unaffected back (back Rc 9.5-11.0) [Table II]'),
        '128-069-B1': ('Bethlehem CL. "A"', 'Bethlehem Steel Corporation', '1/20/1945',
                       'C .28; surface Rc 48, max Rc 53; 4.5% >Rc 50; 37.5% >Rc 35; 51% unaffected back (back Rc 9.0-15.5) [Table II]'),
    }
    shots = [
        ('2753', '29714', 'MOD 8', "29°40'", '13.57', '1529', '84.6', 'Comp.',
         'Projectile not recovered. Face spalled, cracked, & shattered. 23"x35" cartwheel thrown & thru opening. GRAIN.', ''),
        ('2753', '29729', 'MOD 8', "30°20'", '13.70', '1419', '77.3', 'Comp.',
         'Proj. effective--Nose cracked off. Face shattered. 37"x40" cartwheel thrown & thru opening. GRAIN.', 'EST. LIMIT: <77.3 %NBL'),
        ('126-929-B1', '29765', 'MOD 8', "29°40'", '13.50', '1349', '75.0', 'Inc.',
         'Proj. eff.--Nose/upper body shattered. 10"x10.5" thru opening. GRAIN. Lower left corner broke off thru impact.', ''),
        ('126-929-B1', '29769', 'MOD 8', "29°00'", '13.48', '1442', '81.0', 'Inc.',
         'Proj. not effective--Broken up. 12"x12" thru opening. GRAIN. Upper left corner broke off in line thru both impacts.', 'EST. LIMIT: >81.0 %NBL'),
        ('128-559-B1', '29869', 'MOD 8', "30°00'", '13.56', '1583', '87.3', 'Comp.',
         'Projectile not recovered. 53"x24" button thrown. GRAIN. Plate cracked to near vertical edge.', ''),
        ('128-559-B1', '29871', 'MOD 8', "28°00'", '13.60', '1442', '81.0', 'Comp.',
         'Projectile not recovered. 35"x39" button thrown. GRAIN. Plate cracked to top edge & corner broke off thru both impacts.', 'EST. LIMIT: <84.4 %NBL'),
        ('128-069-B1', '30341', 'MOD 1', "29°50'", '13.65', '1631', '89.8', 'Inc.',
         'Proj. not effective--Broken up. 13"x16" thru opening. GRAIN. 40"x40" button thrown. Plate cracked to near vertical edge.', ''),
        ('128-069-B1', '30347', 'MOD 4', "31°20'", '13.77', '1703', '90.8', 'Comp.',
         'Proj. effective & intact. 43"x45" button thrown. GRAIN. Large corner equaling 1/4th of plate broke off in line thru both impacts.',
         'EST. LIMIT: MOD 1 -- ~91.1 %NBL; MOD 4 -- <90.0 %NBL'),
    ]
    rows = []
    for (pid, imp, mod, ob, th, v, pct, pen, res, est) in shots:
        typ, maker, date, hard = plates[pid]
        theta = dm(ob)
        v100 = vl100(float(th), 14.0, 1500.0, theta)
        calc = 100.0 * float(v) / v100
        flag = ''
        if abs(calc - float(pct)) > 0.3:
            flag = (f'INTERNAL INCONSISTENCY IN SOURCE: printed V and %NBL disagree by the report formula (recomputed {calc:.1f}). '
                    'V/%NBL duplicate impact 29769 (1442 / 81.0) while the plate limit is given as <84.4 (Table I) / <84.0 (text); '
                    'a complete penetration at 81.0 would imply a limit <81.0. Treat this row as doubtful.')
        rows.append([src, page, date, pid, f'{typ} ID #{pid}; 13.5" Class "A" ex-OKLAHOMA side-belt plate (tapered; made 1912-14 per Okun)',
                     maker, th, hard, f'14" Mk 16 {mod} A.P. (1500 lb)', 14.0, 1500.0, 'AP cap (as fitted to Mk 16 mods; not described in source)',
                     imp, ob, f'{theta:.3f}', v, pen, pct, res, 'none for single shot', '', est, flag,
                     f'{v100:.1f}', f'{calc:.1f}', url])
    w(out, 'npg_1183-45_ex_oklahoma_classA_shots.csv',
      ['source_id', 'page_or_table', 'test_date', 'plate_id', 'plate_type_as_printed', 'plate_maker', 'plate_thickness_in',
       'plate_hardness_or_notes', 'projectile_as_printed', 'projectile_diameter_in', 'projectile_weight_lb', 'cap_as_printed',
       'impact_no', 'obliquity_as_printed', 'obliquity_deg_from_normal', 'striking_velocity_fps', 'penetration_as_printed',
       'pct_NBL_as_printed', 'outcome_as_printed', 'measured_limit_type', 'measured_limit_fps', 'plate_est_limit_as_printed',
       'remarks', 'check_VL100_fps_recomputed', 'check_pctNBL_recomputed', 'url'], rows)
    lim = [
        ('2753', '14" Mk 16 MOD 8', '<77.3', '[(<1396)]', 'text para 2 and Table I', ''),
        ('126-929-B1', '14" Mk 16 MOD 8', '>81.0', '[(>1463)]', 'text para 2 and Table I', ''),
        ('128-559-B1', '14" Mk 16 MOD 8', '<84.0', '[(<1517)]', 'text para 2 (Table I prints "<84.4 %NBL")', 'text and Table I disagree (84.0 vs 84.4)'),
        ('128-069-B1 (printed "126-069-B1" in the text summary)', '14" Mk 16 MOD 1', '~91.0', '[(~1643)]', 'text para 2 (Table I prints "~91.1 %NBL")', 'plate number misprinted in text summary; 91.0 vs 91.1'),
        ('128-069-B1 (printed "126-069-B1" in the text summary)', '14" Mk 16 MOD 4', '<90.0', '[(<1625)]', 'text para 2 and Table I', 'the only MOD 4 shot printed is a complete penetration at 90.8 %NBL'),
        ('Ave. WWII: modern 13.5" Class "A" armor made 1941-45 (average performance at 30 deg)', '14" Mk 16 MOD 8', '88.5', '[(1598)]', 'text para 2', 'reference average, not an ex-OKLAHOMA plate'),
        ('Ave. WWII: modern 13.5" Class "A" armor made 1941-45 (average performance at 30 deg)', '14" Mk 16 MOD 4', '~96.0', '[(~1734)]', 'text para 2', 'reference average; "Projectile not used for tests since early-1943"'),
    ]
    w(out, 'npg_1183-45_ex_oklahoma_classA_limits.csv',
      ['source_id', 'plate_as_printed', 'projectile_as_printed', 'obliquity_deg_from_normal_nominal', 'measured_limit_type',
       'limit_pct_NBL_as_printed', 'limit_fps_OKUN_BRACKETED_CONVERSION_as_printed', 'page_or_table', 'remarks', 'url'],
      [[src, a, b, 30, 'NPG estimated Navy ballistic limit as % of Ord. Sk. 78841 ("%NBL"); ft/s in brackets are Okun\'s conversions using FSTD 100% = 1806 ft/sec (nominal 13.5", 30 deg, 1500 lb)',
        c, d, e, f, url] for (a, b, c, d, e, f) in lim])


def hood(out):
    src = 'DNO-HOOD-TRIALS-1919'
    url = 'http://www.navweaps.com/index_nathan/HOOD%201919%20Armor%20Tests.pdf'
    pg = 'Appendix pp.30-34 of Okun PDF: Director of Naval Ordnance "Summary of \'HOOD\' Trials for Information of Post War Questions Committee" 26.9.1919, and Minute Sheet (Register No. G.0965/19) 29/3/20'
    hdr = ['source_id', 'page_or_table', 'test_date', 'series_trial', 'target_array_as_printed', 'first_plate_type_as_printed',
           'first_plate_thickness_in', 'projectile_as_printed', 'projectile_diameter_in', 'projectile_weight_lb',
           'cap_as_printed', 'angle_of_descent_as_printed_deg', 'obliquity_on_first_plate_deg_from_normal',
           'obliquity_basis', 'striking_velocity_fps', 'simulated_range_as_printed', 'outcome_as_printed',
           'measured_limit_type', 'measured_limit_fps', 'remarks', 'url']
    cap = 'A.P.C. (capped; mark not stated in the memo - "the new A.P.C. shells"). Weight not printed in the memo (Okun assumes 1910 lb Mk IIIA/VA "Greenboy").'
    A = '(1) 7" Armour + 1" H.T. Plate; (2) 2" H.T. Plate representing Main Deck Slope; (3) 3/4" H.T. Plate representing Bulkhead; (4) H.T. Plates representing Crown of Magazine (in the horizontal plane) [Diagram 2 "Sketch of actual target"]'
    rows = [
        [src, pg, 'before 26.9.1919', 'A (Upper belt 7" at Section 91) Trial 1', A + '; crown of magazine 1" H.T. in this trial (handwritten note on Diagram 1)',
         '7" Armour (+ 1" H.T. plate behind)', 7, '15" A.P.C. shell (marginal ms. note: fuzed/filled shell)', 15, '', cap, '20', '40',
         '40° marked on Diagram 2 between line of fire and plate normal (plate set 20° off vertical + 20° descent)', '1430', '19500 yards',
         'shell perforated and burst 40 feet behind 7" armour "in the magazine".', 'none (single shot; complete perforation of 7" armour, shell burst = fit to burst)', '',
         'One-sided bound: limit for perforation of the 7" armour array is below 1430 f.s. at 40°.', url],
        [src, pg, 'before 26.9.1919', 'A Trial 2', A + '; Magazine roof thickened from 1" to 2"',
         '7" Armour (+ 1" H.T. plate behind)', 7, '15" A.P.C. shell (marginal ms. note: fuzed/filled shell)', 15, '', cap, '20', '40',
         'as Trial 1', '1430', '19500 yards',
         'Shell perforated and burst 34 feet in rear of 7" armour. Roof plate blown to pieces.', 'none (single shot; complete perforation of 7" armour)', '',
         'One-sided bound as Trial 1.', url],
        [src, pg, 'before 26.9.1919 (result is reported in the 26.9.1919 memorandum)', 'A Trial 3',
         '(1) 7" Armour + 1" H.T. Plate; (2) 3" H.T. Plate representing Main Deck; (3) 2" H.T. Plate representing Main Deck Slope; (4) 3/4" H.T. Plate representing Bulkhead [Diagram 3]',
         '7" Armour (+ 1" H.T. plate behind)', 7, '15" A.P.C. weighted shell', 15, '', cap, '20', '40',
         '40° marked on Diagram 3; the 3" H.T. deck plate is shown struck at 70° from its normal', '1430 (not restated for Trial 3; heading value)', '19500 yards',
         'A weighted shell was used and the 3" H.T. plate representing main deck was wrecked but the shell did not penetrate and glanced off.',
         'none', '', 'The 7" armour was again perforated (shell reached the 3" deck plate); the 3" H.T. plate at about 70° defeated the shell.', url],
        [src, pg, 'before 26.9.1919', 'B ("HOOD\'S" decks, line B on Diagram 1) Trial 1',
         '2" H.T. Plate; [17\'-6" (ms. altered)]; 3" H.T. Plate; [13\']; 2" H.T. Plate (Magazine Roof) - each set 32° to the line of fire',
         '2" H.T. Plate (first of three)', 2, '15" A.P.C. weighted shell', 15, '', cap, '32 (typed figure altered by hand to 32)', '58',
         'DERIVED: 90° - 32° angle of descent on horizontal deck plates', '1350', '25500 yds',
         'Shell perforated all three plates and buried itself 8 ft. deep in the ground and was recovered intact.', 'none', '',
         'Homogeneous H.T. deck array (not face-hardened); multi-plate.', url],
        [src, pg, 'before 26.9.1919', 'B Trial 2',
         '2" H.T.; 30 lb + 50 lb + 40 lb H.T. plates (existing deck) plus 100 lb armour turret roof quality; 2" H.T. plate (magazine roof); spacings 17\'6" (ms.) and 13\'-0"',
         '2" H.T. Plate (first of three)', 2, '15" A.P.C. weighted shell', 15, '', cap, '32', '58',
         'DERIVED: 90° - 32°', '1350 ("Same as above only different target")', '25500 yds',
         'Shell perforated all plates and buried itself deep in the ground - probably it will be recovered whole.', 'none', '',
         'British plate weights: 40 lb = 1" nominal.', url],
        [src, pg, 'between 26.9.1919 and 29.3.1920', 'B Trial 3',
         '2" H.T. upper deck; 30 lb + 50 lb + 40 lb H.T. Steel present decks plus 3" Mild Steel, Total 6"; 2" H.T. Magazine crown; 32° / 18\' 6" / 32° / 13\' 0" / 32°',
         '2" H.T. Plate (first of three)', 2, '15" A.P.C. shell', 15, '', cap, '32', '58',
         'DERIVED: 90° - 32°', '1373', '',
         '15" A.P.C. shell perforated all plates, presumed "whole", shell being buried in ground and not recovered. The shell turned down about 15° while perforating the "armour" deck (i.e. centre plate of target).',
         'none', '', 'S.V. 1373 f.s. as typed on Minute Sheet No. 1 (29/3/20).', url],
    ]
    w(out, 'hood_1919_dno_trials.csv', hdr, rows)


def vickers12(out):
    src = 'ADM186-169-APPX-F (via Okun)'
    url = 'http://www.navweaps.com/index_nathan/Problems%20Involved%20in%20Evaluating%20Armor%20Penetration.rtf'
    pg = 'Table "VICKERS 12\" Mk VIIA APC SHELLS VS THREE NEW KC PLATES @ 20° OBLIQUITY (From APPENDIX \"F\" to Unknown Document in British National Archives File ADM186/169)" in Okun, "Problems Involved in Evaluating Armor Penetration" (8/29/2018)'
    data = [
        ('Vickers 6"', 6, 1, 'Yes', '960f/s', 'Hole 12.4" x 12"', 'Holing Only. Entire (= no significant damage).'),
        ('Vickers 6"', 6, 2, 'Yes', '774f/s', 'Pit 2.3" deep', 'Whole (= cavity intact) w/head snapped off.'),
        ('Vickers 6"', 6, 3, 'No', '970f/s', 'Pit 6.8" deep', 'Whole.'),
        ('Vickers 6"', 6, 4, 'No', '928f/s', 'Hole 15.5" x 13.5"', 'Holing Only. Whole.'),
        ('Vickers 6"', 6, 5, 'No', '952f/s', 'Pit 5.3" deep', 'Whole.'),
        ('Vickers 6"', 6, 6, 'No', '1028f/s', 'Hole 12" x 11"', 'Holing Only. Entire with no deformation.'),
        ('Vickers 6"', 6, 7, 'No', '1199f/s', 'Hole (size unknown)', 'Complete Penetration. Projectile #6 reshoot (!). Broke up (= in several or many pieces).'),
        ('Vickers 6"', 6, 8, 'No', '1069f/s', 'Hole 11.12" x 12.3"', 'Holing only. Whole.'),
        ('Vickers 8"', 8, 1, 'Yes', '1155f/s', 'Pit 1.3" deep', 'Broke Up.'),
        ('Vickers 8"', 8, 2, 'Yes', '1242f/s', 'Pit 2.1" deep', 'Broke Up.'),
        ('Vickers 8"', 8, 3, 'Yes', '1380f/s', 'Hole 19.3" x 14.9"', 'Partial Penetration. Broke Up.'),
        ('Vickers 8"', 8, 4, 'No', '1460f/s', 'Hole 15.4" x 17.6"', 'Partial Penetration. Broke Up.'),
        ('Vickers 8"', 8, 5, 'No', '1352f/s', 'Hole 15.5" x 14.1"', 'Holing Only. Broke Up.'),
        ('Vickers 8"', 8, 6, 'No', '1206f/s', 'Pit 2.25" deep', 'Broke Up.'),
        ('Vickers 8"', 8, 7, 'No', '1267f/s', 'Hole 14.3" x 13.2"', 'Complete Penetration. Whole. (!!!!)'),
        ('Brown 8"', 8, 1, 'Yes', '1258f/s', 'Pit 2" deep', 'Broke Up.'),
        ('Brown 8"', 8, 2, 'Yes', '1346f/s', 'Hole 18.6" x 14.6"', 'Complete Penetration. Broke Up.'),
        ('Brown 8"', 8, 3, 'No', '1258f/s', 'Pit 2.6" deep', 'Broke Up.'),
        ('Brown 8"', 8, 4, 'No', '1326f/s', 'Pit 4.4" deep', 'Broke Up.'),
        ('Brown 8"', 8, 5, 'No', '1344f/s', 'Hole 11.5" x 14.1"', 'Partial Penetration. Broke up.'),
    ]
    rows = []
    for (plate, t, n, capq, v, pd, pc) in data:
        maker = 'Vickers' if plate.startswith('Vickers') else 'Brown (as printed; presumably John Brown & Co.)'
        rows.append([src, pg, 'not stated (shells "made by Vickers at the end of WWI"; "new KC plates")', f'{plate} (new KC plate)', maker, t,
                     'British KC (cemented) armour, c.1918-19; no hardness data given',
                     'Vickers 12" Mk VIIA APC ("Greenboy")', 12, '854 (Full Weight); 747.4 w/o AP cap or windscreen',
                     f'CAP? = {capq}' + (' (fired with its hardened AP cap)' if capq == 'Yes' else ' (fired without AP cap)'),
                     n, 20, v.replace('f/s', ''), f'{pd} | {pc}', pd, pc, 'none for single shot', '',
                     'All projectiles lose their AP caps and windscreens on impact. Okun\'s reading: Vickers 8" plate NBL above 1460 f/s; Brown 8" plate NBL could be set to 1345 f/s; uncapped shatter velocity at 20° about 1100 f/s minimum.',
                     url, OKUN + ' (table transcribed by Okun from a Crown-copyright-expired Admiralty record)'])
    w(out, 'adm186-169_vickers_12in_mk7a_vs_kc_20deg.csv',
      ['source_id', 'page_or_table', 'test_date', 'plate_type_as_printed', 'plate_maker', 'plate_thickness_in',
       'plate_hardness_or_notes', 'projectile_as_printed', 'projectile_diameter_in', 'projectile_weight_lb', 'cap_as_printed',
       'test_no_on_plate', 'obliquity_deg_from_normal', 'striking_velocity_fps', 'outcome_as_printed', 'plate_damage_as_printed',
       'projectile_final_condition_as_printed', 'measured_limit_type', 'measured_limit_fps', 'remarks', 'url', 'copyright'], rows)


def montana(out):
    src = 'NAVWEAPS-OKUN-os751BalTests (section "Thicker Class A Plates")'
    url = 'http://www.navweaps.com/index_nathan/os751BalTests.php'
    hdr = ['source_id', 'page_or_table', 'test_date', 'plate_type_as_printed', 'plate_maker', 'plate_thickness_in',
           'plate_hardness_or_notes', 'projectile_as_printed', 'projectile_diameter_in', 'projectile_weight_lb', 'cap_as_printed',
           'obliquity_deg_from_normal', 'striking_velocity_fps', 'outcome_as_printed', 'measured_limit_type', 'measured_limit_fps',
           'remarks', 'url', 'copyright']
    pg = 'page text, section "Thicker Class A Plates" (Okun summary of 1942 NPG tests for the projected MONTANA class; no report number cited)'
    proj = '16" Mark 8 Mod 3 AP'
    rows = [
        [src, pg, '1942', 'Midvale Barbette Plate 8563, non-cemented Class "A"', 'Midvale', '20.64-20.88',
         '41% face of only 522 Brinell Hardness at the face surface and an abrupt face/back boundary', proj, 16, '2700 (page gives 2,700 lb for Mark 8 in general)', 'AP cap',
         '30.3', '2,011', 'projectile break its nose and crack open its lower body and explosive cavity without penetrating', 'none', '',
         'One of two impacts on this plate.', url, OKUN],
        [src, pg, '1942', 'Midvale Barbette Plate 8563, non-cemented Class "A"', 'Midvale', '20.64-20.88',
         '41% face of only 522 Brinell Hardness at the face surface and an abrupt face/back boundary', proj, 16, '2700 (page gives 2,700 lb for Mark 8 in general)', 'AP cap',
         '29.3', '2,084', 'had the same thing happen, except that its explosive cavity remained intact [i.e. nose broken, no penetration]', 'none', '',
         'Second impact on this plate.', url, OKUN],
        [src, pg, '1942', 'Bethlehem Barbette Plate 6C132A1, Class "A"', 'Bethlehem', '20.64',
         '52% face and a standard Thick Chill plate hardness contour', proj, 16, '2700 (page gives 2,700 lb for Mark 8 in general)', 'AP cap',
         '29', '2,101', 'the projectile completely penetrate except for its base around the driving band and base plug, which snapped off and remained stuck in the plate', 'none', '',
         'Okun: "These were the thickest US Class A plates ever tested." He extrapolates the O.S. 751 Table Ib 16" Mk 8 Mod 6 30° column to about 1,970 ft/sec (probably closer to 2,000 ft/sec for the Mod 3) for a 20.6" plate.',
         url, OKUN],
    ]
    w(out, 'usn_1942_montana_20in_classA_barbette_plate_shots.csv', hdr, rows)


def vh_and_predictions(out):
    url_rtf = 'http://www.navweaps.com/index_nathan/Comparison%20of%202%20Experimental%20Japanese%20VH%20Plates%20with%20standard%20VH%20%26%20US%20Class%20A%20Plates.rtf'
    url_hood = 'http://www.navweaps.com/index_nathan/HOOD%201919%20Armor%20Tests.pdf'
    # measured: British test of VH plate JE-50-3109
    hdr = ['source_id', 'page_or_table', 'test_date', 'plate_type_as_printed', 'plate_maker', 'plate_thickness_in',
           'plate_hardness_or_notes', 'projectile_as_printed', 'projectile_diameter_in', 'projectile_weight_lb', 'cap_as_printed',
           'obliquity_deg_from_normal', 'striking_velocity_fps', 'outcome_as_printed', 'measured_limit_type', 'measured_limit_fps',
           'remarks', 'url', 'copyright']
    src = 'UK-ATC-MINUTES-1947-11-20 Item 4 (via Okun)'
    pg = 'Okun RTF section III "Test Results" (his Reference 5: Minutes of the British Admiralty Armour Technical Committee Meeting on 11/20/1947, pp.1-3, "Item 4: Japanese Armour, Plate C #3109/NYC/6687 V.H. 15 Inches Thick")'
    note = ('Experimental Japanese VH plate NavTechJap No. JE-50-3109 (nominal 15" / "600-lb"); 39% face (Okun estimate from hardness diagram); 577 BHN at surface; back about 230 BHN. '
            'Actual thickness less than 15" (Okun estimates about 14.82"); the British adjusted the limits upward by 18 ft/sec to a true 15" plate.')
    rows = [
        [src, pg, '1947 (before 20 Nov 1947)', 'Japanese V.H. experimental plate "C" #3109, 15 inches thick (nominal)', 'Japanese (Kure)', '15 (adjusted value; actual thickness per impact not given)',
         note, 'British 15" Mk 17B APC', 15, '1944 (per Okun)', 'APC (Hadfield-type hard cap; standard, not stated to be Cardonald)', 30, '',
         'Four impact points. All three shells that failed to penetrate broke up; the single projectile that completely penetrated was "almost whole". Complete-penetration hole 15"x29.9" at the face and 34"x48" at the back; rejected impacts caused only minor bulging at the rear and some cracking.',
         'British "Penetration" limit ("Through Crack"), adjusted to true 15" plate', '1740',
         'Individual striking velocities are NOT given by Okun. Limit is a British committee estimate from 4 shots.', url_rtf, OKUN],
        [src, pg, '1947 (before 20 Nov 1947)', 'Japanese V.H. experimental plate "C" #3109, 15 inches thick (nominal)', 'Japanese (Kure)', '15 (adjusted value; actual thickness per impact not given)',
         note, 'British 15" Mk 17B APC', 15, '1944 (per Okun)', 'APC (Hadfield-type hard cap; standard, not stated to be Cardonald)', 30, '',
         'as above', 'British "Perforation" limit (= complete penetration = US Navy ballistic limit per Okun), adjusted to true 15" plate', '1800',
         'Okun also gives the metric values 530.4 m/sec (1740) and 548.6 m/sec (1800).', url_rtf, OKUN],
    ]
    w(out, 'uk_atc_1947_japanese_vh_plate_3109_limits.csv', hdr, rows)

    # Okun's own published FACEHARD v8.0 outputs (PREDICTIONS) - cross-check targets for the port
    hdrp = ['source_id', 'row_kind', 'program_as_printed', 'armor_selection_as_printed', 'projectile_selection_as_printed',
            'plate_thickness_in', 'backing_as_printed', 'projectile_as_printed', 'projectile_diameter_in',
            'projectile_total_weight_lb', 'projectile_body_weight_lb', 'obliquity_deg_from_normal', 'striking_velocity_fps',
            'predicted_quantity', 'predicted_value_as_printed', 'units', 'page_or_table', 'remarks', 'url', 'copyright']
    K = 'PREDICTION (program output published by Okun) - NOT a measurement'
    s1 = 'NAVWEAPS-OKUN-VH-plates-RTF (8/16/2018)'
    s2 = 'NAVWEAPS-OKUN-HOOD-1919-PDF (16 June 2019)'
    P = []

    def add(src, prog, arm, prj, t, back, pname, d, wt, wb, ob, vs, q, val, units, pg, rem, url):
        P.append([src, K, prog, arm, prj, t, back, pname, d, wt, wb, ob, vs, q, val, units, pg, rem, url, OKUN])

    r = 'section III "Test Results"'
    add(s1, 'FACEHARD v8.0', 'ARMOR SELECTION #10', 'US PROJECTILE SELECTION #19', 7.22, '', 'US 8" Mk 21 MOD 3 AP', 8, 335, '', 30, '', 'Holing Limit (HL)', '1424', 'ft/sec', r,
        'Printed with "(434 m/sec)". Okun treats the 7.22" experimental VH plate as "a Krupp late-1930s-production KC n/A plate". Body weight and striking velocity not stated. NOT reproduced by FACEHD80.EXE with these selections, which prints H1 = 1585 and H4 = 1506 ft/sec (okun_published_facehard80_exe_recheck.csv).', url_rtf)
    add(s1, 'FACEHARD v8.0', 'ARMOR SELECTION #10', 'US PROJECTILE SELECTION #19', 7.22, '', 'US 8" Mk 21 MOD 3 AP', 8, 335, '', 30, '', 'Navy Ballistic Limit (NBL)', '1742', 'ft/sec', r,
        'Printed with "(531 m/sec)". Compared by Okun with the NPG-measured 1843 +/-18 ft/sec.', url_rtf)
    add(s1, 'FACEHARD v8.0', 'ARMOR SELECTION #10 ("the KC n/A version of the VH plate")', 'US PROJECTILE SELECTION #20', 7.22, '', 'US 8" Mk 21 MOD 5 AP', 8, 335, '', 30, '', 'Holing Limit (HL)', '1506', 'ft/sec', r,
        'Source prints "(434 m/sec)" after 1506 ft/sec - metric value duplicated from the MOD 3 case (1506 ft/sec = 459 m/s): suspected source typo; ft/sec taken as printed.', url_rtf)
    add(s1, 'FACEHARD v8.0', 'ARMOR SELECTION #10 ("the KC n/A version of the VH plate")', 'US PROJECTILE SELECTION #20', 7.22, '', 'US 8" Mk 21 MOD 5 AP', 8, 335, '', 30, '', 'Navy Ballistic Limit (NBL)', '1656', 'ft/sec', r,
        'Source prints "(531 m/sec)" after 1656 ft/sec (1656 ft/sec = 504.7 m/s): suspected source typo. Compared with the actual NBL 1718-1734 ft/sec (Okun splits to 1725).', url_rtf)
    add(s1, 'FACEHARD v8.0', '"Average quality early-WWII Class A armor" (selection number not printed; menu item 20 by description)', '8" Mk 21 MOD 5 (selection #20 by the preceding paragraph)', 7.22, '', 'US 8" Mk 21 MOD 5 AP', 8, 335, '', 30, '', 'Navy Ballistic Limit (NBL)', '1693', 'ft/sec', r,
        'Printed with "(516 m/sec)". Okun compares with NPG Report 5-47 US-average NBL = 1713 ft/sec (522.1 m/sec).', url_rtf)
    add(s1, 'FACEHARD v8.0', '"Average quality early-WWII Class A armor" (selection number not printed; menu item 20 by description)', '8" Mk 21 MOD 3 (selection #19 by the preceding paragraph)', 7.22, '', 'US 8" Mk 21 MOD 3 AP', 8, 335, '', 30, '', 'Navy Ballistic Limit (NBL)', '1782', 'ft/sec', r,
        'Printed with "(543.2 m/sec)". Okun compares with NPG Report 5-47 US-average NBL = 1762 ft/sec (537.1 m/sec).', url_rtf)
    add(s1, 'FACEHARD v8.0', 'ARMOR SELECTION #10', 'BRITISH PROJECTILE #16', 15, '', 'British 15" Mk 17B APC (regular)', 15, 1944, '', 30, '', 'Holing Limit (HL)', '1557', 'ft/sec', r,
        'Printed "1557 ft/sec I474.6 m/sec)".', url_rtf)
    add(s1, 'FACEHARD v8.0', 'ARMOR SELECTION #10', 'BRITISH PROJECTILE #16', 15, '', 'British 15" Mk 17B APC (regular)', 15, 1944, '', 30, '', 'Navy Ballistic Limit (NBL)', '1657', 'ft/sec', r,
        'Printed with "(505.1 m/sec)". Compared with the British-calculated 1800 ft/sec.', url_rtf)
    add(s1, 'FACEHARD v8.0', 'ARMOR SELECTION #14 (British WWII CA)', 'BRITISH PROJECTILE #16', 15, '', 'British 15" Mk 17B APC (regular)', 15, 1944, '', 30, '', 'Holing Limit (HL)', '1654', 'ft/sec', r,
        'Printed "1654 ft/sec I504.1 m/sec)".', url_rtf)
    add(s1, 'FACEHARD v8.0', 'ARMOR SELECTION #14 (British WWII CA)', 'BRITISH PROJECTILE #16', 15, '', 'British 15" Mk 17B APC (regular)', 15, 1944, '', 30, '', 'Navy Ballistic Limit (NBL)', '1706', 'ft/sec', r,
        'Printed with "(516 m/sec)" (1706 ft/sec = 520 m/s).', url_rtf)
    add(s1, 'FACEHARD v8.0 (derived Q values)', 'n/a', 'n/a', '', '', '', '', '', '', '', '', 'Okun Q estimate, 7.22" experimental VH plate', '1.009', 'Q (relative plate quality)', r,
        '"((1725/1656)^1.21 = 1.051) x KC n/A\'s Q-value = 1.051 x 0.96 = 1.009". For the 15" plate: "((1800/1657)^1.21 = 1.105) x 0.96 = 1.061"; vs CA: "1.055 x 0.93 = 0.981".', url_rtf)

    h = 'pp.20-21 section B "7\" Upper Belt and Main Deck Tests"'
    add(s2, 'FACEHARD Version 8.0', '"WWI-type 7\" CA armor" (selection number not printed here; ARMOR SELECTION #12 is named on p.26 for "standard quality British late WWI CA")', '"standard 1910-lb GREENBOY 15\" Mk 3A or regular (not improved \'blue band\') Mk 5A APC shell" (selection number not printed)',
        7, '1" HT back and a 1" cement layer (as described p.22)', 'British 15" Mk 3A/5A APC', 15, 1910, 1719, 40, 1430, 'Remaining velocity', '634', 'ft/sec', h,
        'Shell "undamaged, though being reduced to a 1719-lb bare-nosed projectile".', url_hood)
    add(s2, 'FACEHARD Version 8.0', 'as above', 'as above', 7, '1" HT back and a 1" cement layer', 'British 15" Mk 3A/5A APC', 15, 1910, 1719, 40, 1430, 'Deflection (toward plate normal)', '9.22', 'degrees', h,
        '"deflected upward by 9.22 degrees, so that it now has an effective angle of fall of 10.78 degrees". FACEHD80.EXE prints Exit = 30.88 (a deflection of 9.12 degrees) for the inputs that reproduce the 634 ft/sec (okun_published_facehard80_exe_recheck.csv).', url_hood)
    add(s2, 'FACEHARD Version 8.0', 'as above but "plate quality [dropped] to that of a 6\" plate, with a 0.857 quality"', 'as above', 7, '1" HT back and a 1" cement layer', 'British 15" Mk 3A/5A APC', 15, 1910, 1719, 40, 1430, 'Deflection', '5.98', 'degrees', 'p.22',
        'What-if run by Okun to match the trial. What he typed is not stated; FACEHD80.EXE reproduces 5.98 degrees and 825 ft/sec when the plate is entered as 6 in thick (okun_published_facehard80_exe_recheck.csv).', url_hood)
    add(s2, 'FACEHARD Version 8.0', 'as above but "plate quality [dropped] to that of a 6\" plate, with a 0.857 quality"', 'as above', 7, '1" HT back and a 1" cement layer', 'British 15" Mk 3A/5A APC', 15, 1910, 1719, 40, 1430, 'Remaining velocity', '825', 'ft/sec', 'p.22',
        'What-if run by Okun to match the trial. What he typed is not stated; FACEHD80.EXE reproduces 5.98 degrees and 825 ft/sec when the plate is entered as 6 in thick (okun_published_facehard80_exe_recheck.csv).', url_hood)
    s = 'p.26 "SCENARIO #1"'
    add(s2, 'FACEHARD', 'ARMOR SELECTION #12 ("standard quality British late WWI CA")', 'GERMAN PROJECTILE SELECTION #15', 7, 'not stated for this scenario', '38cm Psgr.m.K. L/4,4 (14.96")', 14.96, 1764, 1500, 21.8, 1913, 'Remaining velocity', '1503', 'ft/sec', s,
        'Result as printed: "Shell undamaged, but AP cap and windscreen destroyed; Remaining Weight: 1500 lb". Reproduced by FACEHD80.EXE when the 7-in plate is given the 1-in HT + 1-in cement backing of the upper belt (1525 ft/sec without backing); see okun_published_facehard80_exe_recheck.csv.', url_hood)
    add(s2, 'FACEHARD', 'ARMOR SELECTION #12', 'GERMAN PROJECTILE SELECTION #15', 7, 'not stated for this scenario', '38cm Psgr.m.K. L/4,4 (14.96")', 14.96, 1764, 1500, 21.8, 1913, 'Exit angle from plate normal', '21.07', 'degrees', s,
        'Printed as "New Angle of Fall: 21.07 - 12 degrees = 9.07 degrees".', url_hood)
    s = 'pp.26-27 "SCENARIO #2"'
    add(s2, 'FACEHARD', 'ARMOR SELECTION #12', 'GERMAN PROJECTILE SELECTION #15', 12, 'not stated', '38cm Psgr.m.K. L/4,4 (14.96")', 14.96, 1764, 1500, 49, 1913, 'Holing Limit', '2107', 'ft/sec', s,
        'Result as printed: "Plate not holed (Incomplete Penetration) (2107 ft/sec = Holing Limit); Shell completely broken up." Obliquity from COS(Ob) = COS(45) x COS(12+9.8) -> 49 degrees.', url_hood)
    s = 'p.28 "SCENARIO #4"'
    add(s2, 'FACEHARD', 'ARMOR SELECTION #12 (by context)', 'GERMAN PROJECTILE SELECTION #15 (by context)', 7, 'not stated', '38cm Psgr.m.K. L/4,4 (14.96")', 14.96, 1764, 1500, '49 (by context: 45 degrees Target Angle and 12-degree tilt; obliquity not restated)', 1913, 'Remaining velocity', '1178', 'ft/sec', s,
        'Result as printed: projectile completely penetrates the 7" CA plate; "Shell completely intact with functioning fuze, with only AP cap and windscreen destroyed".', url_hood)
    add(s2, 'FACEHARD', 'ARMOR SELECTION #12 (by context)', 'GERMAN PROJECTILE SELECTION #15 (by context)', 7, 'not stated', '38cm Psgr.m.K. L/4,4 (14.96")', 14.96, 1764, 1500, '49 (by context)', 1913, 'Deflection angle', '6.57', 'degrees', s, '', url_hood)
    w(out, 'okun_published_facehard80_predictions.csv', hdrp, P)


def usntmj(out):
    u16 = 'https://www.fischer-tropsch.org/primary_documents/gvt_reports/USNAVY/USNTMJ%20Reports/USNTMJ-200E-0184-0239%20Report%200-16.pdf'
    u19 = 'https://www.fischer-tropsch.org/primary_documents/gvt_reports/USNAVY/USNTMJ%20Reports/USNTMJ-200E-0344-0416%20Report%200-19.pdf'
    FT = 3.280839895
    kind = 'SPECIFICATION (Japanese acceptance-test velocity) - NOT a fired shot'
    crit20 = 'Plate satisfactory at 20° (also applied to 30° tests vs. 46cm) "if the projectile penetrates no deeper into the plate than the shoulder of the projectile (meaning forward bourrelet, not thread-shoulder)" and the plate is not cracked or broken.'
    crit55 = 'Plate satisfactory at 55° or more "if the plate is not penetrated, but a fragment of the projectile may penetrate the back of the plate" and the plate is not cracked or broken.'
    rows = []

    def add(tbl, page, use, t_mm, t_note, proj, ob, v, crit, rem=''):
        rows.append(['USNTMJ-O-16', kind, tbl, page, use, t_mm, f'{t_mm / 25.4:.2f}' if t_mm else '', t_note,
                     f'{proj} Type 91 AP', ob, v, f'{float(v) * FT:.0f}' if v.replace('.', '').isdigit() else '', crit, rem, u16])

    pA = 'Enclosure (B) p.30, table A'
    side = [(400, '40cm', '395', ''), (375, '40cm', '375', 'thickness PRINTED "475mm" between the 400mm and 350mm rows - evident misprint for 375mm; value 375 kept with this flag'),
            (350, '40cm', '355', ''), (325, '40cm', '335', ''), (325, '36cm', '385', ''), (300, '36cm', '360', ''), (275, '36cm', '335', ''),
            (250, '36cm', '310', ''), (150, '20cm', '355', ''), (125, '20cm', '305', ''), (100, '20cm', '260', ''), (100, '15.5cm', '315', ''),
            (75, '15.5cm', '265', '')]
    for (t, p, v, n) in side:
        add('A. Standard impact velocities, for plate used for side protection (m/s)', pA, 'vertical (side) protection', t, n, p, 20, v, crit20,
            'Standard obliquity for vertical protection 20° ("Except when plate thickness is less than 75mm"). "No distinction is made ... between face-hardened and homogeneous armor"; "most vertical armor heavier than 275mm (11\") is face-hardened" (O-16 p.21).')
    rows.append(['USNTMJ-O-16', kind, 'A. side protection', pA, 'vertical (side) protection', '', '', '400mm and over', '40cm column', 20, 'As directed', '', crit20,
                 'The Chief directed the 46cm Type 94 for these plates; obliquity changed from 20 to 30° when the 46cm projectile was used (pp.29-30). No velocities recorded.', u16])
    rows.append(['USNTMJ-O-16', kind, 'A. side protection', pA, 'vertical (side) protection', '', '', '225mm, 200mm, 175mm', '36cm / 20cm columns', 20, 'As directed by the Chief of Navy Technical Dept.', '', crit20,
                 '"No requirement for this [gauge] as practically no vertical armor of this gauge was made" (p.29).', u16])
    pB = 'Enclosure (B) p.31, table B'
    horiz = [(200, '40cm', '400', 55), (175, '40cm', '360', 55), (150, '40cm', '315', 55), (150, '36cm', '365', 55), (125, '36cm', '315', 55),
             (100, '36cm', '265', 55), (100, '20cm', '405', 55), (75, '20cm', '320', 55), (75, '15.5cm', '415', 55), (50, '15.5cm', '230', 55),
             (50, '15.5cm', '330', 65), (35, '15.5cm', '250', 65)]
    for (t, p, v, ob) in horiz:
        add('B. Standard impact velocities for plates used for horizontal protection, in meters per second', pB, 'horizontal protection', t,
            '*when impact angle is 65°' if ob == 65 else '', p, ob, v, crit55,
            'Standard obliquity for horizontal protection 55° ("Except when plate thickness is less than 50mm; angle is 65°").')
    rows.append(['USNTMJ-O-16', kind, 'B. horizontal protection', pB, 'horizontal protection', '', '', '200mm and over', '40cm column', 55, 'As directed', '', crit55, '46cm AP Type 94 directed.', u16])
    pM = 'Enclosure (B) p.32, Administrative Equipment Order 19 March 1943 (Minister of the Navy, 1943)'
    for (t, p, v) in [(75, '20cm', '320'), (60, '20cm', '230'), (60, '15.5cm', '290'), (50, '15.5cm', '230')]:
        add('1943 modification: horizontal protection 50mm to 75mm', pM, 'horizontal protection', t,
            '"20cm Type 91 A.P. Proj. for 60 to 75mm; 15.5cm Type 91 A.P. Proj. for 50 to 60mm"', p, 55, v, crit55,
            'Supersedes table B for 50-75 mm "for the time being". Obliquity not restated in the order (55° is the standard for horizontal protection >= 50mm).')
    w(out, 'usntmj_o16_japanese_armor_acceptance_spec.csv',
      ['source_id', 'row_kind', 'table_as_printed', 'page_or_table', 'plate_use_as_printed', 'plate_thickness_mm', 'plate_thickness_in_CONVERTED',
       'thickness_note', 'projectile_as_printed', 'obliquity_deg_from_normal', 'spec_velocity_m_per_s_as_printed', 'spec_velocity_fps_CONVERTED',
       'pass_criterion_as_printed', 'remarks', 'url'], rows)

    # O-19 projectile proof conditions actually used (p.52) + Table XVIII
    k2 = 'SPECIFICATION (Japanese Type 91 projectile proof condition regularly used) - NOT a fired shot'
    crit = 'Projectile specification: "a complete penetration with the explosive cavity intact" (O-19 p.50). "The specification velocities were claimed to be approximately 40 m/s or 130 f/s above the limit velocity except for the 18\" projectile which had close to 200 f/s margin" (p.55). F.M.s exceeds the limit F.M. "by roughly 10% (somewhat more in the case of the 18\" projectile)" (p.51).'
    r19 = [
        ['USNTMJ-O-19', k2, 'p.52 list preceding Table XVII', '18" Proj. (46cm Type 91)', 18.07, 3215, 'VH', 410, '16.12', 30, '525', '1723', '337.8', '1109', '1.554', crit, 'Earlier specification 37° and F.M.s about 1.38 "failed more often than it passed"; obliquity reduced 37° -> 33° -> 30° and F.M.s raised to 1.554 (pp.52, 55).', u19],
        ['USNTMJ-O-19', k2, 'p.52 list preceding Table XVII', '16" Proj. (40cm/41cm Type 91)', 16.11, 2242, 'VH', 380, '14.96', 20, '480', '1575', '350.1', '1149', '1.371', crit, '', u19],
        ['USNTMJ-O-19', k2, 'p.52 list preceding Table XVII', '14" Proj. (36cm Type 91)', 13.97, 1480, 'VH', 330, '13.0', 20, '485', '1591', '353', '1154', '1.378', crit, '', u19],
        ['USNTMJ-O-19', k2, 'p.52 list preceding Table XVII', '8" Proj. (20cm Type 91)', 7.96, 277, 'NVNC', 100, '3.94', 30, '350', '1148', '232', '761', '1.509', crit, '"Attention is invited to the relatively mild test conditions for the 8\" projectile" (p.55).', u19],
        ['USNTMJ-O-19', k2, 'p.52 list preceding Table XVII', '6" Proj. (15.5cm Type 91)', 6.07, 123, 'NVNC', 75, '2.95', 30, '', '', '', '', 'about same as for 8" projectile', crit, '"No accurate data available."', u19],
    ]
    w(out, 'usntmj_o19_type91_projectile_proof_conditions.csv',
      ['source_id', 'row_kind', 'page_or_table', 'projectile_as_printed', 'projectile_bourrelet_diameter_in_TableIX', 'projectile_weight_lb_TableIX',
       'plate_type_as_printed', 'plate_thickness_mm', 'plate_thickness_in_as_printed', 'obliquity_deg_from_normal', 'Vs_spec_m_per_s_as_printed',
       'Vs_spec_fps_as_printed', 'Vd_DeMarre_m_per_s_as_printed', 'Vd_DeMarre_fps_as_printed', 'FMs_as_printed', 'criterion_and_margin_as_printed',
       'remarks', 'url'], r19)
    k3 = 'TABLE XVIII "Penetrating Capabilities" (meaning of the velocity not defined in the table; thickness/angle pairs match specification conditions of Table XVII) - NOT a fired shot'
    r18 = [
        ['USNTMJ-O-19', k3, 'Table XVIII p.53', '18.1/45 cal', '7.4', '2560', '18.1', '77', '3,212', '44,700', 'Hardened', '22.05', '1,822', '16.5', 'Against armor plate', u19],
        ['USNTMJ-O-19', k3, 'Table XVIII p.53', '16.1/45 cal', '6.5', '2560', '16.1', '68.5', '2,242', '41,900', 'Cemented', '18.1', '1,610', '22', 'Against armor plate', u19],
        ['USNTMJ-O-19', k3, 'Table XVIII p.53', '14.0/45 cal', '7.4', '2530', '14.0', '60.0', '1,480', '38,800', 'Hardened', '16.15', '1,763', '16.5', 'Against armor plate', u19],
        ['USNTMJ-O-19', k3, 'Table XVIII p.53', '8.0/50 cal', '9.5', '2740', '7.97', '35.7', '276', '31,620', 'New Non Cemented', '6.5', '1,553', '30', 'Against armor plate', u19],
        ['USNTMJ-O-19', k3, 'Table XVIII p.53', '6.1/65 cal', '9.1', '3020', '6.075', '26.74', '123', '30,000', 'New Non Cemented', '3.94', '2,224', '60', 'Against armor plate', u19],
    ]
    w(out, 'usntmj_o19_table18_type91_penetrating_capabilities.csv',
      ['source_id', 'row_kind', 'page_or_table', 'gun_caliber_as_printed', 'size_of_cavity_pct_of_shell', 'muzzle_velocity_fps', 'diameter_in',
       'total_length_in', 'total_weight_lb', 'maximum_range_yds', 'armor_type_Vickers_as_printed', 'armor_thickness_in', 'mean_impact_velocity_fps',
       'striking_angle_as_printed', 'use', 'url'], r18)
    # FM vs obliquity (O-16 p.19)
    fm = [(0, '1.30'), (10, '1.30'), (20, '1.32'), (30, '1.37'), (40, '1.48'), (50, '1.72'), (55, '1.92'), (60, '2.17'), (65, '2.49'), (70, '2.91')]
    w(out, 'usntmj_o16_20cm_type91_limit_FM_vs_obliquity.csv',
      ['source_id', 'row_kind', 'page_or_table', 'projectile_as_printed', 'projectile_bourrelet_diameter_in', 'projectile_weight_lb',
       'plate_type_as_printed', 'obliquity_deg_from_normal', 'limit_FM_as_printed', 'definition_as_printed', 'remarks', 'url'],
      [['USNTMJ-O-16', 'MEASURED-LIMIT SUMMARY (Japanese limit Figure of Merit, from captured document ND50-3178)', 'p.18 para 2c / p.19 table',
        '20cm (8") projectile, Type 91', 7.96, 277, 'homogeneous armor (NVNC and MNC)', ob, v,
        'Limit velocity = F.M. x Vd, with Vd = 1530 D^0.75 T^0.70 / P^0.50 (Vd m/s; D, T in decimeters; P in kg) or about 1020 D^0.75 T^0.70 / P^0.50 (ft/sec, inches, pounds). "The F.M. values for Limit Velocity are based on criteria similar to that used by the U.S. Navy, i.e., a major portion of the projectile penetrating with zero remaining velocity."',
        '"Apparently, the F.M. had a negligible variation with e/d at constant obliquity." No plate thicknesses or individual shots are given.', u16] for (ob, v) in fm])
    # projectile data
    pd_rows = [
        ['USNTMJ-O-19', 'Table IX p.30', '40cm Type 94 (actually 46cm / 18.1")', '18.07', '77.0', '3215', '52.6', '1.6', '?', '', '2560', u19],
        ['USNTMJ-O-19', 'Table IX p.30', '40cm', '16.11', '68.4', '2242', '32.8', '1.5', '358', '16.', '2560', u19],
        ['USNTMJ-O-19', 'Table IX p.30', '36cm', '13.97', '60.1', '1480', '24.5', '1.7', '229', '15.5', '2530', u19],
        ['USNTMJ-O-19', 'Table IX p.30', '20cm', '7.96', '35.7', '277', '6.85', '2.5', '17', '6.', '2740', u19],
        ['USNTMJ-O-19', 'Table IX p.30', '15.5cm', '6.07', '26.7', '123', '2.54', '2.1', '?', '', '3020', u19],
        ['USNTMJ-O-16', 'table p.17 (K. Ballistic Tests, 1a)', '40cm Type 94', '18.07', '', '3210', '', '', '', '', '', u16],
        ['USNTMJ-O-16', 'table p.17', '40cm/45 cal', '16.11', '', '2245', '', '', '', '', '', u16],
        ['USNTMJ-O-16', 'table p.17', '36cm/45 cal', '13.96', '', '1482', '', '', '', '', '', u16],
        ['USNTMJ-O-16', 'table p.17', '20cm/50 cal', '7.96', '', '277', '', '', '', '', '', u16],
        ['USNTMJ-O-16', 'table p.17', '15.5cm/50 cal', '6.07', '', '123', '', '', '', '', '', u16],
    ]
    w(out, 'usntmj_type91_projectile_data.csv',
      ['source_id', 'page_or_table', 'projectile_as_printed', 'bourrelet_diameter_in', 'total_length_in', 'weight_lb', 'filler_TNA_lb',
       'filler_pct_wt', 'cap_and_windshield_lb', 'cap_and_windshield_pct_wt', 'initial_velocity_fps', 'url'], pd_rows)


def npg347(out):
    url = 'http://www.navweaps.com/index_nathan/AP_Metallurgical_Examination.pdf'
    hdr = ['source_id', 'page_or_table', 'projectile_as_printed', 'diameter_in', 'overall_length_in', 'body_length_in', 'cap_length_in',
           'loaded_wt_lb', 'body_wt_lb', 'cap_wt_lb', 'pct_cap_by_wt', 'pct_bursting_charge_by_wt', 'max_cap_hardness_BHN',
           'pct_windshield_by_wt', 'length_of_windshield_in', 'DERIVED_loaded_minus_cap_minus_windshield_lb', 'remarks', 'url']
    data = [
        ('8" AP Mk. 21-5', 8, 36, 23.2, 5.1, 335, 245, 58, 17.3, 1.5, 683, 1.3, 9.9),
        ('12" AP Mk. 18-1', 12, 54, 37.7, 5.5, 1140, 925, 124, 10.9, 1.5, 578, 1.2, 15.1),
        ('14" AP Mk. 16-8', 14, 56, 36.5, 6.0, 1500, 1203, 153, 10.2, 1.5, 578, 2.3, 23.7),
        ('16" AP Mk. 8-6', 16, 72, 49.8, 6.8, 2700, 2191, 312, 11.6, 1.5, 555, 1.2, 19.65),
    ]
    rows = []
    for r in data:
        derived = r[5] - r[7] - r[5] * r[11] / 100.0
        rows.append(['NPG-3-47', 'TABLE I "Design Data on Armor-piercing Projectiles", p.3 (PDF p.10)', *list(r), f'{derived:.1f}', 'DERIVED column = loaded wt - cap wt - (% windshield x loaded wt): the "body weight" in Okun\'s FACEHARD sense (projectile less cap and windscreen). ' 'The report\'s own "Body wt." is the bare steel body (excludes cap, windshield, filler, base plug/fuze, band). ' 'OCR of the DTIC scan misreads the 12" loaded weight as 1146; the page image reads 1140.', url])
    w(out, 'npg_3-47_table1_usn_ap_projectile_design_data.csv', hdr, rows)


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT
    oklahoma(out)
    hood(out)
    vickers12(out)
    montana(out)
    vh_and_predictions(out)
    usntmj(out)
    npg347(out)
