# NavWeaps / Nathan Okun Armor Penetration Data — CSV Bundle

All data extracted from the Nathan Okun Resource section of [NavWeaps.com](http://www.navweaps.com/index_nathan/index_nathan.php). Each article there carries the notice "This article is copyrighted by Nathan Okun and is reproduced on NavWeaps.com with permission". Use under NavWeaps' terms: no commercial use without specific authorization from NavWeaps; personal and educational use without restriction.

This bundle was assembled for sanity-checking an independent naval armor-penetration simulator against real test data. The most important source is the BHN-formula page (homogeneous NBL tests) and the 14" Mk 16 Mod 4 page (face-hardened acceptance shots).

**Added December 2026:** 22 further files, several of them read directly from primary reports (Naval Proving Ground, U.S. Naval Technical Mission to Japan) rather than from NavWeaps. They are indexed in ["Trials, specifications and program outputs added December 2026"](#trials-specifications-and-program-outputs-added-december-2026) below, each with a provenance note (`.md`) beside it and a builder script in `tools/`. Those from US Government reports are public domain; the copyright paragraph at the end says which files are which. How the ports compare with all of it is in [`RESULTS.md`](RESULTS.md).

---

## Quick start: which file to use for what

| Goal | File |
|---|---|
| Sanity-check homogeneous (STS / Class B) plate penetration calculations | `bhnFormulaVsNBLResults.csv` |
| Sanity-check face-hardened (Class A) plate calculations | `14inMk16Mod4_vs_ClassA_acceptance.csv` + `14inMk16Mod4_vs_ClassA_experimental.csv` |
| Cover pre-WWI / early-WWI armor types (Harvey, old KC) | `apShellVsArmor_tests.csv` |
| Compare across nations (US vs German KC n/A and Wh) | `brit_US_German_armor_tests.csv` |
| Material properties for armor inputs | `armor_metallurgical_properties.csv` |
| Type 91 AP projectile dimensions | `japType91_dimensions.csv` |
| Shot-by-shot primary data on face-hardened plate (Japanese VH, 1946) | `npg_5-47_japanese_heavy_armor_shots.csv` + `npg_5-47_limits_and_reference_plates.csv` |
| Pre-1914 US Class A, British KC, 20-inch Class A | `npg_1183-45_ex_oklahoma_classA_*.csv`, `adm186-169_vickers_12in_mk7a_vs_kc_20deg.csv`, `usn_1942_montana_20in_classA_barbette_plate_shots.csv` |
| The 3-inch M79 shot itself on homogeneous plate (M79APCLC's own ground) | `npg_2-46_table1_3in_m79_vs_homogeneous.csv` |
| What the Navy required of plates and shells (one-sided bounds) | `buord_os751_revK_armor_acceptance_specs.csv`, `buord_os696_revJ_projectile_acceptance_specs.csv` |
| Check a FACEHARD port against numbers Okun himself printed | `okun_published_facehard80_predictions.csv` + `okun_published_facehard80_exe_recheck.csv` |
| Body weights of US AP shells from a primary source | `npg_3-47_table1_usn_ap_projectile_design_data.csv` |
| How the Alpheidae ports compare with all of the above | `RESULTS.md` |

---

## File-by-file

### `bhnFormulaVsNBLResults.csv` — 86 shots
**Source:** [bhnFormulaVsNBLResults.php](http://www.navweaps.com/index_nathan/bhnFormulaVsNBLResults.php)

US Navy large-caliber AP shots (12", 14", 16", 18") vs. STS / Class "B" homogeneous, ductile armor. Data from Dr. Allen V. Hershey's NPG index cards (1943–1955). For each shot: plate thickness, plate hardness (BHN), tensile strength, impact obliquity, measured NBL with error bars, Okun's HCWCALC predicted NBL, % BHN-formula adjustment, and plate context.

This is the gold-standard NBL dataset for homogeneous armor. Use as your **primary regression set for homogeneous plate physics**.

**Columns:** `D (inch)`, `Pro. Identifier`, `T (inch)`, `Hrdns (BHN)`, `TS (kpi)`, `Obliq. (deg)`, `NBL (fps)`, `Error (fps)`, `NBL (HCWC)`, `%BHNChg.`, `Comments`

**Notes:**
- `NBL` with `>`/`<` prefix and `Error = --` is a single-shot bound (`>` = non-penetration, `<` = full penetration).
- `?` in any column = unknown. `~` prefix on hardness = Okun's estimate.
- The "red" / conflicting test-vs-HCWC rows aren't flagged in the CSV — recompute with your own tolerance from `abs(NBL - NBL_HCWC) > Error`.
- Multi-shot plates documented inline in Comments (Carnegie KK405, Bethlehem 4A443A1, Carnegie MONTANA GG609).

---

### `14inMk16Mod4_vs_ClassA_acceptance.csv` — 57 shots
### `14inMk16Mod4_vs_ClassA_experimental.csv` — 30 shots
**Source:** [14inchMk16Mod4VsClassA.php](http://www.navweaps.com/index_nathan/14inchMk16Mod4VsClassA.php)

US Navy proof and experimental tests of the 14" Mk 16 Mod 4 AP shell (1,500 lb total weight, blunt-nose design) against Class "A" face-hardened armor from Bethlehem, Midvale, and Carnegie-Illinois. Single-shot acceptance tests, so each row brackets an NBL rather than pinning it: convert IP/CP outcomes per plate into NBL bounds (lowest CP velocity from above, highest IP velocity from below).

Use as your **primary regression set for face-hardened plate physics**.

**Columns:** `Manufacturer`, `PlateID`, `Thickness (inch)`, `Obliquity (deg)`, `Striking Velocity (fps)`, `Result`, `Remarks`

**Result code format: `AA-BBc` where:**

`AA` (penetration outcome):
- `CP` = Complete Penetration (nose, body, base all passed through)
- `IP` = Incomplete Penetration (no part behind plate; may or may not hole the plate)
- `PP` = Partial Penetration (upper body/nose if obliquity < 45°)
- `SIP` = Stuck In Plate (punched a hole and stayed embedded)

`BB` (worst projectile damage; only one listed):
- `B2` = broke into 2 big pieces
- `BB` = body bent
- `BF` = base flattened, `BD` = body dented/gouged, `BC` = base cracked
- `NU` = nose upset, `NO` = nose offset/bent, `NB` = nose broken off
- `NC` = nose cracked, `NX` = nose shattered into small pieces
- `X` = nose AND body shattered (projectile ineffective)
- `BsB` = base broke across at driving band
- `E` = projectile intact, "excellent"
- `NR` = projectile not recovered (in Potomac River)

`c` (filler cavity state):
- `e` = effective (cavity, fuze, base plug all intact)
- `i` = ineffective (cavity cracked, base plug damaged, or fuze knocked out)

Other terms found in Remarks: `Plate holed`, `Button thrown` (armor plug ejected), `Button started` (plug partially attached), `Plug Out`, `Base Ring Off`.

Notes:
- Acceptance file: standard production plates being qualified.
- Experimental file: experimental plates with varying face %, tensile strength, treatment — face % and TS given inline in Remarks where known.
- BTC-labelled rows are Bethlehem Thin Chill (15–20% face) 1921–25 Class "A" made by Midvale under license.

---

### `apShellVsArmor_tests.csv` — 141 shots
**Source:** [apShellVsArmor.php](http://www.navweaps.com/index_nathan/apShellVsArmor.php)

Pre-WWI / early-WWI test data: AP and APC shot/shells (4"–13") vs. Harveyized Ni-Steel armor (3"–18", various face percentages) and Krupp Cemented (KC a/A) armor (8 cm – 36.8 cm). From Ensign Davis's database; tests circa 1894–1897. All shots at normal obliquity (0°) unless explicitly noted in the Obliquity column.

Use as your **out-of-distribution regression set** for older armor types and weaker (brittle) projectiles. If a sim was tuned to WWII Class B / Class A but falls apart on Harvey or KC a/A, this dataset will surface it.

**Columns:** `Armor Type`, `Plate Section`, `Cemented Face %`, `Plate Thickness at Impact (inch)`, `Cap Config`, `NBL Estimate (Okun)`, `Obliquity (deg)`, `Projectile ID`, `Projectile Diameter (inch)`, `Projectile Weight (lb)`, `Velocity (fps)`, `Penetration Type`, `Penetration Depth (inch or Thru)`, `Projectile Damage Codes`, `Plate Manufacturer`, `Cavity Present (Cv)`, `Projectile Broke (Bk)`, `Damage Details`

**Notes:**
- `Plate Section` distinguishes flat plates ("Harvey 6in") from tapered plates ("Harvey 8in flat / 8-4in tapered") and disambiguates multiple 18"-flat-tapered plates with suffixes (a)/(b)/(c)/(d).
- `Cemented Face %` is the range given in the section header (e.g. "15-25" for 6" plates).
- `Cap Config` covers various nose-tip caps tested: None, Soft-steel Johnson cylindrical, Copper contoured, Soft-steel 1"-thick contoured (French type?), Aluminum-bronze alloy. Body weights given in parentheses.
- `NBL Estimate` is Okun's best-guess NBL bound from the section header — these are estimates from sparse shot data, not measured NBLs like the BHN page.
- `Projectile ID` abbreviations: `Carp.` = Carpenter, `W-S.` = Wheeler-Sterling, `John.` = Johnson, `Holt.` = Holtzer, `Midv.` = Midvale, `Whlr.` = Wheeler.
- Plate manufacturers: `Carn` = Carnegie, `Beth` = Bethlehem, `Krupp`, `St. Chamond` (French).
- `Cv?` (Cavity?): Yes = shell had explosive cavity (real shell), No = solid AP shot or filler-less testpiece.
- `Bk?` (Broke?): Yes = projectile broke during the test.
- Damage detail abbreviations: `TC` = transverse crack, `FC` = face crack, `NC.` = "No (new) cracks", `NSIP` = nose stuck in plate.
- The Krupp Cemented (KC a/A) section was tested with German Krupp AP and French St. Chamond shells; all uncapped, very brittle by later (post-1900) standards.
- Note the 15" plate row with `s` suffix on every value (W-S. APs, 12s, 850s, 1701s, IPs, 11.5s) — that's how the source has it; the meaning of the suffix is unclear in the original Okun document.

**Not included in this CSV:** the per-section "Results from Formulae" tables on the source page comparing M79APCLC / Cleland Davis (uncapped & capped) / FACEHARD 6.8 predictions against each test set. They are predictions, not measurements, and now have their own file, `okun_apshell_formula_predictions.csv` (see the index below). The same extraction counted 141 experimental rows on the page, the number in this CSV, so this CSV is complete by row count.

---

### `brit_US_German_armor_tests.csv` — 30 rows
**Source:** [britUSGermanArmorTests.php](http://www.navweaps.com/index_nathan/britUSGermanArmorTests.php)

Okun's corrections to British Admiralty Armor Technical Committee meeting of 22 July 1948 (PRO/TNA ADM 281/127). USN Naval Proving Ground 1946–47 tests of captured German Krupp KC n/A (~ US Class "A") and Wh (~ US Class "B"/STS) plates compared to US reference plates ("best" and "average" quality), using:
- 8" Mk 21 Mod 5 AP (335 lb, super-hard 650–680 BHN AP cap) at 30°
- 8" Mk 21 Mod 3 AP (335 lb, standard 555–583 BHN AP cap) at 35°
- 12" Mk 18 Mod 1 AP (1,140 lb; ALASKA Class only) at 35°
- 14" Mk 16 Mod 8 AP (1,500 lb; Okun's "best all-round AP projectile") at 30°/35°

All "NBL" values computed from the standard US Navy "F"-formula (Thompson, 1931). The `% NBL` column is the percentage of that imaginary 100% NBL value, used for quick quality comparisons.

Use to **cross-check your simulator on both KC- and Wh-type armors** against the US Class A and Class B equivalents at the same nominal thicknesses. Plate-quality note column tells you whether the German plate was superior, equivalent, or inferior to its US counterpart.

**Columns:** `Projectile (inch)`, `Projectile Mod`, `Test`, `Obliquity (deg)`, `Plate Description`, `Impact Velocity (fps)`, `% NBL`, `NBL (fps)`, `Plate Quality Note`, `Test Notes`

---

### `armor_metallurgical_properties.csv` — 47 rows
**Source:** [metalprpsept2009.php](http://www.navweaps.com/index_nathan/metalprpsept2009.php)

Material-property table for all major naval armor and construction steels from 1855 through 1955. The four big summary tables from Okun's metallurgy page, combined into one CSV with a `Category` column. Use as your material-property lookup when configuring your sim.

**Categories:**
- `Misc Homogeneous` — Wrought iron, mild steels, HT/HTS, Schiffbaustahl variants, Nickel-Steel
- `Homog Cr-Ni` — Chromium-Nickel full armor-grade homogeneous: KNC, Wh/Ww/Wsh, British NCA, Italian NCV/AOD, US STS, US Class B, Japanese NVNC/MNC/CNC
- `Pre-KC Face-Hardened` — Grüson chilled cast iron, Compound, Harveyized mild steel, Harveyized Ni-Steel
- `Cr-Ni-Steel Face-Hardened` — KC a/A, KC n/A, Witkowitz, British WWI KC, British post-1930 CA, Italian Terni TC, Japanese VH, US Class A (WWI / Pre-WWI MNC / BTC / WWII)

**Columns:** `Category`, `Country`, `Material`, `Company`, `Time Frame`, `Tensile (kpsi)`, `Yield (kpsi)`, `Y/T Ratio`, `% EL`, `% RA`, `Brinell (face/back for FH)`

**Notes:**
- All strengths in thousands of pounds per square inch (kpsi).
- For face-hardened armors, Brinell is given as `face_max/back_avg`.
- `c.` prefix = "circa" (approximate, from Okun).
- Tensile/yield/EL/RA values can be ranges (e.g. `92-105`) — the larger value is usually for thinner plates of that type.
- Two rows have all metallurgy fields blank (`Italian WWI-Era Terni KC-Type Armor`, `Japanese 1910-Recipe Vickers Cemented Armor`) — that's how the source has it; Okun did not list metallurgy for those.
- The source page also has dozens of smaller per-armor "Quality / Quality-Difference / Ballistic Limit Type / Toughness Coefficient" tables (Q / QD / BLT / TC) not extracted here — those are FACEHARD calibration coefficients, less useful for a custom sim.

---

### `japType91_dimensions.csv` — 56 rows
**Source:** [japType91ProjData.php](http://www.navweaps.com/index_nathan/japType91ProjData.php)

Dimensional measurements (in calibers) of Japanese Type 91 AP projectiles for 46 cm, 41 cm, 36 cm (capped) and 20 cm (uncapped body with Cap Head only). Measurements taken from post-WWII blueprints, with Japanese shells cut apart at the USN Proving Ground.

Long-format CSV: each row is one measurement on one projectile.

**Columns:** `Projectile`, `Capped`, `Measurement Category`, `Measurement`, `Value (cal.)`

**Measurement Categories:** `Length`, `Width`, `Nose Height`

**Notes:**
- `S.O.` = Secant Ogive (nose arc whose center is offset from the centerline, so the arc meets the cylindrical body at a distinct shoulder/crease — vs. Tangent Ogive which "feathers" smoothly).
- 15.5 cm uncapped design: use 20 cm measurements except Cap Head, use 36 cm Cap Head for those.
- Planned but unbuilt 31 cm and 51 cm capped designs: use 46 cm measurements.
- The 20 cm "Cap Head" is technically part of an otherwise-uncapped design — it's there for the diving-shell function (knocks off in water and on first impact), not as an AP cap.

---

## Trials, specifications and program outputs added December 2026

Three kinds of evidence, kept apart because they answer different questions:

- **A. Measured shots and limits** — something was fired and the result written down.
- **B. Specifications** — a velocity a plate or shell was *required* to pass. A one-sided bound, not a result.
- **C. Okun's own printed program outputs** — predictions. Useful for checking a port against the program, worthless as evidence about plates.

Every file has a provenance note beside it (same name, `.md`; a few notes cover two or three files) giving the source, pages, how it was read, the conventions and the ambiguities row by row. Every CSV is rebuilt byte for byte by its builder in `tools/`. Columns ending `_as_printed` are verbatim; columns starting `DERIVED_`, `check_` or ending `_CONVERTED` are arithmetic on the transcription, never source data. Obliquity is in degrees from the plate normal throughout.

"How it reached us" is one of: **primary scan, by eye** (a scanned report read and typed by hand, with an arithmetic recheck where the report allows one); **Okun transcription** (Nathan Okun's typed or HTML rendering of a document that was not itself seen); **Okun prose** (numbers he quotes in running text).

### A. Measured shots and limits

| File | Rows | What was measured, by whom | How it reached us | Known defects |
|---|---|---|---|---|
| `npg_5-47_japanese_heavy_armor_shots.csv` | 33 | Single shots at Dahlgren, Sept-Oct 1946: US 6-in to 16-in AP on 12 captured Japanese plates (4 Class A "VH", 8 Class B). Thickness at the impact, obliquity, striking velocity, result, percent of the Navy sketch velocity. NPG Report 5-47. | Primary scan, by eye (DTIC ADA955281 via the Wayback Machine); face and back captions of each plate compared. | 1-bit scan; four digits rest on the %VL recheck (flagged per row). Impact 33459: depth read as 20 in where Okun's summary says 21. Projectile weights are not printed (standard weights used). Only 13 shots are on face-hardened plate. |
| `npg_5-47_limits_and_reference_plates.csv` | 36 | NPG's estimated ballistic limits for those plates, and for the US and German plates and US averages it quotes beside them, as a percentage of Ord. Sk. 78841. | Same scan, Table I and pp.3-6, by eye. | The ft/sec columns are DERIVED (percent times the sketch velocity at the nominal gauge), not printed. Plate RR324 has no usable gauge. The report does not date the plates behind its "U.S. average". Two misprints in the report itself (see Findings). |
| `npg_1183-45_ex_oklahoma_classA_shots.csv`, `npg_1183-45_ex_oklahoma_classA_limits.csv` | 8, 7 | 14-in Mk 16 (Mods 1, 4, 8) on four 13.5-in Class A side plates taken from ex-OKLAHOMA (made 1912-14), Dahlgren Nov 1944 - Jan 1945; NPG's limit estimates and its WWII averages. NPG Experimental Dept. Memorandum 1183-45. | Okun transcription "due to poor legibility of original copy" (NavWeaps zip); the original was not seen. | Impact 29871 is internally inconsistent (flagged; velocity and percentage repeat another shot's). Text and table disagree on two limits (84.0 / 84.4, 91.0 / 91.1). The ft/sec in the limits file are Okun's bracketed conversions. Two shots a plate. |
| `adm186-169_vickers_12in_mk7a_vs_kc_20deg.csv` | 20 | British 12-in Mk VIIA "Greenboy" APC, capped and uncapped, on three new KC plates (Vickers 6-in and 8-in, Brown 8-in) at 20 degrees: velocity, plate damage, shell condition. Appendix F of a document in TNA ADM 186/169. | Okun transcription (table in his 2018 paper "Problems Involved in Evaluating Armor Penetration"); primary not seen, parent document not identified. | No dates, plate numbers or thickness at impact. Shot 7 on the 6-in plate re-used shot 6's shell. Whether the uncapped shells kept a windscreen is not stated. |
| `hood_1919_dno_trials.csv` | 6 | 15-in APC on mock-ups of HOOD's 7-in upper belt (3 shots, 40 degrees) and decks (3 shots, 58 degrees), 1919-20. Director of Naval Ordnance memorandum of 26.9.1919 and minute of 29.3.1920. | Primary scan, by eye: page images of the memorandum reproduced in the appendix of Okun's 2019 HOOD paper. | Shell Mark and weight are not given. Faint typescript with manuscript corrections. Single shots, no limits. Archive reference unknown. |
| `usn_1942_montana_20in_classA_barbette_plate_shots.csv` | 3 | 16-in Mk 8 Mod 3 on two 20.6-in Class A barbette plates (Midvale, Bethlehem), NPG 1942. | Okun prose (his O.S. 751 page); no report number cited. | Thickness of one plate given only as a range; no dates; second-hand. |
| `uk_atc_1947_japanese_vh_plate_3109_limits.csv` | 2 | British "penetration" and "perforation" limits for an experimental Japanese 15-in VH plate, 15-in Mk 17B at 30 degrees. Admiralty Armour Technical Committee minutes, 20 Nov 1947. | Okun prose (2018 VH-plates paper); primary not seen. | Committee estimates from four shots whose velocities he does not give; adjusted by 18 ft/sec to a true 15 in. |
| `usntmj_o16_20cm_type91_limit_FM_vs_obliquity.csv` | 10 | Japanese limit "figure of merit" against obliquity, 20 cm Type 91 on homogeneous armor. USNTMJ Report O-16 pp.18-19, from a captured Japanese document. | Primary scan, by eye (fischer-tropsch.org). | A summary curve: no plate thicknesses, no shots. |
| `npg_2-46_table1_3in_m79_vs_homogeneous.csv` | 152 | Hershey's limit coefficients for the 3-in M79 AP shot on homogeneous plate of 85-135 kpsi, e/d 0.08 to 1.68, 0 to 49 degrees: every M79 row of Table I, NPG Report 2-46 (seven of its eight pages). | Primary scan (DTIC AD0310022 via the Wayback Machine), keyed twice independently and compared cell by cell: 2,052 cells, two differences, both settled from the scan. | The glyphs 2 and 3 (and 3 and 5) are hard to tell apart in the scan; settled by the table's own U and cosine identities where they reach, flagged per row where not (plate numbers, tensile strengths, the +- range and the obliquity function rest on sight). Five rows print U ten times too large; kept as printed. Shot weight assumed (15 lb); velocities are DERIVED from the coefficients. |
| `npg_2-46_table1_3in_comm_mk3_ap_type_a_vs_homogeneous.csv` | 19 | The first page of the same table: 3-in Common Mk 3 and AP Type A projectiles (some uncapped, some with the nose offset) on plate of 109-145 kpsi. | Same scan, same double keying; one note for both files (`npg_2-46_table1_3in_m79_vs_homogeneous.md`). | Not run: other projectiles than the M79, weights not printed. Two rows print a U that their e/d and F do not give. |
| `npg_12-44_tables1-2_3in_m79_vs_homogeneous.csv` | 18 | The 3-in M79 (15.0 lb, printed) on STS and Class B plate of 0.6 to 3.2 in at 0 to 60 degrees: limit F, limit VELOCITY and % of Sk. 78841, with the state of the projectile. NPG Report 12-44, Tables I and II. | Primary scan, keyed twice independently in the owner's research session of 17 December 2026 and compared cell by cell (the note gives the counts); builder re-run and arithmetic rechecked on arrival. | Three of its plates are plates of NPG 2-46 Table I, and at 45 degrees on 0.6-in plate the two reports print different limits. One row is a spaced three-plate target. Table II reprints an earlier report. |
| `npg_12-44_tables1-2_3in_flatnose_vs_homogeneous.csv` | 26 | The same for 3-in flat-nosed shot, bare and with welded or slotted caps. | Same. | Not run (not M79-shaped). Nine printed velocities do not follow from their F. |
| `npg_6-44_3in_classA_m61_shots.csv` | 32 | 3-in M61 AP against eight 3-in Class A plates at 20 degrees: every impact of Appendix A, with the second printing in the photo captions. NPG Report 6-44. | Primary scan, keyed twice independently in the owner's research session of 17 December 2026 and compared cell by cell (the note gives the counts); builder re-run and arithmetic rechecked on arrival. | Not run (neither plate nor projectile is in FACEHARD's menus). Five striking velocities differ between the two printings; one impact is printed only in a caption. |
| `npg_6-44_3in_classA_m61_limits.csv` | 8 | Penetration and effective limits of the same eight plates, with chill depth and face hardness. | Same. | Two plates are given +-1 % on one page and +-2 % on another. |
| `davis_1897_us_face_hardened_uncapped_spread1.csv` | 36 | Uncapped shot on Harvey and other early face-hardened plates at Indian Head, April 1894 to February 1896: plate, projectile, weight, velocity, penetration, effect. Cleland Davis, USNI Proceedings XXIII No. 2 (1897), first spread of the table. | Two scans of the printing (Internet Archive), read row by row against Okun's transcription on NavWeaps. | Not run yet. Seven velocities illegible or two-way in the gutter; the later spreads (capped shot, Krupp plates) not transcribed. |
| `npg_1942_3in_flatnose_vs_sts_hershey_cards.csv` | 44 | 3-in flat-nosed test shot on STS, NPG 1942 (Hershey's index cards). | Okun transcription (table in a .docx inside a NavWeaps zip), machine-parsed. | Outside both kernels. The plate-group number is derived from blank rows, not printed. The cards themselves were not seen. |

### B. Specifications (one-sided bounds, never shots)

| File | Rows | What it states, by whom | How it reached us | Known defects |
|---|---|---|---|---|
| `buord_os751_revK_armor_acceptance_specs.csv` | 378 (Class A 83, Class B 195, gratings 100) | Velocities at which US armor plate had to keep the projectile out. BuOrd O.S. 751 "Steel Armor For U.S. Navy", Revision K, 29 Oct 1947. | Okun transcription (NavWeaps HTML tables), machine-parsed; row counts hand-checked; original not seen. | 31 of the 83 Class A rows carry a footnote that removes the bound. Per Okun, "Class A" under 4-5 in was not regular Navy plate. |
| `buord_os696_revJ_projectile_acceptance_specs.csv` | 67 | Velocities at which US AP shells had to penetrate complete and effective. BuOrd O.S. 696 "Armor-Piercing Projectiles", Revision J, 10 June 1943. | Same. | Gives each shell's Mark but not its Mod. The 3-in and 6-in Class A tables used Army-type plate (Okun's note 1). |
| `usntmj_o16_japanese_armor_acceptance_spec.csv` | 32 | Japanese armor acceptance velocities, side and horizontal protection. USNTMJ Report O-16, Enclosure B (a translated Japanese specification). | Primary scan, by eye. | One thickness is misprinted in the source (475 for 375 mm, flagged). The table does not say which rows are face-hardened. The ft/sec column is a conversion. |
| `usntmj_o19_type91_projectile_proof_conditions.csv` | 5 | Type 91 projectile proof conditions and the margin above the limit the Japanese claimed for them. USNTMJ Report O-19 p.52. | Primary scan, by eye. | The 15.5 cm row has no velocity. "About 130 f/s above the limit" is a claim, and approximate. |
| `usntmj_o19_table18_type91_penetrating_capabilities.csv` | 5 | Table XVIII "Penetrating Capabilities" of O-19. | Primary scan, by eye. | The table does not define what its velocity is; not usable as a limit or a bound. |

### C. Okun's own printed program outputs (predictions)

| File | Rows | What it is | How it reached us | Known defects |
|---|---|---|---|---|
| `okun_published_facehard80_predictions.csv` | 20 | The FACEHARD 8.0 numbers Okun quotes in two papers of 2018-19 (19 program outputs and one plate quality he derives from them). | Typed from the text of the RTF and PDF. | He does not print every input he typed. Two metric conversions in the RTF are wrong (flagged). Two of the 19 numbers are not what the program prints (see Findings). |
| `okun_published_facehard80_exe_recheck.csv` | 22 | The original FACEHD80.EXE's output for those cases, and for the alternative readings of whatever he does not state. | Captured under DOSBox by `tools/capture_okun_published_fh80_cases.py`. | The body weights given to the program for four hard-capped cases are arbitrary; the file shows they do not matter. |
| `okun_apshell_formula_predictions.csv` | 234 (43 tables) | The M79APCLC, Cleland Davis and FACEHARD **6.8** predictions printed beside each test set of `apShellVsArmor_tests.csv`. | Okun transcription (NavWeaps HTML), machine-parsed. | Program version 6.8, not 8.0. Two rows are typos in the source (flagged). Weights are printed with only 18 of the 34 Harvey tables. |
| `okun_apshell_hypothetical_midvale1916_predictions.csv` | 16 | FACEHARD 6.8 limits for a hypothetical projectile, from the same page. | Same. | Illustration only. |

### Projectile data (inputs to the above)

| File | Rows | What it is | How it reached us | Known defects |
|---|---|---|---|---|
| `npg_3-47_table1_usn_ap_projectile_design_data.csv` | 4 | Loaded, body and cap weights, cap and windshield percentages, cap hardness of the 8-in Mk 21-5, 12-in Mk 18-1, 14-in Mk 16-8, 16-in Mk 8-6. NPG Report 3-47, Table I. | Primary scan, by eye (the page image; the PDF is on NavWeaps). | The scan's OCR layer reads 1140 as 1146. "Body weight" in FACEHARD's sense (loaded less cap less windshield) is a DERIVED column. |
| `usntmj_type91_projectile_data.csv` | 10 | Type 91 diameters, lengths, weights, fillers (O-19 Table IX; O-16 p.17). | Primary scans, by eye. | The two reports differ by 2-5 lb. Cap weights are missing for two calibres. |
| `npg_4-46_table1_projectile_data_selected.csv` | 48 | Mass, % charge, % cap or hood, % windshield and cap hardness of US projectiles by Mark and Mod (3-in to 16-in; 48 of the table's 114 rows), with the body weight that follows where all three figures are legible (34 rows). NPG Report 4-46, Table I. | Primary scan, keyed twice independently in the owner's research session of 17 December 2026 and compared cell by cell (the note gives the counts); builder re-run and arithmetic rechecked on arrival. | Many digits damaged (2, 3, 5, 6, 8): 16 cells unresolved, 14 body weights withheld, 9 rest on one reader's clear reading. The percentages are printed to 0.1, so a body weight carries up to 0.1 % of the total. |
| `okun_british_wwi_apc_cap_windscreen_weights.csv` | 55 | Combined AP-cap and windscreen weight of British 1914-18 APC by Mark (15-in, 14-in, 13.5-in heavy and light, 12-in) and by maker (Hadfield, Firth, Vickers, E.O.C., Cammell Laird), with the body weight that follows. Okun's table of 2018, from ADM 186/169 and C.B. 01303. | Okun's RTF on NavWeaps, as it stands; neither primary seen. | The makers differ by up to about 30 lb for one Mark, and the trial records in hand do not name the maker. The cap / windscreen split is Okun's estimate. |

### Generated comparison files (never edit by hand)

| File | What it is |
|---|---|
| `RESULTS.md` | The ports beside every usable row above: residuals for measured limits, bounds satisfied for specifications, confusion tables for single shots, and Okun's printed numbers against the program and the port. Includes the rows where the port is badly off. |
| `facehard_real_world_trials_predictions_vs_observed.csv` | One row per FACEHARD case (367): inputs, class candidate, observed, predicted. |
| `m79apclc_npg_2-46_predictions_vs_observed.csv` | The 152 M79 rows of NPG 2-46 Table I against M79APCLC. |

All three are written by `tools/export_real_world_trials_validation.py`; the numbers are pinned by `tests/test_real_world_trials.py`.

### Builders

| Script | Builds | Needs |
|---|---|---|
| `tools/build_trial_csv_npg_5_47.py` | the two NPG 5-47 files | nothing (typed literals) |
| `tools/build_trial_csv_npg_2_46.py` | both NPG 2-46 Table I files | nothing |
| `tools/build_trial_csv_npg_12_44.py` | both NPG 12-44 files | nothing |
| `tools/build_trial_csv_npg_4_46_table1.py` | the NPG 4-46 projectile table | nothing |
| `tools/build_trial_csv_npg_6_44.py` | both NPG 6-44 files | nothing |
| `tools/build_trial_csv_davis_1897.py` | the Davis 1897 file | nothing |
| `tools/build_trial_csv_okun_brit_wwi_cap_weights.py` | the British cap-weight table | nothing |
| `tools/build_trial_csv_small_sets.py` | ex-OKLAHOMA, HOOD, Vickers, MONTANA, VH plate 3109, Okun's printed FACEHARD 8.0 numbers, the five USNTMJ files, NPG 3-47 | nothing |
| `tools/build_trial_csv_os_specs.py` | O.S. 696 and O.S. 751 | the two NavWeaps pages saved to disk |
| `tools/build_trial_csv_apshell_formulae.py` | the two apShell prediction files | the NavWeaps page saved to disk |
| `tools/build_trial_csv_flatnose.py` | the flat-nose file | `FlatnoseSTStests.docx` from the NavWeaps zip |
| `tools/capture_okun_published_fh80_cases.py` | the FACEHD80.EXE recheck | DOSBox-Staging |
| `tools/export_real_world_trials_validation.py` | `RESULTS.md`, the two comparison CSVs, the test pins | nothing |

The raw downloads (PDFs, zips, page images, about 230 MB) are deliberately not in the repo; each provenance note gives the URL, and the archive URL where the live one was down.

### Findings to check

Things noticed while transcribing that were not the transcriber's to settle. Items 1, 2 and 10 have since been acted on (December 2026) and are kept for the record; the others stand.

1. **12-in Mk 18 Mod 1 body weight** *(acted on: the validation tests and `Docs/test_corpus_naval_assumptions.md` now use 1002.3 lb)*. NPG Report 3-47 Table I gives loaded 1140 lb, cap 124 lb, windshield 1.2 %: loaded less cap less windshield is **1002.3 lb**. `Docs/test_corpus_naval_assumptions.md` (section 5b) states "1,140 lb / 970 lb body". The same table gives 272.6 lb for the 8-in Mk 21-5, 1312.5 lb for the 14-in Mk 16-8 (which that document has) and 2355.6 lb for the 16-in Mk 8-6.
2. **Menu numbers in the same document** *(acted on: every test and tool now uses the menu's own entries, and `tests/test_fh80_projectile_mapping.py` holds the shipped shells to them)*. It gave the 12-in Mk 18 Mod 1 as "nation 1 proj 2" and the 14-in Mk 16 as "proj 17". Okun's US menu (FH80SBM2.BAS:1337-1359) names the 12-in Mk 18-1 and the 14-in Mk 16-7-11 under entry 20 and the 14-in Mk 16-1-6 under entry 19; entry 2 is capped cast-iron shot and entry 17 is the 8-in Mk 19-4-6. It also says the 8-in Mk 21 has only an approximate mapping; the menu names it (Mods 1-4 entry 19, Mod 5 entry 20).
3. **A report number in Okun's VH-plates paper.** His Reference 4, "NPG Report #4-45, Ballistic Summary Part II, 4/1/1945", is very probably NPG Report 4-46 of 1 April 1946 (DTIC AD0310002, "Ballistic Summary Part II: The Scale Effect and the Ogive Effect").
4. **NavWeaps tech-040** (the 26-in turret plate): "1707 feet/second (502.3 m/sec)" should be 520.3 m/sec; and it gives the nose penetration of impact 33459 as 21 in where the NPG 5-47 scan reads 20 in (second digit degraded).
5. **NPG Report 5-47 itself:** p.3 prints "Japanese Plate No. 3133" under the heading for plate 3124; Table I gives plate 3118's gauge as 9 in where the figure title and p.6 say 9.75 in.
6. **Okun's VH-plates paper:** two metric values are repeated from the previous sentence ("1506 ft/sec (434 m/sec)", "1656 ft/sec (531 m/sec)"). Its holing limit of 1424 ft/sec for armor 10 with US projectile 19 is not what FACEHD80.EXE prints for those selections (1585; the Navy limit of the same run, 1742, is exact).
7. **Okun's HOOD paper:** the deflection of 9.22 degrees on the 7-in belt corresponds to a program exit angle of 30.78 degrees; the program prints 30.88 (deflection 9.12) on the run that reproduces his 634 ft/sec exactly. Every other number in that paper is reproduced exactly once the belt's backing (1-in HT plus 1-in cement) is given to the program, including in the BISMARCK scenarios, where the text does not mention backing.
8. **USNTMJ O-16, Enclosure B table A:** "475mm" between the 400 and 350 mm rows is a misprint for 375 mm.
9. **ex-OKLAHOMA impact 29871:** velocity and percentage duplicate impact 29769 and contradict the plate's stated limit.
10. **Body weights in `data/guns/`** *(acted on: the gun records now carry the NPG 3-47 and USNTMJ O-19 figures, and every 0.74 x total-weight placeholder has been removed)*, against the same NPG 3-47 table: `us_16in_50_mk7.yaml` and `us_16in_45_mk6.yaml` carried 2000 lb for the 16-in Mk 8 (table: 2355.6); `us_8_55_mk12_15.yaml` carries 248 lb "~0.74 x WT estimate" for the 8-in Mk 21 (table: 272.6); `us_14in_50_mkb.yaml` has no body weight for the 14-in Mk 16 (table: 1312.5). A hard-capped shell's limits do not depend on the body weight, but its remaining velocity and plug weights do.

---

## Sanity-check protocol (suggested)

1. **Primary homogeneous regression set** — `bhnFormulaVsNBLResults.csv`. Has explicit error bars and Okun's HCWCALC reference. Diff your predicted NBL against `NBL` ± `Error`. Flag rows where you disagree with HCWCALC; check the row's `Comments` to see if Okun flagged it as conflicting too (it usually means plate or projectile was unusual).

2. **Primary face-hardened regression set** — the two `14inMk16Mod4_vs_ClassA_*` CSVs. Per plate: take all CP shots → min(velocity) is upper bound on NBL; take all IP shots → max(velocity) is lower bound. Your simulator's NBL prediction should land in that interval. Plates with only one shot give only a one-sided bound.

3. **Cross-national comparison** — `brit_US_German_armor_tests.csv`. Run your sim with German Krupp KC n/A and Wh material properties from `armor_metallurgical_properties.csv` and see whether you reproduce the `%NBL` ratios Okun computed.

4. **Out-of-distribution** — `apShellVsArmor_tests.csv`. Older armors (Harvey, KC a/A) and weaker brittle projectiles. If your sim was tuned only on WWII data, expect noticeable error here. Note many shots are single shots with one-sided bounds.

5. **Cross-check against FACEHARD** — only as third-party comparison, not ground truth. The per-country tables at [Penetration_index.php](http://www.navweaps.com/index_nathan/Penetration_index.php) are *FACEHARD output*, not measurements. Disagreement means either your sim or FACEHARD is wrong.

---

## Caveats and gotchas

- **Obliquity convention:** US/British naval convention used throughout — 0° is normal (right-angles), 90° is grazing. Opposite of German convention.
- **Body weight vs. total weight:** for capped shells, Okun's formula tables use body weight (without cap and windscreen). Watch for this when comparing — for the 14" Mk 16 Mod 4, total is ~1500 lb but body is ~1312.5 lb.
- **Single-shot vs. multi-shot NBLs:** the BHN page's `Error` column tells you precision. apShellVsArmor and 14" Mk16Mod4 are mostly single-shot, so they're bounds, not measurements.
- **Plate-to-plate variability:** Okun frequently notes plates being inferior or superior to average (sometimes by 5–10% in NBL). For sanity-checking, an envelope-based comparison is more honest than point comparison.
- **Cv = "cavity present"** is whether the test piece had a real explosive-filler cavity (= real shell shape with hollow body) or was solid (= AP shot). Affects body weight and impact dynamics; some apShellVsArmor results vary noticeably between Cv=Yes and Cv=No projectiles at the same nominal weight.

---

## Sources not in this bundle

The five NavWeaps resources this section used to list are now in the bundle (December 2026):
- **HOOD 1919 Armor Tests** ([PDF](http://www.navweaps.com/index_nathan/HOOD%201919%20Armor%20Tests.pdf)) — the six trials are `hood_1919_dno_trials.csv`; Okun's FACEHARD runs in that paper are in `okun_published_facehard80_predictions.csv`
- **USS Oklahoma plate examination** ([ZIP](http://www.navweaps.com/index_nathan/Oklahoma_Armor_plate.zip)) — `npg_1183-45_ex_oklahoma_classA_*.csv` (ballistic table and limits; the hardness and Charpy charts are not transcribed)
- **Comparison of 2 Experimental Japanese VH Plates** ([RTF](http://www.navweaps.com/index_nathan/Comparison%20of%202%20Experimental%20Japanese%20VH%20Plates%20with%20standard%20VH%20%26%20US%20Class%20A%20Plates.rtf)) — the paper has no shot table; its measured data are in `npg_5-47_*.csv` (read from the primary report) and `uk_atc_1947_japanese_vh_plate_3109_limits.csv`
- **AP Metallurgical Examination** ([PDF](http://www.navweaps.com/index_nathan/AP_Metallurgical_Examination.pdf)) — NPG Report 3-47; Table I is `npg_3-47_table1_usn_ap_projectile_design_data.csv` (the metallurgy is not transcribed)
- **apShellVsArmor formula-comparison tables** — `okun_apshell_formula_predictions.csv`

Still not in the bundle, and worth a research session with browsing or archive access: a cleaner copy of NPG Report 2-46 (to settle the cells its note lists) and its Tables II-IV, NPG Report 4-46 Tables III-VII, the per-impact appendix of NPG Memorandum 1-47, the per-shot data behind the British VH-plate limits, ADM 186/169 Appendix F in full, the NPG reports on the captured German plates, and Cleland Davis's 1897 tables. The brief for that session, with the document, the table, the CSV columns wanted and the arithmetic check for each, is [`Docs/v2.1-research-request.md`](../v2.1-research-request.md).

---

## Copyright

The material in the six original CSVs of this bundle, and in every file whose provenance note or `copyright` column says so, is copyrighted by Nathan Okun and is reproduced on NavWeaps.com with permission (the notice printed on each of his pages there). NavWeaps' legal notices say that the contents of the site "may not be used for any commercial purpose without specific authorization from NavWeaps" and "may be used for personal and/or educational purposes without restriction": see the [NavWeaps legal notices](http://www.navweaps.com/privacy.php#Legal_Notices) (read 17 December 2026). Of the files added in December 2026 that applies to the ex-OKLAHOMA, Vickers 12-inch, MONTANA, VH-plate-3109, flat-nose, O.S. 696, O.S. 751 and all four `okun_*` files: the underlying documents are US Government or expired Crown-copyright records, but the transcription, selection and commentary are his.

Files read directly from US Government reports are public domain: `npg_5-47_*`, `npg_2-46_*`, `npg_3-47_*` and the five `usntmj_*` files. `hood_1919_dno_trials.csv` is transcribed from an Admiralty document of 1919-20, out of Crown copyright, as reproduced in Okun's paper.

Nathan Farrell Okun, 22 December 1948 – 11 January 2024.
