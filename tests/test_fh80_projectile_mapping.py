"""Guard on the registry -> FACEHARD projectile-class mapping (data/guns/*.yaml).

A shell record may carry `fh80_nation_index` / `fh80_projectile_index`; the GUI
hands them straight to the FACEHARD kernel.  The only place where Okun's
program says WHICH shells a projectile index stands for is the text of its
projectile menus (ported byte-for-byte in `projectile_menu.py`).  An audit
found the index wrong in 35 of the 53 gun files - in 37 shells it merely
repeated the nation index - so every shipped mapping is checked here against
the menu text and the projectile parameter table:

  * the nation index is the gun's nation and the pair exists in the menu;
  * HE / HC / AAC rounds are unmapped (base-fuzed shells whose type the menu
    names are allow-listed with the menu text);
  * the cap kind of the class (APCAP) agrees with the shell's `cap_type`;
  * where the menu names a calibre, a Mark / Type / shell length or a Mod,
    the shell agrees - and a US shell that names no Mod sits in the class
    holding the latest Mods the menu lists for its Mark;
  * the projectile index does not merely repeat the nation index;
  * the shell's notes quote the menu text of its class and say whether the
    menu names the shell or only its class; an unmapped AP-type shell says why.

The exception tables below are part of the record: each entry states the
disagreement it covers, and an entry that is no longer needed fails the suite.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pytest

from alpheidae.calc.facehard import projectile_menu as pm
from alpheidae.calc.facehard.projectile_data import get_projectile
from alpheidae.data.loader import load_guns
from alpheidae.data.models import CapType, Gun, Shell, ShellType

GUN_DIR = Path(__file__).resolve().parents[1] / "data" / "guns"

# Registry nation code -> nation name as printed by SUB PROJNATION
# (FH80SBM1.BAS:1120-1127); the index comes from the ported menu.
_REGISTRY_NATION = {
    "US": "UNITED STATES", "UK": "GREAT BRITAIN", "DE": "GERMANY", "FR": "FRANCE",
    "IT": "ITALY", "JP": "JAPAN", "AH": "AUSTRO-HUNGARY", "RU": "RUSSIA",
}
_NATION_INDEX = {name: index for index, name in pm.NATION_NAMES.items()}
# Two-letter code used for a class in the shell notes ("GB #16").
_CODE = {1: "US", 2: "GB", 3: "DE", 4: "FR", 5: "IT", 6: "JP", 7: "AH", 8: "RU"}

_UNARMOURED_TYPES = (ShellType.HE, ShellType.HC, ShellType.AAC)


def _load() -> list[tuple[Gun, Shell]]:
    issues: list = []
    guns = load_guns(GUN_DIR, issues)
    assert not issues, f"gun registry does not load cleanly: {issues}"
    return [(gun, shell) for gun in sorted(guns.values(), key=lambda g: g.id) for shell in gun.shells]


_PAIRS = _load()
_BY_ID = {shell.id: (gun, shell) for gun, shell in _PAIRS}
_MAPPED = [(gun, shell) for gun, shell in _PAIRS if shell.fh80_projectile_index is not None]


def _ids(pairs: list[tuple[Gun, Shell]]) -> list[str]:
    return [f"{gun.id}/{shell.id}" for gun, shell in pairs]


def _key(shell: Shell) -> tuple[int, int]:
    return (shell.fh80_nation_index, shell.fh80_projectile_index)


# ---------------------------------------------------------------------------
# What the menus name: calibre, designation, Mods
# ---------------------------------------------------------------------------

_IN_TOL = 0.06   # inches: 16.1-in menu text vs a 16.14-in bore
_CM_TOL = 0.15   # centimetres: German "15cm" guns are 14.91 cm, Italian "38cm" 38.1 cm
# The Japanese menu uses nominal centimetres: its own entries 5 and 6 equate
# "36cm" with 14-in (35.56 cm), and "20" covers the 20 cm and 20.3 cm guns.
_JP_TOL = 0.45


@dataclass(frozen=True)
class _Rule:
    """One clause of a menu entry: `quote` is the exact text it is read from."""

    quote: str
    calibres: tuple[float, ...] = ()          # discrete calibres named
    span: tuple[float, float] | None = None   # or a named range (inclusive)
    unit: str = "in"                          # "in" -> gun.caliber_in, "cm" -> gun.caliber_mm / 10
    tol: float | None = None
    names: tuple[str, ...] = ()               # designations named for that calibre
    mods: tuple[int, ...] = ()                # U.S. only: Mods of the Mark that the clause covers

    def admits_calibre(self, gun: Gun) -> bool:
        if not self.calibres and self.span is None:
            return True                       # the clause names no calibre
        value = gun.caliber_in if self.unit == "in" else gun.caliber_mm / 10.0
        tol = self.tol if self.tol is not None else (_IN_TOL if self.unit == "in" else _CM_TOL)
        if self.span is not None:
            return self.span[0] - tol <= value <= self.span[1] + tol
        return any(abs(value - c) <= tol for c in self.calibres)


def _r(quote: str, *calibres: float, **kw) -> _Rule:
    kw["names"] = tuple(kw.get("names", ()))
    kw["mods"] = tuple(kw.get("mods", ()))
    return _Rule(quote, tuple(float(c) for c in calibres), **kw)


_L32_36 = ("L/3.2", "L/3.3", "L/3.4", "L/3.5", "L/3.6")

#: (nation, index) -> clauses of the menu entry that name a calibre and/or a
#: designation.  Every entry whose text names a calibre is either here or in
#: `_OPEN_CLASSES` (test_every_menu_entry_naming_a_calibre_has_a_rule).
_NAMED: dict[tuple[int, int], tuple[_Rule, ...]] = {
    # --- United States (FH80SBM2.BAS:1337-1359) ---
    (1, 7): (_r("Base-fuzed 7/12/14-in 'Bombardment'", 7, 12, 14),),
    (1, 14): (_r("6-in Mk 27-1-6", 6, names=["Mk 27"], mods=range(1, 7)),),
    (1, 15): (_r("8-in Mk 15-1", 8, names=["Mk 15"], mods=[1]),),
    (1, 16): (
        _r("3-in Mk 29-1/30-1", 3, names=["Mk 29", "Mk 30"], mods=[1]),
        _r("8-in Mk 19-1-3 (to 1941) & ACD Mk 20-1", 8, names=["Mk 19"], mods=[1, 2, 3]),
        _r("8-in Mk 19-1-3 (to 1941) & ACD Mk 20-1", 8, names=["Mk 20"], mods=[1]),
    ),
    (1, 17): (_r("8-in Mk 19-4-6", 8, names=["Mk 19"], mods=[4, 5, 6]),),
    (1, 18): (
        _r("6-in Mk 35-1-8", 6, names=["Mk 35"], mods=range(1, 9)),
        _r("16-in Mk 8-1-5", 16, names=["Mk 8"], mods=range(1, 6)),
    ),
    (1, 19): (
        _r("8-in Mk 21-1-4", 8, names=["Mk 21"], mods=[1, 2, 3, 4]),
        _r("14-in Mk 16-1-6 (to 1943) & ACD Mk 20-1", 14, names=["Mk 16"], mods=range(1, 7)),
        _r("14-in Mk 16-1-6 (to 1943) & ACD Mk 20-1", 14, names=["Mk 20"], mods=[1]),
        _r("16-in Mk 5-1-4 (to 1944) & Mk 5-6", 16, names=["Mk 5"], mods=[1, 2, 3, 4, 6]),
    ),
    (1, 20): (
        _r("3-in Mk 29-2/30-2", 3, names=["Mk 29", "Mk 30"], mods=[2]),
        _r("6-in Mk 35-9-11", 6, names=["Mk 35"], mods=[9, 10, 11]),
        _r("8-in Mk 21-5", 8, names=["Mk 21"], mods=[5]),
        _r("12-in Mk 18-1", 12, names=["Mk 18"], mods=[1]),
        _r("14-in Mk 16-7-11", 14, names=["Mk 16"], mods=range(7, 12)),
        _r("16-in Mk 5-5 & Mk 8-6-8", 16, names=["Mk 5"], mods=[5]),
        _r("16-in Mk 5-5 & Mk 8-6-8", 16, names=["Mk 8"], mods=[6, 7, 8]),
    ),
    # --- Great Britain (FH80SBM1.BAS:681-698) ---
    (2, 5): (_r("6 to 12-in", span=(6, 12)),),
    (2, 6): (_r("6 to 13.5-in(Light)", span=(6, 13.5)),),
    (2, 7): (_r("13.5(Hvy), 14, 15 & 18-in", 13.5, 14, 15, 18),),
    (2, 8): (_r("12-in Mk 7A", 12, names=["Mk 7A"]),),
    (2, 9): (_r("13.5(Heavy)/14/15-in Mark 5A GREEN BOY", 13.5, 14, 15, names=["Mk 5A", "GREEN BOY"]),),
    (2, 10): (_r("15-in Mark 5A", 15, names=["Mk 5A"]),),
    (2, 12): (_r("8-in Mark 1B & 4B", 8, names=["Mk 1B", "Mk 4B"]),),
    (2, 13): (_r("9.2-in GREEN BOY", 9.2, names=["GREEN BOY"]),),
    (2, 14): (_r("9.2-in Mark 12A", 9.2, names=["Mk 12A"]),),
    (2, 15): (_r("16-in Mark 1B", 16, names=["Mk 1B"]),),
    (2, 16): (
        _r("14-in Mark 1B/8B", 14, names=["Mk 1B", "Mk 8B"]),
        _r("15-in Mark 13A/non-Cardonald 17B/22B", 15, names=["Mk 13A", "Mk 17B", "Mk 22B"]),
        _r("16-in Mark 2B", 16, names=["Mk 2B"]),
    ),
    (2, 17): (_r("15-in Mk 17B", 15, names=["Mk 17B"]),),
    # --- Germany (FH80SBM1.BAS:848-865) ---
    (3, 7): (_r("17cm (174mm) L/3", 17.4, unit="cm"),),
    (3, 8): (_r("28.3-38cm L/3.2-3.6", span=(28.3, 38), unit="cm", names=_L32_36),),
    (3, 9): (_r("15-28.3cm", span=(15, 28.3), unit="cm"),),
    (3, 10): (_r("38cm & Projected 40.6cm L/4.6", 38, 40.6, unit="cm", names=["L/4.6"]),),
    (3, 11): (_r("15cm L/3.7", 15, unit="cm", names=["L/3.7"]),),
    (3, 12): (_r("28.3cm L/3.7", 28.3, unit="cm", names=["L/3.7"]),),
    (3, 13): (
        _r("20.3cm L/4.4", 20.3, unit="cm", names=["L/4.4"]),
        _r("30.5cm L/4.4", 30.5, unit="cm", names=["L/4.4"]),
        _r("15cm L/4.6", 15, unit="cm", names=["L/4.6"]),
    ),
    (3, 14): (_r("28.3cm L/4.4", 28.3, unit="cm", names=["L/4.4"]),),
    (3, 15): (_r("38cm L/4.4", 38, unit="cm", names=["L/4.4"]),),
    (3, 16): (
        _r("40.6cm L/4.4", 40.6, unit="cm", names=["L/4.4"]),
        _r("Projected 45.7cm & 50.8cm", 45.7, 50.8, unit="cm"),
    ),
    (3, 17): (_r("(21/28.3/38/40.6cm)", 21, 28.3, 38, 40.6, unit="cm"),),
    (3, 18): (_r("53cm", 53, unit="cm"),),
    # --- France (FH80SBM1.BAS:819-827) ---
    (4, 7): (_r("33cm APC", 33, unit="cm"),),
    (4, 8): (_r("38cm APC (original French 1940)", 38, unit="cm"),),
    (4, 9): (_r("38cm APC (US Crucible Steel AP Mk 1 1943)", 38, unit="cm"),),
    # --- Italy (FH80SBM1.BAS:901-912) ---
    (5, 6): (_r("6-12-in", span=(6, 12)),),
    (5, 7): (_r("15-in", 15),),
    (5, 8): (_r("12-in", 12),),
    (5, 9): (_r("15-in", 15),),
    (5, 12): (_r("15-38cm", span=(15, 38), unit="cm"),),
    # --- Japan (FH80SBM1.BAS:926-935) ---
    (6, 5): (_r("14/16.1-in(36/41cm)", 14, 16.1),),
    (6, 6): (_r("14-in (36cm)", 14),),
    (6, 7): (_r("36/41cm", 36, 41, unit="cm", tol=_JP_TOL),),
    (6, 8): (_r("20 (1928-45), 36, & 41cm Mk 6/Type 88", 20, 36, 41, unit="cm", tol=_JP_TOL,
                names=["Type 88", "Mk 6"]),),
    (6, 9): (_r("30.5 & 51cm (Proposed) & 36, 41, & 46cm Type 91/1", 30.5, 51, 36, 41, 46,
                unit="cm", tol=_JP_TOL, names=["Type 91"]),),
    (6, 10): (_r("15.5 & 20.3cm uncapped Type 91", 15.5, 20.3, unit="cm", names=["Type 91"]),),
}

#: Entries whose text mentions a calibre without restricting the class to it;
#: the calibre belongs to an exception or to one member of an open family.
_OPEN_CLASSES: dict[tuple[int, int], str] = {
    (1, 8): "Ave. Navy 1911-23 APC except Navy Midvale 8-in Mk 11 (1911) & 'Midvale 1916'",
    (1, 9): "Navy Midvale 8-in Mk 11 (1911) & all Navy 'Midvale Unbreakable 1916' APC",
    (1, 13): "** EXCEPT 6-in Mark 27 and 8-in Mark 15 Special Common **",
}

#: Shells an entry excludes by name.
_EXCLUDED: dict[tuple[int, int], tuple[_Rule, ...]] = {
    (1, 8): (_r("except Navy Midvale 8-in Mk 11", 8, names=["Mk 11"]),),
    (1, 13): (
        _r("EXCEPT 6-in Mark 27", 6, names=["Mk 27"]),
        _r("8-in Mark 15 Special Common", 8, names=["Mk 15"]),
    ),
}

_SHELL_WORD = r"apcbc|apc|ap|sapbc|sapc|sap|cpbc|cpc|cp|hc|he|common"
_MARK_RE = re.compile(rf"(?i)(?<![a-z])(?:{_SHELL_WORD})_mk_?(\d+|[ivx]+)([a-z]?)(?![a-z0-9])")
_LENGTH_RE = re.compile(r"(?i)(?<![a-z0-9])l(\d)(\d)(?![0-9])")
_TYPE_RE = re.compile(r"(?i)(?<![a-z])(?:type|t)_?(\d{2})(?![0-9])")
_MOD_RE = re.compile(r"(?i)mod_?(\d+)")
_ROMAN = {"i": 1, "v": 5, "x": 10}


def _roman(text: str) -> int:
    values = [_ROMAN[c] for c in text.lower()]
    return sum(-v if i + 1 < len(values) and v < values[i + 1] else v for i, v in enumerate(values))


def _designations(shell: Shell) -> set[str]:
    """Designations carried by a shell id: the Mark that follows the shell-type
    word ("..._ap_mk16", "APC_MkXVIIB" - not the gun's Mark, which follows the
    calibre), a German shell length ("_L44_" = L/4.4), a Japanese Type
    ("t91", "Type91") and the GREEN BOY family name."""
    found: set[str] = set()
    for number, letter in _MARK_RE.findall(shell.id):
        value = int(number) if number.isdigit() else _roman(number)
        found.add(f"Mk {value}{letter.upper()}")
    for whole, tenth in _LENGTH_RE.findall(shell.id):
        found.add(f"L/{whole}.{tenth}")
    for year in _TYPE_RE.findall(shell.id):
        found.add(f"Type {year}")
    if "greenboy" in shell.id.lower():
        found.add("GREEN BOY")
    return found


def _same_designation(found: str, named: str) -> bool:
    """Equal, or the same Mark number where only one side gives the letter
    (registry "Mk II" vs the menu's "Mark 2B")."""
    if found == named:
        return True
    a = re.fullmatch(r"Mk (\d+)([A-Z]?)", found)
    b = re.fullmatch(r"Mk (\d+)([A-Z]?)", named)
    return bool(a and b and a.group(1) == b.group(1) and not (a.group(2) and b.group(2)))


def _names_shell(rule: _Rule, gun: Gun, shell: Shell) -> bool:
    return rule.admits_calibre(gun) and any(
        _same_designation(f, n) for f in _designations(shell) for n in rule.names
    )


# ---------------------------------------------------------------------------
# Exception tables (each entry must still be needed)
# ---------------------------------------------------------------------------

#: A projectile index equal to the nation index is how the audited defect
#: looked.  A legitimate coincidence goes here, with the menu text of the class:
#:   shell id -> one-line menu label of its (nation, index).
_INDEX_EQUALS_NATION_ALLOWED: dict[str, str] = {}

#: HE-typed shells that are mapped: base-fuzed shells whose type the menu names.
#:   shell id -> ((nation, index), menu text naming the type)
_BASE_FUZED_HE_NAMED_BY_MENU: dict[str, tuple[tuple[int, int], str]] = {
    "DE_HE_L44_15cm_C25_base": ((3, 9), "(Spgr.m.Bdz.u.Hb.)"),
    "DE_HE_L45_15cm_C28_base": ((3, 9), "(Spgr.m.Bdz.u.Hb.)"),
    "DE_HE_L47_base_8in": ((3, 9), "(Spgr.m.Bdz.u.Hb.)"),
}

#: Cap kinds of FACEHARD (APCAP, FH80SBM1.BAS:77-84) that each registry
#: `cap_type` may stand for.  The registry has three values only: `soft` is
#: used both for a soft AP cap (APCAP = 1) and for a shell with no AP cap but
#: a hood or ballistic cap (APCAP = -1); `none` likewise covers a hooded shell.
_APCAP_OF_CAP_TYPE = {
    CapType.HARD: {2, 3},   # hard cap; small/thin hard or 'tough' cap
    CapType.SOFT: {1, -1},
    CapType.NONE: {0, -1},
}
#: Japanese class 10 is coded APCAP = 2 although the shell is, in the menu's
#: words, "uncapped ... with Cap Head" (CAPHD = 1, FH80SBM2.BAS:344-353).
_CAP_TYPES_OF_UNCAPPED_WITH_CAP_HEAD = {CapType.NONE, CapType.SOFT}

#: Registry cap_type that contradicts the class the shell is mapped to; the
#: mapping rests on the menu and the cited source, the record is unresolved.
#:   shell id -> ((nation, index), reason)
_CAP_EXCEPTIONS: dict[str, tuple[tuple[int, int], str]] = {
    "US_AP_Mk15_12in": ((1, 9), "record: hard; Okun's 'Midvale Unbreakable 1916' class is soft-capped "
                                "(APCAP = 1, FH80SBM1.BAS:140)"),
    "UK_SAPC_Mk8_8in": ((2, 12), "record: soft; the menu names this shell and its class has a hard AP cap "
                                 "(APCAP = 2, FH80SBM1.BAS:222)"),
    "UK_CPBC_MkXXVB": ((2, 11), "record: hard / APCBC; a CPBC has no AP cap and the class is hooded "
                                "(APCAP = -1, FH80SBM1.BAS:219)"),
    "FR_OPF_M1927_8in": ((4, 6), "record: hard / APC; NavWeaps says the 123.1 kg shell (SAPBC M1924) had no "
                                 "armor cap, which is French class 6 (APCAP = -1, FH80SBM1.BAS:316, 492-495)"),
}

#: The shell id carries a designation other than the one the menu names for
#: its calibre.   shell id -> ((nation, index), reason)
_DESIGNATION_DIFFERS: dict[str, tuple[tuple[int, int], str]] = {
    "BR_14in_apc_mk7b": ((2, 16), "registry 'Mk VIIB'; the menu says \"14-in Mark 1B/8B (KING GEORGE V Cl.)\" "
                                  "and identifies the shell by its ship class"),
    "UK_SAPC_Mk8_8in": ((2, 12), "the 'Mk8' of the id is the gun's Mark (8-in/50 Mk VIII); the shell is the "
                                 "SAPC Mark IB"),
    "DE_APC_L38_15cm_C28": ((3, 11), "L/3,8 shell of the SK C/28; the menu names L/3.7 and adds "
                                     "\"All German Navy 15cm guns 1925-45\""),
}

#: The menu names a designation for the shell's calibre but the id carries
#: none.   shell id -> ((nation, index), reason)
_DESIGNATION_NOT_IN_ID: dict[str, tuple[tuple[int, int], str]] = {}


def _excepted(table: dict[str, tuple[tuple[int, int], str]], shell: Shell) -> bool:
    return shell.id in table and table[shell.id][0] == _key(shell)


# ---------------------------------------------------------------------------
# The checks (pure functions, so that they can be shown to reject bad mappings)
# ---------------------------------------------------------------------------


def _is_base_fuzed(shell: Shell) -> bool:
    """German base fuze: Bodenzuender, "Bdz" in the registry's fuze field."""
    return (shell.fuze or "").lower().startswith("bdz")


def _index_problems(gun: Gun, shell: Shell) -> list[str]:
    nation, index = shell.fh80_nation_index, shell.fh80_projectile_index
    expected = _NATION_INDEX[_REGISTRY_NATION[gun.nation]]
    if nation is None:
        return ["projectile index set without a nation index"] if index is not None else []
    if nation != expected:
        return [f"nation index {nation} is not the gun's nation ({gun.nation} = {expected})"]
    if index is not None and (nation, index) not in pm.PROJECTILE_MENU:
        return [f"({nation}, {index}) is not an entry of the {pm.nation_name(nation)} menu"]
    return []


def _type_problems(gun: Gun, shell: Shell) -> list[str]:
    if shell.type not in _UNARMOURED_TYPES:
        return []
    if shell.fh80_nation_index is None and shell.fh80_projectile_index is None:
        return []
    allowed = _BASE_FUZED_HE_NAMED_BY_MENU.get(shell.id)
    if allowed and allowed[0] == _key(shell) and _is_base_fuzed(shell):
        return []
    return [f"HE/HC/AAC round ({shell.type.value}) carries a FACEHARD class"]


def _cap_problems(gun: Gun, shell: Shell, *, exceptions: bool = True) -> list[str]:
    if exceptions and _excepted(_CAP_EXCEPTIONS, shell):
        return []
    proj = get_projectile(*_key(shell))
    if proj.caphd == 1:
        ok = shell.cap_type in _CAP_TYPES_OF_UNCAPPED_WITH_CAP_HEAD
    else:
        ok = proj.apcap in _APCAP_OF_CAP_TYPE[shell.cap_type]
    return [] if ok else [f"cap: cap_type {shell.cap_type.value!r} vs class APCAP = {proj.apcap}"]


def _calibre_problems(gun: Gun, shell: Shell) -> list[str]:
    key = _key(shell)
    problems = []
    rules = _NAMED.get(key)
    if rules and not any(r.admits_calibre(gun) for r in rules):
        named = "; ".join(dict.fromkeys(r.quote for r in rules))
        problems.append(f"calibre: the menu entry names {named!r}, not a {gun.caliber_mm:g} mm gun")
    for rule in _EXCLUDED.get(key, ()):
        if _names_shell(rule, gun, shell):
            problems.append(f"calibre: the menu entry excludes this shell ({rule.quote!r})")
    return problems


def _designation_problems(gun: Gun, shell: Shell, *, exceptions: bool = True) -> list[str]:
    rules = [r for r in _NAMED.get(_key(shell), ()) if r.admits_calibre(gun) and r.names]
    if not rules:
        return []
    named = sorted({n for r in rules for n in r.names})
    found = _designations(shell)
    if not found:
        if exceptions and _excepted(_DESIGNATION_NOT_IN_ID, shell):
            return []
        return [f"designation: the menu names {named} for this calibre; the shell id carries none"]
    if any(_same_designation(f, n) for f in found for n in named):
        return []
    if exceptions and _excepted(_DESIGNATION_DIFFERS, shell):
        return []
    return [f"designation: the menu names {named} for this calibre; the shell id says {sorted(found)}"]


def _mod_problems(gun: Gun, shell: Shell) -> list[str]:
    """U.S. Marks split over two classes by Mod: a shell that names a Mod must
    sit in the class listing it; one that names none sits in the class that
    holds the latest Mod the menu lists for the Mark."""
    nation, index = _key(shell)
    mods_by_class: dict[int, set[int]] = {}
    for (n, i), rules in _NAMED.items():
        if n != nation:
            continue
        for rule in rules:
            if rule.mods and _names_shell(rule, gun, shell):
                mods_by_class.setdefault(i, set()).update(rule.mods)
    if index not in mods_by_class:
        return []
    stated = _MOD_RE.search(shell.id)
    if stated:
        mod = int(stated.group(1))
        if mod in mods_by_class[index]:
            return []
        home = sorted(i for i, mods in mods_by_class.items() if mod in mods)
        return [f"Mod: the id says Mod {mod}; the menu lists it under class {home or 'none'}"]
    latest = max(max(mods) for mods in mods_by_class.values())
    default = next(i for i, mods in mods_by_class.items() if latest in mods)
    if index == default:
        return []
    return [f"Mod: no Mod stated, so the default is class {default} (latest Mods); mapped to {index}"]


def _coincidence_problems(gun: Gun, shell: Shell) -> list[str]:
    nation, index = _key(shell)
    if index != nation or shell.id in _INDEX_EQUALS_NATION_ALLOWED:
        return []
    return [f"projectile index equals the nation index ({nation}) and is not in the allow-list"]


def _problems(gun: Gun, shell: Shell) -> list[str]:
    problems = _index_problems(gun, shell) + _type_problems(gun, shell)
    if problems or shell.fh80_projectile_index is None:
        return problems
    return (
        _cap_problems(gun, shell)
        + _calibre_problems(gun, shell)
        + _designation_problems(gun, shell)
        + _mod_problems(gun, shell)
        + _coincidence_problems(gun, shell)
    )


# ---------------------------------------------------------------------------
# The shipped registry
# ---------------------------------------------------------------------------


def test_registry_has_the_expected_shape() -> None:
    assert len({gun.id for gun, _ in _PAIRS}) >= 53
    assert len(_MAPPED) >= 40
    assert {gun.nation for gun, _ in _PAIRS} <= set(_REGISTRY_NATION)
    assert set(_REGISTRY_NATION.values()) == set(pm.NATION_NAMES.values())


@pytest.mark.parametrize(("gun", "shell"), _PAIRS, ids=_ids(_PAIRS))
def test_shipped_mapping_agrees_with_the_bas_menu(gun: Gun, shell: Shell) -> None:
    assert _problems(gun, shell) == []


@pytest.mark.parametrize(("gun", "shell"), _PAIRS, ids=_ids(_PAIRS))
def test_he_hc_and_aac_rounds_are_unmapped(gun: Gun, shell: Shell) -> None:
    if shell.type in _UNARMOURED_TYPES and shell.id not in _BASE_FUZED_HE_NAMED_BY_MENU:
        assert shell.fh80_nation_index is None
        assert shell.fh80_projectile_index is None


def test_no_projectile_index_repeats_the_nation_index_by_accident() -> None:
    coincide = {shell.id for _, shell in _MAPPED if shell.fh80_projectile_index == shell.fh80_nation_index}
    assert coincide == set(_INDEX_EQUALS_NATION_ALLOWED)
    for shell_id, text in _INDEX_EQUALS_NATION_ALLOWED.items():
        assert text == pm.menu_label(*_key(_BY_ID[shell_id][1])), shell_id


# ---------------------------------------------------------------------------
# The exception tables stay minimal
# ---------------------------------------------------------------------------


def test_he_allow_list_is_base_fuzed_and_named_by_the_menu() -> None:
    for shell_id, (key, text) in _BASE_FUZED_HE_NAMED_BY_MENU.items():
        gun, shell = _BY_ID[shell_id]
        assert shell.type in _UNARMOURED_TYPES, f"{shell_id}: no longer HE-typed; drop the entry"
        assert _key(shell) == key
        assert text in pm.menu_label(*key)
        assert _is_base_fuzed(shell), f"{shell_id}: fuze {shell.fuze!r}"
        assert _type_problems(gun, shell) == []


@pytest.mark.parametrize("shell_id", sorted(_CAP_EXCEPTIONS))
def test_cap_exception_is_still_needed(shell_id: str) -> None:
    gun, shell = _BY_ID[shell_id]
    assert _key(shell) == _CAP_EXCEPTIONS[shell_id][0]
    assert _cap_problems(gun, shell, exceptions=False), (
        f"{shell_id}: cap_type now agrees with its class - remove the exception and the "
        "'cap_type says' sentence of the shell notes"
    )


@pytest.mark.parametrize("shell_id", sorted(_DESIGNATION_DIFFERS) + sorted(_DESIGNATION_NOT_IN_ID))
def test_designation_exception_is_still_needed(shell_id: str) -> None:
    gun, shell = _BY_ID[shell_id]
    table = _DESIGNATION_DIFFERS if shell_id in _DESIGNATION_DIFFERS else _DESIGNATION_NOT_IN_ID
    assert _key(shell) == table[shell_id][0]
    problems = _designation_problems(gun, shell, exceptions=False)
    assert problems, f"{shell_id}: the exception is no longer needed"
    assert ("carries none" in problems[0]) == (shell_id in _DESIGNATION_NOT_IN_ID)


@pytest.mark.parametrize(("gun", "shell"), _PAIRS, ids=_ids(_PAIRS))
def test_cap_disagreements_are_stated_in_the_shell_notes(gun: Gun, shell: Shell) -> None:
    stated = "cap_type says" in (shell.notes or "")
    assert stated == (shell.id in _CAP_EXCEPTIONS)


# ---------------------------------------------------------------------------
# The rule table is anchored in the menu text
# ---------------------------------------------------------------------------

_ALL_RULES = [(key, rule) for table in (_NAMED, _EXCLUDED) for key, rules in table.items() for rule in rules]
_CALIBRE_IN_TEXT = re.compile(r"\d-in|\d ?cm|\d ?mm")
_US_MOD_CLAUSE = re.compile(r"(?:Mk |/)(\d+)-(\d+)(?:-(\d+))?")


def _number(value: float) -> str:
    return f"{value:g}"


@pytest.mark.parametrize(("key", "rule"), _ALL_RULES, ids=[f"{k}:{r.quote}" for k, r in _ALL_RULES])
def test_rule_is_read_from_the_menu_text(key: tuple[int, int], rule: _Rule) -> None:
    assert rule.quote in pm.menu_label(*key)
    unit = "-in" if rule.unit == "in" else "cm"
    if rule.calibres or rule.span:
        assert unit in rule.quote or "mm" in rule.quote
    for value in rule.calibres + (rule.span or ()):
        assert _number(value) in rule.quote or _number(value * 10) + "mm" in rule.quote
    lengths = [float(x) for pair in re.findall(r"L/(\d\.\d)(?:-(\d\.\d))?", rule.quote) for x in pair if x]
    for name in rule.names:
        if name.startswith("L/"):
            assert min(lengths) <= float(name[2:]) <= max(lengths)
        elif name.startswith(("Mk ", "Type ")):
            assert re.search(rf"(?<!\d){re.escape(name.split()[1])}(?!\d)", rule.quote), name
        else:
            assert name in rule.quote
    if rule.mods:
        clauses = {}
        for mark, lo, hi in _US_MOD_CLAUSE.findall(rule.quote):
            clauses.setdefault(f"Mk {mark}", set()).update(range(int(lo), int(hi or lo) + 1))
        for name in rule.names:
            assert clauses[name] == set(rule.mods), (name, clauses)


def test_every_menu_entry_naming_a_calibre_has_a_rule() -> None:
    naming = {key for key in pm.PROJECTILE_MENU if _CALIBRE_IN_TEXT.search(pm.menu_label(*key))}
    assert naming == set(_NAMED) | set(_OPEN_CLASSES)
    assert not set(_NAMED) & set(_OPEN_CLASSES)
    assert set(_EXCLUDED) <= set(_OPEN_CLASSES)
    for key, text in _OPEN_CLASSES.items():
        assert text in pm.menu_label(*key)


def test_designation_parser_reads_the_shell_mark_not_the_gun_mark() -> None:
    def of(shell_id: str) -> set[str]:
        return _designations(_BY_ID[shell_id][1])

    assert of("US_14in_50_mkb_ap_mk16") == {"Mk 16"}
    assert of("US_16in_45_mk5_ap_mk3") == {"Mk 3"}            # gun Mk 5, shell Mk 3
    assert of("BR_15in_42_mk1_apc_mkxviib_6crh") == {"Mk 17B"}
    assert of("BR_16in_45_mk1_apc_mkib") == {"Mk 1B"}
    assert of("UK_APC_MkII_16in") == {"Mk 2"}
    assert of("BR_13_5in_45_mk5_apc_greenboy") == {"GREEN BOY"}
    assert of("DE_305mm_skl50_apc_l34") == {"L/3.4"}          # "skl50" is the gun
    assert of("JP_41cm_45_3yt_t91_apc") == {"Type 91"}
    assert "Type 91" in of("JP_36cm_45_t41_t91_apc")
    assert _same_designation("Mk 2", "Mk 2B")
    assert not _same_designation("Mk 7B", "Mk 1B")
    assert not _same_designation("Mk 17A", "Mk 17B")


# ---------------------------------------------------------------------------
# The guard rejects the mappings the audit found
# ---------------------------------------------------------------------------

#: (shell id, nation, index as committed before the audit, text of the problem)
_AUDITED_DEFECTS = [
    ("US_AP_Mk21_8in", 1, 1, "equals the nation index"),           # US 1 = chilled cast iron
    ("US_AP_Mk21_8in", 1, 1, "cap:"),
    ("DE_APC_L44_8in", 3, 3, "equals the nation index"),
    ("US_14in_50_mkb_ap_mk16", 1, 17, "calibre:"),                 # US 17 = 8-in Mk 19-4-6
    ("US_16in_45_mk5_ap_mk5", 1, 18, "designation:"),              # US 18 = 16-in Mk 8-1-5
    ("US_14in_45_mk1_ap_wwi", 1, 16, "calibre:"),                  # US 16 = 3-in and 8-in Marks
    ("US_AP_Mk15_12in", 1, 2, "cap:"),                             # US 2 = capped cast iron
    ("UK_APC_MkII_16in", 2, 2, "cap:"),                            # GB 2 = uncapped steel AP 1890-1905
    ("UK_SAPC_Mk8_8in", 2, 2, "equals the nation index"),
    ("JP_36cm_45_t41_t91_apc", 6, 8, "designation:"),              # JP 8 = Type 88
    ("JP_AP_T91_8in", 6, 6, "calibre:"),                           # JP 6 = 14-in pre-Jutland APC
    ("IT_APC_152_55_Palla", 5, 5, "cap:"),                         # IT 5 = soft-capped CPC
    ("IT_PALLA_320", 5, 1, "cap:"),
    ("FR_OPF_M1912", 4, 1, "cap:"),
    ("RU_APC_B37", 8, 1, "cap:"),
    ("US_16in_45_mk6_hc_mk13", 1, 7, "HE/HC/AAC"),                 # US 7 = 7/12/14-in 'Bombardment'
    ("UK_HE_Mk8_8in", 2, 2, "HE/HC/AAC"),
    ("US_AP_Mk8", 2, 16, "not the gun's nation"),
    ("US_AP_Mk8", 1, 21, "not an entry"),
]


@pytest.mark.parametrize(("shell_id", "nation", "index", "expected"), _AUDITED_DEFECTS)
def test_guard_rejects_a_mapping_found_by_the_audit(
    shell_id: str, nation: int, index: int, expected: str
) -> None:
    gun, shell = _BY_ID[shell_id]
    bad = shell.model_copy(update={"fh80_nation_index": nation, "fh80_projectile_index": index})
    problems = _problems(gun, bad)
    assert any(expected in p for p in problems), problems


@pytest.mark.parametrize(("gun", "shell"), _MAPPED, ids=_ids(_MAPPED))
def test_guard_rejects_the_nation_index_as_projectile_index(gun: Gun, shell: Shell) -> None:
    """The audited root cause, replayed on every mapped shell."""
    nation = shell.fh80_nation_index
    bad = shell.model_copy(update={"fh80_projectile_index": nation})
    assert _problems(gun, bad), f"({nation}, {nation}) would be accepted for {shell.id}"


def test_us_shell_without_a_mod_sits_in_the_class_of_the_latest_mods() -> None:
    """Decision recorded in the shell notes: the default is the entry holding
    the latest Mods the menu lists for the Mark (16-in Mk 5: Mod 6 is in 19)."""
    # shell id -> (class of the latest Mods = the default, class of the other Mods)
    split_marks = {
        "US_AP_Mk8": (20, 18), "US_16in_45_mk6_ap_mk8": (20, 18), "US_16in_45_mk5_ap_mk5": (19, 20),
        "US_14in_50_mkb_ap_mk16": (20, 19), "US_AP_Mk21_8in": (20, 19), "US_AP_Mk19_8in": (17, 16),
        "US_AP_Mk19_8in_55": (17, 16), "US_AP_Mk35_6in": (20, 18),
    }
    for shell_id, (default, other) in split_marks.items():
        gun, shell = _BY_ID[shell_id]
        assert shell.fh80_projectile_index == default, shell_id
        assert _mod_problems(gun, shell) == []
        moved = shell.model_copy(update={"fh80_projectile_index": other})
        assert _calibre_problems(gun, moved) == [], shell_id      # the other class names the Mark too
        assert _designation_problems(gun, moved) == [], shell_id
        assert any(p.startswith("Mod:") for p in _mod_problems(gun, moved)), shell_id
    gun, shell = _BY_ID["US_AP_Mk8"]
    early = shell.model_copy(update={"id": "US_AP_Mk8_mod5", "fh80_projectile_index": 18})
    assert _mod_problems(gun, early) == []
    late = shell.model_copy(update={"id": "US_AP_Mk8_mod5"})
    assert any("Mod 5" in p for p in _mod_problems(gun, late))


# ---------------------------------------------------------------------------
# The shell notes carry the menu text
# ---------------------------------------------------------------------------

_NAMED_LINE = re.compile(r'^Named by Okun: "(.+)"\.$')
_BY_CLASS = "By class, not named by Okun: "
_QUOTED_CLASS = re.compile(r'\b(US|GB|DE|FR|IT|JP|AH|RU) #(\d+) "([^"]*)"')
_INDEX_OF_CODE = {code: nation for nation, code in _CODE.items()}


@pytest.mark.parametrize(("gun", "shell"), _MAPPED, ids=_ids(_MAPPED))
def test_mapped_shell_notes_quote_the_menu_text_of_the_class(gun: Gun, shell: Shell) -> None:
    nation, index = _key(shell)
    lines = (shell.notes or "").splitlines()
    assert lines, "a mapped shell must say in its notes which menu entry it is"
    head = (f'FH80 class {_CODE[nation]} #{index} ({pm.menu_entry_citation(nation, index)}): '
            f'"{pm.menu_label(nation, index)}".')
    assert lines[0] == head
    named = [m.group(1) for m in map(_NAMED_LINE.match, lines) if m]
    by_class = [line for line in lines if line.startswith(_BY_CLASS)]
    assert len(named) + len(by_class) == 1, "exactly one basis: 'Named by Okun' or 'By class'"
    if named:
        assert named[0] in pm.menu_label(nation, index)


@pytest.mark.parametrize(("gun", "shell"), _PAIRS, ids=_ids(_PAIRS))
def test_unmapped_ap_type_shell_says_why(gun: Gun, shell: Shell) -> None:
    if shell.fh80_projectile_index is None and shell.type not in _UNARMOURED_TYPES:
        assert (shell.notes or "").startswith("FH80 class: unmapped (null). ")


@pytest.mark.parametrize(("gun", "shell"), _PAIRS, ids=_ids(_PAIRS))
def test_every_class_quoted_in_the_notes_is_quoted_exactly(gun: Gun, shell: Shell) -> None:
    for code, index, text in _QUOTED_CLASS.findall(shell.notes or ""):
        nation = _INDEX_OF_CODE[code]
        assert nation == _NATION_INDEX[_REGISTRY_NATION[gun.nation]], f"{code} #{index} is another nation's menu"
        assert text == pm.menu_label(nation, int(index)), f"{code} #{index}"
