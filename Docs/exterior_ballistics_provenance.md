# Exterior Ballistics Module — Provenance & License Trail

**Module:** `src/alpheidae/ballistics/kd/`
**Data:** `data/drag_tables/kd{1,7,8}.csv`
**Implementation cycle:** v1.7 (Item 1, headline feature)

This document is the standalone license shield for the KD-table exterior
ballistics module. It exists so the chain of custody from primary source
to ported code is auditable. Do not edit historical sections after the
initial commit — append future additions below.

---

## 1. Primary source

W. R. Jurens, **"Exterior Ballistics with MICROCOMPUTERS"**,
*Warship International* No. 1, 1984, pp. 49–72.

(Corrected 2026-12-17: this line used to say "pp. 56–69". The scan's 24
pages carry journal page numbers 49 — the title page — to 72 — the
bibliography; PDF page *n* is journal page *n* + 48. Pages used by this
module: worked example pp. 61–62 (PDF 13–14), figures pp. 64–66 (PDF
16–18), drag tables pp. 67–68 (PDF 19–20), listing pp. 69–71 (PDF 21–23).)

Local copy of the scanned article PDF (~40 MB):
[Docs/Jurens_Ballistics/Exterior_Ballistics_Jurens_1984.pdf](Jurens_Ballistics/Exterior_Ballistics_Jurens_1984.pdf)
(originally retrieved from generalstaff.org's BBOW archive in 2018; the
PDF metadata is `Adobe Acrobat 9.5.5 Image Conversion Plug-in`,
`CreationDate D:20180317`, indicating an image-only scan).

Author byline note: the article masthead reads "W. R. Jurens" but the
BASIC source copyright (see §2 below) reads "W. J. JURENS". Same person;
the *Warship International* byline contains an apparent typo. Subsequent
literature consistently cites him as "W. J. Jurens".

The article is the canonical English-language exposition of stepped
numerical-integration external ballistics for naval projectiles using
the public-domain US Navy KD drag function families.

## 2. BASIC reference implementations

Two BASIC files accompany the article and are tracked in this repo as
reference material:

- [Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS](Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS)
  — the listing as published in 1984. Copyright header (lines 30–90):

  ```
  COPYRIGHT (C) (1983) W. J. JURENS
   62 FIDLER AVENUE
   WINNIPEG, MANITOBA, CANADA
   R3J 2R7
   PH. 204-837-3125
  ```

- [Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Extra_Tables.BAS](Jurens_Ballistics/Ballistics_Jurens_1984_Extra_Tables.BAS)
  — 2018 extension by user "mksheppard" densifying KD-Sphere, KD7, KD8,
  and adding an M829 long-rod sabot table. Header line 91–94:

  ```
  EXTENDED BY MKSHEPPARD IN 2018
  TO INCLUDE MORE DRAG TABLES FROM
  MACH 0 TO MACH 6 (2,000~ M/SEC)
  ```

  Per the 2018 NavWeaps Forums thread on the subject, mksheppard's
  extension was a friendly densification of the article anchors and was
  sanctioned by Jurens personally (the thread is not archived in this
  repository; that statement is carried over unverified).

  Two facts about this file, both checked against its text (corrected
  2026-12-17 — this paragraph used to say the densification was "cubic"):

  - Its tables are LINEAR resamples onto a 0.05-Mach grid. Every KD7 and
    KD8 node is within 5e-7 of straight-line interpolation between the
    article / 1984 anchors. For KD8 it bridges the four slots the 1984
    listing leaves unassigned (see §4.1) with a straight line from Mach
    2.5 to 2.75 — .1096, .1082, .1068, .1054 — which are not the article's
    printed values (.109, .108, .106, .105) either.
  - It widens the arrays to `DIM M(120)` but keeps the 1984 search loop
    `FOR X = 1 TO 50` (line 940). Above Mach 2.5 (slot 50) the loop
    therefore runs out at X = 51 and line 970 extrapolates the 2.50–2.55
    segment for every higher Mach number; slots 52–120 are never read.
    `tests/test_kd_bas_verbatim.py` demonstrates this.

  Both files are Applesoft BASIC (Apple II), not QuickBASIC. **The port
  follows the 1984 listing, not this file.**

## 3. License trail

### 3.1 Jurens's 1983 personal license, quoted verbatim from p. 67

> The program given in this paper can be freely reproduced if used in
> strictly non-commercial applications. For those readers who might own
> an Apple computer, I will duplicate the master program on a disk or
> tape if they supply me the necessary blank media.

This is the governing license for the BASIC source and, by reasonable
extension, the KD drag-function tabulations and atmosphere/integrator
formulae as they appear in the article.

### 3.2 Codebase license

This codebase (Alpheidae) is released under
**Creative Commons Attribution-NonCommercial 4.0 International
(CC BY-NC 4.0)** — see [LICENSE](../LICENSE). The "NonCommercial"
clause is the same posture as Jurens's 1983 grant: there is no license
tension between the upstream reference and this implementation.

### 3.3 What this implementation *is*

A Python 3 / scipy port of:
- the **KD8 drag arrays of the 1984 listing** (§4.1 below), slot for slot,
  unassigned slots included, and the listing's **table lookup** (BAS
  lines 940–970) transcribed statement for statement,
- the **KD1 (Gavre Law) and KD7 drag-function tables** from the article
  (§4.2, §4.3), which the listing does not carry,
- the **three atmosphere models** (US pre-1945 exponential, British
  power-law, ICAO 4th-order polynomial — BAS lines 1770/1790/1810),
  gravity and sound speed (BAS lines 880/890),
- the **retardation formulae** (BAS lines 300, 740, 930–1060).

The Python code cites the originating BAS line ranges in docstrings.

What is NOT ported is the stepping. The integrator uses
`scipy.integrate.solve_ivp` with the RK45 (Dormand-Prince) adaptive
method rather than Jurens's three-pass predictor-corrector and 3-point
terminal interpolation (BAS lines 1070–1760, 1830–2160). How the two
relate, as measured by the test suite (rewritten 2026-12-17; the earlier
text said only "the math is identical physics"):

- Jurens's scheme is first-order in its integration interval. At a fixed
  interval of 0.05 s it is high in range by 0.001–0.04 % relative to
  RK45; extrapolated to zero interval it agrees with RK45 to 1 part in
  10^6. RK45 is the step-size limit of the listing's own scheme.
- The original program was normally run with its "auto-set intervals"
  option, which stretches the interval to seconds. Every number its
  author or others published from it — the article's worked example, the
  two forum runs in §6 — therefore carries a step error of roughly +0.4
  to +1.0 % in range and −0.1 to −0.4 % in striking velocity. **This
  module does not reproduce those published figures and is not meant
  to.**
- Consequently a form factor fitted with the original program is 1–2 %
  higher than the one this module needs for the same range-table row
  (article: .9868; this module: .9650, for the 16 in/45 at 37,124 m).

### 3.4 What this implementation explicitly does *not* derive from

The repository [`github.com/sjjf/master_exterior_ballistics`](https://github.com/sjjf/master_exterior_ballistics)
is a 2010s-era Python 2 port of the same Jurens BASIC by Sandy Floyd,
released under GPL-3.0. **No source file from that repository was read
or installed during this work.** The reference material consulted was
only:
- this repository's `Docs/Jurens_Ballistics/` (the article PDF + the two
  BAS files);
- direct numerical transcription of the printed drag-table columns from
  the article's PDF page images.

This is documented to keep the transitive license clear: the codebase is
not a derivative of the GPL-3.0 Floyd port and inherits no GPL-3.0
obligations.

## 4. Drag tables shipped — provenance per file

### 4.1 `data/drag_tables/kd8.csv` — the 1984 listing's own table

(Rewritten 2026-12-17. The earlier text said the CSV used the article's
values in the gap and that the gap "would have produced zero or negative
drag". Both statements are superseded: the CSV now holds the listing's
arrays, and the gap's effect is the one traced below — positive drag,
somewhat too low.)

Source of record: the `M(0..50)/K(0..50)` arrays of
`Ballistics_Jurens_1984_Original.BAS`, lines 130–200, which is the
listing printed on article p. 69. Row *n* of the CSV is array slot *n*.
`tests/test_kd_drag_tables.py` parses the listing and compares all 51
slots.

**The hole.** Line 190 ends with `M(36) = 2.5:K(36) = 0.111` and line
200 starts with `M(41) = 2.75:K(41) = 0.104`. Slots 37–40 are never
assigned (this is so in the printed listing too, not only in the file),
and Applesoft holds unassigned array slots at 0. The lookup is

```
940 FOR X = 1 TO 50
950 IF KK = < M(X) THEN GOTO 970
960 NEXT X
970 KD = (KK - M(X - 1)) / (M(X) - M(X-1)) * (K(X) - K(X-1)) + K(X-1)
```

For 2.5 < Mach ≤ 2.75 the test at 950 fails for X = 37..40 (Mach ≤ 0 is
never true), the loop stops at X = 41, and line 970 interpolates between
slot 40 = (0, 0) and slot 41 = (2.75, 0.104):

    KD = 0.104 × Mach / 2.75

That is 0.0946 just above Mach 2.5 — a step down from 0.111 — rising to
0.104 at Mach 2.75: positive throughout, and up to 14.8 % below a straight
line between the neighbouring anchors. The article's printed table (p. 67,
column "MACH NO VS KD8 FUNCTION") does list values there — 2.55 .109,
2.6 .108, 2.65 .106, 2.7 .105 — but the listing never loads them.

**Decision.** The project rule is to reproduce the source program,
documented bugs included, so the CSV carries the four slots as `0,0` and
the port's lookup is the listing's loop. The article values are not
used.

**Size of the effect.** Only shots faster than Mach 2.5 at the muzzle
(860 m/s = 2,821.5 ft/s at sea level, the listing's sound speed being
344 m/s) are touched: 18 of the 53 shipped guns, 46 gun / shell /
muzzle-velocity presets. Every other preset is unchanged to the last
digit. Relative to the article-filled table the listing's arrays give a
HIGHER striking velocity (less drag early in flight) and a FLATTER fall.
Worst case per preset over ranges of 1,000–45,000 yd in 1,000-yd steps,
with the estimator's defaults (KD8, form factor 1.0, atmosphere by
nation), at fixed range:

| muzzle velocity | guns | striking velocity | angle of fall |
|---|---|---|---|
| 3,000–3,150 ft/s | DE 15 cm/60, RU 152/57, IT 152/53, IT 152/55 (HE), IT 203/53 (HE), DE 20.3 cm/60, RU 180/57, JP 15.5 cm/60, JP 12.7 cm/50, US 6"/53 | +19.5 to +22.2 ft/s, at 1,000–3,000 yd | −0.6° to −1.3°, near maximum range |
| 2,900–2,990 ft/s | average-gun presets of the above; IT 152/55 (APC), IT 203/53 (GP), DE 30.5 cm/50, DE 28 cm C/34, US 12"/50 | +11 to +19 ft/s | −0.5° to −1.0° |
| 2,850–2,871 ft/s | DE 15 cm/55, RU 130/50, FR 152/55, FR 330/50, IT 381/50, US 12"/50 (average gun) | 5 to 8 ft/s | −0.2° to −0.5° |

At fixed elevation: German 28 cm at 2,920 ft/s and 20°, 26,776 m with the
listing's arrays against 26,595 m with the article values (+0.68 %).

**Other differences from the article column.** The listing has an extra
first anchor `M(0) = 0.3` (the article column starts at Mach .5); the
remaining 42 assigned anchors are identical to the article column.

**Range of validity.** Slots 47–50 are unassigned too (the rest of
`DIM 50`). Above Mach 4.4 the loop runs out with X = 51 and the listing
stops with `?BAD SUBSCRIPT ERROR` at line 970; the port raises
`KdOutOfRange`. Below slot 0, line 970 at X = 1 extrapolates the first
segment (flat at 0.0825 for KD8).

### 4.2 `data/drag_tables/kd1.csv` — Gavre Law (Russian/Imperial era)

Source: article p. 68 column "MACH NO VS KD1 (GAVRE) LAW". Not
present in either BAS file. 48 anchor points spanning Mach 0.5–3.2
(5 subsonic anchors at 0.5/0.7/0.8/0.9/0.95, then 0.05 steps from
1.00 to 3.00, then 3.1 and 3.2). VERIFIED (v1.7 review, July 2026):
the shipped CSV was checked value-by-value against the article p. 68
scan (PDF page 20 of `Docs/Jurens_Ballistics/
Exterior_Ballistics_Jurens_1984.pdf`) — all 48 Mach anchors and all
48 KD values are byte-identical. An earlier revision of this
paragraph said "47 anchor points"; that was a miscount of the
two-sub-column layout (28 rows Mach 0.5-2.10 + 20 rows 2.15-3.2).

Added 2026-12-17. A second, independent typing of this column from the
scan lives in `tests/kd_reference/article_kd1_lines_140_200.bas`;
`tests/test_kd_drag_tables.py` compares the CSV with it slot for slot.
The CSV holds the column the way lines 140–200 of the listing would hold
it if it were typed in in place of KD8 (anchor *n* in slot *n*), which is
what the article tells the reader to do for other drag functions
(p. 61: "If values of other drag functions are required they can be
taken from the tabulations on page 67"), and the port applies the
listing's lookup to it unchanged. Two consequences: below Mach 0.5 line
970 EXTRAPOLATES the first segment (KD 0.0795 at Mach 0.5 falls to
0.0740 at Mach 0.3), it does not hold 0.0795; above Mach 3.2 the lookup
refuses (`KdOutOfRange`), as the listing would stop.

Not to be confused with "KD = 1 (SPHERE)" in the 2018 extended listing,
which is the article's sphere column resampled — a different function.

Use envelope: pre-WWI long-pointed naval projectiles, Tsarist-era
Russian guns, French 1880s-1900s school of design. Out-of-scope for
most WWII analyses but useful for the historian's Cold-War-precursor
work. (Flagged 2026-12-17: this paragraph has no page reference and has
not been traced to the article. The table page labels the column only
"KD1 (GAVRE) LAW"; the article's discussion of drag functions on
pp. 49–60 was not re-read for the 2026-12 revision. Treat it as
unverified until someone cites a page.)

### 4.3 `data/drag_tables/kd7.csv` — blunt-nose / pre-modern AP

Source: article p. 68 column "MACH NO VS KD7 FUNCTION". 24 sparse
anchor points spanning Mach 0.5–4.5. We carry the article-original
sparse anchors here, NOT mksheppard's 2018 densified version, to
preserve primary-source provenance.

Corrected 2026-12-17: the 2018 version is a LINEAR resample onto a
0.05-Mach grid, not a cubic one as this paragraph used to say (every
node within 5e-7 of straight-line interpolation between these anchors).
Because ten of the anchors are off that grid (.809 .84 .875 .925 .94
1.02 1.06 1.165 1.235 2.72) the resample cuts their corners: the two
tables differ by up to 12.8 % in KD (at Mach 0.94).

As with KD1, the CSV holds the column the way lines 140–200 would
(anchor *n* in slot *n*) and the listing's lookup is applied unchanged:
flat at 0.046 below Mach 0.5 (the first two KDs are equal), refusal
above Mach 4.5. A second, independent typing is in
`tests/kd_reference/article_kd7_lines_140_200.bas` and is compared with
the CSV by the tests.

The heading's "blunt-nose / pre-modern AP" (and §4.1's former heading
"modern AP / hood-cap streamlined") have no page reference and have not
been traced to the article; the table pages label the columns only "KD7
FUNCTION" and "KD8 FUNCTION". The one statement found in the pages
re-read (p. 61, of the 16 in/45 Mk 5 shell): "As the projectile is quite
'new,' we will assume drag function type 8". Treat the characterisations
as unverified until someone cites a page.

## 5. Drag tables NOT shipped this cycle — and why

### 5.1 KD2 — known typesetting error in the article

The article's p. 67 column labeled "MACH NO VS KD2 FUNCTION" prints
**byte-for-byte the same Mach/Cd pairs as the KD8 column to its right**
(both span Mach 0.5 → 4.4 with the identical 46-row sequence
`0.0825, 0.0825, …, 0.0735`). This is almost certainly a typesetting
error in the *Warship International* 1984 edition — KD2 and KD8 are
distinct US Navy drag laws in primary BuOrd material.

We refuse to ship a known-wrong table. If the historian needs KD2 for
a specific research case, the recommended path is to source it from a
US Navy BuOrd Manual scan or Hatcher's *Notebook* and add it as a
follow-on data drop, with the YAML `_sources` block citing the primary.

### 5.2 KD3, KD4, KD5, KD6 — not present in this article

The v1.7 checkpoint speculatively listed "KD1 through KD8" as the
public-domain naval drag-function family. The Jurens 1984 article
publishes only KD1, KD2, KD7, KD8 (plus KD-1938-Law, KD-1940-Law,
KD-Sphere, KD-Arrow). KD3/KD4/KD5/KD6 require primary-source extraction
from US Navy material outside this article and are deferred.

### 5.3 KD-1938-Law, KD-1940-Law, KD-Sphere, KD-Arrow — not currently exposed

Tabulated in the article but out-of-scope for naval-AP analysis:
KD-Sphere is for round shot (pre-modern artillery), KD-Arrow is for
long-rod sabots (post-WWII tank ammunition), KD-1938/1940-Law are US
Army artillery laws (different envelope). They can be added as
`data/drag_tables/{sphere,arrow,kd1938,kd1940}.csv` if the historian
needs them.

## 6. Worked examples, published runs, and how the port is tested

(Rewritten 2026-12-17. The earlier text described a planned harness and
said the article offered only graphical examples; it also gave the
figures' PDF pages as 15–17, which are 16–18.)

### 6.1 Numbers the original program printed

These are the only anchors that tie anything in this repository to the
program as its author ran it.

**Article, pp. 61–62 ("Examples of Actual Use of the Program").** US
16 in/45 (Colorado class): mass 1016.057 kg, initial velocity 768.096
m/s, caliber 406.4 mm, elevation 46.4166°, drag function type 8, US
standard density, "auto set" with error tolerance .01 m/s, air density
factor 1.00, altitude 0, starting interval .10 s. Printed results:

| form factor | article | 1984 listing, same inputs |
|---|---|---|
| 1.00 | "about 36893 Meters" | 36,902 m |
| .95 | 37,774 m | 37,744 m |
| .9868 | 37,116 m, 481.4 m/s, 56.391°, 97.27 s | 37,120 m, 481.6 m/s, 56.404°, 97.27 s |

The small differences are expected: the article says (p. 61) that its
examples "were run on an earlier version of the program than the one
listed" and that results "should be very close to being identical".

**NavWeaps forum, as quoted in `Docs/v1.7-exterior-ballistics-prompt.md`.**
(a) 768 m/s, 30°, 406 mm, 1016 kg, form factor 0.925, US pre-1945 →
32,857 m, 450.0 m/s, 40.79°, 68.46 s. (b) 7.5 cm KwK 40: 790 m/s, 0.5°,
75 mm, 6.8 kg, form factor 0.925, ICAO → 1032 m, 701.8 m/s, 1.39 s. The
quote does not record the interval settings. With a starting interval
of 0.01 s, auto-set "Y" and tolerance 0.005 m/s the 1984 listing prints
every one of those seven values to the last digit quoted (the listing
prints the angle as −40.7888754; the quote gives it as 40.79). That
combination is the only one, on a grid of 16 intervals × (fixed + 13
tolerances), that prints all four values of run (a). The settings are
therefore inferred, not documented.

The article's figures 5–7 (pp. 64–66, PDF pages 16–18) are nomographs
and are not used as fixtures.

### 6.2 Three references, and what each is checked against

1. **The listing executed as text.** `tests/kd_reference/applesoft.py` is
   a small Applesoft interpreter; it runs
   `Ballistics_Jurens_1984_Original.BAS` unchanged. Checked against §6.1:
   it prints the forum runs exactly and the article example as above.
   (It is an emulation — IEEE doubles, the C library's transcendental
   functions — not an Apple II. Rounding every operation to Applesoft's
   32-bit mantissa moves results by under 1 part in 10^7.)
2. **A Python transcription of the listing**,
   `tests/kd_reference/jurens_3pass.py`, with its outputs for seventeen
   scenarios frozen under `tests/fixtures/kd_solver/`. Checked against
   (1): identical to 12 significant digits on every scenario. It reads
   its drag arrays from the listing's text (KD8) or from independent
   typings of the article columns (KD1, KD7), never from
   `data/drag_tables/`.
3. **The product solver** (`src/alpheidae/ballistics/kd/`, RK45). Checked
   against (2): within 0.1 % at a fixed 0.05 s interval (observed worst
   0.041 % in range) and to 1 part in 10^6 once the listing's step error
   is extrapolated away; and separately against the listing's table
   lookup and atmosphere lines run as text, value for value.

The product solver is NOT expected to match §6.1, and the tests say by
how much it does not: −0.40 % (forum a), −0.49 % (forum b) and −0.97 %
(article) in range, because those runs used auto-set intervals (§3.3).

### 6.3 Published range tables

`tools/validate_kd_vs_range_tables.py` compares the solver with the
range tables in `data/range_tables/`; its output is
`Docs/v1.7-kd-validation-report.txt`. `tools/fit_form_factor.py` fits a
form factor per table row ("scatter" in its output is the full spread,
(max − min) / median, not a standard deviation).

The Iowa 16"/50 table is the best-conditioned check. On the nine-row
table shipped through v1.7 (two-decimal elevations) the fit gives a
median form factor of 0.9944 with a spread of 3.09 % — the "FF = 0.99,
3.09 % scatter" quoted in the v1.7 documents, pinned by
`tests/test_kd_solver.py::test_fit_tool_iowa_nine_row_headline`. That
table was replaced on 2026-12-17 by a 27-row one with four-decimal
elevations; on it the tool gives a median of 0.9919, with every row
from 4,000 yd outwards between 0.985 and 1.009 (the 1,000 and 2,000 yd
rows, 1.077 and 1.058, are too short to constrain a form factor and
raise the tool's all-row spread to 9.3 %).

Three angle-of-fall cells of the nine-row table — 5.01° at 10,000 yd,
47.73° at 40,000 yd, 51.23° at 42,345 yd — were inconsistent with the
same rows' elevation, time of flight and maximum ordinate (the first is
smaller than its own elevation, which no trajectory with drag allows).
The solver and the 1984 listing both give 5.73°, 45.9° and 53.7° for
those rows. The 27-row table reads 5.70°, 45.47° and 53.23°.

Any number in this section depends on the range tables as they stood
when it was written; rerun the two tools after a table changes.

## 7. Append-only changelog

**v1.7 cycle, 2026-05-09**: initial commit of provenance doc + KD1/KD7/
KD8 CSVs + sub-package skeleton.

**2026-12-17 — audit corrections.** Sections corrected in place are
marked "Corrected / Rewritten / Added / Flagged 2026-12-17" where they
stand; this entry lists them so the earlier wording stays traceable.

- §1: page range "pp. 56–69" → "pp. 49–72" (the scan's page numbers).
- §2: the 2018 extended listing's tables are linear resamples, not cubic;
  its search loop still stops at slot 50; both files are Applesoft.
- §3.3: replaced "the math is identical physics" with the measured
  relation between RK45 and the listing's stepping, including the
  0.4–1.0 % range step error in every published run of the original
  program and its effect on form factors.
- §4.1: **decision reversed.** Previously `kd8.csv` carried the article's
  values (.109 .108 .106 .105) in the four array slots the listing
  leaves unassigned, and this document described that as fixing a bug
  that "would have produced zero or negative drag". Both are withdrawn.
  The CSV now holds the listing's arrays (slots 37–40 = 0) and the lookup
  is the listing's loop, per the project rule that the port reproduces
  the source program's behaviour; and the bug's actual effect is KD =
  0.104 × Mach / 2.75 for 2.5 < Mach ≤ 2.75 (positive, up to 14.8 % low).
  Numerical effect on the shipped guns is tabulated in §4.1.
- §4.2, §4.3: lookup semantics for the article tables stated (first-
  segment extrapolation, refusal above the last anchor); "cubic" → linear
  for the 2018 KD7 table; unsourced "use envelope" wording flagged.
- §6: rewritten — the article does contain a numerical worked example
  (pp. 61–62); forum runs and how they are reproduced; the three
  references and what each is checked against; figures are PDF pages
  16–18, not 15–17.
- Code changes of the same date, for the record: drag-table CSVs moved to
  a `slot,mach,kd` format (one row per array slot); table lookup above
  the last anchor raises `KdOutOfRange` instead of holding the last
  value, and below the first anchor follows line 970 instead of holding
  the first value; the density laws are no longer clamped at altitude 0
  (the listing does not clamp them); the deg/rad constant is the
  listing's `RD = 57.295779513`; upper limits on projectile mass and
  caliber removed (the listing has none); every refusal is one exception
  type, `KdOutOfRange`; and the estimator's own modelling choices — KD8,
  form factor 1.0, density law by nation, which are this project's and
  not Jurens's — now live in one function,
  `alpheidae.ballistics.kd.estimate_at_range`.
