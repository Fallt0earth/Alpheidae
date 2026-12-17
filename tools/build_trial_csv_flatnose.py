"""Build the CSV of the 3-in flat-nosed shot vs STS cards (NPG 1942, via Okun).

Run from the project root, giving FlatnoseSTStests.docx unpacked from the
NavWeaps archive (the raw download is deliberately not kept in the repo; -I
keeps Python from importing anything from the download directory):

    .venv/Scripts/python.exe -I tools/build_trial_csv_flatnose.py \
        PATH/FlatnoseSTStests.docx [OUTDIR]

    http://www.navweaps.com/index_nathan/FLATN3%26TPFLN2.zip

Output: npg_1942_3in_flatnose_vs_sts_hershey_cards.csv (44 rows).

The two tables of the document are read straight from word/document.xml
(standard library only); cell text is whitespace-normalised and otherwise
verbatim. The plate-group number is NOT in the source: it counts the blank
rows Okun left between plates.

The CSV(s) land in Docs/test_validation_data/ (or in OUTDIR when given);
their provenance notes are the .md files beside them. Re-running must
reproduce the committed CSVs byte for byte.
"""
import csv
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

DEFAULT_OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'Docs', 'test_validation_data')


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    docx = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUT
    W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    root = ET.fromstring(zipfile.ZipFile(docx).read('word/document.xml'))
    tables = []
    for tbl in root.find(W + 'body').findall(W + 'tbl'):
        rows = []
        for tr in tbl.findall(W + 'tr'):
            cells = []
            for tc in tr.findall(W + 'tc'):
                txt = ' / '.join(''.join(t.text or '' for t in p.iter(W + 't')).strip() for p in tc.findall(W + 'p'))
                cells.append(re.sub(r'\s+', ' ', re.sub(r'( / )+$', '', txt)).strip())
            rows.append(cells)
        tables.append(rows)
    url = 'http://www.navweaps.com/index_nathan/FLATN3%26TPFLN2.zip (file FlatnoseSTStests.docx)'
    note = 'Copyright Nathan Okun; reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps'
    proj = {}
    for r in tables[0]:
        if r and r[0] in ('A', 'B', 'C', 'D', 'E'):
            proj[r[0]] = r[1:5]
    out = []
    group = 1
    blank_run = 0
    for r in tables[1][2:]:
        if not any(c.strip() for c in r):
            blank_run += 1
            continue
        if blank_run:
            group += 1
        blank_run = 0
        r = (r + [''] * 10)[:10]
        tid = r[0]
        p = proj.get(tid, ['', '', '', ''])
        out.append(['NAVWEAPS-OKUN-FlatnoseSTStests (Hershey index cards, NPG 1942)', 'main table', group, tid, p[0], p[1], p[2], p[3],
                    r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], url, note])
    with open(os.path.join(out_dir, 'npg_1942_3in_flatnose_vs_sts_hershey_cards.csv'), 'w', newline='', encoding='utf-8') as f:
        cw = csv.writer(f)
        cw.writerow(['source_id', 'page_or_table', 'plate_group_no_BY_BLANK_ROW_BREAKS', 'test_projectile_id', 'projectile_type_1_or_2',
                     'projectile_weight_lb', 'projectile_weight_kg', 'projectile_length_cal', 'plate_thickness_cal_as_printed',
                     'obliquity_deg_from_normal', 'striking_velocity_fps_as_printed', 'striking_velocity_mps_as_printed', 'is_NBL_Y_N',
                     'error_pct_as_printed', 'number_of_shots_as_printed', 'damage_caused_as_printed', 'notes_as_printed', 'url', 'copyright'])
        cw.writerows(out)
    print('rows', len(out), 'projectile types', proj)


if __name__ == '__main__':
    main()
