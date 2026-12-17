"""Build the BuOrd O.S. 696 (Rev J) and O.S. 751 (Rev K) specification CSVs.

Run from the project root, giving the two saved NavWeaps pages (the raw
downloads are deliberately not kept in the repo; -I keeps Python from
importing anything from the download directory):

    .venv/Scripts/python.exe -I tools/build_trial_csv_os_specs.py \
        PATH/os696BalSpecs.php PATH/os751BalTests.php [OUTDIR]

    http://www.navweaps.com/index_nathan/os696BalSpecs.php
    http://www.navweaps.com/index_nathan/os751BalTests.php

Output: buord_os696_revJ_projectile_acceptance_specs.csv (67 rows) and
buord_os751_revK_armor_acceptance_specs.csv (378 rows).

These are acceptance-test SPECIFICATION tables as transcribed by Nathan Okun,
not fired shots. Cell values are copied verbatim (thousands separators kept
in the *_as_printed columns, removed in the numeric column); footnote marks
are split off into their own columns.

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

NOTICE = ('Specification values originate in a US Government document (BuOrd Ordnance Specification; public domain); '
          'this transcription and its notes are by Nathan Okun: Copyright Nathan Okun; reproduced on '
          'NavWeaps.com with permission; no commercial use without authorization from NavWeaps')


def split_mark(s):
    """'1,715^3' -> ('1,715', '3'); '3^2' -> ('3','2'); '-' -> ('-','')"""
    m = re.match(r'^(.*?)\^([0-9.^]+)$', s.strip())
    if m:
        return m.group(1).strip(), m.group(2)
    return s.strip(), ''


def tonum(s):
    s = s.replace(',', '').strip()
    return s if re.fullmatch(r'\d+(\.\d+)?', s) else ''


def do_696(path, out):
    w = parse(path)
    url = 'http://www.navweaps.com/index_nathan/os696BalSpecs.php'
    rows = []
    h = {}
    paras = []
    for ev in w.events:
        if ev[0] == 'h':
            h[ev[1]] = ev[2]
            for k in list(h):
                if k > ev[1]:
                    del h[k]
            paras = []
        elif ev[0] == 'p':
            paras.append(ev[1])
        else:
            t = w.tables[ev[1]]
            cap = t['caption']
            if not cap.startswith('Ballistic Test'):
                continue
            proj = h.get(2, '')
            maxv = ' '.join(p for p in paras if 'aximum' in p and 'elocity' in p)
            capclean, _capmark = split_mark(cap)
            # caption footnote marks may be like '^1^2'
            marks = re.findall(r'\^(\d)', cap)
            capclean = re.sub(r'\^\d(\.\d+)*', '', cap).strip()
            armor = 'Class "A"' if 'Class "A"' in cap else ('Class "B"' if 'Class "B"' in cap else '')
            grid = expand(t['rows'], t['spans'])
            m = re.search(r'@ (\d+)° Obliquity', cap)
            if m:
                ob_fixed = m.group(1)
                for g in grid[1:]:
                    thick, v = g[0], g[1]
                    rows.append([proj, capclean, armor, thick, ob_fixed, v, tonum(v), ','.join(marks), maxv])
            else:
                # matrix: header rows 0-1, obliquity labels in row 1
                obs = grid[1][1:]
                for g in grid[2:]:
                    thick = g[0]
                    for ob, v in zip(obs, g[1:], strict=False):
                        if v.strip() in ('-', ''):
                            continue
                        obn = '0' if ob.strip().lower() == 'normal' else ob.replace('°', '').strip()
                        rows.append([proj, capclean, armor, thick, obn, v, tonum(v), ','.join(marks), maxv])
    notes = {
        '1': ('The Class "A" armor used here was not regular U.S. Navy WWII Thick Chill Class "A" armor (not made under 4"/5"); '
              'it was US Army light-tank-type face-hardened Cr-Ni armor made by a form of the Harvey process (cemented face '
              'about 1-1.5" thick, step-function hardness drop). [Okun note 1, paraphrased]'),
        '2': 'These Class "A" tests were shifted up by Revision "J" due to a 1.025% average resistance increase in the quality of Class "A" armor. [Okun note 2]',
    }
    with open(out, 'w', newline='', encoding='utf-8') as f:
        cw = csv.writer(f)
        cw.writerow(['source_id', 'row_kind', 'spec', 'projectile_section_as_printed', 'table_caption_as_printed',
                     'plate_type_as_printed', 'plate_thickness_as_printed', 'plate_thickness_in',
                     'obliquity_deg_from_normal', 'spec_striking_velocity_as_printed', 'spec_striking_velocity_fps',
                     'footnote_ids', 'footnote_text', 'section_max_velocity_note_as_printed', 'pass_criterion', 'url',
                     'copyright'])
        for r in rows:
            proj, cap, armor, thick, ob, v, vn, marks, maxv = r
            ft = ' | '.join(notes[m] for m in marks.split(',') if m in notes)
            cw.writerow(['NAVWEAPS-OKUN-os696BalSpecs',
                         'SPECIFICATION (required test condition) - NOT a fired shot',
                         'BuOrd O.S. 696 "Armor-Piercing Projectiles", Appendices 1-10, Revision "J" of 10 June 1943',
                         proj, cap, armor, thick, tonum(thick.replace('"', '')), ob, v, vn, marks, ft, maxv,
                         'Projectile must completely penetrate the plate at this obliquity and striking velocity with no '
                         'damage reducing explosive effectiveness; 1 failure allowed in 3 projectiles (per page text)',
                         url, NOTICE])
    print('os696 rows:', len(rows))


def do_751(path, out):
    w = parse(path)
    url = 'http://www.navweaps.com/index_nathan/os751BalTests.php'
    rows = []
    h = {}
    projtabs = {}   # section -> {number: (type, notes)}
    for ev in w.events:
        if ev[0] == 'h':
            h[ev[1]] = ev[2]
            for k in list(h):
                if k > ev[1]:
                    del h[k]
        elif ev[0] == 'table':
            t = w.tables[ev[1]]
            cap = t['caption']
            sec = h.get(2, '')
            if cap.startswith('Projectiles used'):
                d = {}
                for r in t['rows'][1:]:
                    num = r[0].replace('#', '').strip()
                    d[num] = (r[1], r[2] if len(r) > 2 else '')
                projtabs[sec] = d
                continue
            if not cap.startswith('Table'):
                continue
            grid = expand(t['rows'], t['spans'])
            # identify header rows
            hdr = {}
            data = []
            for g in grid:
                key = g[0].strip()
                if key in ('Projectile Number', 'Obliquity (°)', 'Test Type', 'Thickness (inches)'):
                    hdr[key] = g[1:]
                else:
                    data.append(g)
            obs = hdr.get('Obliquity (°)', [])
            pn = hdr.get('Projectile Number', [''] * len(obs))
            tt = hdr.get('Test Type', [''] * len(obs))
            for g in data:
                thick = g[0]
                for i, v in enumerate(g[1:]):
                    if i >= len(obs):
                        continue
                    if v.strip() in ('-', ''):
                        continue
                    val, mark = split_mark(v)
                    pnum_raw = pn[i] if i < len(pn) else ''
                    pnum, pmark = split_mark(pnum_raw)
                    rows.append({'sec': sec, 'cap': cap, 'thick': thick, 'ob': obs[i], 'v_raw': v, 'v': val,
                                 'vmark': mark, 'pnum': pnum, 'pmark': pmark,
                                 'testtype': tt[i] if i < len(tt) else ''})
    # footnotes (Okun's notes section), keyed by the leading id
    fn = {
        '1': 'Note 1 concerns damage-causing criterion (3) (Okun commentary; see page).',
        '2': 'For these two projectile types only, failure to be damaged by the plate - criterion (3) - is not cause to fail this test. Retest plate with another tabulated projectile.',
        '3': 'Failure to prevent a complete penetration - criterion (1) - is not cause for test failure for this projectile type and this obliquity. These test criteria are for a previous, weaker Mod of this projectile.',
        '4': 'Failure to prevent a complete penetration - criterion (1) - is not cause for test failure for projectile 4 and this obliquity. These test criteria are for a previous, weaker Mod of this projectile. If projectile 3 completely penetrates, the lot will be rejected.',
        '5': 'Failure to prevent a complete penetration - criterion (1) - is not cause for test failure for projectile 6 and this obliquity. These test criteria are for a previous, weaker Mod of this projectile. If projectile 5 completely penetrates, the lot will be rejected.',
        '6': 'Projectile 1.', '7': 'Projectile 2 and 3.', '8': 'Projectile 5.', '9': 'Projectile 4.',
        '10': 'Projectile 6.', '11': 'Projectile 8.', '12': 'Projectile 9.', '13': 'Projectile 7.',
    }
    grating_proj = {'6': '1', '7': '2 and 3', '8': '5', '9': '4', '10': '6', '11': '8', '12': '9', '13': '7'}
    with open(out, 'w', newline='', encoding='utf-8') as f:
        cw = csv.writer(f)
        cw.writerow(['source_id', 'row_kind', 'spec', 'armor_section_as_printed', 'table_caption_as_printed',
                     'test_type_as_printed', 'projectile_number_as_printed', 'projectile_type_as_printed',
                     'projectile_note_as_printed', 'plate_thickness_in_as_printed', 'obliquity_deg_from_normal',
                     'spec_striking_velocity_as_printed', 'spec_striking_velocity_fps', 'value_footnote_id',
                     'value_footnote_text', 'projectile_column_footnote_id', 'projectile_column_footnote_text',
                     'pass_criterion', 'url', 'copyright'])
        for r in rows:
            sec = r['sec']
            pt = projtabs.get(sec, {})
            pnum = r['pnum']
            if not pnum and r['vmark'] in grating_proj:
                pnum = grating_proj[r['vmark']]
            # resolve projectile type(s)
            nums = re.findall(r'\d+', pnum)
            ptype = ' / '.join(pt.get(n, ('?', ''))[0] for n in nums)
            pnote = ' / '.join(pt.get(n, ('', ''))[1] for n in nums)
            cw.writerow(['NAVWEAPS-OKUN-os751BalTests',
                         'SPECIFICATION (required test condition) - NOT a fired shot',
                         'BuOrd O.S. 751 "Steel Armor For U.S. Navy", Revision "K" of 29 October 1947',
                         sec, r['cap'], r['testtype'], pnum, ptype, pnote, r['thick'], r['ob'], r['v_raw'],
                         tonum(r['v']), r['vmark'], fn.get(r['vmark'], ''), r['pmark'], fn.get(r['pmark'], ''),
                         'Plate passes criterion (1) if no more than half of the projectile body completely passes '
                         'through at this obliquity and striking velocity (i.e. the spec velocity is a LOWER bound on an '
                         'acceptable plate\'s limit) - except where a value footnote says complete penetration is not cause '
                         'for failure', url, NOTICE])
    print('os751 rows:', len(rows))
    from collections import Counter
    print(Counter((r['sec'][:30], r['cap'][:12]) for r in rows))


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    _out = sys.argv[3] if len(sys.argv) > 3 else DEFAULT_OUT
    do_696(sys.argv[1], os.path.join(_out, 'buord_os696_revJ_projectile_acceptance_specs.csv'))
    do_751(sys.argv[2], os.path.join(_out, 'buord_os751_revK_armor_acceptance_specs.csv'))
