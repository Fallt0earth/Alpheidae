# NPG Experimental Department Memorandum 1183-45 — ex-OKLAHOMA 13.5" Class "A" plates (tested Nov 1944 – Jan 1945)

Files: `npg_1183-45_ex_oklahoma_classA_shots.csv` (8 shots), `npg_1183-45_ex_oklahoma_classA_limits.csv` (7 limit rows).
Builder: `tools/build_trial_csv_small_sets.py` (function `oklahoma`).

## Source
- U.S. Naval Proving Ground, Dahlgren, Experimental Department Memorandum No. 1183-45, "Metallurgical Investigation of 13.5" Class
  'A' Ex-OKLAHOMA Armor Plate Manufactured Prior to 1910", 26 September 1945 (D. L. Atwood, B. R. Queneau; approved W. A. Mendenhall Jr.).
  Declassified 5/10/1976.
- Retrieved as **Nathan Okun's typed transcription** ("2nd Revision dated 8/10/2018 ... Transcribed & with Comments in Brackets
  by Nathan Okun due to poor legibility of original copy"): `Ex-OKLAHOMA Armor Plate Analysis (NPG 1945) (2nd REVISION).rtf` inside
  http://www.navweaps.com/index_nathan/Oklahoma_Armor_plate.zip (retrieved 2026-12-17; zip also holds 5 JPG charts — hardness
  patterns and Charpy chart — not transcribed). The original NPG scan was not seen.
- Copyright: the memorandum is a US Government work (public domain); the transcription, bracketed comments and bracketed ft/s
  conversions are Okun's — keep the notice "Copyright Nathan Okun; reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps".

## What was transcribed
- Enclosure (A) Table I: plate, test date, NPG impact number, projectile Mod, obliquity (deg-min), thickness at impact, velocity,
  %NBL, penetration (Comp./Inc.), results, "EST. LIMIT".
- Text paragraph 2 summary: estimated limits per plate and the "Ave. WWII" 13.5" Class A reference values (88.5 %NBL Mk 16 Mod 8;
  ~96.0 %NBL Mk 16 Mod 4). Bracketed ft/s there are Okun's conversions with FSTD-100 % = 1806 ft/s (13.5", 30°, 1500 lb).
- Plate hardness summary copied into `plate_hardness_or_notes` from Enclosure (B) Table II(D).
- Obliquity is from the plate normal ("where 0 = right angles" — Okun's bracketed gloss); printed as deg°min'.

## Verification / ambiguities
- `check_pctNBL_recomputed` uses the Ord. Sk. 78841 formula (printed in NPG 5-47 p. 2 and in Okun's note here). 7 of 8 rows
  reproduce the printed %NBL within 0.2.
- **Impact 29871 (plate 128-559-B1) is internally inconsistent**: printed 28°00' / 13.60" / 1442 f/s / 81.0 % / Comp. The formula
  gives 81.5 % for those inputs; V and % are identical to impact 29769 on another plate; and the plate's limit is given as "<84.4"
  (Table I) / "<84.0 (<1517)" (text), which is not what a complete penetration at 81.0 % would yield. Probably a copying slip in
  the transcription (or the original). Flagged in the CSV; do not use this row for bracketing.
- Text summary prints the last plate as "126-069-B1"; everywhere else it is 128-069-B1.
- 128-069-B1 limits: text "~91.0 (Mod 1)", Table I "~91.1"; Mod 4 limit "<90.0" although the only Mod 4 shot printed is a complete
  penetration at 90.8 % — as printed.
- Okun notes the title's "prior to 1910" is wrong for the ship (ordered 1911; plates made 1912–14) though plate 2753 is of the
  pre-1910 Midvale non-cemented type.

## Mapping notes (written before the validation was run; what is run is in the last section)
| Rows | FACEHARD armor | Projectile | Confidence |
|---|---|---|---|
| Midvale plate 2753 (non-cemented, C 0.55, 82 %-type deep face) | 17 "U.S. Midvale Non-Cemented Class 'A' (1907-12 ...)" | 14" Mk 16 Mod 8 → US menu 20 (14-in Mk 16-7-11) | High for armor class (this is the textbook MNC plate); single plate. |
| Bethlehem 126-929-B1 (max Rc 57, probably cemented) | 19 "U.S. average of all other (CKC, etc.) Class 'A' manufactured 1911-25" | US menu 20 | Medium. |
| Bethlehem 128-559-B1, 128-069-B1 (Okun: "possible BNC plate?") | 19, or 22 ("all other KC before 1911 incl. ... BNC") | Mod 8 → menu 20; Mod 1 and Mod 4 → menu 19 (14-in Mk 16-1-6) | Low–medium (plate type uncertain). |
| "Ave. WWII" 13.5" Class A: 88.5 % (Mod 8), ~96.0 % (Mod 4) at 30° | 20 / 21 | menu 20 / menu 19 | Medium; useful anchor: the Mod 4 vs Mod 8 difference (≈ 7.5 % of the sketch) is the projectile-quality step FH80 encodes between menus 19 and 20. |

Thickness at impact 13.48–13.77 in; all at 28°–31°20'. WT 1500 lb; WB per NPG 3-47 Table I = 1500 − 153 − 34.5 = 1312.5 lb (Mod 8).

## How it is used in the validation
All 8 shots and all 7 limit rows are run through FACEHARD. Mod 8 is US entry 20, Mods 1 and 4 entry 19. Armor: plate 2753 entry
17; the Bethlehem plates entries 19 and 22; the "Ave. WWII" rows entries 20 and 21. "<x" and ">x" limits are one-sided bounds,
"x" and "~x" are treated as measured limits, all at the nominal 13.5 in and 30 degrees. Impact 29871 stays in the tables with
its flag.
Case construction: `tests/real_world_trials.py`. Results: `RESULTS.md` in this folder. Where two classes are named, both are run and reported; neither is preferred.
