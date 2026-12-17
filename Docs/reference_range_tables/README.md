# Reference range tables and as-printed transcriptions

This folder holds two things.

1. **`transcriptions/`** — every range table that Alpheidae ships (in
   `data/range_tables/`) or keeps for reference, written out **as the source
   prints it**: yards, degrees and minutes (or the decimal degrees a page
   prints), seconds, feet per second, feet. Each file starts with `#` lines
   that give the source, the page, the heading as printed, how the page was
   read and the column order. Nothing in these files is computed.
   `tools/build_range_tables.py` turns them into the CSVs; run it without
   arguments to check that every CSV still equals its transcription.

2. **Reference tables** (the `.csv` and `.txt` files directly in this folder) —
   published tables that are **not** loaded by the program, each for one of
   the reasons below. They are kept so the work is not lost; none of them is
   used in any calculation.

How each table was checked, and every difference found between the sources,
is recorded in [`../range_table_verification.md`](../range_table_verification.md).

No scans or downloaded pages are kept in the repository. The U.S. Navy
pamphlets are public documents and are cited by URL; John Campbell's *Naval
Weapons of World War Two* (1985) is in copyright, so only its tabulated
figures are transcribed, with the page number of the printed book.

## Reference tables: why each is not shipped

| File | Table | Source | Why it is not in `data/range_tables/` |
|---|---|---|---|
| `us_14in_45__ap_1400lb__mv2700__op1188_p41.csv` | US 14-inch/45, 1,400-lb AP, 2,700 f.s. (service charge) | BuOrd OP 1188 p.41, read from the page image | The gun record (`US_14in_45_Mk1`) has one shell, `US_14in_45_mk1_ap_wwi`, with one muzzle velocity, 2,600 ft/s. NavWeaps ties the 2,700 f.s. table to AP Mark 8 with the enlarged charge. Needs either that muzzle velocity on the existing shell (if it is the same projectile) or an AP Mark 8 shell record. |
| `us_14in_45__ap_1500lb__mv2600__op1188_p42.csv` | US 14-inch/45, 1,500-lb AP, 2,600 f.s. (service charge) | BuOrd OP 1188 p.42, read from the page image | The 14-inch/45 gun record has no 1,500-lb shell. Needs a shell record (1,500 lb AP, 2,600 ft/s). |
| `us_14in_50_mk4__ap_1400lb__mv2800__navweaps.csv` | US 14-inch/50 Mark 4, 1,400-lb AP, 2,800 fps | NavWeaps (which cites OP 1188 p.48); not checked against the pamphlet | No gun record for the 14-inch/50 Mark 4 / 1,400-lb AP at 2,800 ft/s (the shipped `US_14in_50_MkB` record is the 1,500-lb AP Mark 16 at 2,700 ft/s). OP 1188 p.48 is in the same scan as the other pages and can be transcribed when the record exists. |
| `us_12in_50__hc_740lb__mv3000__op1188_p40a.csv` | US 12-inch/50, 740-lb HC, 3,000 f.s. | BuOrd OP 1188 Change 1, p.40a (a hand-lettered insert), read from the page image; no OCR check possible | As printed, the angle of elevation is **greater** than the angle of fall in the first three rows (1,000, 2,000 and 4,000 yd); the data tests require angle of fall >= elevation. See the verification record. (The shell record `US_HC_Mk16_12in` listed 2,900 ft/s when the table was read; it now carries the table's 3,000.) |
| `us_16in_45__hc_1900lb__mv2525__op1188_p57.csv` | US 16-inch/45, 1,900-lb HC, 2,525 f.s. (service charge for the 2,700-lb projectile) | BuOrd OP 1188 p.57, read from the page image, digits compared with the OCR layer | As printed, the angle of elevation is greater than the angle of fall at 1,000 and 2,000 yd (same remark as above). (The shell record `US_16in_45_mk6_hc_mk13` listed 2,520 ft/s when the table was read; it now carries 2,635 new gun / 2,525 with the 2,700-lb projectile's service charge.) |
| `br_13_5in_45_mk5__cpc_1400lb__mv2500__navweaps.csv` | British 13.5-inch Mark V, 1,400-lb 4crh CPC Mark Ia, 2,500 fps | NavWeaps (Range Table No. 50, 1913, per NavWeaps) | The gun record has only the 1,400-lb APC; this table is for the CPC (common pointed capped) shell. A table is for one shell and is not relabelled. |
| `br_13_5in_45_mk5__cpc_1250lb__mv2550__navweaps.csv` | British 13.5-inch Mark V, 1,250-lb 4crh CPC Mark Ia, 2,550 fps | NavWeaps (Range Table No. 55, 1913, per NavWeaps) | No 1,250-lb ("light") shell in the gun record, and the table is for CPC. |
| `de_203_60_skc34__mv3035__navweaps.csv` | German 20.3 cm SK C/34, "projectiles fired at 3,035 fps (925 mps)" | NavWeaps; no source named | The caption does not say which projectile. The gun record has three 122-kg shells at this velocity (APC L/4,4 and two HE); the table cannot be given to one of them without a source that names it. |
| `de_15cm_60_skc25__mv3150__navweaps.csv` | German 15 cm SK C/25, "projectiles fired at 3,150 fps (960 mps)" | NavWeaps; no source named | Same: the caption does not say which of the gun's two 45.5-kg shells the table is for. |
| `elevation_range_only__navweaps.txt` | Seven elevation / range listings (German 15 cm SK C/28, 30.5 cm SK L/50, 38 cm SK L/45; Italian 320 mm; Japanese 20 cm No. 1; French 340 mm Mle 1912, two shells) | NavWeaps | No striking velocity and no angle of fall: they cannot serve a range-table lookup. Kept as printed. |

Not transcribed, though the page is available: OP 1188 p.56 (16-inch/45,
1,900-lb HC at 2,635 f.s., "service charge for 2,240-lb. projectile"), p.62
(16-inch/50 HC at 2,690 f.s.), p.37 (12-inch/50, 1,140-lb AP at 2,500 f.s.),
p.43 and p.50 (14-inch HC), and the target-practice and reduced-charge pages.
The shipped gun records have no shell for any of them.

## Gun and shell records that would let a reference table ship

- `US_14in_45_Mk1`: an entry for the 1,500-lb AP at 2,600 ft/s; and the
  2,700 ft/s (enlarged charge) velocity for the 1,400-lb AP Mark 8.
- A gun record for the US 14-inch/50 Mark 4 with its 1,400-lb AP at 2,800 ft/s.
- `US_HC_Mk16_12in` and `US_16in_45_mk6_hc_mk13`: the records now carry the
  tables' velocities (3,000 ft/s, OP 1188 Change 1 p.40a; 2,525 ft/s, OP 1188
  p.57). What still keeps the two HC tables out is the printed elevation
  above the angle of fall in their first rows.
- `BR_13_5in_45_Mk5`: CPC Mark Ia shells, 1,400 lb at 2,500 ft/s and 1,250 lb
  at 2,550 ft/s.
- German 20.3 cm and 15 cm C/25: nothing to add; what is missing is a source
  that says which shell each table belongs to.

## File naming

`<source>__<gun>__<shell>__mv<ft/s>.txt` in `transcriptions/`, where the source
is `op1188_p<page>`, `op770`, `campbell_p<page>` or `navweaps`. The
`MANIFEST` in `tools/build_range_tables.py` says which transcription feeds
which CSV.
