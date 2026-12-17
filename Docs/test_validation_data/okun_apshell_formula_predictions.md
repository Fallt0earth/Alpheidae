# Okun, "Armor-Piercing Shells Versus Armor" — the per-section "Results from Formulae" tables (PREDICTIONS)

Files:
- `okun_apshell_formula_predictions.csv` — 234 rows from 43 formula tables (34 Harvey Ni-steel, 9 KC a/A).
- `okun_apshell_hypothetical_midvale1916_predictions.csv` — 16 rows (two tables in the KC "Analysis" section: FACEHARD 6.8 HBL/NBL
  for a hypothetical Midvale Unbreakable 1916 projectile, capped and uncapped, vs 5.71" and 14.5" Harvey and KC a/A).
Scripts: `tools/build_trial_csv_apshell_formulae.py` (with the HTML walker `tools/trial_csv_html_tables.py`).

**Every number in these two files is a formula/program OUTPUT published by Okun, not a measurement.** The measured shots of the
same page are already in `Docs/test_validation_data/apShellVsArmor_tests.csv` (141 rows; a re-parse of the page here also finds
141 experimental rows in 47 tables, so that file is complete as to row count).

## Source
- Nathan Okun, "Armor-Piercing Shells Versus Armor", http://www.navweaps.com/index_nathan/apShellVsArmor.php (page history:
  11 Oct 2008 revised; 11 Jan 2011 "Revised using Facehard 6.8, and Q(Armor) = 0.76 for Ni-steel in M79APCLC"; page updated
  14 Nov 2017). Retrieved 2026-12-17. The raw download is not kept in the repo.
- Underlying test data: Ensign Cleland Davis, USN, "On the Perforation of Face-Hardened Armor", USNI Proceedings XXIII No. 2 (1897),
  pp. 284–299 + 8 pp. of data (per Okun's page).
- Copyright: "This article is copyrighted 2017 by Nathan Okun and is reproduced on NavWeaps.com with permission." Keep the notice
  (column `copyright`): Copyright Nathan Okun; reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps.

## How it was transcribed
Machine-parsed from the page's HTML tables (no retyping). The page HTML is malformed in places (unclosed `<td>`); the parser closes
cells/rows implicitly, and the structure was checked visually against a text rendering of the whole page.
Columns `*_as_printed` are verbatim. Added convenience columns (derived from printed captions/labels, not new data):
`program`, `HBL_fps/NBL_fps/EBL_fps` (numeric when the cell is a plain number), `assumed_plate_thickness_in_as_stated` +
`thickness_basis`, `projectile_diameter_in_from_facehard_label`, `facehard_case`, `obliquity_deg_from_normal` (0 except the two
"at 21 Degrees Obliquity" tables), `okun_experimental_nbl_estimates_in_section` (the captions of that section's experimental
tables, i.e. Okun's NBL estimates from the shots), `preamble_carried_forward`.

Formula rows per table (as printed): "M79APCLC w/Q(Armor)= 0.76 & % El.= 20 (Ni-Steel & no projectile damage)"; "Cleland Davis
Uncapped AP Versus Harveyized Ni-Steel"; "Cleland Davis Capped AP ..."; three "FACEHARD 6.8" rows — AP shell "Shatter only",
AP shell "Shatter + Max Damage", APC shell "No shatter assumed". KC a/A tables give only FACEHARD 6.8 uncapped rows for several
assumed face percentages ("VS 20% face", "VS 35% face", ... and "VS Harvey Ni").
The page prints the Cleland Davis formulae: uncapped `T/D = 0.000034661·D^0.3333·[(W/D³)V²]^0.66667`; capped
`T/D = 0.000085822·D^0.25·[(W/D³)V²]^0.625` (T, D in, W lb, V ft/s; normal impact).

## Known problems in the source (flagged in column `flags`)
- 5"/5-3.5" tapered plate, "Assume 5" at Impact": FACEHARD 6.8 4" APC row prints HBL 2158 / NBL 2369 / EBL **1897** (EBL below NBL;
  1897 is the EBL of the 4" plate table — probable copy error).
- 8" plates: FACEHARD 6.8 8" APC row prints HBL **1602** / NBL **1569** (HBL above NBL; the 14" plate/12" APC table prints
  1569 / 1602, so the two are probably transposed here).
- Several Okun verdict cells contradict each other between repeated tables (e.g. Capped C.D. 2081: "Too high" in the 7" section,
  "Too low" in the 8-4" tapered Trial #2 table) — kept as printed.

## What it can and cannot validate
- **Version caveat (important):** FACEHARD rows are from version **6.8** (2011). The repo ports **8.0** (2018). The NavWeaps
  changelog says 7.0 "touched up ... the Harveyized Armor scaling adjustments", 7.3 re-calibrated all pre-WWI armors/projectiles
  (KC a/A split into four types) "within a couple of feet per second of the 7.1 HL, NBL, and EL results, though a couple of these
  have more change", 7.5/7.6 changed weak-projectile holing logic, 7.9 "adjusted HARVEY armor formulas such that armor thickness
  does not exceed 20 inches". So these are a *soft* cross-check for the port, not parity targets; differences are expected.
- M79APCLC rows: the page states the inputs (Q(Armor) = 0.76, % El. = 20, "no projectile damage", uncapped, normal impact) and the
  projectile sizes/weights in the captions — these can be reproduced directly with the M79APCLC port (the page does not state the
  M79APCLC program version).
- Cleland Davis rows: reproducible from the two printed formulae (useful as an independent literature kernel for Harvey armor).

## Mapping notes (written before the validation was run; what is run is in the last section)
| Section | FACEHARD armor | Projectile menu | Notes / confidence |
|---|---|---|---|
| Harveyized Ni-Steel 3"–18" | 4 "Harveyized Nickel-Steel" (face % is computed by FACECALC from thickness in FH80; the page's face % ranges are in the section titles) | US 3 "A/N Steel AP Shot/Shell (1890-1910)" for uncapped; US 4 "A/N soft-capped Steel APC" for capped (Johnson cap); Midvale rows → US 5/6 | Medium: v6.8's projectile tables for pre-1900 shot were re-done in 7.3. Body weights for capped cases are given in each preamble ("Assume Body Weight 24 lb ..."). |
| KC a/A 8–36.8 cm (Krupp plates, c. 1895–97) | 5 "Original KC (1892-1894)" or 6 "Original KC (1894-1905)"; the page varies the face % (UB = 100 − face %) — FH80 lets the user override UB | Germany 2 "Ave. Steel AP Shot (Pgr.)"; St. Chamond shells → France 3 "Average Steel AP Shot/Shell" | Low–medium: Okun used non-default face % values per plate. |
| Hypothetical Midvale 1916 tables | 4 and 6 (35 % face) | US 9 ("Midvale Unbreakable 1916"), with and without cap (uncapped: WT = WB) | Low: illustrative only. |

## How it is used in the validation
Soft check only, nothing asserted. 54 of the 138 FACEHARD 6.8 rows are set beside the port (FACEHARD 8.0): the plain
'AP Shell' / 'APC Shell' rows of the 18 Harvey tables that print their weights. Armor entry 4; US projectile entries 3 / 4 and
5 / 6 (they give identical rows). The modified-face variants, the Krupp tables and the tables without printed weights were not
attempted; the M79APCLC and Cleland Davis rows were not checked.
Case construction: `tests/real_world_trials.py`. Results: `RESULTS.md` in this folder. Where two classes are named, both are run and reported; neither is preferred.
