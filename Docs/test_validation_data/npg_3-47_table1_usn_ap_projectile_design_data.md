# NPG Report 3-47, Table I — design data of the four standard USN AP projectiles (auxiliary input data, no shots)

File: `npg_3-47_table1_usn_ap_projectile_design_data.csv` — 4 rows. Builder: `tools/build_trial_csv_small_sets.py` (function `npg347`).

## Source
- U.S. Naval Proving Ground, Dahlgren, **NPG Report No. 3-47, "Metallurgical Examination of Standard U. S. Navy Armor-Piercing
  Projectiles: 8" AP Projectile Mark 21-5, 12" AP Projectile Mark 18-1, 14" AP Projectile Mark 16-8, 16" AP Projectile Mark 8-6"**,
  June 1947 (G. DeVries; R. H. Lyddane). 23-page DTIC scan hosted at
  http://www.navweaps.com/index_nathan/AP_Metallurgical_Examination.pdf (retrieved 2026-12-17).
- Copyright: US Government work, public domain ("Approved for public release; distribution unlimited").
- **The report contains no firing data** — only Table I (design data), Table II (chemistry), Table III (Charpy), hardness maps
  and photomicrographs. It is listed in `Docs/test_validation_data/README.md` under "Sources not in this bundle".

## Transcription
Table I (report p. 3, PDF p. 10) read from the page image; the PDF's embedded OCR is unreliable
(it gives 1146 for the 12" loaded weight; the image reads 1140).

| | 8" Mk 21-5 | 12" Mk 18-1 | 14" Mk 16-8 | 16" Mk 8-6 |
|---|---|---|---|---|
| Loaded wt (lb) | 335 | 1140 | 1500 | 2700 |
| Body wt (lb) | 245 | 925 | 1203 | 2191 |
| Cap wt (lb) | 58 | 124 | 153 | 312 |
| % cap by wt | 17.3 | 10.9 | 10.2 | 11.6 |
| % bursting charge | 1.5 | 1.5 | 1.5 | 1.5 |
| Max cap hardness (BHN) | 683 | 578 | 578 | 555 |
| % windshield by wt | 1.3 | 1.2 | 2.3 | 1.2 |

(lengths are in the CSV). The report's "Body wt." is the bare steel body. The CSV adds a DERIVED column
`loaded − cap − windshield` = 272.6 / 1002.3 / 1312.5 / 2355.6 lb, which is "body weight" in FACEHARD's WB sense.

## Why it matters for the test corpus
- It is a primary-source basis for the WT/WB pairs the validation tests assume. 14" Mk 16-8: 1500 / 1312.5 lb — exactly the value in
  `Docs/test_corpus_naval_assumptions.md` §5a/5b. 12" Mk 18-1: 1140 / 1002.3 lb by this table; the tests used 970 lb for the
  body until December 2026 (which would imply a ≈ 13.7 % cap + 1.2 % windshield where this report gives a 10.9 % cap) and now
  use this table's figure. 16" Mk 8-6: 2700 / 2355.6 lb. 8" Mk 21-5: 335 / 272.6 lb.
- Cap hardness: confirms the Mk 21-5 "triple alloy" cap (683 BHN) vs 555–578 BHN for the battleship shells — the distinction between
  FH80 US projectile menus 19 and 20 for the 8" Mk 21.

## How it is used in the validation
Input data only. The derived body weight of the 8-in Mk 21-5 (272.6 lb) is the body weight given to FACEHD80.EXE in the
recheck of Okun's published cases. The 12-in Mk 18-1 figure (1002.3 lb) replaced the 970 lb the tests had assumed; this
folder's README records that under "Findings to check" as acted on.
