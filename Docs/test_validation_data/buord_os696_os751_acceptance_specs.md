# BuOrd O.S. 696 (projectiles) and O.S. 751 (armor) ballistic acceptance SPECIFICATIONS, and three 1942 shots at 20.6" Class A

Files:
- `buord_os696_revJ_projectile_acceptance_specs.csv` — 67 specification rows (projectile must PENETRATE).
- `buord_os751_revK_armor_acceptance_specs.csv` — 378 specification rows (plate must NOT be penetrated): Class A 83, Class B 195,
  armor gratings 100.
- `usn_1942_montana_20in_classA_barbette_plate_shots.csv` — 3 real shots described in the O.S. 751 page text.
Scripts: `tools/build_trial_csv_os_specs.py` (machine-parsed from HTML tables), `tools/build_trial_csv_small_sets.py` (function `montana`).

**The two spec files are required test conditions, not firing results.** They are official one-sided bounds.

## Sources (retrieved 2026-12-17)
- Nathan Okun, "Armor Penetration Ballistics Acceptance Test Specifications for U.S. Navy AP Projectiles from U.S. Navy BuOrd Ordnance
  Specification O.S. 696 'Armor-Piercing Projectiles', Appendices #1-10 (Final Revision 'J' of 10 June 1943)":
  http://www.navweaps.com/index_nathan/os696BalSpecs.php (benchmark 24 July 2011).
- Nathan Okun, "Armor Plate Ballistic Acceptance Tests from U.S. Navy BuOrd Ordnance Specification O.S. 751, 'Steel Armor For U.S.
  Navy' (Final Revision 'K' of 29 October 1947)": http://www.navweaps.com/index_nathan/os751BalTests.php (benchmark 24 July 2011).
- Copyright: the specification values originate in US Government documents (public domain); the pages (selection, notes,
  commentary) are © Nathan Okun, reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps. The original O.S. 696 / O.S. 751
  were not seen.

## Meaning of a row
- O.S. 696: "projectile must completely penetrate the armor plate specified at the obliquity and striking velocity specified with
  no damage that would reduce the explosive effectiveness of the projectile" (1 failure allowed in 3). So for a spec-compliant
  projectile and an acceptable plate, **spec V ≥ effective (intact) penetration limit**.
- O.S. 751: plate passes criterion (1) if "no more than half ... of the projectile body ... may completely pass through the plate";
  so for an acceptable plate **spec V ≤ plate ballistic limit** (minimal NBL definition) — EXCEPT rows whose value carries Okun's
  footnote 3/4/5 ("Failure to prevent a complete penetration ... is not cause for test failure ... These test criteria are for a
  previous, weaker Mod of this projectile"): those are not valid lower bounds for the listed (stronger) Mod. Footnote ids/texts are
  in `value_footnote_id` / `value_footnote_text`; grating-table footnotes 6–13 identify the projectile.
- Linear interpolation between tabulated thicknesses is specified for both specs.
- Obliquity: degrees from the plate normal ("Normal" = 0°).

## Transcription
Machine-parsed; printed strings kept (`*_as_printed`, with thousands separators and footnote carets), numeric copies alongside.
Row counts per table were checked by hand against the page text for O.S. 696 (all 67) and for O.S. 751 Tables Ia (46), Ib (37),
and sample rows of IIa/IId; projectile-number columns (colspans) were expanded and resolved against the page's projectile lists.
Okun's notes: O.S. 696 Class A tests for 3"/6" used "US Army light-tank-and-armored-car-type face-hardened" plate, not regular
Navy Class A (note 1); Class A values "were shifted up by Revision 'J' due to a 1.025% average resistance increase in the quality
of Class 'A' armor" (note 2).

## The three 1942 shots (page text, "Thicker Class A Plates")
16" Mark 8 Mod 3 AP vs MONTANA-class barbette plates: Midvale plate 8563 (20.64–20.88", non-cemented, 41 % face, 522 BHN surface):
2,011 ft/s at 30.3° and 2,084 ft/s at 29.3° — no penetration, nose broken; Bethlehem plate 6C132A1 (20.64", 52 % face):
2,101 ft/s at 29° — complete penetration except the base, which snapped off and stuck in the plate. No NPG report number is cited;
exact thickness at each impact and test dates are not given.

## Mapping notes (written before the validation was run; what is run is in the last section)
| Rows | Kernel | Inputs | Confidence |
|---|---|---|---|
| O.S. 751 Tables Ia/Ib (Class A 2.25–18", 3"–16" AP, 20–40°) | FACEHARD | armor 21 "U.S. average 1944-1950 Class A (improved)" (Rev K is dated 1947); projectiles: 3" Mk 29-2, 6" Mk 35-9, 8" Mk 21-5, 12" Mk 18-1, 14" Mk 16-8, 16" Mk 8-6 → all US menu 20. Expect predicted NBL ≥ spec V on un-footnoted rows. Plates under 4"/5" were Harvey-type light plate — exclude or treat separately. | Medium–high. Largest systematic FH-armor check found online: 52 of the 83 Class A rows carry no "not cause for failure" footnote, 46 of them at ≥ 3.75". |
| O.S. 696 Class A tables (35°: 12", 14", 16"; 30°: 6", 8") | FACEHARD | armor 20 (1935-43) — Rev J June 1943; projectile menu per Mod actually in production then (14" Mk 16 → menu 19 to 1943 / 20 after; 16" Mk 8 → 18; 16" Mk 5 → 19; 12" Mk 18 → 20; 8" Mk 19 → 16/17; 8" Mk 21 → 19; 6" Mk 35 → 18). Expect predicted effective limit ≤ spec V. | Medium (Mod in production at the revision date is not stated row by row). |
| O.S. 751 Tables IIa–IId (Class B 0.25–20", 20–75°) and O.S. 696 Class B tables | M79APCLC | STS/Class B, QA 1.00; projectiles are capped AP (and 5" Special Common, 12" AP bomb) | Low–medium: M79APCLC models an uncapped ogival shot; cap and nose-shape effects are outside it. |
| Grating tables IIIa/IIIb | none | drilled plates (≈ 40 % effective thickness per Okun) | n/a |
| 20.6" barbette shots | FACEHARD | armor 20; Midvale plate is non-cemented (not standard); US menu 18 (16-in Mk 8-1-5) | Medium; extends the Class A check to T/D = 1.29. |

## How it is used in the validation
O.S. 751: the 52 Class A rows without a value footnote are lower bounds on the Navy limit; every projectile is US entry 20;
armor entries 20 and 21. O.S. 696: the 33 Class A rows for 8-in to 16-in shells are upper bounds; the headings give the Mark but
not the Mod, so every menu entry the Mark can fall under is run (8-in Mk 19: 16 and 17; Mk 21: 19 and 20; 12-in Mk 18: 20;
14-in Mk 16: 19 and 20; 16-in Mk 5: 19 and 20; Mk 8: 18 and 20), on armor entries 20 and 21. The 3-in and 6-in Class A tables of
O.S. 696 (Army-type plate, note 1), every Class B table and the gratings are not run. The three MONTANA shots are run on armor
entry 20 with US entry 18, at both ends of the Midvale plate's stated thickness.
Case construction: `tests/real_world_trials.py`. Results: `RESULTS.md` in this folder. Where two classes are named, both are run and reported; neither is preferred.
