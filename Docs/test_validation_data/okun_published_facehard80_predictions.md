# Okun's own published FACEHARD v8.0 outputs (PREDICTIONS) + the British test of experimental VH plate #3109

Files:
- `okun_published_facehard80_predictions.csv` — 20 rows. **Predictions only** (FACEHARD 8.0 outputs quoted by Okun in two 2018–19
  documents). Purpose: an independent check that the Alpheidae port reproduces numbers Okun himself published from FACEHD80
  (complements the DOSBox fixtures); each row gives the armor/projectile menu selections where Okun printed them.
- `okun_published_facehard80_exe_recheck.csv` — 22 rows. **The original program's output** for the same cases: FACEHD80.EXE run
  under DOSBox on the stated inputs, plus the alternative readings of whatever Okun does not state. Written by
  `tools/capture_okun_published_fh80_cases.py`; column `reading` is stated / inferred / alternative and `note` says which input was
  chosen and why; `port_vs_exe` records that the port printed the same as the program on every case when captured.
- `uk_atc_1947_japanese_vh_plate_3109_limits.csv` — 2 rows. **Measured limits** (British committee estimates) for the experimental
  15" VH plate, as reported by Okun.
Builder: `tools/build_trial_csv_small_sets.py` (function `vh_and_predictions`).

## Sources (retrieved 2026-12-17)
1. Nathan Okun, "Comparison of Two Experimental Japanese Vickers Hardened (VH) Face-Hardened Plates with Standard Production VH
   Armor ..." (8/16/2018), RTF:
   http://www.navweaps.com/index_nathan/Comparison%20of%202%20Experimental%20Japanese%20VH%20Plates%20with%20standard%20VH%20%26%20US%20Class%20A%20Plates.rtf
   (typed from a plain-text rendering of the RTF; the raw download is not kept in the repo). The document is prose;
   it contains no shot table. Its measured data are (a) the NPG limits for plate 3133 — now available first-hand in
   `npg_5-47_japanese_heavy_armor_shots.csv` — and (b) the British limits for plate 3109.
2. Nathan Okun, "HMS HOOD: British 1919 Tests on Upper Belt and Deck Armor" (16 June 2019), PDF, 34 pp.:
   http://www.navweaps.com/index_nathan/HOOD%201919%20Armor%20Tests.pdf (text layer extracted with pypdf).
- Copyright: both © Nathan Okun; reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps (column `copyright`).
- British primary behind (b): Minutes of the Admiralty Armour Technical Committee meeting of 20 Nov 1947, pp. 1–3, "Item 4: Japanese
  Armour, Plate C #3109/NYC/6687 V.H. 15 Inches Thick" (Okun's Reference 5; not seen; no archive reference given by Okun — the
  companion 22 July 1948 meeting is TNA ADM 281/127).

## Transcription notes
- Values typed from the extracted text; ft/s values as printed. Two metric conversions in the RTF are wrong as printed
  ("1506 ft/sec (434 m/sec)", "1656 ft/sec (531 m/sec)" repeat the Mod 3 metric values) — flagged in `remarks`; ft/s kept.
- Okun does not print the WT/WB he typed into FACEHARD for the RTF cases, nor the armor menu number for "average quality
  early-WWII Class A" (menu item 20 by description). For the HOOD cases he prints 1910 lb / 1719 lb (British 15") and
  1764 / 1500 lb (German 38 cm) and names ARMOR SELECTION #12 and GERMAN PROJECTILE SELECTION #15.
- HOOD Scenario #1 prints "Remaining Velocity: 1503 ft/sec", which is also the G.Kdos.100 striking velocity quoted one page earlier
  for the 32° case. It is not a copy error: FACEHD80.EXE prints 1503 ft/sec for the scenario when the 7" plate is given the belt's
  1" HT + 1" cement backing (1525 without backing). The scenario text does not mention the backing.
- Not included: Okun's HCWCALC Rev. 6 chain for the three H.T. deck trials (pp. 16–20: effective STS thicknesses, remaining
  velocities 1236/1093/972 ft/s etc.). HCWCALC is not one of Alpheidae's kernels.
- The British VH plate: only the two adjusted limits (1740 ft/s "Penetration"/through-crack; 1800 ft/s "Perforation") are given;
  no per-shot velocities. Okun estimates the actual plate at ~14.82" (the +18 ft/s adjustment to a true 15").

## What the recheck found (2026-12-17)
- Of the 19 program outputs Okun prints, FACEHD80.EXE reproduces 15 exactly and 2 within 1 ft/sec (armor 14 with British projectile
  16: 1653 / 1705 against the printed 1654 / 1706). The port prints what the program prints on all 22 runs.
- Two printed numbers are NOT reproduced by the program: the holing limit of 1424 ft/sec for armor 10 with US projectile 19 (the
  program prints H1 = 1585 and H4 = 1506; the Navy limit of the same run, 1742, is exact) and the deflection of 9.22° on HOOD's 7"
  belt (the program's exit angle of 30.88° gives 9.12°; the 634 ft/sec of the same run is exact). Both look like slips in the text.
- Inputs Okun does not state, and what reproduces his numbers: body weight and striking velocity for the VH-plate cases (neither
  moves the limits page of a hard-capped shell); armor entry 20 for "average quality early-WWII Class A"; backing type 3 with 1" of
  cement for every HOOD case, including the BISMARCK scenarios where the text does not mention backing; the plate entered as 6"
  thick for the "0.857 quality" what-if. These are inferences from which reading reproduces the print, and are labelled as such in
  the recheck file; the readings that do not reproduce it are in the file too.
- Reality check (measured vs FH80, per Okun): 7.22" VH#3133: 1843±18 vs 1742 (Mod 3), 1718–1734 vs 1656 (Mod 5); US average
  Class A at 7.22": NPG 1762 / 1713 vs FH80 1782 / 1693; 15" VH#3109: 1800 vs 1657 (as KC n/A) or 1706 (as CA).
- Confidence: high that the numbers are what Okun printed.

Tests: `tests/test_real_world_trials.py` (the port against the recheck file, and against the printed values). Tables: `RESULTS.md`
section 2.
