# Cleland Davis 1897, "Experiments on Face-Hardened Armor in the United States": first spread of the table (36 impacts)

File: `davis_1897_us_face_hardened_uncapped_spread1.csv` (36 rows). Builder: `tools/build_trial_csv_davis_1897.py`.

## Source
- Ensign Cleland Davis, U.S. Navy, "On the Perforation of Face-Hardened Armor", *Proceedings of the United States
  Naval Institute*, Vol. XXIII, No. 2 (1897). In the copy used the article begins on p.283 (title) and runs to p.299; the
  data tables follow on unnumbered pages.
- Two scans of the same printing were used, both from the Internet Archive:
  - SIM (microfilm) copy, 400 ppi grayscale, 224 leaves: https://archive.org/details/sim_united-states-naval-institute-proceedings_1897_23_2
    (PDF 46,675,091 bytes, SHA-256 85819266671c8045615601f71f5a6357a520aa1575e589a1bc6fe681d2b21aa8). Table spread 1 = leaves 98 (left) and 99 (right).
  - Google-digitized copy, 600 ppi bitonal: https://archive.org/details/proceedingsunit41instgoog
    (PDF 16,696,236 bytes, SHA-256 7919d810861467cec9891ff716b18503c68c53f276bd35fb19f8049b645cc260). Same spread = PDF pp.102-103.
- Retrieved 17 December 2026. HathiTrust and Google Books were not used (not reachable from this session).
- Copyright: Davis's table, published 1897, is public domain. The comparison values taken from Okun's table on NavWeaps
  (https://www.navweaps.com/index_nathan/apShellVsArmor.php) are not: the 35 rows that carry them (`okun_*` and
  `check_*_from_okun` columns, Okun figures quoted in `legibility_note`) have "Copyright Nathan Okun; reproduced on
  NavWeaps.com with permission; no commercial use without authorization from NavWeaps" in `copyright`, and
  `copyright_scope` says which cells it covers. Row 10, which has no Okun match, stays "Public domain (published 1897)".

## What was transcribed (and what was not)
- Transcribed: the first two-page spread of the table "Experiments on Face-Hardened Armor in the United States" -
  every row, every column: maker and kind of metal, date of trial, place, length, width, thickness, shape, projectile
  calibre, weight and velocity (left page); impact number, kind of projectile, penetration, effect on projectile,
  effects on plates (right page). 36 impacts, April 1894 to February 1896, all at Indian Head, all at normal impact
  (the table has no obliquity column; `obliquity_deg_from_normal` = 0 is the table's implicit condition, not a printed cell).
- NOT transcribed: the second spread ("... Continued", SIM leaves 100-101); "Capped Projectiles against
  Face-Hardened Armor" and its continuation (SIM leaves 102-105, with the narrative "Previous impacts" column);
  "Results of Recent Experiments with Krupp Face-Hardened Armor" (SIM leaves 106-107, printed sideways); the
  article's own Perforation Table (p.293) and the capped-projectile velocity table and range table (p.298).
- A narrow column between Vel. and the right page's first column lies in the gutter of both scans and is not
  legible in either; it is not transcribed and its heading could not be read.

## Conventions
- Cells are as printed: ditto marks kept as `"`, dotted leaders kept, feet/inches as `21' 8" .5`. Words hyphenated
  across a line break are joined.
- Several lines print one phrase across the dimension and shape cells ("No. 6 without b'ki'g."; "fragment of plate 16"
  thick at point of impact."; "Left hand Fragment."). Each cell is kept where it is printed and the row's note says how it reads across.
- `velocity_fs_as_read`: `?` = digit illegible in both scans; `[a|b]` = two readings, neither chosen.
  `striking_velocity_fps` is blank wherever a digit is illegible or has two readings (rows 4, 21, 27, 28, 29, 35, 36).
- `impact_no_as_read`: the small impact numbers are printed against the gutter; read where visible, `?` otherwise.

## Verification done
- **Velocity column.** It is printed against the gutter. In the 400-ppi copy most velocities are in the shadow;
  the Google copy shows rows 1-26 and 32-34 legibly. Rows 27, 28, 35 and 36 are illegible in both copies (`?`), and
  three rows carry a two-way reading (rows 4, 21, 29: old-style 3 and 5, and 5 and 9, look alike in this face).
- **Row by row against Okun's transcription** (NavWeaps `apShellVsArmor.php`, read the same day, his rows
  numbered in page order; the values are carried in the `okun_*` columns, never used to fill a cell):
  - 35 of the 36 impacts were matched to an Okun row; impact 10 (Bethlehem 8-in Maine's turret, St. Chamond 8-in
    250 lb at 2004 f.s.) has no counterpart in his Harvey tables.
  - **Projectile weight agrees in all 35.**
  - **Velocity agrees in 27 and differs in 1**: row 2 (2000 here, Okun 2030). It is **not settled in 7**: four illegible
    here (rows 27 and 28 `194?`, rows 35 and 36 `????`; Okun 1942, 1942, 2100, 2100) and three with two readings, each of
    which includes Okun's value (row 4 `18[5|3]8` and row 21 `147[5|3]`: Okun's 1838 and 1473 are the second reading;
    row 29 `1[9|5]50`: Okun's 1950 is the first). Okun's figure is not used to choose between the readings.
  - Other differences, flagged per row: row 19 Davis prints the plate as Carnegie (Oregon's side), Okun row 118 gives
    Beth; row 27 Okun codes CP/Thru where Davis prints `10" to 12"` and "probably gave way before penetration was
    complete"; rows 34 and 36 (Iowa's 8-in turret): Davis prints 3".75 against the Wheeler-Sterling 100-lb shot and
    5⅜" against the second Johnson 103-lb shot, Okun has 3.75 for a Johnson 103-lb (his row 38) and 5.4 for the W-S
    100-lb (row 40). The left and right pages were aligned by line position (offsets of 14-48 px at 400 ppi, consistent through the page).
- **Davis's formulae against Okun's constants.** Davis prints the uncapped formula as V = (a^x e^y / p^z) log⁻¹ 3.34512
  (p.292) and the capped as V = (a^x e^y / p^z) log⁻¹ 3.25312 (p.298). The exponents are small fractions too damaged in both
  scans to read digit by digit. Okun's forms are equivalent to exponents (1/2, 3/4, 1/2) and (1/2, 4/5, 1/2); with those,
  his constants give 0.75·log10(1/0.000034661) = 3.34512 and 0.8·log10(1/0.000085822) = 3.25312 - both equal to
  what Davis prints, to the last digit. The exponents themselves remain unread here.

## Known ambiguities (also flagged per row)
- Velocities: rows 4, 21, 29 two-way; rows 27, 28, 35, 36 illegible.
- Impact numbers: row 33 illegible, row 34 doubtful (`3?`).
- Row 2's dimension cells ("No. 6 without b'ki'g.") and row 3's length cell ("7") are printed as shown; whether "7" is a plate
  number is not stated.
- The narrow gutter column next to Vel. is not legible in either scan.
- A flatter copy (a bound volume read in a library, or HathiTrust page images if reachable) would settle the gutter column and
  the seven velocities; the request's purpose (b), every projectile weight, is met for this spread without it.
