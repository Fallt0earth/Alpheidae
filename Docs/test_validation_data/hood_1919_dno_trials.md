# HMS HOOD protection trials, 1919–20 (Director of Naval Ordnance memorandum)

File: `hood_1919_dno_trials.csv` — 6 trials (3 against the 7" upper-belt array, 3 against deck arrays).
Builder: `tools/build_trial_csv_small_sets.py` (function `hood`).

## Source
- Director of Naval Ordnance, "Summary of 'HOOD' Trials for Information of Post War Questions Committee", memorandum and minute dated
  26.9.1919, and Minute Sheet No. 1, Register No. G.0965/19, signed D.N.O. 29.III.20, with the sheet "HOOD" Diagrams 1–3.
  Reproduced as page images in the Appendix (pp. 30–34) of Nathan Okun, "HMS HOOD: British 1919 Tests on Upper Belt and Deck Armor"
  (16 June 2019): http://www.navweaps.com/index_nathan/HOOD%201919%20Armor%20Tests.pdf (retrieved 2026-12-17). Okun gives no
  archive reference for the memo (it is an Admiralty paper; the usual home for such DNO papers is TNA ADM 1 / ADM 116 / Ship's Cover —
  to be located).
- Copyright: the 1919–20 Admiralty document is out of Crown copyright; Okun's article text and his annotations on the diagram
  (red boxes) are © Nathan Okun (reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps).

## How transcribed
Read by eye from the page images of PDF pp. 30-34 (the raw download is not kept in the repo). The typescript is faint and has
manuscript corrections; wording in `outcome_as_printed` follows the typescript with ms. corrections applied.
- Series A: "Projectile. 15" A.P.C. shell. Striking velocity 1430 f.s. corresponding to a Range of 19500 yards. Angle of descent 20°."
  Target per Diagram 2 (Diagram 3 for Trial 3). The 7" plate is drawn at 40° to the line of fire (normal-referenced).
- Series B: "Projectile 15" A.P.C. weighted shell. Angle of descent 32° [ms. alteration], Striking velocity 1350, corresponding to
  25500 yds. range." Plates drawn at 32° to the line of fire → obliquity from normal 58° (DERIVED: 90° − 32°).
- Trial B3 result comes from the 29/3/20 minute: "S.V. 1373 f.s."; "turned down about 15° while perforating the 'armour' deck".

## Ambiguities
- The memo does not give the shell Mark, weight, or filling per trial beyond "A.P.C." / "weighted shell" (marginal ms. notes against
  A1 and A2 appear to read "Fuzed shell"/"Filled shell" — illegible in detail). Okun assumes the 1,910-lb 15" Mk IIIA/VA "Greenboy".
- Plate quality: "7" Armour" only (Okun: British CA of the period, possibly a lower-grade proving-ground plate).
- Spacing figures on the deck sketches have ms. alterations (17'-6" vs 18'-6"); irrelevant to the first-plate impact.
- No limit velocities were determined — each trial is a single shot; A1–A3 give a one-sided bound (perforation limit of 7" CA + 1" HT
  at 40° is below 1430 f.s. for this shell).

## Mapping notes (written before the validation was run; what is run is in the last section)
| Rows | Kernel | Inputs | Confidence |
|---|---|---|---|
| A1–A3 (7" armour + 1" H.T., 40°, 1430 f.s.) | FACEHARD | armor 12 "British average KC-type Armor manufactured 1912-21"; ARMORBACK: 1" H.T. metal backing (Okun also assumes 1" cement); projectile British menu 9 "13.5(Heavy)/14/15-in Mark 5A GREEN BOY APC (1918-35)", D 15", WT 1910, WB 1719 (Okun's figures) | Medium. Expected: complete penetration, shell fit to burst. Okun's own FH80 run for this case (exit 634 ft/s, deflection 9.22°) is in `okun_published_facehard80_predictions.csv`; he needed plate quality ≈ 0.857–0.88 of standard to match the later path of the shell. |
| B1–B3 (H.T. / NCA / mild-steel deck arrays at 58°) | none directly (multi-plate laminated homogeneous arrays; Okun used HCWCALC) | M79APCLC could be run plate-by-plate only with Okun's lamination rules and plate-quality guesses (HT ≈ 0.8, NCA ≈ 0.95, mild steel ≈ 0.7 of STS) | Low — qualitative check only (all three: complete perforation). |

## How it is used in the validation
Series A (three shots) is run through FACEHARD: armor entry 12, British projectile entry 9, 1910 / 1719 lb (Okun's weights,
not the memorandum's), backing 1 in of H.T. (type 3) as the memorandum prints the target, and a second time with Okun's extra
1 in of cement. The older forged-steel APC (entry 7) is not computed: it is soft-capped, FACEHD80 needs its body weight, and no
source in hand gives it. Series B (three shots on H.T. deck plates) is homogeneous plate and is not run.
Case construction: `tests/real_world_trials.py`. Results: `RESULTS.md` in this folder. Where two classes are named, both are run and reported; neither is preferred.
