# 3" flat-nosed (cylindrical) hardened steel shot vs STS, NPG Dahlgren 1942 (Hershey index cards, via Okun)

File: `npg_1942_3in_flatnose_vs_sts_hershey_cards.csv` — 44 rows (21 rows flagged "NBL? = Y", i.e. measured NBLs, most with an
error figure; 23 rows "N", i.e. plain striking-velocity results). Script: `tools/build_trial_csv_flatnose.py` (machine-parsed from the .docx table).

## Source
- Nathan Okun, "3" (76.2mm) Flat-Nosed (Cylindrical) Hardened Steel Shot versus Special Treatment Steel (STS) Armor Plate made by
  the Carnegie-Illinois Steel Corporation (Tested at the US Naval Proving Ground, Dahlgren, Virginia, in 1942)", 22 July 2011 —
  file `FlatnoseSTStests.docx` inside http://www.navweaps.com/index_nathan/FLATN3%26TPFLN2.zip (retrieved 2026-12-17; only the
  .docx, Readme.txt and .BAS text files were extracted from the zip — no executable was run).
- Data origin per Okun: Dr. Allen V. Hershey's annotated 3"x5" index cards (NPG Armor & Projectile Laboratory). The related formal
  report is NPG Report No. 7-43, "Penetration of Homogeneous Armor by 3-inch Flat-Nosed Projectiles", 19 April 1943 (DTIC AD-A955 288;
  30 pp., seen but not transcribed) — a public-domain primary that could be used to check
  Okun's table.
- Copyright: © Nathan Okun; reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps.

## Content
- Projectiles A–E (table 1 of the docx): weight 7.4–15.0 lb, length 1.23–2.50 cal; Type 1 = US Army 3" M79 AP shot with the ogive
  sawn off (10.7 lb); Type 2 = Frankford Arsenal cylinders. Fired from 3"/50 guns.
- Columns as printed: Test ID (projectile), Thickness (calibres — multiply by 3 for inches), Obliquity (deg from normal), Striking
  velocity (ft/s and m/s), NBL? (Y = the velocity is a measured Navy ballistic limit; N = a striking velocity), Error (%), Number of
  shots, Damage caused (Hershey's codes: CP/IP/PP/SIP/L and E/X/NX/NB/NO/NU/NC/BF), Notes (TS = plate tensile strength in kpsi; a
  number in parentheses identifies the plate; yaw angles; "Original 7"/"Reheat 7").
- `plate_group_no_BY_BLANK_ROW_BREAKS` is a convenience index derived from the blank rows Okun uses to separate plates.
- "?" = not supplied in the cards (kept).

## Relevance (suggestion)
**Outside both Alpheidae kernels**: FACEHARD is for face-hardened armor and M79APCLC models an ogival (1.67-cal radius) uncapped shot;
these are flat-nosed cylinders, the calibration set of Okun's separate FLATNOSE program (FLATNS30.BAS, in the same zip). Kept because
it is per-shot NPG data on STS with tensile strengths and error bars, usable if a flat-nose kernel is ever ported, and as a
plate-strength sensitivity reference (the "Original/Reheat" plate: TS 87 → 113 kpsi raised the NBL from 772 to 843 ft/s at 30°).

## How it is used in the validation
Not run. A flat-nosed shot is outside M79APCLC (whose nose shape is fixed) and FACEHARD (face-hardened plate only). The file is
kept as data for a flat-nose kernel, should one ever be ported.
