# Real-world trials beside the ports: results

**Generated file.** Written by `tools/export_real_world_trials_validation.py` from the CSVs in this folder; the wording comes from `tools/real_world_trials_results_template.md`, every number from the port as it stood when the script was last run. The same numbers are pinned in `tests/real_world_trials_pinned.py` and checked by `tests/test_real_world_trials.py`, so a table here cannot drift from the code without a test failing.

This is a measurement of how Okun's programs, as ported, compare with plates that were actually fired at. It is not an acceptance test and nothing here was tuned. The ports are line-by-line copies of FACEHARD 8.0 and M79APCLC; where a number below is off, it is Okun's model that is off for that plate, unless section 1 says the port differs from his program (it does not, on any case checked).

How to read the tables:

- **Port - measured %** is positive when the port's limit is higher than the measured one (the port makes the plate look stronger, or the shell weaker, than the trial found).
- **Classes.** Armor and projectile classes are entries of Okun's own menus, chosen from what the source says about the plate and shell. Where the source does not settle the class, every candidate has its own row. No row was chosen because it fits better, and none should be read that way.
- **Striking velocity.** FACEHD80 must be given one. Each case uses its own row's velocity (the shot's, the measured limit's, or the bound's), rounded to a whole number.
- **Not independent.** Okun set FACEHARD's armor and projectile constants from Naval Proving Ground data that include several of the reports used here. He derives the quality of Japanese VH from the 26-inch turret plate of NPG Report 5-47 (his NavWeaps article tech-040), and the US Class A averages quoted in that report and the O.S. 751 tables are his reference points for US armor. M79APCLC is built on Hershey's NPG analysis of the 3-inch M79 shot, the subject of NPG Report 2-46. Agreement on those rows shows that the port returns what the model was fitted to; it is not a prediction confirmed. The rows that can embarrass the model are the ones it was not fitted to: one-off plates, pre-1920 plates, British trials.

{{N_CASES}} FACEHARD cases were run ({{N_LIMIT}} against measured limits, {{N_BOUND}} against one-sided bounds, {{N_SHOT}} single shots); the port refused {{N_REFUSED}} of them. 22 rows went to M79APCLC.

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
10. {{M79_FINDING}}
11. **FACEHARD 6.8 rows of apShellVsArmor:** version 8.0 is 0.7 to 4.3 % above Okun's 6.8 figures on the no-shatter and shatter-plus-damage rows and 6 to 9 % below on the shatter-only rows. Okun's change notes list revisions to the Harvey and pre-1910 logic between the two versions (7.0, 7.3, 7.5/7.6, 7.9); nothing follows about the port.

## 2. Okun's own printed FACEHARD 8.0 numbers

Source: `okun_published_facehard80_predictions.csv` (what he printed), `okun_published_facehard80_exe_recheck.csv` (the original program on the same inputs, captured by `tools/capture_okun_published_fh80_cases.py`).

"Inputs: stated" means every input that can move the printed quantity is in his text. "Inferred" means one is not, and the recheck file's `note` column says which and what was run instead (the other readings are in that file too). For the hard-capped shells the body weight he does not give does not matter: the recheck runs two of those cases at two body weights each and the limits page is identical (the remaining velocity is not, but he quotes none for them). The striking velocity he does not give does not change the eight limit rows.

{{PRINTED}}

What is missing from his text, case by case:

- Rows 0-9 (VH-plates paper): striking velocity and body weight. Rows 4-5 also lack the armor selection number ("average quality early-WWII Class A armor"); entry 20 reproduces both numbers exactly, entry 21 gives 1728 and 1819.
- Rows 11-12 (HOOD, 7-inch belt): armor and projectile selection numbers and the backing-material type. Entry 12, British entry 9 and backing type 3 with 1 inch of cement reproduce the 634 ft/sec exactly; with those inputs the program's exit angle is 30.88 degrees, a deflection of 9.12, not the printed 9.22. Type 4 gives 625 ft/sec and 9.30; no cement gives 640 and 9.01.
- Rows 13-14 (the "0.857 quality" what-if): what he typed. Entering the plate as 6 inches thick (6/7 = 0.857) reproduces both numbers exactly; typing Q = 0.857 does not (625 ft/sec, 9.30 degrees), nor does scaling Q and QDAM by 0.857 (801 ft/sec, though the deflection is 5.98).
- Rows 15-19 (BISMARCK scenarios): backing. With the belt's 1-inch HT plus 1-inch cement all five numbers are exact; with no backing the program gives 1525 ft/sec and 21.16 degrees, 2034, 1231 and 5.73.

Row 0 stands apart. Its inputs are stated, the companion Navy limit on the same run is exact, and the program prints 1585 ft/sec where the paper says 1424. A scan of all 25 armor entries against all 20 US projectile entries at these dimensions finds no selection whose limits page carries both 1742 and 1424 (the test repeats the scan). It is a slip in the paper or an input not mentioned; it is not a port defect.

## 3. Measured limits

Summary by group of rows and class candidate:

{{LIMIT_SUMMARY}}

Every row:

{{LIMIT_ROWS}}

Notes.

- NPG gives its limits as a percentage of BuOrd Ordnance Sketch 78841. The ft/sec here is that percentage of the sketch velocity at the plate's nominal gauge and obliquity (formula printed in NPG Report 5-47, p.2), and the port is run at the same pair. A band is the printed band ("118 +/- 1").
- The 26-inch turret plate (measured 1839 ft/sec) is the plate Okun took the VH quality from. Its zero residual is the fit, not a result.
- "British through-crack limit" is compared with the holing limit, as Okun does. The correspondence is his ("roughly equivalent"), and the larger residuals on those two rows may owe something to it.
- British entry 17 (the Cardonald Mk 17B) lowers the holing limit only; whether the trial shells were Cardonald ones is not recorded.

## 4. One-sided bounds

A bound is satisfied when the port's limit lies on the side the source states. The margin is port minus bound as a percentage of the bound: positive margins satisfy a "limit above" bound, negative ones a "limit below" bound.

{{BOUND_SUMMARY}}

The bounds that are not satisfied:

{{BOUND_VIOLATIONS}}

Notes.

- **O.S. 751 Rev K (29 October 1947)** is an armor specification: the plate passes if no more than half the projectile body gets through, so the velocity is below an acceptable plate's Navy limit. Only the 52 rows without a footnote are used. By its date entry 21 is the natural class, but its velocities may be older than the revision; both entries are shown.
- **O.S. 696 Rev J (10 June 1943)** is a projectile specification: the shell "must completely penetrate ... with no damage reducing explosive effectiveness". FACEHD80's "'Effective' Ballistic Limit" is at or below its Navy limit on every one of these rows, so "complete and effective" reduces to the Navy limit. The headings give the Mark but not the Mod, so every menu entry the Mark can fall under is run. Okun's note 2 says Revision J moved these Class A velocities up for a 1.025 % rise in armor quality, which is why the 8-inch Mk 21 rows sit so close to the limit.
- **ex-OKLAHOMA** bounds come from two shots a plate; impact 29871 behind the "<84.0" bound is internally inconsistent in the transcription (see the provenance note).
- **USNTMJ O-16** side-armor rows are a much milder test than a limit (the shell may not sink in past its shoulder), and the table does not say which rows are face-hardened. They are weak evidence.

The Japanese proof conditions, read as limits through the margin the report quotes:

{{USNTMJ_CLAIM}}

## 5. Single shots (direction only)

A shot recorded as a complete penetration should be at or above the predicted Navy limit, any other shot below it.

{{SHOT_SUMMARY}}

Shots on the wrong side of the predicted Navy limit (the Vickers trial is listed separately below):

{{SHOT_MISSES}}

Notes.

- Plate 3133: with the VH entry the port's limit is below all three incomplete shots (by 8 to 14 % of their striking velocity); as KC n/A, below two of the three. Same finding as the limit rows of section 3, seen shot by shot.
- ex-OKLAHOMA impact 29871 is the doubtful row; it is on the wrong side under either class.
- HOOD: three identical shots, all complete, limit predicted 20 % below the striking velocity. It could hardly have failed.
- MONTANA plate 6C132A1: the base of the shell stayed in the plate. It is counted as complete (the major part of the projectile passed), as NPG counts it.

### The Vickers 12-inch Mk VIIA trial, shot by shot

20 shots at 20 degrees on three "new KC plates" (two by Vickers, one by Brown), shells with and without the cap. The source separates "pit" (not holed), "holing only" and "partial penetration" (holed, shell not through) and "complete penetration", so the holing limit can be tested as well.

{{HOLING_SUMMARY}}

{{VICKERS_ROWS}}

Okun cites this table to show how scattered such results are (the uncapped complete penetration at 1267 ft/sec on the Vickers 8-inch plate sits below three failures). The capped results are not scatter: every capped shot on the 8-inch plates between 1155 and 1380 ft/sec failed where the port predicts success.

## 6. M79APCLC against the 3-inch M79 shot (NPG Report 2-46, Table I, all {{N_M79}} rows)

Inputs: diameter 3 in, weight 15 lb (the table does not print it; NPG Report 12-44, p.2, and NPG Report 4-46, Table I, both print 15.0 lb for the 3-inch M79, and the comparison does not depend on it because measured and predicted velocity scale with weight in the same way), thickness 3 x (e/d), plate quality 1.00, elongation 25 %. The measured limit velocity follows from Hershey's coefficient F by the report's own definition. The table was keyed twice, independently, from a scan in which several digits are hard to tell apart; `npg_2-46_table1_3in_m79_vs_homogeneous.md` says how the two keyings were compared and which cells stay uncertain. The coefficients used here are pinned by the table's own arithmetic wherever it prints a corrected value.

The bands of the summary were written down before the residuals in them were looked at, and were not moved afterwards: obliquity at 5, 25 and 35 degrees, thickness every 0.3 caliber, tensile strength every 10,000 psi.

{{M79_SUMMARY}}

{{M79_ROWS}}

### The same shot in NPG Report 12-44: limit velocities as printed, to 60 degrees

{{M79_1244_TEXT}}

{{M79_1244_ROWS}}

Only the uncapped M79 on homogeneous plate is inside this program. The flat-nosed test shot and the Japanese cap-head shells are outside it and were not run.

Capped Navy shells against Class B are outside it too: the program says of itself that its projectile "has no AP cap, hood, or windscreen, and no explosive filler cavity" (M79apclc.bas:13-14). But that is the use the application most often makes of it (decks, turret roofs, Class B belts), so what it gives there is measured separately, against the 46 measured limits of `bhnFormulaVsNBLResults.csv`, each run as the application runs it (total weight, plate quality 1.00, 25 % elongation). {{M79_CAPPED_COMPARISON}} `tests/test_m79apclc_real_world_validation.py` prints the 46 rows (with Okun's own HCWCALC figure for each) and pins these numbers; the M79APCLC kernel shows the same sentence as a caution with every shell that has a cap, a windscreen or a filler on record.

## 7. FACEHARD 6.8 rows of apShellVsArmor (soft check, nothing asserted)

Okun printed FACEHARD 6.8 limits beside each Harvey test set. {{N_APSHELL}} of those rows carry everything needed to run version 8.0 (the weights are printed with 18 of the 34 Harvey tables; the modified-face variants and the Krupp tables were not attempted). Armor entry 4; the two pre-1910 US projectile pairs (entries 3/4 and 5/6) give identical rows. Port minus printed, % of printed:

{{APSHELL}}

The correspondence of rows between the two versions is by the wording of their labels and is itself uncertain for "shatter only". One printed row flagged as a source typo (holing limit above Navy limit) is left out of the statistics.

## 8. Rows of the bundle that were not run

{{EXCLUDED}}

## 9. What the tests assert

`tests/test_real_world_trials.py`:

- every data file has its expected row count; the percent-of-sketch columns of NPG 5-47 and the ex-OKLAHOMA memorandum, and the U and cosine columns of NPG 2-46 Table I, recompute from the transcribed inputs (the seven rows whose printed U does not are named in the test);
- the port's output for every case equals the pinned value, and the summary tables equal the pinned tables (any change to the port shows as a diff in `tests/real_world_trials_pinned.py`);
- the port equals the captured FACEHD80.EXE output on all 22 of Okun's published cases, and reproduces his printed number within 1 ft/sec on the rows whose inputs are stated, with row 0 recorded as the exception it is;
- one sanity bound and no accuracy threshold: a predicted limit must be within a factor 0.70 to 1.43 of the measured limit or bound (a shot within 0.5 to 2). The factor is not a tolerance on the model. It is set by the mapping mistakes it has to catch: feet for metres moves a velocity by 3.28, and on the limit rows here an obliquity taken from the plate face instead of the normal moves FACEHARD's limit by a factor of 2.1 or more and a thickness in centimetres read as inches by 2.2 or more (a test demonstrates both). It does not catch pounds taken for kilograms, which moves FACEHARD's limit only by 0.88 or 1.14; the weights are guarded instead by NPG's printed percent-of-sketch, which goes as the square root of the weight and is reproduced to half a point. The worst row here, -23 %, is inside the window.
