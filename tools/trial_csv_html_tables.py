"""Structured HTML walker for the NavWeaps Okun pages (helper, not a builder).

Imported by tools/build_trial_csv_apshell_formulae.py and
tools/build_trial_csv_os_specs.py. Standard library only.

    parse(path)        -> Walker; .events is the ordered stream of
                          ('h', level, text) / ('p', text) / ('table', index),
                          .tables the tables in document order, each a dict
                          h / paras / caption / rows / spans
    parse_tables(path) -> the tables only
    expand(rows, spans) -> colspan/rowspan expanded to a rectangular grid

Robust to the unclosed <td>/<tr>/<p> of those pages (cells and rows are
closed implicitly). Cell text is whitespace-normalised and otherwise
verbatim; <br> inside a cell becomes ' / ', <sup> becomes '^', <sub> '_'.

Print the structure of a page:

    .venv/Scripts/python.exe -I tools/trial_csv_html_tables.py PAGE.php
"""
import re
from html.parser import HTMLParser

SKIP = {'script', 'style', 'noscript', 'nav', 'head'}
HEAD = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}


def norm(s):
    return re.sub(r'\s+', ' ', s).strip()


class Walker(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.h = {}
        self.cur_head = None
        self.headbuf = []
        self.paras = []        # paragraphs since last heading or table
        self.parabuf = []
        self.tables = []
        self.table = None
        self.in_cell = False
        self.cellbuf = []
        self.cellspan = (1, 1)
        self.row = None
        self.rowspans = None
        self.in_caption = False
        self.capbuf = []
        self.events = []       # ordered stream of ('h', level, text) / ('p', text) / ('table', idx)

    # helpers
    def flush_para(self):
        t = norm(''.join(self.parabuf))
        self.parabuf = []
        if t:
            self.paras.append(t)
            self.events.append(('p', t))

    def close_cell(self):
        if self.in_cell:
            if self.row is None:
                self.row = []
                self.rowspans = []
            self.row.append(norm(''.join(self.cellbuf)))
            self.rowspans.append(self.cellspan)
            self.cellbuf = []
            self.in_cell = False

    def close_row(self):
        self.close_cell()
        if self.row is not None and self.table is not None:
            self.table['rows'].append(self.row)
            self.table['spans'].append(self.rowspans)
        self.row = None
        self.rowspans = None

    def close_caption(self):
        if self.in_caption:
            self.in_caption = False
            if self.table is not None:
                self.table['caption'] = norm(''.join(self.capbuf))
            self.capbuf = []

    def text(self, s):
        if self.skip:
            return
        if self.cur_head is not None:
            self.headbuf.append(s)
        elif self.in_caption:
            self.capbuf.append(s)
        elif self.in_cell:
            self.cellbuf.append(s)
        elif self.table is None:
            self.parabuf.append(s)

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in HEAD and self.table is None:
            self.flush_para()
            self.cur_head = int(tag[1])
            self.headbuf = []
        elif tag == 'table':
            self.flush_para()
            self.table = {'h': dict(self.h), 'paras': list(self.paras), 'caption': '', 'rows': [], 'spans': []}
        elif tag == 'caption':
            self.close_row()
            self.in_caption = True
            self.capbuf = []
        elif tag in ('thead', 'tbody', 'tfoot'):
            self.close_row()
            self.close_caption()
        elif tag == 'tr':
            self.close_row()
            self.close_caption()
            self.row = []
            self.rowspans = []
        elif tag in ('td', 'th'):
            self.close_cell()
            self.close_caption()
            self.in_cell = True
            self.cellbuf = []
            try:
                cs = int(d.get('colspan') or 1)
            except ValueError:
                cs = 1
            try:
                rs = int(d.get('rowspan') or 1)
            except ValueError:
                rs = 1
            self.cellspan = (cs, rs)
        elif tag == 'br':
            self.text(' / ' if (self.in_cell or self.in_caption) else ' ')
        elif tag == 'sup':
            self.text('^')
        elif tag == 'sub':
            self.text('_')
        elif tag in ('p', 'div', 'li', 'section', 'ul', 'ol', 'blockquote', 'hr', 'dd', 'dt'):
            if self.table is None and self.cur_head is None:
                self.flush_para()
            else:
                self.text(' ')

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag in HEAD and self.cur_head is not None:
            lvl = self.cur_head
            t = norm(''.join(self.headbuf))
            self.cur_head = None
            self.headbuf = []
            self.h[lvl] = t
            for k in list(self.h):
                if k > lvl:
                    del self.h[k]
            self.paras = []
            self.events.append(('h', lvl, t))
        elif tag in ('td', 'th'):
            self.close_cell()
        elif tag == 'tr':
            self.close_row()
        elif tag == 'caption':
            self.close_caption()
        elif tag == 'table':
            self.close_row()
            self.close_caption()
            if self.table is not None:
                self.tables.append(self.table)
                self.events.append(('table', len(self.tables) - 1))
            self.table = None
            self.paras = []
        elif tag in ('p', 'div', 'li', 'section', 'ul', 'ol', 'blockquote', 'dd', 'dt'):
            if self.table is None and self.cur_head is None:
                self.flush_para()
            else:
                self.text(' ')

    def handle_data(self, data):
        self.text(data)


def parse(path):
    with open(path, 'rb') as fh:
        raw = fh.read()
    try:
        txt = raw.decode('utf-8')
    except UnicodeDecodeError:
        txt = raw.decode('cp1252', errors='replace')
    w = Walker()
    w.feed(txt)
    w.close()
    return w


def parse_tables(path):
    return parse(path).tables


def expand(rows, spans):
    """Expand colspan/rowspan into a rectangular grid (cell text repeated)."""
    grid = []
    carry = {}  # col -> (text, remaining_rows)
    for r, sp in zip(rows, spans, strict=False):
        out = []
        ci = 0
        cells = list(zip(r, sp, strict=False))
        k = 0
        while k < len(cells) or ci in carry:
            if ci in carry:
                text, rem = carry[ci]
                out.append(text)
                if rem - 1 > 0:
                    carry[ci] = (text, rem - 1)
                else:
                    del carry[ci]
                ci += 1
                continue
            text, (cs, rs) = cells[k]
            k += 1
            for _ in range(cs):
                out.append(text)
                if rs > 1:
                    carry[ci] = (text, rs - 1)
                ci += 1
        grid.append(out)
    return grid


if __name__ == '__main__':
    import sys
    w = parse(sys.argv[1])
    for ev in w.events:
        if ev[0] == 'h':
            print('#' * ev[1], ev[2])
        elif ev[0] == 'p':
            print('  P:', ev[1][:160])
        else:
            t = w.tables[ev[1]]
            print(f"  TABLE[{ev[1]}] caption={t['caption']!r} rows={len(t['rows'])} first={t['rows'][0] if t['rows'] else None}")
