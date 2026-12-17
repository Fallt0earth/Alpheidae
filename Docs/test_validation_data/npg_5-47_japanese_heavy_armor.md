# NPG Report 5-47 — Japanese heavy armor plate tested at Dahlgren, Sept–Oct 1946

Files: `npg_5-47_japanese_heavy_armor_shots.csv` (33 shots), `npg_5-47_limits_and_reference_plates.csv` (36 limit rows).
Builder: `tools/build_trial_csv_npg_5_47.py` (all values are typed literals in that script; re-run to regenerate).

## Source
- U.S. Naval Proving Ground, Dahlgren, Virginia, **NPG Report No. 5-47, "Ballistic Tests and Metallurgical Examination of
  Japanese Heavy Armor Plate"**, November 1947. Prepared by H. L. DeRocher (metallurgist) and W. W. Meyer (ordnance engineer).
  DTIC accession AD-A955 281, 102 pp., declassified ("Approved for public release").
- URL: https://apps.dtic.mil/sti/tr/pdf/ADA955281.pdf — on the retrieval date (2026-12-17) apps.dtic.mil answered every request
  with an "Under Maintenance" page, so the copy used is the Wayback Machine capture
  https://web.archive.org/web/20260318154147/https://apps.dtic.mil/sti/tr/pdf/ADA955281.pdf
  (5,614,174 bytes; the raw download is not kept in the repo). The 2021 capture of `/sti/pdfs/ADA955281.pdf` is truncated at 1 MiB — do not use.
- Copyright: US Government work, public domain.
- This is the primary report behind Okun's NavWeaps pages `index_tech/tech-040.php` (26" turret face plate) and the RTF
  "Comparison of 2 Experimental Japanese VH Plates ..." (his Reference 2), and behind the `% NBL` rows already in
  `Docs/test_validation_data/brit_US_German_armor_tests.csv` (German plates 33032, 34563, 42711, 42940 reappear here as comparison plates).

## What was transcribed
- **Shots**: the caption tables printed above the plate photographs, Figures 1–25 (PDF pp. 46–70). Each plate has a "face" and a
  "back" figure carrying the same table; both were read and compared. Columns as printed: Impact (NPG impact number), Obl.
  (degrees-minutes), Thick. (plate thickness at the impact, inches), S.V. (f.s.), Pene. (Comp./Inc./SIP or a depth), %VL, Remarks.
- **Limits**: Table I (p. 18, PDF p. 29) "Est. B.L." and "U.S. Average" in "% of Ord. Sk. 78841", plus the comparison plates quoted
  in the text, pp. 3–6 (PDF pp. 14–17): highest/lowest US plates and four German plates.
- Plate types (VH / CNC1 / NVNC / MNC) are from Table II (p. 19, PDF p. 30).
- NOT transcribed: Tables II–VI (chemistry, tensile, Charpy, hardness traverses), figures 26–57.

## Conventions
- Obliquity: US convention, "measured from the plane normal to the plate thickness", i.e. degrees from the plate NORMAL — same as the repo.
  The CSV keeps the printed degrees-minutes and adds decimal degrees.
- "%VL" / "% of Ord. Sk. 78841": striking velocity (or limit) as a percentage of the 100 % velocity of BuOrd Ordnance Sketch 78841.
  The report prints the formula on p. 2: `VL = F·√e·d / (41.57·√m·cos θ)`, `F = 6(e/d − .45)(θ² + 2000) + 40,000`
  (e = plate thickness in, d = projectile diameter in, m = projectile mass lb, θ = obliquity deg). The report warns: "No attempt
  should be made to compare a limit at one set of conditions with a limit at another set of conditions on the basis of a lower or
  higher percent."
- Ballistic limit definition (same NPG series): minimum velocity for the major portion of the projectile to pass through the plate.
- "Proj. effective" = burster cavity/base intact (fit to burst); "not effective" = broken.

## Verification done
- `check_pctVL_recomputed` re-derives %VL from the transcribed thickness, obliquity and velocity with the report's own formula.
  All 33 rows agree with the printed %VL within 0.41 (19 rows within 0.15). The larger residuals are constant per plate
  (printed value ≈ 0.3 above the formula for the 6" Mk 35-5 plates 3114 and 3120, ≈ 0.4 above for the 15" plate 3113,
  ≈ 0.15 below for the 6" Class B plates) — i.e. they look like a property of how NPG read the sketch / the projectile weight
  used, not transcription slips. The script prints the full comparison when run. Projectile weights are NOT printed in the shot tables; standard weights were used
  (335, 1140, 1500, 2700 lb from NPG Report 3-47 Table I; 130 lb for the 6" Mk 35 from O.S. 696).
- Okun's quoted values check: US-average NBL for 7.22" Class A = 1713 ft/s (Mk 21-5) and 1762 ft/s (Mk 21-3) are 109.7 % and
  112.8 % of VL100(7.22", 8", 335 lb, 30°) = 1561.8 ft/s. The 26" plate limit 90±3 % × 2042 ft/s = 1838 ft/s (Okun: 1839).

## Known ambiguities (also flagged per row in `legibility_note`)
- Scan is a 1-bit DTIC copy; a few digits are broken. Impact 33413 S.V. reads "15?0" (1580 fits the printed 89.4 %); 33423 %VL
  reads "?8.7" (88.7 inferred); 33426 %VL "?4.1"; 33414 %VL "?5.5".
- Impact 33459 (26" plate): the Pene. column shows a depth read as `20"`; Okun's tech-040 says the nose tip penetrated 21".
  Thickness last digit faint (25.98).
- Impact 33444: thickness printed 5.95 (Fig. 16) vs 5.94 (Fig. 17). Impact 33386: 5.88 read from the back-view caption.
- Plate 3118: Table I prints gauge 9"; the figure title and p. 6 say 9.75"; measured thickness at impact 9.75".
- Page 3 prints "Japanese Plate No. 3133" under the heading for plate 3124 (87±1) — a typo in the source.
- Table I lists "U.S. Average 95.1" against the 12" plate 3108; p. 6 makes clear this is the average for **13.5"** Class B, and that
  "No U. S. 12" Class B plate has been tested ... at these conditions" (the sentence then says "The two 10.5" Class A plates listed
  above" although they are listed under Class B — as printed).
- In `npg_5-47_limits_and_reference_plates.csv` the ft/s columns are DERIVED (limit % × VL100 at the nominal gauge and nominal
  obliquity). They are not printed in the report. For US plate RR324 ("7"/3" cemented") no conversion was attempted.

## Mapping notes (written before the validation was run; what is run is in the last section)
| Rows | Kernel | Armor | Projectile | Confidence |
|---|---|---|---|---|
| Plates 3124 (13"), 3113 (15"), 26" turret face — production VH | FACEHARD | 16 "Japanese Vickers Hardened Armor (VH) (non-cemented) (YAMATO Cl.) (1937-45)" | US menu 20 (14" Mk 16-7-11; 16" Mk 8-6-8) | High. Okun derived VH Q = 0.839 from exactly the 26" plate (1839 ft/s). |
| Plate 3133 (7.22" experimental VH, 43 % face per Okun) | FACEHARD | NOT standard VH. Okun models it as armor 10 (KC n/A 1936-45) and gets NBL 1742 (Mk 21-3) / 1656 (Mk 21-5) vs measured 1843±18 / 1718–1734 | US menu 19 (8" Mk 21-1-4) for Mod 3; menu 20 (8" Mk 21-5) for Mod 5 | Medium: plate is a one-off; use as a stress case, not a calibration point. |
| "Average Quality U.S. Armor" Class A rows (7.25", 13", 15") | FACEHARD | 21 "U.S. average 1944-1950 Class A (improved)" or 20 (1935-43) — the report does not date the plates behind the average | as above | Medium (era of the average unknown). |
| German plates 33032 (8.5"), 34563 (15") | FACEHARD | 10 (KC n/A 1936-45) | as above | Medium; already covered by brit_US_German CSV. |
| Class B plates 3114/3116 (CNC1), 3120/3123/3108 (NVNC), 3122/3128/3118 (MNC); US Class B averages; German 42711, 42940 (Wh) | M79APCLC | homogeneous; plate quality: Japanese plates run 2–11 % of the sketch below the US average at the same condition (see limits CSV) | 6" Mk 35-5, 8" Mk 21-3, 12" Mk 18-1, 14" Mk 16-8 — all CAPPED AP; M79APCLC models an uncapped ogival shot, so cap/nose-shape effects are outside the kernel | Low–medium: good for trend checks (thickness 3–13.5", 30–35°), not for ±1 % claims. |

Body weights (WB = total − cap − windscreen) for the US projectiles are derivable from `npg_3-47_table1_usn_ap_projectile_design_data.csv`.

## How it is used in the validation
Class A rows only. Limits: 13 of the 14 Class A rows (plate RR324 has no unambiguous gauge). Shots: the 13 on the four Class A
plates. Projectiles by Mark and Mod: 8-in Mk 21-3 is US entry 19; Mk 21-5, 14-in Mk 16-8 and 16-in Mk 8-6 are entry 20. Armor:
production VH plates entry 16; plate 3133 entry 16 and, as Okun modelled it, entry 10; US average and plate 1G469A1 entries 20 and
21 (era not stated); German plates entries 9 and 10 (date of manufacture not stated). The 20 shots and 22 limit rows on Class B
plate are not run: capped AP against homogeneous plate is outside both programs.
Case construction: `tests/real_world_trials.py`. Results: `RESULTS.md` in this folder. Where two classes are named, both are run and reported; neither is preferred.
