# Vickers 12" Mk VIIA APC ("Greenboy") vs three new British KC plates at 20° — ADM 186/169 Appendix "F" (via Okun)

File: `adm186-169_vickers_12in_mk7a_vs_kc_20deg.csv` — 20 shots. Builder: `tools/build_trial_csv_small_sets.py` (function `vickers12`).

## Source
- Table "VICKERS 12" Mk VIIA APC SHELLS VS THREE NEW KC PLATES @ 20° OBLIQUITY (From APPENDIX "F" to Unknown Document in British
  National Archives File ADM186/169)" in Nathan Okun, "Problems Involved in Evaluating Armor Penetration" (8/29/2018), RTF:
  http://www.navweaps.com/index_nathan/Problems%20Involved%20in%20Evaluating%20Armor%20Penetration.rtf (retrieved 2026-12-17;
  the table was typed from a plain-text rendering of the RTF). The raw download is not kept in the repo.
- The primary (TNA ADM 186/169, an Admiralty C.B. volume of c. 1919–21) was not seen; Okun does not identify the parent document.
- Copyright: Okun's transcription © Nathan Okun (reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps). Underlying Admiralty data
  are out of Crown copyright.

## Content and conventions
- Columns as printed: PLATE | TEST # | CAP? | TEST V | PLATE DAMAGE | PROJECTILE FINAL CONDITION. Velocities in f/s. Obliquity 20°
  from the plate normal (British/US convention). Shell: "Full Weight 854 lb, 747.4 lb w/o AP cap or windscreen"; made by Vickers
  at the end of WWI; "All projectiles lose their AP caps and windscreens on impact."
- 8 shots on a Vickers 6" plate (2 capped, 6 uncapped), 7 on a Vickers 8" plate (3 capped, 4 uncapped), 5 on a Brown 8" plate
  (2 capped, 3 uncapped). No test dates, plate numbers, hardness or exact thickness at impact are given.
- Okun's glosses in the table: "Entire (= no significant damage)", "Whole (= cavity intact)", "Broke up (= in several or many
  pieces)"; "Partial Penetrations are in-between the Holing Limit and the Complete Penetration Limit".
- Okun's readings (copied to `remarks`): Vickers 8" plate NBL above 1460 f/s; Brown 8" plate NBL ≈ 1345 f/s "with no conflicting
  results"; uncapped shatter velocity at 20° ≈ 1100 f/s minimum; Vickers 6" shot 7 was fired with the projectile recovered from shot 6
  ("Projectile #6 reshoot (!)" — re-banded and fired again, per Okun's commentary).

## Ambiguities
- "Brown" = presumably John Brown & Co. (not expanded in the source).
- The 6" plate "Holing Only" results at 928–1069 f/s with pits (no hole) at 952 and 970 f/s show a wide zone of mixed results;
  Vickers 8" uncapped shot 7 (1267 f/s, complete penetration, whole) contradicts shots 4–6 — Okun's point in citing the table.
- Whether "CAP? = No" shells were fired without a windscreen as well is not stated.

## Mapping notes (written before the validation was run; what is run is in the last section)
| Rows | FACEHARD armor | Projectile | Confidence |
|---|---|---|---|
| capped shots | 12 "British average KC-type Armor manufactured 1912-21" | British menu 8 "12-in Mk 7A GREEN BOY (=Hard cap/delay fuze) APC (1918-45)", D 12", WT 854, WB 747.4 | Medium–high for classes; plates are individual ("new KC plates", makers Vickers and Brown) and scatter is large. |
| uncapped shots | 12 | same projectile with WT = WB = 747.4 (decapped convention used elsewhere in the repo's corpus) | Medium. Tests FH80's uncapped/shatter branch at 20° on 0.5- and 0.67-calibre plates. |

Useful comparisons: holing limit on 6" KC at 20° lies between 774–960 f/s (capped) and ≈ 928–1069 f/s (uncapped, mixed);
8" KC complete-penetration limit ≈ 1345 f/s (Brown) to > 1460 f/s (Vickers) for a shell that breaks up.

## How it is used in the validation
All 20 shots are run through FACEHARD: British projectile entry 8 ("12-in Mk 7A GREEN BOY"), armor entries 12 (British KC
1912-21) and 13 (1922-30) because the plates are undated. Shells fired without the cap are entered the way FACEHD80 is meant to be
used - full weight 854 lb, body 747.4 lb, "AP cap removed? Y" - not by typing the body weight as the total (this supersedes the
note in the table above). "Pit" is read as not holed, "Holing Only" and "Partial Penetration" as holed but not complete. This is
the dataset where the port is furthest from the trial (capped shells).
Case construction: `tests/real_world_trials.py`. Results: `RESULTS.md` in this folder. Where two classes are named, both are run and reported; neither is preferred.
