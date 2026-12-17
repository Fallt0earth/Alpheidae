"""Case construction for the real-world trial validation.

Shared by tests/test_real_world_trials.py (which pins and checks the
numbers) and tools/export_real_world_trials_validation.py (which writes
them out for the historian). Nothing in this module asserts accuracy.

What it does, per dataset in Docs/test_validation_data/:

  * reads the CSV exactly as transcribed;
  * maps each row to FACEHARD's inputs. The armor and projectile classes
    are Okun's own menu entries (FH80SBM2.BAS:929-965 SUB PRNTARMR and the
    national projectile menus, ported in
    alpheidae.calc.facehard.projectile_menu), chosen from what the source
    says about the plate and the shell - its Mark and Mod, its maker, its
    date. Where the source does not settle the class, EVERY candidate is
    built as its own case; none is preferred;
  * runs the port and returns the dispatched Navy / Holing ballistic limits
    (the rows FACEHD80 marks -!-), or the message of the ValueError that
    means "FACEHD80 would refuse this input".

Three kinds of evidence are kept apart (Case.kind):

    limit        a measured ballistic limit (residual in percent)
    shot         one fired shot that is not a limit (direction only)
    lower_bound  the limit is stated or required to be ABOVE this velocity
    upper_bound  the limit is stated or required to be BELOW this velocity

Striking velocity. FACEHD80 must be given one (a whole number 1..4000), and
it selects some dispatch lids, so each case uses its row's own velocity,
rounded half up as FACEHD80's INT(VS + .5) convention: the shot's striking
velocity, the measured limit (midpoint of a printed band), or the
specification / bound velocity.

Obliquity is in degrees from the plate normal everywhere.
"""

from __future__ import annotations

import csv
import math
import re
import statistics
from dataclasses import dataclass
from pathlib import Path

from alpheidae.calc.facehard.damage import DamageInputs, compute_facehard_damage
from alpheidae.calc.facehard.nbl_pipeline import FacehardInputs, compute_facehard_nbl_hbl
from alpheidae.calc.m79apclc import m79apclc_navy_ballistic_limit

DATA_DIR = Path(__file__).resolve().parents[1] / "Docs" / "test_validation_data"

# FH80 nation indices (FH80SBM1.BAS national menu).
US, GB, DE, JP = 1, 2, 3, 6

# Row counts of the data files (asserted by the test; a transcription that
# gains or loses a row must be noticed).
EXPECTED_ROWS: dict[str, int] = {
    "npg_5-47_japanese_heavy_armor_shots.csv": 33,
    "npg_5-47_limits_and_reference_plates.csv": 36,
    "npg_1183-45_ex_oklahoma_classA_shots.csv": 8,
    "npg_1183-45_ex_oklahoma_classA_limits.csv": 7,
    "adm186-169_vickers_12in_mk7a_vs_kc_20deg.csv": 20,
    "hood_1919_dno_trials.csv": 6,
    "usn_1942_montana_20in_classA_barbette_plate_shots.csv": 3,
    "uk_atc_1947_japanese_vh_plate_3109_limits.csv": 2,
    "npg_2-46_table1_3in_m79_vs_homogeneous.csv": 152,
    "npg_2-46_table1_3in_comm_mk3_ap_type_a_vs_homogeneous.csv": 19,
    "npg_12-44_tables1-2_3in_m79_vs_homogeneous.csv": 18,
    "npg_12-44_tables1-2_3in_flatnose_vs_homogeneous.csv": 26,
    "npg_4-46_table1_projectile_data_selected.csv": 48,
    "npg_6-44_3in_classA_m61_shots.csv": 32,
    "npg_6-44_3in_classA_m61_limits.csv": 8,
    "davis_1897_us_face_hardened_uncapped_spread1.csv": 36,
    "okun_british_wwi_apc_cap_windscreen_weights.csv": 55,
    "npg_1942_3in_flatnose_vs_sts_hershey_cards.csv": 44,
    "buord_os751_revK_armor_acceptance_specs.csv": 378,
    "buord_os696_revJ_projectile_acceptance_specs.csv": 67,
    "usntmj_o16_japanese_armor_acceptance_spec.csv": 32,
    "usntmj_o19_type91_projectile_proof_conditions.csv": 5,
    "usntmj_o19_table18_type91_penetrating_capabilities.csv": 5,
    "usntmj_o16_20cm_type91_limit_FM_vs_obliquity.csv": 10,
    "usntmj_type91_projectile_data.csv": 10,
    "npg_3-47_table1_usn_ap_projectile_design_data.csv": 4,
    "okun_published_facehard80_predictions.csv": 20,
    "okun_published_facehard80_exe_recheck.csv": 22,
    "okun_apshell_formula_predictions.csv": 234,
    "okun_apshell_hypothetical_midvale1916_predictions.csv": 16,
}


def load(name: str) -> list[dict[str, str]]:
    with (DATA_DIR / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


# --------------------------------------------------------------- arithmetic


def vl100(e_in: float, d_in: float, m_lb: float, theta_deg: float) -> float:
    """100 % velocity of BuOrd Ordnance Sketch 78841, as NPG Report 5-47
    prints it on p.2:

        VL = F * sqrt(e) * d / (41.57 * sqrt(m) * cos(theta))
        F  = 6 * (e/d - .45) * (theta^2 + 2000) + 40,000

    e plate thickness (in), d projectile diameter (in), m projectile weight
    (lb), theta obliquity (degrees from the normal).
    """
    f = 6.0 * (e_in / d_in - 0.45) * (theta_deg**2 + 2000.0) + 40000.0
    return f * math.sqrt(e_in) * d_in / (
        41.57 * math.sqrt(m_lb) * math.cos(math.radians(theta_deg)))


def whole(v: float) -> int:
    """INT(V + .5): the whole number FACEHD80 would be given."""
    return math.floor(v + 0.5)


def band(text: str) -> tuple[float, float]:
    """'118±1' -> (117, 119); '110-111' -> (110, 111); '112.8' -> (112.8, 112.8)."""
    s = text.strip().lstrip("~<>")
    if "±" in s:
        c, t = s.split("±")
        return float(c) - float(t), float(c) + float(t)
    if "-" in s:
        a, b = s.split("-")
        return float(a), float(b)
    return float(s), float(s)


def leading_number(text: str) -> float:
    """'2,011' -> 2011; '1430 (not restated ...)' -> 1430; '20.64-20.88' -> 20.64."""
    m = re.match(r"\s*([\d,]*\.?\d+)", text)
    if m is None:
        raise ValueError(f"no leading number in {text!r}")
    return float(m.group(1).replace(",", ""))


# ------------------------------------------------------------------- cases


@dataclass(frozen=True)
class Case:
    case_id: str
    dataset: str           # key of DATASETS
    row: int               # 0-based data row in that dataset's CSV
    group: str             # rows that are summarised together
    candidate: str         # which class candidate this case is
    label: str             # plate / projectile in a few words
    kind: str              # limit / shot / lower_bound / upper_bound
    quantity: str          # NBL or HBL: the port limit the row speaks about
    armor: int
    nation: int
    proj: int
    t: float
    d: float
    wt: float
    ob: float
    vs: int
    wb: float | None = None
    extra: tuple[tuple[str, object], ...] = ()   # other FacehardInputs fields
    # limit: the measured limit (midpoint) and its printed band, ft/sec.
    # shot: the striking velocity. bound: the bound velocity.
    measured: float = 0.0
    measured_lo: float = 0.0
    measured_hi: float = 0.0
    observed: str = ""     # shot rows: complete / incomplete / holed / not_holed
    note: str = ""


@dataclass(frozen=True)
class Prediction:
    nbl: float | None      # dispatched VLMT, ft/sec
    hbl: float | None      # dispatched VHOL, ft/sec
    refused: str = ""      # ValueError text: FACEHD80 would refuse the input

    def value(self, quantity: str) -> float | None:
        return self.nbl if quantity == "NBL" else self.hbl


def facehard_inputs(c: Case) -> FacehardInputs:
    return FacehardInputs(
        armor=c.armor, nation=c.nation, projectile_index=c.proj,
        plate_thickness_in=c.t, diameter_in=c.d, weight_lb=c.wt,
        obliquity_deg=c.ob, body_weight_lb=c.wb,
        striking_velocity_fps=float(c.vs), **dict(c.extra))


def predict(c: Case) -> Prediction:
    try:
        out = compute_facehard_nbl_hbl(facehard_inputs(c))
    except ValueError as exc:
        return Prediction(None, None, refused=str(exc))
    return Prediction(out.vlmt_nbl_fps, out.vhol_hbl_fps)


def effective_limit(c: Case) -> tuple[float | None, str]:
    """FACEHD80's "'Effective' Ballistic Limit" for the case, as a velocity.

    The page-2 line is a number, "NAVY BL", "HOLING BL" or a phrase (NEVER
    ..., RARELY EFFECTIVE ...); the first three are turned into ft/sec, a
    phrase gives None. The damage chain needs a body weight, which most
    sources do not give, so the line is computed at WB = 0.6 WT and at
    WB = 0.9 WT and used only when the two agree (it then does not depend
    on the unknown).
    """
    lines = []
    for frac in (0.6, 0.9):
        wb = c.wb if c.wb is not None else frac * c.wt
        inp = FacehardInputs(
            armor=c.armor, nation=c.nation, projectile_index=c.proj,
            plate_thickness_in=c.t, diameter_in=c.d, weight_lb=c.wt,
            obliquity_deg=c.ob, body_weight_lb=wb,
            striking_velocity_fps=float(c.vs), **dict(c.extra))
        try:
            out = compute_facehard_nbl_hbl(inp)
        except ValueError as exc:
            return None, f"refused: {exc}"
        dmg = compute_facehard_damage(
            out.intermediates,
            DamageInputs(vs_fps=float(c.vs), ob_deg=c.ob, plate_thickness_in=c.t,
                         diameter_in=c.d, body_weight_lb=wb, armor=out.armor_params,
                         armor_idx=int(c.armor), proj=out.projectile),
            out.markers)
        lines.append((dmg.ebl_line, out.vlmt_nbl_fps, out.vhol_hbl_fps))
    if lines[0] != lines[1]:
        return None, "depends on the body weight, which the source does not give"
    line, nbl, hbl = lines[0]
    tail = line.split("=", 1)[1].strip()
    m = re.fullmatch(r"(\d+) ft/sec", tail)
    if m:
        return float(m.group(1)), line
    if tail.startswith("NAVY BL"):
        return nbl, line
    if tail.startswith("HOLING BL"):
        return hbl, line
    return None, line


# ------------------------------------------------- Okun's menu, by description

# US projectile menu (FH80SBM2.BAS:1337-1359). The entries name Mark and Mod:
#   16  3-in Mk 29-1/30-1 (to 1944) and 8-in Mk 19-1-3 (to 1941) & ACD Mk 20-1 APC
#   17  8-in Mk 19-4-6 APC
#   18  6-in Mk 35-1-8 and 16-in Mk 8-1-5 (to 1944) APC
#   19  8-in Mk 21-1-4, 14-in Mk 16-1-6 (to 1943) & ACD Mk 20-1, and
#       16-in Mk 5-1-4 (to 1944) & Mk 5-6 (ex-ACD Mk 12-1 w/Mk 21 BDF) APC
#   20  3-in Mk 29-2/30-2, 6-in Mk 35-9-11, 8-in Mk 21-5, 12-in Mk 18-1,
#       14-in Mk 16-7-11, and 16-in Mk 5-5 & Mk 8-6-8 APC
_US_BY_MARK_MOD: dict[tuple[int, int], dict[int, int]] = {
    # (caliber in, Mark) -> {Mod: menu entry}
    (3, 29): {1: 16, 2: 20},
    (6, 35): {**dict.fromkeys(range(1, 9), 18), **dict.fromkeys(range(9, 12), 20)},
    (8, 19): {**dict.fromkeys(range(1, 4), 16), **dict.fromkeys(range(4, 7), 17)},
    (8, 21): {**dict.fromkeys(range(1, 5), 19), 5: 20},
    (12, 18): {1: 20},
    (14, 16): {**dict.fromkeys(range(1, 7), 19), **dict.fromkeys(range(7, 12), 20)},
    (16, 5): {**dict.fromkeys(range(1, 5), 19), 5: 20, 6: 19},
    (16, 8): {**dict.fromkeys(range(1, 6), 18), **dict.fromkeys(range(6, 9), 20)},
}


def us_class(caliber_in: int, mark: int, mod: int) -> int:
    return _US_BY_MARK_MOD[(caliber_in, mark)][mod]


def us_classes_for_mark(caliber_in: int, mark: int) -> list[int]:
    """Every menu entry a Mark can fall under when the Mod is not stated."""
    return sorted(set(_US_BY_MARK_MOD[(caliber_in, mark)].values()))


def _us_from_text(text: str) -> tuple[int, int, int]:
    """'8" AP Projectile Mark 21-3' / '14" Mk 16 MOD 8 A.P.' -> (8, 21, 3)."""
    m = (re.search(r'(\d+)" AP (?:Projectile )?Mark (\d+)[- ](?:Mod )?(\d+)', text)
         or re.search(r'(\d+)" Mk (\d+) MOD (\d+)', text)
         or re.search(r'(\d+)" Mark (\d+) Mod (\d+)', text))
    if m is None:
        raise ValueError(f"no Mark/Mod in {text!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


# Armor menu (FH80SBM2.BAS:934-965), the entries used here:
ARMOR_NAMES: dict[int, str] = {
    9: "German Post-WWI KC 'n/A' (1928-36)",
    10: "German improved thick-plate KC n/A (1936-45)",
    12: "British average KC-type Armor manufactured 1912-21",
    13: "British average KC-type Armor manufactured 1922-30",
    14: "British average post-1930 Cemented Armor (CA)",
    16: "Japanese Vickers Hardened Armor (VH) (1937-45)",
    17: "U.S. Midvale Non-Cemented Class 'A' (1907-12)",
    19: "U.S. average of all other (CKC, etc.) Class 'A' manufactured 1911-25",
    20: "U.S. average 1935-1943 Class 'A' (original)",
    21: "U.S. average 1944-1950 Class 'A' (improved)",
    22: "Average of all other KC introduced before 1911 (incl. US BNC 1906-12)",
}


def _arm(n: int, why: str = "") -> tuple[int, str]:
    return n, f"armor {n}" + (f" ({why})" if why else "")


# --------------------------------------------------- NPG Report 5-47 (Class A)


def _npg547_armor(row_kind: str, plate: str) -> list[tuple[int, str]]:
    if row_kind == "tested plate":
        if "3133" in plate:
            # A one-off experimental VH plate. The menu's VH entry is the
            # class by name; Okun himself modelled this plate as KC n/A
            # (his 2018 VH-plates paper). Both are run; neither is "right".
            return [_arm(16, "VH, the menu class by name"),
                    _arm(10, "KC n/A, Okun's published modelling of this plate")]
        return [_arm(16)]
    if row_kind == "German comparison plate":
        # Captured plates of unstated date of manufacture.
        return [_arm(9, "KC n/A 1928-36"), _arm(10, "KC n/A 1936-45")]
    # US average / US comparison plate: era of manufacture not stated.
    return [_arm(20, "1935-43"), _arm(21, "1944-50")]


def npg547_limit_cases() -> list[Case]:
    """Estimated ballistic limits, NPG Report 5-47 Table I and pp.3-6.

    The report gives each limit as a percentage of Ord. Sk. 78841; ft/sec is
    that percentage of vl100() at the plate's nominal gauge and the nominal
    obliquity - both sides of the comparison use the same pair.
    """
    out: list[Case] = []
    for i, r in enumerate(load("npg_5-47_limits_and_reference_plates.csv")):
        if r["plate_class_as_printed"] != "Class A":
            continue        # Class B: outside both programs, see EXCLUDED
        if not r["plate_gauge_in_used_for_conversion"]:
            continue        # RR324: gauge at impact not unambiguous
        t = float(r["plate_gauge_in_used_for_conversion"])
        d = float(r["projectile_diameter_in"])
        wt = float(r["projectile_weight_lb"])
        ob = float(r["obliquity_deg_from_normal_nominal"])
        lo, hi = band(r["limit_pct_of_OrdSk78841_as_printed"])
        v100 = vl100(t, d, wt, ob)
        mid = (lo + hi) / 2.0 * v100 / 100.0
        cal, mark, mod = _us_from_text(r["projectile_as_printed"])
        proj = us_class(cal, mark, mod)
        kind = r["row_kind"]
        plate = r["plate_as_printed"]
        if kind == "tested plate":
            group = ("Japanese experimental VH plate 3133" if "3133" in plate
                     else "Japanese production VH plates")
        elif kind == "German comparison plate":
            group = "German KC n/A comparison plates"
        elif kind == "US average quoted for comparison":
            group = "US average Class A (as quoted by NPG)"
        else:
            group = "US comparison plate 1G469A1"
        for armor, cand in _npg547_armor(kind, plate):
            out.append(Case(
                case_id=f"npg547_limit/r{i:02d}/a{armor}/us{proj}",
                dataset="npg547_limits", row=i, group=group,
                candidate=f"{cand} / US {proj}",
                label=f"{plate}; {cal}-in Mk {mark}-{mod}; {t:g} in at {ob:g} deg",
                kind="limit", quantity="NBL", armor=armor, nation=US, proj=proj,
                t=t, d=d, wt=wt, ob=ob, vs=whole(mid), measured=mid,
                measured_lo=lo * v100 / 100.0, measured_hi=hi * v100 / 100.0))
    return out


def npg547_shot_cases() -> list[Case]:
    """The single shots on the four Class A plates (figure captions 1-9)."""
    out: list[Case] = []
    for i, r in enumerate(load("npg_5-47_japanese_heavy_armor_shots.csv")):
        if "Class A" not in r["plate_type_as_printed"]:
            continue
        pene = r["penetration_as_printed"]
        observed = "complete" if pene == "Comp." else "incomplete"   # Inc. or a depth
        cal, mark, mod = _us_from_text(r["projectile_as_printed"])
        proj = us_class(cal, mark, mod)
        plate = r["plate_id"]
        group = ("Japanese experimental VH plate 3133" if "3133" in plate
                 else "Japanese production VH plates")
        vs = float(r["striking_velocity_fps"])
        for armor, cand in _npg547_armor("tested plate", plate):
            out.append(Case(
                case_id=f"npg547_shot/{r['impact_no']}/a{armor}/us{proj}",
                dataset="npg547_shots", row=i, group=group,
                candidate=f"{cand} / US {proj}",
                label=f"{plate} impact {r['impact_no']}; {cal}-in Mk {mark}-{mod}",
                kind="shot", quantity="NBL", armor=armor, nation=US, proj=proj,
                t=float(r["plate_thickness_in"]), d=float(r["projectile_diameter_in"]),
                wt=float(r["projectile_weight_lb"]),
                ob=float(r["obliquity_deg_from_normal"]), vs=whole(vs), measured=vs,
                observed=observed, note=f"Pene. as printed: {pene}"))
    return out


# -------------------------------------------- NPG Memo 1183-45 (ex-OKLAHOMA)


def _oklahoma_armor(plate: str) -> tuple[str, list[tuple[int, str]]]:
    if plate.startswith("2753"):
        return "Midvale non-cemented plate 2753", [_arm(17)]
    if plate.startswith("Ave. WWII"):
        # "modern 13.5-in Class A armor made 1941-45": spans both entries.
        return "WWII 13.5-in Class A average (as quoted by NPG)", [
            _arm(20, "1935-43"), _arm(21, "1944-50")]
    # Bethlehem plates made 1912-14; Okun: "possible BNC plate?"
    return "Bethlehem plates", [_arm(19, "other Class A 1911-25"),
                                _arm(22, "KC before 1911 incl. BNC")]


def oklahoma_shot_cases() -> list[Case]:
    out: list[Case] = []
    for i, r in enumerate(load("npg_1183-45_ex_oklahoma_classA_shots.csv")):
        cal, mark, mod = _us_from_text(r["projectile_as_printed"])
        proj = us_class(cal, mark, mod)
        group, armors = _oklahoma_armor(r["plate_id"])
        vs = float(r["striking_velocity_fps"])
        observed = "complete" if r["penetration_as_printed"] == "Comp." else "incomplete"
        note = ("DOUBTFUL ROW: printed velocity and %NBL disagree (see provenance)"
                if r["remarks"].startswith("INTERNAL INCONSISTENCY") else "")
        for armor, cand in armors:
            out.append(Case(
                case_id=f"oklahoma_shot/{r['impact_no']}/a{armor}/us{proj}",
                dataset="oklahoma_shots", row=i, group=group,
                candidate=f"{cand} / US {proj}",
                label=f"plate {r['plate_id']} impact {r['impact_no']}; 14-in Mk 16-{mod}",
                kind="shot", quantity="NBL", armor=armor, nation=US, proj=proj,
                t=float(r["plate_thickness_in"]), d=14.0, wt=1500.0,
                ob=float(r["obliquity_deg_from_normal"]), vs=whole(vs), measured=vs,
                observed=observed, note=note))
    return out


def oklahoma_limit_cases() -> list[Case]:
    """Estimated limits in % of the sketch at the nominal 13.5 in and 30 deg.

    '<x' and '>x' are one-sided bounds on the plate's limit; 'x' and '~x'
    are estimates and are treated as measured limits.
    """
    out: list[Case] = []
    v100 = vl100(13.5, 14.0, 1500.0, 30.0)
    for i, r in enumerate(load("npg_1183-45_ex_oklahoma_classA_limits.csv")):
        text = r["limit_pct_NBL_as_printed"]
        pct = float(text.lstrip("<>~"))
        v = pct * v100 / 100.0
        kind = {"<": "upper_bound", ">": "lower_bound"}.get(text[0], "limit")
        cal, mark, mod = _us_from_text(r["projectile_as_printed"])
        proj = us_class(cal, mark, mod)
        group, armors = _oklahoma_armor(r["plate_as_printed"])
        for armor, cand in armors:
            out.append(Case(
                case_id=f"oklahoma_limit/r{i}/a{armor}/us{proj}",
                dataset="oklahoma_limits", row=i, group=group,
                candidate=f"{cand} / US {proj}",
                label=f"{r['plate_as_printed'][:28]}; 14-in Mk 16-{mod}; limit {text} %",
                kind=kind, quantity="NBL", armor=armor, nation=US, proj=proj,
                t=13.5, d=14.0, wt=1500.0, ob=30.0, vs=whole(v), measured=v,
                measured_lo=v, measured_hi=v,
                note="approximate ('~') in the source" if text[0] == "~" else ""))
    return out


# ------------------------------------- ADM 186/169: Vickers 12-in Mk VIIA, 20 deg


def vickers_cases() -> list[Case]:
    """British 12-in Mk VIIA 'Greenboy' vs three new KC plates at 20 deg.

    British menu entry 8 names the shell ("12-in Mk 7A GREEN BOY"). The
    plates are "new KC plates" of unstated date in a volume of c.1919-21;
    the armor menu splits British KC at 1921/22, so both entries are run.
    Shells fired without the cap are entered as FACEHD80 is meant to be
    used: full weight 854 lb, body 747.4 lb, "AP cap removed? Y".
    """
    out: list[Case] = []
    for i, r in enumerate(load("adm186-169_vickers_12in_mk7a_vs_kc_20deg.csv")):
        m = re.match(r"([\d.]+) \(Full Weight\); ([\d.]+) w/o", r["projectile_weight_lb"])
        wt, wb = float(m.group(1)), float(m.group(2))
        capped = r["cap_as_printed"].startswith("CAP? = Yes")
        cond = r["projectile_final_condition_as_printed"]
        damage = r["plate_damage_as_printed"]
        if "Complete Penetration" in cond:
            observed = "complete"
        elif damage.startswith("Hole"):
            observed = "holed"          # Holing Only / Partial Penetration
        else:
            observed = "not_holed"      # Pit
        plate = r["plate_type_as_printed"].split(" (")[0]
        vs = float(r["striking_velocity_fps"])
        for armor, cand in (_arm(12, "British KC 1912-21"), _arm(13, "British KC 1922-30")):
            out.append(Case(
                case_id=f"vickers12/r{i:02d}/a{armor}/{'capped' if capped else 'uncapped'}",
                dataset="vickers12", row=i,
                group=f"{'capped' if capped else 'cap removed'}",
                candidate=f"{cand} / GB 8",
                label=f"{plate} plate test {r['test_no_on_plate']}, "
                      f"{'capped' if capped else 'uncapped'}",
                kind="shot", quantity="NBL", armor=armor, nation=GB, proj=8,
                t=float(r["plate_thickness_in"]), d=12.0, wt=wt, wb=wb,
                ob=float(r["obliquity_deg_from_normal"]), vs=whole(vs), measured=vs,
                extra=() if capped else (("cap_removed", True),),
                observed=observed, note=f"{damage} | {cond}"))
    return out


# ------------------------------------------------------- HOOD trials, 1919


# 1 inch of H.T. plate behind the armour, as the DNO memorandum prints the
# target; backing-material type 3 is "High Tensile Steel thru WWI"
# (FH80SBM2.BAS:52). Okun's description of the ship adds 1 inch of cement
# between the two, which the memorandum does not mention.
_HT_BACK = (("backing_metal_total_in", 1.0), ("backing_metal_type", 3),
            ("backing_num_plates", 1))
_HT_BACK_CEMENT = (*_HT_BACK, ("backing_cement_in", 1.0))


def hood_cases() -> list[Case]:
    """Series A of the 1919 trials: 15-in APC at 1430 f.s. on 7-in armour
    backed by 1-in H.T., 40 deg. All three shells perforated the armour.

    The memorandum gives neither the shell's Mark nor its weight. It calls
    them "the new A.P.C. shells", which in 1919 means the Greenboy (British
    menu entry 9); weights 1910 / 1719 lb are Okun's (2019 paper), not the
    memorandum's. The older forged-steel APC (entry 7) is soft-capped and
    FACEHD80 needs its body weight, which no source in hand gives, so that
    candidate is not computed. Series B (H.T. deck plates) is homogeneous
    plate and outside FACEHARD.
    """
    out: list[Case] = []
    for i, r in enumerate(load("hood_1919_dno_trials.csv")):
        if not r["series_trial"].startswith("A"):
            continue
        vs = leading_number(r["striking_velocity_fps"])
        for tag, extra, cand in (
            ("ht", _HT_BACK, "armor 12 / GB 9; 1-in H.T. backing as in the memorandum"),
            ("ht_cement", _HT_BACK_CEMENT,
             "armor 12 / GB 9; 1-in H.T. + 1-in cement (Okun's description)"),
        ):
            out.append(Case(
                case_id=f"hood1919/A{i + 1}/{tag}",
                dataset="hood1919", row=i, group="Series A, 7-in upper belt",
                candidate=cand, label=f"Series A trial {i + 1}",
                kind="shot", quantity="NBL", armor=12, nation=GB, proj=9,
                t=float(r["first_plate_thickness_in"]), d=15.0, wt=1910.0, wb=1719.0,
                ob=float(r["obliquity_on_first_plate_deg_from_normal"]),
                vs=whole(vs), measured=vs, extra=extra, observed="complete",
                note="weights 1910/1719 lb from Okun (2019), not from the memorandum"))
    return out


# ------------------------------------- MONTANA 20-in barbette plates, 1942


def montana_cases() -> list[Case]:
    """16-in Mk 8 Mod 3 (US menu entry 18) on two 20.6-in Class A barbette
    plates of 1942 (armor entry 20, "U.S. average 1935-1943"). The Midvale
    plate's thickness is given as a range; both ends are run."""
    out: list[Case] = []
    for i, r in enumerate(load("usn_1942_montana_20in_classA_barbette_plate_shots.csv")):
        cal, mark, mod = _us_from_text(r["projectile_as_printed"])
        proj = us_class(cal, mark, mod)
        vs = leading_number(r["striking_velocity_fps"])
        observed = ("complete" if "completely penetrate" in r["outcome_as_printed"]
                    else "incomplete")
        ends = [float(x) for x in r["plate_thickness_in"].split("-")]
        for t in ends:
            out.append(Case(
                case_id=f"montana/r{i}/t{t:g}",
                dataset="montana", row=i, group="20.6-in Class A barbette plates",
                candidate=f"armor 20 / US {proj}"
                          + (f"; thickness {t:g} in" if len(ends) > 1 else ""),
                label=f"{r['plate_maker']} plate, {vs:g} f/s at {r['obliquity_deg_from_normal']} deg",
                kind="shot", quantity="NBL", armor=20, nation=US, proj=proj,
                t=t, d=16.0, wt=leading_number(r["projectile_weight_lb"]),
                ob=float(r["obliquity_deg_from_normal"]), vs=whole(vs), measured=vs,
                observed=observed, note=r["outcome_as_printed"]))
    return out


# --------------------------- British test of experimental VH plate #3109, 1947


def vh3109_cases() -> list[Case]:
    """British limits for the experimental 15-in VH plate, 15-in Mk 17B, 30 deg.

    The British "Perforation" limit is complete penetration (NBL); the
    "Penetration" / "Through Crack" limit is compared with the holing limit,
    as Okun does ("roughly equivalent"). The shell is "15-in Mk 17B" with no
    word on whether it was a Cardonald one: British menu entries 16 and 17.
    Armor: the VH entry by name, and KC n/A as Okun modelled the plate.
    """
    out: list[Case] = []
    for i, r in enumerate(load("uk_atc_1947_japanese_vh_plate_3109_limits.csv")):
        quantity = "NBL" if "Perforation" in r["measured_limit_type"] else "HBL"
        v = float(r["measured_limit_fps"])
        for armor, acand in (_arm(16, "VH, the menu class by name"),
                             _arm(10, "KC n/A, Okun's published modelling")):
            for proj, pcand in ((16, "GB 16 non-Cardonald Mk 17B"),
                                (17, "GB 17 Cardonald Mk 17B")):
                out.append(Case(
                    case_id=f"vh3109/{quantity}/a{armor}/gb{proj}",
                    dataset="vh3109", row=i, group="experimental VH plate 3109",
                    candidate=f"{acand} / {pcand}",
                    label=f"British {'perforation' if quantity == 'NBL' else 'through-crack'} "
                          f"limit {v:g} f/s",
                    kind="limit", quantity=quantity, armor=armor, nation=GB, proj=proj,
                    t=15.0, d=15.0, wt=leading_number(r["projectile_weight_lb"]),
                    ob=float(r["obliquity_deg_from_normal"]), vs=whole(v),
                    measured=v, measured_lo=v, measured_hi=v,
                    note="committee estimate from four shots, adjusted to a true 15 in"))
    return out


# ----------------------------------- BuOrd O.S. 751 Rev K, Class A (lower bounds)

_OS_WEIGHT = {3: 13.07, 6: 130.0, 8: 335.0, 12: 1140.0, 14: 1500.0, 16: 2700.0}


def os751_cases() -> list[Case]:
    """Class A acceptance velocities (Tables Ia and Ib), rows with no footnote.

    A plate passes if no more than half of the projectile body gets through
    at this velocity, so the velocity is a LOWER bound on an acceptable
    plate's Navy limit. Rows carrying footnote 3 ("criterion (1) is not
    cause for test failure ... criteria are for a previous, weaker Mod") set
    no bound and are left out. Every projectile is named with its Mod and
    falls under US menu entry 20. Weights: O.S. 696 section headings.
    """
    out: list[Case] = []
    for i, r in enumerate(load("buord_os751_revK_armor_acceptance_specs.csv")):
        if not r["armor_section_as_printed"].startswith('Class "A"'):
            continue
        if r["value_footnote_id"]:
            continue
        cal, mark, mod = _us_from_text(r["projectile_type_as_printed"])
        proj = us_class(cal, mark, mod)
        v = float(r["spec_striking_velocity_fps"])
        t = float(r["plate_thickness_in_as_printed"])
        ob = float(r["obliquity_deg_from_normal"])
        for armor, cand in (_arm(20, "1935-43"), _arm(21, "1944-50")):
            out.append(Case(
                case_id=f"os751/r{i:03d}/a{armor}",
                dataset="os751_classA", row=i, group=f"{cal}-in Mk {mark} Mod {mod}",
                candidate=f"{cand} / US {proj}",
                label=f"{cal}-in Mk {mark}-{mod}; {t:g} in at {ob:g} deg; spec {v:g} f/s",
                kind="lower_bound", quantity="NBL", armor=armor, nation=US, proj=proj,
                t=t, d=float(cal), wt=_OS_WEIGHT[cal], ob=ob, vs=whole(v), measured=v,
                measured_lo=v, measured_hi=v))
    return out


# ------------------------------ BuOrd O.S. 696 Rev J, Class A (upper bounds)

# Section heading -> (caliber, Mark, weight lb). The headings give the Mark
# but not the Mod, so every menu entry the Mark can fall under is a candidate.
_OS696_SECTIONS: dict[str, tuple[int, int, float]] = {
    '8" AP Projectiles Marks 19 (260 lb) & 20 (261 lb)': (8, 19, 260.0),
    '8" AP Projectile Mark 21 (335 lb)': (8, 21, 335.0),
    '12" Ap Projectile Mark 18 (1,140 lb) (New In Rev. "J")': (12, 18, 1140.0),
    '14" AP Projectile Marks 16 & 20 (1,500 lb)': (14, 16, 1500.0),
    '16" AP Projectile Marks 5 & 12 (2,240 lb)': (16, 5, 2240.0),
    '16" AP Projectile Mark 8 (2,700 lb)': (16, 8, 2700.0),
}


def os696_cases() -> list[Case]:
    """Projectile acceptance velocities against Class A plate.

    The projectile "must completely penetrate ... with no damage reducing
    explosive effectiveness", so the velocity is an UPPER bound on its limit
    against an acceptable plate. The 3-in and 6-in Class A tables are left
    out: Okun's note 1 says their plates were Army light-tank-type
    face-hardened armor, which is not in FACEHARD's menu.
    """
    out: list[Case] = []
    for i, r in enumerate(load("buord_os696_revJ_projectile_acceptance_specs.csv")):
        if r["plate_type_as_printed"] != 'Class "A"':
            continue
        section = r["projectile_section_as_printed"]
        if section not in _OS696_SECTIONS:
            continue        # 3-in and 6-in: Army-type plate (footnote 1)
        cal, mark, wt = _OS696_SECTIONS[section]
        v = float(r["spec_striking_velocity_fps"])
        t = float(r["plate_thickness_in"])
        ob = float(r["obliquity_deg_from_normal"])
        for proj in us_classes_for_mark(cal, mark):
            for armor, cand in (_arm(20, "1935-43"), _arm(21, "1944-50")):
                out.append(Case(
                    case_id=f"os696/r{i:02d}/a{armor}/us{proj}",
                    dataset="os696_classA", row=i, group=f"{cal}-in Mk {mark}",
                    candidate=f"{cand} / US {proj}",
                    label=f"{cal}-in Mk {mark}; {t:g} in at {ob:g} deg; spec {v:g} f/s",
                    kind="upper_bound", quantity="NBL", armor=armor, nation=US,
                    proj=proj, t=t, d=float(cal), wt=wt, ob=ob, vs=whole(v),
                    measured=v, measured_lo=v, measured_hi=v))
    return out


# ------------------------------------------------- USNTMJ O-19 and O-16 (VH)

# Japanese menu entry 9: "30.5 & 51cm (Proposed) & 36, 41, & 46cm Type 91/1 APC
# with Cap Head (1931-45)". Armor entry 16 is VH.
_JP_SHELL = {"46cm": (18.07, 3215.0), "40cm": (16.11, 2242.0), "36cm": (13.97, 1480.0)}


def usntmj_proof_cases() -> list[Case]:
    """Type 91 proof conditions against VH (O-19 p.52): the shell must make
    "a complete penetration with the explosive cavity intact" at Vs, an upper
    bound on its limit. The report adds the Japanese claim that Vs was about
    130 f/s above the limit (close to 200 f/s for the 18-in); that claimed
    limit is carried in measured_lo for a second, softer comparison.
    Thickness is the printed millimetres / 25.4; diameter and weight are
    Table IX's.
    """
    out: list[Case] = []
    for i, r in enumerate(load("usntmj_o19_type91_projectile_proof_conditions.csv")):
        if r["plate_type_as_printed"] != "VH":
            continue        # 20 cm / 15.5 cm vs NVNC: homogeneous plate
        name = r["projectile_as_printed"]
        key = "46cm" if "46cm" in name else ("40cm" if "40cm" in name else "36cm")
        vs = float(r["Vs_spec_fps_as_printed"])
        margin = 200.0 if key == "46cm" else 130.0
        out.append(Case(
            case_id=f"usntmj_o19_proof/{key}",
            dataset="usntmj_o19_proof", row=i, group="Type 91 vs VH proof conditions",
            candidate="armor 16 / JP 9",
            label=f"{name}; {r['plate_thickness_mm']} mm VH at "
                  f"{r['obliquity_deg_from_normal']} deg; Vs {vs:g} f/s",
            kind="upper_bound", quantity="NBL", armor=16, nation=JP, proj=9,
            t=float(r["plate_thickness_mm"]) / 25.4,
            d=float(r["projectile_bourrelet_diameter_in_TableIX"]),
            wt=float(r["projectile_weight_lb_TableIX"]),
            ob=float(r["obliquity_deg_from_normal"]), vs=whole(vs), measured=vs,
            measured_lo=vs - margin, measured_hi=vs,
            note=f"claimed limit about Vs - {margin:g} f/s (Japanese statement, O-19 p.55)"))
    return out


def usntmj_side_cases() -> list[Case]:
    """Japanese acceptance velocities for side armor (O-16 Enclosure B, table A).

    A plate is satisfactory at 20 deg "if the projectile penetrates no
    deeper into the plate than the shoulder of the projectile" - a much
    milder test than a ballistic limit, so the velocity is a LOWER bound on
    both the holing and the Navy limit. The table makes "no distinction ...
    between face-hardened and homogeneous armor"; the report says "most
    vertical armor heavier than 275mm (11 in) is face-hardened", and only
    those rows are used, as VH. The row whose thickness is misprinted
    ("475mm") is left out. Diameter and weight: O-16's own table p.17.
    """
    shell = {r["projectile_as_printed"]: r for r in load("usntmj_type91_projectile_data.csv")
             if r["source_id"] == "USNTMJ-O-16"}
    out: list[Case] = []
    for i, r in enumerate(load("usntmj_o16_japanese_armor_acceptance_spec.csv")):
        if r["plate_use_as_printed"] != "vertical (side) protection":
            continue
        if not r["plate_thickness_mm"] or not r["spec_velocity_fps_CONVERTED"]:
            continue
        mm = float(r["plate_thickness_mm"])
        if mm <= 275 or r["thickness_note"]:
            continue
        cal = r["projectile_as_printed"].split()[0]          # '40cm' / '36cm'
        s = shell[f"{cal}/45 cal"]
        ms = float(r["spec_velocity_m_per_s_as_printed"])
        v = ms / 0.3048
        for quantity in ("HBL", "NBL"):
            out.append(Case(
                case_id=f"usntmj_o16_side/r{i:02d}/{quantity}",
                dataset="usntmj_o16_side", row=i, group="side armor over 275 mm",
                candidate="armor 16 / JP 9",
                label=f"{mm:g} mm vs {cal} Type 91 at 20 deg; {ms:g} m/s",
                kind="lower_bound", quantity=quantity, armor=16, nation=JP, proj=9,
                t=mm / 25.4, d=float(s["bourrelet_diameter_in"]), wt=float(s["weight_lb"]),
                ob=float(r["obliquity_deg_from_normal"]), vs=whole(v), measured=v,
                measured_lo=v, measured_hi=v,
                note="plate type not stated per row (assumed VH from the report's remark)"))
    return out


# ------------------------------------------------------------ all FACEHARD


def facehard_cases() -> list[Case]:
    cases = (npg547_limit_cases() + npg547_shot_cases() + oklahoma_limit_cases()
             + oklahoma_shot_cases() + vickers_cases() + hood_cases() + montana_cases()
             + vh3109_cases() + os751_cases() + os696_cases() + usntmj_proof_cases()
             + usntmj_side_cases())
    ids = [c.case_id for c in cases]
    if len(set(ids)) != len(ids):
        raise AssertionError("duplicate case ids")
    return cases


# Rows of the bundle that are NOT run through either program, and why.
EXCLUDED: list[tuple[str, int, str]] = [
    ("npg_5-47_japanese_heavy_armor_shots.csv", 20,
     "Class B (homogeneous) plates struck by capped AP: FACEHARD is for "
     "face-hardened plate, M79APCLC for an uncapped M79-shaped shot"),
    ("npg_5-47_limits_and_reference_plates.csv", 22,
     "Class B limit rows: same reason"),
    ("npg_5-47_limits_and_reference_plates.csv", 1,
     "US plate RR324: gauge printed as 7\"/3\", no unambiguous thickness"),
    ("buord_os751_revK_armor_acceptance_specs.csv", 295,
     "Class B tables and uptake gratings: homogeneous plate vs capped AP, "
     "Special Common, or the uncapped 12-in AP bomb (not M79-shaped)"),
    ("buord_os751_revK_armor_acceptance_specs.csv", 31,
     "Class A rows with footnote 3: complete penetration is not cause for "
     "failure, so the velocity sets no bound"),
    ("buord_os696_revJ_projectile_acceptance_specs.csv", 27,
     "Class B tables: capped AP vs homogeneous plate"),
    ("buord_os696_revJ_projectile_acceptance_specs.csv", 7,
     "3-in and 6-in Class A tables: Army light-tank-type face-hardened "
     "plate (Okun's note 1), not in FACEHARD's armor menu"),
    ("hood_1919_dno_trials.csv", 3,
     "Series B: homogeneous H.T. deck plates struck by capped APC"),
    ("usntmj_o16_japanese_armor_acceptance_spec.csv", 27,
     "horizontal (homogeneous) protection, 'as directed' rows, side plates "
     "of 275 mm and under (type not stated), and the misprinted 475/375 mm row"),
    ("usntmj_o19_type91_projectile_proof_conditions.csv", 2,
     "20 cm and 15.5 cm Type 91 vs NVNC: homogeneous plate; the shell is "
     "flat-nosed under its cap head, not M79-shaped (15.5 cm has no velocity)"),
    ("usntmj_o19_table18_type91_penetrating_capabilities.csv", 5,
     "the table does not define what its velocity means"),
    ("usntmj_o16_20cm_type91_limit_FM_vs_obliquity.csv", 10,
     "homogeneous plate, no plate thickness given, shell not M79-shaped"),
    ("npg_2-46_table1_3in_comm_mk3_ap_type_a_vs_homogeneous.csv", 19,
     "the first page of Hershey's Table I: 3-in Common Mk 3 and AP Type A "
     "projectiles, not the M79 shot that M79APCLC is the program of (their "
     "weights are in NPG Report 4-46, Table I)"),
    ("npg_12-44_tables1-2_3in_m79_vs_homogeneous.csv", 1,
     "the 'Deck Structure' row: three plates spaced 2 ft apart, not one plate"),
    ("npg_12-44_tables1-2_3in_flatnose_vs_homogeneous.csv", 26,
     "flat-nosed shot: outside M79APCLC (fixed M79 nose) and FACEHARD"),
    ("npg_4-46_table1_projectile_data_selected.csv", 48, "projectile data, an input"),
    ("npg_6-44_3in_classA_m61_shots.csv", 32,
     "3-in Class A plate struck by the Army 3-in M61 AP: neither the "
     "projectile nor so thin a face-hardened plate is in FACEHARD's menus"),
    ("npg_6-44_3in_classA_m61_limits.csv", 8, "the limits of the same eight plates: same reason"),
    ("davis_1897_us_face_hardened_uncapped_spread1.csv", 36,
     "single impacts on Harvey and early face-hardened plates, 1894-96: "
     "not yet run - each needs its outcome (through or not) read from "
     "Davis's wording and a class for its projectile; Okun's FACEHARD 6.8 "
     "rows for the same test sets are the soft check of section 7"),
    ("okun_british_wwi_apc_cap_windscreen_weights.csv", 55, "projectile data, an input"),
    ("npg_1942_3in_flatnose_vs_sts_hershey_cards.csv", 44,
     "flat-nosed shot: outside M79APCLC (fixed M79 nose) and FACEHARD"),
    ("usntmj_type91_projectile_data.csv", 10, "projectile data, an input"),
    ("npg_3-47_table1_usn_ap_projectile_design_data.csv", 4, "projectile data, an input"),
    ("okun_apshell_hypothetical_midvale1916_predictions.csv", 16,
     "FACEHARD 6.8 hypothetical examples: no measurement, older program"),
    ("okun_apshell_formula_predictions.csv", 96,
     "M79APCLC and Cleland Davis rows: printed outputs of other formulae, not checked"),
    ("okun_apshell_formula_predictions.csv", 84,
     "FACEHARD 6.8 rows not attempted in the soft check: weights not printed "
     "with the table, modified-face-thickness variants, the Krupp tables"),
    ("okun_published_facehard80_predictions.csv", 1,
     "row 10: a plate quality Okun derives by hand, not a program output"),
]


# ------------------------------------------ NPG Report 2-46 Table I (M79APCLC)


@dataclass(frozen=True)
class M79Case:
    case_id: str
    row: int
    label: str
    t: float               # plate thickness, in = 3 x (e/d)
    ob: float
    tensile_psi: float
    vl_uncorrected: float              # from F as measured on the actual plate
    vl_corrected: float | None         # from F corrected to 115,000 psi and 15 C
    footnote: str = ""                 # the table's own remark on the plate, if any

    @property
    def standard_plate(self) -> bool:
        """False for a plate the table itself marks as brittle or laminated."""
        return not self.footnote


M79_D_IN = 3.0
# Not printed in Table I of NPG 2-46 itself. Printed as 15.0 lb in NPG Report
# 12-44 (p.2) and in NPG Report 4-46, Table I ("3-in AP M79 ... 15.0").
M79_W_LB = 15.0


def _vl_from_f(f: float, t: float, ob: float) -> float:
    """Limit velocity of the 3-in M79 shot from Hershey's coefficient F."""
    return (f * math.sqrt(t) * M79_D_IN
            / (41.57 * math.sqrt(M79_W_LB) * math.cos(math.radians(ob))))


def m79_cases() -> list[M79Case]:
    """Table I of NPG Report 2-46, every row of the 3-in M79 AP shot itself
    on homogeneous plate - the projectile and the plate standard M79APCLC was
    built on. The limit velocity follows from the printed coefficient F by
    the report's own definition, V = F sqrt(e) d / (41.57 sqrt(m) cos(theta)).
    """
    out: list[M79Case] = []
    for i, r in enumerate(load("npg_2-46_table1_3in_m79_vs_homogeneous.csv")):
        ed = float(r["e_over_d"])
        ob = float(r["obliquity_deg_from_normal"])
        t = M79_D_IN * ed
        pages = re.search(r"PDF pp\.(\d+-\d+)", r["page_or_table"]).group(1)
        plate = r["plate_number"].replace(" ", "_").replace("/", "-")
        out.append(M79Case(
            case_id=f"npg246/pp{pages}/r{int(r['row_on_page']):02d}/plate{plate}/ob{ob:g}",
            row=i, label=f"pp.{pages} plate {r['plate_number']}, e/d {ed:g}, {ob:g} deg",
            t=t, ob=ob, tensile_psi=float(r["plate_tensile_strength_psi"]),
            vl_uncorrected=_vl_from_f(float(r["F_uncorrected"]), t, ob),
            vl_corrected=(_vl_from_f(float(r["F_corrected"]), t, ob)
                          if r["F_corrected"] else None),
            footnote=r["footnote_as_printed"]))
    return out


def predict_m79(c: M79Case) -> float:
    """M79APCLC at its plate standard: quality 1.00, 25 % elongation."""
    return m79apclc_navy_ballistic_limit(c.t, M79_D_IN, M79_W_LB, c.ob, 1.0, 25.0)


# ----------------------------------------------- NPG Report 12-44 (M79APCLC)


@dataclass(frozen=True)
class M79PrintedLimitCase:
    """One M79 row of NPG Report 12-44: the limit velocity is PRINTED there
    (in NPG 2-46 it has to be derived from F), and so is the shot's weight."""
    case_id: str
    row: int
    label: str
    t: float                 # plate gauge as printed, in
    ob: float
    weight_lb: float         # 15.0, printed on report p.2
    vl_printed: float        # ft/sec
    is_lower_bound: bool     # printed with ">": the shot did not get through
    condition: str           # the report's code: E undeformed, D deformed, X shattered
    reprinted: bool          # Table II: limits of an earlier report, reprinted

    @property
    def in_summary(self) -> bool:
        """A measured limit with the projectile undeformed (or its condition
        not printed): what M79APCLC, the program of an undamaged shot, models."""
        return not self.is_lower_bound and self.condition in ("E", "")


def m79_cases_npg_12_44() -> list[M79PrintedLimitCase]:
    """The M79 rows of Tables I and II of NPG Report 12-44 on a single plate
    (the spaced 'Deck Structure' target is left out)."""
    out: list[M79PrintedLimitCase] = []
    for i, r in enumerate(load("npg_12-44_tables1-2_3in_m79_vs_homogeneous.csv")):
        if r["obliquity_heading_as_printed"].startswith("Deck Structure"):
            continue
        ob = float(r["obliquity_deg_from_normal"])
        gauge = float(r["DERIVED_plate_gauge_in"])
        printed = r["VL_fps_as_printed"]
        out.append(M79PrintedLimitCase(
            case_id=f"npg1244/table{r['table']}/r{i:02d}/gauge{gauge:g}/ob{ob:g}",
            row=i, label=f"Table {r['table']}, {gauge:g} in, {ob:g} deg",
            t=gauge, ob=ob, weight_lb=float(r["projectile_weight_lb"]),
            vl_printed=float(printed.lstrip(">")),
            is_lower_bound=printed.startswith(">"),
            condition=r["proj_cond_as_printed"], reprinted=r["table"] == "II"))
    return out


def predict_m79_printed(c: M79PrintedLimitCase) -> float:
    """M79APCLC at its plate standard for a row of NPG Report 12-44."""
    return m79apclc_navy_ballistic_limit(c.t, M79_D_IN, c.weight_lb, c.ob, 1.0, 25.0)


# ---------------------------------------------------------------- statistics


def pct(pred: float, measured: float) -> float:
    return 100.0 * (pred - measured) / measured


def summary(values: list[float]) -> dict[str, float]:
    """n, median, mean (signed), and the extremes of a list of residuals."""
    if not values:
        return {"n": 0}
    return {
        "n": len(values),
        "median": round(statistics.median(values), 2),
        "mean": round(statistics.fmean(values), 2),
        "min": round(min(values), 2),
        "max": round(max(values), 2),
        "max_abs": round(max(abs(v) for v in values), 2),
    }


def bound_satisfied(c: Case, value: float) -> bool:
    """Does the predicted limit lie on the side of the bound the source states?"""
    if c.kind == "lower_bound":
        return value >= c.measured
    if c.kind == "upper_bound":
        return value <= c.measured
    raise ValueError(c.kind)


def shot_agrees(c: Case, pred: Prediction) -> bool | None:
    """Direction test for one shot. None when the port refused the input.

    complete:   the shot should be at or above the predicted Navy limit
    incomplete: below it
    holed:      at or above the holing limit and below the Navy limit
    not_holed:  below the holing limit
    """
    if pred.refused:
        return None
    if c.observed == "complete":
        return c.measured >= pred.nbl
    if c.observed == "incomplete":
        return c.measured < pred.nbl
    if c.observed == "holed":
        return pred.hbl <= c.measured < pred.nbl
    if c.observed == "not_holed":
        return c.measured < pred.hbl
    raise ValueError(c.observed)


Key = tuple[str, str, str]      # (dataset, group, candidate)


def _key(c: Case) -> Key:
    return (c.dataset, c.group, c.candidate)


def limit_table(results: list[tuple[Case, Prediction]]) -> dict[Key, dict[str, float]]:
    """Residuals (predicted - measured, % of measured) of the limit rows."""
    acc: dict[Key, list[float]] = {}
    for c, p in results:
        if c.kind == "limit" and not p.refused:
            acc.setdefault(_key(c), []).append(pct(p.value(c.quantity), c.measured))
    return {k: summary(v) for k, v in acc.items()}


def bound_table(results: list[tuple[Case, Prediction]]) -> dict[Key, dict[str, float]]:
    """How many one-sided bounds the prediction satisfies, and by how much
    (margin = predicted - bound, % of the bound; the sign that satisfies a
    lower bound is +, an upper bound -)."""
    acc: dict[Key, list[tuple[bool, float]]] = {}
    for c, p in results:
        if c.kind in ("lower_bound", "upper_bound") and not p.refused:
            v = p.value(c.quantity)
            acc.setdefault((c.dataset, f"{c.group} [{c.quantity} {c.kind}]", c.candidate),
                           []).append((bound_satisfied(c, v), pct(v, c.measured)))
    out: dict[Key, dict[str, float]] = {}
    for k, items in acc.items():
        margins = [m for _, m in items]
        out[k] = {"n": len(items), "satisfied": sum(ok for ok, _ in items),
                  "median_margin": round(statistics.median(margins), 2),
                  "min_margin": round(min(margins), 2),
                  "max_margin": round(max(margins), 2)}
    return out


def shot_table(results: list[tuple[Case, Prediction]]) -> dict[Key, dict[str, int]]:
    """Confusion tables of the single shots.

    Navy limit: was the shot a complete penetration, and is its velocity at
    or above the predicted NBL. Holing limit (only where the source says
    whether the plate was holed): was the plate holed, and is the velocity
    at or above the predicted HBL.
    """
    out: dict[Key, dict[str, int]] = {}
    for c, p in results:
        if c.kind != "shot" or p.refused:
            continue
        cell = out.setdefault(_key(c), {
            "n": 0, "agree": 0,
            "complete_pred_complete": 0, "complete_pred_incomplete": 0,
            "incomplete_pred_complete": 0, "incomplete_pred_incomplete": 0,
            "holed_pred_holed": 0, "holed_pred_not": 0,
            "not_holed_pred_holed": 0, "not_holed_pred_not": 0})
        cell["n"] += 1
        cell["agree"] += bool(shot_agrees(c, p))
        obs = "complete" if c.observed == "complete" else "incomplete"
        pre = "complete" if c.measured >= p.nbl else "incomplete"
        cell[f"{obs}_pred_{pre}"] += 1
        if c.observed in ("holed", "not_holed", "complete") and c.dataset == "vickers12":
            obs_h = "not_holed" if c.observed == "not_holed" else "holed"
            pre_h = "holed" if c.measured >= p.hbl else "not"
            cell[f"{obs_h}_pred_{pre_h}"] += 1
    return out


# ------------------------------------- Okun's own printed FACEHARD 8.0 numbers

ROW_KEYS = ("VLTRU", "VLSHAT", "VLSHATMAX", "VLND", "VHTRU", "VHSHAT", "VHSHATMAX", "VHND")
ROW_IDS = ("N1", "N2", "N3", "N4", "H1", "H2", "H3", "H4")

# Printed row of okun_published_facehard80_predictions.csv -> (case in
# okun_published_facehard80_exe_recheck.csv, quantity, input tier).
#   stated    every input that can move the printed quantity is in Okun's text
#   inferred  an input is not in the text; the recheck file says which
# Row 10 is a derived Q estimate, not a program output.
PRINTED_ROWS: dict[int, tuple[str, str, str]] = {
    0: ("vh_a10_us19_mk21mod3", "HBL", "stated"),
    1: ("vh_a10_us19_mk21mod3", "NBL", "stated"),
    2: ("vh_a10_us20_mk21mod5", "HBL", "stated"),
    3: ("vh_a10_us20_mk21mod5", "NBL", "stated"),
    4: ("vh_a20_us20_mk21mod5", "NBL", "inferred"),
    5: ("vh_a20_us19_mk21mod3", "NBL", "inferred"),
    6: ("vh_a10_gb16_15in", "HBL", "stated"),
    7: ("vh_a10_gb16_15in", "NBL", "stated"),
    8: ("vh_a14_gb16_15in", "HBL", "stated"),
    9: ("vh_a14_gb16_15in", "NBL", "stated"),
    11: ("hood_7in_gb9_back3_cement", "VR", "inferred"),
    12: ("hood_7in_gb9_back3_cement", "DEFLECTION", "inferred"),
    13: ("hood_whatif_6in_plate", "DEFLECTION", "inferred"),
    14: ("hood_whatif_6in_plate", "VR", "inferred"),
    15: ("hood_s1_7in_21p8_back3_cement", "VR", "inferred"),
    16: ("hood_s1_7in_21p8_back3_cement", "EXIT", "inferred"),
    17: ("hood_s2_12in_49_back3_cement", "HBL", "inferred"),
    18: ("hood_s4_7in_49_back3_cement", "VR", "inferred"),
    19: ("hood_s4_7in_49_back3_cement", "DEFLECTION", "inferred"),
}


def _half_up(x: float, places: int) -> float:
    scale = 10**places
    return math.floor(scale * x + 0.5) / scale


def recheck_port(r: dict[str, str]) -> dict[str, object]:
    """The port's answer to one row of the EXE recheck file, formatted the
    way FACEHD80 prints it (whole ft/sec; exit angle to two places)."""
    extra: dict[str, object] = {}
    if float(r["backing_cement_in"]) > 0:
        extra["backing_cement_in"] = float(r["backing_cement_in"])
    if float(r["backing_metal_in"]) > 0:
        extra["backing_metal_total_in"] = float(r["backing_metal_in"])
        extra["backing_metal_type"] = int(r["backing_metal_type"])
        extra["backing_num_plates"] = int(r["backing_plates"])
    if r["q_override"]:
        extra["user_q_override"] = float(r["q_override"])
    if r["qdam_override"]:
        extra["user_qdam_override"] = float(r["qdam_override"])
    t, d = float(r["plate_thickness_in"]), float(r["diameter_in"])
    wb, vs, ob = float(r["body_weight_lb"]), float(r["striking_velocity_fps"]), \
        float(r["obliquity_deg"])
    armor = int(r["armor_selection"])
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=armor, nation=int(r["nation_selection"]),
        projectile_index=int(r["projectile_selection"]), plate_thickness_in=t,
        diameter_in=d, weight_lb=float(r["total_weight_lb"]), obliquity_deg=ob,
        body_weight_lb=wb, striking_velocity_fps=vs, **extra))
    im = out.intermediates
    dmg = compute_facehard_damage(
        im, DamageInputs(vs_fps=vs, ob_deg=ob, plate_thickness_in=t, diameter_in=d,
                         body_weight_lb=wb, armor=out.armor_params, armor_idx=armor,
                         proj=out.projectile), out.markers)
    res: dict[str, object] = {rid: int(im[k]) for rid, k in zip(ROW_IDS, ROW_KEYS, strict=True)}
    res["NBL"] = int(out.vlmt_nbl_fps)
    res["HBL"] = int(out.vhol_hbl_fps)
    res["EXIT"] = None if dmg.ex_deg < 0 else _half_up(dmg.ex_deg, 2)
    res["VR"] = None if dmg.vr_fps < 0 else int(dmg.vr_fps)
    res["DEFLECTION"] = (None if dmg.ex_deg < 0
                         else round(ob - _half_up(dmg.ex_deg, 2), 2))
    return res


def recheck_exe(r: dict[str, str]) -> dict[str, object]:
    """What FACEHD80.EXE printed for one row of the recheck file."""
    res: dict[str, object] = {rid: int(r[f"exe_{rid}_fps"]) for rid in ROW_IDS}
    res["NBL"] = int(r["exe_dispatched_NBL_fps"])
    res["HBL"] = int(r["exe_dispatched_HBL_fps"])
    ex = r["exe_exit_angle_deg"]
    res["EXIT"] = None if ex == "NOT DEFINED" else float(ex)
    vr = r["exe_remaining_velocity_fps"]
    res["VR"] = int(vr) if vr.isdigit() else None
    res["DEFLECTION"] = (None if res["EXIT"] is None
                         else round(float(r["obliquity_deg"]) - res["EXIT"], 2))
    return res


def printed_comparison() -> list[dict[str, object]]:
    """Okun's printed number, FACEHD80.EXE's and the port's, row by row."""
    printed = load("okun_published_facehard80_predictions.csv")
    recheck = {r["case_id"]: r for r in load("okun_published_facehard80_exe_recheck.csv")}
    out = []
    for row, (case_id, quantity, tier) in PRINTED_ROWS.items():
        p = float(printed[row]["predicted_value_as_printed"])
        exe = recheck_exe(recheck[case_id])[quantity]
        port = recheck_port(recheck[case_id])[quantity]
        diff = None if port is None else round(port - p, 2)
        tol = 1.0 if quantity in ("NBL", "HBL", "VR") else 0.005
        if diff is None:
            status = "not defined"
        elif diff == 0:
            status = "exact"
        elif abs(diff) <= tol:
            status = "within 1 ft/sec"
        else:
            status = "NOT REPRODUCED"
        out.append({"row": row, "case_id": case_id, "quantity": quantity, "tier": tier,
                    "printed": p, "exe": exe, "port": port, "diff": diff, "status": status})
    return out


# ------------------------------- apShellVsArmor: FACEHARD 6.8 rows (soft check)

# Harveyized nickel-steel is armor menu entry 4. Okun's labels say only
# 'AP Shell' / 'APC Shell'; the US menu has two pre-1910 pairs and both are run:
#   3 / 4   A/N Steel AP Shot/Shell, and its soft-capped APC form (1890-1910)
#   5 / 6   Midvale tough-steel AP, and its soft-capped APC form (1895-1910)
APSHELL_PAIRS: dict[str, tuple[int, int]] = {"US 3 / 4": (3, 4), "US 5 / 6": (5, 6)}

_WEIGHTS_RE = (
    re.compile(r"Total [Ww]eight (\d+) lb\.? (?:and|&) (?:Capped )?(?:Projectile )?"
               r"[Bb]ody [Ww]eight ~?([\d.]+)"),
    re.compile(r"\((?:Weight )?(\d+) lb\.?\)\.? \(?Assume [Bb]ody (?:[Ww]eight|Wt\.) "
               r"(?:of )?([\d.]+) lb"),
)


def apshell_weights(row: dict[str, str]) -> tuple[float, float] | None:
    """(total, capped body) weight printed with the formula table, if any."""
    text = (row["formula_table_caption_as_printed"] + " "
            + row["formula_preamble_as_printed"])
    for rx in _WEIGHTS_RE:
        m = rx.search(text)
        if m:
            return float(m.group(1)), float(m.group(2).rstrip("."))
    return None


def apshell_soft_rows() -> list[dict[str, object]]:
    """Port (FACEHARD 8.0) beside Okun's printed FACEHARD 6.8 rows.

    Only Harvey tables whose caption or preamble prints the weights, and
    only the plain 'AP Shell' / 'APC Shell' rows (the modified-face-thickness
    variants are left out). Correspondence used, by the wording of the two
    programs' labels:

        AP Shell, "Shatter only"          H3 / N3  (shatter, no other damage)
        AP Shell, "Shatter + Max damage"  H2 / N2  (shatter and all other damage)
        APC Shell, "No shatter assumed"   H1 / N1

    The uncapped shell is entered with no body weight (WB = WT), the capped
    one with the printed body weight. The striking velocity given to the
    port is the printed NBL; the eight rows do not depend on it.
    """
    out: list[dict[str, object]] = []
    for i, r in enumerate(load("okun_apshell_formula_predictions.csv")):
        if r["program"] != "FACEHARD 6.8" or not r["armor_group_as_printed"].startswith("Harvey"):
            continue
        case = r["facehard_case"]
        if case.startswith("uncapped (AP) - shatter only"):
            rows, capped = ("H3", "N3"), False
        elif case.startswith("uncapped (AP) - shatter + max"):
            rows, capped = ("H2", "N2"), False
        elif case.startswith("capped (APC)"):
            rows, capped = ("H1", "N1"), True
        else:
            continue
        w = apshell_weights(r)
        if w is None or not r["HBL_fps"] or not r["NBL_fps"]:
            continue
        t_text = r["assumed_plate_thickness_in_as_stated"]
        if t_text.startswith("~"):
            continue
        wt, wb = w
        t, d = float(t_text), float(r["projectile_diameter_in_from_facehard_label"])
        ob = float(r["obliquity_deg_from_normal"])
        entry: dict[str, object] = {
            "row": i, "table": int(r["formula_table_no"]), "case": case, "t": t, "d": d,
            "wt": wt, "wb": wb if capped else None, "ob": ob,
            "printed_HBL": int(r["HBL_fps"]), "printed_NBL": int(r["NBL_fps"]),
            "flags": r["flags"]}
        for name, (uncapped_proj, capped_proj) in APSHELL_PAIRS.items():
            try:
                o = compute_facehard_nbl_hbl(FacehardInputs(
                    armor=4, nation=US, projectile_index=capped_proj if capped else uncapped_proj,
                    plate_thickness_in=t, diameter_in=d, weight_lb=wt, obliquity_deg=ob,
                    body_weight_lb=wb if capped else None,
                    striking_velocity_fps=float(r["NBL_fps"])))
            except ValueError as exc:
                entry[name] = f"refused: {exc}"
                continue
            im = o.intermediates
            val = dict(zip(ROW_IDS, (int(im[k]) for k in ROW_KEYS), strict=True))
            entry[name] = (val[rows[0]], val[rows[1]])
        out.append(entry)
    return out
