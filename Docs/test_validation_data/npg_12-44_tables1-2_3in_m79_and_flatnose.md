# NPG Report 12-44 (AD0310001), Tables I-II: limit F, limit velocity and % Sk. 78841 for the 3-in M79 shot and 3-in flat-nosed shot on homogeneous plate

Files: `npg_12-44_tables1-2_3in_m79_vs_homogeneous.csv` (18 rows: every M79 row) and
`npg_12-44_tables1-2_3in_flatnose_vs_homogeneous.csv` (26 rows: every flat-nosed row). Builder: `tools/build_trial_csv_npg_12_44.py`.

## Source
- U.S. Naval Proving Ground, Dahlgren, Virginia, **Report No. 12-44, "Penetration of Homogeneous Plate by 3" Flat Nosed
  Projectiles - Partial Report"**, approved David I. Hedrick, Captain, USN (title page, PDF p.1). The date line was not
  read on the title page; the DTIC/archive.org record dates it 20 April 1944. This is the report P3.4 asked to identify
  ("DTIC AD0310001 ... title page not read").
- DTIC AD0310001, 49 pp. Original URL https://apps.dtic.mil/sti/pdfs/AD0310001.pdf (not reachable from this session).
  Copy used: https://archive.org/download/DTIC_AD0310001/DTIC_AD0310001.pdf (item https://archive.org/details/DTIC_AD0310001),
  2,900,352 bytes, SHA-256 12f3c74e33b14117c663ffb798a6581a897ec7ee5e182f8842507191c0a79af3, retrieved 17 December 2026.
- Copyright: US Government work, public domain.

## What was transcribed (and what was not)
- **Table I "Summary of Ballistic Data"** (report pp.4-5, PDF pp.11-12): every row - 0°, 20°, 30°, 40°, 45°, 60° and the
  "Deck Structure" group (3/8", 1".5 and 1/4" STS plates spaced 2 ft apart, 30°).
- **Table II "Summary of Results Reported in Reference (1)"** (report p.6, PDF p.13): every row. These are NPG's reprint of
  an earlier report's limits (Reference (1), the preliminary flat-nosed tests of early 1943; the reference list itself was not
  read here); each row says so.
- From the text (report pp.1-3), for the note only: the plate list, projectile weights, method and symbols (below).
- Not transcribed: Table III (ratios of flat-nosed to M79 F-coefficients - NPG's own arithmetic on Tables I-II); the
  Appendix with the per-impact firing data (PDF pp.37-43); the photographs.

## Conventions
- Report p.2: F(e/d,θ) = 41.57 M^½ V_L cos θ / (e^½ d), M in lb, V_L in ft/s, θ "the angle between the normal to the plate
  and the line of flight", e "the plate thickness at the point of impact in inches". So obliquity is from the normal.
- The limit "V_L" is "the minimum velocity required for a projectile to pass completely through the plate". Where NPG
  had no bracket the value is printed with ">" (lower bound) - column `measured_limit_type`.
- Report p.3, Projectile Condition: E undeformed; D deformed but not broken; NC nose chipped; X shattered.
- Report p.2: "3" M79 AP projectiles (15.0-lb.) manufactured by Frankford Arsenal"; "3" Flat-Nosed projectiles (15.0-lb.)",
  Frankford, in five forms: no cap; 5 % welded flat cap; 15 % welded flat cap; 5 % grooved cap; 15 % grooved cap ("the cap
  weights are expressed in per cent of total projectile weight"). All of WD4150 steel, 55-60 Rc, base drawn to about 40 Rc.
  The tables call the grooved caps "slotted". Table II's 11-lb flat-nosed rows weigh 11 lb (heading), checked with m = 11.
- Plates (report p.1): 0".6 STS Carnegie-Illinois No. 125687 (tensile strength 123,000 psi); 1".5 STS No. 40500 (122,000);
  1".5 STS No. 40915 (127,000); 2".0 STS No. X18305 (127,000); 2".0 STS No. F-1790 (116,000); 2".4 STS No. 29533
  (127,000); 3".0 Class B No. 85187 (120,000); 3".2 Class B No. X9021 (124,000). Table I does not say which of two plates of
  the same gauge a row used. **X18305 and 85187 are also plates of NPG 2-46 Table I** - the two reports overlap, but are kept
  as separate files (no merging).
- `DERIVED_e_over_d` / `DERIVED_plate_gauge_in` carry the group's printed values down to the rows that leave them blank.
- `F_as_printed` keeps the thousands separator as typed (a comma in most cells, a semicolon in eight M79 cells);
  `F_value` is the number.

## Verification done
1. **V_L from F** (report eq. 1) at the printed gauge, d = 3, M = 15.0 lb (11.0 for the 11-lb rows). M79, 18 rows: the
   printed V_L is below the recomputed value in every row, by 0.22-0.43 % in 17 of 18 (1.1-8.1 ft/s); the 0.49 / 1".5
   row is 1.07 % below at the 1".5 gauge (1061.2 recomputed, 1050 printed), and 1050.5 is recomputed with
   e = 0.49 x 3 = 1.47 in.
   Flat-nosed, 26 rows: in 17 the printed V_L is 1.2-6.4 ft/s below the recomputed value. The other nine: 0.80 / 2".4 at
   0°, no cap, 6.5 ft/s above; the 1.1 / 3".2 15 %-welded-cap bound at 0°, 12.7 above; the 15 %-slotted-cap bounds at 0°
   (1.1 / 3".2) and 20° (0.67 / 2".0), 14.6 and 13.9 below; the four 30° capped bounds, 19.4-22.1 below; and Table II's
   11-lb row at 60°, which prints 644 against 754.8 from its F (644 is also the 0° value of the 0.49 flat-nosed row of
   Table I) - flagged.
2. **% Sk. 78841 from F** (report eq. 2 at the printed e/d and the group's obliquity). M79: 15 of 18 within 0.45 point.
   Three not: 1.1 / 3".2 at 0° (printed 103, recomputed 100.6; 103 is reproduced with e/d = 1.00); 0.20 / 0".6 at 45°
   (printed 94, recomputed 103.1, although its V_L and F agree with each other); Table II 0.24 / 0".73 at 60° (printed 133,
   recomputed 132.35). Flat-nosed: 24 of 26 within 0.9 point; Table II 11-lb at 0° (printed 91, recomputed 95.5) and the
   15 %-welded-cap bound at 0° (printed >88, recomputed 86.8) are not. Kept as printed.
3. **Independent second keying.** A second reader, who did not see this transcription, keyed Tables I and II (44 rows),
   the plate list and the stated weights from their own crops. Compared cell by cell (e/d, gauge, projectile, F, V_L, %,
   condition: 308 cells): **no difference in any digit or word.** 28 cells differed in notation only:
   - 17 gauges. The inch mark is struck over the decimal point in one character space; both marks are visible, and this
     file writes them as `0".6` (the second reader wrote `0"6`).
   - 11 F separators, read as a semicolon by the second reader and as a comma in this transcription. Re-examined at 5x:
     8 are plainly semicolons (a dot above the comma) and are now kept as printed: 46;500, 48;100, 44;000, 41;200 (p.4),
     45;500, 34;700, 50;000 (p.5), 43;600 (p.6). 3 are doubtful and are now marked: 47[;|,]400 (p.5), 37[;|,]100 and
     40[;|,]900 (p.6). The same re-examination found a fourth doubtful separator that both readers had read as a comma:
     36[,|;]400 (Deck Structure, p.5).
   - All 12 semicolon or doubtful separators are in M79 rows; all 26 flat-nosed F values print a comma. No value depends
     on the separator: `F_value` is the same under either reading.
   The plate list (8 plates, tensile strengths) and the 15.0-lb weights agree with this note. The second reader also found
   the 15.0 lb in the caption of NPG Photo No. 1224 (APL) on the unnumbered photo page between report pp.1 and 2 (PDF p.8).

## Known ambiguities
- No doubtful digit: the scan is clean and both keyings agree. Four thousands separators in F are doubtful between
  semicolon and comma and are marked `[;|,]` or `[,|;]` in `F_as_printed` (see Verification 3); their values are not.
- The printed percentages and the one V_L listed above disagree with the report's own formulae and are kept as printed.
- The "Deck Structure" rows are a spaced three-plate target with printed totals (e/d .70, gauge 2.10), not a single plate.
- Use in M79APCLC: the M79 rows are the program's own projectile, 15.0 lb as printed here (so the 15-lb assumption in the
  NPG 2-46 file is now printed in two NPG reports: this one and NPG 4-46 Table I).
