"""Build the CSVs of Okun's "Results from Formulae" tables on apShellVsArmor.php.

Run from the project root, giving the saved NavWeaps page (the raw download
is deliberately not kept in the repo; -I keeps Python from importing
anything from the download directory):

    .venv/Scripts/python.exe -I tools/build_trial_csv_apshell_formulae.py \
        PATH/apShellVsArmor.php [OUTDIR]

    http://www.navweaps.com/index_nathan/apShellVsArmor.php

Output: okun_apshell_formula_predictions.csv (234 rows, 43 tables) and
okun_apshell_hypothetical_midvale1916_predictions.csv (16 rows).

These are PREDICTIONS Okun printed beside each test set (M79APCLC, the two
Cleland Davis formulae, FACEHARD 6.8), not measurements. All cell text is
copied verbatim from the HTML tables (whitespace-normalised only); the
columns appended by post_process() are parsed from the printed captions and
labels and say where each value came from.

The script also counts the experimental rows of the page (141) as a check on
the completeness of the existing apShellVsArmor_tests.csv.

The CSV(s) land in Docs/test_validation_data/ (or in OUTDIR when given);
their provenance notes are the .md files beside them. Re-running must
reproduce the committed CSVs byte for byte.
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from trial_csv_html_tables import expand, parse

DEFAULT_OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'Docs', 'test_validation_data')

URL = 'http://www.navweaps.com/index_nathan/apShellVsArmor.php'
SRC = 'NAVWEAPS-OKUN-apShellVsArmor'
NOTICE = 'Copyright Nathan Okun; reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps'


def num(s):
    s = s.strip()
    return s if re.fullmatch(r'\d{3,4}', s) else ''


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    src = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUT
    out_pred = os.path.join(out_dir, 'okun_apshell_formula_predictions.csv')
    out_hyp = os.path.join(out_dir, 'okun_apshell_hypothetical_midvale1916_predictions.csv')
    w = parse(src)

    # Walk events to attach: h2/h3/h4, section note (paragraphs directly after h3), preamble (paragraphs after
    # the 'Results from Formulae' h4 and before each table), experimental captions per h3 section.
    h = {}
    section_note = []
    preamble = []
    exp_caps = {}
    pred_rows = []
    hyp_rows = []
    exp_rows = []
    formula_no = 0
    exp_no = 0
    state_after_h3 = False
    for ev in w.events:
        if ev[0] == 'h':
            lvl, text = ev[1], ev[2]
            h[lvl] = text
            for k in list(h):
                if k > lvl:
                    del h[k]
            preamble = []
            if lvl == 3:
                section_note = []
                state_after_h3 = True
            elif lvl < 3:
                section_note = []
                state_after_h3 = False
            else:
                state_after_h3 = False
        elif ev[0] == 'p':
            if state_after_h3:
                section_note.append(ev[1])
            else:
                preamble.append(ev[1])
        else:
            t = w.tables[ev[1]]
            rows = [r for r in t['rows'] if any(c.strip() for c in r)]
            if not rows:
                continue
            head = rows[0]
            sec_key = (h.get(2, ''), h.get(3, ''))
            if head[:2] == ['Source', 'HBL']:
                formula_no += 1
                cap = t['caption']
                ob = ''
                m = re.search(r'at (\d+) [Dd]egrees [Oo]bliquity', cap)
                if m:
                    ob = m.group(1)
                elif h.get(2, '').startswith('Harveyized'):
                    ob = '0'
                else:
                    ob = '0'
                for r in rows[1:]:
                    r = (r + [''] * 5)[:5]
                    srcs, hbl, nbl, ebl, notes = r
                    flags = []
                    if num(hbl) and num(nbl) and int(hbl) > int(nbl):
                        flags.append('HBL>NBL as printed (suspected source typo/transposition)')
                    me = re.match(r'~?(\d{3,4})\b', ebl)
                    if me and num(nbl) and int(me.group(1)) < int(nbl):
                        flags.append('EBL<NBL as printed (suspected source typo)')
                    prog = ''
                    if srcs.startswith('M79APCLC'):
                        prog = 'M79APCLC'
                    elif srcs.startswith('Cleland Davis Uncapped'):
                        prog = 'Cleland Davis (uncapped AP formula)'
                    elif srcs.startswith('Cleland Davis Capped'):
                        prog = 'Cleland Davis (capped AP formula)'
                    elif srcs.startswith('FACEHARD 6.8'):
                        prog = 'FACEHARD 6.8'
                    pred_rows.append({
                        'source_id': SRC,
                        'row_kind': 'PREDICTION (formula output published by Okun) - NOT a measurement',
                        'armor_group_as_printed': h.get(2, ''),
                        'plate_section_as_printed': h.get(3, ''),
                        'plate_section_note_as_printed': ' '.join(section_note),
                        'formula_table_no': formula_no,
                        'formula_table_caption_as_printed': cap,
                        'formula_preamble_as_printed': ' '.join(preamble),
                        'program': prog,
                        'formula_source_as_printed': srcs,
                        'HBL_as_printed': hbl,
                        'NBL_as_printed': nbl,
                        'EBL_as_printed': ebl,
                        'okun_verdict_as_printed': notes,
                        'HBL_fps': num(hbl),
                        'NBL_fps': num(nbl),
                        'EBL_fps': (me.group(1) if me else ''),
                        'obliquity_deg_from_normal': ob,
                        'okun_experimental_nbl_estimates_in_section': ' || '.join(exp_caps.get(sec_key, [])),
                        'flags': '; '.join(flags),
                        'url': URL,
                        'copyright': NOTICE,
                    })
                preamble = []
            elif head[:1] == ['Projectile'] and 'Armor Thickness' in head:
                grid = expand(rows, [s for r, s in zip(t['rows'], t['spans'], strict=False) if any(c.strip() for c in r)])
                for g in grid[2:]:
                    g = (g + [''] * 6)[:6]
                    hyp_rows.append({
                        'source_id': SRC,
                        'row_kind': 'PREDICTION (hypothetical example computed by Okun with FACEHARD 6.8) - NOT a measurement',
                        'context_as_printed': ' '.join(preamble[-1:]),
                        'table_caption_as_printed': t['caption'],
                        'projectile_caliber_as_printed': g[0],
                        'capped_as_printed': g[1],
                        'projectile_mass_as_printed': g[2],
                        'armor_thickness_as_printed': g[3],
                        'HBL_as_printed': g[4],
                        'NBL_as_printed': g[5],
                        'obliquity_deg_from_normal': '0',
                        'url': URL,
                        'copyright': NOTICE,
                    })
                preamble = []
            elif head[:1] == ['Projectile'] and 'Penetration' in head:
                exp_no += 1
                exp_caps.setdefault(sec_key, []).append(t['caption'])
                for r in rows[2:]:
                    exp_rows.append([h.get(2, ''), h.get(3, ''), ' '.join(section_note), exp_no, t['caption'], *r])
                preamble = []
            else:
                preamble = []
            state_after_h3 = False

    with open(out_pred, 'w', newline='', encoding='utf-8') as f:
        cw = csv.DictWriter(f, fieldnames=list(pred_rows[0].keys()))
        cw.writeheader()
        cw.writerows(pred_rows)
    with open(out_hyp, 'w', newline='', encoding='utf-8') as f:
        cw = csv.DictWriter(f, fieldnames=list(hyp_rows[0].keys()))
        cw.writeheader()
        cw.writerows(hyp_rows)
    print('formula tables:', formula_no, 'prediction rows:', len(pred_rows))
    print('hypothetical rows:', len(hyp_rows))
    print('experimental tables:', exp_no, 'experimental rows:', len(exp_rows))
    flagged = [r for r in pred_rows if r['flags']]
    for r in flagged:
        print('FLAG:', r['plate_section_as_printed'], '|', r['formula_table_caption_as_printed'], '|',
              r['formula_source_as_printed'], r['HBL_as_printed'], r['NBL_as_printed'], r['EBL_as_printed'], '=>', r['flags'])
    post_process(out_pred)


def post_process(p):
    """Carry the section preamble forward to the later tables of the same plate
    section, and add convenience columns parsed from the printed captions/labels."""
    with open(p, encoding='utf-8', newline='') as fh:
        rows = list(csv.DictReader(fh))
    last_sec, last_pre = None, ''
    by_table = {}
    for r in rows:
        by_table.setdefault(r['formula_table_no'], []).append(r)
    for r in rows:
        sec = r['plate_section_as_printed']
        if sec != last_sec:
            last_sec, last_pre = sec, ''
        if r['formula_preamble_as_printed']:
            last_pre = r['formula_preamble_as_printed']
            r['preamble_carried_forward'] = ''
        else:
            r['formula_preamble_as_printed'] = last_pre
            r['preamble_carried_forward'] = 'yes (preamble printed once above the first table of this section)' if last_pre else ''
        cap = r['formula_table_caption_as_printed']
        note = r['plate_section_note_as_printed']
        t, basis = '', ''
        m = re.search(r'Assume ([\d.]+)" at Impact', cap) or re.search(r'Assumed hit at ([\d.]+)" thickness', cap)
        if m:
            t, basis = m.group(1), 'formula table caption'
        else:
            m = re.search(r'(~?[\d.]+)" at [Ii]mpact', note)
            if m:
                t, basis = m.group(1), 'plate section note'
            else:
                m = re.match(r'^([\d.]+)" Plates?\b', sec)
                if m:
                    t, basis = m.group(1), 'plate section heading (uniform plate)'
                else:
                    m = re.match(r'^([\d.]+)cm \(([\d.]+)"\)', sec)
                    if m:
                        t, basis = m.group(2), f'plate section heading ({m.group(1)} cm)'
        r['assumed_plate_thickness_in_as_stated'] = t
        r['thickness_basis'] = basis
        # projectile diameter from any FACEHARD label in the same table
        d = ''
        for q in by_table[r['formula_table_no']]:
            m = re.search(r'(?:FACEHARD 6\.8: (?:Uncapped )?)([\d.]+)"', q['formula_source_as_printed'])
            if m:
                d = m.group(1)
                break
        r['projectile_diameter_in_from_facehard_label'] = d
        src = r['formula_source_as_printed']
        case = ''
        if src.startswith('FACEHARD'):
            if 'APC Shell' in src:
                case = 'capped (APC) - no shatter assumed'
            elif 'Uncapped' in src:
                case = 'uncapped - shatter assumed; armor variant: ' + src.split(' VS ')[-1]
            elif 'Shatter only' in r['EBL_as_printed']:
                case = 'uncapped (AP) - shatter only'
            elif 'Max' in r['EBL_as_printed']:
                case = 'uncapped (AP) - shatter + max damage'
        r['facehard_case'] = case
    fields = list(rows[0].keys())
    with open(p, 'w', newline='', encoding='utf-8') as f:
        cw = csv.DictWriter(f, fieldnames=fields)
        cw.writeheader()
        cw.writerows(rows)
    print(len(rows), 'rows;', sum(1 for r in rows if not r['assumed_plate_thickness_in_as_stated']), 'without thickness;', sum(1 for r in rows if not r['projectile_diameter_in_from_facehard_label']), 'without diameter')
    for r in rows:
        if not r['assumed_plate_thickness_in_as_stated']:
            print('  no thickness:', r['plate_section_as_printed'], '|', r['formula_table_caption_as_printed'])


if __name__ == '__main__':
    main()
