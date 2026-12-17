# Range-table verification record

Checked 2026-12-17. This is the record of where every range table in
`data/range_tables/` comes from, what it was compared with, what was
corrected and why, and which figures on the NavWeaps gun pages differ from
the documents NavWeaps cites.

A range table gives, for one gun, one shell and **one muzzle velocity**, the
elevation, time of flight, striking velocity and angle of fall at a series of
ranges. Alpheidae looks up the striking velocity and angle of fall in these
tables, so a wrong cell becomes a wrong penetration result. Nothing in the
shipped tables is interpolated, smoothed or estimated: every cell is a figure
printed in the source named for it, and the printed rows themselves are kept
in `Docs/reference_range_tables/transcriptions/`.

Contents

1. Sources and how they were read
2. The shipped tables at a glance
3. Corrections to tables that were already shipped
4. NavWeaps errata
5. Table-by-table record
6. Printed rows that a range table cannot hold
7. What was not resolved or not checked against a primary
8. Reference tables

---

## 1. Sources and how they were read

**BuOrd Ordnance Pamphlet 770**, *16-Inch Range Table, 2,500 F.S. Initial
Velocity to 42,345 Yards, Weight of Projectile = 2700 Pounds*, October 1941.
<https://www.eugeneleeslover.com/USN-GUNS-AND-RANGE-TABLES/OP-770.pdf>
(a scan; printed page = PDF page − 1). The full table, every 100 yd. Nine
rows were read from the page images. Explanatory Note 5 (p.2) states the
standard atmosphere of the table: surface air density 1.2034 kg/m³,
corresponding to 59 °F, barometer 29.53 in and 78 % humidity.

**BuOrd Ordnance Pamphlet 1188**, *Abridged Range Tables for U.S. Naval
Guns*, 13 June 1944.
<https://www.eugeneleeslover.com/ENGINEERING/OP1188/OP1188_Abridged_Range_Tables_1944.pdf>
(a scan, 75 PDF pages, one table to a page, rows every 2,000 yd; each page
names in its footer the full range table it abridges, e.g. "Data from O. P.
770"). Twenty-one pages were transcribed. Each was read by eye from the page
image, and every row's digits were then compared with the text layer of the
scan (an independent machine reading). Where the two differed, the text layer
was visibly corrupt (`1,J57` for 1,157, `]2 39` for 12 39) and the image was
looked at again, enlarged where the print is faint. Page 40a is a
hand-lettered insert (Change 1) with no usable text layer; it has a single
reading.

**John Campbell, *Naval Weapons of World War Two*** (Conway Maritime Press,
1985). In copyright: only tabulated figures are transcribed, cited by the
page of the printed book. The pages were read from page images of a scanned
copy. For the British guns Campbell prints degrees and minutes; for the
Japanese, French and Italian guns decimal degrees with ranges in metres and
yards.

**NavWeaps** gun pages (<https://www.navweaps.com/Weapons/>), retrieved
2026-12-17. A secondary source: its tables are transcriptions of the
documents above and of Admiralty range tables. It was used in two ways - as
an independent second reading of the U.S. pamphlets and of Campbell, and,
where no better source was reached, as the source of the shipped figures.

**Conversions.** Degrees and minutes are converted to decimal degrees
(degrees + minutes/60) and written to four decimals. Nothing else is
converted. Tables whose original is metric are shipped with the **yard and
ft/s figures the source prints** (for example 5,470 yd for 5,000 m, which is
5,468 yd exactly); the metre and m/s figures are in the transcriptions.

**Rows left out.** A row can serve the program only if it has a striking
velocity and an angle of fall. Rows without them, rows past maximum range
(the high-angle branch of three 6-inch tables) and cells printed as
approximations are not in the CSVs; they are listed in section 6 and remain
in the transcriptions.

`tools/build_range_tables.py` rebuilds 33 of the 37 CSVs from their
transcriptions (the British 14-in Mk VIIB, German 28 cm and 38 cm and French
380 mm tables have no transcription yet and stand as they were), and
`tests/test_range_table_data.py` pins every table (row count, a digest of all
cells, and named cells) so that a figure cannot change unnoticed.

---

## 2. The shipped tables at a glance

"Primary" = a U.S. Navy pamphlet read from the page image. "Printed book" =
Campbell, read from a page image. "Secondary" = figures as NavWeaps prints
them.

| Table id | Rows | Source of the figures | Cross-check |
|---|---|---|---|
| `us_16in_50_mk7__ap_mk8__mv2500` | 27 | Primary: OP 1188 p.61 + OP 770 | NavWeaps: 3 errors (section 4) |
| `us_16in_45_mk6__ap_mk8__mv2300` | 20 | Primary: OP 1188 p.51 | NavWeaps agrees at 4 shared ranges; 1 doubtful NavWeaps row |
| `us_16in_45_mk5__ap_mk5__mv2520` | 22 | Primary: OP 1188 p.52 | NavWeaps: 2 differences |
| `us_16in_45_mk5__ap_mk3__mv2600` | 21 | Primary: OP 1188 p.53 | NavWeaps (another document): 1 difference |
| `us_14in_50_mkb__ap_mk16__mv2700` | 22 | Primary: OP 1188 p.49 | NavWeaps: 1 error |
| `us_14in_45_mk1__ap_1400lb__mv2600` | 20 | Primary: OP 1188 p.44 | NavWeaps agrees (7 rows) |
| `us_12in_50_mk7__ap_mk15__mv2900` | 18 | Primary: OP 1188 p.36 | NavWeaps agrees (8 rows) |
| `us_8in_55_mk12__ap_mk21__mv2500` | 17 | Primary: OP 1188 p.28 | NavWeaps: 1 error |
| `us_8in_55_mk12__ap_mk19__mv2700` | 17 | Primary: OP 1188 p.30 | NavWeaps: 2 errors |
| `us_8in_55_mk12__hc_mk24__mv2700` | 17 | Primary: OP 1188 p.34 | NavWeaps: 2 errors |
| `us_8in_55_mk9__ap_mk19__mv2800` | 18 | Primary: OP 1188 p.29 | NavWeaps agrees (9 rows) |
| `us_8in_55_mk9__hc_mk24__mv2800` | 17 | Primary: OP 1188 p.33 | NavWeaps: 1 error |
| `us_6in_47_mk16__ap_mk35__mv2500` | 15 | Primary: OP 1188 p.17 | NavWeaps: 2 errors |
| `us_6in_47_mk16__common_mk28__mv2800` | 15 | Primary: OP 1188 p.18 | NavWeaps: 1 error |
| `us_6in_47_mk16__hc_mk34__mv2665` | 13 | Primary: OP 1188 p.21 | NavWeaps: 3 errors |
| `us_6in_53_mk12__sp_common_mk27__mv3000` | 14 | Primary: OP 1188 p.24 | NavWeaps agrees (7 rows) |
| `us_6in_53_mk12__hc_mk34__mv3000` | 15 | Primary: OP 1188 p.27 | NavWeaps: 2 errors |
| `br_16in_45_mk1__apc_mkib__mv2525` | 8 | Printed book: Campbell p.21 | NavWeaps agrees to its 0.1° (1 rounding slip) |
| `uk_16in_45_mk2__apc__mv2400` | 8 | Printed book: Campbell p.24 | NavWeaps agrees to its 0.1° (1 rounding slip) |
| `br_15in_42_mk1__apc_4crh__mv2400` | 6 | Printed book: Campbell p.27 | NavWeaps agrees |
| `uk_8in_50_mk8__sapc_mk1b__mv2725` | 6 | Printed book: Campbell p.31 | NavWeaps: 1 error |
| `uk_6in_50_mk23__cpbc__mv2700` | 5 | Printed book: Campbell p.34 | NavWeaps agrees to its 0.1° (1 rounding slip) |
| `it_381mm_50_m1934__palla__mv2789` | 6 | Printed book: Campbell p.321 | NavWeaps rounds 3 angles |
| `br_15in_42_mk1__apc_6crh__mv2400` | 7 | Secondary: NavWeaps (O.U. 6090 (D) Table 381) | Campbell p.27 agrees, all rows |
| `br_15in_42_mk1__apc_6crh__mv2575` | 10 | Secondary: NavWeaps (O.U. 6090 (D) Table 505) | Campbell p.27 agrees except 1 cell (left empty) |
| `br_15in_42_mk1__apc_4crh__mv2450` | 8 | Secondary: NavWeaps (ADM 186/236 Table 4) | none available |
| `br_14in_45_mk7__apc_mkviib__mv2400` | 8 | Secondary: NavWeaps (B.R. 980 (Y)) | none available |
| `jp_46cm_45_t94__type91_apc__mv2559` | 6 | Secondary: NavWeaps | Campbell p.180 agrees except 1 NavWeaps slip |
| `jp_41cm_45_3yt__type91_apc__mv2559` | 6 | Secondary: NavWeaps | Campbell p.181 agrees, all rows |
| `jp_36cm_45_t41__type91_apc__mv2526` | 6 | Secondary: NavWeaps | Campbell p.183 agrees, all rows |
| `jp_203_50_3ns_no2__type91_ap__mv2740` | 5 | Secondary: NavWeaps | Campbell p.186 agrees, all rows |
| `jp_155_60_3ns__type91_ap__mv3018` | 5 | Secondary: NavWeaps | Campbell p.188 agrees, all rows |
| `fr_380mm_45_m1935__opfk_mle1936__mv2723` | 6 | Secondary: NavWeaps | Campbell p.283 agrees, all rows |
| `fr_330mm_50_m1931__opfk_mle1935__mv2854` | 6 | Secondary: NavWeaps | Campbell p.287 agrees, all rows |
| `de_38cm_skc34__pzgr_l44__mv2690` | 7 | Secondary: NavWeaps | Campbell p.229, scan text only |
| `de_28cm_skc34__pzgr_l44__mv2920` | 8 | Secondary: NavWeaps | Campbell, scan text only |
| `ru_305mm_52_m1907__apc_m1911__mv2500` | 12 | Secondary: NavWeaps (no source named) | none found |

Thirty-seven tables. No official range table (the Admiralty, Japanese, French,
German, Italian or Russian document itself) was seen for any non-U.S. gun.

---

## 3. Corrections to tables that were already shipped

### 3.1 US 16-inch/50 Mark 7, AP Mark 8, 2,500 ft/s

The nine-row table had been copied from NavWeaps' "Range" table. It is now
the primary transcription (27 rows). The nine original ranges are all still
present. Changes to the cells of those nine rows:

| Range (yd) | Cell | Was | Now | Printed in OP 770 / OP 1188 p.61 |
|---|---|---|---|---|
| 10,000 | angle of fall | 5.01 | 5.7000 | 5° 42′ (OP 770 p.14) |
| 40,000 | angle of fall | 47.73 | 45.4667 | 45° 28′ (OP 770 p.44) |
| 42,345 | angle of fall | 51.23 | 53.2333 | 53° 14′ (OP 770 p.46) |
| 5,000 | elevation | 2.36 | 2.3550 | 2° 21.3′ |
| 10,000 | elevation | 5.05 | 5.0483 | 5° 02.9′ |
| 15,000 | elevation | 8.16 | 8.1550 | 8° 09.3′ |
| 15,000 | angle of fall | 9.78 | 9.7833 | 9° 47′ |
| 20,000 | elevation | 11.77 | 11.7767 | 11° 46.6′ |
| 20,000 | angle of fall | 14.92 | 14.9167 | 14° 55′ |
| 25,000 | elevation | 16.03 | 16.0283 | 16° 01.7′ |
| 25,000 | angle of fall | 21.12 | 21.1167 | 21° 07′ |
| 30,000 | elevation | 21.11 | 21.1133 | 21° 06.8′ |
| 35,000 | elevation | 27.37 | 27.3717 | 27° 22.3′ |
| 35,000 | angle of fall | 36.27 | 36.2667 | 36° 16′ |
| 40,000 | elevation | 36.08 | 36.0833 | 36° 05′ |

The first three are corrections of error. NavWeaps' 47.73 is OP 770's figure
for 41,000 yd (47° 44′). NavWeaps' own
penetration tables on the same page give 5.7, 45.47 and 53.25 for the same
three ranges. The other twelve changes are the same printed figures carried
to four decimals instead of two; the largest is 0.007°. Time of flight,
striking velocity and maximum ordinate of the nine rows are unchanged.

Eighteen rows were added: 1,000, 2,000, 4,000, 6,000, 8,000, 12,000, 14,000,
16,000, 18,000, 22,000, 24,000, 26,000, 28,000, 32,000, 34,000, 36,000,
38,000 and 42,000 yd, all from OP 1188 p.61.

The sidecar used to say the table was computed for the ICAO standard
atmosphere at sea level. OP 770 Note 5 says otherwise (section 1); the sidecar
now records the pamphlet's statement and sets `atmosphere: unknown`, because
the data model has no value for the BuOrd standard.

### 3.2 Japanese 46 cm/45 Type 94, Type 91 APC, 2,559 ft/s

- Range of the second row: **10,840 → 10,940 yd**. NavWeaps prints "10,840
  yards (10,000 m)"; Campbell p.180 prints 10,940 yd, and 10,000 m is
  10,936 yd. The other cells of the row (5.4°, 7.2°, 2,034 ft/s) are unchanged.
- Three rows added that both sources print and the table lacked: 21,870 yd
  (12.6°, 1,709 ft/s, 16.5°), 27,340 yd (17.2°, 1,608 ft/s, 23.0°) and
  32,810 yd (23.2°, 1,558 ft/s, 31.4°).
- Sidecar statements removed because nothing supports them: that the
  time-of-flight figure came from "O-45(N)" (NavWeaps says its table merges
  two data sets from Campbell, and reports that O-45(N) found no range
  tables for this gun); that the underlying source is a named proving-ground
  table; and the shell weights, which were the wrong way round (NavWeaps:
  Type 91 3,215 lb, Type 1 3,219 lb).

### 3.3 British 14-inch/45 Mark VII, 2,400 ft/s

No cell changed: all 40 cells of the 8 rows equal NavWeaps' table from B.R.
980 (Y). One sentence of the sidecar was corrected: NavWeaps prints the
38,560-yd maximum range at 40° against a muzzle velocity of 2,483 ft/s (the
recorded new-gun figure), not 2,475 ft/s (the mounting handbook's nominal
figure).

### 3.4 Two tables retired

`br_15in_42_mk1__apc_mkxviib_6crh__mv2458` and
`jp_41cm_45_3yt__type91_apc__mv2645` were not range tables. Their rows were
the range, angle-of-descent and striking-velocity columns of the Lundgren and
Worth penetration tables on NavWeaps
(<https://www.navweaps.com/index_nathan/Penetration_Britain.php>,
`Penetration_Japan.php`), which are computed, run in straight-line segments
between a few anchor points, and are for muzzle velocities - 2,458 and
2,645 ft/s - that no published range table of either gun uses. Each also had
a row at 0 yd whose elevation of 0 (and, in the British table, time of flight
of 0) is in no source.

They are replaced by the published tables: for the British 15-inch 6crh shell
the official tables at 2,400 ft/s (standard charge) and 2,575 ft/s (super
charge), and for the Japanese 41 cm the table at 780 m/s (2,559 ft/s). For
scale: at 20,000 yd the retired British table gave 1,613 ft/s and 17.2°; the
official 2,400 ft/s table gives 1,556 ft/s and 18.33°.

---

## 4. NavWeaps errata

Figures on NavWeaps gun pages (as retrieved 2026-12-17) that differ from the
document NavWeaps itself cites for the table, or from Campbell where NavWeaps
gives his figures. "Printed" is what the cited document prints; the page was
read from its image in every case.

### 4.1 Errors (the cited document prints a different figure)

| NavWeaps page (`Weapons/<name>.php`) and table | Range (yd) | Cell | NavWeaps | Printed | Where |
|---|---|---|---|---|---|
| `WNUS_16-50_mk7`: 16"/50 Mark 7, AP Mark 8, 2,500 fps | 10,000 | angle of fall | 5.01 | 5° 42′ = 5.70 | OP 770 p.14; OP 1188 p.61 |
| | 40,000 | angle of fall | 47.73 | 45° 28′ = 45.47 | OP 770 p.44; OP 1188 p.61 |
| | 42,345 | angle of fall | 51.23 | 53° 14′ = 53.23 | OP 770 p.46; OP 1188 p.61 |
| `WNUS_16-45_mk5`: 16"/45 Mark 5 and Mark 8, AP Mark 5, 2,520 fps | 14,000 | striking velocity | 1,833 | 1,835 | OP 1188 p.52 |
| | 36,000 | maximum ordinate | N/A | 20,160 ft | OP 1188 p.52 |
| `WNUS_14-50_mk11`: 14"/50 Mark 7, Mark 11 and Mark B, AP Mark 16, 2,700 fps | 4,000 | angle of fall | 1.67 | 1° 46′ = 1.77 | OP 1188 p.49 |
| `WNUS_12-50_mk7`: 12"/50 Mark 7, HC Mark 16, 3,000 fps | 10,000 | angle of fall | 5.83 | 5° 05′ = 5.08 | OP 1188 p.40a |
| | 12,000 | striking velocity | 1,731 | 1,888 | OP 1188 p.40a |
| `WNUS_8-55_mk12-15`: 8"/55 Marks 12 and 15, AP Mark 21, 2,500 fps | 20,000 | time of flight | 32.77 | 37.22 | OP 1188 p.28 |
| same page, AP Mark 19 / SP Common Mark 17 / Common Mark 15, 2,700 fps | 16,000 | time of flight | 20.41 | 26.41 | OP 1188 p.30 |
| | 20,000 | elevation | 14.64 | 15° 38.5′ = 15.64 | OP 1188 p.30 |
| same page, HC Marks 24 and 25, 2,700 fps | 16,000 | striking velocity | 1,376 | 1,256 | OP 1188 p.34 |
| | 26,000 | time of flight | 59.52 | 59.53 | OP 1188 p.34 |
| `WNUS_8-55_mk9`: 8"/55 Marks 9, 10, 11, 13 and 14, HC Marks 24 and 25, 2,800 fps | 26,000 | striking velocity | 1,147 | 1,121 | OP 1188 p.33 |
| `WNUS_6-47_mk16`: 6"/47 Mark 16, AP Mark 35, 2,500 fps | 6,000 | elevation | 3.22 | 3° 19.8′ = 3.33 | OP 1188 p.17 |
| | 10,000 | elevation | 6.26 | 6° 39.1′ = 6.65 | OP 1188 p.17 |
| same page, Common Mark 28, 2,800 fps | 27,520 | elevation | 46.60 | 48° 30′ = 48.50 | OP 1188 p.18 |
| same page, HC Mark 34, 2,665 fps | 10,000 | maximum ordinate | 1,457 ft | 1,157 ft | OP 1188 p.21 |
| | 16,000 | elevation | 16.17 | 16° 49′ = 16.82 | OP 1188 p.21 |
| | 22,000 (high-angle row, 57° 30′) | angle of fall | 59.75 | 69° 45′ = 69.75 | OP 1188 p.21 |
| `WNUS_6-53_mk12`: 6"/53 Marks 12, 14, 15 and 18, HC Mark 34, 3,000 fps | 6,000 | angle of fall | 3.05 | 3° 11′ = 3.18 | OP 1188 p.27 |
| | 24,000 | striking velocity | 1,105 | 1,087 | OP 1188 p.27 |
| `WNBR_8-50_mk8`: Britain 8"/50 Mark VIII, SAPC, 2,725 fps | 29,000 | angle of fall | 78.9 | 56° 37′ = 56.6 | Campbell p.31 |
| `WNJAP_18-45_t94`: the 46 cm/45 Type 94 (the page is titled "Japan 40 cm/45 (15.7") Type 94"), APC, 2,559 fps | (the 10,000 m row) | range | 10,840 yards | 10,940 yd | Campbell p.180 |

Four of the wrong striking velocities are figures that belong to another row
of the same table (1,731, 1,376, 1,147 and 1,105 are the printed values for
14,000, 14,000, 20,000 and 26,000 yd), as does the 47.73 of the 16"/50 table
(the printed angle of fall for 41,000 yd).

The 12"/50 HC entries rest on a single reading of a hand-lettered page.

### 4.2 Rounding and citation slips (no effect on a table here)

| NavWeaps page and table | Item | NavWeaps | Printed |
|---|---|---|---|
| `WNUS_16-50_mk7`, AP Mark 8 | elevation at 20,000 yd | 11.77 | 11° 46.6′ = 11.777 (truncated, not rounded) |
| `WNUS_16-45_mk5`, AP Mark 5 | page cited | "OP 1188 page 51" | the table is on p.52; p.51 is the 2,700-lb table |
| `WNBR_16-45_mk1`: 16"/45 Mark I, AP, 2,525 fps | elevation at 15,000 yd | 8.5 | 8° 25.9′ = 8.43 (Campbell p.21) |
| `WNBR_16-45_mk2`: 16"/45 Marks II, III and IV, AP | elevation at 5,000 yd | 2.5 | 2° 33.9′ = 2.57 (Campbell p.24) |
| `WNBR_6-50_mk23`: 6"/50 BL Mark XXIII, CPBC, 2,700 fps | elevation at 5,000 yd | 2.3 | 2° 22.7′ = 2.38 (Campbell p.34) |
| `WNIT_15-50_m1934`: Italy 381 mm/50, APC | angle of fall at 15,000 m | 8.7 | 8.65 (Campbell p.321) |
| | elevation at 25,000 m | 14.5 | 14.45 |
| | elevation at 35,000 m | 24.7 | 24.65 |

Slips in the metric halves of cells, which the tables here do not use, were
noticed but not collected systematically: for example "1,618 fps (305 mps)"
(12"/50 AP, 16,000 yd), "7,670 ft (234 m)" (16"/45 Mark 6, 25,000 yd),
"11,606 ft (5,162 m)" and "16,936 ft (3,538 m)" (14"/50 Mark 4).

### 4.3 Differences that are not settled

| NavWeaps page and table | Item | NavWeaps | Other source | Status |
|---|---|---|---|---|
| `WNUS_16-45_mk6`: 16"/45 Mark 6, AP Mark 8, 2,300 fps (from OP 757) | the 36,800-yd row | elevation 36.08 | OP 1188 p.51 has 39° 25′ at 36,000 yd and 45° 22′ at 36,900 yd | 36.08 cannot be right, but OP 757 was not seen; the row is not used |
| `WNUS_16-45_mk1`: 16"/45 Mark 1, AP Mark 3, 2,600 fps (from "Range and Ballistic Tables 1935") | maximum ordinate at 39,600 yd | 35,669 ft | OP 1188 p.53: 35,699 ft | two different documents; the 1935 tables were not seen. The shipped table has 35,699 |
| `WNBR_15-42_mk1`: 15"/42 Mark I, 6crh, 2,575 fps (O.U. 6090 (D) Table 505) | time of flight at 25,000 yd | 39.68 s | Campbell p.27: 39.86 s | official table not seen; the cell is left empty |
| same page, 6crh, 2,400 fps (O.U. 6090 (D) Table 381) | maximum ordinate at 30,000 yd | "13,350 feet (4,867 m)" | Campbell prints no maximum ordinate | the two halves disagree (4,867 m = 15,968 ft); the feet figure is shipped, unverified |

---

## 5. Table-by-table record

### 5.1 U.S. Navy tables from OP 1188 (and OP 770)

All are read from page images. "Text layer" is the number of rows whose
digits are identical in the scan's text layer; the rows named are those where
the text layer is corrupt and the image decided. Angles are printed in
degrees and minutes (tenths of a minute for elevation in the lower part of
each table).

| Table id | Page: heading; footer | Rows printed / shipped | Text layer | NavWeaps comparison |
|---|---|---|---|---|
| `us_16in_50_mk7__ap_mk8__mv2500` | p.61: 16-IN. 50-CAL. GUN, 2700-Lb. A. P. Projectile, I. V. 2500 f. s. (Service Charge); "Data from O. P. 770" | 23 / 23, plus 4 rows from OP 770 | 21 of 23 (1,000; 14,000 yd) | 9 rows: 3 errors, 1 truncation (section 4) |
| `us_16in_45_mk6__ap_mk8__mv2300` | p.51: 16-IN. 45-CAL. GUN, 2700-Lb. A. P., I. V. 2300 f. s. (Service Charge); "Data from O. P. 757" | 20 / 20 | 19 of 20 (32,000 yd) | 4 of NavWeaps' 9 rows are at ranges this page prints; all 4 agree |
| `us_16in_45_mk5__ap_mk5__mv2520` | p.52: 16-IN. 45-CAL. GUN, 2240-Lb A. P., I. V. 2520 f. s. (Service Charge); "Data from O. P. 750" | 22 / 22 | 22 of 22 | 8 rows: 6 agree, 2 differ |
| `us_16in_45_mk5__ap_mk3__mv2600` | p.53: 16-IN. 45-CAL. GUN, 2100-Lb. A. P., I. V. 2600 f. s. (Service Charge); "Data from O. P. 519" | 21 / 21 | 17 of 21 (6,000; 10,000; 14,000; 24,000 yd) | NavWeaps' table is from another document; 2 shared rows, 1 difference |
| `us_14in_50_mkb__ap_mk16__mv2700` | p.49: 14-IN. 50-CAL. GUN, 1500-Lb. A. P., I. V. 2700 f. s. (Service Charge); "Data from O. P. 752" | 22 / 22 | 21 of 22 (30,000 yd) | 9 rows: 8 agree, 1 error |
| `us_14in_45_mk1__ap_1400lb__mv2600` | p.44: 14-IN. 45 & 50-CAL. GUNS, 1400-Lb. A. P., I. V. 2600 f. s. (Special Charge); "Data from O. P. 267" | 20 / 20 | 20 of 20 | 7 rows, all agree |
| `us_12in_50_mk7__ap_mk15__mv2900` | p.36: 12-IN. 50-CAL. GUN, 870-Lb. A. P., I. V. 2900 f. s. (Service Charge); "Data from O. P. 168" | 18 / 18 | 18 of 18 | 8 rows, all agree |
| `us_8in_55_mk12__ap_mk21__mv2500` | p.28: 8-IN. 55-CAL. GUN, 335-Lb. A. P., I. V. 2500 f. s. (Service Charge); "Data from O. P. 807" | 17 / 17 | 17 of 17 | 6 shared rows: 5 agree, 1 error |
| `us_8in_55_mk12__ap_mk19__mv2700` | p.30: 8-IN. 55-CAL. GUN, 260-Lb. A. P. & Common, I. V. 2700 f. s. (Special Charge); "Data from O. P. 243" | 17 / 17 | 17 of 17 | 7 rows: 5 agree, 2 errors |
| `us_8in_55_mk12__hc_mk24__mv2700` | p.34: 8-IN. 55-CAL. GUN, 260-Lb. H. C., I. V. 2700 f. s. (Service charge for 335-lb. projectile); "Data from O. P. 1041" | 17 / 17 | 14 of 17 (2,000; 14,000; 30,360 yd) | 10 rows: 8 agree, 2 errors |
| `us_8in_55_mk9__ap_mk19__mv2800` | p.29: 8-IN. 55-CAL. GUN, 260-Lb. A. P. & Common, I. V. 2800 f. s. (Service Charge); "Data based on 2,700 f. s. table, O. P. 243" | 18 / 18 | 18 of 18 | 9 rows, all agree |
| `us_8in_55_mk9__hc_mk24__mv2800` | p.33: 8-IN. 55-CAL. GUN, 260-Lb. H. C., I. V. 2800 f. s. (Service charge for 260-lb. projectile); "Data from O. P. 1095" | 17 / 17 | 17 of 17 | 7 rows: 6 agree, 1 error |
| `us_6in_47_mk16__ap_mk35__mv2500` | p.17: 6-IN. 47-CAL. GUN, 130-Lb. A. P., I. V. 2500 f. s. (Service Charge); "Data from O. P. 830 (1st Rev.)" | 17 / 15 | 17 of 17 | 8 rows: 6 agree, 2 errors |
| `us_6in_47_mk16__common_mk28__mv2800` | p.18: 6-IN. 47-CAL. GUN, 105-Lb. Common, I. V. 2800 f. s. (Service Charge); "Data from O. P. 564" | 17 / 15 | 16 of 17 (8,000 yd) | 8 rows: 7 agree, 1 error |
| `us_6in_47_mk16__hc_mk34__mv2665` | p.21: 6-IN. 47-CAL. GUN, 105-Lb. H. C., I. V. 2665 f. s. (Service charge for 130-lb. projectile); "Data from O. P. 1008" | 15 / 13 | 13 of 15 (6,000; 10,000 yd) | 8 rows: 5 agree, 3 errors |
| `us_6in_53_mk12__sp_common_mk27__mv3000` | p.24: 6-IN. 53-CAL. GUN, 105-Lb., 4.5-Cal. Common, I. V. 3000 f. s. (Service Charge); "Data from O. P. 112" | 14 / 14 | 14 of 14 | 7 rows, all agree |
| `us_6in_53_mk12__hc_mk34__mv3000` | p.27: 6-IN. 53-CAL. GUN, 105-Lb. H. C., I. V. 3000 f. s. (Service charge for 105-lb. projectile); "Data from O. P. 1026" | 15 / 15 | 10 of 15 (4,000; 6,000; 8,000; 16,000; 26,746 yd) | 7 rows: 5 agree, 2 errors |

Notes.

- **16-inch/50.** The four OP 770 rows (5,000, 15,000, 25,000, 35,000 yd; OP
  770 pp. 8, 18, 28, 38) were added so that the nine ranges of the earlier
  table all remain. OP 770 was also read at 10,000, 20,000, 30,000, 40,000
  and 42,345 yd (pp. 14, 24, 34, 44, 46); those five rows are identical in
  OP 770 and OP 1188, cell for cell. The table is for the new-gun velocity;
  NavWeaps gives 2,425 ft/s for an average gun, for which no table is shipped.
- **Which shell.** The pamphlet names projectiles by weight and type, not by
  Mark. The Marks in the table ids are NavWeaps' identifications of the same
  pages (it cites OP 1188 by page for each), except the 16-inch/45 "2100-Lb."
  page: that is the AP Mark 3 of the Mark 1 gun, which NavWeaps gives as
  2,100 lb as designed and 2,110 lb after the burster was packed more densely
  in the mid-1920s. The shell record carries 2,110 lb.
- **6-inch/53.** Page 24 is the table for the 4.5-calibre Common projectile
  (Special Common Mark 27 and Common Mark 24 are both 27.0 in long per
  NavWeaps). Page 23, for the 3.8-calibre Common, is a different table and is
  not used.
- **8-inch, 2,800 f.s. AP (p.29).** The page gives angles to whole minutes
  only and leaves the maximum-ordinate column blank; its footer says the data
  are based on the 2,700 f.s. table.
- **8-inch HC.** The two HC tables are told apart by their headings: 2,700
  f.s. with the service charge of the 335-lb projectile (the Mark 12/15 guns),
  2,800 f.s. with that of the 260-lb projectile (the Mark 9 gun).
- **High-angle rows.** Pages 17, 18 and 21 each print two rows beyond maximum
  range, where the range decreases as elevation rises. They are in the
  transcriptions and in section 6, not in the CSVs.
- **Atmosphere.** OP 1188 does not restate the standard on its table pages;
  the sidecars carry OP 770's statement and `atmosphere: unknown`.

### 5.2 Tables from Campbell (page images)

| Table id | Campbell page and heading | Rows | NavWeaps comparison |
|---|---|---|---|
| `br_16in_45_mk1__apc_mkib__mv2525` | p.21, 16in Mark I: APC shell, 2,525 f/s (770 m/s) | 8 | same 8 rows to 0.1°; 8.5 for 8° 25.9′ at 15,000 yd; four times of flight agree |
| `uk_16in_45_mk2__apc__mv2400` | p.24, 16in Marks II, III: APC shell, 2,400 f/s (731.5 m/s) | 8 | same 8 rows to 0.1°, caption without a muzzle velocity; 2.5 for 2° 33.9′ at 5,000 yd; no times of flight |
| `br_15in_42_mk1__apc_4crh__mv2400` | p.27, 15in Mark I: 1,920 lb (871 kg) shell, 2,400 f/s (731.5 m/s) | 6 | same 6 rows to two decimals, all agree; NavWeaps credits this book |
| `uk_8in_50_mk8__sapc_mk1b__mv2725` | p.31, 8in Mark VIII: 2,725 f/s (830.5 m/s) | 6 | same 6 rows to 0.1°; angle of fall 78.9 at 29,000 yd is wrong (56° 37′) |
| `uk_6in_50_mk23__cpbc__mv2700` | p.34, 6in BL Mark XXIII: 2,700 f/s (823 m/s) | 5 | same 5 rows to 0.1°; 2.3 for 2° 22.7′ at 5,000 yd |
| `it_381mm_50_m1934__palla__mv2789` | p.321: "Range and Elevation Data for 850m/s (2789f/s)" | 6 | same 6 rows; three angles rounded to 0.1° (section 4.2) |

Notes.

- Campbell prints elevation, angle of descent, time of flight and striking
  velocity for the British guns, and no maximum ordinate. The Italian table
  has no time of flight.
- The British tables are for the average-gun muzzle velocities (2,525, 2,400,
  2,725 and 2,700 ft/s), which the shell records list beside the new-gun
  figures. The exception is the 15-inch 4crh table at 2,400 ft/s: the shell
  record lists only 2,450 ft/s, the velocity of the 1916 table (section 5.3).
- Which shell the 8-inch and 6-inch tables are for is taken from the gun data
  on the same Campbell page (8-inch: 256 lb) and from NavWeaps' caption
  (6-inch: "CPBC 112 lbs. (50.8 kg)").
- NavWeaps' note to the 15-inch 4crh 2,400 ft/s table gives a range-table
  temperature of 70 °F, so that table has `atmosphere: admiralty_70F`.
- Italian 381 mm: the angle of fall rises from 26.1° at 30,000 m to 37.6° at
  35,000 m, a larger step than the rows before it. That is what the page
  prints. (The French 380 mm table in the same book has a step of the same
  kind in its last row, 27.2° to 38.1°; the French 330 mm table does not.)
  The shell is the 884.8 kg APC, which NavWeaps names "Palla". The shell
  record is `IT_381mm_palla`; until December 2026 its id was
  `IT_381mm_granata_perforante`, the name NavWeaps gives to the 824.3 kg
  SAPCBC shell.

### 5.3 Tables shipped as NavWeaps prints them

| Table id | NavWeaps table; source NavWeaps names | Rows shipped / printed | Second source |
|---|---|---|---|
| `br_15in_42_mk1__apc_6crh__mv2400` | "Using 1,938 lbs. (879 kg) 6crh APC or HE Shell MV of 2,400 fps (732 mps) using SC 280 standard charges"; O.U. 6090 (D), Table No. 381, March 1936 | 7 / 8 | Campbell p.27, image: all 7 rows agree to NavWeaps' two decimals |
| `br_15in_42_mk1__apc_6crh__mv2575` | "... MV of 2,575 fps (785 mps) using SC 300 Super Charges"; O.U. 6090 (D), Table No. 505, September 1941 | 10 / 10 | Campbell p.27, image: his 8 rows agree except the time of flight at 25,000 yd |
| `br_15in_42_mk1__apc_4crh__mv2450` | "Using 1,920 lbs. (871 kg) 4crh APC Mark Ia MV of 2,450 fps (747 mps) using MD 45 charges"; ADM 186/236, Table No. 4, September 1916 | 8 / 8 | none |
| `br_14in_45_mk7__apc_mkviib__mv2400` | "Ranges of APC Mark VIIb projectiles fired at MV = 2,400 fps (732 mps)"; B.R. 980 (Y) | 8 / 10 | none |
| `jp_46cm_45_t94__type91_apc__mv2559` | "Ranges of APC projectiles fired at 2,559 fps (780 mps)"; two data sets from Campbell | 6 / 13 | Campbell p.180, image: agrees except "10,840" |
| `jp_41cm_45_3yt__type91_apc__mv2559` | "Range of APC projectiles"; none named | 6 / 7 | Campbell p.181, image: all rows agree; headed Type 91 AP, 780 m/s |
| `jp_36cm_45_t41__type91_apc__mv2526` | "Range of APC Type 91 projectiles"; none named | 6 / 7 | Campbell p.183, image: all rows agree; headed Type 91 AP, 770 m/s |
| `jp_203_50_3ns_no2__type91_ap__mv2740` | "Range with 277 lbs. (125.6 kg) AP"; none named | 5 / 7 | Campbell p.186, image: all rows agree; headed Type 91 AP, 835 m/s (2,740 f/s) |
| `jp_155_60_3ns__type91_ap__mv3018` | "Range with 123 lbs. (55.87 kg) AP"; none named | 5 / 10 | Campbell p.188, image: all rows agree; headed Type 91 AP, 920 m/s |
| `fr_380mm_45_m1935__opfk_mle1936__mv2723` | "Range with 1,949 lbs. (884 kg) AP shell and a MV of 2,723 fps (830 mps)"; none named | 6 / 7 | Campbell p.283, image: all rows agree |
| `fr_330mm_50_m1931__opfk_mle1935__mv2854` | "Range with 1,235 lbs. (560 kg) SAPC"; none named | 6 / 7 | Campbell p.287, image: all rows agree; headed 870 m/s (2,854 f/s) |
| `de_38cm_skc34__pzgr_l44__mv2690` | "Range of Naval projectiles fired at 2,690 fps (820 mps)"; none named | 7 / 10 | Campbell p.229, scan text only: same figures |
| `de_28cm_skc34__pzgr_l44__mv2920` | "Range of projectiles fired at 2,920 fps (890 mps)"; none named | 8 / 9 | Campbell, scan text only: same figures |
| `ru_305mm_52_m1907__apc_m1911__mv2500` | "Range with 1,038 lbs. (470.9 kg) mod 1911 with MV of 2,500 fps (762 mps)"; none named | 12 / 12 | none found |

Notes.

- **Muzzle velocity of the Japanese, French and Italian tables.** Four of
  NavWeaps' captions give no muzzle velocity. The velocity in each table id is
  the one Campbell's heading states for the identical rows.
- **Muzzle velocities.** A table is for one muzzle velocity. The British
  15-inch 6crh tables are for the average-gun velocities 2,400 ft/s (standard
  charge) and 2,575 ft/s (super charge); NavWeaps gives the new-gun figures as
  2,449 and 2,638 ft/s and says the range tables use average-gun velocities.
  The Japanese 41 cm table is for 780 m/s (2,559 ft/s), the 36 cm table for
  770 m/s (2,526 ft/s; Campbell and NavWeaps give the shell 770-775 m/s), the
  20.3 cm table for 835 m/s (2,740 ft/s; NavWeaps lists 840 m/s for the gun).
  Each sidecar has a paragraph beginning "Muzzle velocity basis:". The shell
  records were brought into line in December 2026 and now carry these
  velocities (15-inch 6crh: 2,449 new gun, 2,400 average, 2,575 super charge;
  41 cm: 2,575 / 2,559; 36 cm: 2,543 / 2,526; 20.3 cm: 2,756 / 2,740). One
  shipped table is still at a velocity its shell record does not list: the
  British 15-inch 4crh table at 2,400 ft/s (SC 280 charges), whose record has
  2,467 (new gun) and 2,450 (the 1916 MD 45 table).
- **British 15-inch, 2,575 ft/s.** NavWeaps notes that super charges were not
  issued to ships whose mountings elevated beyond 20°, so the rows above 20°
  applied to coast artillery. Two cells are empty: the maximum ordinate at
  28,800 yd (printed as "about 9,456 feet") and the time of flight at 25,000
  yd (section 4.3).
- **British 15-inch, 2,450 ft/s (1916).** NavWeaps notes that the charges
  were adjusted to give 2,472 ft/s at 80 °F in a new gun with proof shot, and
  that elevations above 20° applied only to *Hood* and the monitors.
- **Units.** The Japanese and German tables print yards rounded to 10
  (5,470 yd for 5,000 m); the French tables give the nearest yard (10,936).
  The Russian table is at 2,000 m steps with yards rounded to 10.
- **French 380 mm.** The table is for the original French charge, 830 m/s.
  The last row's angle of fall (38.1° at 35,000 m) is out of line with the
  rows before it but is what both NavWeaps and Campbell print.
- **German tables.** Not re-examined beyond the cell-by-cell comparison with
  NavWeaps (28 cm: 24 cells of 8 rows; 38 cm: 28 cells of 7 rows; all equal)
  and the scan text of Campbell.

---

## 6. Printed rows that a range table cannot hold

All of these are in the transcription files, exactly as printed.

**Rows without striking velocity or angle of fall** (NavWeaps):

| Table | Row as printed |
|---|---|
| British 15-inch 6crh, 2,400 fps | 20.01 degrees, 25,700 yards (23,500 m), time of flight 45.79 seconds, angle of fall 27.53 degrees, no striking velocity (NavWeaps: the maximum elevation of ships modified for 6crh shells but not for 30°) |
| British 14-inch Mark VII | 40.0 degrees @ 2,483 fps (757 mps): 38,560 yards (35,260 m); 45 degrees, coastal artillery with super charges: about 51,000 yards (46,630 m) |
| British 16-inch Mark I | 40.0 degrees: about 38,000 yards (34,750 m) |
| British 16-inch Mark II | 40 degrees: 40,560 yards at 2,483 fps; 43,800 yards at 2,450 fps; 38,200 yards at 2,400 fps (three sources) |
| British 8-inch Mark VIII | 45 degrees: 30,650 yards (28,030 m) |
| British 6-inch Mark XXIII | 45.0 degrees: 25,480 yards (23,300 m) |
| Japanese 46 cm | 10.0 degrees: 18,410 yards (16,830 m), 26.05 seconds |
| | 20.0 degrees: 30,530 yards (27,920 m), 49.21 seconds |
| | 30.0 degrees: 39,180 yards (35,830 m), 70.27 seconds |
| | 40.0 degrees: 44,510 yards (40,700 m), 89.42 seconds |
| | 45.0 degrees (maximum elevation of turret): 45,960 yards (42,030 m), 98.60 seconds |
| | 48.0 degrees (maximum range): 46,050 yards (42,110 m), 104.0 seconds |
| | 50.0 degrees: 45,790 yards (41,870 m), 106.66 seconds |
| Japanese 41 cm | 43.0 degrees (maximum elevation of turret): 42,350 yards (38,725 m) |
| Japanese 36 cm | 43.0 degrees (maximum elevation of turret): 38,770 yards (35,450 m) |
| Japanese 20.3 cm | 40.0 degrees: 31,600 yards (28,900 m); 45.0 degrees: 32,150 yards (29,400 m) |
| Japanese 15.5 cm | 45 degrees: 29,965 yards (27,400 m); 55 degrees: 27,340 yards (25,000 m); three anti-aircraft ceilings |
| Italian 381 mm | 35.0 degrees: 46,216 yards (42,260 m); 36.0 degrees: 46,807 yards (42,800 m) |
| French 380 mm | 35.0 degrees: 45,600 yards (41,700 m) |
| French 330 mm | 35.0 degrees: 45,604 yards (41,700 m) |
| German 38 cm SK C/34 | 30 degrees (maximum elevation of turret): 38,880 yards (35,550 m); no elevation given: 43,740 yards (40,000 m), 88.2 seconds; 52 degrees: 46,040 yards (42,100 m), 103.0 seconds |
| German 28 cm SK C/34 | 40.0 degrees: 44,760 yards (40,930 m) |

The seven Japanese 46 cm rows are Campbell's second data set for the gun
(p.180: ranges and times of flight at 780 m/s); they carry a time of flight
but neither a striking velocity nor an angle of fall.

**Rows past maximum range** (OP 1188, as printed: range, elevation, angle of
fall, time of flight, striking velocity, maximum ordinate):

| Table | Rows |
|---|---|
| 6-inch/47, 130-lb AP, 2,500 f.s. (p.17) | 26,000 yd, 50° 22′, 62° 11′, 84.9 s, 1,235 f.s., 29,520 ft; 24,000 yd, 59° 22′, 68° 08′, 95.1 s, 1,272 f.s., 36,650 ft |
| 6-inch/47, 105-lb Common, 2,800 f.s. (p.18) | 26,000 yd, 57° 47′, 68° 43′, 98.2 s, 1,251 f.s., 39,100 ft; 25,100 yd, 60° 00′, 69° 56′, 100.2 s, 1,258 f.s., 41,000 ft |
| 6-inch/47, 105-lb HC, 2,665 f.s. (p.21) | 22,000 yd, 57° 30′, 69° 45′, 90.88 s, 1,130 f.s., 33,673 ft; 21,200 yd, 60° 06′, 71° 23′, 93.68 s, 1,134 f.s., 35,595 ft |

**NavWeaps rows at ranges the primary page does not print** (not used; the
full range tables they come from were not seen):

- 16"/45 Mark 6, AP Mark 8, from OP 757: 2.79° at 5,000 yd (2.93°, 6.83 s,
  2,090 fps, 187 ft); 9.73° at 15,000 yd (11.72°, 22.94 s, 1,733 fps,
  2,115 ft); 19.50° at 25,000 yd (25.38°, 43.61 s, 1,520 fps, 7,670 ft);
  36.18° at 35,000 yd (44.88°, 74.42 s, 1,528 fps, 22,380 ft); and the
  doubtful 36.08° at 36,800 yd (51.85°, 86.72 s, 1,588 fps).
- 8"/55 Mark 12/15, AP Mark 21: 10.28° at 15,000 yd (14.95°, 24.70 s,
  1,415 fps, 2,465 ft). NavWeaps cites OP 1188 p.28 and *Naval Ordnance and
  Gunnery*, Volume 2 (1950) for this table.
- 16"/45 Mark 1, AP Mark 3, from "Range and Ballistic Tables 1935", keyed on
  elevation (elevation, range, striking velocity, angle of fall, time of
  flight, maximum ordinate): 5°, 10,100 yd, 1,981 fps, 6.0°, 13.42 s, 725 ft;
  10°, 17,300 yd, 1,656 fps, 13.3°, 25.68 s, 2,651 ft; 15°, 22,900 yd,
  1,488 fps, 21.4°, 37.12 s, 5,553 ft; 20°, 27,400 yd, 1,416 fps, 29.3°,
  47.70 s, 9,192 ft; 25°, 31,300 yd, 1,402 fps, 36.3°, 58.07 s, 13,694 ft;
  30°, 34,300 yd, 1,422 fps, 42.3°, 67.42 s, 18,569 ft.

---

## 7. What was not resolved or not checked against a primary

- **No non-U.S. official table was seen.** The British tables rest on
  Campbell and on NavWeaps' transcriptions of O.U. 6090 (D), ADM 186/236 and
  B.R. 980 (Y); the Japanese, French and Italian tables on Campbell; the
  German tables on NavWeaps with Campbell's scan text; the Russian table on
  NavWeaps alone, which names no source for it.
- **U.S. full range tables.** OP 1188 is an abridgement. Only OP 770 was
  compared with it (five rows, identical). OP 757, OP 750, OP 519 and the
  others named in the page footers were not seen.
- **The four unsettled differences** in section 4.3.
- **12-inch/50 HC (OP 1188 p.40a).** One reading of a hand-lettered page; not
  shipped (section 8).
- **Elevation greater than angle of fall in two HC tables.** OP 1188 p.57
  (16-inch/45, 1,900-lb HC, 2,525 f.s.) prints elevations of 32.4′ and 59.7′
  at 1,000 and 2,000 yd against angles of fall of 27′ and 56′; p.40a
  (12-inch/50, 740-lb HC, 3,000 f.s.) prints 28.4′, 48.1′ and 1° 30.3′ against
  19′, 40′ and 1° 29′ at 1,000, 2,000 and 4,000 yd. In every other table read
  the angle of fall is the larger from the first row. Both readings were
  repeated on enlargements. The pamphlet does not explain it, and the cause
  was not investigated; the two tables are kept for reference and not shipped.
- **Atmosphere.** Only OP 770 states its standard. For four British tables
  (14-inch; 15-inch 4crh at 2,400 ft/s; 15-inch 6crh at 2,400 and 2,575 ft/s)
  NavWeaps reports a range-table temperature of 70 °F; nothing is recorded
  for the others.
- **Shell identification.** U.S. Marks and the British 6-inch CPBC shell are
  NavWeaps' identifications, not statements of the tables themselves.

---

## 8. Reference tables

Tables that were transcribed but are not shipped - because the gun records
have no matching shell or muzzle velocity, because the source does not say
which shell a table is for, or because the table has no striking velocity or
angle of fall - are in `Docs/reference_range_tables/`, with the reason for
each in its `README.md`.
