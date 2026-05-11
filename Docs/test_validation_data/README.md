# NavWeaps / Nathan Okun Armor Penetration Data — CSV Bundle

All data extracted from the Nathan Okun Resource section of [NavWeaps.com](http://www.navweaps.com/index_nathan/index_nathan.php). Copyright Estate of Nathan Okun; reproduced on NavWeaps with permission. Use under those terms — non-commercial only without prior written permission.

This bundle was assembled for sanity-checking an independent naval armor-penetration simulator against real test data. The most important source is the BHN-formula page (homogeneous NBL tests) and the 14" Mk 16 Mod 4 page (face-hardened acceptance shots).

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

**Not included in this CSV:** the per-section "Results from Formulae" tables on the source page comparing M79APCLC / Cleland Davis (uncapped & capped) / FACEHARD 6.8 predictions against each test set. These are useful for comparing your simulator against historical formulae but are predictions, not measurements. If you need them, ping for a second pass.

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

These NavWeaps resources have good data but aren't included as CSVs in this pass:
- **HOOD 1919 Armor Tests** ([PDF](http://www.navweaps.com/index_nathan/HOOD%201919%20Armor%20Tests.pdf), ~4 MB) — British 1919 upper-belt and deck tests
- **USS Oklahoma plate examination** ([ZIP](http://www.navweaps.com/index_nathan/Oklahoma_Armor_plate.zip)) — 1945 investigation
- **Comparison of 2 Experimental Japanese VH Plates** ([RTF](http://www.navweaps.com/index_nathan/Comparison%20of%202%20Experimental%20Japanese%20VH%20Plates%20with%20standard%20VH%20%26%20US%20Class%20A%20Plates.rtf)) — postwar USN tests of captured VH
- **AP Metallurgical Examination** ([PDF](http://www.navweaps.com/index_nathan/AP_Metallurgical_Examination.pdf)) — USN Proving Ground Dahlgren Report 3-47 on AP projectile metallurgy
- **apShellVsArmor formula-comparison tables** — predictions from M79APCLC / Cleland Davis / FACEHARD 6.8 for each test set; useful for comparing your sim against historical formulae

---

## Copyright

All material in `*.csv` files in this bundle is copyrighted by the Estate of Nathan Okun and is reproduced on NavWeaps with permission. May not be used for commercial purposes without prior written permission from the estate / NavWeaps. See [NavWeaps copyright notice](http://www.navweaps.com/privacy.php#Legal_Notices).

Nathan Farrell Okun, 22 December 1948 – 11 January 2024.
