# NPG Report 6-44: 3-in M61 AP against eight 3-in Class "A" plates at 20 degrees - impacts and limits

Files: `npg_6-44_3in_classA_m61_shots.csv` (32 rows: 31 impacts of Appendix A and 1 impact printed only in a photo
caption), `npg_6-44_3in_classA_m61_limits.csv` (8 rows, one per plate). Builder: `tools/build_trial_csv_npg_6_44.py`.

## Source
- U.S. Naval Proving Ground, Dahlgren, Virginia, **Report No. 6-44, "A Metallurgical Investigation of the Uniformity of
  3" Class "A" Armor Plate"**, 4 March 1944, approved David I. Hedrick, Captain, USN, Commanding Officer (title page,
  PDF p.5: the report number is confirmed - P2.5's "identified as NPG Report 6-44" is right).
- DTIC AD0309984, 59 pp. Original URL https://apps.dtic.mil/sti/pdfs/AD0309984.pdf (not reachable from this session).
  Copy used: the Internet Archive's mirror of the DTIC copy, https://archive.org/download/DTIC_AD0309984/309984.pdf
  (item https://archive.org/details/DTIC_AD0309984), 3,389,016 bytes, 59 pages, SHA-256
  128ed946184b2c46a0f4abe671732f3bea9f59c2757c9f93f54503d48cbe708d, retrieved 17 December 2026. Grayscale scan with a
  300-ppi text layer; far cleaner than the 1-bit NPG 2-46 copy.
- Copyright: US Government work, public domain. (Originally CONFIDENTIAL; the copy carries the downgrading and a
  "Distribution Statement A" sheet.)

## What was transcribed (and what was not)
- **Appendix A "Ballistic Results"**, report pp.9-10 (PDF pp.17-18): every impact (31), every column - B.I. No., APL
  plate No., "e" (thickness at impact), "θ", S.V. f.s., Pene., Proj. Cond., % Sk. 78841 - and every limit line under a plate.
- **The eight photo captions of Appendix B** (PDF pp.20-27; NPG Photos 1048, 1301, 1060, 1076, 1052, 1080, 1066, 1084):
  each reprints the plate's impacts (B.I. No., e, θ, S.V., %, Pene., Proj. Cond.) with the projectile weight, the plate's
  maker's number and the firing date. They are kept in the `caption_*` columns as a second printing, and are the only
  source in the report of the **dates** and of the **projectile weights** (14.99 lb; 14.2 lb for plate 209). Impact 1743
  (plate 279) is printed only in a caption and is the 32nd row.
- **The two summary tables of the text**: report p.1 (PDF p.9: penetration and effective limits, % of Sk. 78841) and
  report p.4 (PDF p.12: penetration limit, % chill depth to Rc 35, % hard depth to Rc 50, maximum face hardness Rc, Groups
  A and B) - in the limits file, one row per plate.
- Not transcribed: Appendix C hardness curves, D macro-sections, E micrographs, F (chemical analyses, tensile properties of
  the back, drill-test chill depths, carbon gradients - PDF pp.46-50), G sectioning sketches; the text's discussion.

## Conventions
- Thickness is typed with the inch mark over the decimal point; written `3".20` in the `*_as_printed` columns, and 3.20 in
  `plate_thickness_in`.
- Obliquity printed in degrees and minutes from the plate normal ("Obliquity: 20°"; the report's F-coefficient is defined
  with cos θ, and every impact is 19°25' to 20°30'). Decimal degrees in `obliquity_deg_from_normal`.
- The report's definitions (p.2): the "penetration limit" is "the minimum velocity at which all of the projectile penetrates
  the plate regardless of the condition of the projectile"; the "effective limit" is "the minimum velocity at which a
  complete penetration is obtained with the projectile in an effective bursting condition". Both are given as F and as
  % of the BuOrd Sk. 78841 value.
- Gun: 3"/50 Cal. Mk. 19 No. 5523. Projectile: "3" M61 AP projectiles manufactured by Bethlehem Steel Co. (Beth. Dwg. No.
  DA-301)", called "Beth. M61 (Group D)" in the limit lines. Plates: 3' x 3' pieces cut from 12' x 9' acceptance plates;
  plates 275 and 290 come from Carnegie-Illinois JJ256, 279 and 289 from JJ298, 280 and 288 from JJ654.
- `plate_id_as_printed` is blank where the table leaves the cell blank (the plate is that of the group above).
- Words hyphenated across a line ("Shat- tered.") are joined.

## Verification done
1. **Second printing (photo captions).** 29 impacts appear in both Appendix A and a caption (only 1796 and 1798 have no
   caption). e, θ and % agree in all 29. S.V. agrees in 24 and differs in five (`check_caption_numbers_differ_in`): 1739 (1834 / 1843, both clear); 1805-first
   (Appendix A third digit damaged, caption 1998); 1802 (Appendix A third digit reads as 3, caption 2088); 1740 (caption
   digit overstruck); 1742 (caption digit filled in). The second-last row of plate 290 is numbered 1805 in Appendix A (so
   1805 occurs twice there) and 1806 in the caption. Pene. and Proj. Cond. wording often differs between the two printings
   (e.g. Appendix A "Inc." where the caption gives a depth); both are kept.
2. **% of Sk. 78841, recomputed for every impact** with VL = F·√e·d/(41.57·√m·cos θ), F = 6(e/d - 0.45)(θ² + 2000) + 40,000,
   d = 3 in, e and θ as printed, m from the plate's caption (14.2 lb for plate 209, 14.99 lb for the rest; 14.99 also for
   impacts 1796 and 1798, which no caption covers). Of the 31 Appendix A impacts: **18 within 0.5 point, all 31 within
   1.02 points**; the residual leans one way (the printed % is above the recomputed value in 25 of 31; the largest excess
   of the recomputed value is +0.18). Largest: 1209 and 1210 (plate 209, -1.02), 1771 (-0.89), 1800 and 1794 (-0.82),
   1740 (-0.80). Except 1740 these numbers are printed
   identically in both Appendix A and the caption, so they are the report's figures, not misreadings. The caption-only
   impact 1743 ("(est)1920", "118 (est.)") recomputes to 112.0.
3. **The arithmetic settled two damaged digits**, each also printed clearly in the caption: 1805-first S.V. = 1998 (1958 would
   print 107 %), 1802 S.V. = 2088 (2038 would print 111 %).
4. **Limits.** F_limit / F_sketch at 20° and the plate's impact thicknesses reproduces the printed percentage for 7 of 8 plates
   within 0.6 point; plate 279 recomputes to 117.2 against the printed 118.
5. **Independent second keying.** A second reader, who did not see this transcription, keyed Appendix A, the eight
   captions and both summary tables from their own 300-dpi crops; the two keyings were compared cell by cell.
   - Appendix A: 31 impacts x 8 cells = 248 cells, **3 differences**: 1210's condition "Eff,Whole" (comma; this file
     first had a full stop - settled from the scan as a comma), and the two damaged S.V. digits already flagged (1805-first
     read 1998 by the second reader; 1802 read 20[8|3]8). All nine limit lines identical, including "±100" on plate 290
     and the stray "1" on plate 289.
   - Captions: 30 impact rows x 5 numeric/penetration cells = 150 cells, **2 differences**, both cells marked unreadable by
     both readers (1740: here `18?7`, second reader `18[8|6]7`; 1742: `19?3` / `19[8|6]3`). Both readers read the plate
     number in the caption of NPG Photo 1084 as damaged (`2[3|8]8` / `2[8|3]8`; the photograph shows the plate marked 288).
   - Summary tables p.1 and p.4: 16 rows, identical, including the word "above" on plates 275 and 280 (the second reader
     measured it as typed in the gap between the two limit columns).

## Known ambiguities and misprints (also flagged per row)
- Appendix A prints B.I. No. 1805 twice on plate 290; the caption calls the second one 1806.
- Plate 290's limit line prints "58,000±100(116±2%)"; every other ±2 % line has ±1000 or ±800. Kept.
- Plate 289's limit line has a stray "1" between "±1000" and "(112±2%)". Kept.
- p.1 prints "above" between the two limit columns on plates 275 and 280; read as an effective limit above 126 % and 125 %
  (the highest shot on each was ineffective).
- p.1 gives the penetration limits of plates 278 and 209 as 105±1 and 107±1; p.4 as 105±2 and 107±2.
- The 14.2-lb projectiles (plate 209, January 1943) and 14.99-lb ones (the rest, September 1943) are both "Beth. M61". NPG
  Report 4-46, Table I, prints the 3" AP M61 (Dw DA301) as 14.[6|8] lb (see `npg_4-46_table1_projectile_data_selected.csv`).
- Plates 209 and 275 carried earlier impacts not in this report (captions: NPG Photos 614 and 1025-26).
- Impacts 1796-1798 are covered by NPG Photo No. 1085, which is not in the report: single printing, no date.
- Use in FACEHARD: thin Army-type face-hardened plate and an Army projectile; per the request, no class decision is implied.
