# Okun, "British WWI-era APC shell AP cap & windscreen weights" (2018): the table, one row per Mark and maker

File: `okun_british_wwi_apc_cap_windscreen_weights.csv` (55 rows: 11 Mark columns x 5 makers, N/A cells kept).
Builder: `tools/build_trial_csv_okun_brit_wwi_cap_weights.py`.

## Source
- Nathan Okun, "BRITISH WWI-ERA APC SHELL AP CAP & WINDSCREEN WEIGHTS", transcribed by Nathan Okun (8/25/2018).
  https://www.navweaps.com/index_nathan/British%20WWI%20APC%20Cap%20Weights.rtf (RTF, 149,262 bytes,
  SHA-256 e13d6bddb339606e0b571b16fea51dbd61b3a22bff4ede7f819501c623a68a85), retrieved 17 December 2026.
- Okun states the table is based on "a page giving all British APC shell combined AP Cap and Windscreen weights used during
  WWI ... (part of British National Archives section ADM186/169, document title unknown)" and on "British C.B. 01303, 'Final
  Report of the President, Projectile Committee, 1917'". Neither primary was seen.
- Copyright: "Copyright Nathan Okun; reproduced on NavWeaps.com with permission; no commercial use without authorization from NavWeaps" (in the `copyright` column).
- Archive URL: none. The Wayback Machine (web.archive.org) could not be reached from this session, so no archived copy
  was checked; `archive_url` is left blank rather than filled with an unchecked address.

## What was transcribed (and what was not)
- The whole table as it stands: for the 15-in Marks IA and IIIA*, 14-in** IA and IIIA*, 13.5-in (Heavy) IA and IIIA*,
  13.5-in (Light) IIA and IVA*, 12-in VI, VIA**** and VIIA*: the projectile weight, and for each maker (Hadfield, Firth,
  Vickers, E.O.C., Cammel Laird) the COMBINED (cap + windscreen) weight and the "% CAP/WS***" pair. Footnote markers kept in
  the headings; footnote texts carried in `footnotes_applying` (the long explanatory parts of footnote **** and of the
  introduction are not copied).
- Not transcribed: the RTF's introductory prose.

## Conventions
- `*_as_printed` cells verbatim, including `N/A` and blank cells.
- `DERIVED_body_weight_lb` = projectile weight - combined weight, i.e. FACEHARD's body weight (loaded less every nose
  covering). It depends only on the combined weight, which Okun takes from the document. The cap/windscreen SPLIT is
  Okun's own estimate (his footnote ***: windscreen estimated "to the nearest 0.5% of total projectile weight, so this is
  also true of AP Cap"); it is kept as printed and not used in any derived column.
- Projectile weights are total weights in lb as printed in the column heading row.

## Verification done
- For the 45 cells with both a combined weight and a percentage pair: combined / total x 100 was compared with
  cap % + windscreen %. **43 agree within 0.06 points.** Two do not: Hadfield 12-in Mk VIIA (98 lb of 854 = 11.48 %,
  printed 9/3 = 12) and E.O.C. 14-in Mk IA (127 of 1586 = 8.01 %, printed 8/1 = 9). Kept as printed.

## Known ambiguities
- Which maker's shells a given trial used is not stated in the trial records in hand, and the makers differ by up to
  ~30 lb in the combined weight for the same Mark (15-in IIIA*: 201.8 to 233.5 lb).
- ADM 186/169's parent document is unidentified (Okun: "document title unknown"); see the research-session report.
