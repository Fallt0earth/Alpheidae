"""Build the transcription of Table I of NPG Report 2-46 (Hershey, 1946).

Run from the project root:

    .venv/Scripts/python.exe tools/build_trial_csv_npg_2_46.py [OUTDIR]

Output:
    npg_2-46_table1_3in_m79_vs_homogeneous.csv              152 rows, the 3-in AP M79
    npg_2-46_table1_3in_comm_mk3_ap_type_a_vs_homogeneous.csv   19 rows, the table's first page

Table I of NPG Report No. 2-46 (DTIC AD0310022): limit coefficients of 3-in
monobloc projectiles against homogeneous plate, eight report pages, each
scanned as two PDF pages (a left and a right half). ROWS holds the cells as
read from the scan; nothing in it is computed.

How it was read. In this scan the typewriter's 2 and 3 (and sometimes 3 and 5)
are hard to tell apart, so every page was keyed TWICE, by two transcribers who
did not see each other's work, each reading native-resolution crops of both
half-pages and applying the report's own identities (below). The two keyings
of all 171 rows - 2,052 cells - differed in two cells: one digit of an
uncorrected F on PDF pp.38-39, settled from the scan (see that row's note),
and the way a fraction glyph in one plate number was written down. A cell
that neither sight nor arithmetic settles is listed in its row's
legibility_note as "[a|b]" with the reading used first; a print that
contradicts the arithmetic is transcribed as printed and noted.

Checks (re-computations, not source data):
  U_check = (e/d) * F^2 * 1e-8    the report's limit energy function, with the
                                  corrected F where one is printed and the
                                  uncorrected F where the corrected cell is blank
  VL = F * sqrt(e) * d / (41.57 * sqrt(m) * cos(theta))
       with d = 3 in, e = 3*(e/d), m = 15 lb (ASSUMED M79 shot weight; the
       table does not print it). Not computed for the other projectiles.

The CSVs land in Docs/test_validation_data/ (or in OUTDIR when given); their
provenance note is npg_2-46_table1_3in_m79_vs_homogeneous.md beside them.
Re-running must reproduce the committed CSVs byte for byte.
"""
import csv
import math
import os
import sys

URL = 'https://apps.dtic.mil/sti/pdfs/AD0310022.pdf'
ARCH = 'https://web.archive.org/web/20240703000814/https://apps.dtic.mil/sti/pdfs/AD0310022.pdf'

DEFAULT_OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'Docs', 'test_validation_data')
M79_CSV = 'npg_2-46_table1_3in_m79_vs_homogeneous.csv'
OTHER_CSV = 'npg_2-46_table1_3in_comm_mk3_ap_type_a_vs_homogeneous.csv'

LIMIT_TYPE = ('plate penetration coefficient F(e/d,theta) at the Navy ballistic limit (uncorrected = actual plate and '
              'temperature; corrected = to 15 C and 115,000 psi tensile strength)')

# PDF page pair, row on that pair (1 = top), projectile as printed, plate
# number, footnote the row carries, tensile strength, theta, e/d, uncorrected
# F, its +- range, corrected F, U, Theta, cos theta, note.
# Pairs are in the table's own order, which the scan binds out of order:
# 36-37 (the table's first page), 38-39 (report p.20, the only page whose
# number survives), 40-41, 42-43, 44-45, 30-31, 32-33, 34-35. The order is
# the running order of the plate numbers.
ROWS = [
    ('36-37', 1, '3" Comm Mk 3', '7404A', '', '120000', '2', '.083', '21500', '500', '', '.428', '.956', '.999',
     'Corrected F column is blank on this page pair. U AS PRINTED CONTRADICTS THE ARITHMETIC: .083 x 21500^2 x 1e-8 = .384, printed .428 (4, flat-footed 2, 8 are each clear). No reading of e/d or F gives .428 (it needs F 22700 or e/d .0926; e/d .093 would give .430). The printed Theta .956 agrees with F 21500 at e/d .083 on the trend of the other rows, and the next row of the same plate has e/d .085, so the U cell looks like an error of the original. Transcribed as printed. Plate number: the second character is a 4 with a smudge on its crossbar.'),
    ('36-37', 2, '3" Comm Mk 3*', '7404A', 'Projectile with nose offset', '121000', '30', '.085', '23000', '500', '', '.450', '1.24', '.866',
     'Plate number is a ditto mark. The projectile is typed out with one asterisk.'),
    ('36-37', 3, '3" Comm Mk 3*', '56360', 'Projectile with nose offset', '123000', '0', '.214', '32100', '200', '', '2.21', '.897', '1.000',
     'Projectile is a ditto mark under row 2, which carries an asterisk; whether the ditto repeats the asterisk cannot be told from the print. Expanded literally here. Not settled by sight or arithmetic: projectile [3" Comm Mk 3*|3" Comm Mk 3]; plate_footnote [Projectile with nose offset|].'),
    ('36-37', 4, '3" Comm Mk 3*', '56360', 'Projectile with nose offset', '123000', '4', '.209', '31500', '300', '', '2.07', '.880', '.998',
     'Projectile, plate number and tensile strength are ditto marks. Projectile ditto: see row 3. Not settled by sight or arithmetic: projectile [3" Comm Mk 3*|3" Comm Mk 3]; plate_footnote [Projectile with nose offset|].'),
    ('36-37', 5, '3" Comm Mk 3*', '60919', 'Projectile with nose offset', '122000', '3', '.213', '34500', '300', '', '2.54', '1.038', '.999',
     'Projectile is a ditto mark. Projectile ditto: see row 3. Not settled by sight or arithmetic: projectile [3" Comm Mk 3*|3" Comm Mk 3]; plate_footnote [Projectile with nose offset|].'),
    ('36-37', 6, '3" Comm Mk 3*', '60919', 'Projectile with nose offset', '122000', '4', '.217', '35200', '500', '', '2.69', '1.063', '.998',
     'Projectile, plate number and tensile strength are ditto marks. Projectile ditto: see row 3. Not settled by sight or arithmetic: projectile [3" Comm Mk 3*|3" Comm Mk 3]; plate_footnote [Projectile with nose offset|].'),
    ('36-37', 7, '3" AP Type A**', '60919', 'Uncapped projectile', '122000', '10', '.212', '34000', '500', '', '2.45', '1.028', '.985',
     'Plate number and tensile strength are ditto marks. The projectile is typed out with two asterisks.'),
    ('36-37', 8, '3" AP Type A**', '60919', 'Uncapped projectile', '122000', '31', '.213', '30500', '500', '', '1.98', '.945', '.857',
     'Projectile is a ditto mark under row 7, which carries two asterisks; whether the ditto repeats them cannot be told from the print (rows 12 and 13 type the asterisks out on both lines). Expanded literally here. Plate number and tensile strength are ditto marks. Not settled by sight or arithmetic: projectile [3" AP Type A**|3" AP Type A]; plate_footnote [Uncapped projectile|].'),
    ('36-37', 9, '3" Comm Mk 3', '85830', '', '127000', '3', '.170', '28500', '1500', '', '1.38', '.887', '.998',
     'cos printed .998 where cos 3 = .9986 (the other three rows at 3 degrees print .999); within one unit. Plate number: 8, 5, 8 (open top), 3 (right-hand bowl), 0.'),
    ('36-37', 10, '3" AP Type A', '85830', '', '127000', '32', '.170', '29500', '1000', '', '1.48', '1.118', '.848',
     'Plate number is a ditto mark. The projectile is typed out with no asterisk.'),
    ('36-37', 11, '3" Comm Mk 3', '161855', '', '118000', '3', '.260', '35800', '200', '', '3.33', '.932', '.999',
     ''),
    ('36-37', 12, '3" AP Type A**', '161855', 'Uncapped projectile', '118000', '8', '.259', '33800', '200', '', '2.96', '.843', '.990',
     'Plate number and tensile strength are ditto marks. The projectile is typed out with two asterisks.'),
    ('36-37', 13, '3" AP Type A**', '161855', 'Uncapped projectile', '118000', '28.5', '.260', '33500', '500', '', '2.92', '.928', '.879',
     'Plate number and tensile strength are ditto marks. The projectile is typed out with two asterisks.'),
    ('36-37', 14, '3" Comm Mk 3', '189679', '', '109000', '1', '.126', '26300', '300', '', '.885', '1.000', '1.000',
     'U AS PRINTED CONTRADICTS THE ARITHMETIC: .126 x 26300^2 x 1e-8 = .872, printed .885 (8, 8, 5 each clear). F 26500 or e/d .128 would give .885, but neither is what the glyphs show. The printed Theta 1.000 lies on the trend of the other rows with F 26300 (with 26500 it would sit 2 to 4 % off), so the U cell looks like an error of the original. Transcribed as printed. Not settled by sight or arithmetic: F_unc [26300|26500]; F_unc_pm [300|500].'),
    ('36-37', 15, '3" Comm Mk 3', '624352', '', '125000', '3', '.203', '35500', '200', '', '2.56', '1.150', '.999',
     ''),
    ('36-37', 16, '3" Comm Mk 3', '624352', '', '125000', '6', '.205', '35200', '800', '', '2.54', '1.127', '.994',
     'Projectile and plate number are ditto marks. cos printed .994 where cos 6 = .9945; within one unit.'),
    ('36-37', 17, '3" Comm Mk 3', 'B2680-CA7', '', '145000', '2', '.088', '22500', '300', '', '.446', '1.001', '.999',
     'Projectile is a ditto mark. Plate number: the last character printed only in its upper half (top bar with left serif and the start of the stem); read as 7.'),
    ('36-37', 18, '3" Comm Mk 3', 'B2712-CA11', '', '145000', '0', '.069', '20500', '1000', '', '.290', '.972', '1.000',
     'Projectile and tensile strength are ditto marks.'),
    ('36-37', 19, '3" Comm Mk 3*', 'B2712-CA11', 'Projectile with nose offset', '145000', '34', '.070', '21500', '1000', '', '.324', '1.28', '.829',
     'Plate number and tensile strength are ditto marks. The projectile is typed out with one asterisk.'),
    ('38-39', 1, '3" AP M79', '1478', '', '123000', '30', '.655', '43300', '500', '', '12.28', '.988', '.866',
     'TS glyphs 2/3 ambiguous (1[2|3][2|3]000). e/d third digit and F digits resolved by U check: .655 x 43300^2 = 12.28.'),
    ('38-39', 2, '3" AP M79', '9473', '', '107000', '.5', '1.68', '51500', '500', '52600', '46.5', '1.000', '1.000',
     'Plate number last digit ambiguous (947[2|3]). Fc first digit degraded; 52600 confirmed by U check (46.5).'),
    ('38-39', 3, '3" AP M79', '10359', '', '91000', '.5', '1.225', '46200', '400', '50100', '30.7', '.992', '1.000',
     'Plate number third digit ambiguous (10[2|3]59). e/d 1.225 and U 30.7 confirmed by U check with Fc 50100. F_unc third digit ambiguous (46[2|3]00).'),
    ('38-39', 4, '3" AP M79', '10359', '', '92000', '20', '1.300', '45400', '200', '49100', '31.4', '.998', '.940',
     'e/d second digit resolved by U check (1.300 x 49100^2 = 31.3; 1.200 would give 28.9).'),
    ('38-39', 5, '3" AP M79', '10359', '', '92000', '30', '1.298', '43300', '300', '46800', '28.4', '.985', '.866',
     'TS printed as ditto mark. e/d confirmed by U check. F_unc digits ambiguous (4[2|3][2|3]00; 43300 read) and +- (300 read).'),
    ('38-39', 6, '3" AP M79', '10650', '', '104000', '30', '.669', '41500', '200', '42800', '12.25', '.962', '.866',
     'Fc second digit resolved by U check (.669 x 42800^2 = 12.25).'),
    ('38-39', 7, '3" AP M79', '40497', '', '112000', '29.7', '.489', '41200', '200', '41700', '8.50', '.988', '.869',
     'TS third digit ambiguous (11[2|3]000).'),
    ('38-39', 8, '3" AP M79', '40498', '', '127000', '29.5', '.502', '41500', '200', '', '', '', '',
     'e/d first digit degraded (.502 read). No corrected F, U, Theta or cos printed for this row.'),
    ('38-39', 9, '3" AP M79', '40500', '', '121000', '29.8', '.488', '41000', '200', '', '', '', '',
     'TS second digit ambiguous (1[2|3]1000). No corrected values printed.'),
    ('38-39', 10, '3" AP M79', '40502', '', '104000', '.5', '.495', '43900', '200', '45400', '10.21', '1.016', '1.000',
     'F_unc second digit ambiguous (4[2|3]900); 43900 fits the correction ratio of the neighbouring rows.'),
    ('38-39', 11, '3" AP M79', '40502', '', '104000', '20', '.495', '42100', '200', '43500', '9.37', '.990', '.940',
     'F_unc second digit ambiguous (4[2|3]100). U middle digit resolved by U check (9.37). Not settled by sight or arithmetic: F_unc_pm [200|300].'),
    ('38-39', 12, '3" AP M79', '40502', '', '104000', '30', '.490', '40200', '200', '41700', '8.52', '.992', '.866',
     'F_unc third digit: the first keying read 40300 and marked it 40[2|3]00, the second read 40200; on both half-pages the glyph has the flat foot of the 2s beside it, not the round bowl of the 3s: 40200. U last digit resolved by U check (8.52).'),
    ('38-39', 13, '3" AP M79', '40502', '', '105000', '38', '.488', '37700', '400', '38900', '7.39', '.950', '.788',
     'Leading digits of F_unc/Fc degraded (3 read); U check gives 7.38 for Fc 38900.'),
    ('38-39', 14, '3" AP M79', '40819', '', '117000', '29.5', '.507', '41300', '200', '41700', '8.82', '.978', '.870',
     'F_unc third digit ambiguous (41[2|3]00).'),
    ('38-39', 15, '3" AP M79', '40915', '', '123000', '1', '.493', '46500', '200', '45200', '10.07', '1.009', '1.000',
     'TS glyphs 2/3 ambiguous; 123000 is the value given for this plate in the report text (p.15) and Fig. 12 key. e/d last digit resolved by U check.'),
    ('38-39', 16, '3" AP M79', '40915', '', '124000', '8', '.502', '46200', '200', '44900', '10.12', '.997', '.990',
     'F_unc third digit ambiguous (46[2|3]00).'),
    ('38-39', 17, '3" AP M79', '40915', '', '125000', '14', '.490', '43900', '200', '44200', '9.57', '.995', '.970',
     'F_unc second digit ambiguous (4[2|3]900). Fc third digit resolved by U check (44200 -> 9.57).'),
    ('38-39', 18, '3" AP M79', '40915', '', '123000', '20', '.495', '42900', '200', '43100', '9.20', '.972', '.940',
     'Fc second digit resolved by U check (43100 -> 9.20).'),
    ('38-39', 19, '3" AP M79', '40915', '', '123000', '29.7', '.498', '41200', '200', '41800', '8.70', '.988', '.869',
     'Fc second digit degraded; 41800 confirmed by U check (8.70).'),
    ('38-39', 20, '3" AP M79', '40915', '', '124000', '40', '.497', '39500', '500', '39700', '7.84', '1.012', '.766',
     ''),
    ('38-39', 21, '3" AP M79', '40916', '', '113000', '29.5', '.498', '41300', '200', '41700', '8.66', '.983', '.870',
     'TS third digit ambiguous (11[2|3]000); F_unc third digit ambiguous (41[2|3]00); Theta last digit ambiguous (.98[2|3]).'),
    ('38-39', 22, '3" AP M79', '40917', '', '125000', '29.5', '.494', '41300', '200', '', '', '', '',
     'TS second digit ambiguous (1[2|3]5000). No corrected values printed.'),
    ('40-41', 1, '3" AP M79', '42024', '', '102000', '.5', '.368', '41400', '200', '43500', '6.96', '1.068', '1.000',
     'Left half broken on this row: the third digit of the tensile strength, the third digit of F_unc (4) and the +- digit. The tensile digit and the +- digit each keep the diagonal and flat foot of a 2 in both half-pages.'),
    ('40-41', 2, '3" AP M79', '42024', '', '102000', '20', '.370', '39200', '200', '41100', '6.25', '1.009', '.940',
     ''),
    ('40-41', 3, '3" AP M79', '42024', '', '102000', '30', '.368', '37300', '300', '39100', '5.63', '.996', '.866',
     ''),
    ('40-41', 4, '3" AP M79', '42024', '', '102000', '37', '.371', '35000', '300', '36700', '5.00', '.944', '.799',
     ''),
    ('40-41', 5, '3" AP M79', '42024', '', '103000', '41.5', '.369', '34900', '600', '36600', '4.95', '1.004', '.749',
     'Tensile strength reads 103000 although the six other rows of the group read 102000: its third digit is a clear 3 in both half-pages (round bowl, hooked tail, no flat foot), unlike the 2s above and below it. Printed U 4.95 against 4.943 computed (one unit high).'),
    ('40-41', 6, '3" AP M79', '42024', '', '102000', '44', '.370', '34700', '200', '36400', '4.90', '1.035', '.719',
     'The +- digit is mostly unprinted in both half-pages: an upper-left dot and a flat foot with an upturned right end remain, the shape of the 2s of this column and not the bowl of a 3. Nothing arithmetic checks the +- range. Not settled by sight or arithmetic: F_unc_pm [200|300].'),
    ('40-41', 7, '3" AP M79', '42024', '', '102000', '49', '.372', '36100', '200', '37900', '5.34', '1.227', '.656',
     'The +- digit is printed only in its foot (both half-pages): a flat, wavy foot as on the 2s of the column. Theta second decimal is broken: an upper-left dot, pieces of an arc and of a diagonal, and a foot; read 2. Not settled by sight or arithmetic: F_unc_pm [200|300]; Theta [1.227|1.237].'),
    ('40-41', 8, '3" AP M79', '42024', '', '115000', '0', '.367', '43000', '200', '42800', '6.72', '1.033', '1.000',
     "Theta last digit is broken; its upper stroke is the diagonal of this typewriter's 3 (as in the 3 beside it), not the left upright and top bar of a 5."),
    ('40-41', 9, '3" AP M79', '42024', '', '115000', '19.8', '.370', '41300', '200', '41100', '6.25', '1.008', '.941',
     ''),
    ('40-41', 10, '3" AP M79', '42024', '', '115000', '30', '.368', '37700', '200', '37500', '5.18', '.916', '.866',
     ''),
    ('40-41', 11, '3" AP M79', '55909', 'Brittle plate', '117000', '2', '.408', '43500', '500', '43200', '7.61', '.996', '.999',
     'Asterisk printed on the plate number (footnote: Brittle plate). theta is broken in both half-pages; the cosine (.999) fits 2 and 3 alike; the digit keeps the diagonal and flat foot of a 2.'),
    ('40-41', 12, '3" AP M79', '55909', 'Brittle plate', '117000', '31', '.435', '35900', '800', '35600', '5.51', '.764', '.857',
     'Plate number and footnote by ditto. e/d .435 on a plate whose other row reads .408: each is fixed by its own U.'),
    ('40-41', 13, '3" AP M79', '59533', '', '109000', '.5', '.809', '48000', '200', '48800', '19.27', '1.040', '1.000',
     'First digit of the plate number is broken at the top (a 5: left upright and bowl).'),
    ('40-41', 14, '3" AP M79', '59533', '', '109000', '20', '.807', '45500', '200', '46200', '17.23', '.994', '.940',
     'The projectile ditto mark is not printed on this row of the left half (a speck only); taken as ditto. Printed U 17.23 against 17.2249 computed (the product sits on the rounding edge).'),
    ('40-41', 15, '3" AP M79', '59533', '', '109000', '30', '.813', '44800', '600', '45500', '16.83', '1.044', '.866',
     ''),
    ('40-41', 16, '3" AP M79', '59533', '', '113000', '.5', '.813', '48500', '200', '48500', '19.12', '1.027', '1.000',
     "Theta is printed '1. ?7': the first decimal digit left no ink at all and the second is a fragment (upper-left dot, right-hand arc, a blob at the lower left). By sight alone the cell is 1.?27 or 1.?37. Not settled by sight or arithmetic: Theta [1.027|1.037|1.127|1.227]."),
    ('40-41', 17, '3" AP M79', '59533', '', '113000', '20', '.808', '46600', '200', '46700', '17.62', '1.015', '.940',
     "e/d is followed by a stray dash ('.808-') in both half-pages. Theta last digit is slightly broken; its upper-left upright makes it a 5, not a 3."),
    ('40-41', 18, '3" AP M79', '59533', '', '113000', '30', '.813', '45300', '300', '45400', '16.76', '1.039', '.866',
     ''),
    ('40-41', 19, '3" AP M79', '59533', '', '115000', '33', '.811', '44500', '300', '44400', '16.00', '1.026', '.839',
     'Tensile strength reads 115000 in a group whose three other rows read 113000: the third digit is a clear 5 on the left half (top bar, left upright, bowl). Corrected F is below uncorrected F on this row only of the group, which agrees with a tensile strength not below 115,000. Printed U 16.00 against 15.988 computed (one unit high). The first digit of e/d is broken on the left half (reads like a 3) and is an 8 on the right half.'),
    ('40-41', 20, '3" AP M79', '59533', '', '125000', '.5', '.813', '48100', '200', '47600', '18.42', '.989', '1.000',
     'Rows 20-23: the second digit of the tensile strength is a 2 on all four rows (upper-left dot, diagonal, flat foot; clearest on this row; broken on row 23). Soft observation: corrected/uncorrected F is .989 on these four rows, against .975 on the 126,000 rows of pp. 42-43 and .985-.993 on the 116,000-118,000 rows. The temperature term is not printed, so this does not contradict 125000, and the digit is neither a 1 nor a 3 by sight; noted for the reader.'),
    ('40-41', 21, '3" AP M79', '59533', '', '125000', '19.5', '.812', '47600', '200', '47100', '18.02', '1.027', '.943',
     'Three digits of this row are only partly printed, in both half-pages: the last digit of e/d, the last digit of U and the +- digit. Each is read from what remains (see resolved_by); the +- digit keeps its upper-left ball, specks of the diagonal and the flat foot of a 2. Compare with whole 2s and 3s before relying on this row: crops\\cmp41_U_r21_x10.png, crops\\cmp_ed_r21_x10.png, crops\\cmp_pm_x10.png. The third digit of F_unc (6) is broken.'),
    ('40-41', 22, '3" AP M79', '59533', '', '125000', '24.3', '.813', '46900', '300', '46400', '17.50', '1.032', '.911',
     ''),
    ('40-41', 23, '3" AP M79', '59533', '', '125000', '28', '.812', '45800', '200', '45300', '16.67', '1.015', '.883',
     'Printed U 16.67 lies between the 16.66 of e/d .812 and the 16.68 of e/d .813; the last digit of e/d is a clear 2 on the left half (diagonal and flat foot).'),
    ('40-41', 24, '3" AP M79', '70015', '', '110000', '2', '.238', '36300', '200', '36800', '3.22', '1.067', '.999',
     'The corrected/uncorrected ratio cannot separate F_unc 36300 from 36200; both 3s of F_unc are round with a hooked tail and no flat foot, in both half-pages.'),
    ('40-41', 25, '3" AP M79', '70015', '', '109000', '21', '.236', '33300', '200', '33900', '2.71', '.973', '.934',
     ''),
    ('40-41', 26, '3" AP M79', '70015', '', '109000', '31', '.235', '31100', '200', '31700', '2.36', '.936', '.857',
     "Theta is a clear .936 (flat-topped 3). The empirical Theta relation (report.md) predicts .928 from this row's e/d, corrected F and cos theta: +0.8 %, the largest residual on these four pages. Possibly an inconsistency of the original; transcribed as printed."),
    ('40-41', 27, '3" AP M79', '70015', '', '112000', '40', '.236', '30200', '200', '30500', '2.20', '.961', '.766',
     ''),
    ('40-41', 28, '3" AP M79', '70015', '', '109000', '46.5', '.236', '28800', '100', '29300', '2.03', '.985', '.688',
     "Corrected F is printed '293', then the left arc of a 0, then nothing (the ink fades out). Keyed 29300: every F of the table is a multiple of 100 and .236 x 29300^2 gives the printed U."),
    ('42-43', 1, '3" AP M79', '70015', '', '118000', '.5', '.236', '36900', '200', '36400', '3.13', '1.045', '1.000',
     ''),
    ('42-43', 2, '3" AP M79', '70015', '', '114000', '20', '.236', '34400', '200', '34300', '2.78', '.987', '.940',
     'Tensile strength reads 114000 while the four other rows of the group read 118000 (a clear 4 in both half-pages); the correction on this row (ratio .997 against .985-.987) agrees with a lower tensile strength.'),
    ('42-43', 3, '3" AP M79', '70015', '', '118000', '30', '.236', '32600', '200', '32100', '2.43', '.939', '.866',
     'The second digit of F_unc and the +- digit are broken on the left half and clear 2s on the right half. Theta middle digit is a flat-topped 3 with a broken bowl.'),
    ('42-43', 4, '3" AP M79', '70015', '', '118000', '38.2', '.236', '30400', '300', '30000', '2.13', '.903', '.786',
     'Printed U 2.13 against 2.124 computed (one unit high). e/d is .236 in both half-pages (on the left half the 6 carries its top curl as a bar; the 3 is broken).'),
    ('42-43', 5, '3" AP M79', '70015', '', '118000', '45', '.236', '30100', '200', '29700', '2.08', '.984', '.707',
     ''),
    ('42-43', 6, '3" AP M79', '83880', '', '122000', '4', '.244', '36900', '200', '', '3.32', '1.053', '.998',
     'Corrected F cell is blank; U agrees with the uncorrected F.'),
    ('42-43', 7, '3" AP M79', '85187', '', '87000', '.5', '1.016', '44300', '200', '48900', '24.3', '.992', '1.000',
     ''),
    ('42-43', 8, '3" AP M79', '85187', '', '87000', '30', '1.016', '41200', '200', '45500', '21.0', '.992', '.866',
     ''),
    ('42-43', 9, '3" AP M79', '85187', '', '87000', '35', '1.020', '40900', '200', '45100', '20.7', '1.030', '.819',
     ''),
    ('42-43', 10, '3" AP M79', '85187', '', '111000', '.5', '1.021', '48100', '200', '48800', '24.3', '.988', '1.000',
     ''),
    ('42-43', 11, '3" AP M79', '85187', '', '111000', '14', '1.020', '48200', '200', '48900', '24.4', '1.022', '.970',
     ''),
    ('42-43', 12, '3" AP M79', '85187', '', '110000', '19.8', '1.024', '46000', '300', '46600', '22.2', '.953', '.941',
     'Tensile strength reads 110000 (the two rows above: 111000), clear in both half-pages. The empirical Theta relation predicts .957 for this row (printed .953 is -0.43 %); the last digit is a 3 by sight (diagonal top, bowl, hooked tail) and the rounding of F and U can account for the difference.'),
    ('42-43', 13, '3" AP M79', '85187', '', '126000', '0', '1.007', '50000', '200', '48800', '24.0', '.992', '1.000',
     "Theta middle digit is over-inked: its top is open like this typewriter's 8, its lower half has the small off-centre counter and heavy tail of a 9. Not settled by sight or arithmetic: Theta [.992|.982]."),
    ('42-43', 14, '3" AP M79', '85187', '', '126000', '10', '1.002', '48700', '500', '47500', '22.6', '.954', '.985',
     'The last digit of e/d is broken on the left half and a clear 2 on the right half.'),
    ('42-43', 15, '3" AP M79', '85187', '', '126000', '14.2', '1.005', '48000', '200', '46800', '22.0', '.941', '.969',
     ''),
    ('42-43', 16, '3" AP M79', '87207', 'Brittle plate', '112000', '.5', '.806', '46000', '1000', '', '17.05', '.926', '1.000',
     'Asterisk printed on the plate number (footnote: Brittle plate). The +- range has four digits (1000). Corrected F cell is blank; U agrees with the uncorrected F. Theta middle digit is broken (pieces of the arc and of the diagonal, a flat foot): read 2.'),
    ('42-43', 17, '3" AP M79', '87207', 'Brittle plate', '112000', '30', '.806', '44500', '200', '', '15.96', '1.001', '.866',
     'Plate number and footnote by ditto. Corrected F cell is blank; U agrees with the uncorrected F. The third digit of Theta (0) is broken.'),
    ('42-43', 18, '3" AP M79', '87207', 'Brittle plate', '126000', '0', '.809', '44500', '500', '', '', '', '',
     'Plate number and footnote by ditto. Corrected F, U, Theta and cos theta are all blank on this row.'),
    ('42-43', 19, '3" AP M79', '87207', 'Brittle plate', '126000', '30', '.809', '43100', '500', '', '', '', '',
     'Plate number and footnote by ditto. Corrected F, U, Theta and cos theta are all blank on this row. The first digit of theta is a round 3 whose bowl is partly unprinted, so that its hooked tail stands apart like a dot before it (both half-pages); there is no cos theta to confirm it, but it has the shape of the 30 of row 17, which its cosine confirms, and no flat foot. The second digit of F_unc is likewise a 3 by sight only.'),
    ('42-43', 20, '3" AP M79', '87547', '', '131000', '1', '.650', '47300', '200', '', '14.55', '1.026', '1.000',
     'The first digit of the plate number has a closed lower loop and above it only a left prong, with two specks where a right prong would end: an open-topped 8 with a faint right side, or a 6. Read 8: the left prong and thick waist match the 8s of 87207 and 89004A, and the table runs in ascending plate-number order (..., 85187, 87207, this plate, 89002A), which 67547 would break. Nothing arithmetic checks it. Corrected F cell is blank; printed U 14.55 against 14.542 computed from the uncorrected F (one unit high). The second digit of the tensile strength is broken on both halves: a 3 (diagonal top, bowl, hooked tail), as on the row below. Not settled by sight or arithmetic: plate_number [87547|67547].'),
    ('42-43', 21, '3" AP M79', '87547', '', '131000', '30', '.652', '43800', '500', '', '12.52', '1.016', '.866',
     'Plate number by ditto. Corrected F cell is blank; printed U 12.52 against 12.508 computed from the uncorrected F (one unit high). The last digit of e/d is a broken 2 in both half-pages (specks of the arc, the diagonal, a flat foot). Not settled by sight or arithmetic: plate_number [87547|67547].'),
    ('42-43', 22, '3" AP M79', '89002A', '', '114000', '.5', '.993', '48200', '200', '48100', '23.0', '.964', '1.000',
     'The last digit of e/d is a 3 by sight in both half-pages (diagonal top, bowl, hooked tail); U cannot separate .993 from .992. The fifth character of the plate number is a broken 2 (diagonal and foot).'),
    ('42-43', 23, '3" AP M79', '89004A1', '', '117000', '.5', '.996', '49400', '200', '48900', '23.8', '.996', '1.000',
     'Theta first digit is a 9 with a part-filled loop.'),
    ('42-43', 24, '3" AP M79', '89004A', '', '116000', '0', '.990', '48600', '400', '48200', '23.0', '.967', '1.000',
     'The empirical Theta relation predicts .970 for this row (printed .967 is -0.3 %); digits clear.'),
    ('44-45', 1, '3" AP M79', '89001A7', '', '114000', '0', '1.010', '49300', '200', '49400', '24.7', '1.012', '1.000',
     ''),
    ('44-45', 2, '3" AP M79', '90940A1', '', '91000', '.5', '.664', '45400', '200', '47400', '14.92', '1.024', '1.000',
     "Soft check only (not used to decide a digit): corrected/uncorrected F = 1.044 for a plate printed at 91000 lb/in2, 24000 under the standard 115000, i.e. 0.18 % per 1000: half of what the only other plate far below 115000 on these two page pairs shows (F3076 at 85000: 1.110 = 0.37 % per 1000). Not clearly wrong (the temperature term is not printed), but the cells were read again on a ten-times enlargement of both halves: F_unc is 45400 (the second digit has the flat top and LEFT stem of a 5 on PDF p.44 and on PDF p.45), the tensile strength is a five-digit 91000 on PDF p.44 (cut to '1000' on PDF p.45), and F_corr 47400 is fixed by U. Transcribed as printed."),
    ('44-45', 3, '3" AP M79', '90940A', '', '111000', '.5', '.662', '47300', '500', '47400', '14.88', '1.024', '1.000',
     'U: last digit is an 8 with a weak right side (two counters, closed on the left).'),
    ('44-45', 4, '3" AP M79', '90940A2', '', '114000', '0', '.665', '47000', '300', '46900', '14.62', '1.002', '1.000',
     'Soft check: tensile 114000 is below 115000 yet F_corr is 100 below F_unc (the unprinted temperature term, presumably); digits re-read on both halves, F_corr is fixed by U.'),
    ('44-45', 5, '3" AP M79', '98193', '', '116000', '30', '.659', '43200', '200', '43000', '12.18', '.975', '.866',
     ''),
    ('44-45', 6, '3" AP M79', '107238', '', '119000', '2', '.455', '45800', '200', '', '9.55', '1.065', '.999',
     ''),
    ('44-45', 7, '3" AP M79', '107238', '', '119000', '30', '.455', '40700', '200', '', '7.54', '.970', '.866',
     "Tensile: the 9 is blotted on PDF p.44; the cut copy on PDF p.45 ('19000') also shows a 9 with no closed lower loop, and the row below is a clear 118000 on both halves."),
    ('44-45', 8, '3" AP M79', '107238', '', '118000', '35', '.460', '39800', '200', '', '7.29', '.977', '.819',
     ''),
    ('44-45', 9, '3" AP M79', '107238', '', '119000', '45', '.460', '41600', '200', '', '7.96', '1.239', '.707',
     'Theta: third digit broken; it ends in a bowl with no flat foot (not 2) and its upper stroke comes down on the right, as in a 3 (a 5 has its stem on the left).'),
    ('44-45', 10, '3" AP M79', '107716', '', '120000', '.5', '.666', '46800', '200', '', '14.60', '1.000', '1.000',
     ''),
    ('44-45', 11, '3" AP M79', '107716', '', '120000', '20', '.668', '44700', '200', '', '13.35', '.966', '.940',
     'Theta: the last two digits are over-inked, each with a small upper counter over a large loop; both look like 6, but the last one could be an 8. No arithmetic decides it. Not settled by sight or arithmetic: Theta [.966|.968].'),
    ('44-45', 12, '3" AP M79', '107716', '', '120000', '29.8', '.668', '42000', '200', '', '11.78', '.924', '.868',
     ''),
    ('44-45', 13, '3" AP M79', '107716', '', '120000', '34', '.666', '41900', '200', '', '11.70', '.963', '.829',
     ''),
    ('44-45', 14, '3" AP M79', '107716', '', '120000', '40', '.660', '42200', '200', '', '11.76', '1.061', '.766',
     ''),
    ('44-45', 15, '3" AP M79', '119652', '', '117000', '.5', '.326', '40300', '300', '', '5.29', '.990', '1.000',
     'Theta: the first 9 is badly formed (open top) but is a 9.'),
    ('44-45', 16, '3" AP M79', '119652', '', '117000', '30', '.326', '34900', '200', '', '3.97', '.857', '.866',
     'Theta: last digit damaged (a wedge at top left, specks, and a slanted stem with no foot): read as 7.'),
    ('44-45', 17, '3" AP M79', '125687', '', '118000', '0', '.206', '34300', '200', '', '2.42', '1.061', '1.000',
     ''),
    ('44-45', 18, '3" AP M79', '125687', '', '118000', '45', '.206', '29200', '500', '', '1.76', '1.087', '.707',
     ''),
    ('44-45', 19, '3" AP M79', '127804A1', '', '114000', '.5', '1.010', '48300', '300', '48200', '23.5', '.964', '1.000',
     'Soft check: tensile 114000 is below 115000 yet F_corr is 100 below F_unc, as in the next row and in row 4 (temperature term, presumably); digits re-read on both halves.'),
    ('44-45', 20, '3" AP M79', '127804A2', '', '114000', '.5', '1.010', '48500', '200', '48400', '23.7', '.972', '1.000',
     'Soft check: as row 19 (F_corr 100 below F_unc at 114000).'),
    ('44-45', 21, '3" AP M79', '140037', '', '125000', '0', '.202', '34600', '400', '', '24.2', '1.099', '1.000',
     'PRINT CONTRADICTS THE ARITHMETIC. U is printed 24.2 (decimal point after the 4; checked on a ten-times enlargement), ten times (e/d) x F^2 x 1e-8. The same holds for all five rows of plate 140037 (rows 21-25), while their Theta values go with the smaller, computed U. Transcribed as printed, not corrected.'),
    ('44-45', 22, '3" AP M79', '140037', '', '125000', '20.2', '.204', '32800', '500', '', '21.9', '1.047', '.938',
     'PRINT CONTRADICTS THE ARITHMETIC: U printed ten times too large (see row 21). Transcribed as printed.'),
    ('44-45', 23, '3" AP M79', '140037', '', '125000', '30', '.204', '31300', '200', '', '20.0', '1.026', '.866',
     'PRINT CONTRADICTS THE ARITHMETIC: U printed ten times too large (see row 21). Transcribed as printed.'),
    ('44-45', 24, '3" AP M79', '140037', '', '125000', '40', '.204', '29500', '500', '', '17.76', '1.030', '.766',
     'PRINT CONTRADICTS THE ARITHMETIC: U printed ten times too large (see row 21). Transcribed as printed.'),
    ('44-45', 25, '3" AP M79', '140037', '', '125000', '45', '.203', '30000', '400', '', '18.27', '1.155', '.707',
     "PRINT CONTRADICTS THE ARITHMETIC: U printed ten times too large (see row 21). Transcribed as printed. e/d is typed ':203', with a second dot above the decimal point, on both halves. Theta: last digit broken (top bar detached, no stem left, bowl starting at the left edge of the glyph): 5 more likely than 3; nothing decides it. Not settled by sight or arithmetic: Theta [1.155|1.153]."),
    ('30-31', 1, '3" AP M79', '149824', '', '128000', '1.5', '.403', '43000', '200', '', '7.45', '.991', '1.000',
     'Plate number: third digit blotted and run into the 8 beside it; large upper loop over a small dark blob, so 9 rather than 8, but 8 is not excluded. Not settled by sight or arithmetic: plate_number [149824|148824].'),
    ('30-31', 2, '3" AP M79', '149824', '', '124000', '14', '.396', '41900', '200', '', '6.95', '.979', '.970',
     'Plate number by ditto from row 1 (see its ambiguity). Not settled by sight or arithmetic: plate_number [149824|148824].'),
    ('30-31', 3, '3" AP M79', '149824', '', '128000', '20', '.402', '40100', '300', '', '6.46', '.917', '.940',
     'Plate number by ditto from row 1 (see its ambiguity). Not settled by sight or arithmetic: plate_number [149824|148824].'),
    ('30-31', 4, '3" AP M79', '149824', '', '128000', '30', '.400', '38500', '200', '', '5.93', '.921', '.866',
     'Plate number by ditto from row 1 (see its ambiguity). Not settled by sight or arithmetic: plate_number [149824|148824].'),
    ('30-31', 5, '3" AP M79', '149824', '', '124000', '34', '.396', '37800', '200', '', '5.66', '.932', '.829',
     'Plate number by ditto from row 1 (see its ambiguity). Not settled by sight or arithmetic: plate_number [149824|148824].'),
    ('30-31', 6, '3" AP M79', '149824', '', '128000', '37.8', '.400', '38000', '200', '', '5.78', '.984', '.790',
     'Plate number by ditto from row 1 (see its ambiguity). Not settled by sight or arithmetic: plate_number [149824|148824].'),
    ('30-31', 7, '3" AP M79', '158494', '', '106000', '0', '.0846', '19300', '500', '19800', '.332', '.795', '1.000',
     'Theta: the last digit is struck against the tail of the 9, which closes its bowl: a thin flat top bar as on a 5, a closed loop as on a 6. No arithmetic decides it. U: the first digit after the point is broken; .332 is what the arithmetic gives. Not settled by sight or arithmetic: Theta [.795|.796].'),
    ('30-31', 8, '3" AP M79', '167162', '', '116000', '.5', '1.373', '48600', '200', '48300', '32.0', '.893', '1.000',
     ''),
    ('30-31', 9, '3" AP M79', '694385', '', '130000', '30', '.244', '34200', '200', '', '2.85', '1.042', '.866',
     ''),
    ('30-31', 10, '3" AP M79', 'F1790', '', '115000', '30', '.662', '43900', '200', '43900', '12.77', '1.016', '.866',
     ''),
    ('30-31', 11, '3" AP M79', 'F3076', '', '85000', '0', '.657', '43700', '200', '48500', '15.46', '1.074', '1.000',
     ''),
    ('30-31', 12, '3" AP M79', 'F3076', '', '85000', '20', '.660', '40000', '200', '44400', '13.02', '.958', '.940',
     ''),
    ('30-31', 13, '3" AP M79', 'F3076', '', '85000', '29.8', '.657', '37900', '200', '42100', '11.65', '.932', '.868',
     ''),
    ('30-31', 14, '3" AP M79', 'F3076', '', '85000', '39.8', '.658', '35000', '200', '38900', '9.96', '.900', '.768',
     ''),
    ('30-31', 15, '3" AP M79', 'F3076', '', '85000', '44.8', '.658', '36400', '200', '40400', '10.73', '1.050', '.710',
     ''),
    ('30-31', 16, '3" AP M79', 'X9021', '', '120000', '.5', '1.068', '51600', '400', '50600', '27.4', '1.049', '1.000',
     ''),
    ('30-31', 17, '3" AP M79', 'X12904', '', '122000', '2', '.650', '46500', '300', '', '14.05', '.992', '.999',
     ''),
    ('30-31', 18, '3" AP M79', 'X12904', '', '122000', '29.8', '.650', '44700', '300', '', '12.99', '1.056', '.868',
     ''),
    ('30-31', 19, '3" AP M79', 'X16835', '', '132000', '3', '.431', '42800', '500', '', '7.90', '.951', '.999',
     'Plate number: the fifth character has lost its top and runs into the 8; what is left (a stroke coming down on the right into a bowl) is a 3 rather than a 5, but 5 is not excluded. Not settled by sight or arithmetic: plate_number [X16835|X16855].'),
    ('30-31', 20, '3" AP M79', 'X16835', '', '132000', '29.8', '.429', '39600', '300', '', '6.73', '.940', '.868',
     'Plate number by ditto from row 19 (see its ambiguity). Not settled by sight or arithmetic: plate_number [X16835|X16855].'),
    ('30-31', 21, '3" AP M79', 'X16919', '', '130000', '1', '.505', '46100', '300', '', '10.73', '1.040', '1.000',
     ''),
    ('30-31', 22, '3" AP M79', 'X16919', '', '130000', '30', '.505', '40700', '200', '', '8.37', '.936', '.866',
     ''),
    ('30-31', 23, '3" AP M79', 'X18305', '', '110000', '0', '.671', '46300', '300', '46800', '14.70', '.996', '1.000',
     ''),
    ('30-31', 24, '3" AP M79', 'X18305', '', '110000', '20', '.671', '44500', '200', '45000', '13.60', '.979', '.940',
     'F_corr: the last 0 is half faded (the lower right corner of this column is fading out).'),
    ('30-31', 25, '3" AP M79', 'X18305', '', '110000', '30', '.670', '42600', '200', '43100', '12.45', '.975', '.866',
     "F_corr: only '43' and a trace of the top of the third digit survive on the scan; 43100 comes from the arithmetic and is compatible with what is left."),
    ('30-31', 26, '3" AP M79', 'X18305', '', '110000', '34.5', '.669', '41700', '200', '42100', '11.86', '.978', '.824',
     "F_corr: only '4' and the left part of a 2 survive on the scan; 42100 comes from the arithmetic and is compatible with what is left. The ditto mark in the plate-number column is faint."),
    ('30-31', 27, '3" AP M79', 'X18305', '', '110000', '37', '.671', '41500', '200', '41900', '11.78', '.999', '.799',
     "F_corr: only '4' and a trace of a 1 survive on the scan; 41900 comes from the arithmetic and is compatible with what is left. Plate number: NO ditto mark is visible in this row (the one above is already faint); taken as the same plate X18305: no spacer line, same tensile strength, e/d .671. Not settled by sight or arithmetic: plate_number [X18305|blank]."),
    ('32-33', 1, '3" AP M79', 'X18305', '', '123000', '.5', '.669', '47000', '200', '46600', '14.52', '.987', '1.000',
     ''),
    ('32-33', 2, '3" AP M79', 'X18305', '', '123000', '20', '.669', '45200', '300', '44800', '13.43', '.971', '.940',
     'Projectile and plate number are ditto marks.'),
    ('32-33', 3, '3" AP M79', 'X18305', '', '123000', '29.8', '.668', '42800', '200', '42400', '12.02', '.942', '.868',
     'Projectile and plate number are ditto marks.'),
    ('32-33', 4, '3" AP M79', 'X19797', 'Laminated Plate', '127000', '1', '.513', '41500', '500', '', '8.84', '.839', '1.000',
     'Corrected F cell is blank; U follows from the uncorrected F. Projectile is a ditto mark.'),
    ('32-33', 5, '3" AP M79', 'X19797', 'Laminated Plate', '127000', '29.5', '.510', '40200', '500', '', '8.25', '.905', '.870',
     'Corrected F cell is blank; U follows from the uncorrected F. Projectile and plate number are ditto marks, so the asterisk (and its footnote) is carried by ditto.'),
    ('32-33', 6, '3" AP M79', 'DD36', '', '92000', '.5', '1.443', '48200', '200', '51700', '38.6', '1.012', '1.000',
     'Plate number is printed on the left half only and nothing arithmetic checks it; see resolved_by for its last character (6 with an ink-closed hook, not 8). Projectile is a ditto mark. Not settled by sight or arithmetic: plate_number [DD36|DD38].'),
    ('32-33', 7, '3" AP M79', 'DD36', '', '103000', '.5', '1.403', '49700', '200', '51300', '36.9', '1.004', '1.000',
     'Projectile and plate number are ditto marks (plate number: see row 6 for its last character). e/d 1.403 stands apart from the other two rows of this plate (1.443, 1.440); the print is unmistakable and the U of the row was computed with it. Not settled by sight or arithmetic: plate_number [DD36|DD38].'),
    ('32-33', 8, '3" AP M79', 'DD36', '', '110000', '.5', '1.440', '51000', '300', '51700', '38.5', '1.012', '1.000',
     'Projectile and plate number are ditto marks (plate number: see row 6 for its last character). Not settled by sight or arithmetic: plate_number [DD36|DD38].'),
    ('32-33', 9, '3" AP M79', 'DD37', '', '108000', '0', '1.35', '49100', '200', '50600', '34.6', '.988', '1.000',
     'Projectile is a ditto mark.'),
    ('32-33', 10, '3" AP M79', 'DD37', '', '108000', '0', '1.39', '49700', '200', '51300', '36.6', '1.008', '1.000',
     'Projectile and plate number are ditto marks.'),
    ('32-33', 11, '3" AP M79', 'DD37', '', '108000', '15', '1.36', '49500', '200', '51000', '35.4', '1.035', '.966',
     'Projectile and plate number are ditto marks. A stray ditto mark stands alone in the projectile column on the blank line between this row and the next (no other cell on that line; not counted as a row).'),
    ('32-33', 12, '3" AP M79', 'DD37', '', '127000', '0', '1.355', '52900', '500', '50700', '34.8', '.992', '1.000',
     'Projectile and plate number are ditto marks.'),
    ('32-33', 13, '3" AP M79', 'DD37', '', '135000', '0', '1.355', '54800', '500', '50800', '35.0', '.996', '1.000',
     'Projectile and plate number are ditto marks.'),
    ('32-33', 14, '3" AP M79', 'DD804', '', '109000', '30', '1.067', '47500', '200', '48600', '25.2', '1.118', '.866',
     'Projectile is a ditto mark.'),
    ('32-33', 15, '3" AP M79', 'GG125', '', '116000', '0', '1.61', '52500', '200', '52500', '44.4', '1.011', '1.000',
     'Projectile is a ditto mark.'),
    ('32-33', 16, '3" AP M79', 'GG125', '', '116000', '0', '1.63', '53000', '500', '53000', '45.8', '1.027', '1.000',
     'Projectile and plate number are ditto marks.'),
    ('32-33', 17, '3" AP M79', 'GG296', '', '97000', '3', '.819', '46100', '200', '48800', '19.5', '1.039', '.999',
     'Projectile is a ditto mark.'),
    ('32-33', 18, '3" AP M79', 'GG296', '', '97000', '20', '.823', '44400', '300', '47000', '18.18', '1.024', '.940',
     'Projectile and plate number are ditto marks.'),
    ('32-33', 19, '3" AP M79', 'GG296', '', '97000', '30', '.823', '43700', '500', '46300', '17.64', '1.079', '.866',
     'Projectile and plate number are ditto marks.'),
    ('32-33', 20, '3" AP M79', 'GG296', '', '103000', '30', '.824', '44000', '500', '45700', '17.22', '1.051', '.866',
     'Projectile and plate number are ditto marks.'),
    ('32-33', 21, '3" AP M79', 'GG296', '', '111000', '20', '.825', '45700', '100', '46300', '17.70', '.994', '.940',
     'Projectile and plate number are ditto marks.'),
    ('34-35', 1, '3" AP M79', 'GG346 1/8', '', '117000', '.5', '1.035', '50000', '500', '49200', '25.1', '1.000', '1.000',
     "The 3 of GG346 has a right-hand bowl in its lower half. Tensile is cut by the margin on the right half (117000 on the left half). Plate number: GG346 followed directly by a typewriter fraction glyph, one eighth (written here as ' 1/8'); no footnote explains it."),
    ('34-35', 2, '3" AP M79', 'HH135', '', '121000', '0', '1.016', '49400', '500', '48700', '24.1', '.984', '1.000',
     'Projectile is a ditto mark.'),
    ('34-35', 3, '3" AP M79', 'HH135', '', '121000', '15', '1.020', '48000', '200', '47400', '22.9', '.965', '.966',
     'Projectile and plate number are ditto marks.'),
    ('34-35', 4, '3" AP M79', 'HH161', '', '125000', '1', '.975', '49700', '200', '48200', '22.7', '.971', '1.000',
     'Projectile is a ditto mark.'),
    ('34-35', 5, '3" AP M79', '53E246A8', '', '116000', '30', '.662', '42600', '1000', '42400', '11.92', '.948', '.866',
     'U check misses by 2 units of the fourth figure: .662 x 42400^2 x 1e-8 = 11.90, printed 11.92. Every cell is clear. e/d .663 would give 11.92 but both halves show a 2. F is printed to the nearest 100, which leaves U uncertain by +-0.03, so the print is what a U computed from an unrounded F would give (other four-figure U values of these pages differ from the recomputed value by up to 0.015). Transcribed as printed. Plate number: 5, 3 (flat top, right-hand bowl), E, 2 (flat foot), 4, 6, A, 8. Projectile is a ditto mark.'),
]


def page_label(pair):
    first = ' The first page of the table.' if pair == '36-37' else ''
    report = 'report p.20, ' if pair == '38-39' else ''
    cont = 'Table I' if pair == '36-37' else 'Table I (Continued)'
    return f'{cont}, {report}PDF pp.{pair} (left and right halves of one report page).{first}'.rstrip()


def vl(F, ed, theta, d=3.0, m=15.0):
    e = ed * d
    return F * math.sqrt(e) * d / (41.57 * math.sqrt(m) * math.cos(math.radians(theta)))


def u_check(ed, fu, fc):
    return float(ed) * float(fc if fc else fu) ** 2 * 1e-8


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT
    header = ['source_id', 'page_or_table', 'row_on_page', 'projectile_as_printed', 'projectile_diameter_in',
              'projectile_weight_lb_ASSUMED', 'plate_number', 'footnote_as_printed', 'plate_tensile_strength_psi',
              'obliquity_deg_from_normal', 'e_over_d', 'plate_thickness_in_DERIVED', 'F_uncorrected',
              'F_uncorrected_plus_minus', 'F_corrected', 'U_1e-8', 'Theta_obliquity_function',
              'cos_theta_as_printed', 'measured_limit_type', 'DERIVED_VL_fps_from_uncorrected_F',
              'DERIVED_VL_fps_from_corrected_F', 'check_U_recomputed', 'legibility_note', 'url', 'archive_url']
    counts = {M79_CSV: 0, OTHER_CSV: 0}
    with open(os.path.join(out, M79_CSV), 'w', newline='', encoding='utf-8') as f_m79, \
         open(os.path.join(out, OTHER_CSV), 'w', newline='', encoding='utf-8') as f_other:
        w_m79, w_other = csv.writer(f_m79), csv.writer(f_other)
        w_m79.writerow(header)
        w_other.writerow(header)
        for (pair, row, proj, pl, foot, ts, th, ed, fu, pm, fc, u, Th, cs, note) in ROWS:
            edf, thf = float(ed), float(th)
            is_m79 = proj == '3" AP M79'
            if is_m79:
                weight = 15.0
                v_u = f'{vl(float(fu), edf, thf):.0f}'
                v_c = f'{vl(float(fc), edf, thf):.0f}' if fc else ''
            else:
                weight = v_u = v_c = ''
            decimals = len(u.split('.')[1]) if '.' in u else 0
            check = f'{u_check(ed, fu, fc):.{max(decimals, 2)}f}' if u else ''
            (w_m79 if is_m79 else w_other).writerow([
                'NPG-2-46', page_label(pair), row, proj, 3.0, weight, pl, foot, ts, th, ed, f'{edf * 3:.3f}',
                fu, pm, fc, u, Th, cs, LIMIT_TYPE, v_u, v_c, check, note, URL, ARCH])
            counts[M79_CSV if is_m79 else OTHER_CSV] += 1
    for name, n in counts.items():
        print(name, n, 'rows')


if __name__ == '__main__':
    main()
