"""Rebuild (or check) range-table CSVs from the as-printed transcriptions.

    .venv/Scripts/python.exe tools/build_range_tables.py            # check only
    .venv/Scripts/python.exe tools/build_range_tables.py --write    # rewrite the CSVs

The transcriptions under ``Docs/reference_range_tables/transcriptions/`` hold
the figures exactly as each source prints them.  This tool turns a printed row
into a CSV row and does nothing else: no interpolation, no smoothing, no unit
conversion of ranges or velocities.  A transcription declares its layout in a
``# layout:`` line; two kinds of row are understood.

``degmin`` (the default; BuOrd OP 770 / OP 1188 and Campbell 1985)
    Ranges in yards, angles in degrees and minutes, times in seconds,
    velocities in f.s.  The one piece of arithmetic is

        decimal degrees = degrees + minutes / 60        (written to 4 decimals)

    A row past maximum range (the high-angle branch some 6-inch tables print,
    where range falls while elevation keeps rising) is left out of the CSV,
    because a range table is keyed on range; it stays in the transcription.

``navweaps`` (rows copied from a NavWeaps gun page) and ``decimal`` (a printed
table that is already in decimal degrees, e.g. Campbell p.321)
    Each cell is kept as the page prints it ("2.60 degrees",
    "5,000 yards (4,570 m)", "2,144 fps (653 mps)").  The CSV takes the first
    figure of each cell - the yard, ft/s, foot and degree figure - with its
    printed decimals.  A row without a striking velocity or an angle of fall
    cannot serve a range-table lookup and is left out of the CSV; it stays in
    the transcription.  Every other departure from the printed row must be
    declared in the transcription header, with its reason:

        # omit_cell: <printed range> | <column> | <reason>
        # correct_range: <printed range> -> <range used> | <reason>

    A declaration that matches no row is an error, as is an approximate cell
    ("about 9,456 feet") that is not declared.

Where two transcriptions feed one table (the Iowa 16"/50 table takes its
2,000-yd rows from OP 1188 p.61 and its 5,000 / 15,000 / 25,000 / 35,000 yd
rows from OP 770 itself), rows that both documents print are required to be
identical, cell for cell, before the table is written.

The sidecar ``.yaml`` files (source citations and notes) are maintained by
hand and are not touched here.  ``Docs/range_table_verification.md`` records
what each table was checked against.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRANSCRIPTIONS = ROOT / "Docs" / "reference_range_tables" / "transcriptions"

HEADER = "range_yd,elev_deg,aof_deg,tof_s,vstrike_fps,max_ord_ft"
CSV_COLUMNS = HEADER.split(",")

# output CSV (relative to the repo root) -> transcription file(s) it is built from
MANIFEST: dict[str, list[str]] = {
    # --- shipped: US Navy, BuOrd OP 1188 (13 June 1944) and OP 770 (October 1941) ---
    "data/range_tables/us_16in_50_mk7__ap_mk8__mv2500.csv": [
        "op1188_p61__us_16in_50__ap_2700lb__mv2500.txt",
        "op770__us_16in_50__ap_2700lb__mv2500.txt",
    ],
    "data/range_tables/us_16in_45_mk6__ap_mk8__mv2300.csv": ["op1188_p51__us_16in_45__ap_2700lb__mv2300.txt"],
    "data/range_tables/us_16in_45_mk5__ap_mk5__mv2520.csv": ["op1188_p52__us_16in_45__ap_2240lb__mv2520.txt"],
    "data/range_tables/us_16in_45_mk5__ap_mk3__mv2600.csv": ["op1188_p53__us_16in_45__ap_2100lb__mv2600.txt"],
    "data/range_tables/us_14in_50_mkb__ap_mk16__mv2700.csv": ["op1188_p49__us_14in_50__ap_1500lb__mv2700.txt"],
    "data/range_tables/us_14in_45_mk1__ap_1400lb__mv2600.csv": ["op1188_p44__us_14in_45_50__ap_1400lb__mv2600.txt"],
    "data/range_tables/us_12in_50_mk7__ap_mk15__mv2900.csv": ["op1188_p36__us_12in_50__ap_870lb__mv2900.txt"],
    "data/range_tables/us_8in_55_mk12__ap_mk21__mv2500.csv": ["op1188_p28__us_8in_55__ap_335lb__mv2500.txt"],
    "data/range_tables/us_8in_55_mk12__ap_mk19__mv2700.csv": ["op1188_p30__us_8in_55__ap_260lb__mv2700.txt"],
    "data/range_tables/us_8in_55_mk9__ap_mk19__mv2800.csv": ["op1188_p29__us_8in_55__ap_260lb__mv2800.txt"],
    "data/range_tables/us_6in_47_mk16__ap_mk35__mv2500.csv": ["op1188_p17__us_6in_47__ap_130lb__mv2500.txt"],
    "data/range_tables/us_6in_47_mk16__common_mk28__mv2800.csv": ["op1188_p18__us_6in_47__common_105lb__mv2800.txt"],
    "data/range_tables/us_6in_53_mk12__sp_common_mk27__mv3000.csv": ["op1188_p24__us_6in_53__common_105lb_4_5cal__mv3000.txt"],
    "data/range_tables/us_8in_55_mk12__hc_mk24__mv2700.csv": ["op1188_p34__us_8in_55__hc_260lb__mv2700.txt"],
    "data/range_tables/us_8in_55_mk9__hc_mk24__mv2800.csv": ["op1188_p33__us_8in_55__hc_260lb__mv2800.txt"],
    "data/range_tables/us_6in_47_mk16__hc_mk34__mv2665.csv": ["op1188_p21__us_6in_47__hc_105lb__mv2665.txt"],
    "data/range_tables/us_6in_53_mk12__hc_mk34__mv3000.csv": ["op1188_p27__us_6in_53__hc_105lb__mv3000.txt"],
    # --- shipped: figures tabulated in Campbell (1985) ---
    "data/range_tables/br_16in_45_mk1__apc_mkib__mv2525.csv": ["campbell_p21__br_16in_45_mk1__apc__mv2525.txt"],
    "data/range_tables/uk_16in_45_mk2__apc__mv2400.csv": ["campbell_p24__br_16in_45_mk2__apc__mv2400.txt"],
    "data/range_tables/br_15in_42_mk1__apc_4crh__mv2400.csv": ["campbell_p27__br_15in_42_mk1__apc_4crh_1920lb__mv2400.txt"],
    "data/range_tables/uk_8in_50_mk8__sapc_mk1b__mv2725.csv": ["campbell_p31__br_8in_50_mk8__sapc__mv2725.txt"],
    "data/range_tables/uk_6in_50_mk23__cpbc__mv2700.csv": ["campbell_p34__br_6in_50_mk23__cpbc__mv2700.txt"],
    "data/range_tables/it_381mm_50_m1934__palla__mv2789.csv": ["campbell_p321__it_381mm_50__apc__mv2789.txt"],
    # --- shipped: rows as NavWeaps prints them (secondary transcriptions) ---
    "data/range_tables/br_15in_42_mk1__apc_6crh__mv2400.csv": ["navweaps__br_15in_42_mk1__apc_6crh__mv2400.txt"],
    "data/range_tables/br_15in_42_mk1__apc_6crh__mv2575.csv": ["navweaps__br_15in_42_mk1__apc_6crh__mv2575.txt"],
    "data/range_tables/br_15in_42_mk1__apc_4crh__mv2450.csv": ["navweaps__br_15in_42_mk1__apc_4crh__mv2450.txt"],
    "data/range_tables/jp_46cm_45_t94__type91_apc__mv2559.csv": ["navweaps__jp_46cm_45_t94__type91_apc__mv2559.txt"],
    "data/range_tables/jp_41cm_45_3yt__type91_apc__mv2559.csv": ["navweaps__jp_41cm_45_3yt__type91_apc__mv2559.txt"],
    "data/range_tables/jp_36cm_45_t41__type91_apc__mv2526.csv": ["navweaps__jp_36cm_45_t41__type91_apc__mv2526.txt"],
    "data/range_tables/jp_203_50_3ns_no2__type91_ap__mv2740.csv": ["navweaps__jp_203_50_3ns_no2__type91_ap__mv2740.txt"],
    "data/range_tables/jp_155_60_3ns__type91_ap__mv3018.csv": ["navweaps__jp_155_60_3ns__type91_ap__mv3018.txt"],
    "data/range_tables/fr_330mm_50_m1931__opfk_mle1935__mv2854.csv": ["navweaps__fr_330mm_50_m1931__opfk_mle1935__mv2854.txt"],
    "data/range_tables/ru_305mm_52_m1907__apc_m1911__mv2500.csv": ["navweaps__ru_305mm_52_m1907__apc_m1911__mv2500.txt"],
    # --- reference only (see Docs/reference_range_tables/README.md for the reason in each case) ---
    "Docs/reference_range_tables/us_14in_45__ap_1500lb__mv2600__op1188_p42.csv": ["op1188_p42__us_14in_45__ap_1500lb__mv2600.txt"],
    "Docs/reference_range_tables/us_14in_45__ap_1400lb__mv2700__op1188_p41.csv": ["op1188_p41__us_14in_45__ap_1400lb__mv2700.txt"],
    "Docs/reference_range_tables/us_12in_50__hc_740lb__mv3000__op1188_p40a.csv": ["op1188_p40a__us_12in_50__hc_740lb__mv3000.txt"],
    "Docs/reference_range_tables/us_16in_45__hc_1900lb__mv2525__op1188_p57.csv": ["op1188_p57__us_16in_45__hc_1900lb__mv2525.txt"],
    "Docs/reference_range_tables/us_14in_50_mk4__ap_1400lb__mv2800__navweaps.csv": ["navweaps__us_14in_50_mk4__ap_1400lb__mv2800.txt"],
    "Docs/reference_range_tables/br_13_5in_45_mk5__cpc_1400lb__mv2500__navweaps.csv": ["navweaps__br_13_5in_45_mk5__cpc_1400lb__mv2500.txt"],
    "Docs/reference_range_tables/br_13_5in_45_mk5__cpc_1250lb__mv2550__navweaps.csv": ["navweaps__br_13_5in_45_mk5__cpc_1250lb__mv2550.txt"],
    "Docs/reference_range_tables/de_203_60_skc34__mv3035__navweaps.csv": ["navweaps__de_203_60_skc34__mv3035.txt"],
    "Docs/reference_range_tables/de_15cm_60_skc25__mv3150__navweaps.csv": ["navweaps__de_15cm_60_skc25__mv3150.txt"],
}

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_BLANK_CELLS = {"", "-", "--", "---", "N/A", "n/a"}


@dataclass(frozen=True)
class Row:
    """One CSV row, every cell already in its CSV spelling ('' = empty)."""

    range_yd: str
    elev_deg: str
    aof_deg: str
    tof_s: str
    vstrike_fps: str
    max_ord_ft: str
    printed: str         # the transcription line, for error messages

    @property
    def range_value(self) -> float:
        return float(self.range_yd)

    def cells(self) -> tuple[str, ...]:
        return (self.range_yd, self.elev_deg, self.aof_deg, self.tof_s, self.vstrike_fps, self.max_ord_ft)

    def csv_line(self) -> str:
        return ",".join(self.cells())


@dataclass
class Transcription:
    rows: list[Row]
    unused_printed_rows: int = 0   # rows the source prints that cannot go into a range table


# ----- layout: degrees and minutes ----------------------------------------------------


def _deg_min(field: str, where: str) -> str:
    """'11 46.6' -> '11.7767' ; '- 26.9' (no degrees printed) -> '0.4483'."""
    parts = field.split()
    if len(parts) != 2:
        raise ValueError(f"{where}: angle {field!r} is not 'degrees minutes'")
    deg = 0 if parts[0] == "-" else int(parts[0])
    minutes = float(parts[1])
    if not 0.0 <= minutes < 60.0:
        raise ValueError(f"{where}: minutes out of range in {field!r}")
    return f"{deg + minutes / 60.0:.4f}"


def _int_text(field: str) -> str:
    return str(int(field.replace(",", "")))


def _degmin_row(cell: dict[str, str], line: str, where: str) -> Row:
    mo = cell.get("max_ord_ft", "-")
    return Row(
        range_yd=_int_text(cell["range_yd"]),
        elev_deg=_deg_min(cell["elev_dm"], where),
        aof_deg=_deg_min(cell["fall_dm"], where),
        tof_s=cell["tof_s"],                       # kept as printed ("29.59", "81.3")
        vstrike_fps=_int_text(cell["vstrike_fps"]),
        max_ord_ft="" if mo == "-" else _int_text(mo),
        printed=line,
    )


# ----- layout: cells as a NavWeaps page prints them -----------------------------------


def _first_figure(cell: str, where: str) -> str:
    """'5,000 yards (4,570 m)' -> '5000' ; '2.60 degrees' -> '2.60' ; '---' -> ''."""
    text = re.sub(r"\^\S+", "", cell).strip()      # drop footnote markers such as ^5e
    if text in _BLANK_CELLS:
        return ""
    m = _NUMBER.search(text)
    if m is None:
        raise ValueError(f"{where}: no figure in cell {cell!r}")
    return m.group(0).replace(",", "")


def _navweaps_row(cell: dict[str, str], line: str, where: str,
                  omit: dict[tuple[str, str], bool], correct: dict[str, list]) -> Row | None:
    range_cell = cell["range_yd"]
    printed_range = _first_figure(range_cell, where)
    if not printed_range or (re.search(r"[A-Za-z]", range_cell) and "yards" not in range_cell):
        return None                                 # e.g. an anti-aircraft ceiling given in feet
    values: dict[str, str] = {"range_yd": printed_range}
    for col in CSV_COLUMNS[1:]:
        raw = cell.get(col, "")
        key = (printed_range, col)
        if key in omit:
            omit[key] = True
            values[col] = ""
            continue
        if "about" in raw.lower():
            raise ValueError(f"{where}: approximate cell {raw!r} needs an '# omit_cell:' declaration")
        values[col] = _first_figure(raw, where)
    if not values["vstrike_fps"] or not values["aof_deg"]:
        return None
    if printed_range in correct:
        correct[printed_range][1] = True
        values["range_yd"] = correct[printed_range][0]
    return Row(printed=line, **values)


# ----- reading ------------------------------------------------------------------------


def read_transcription(path: Path) -> Transcription:
    columns: list[str] | None = None
    layout = "degmin"
    omit: dict[tuple[str, str], bool] = {}          # (printed range, column) -> used?
    correct: dict[str, list] = {}                   # printed range -> [range used, used?]
    out = Transcription(rows=[])
    for n, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        where = f"{path.name}:{n}"
        if line.startswith("#"):
            key, _, value = line[1:].partition(":")
            key, value = key.strip(), value.strip()
            if key == "columns":
                columns = [c.strip() for c in value.split("|")]
            elif key == "layout":
                if value not in ("degmin", "navweaps", "decimal"):
                    raise ValueError(f"{where}: unknown layout {value!r}")
                layout = value
            elif key == "omit_cell":
                parts = [p.strip() for p in value.split("|", 2)]
                if len(parts) != 3 or parts[1] not in CSV_COLUMNS[1:] or not parts[2]:
                    raise ValueError(f"{where}: omit_cell needs '<printed range> | <column> | <reason>'")
                omit[(parts[0].replace(",", ""), parts[1])] = False
            elif key == "correct_range":
                change, _, reason = value.partition("|")
                old, arrow, new = change.partition("->")
                if not arrow or not reason.strip():
                    raise ValueError(f"{where}: correct_range needs '<printed range> -> <range used> | <reason>'")
                correct[_int_text(old.strip())] = [_int_text(new.strip()), False]
            continue
        if not line:
            continue
        if columns is None:
            raise ValueError(f"{path.name}: data before a '# columns:' line")
        fields = [f.strip() for f in line.split("|")]
        if len(fields) != len(columns):
            raise ValueError(f"{where}: {len(fields)} fields, expected {len(columns)}")
        cell = dict(zip(columns, fields, strict=True))
        if layout == "degmin":
            out.rows.append(_degmin_row(cell, line, where))
        else:
            row = _navweaps_row(cell, line, where, omit, correct)
            if row is None:
                out.unused_printed_rows += 1
            else:
                out.rows.append(row)
    if not out.rows:
        raise ValueError(f"{path.name}: no rows")
    stale = [f"omit_cell {k[0]} | {k[1]}" for k, used in omit.items() if not used]
    stale += [f"correct_range {k}" for k, v in correct.items() if not v[1]]
    if stale:
        raise ValueError(f"{path.name}: declaration matches no row: {'; '.join(stale)}")
    if layout == "degmin":
        kept = low_angle_branch(out.rows)
        out.unused_printed_rows += len(out.rows) - len(kept)
        out.rows = kept
    return out


def low_angle_branch(rows: list[Row]) -> list[Row]:
    """Rows in printed order up to maximum range; later rows at a shorter range
    (elevation still rising) are the high-angle branch and are dropped."""
    kept: list[Row] = []
    for r in rows:
        if kept and r.range_value <= kept[-1].range_value:
            break
        kept.append(r)
    return kept


def build(sources: list[str]) -> tuple[list[str], int]:
    """CSV lines for one table and the number of printed rows it does not use."""
    merged: dict[float, Row] = {}
    unused = 0
    for name in sources:
        t = read_transcription(TRANSCRIPTIONS / name)
        unused += t.unused_printed_rows
        for r in t.rows:
            have = merged.get(r.range_value)
            if have is None:
                merged[r.range_value] = r
            elif have.cells() != r.cells():
                raise ValueError(f"sources disagree at {r.range_yd} yd:\n  {have.printed}\n  {r.printed}")
    return [HEADER] + [merged[k].csv_line() for k in sorted(merged)], unused


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--write", action="store_true", help="rewrite the CSVs (default: check only)")
    args = ap.parse_args()
    bad = 0
    for out_rel, sources in MANIFEST.items():
        out = ROOT / out_rel
        want, unused = build(sources)
        detail = f"{len(want) - 1} rows" + (f"; {unused} printed rows not used" if unused else "")
        if args.write:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("\n".join(want) + "\n", encoding="utf-8", newline="\n")
            print(f"wrote  {out_rel}  ({detail})")
            continue
        have = out.read_text(encoding="utf-8-sig").split() if out.exists() else None
        if have == want:
            print(f"ok     {out_rel}  ({detail})")
        else:
            bad += 1
            print(f"DIFF   {out_rel}  ({'missing' if have is None else 'differs from its transcription'})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
