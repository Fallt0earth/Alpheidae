# Real-world trials beside the ports: results

**Generated file.** Written by `tools/export_real_world_trials_validation.py` from the CSVs in this folder; the wording comes from `tools/real_world_trials_results_template.md`, every number from the port as it stood when the script was last run. The same numbers are pinned in `tests/real_world_trials_pinned.py` and checked by `tests/test_real_world_trials.py`, so a table here cannot drift from the code without a test failing.

This is a measurement of how Okun's programs, as ported, compare with plates that were actually fired at. It is not an acceptance test and nothing here was tuned. The ports are line-by-line copies of FACEHARD 8.0 and M79APCLC; where a number below is off, it is Okun's model that is off for that plate, unless section 1 says the port differs from his program (it does not, on any case checked).

How to read the tables:

- **Port - measured %** is positive when the port's limit is higher than the measured one (the port makes the plate look stronger, or the shell weaker, than the trial found).
- **Classes.** Armor and projectile classes are entries of Okun's own menus, chosen from what the source says about the plate and shell. Where the source does not settle the class, every candidate has its own row. No row was chosen because it fits better, and none should be read that way.
- **Striking velocity.** FACEHD80 must be given one. Each case uses its own row's velocity (the shot's, the measured limit's, or the bound's), rounded to a whole number.
- **Not independent.** Okun set FACEHARD's armor and projectile constants from Naval Proving Ground data that include several of the reports used here. He derives the quality of Japanese VH from the 26-inch turret plate of NPG Report 5-47 (his NavWeaps article tech-040), and the US Class A averages quoted in that report and the O.S. 751 tables are his reference points for US armor. M79APCLC is built on Hershey's NPG analysis of the 3-inch M79 shot, the subject of NPG Report 2-46. Agreement on those rows shows that the port returns what the model was fitted to; it is not a prediction confirmed. The rows that can embarrass the model are the ones it was not fitted to: one-off plates, pre-1920 plates, British trials.

367 FACEHARD cases were run (37 against measured limits, 246 against one-sided bounds, 84 single shots); the port refused 0 of them. 22 rows went to M79APCLC.

## 1. What the numbers show

1. **The port is FACEHD80.EXE on every case Okun published.** 22 runs of his own cases through the original program under DOSBox agree with the port on every printed quantity (the eight limit rows, the markers, effective thickness, exit angle, plug weights, remaining velocity, the Effective Ballistic Limit line). Of the 19 numbers he printed, the program reproduces 15 exactly and 2 within 1 ft/sec. Two it does not reproduce, and neither does the port: a holing limit of 1424 ft/sec (the program prints 1585) and a deflection of 9.22 degrees (the program prints an exit angle that gives 9.12). Section 2.
2. **Standard production plate, right class by date: within about 2 % on every row but one (a production VH plate at +5.7 %).** US average Class A as quoted in NPG Report 5-47 (armor entry 20) is within -1.2 to +1.1 % on four rows; the WWII 13.5-inch average of the ex-OKLAHOMA memorandum is +1.3 % (Mod 8) and -1.7 % (Mod 4); two of three production VH plates are within 0.1 % and the third is +5.7 %. These are the rows the model was fitted to (see "Not independent").
3. **The class by date matters by 2 to 7 %.** Entry 21 ("1944-1950, improved") puts the same US-average rows at +0.3 to +7.1 %. The reports do not date the plates behind their averages, so both entries stay in the tables.
4. **One-off plates are under-predicted, systematically.** For the two experimental VH plates (3133 at Dahlgren, 3109 in Britain) the port's Navy limit is 13 to 15 % below the measured one with the VH entry, and still 4 to 8 % below when the plate is modelled as KC n/A as Okun did (the British through-crack limit, set against the holing limit, is 10 to 23 % above the port's). For the two captured German KC n/A plates it is 3 to 6 % below with entry 10 and 8 to 11 % below with entry 9. For US plate 1G469A1, quoted by NPG as its highest, it is 2 to 3 % below with entry 20 and 0 to 1 % below with entry 21. All 20 of these comparisons have the same sign. The menu entries are averages; these plates were picked out because they were good, and the model has nothing with which to know it.
5. **The British 12-inch Mk VIIA trial is where the port is badly off.** With the cap on, FACEHARD's Navy limit for the 8-inch KC plates is 1114 ft/sec (entry 12) or 1171 (entry 13). In the trial the capped shell did not even hole those plates at 1155, 1242 and 1258 ft/sec, got part-way through at 1380, and first passed complete at 1346 on the Brown plate only. With entry 12 the port's limit is at least 11 % low for the Brown plate and at least 19 % low for the Vickers plate (7 % and 15 % with entry 13); on the 6-inch plate it calls 960 ft/sec a complete penetration where the plate was only holed. Five of the seven capped shots (four with entry 13) are above the predicted Navy limit without having passed through; none errs the other way. The shells broke up on the 8-inch plates even when capped, which this projectile class does not expect at 20 degrees. With the cap removed the port does much better (11 of 13 shots on the right side of the Navy limit with entry 12, 12 of 13 with entry 13). Section 5.
6. **Pre-1914 US plate falls between two menu entries.** The ex-OKLAHOMA Bethlehem plates are over-predicted as entry 19 (+5.5 %; both "limit below" bounds broken by 6.6 and 8.5 %) and under-predicted as entry 22 (-4.6 %; all bounds kept). The Midvale non-cemented plate (entry 17) keeps its one bound and both shots.
7. **Acceptance specifications are mostly satisfied, with two exceptions.** O.S. 751 Rev K: 100 of 104 lower bounds hold, typically by 4 to 14 %; the four that fail are the 16-inch Mk 8 Mod 6 at 35 degrees on 13- and 14-inch plate, where the port's limit is 0.2 to 2.8 % below the velocity an acceptable plate had to withstand. O.S. 696 Rev J: every upper bound holds, by 2 to 23 %, except the 8-inch Mk 21. Entered as Mods 1-4 (entry 19) the port's limit is 1.9 to 6.2 % above the velocity at which the shell had to get through, on all eight rows; as Mod 5 (entry 20) it holds on entry-20 armor and fails by 0.9 % on two rows of entry-21 armor.
8. **Japanese proof conditions:** all bounds hold. The Japanese statement that the proof velocity was about 130 ft/sec (200 for the 46 cm) above the limit puts the limits within 0.5 % of the port's. Agreement that close suggests, though nothing here proves it, that these USNTMJ figures are among the ones the VH and Type 91 constants were set from.
9. **MONTANA 20.6-inch plates:** the port's limit (2067 to 2114 ft/sec) sits inside or within 0.5 % of the bracket the three shots give. One shot of three is on the wrong side by 11 ft/sec if the Midvale plate was at the thin end of its stated range.
10. **M79APCLC against the 3-inch M79 itself:** on the 106 rows of Hershey's Table I that carry a coefficient corrected to the program's plate standard, median +0.2 %, half of the rows within 1.2 %, range -5.8 to +12.8 %. It is level up to 35 degrees (medians +0.1, +0.1 and +0.2 % in the three bands below that) and runs high above it (median +2.6 %, n = 14, to 49 degrees) and on plates thinner than 0.3 caliber (median +2.6 %, n = 11). Against the plates as actually tested (85 to 135 thousand psi, 144 rows) the spread is -6.6 to +17.5 %, following tensile strength: the program has no input for it. The 8 rows on plates the table marks as brittle or laminated are listed but kept out of these figures. See "Not independent".
11. **FACEHARD 6.8 rows of apShellVsArmor:** version 8.0 is 0.7 to 4.3 % above Okun's 6.8 figures on the no-shatter and shatter-plus-damage rows and 6 to 9 % below on the shatter-only rows. Okun's change notes list revisions to the Harvey and pre-1910 logic between the two versions (7.0, 7.3, 7.5/7.6, 7.9); nothing follows about the port.

## 2. Okun's own printed FACEHARD 8.0 numbers

Source: `okun_published_facehard80_predictions.csv` (what he printed), `okun_published_facehard80_exe_recheck.csv` (the original program on the same inputs, captured by `tools/capture_okun_published_fh80_cases.py`).

"Inputs: stated" means every input that can move the printed quantity is in his text. "Inferred" means one is not, and the recheck file's `note` column says which and what was run instead (the other readings are in that file too). For the hard-capped shells the body weight he does not give does not matter: the recheck runs two of those cases at two body weights each and the limits page is identical (the remaining velocity is not, but he quotes none for them). The striking velocity he does not give does not change the eight limit rows.

| Printed row | Quantity | Okun printed | FACEHD80.EXE | Port | Port vs printed | Inputs | Recheck case |
|---|---|---|---|---|---|---|---|
| 0 | HBL | 1424 ft/s | 1585 | 1585 | NOT REPRODUCED | stated | vh_a10_us19_mk21mod3 |
| 1 | NBL | 1742 ft/s | 1742 | 1742 | exact | stated | vh_a10_us19_mk21mod3 |
| 2 | HBL | 1506 ft/s | 1506 | 1506 | exact | stated | vh_a10_us20_mk21mod5 |
| 3 | NBL | 1656 ft/s | 1656 | 1656 | exact | stated | vh_a10_us20_mk21mod5 |
| 4 | NBL | 1693 ft/s | 1693 | 1693 | exact | inferred | vh_a20_us20_mk21mod5 |
| 5 | NBL | 1782 ft/s | 1782 | 1782 | exact | inferred | vh_a20_us19_mk21mod3 |
| 6 | HBL | 1557 ft/s | 1557 | 1557 | exact | stated | vh_a10_gb16_15in |
| 7 | NBL | 1657 ft/s | 1657 | 1657 | exact | stated | vh_a10_gb16_15in |
| 8 | HBL | 1654 ft/s | 1653 | 1653 | within 1 ft/sec | stated | vh_a14_gb16_15in |
| 9 | NBL | 1706 ft/s | 1705 | 1705 | within 1 ft/sec | stated | vh_a14_gb16_15in |
| 11 | VR | 634 ft/s | 634 | 634 | exact | inferred | hood_7in_gb9_back3_cement |
| 12 | DEFLECTION | 9.22 deg | 9.12 | 9.12 | NOT REPRODUCED | inferred | hood_7in_gb9_back3_cement |
| 13 | DEFLECTION | 5.98 deg | 5.98 | 5.98 | exact | inferred | hood_whatif_6in_plate |
| 14 | VR | 825 ft/s | 825 | 825 | exact | inferred | hood_whatif_6in_plate |
| 15 | VR | 1503 ft/s | 1503 | 1503 | exact | inferred | hood_s1_7in_21p8_back3_cement |
| 16 | EXIT | 21.07 deg | 21.07 | 21.07 | exact | inferred | hood_s1_7in_21p8_back3_cement |
| 17 | HBL | 2107 ft/s | 2107 | 2107 | exact | inferred | hood_s2_12in_49_back3_cement |
| 18 | VR | 1178 ft/s | 1178 | 1178 | exact | inferred | hood_s4_7in_49_back3_cement |
| 19 | DEFLECTION | 6.57 deg | 6.57 | 6.57 | exact | inferred | hood_s4_7in_49_back3_cement |

What is missing from his text, case by case:

- Rows 0-9 (VH-plates paper): striking velocity and body weight. Rows 4-5 also lack the armor selection number ("average quality early-WWII Class A armor"); entry 20 reproduces both numbers exactly, entry 21 gives 1728 and 1819.
- Rows 11-12 (HOOD, 7-inch belt): armor and projectile selection numbers and the backing-material type. Entry 12, British entry 9 and backing type 3 with 1 inch of cement reproduce the 634 ft/sec exactly; with those inputs the program's exit angle is 30.88 degrees, a deflection of 9.12, not the printed 9.22. Type 4 gives 625 ft/sec and 9.30; no cement gives 640 and 9.01.
- Rows 13-14 (the "0.857 quality" what-if): what he typed. Entering the plate as 6 inches thick (6/7 = 0.857) reproduces both numbers exactly; typing Q = 0.857 does not (625 ft/sec, 9.30 degrees), nor does scaling Q and QDAM by 0.857 (801 ft/sec, though the deflection is 5.98).
- Rows 15-19 (BISMARCK scenarios): backing. With the belt's 1-inch HT plus 1-inch cement all five numbers are exact; with no backing the program gives 1525 ft/sec and 21.16 degrees, 2034, 1231 and 5.73.

Row 0 stands apart. Its inputs are stated, the companion Navy limit on the same run is exact, and the program prints 1585 ft/sec where the paper says 1424. A scan of all 25 armor entries against all 20 US projectile entries at these dimensions finds no selection whose limits page carries both 1742 and 1424 (the test repeats the scan). It is a slip in the paper or an input not mentioned; it is not a port defect.

## 3. Measured limits

Summary by group of rows and class candidate:

| Dataset | Rows | Classes | n | median % | mean % | min % | max % |
|---|---|---|---|---|---|---|---|
| NPG 5-47 limits | Japanese experimental VH plate 3133 | armor 16 (VH, the menu class by name) / US 19 | 1 | -14.8 | -14.8 | -14.8 | -14.8 |
| NPG 5-47 limits | Japanese experimental VH plate 3133 | armor 10 (KC n/A, Okun's published modelling of this plate) / US 19 | 1 | -5.5 | -5.5 | -5.5 | -5.5 |
| NPG 5-47 limits | Japanese experimental VH plate 3133 | armor 16 (VH, the menu class by name) / US 20 | 1 | -13.5 | -13.5 | -13.5 | -13.5 |
| NPG 5-47 limits | Japanese experimental VH plate 3133 | armor 10 (KC n/A, Okun's published modelling of this plate) / US 20 | 1 | -4.1 | -4.1 | -4.1 | -4.1 |
| NPG 5-47 limits | US average Class A (as quoted by NPG) | armor 20 (1935-43) / US 19 | 1 | +1.1 | +1.1 | +1.1 | +1.1 |
| NPG 5-47 limits | US average Class A (as quoted by NPG) | armor 21 (1944-50) / US 19 | 1 | +3.2 | +3.2 | +3.2 | +3.2 |
| NPG 5-47 limits | US comparison plate 1G469A1 | armor 20 (1935-43) / US 19 | 1 | -2.1 | -2.1 | -2.1 | -2.1 |
| NPG 5-47 limits | US comparison plate 1G469A1 | armor 21 (1944-50) / US 19 | 1 | -0.1 | -0.1 | -0.1 | -0.1 |
| NPG 5-47 limits | US average Class A (as quoted by NPG) | armor 20 (1935-43) / US 20 | 3 | -0.2 | -0.5 | -1.2 | -0.0 |
| NPG 5-47 limits | US average Class A (as quoted by NPG) | armor 21 (1944-50) / US 20 | 3 | +2.0 | +3.3 | +0.9 | +7.1 |
| NPG 5-47 limits | US comparison plate 1G469A1 | armor 20 (1935-43) / US 20 | 1 | -3.3 | -3.3 | -3.3 | -3.3 |
| NPG 5-47 limits | US comparison plate 1G469A1 | armor 21 (1944-50) / US 20 | 1 | -1.2 | -1.2 | -1.2 | -1.2 |
| NPG 5-47 limits | German KC n/A comparison plates | armor 9 (KC n/A 1928-36) / US 20 | 2 | -9.8 | -9.8 | -11.4 | -8.3 |
| NPG 5-47 limits | German KC n/A comparison plates | armor 10 (KC n/A 1936-45) / US 20 | 2 | -4.9 | -4.9 | -6.5 | -3.3 |
| NPG 5-47 limits | Japanese production VH plates | armor 16 / US 20 | 3 | -0.0 | +1.9 | -0.1 | +5.7 |
| ex-OKLAHOMA limits | Bethlehem plates | armor 19 (other Class A 1911-25) / US 19 | 1 | +5.5 | +5.5 | +5.5 | +5.5 |
| ex-OKLAHOMA limits | Bethlehem plates | armor 22 (KC before 1911 incl. BNC) / US 19 | 1 | -4.6 | -4.6 | -4.6 | -4.6 |
| ex-OKLAHOMA limits | WWII 13.5-in Class A average (as quoted by NPG) | armor 20 (1935-43) / US 20 | 1 | +1.3 | +1.3 | +1.3 | +1.3 |
| ex-OKLAHOMA limits | WWII 13.5-in Class A average (as quoted by NPG) | armor 21 (1944-50) / US 20 | 1 | +3.4 | +3.4 | +3.4 | +3.4 |
| ex-OKLAHOMA limits | WWII 13.5-in Class A average (as quoted by NPG) | armor 20 (1935-43) / US 19 | 1 | -1.7 | -1.7 | -1.7 | -1.7 |
| ex-OKLAHOMA limits | WWII 13.5-in Class A average (as quoted by NPG) | armor 21 (1944-50) / US 19 | 1 | +0.3 | +0.3 | +0.3 | +0.3 |
| VH plate 3109 (British) | experimental VH plate 3109 | armor 16 (VH, the menu class by name) / GB 16 non-Cardonald Mk 17B | 2 | -15.6 | -15.6 | -16.0 | -15.2 |
| VH plate 3109 (British) | experimental VH plate 3109 | armor 16 (VH, the menu class by name) / GB 17 Cardonald Mk 17B | 2 | -19.3 | -19.3 | -23.3 | -15.2 |
| VH plate 3109 (British) | experimental VH plate 3109 | armor 10 (KC n/A, Okun's published modelling) / GB 16 non-Cardonald Mk 17B | 2 | -9.2 | -9.2 | -10.5 | -7.9 |
| VH plate 3109 (British) | experimental VH plate 3109 | armor 10 (KC n/A, Okun's published modelling) / GB 17 Cardonald Mk 17B | 2 | -10.7 | -10.7 | -13.4 | -7.9 |

Every row:

| Dataset | Row | Classes | Limit | Measured ft/s | Port ft/s | Port - measured % |
|---|---|---|---|---|---|---|
| NPG 5-47 limits | Japanese Plate No. JE-50-3133; 8-in Mk 21-3; 7.25 in at 30 deg | armor 16 (VH, the menu class by name) / US 19 | NBL | 1834-1865 | 1576 | -14.8 |
| NPG 5-47 limits | Japanese Plate No. JE-50-3133; 8-in Mk 21-3; 7.25 in at 30 deg | armor 10 (KC n/A, Okun's published modelling of this plate) / US 19 | NBL | 1834-1865 | 1748 | -5.5 |
| NPG 5-47 limits | Japanese Plate No. JE-50-3133; 8-in Mk 21-5; 7.25 in at 30 deg | armor 16 (VH, the menu class by name) / US 20 | NBL | 1724-1740 | 1498 | -13.5 |
| NPG 5-47 limits | Japanese Plate No. JE-50-3133; 8-in Mk 21-5; 7.25 in at 30 deg | armor 10 (KC n/A, Okun's published modelling of this plate) / US 20 | NBL | 1724-1740 | 1661 | -4.1 |
| NPG 5-47 limits | Average Quality U.S. Armor (Class A); 8-in Mk 21-3; 7.25 in at 30 deg | armor 20 (1935-43) / US 19 | NBL | 1768 | 1788 | +1.1 |
| NPG 5-47 limits | Average Quality U.S. Armor (Class A); 8-in Mk 21-3; 7.25 in at 30 deg | armor 21 (1944-50) / US 19 | NBL | 1768 | 1825 | +3.2 |
| NPG 5-47 limits | U.S. Plate No. 1G469A1 (7.6" non cemented); 8-in Mk 21-3; 7.6 in at 30 deg | armor 20 (1935-43) / US 19 | NBL | 1891-1907 | 1859 | -2.1 |
| NPG 5-47 limits | U.S. Plate No. 1G469A1 (7.6" non cemented); 8-in Mk 21-3; 7.6 in at 30 deg | armor 21 (1944-50) / US 19 | NBL | 1891-1907 | 1898 | -0.1 |
| NPG 5-47 limits | Average Quality U.S. Armor (Class A); 8-in Mk 21-5; 7.25 in at 30 deg | armor 20 (1935-43) / US 20 | NBL | 1719 | 1699 | -1.2 |
| NPG 5-47 limits | Average Quality U.S. Armor (Class A); 8-in Mk 21-5; 7.25 in at 30 deg | armor 21 (1944-50) / US 20 | NBL | 1719 | 1734 | +0.9 |
| NPG 5-47 limits | Highest U.S. Plate No. 1G469A1 (7.6" non cemented); 8-in Mk 21-5; 7.6 in at 30 deg | armor 20 (1935-43) / US 20 | NBL | 1809-1842 | 1766 | -3.3 |
| NPG 5-47 limits | Highest U.S. Plate No. 1G469A1 (7.6" non cemented); 8-in Mk 21-5; 7.6 in at 30 deg | armor 21 (1944-50) / US 20 | NBL | 1809-1842 | 1803 | -1.2 |
| NPG 5-47 limits | German Plate No. 33032 (8-1/2"); 8-in Mk 21-5; 8.5 in at 30 deg | armor 9 (KC n/A 1928-36) / US 20 | NBL | 2008-2044 | 1796 | -11.4 |
| NPG 5-47 limits | German Plate No. 33032 (8-1/2"); 8-in Mk 21-5; 8.5 in at 30 deg | armor 10 (KC n/A 1936-45) / US 20 | NBL | 2008-2044 | 1895 | -6.5 |
| NPG 5-47 limits | Japanese Plate No. JE-50-3124; 14-in Mk 16-8; 13 in at 30 deg | armor 16 / US 20 | NBL | 1505-1540 | 1521 | -0.1 |
| NPG 5-47 limits | Average Quality U.S. Armor (Class A); 14-in Mk 16-8; 13 in at 30 deg | armor 20 (1935-43) / US 20 | NBL | 1569 | 1569 | -0.0 |
| NPG 5-47 limits | Average Quality U.S. Armor (Class A); 14-in Mk 16-8; 13 in at 30 deg | armor 21 (1944-50) / US 20 | NBL | 1569 | 1601 | +2.0 |
| NPG 5-47 limits | Japanese Plate No. JE-50-3113; 14-in Mk 16-8; 15 in at 30 deg | armor 16 / US 20 | NBL | 1601-1640 | 1712 | +5.7 |
| NPG 5-47 limits | Average Quality U.S. Armor (Class A); 14-in Mk 16-8; 15 in at 30 deg | armor 20 (1935-43) / US 20 | NBL | 1771 | 1766 | -0.3 |
| NPG 5-47 limits | Average Quality U.S. Armor (Class A); 14-in Mk 16-8; 15 in at 30 deg | armor 21 (1944-50) / US 20 | NBL | 1771 | 1897 | +7.1 |
| NPG 5-47 limits | German Plate No. 34563 (15"); 14-in Mk 16-8; 15 in at 30 deg | armor 9 (KC n/A 1928-36) / US 20 | NBL | 1917-1936 | 1766 | -8.3 |
| NPG 5-47 limits | German Plate No. 34563 (15"); 14-in Mk 16-8; 15 in at 30 deg | armor 10 (KC n/A 1936-45) / US 20 | NBL | 1917-1936 | 1863 | -3.3 |
| NPG 5-47 limits | Japanese 26" Turret Face Plate; 16-in Mk 8-6; 26 in at 0 deg | armor 16 / US 20 | NBL | 1778-1900 | 1839 | -0.0 |
| ex-OKLAHOMA limits | 128-069-B1 (printed "126-069; 14-in Mk 16-1; limit ~91.0 % | armor 19 (other Class A 1911-25) / US 19 | NBL | 1643 | 1733 | +5.5 |
| ex-OKLAHOMA limits | 128-069-B1 (printed "126-069; 14-in Mk 16-1; limit ~91.0 % | armor 22 (KC before 1911 incl. BNC) / US 19 | NBL | 1643 | 1567 | -4.6 |
| ex-OKLAHOMA limits | Ave. WWII: modern 13.5" Clas; 14-in Mk 16-8; limit 88.5 % | armor 20 (1935-43) / US 20 | NBL | 1598 | 1619 | +1.3 |
| ex-OKLAHOMA limits | Ave. WWII: modern 13.5" Clas; 14-in Mk 16-8; limit 88.5 % | armor 21 (1944-50) / US 20 | NBL | 1598 | 1652 | +3.4 |
| ex-OKLAHOMA limits | Ave. WWII: modern 13.5" Clas; 14-in Mk 16-4; limit ~96.0 % | armor 20 (1935-43) / US 19 | NBL | 1734 | 1704 | -1.7 |
| ex-OKLAHOMA limits | Ave. WWII: modern 13.5" Clas; 14-in Mk 16-4; limit ~96.0 % | armor 21 (1944-50) / US 19 | NBL | 1734 | 1739 | +0.3 |
| VH plate 3109 (British) | British through-crack limit 1740 f/s | armor 16 (VH, the menu class by name) / GB 16 non-Cardonald Mk 17B | HBL | 1740 | 1462 | -16.0 |
| VH plate 3109 (British) | British through-crack limit 1740 f/s | armor 16 (VH, the menu class by name) / GB 17 Cardonald Mk 17B | HBL | 1740 | 1334 | -23.3 |
| VH plate 3109 (British) | British through-crack limit 1740 f/s | armor 10 (KC n/A, Okun's published modelling) / GB 16 non-Cardonald Mk 17B | HBL | 1740 | 1557 | -10.5 |
| VH plate 3109 (British) | British through-crack limit 1740 f/s | armor 10 (KC n/A, Okun's published modelling) / GB 17 Cardonald Mk 17B | HBL | 1740 | 1507 | -13.4 |
| VH plate 3109 (British) | British perforation limit 1800 f/s | armor 16 (VH, the menu class by name) / GB 16 non-Cardonald Mk 17B | NBL | 1800 | 1526 | -15.2 |
| VH plate 3109 (British) | British perforation limit 1800 f/s | armor 16 (VH, the menu class by name) / GB 17 Cardonald Mk 17B | NBL | 1800 | 1526 | -15.2 |
| VH plate 3109 (British) | British perforation limit 1800 f/s | armor 10 (KC n/A, Okun's published modelling) / GB 16 non-Cardonald Mk 17B | NBL | 1800 | 1657 | -7.9 |
| VH plate 3109 (British) | British perforation limit 1800 f/s | armor 10 (KC n/A, Okun's published modelling) / GB 17 Cardonald Mk 17B | NBL | 1800 | 1657 | -7.9 |

Notes.

- NPG gives its limits as a percentage of BuOrd Ordnance Sketch 78841. The ft/sec here is that percentage of the sketch velocity at the plate's nominal gauge and obliquity (formula printed in NPG Report 5-47, p.2), and the port is run at the same pair. A band is the printed band ("118 +/- 1").
- The 26-inch turret plate (measured 1839 ft/sec) is the plate Okun took the VH quality from. Its zero residual is the fit, not a result.
- "British through-crack limit" is compared with the holing limit, as Okun does. The correspondence is his ("roughly equivalent"), and the larger residuals on those two rows may owe something to it.
- British entry 17 (the Cardonald Mk 17B) lowers the holing limit only; whether the trial shells were Cardonald ones is not recorded.

## 4. One-sided bounds

A bound is satisfied when the port's limit lies on the side the source states. The margin is port minus bound as a percentage of the bound: positive margins satisfy a "limit above" bound, negative ones a "limit below" bound.

| Dataset | Rows [limit, side] | Classes | Bounds satisfied | margin median % | min % | max % |
|---|---|---|---|---|---|---|
| ex-OKLAHOMA limits | Midvale non-cemented plate 2753 [NBL upper_bound] | armor 17 / US 20 | 1 of 1 | -5.4 | -5.4 | -5.4 |
| ex-OKLAHOMA limits | Bethlehem plates [NBL lower_bound] | armor 19 (other Class A 1911-25) / US 20 | 1 of 1 | +12.5 | +12.5 | +12.5 |
| ex-OKLAHOMA limits | Bethlehem plates [NBL lower_bound] | armor 22 (KC before 1911 incl. BNC) / US 20 | 1 of 1 | +1.7 | +1.7 | +1.7 |
| ex-OKLAHOMA limits | Bethlehem plates [NBL upper_bound] | armor 19 (other Class A 1911-25) / US 20 | 0 of 1 | +8.5 | +8.5 | +8.5 |
| ex-OKLAHOMA limits | Bethlehem plates [NBL upper_bound] | armor 22 (KC before 1911 incl. BNC) / US 20 | 1 of 1 | -1.9 | -1.9 | -1.9 |
| ex-OKLAHOMA limits | Bethlehem plates [NBL upper_bound] | armor 19 (other Class A 1911-25) / US 19 | 0 of 1 | +6.6 | +6.6 | +6.6 |
| ex-OKLAHOMA limits | Bethlehem plates [NBL upper_bound] | armor 22 (KC before 1911 incl. BNC) / US 19 | 1 of 1 | -3.6 | -3.6 | -3.6 |
| O.S. 751 Rev K Class A | 3-in Mk 29 Mod 2 [NBL lower_bound] | armor 20 (1935-43) / US 20 | 6 of 6 | +4.8 | +2.9 | +5.4 |
| O.S. 751 Rev K Class A | 3-in Mk 29 Mod 2 [NBL lower_bound] | armor 21 (1944-50) / US 20 | 6 of 6 | +7.0 | +5.0 | +7.5 |
| O.S. 751 Rev K Class A | 6-in Mk 35 Mod 9 [NBL lower_bound] | armor 20 (1935-43) / US 20 | 9 of 9 | +5.4 | +0.9 | +8.3 |
| O.S. 751 Rev K Class A | 6-in Mk 35 Mod 9 [NBL lower_bound] | armor 21 (1944-50) / US 20 | 9 of 9 | +7.6 | +3.0 | +10.6 |
| O.S. 751 Rev K Class A | 8-in Mk 21 Mod 5 [NBL lower_bound] | armor 20 (1935-43) / US 20 | 10 of 10 | +11.7 | +7.9 | +14.3 |
| O.S. 751 Rev K Class A | 8-in Mk 21 Mod 5 [NBL lower_bound] | armor 21 (1944-50) / US 20 | 10 of 10 | +14.0 | +10.1 | +22.8 |
| O.S. 751 Rev K Class A | 12-in Mk 18 Mod 1 [NBL lower_bound] | armor 20 (1935-43) / US 20 | 7 of 7 | +7.3 | +4.5 | +14.9 |
| O.S. 751 Rev K Class A | 12-in Mk 18 Mod 1 [NBL lower_bound] | armor 21 (1944-50) / US 20 | 7 of 7 | +9.4 | +6.7 | +17.2 |
| O.S. 751 Rev K Class A | 14-in Mk 16 Mod 8 [NBL lower_bound] | armor 20 (1935-43) / US 20 | 14 of 14 | +6.2 | +3.3 | +11.9 |
| O.S. 751 Rev K Class A | 14-in Mk 16 Mod 8 [NBL lower_bound] | armor 21 (1944-50) / US 20 | 14 of 14 | +9.3 | +5.8 | +14.2 |
| O.S. 751 Rev K Class A | 16-in Mk 8 Mod 6 [NBL lower_bound] | armor 20 (1935-43) / US 20 | 4 of 6 | +3.7 | -2.8 | +4.7 |
| O.S. 751 Rev K Class A | 16-in Mk 8 Mod 6 [NBL lower_bound] | armor 21 (1944-50) / US 20 | 4 of 6 | +5.8 | -0.8 | +6.9 |
| O.S. 696 Rev J vs Class A | 8-in Mk 19 [NBL upper_bound] | armor 20 (1935-43) / US 16 | 4 of 4 | -4.7 | -6.1 | -3.7 |
| O.S. 696 Rev J vs Class A | 8-in Mk 19 [NBL upper_bound] | armor 21 (1944-50) / US 16 | 4 of 4 | -2.7 | -4.1 | -1.8 |
| O.S. 696 Rev J vs Class A | 8-in Mk 19 [NBL upper_bound] | armor 20 (1935-43) / US 17 | 4 of 4 | -6.3 | -7.7 | -5.4 |
| O.S. 696 Rev J vs Class A | 8-in Mk 19 [NBL upper_bound] | armor 21 (1944-50) / US 17 | 4 of 4 | -4.4 | -5.8 | -3.5 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21 [NBL upper_bound] | armor 20 (1935-43) / US 19 | 0 of 4 | +3.6 | +1.9 | +4.1 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21 [NBL upper_bound] | armor 21 (1944-50) / US 19 | 0 of 4 | +5.7 | +4.0 | +6.2 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21 [NBL upper_bound] | armor 20 (1935-43) / US 20 | 4 of 4 | -1.6 | -3.1 | -1.1 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21 [NBL upper_bound] | armor 21 (1944-50) / US 20 | 2 of 4 | +0.4 | -1.2 | +0.9 |
| O.S. 696 Rev J vs Class A | 12-in Mk 18 [NBL upper_bound] | armor 20 (1935-43) / US 20 | 5 of 5 | -10.8 | -11.3 | -6.6 |
| O.S. 696 Rev J vs Class A | 12-in Mk 18 [NBL upper_bound] | armor 21 (1944-50) / US 20 | 5 of 5 | -5.3 | -9.2 | -4.7 |
| O.S. 696 Rev J vs Class A | 14-in Mk 16 [NBL upper_bound] | armor 20 (1935-43) / US 19 | 6 of 6 | -16.1 | -16.5 | -15.8 |
| O.S. 696 Rev J vs Class A | 14-in Mk 16 [NBL upper_bound] | armor 21 (1944-50) / US 19 | 6 of 6 | -14.3 | -14.8 | -14.1 |
| O.S. 696 Rev J vs Class A | 14-in Mk 16 [NBL upper_bound] | armor 20 (1935-43) / US 20 | 6 of 6 | -16.3 | -20.2 | -16.1 |
| O.S. 696 Rev J vs Class A | 14-in Mk 16 [NBL upper_bound] | armor 21 (1944-50) / US 20 | 6 of 6 | -14.6 | -18.6 | -14.3 |
| O.S. 696 Rev J vs Class A | 16-in Mk 5 [NBL upper_bound] | armor 20 (1935-43) / US 19 | 7 of 7 | -19.3 | -19.7 | -19.0 |
| O.S. 696 Rev J vs Class A | 16-in Mk 5 [NBL upper_bound] | armor 21 (1944-50) / US 19 | 7 of 7 | -17.7 | -18.1 | -17.3 |
| O.S. 696 Rev J vs Class A | 16-in Mk 5 [NBL upper_bound] | armor 20 (1935-43) / US 20 | 7 of 7 | -23.0 | -23.5 | -19.3 |
| O.S. 696 Rev J vs Class A | 16-in Mk 5 [NBL upper_bound] | armor 21 (1944-50) / US 20 | 7 of 7 | -21.4 | -21.9 | -17.7 |
| O.S. 696 Rev J vs Class A | 16-in Mk 8 [NBL upper_bound] | armor 20 (1935-43) / US 18 | 7 of 7 | -11.6 | -12.0 | -11.3 |
| O.S. 696 Rev J vs Class A | 16-in Mk 8 [NBL upper_bound] | armor 21 (1944-50) / US 18 | 7 of 7 | -9.8 | -10.2 | -9.5 |
| O.S. 696 Rev J vs Class A | 16-in Mk 8 [NBL upper_bound] | armor 20 (1935-43) / US 20 | 7 of 7 | -18.8 | -19.3 | -14.4 |
| O.S. 696 Rev J vs Class A | 16-in Mk 8 [NBL upper_bound] | armor 21 (1944-50) / US 20 | 7 of 7 | -17.2 | -17.6 | -12.7 |
| USNTMJ O-19 proof | Type 91 vs VH proof conditions [NBL upper_bound] | armor 16 / JP 9 | 3 of 3 | -8.7 | -11.3 | -7.9 |
| USNTMJ O-16 side armor | side armor over 275 mm [HBL lower_bound] | armor 16 / JP 9 | 5 of 5 | +12.6 | +12.3 | +14.2 |
| USNTMJ O-16 side armor | side armor over 275 mm [NBL lower_bound] | armor 16 / JP 9 | 5 of 5 | +14.9 | +14.6 | +16.6 |

The bounds that are not satisfied:

| Dataset | Row | Classes | Bound ft/s | Port ft/s | Port - bound % |
|---|---|---|---|---|---|
| ex-OKLAHOMA limits | 128-559-B1; 14-in Mk 16-8; limit <84.0 % | armor 19 (other Class A 1911-25) / US 20 | limit must be below 1517 | 1646 | +8.5 |
| ex-OKLAHOMA limits | 128-069-B1 (printed "126-069; 14-in Mk 16-4; limit <90.0 % | armor 19 (other Class A 1911-25) / US 19 | limit must be below 1625 | 1733 | +6.6 |
| O.S. 751 Rev K Class A | 16-in Mk 8-6; 13 in at 35 deg; spec 1420 f/s | armor 20 (1935-43) / US 20 | limit must be above 1420 | 1380 | -2.8 |
| O.S. 751 Rev K Class A | 16-in Mk 8-6; 13 in at 35 deg; spec 1420 f/s | armor 21 (1944-50) / US 20 | limit must be above 1420 | 1408 | -0.8 |
| O.S. 751 Rev K Class A | 16-in Mk 8-6; 14 in at 35 deg; spec 1500 f/s | armor 20 (1935-43) / US 20 | limit must be above 1500 | 1467 | -2.2 |
| O.S. 751 Rev K Class A | 16-in Mk 8-6; 14 in at 35 deg; spec 1500 f/s | armor 21 (1944-50) / US 20 | limit must be above 1500 | 1497 | -0.2 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21; 5 in at 30 deg; spec 1290 f/s | armor 20 (1935-43) / US 19 | limit must be below 1290 | 1315 | +1.9 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21; 5 in at 30 deg; spec 1290 f/s | armor 21 (1944-50) / US 19 | limit must be below 1290 | 1342 | +4.0 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21; 5.5 in at 30 deg; spec 1380 f/s | armor 20 (1935-43) / US 19 | limit must be below 1380 | 1423 | +3.1 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21; 5.5 in at 30 deg; spec 1380 f/s | armor 21 (1944-50) / US 19 | limit must be below 1380 | 1452 | +5.2 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21; 6 in at 30 deg; spec 1470 f/s | armor 20 (1935-43) / US 19 | limit must be below 1470 | 1529 | +4.0 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21; 6 in at 30 deg; spec 1470 f/s | armor 21 (1944-50) / US 19 | limit must be below 1470 | 1561 | +6.2 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21; 6 in at 30 deg; spec 1470 f/s | armor 21 (1944-50) / US 20 | limit must be below 1470 | 1483 | +0.9 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21; 6.5 in at 30 deg; spec 1570 f/s | armor 20 (1935-43) / US 19 | limit must be below 1570 | 1634 | +4.1 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21; 6.5 in at 30 deg; spec 1570 f/s | armor 21 (1944-50) / US 19 | limit must be below 1570 | 1667 | +6.2 |
| O.S. 696 Rev J vs Class A | 8-in Mk 21; 6.5 in at 30 deg; spec 1570 f/s | armor 21 (1944-50) / US 20 | limit must be below 1570 | 1584 | +0.9 |

Notes.

- **O.S. 751 Rev K (29 October 1947)** is an armor specification: the plate passes if no more than half the projectile body gets through, so the velocity is below an acceptable plate's Navy limit. Only the 52 rows without a footnote are used. By its date entry 21 is the natural class, but its velocities may be older than the revision; both entries are shown.
- **O.S. 696 Rev J (10 June 1943)** is a projectile specification: the shell "must completely penetrate ... with no damage reducing explosive effectiveness". FACEHD80's "'Effective' Ballistic Limit" is at or below its Navy limit on every one of these rows, so "complete and effective" reduces to the Navy limit. The headings give the Mark but not the Mod, so every menu entry the Mark can fall under is run. Okun's note 2 says Revision J moved these Class A velocities up for a 1.025 % rise in armor quality, which is why the 8-inch Mk 21 rows sit so close to the limit.
- **ex-OKLAHOMA** bounds come from two shots a plate; impact 29871 behind the "<84.0" bound is internally inconsistent in the transcription (see the provenance note).
- **USNTMJ O-16** side-armor rows are a much milder test than a limit (the shell may not sink in past its shoulder), and the table does not say which rows are face-hardened. They are weak evidence.

The Japanese proof conditions, read as limits through the margin the report quotes:

| Proof condition | Vs ft/s | Claimed limit (Vs - 130, or - 200) ft/s | Port NBL ft/s | Port - claimed % |
|---|---|---|---|---|
| 18" Proj. (46cm Type 91); 410 mm VH at 30 deg; Vs 1723 f/s | 1723 | 1523 | 1528 | +0.3 |
| 16" Proj. (40cm/41cm Type 91); 380 mm VH at 20 deg; Vs 1575 f/s | 1575 | 1445 | 1438 | -0.5 |
| 14" Proj. (36cm Type 91); 330 mm VH at 20 deg; Vs 1591 f/s | 1591 | 1461 | 1466 | +0.3 |

## 5. Single shots (direction only)

A shot recorded as a complete penetration should be at or above the predicted Navy limit, any other shot below it.

| Dataset | Rows | Classes | n | complete, port says complete | complete, port says not | not complete, port says complete | not complete, port says not |
|---|---|---|---|---|---|---|---|
| NPG 5-47 shots | Japanese experimental VH plate 3133 | armor 16 (VH, the menu class by name) / US 20 | 4 | 2 | 0 | 2 | 0 |
| NPG 5-47 shots | Japanese experimental VH plate 3133 | armor 10 (KC n/A, Okun's published modelling of this plate) / US 20 | 4 | 2 | 0 | 1 | 1 |
| NPG 5-47 shots | Japanese experimental VH plate 3133 | armor 16 (VH, the menu class by name) / US 19 | 2 | 1 | 0 | 1 | 0 |
| NPG 5-47 shots | Japanese experimental VH plate 3133 | armor 10 (KC n/A, Okun's published modelling of this plate) / US 19 | 2 | 1 | 0 | 1 | 0 |
| NPG 5-47 shots | Japanese production VH plates | armor 16 / US 20 | 7 | 3 | 1 | 0 | 3 |
| ex-OKLAHOMA shots | Midvale non-cemented plate 2753 | armor 17 / US 20 | 2 | 2 | 0 | 0 | 0 |
| ex-OKLAHOMA shots | Bethlehem plates | armor 19 (other Class A 1911-25) / US 20 | 4 | 0 | 2 | 0 | 2 |
| ex-OKLAHOMA shots | Bethlehem plates | armor 22 (KC before 1911 incl. BNC) / US 20 | 4 | 1 | 1 | 0 | 2 |
| ex-OKLAHOMA shots | Bethlehem plates | armor 19 (other Class A 1911-25) / US 19 | 2 | 0 | 1 | 0 | 1 |
| ex-OKLAHOMA shots | Bethlehem plates | armor 22 (KC before 1911 incl. BNC) / US 19 | 2 | 1 | 0 | 1 | 0 |
| Vickers 12-in Mk VIIA, 20 deg | capped | armor 12 (British KC 1912-21) / GB 8 | 7 | 1 | 0 | 5 | 1 |
| Vickers 12-in Mk VIIA, 20 deg | capped | armor 13 (British KC 1922-30) / GB 8 | 7 | 1 | 0 | 4 | 2 |
| Vickers 12-in Mk VIIA, 20 deg | cap removed | armor 12 (British KC 1912-21) / GB 8 | 13 | 1 | 1 | 1 | 10 |
| Vickers 12-in Mk VIIA, 20 deg | cap removed | armor 13 (British KC 1922-30) / GB 8 | 13 | 1 | 1 | 0 | 11 |
| HOOD trials 1919 | Series A, 7-in upper belt | armor 12 / GB 9; 1-in H.T. backing as in the memorandum | 3 | 3 | 0 | 0 | 0 |
| HOOD trials 1919 | Series A, 7-in upper belt | armor 12 / GB 9; 1-in H.T. + 1-in cement (Okun's description) | 3 | 3 | 0 | 0 | 0 |
| MONTANA barbette plates | 20.6-in Class A barbette plates | armor 20 / US 18; thickness 20.64 in | 2 | 0 | 0 | 1 | 1 |
| MONTANA barbette plates | 20.6-in Class A barbette plates | armor 20 / US 18; thickness 20.88 in | 2 | 0 | 0 | 0 | 2 |
| MONTANA barbette plates | 20.6-in Class A barbette plates | armor 20 / US 18 | 1 | 1 | 0 | 0 | 0 |

Shots on the wrong side of the predicted Navy limit (the Vickers trial is listed separately below):

| Dataset | Shot | Classes | Observed | Striking ft/s | Port NBL ft/s | NBL - striking % | Note |
|---|---|---|---|---|---|---|---|
| NPG 5-47 shots | JE-50-3133 impact 33396; 8-in Mk 21-5 | armor 16 (VH, the menu class by name) / US 20 | incomplete | 1627 | 1488 | -8.5 | Pene. as printed: Inc. |
| NPG 5-47 shots | JE-50-3133 impact 33399; 8-in Mk 21-5 | armor 16 (VH, the menu class by name) / US 20 | incomplete | 1706 | 1493 | -12.5 | Pene. as printed: Inc. |
| NPG 5-47 shots | JE-50-3133 impact 33399; 8-in Mk 21-5 | armor 10 (KC n/A, Okun's published modelling of this plate) / US 20 | incomplete | 1706 | 1656 | -2.9 | Pene. as printed: Inc. |
| NPG 5-47 shots | JE-50-3133 impact 33402; 8-in Mk 21-3 | armor 16 (VH, the menu class by name) / US 19 | incomplete | 1808 | 1564 | -13.5 | Pene. as printed: Inc. |
| NPG 5-47 shots | JE-50-3133 impact 33402; 8-in Mk 21-3 | armor 10 (KC n/A, Okun's published modelling of this plate) / US 19 | incomplete | 1808 | 1734 | -4.1 | Pene. as printed: Inc. |
| NPG 5-47 shots | JE-50-3113 impact 33426; 14-in Mk 16-8 | armor 16 / US 20 | complete | 1657 | 1713 | +3.4 | Pene. as printed: Comp. |
| ex-OKLAHOMA shots | plate 128-559-B1 impact 29869; 14-in Mk 16-8 | armor 19 (other Class A 1911-25) / US 20 | complete | 1583 | 1652 | +4.4 |  |
| ex-OKLAHOMA shots | plate 128-559-B1 impact 29871; 14-in Mk 16-8 | armor 19 (other Class A 1911-25) / US 20 | complete | 1442 | 1623 | +12.6 | DOUBTFUL ROW: printed velocity and %NBL disagree (see proven |
| ex-OKLAHOMA shots | plate 128-559-B1 impact 29871; 14-in Mk 16-8 | armor 22 (KC before 1911 incl. BNC) / US 20 | complete | 1442 | 1467 | +1.7 | DOUBTFUL ROW: printed velocity and %NBL disagree (see proven |
| ex-OKLAHOMA shots | plate 128-069-B1 impact 30341; 14-in Mk 16-1 | armor 22 (KC before 1911 incl. BNC) / US 19 | incomplete | 1631 | 1578 | -3.2 |  |
| ex-OKLAHOMA shots | plate 128-069-B1 impact 30347; 14-in Mk 16-4 | armor 19 (other Class A 1911-25) / US 19 | complete | 1703 | 1784 | +4.8 |  |
| MONTANA barbette plates | Midvale plate, 2084 f/s at 29.3 deg | armor 20 / US 18; thickness 20.64 in | incomplete | 2084 | 2073 | -0.5 | had the same thing happen, except that its explosive cavity  |

Notes.

- Plate 3133: with the VH entry the port's limit is below all three incomplete shots (by 8 to 14 % of their striking velocity); as KC n/A, below two of the three. Same finding as the limit rows of section 3, seen shot by shot.
- ex-OKLAHOMA impact 29871 is the doubtful row; it is on the wrong side under either class.
- HOOD: three identical shots, all complete, limit predicted 20 % below the striking velocity. It could hardly have failed.
- MONTANA plate 6C132A1: the base of the shell stayed in the plate. It is counted as complete (the major part of the projectile passed), as NPG counts it.

### The Vickers 12-inch Mk VIIA trial, shot by shot

20 shots at 20 degrees on three "new KC plates" (two by Vickers, one by Brown), shells with and without the cap. The source separates "pit" (not holed), "holing only" and "partial penetration" (holed, shell not through) and "complete penetration", so the holing limit can be tested as well.

| Shells | Classes | n | holed, port says holed | holed, port says not | not holed, port says holed | not holed, port says not | all three states right (not holed / holed / complete) |
|---|---|---|---|---|---|---|---|
| capped | armor 12 (British KC 1912-21) / GB 8 | 7 | 3 | 0 | 3 | 1 | 2 |
| capped | armor 13 (British KC 1922-30) / GB 8 | 7 | 3 | 0 | 3 | 1 | 2 |
| cap removed | armor 12 (British KC 1912-21) / GB 8 | 13 | 6 | 2 | 1 | 4 | 9 |
| cap removed | armor 13 (British KC 1922-30) / GB 8 | 13 | 3 | 5 | 0 | 5 | 8 |

| Shot | Striking ft/s | Plate damage as printed | Outcome | Port HBL / NBL, armor 12 | Port HBL / NBL, armor 13 |
|---|---|---|---|---|---|
| Vickers 6" plate test 1, capped | 960 | Hole 12.4" x 12" | holed | 793 / 872 | 832 / 915 |
| Vickers 6" plate test 2, capped | 774 | Pit 2.3" deep | not holed | 793 / 872 | 832 / 915 |
| Vickers 6" plate test 3, uncapped | 970 | Pit 6.8" deep | not holed | 1012 / 1112 | 1061 / 1165 |
| Vickers 6" plate test 4, uncapped | 928 | Hole 15.5" x 13.5" | holed | 1012 / 1112 | 1061 / 1165 |
| Vickers 6" plate test 5, uncapped | 952 | Pit 5.3" deep | not holed | 1012 / 1112 | 1061 / 1165 |
| Vickers 6" plate test 6, uncapped | 1028 | Hole 12" x 11" | holed | 1012 / 1112 | 1061 / 1165 |
| Vickers 6" plate test 7, uncapped | 1199 | Hole (size unknown) | complete | 1012 / 1112 | 1061 / 1165 |
| Vickers 6" plate test 8, uncapped | 1069 | Hole 11.12" x 12.3" | holed | 1012 / 1112 | 1061 / 1165 |
| Vickers 8" plate test 1, capped | 1155 | Pit 1.3" deep | not holed | 1013 / 1114 | 1065 / 1171 |
| Vickers 8" plate test 2, capped | 1242 | Pit 2.1" deep | not holed | 1013 / 1114 | 1065 / 1171 |
| Vickers 8" plate test 3, capped | 1380 | Hole 19.3" x 14.9" | holed | 1013 / 1114 | 1065 / 1171 |
| Vickers 8" plate test 4, uncapped | 1460 | Hole 15.4" x 17.6" | holed | 1299 / 1427 | 1362 / 1496 |
| Vickers 8" plate test 5, uncapped | 1352 | Hole 15.5" x 14.1" | holed | 1299 / 1427 | 1362 / 1496 |
| Vickers 8" plate test 6, uncapped | 1206 | Pit 2.25" deep | not holed | 1299 / 1427 | 1362 / 1496 |
| Vickers 8" plate test 7, uncapped | 1267 | Hole 14.3" x 13.2" | complete | 1299 / 1427 | 1362 / 1496 |
| Brown 8" plate test 1, capped | 1258 | Pit 2" deep | not holed | 1013 / 1114 | 1065 / 1171 |
| Brown 8" plate test 2, capped | 1346 | Hole 18.6" x 14.6" | complete | 1013 / 1114 | 1065 / 1171 |
| Brown 8" plate test 3, uncapped | 1258 | Pit 2.6" deep | not holed | 1299 / 1427 | 1362 / 1496 |
| Brown 8" plate test 4, uncapped | 1326 | Pit 4.4" deep | not holed | 1299 / 1427 | 1362 / 1496 |
| Brown 8" plate test 5, uncapped | 1344 | Hole 11.5" x 14.1" | holed | 1299 / 1427 | 1362 / 1496 |

Okun cites this table to show how scattered such results are (the uncapped complete penetration at 1267 ft/sec on the Vickers 8-inch plate sits below three failures). The capped results are not scatter: every capped shot on the 8-inch plates between 1155 and 1380 ft/sec failed where the port predicts success.

## 6. M79APCLC against the 3-inch M79 shot (NPG Report 2-46, Table I, all 152 rows)

Inputs: diameter 3 in, weight 15 lb (the table does not print it; NPG Report 12-44, p.2, and NPG Report 4-46, Table I, both print 15.0 lb for the 3-inch M79, and the comparison does not depend on it because measured and predicted velocity scale with weight in the same way), thickness 3 x (e/d), plate quality 1.00, elongation 25 %. The measured limit velocity follows from Hershey's coefficient F by the report's own definition. The table was keyed twice, independently, from a scan in which several digits are hard to tell apart; `npg_2-46_table1_3in_m79_vs_homogeneous.md` says how the two keyings were compared and which cells stay uncertain. The coefficients used here are pinned by the table's own arithmetic wherever it prints a corrected value.

The bands of the summary were written down before the residuals in them were looked at, and were not moved afterwards: obliquity at 5, 25 and 35 degrees, thickness every 0.3 caliber, tensile strength every 10,000 psi.

| Comparison | n | median % | half the rows within % | mean % | min % | max % |
|---|---|---|---|---|---|---|
| **port vs limit from corrected F (the program's plate standard), all obliquities and thicknesses** | 106 | +0.2 | 1.2 | +0.5 | -5.8 | +12.8 |
| - the same, obliquity 0 to under 5 degrees | 42 | +0.1 | 0.9 | +0.2 | -3.8 | +12.8 |
| - the same, obliquity 5 to under 25 degrees | 24 | +0.1 | 1.0 | +0.2 | -1.9 | +3.1 |
| - the same, obliquity 25 to under 35 degrees | 26 | +0.2 | 1.5 | -0.2 | -5.8 | +4.0 |
| - the same, obliquity 35 to under 50 degrees | 14 | +2.6 | 2.6 | +2.9 | -1.7 | +8.5 |
| - the same, thickness 0 to under 0.3 caliber | 11 | +2.6 | 2.9 | +3.2 | -3.2 | +12.8 |
| - the same, thickness 0.3 to under 0.6 caliber | 23 | +0.1 | 0.7 | +0.5 | -3.1 | +4.0 |
| - the same, thickness 0.6 to under 0.9 caliber | 36 | -0.5 | 1.5 | -0.5 | -4.3 | +5.7 |
| - the same, thickness 0.9 to under 1.2 caliber | 21 | +0.8 | 1.5 | +0.4 | -5.8 | +3.1 |
| - the same, thickness 1.2 to under 2 caliber | 15 | +0.2 | 0.5 | +0.5 | -1.5 | +6.1 |
| **port vs limit from uncorrected F (plates of 85-135 kpsi as tested)** | 144 | +1.0 | 2.0 | +1.7 | -6.6 | +17.5 |
| - the same, tensile strength 80 to under 100 kpsi | 16 | +8.5 | 8.5 | +8.7 | +1.4 | +17.5 |
| - the same, tensile strength 100 to under 110 kpsi | 26 | +3.5 | 3.6 | +4.1 | -3.6 | +15.7 |
| - the same, tensile strength 110 to under 120 kpsi | 50 | +0.8 | 1.3 | +0.5 | -5.2 | +7.2 |
| - the same, tensile strength 120 to under 130 kpsi | 44 | -0.2 | 1.5 | -0.4 | -4.6 | +4.2 |
| - the same, tensile strength 130 to under 150 kpsi | 8 | -1.6 | 2.5 | -0.8 | -6.6 | +2.8 |
| plates the table marks as brittle or laminated, uncorrected F (not in the rows above) | 8 | +4.2 | 4.1 | +4.9 | -0.6 | +12.9 |

| Row | The table's remark | Plate tensile kpsi | Port NBL ft/s | Measured (plate as tested) ft/s | % | Measured (corrected to 115 kpsi, 15 C) ft/s | % |
|---|---|---|---|---|---|---|---|
| pp.38-39 plate 1478, e/d 0.655, 30 deg |  | 123 | 1301 | 1306 | -0.4 |  |  |
| pp.38-39 plate 9473, e/d 1.68, 0.5 deg |  | 107 | 2205 | 2154 | +2.3 | 2200 | +0.2 |
| pp.38-39 plate 10359, e/d 1.225, 0.5 deg |  | 91 | 1802 | 1650 | +9.2 | 1790 | +0.7 |
| pp.38-39 plate 10359, e/d 1.3, 20 deg |  | 92 | 1924 | 1778 | +8.2 | 1923 | +0.1 |
| pp.38-39 plate 10359, e/d 1.298, 30 deg |  | 92 | 1997 | 1838 | +8.6 | 1987 | +0.5 |
| pp.38-39 plate 10650, e/d 0.669, 30 deg |  | 104 | 1318 | 1265 | +4.2 | 1305 | +1.0 |
| pp.38-39 plate 40497, e/d 0.489, 29.7 deg |  | 112 | 1084 | 1070 | +1.3 | 1083 | +0.0 |
| pp.38-39 plate 40498, e/d 0.502, 29.5 deg |  | 127 | 1101 | 1090 | +0.9 |  |  |
| pp.38-39 plate 40500, e/d 0.488, 29.8 deg |  | 121 | 1083 | 1065 | +1.7 |  |  |
| pp.38-39 plate 40502, e/d 0.495, 0.5 deg |  | 104 | 1024 | 997 | +2.7 | 1031 | -0.7 |
| pp.38-39 plate 40502, e/d 0.495, 20 deg |  | 104 | 1053 | 1017 | +3.5 | 1051 | +0.1 |
| pp.38-39 plate 40502, e/d 0.49, 30 deg |  | 104 | 1087 | 1049 | +3.6 | 1088 | -0.1 |
| pp.38-39 plate 40502, e/d 0.488, 38 deg |  | 105 | 1143 | 1079 | +6.0 | 1113 | +2.7 |
| pp.38-39 plate 40819, e/d 0.507, 29.5 deg |  | 117 | 1107 | 1090 | +1.5 | 1101 | +0.6 |
| pp.38-39 plate 40915, e/d 0.493, 1 deg |  | 123 | 1021 | 1054 | -3.1 | 1024 | -0.3 |
| pp.38-39 plate 40915, e/d 0.502, 8 deg |  | 124 | 1037 | 1067 | -2.8 | 1037 | +0.0 |
| pp.38-39 plate 40915, e/d 0.49, 14 deg |  | 125 | 1031 | 1022 | +0.8 | 1029 | +0.2 |
| pp.38-39 plate 40915, e/d 0.495, 20 deg |  | 123 | 1053 | 1037 | +1.5 | 1041 | +1.1 |
| pp.38-39 plate 40915, e/d 0.498, 29.7 deg |  | 123 | 1096 | 1080 | +1.5 | 1096 | +0.0 |
| pp.38-39 plate 40915, e/d 0.497, 40 deg |  | 124 | 1181 | 1173 | +0.6 | 1179 | +0.1 |
| pp.38-39 plate 40916, e/d 0.498, 29.5 deg |  | 113 | 1095 | 1081 | +1.3 | 1091 | +0.4 |
| pp.38-39 plate 40917, e/d 0.494, 29.5 deg |  | 125 | 1090 | 1076 | +1.2 |  |  |
| pp.40-41 plate 42024, e/d 0.368, 0.5 deg |  | 102 | 825 | 811 | +1.8 | 852 | -3.1 |
| pp.40-41 plate 42024, e/d 0.37, 20 deg |  | 102 | 852 | 819 | +4.1 | 859 | -0.7 |
| pp.40-41 plate 42024, e/d 0.368, 30 deg |  | 102 | 882 | 843 | +4.6 | 884 | -0.2 |
| pp.40-41 plate 42024, e/d 0.371, 37 deg |  | 102 | 928 | 862 | +7.7 | 903 | +2.7 |
| pp.40-41 plate 42024, e/d 0.369, 41.5 deg |  | 103 | 972 | 914 | +6.4 | 958 | +1.5 |
| pp.40-41 plate 42024, e/d 0.37, 44 deg |  | 102 | 1017 | 947 | +7.4 | 993 | +2.4 |
| pp.40-41 plate 42024, e/d 0.372, 49 deg |  | 102 | 1178 | 1083 | +8.7 | 1137 | +3.6 |
| pp.40-41 plate 42024, e/d 0.367, 0 deg |  | 115 | 824 | 841 | -2.0 | 837 | -1.6 |
| pp.40-41 plate 42024, e/d 0.37, 19.8 deg |  | 115 | 852 | 862 | -1.1 | 858 | -0.7 |
| pp.40-41 plate 42024, e/d 0.368, 30 deg |  | 115 | 882 | 852 | +3.5 | 848 | +4.0 |
| pp.40-41 plate 55909, e/d 0.408, 2 deg | Brittle plate | 117 | 895 | 897 | -0.3 | 891 | +0.4 |
| pp.40-41 plate 55909, e/d 0.435, 31 deg | Brittle plate | 117 | 1007 | 892 | +12.9 | 884 | +13.9 |
| pp.40-41 plate 59533, e/d 0.809, 0.5 deg |  | 109 | 1388 | 1393 | -0.4 | 1417 | -2.0 |
| pp.40-41 plate 59533, e/d 0.807, 20 deg |  | 109 | 1425 | 1404 | +1.5 | 1425 | -0.0 |
| pp.40-41 plate 59533, e/d 0.813, 30 deg |  | 109 | 1487 | 1505 | -1.2 | 1529 | -2.7 |
| pp.40-41 plate 59533, e/d 0.813, 0.5 deg |  | 113 | 1392 | 1411 | -1.4 | 1411 | -1.4 |
| pp.40-41 plate 59533, e/d 0.808, 20 deg |  | 113 | 1426 | 1439 | -0.9 | 1442 | -1.1 |
| pp.40-41 plate 59533, e/d 0.813, 30 deg |  | 113 | 1487 | 1522 | -2.3 | 1526 | -2.5 |
| pp.40-41 plate 59533, e/d 0.811, 33 deg |  | 115 | 1508 | 1542 | -2.2 | 1539 | -2.0 |
| pp.40-41 plate 59533, e/d 0.813, 0.5 deg |  | 125 | 1392 | 1400 | -0.5 | 1385 | +0.5 |
| pp.40-41 plate 59533, e/d 0.812, 19.5 deg |  | 125 | 1428 | 1469 | -2.7 | 1453 | -1.7 |
| pp.40-41 plate 59533, e/d 0.813, 24.3 deg |  | 125 | 1453 | 1497 | -3.0 | 1482 | -1.9 |
| pp.40-41 plate 59533, e/d 0.812, 28 deg |  | 125 | 1473 | 1509 | -2.4 | 1492 | -1.3 |
| pp.40-41 plate 70015, e/d 0.238, 2 deg |  | 110 | 561 | 572 | -1.8 | 580 | -3.2 |
| pp.40-41 plate 70015, e/d 0.236, 21 deg |  | 109 | 574 | 559 | +2.7 | 569 | +0.9 |
| pp.40-41 plate 70015, e/d 0.235, 31 deg |  | 109 | 595 | 568 | +4.9 | 579 | +2.9 |
| pp.40-41 plate 70015, e/d 0.236, 40 deg |  | 112 | 641 | 618 | +3.6 | 624 | +2.6 |
| pp.40-41 plate 70015, e/d 0.236, 46.5 deg |  | 109 | 724 | 656 | +10.4 | 667 | +8.5 |
| pp.42-43 plate 70015, e/d 0.236, 0.5 deg |  | 118 | 557 | 579 | -3.7 | 571 | -2.4 |
| pp.42-43 plate 70015, e/d 0.236, 20 deg |  | 114 | 573 | 574 | -0.2 | 572 | +0.0 |
| pp.42-43 plate 70015, e/d 0.236, 30 deg |  | 118 | 595 | 590 | +0.8 | 581 | +2.4 |
| pp.42-43 plate 70015, e/d 0.236, 38.2 deg |  | 118 | 628 | 607 | +3.6 | 599 | +5.0 |
| pp.42-43 plate 70015, e/d 0.236, 45 deg |  | 118 | 697 | 667 | +4.4 | 659 | +5.9 |
| pp.42-43 plate 83880, e/d 0.244, 4 deg |  | 122 | 576 | 590 | -2.4 |  |  |
| pp.42-43 plate 85187, e/d 1.016, 0.5 deg |  | 87 | 1599 | 1441 | +10.9 | 1591 | +0.5 |
| pp.42-43 plate 85187, e/d 1.016, 30 deg |  | 87 | 1708 | 1548 | +10.4 | 1709 | -0.1 |
| pp.42-43 plate 85187, e/d 1.02, 35 deg |  | 87 | 1763 | 1627 | +8.4 | 1795 | -1.7 |
| pp.42-43 plate 85187, e/d 1.021, 0.5 deg |  | 111 | 1604 | 1569 | +2.2 | 1591 | +0.8 |
| pp.42-43 plate 85187, e/d 1.02, 14 deg |  | 111 | 1624 | 1619 | +0.3 | 1643 | -1.1 |
| pp.42-43 plate 85187, e/d 1.024, 19.8 deg |  | 110 | 1651 | 1597 | +3.4 | 1618 | +2.1 |
| pp.42-43 plate 85187, e/d 1.007, 0 deg |  | 126 | 1590 | 1619 | -1.8 | 1580 | +0.6 |
| pp.42-43 plate 85187, e/d 1.002, 10 deg |  | 126 | 1595 | 1598 | -0.2 | 1558 | +2.4 |
| pp.42-43 plate 85187, e/d 1.005, 14.2 deg |  | 126 | 1610 | 1602 | +0.5 | 1562 | +3.1 |
| pp.42-43 plate 87207, e/d 0.806, 0.5 deg | Brittle plate | 112 | 1385 | 1333 | +3.9 |  |  |
| pp.42-43 plate 87207, e/d 0.806, 30 deg | Brittle plate | 112 | 1479 | 1489 | -0.6 |  |  |
| pp.42-43 plate 87207, e/d 0.809, 0 deg | Brittle plate | 126 | 1388 | 1292 | +7.5 |  |  |
| pp.42-43 plate 87207, e/d 0.809, 30 deg | Brittle plate | 126 | 1483 | 1445 | +2.6 |  |  |
| pp.42-43 plate 87547, e/d 0.65, 1 deg |  | 131 | 1212 | 1231 | -1.5 |  |  |
| pp.42-43 plate 87547, e/d 0.652, 30 deg |  | 131 | 1297 | 1318 | -1.6 |  |  |
| pp.42-43 plate 89002A, e/d 0.993, 0.5 deg |  | 114 | 1576 | 1550 | +1.7 | 1547 | +1.9 |
| pp.42-43 plate 89004A1, e/d 0.996, 0.5 deg |  | 117 | 1579 | 1591 | -0.8 | 1575 | +0.2 |
| pp.42-43 plate 89004A, e/d 0.99, 0 deg |  | 116 | 1573 | 1561 | +0.8 | 1548 | +1.6 |
| pp.44-45 plate 89001A7, e/d 1.01, 0 deg |  | 114 | 1593 | 1599 | -0.4 | 1602 | -0.6 |
| pp.44-45 plate 90940A1, e/d 0.664, 0.5 deg |  | 91 | 1228 | 1194 | +2.9 | 1247 | -1.5 |
| pp.44-45 plate 90940A, e/d 0.662, 0.5 deg |  | 111 | 1226 | 1242 | -1.3 | 1245 | -1.5 |
| pp.44-45 plate 90940A2, e/d 0.665, 0 deg |  | 114 | 1229 | 1237 | -0.6 | 1234 | -0.4 |
| pp.44-45 plate 98193, e/d 0.659, 30 deg |  | 116 | 1306 | 1307 | -0.1 | 1301 | +0.4 |
| pp.44-45 plate 107238, e/d 0.455, 2 deg |  | 119 | 968 | 998 | -2.9 |  |  |
| pp.44-45 plate 107238, e/d 0.455, 30 deg |  | 119 | 1034 | 1023 | +1.1 |  |  |
| pp.44-45 plate 107238, e/d 0.46, 35 deg |  | 118 | 1073 | 1064 | +0.9 |  |  |
| pp.44-45 plate 107238, e/d 0.46, 45 deg |  | 119 | 1221 | 1288 | -5.2 |  |  |
| pp.44-45 plate 107716, e/d 0.666, 0.5 deg |  | 120 | 1230 | 1233 | -0.2 |  |  |
| pp.44-45 plate 107716, e/d 0.668, 20 deg |  | 120 | 1267 | 1255 | +1.0 |  |  |
| pp.44-45 plate 107716, e/d 0.668, 29.8 deg |  | 120 | 1316 | 1277 | +3.0 |  |  |
| pp.44-45 plate 107716, e/d 0.666, 34 deg |  | 120 | 1344 | 1331 | +1.0 |  |  |
| pp.44-45 plate 107716, e/d 0.66, 40 deg |  | 120 | 1407 | 1444 | -2.6 |  |  |
| pp.44-45 plate 119652, e/d 0.326, 0.5 deg |  | 117 | 746 | 743 | +0.4 |  |  |
| pp.44-45 plate 119652, e/d 0.326, 30 deg |  | 117 | 796 | 743 | +7.2 |  |  |
| pp.44-45 plate 125687, e/d 0.206, 0 deg |  | 118 | 488 | 502 | -2.9 |  |  |
| pp.44-45 plate 125687, e/d 0.206, 45 deg |  | 118 | 611 | 605 | +1.0 |  |  |
| pp.44-45 plate 127804A1, e/d 1.01, 0.5 deg |  | 114 | 1593 | 1567 | +1.7 | 1563 | +1.9 |
| pp.44-45 plate 127804A2, e/d 1.01, 0.5 deg |  | 114 | 1593 | 1573 | +1.3 | 1570 | +1.5 |
| pp.44-45 plate 140037, e/d 0.202, 0 deg |  | 125 | 479 | 502 | -4.6 |  |  |
| pp.44-45 plate 140037, e/d 0.204, 20.2 deg |  | 125 | 497 | 509 | -2.4 |  |  |
| pp.44-45 plate 140037, e/d 0.204, 30 deg |  | 125 | 516 | 527 | -2.0 |  |  |
| pp.44-45 plate 140037, e/d 0.204, 40 deg |  | 125 | 556 | 561 | -1.0 |  |  |
| pp.44-45 plate 140037, e/d 0.203, 45 deg |  | 125 | 602 | 617 | -2.4 |  |  |
| pp.30-31 plate 149824, e/d 0.403, 1.5 deg |  | 128 | 887 | 881 | +0.6 |  |  |
| pp.30-31 plate 149824, e/d 0.396, 14 deg |  | 124 | 886 | 877 | +1.1 |  |  |
| pp.30-31 plate 149824, e/d 0.402, 20 deg |  | 128 | 910 | 873 | +4.2 |  |  |
| pp.30-31 plate 149824, e/d 0.4, 30 deg |  | 128 | 942 | 907 | +3.8 |  |  |
| pp.30-31 plate 149824, e/d 0.396, 34 deg |  | 124 | 956 | 926 | +3.2 |  |  |
| pp.30-31 plate 149824, e/d 0.4, 37.8 deg |  | 128 | 991 | 982 | +1.0 |  |  |
| pp.30-31 plate 158494, e/d 0.0846, 0 deg |  | 106 | 210 | 181 | +15.7 | 186 | +12.8 |
| pp.30-31 plate 167162, e/d 1.373, 0.5 deg |  | 116 | 1938 | 1838 | +5.4 | 1827 | +6.1 |
| pp.30-31 plate 694385, e/d 0.244, 30 deg |  | 130 | 614 | 630 | -2.4 |  |  |
| pp.30-31 plate F1790, e/d 0.662, 30 deg |  | 115 | 1310 | 1331 | -1.6 | 1331 | -1.6 |
| pp.30-31 plate F3076, e/d 0.657, 0 deg |  | 85 | 1220 | 1143 | +6.7 | 1269 | -3.8 |
| pp.30-31 plate F3076, e/d 0.66, 20 deg |  | 85 | 1258 | 1116 | +12.7 | 1239 | +1.5 |
| pp.30-31 plate F3076, e/d 0.657, 29.8 deg |  | 85 | 1302 | 1143 | +14.0 | 1269 | +2.6 |
| pp.30-31 plate F3076, e/d 0.658, 39.8 deg |  | 85 | 1402 | 1193 | +17.5 | 1326 | +5.7 |
| pp.30-31 plate F3076, e/d 0.658, 44.8 deg |  | 85 | 1523 | 1343 | +13.4 | 1491 | +2.1 |
| pp.30-31 plate X9021, e/d 1.068, 0.5 deg |  | 120 | 1651 | 1721 | -4.1 | 1688 | -2.2 |
| pp.30-31 plate X12904, e/d 0.65, 2 deg |  | 122 | 1212 | 1211 | +0.1 |  |  |
| pp.30-31 plate X12904, e/d 0.65, 29.8 deg |  | 122 | 1293 | 1340 | -3.5 |  |  |
| pp.30-31 plate X16835, e/d 0.431, 3 deg |  | 132 | 932 | 908 | +2.7 |  |  |
| pp.30-31 plate X16835, e/d 0.429, 29.8 deg |  | 132 | 991 | 965 | +2.8 |  |  |
| pp.30-31 plate X16919, e/d 0.505, 1 deg |  | 130 | 1036 | 1057 | -2.0 |  |  |
| pp.30-31 plate X16919, e/d 0.505, 30 deg |  | 130 | 1107 | 1078 | +2.7 |  |  |
| pp.30-31 plate X18305, e/d 0.671, 0 deg |  | 110 | 1236 | 1224 | +1.0 | 1237 | -0.1 |
| pp.30-31 plate X18305, e/d 0.671, 20 deg |  | 110 | 1271 | 1252 | +1.5 | 1266 | +0.4 |
| pp.30-31 plate X18305, e/d 0.67, 30 deg |  | 110 | 1319 | 1299 | +1.5 | 1315 | +0.3 |
| pp.30-31 plate X18305, e/d 0.669, 34.5 deg |  | 110 | 1352 | 1336 | +1.3 | 1349 | +0.3 |
| pp.30-31 plate X18305, e/d 0.671, 37 deg |  | 110 | 1380 | 1374 | +0.4 | 1387 | -0.5 |
| pp.32-33 plate X18305, e/d 0.669, 0.5 deg |  | 123 | 1234 | 1241 | -0.6 | 1230 | +0.3 |
| pp.32-33 plate X18305, e/d 0.669, 20 deg |  | 123 | 1269 | 1270 | -0.1 | 1259 | +0.8 |
| pp.32-33 plate X18305, e/d 0.668, 29.8 deg |  | 123 | 1316 | 1301 | +1.1 | 1289 | +2.1 |
| pp.32-33 plate X19797, e/d 0.513, 1 deg | Laminated Plate | 127 | 1047 | 959 | +9.1 |  |  |
| pp.32-33 plate X19797, e/d 0.51, 29.5 deg | Laminated Plate | 127 | 1111 | 1065 | +4.4 |  |  |
| pp.32-33 plate DD36, e/d 1.443, 0.5 deg |  | 92 | 2001 | 1869 | +7.1 | 2004 | -0.2 |
| pp.32-33 plate DD36, e/d 1.403, 0.5 deg |  | 103 | 1965 | 1900 | +3.4 | 1961 | +0.2 |
| pp.32-33 plate DD36, e/d 1.44, 0.5 deg |  | 110 | 1998 | 1975 | +1.1 | 2002 | -0.2 |
| pp.32-33 plate DD37, e/d 1.35, 0 deg |  | 108 | 1918 | 1841 | +4.1 | 1897 | +1.1 |
| pp.32-33 plate DD37, e/d 1.39, 0 deg |  | 108 | 1954 | 1891 | +3.3 | 1952 | +0.1 |
| pp.32-33 plate DD37, e/d 1.36, 15 deg |  | 108 | 1957 | 1929 | +1.4 | 1987 | -1.5 |
| pp.32-33 plate DD37, e/d 1.355, 0 deg |  | 127 | 1922 | 1987 | -3.3 | 1905 | +0.9 |
| pp.32-33 plate DD37, e/d 1.355, 0 deg |  | 135 | 1922 | 2059 | -6.6 | 1908 | +0.7 |
| pp.32-33 plate DD804, e/d 1.067, 30 deg |  | 109 | 1762 | 1829 | -3.6 | 1871 | -5.8 |
| pp.32-33 plate GG125, e/d 1.61, 0 deg |  | 116 | 2146 | 2150 | -0.2 | 2150 | -0.2 |
| pp.32-33 plate GG125, e/d 1.63, 0 deg |  | 116 | 2163 | 2184 | -1.0 | 2184 | -1.0 |
| pp.32-33 plate GG296, e/d 0.819, 3 deg |  | 97 | 1399 | 1348 | +3.8 | 1427 | -2.0 |
| pp.32-33 plate GG296, e/d 0.823, 20 deg |  | 97 | 1442 | 1383 | +4.3 | 1464 | -1.5 |
| pp.32-33 plate GG296, e/d 0.823, 30 deg |  | 97 | 1499 | 1477 | +1.4 | 1565 | -4.3 |
| pp.32-33 plate GG296, e/d 0.824, 30 deg |  | 103 | 1500 | 1488 | +0.8 | 1546 | -3.0 |
| pp.32-33 plate GG296, e/d 0.825, 20 deg |  | 111 | 1445 | 1426 | +1.3 | 1444 | +0.0 |
| pp.34-35 plate GG346 1/8, e/d 1.035, 0.5 deg |  | 117 | 1618 | 1642 | -1.5 | 1616 | +0.2 |
| pp.34-35 plate HH135, e/d 1.016, 0 deg |  | 121 | 1599 | 1607 | -0.5 | 1584 | +0.9 |
| pp.34-35 plate HH135, e/d 1.02, 15 deg |  | 121 | 1628 | 1620 | +0.5 | 1600 | +1.8 |
| pp.34-35 plate HH161, e/d 0.975, 1 deg |  | 125 | 1558 | 1584 | -1.6 | 1536 | +1.4 |
| pp.34-35 plate 53E246A8, e/d 0.662, 30 deg |  | 116 | 1310 | 1292 | +1.4 | 1286 | +1.9 |

### The same shot in NPG Report 12-44: limit velocities as printed, to 60 degrees

NPG Report 12-44 (1944) prints, for the same shot, the limit velocity itself and the shot's weight (15.0 lb), on single plates out to 60 degrees: 17 rows, of which 13 are measured limits with the projectile undeformed (the rest are lower bounds, or limits with the shot deformed or shattered, which is not what the program models; they are listed, not summarised). The plates are as tested, 116 to 127 thousand psi; the report does not say which plate of a gauge a row used. Up to 30 degrees (10 rows) the port is within -4.0 to +3.2 %, median +0.5 %. Above that there are three rows: 0.6 in at 45 degrees, -16.6 %; 0.6 in at 60 degrees, +0.5 %; 0.73 in at 60 degrees, -12.7 %. The two large misses are on thin plate, and there the two reports disagree with each other: at 45 degrees on the 0.6-inch plate this report prints F = 35,000 (and a percentage of the sketch value, 94, that does not follow from it), while Table I of NPG Report 2-46, two years later, prints 29,200 for plate 125687 at the same obliquity - against which the port is +1.0 %. The later table is the one the program was built on. Three of this report's plates are plates of that table (125687, X18305, 85187) and at least one limit is the same figure in both, so below 50 degrees this is not independent evidence; the 60-degree rows are new.

| Row (plate gauge, obliquity) | Projectile after impact | Port NBL ft/s | Printed limit ft/s | % | In the summary |
|---|---|---|---|---|---|
| Table I, 0.6 in, 0 deg | undeformed | 474 | 494 | -4.0 | yes |
| Table I, 1.5 in, 0 deg | not printed | 1030 | 1050 | -1.9 | yes |
| Table I, 2 in, 0 deg | undeformed | 1231 | 1210 | +1.8 | yes |
| Table I, 2.4 in, 0 deg | undeformed | 1379 | 1378 | +0.0 | yes |
| Table I, 3.2 in, 0 deg | undeformed | 1650 | 1598 | +3.2 | yes |
| Table I, 2 in, 20 deg | undeformed | 1266 | 1229 | +3.0 | yes |
| Table I, 1.5 in, 30 deg | undeformed | 1100 | 1082 | +1.7 | yes |
| Table I, 2 in, 30 deg | deformed | 1315 | 1276 | +3.1 | no |
| Table I, 2 in, 40 deg | deformed | 1416 | 1625 | -12.9 | no |
| Table I, 0.6 in, 45 deg | undeformed | 594 | 712 | -16.6 | yes |
| Table I, 1.5 in, 45 deg | shattered | 1290 | >1464 | -11.9 | no |
| Table I, 0.6 in, 60 deg | undeformed | 1004 | 999 | +0.5 | yes |
| Table I, 1.5 in, 60 deg | shattered | 2415 | >2274 | +6.2 | no |
| Table II, 0.73 in, 0 deg (reprinted from an earlier report) | undeformed | 574 | 589 | -2.6 | yes |
| Table II, 1.36 in, 0 deg (reprinted from an earlier report) | undeformed | 966 | 996 | -3.0 | yes |
| Table II, 1.36 in, 30 deg (reprinted from an earlier report) | undeformed | 1032 | 1023 | +0.9 | yes |
| Table II, 0.73 in, 60 deg (reprinted from an earlier report) | undeformed | 1208 | 1384 | -12.7 | yes |

Only the uncapped M79 on homogeneous plate is inside this program. The flat-nosed test shot and the Japanese cap-head shells are outside it and were not run.

Capped Navy shells against Class B are outside it too: the program says of itself that its projectile "has no AP cap, hood, or windscreen, and no explosive filler cavity" (M79apclc.bas:13-14). But that is the use the application most often makes of it (decks, turret roofs, Class B belts), so what it gives there is measured separately, against the 46 measured limits of `bhnFormulaVsNBLResults.csv`, each run as the application runs it (total weight, plate quality 1.00, 25 % elongation). On 46 measured limits of capped U.S. Navy AP (12 to 18 in) against Class B plate, this program's limit was a median 6.6 % BELOW the measured one at 0-36° obliquity (36 limits, -12.8 % to +2.9 %) and a median 11.2 % ABOVE it at 50-65° (10 limits, -2.8 % to +20.7 %). `tests/test_m79apclc_real_world_validation.py` prints the 46 rows (with Okun's own HCWCALC figure for each) and pins these numbers; the M79APCLC kernel shows the same sentence as a caution with every shell that has a cap, a windscreen or a filler on record.

## 7. FACEHARD 6.8 rows of apShellVsArmor (soft check, nothing asserted)

Okun printed FACEHARD 6.8 limits beside each Harvey test set. 54 of those rows carry everything needed to run version 8.0 (the weights are printed with 18 of the 34 Harvey tables; the modified-face variants and the Krupp tables were not attempted). Armor entry 4; the two pre-1910 US projectile pairs (entries 3/4 and 5/6) give identical rows. Port minus printed, % of printed:

| Okun's FACEHARD 6.8 row vs port row | Limit | n | median % | mean % | min % | max % |
|---|---|---|---|---|---|---|
| APC Shell, no shatter assumed vs H1 / N1 | HBL | 17 | +1.6 | +2.1 | +0.7 | +4.3 |
| APC Shell, no shatter assumed vs H1 / N1 | NBL | 17 | +1.5 | +2.1 | +0.7 | +4.3 |
| AP Shell, shatter + max damage vs H2 / N2 | HBL | 18 | +2.0 | +2.2 | +0.7 | +4.3 |
| AP Shell, shatter + max damage vs H2 / N2 | NBL | 18 | +2.0 | +2.2 | +0.7 | +4.3 |
| AP Shell, shatter only vs H3 / N3 | HBL | 18 | -8.2 | -8.1 | -9.4 | -6.1 |
| AP Shell, shatter only vs H3 / N3 | NBL | 18 | -8.2 | -8.1 | -9.5 | -6.2 |

The correspondence of rows between the two versions is by the wording of their labels and is itself uncertain for "shatter only". One printed row flagged as a source typo (holing limit above Navy limit) is left out of the statistics.

## 8. Rows of the bundle that were not run

| File | Rows | Why not run |
|---|---|---|
| `npg_5-47_japanese_heavy_armor_shots.csv` | 20 | Class B (homogeneous) plates struck by capped AP: FACEHARD is for face-hardened plate, M79APCLC for an uncapped M79-shaped shot |
| `npg_5-47_limits_and_reference_plates.csv` | 22 | Class B limit rows: same reason |
| `npg_5-47_limits_and_reference_plates.csv` | 1 | US plate RR324: gauge printed as 7"/3", no unambiguous thickness |
| `buord_os751_revK_armor_acceptance_specs.csv` | 295 | Class B tables and uptake gratings: homogeneous plate vs capped AP, Special Common, or the uncapped 12-in AP bomb (not M79-shaped) |
| `buord_os751_revK_armor_acceptance_specs.csv` | 31 | Class A rows with footnote 3: complete penetration is not cause for failure, so the velocity sets no bound |
| `buord_os696_revJ_projectile_acceptance_specs.csv` | 27 | Class B tables: capped AP vs homogeneous plate |
| `buord_os696_revJ_projectile_acceptance_specs.csv` | 7 | 3-in and 6-in Class A tables: Army light-tank-type face-hardened plate (Okun's note 1), not in FACEHARD's armor menu |
| `hood_1919_dno_trials.csv` | 3 | Series B: homogeneous H.T. deck plates struck by capped APC |
| `usntmj_o16_japanese_armor_acceptance_spec.csv` | 27 | horizontal (homogeneous) protection, 'as directed' rows, side plates of 275 mm and under (type not stated), and the misprinted 475/375 mm row |
| `usntmj_o19_type91_projectile_proof_conditions.csv` | 2 | 20 cm and 15.5 cm Type 91 vs NVNC: homogeneous plate; the shell is flat-nosed under its cap head, not M79-shaped (15.5 cm has no velocity) |
| `usntmj_o19_table18_type91_penetrating_capabilities.csv` | 5 | the table does not define what its velocity means |
| `usntmj_o16_20cm_type91_limit_FM_vs_obliquity.csv` | 10 | homogeneous plate, no plate thickness given, shell not M79-shaped |
| `npg_2-46_table1_3in_comm_mk3_ap_type_a_vs_homogeneous.csv` | 19 | the first page of Hershey's Table I: 3-in Common Mk 3 and AP Type A projectiles, not the M79 shot that M79APCLC is the program of (their weights are in NPG Report 4-46, Table I) |
| `npg_12-44_tables1-2_3in_m79_vs_homogeneous.csv` | 1 | the 'Deck Structure' row: three plates spaced 2 ft apart, not one plate |
| `npg_12-44_tables1-2_3in_flatnose_vs_homogeneous.csv` | 26 | flat-nosed shot: outside M79APCLC (fixed M79 nose) and FACEHARD |
| `npg_4-46_table1_projectile_data_selected.csv` | 48 | projectile data, an input |
| `npg_6-44_3in_classA_m61_shots.csv` | 32 | 3-in Class A plate struck by the Army 3-in M61 AP: neither the projectile nor so thin a face-hardened plate is in FACEHARD's menus |
| `npg_6-44_3in_classA_m61_limits.csv` | 8 | the limits of the same eight plates: same reason |
| `davis_1897_us_face_hardened_uncapped_spread1.csv` | 36 | single impacts on Harvey and early face-hardened plates, 1894-96: not yet run - each needs its outcome (through or not) read from Davis's wording and a class for its projectile; Okun's FACEHARD 6.8 rows for the same test sets are the soft check of section 7 |
| `okun_british_wwi_apc_cap_windscreen_weights.csv` | 55 | projectile data, an input |
| `npg_1942_3in_flatnose_vs_sts_hershey_cards.csv` | 44 | flat-nosed shot: outside M79APCLC (fixed M79 nose) and FACEHARD |
| `usntmj_type91_projectile_data.csv` | 10 | projectile data, an input |
| `npg_3-47_table1_usn_ap_projectile_design_data.csv` | 4 | projectile data, an input |
| `okun_apshell_hypothetical_midvale1916_predictions.csv` | 16 | FACEHARD 6.8 hypothetical examples: no measurement, older program |
| `okun_apshell_formula_predictions.csv` | 96 | M79APCLC and Cleland Davis rows: printed outputs of other formulae, not checked |
| `okun_apshell_formula_predictions.csv` | 84 | FACEHARD 6.8 rows not attempted in the soft check: weights not printed with the table, modified-face-thickness variants, the Krupp tables |
| `okun_published_facehard80_predictions.csv` | 1 | row 10: a plate quality Okun derives by hand, not a program output |

## 9. What the tests assert

`tests/test_real_world_trials.py`:

- every data file has its expected row count; the percent-of-sketch columns of NPG 5-47 and the ex-OKLAHOMA memorandum, and the U and cosine columns of NPG 2-46 Table I, recompute from the transcribed inputs (the seven rows whose printed U does not are named in the test);
- the port's output for every case equals the pinned value, and the summary tables equal the pinned tables (any change to the port shows as a diff in `tests/real_world_trials_pinned.py`);
- the port equals the captured FACEHD80.EXE output on all 22 of Okun's published cases, and reproduces his printed number within 1 ft/sec on the rows whose inputs are stated, with row 0 recorded as the exception it is;
- one sanity bound and no accuracy threshold: a predicted limit must be within a factor 0.70 to 1.43 of the measured limit or bound (a shot within 0.5 to 2). The factor is not a tolerance on the model. It is set by the mapping mistakes it has to catch: feet for metres moves a velocity by 3.28, and on the limit rows here an obliquity taken from the plate face instead of the normal moves FACEHARD's limit by a factor of 2.1 or more and a thickness in centimetres read as inches by 2.2 or more (a test demonstrates both). It does not catch pounds taken for kilograms, which moves FACEHARD's limit only by 0.88 or 1.14; the weights are guarded instead by NPG's printed percent-of-sketch, which goes as the square root of the weight and is reproduced to half a point. The worst row here, -23 %, is inside the window.
