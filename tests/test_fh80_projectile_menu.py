"""`projectile_menu.py` equals the projectile menus printed by Okun's BAS text.

The menu PRINT statements are parsed out of `Docs/facehard/FH80SBM1.BAS` and
`FH80SBM2.BAS` at test time, so the port cannot drift from the source: every
string must be identical, byte for byte, and the entry counts must equal the
MX selection limits of `FH80MAIN.BAS`.

The parser below is deliberately independent of the helper functions in
`projectile_menu.py` (it works from BAS source lines, not from the ported
tuples).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from alpheidae.calc.facehard import projectile_menu as pm
from alpheidae.calc.facehard.projectile_data import _NATION_TABLES

BAS_DIR = Path(__file__).resolve().parents[1] / "Docs" / "facehard"

# nation index -> (BAS file, SUB that prints the menu). Order = PROJNATION /
# `ON NATION GOSUB SELUS, SELBRIT, ...` (FH80MAIN.BAS:940).
MENU_SUBS = {
    1: ("FH80SBM2.BAS", "USPROJ"),
    2: ("FH80SBM1.BAS", "BRITAINPROJ"),
    3: ("FH80SBM1.BAS", "GERMANYPROJ"),
    4: ("FH80SBM1.BAS", "FRANCEPROJ"),
    5: ("FH80SBM1.BAS", "ITALYPROJ"),
    6: ("FH80SBM1.BAS", "JAPANPROJ"),
    7: ("FH80SBM1.BAS", "AUSTHUNGPROJ"),
    8: ("FH80SBM1.BAS", "RUSSIAPROJ"),
}
# Main-module labels that set MX for each nation (FH80MAIN.BAS:1831-1900).
SELECT_LABELS = {
    1: "SELUS", 2: "SELBRIT", 3: "SELGERM", 4: "SELFR",
    5: "SELIT", 6: "SELJAP", 7: "SELAH", 8: "SELRU",
}

_PRINT_STRING_RE = re.compile(r'^\s*PRINT\s+"(.*)"\s*$')
_ENTRY_RE = re.compile(r"^ ?(\d{1,2})\. ")


def _bas_lines(name: str) -> list[str]:
    """Source lines of a BAS module (1-based access via index + 1)."""
    raw = (BAS_DIR / name).read_bytes()
    return raw.decode("cp437").replace("\r\n", "\n").split("\n")


def _sub_range(lines: list[str], sub: str) -> tuple[int, int]:
    """0-based [start, end) line range of the body of `SUB <sub>`."""
    start = next(i for i, text in enumerate(lines) if re.match(rf"^SUB\s+{sub}\b", text))
    end = next(i for i in range(start, len(lines)) if lines[i].startswith("END SUB"))
    return start + 1, end


def _parse_menu(nation: int) -> tuple[list[str], int, int]:
    """Menu body of one nation: (PRINT strings, first line no., last line no.).

    The body is the unbroken run of source lines that starts at the PRINT of
    entry 1 and continues while each line is a PRINT of either the next
    numbered entry or a continuation (string starting with six blanks).
    """
    file, sub = MENU_SUBS[nation]
    lines = _bas_lines(file)
    start, end = _sub_range(lines, sub)
    strings: list[str] = []
    first = last = 0
    expected = 1
    for i in range(start, end):
        m = _PRINT_STRING_RE.match(lines[i])
        text = m.group(1) if m else None
        if not strings:
            if text is not None and re.match(r"^ ?1\. ", text):
                strings.append(text)
                first = last = i + 1
                expected = 2
            continue
        if text is None:
            break
        entry = _ENTRY_RE.match(text)
        if entry and int(entry.group(1)) == expected:
            expected += 1
        elif not text.startswith("      "):
            break
        strings.append(text)
        last = i + 1
    return strings, first, last


def _entries(strings: list[str]) -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    current = 0
    for text in strings:
        m = _ENTRY_RE.match(text)
        if m:
            current = int(m.group(1))
            out[current] = [text]
        else:
            out[current].append(text)
    return out


def _mx_limits() -> dict[int, int]:
    """MX per nation from the `MX = n: GOSUB SELECTPROJ` lines of FH80MAIN.BAS."""
    lines = _bas_lines("FH80MAIN.BAS")
    out: dict[int, int] = {}
    for nation, label in SELECT_LABELS.items():
        at = next(i for i, text in enumerate(lines) if text.strip() == f"{label}:")
        for text in lines[at:at + 8]:
            m = re.match(r"^MX = (\d+): GOSUB SELECTPROJ", text)
            if m:
                out[nation] = int(m.group(1))
                break
    return out


# ----- the port equals the BAS ----------------------------------------------


@pytest.mark.parametrize("nation", sorted(MENU_SUBS))
def test_menu_lines_equal_bas_print_strings(nation: int) -> None:
    strings, _first, _last = _parse_menu(nation)
    assert strings, f"no menu found for nation {nation}"
    assert all(s.isascii() for s in strings)
    assert list(pm.MENU_LINES[nation]) == strings


@pytest.mark.parametrize("nation", sorted(MENU_SUBS))
def test_menu_source_citation_matches_bas_line_numbers(nation: int) -> None:
    _, first, last = _parse_menu(nation)
    file, sub = MENU_SUBS[nation]
    assert pm.MENU_SOURCE[nation] == (file, sub, first, last)
    assert pm.menu_citation(nation) == f"{file}:{first}-{last} (SUB {sub})"


def test_entry_counts_equal_main_module_mx_limits() -> None:
    mx = _mx_limits()
    assert mx == {1: 20, 2: 17, 3: 18, 4: 9, 5: 12, 6: 10, 7: 8, 8: 8}
    assert dict(pm.PROJECTILE_COUNTS) == mx
    for nation in MENU_SUBS:
        numbers = sorted(_entries(_parse_menu(nation)[0]))
        assert numbers == list(range(1, mx[nation] + 1))


def test_projectile_menu_has_102_entries_with_raw_text() -> None:
    assert len(pm.PROJECTILE_MENU) == 102
    for nation in MENU_SUBS:
        for index, entry_lines in _entries(_parse_menu(nation)[0]).items():
            assert pm.PROJECTILE_MENU[(nation, index)] == "\n".join(entry_lines)
            assert pm.menu_text(nation, index) == "\n".join(entry_lines)
            assert list(pm.menu_entry_lines(nation, index)) == entry_lines


def test_menu_keys_equal_projectile_parameter_table_keys() -> None:
    table_keys = {
        (int(nation), index) for nation, table in _NATION_TABLES.items() for index in table
    }
    assert set(pm.PROJECTILE_MENU) == table_keys


def test_continuation_lines_are_exactly_the_four_two_line_entries() -> None:
    two_line = {key for key in pm.PROJECTILE_MENU if len(pm.menu_entry_lines(*key)) > 1}
    assert two_line == {(1, 13), (1, 19), (1, 20), (2, 16)}


def test_nation_names_equal_projnation_print_strings() -> None:
    lines = _bas_lines("FH80SBM1.BAS")
    start, end = _sub_range(lines, "PROJNATION")
    printed = [
        m.group(1)
        for text in lines[start:end]
        if (m := re.match(r'^PRINT SPC\(26\); "(\d\. .*)"\s*$', text))
    ]
    assert list(pm._PROJNATION) == printed
    assert len(printed) == 8
    for text in printed:
        nation = int(text[0])
        expected = text[3:].removesuffix(" (SEE NOTE 2)")
        assert pm.NATION_NAMES[nation] == expected
        assert pm.nation_name(nation) == expected
    assert pm.nation_name(1) == "UNITED STATES"
    assert pm.nation_name(7) == "AUSTRO-HUNGARY"


# ----- helpers ----------------------------------------------------------------


def test_menu_label_drops_number_joins_continuation_and_collapses_blanks() -> None:
    assert pm.menu_label(1, 17) == "8-in Mk 19-4-6 APC"
    assert pm.menu_label(1, 19) == (
        "8-in Mk 21-1-4, 14-in Mk 16-1-6 (to 1943) & ACD Mk 20-1, and "
        "16-in Mk 5-1-4 (to 1944) & Mk 5-6 (ex-ACD Mk 12-1 w/Mk 21 BDF) APC"
    )
    assert pm.menu_label(1, 20) == (
        "3-in Mk 29-2/30-2, 6-in Mk 35-9-11, 8-in Mk 21-5, 12-in Mk 18-1, "
        "14-in Mk 16-7-11, and 16-in Mk 5-5 & Mk 8-6-8 APC"
    )
    assert pm.menu_label(5, 2) == (
        "Average Steel AP Shot/Shell (0-6% black-powder/HE filler)(1890-23)"
    )
    assert pm.menu_label(6, 10) == (
        "15.5 & 20.3cm uncapped Type 91 AP (flat-nosed SAP) with Cap Head (1931-45)"
    )


@pytest.mark.parametrize("key", sorted(pm.PROJECTILE_MENU))
def test_menu_label_changes_only_blanks_and_the_item_number(key: tuple[int, int]) -> None:
    nation, index = key
    label = pm.menu_label(nation, index)
    raw = pm.menu_entry_lines(nation, index)
    number = _ENTRY_RE.match(raw[0])
    assert number is not None and int(number.group(1)) == index
    raw_without_number = raw[0][number.end():] + "".join(raw[1:])
    assert "".join(label.split()) == "".join(raw_without_number.split())
    assert label == label.strip()
    assert "  " not in label
    assert "\n" not in label


@pytest.mark.parametrize("nation", sorted(MENU_SUBS))
def test_menu_entries_lists_every_index_in_order(nation: int) -> None:
    entries = pm.menu_entries(nation)
    assert [index for index, _ in entries] == list(range(1, pm.PROJECTILE_COUNTS[nation] + 1))
    assert all(label == pm.menu_label(nation, index) for index, label in entries)


def test_is_estimated_follows_okuns_asterisk_mark() -> None:
    # The legend that defines the mark is printed under every menu.
    for nation, (file, sub) in MENU_SUBS.items():
        lines = _bas_lines(file)
        start, end = _sub_range(lines, sub)
        assert any("* = ESTIMATED FROM LIMITED DATA" in text for text in lines[start:end]), nation
    for (nation, index), text in pm.PROJECTILE_MENU.items():
        assert pm.is_estimated(nation, index) == ("(*)" in text)
    assert pm.is_estimated(1, 1) is True       # chilled cast iron & common, estimated
    assert pm.is_estimated(1, 20) is False     # named US Navy APC Marks
    assert pm.is_estimated(5, 12) is True      # Italian 15-38cm APC, estimated


@pytest.mark.parametrize("key", sorted(pm.PROJECTILE_MENU))
def test_menu_entry_citation_points_at_the_entrys_print_lines(key: tuple[int, int]) -> None:
    """`menu_entry_citation` names the BAS line(s) on which the entry is printed:
    the cited source lines, read back from the BAS, are PRINT statements whose
    strings equal the entry's own lines."""
    nation, index = key
    file, _sub = MENU_SUBS[nation]
    citation = pm.menu_entry_citation(nation, index)
    cited_file, _, span = citation.partition(":")
    assert cited_file == file
    first, _, last = span.partition("-")
    numbers = range(int(first), int(last or first) + 1)
    source = _bas_lines(file)
    printed = []
    for number in numbers:
        m = _PRINT_STRING_RE.match(source[number - 1])
        assert m, f"{citation}: line {number} is not a PRINT statement"
        printed.append(m.group(1))
    assert tuple(printed) == pm.menu_entry_lines(nation, index)
    assert _ENTRY_RE.match(printed[0]).group(1) == str(index)


def test_unknown_indices_raise_key_error() -> None:
    with pytest.raises(KeyError):
        pm.menu_entry_citation(1, 21)
    with pytest.raises(KeyError):
        pm.menu_label(1, 21)
    with pytest.raises(KeyError):
        pm.menu_label(1, 0)
    with pytest.raises(KeyError):
        pm.menu_text(9, 1)
    with pytest.raises(KeyError):
        pm.menu_entries(0)
    with pytest.raises(KeyError):
        pm.nation_name(9)
    with pytest.raises(KeyError):
        pm.menu_citation(9)
