"""Generate the historian-facing test-corpus assumptions document.

Produces TWO artifacts in Docs/:

  - test_corpus_naval_assumptions.md   (Markdown copy - annotate a COPY of it;
                                        this script rewrites the file)
  - test_corpus_naval_assumptions.pdf  (fixed rendering for handoff)

The document catalogs every naval-side input -> expected-output assumption
the automated test suite treats as ground truth, so the historian can
review the SCENARIOS themselves (are these plates/shells/velocities/
obliquities historically sensible?) independently of the code.

Read from the tree at generation time, so that re-running this script keeps
the document in step with it:

  - the named fixtures (tests/fixtures/facehard, m79apclc, kd_solver);
  - the sizes of the bulk corpora of stored runs of the original programs;
  - counts from the shipped data (guns, shells, FACEHARD classes, body
    weights, range tables);
  - the estimator-versus-range-table figures of
    Docs/v1.7-kd-validation-report.json;
  - the M79APCLC kernel's own scope sentences.

Everything else is prose. Where the prose quotes a figure that a test fixes,
it names the test: when that test's figure is changed, change the sentence
here too. Figures that no test fixes - in section 5a the 14-inch Mk 16 Mod 4
shots taken one by one and the counts of plate numbers, in sections 6 and 7
the worked examples - are recomputed on every run and compared with the
sentences; the script stops if one has moved.

    .venv/Scripts/python.exe tools/generate_test_assumptions_doc.py
    .venv/Scripts/python.exe tools/generate_test_assumptions_doc.py --out-dir SOME/FOLDER

(`--out-dir` writes both files somewhere else, to look at them before
replacing the ones in Docs/.)

IMPORTANT: run with the NATIVE Qt platform (i.e. do NOT set
QT_QPA_PLATFORM=offscreen) — the offscreen platform cannot load system
fonts on Windows and renders every glyph as a solid box in the PDF. No
window is shown either way; QPdfWriter paints straight to the file.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import gzip
import html as _html
import json
import math
import statistics
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from alpheidae import __version__ as ALPHEIDAE_VERSION  # noqa: E402
from alpheidae.calc.facehard.armor_info import FH80ArmorIndex  # noqa: E402
from alpheidae.calc.facehard.projectile_data import FH80Nation, get_projectile  # noqa: E402
from alpheidae.calc.m79apclc import (  # noqa: E402
    CAPPED_NAVY_AP_COMPARISON,
    scope_departures,
)

FIXTURES = REPO / "tests" / "fixtures"
DOCS = REPO / "Docs"
OUT_NAME = "test_corpus_naval_assumptions"

# Short historian-readable labels for the (nation, projectile) indices that
# appear in the FACEHARD fixture corpus. Each label says what the FH80
# projectile menu says the class is (the menu text is ported in
# alpheidae/calc/facehard/projectile_menu.py: USPROJ FH80SBM2.BAS:1337-1359,
# the other nations FH80SBM1.BAS). Where a parity fixture runs a class with
# the dimensions of another shell, the label says so - parity does not depend
# on which historical shell a class stands for, the reader of this table does.
PROJ_LABELS: dict[tuple[int, int], str] = {
    (1, 5): 'US Midvale tough-steel AP shot/shell, uncapped (1895-1910)',
    (1, 8): 'US average Navy 1911-23 soft-capped APC (not Midvale 1916)',
    (1, 16): 'US class 16 = 3" Mk 29-1/30-1, 8" Mk 19 Mods 1-3, ACD Mk 20-1 APC (run here with 14" inputs)',
    (1, 17): 'US class 17 = 8" AP Mk 19 Mods 4-6 (run here with 14" 1,500-lb inputs)',
    (1, 20): 'US 16" AP Mk 8 Mods 6-8 (2,700 lb, Iowa); class 20 = latest-Mod Navy APC',
    (2, 11): 'British post-WWI CPBC/SAP with hood (run here with 8" 256-lb inputs; the 8" SAPC is class 12)',
    (2, 15): 'British 16" APC Mk Ib (Nelson)',
    (2, 16): 'British 14" Mk 1B/8B (KGV), 15" Mk 13A/17B/22B (non-Cardonald), 16" Mk 2B APC',
    (2, 17): 'British 15" APC Mk 17B "Cardonald" (Royal Ordnance Factory, hardened, 1940-45)',
    (3, 8): 'German Krupp tough-capped 28.3-38cm L/3.2-3.6 APC (1911-18)',
    (3, 14): 'German 28.3cm Pzgr. L/4.4 (Scharnhorst)',
    (3, 15): 'German 38cm Pzgr. L/4.4 (Bismarck)',
    (4, 8): 'French 1940 APC (Richelieu 380mm)',
    (5, 12): 'Italian-design 15-38cm APC (here the 381mm Palla, Littorio)',
    (6, 2): 'Japanese average uncapped steel AP shot/shell (1890-1911; DEFAULT3)',
    (6, 8): 'Japanese Mk 6 / Type 88 APC with cap head (20/36/41cm)',
    (6, 9): 'Japanese Type 91/1 APC with cap head (36/41/46cm)',
    (6, 10): 'Japanese uncapped Type 91 AP with cap head (15.5/20.3cm)',
    (7, 8): 'Austro-Hungarian Skoda APC (P.Gr.), tough cap, 1909-18 (here the 30.5cm K10)',
    (8, 6): 'Russian post-1906 tough-capped APC (1907-45)',
}

# Two-letter nation codes for the "class" a FACEHARD scenario runs
# (Okun's nation menu, FH80SBM1.BAS:1120-1127, in its own order).
NATION_CODES = {1: "US", 2: "GB", 3: "DE", 4: "FR", 5: "IT", 6: "JP", 7: "AH", 8: "RU"}

# What M79apclc.exe says about the shot, in the program's own words
# (M79apclc.bas:134, 138, 139), keyed on the outcome stored with a fixture.
M79_OUTCOME_TEXT = {
    "nose_first": "Nose-First Penetration",
    "base_first": "Base-First Penetration",
    "no_penetration": "No complete penetration",
}

# The question M79apclc.exe put again instead of computing (the fixture's
# `reprompt` field names the program's variable).
M79_REASKED_TEXT = {
    "D": "asked again for the diameter",
    "WT": "asked again for the weight",
    "TA": "asked again for the plate thickness",
    "QA": "asked again for the plate quality factor",
    "OB": "asked again for the obliquity",
    "VS": "asked again for the striking velocity",
    "PE": "asked again for the percent elongation",
}


# --------------------------------------------------------------------------
# Dual-format document builder (Markdown + QTextDocument-friendly HTML)
# --------------------------------------------------------------------------


class Doc:
    def __init__(self) -> None:
        self.md: list[str] = []
        self.html: list[str] = []

    def h(self, level: int, text: str) -> None:
        self.md.append("#" * level + " " + text + "\n")
        self.html.append(f"<h{level}>{_html.escape(text)}</h{level}>")

    def p(self, text: str) -> None:
        self.md.append(text + "\n")
        self.html.append(f"<p>{_html.escape(text)}</p>")

    def bullets(self, items: list[str]) -> None:
        for it in items:
            self.md.append(f"- {it}")
        self.md.append("")
        lis = "".join(f"<li>{_html.escape(it)}</li>" for it in items)
        self.html.append(f"<ul>{lis}</ul>")

    def numbered(self, items: list[str]) -> None:
        for n, it in enumerate(items, start=1):
            self.md.append(f"{n}. {it}")
        self.md.append("")
        lis = "".join(f"<li>{_html.escape(it)}</li>" for it in items)
        self.html.append(f"<ol>{lis}</ol>")

    def table(self, headers: list[str], rows: list[list[str]]) -> None:
        self.md.append("| " + " | ".join(headers) + " |")
        self.md.append("|" + "|".join("---" for _ in headers) + "|")
        for r in rows:
            self.md.append("| " + " | ".join(r) + " |")
        self.md.append("")
        th = "".join(
            f"<td bgcolor='#d8d8d8'><b>{_html.escape(h)}</b></td>" for h in headers
        )
        trs = [f"<tr>{th}</tr>"]
        for r in rows:
            tds = "".join(f"<td>{_html.escape(c)}</td>" for c in r)
            trs.append(f"<tr>{tds}</tr>")
        self.html.append(
            "<table border='0.5' cellspacing='0' cellpadding='2' width='100%'>"
            + "".join(trs) + "</table><p></p>"
        )

    def render_md(self) -> str:
        return "\n".join(self.md)

    def render_html(self) -> str:
        return "<html><body>" + "\n".join(self.html) + "</body></html>"


def _fmt(x, nd=0) -> str:
    if x is None:
        return "—"
    if isinstance(x, float) and nd == 0 and x == int(x):
        return str(int(x))
    return f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def _num(x) -> str:
    """A fixture input exactly as it was given to the program: no rounding
    (277.5 stays 277.5, 0.003 stays 0.003), no trailing zeros."""
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float):
        if not math.isfinite(x):
            return "not a number" if x != x else ("infinite" if x > 0 else "-infinite")
        text = format(Decimal(repr(x)), "f")
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return text
    return str(x)


def _count(n: int) -> str:
    """A count with thousands separators: 22,344."""
    return f"{n:,}"


def _require(condition: bool, what: str) -> None:
    """Stop rather than print a sentence the tree no longer bears out.

    A few sentences of `build()` name things the counts only number (which
    table, which armor, how the range tables divide by source). When such a
    count moves, the sentence has to be rewritten by a person first.
    """
    if not condition:
        raise SystemExit(
            f"generate_test_assumptions_doc: {what}. Bring the prose of build() "
            "into line with the tree, then run again.")


# --------------------------------------------------------------------------
# Fixture loaders
# --------------------------------------------------------------------------


def facehard_rows() -> list[list[str]]:
    rows = []
    for p in sorted((FIXTURES / "facehard").glob("*.json")):
        d = json.loads(p.read_text())
        i = d["inputs"]
        nat = i["nation_index"]
        proj = i["projectile_index"]
        flags = []
        if i.get("curved_plate"):
            flags.append("curved plate")
        if i.get("caphd_removed"):
            flags.append("windscreen and cap head removed")
        if i.get("body_weight_lb") == i.get("weight_lb"):
            flags.append("no nose coverings (WB = WT)")
        dmg = d.get("expected_damage") or {}
        label = PROJ_LABELS.get((nat, proj), f"{FH80Nation(nat).name} projectile class {proj}")
        armor = FH80ArmorIndex(i["armor_index"])
        rows.append([
            d["name"],
            f"{NATION_CODES[nat]} {proj}: {label}",
            f"{int(armor)} {armor.name}",
            _num(i["plate_thickness_in"]),
            _num(i["diameter_in"]),
            _num(i["weight_lb"]),
            _num(i["body_weight_lb"]),
            _num(i["striking_velocity_fps"]),
            _num(i["obliquity_deg"]),
            ", ".join(flags) if flags else "—",
            f"{d['expected_n1_nbl_with_damage_fps']} / {d['expected_n4_nbl_undamaged_fps']}",
            f"{d['expected_h1_hbl_with_damage_fps']} / {d['expected_h4_hbl_undamaged_fps']}",
            _fmt(dmg.get("pentyp")),
        ])
    return rows


def facehard_body_weight_shares() -> tuple[int, int]:
    """(named FACEHARD scenarios, those whose body weight WB is between 73 and
    76 per cent of the total weight WT) - the mark of an estimated figure."""
    shares = []
    for p in sorted((FIXTURES / "facehard").glob("*.json")):
        i = json.loads(p.read_text())["inputs"]
        shares.append(i["body_weight_lb"] / i["weight_lb"])
    return len(shares), sum(1 for s in shares if 0.73 <= s <= 0.76)


def m79_rows() -> tuple[list[list[str]], list[list[str]]]:
    """The named M79APCLC fixtures: (runs of M79apclc.exe, runs of M79lprnt.exe).

    The two programs are told apart by what the fixture holds: M79lprnt, the
    table-printing companion, is not given a striking velocity.
    """
    apclc: list[list[str]] = []
    lprnt: list[list[str]] = []
    for p in sorted((FIXTURES / "m79apclc").glob("*.json")):
        d = json.loads(p.read_text())
        i = d["inputs"]
        printed = d.get("printed") or {}
        common = [
            d["name"],
            _num(i["diameter_in"]),
            _num(i["weight_lb"]),
            _num(i["plate_thickness_in"]),
            _num(i["plate_quality_factor"]),
            _num(i["pct_elongation"]),
            _num(i["obliquity_deg"]),
        ]
        if "striking_velocity_fps" not in i:
            note = ('the program prints "NBL > 3500:  TERMINATING RUN!"'
                    if printed.get("nbl_over_3500") else "—")
            lprnt.append([
                *common,
                _num(d.get("expected_nbl_fps")),
                _num(printed.get("nbl_nf_fps")),
                note,
            ])
            continue
        reasked = d.get("reprompt")
        if reasked:
            outcome = M79_REASKED_TEXT.get(reasked, f"asked again ({reasked})")
        else:
            outcome = M79_OUTCOME_TEXT.get(printed.get("outcome"), _num(printed.get("outcome")))
        apclc.append([
            *common,
            _num(i["striking_velocity_fps"]),
            _num(d.get("expected_nbl_fps")),
            _num(printed.get("nbl_nf_fps")),
            outcome,
            _num(printed.get("ex_deg")),
            _num(printed.get("vr_fps")),
        ])
    return apclc, lprnt


def kd_rows() -> list[list[str]]:
    rows = []
    kd_dir = FIXTURES / "kd_solver"
    if not kd_dir.exists():
        return rows
    for p in sorted(kd_dir.glob("*.json")):
        d = json.loads(p.read_text())
        i = d.get("inputs", d)
        e = d.get("expected", {})
        if i.get("auto_set"):
            # the listing's "auto-set intervals" option: starting interval and
            # velocity tolerance (BAS:360-390)
            interval = (f"auto-set from {i.get('integration_interval_s')} s, "
                        f"tol {i.get('error_tolerance_mps')} m/s")
        else:
            interval = f"fixed {i.get('integration_interval_s')} s"
        rows.append([
            p.stem.replace("jurens_3pass_", ""),
            str(i.get("drag_table", "KD8")),
            str(i.get("atmosphere", "?")),
            _fmt(i.get("caliber_mm"), 1),
            _fmt(i.get("mass_kg"), 1),
            _fmt(i.get("muzzle_velocity_mps"), 1),
            _fmt(i.get("departure_angle_deg"), 2),
            _fmt(i.get("form_factor"), 3),
            interval,
            _fmt(e.get("range_m"), 0),
            _fmt(e.get("vstrike_mps"), 1),
            _fmt(e.get("aof_deg"), 2),
            _fmt(e.get("tof_s"), 2),
        ])
    return rows


# --------------------------------------------------------------------------
# Counts read from the tree
# --------------------------------------------------------------------------


def facehard_bulk_counts() -> dict[str, int]:
    """Stored FACEHD80.EXE runs under tests/fixtures/facehard/bulk, by what
    the program did, plus the extra screens captured for rare sentences."""
    bulk = FIXTURES / "facehard" / "bulk"
    files = sorted(bulk.glob("*.jsonl.gz"))
    if not files:
        raise SystemExit(f"no bulk corpus under {bulk}")
    outcomes: Counter[str] = Counter()
    for path in files:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    outcomes[json.loads(line)["exe"]["outcome"]] += 1
    with gzip.open(FIXTURES / "facehard" / "report_text_extra.jsonl.gz",
                   "rt", encoding="utf-8") as fh:
        extra = sum(1 for line in fh if line.strip())
    known = {"results", "reprompt", "runtime_error", "indeterminate"}
    if set(outcomes) - known:
        raise SystemExit(f"bulk corpus has an outcome this document does not describe: "
                         f"{sorted(set(outcomes) - known)}")
    return {
        "files": len(files),
        "total": sum(outcomes.values()),
        "results": outcomes["results"],
        "reprompt": outcomes["reprompt"],
        "runtime_error": outcomes["runtime_error"],
        "indeterminate": outcomes["indeterminate"],
        "extra_screens": extra,
    }


def m79_corpus_counts(name: str) -> tuple[int, int]:
    """(stored runs, runs in which the program asked again) of one M79 corpus."""
    with gzip.open(FIXTURES / "m79apclc" / name, "rt", encoding="ascii") as fh:
        fh.readline()                      # header: input and field names
        rows = [json.loads(line) for line in fh if line.strip()]
    return len(rows), sum(1 for row in rows if row.get("o") is None)


def range_table_build_counts() -> tuple[int, list[str]]:
    """(shipped range tables that tools/build_range_tables.py rebuilds from an
    as-printed transcription, ids of the shipped tables it does not)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "build_range_tables", REPO / "tools" / "build_range_tables.py")
    assert spec is not None and spec.loader is not None
    tool = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = tool      # its dataclasses resolve annotations there
    try:
        spec.loader.exec_module(tool)
        built = {Path(rel).stem for rel in tool.MANIFEST
                 if rel.startswith("data/range_tables/")}
    finally:
        sys.modules.pop(spec.name, None)
    shipped = sorted(p.stem for p in (REPO / "data" / "range_tables").glob("*.csv"))
    return (sum(1 for s in shipped if s in built),
            [s for s in shipped if s not in built])


# Mach 2.5 at the muzzle in the 1984 listing's own terms: its sound speed at
# sea level is 344 m/s (BAS:890), so 860 m/s. Above it a KD8 shot starts in
# or beyond the band of the four unassigned table slots.
KD8_GAP_MV_FPS = 860.0 / 0.3048


def data_counts() -> dict[str, int]:
    """Counts from the shipped data (the user's own entries are not read)."""
    from alpheidae.data.loader import load_all

    reg = load_all(user_root=False)
    shells = [(g, s) for g in reg.guns.values() for s in g.shells]
    fast_guns = {
        g.id for g, s in shells
        for mv in (s.new_gun_mv_fps, s.avg_gun_mv_fps, s.supercharge_mv_fps)
        if mv is not None and mv > KD8_GAP_MV_FPS
    }
    mapped = [s for _, s in shells if s.fh80_projectile_index is not None]
    need_wb = [
        s for s in mapped
        if s.body_weight_lb is None
        and abs(get_projectile(s.fh80_nation_index, s.fh80_projectile_index).apcap) == 1
    ]
    by_id = {(g.id, s.id): s for g, s in shells}
    new_gun = other_mv = no_mv = 0
    for rt in reg.range_tables.values():
        s = by_id[(rt.gun_id, rt.shell_id)]

        def same(mv: float | None, table_mv: float = rt.mv_fps) -> bool:
            return mv is not None and abs(mv - table_mv) <= 0.5

        if same(s.new_gun_mv_fps):
            new_gun += 1
        elif same(s.avg_gun_mv_fps) or same(s.supercharge_mv_fps):
            other_mv += 1
        else:
            no_mv += 1
    undocumented = [
        a for a in reg.armors.values()
        if any(b is not None and not b.is_sourced for b in (a.pqf_facehard, a.pqf_m79apclc))
    ]
    return {
        "guns": len(reg.guns),
        "armors": len(reg.armors),
        "shells": len(shells),
        "mapped": len(mapped),
        "with_body_weight": sum(1 for _, s in shells if s.body_weight_lb is not None),
        "need_body_weight": len(need_wb),
        "outside_m79_scope": sum(1 for _, s in shells if scope_departures(s)),
        "range_tables": len(reg.range_tables),
        "guns_with_table": len({rt.gun_id for rt in reg.range_tables.values()}),
        "tables_new_gun_mv": new_gun,
        "tables_other_mv": other_mv,
        "tables_unlisted_mv": no_mv,
        "undocumented_armors": len(undocumented),
        "guns_above_kd8_gap": len(fast_guns),
    }


def kd_validation_summary() -> dict[str, float] | None:
    """Cross-table figures of Docs/v1.7-kd-validation-report.json (written by
    tools/validate_kd_vs_range_tables.py), computed the way that tool prints
    its "cross-table median" line. None if the report is not there."""
    path = DOCS / "v1.7-kd-validation-report.json"
    if not path.exists():
        return None
    reports = json.loads(path.read_text(encoding="utf-8"))

    def column(mode: str, key: str) -> list[float]:
        return [r["summary"][mode][key] for r in reports
                if r["summary"][mode][key] is not None]

    raw_v = column("raw_ff1", "median_abs_vstrike_pct")
    raw_a = column("raw_ff1", "median_abs_aof_deg")
    fit_v = column("fitted_ff", "median_abs_vstrike_pct")
    fit_a = column("fitted_ff", "median_abs_aof_deg")
    return {
        "tables": len(reports),
        "raw_v": statistics.median(raw_v), "raw_v_max": max(raw_v), "raw_v_min": min(raw_v),
        "raw_a": statistics.median(raw_a), "raw_a_max": max(raw_a), "raw_a_min": min(raw_a),
        "fit_v": statistics.median(fit_v), "fit_a": statistics.median(fit_a),
    }


# The figures section 5a quotes that no test fixes: the shot-by-shot view and
# the counts of plate numbers. `build()` compares them with a fresh computation
# (`mk16_shot_figures`) and stops if one has moved.
MK16_FIGURES_QUOTED: dict[str, object] = {
    # each shot at its own thickness and obliquity
    "shots": 87,
    "shots_on_the_required_side": 37,
    "failed_at_or_above_limit": 35,
    "failed_at_or_above_max_pct": 7.9,
    "failed_at_or_above_median_pct": 0.8,
    "penetrated_below_limit": 15,
    "penetrated_below_max_pct": 10.0,
    "penetrated_below_median_pct": 1.3,
    "misses_within_2_pct": 38,
    # pooled by plate number, as tests/test_facehard_real_world_validation.py does
    "numbers": 57,
    "numbers_single_shot": 37,
    "numbers_several_shots": 20,
    "numbers_mixed_conditions": 16,
    "numbers_two_sided": 17,
    "numbers_failed_shot_faster": 9,
    "numbers_consistent": 21,
    "numbers_limit_below_a_failure": 29,
    "numbers_limit_above_a_penetration": 14,
    "numbers_both": 7,
    "numbers_over_predicted_as_the_test_counts": 7,
    "makers_of_8915": ("Bethlehem", "Midvale"),
    "obliquities_of_5A306A1": (20.0, 30.0, 35.0),
}


# Figures of sections 6 and 7 that the prose quotes and no test fixes, checked
# in the same way (`worked_example_figures`).
WORKED_EXAMPLES_QUOTED: dict[str, object] = {
    # Iowa belt (19 deg), angle of fall 28.25 deg, target angle 45 deg
    "iowa_ta45_exact_deg": 64.22,
    "iowa_ta45_short_form_deg": 61.32,
    # 16-inch AP Mk 8 (US 20, 2,700 / 2,355.6 lb) on 12.1 in of armor 20 at 1,567 ft/s
    "facehard_limit_at_exact_fps": 3683,
    "facehard_limit_at_short_form_fps": 3020,
    # pitch on an inclined belt
    "broadside_shift_for_5deg_pitch_deg": 0.03,
    "iowa_ta60_deg": 55.44,
    "iowa_ta60_bow_up_5_deg": 54.53,
    "iowa_ta60_bow_down_5_deg": 56.27,
    # 3-inch M79 (15 lb) on 3 in of plate at normal impact
    "de_marre_c121_fps": 1570,
    "m79apclc_fps": 1583,
}


def worked_example_figures() -> dict[str, object]:
    """The worked examples of sections 6 and 7, recomputed with the software."""
    from alpheidae.calc.de_marre import de_marre_v_nbl
    from alpheidae.calc.facehard.nbl_pipeline import (
        FacehardInputs,
        compute_facehard_nbl_hbl,
    )
    from alpheidae.calc.m79apclc import m79apclc_navy_ballistic_limit
    from alpheidae.geometry.compound_angle import (
        DetailedAngleInputs,
        reduce_to_net_obliquity,
    )

    def reduced(**inputs: float):
        return reduce_to_net_obliquity(DetailedAngleInputs(**inputs))

    def facehard_limit(obliquity_deg: float) -> float:
        return compute_facehard_nbl_hbl(FacehardInputs(
            armor=20, nation=1, projectile_index=20, plate_thickness_in=12.1,
            diameter_in=16.0, weight_lb=2700.0, body_weight_lb=2355.6,
            obliquity_deg=obliquity_deg, striking_velocity_fps=1567.0,
        )).vlmt_nbl_fps

    iowa = {"angle_of_fall_deg": 28.25, "belt_inclination_deg": 19.0}
    at45 = reduced(**iowa, target_angle_deg=45.0)
    level = reduced(angle_of_fall_deg=20.0, belt_inclination_deg=10.0)
    pitched = reduced(angle_of_fall_deg=20.0, belt_inclination_deg=10.0,
                      target_pitch_deg=5.0)
    return {
        "iowa_ta45_exact_deg": round(at45.theta_net_deg, 2),
        "iowa_ta45_short_form_deg": round(at45.theta_net_cosine_product_deg, 2),
        "facehard_limit_at_exact_fps": round(facehard_limit(at45.theta_net_deg)),
        "facehard_limit_at_short_form_fps": round(
            facehard_limit(at45.theta_net_cosine_product_deg)),
        "broadside_shift_for_5deg_pitch_deg": round(
            abs(level.theta_net_deg - pitched.theta_net_deg), 2),
        "iowa_ta60_deg": round(reduced(**iowa, target_angle_deg=60.0).theta_net_deg, 2),
        "iowa_ta60_bow_up_5_deg": round(
            reduced(**iowa, target_angle_deg=60.0, target_pitch_deg=5.0).theta_net_deg, 2),
        "iowa_ta60_bow_down_5_deg": round(
            reduced(**iowa, target_angle_deg=60.0, target_pitch_deg=-5.0).theta_net_deg, 2),
        "de_marre_c121_fps": round(de_marre_v_nbl(3.0, 3.0, 15.0, 0.0, 1.21)),
        "m79apclc_fps": round(m79apclc_navy_ballistic_limit(
            plate_thickness_in=3.0, diameter_in=3.0, weight_lb=15.0, obliquity_deg=0.0,
            plate_quality_factor=1.0, pct_elongation=25.0)),
    }


#: Section 5d quotes these for M79APCLC against Hershey's table; recomputed
#: at every run, and the script stops if one has moved.
M79_TABLE_QUOTED = {
    "rows": 152, "rows_marked": 8, "corrected_n": 106, "corrected_median": 0.18,
    "corrected_half_within": 1.2, "corrected_min": -5.8, "corrected_max": 12.8,
    "median_35_and_over": 2.65, "n_35_and_over": 14,
    "uncorrected_n": 144, "uncorrected_min": -6.6, "uncorrected_max": 17.5,
    "tensile_min_kpsi": 85, "tensile_max_kpsi": 135,
}


def m79_table_figures() -> dict[str, object]:
    """Section 5d's M79APCLC figures, with the case builder of
    tests/real_world_trials.py itself."""
    import importlib
    import statistics

    sys.path.insert(0, str(REPO))
    try:
        t = importlib.import_module("tests.real_world_trials")
    finally:
        sys.path.remove(str(REPO))
    cases = [(c, t.predict_m79(c)) for c in t.m79_cases()]
    std = [(c, v) for c, v in cases if c.standard_plate]
    cor = [(c, t.pct(v, c.vl_corrected)) for c, v in std if c.vl_corrected is not None]
    unc = [t.pct(v, c.vl_uncorrected) for c, v in std]
    high = [d for c, d in cor if c.ob >= 35.0]
    return {
        "rows": len(cases), "rows_marked": len(cases) - len(std),
        "corrected_n": len(cor),
        "corrected_median": round(statistics.median(d for _, d in cor), 2),
        "corrected_half_within": round(statistics.median(abs(d) for _, d in cor), 1),
        "corrected_min": round(min(d for _, d in cor), 1),
        "corrected_max": round(max(d for _, d in cor), 1),
        "median_35_and_over": round(statistics.median(high), 2), "n_35_and_over": len(high),
        "uncorrected_n": len(unc), "uncorrected_min": round(min(unc), 1),
        "uncorrected_max": round(max(unc), 1),
        "tensile_min_kpsi": round(min(c.tensile_psi for c, _ in cases) / 1000),
        "tensile_max_kpsi": round(max(c.tensile_psi for c, _ in cases) / 1000),
    }


def mk16_shot_figures() -> dict[str, object]:
    """Section 5a recomputed, with the loader and the FACEHARD call of
    tests/test_facehard_real_world_validation.py itself."""
    import importlib

    sys.path.insert(0, str(REPO))
    try:
        t = importlib.import_module("tests.test_facehard_real_world_validation")
    finally:
        sys.path.remove(str(REPO))
    rows = t._load_rows()

    # Shot by shot. Margins are per cent of the striking velocity, the
    # denominator of the shipped facehard_mk16mod4_predictions_vs_observed.csv.
    failed_high: list[float] = []
    penetrated_low: list[float] = []
    close = right_side = 0
    for r in rows:
        limit = t._run_facehard(
            r["thickness_in"], r["obliquity_deg"], r["velocity_fps"]).vlmt_nbl_fps
        v = round(r["velocity_fps"])
        penetrated = r["outcome"] in t._ABOVE_NBL
        if penetrated == (v >= limit):
            right_side += 1
            continue
        (penetrated_low if penetrated else failed_high).append(100 * abs(limit - v) / v)
        close += abs(v - limit) <= 0.02 * limit

    # Pooled by plate number, at the median thickness and obliquity.
    numbers = t._group_by_plate(rows)
    several = mixed = two_sided = inverted = 0
    consistent = below = above = both = 0
    for shots in numbers.values():
        if len(shots) > 1:
            several += 1
            mixed += (len({s["thickness_in"] for s in shots}) > 1
                      or len({s["obliquity_deg"] for s in shots}) > 1)
        failed = [s["velocity_fps"] for s in shots if s["outcome"] in t._BELOW_NBL]
        passed = [s["velocity_fps"] for s in shots if s["outcome"] in t._ABOVE_NBL]
        if failed and passed:
            two_sided += 1
            inverted += max(failed) > min(passed)
        limit = t._predict_nbl(
            statistics.median(s["thickness_in"] for s in shots),
            statistics.median(s["obliquity_deg"] for s in shots),
            [s["velocity_fps"] for s in shots])
        over = bool(passed) and limit > min(passed)
        under = bool(failed) and limit < max(failed)
        consistent += not over and not under
        below += under
        above += over
        both += over and under
    return {
        "shots": len(rows),
        "shots_on_the_required_side": right_side,
        "failed_at_or_above_limit": len(failed_high),
        "failed_at_or_above_max_pct": round(max(failed_high), 1),
        "failed_at_or_above_median_pct": round(statistics.median(failed_high), 1),
        "penetrated_below_limit": len(penetrated_low),
        "penetrated_below_max_pct": round(max(penetrated_low), 1),
        "penetrated_below_median_pct": round(statistics.median(penetrated_low), 1),
        "misses_within_2_pct": close,
        "numbers": len(numbers),
        "numbers_single_shot": len(numbers) - several,
        "numbers_several_shots": several,
        "numbers_mixed_conditions": mixed,
        "numbers_two_sided": two_sided,
        "numbers_failed_shot_faster": inverted,
        "numbers_consistent": consistent,
        "numbers_limit_below_a_failure": below,
        "numbers_limit_above_a_penetration": above,
        "numbers_both": both,
        "numbers_over_predicted_as_the_test_counts": above - both,
        "makers_of_8915": tuple(sorted({r["manufacturer"] for r in numbers["8915"]})),
        "obliquities_of_5A306A1": tuple(
            sorted({r["obliquity_deg"] for r in numbers["5A306A1"]})),
    }


# --------------------------------------------------------------------------
# Document content
# --------------------------------------------------------------------------


def build() -> Doc:
    doc = Doc()
    today = _dt.date.today().isoformat()
    fh = facehard_rows()
    m79, lprnt = m79_rows()
    kd = kd_rows()
    bulk = facehard_bulk_counts()
    m79_runs, m79_reasked = m79_corpus_counts("exe_corpus.jsonl.gz")
    lprnt_runs, lprnt_reasked = m79_corpus_counts("lprnt_exe_corpus.jsonl.gz")
    data = data_counts()
    kdv = kd_validation_summary()
    wb_total, wb_estimated = facehard_body_weight_shares()
    rt_built, rt_not_built = range_table_build_counts()

    _require(data["range_tables"] == 37,
             "the number of shipped range tables is no longer 37 (section 4a divides "
             "them 17 / 6 / 14 by source, after Docs/range_table_verification.md)")
    _require(data["tables_unlisted_mv"] == 1,
             "the number of range tables for a muzzle velocity that no shell record "
             "lists is no longer 1 (section 4a and a question of section 9 name the "
             "British 15-inch 4crh table)")
    _require(data["undocumented_armors"] == 1,
             "the number of shipped armors of undocumented plate quality is no longer "
             "1 (section 8 describes the one Russian record)")
    _require(rt_built + len(rt_not_built) == data["range_tables"],
             "data/range_tables holds CSV files the registry does not load")
    mk16 = mk16_shot_figures()
    mk16_moved = sorted(k for k, quoted in MK16_FIGURES_QUOTED.items() if mk16.get(k) != quoted)
    _require(not mk16_moved,
             "section 5a quotes figures of the 14-inch Mk 16 Mod 4 comparison that the "
             "port and the data no longer give ("
             + "; ".join(f"{k} is now {mk16.get(k)!r}" for k in mk16_moved) + ")")
    m79_table = m79_table_figures()
    m79_moved = sorted(k for k, quoted in M79_TABLE_QUOTED.items() if m79_table.get(k) != quoted)
    _require(not m79_moved,
             "section 5d quotes figures of M79APCLC against Hershey's Table I that the "
             "port and the data no longer give ("
             + "; ".join(f"{k} is now {m79_table.get(k)!r}" for k in m79_moved) + ")")
    worked = worked_example_figures()
    worked_moved = sorted(k for k, quoted in WORKED_EXAMPLES_QUOTED.items()
                          if worked.get(k) != quoted)
    _require(not worked_moved,
             "sections 6 and 7 quote worked examples that the software no longer "
             "gives (" + "; ".join(f"{k} is now {worked.get(k)!r}" for k in worked_moved)
             + ")")

    doc.h(1, "Alpheidae Test Corpus — Naval-Side Assumptions")
    doc.p(f"Generated {today} from the test fixtures and data of Alpheidae "
          f"{ALPHEIDAE_VERSION}. Named scenarios at generation: {len(fh)} of FACEHARD, "
          f"{len(m79) + len(lprnt)} of M79APCLC ({len(m79)} runs of M79apclc.exe and "
          f"{len(lprnt)} of its companion M79lprnt.exe), {len(kd)} of exterior ballistics. "
          f"Behind them stand the bulk corpora of stored runs of the original programs: "
          f"{_count(bulk['total'])} of FACEHD80.EXE, {_count(m79_runs)} of M79apclc.exe and "
          f"{_count(lprnt_runs)} of M79lprnt.exe.")
    doc.p("PURPOSE — This document lists every input → expected-output assumption the "
          "automated test suite treats as true, in naval-historical terms, so it can be "
          "reviewed WITHOUT reading code. If a scenario below is historically wrong "
          "(implausible plate, mismatched shell, impossible velocity, wrong obliquity "
          "convention), the software will faithfully reproduce the wrong scenario — the "
          "tests only hold the software to its sources; they cannot detect a bad "
          "scenario. That review is yours. The bulk corpora are inputs generated to "
          "exercise every branch of the programs, not historical scenarios; they are "
          "described here but not listed.")
    doc.p("The editable copy of this document is Docs/test_corpus_naval_assumptions.md; "
          "the PDF is a fixed rendering of the same content. Annotate a copy of the .md "
          "(or mark up the PDF) and return it; each table row names the exact test "
          "fixture so comments can be applied precisely. Both files are rewritten "
          "whenever the document is regenerated.")

    # ------------------------------------------------------------------ 1
    doc.h(2, "1. What is treated as ground truth (in priority order)")
    doc.numbered([
        "Nathan Okun's QuickBASIC source listings — FH80MAIN.BAS, FH80SBM1.BAS and "
        "FH80SBM2.BAS for FACEHARD 8.0, M79apclc.bas and M79lprnt.bas for M79APCLC — kept "
        "unaltered in Docs/facehard/ and Docs/M79APCLC/. The ports follow them statement "
        "by statement. Where a listing has a slip, the port makes the same slip and "
        "says so; nothing is corrected.",

        "Okun's original programs themselves — FACEHD80.EXE, M79apclc.exe and "
        "M79lprnt.exe — run under the DOSBox-Staging emulator with scripted answers, and "
        "their output stored. Where a reading of the listing can be doubted, the program "
        "decides, not the reading: that every stored value is rounded to single "
        "precision, what follows the square root of a negative number or a division by "
        "zero, how a number is printed. The stored outputs are the named scenarios of "
        f"sections 2 and 3 and three bulk corpora: {_count(bulk['total'])} runs of "
        f"FACEHD80.EXE ({_count(bulk['results'])} in which it printed its result "
        f"screens, {_count(bulk['reprompt'])} in which it asked again for an answer it "
        f"would not take, {_count(bulk['runtime_error'])} in which it stopped with a "
        f"run-time error and {_count(bulk['indeterminate'])} in which it printed "
        f"\"-1.#IND\" in place of a limit), with {bulk['extra_screens']} further runs "
        f"captured for sentences the program rarely prints; {_count(m79_runs)} runs of "
        f"M79apclc.exe ({_count(m79_reasked)} of them an answer asked for again); and "
        f"{_count(lprnt_runs)} of M79lprnt.exe ({_count(lprnt_reasked)} asked again). "
        "Tolerance: none. The port must reproduce every character of FACEHD80's two "
        "result screens and every number the M79 programs print, must refuse the "
        "answers the programs ask for again, and must stop with the same error where "
        "FACEHD80 stops. The one place it does not follow the program is a plate of a "
        "few thousandths of an inch, whose limits come out as 0 ft/sec. There the "
        "program's arithmetic produces a not-a-number; it then either prints "
        "\"-1.#IND\" or stops with \"Overflow\" a few steps later. The port stops at "
        "the not-a-number and refuses the shot, without reproducing either.",

        "William Jurens's 1984 'Exterior Ballistics with Microcomputers' program "
        "listing (Applesoft BASIC, journal pp. 69-71) for the exterior-ballistics "
        "equations, constants and the KD8 drag table — reproduced as listed, including "
        "four KD8 table entries the listing never fills in (see section 4b). The KD1 and "
        "KD7 drag tables come from the article's printed tables (p. 68); the listing "
        "does not contain them. The listing is for the Apple II and cannot be run under "
        f"DOSBox; it is executed as text by a small interpreter written for the tests, "
        f"and {len(kd)} of its results are stored. The trajectory itself is integrated "
        "with a modern adaptive method, not with the listing's own stepping scheme "
        "(section 4b).",

        f"Published range tables ({data['range_tables']} shipped; section 4a): US Navy "
        "tables read from page images of BuOrd Ordnance Pamphlets 1188 and 770, tables "
        "from John Campbell's Naval Weapons of World War Two, and tables as the NavWeaps "
        "gun pages print them. No official range table of any other navy was seen. "
        "Docs/range_table_verification.md is the record, table by table.",

        "Firing trials, acceptance specifications and Okun's own printed results (the "
        "files in Docs/test_validation_data/). These do NOT decide whether a port is "
        "right — the original programs do that — and nothing in the software was "
        "adjusted to them. They are what the programs are MEASURED against (section 5 "
        "and Docs/test_validation_data/RESULTS.md).",

        "Literature constants for the cross-check kernels (De Marre, Krupp "
        "All-Purpose, USN Empirical), as given in the project's reference document "
        "(Docs/naval_penetration_data.md, section 1.3), which takes them from Okun's "
        "NavWeaps compilations.",
    ])
    doc.p("Implication: sections 2-3 test that the port equals Okun's program — they do "
          "NOT test that Okun's program equals reality. Section 5 is where the "
          "software meets real firing records, as a measurement and not as a pass mark, "
          "and section 4 is where it meets published range tables.")
    doc.p("Not established by any of this: how the original programs behave on the "
          "hardware of their day (a real 8087 coprocessor) as against the emulator's "
          "arithmetic, and how FACEHD80's lines break on its interactive screen (the "
          "stored screens are its output redirected to a file).")

    # ------------------------------------------------------------------ 2
    doc.h(2, f"2. FACEHARD parity scenarios ({len(fh)} fixtures)")
    doc.p("Each row is one scripted run of Okun's FACEHD80.EXE, stored with everything "
          "the program printed. N1/N4 are the Navy Ballistic Limit with/without "
          "projectile damage; H1/H4 the Holing Ballistic Limit with/without damage "
          "(ft/s). PENTYP is the program's penetration type: 0-1 plate not holed, 2-3 "
          "plate holed but projectile rejected, 4-5 partial penetration, 6 complete "
          "penetration. The suite requires the Python port to reproduce, with no "
          "tolerance, every number the program printed for the scenario — all eight "
          "limit rows (N1-N4, H1-H4) and the markers beside them, the 'Effective' "
          "Ballistic Limit line and its notes, effective plate thickness, weight at "
          "impact, exit angle, plug weights and velocities — and both of the program's "
          "screens character for character.")
    doc.p("How to read the columns. 'Projectile' gives the class of Okun's projectile "
          "menu that was selected (nation and number) and a short description of what "
          "his menu says that class is; several scenarios run a class with the "
          "dimensions of a different shell, and say so. 'Armor' is the number of the "
          "entry in his armor menu with the port's short name for it. T is the plate "
          "thickness, D the projectile diameter, WT the total weight as fired, WB the "
          "body weight without cap, hood or windscreen, VS the striking velocity, OB "
          "the obliquity in degrees from the plate NORMAL (0° = square-on impact). "
          "'Special' marks the three kinds of scenario that answer one of the program's "
          "other questions: 'curved plate' (its question whether the plate is strongly "
          "curved, answered yes), 'windscreen and cap head removed' (asked of the "
          "Japanese Type 88 and Type 91 shells) and 'no nose coverings (WB = WT)' — a "
          "body weight typed equal to the total weight, which is the program's own way "
          "of saying the shell carries no cap, hood or windscreen.")
    doc.p("What a row does NOT claim. The body weights (WB) are the figures typed "
          f"when each scenario was captured: round numbers, in {wb_estimated} of the "
          f"{wb_total} scenarios between 73 and 76 per cent of the total weight. They "
          "should be read as estimates. Where a documented body weight has since been "
          "found it differs: these scenarios type 2,000 lb for the 16-inch AP Mk 8, for "
          "which NPG Report 3-47 gives 2,355.6 lb. A parity scenario tests that port and "
          "program agree for the numbers typed, whatever they are, so this does not "
          "weaken the test; it does mean the limits and remaining velocities in these "
          "rows should not be quoted as results for the named ships. (For a shell with "
          "a hard cap, or with none, the ballistic limits do not depend on the body "
          "weight so long as it is below the total weight; the remaining velocity and "
          "plug figures do.)")
    doc.p(f"Beyond these {len(fh)} scenarios, {_count(bulk['total'])} further runs of "
          "FACEHD80.EXE are stored and compared in the same way: every armor of the menu "
          "against every projectile class, round-number shots of the kind a historian "
          "types, the angles at which the program changes branch, striking velocities "
          "exactly on a limit, wood, cement and metal backing, curved plate, the "
          "nose-covering questions, changed armor parameters, the 15-20° soft-cap "
          "question, obliquities of 70-80°, and answers the program rejects. They were "
          "generated to exercise the program, not chosen as history, and are not listed.")
    doc.p("Historian question per row: is this projectile-vs-plate pairing, weight "
          "split (WT total / WB body), striking velocity, and obliquity a sensible "
          "scenario to hold the port to?")
    doc.table(
        ["Fixture", "Projectile (Okun's class)", "Armor (FH80)", "T in", "D in", "WT lb",
         "WB lb", "VS fps", "OB°", "Special", "NBL N1/N4", "HBL H1/H4", "PENTYP"],
        fh,
    )

    # ------------------------------------------------------------------ 3
    doc.h(2, f"3. M79APCLC parity scenarios ({len(m79) + len(lprnt)} fixtures)")
    doc.p("Same idea for homogeneous armor: scripted runs of Okun's M79apclc.exe and of "
          "M79lprnt.exe, its companion that prints a table of limits. QA is the plate "
          "quality factor (the program's standard plate, US Navy Class B or STS of "
          "115,000 psi tensile strength, is 1.00); PE the percent elongation (25 for "
          "that plate). There is no tolerance: every number the program printed for the "
          "run must be reproduced — ballistic limit, nose-first limit, energy "
          "densities, ratios, exit angle, deflection, remaining velocity — and where "
          "the program asked again for an answer, the port must refuse the same answer.")
    doc.p("What the program is for, in its own words: \"PROJECTILES LIKE WWII U.S. ARMY "
          "3-INCH M79 AP SHOT\", and \"This program assumes no projectile damage ever "
          "occurs. The projectile has no AP cap, hood, or windscreen, and no explosive "
          "filler cavity, only a tracer.\" (M79apclc.bas, lines 3-4 and 13-14). Of the "
          "projectile it asks only a diameter and a total weight. Several scenarios "
          "below are named after capped naval shells and give the program their "
          "diameter and weight; they test that the port equals the program for those "
          "numbers, not that the program applies to those shells (see section 5c).")
    doc.p("'Nose-first NBL' has a figure only where, above 45° obliquity, the program "
          "finds a limit for nose-first penetration higher than the ballistic limit "
          "itself (between the two the shot can pass base first); otherwise the "
          "program prints \"NAVY B.L. (Always Nose-First)\" and the cell is empty. "
          "'What the program printed' is its own sentence for the striking velocity "
          "given; EX is the exit angle and VR the remaining velocity it prints with a "
          "penetration.")
    doc.table(
        ["Fixture", "D in", "WT lb", "T in", "QA", "PE %", "OB°", "VS fps",
         "NBL fps", "Nose-first NBL", "What the program printed", "EX°", "VR fps"],
        m79,
    )
    doc.p("M79lprnt.exe is given no striking velocity; each scenario is one row of its "
          "table (one plate thickness).")
    doc.table(
        ["Fixture", "D in", "WT lb", "T in", "QA", "PE %", "OB°", "NBL fps",
         "Nose-first NBL", "Note"],
        lprnt,
    )
    doc.p(f"Beyond the named scenarios, {_count(m79_runs)} generated runs of M79apclc.exe "
          f"and {_count(lprnt_runs)} of M79lprnt.exe are stored and compared in the same "
          "way. They include inputs placed a hair either side of the points where the "
          "program rounds a printed number, which is how its single-precision "
          "arithmetic was settled.")

    # ------------------------------------------------------------------ 4
    doc.h(2, "4. Exterior ballistics: range tables and KD-table anchors")
    doc.h(3, f"4a. Published range tables ({data['range_tables']} shipped)")
    doc.bullets([
        "Use. Where a range table exists for the gun, the shell and the muzzle velocity "
        "selected, the application takes striking velocity and angle of fall from it "
        "and interpolates in a straight line between printed rows. A table belongs to "
        "one muzzle velocity and is never used for another. Only where there is no "
        "table, and only if the user asks for it, does the KD-table solver of section "
        "4b supply an estimate.",

        f"Sources. {data['guns_with_table']} of the {data['guns']} shipped guns have at "
        "least one table. Seventeen are US Navy tables read from page images of BuOrd "
        "Ordnance Pamphlet 1188, Abridged Range Tables for U.S. Naval Guns (1944), the "
        "16-inch/50 table also from OP 770 itself. Six are from page images of John "
        "Campbell's Naval Weapons of World War Two (1985). Fourteen are as the NavWeaps "
        "gun pages print them: for nine of these Campbell prints the same rows and was "
        "compared from page images (two differences were found and are recorded), the "
        "two German tables were compared with the text of a scan only, and three "
        "(British 14-inch, British 15-inch 4crh at 2,450 ft/s, Russian 12-inch) have no "
        "second source. No official range table of a navy other than the US Navy was "
        "seen.",

        "What a cell is. Every cell is a figure printed in the source named for the "
        "table; nothing is interpolated, smoothed or estimated, and the only arithmetic "
        f"is degrees and minutes to decimal degrees. {rt_built} of the tables are "
        "rebuilt from as-printed transcriptions kept in "
        "Docs/reference_range_tables/transcriptions/"
        + (f"; the other {len(rt_not_built)}, carried over from earlier versions "
           f"({', '.join(rt_not_built)}), have no transcription file and are guarded "
           "by a checksum of their cells only."
           if rt_not_built else "."),

        "What the tests require of every table: it names a gun and a shell that exist "
        "and cites its source; its muzzle velocity is one the shell record lists, or "
        "the table's own notes explain it; ranges increase; the angle of fall is never "
        "below the elevation of the same row; time of flight increases; and no cell can "
        "change without a test failing (row count and a checksum of all cells, and for "
        "the tables read from a pamphlet or from Campbell some named cells with their "
        "page).",

        "Corrections made in December 2026. The 16-inch/50 table had three angles of "
        "fall copied from NavWeaps that the pamphlet does not print: 5.01° at 10,000 yd "
        "(OP 770 p.14: 5° 42'), 47.73° at 40,000 yd (p.44: 45° 28') and 51.23° at "
        "42,345 yd (p.46: 53° 14'). Two former 'range tables' — British 15-inch at "
        "2,458 ft/s and Japanese 41 cm at 2,645 ft/s — were columns of computed "
        "penetration tables, for muzzle velocities no published range table uses, and "
        "were withdrawn in favour of the published tables. The record lists every "
        "difference found between NavWeaps and the documents it cites.",

        f"Open points. {data['tables_other_mv']} tables are for the average-gun or "
        "super-charge velocity of their shell, not the new-gun velocity the application "
        "selects first, so the user must select that velocity to use them (the "
        "application says which). One table (British 15-inch 4crh at 2,400 ft/s) is "
        "for a velocity its shell record does not list and is reached only by typing "
        "that velocity. Two US HC tables were transcribed but "
        "are not shipped, because the pamphlet prints an elevation greater than the "
        "angle of fall in their first rows.",
    ])
    doc.h(3, "4b. The KD-table trajectory solver")
    doc.p("The trajectory solver is validated five ways:")
    doc.bullets([
        "Physics floor: near-vacuum runs must match the Galilean parabola "
        "(range, max ordinate, angle of fall = quadrant elevation, impact velocity "
        "= muzzle velocity).",
        "Is the reference really Jurens's program? The 1984 listing is executed as "
        "text by a small Applesoft interpreter, and a Python transcription of the "
        "listing must give the same results to 12 significant digits on every "
        "scenario below. Both take the KD8 table from the listing itself, and KD1 and "
        "KD7 from a second, separate typing of the article's columns — never from our "
        "data files.",
        "Fixed-interval parity: on the scenarios below marked 'fixed 0.05 s', our "
        "solver must agree with the listing within ±0.1% range/velocity/"
        "time-of-flight and ±0.05° angle of fall (observed: at most 0.041% in range, "
        "0.008% in velocity, 0.005° and 0.025% in time). With the listing's step error "
        "extrapolated away the two agree to 1 part in a million when our solver is run "
        "at a tightened tolerance, and to 2 parts in 100,000 at its normal one; for "
        "KD8 shots that start above Mach 2.5, where the listing's drag curve has a "
        "step, the extrapolation itself is good only to 2 parts in 10,000. This is the "
        "test that we integrate the same equations.",
        "Published runs of the original program (the scenarios marked 'auto-set'): "
        "(a) forum run, 16\"/45 Mk 5, 2,240 lb, 768 m/s, FF 0.925, KD8, 30° QE → "
        "32,857 m, 450.0 m/s, 40.79°, 68.46 s; (b) forum run, 7.5 cm KwK 40, 790 m/s, "
        "0.5° → 1032 m, 701.8 m/s, 1.39 s; (c) the article's own example (pp. 61-62), "
        "16\"/45 at 46.4166°, FF .9868 → 37,116 m, 481.4 m/s, 56.391°, 97.27 s. The "
        "listing reproduces (a) and (b) digit for digit — with a 0.01 s starting "
        "interval, auto-set on and a 0.005 m/s tolerance; those settings are inferred, "
        "the forum quote does not record them — and (c) within 0.02% (the article "
        "says it used an earlier program version). OUR SOLVER DOES NOT reproduce "
        "these figures: it is 0.40%, 0.49% and 0.97% shorter in range. The original "
        "program's 'auto-set intervals' mode, which all three runs used, lets its "
        "step grow to seconds and overshoots by that much; our solver is the "
        "small-step limit of the same equations. The tests assert the gap; they do "
        "not hide it in a tolerance. One consequence: a form factor fitted with the "
        "original program is 1-2% higher than the one our solver needs (.9868 "
        "against .9650 for example (c)).",
        "Iowa OP 770 cross-check: with the form factor fitted to the 30,000 yd row, "
        "the solver must reproduce these published rows within ±0.3% range / ±0.45° "
        "AoF / ±2% V_strike: 10,000 yd (QE 5.05°, AoF 5.70°, 2074 ft/s); 20,000 yd "
        "(11.77°, 14.92°, 1740); 30,000 yd (21.11°, 28.25°, 1567); 35,000 yd (27.37°, "
        "36.27°, 1556). AP Mk 8, 2,700 lb, MV 2,500 ft/s, US pre-1945 atmosphere. "
        "Our striking velocity is systematically 0.2-1.6% below the table's. "
        "The 10,000 yd angle of fall is OP 770's 5° 42' (p.14); until 2026-12-17 the "
        "shipped table carried 5.01° there, a figure copied from NavWeaps that is "
        "smaller than the row's own elevation - which no trajectory with air "
        "resistance can do (the solver and Jurens's listing both give 5.73°). The "
        "40,000 and 42,345 yd angles of fall were corrected at the same time, to "
        "45.47° and 53.23°.",
    ])
    if kd:
        doc.p("Exterior-ballistics scenarios. Expected values come from running "
              "Jurens's 1984 listing itself (transcribed; checked against the listing "
              "executed as text). 'fixed 0.05 s' rows are compared with our solver at "
              "±0.1%; 'auto-set' rows are the published runs described above:")
        doc.table(
            ["Scenario", "Drag", "Atmos", "Cal mm", "Mass kg", "MV m/s", "QE°",
             "FF", "Interval", "Range m", "V_strike m/s", "AoF°", "ToF s"],
            kd,
        )
    doc.p("Drag-table provenance. kd8.csv holds the 1984 listing's own table, entry "
          "for entry; a test reads the listing and compares every slot of its arrays. "
          "The listing leaves four entries blank (between Mach 2.5 and 2.75; the "
          "article's printed table has values there, .109/.108/.106/.105, but the "
          "program never loads them). The blanks make the program use a drag "
          "coefficient of 0.104 × Mach / 2.75 in that band — 0.095 to 0.104, up to "  # noqa: RUF001
          "15% lower than the printed table. We reproduce the program, so guns with "
          f"muzzle velocities above 2,821 ft/s ({data['guns_above_kd8_gap']} of the "
          "shipped guns) get striking velocities up to 22 ft/s higher, and angles of "
          "fall up to 1.3° flatter, than the printed table would give (measured over "
          "1,000 to 45,000 yd; Docs/exterior_ballistics_provenance.md, section 4.1); "
          "every slower gun is unaffected. kd1.csv "
          "(48 anchors) and kd7.csv (24 anchors) are the article's printed tables "
          "(p. 68), which the listing does not contain; each was typed twice from the "
          "scan and the two typings are compared by a test.")
    if kdv is not None:
        doc.p("How good the estimate is. With no table to fit to, the estimator uses the "
              "KD8 table at a form factor of 1.0 — no adjustment to the shell at all — "
              "and a density law chosen by the gun's nation. Set against the "
              f"{kdv['tables']} shipped range tables, row by row, its median error per "
              f"table has a median of {kdv['raw_v']:.1f}% in striking velocity and "
              f"{kdv['raw_a']:.2f}° in angle of fall (per table from "
              f"{kdv['raw_v_min']:.1f}% to {kdv['raw_v_max']:.1f}%, and from "
              f"{kdv['raw_a_min']:.2f}° to {kdv['raw_a_max']:.2f}°). With a form factor "
              f"fitted to each table the medians are {kdv['fit_v']:.1f}% and "
              f"{kdv['fit_a']:.2f}°. This is a measurement "
              "(Docs/v1.7-kd-validation-report.txt), not a test; the application marks "
              "every such value as an estimate.")

    # ------------------------------------------------------------------ 5
    doc.h(2, "5. Real-world proving-ground validations")
    doc.p("These are the tests where the kernels meet actual firing records — the most "
          "important section for historical review. Source CSVs live in "
          "Docs/test_validation_data/, each with a note on where it came from. None of "
          "this is an acceptance test and nothing in the software was tuned to it: the "
          "ports are copies of Okun's programs, so where a figure below is off it is "
          "the program's model that is off for that plate. The tests fix the port's "
          "output for every row, so that a change to the port shows up against a real "
          "trial; they set no accuracy to be met, except where a criterion is stated "
          "below. The figures quoted are those of version 2.1.")
    doc.p("Not independent evidence: Okun set FACEHARD's constants from Naval Proving "
          "Ground data that include several of the reports used here, and M79APCLC is "
          "built on the Proving Ground's analysis of the 3-inch M79 shot. Agreement on "
          "those rows shows that the port returns what the model was fitted to. The "
          "rows that can test the model are the ones it was not fitted to: one-off "
          "plates, pre-1920 plates, British trials.")

    doc.h(3, "5a. 14\"/50 AP Mk 16 Mod 4 vs US Class A (87 shots)")
    doc.bullets([
        "Sources: 14inMk16Mod4_vs_ClassA_acceptance.csv (57 shots) + "
        "…_experimental.csv (30 shots) — single-shot proof tests with CP / IP / PP / "
        "SIP outcomes at known striking velocities.",
        "Assumption: IP/PP/SIP outcomes sit BELOW the true NBL; CP outcomes sit ABOVE "
        "it. Per plate, the highest incomplete-penetration velocity and lowest "
        "complete-penetration velocity bracket the NBL.",
        "Fixture alignment: FH80 nation 1 / projectile 19 - the menu entry that names "
        "\"14-in Mk 16-1-6 (to 1943)\" (FH80SBM2.BAS:1356-1357; Mods 7-11 are entry "
        "20) - armor 20 (WWII Class A), WT 1,500 lb, WB 1,312.5 lb, D 14.0 in. The "
        "quantity compared is the dispatched Navy limit (on this corpus the N1 row), "
        "computed at each shot's recorded striking velocity.",
        "Shot by shot — each shot at its own thickness and obliquity, as listed in "
        "facehard_mk16mod4_predictions_vs_observed.csv: 37 of the 87 shots fall on "
        "the side of the port's Navy limit that their outcome requires. 35 shots that "
        "did NOT penetrate were fired at or above the predicted limit (the limit lower "
        "than the striking velocity by up to 7.9% of it, median 0.8%), and 15 that DID "
        "penetrate were fired below it (the limit higher by up to 10.0%, median 1.3%). "
        "Most of these 50 are close: on 38 of them the striking velocity is within 2% "
        "of the predicted limit. No test asserts these figures; they are those of "
        "version 2.1.",
        "How the test pools the shots. It groups them by plate number, runs the port "
        "at the MEDIAN thickness and obliquity of a number's shots, and takes the "
        "highest non-penetrating and the lowest penetrating velocity under that "
        "number as a bracket. 37 of the 57 numbers have a single shot. Of the 20 with "
        "more, 16 have shots that differ in thickness or obliquity: number 5A306A1 was "
        "fired at 20°, 30° and 35°, and the number 8915 stands in the file under two "
        "makers — a Midvale plate of 11 in and a Bethlehem plate of 17 in — which the "
        "test, grouping by number alone, treats as one plate. So the brackets mix "
        "conditions, and on 9 of the 17 numbers with shots on both sides a shot that "
        "failed is faster than one that penetrated.",
        "Pooled result: against the midpoint of the bracket (17 numbers) or the single "
        "bound (40) the median difference is 1.02% in size and -0.47% with sign. The "
        "predicted limit is consistent with every shot on 21 numbers, lies BELOW a "
        "velocity that failed to penetrate on 29 and ABOVE a velocity that did "
        "penetrate on 14; seven numbers are in both counts.",
        "What the test asserts: median |residual| of predicted NBL vs bracket midpoint "
        "< 1.5% and median signed residual within ±1.0% over all 57 plate numbers. "
        "These bounds are set just outside what the port achieves, so that a wrong "
        "projectile class fails them: class 17 gives 2.28% / -2.17%, class 20 gives "
        "5.21% / -5.02%. The counts above (14 numbers on which the limit is above a "
        "penetrating velocity — the direction in which a historian would over-rate "
        "armor — and 29 on which it is below a failing one) are asserted as measured, "
        "not as a pass mark; so are the shot-by-shot figures. Until December 2026 the "
        "test counted a number as over-predicted only when the limit was not also "
        "below a failing velocity (7 of 57) and required that to stay under 15%, "
        "which the plain count, 14 of 57, does not meet.",
    ])

    doc.h(3, "5b. USN 1946-47 tests of captured German armor (30 rows)")
    doc.bullets([
        "Source: brit_US_German_armor_tests.csv — NPG firings of captured Krupp "
        "KC n/A (face-hardened) and Wotan Hart (homogeneous) plates vs US reference "
        "plates; the published NBL column derives from the Thompson F-formula, the "
        "Impact Velocity column is the limit velocity found for the plate.",
        "Dispatch assumption: 'Class A'/'KC n/A' plates → FACEHARD kernel (19 rows); "
        "'Class B'/'Wh' plates → M79APCLC kernel (11 rows). Armor entries assumed for "
        "FACEHARD: US Class A 'average plate' = armor 20, 'best plate' = armor 21, "
        "KC n/A = armor 10.",
        "Projectile fixtures - the US menu entries that name each shell and Mod "
        "(FH80SBM2.BAS:1337-1359): 8\" Mk 21 Mod 5 = proj 20 (335 lb / 272.6 lb body); "
        "12\" Mk 18 Mod 1 = proj 20 (1,140 lb / 1,002.3 lb); 14\" Mk 16 Mod 8 = proj 20 "
        "(1,500 lb / 1,312.5 lb). Body weights from NPG Report 3-47 Table I. The 8\" "
        "Mk 21 Mod 3, which the menu puts under proj 19, appears only on two "
        "homogeneous-plate rows; those are run with M79APCLC, which takes the total "
        "weight (335 lb) and no class. All 30 rows are evaluated.",
        "FACEHARD rows, pass criteria: per projectile, the rows stay within 0.5 "
        "percentage points of what the port achieves - vs the F-formula NBL: 12\" Mk 18 "
        "median |delta| 1.54% (max 2.05%), 14\" Mk 16 Mod 8 7.00% (max 11.89%, all "
        "below the formula), 8\" Mk 21 Mod 5 +5.69% and +10.61%; vs the measured limit "
        "velocity: 1.97% (max 5.04%), 0.83% (max 4.20%), 1.26% and 6.47%. One plate "
        "is a known miss: the 10-inch KC n/A plate with a limit 'Under 1241' ft/s for "
        "the 14\" Mk 16 Mod 8, for which the port gives 1408, 13.5% above the bound.",
        "M79APCLC rows: these are OUTSIDE the program (capped Navy shells; see 5c) and "
        "are kept as a record of what the application gives when it is used that way. "
        "Each is run as the application runs it, with the shipped armor record: US STS / "
        "Class B (quality 1.00, 25% elongation) for every Class B plate, 'best' and "
        "'average' alike, and Wotan Hart (0.96, 18%) for Wh. The program's limit is "
        "below the plate's limit velocity on all eleven rows: on the nine with a "
        "measured limit by a median 10.27% (3.24% to 17.93%), and below both "
        "'Under' bounds. These figures are fixed in the test as achieved; they are "
        "not a criterion.",
    ])

    doc.h(3, "5c. M79APCLC vs US Navy Class B / STS firings (an out-of-scope use)")
    doc.bullets([
        "What this is. M79APCLC models an uncapped solid shot (section 3). The limits "
        "compared here are capped US Navy AP shells of 12 to 18 inches, so this is NOT "
        "a check of the port (that is the comparison with M79apclc.exe) and NOT a "
        "check of the program on its own ground (that is the 3-inch M79 data in 5d). "
        "It measures what a user of the application gets when the program is run for a "
        "capped naval shell on homogeneous plate — which is how the application uses "
        "it most often: decks, turret roofs, Class B belts.",
        "Source: bhnFormulaVsNBLResults.csv — Okun's collation of Dr. A. V. Hershey's "
        "Naval Proving Ground index cards. 86 rows; the 40 whose limit is a one-sided "
        "bound from a single shot are not used, leaving 46 measured limits (14\" Mk 16 "
        "family 40, 16\" Mk 8 family 3, 12\" Mk 18 2, 18\" Type B 1).",
        "How each row is run: as the application runs a US Class B / STS plate — total "
        "projectile weight, plate quality 1.00, 25% elongation. The row's Brinell "
        "hardness is NOT used; Okun's hardness correction belongs to another of his "
        "programs, HCWCALC, whose own prediction the CSV prints beside each row.",
        "Weight assumptions: Mk 16 = 1,500 lb; Mk 8 = 2,700 lb; Mk 18 = 1,140 lb; "
        "Type B 18\" = 3,850 lb.",
        "What the program gives. " + CAPPED_NAVY_AP_COMPARISON + " Over all 46 the "
        "median difference is 6.72% in size, the largest 20.69%. Against HCWCALC's "
        "printed figures the program is a median 11.88% lower.",
        "No pass criterion. The figures above are fixed in the test as achieved, and "
        "the sentence beginning 'On 46 measured limits' is the caution the application "
        "shows with every M79APCLC result for a shell whose record has a cap, a "
        "windscreen or a filler; the test rebuilds it from the data.",
    ])

    doc.h(3, "5d. The trials bundle: proving-ground reports, specifications, and "
             "Okun's printed results")
    doc.bullets([
        "Sources (each with a provenance note beside it). Read directly from the "
        "reports: NPG Report 5-47 (Japanese heavy armor at Dahlgren: experimental and "
        "production VH plates, German KC n/A and US Class A comparison plates), Table "
        "I of NPG Report 2-46 (the 3-inch M79 shot on homogeneous plate; all eight "
        "pages, keyed twice independently from a poor scan and compared cell by "
        "cell), NPG Report "
        "3-47 (projectile weights), and USNTMJ reports O-16 and O-19 (Japanese "
        "specifications and proof conditions). From page images reproduced in Okun's "
        "paper: the 1919 HOOD trials. As transcribed by Okun on NavWeaps, the "
        "originals not seen: NPG Memorandum 1183-45 (plates from ex-OKLAHOMA), ADM "
        "186/169 Appendix F (the Vickers 12-inch Mk VIIA trial on KC plates at 20°), "
        "three 1942 shots on MONTANA 20.6-inch Class A barbette plates, a 1947 British "
        "test of Japanese VH plate 3109, BuOrd O.S. 751 Rev K (armor acceptance) and "
        "O.S. 696 Rev J (projectile acceptance). And the FACEHARD 8.0 figures Okun "
        "himself printed in his articles.",
        "What was run: 367 FACEHARD cases (37 against measured limits, 246 against "
        "one-sided bounds, 84 single shots) and 169 M79APCLC rows (152 of NPG Report "
        "2-46, 17 of NPG Report 12-44); the port refused "
        "none. Armor and projectile classes are entries of Okun's menus chosen from "
        "what the source says; where the source does not settle the class, every "
        "candidate is run and shown, and none is preferred because it fits better.",
        "What the tests assert: that the data files are as transcribed (row counts, "
        "and the arithmetic that ties their columns together, such as the Proving "
        "Ground's printed percentages of its standard limit velocity, which are "
        "recomputed from the other columns); that the port's output for every case "
        "equals the stored value; and one loose sanity window whose only purpose is to "
        "catch a slip of units or convention in setting up a row — a predicted limit "
        "must lie within a factor 0.70 to 1.43 of the measured limit or bound (0.5 to "
        "2 for a single shot). The window is not an accuracy requirement.",
        "Okun's own printed FACEHARD 8.0 numbers are the one place in this bundle "
        "where the port is required to reproduce a figure. His 22 cases were run "
        "through FACEHD80.EXE; "
        "the port agrees with the program on every printed quantity. Of the 19 numbers "
        "he printed, the program reproduces 15 exactly and 2 within 1 ft/s. Two it "
        "does not reproduce, and so neither does the port: a holing limit printed as "
        "1424 ft/s (the program gives 1585) and a deflection printed as 9.22° (the "
        "program gives 9.12°).",
        "What the measurement shows, in outline (the full tables are in RESULTS.md): "
        "standard production plate entered under the right class is within about 2% "
        "(rows the model was fitted to; one of three production VH plates is +5.7%). "
        "The two US Class A entries, 1935-43 and 1944-50, differ by 2 to 7% on the "
        "same row, and the reports do not date their plates. One-off plates are "
        "stronger than the port predicts on all 20 comparisons. For the capped British "
        "12-inch Mk VIIA on 8-inch KC plate the port's Navy limit is at least 11% "
        "(Brown plate) and 19% (Vickers plate) too low with armor entry 12. O.S. 751: "
        "100 of 104 lower bounds hold. O.S. 696: 112 of 122 upper bounds hold; the ten "
        "that do not are all the 8-inch Mk 21.",
        "M79APCLC on its own ground — the 3-inch M79 shot, all 152 rows of Table I of "
        "NPG Report 2-46: on the 106 rows whose coefficient the report corrects to the "
        "program's standard plate (plates the table does not mark as brittle or "
        "laminated), the port is a median +0.18% from the measured limit, half of the "
        "rows within 1.2%, at worst -5.8% and +12.8%. It is level up to 35° and runs "
        "high above that (median +2.65% on the 14 rows from 35° to 49°). Against the "
        "plates as actually tested (tensile strength 85,000 to 135,000 psi, 144 rows) "
        "the spread is -6.6% to +17.5%, following tensile strength, for which the "
        "program has no input. The program was built on this data, so this is how well "
        "it fits, not a prediction borne out. Some digits of the scan cannot be read "
        "with certainty; the table's own arithmetic pins the coefficients used here, "
        "and the cells it does not reach are listed in the dataset's note.",
        "The same shot in NPG Report 12-44 (1944), which prints the limit velocity "
        "itself and the shot's weight, 15.0 lb: on the 10 rows up to 30° where the "
        "limit is measured and the shot undeformed, the port is within 4.0%. At 45° "
        "and 60° there are three such rows, all on thin plate: +0.5%, -12.7% and "
        "-16.6%. For the last (0.6-inch plate at 45°) this report and NPG Report 2-46 "
        "print different limits for the same plate, and the port agrees with the later "
        "one to 1%. Rows where the shot was deformed or shattered, or where only a "
        "lower bound is printed, are run and listed but not summarised.",
        "Transcribed in the same way but not run, with the reason given in RESULTS.md "
        "section 8: the flat-nosed rows of NPG Report 12-44; NPG Report 6-44 (the Army "
        "3-inch M61 against eight 3-inch Class A plates); the first spread of Cleland "
        "Davis's 1897 table of impacts on Harvey plates; and two tables of projectile "
        "weights that are inputs, not firings - NPG Report 4-46 Table I (mass, cap and "
        "windshield of US projectiles by Mark and Mod) and Okun's table of British "
        "1914-18 cap and windscreen weights by maker.",
        "Rows of the bundle that were not run, and why (Class B plate struck by capped "
        "shells, flat-nosed shot, tables that do not define their velocity, and "
        "others), are listed in RESULTS.md section 8.",
    ])

    # ------------------------------------------------------------------ 6
    doc.h(2, "6. Compound-angle geometry anchors")
    doc.p("What the kernels receive is the angle between the shell's line of flight "
          "and the plate's outward normal (0° = square-on, 90° = grazing), worked out "
          "exactly from the plate's orientation in space: the plate is set up from its "
          "inclination and the hull's flare (or the deck's slope), the ship's heel and "
          "pitch are applied to it, the ship is turned to the stated target angle, and "
          "the angle to the incoming shell is taken. Okun's posted short form, "
          "cos θ = cos θv · cos θh, is worked out as well and shown beside it in every "
          "audit trail. The two agree for a vertical plate and for a hit from the beam. "
          "For an inclined belt struck off the beam the short form gives a SMALLER "
          "obliquity. Versions before 2.1 gave the kernels the short-form value; the "
          "change is one of the decisions awaiting the project owner's confirmation.")
    doc.p("Sign conventions: angle of fall is measured from the horizontal; target "
          "angle is the US Navy's (0° = target bow-on to the firer, 90° = broadside, "
          "180° = stern-on); positive belt inclination means the plate's top edge leans "
          "OUTBOARD, toward the firer (the Iowa and Yamato arrangement), and ADDS to the "
          "angle of fall at broadside; positive hull flare means the plate faces partly "
          "toward the BOW; positive heel is toward the firer; positive pitch is bow up; "
          "yaw shifts the shell's direction of approach by half its amount (Okun's "
          "rule, stated for yaw up to 10°), positive toward the target's bow.")
    doc.bullets([
        "Iowa reference case: angle of fall 28.25° (16\"/50 at 30,000 yd, OP 770) + "
        "belt inclination +19° at perfect broadside → net obliquity 47.25°, by either "
        "method.",
        "The same belt off the beam: at a target angle of 60° the exact obliquity is "
        "55.44° where the short form gives 53.99°; at 45° it is 64.22° against 61.32°. "
        "For the 16-inch AP Mk 8 on 12.1 in of US Class A (armor entry 20) at the "
        "30,000-yd striking velocity, 1,567 ft/s, that last pair is a FACEHARD Navy "
        "limit of 3,683 ft/s against 3,020. Other fixed cases: 74.79° at a 30° target "
        "angle; a Yamato-style belt (20°) with a 40° angle of fall at 45° target "
        "angle, 73.19°.",
        "A level deck's obliquity does not depend on bearing: 30° fall → 60° deck "
        "obliquity whether bow-on or broadside. A sloped, heeled or pitched deck does "
        "depend on it: with a 20° angle of fall (70° on a level deck), a deck sloped "
        "or heeled 10° toward a firer on the beam is struck at 60°, while the same "
        "slope does next to nothing for a firer dead ahead (70.3°); 10° of bow-up "
        "pitch gives 80° to a firer ahead and 60° to one astern.",
        "Heel toward the firer acts on a side plate exactly as belt inclination does. "
        "Pitch has no effect on a vertical belt. On an inclined belt it has next to "
        "none at broadside (5° of pitch moves a 30° obliquity by 0.03°; this case is "
        "fixed by a test) but a real one off the beam: for the Iowa case above at a "
        "60° target angle, 5° of bow-up pitch turns 55.44° into 54.53°, and 5° of "
        "bow-down pitch into 56.27°. Off the beam, pitch is checked against the "
        "separately written model below, not against a figure worked by hand.",
        "Hull flare: a plate facing 10° toward the bow is struck at 20° of horizontal "
        "obliquity by a firer 30° forward of the beam and at 40° by one 30° abaft it.",
        "Yaw: +10° of yaw shifts the approach 5° toward the bow (target angle 60° → "
        "35° of horizontal obliquity), for belt, turret face and barbette alike.",
        "Faces that cannot be struck: a belt seen from dead ahead is at 90° and is "
        "reported as not strikable, not given a number; an outward-leaning belt seen "
        "from ahead is beyond 90°. A transverse bulkhead (a plate across the ship) is "
        "the reverse of a belt: square-on from ahead, edge-on from the beam.",
        "A full-circle sweep is one ship in one attitude seen from every bearing: the "
        "ship's heel and the shell's yaw change sign on the port side, everything "
        "else is mirrored, and nothing is mirrored fore and aft.",
        "How the geometry itself is checked: against closed forms worked by hand for "
        "single effects, against a separately written rigid-body model on 300 random "
        "cases (belt, deck and turret face, with inclination, flare, heel, pitch and "
        "yaw together; agreement within a hundred-millionth of a degree), and, for "
        "the sweep, against a second separately written model of one ship walked "
        "round by the firer (all seven plate classes; agreement within a millionth "
        "of a degree).",
    ])

    # ------------------------------------------------------------------ 7
    doc.h(2, "7. Cross-check kernel literature anchors")
    doc.p("These three are formulas from the literature, not ports of a program. Each "
          "gives ONE limit velocity; none has a holing limit, and the application "
          "reports none for them (earlier versions showed 0.92 × the Navy limit, a "  # noqa: RUF001
          "ratio with no source).")
    doc.bullets([
        "De Marre Nickel-Steel: T/D = 0.00005021·D^0.07144·[(W/D³)(V/C)²cos³Ob]^0.71429. "
        "C = 1.21 is used for homogeneous plate (the reference gives 1.20-1.25 for "
        "such steels and says 1.21 reproduces M79APCLC for STS at one caliber: in the "
        "port, 1,570 ft/s against M79APCLC's 1,583 for the 3-inch M79 on 3 in of plate "
        "at normal impact). No C is on record for face-hardened plate, so any plate "
        "that is not homogeneous is REFUSED. (The kernel can be handed a C by a "
        "programmer, and then answers with a warning; the application offers no way "
        "to enter one.) Beyond 30° obliquity the kernel refuses, and charts show a "
        "gap there rather than a value; outside T/D 0.1-0.75 it answers with a "
        "warning. Fixed value: 16-inch 2,700-lb shell against 16 in of STS at normal "
        "impact, 1,325.86 ft/s.",
        "Krupp All-Purpose: T/D = 0.30386·D^0.25·[(W/D³)(V/C)²]^0.625 with the "
        "G.Kdos. 100 C-values as transcribed by Okun (e.g. 38cm L/4.4 vs Wh intact "
        "658 / KC n/A broken 676 / KC n/A intact 685; a single value of 525 for mild "
        "Ste. 42 steel, offered for APC shells only — no Ste. 42 armor record is "
        "shipped). NORMAL IMPACT ONLY: the reference gives the formula \"for "
        "normal obliquity only; obliquity handled by separate tables/curves per "
        "projectile\", those German curves are not in hand, and the kernel refuses "
        "every shot that is not at 0° rather than apply an obliquity law without a "
        "source (earlier versions divided by the cosine of the obliquity). It answers "
        "only for the four German shells and two German armors the C-table names; the "
        "table's two rows for British guns are recorded but not used, because which "
        "British shell they stand for is not stated. Fixed value: 38 cm (1,764 lb) "
        "against 14 in of KC n/A, projectile intact, 1,351.05 ft/s.",
        "USN Empirical (Garzke-Dulin/Priestle): T = s·(W/D²)·V²·cos(Ob) with "
        "s = 5.091×10⁻⁷ — kept only as a fast approximation, never preferred over the "  # noqa: RUF001
        "Okun ports. It refuses face-hardened plate (the reference: \"not a "
        "face-hardened formula\") and attaches a warning to every answer. The "
        "reference gives its validity as \"APC shells, vertical homogeneous Class B "
        "armor, normal/zero range\"; the formula itself has no limit of obliquity and "
        "the kernel enforces none.",
        "A stored full-circle sweep (M79APCLC, 16-inch 2,700-lb shell against 8 in of "
        "STS, angle of fall 14.92°, belt inclined 19°, every 5° of bearing) fixes "
        "the sweep's behaviour: net obliquity to 0.0001° and limit to 0.01 ft/s at "
        "every bearing. The inclined belt is deliberate, so that the stored values "
        "hold the exact geometry of section 6 as well as the kernel. The stored "
        "values were produced by the software itself; they guard against change and "
        "are not independent evidence. A De Marre sweep of the same shell is required "
        "to refuse every bearing beyond its 30° limit.",
    ])

    # ------------------------------------------------------------------ 8
    doc.h(2, "8. Standing epistemic conventions the tests enforce")
    doc.bullets([
        "±2.5% striking velocity and ±2.5° obliquity uncertainty bands on every "
        "result (Okun's own recommendation). The band is the envelope over the eight "
        "combinations around the shot (velocity and obliquity each lower, as entered, "
        "higher). If the kernel cannot answer at one of them — past its obliquity "
        "limit, say — the band is marked incomplete and says where, instead of "
        "quietly shrinking. Where one of them falls in FACEHARD's 15-20° zone, in "
        "which the program asks whether a soft cap or hood works, and the shot as "
        "entered does not, the band covers both answers and says so.",
        "An armor whose plate quality is undocumented gets no single value from any "
        "kernel. It gets bounds from the documented neighbor armors its record names, "
        "each marked as an upper or a lower anchor; one anchor gives a one-sided "
        "bound, not a range. A formula with no plate-quality input cannot bound at "
        "all and says so. One shipped armor record is of this kind (a Russian "
        "homogeneous armor, with US STS as its upper anchor); armors a user adds can "
        "be entered the same way.",
        "Only FACEHARD has a holing limit. M79APCLC computes the Navy limit only, and "
        "the three literature formulas one limit each; no holing figure is invented "
        "for them.",
        "FACEHARD is given what the program asks for and refuses what it would not "
        "take: a striking velocity of 1 to 4,000 ft/s, taken as a whole number as the "
        "program requires (the rounding is reported); obliquity up to 75°, or 80° on "
        "thin plate; a body weight between half the total weight and the total. A "
        "shell with no class in Okun's projectile menu is refused until the user "
        f"chooses one. As shipped, {data['mapped']} of the {data['shells']} shells "
        f"carry a class and {data['with_body_weight']} a documented body weight; "
        f"{data['need_body_weight']} shells whose class has a soft cap or hood have no "
        "body weight on record, and FACEHARD refuses them until one is entered, "
        "because for those classes the limits depend on it.",
        "Where a US shell's Mods fall under two of Okun's classes, the shell's record "
        "carries the class of the LATEST Mods and names the other in its notes: the "
        "16-inch AP Mk 8 is class 20 (Mods 6-8) by default, and class 18 (Mods 1-5, "
        "\"to 1944\" in Okun's menu) has to be chosen by hand for earlier actions.",
        "M79APCLC is given what its program asks for and refuses what it would ask "
        "again: plate thickness outside .001 to 6 calibers, obliquity outside 0-80°, "
        "striking velocity above 3,500 ft/s, elongation below 10%. As in the program, "
        "exactly 6 calibers is taken as 5.99999 and exactly 80° as 79.9999°. Every "
        f"result for a shell whose record shows a cap, a windscreen or a filler — "
        f"{data['outside_m79_scope']} of the {data['shells']} shipped shells — carries "
        "the caution quoted in section 5c.",
        "Whole feet per second are rounded as the programs print them, an exact half "
        "going up, and a shot is said to penetrate when the striking velocity reaches "
        "the limit with both taken to the whole foot per second.",
        "A range table is used only for a shot at the table's own muzzle velocity. "
        "Without one, striking velocity and angle of fall must be entered by hand or, "
        "if the user asks for it, estimated by the KD-table solver at form factor 1.0, "
        "and the result is marked as an estimate (section 4b gives its measured "
        "error).",
        "A FACEHARD limit above 4,000 ft/s is shown as the program prints it, "
        "\">4000 ft/sec\", with no number, and is not drawn on a chart.",
    ])

    # ------------------------------------------------------------------ 9
    doc.h(2, "9. Questions for the historian")
    doc.bullets([
        "Section 2: are any projectile/armor pairings anachronistic or physically "
        "mismatched (e.g. wrong-era plate for the shell)? Several scenarios run a "
        "projectile class with another shell's dimensions (marked in the table), and "
        "the body weights are estimates: should the scenarios be captured again from "
        "the original program with documented weights and the menu's own classes, "
        "where those are known?",
        "Section 2: the two 'no nose coverings' scenarios type WB = WT, the program's "
        "way of describing a shell with nothing on its nose. Is that how you would "
        "enter a shell that lost its cap before impact, or would you answer the "
        "program's 'AP Cap removed?' question instead?",
        "Section 5a: is the CP/IP/PP/SIP → above/below-NBL bracketing assumption "
        "consistent with how NPG recorded these acceptance shots? And is entry 19, "
        "Okun's \"14-in Mk 16-1-6 (to 1943)\", right for every one of these shots, or "
        "were some fired with later Mods?",
        "Section 5a: is a plate number one plate? The number 8915 stands in the file "
        "under Midvale (two shots on 11-inch plate at about 30°) and under Bethlehem "
        "(three shots on 17-inch plate, at 15° and 29.5°): two plates with one number, "
        "or a slip in the table? And should the shots be judged one by one, each at "
        "its own thickness and obliquity, rather than pooled by plate number at a "
        "median thickness and obliquity?",
        "Section 5b: are the projectile identifications (proj index, body weight) "
        "right for 'Mk 21 Mod 3/5', 'Mk 18 Mod 1' and 'Mk 16 Mod 8' as they appear in "
        "the records? Is it right to enter a US 'best plate' as armor 21 (Okun's "
        "1944-50 Class A) and an 'average plate' as armor 20 (1935-43)?",
        "Section 5c: capped shells against homogeneous plate are outside M79APCLC, and "
        "that is the use the application makes of it most often. Is the caution "
        "enough, or should such results be withheld until Okun's own program for the "
        "case, HCWCALC, is ported?",
        "Section 5d: where a report does not date its plates, both of Okun's US Class A "
        "entries are shown. Do you know the dates of the plates behind the Proving "
        "Ground's 'average Class A' figures?",
        "Section 6: do the sign conventions match your reading of the ship plans — "
        "belt inclination (+ = top toward firer, Iowa +19° ADDS to fall angle), hull "
        "flare measured toward the bow, heel and yaw changing sign on the far side in "
        "a sweep? And do you accept the exact plate-normal angle in place of Okun's "
        "short form for inclined belts struck off the beam, where the two differ by "
        "degrees?",
        "Section 4a: several tables are for average-gun velocities, and the British "
        "15-inch 4crh table at 2,400 ft/s matches no velocity on record for its shell. "
        "Which velocity should the application offer first for each gun?",
        "Section 4b: the KD8 drag table follows Jurens's program, including the four "
        "entries it never fills in, rather than the article's printed table. For guns "
        "above 2,821 ft/s the difference is up to 22 ft/s and 1.3°. Is the program or "
        "the printed table the better authority for your purposes?",
        "Section 8: the default class of a US shell is that of its latest Mods. For "
        "the actions you study, would the earlier class be the better default?",
        "Anything in section 8 that should be tightened or is presently too "
        "permissive for publishable work?",
    ])

    # ----------------------------------------------------------- appendix
    doc.h(2, "Appendix: where each assumption lives")
    doc.table(
        ["Document section", "Test / data location"],
        [
            ["1 (stored runs of the original programs)",
             "tests/fixtures/facehard/bulk/ + tests/fixtures/facehard/report_text_extra.jsonl.gz "
             "+ tests/test_facehard_bulk_parity.py + tests/test_facehard_report_text.py; "
             "tests/fixtures/m79apclc/exe_corpus.jsonl.gz + lprnt_exe_corpus.jsonl.gz "
             "+ tests/test_m79_exe_corpus.py; the programs are driven by "
             "tests/dosbox/fh_differential.py and tests/dosbox/m79_differential.py"],
            ["2 (FACEHARD parity)",
             "the .json files in tests/fixtures/facehard/ + tests/test_facehard_parity.py "
             "+ tests/test_facehard_report_text.py; captured by "
             "tests/dosbox/capture_facehard.py"],
            ["3 (M79APCLC parity)",
             "the .json and .txt files in tests/fixtures/m79apclc/ + tests/test_m79apclc.py; "
             "captured by tests/dosbox/capture_m79apclc.py"],
            ["4a (range tables)",
             "data/range_tables/ + Docs/reference_range_tables/ + tools/build_range_tables.py "
             "+ tests/test_range_table_data.py + Docs/range_table_verification.md"],
            ["4b (KD-table solver)",
             "tests/test_kd_bas_verbatim.py + tests/test_kd_jurens_parity.py "
             "+ tests/test_kd_solver.py + tests/test_kd_drag_tables.py "
             "+ tests/test_kd_atmosphere.py + tests/test_kd_estimator.py "
             "+ tests/kd_reference/ + tests/fixtures/kd_solver/ (one file per "
             "scenario, named jurens_3pass_ and the scenario) + data/drag_tables/ "
             "+ Docs/exterior_ballistics_provenance.md + Docs/v1.7-kd-validation-report.txt"],
            ["5a (Mk 16 vs Class A)",
             "Docs/test_validation_data/14inMk16Mod4_vs_ClassA_acceptance.csv and "
             "14inMk16Mod4_vs_ClassA_experimental.csv "
             "+ tests/test_facehard_real_world_validation.py"],
            ["5b (captured German armor)",
             "Docs/test_validation_data/brit_US_German_armor_tests.csv "
             "+ tests/test_brit_us_german_armor_validation.py"],
            ["5c (Class B / STS firings)",
             "Docs/test_validation_data/bhnFormulaVsNBLResults.csv "
             "+ tests/test_m79apclc_real_world_validation.py "
             "+ src/alpheidae/calc/m79apclc.py (the caution shown to the user)"],
            ["5d (trials bundle)",
             "Docs/test_validation_data/ (the CSVs, their provenance notes, README.md and "
             "RESULTS.md) + tests/real_world_trials.py + tests/real_world_trials_pinned.py "
             "+ tests/test_real_world_trials.py "
             "+ tools/export_real_world_trials_validation.py"],
            ["6 (geometry)",
             "src/alpheidae/geometry/compound_angle.py (its opening text states every "
             "convention) + tests/test_compound_angle.py + src/alpheidae/calc/bearing_sweep.py "
             "+ tests/test_bearing_sweep.py"],
            ["7 (cross-check kernels)",
             "src/alpheidae/calc/de_marre.py, krupp_allpurpose.py, usn_empirical.py "
             "+ tests/test_classical_kernels.py + tests/fixtures/bearing_sweep/"],
            ["8 (conventions)",
             "src/alpheidae/calc/uncertainty.py + tests/test_uncertainty.py; "
             "tests/test_facehard_inputs.py; tests/test_fh80_projectile_menu.py "
             "+ tests/test_fh80_projectile_mapping.py (classes); data/guns/ and "
             "data/armors/ (the records)"],
        ],
    )
    return doc


# --------------------------------------------------------------------------
# PDF rendering (PySide6; native Qt platform - see the module docstring)
# --------------------------------------------------------------------------


def write_pdf(html_text: str, path: Path) -> None:
    from PySide6.QtCore import QMarginsF, QSizeF
    from PySide6.QtGui import (
        QFont,
        QGuiApplication,
        QPageLayout,
        QPageSize,
        QPdfWriter,
        QTextDocument,
    )

    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageOrientation(QPageLayout.Orientation.Landscape)
    writer.setPageMargins(QMarginsF(10, 10, 10, 10))
    writer.setResolution(150)
    writer.setTitle("Alpheidae Test Corpus — Naval-Side Assumptions")

    doc = QTextDocument()
    doc.setDefaultFont(QFont("Segoe UI", 7))
    doc.setHtml(html_text)
    doc.setPageSize(QSizeF(writer.width(), writer.height()))
    doc.print_(writer)
    _ = app  # keep alive until print completes


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--out-dir", type=Path, default=DOCS,
        help="folder to write the two files to (default: Docs/)")
    args = parser.parse_args(argv)

    doc = build()
    out_md = args.out_dir / f"{OUT_NAME}.md"
    out_pdf = args.out_dir / f"{OUT_NAME}.pdf"
    out_md.write_text(doc.render_md(), encoding="utf-8")
    print(f"wrote {out_md}")
    write_pdf(doc.render_html(), out_pdf)
    print(f"wrote {out_pdf}")


if __name__ == "__main__":
    main()
