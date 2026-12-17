"""Port of the eight FACEHARD 8.0 projectile-selection menus (display text only).

Byte-for-byte transcription of the PRINT string literals with which Okun's
program lists the selectable projectile classes of each nation. The menu text
is the only place where the BAS says WHICH historical shells a projectile
index stands for (the parameter table in SUB ALLPROJDATA carries comments,
but the menu is what the user of FACEHD80.EXE chooses from), so every FH80
(nation, projectile) index used anywhere in Alpheidae must be justified by
the text held here.

  nation 1  SUB USPROJ        FH80SBM2.BAS:1337-1359  (20 entries)
  nation 2  SUB BRITAINPROJ   FH80SBM1.BAS:681-698    (17 entries)
  nation 3  SUB GERMANYPROJ   FH80SBM1.BAS:848-865    (18 entries)
  nation 4  SUB FRANCEPROJ    FH80SBM1.BAS:819-827    ( 9 entries)
  nation 5  SUB ITALYPROJ     FH80SBM1.BAS:901-912    (12 entries)
  nation 6  SUB JAPANPROJ     FH80SBM1.BAS:926-935    (10 entries)
  nation 7  SUB AUSTHUNGPROJ  FH80SBM1.BAS:637-644    ( 8 entries)
  nation 8  SUB RUSSIAPROJ    FH80SBM1.BAS:1179-1186  ( 8 entries)
  nations   SUB PROJNATION    FH80SBM1.BAS:1120-1127

The entry counts equal the MX selection limits of FH80MAIN.BAS:1831-1900
(20/17/18/9/12/10/8/8 = 102) and the keys of the parameter tables in
`projectile_data.py`.

What is transcribed: each `PRINT "..."` string of a menu from its first
numbered entry to its last, including the indented continuation lines of
entries that span two PRINT statements (US 13, 19, 20 and British 16). The
string contents are unaltered - Okun's abbreviations, spacing and spelling
("Shel", "Commn", "Comon", "dsign", ...) are part of the source. The NOTE
blocks printed under the menus are not transcribed; the only note this module
relies on is the legend "* = ESTIMATED FROM LIMITED DATA" (e.g.
FH80SBM2.BAS:1361, FH80SBM1.BAS:700), which explains the "(*)" mark carried
by some entries.

No physics lives here: this module holds text and pure lookups only.
`tests/test_fh80_projectile_menu.py` re-parses the PRINT statements from the
BAS files and asserts that these constants equal them.

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from types import MappingProxyType

# ---------------------------------------------------------------------------
# Raw menu text - one tuple element per PRINT string, in source order
# ---------------------------------------------------------------------------

# Port of FH80SBM2.BAS:1337-1359 (SUB USPROJ) - U.S.
_USPROJ: tuple[str, ...] = (
    " 1. Ave. Army/Navy (A/N) Chilled Cast Iron Shot & All Common Shell(1860-1910)(*)",
    " 2. Ave. capped Chilled Cast Iron Army Coast Defense(ACD)Shot/Shel(1898-1910)(*)",
    " 3. A/N Steel AP Shot/Shell          (0-6% black-powder/Ex.D filler) (1890-1910)",
    " 4. A/N soft-capped Steel APC Shot/Shell(0-6% blk-pwdr/Ex.D flr)(1897-1910N/20A)",
    " 5. Midvale tough-steel AP Shot/Shell (0-6% black-powder/Ex.D filler)(1895-1910)",
    " 6. Midvale tough soft-capped APC Shot/Shell(0-6% blk-pwdr/Ex.D filr)(1897-1910)",
    " 7. Base-fuzed 7/12/14-in 'Bombardment' (Light-case)(9-11% Ex.D filler)(1914-42)",
    " 8. Ave. Navy 1911-23 APC except Navy Midvale 8-in Mk 11 (1911) & 'Midvale 1916'",
    " 9. Navy Midvale 8-in Mk 11 (1911) & all Navy 'Midvale Unbreakable 1916' APC",
    "10. Average 1921-1935 ACD APC Shot    (2-3% Ex. D filler)  ('Midvale Army 1921')",
    "11. Average post-1935 ACD APC Shot (1.4-2% Ex. D filler)(= Ave. Navy APC c.1940)",
    "12. Ave WWI-era base-fuzed Common(some w/windscreens)(4-5% Ex.D filler)(1910-30)",
    "13. Ave Special Common(w/Hood/windscreen/base fuze)(3-4.4% Ex.D filler)(1930-45)",
    "      ** EXCEPT 6-in Mark 27 and 8-in Mark 15 Special Common **",
    "14. 6-in Mk 27-1-6 Special Common (= US Army AP) (2.1-2.4% Ex.D filler)(1933-45)",
    "15. 8-in Mk 15-1 hard-capped Special Common (= SAPC)   (4.4% Ex.D filler) (1930)",
    "16. 3-in Mk 29-1/30-1 (to 1944) and 8-in Mk 19-1-3 (to 1941) & ACD Mk 20-1 APC",
    "17. 8-in Mk 19-4-6 APC",
    "18. 6-in Mk 35-1-8 and 16-in Mk 8-1-5 (to 1944) APC",
    "19. 8-in Mk 21-1-4, 14-in Mk 16-1-6 (to 1943) & ACD Mk 20-1, and",
    "      16-in Mk 5-1-4 (to 1944) & Mk 5-6 (ex-ACD Mk 12-1 w/Mk 21 BDF) APC",
    "20. 3-in Mk 29-2/30-2, 6-in Mk 35-9-11, 8-in Mk 21-5, 12-in Mk 18-1,",
    "      14-in Mk 16-7-11, and 16-in Mk 5-5 & Mk 8-6-8 APC",
)

# Port of FH80SBM1.BAS:681-698 (SUB BRITAINPROJ) - Great Britain
_BRITAINPROJ: tuple[str, ...] = (
    " 1. Ave Palliser/Gruson Chilled Cast Iron Shot & All Common Shell (1860-1900)(*)",
    " 2. Average Steel AP Shot/Shell   (0-6% black-powder/Lyddite filler) (1890-1905)",
    " 3. Average uncapped Common, Pointed (CP)(6.6-9.4% black-powder filler)(1900-21)",
    " 4. Ave. Common, Pointed,(Soft-)Capped(CPC)(6.6-9.4% blak-pdr/Shellite)(1905-25)",
    " 5. 6 to 12-in first Soft-capped cast-steel APC(3.05-3.4% Lyddite filr)(1905-11)",
    " 6. 6 to 13.5-in(Light) improved cast-steel APC(3.05-3.4% Lyddite filr)(1912-18)",
    " 7. 13.5(Hvy), 14, 15 & 18-in forged-steel APC(3.15-3.87% Lyddite filr)(1913-18)",
    " 8. 12-in Mk 7A GREEN BOY(=Hard cap/delay fuze)APC(2.5% Shellite fillr)(1918-45)",
    " 9. 13.5(Heavy)/14/15-in Mark 5A GREEN BOY APC  (2.5% Shellite filler) (1918-35)",
    "10. 15-in Mark 5A 'Improved' (special 'blue-band' model) APC           (1921-35)",
    "11. Average post-WWI CPBC/SAP   (w/Hood & 4-6% TNT or Shellite filler) (1921-55)",
    "12. Post-WWI 8-in Mark 1B & 4B SAPC (4-5% TNT filler)",
    "13. 9.2-in GREEN BOY Coast Defense (C.D.)    APC(3.4% Shellite filler) (1919-35)",
    "14. 9.2-in Mark 12A C.D.(made by Brit. & US) APC(3.4% Shellite filler) (1935-50)",
    "15. 16-in Mark 1B (NELSON Class) APC (2048 lb & 2.25% Shellite filler) (1925-45)",
    "16. 14-in Mark 1B/8B (KING GEORGE V Cl.), 15-in Mark 13A/non-Cardonald 17B/22B,",
    "      & Projected 16-in Mark 2B (WWII LION Cl.) APC (2.5% TNT filler)  (1935-57)",
    "17. Royal Ordnance Factory WWII 15-in Mk 17B 'Cardonald' APC (hardened)(1940-45)",
)

# Port of FH80SBM1.BAS:848-865 (SUB GERMANYPROJ) - Germany
_GERMANYPROJ: tuple[str, ...] = (
    " 1. Ave. Gruson Chilled Cast Iron Shot & All Common Projectiles   (1860-1890)(*)",
    " 2. Ave. Steel AP Shot (Pgr.) (no filler in small empty cavity)   (1890-1901)(*)",
    " 3. Ave. Steel SAP(Stgr.)(w/4-6% blak powdr/blok-TNT(Gr.f.88)filr)(1890-1929)(*)",
    " 4. Soft-capped SAPC (Stgr.m.K.)(Same as SEL. #3 w/AP cap added)  (1897-1902)(*)",
    " 5. Soft-capped L/2.6 APC (Pgr.m.K.) Shot (no filler)(replaced Stgr.m.K.) (1902)",
    " 6. Soft-capped L/2.9/3.1 APC (Psgr.m.K.) w/block-TNT (Gr.f.88) filler (1906-10)",
    " 7. Soft-capped 17cm (174mm) L/3 APC (Psgr.m.K.) w/blok-TNT(Gr.f.88)filler(1906)",
    " 8. Krupp Tough-capped 28.3-38cm L/3.2-3.6 APC w/blok-TNT & delay fuze (1911-18)",
    " 9. Krupp WWII 15-28.3cm 'Special' SAP w/'Grundring' (Spgr.m.Bdz.u.Hb.)(1930-45)",
    "10. WWII 38cm & Projected 40.6cm L/4.6 SAPC (SAP w/hard cap)(Spgr.m.Bdz.u.K.)(*)",
    "11. Post-WWI 15cm   L/3.7 APC (All German Navy 15cm guns 1925-45)",
    "12. Post-WWI 28.3cm L/3.7 APC ('28cm') ('Pocket Battleship' main armament)",
    "13. WWII 20.3cm L/4.4 (HIPPER) and Prototype 30.5cm L/4.4 & 1944 15cm L/4.6 APC",
    "14. WWII 28.3cm L/4.4 APC ('28cm') (SCHARNHORST)",
    "15. WWII 38cm   L/4.4 APC (BISMARCK)",
    "16. WWII 40.6cm L/4.4 (Coast Defense & H-41/42) & Projected 45.7cm & 50.8cm APC",
    "17. Krupp long-range, light-weight Coast Artillery APC (21/28.3/38/40.6cm)   (*)",
    "18. Projected 53cm 'Gerat. 36' (L/4.4?) APC for H-44 Battleships             (*)",
)

# Port of FH80SBM1.BAS:819-827 (SUB FRANCEPROJ) - France
_FRANCEPROJ: tuple[str, ...] = (
    " 1. Ave. Palliser/Gruson Chilled Cast Iron Shot & All Common Shell(1860-1910)(*)",
    " 2. Average Soft-capped  Chilled Cast Iron APC Shot/Shell         (1898-1910)(*)",
    " 3. Average Steel AP Shot/Shell (0-6% black-powder/Melanite filler)  (1890-1922)",
    " 4. Ave SAPC(SAP w/Soft cap)(4-6% blk-powdr/Melanite/Shellite filler)(c.1900-09)",
    " 5. Ave SAPC(SAP w/Hard cap)         (4% Melanite/Shellite filler) (c.1909-1945)",
    " 6. Average SAP                (4-6% TNT/British 'Shellite' filler) (1923-60)(*)",
    " 7. 33cm APC (1934 SAPC)(4% Shellite filr)(O.Pf(RC) KMle 34 w/ & w/o 'K' Mod)(*)",
    " 8. 38cm APC (original French 1940)(2% Shellite filler)(O.Pf(RC) KMle 40 w/K)(*)",
    " 9. 38cm APC (US Crucible Steel AP Mk 1 1943)(2% Ex. D filler)(O.Pf(RC) KMle 43)",
)

# Port of FH80SBM1.BAS:901-912 (SUB ITALYPROJ) - Italy
_ITALYPROJ: tuple[str, ...] = (
    " 1. Ave Palliser/Gruson Chilled Cast Iron Shot & All Common Shells(1860-1900)(*)",
    " 2. Average          Steel AP  Shot/Shell (0-6% black-powder/HE filler)(1890-23)",
    " 3. Ave. Soft-capped Steel APC Shot/Shell (0-6% black-powder/HE filler)(1890-30)",
    " 4. Average British uncapped      CP     (6.6-9.4% black-powder filler)(1900-23)",
    " 5. Average British Soft-capped   CPC    (6.6-9.4% black-powder filler)(1912-23)",
    " 6. British improved cast 6-12-in APC       (3.05-3.4% Lyddite filler) (1912-23)",
    " 7. British improved forged 15-in APC (c.3.5% Lyddite filler) (Proposed 1914 BB)",
    " 8. British 12-in Hard-capped 'Mark-7A' APC           (2.5% TNT filler)(1921-30)",
    " 9. British 15-in Hard-capped 'Mark 5A' APC (2.5% TNT filler) (Proposed 1914 BB)",
    "10. Average Italian-design uncapped    Common(SAP) (3-6% TNT filler)(1931-50)(*)",
    "11. Average Italian-design Hard-capped Common(SAPC)(3-6% TNT filler)(1931-50)(*)",
    "12. Ave Italian-dsign 15-38cm APC(2-2.9% TNT filr)(Imprvd Brit Mk5A)(1931-45)(*)",
)

# Port of FH80SBM1.BAS:926-935 (SUB JAPANPROJ) - Japan
_JAPANPROJ: tuple[str, ...] = (
    " 1. Ave Palliser/Gruson Chilled Cast Iron Shot & All Common Shells(1860-1900)(*)",
    " 2. Average     Steel AP Shot/Shell (0-6% black-powdr/Shimose filler)(1890-1911)",
    " 3. Ave. Soft-capped Steel APC Shot/Shell(0-6% blak-pwdr/Shimose fillr)(1900-45)",
    " 4. Average uncapped British CP (6.1-10% black-powder/Shimose filler)(1895-1923)",
    " 5. 14/16.1-in(36/41cm)British CPC(6.1-10% black-powder/Shimose filler)(1912-28)",
    " 6. 14-in (36cm) British pre-Jutland APC        (3.16% Shimose filler) (1912-21)",
    " 7. 36/41cm hard-capped APC (= British Mark 5 APC)(2.5% Shimose filler)(1921-28)",
    " 8. 20 (1928-45), 36, & 41cm Mk 6/Type 88 APC(= Brit. Mk 5 w/Cap Head) (1928-31)",
    " 9. 30.5 & 51cm (Proposed) & 36, 41, & 46cm Type 91/1 APC with Cap Head(1931-45)",
    "10. 15.5 & 20.3cm uncapped Type 91 AP (flat-nosed SAP) with Cap Head   (1931-45)",
)

# Port of FH80SBM1.BAS:637-644 (SUB AUSTHUNGPROJ) - Austro-Hungary
_AUSTHUNGPROJ: tuple[str, ...] = (
    " 1. Ave Palliser/Gruson Chilled Cast Iron Shot & All Common Shell(1890-1900) (*)",
    " 2. Average Soft-capped Chilled Cast Iron APC Shot               (1898-1900) (*)",
    " 3. Average Steel AP Shot/Shell         (0-6% black-powder/HE filler)(1890-1908)",
    " 4. Ave Soft-capped Steel APC Shot/Shell (0-6% black-powdr/HE filler)(1898-1908)",
    " 5. British-type CP without AP cap   (9-10% black-powder/HE filler) (1900-18)(*)",
    " 6. Tough-capped 'AP Shell'/Common(E.Gr.)(4-6% black-pwdr/HE filler)(1909-18)(*)",
    " 7. British-type CPC w/Tough AP cap(Z.gr.)(9-10% blk-pwdr/HE filler)(1909-18)(*)",
    " 8. Skoda APC (P.Gr.) with Tough AP cap      (2-3.5% block-TNT filler) (1909-18)",
)

# Port of FH80SBM1.BAS:1179-1186 (SUB RUSSIAPROJ) - Russia
_RUSSIAPROJ: tuple[str, ...] = (
    " 1. Ave. Palliser/Gruson Chilled Cast Iron Shot & All Commn Shell(1860-1900)(*)",
    " 2. Average Soft-capped  Chilled Cast Iron APC Shot/Shell        (1896-1900)(*)",
    " 3. Average Steel AP Shot/Shell (0-6% blk-pwdr/wet guncotten flr)(1890-1906)(*)",
    " 4. Ave, Soft-capped Steel APC Shot/Shell(0-6% blk-pdr/gnctn flr)(1896-1906)(*)",
    " 5. Post-1906 AP (= British Mk 5 APC w/o AP cap) (3-4% TNT filler)    (1907-45)",
    " 6. Post-1906 'Tough'-capd APC (Brit Mk 5 APC w/thn cap)(3-4% TNT flr)(1907-45)",
    " 7. Post-1906 Common (= British WWI CP)          (6-8% TNT filler) (1907-45)(*)",
    " 8. Post-1906 'Tough'-cpd Comon (Brit WWI CPC w/btr cap)(6-8% TNT flr)(1907-45)",
)

# Port of FH80SBM1.BAS:1120-1127 (SUB PROJNATION) - the strings printed after SPC(26)
_PROJNATION: tuple[str, ...] = (
    "1. UNITED STATES (SEE NOTE 2)",
    "2. GREAT BRITAIN",
    "3. GERMANY",
    "4. FRANCE",
    "5. ITALY",
    "6. JAPAN",
    "7. AUSTRO-HUNGARY",
    "8. RUSSIA",
)


# ---------------------------------------------------------------------------
# Public constants
# ---------------------------------------------------------------------------

#: nation index -> raw PRINT strings of that nation's menu (entries and
#: continuation lines, byte-for-byte, in source order).
MENU_LINES: Mapping[int, tuple[str, ...]] = MappingProxyType({
    1: _USPROJ,
    2: _BRITAINPROJ,
    3: _GERMANYPROJ,
    4: _FRANCEPROJ,
    5: _ITALYPROJ,
    6: _JAPANPROJ,
    7: _AUSTHUNGPROJ,
    8: _RUSSIAPROJ,
})

#: nation index -> (BAS file, SUB name, first line, last line) of the menu body.
MENU_SOURCE: Mapping[int, tuple[str, str, int, int]] = MappingProxyType({
    1: ("FH80SBM2.BAS", "USPROJ", 1337, 1359),
    2: ("FH80SBM1.BAS", "BRITAINPROJ", 681, 698),
    3: ("FH80SBM1.BAS", "GERMANYPROJ", 848, 865),
    4: ("FH80SBM1.BAS", "FRANCEPROJ", 819, 827),
    5: ("FH80SBM1.BAS", "ITALYPROJ", 901, 912),
    6: ("FH80SBM1.BAS", "JAPANPROJ", 926, 935),
    7: ("FH80SBM1.BAS", "AUSTHUNGPROJ", 637, 644),
    8: ("FH80SBM1.BAS", "RUSSIAPROJ", 1179, 1186),
})

#: Mark carried by entries Okun flags as "ESTIMATED FROM LIMITED DATA".
ESTIMATED_MARK = "(*)"

_ENTRY_RE = re.compile(r"^ ?(\d{1,2})\. ")
_CONTINUATION_PREFIX = "      "  # six spaces, as printed


def _split_entries(lines: tuple[str, ...]) -> dict[int, tuple[str, ...]]:
    """Group raw PRINT strings into {entry number: (its line, continuations...)}."""
    entries: dict[int, list[str]] = {}
    current: int | None = None
    for text in lines:
        m = _ENTRY_RE.match(text)
        if m:
            current = int(m.group(1))
            if current in entries:
                raise ValueError(f"duplicate menu entry {current}")
            entries[current] = [text]
        elif current is not None and text.startswith(_CONTINUATION_PREFIX):
            entries[current].append(text)
        else:
            raise ValueError(f"menu line is neither an entry nor a continuation: {text!r}")
    return {k: tuple(v) for k, v in entries.items()}


_ENTRY_LINES: dict[tuple[int, int], tuple[str, ...]] = {
    (nation, index): entry
    for nation, lines in MENU_LINES.items()
    for index, entry in _split_entries(lines).items()
}

#: (nation index, projectile index) -> menu text exactly as printed: the
#: entry's PRINT string(s) joined by a newline, item number and Okun's column
#: spacing included. 102 entries.
PROJECTILE_MENU: Mapping[tuple[int, int], str] = MappingProxyType(
    {key: "\n".join(entry) for key, entry in _ENTRY_LINES.items()}
)

#: nation index -> number of selectable projectile classes (= the MX limits
#: of FH80MAIN.BAS:1834-1897).
PROJECTILE_COUNTS: Mapping[int, int] = MappingProxyType(
    {nation: len(_split_entries(lines)) for nation, lines in MENU_LINES.items()}
)

#: nation index -> nation name as printed by SUB PROJNATION, without the item
#: number and without the "(SEE NOTE 2)" cross-reference of the U.S. line.
NATION_NAMES: Mapping[int, str] = MappingProxyType(
    {
        int(text[0]): re.sub(r"\s*\(SEE NOTE \d+\)$", "", text[3:])
        for text in _PROJNATION
    }
)


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------


def _key(nation: int, index: int) -> tuple[int, int]:
    key = (int(nation), int(index))
    if key not in _ENTRY_LINES:
        if key[0] not in MENU_LINES:
            raise KeyError(f"FH80 nation index {key[0]} is not 1-8")
        raise KeyError(
            f"FH80 projectile index {key[1]} is not in the "
            f"{NATION_NAMES[key[0]]} menu (valid: 1-{PROJECTILE_COUNTS[key[0]]})"
        )
    return key


def nation_name(nation: int) -> str:
    """Nation name as printed by SUB PROJNATION (e.g. 2 -> "GREAT BRITAIN")."""
    try:
        return NATION_NAMES[int(nation)]
    except KeyError:
        raise KeyError(f"FH80 nation index {int(nation)} is not 1-8") from None


def menu_entry_lines(nation: int, index: int) -> tuple[str, ...]:
    """The raw PRINT string(s) of one menu entry, byte-for-byte."""
    return _ENTRY_LINES[_key(nation, index)]


def menu_text(nation: int, index: int) -> str:
    """One menu entry exactly as printed (continuation lines joined by a newline)."""
    return PROJECTILE_MENU[_key(nation, index)]


def menu_label(nation: int, index: int) -> str:
    """One-line label of a menu entry for display and for quoting.

    The item number is dropped, a continuation line is appended after one
    space, and runs of blanks (Okun's column padding) are collapsed to a
    single space. No other character is changed.
    """
    lines = menu_entry_lines(nation, index)
    first = _ENTRY_RE.sub("", lines[0], count=1)
    return " ".join(" ".join((first, *lines[1:])).split())


def menu_entries(nation: int) -> tuple[tuple[int, str], ...]:
    """All (projectile index, one-line label) pairs of a nation, in menu order."""
    nation = int(nation)
    if nation not in MENU_LINES:
        raise KeyError(f"FH80 nation index {nation} is not 1-8")
    return tuple(
        (index, menu_label(nation, index))
        for index in range(1, PROJECTILE_COUNTS[nation] + 1)
    )


def is_estimated(nation: int, index: int) -> bool:
    """True when Okun marks the entry "(*)" = "ESTIMATED FROM LIMITED DATA"."""
    return ESTIMATED_MARK in menu_text(nation, index)


def menu_citation(nation: int) -> str:
    """BAS citation of a nation's menu, e.g. "FH80SBM2.BAS:1337-1359 (SUB USPROJ)"."""
    nation = int(nation)
    if nation not in MENU_SOURCE:
        raise KeyError(f"FH80 nation index {nation} is not 1-8")
    file, sub, first, last = MENU_SOURCE[nation]
    return f"{file}:{first}-{last} (SUB {sub})"


def menu_entry_citation(nation: int, index: int) -> str:
    """BAS file and line(s) of one menu entry, e.g. "FH80SBM1.BAS:696-697".

    Each element of `MENU_LINES` is one PRINT statement and the statements of
    a menu stand on consecutive source lines, so the line number of an entry
    is the first line of the menu plus the position of its PRINT string.
    """
    key = _key(nation, index)
    file, _sub, first, _last = MENU_SOURCE[key[0]]
    position = 0
    for number in range(1, key[1]):
        position += len(_ENTRY_LINES[(key[0], number)])
    start = first + position
    end = start + len(_ENTRY_LINES[key]) - 1
    return f"{file}:{start}" if start == end else f"{file}:{start}-{end}"
