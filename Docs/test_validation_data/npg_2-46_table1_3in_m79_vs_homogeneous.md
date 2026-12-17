# NPG Report 2-46 (Hershey), Table I — 3-inch monobloc projectiles vs homogeneous plate: the whole table (171 rows)

Files:

- `npg_2-46_table1_3in_m79_vs_homogeneous.csv` — the **152 rows of the 3" AP M79**, seven of the table's eight pages.
- `npg_2-46_table1_3in_comm_mk3_ap_type_a_vs_homogeneous.csv` — the **19 rows of the table's first page**: 3" Common Mk 3 and
  3" AP Type A projectiles. Transcribed, not run (see "How it is used").

Builder: `tools/build_trial_csv_npg_2_46.py` (its `ROWS` literal holds the cells as read; nothing in it is computed).

## Source
- U.S. Naval Proving Ground, Dahlgren, **NPG Report No. 2-46, "Ballistic Summary — Part I: The Dependence of Limit Velocity on Plate
  Thickness and Obliquity at Low Obliquity"**, Lt. A. V. Hershey USNR, 1 March 1946. DTIC AD0310022, 74 pp. (DTIC disclaimer page:
  "contained a significant number of pages which do not reproduce legibly").
- URL https://apps.dtic.mil/sti/pdfs/AD0310022.pdf (DTIC was serving an "Under Maintenance" page on 2026-12-17); copy used:
  https://web.archive.org/web/20240703000814/https://apps.dtic.mil/sti/pdfs/AD0310022.pdf (the download is not kept in the repo).
- Copyright: US Government work, public domain.
- Why it matters: Okun's M79APCLC is, by his own description, built on Hershey's NPG data for the 3" M79 AP shot against STS/Class B.
  Table I is that data: per plate and obliquity, the measured plate-penetration coefficient at the ballistic limit with an uncertainty.

## Table layout
Table I, "Limit energy functions for 3" monobloc projectiles with 1.67 caliber ogival radius, vs STS of 115000 (lb)/(in)² tensile
strength, at 15°C". Each wide table page was scanned as two overlapping halves, and the scan binds the pages out of order. In the
table's own order (the running order of the plate numbers) the PDF page pairs are:

| PDF pages | rows | what |
|---|---|---|
| 36–37 | 19 | the first page (it carries the title): 3" Comm Mk 3 and 3" AP Type A |
| 38–39 | 22 | 3" AP M79, plates 1478 … 40917. The only page whose number survives in the scan: "-20-" |
| 40–41 | 28 | plates 42024 … 70015 |
| 42–43 | 24 | plates 70015 … 89004A |
| 44–45 | 25 | plates 89001A7 … 140037 |
| 30–31 | 27 | plates 149824 … X18305 |
| 32–33 | 21 | plates X18305 … GG296 |
| 34–35 | 5 | plates GG346 1/8 … 53E246A8 (the end of the table) |

Tables II–IV follow on PDF pp. 46–49 and are not transcribed. Columns: Projectile | Plate Number | Plate Tensile Strength | θ |
e/d | Uncorrected F(e/d,θ) ± | Corrected F(e/d,θ) | (10⁻⁸)U(e/d,θ) | Θ | cos θ.

- F is the Navy plate penetration coefficient, the same quantity as in Ord. Sk. 78841: `F = 41.57·√m·V_L·cos θ / (√e·d)`
  (report eq. 2; m lb, V_L ft/s, e and d in). "Uncorrected" = the estimate for the actual plate and day, with a range that has
  "more than half" probability of containing the true value; "Corrected" = reduced to 15 °C and 115,000 psi tensile strength
  (F rises 0.3 ± 0.1 % per 1000 psi; text p. 16). 108 of the 152 M79 rows print a corrected F; none of the first page's rows does.
- U = limit energy function, `U = (e/d)·F²`, with the corrected F where one is printed and the uncorrected F where that cell is
  blank.
- Θ = obliquity function (ratio to the master thickness curve); θ = obliquity from the plate normal.
- Footnotes printed under the table: "*Brittle plate" (plates 55909, two rows, and 87207, four rows), "*Laminated Plate" (X19797,
  two rows); on the first page "* Projectile with nose offset" and "** Uncapped projectile". Column `footnote_as_printed`.

## How it was read: two independent keyings
In this scan the typewriter's "2" and "3" are frequently hard to tell apart, a "3" that has lost its top bar can be taken for a
"5", and the black page margin eats some cells. So:

1. **Every page was keyed twice**, by two transcribers who did not see each other's work. Each read native-resolution or enlarged
   crops of both half-pages (the overlap columns θ, e/d and uncorrected F are printed on both halves, which also fixes the row
   alignment) and applied the table's own identities:
   - `U·10⁻⁸ = (e/d)·F²·10⁻⁸` pins e/d, the F it is computed from, and U jointly;
   - the printed cos θ pins θ.
2. **The two keyings were compared cell by cell: 171 rows, 2,052 cells, two differences.**
   - PDF pp. 38–39, row 12 (plate 40502, 30°), uncorrected F: 40300 in the first keying (which had marked the digit as doubtful),
     40200 in the second. On both half-pages the digit has the flat foot of the 2s beside it and not the round bowl of the 3s:
     **40200**.
   - PDF pp. 34–35, row 1: the same plate number written two ways. The page types "GG346" followed directly by a one-eighth
     fraction glyph; it is written here as `GG346 1/8`.
3. A reader who did not take part then compared with the result seven rows of PDF p. 44 (plate number, tensile strength, θ,
   e/d, uncorrected F and its range) and twelve rows of PDF p. 38 (e/d, uncorrected F and its range): no difference other
   than the one settled above.

Agreement of two keyings is strong evidence where a digit is clear to at least one of them. It is weaker where both read the
same damaged glyph: **the columns that no identity reaches — plate number, tensile strength, the ± range, Θ, and the uncorrected
F on rows that also print a corrected F — rest on sight alone.** A cleaner copy would settle them: the report should be at NARA
(RG 74, Dahlgren NPG reports) and in the NSWC Dahlgren technical library.

### Cells neither sight nor arithmetic settles
Each is recorded in its row's `legibility_note` as `[a|b]` with the reading used first.

| PDF pages, row | plate | cell | readings |
|---|---|---|---|
| 38–39, 11 | 40502 | ± range | 200 / 300 |
| 40–41, 6 and 7 | 42024 | ± range | 200 / 300 |
| 40–41, 7 | 42024 | Θ | 1.227 / 1.237 |
| 40–41, 16 | 59533 | Θ | 1.027 / 1.037 / 1.127 / 1.227 (the digit after the point is missing from the scan) |
| 42–43, 13 | 85187 | Θ | .992 / .982 |
| 42–43, 20–21 | 87547 | plate number | 87547 / 67547 |
| 44–45, 11 | 107716 | Θ | .966 / .968 |
| 44–45, 25 | 140037 | Θ | 1.155 / 1.153 |
| 30–31, 1–6 | 149824 | plate number | 149824 / 148824 |
| 30–31, 7 | 158494 | Θ | .795 / .796 |
| 30–31, 19–20 | X16835 | plate number | X16835 / X16855 |
| 30–31, 27 | X18305 | plate number | no ditto mark is visible; taken as the plate of the row above |
| 32–33, 6–8 | DD36 | plate number | DD36 / DD38 |
| 36–37, 3–6 and 8 | 56360, 60919 | whether the projectile's asterisk carries down by ditto | with / without the footnote |
| 36–37, 14 | 189679 | uncorrected F and its ± | 26300 ± 300 / 26500 ± 500 (see below) |

The first keying of PDF pp. 38–39 also noted, in words, digits it could not tell by sight (mostly a 2 or a 3 in a tensile strength
or an uncorrected F); those notes are kept. The second keying read every one of them the same way.

### Prints that the arithmetic contradicts (transcribed as printed)
- **Plate 140037** (PDF pp. 44–45, rows 21–25): the page prints U ten times too large (24.2, 21.9, 20.0, 17.76, 18.27 where
  (e/d)·F² gives 2.418, 2.195, 1.999, 1.775, 1.827). The Θ values of those rows go with the smaller numbers.
- **First page, row 1** (3" Comm Mk 3, plate 7404A, 2°): U is printed .428; e/d .083 and F 21500, both clear on both halves,
  give .384.
- **First page, row 14** (plate 189679, 1°): U is printed .885, which is .126 × 26500² exactly, and the printed Θ goes with it;
  the F digit reads as a 3 (26300) by its shape. Either the cell is a damaged 5 or the page is inconsistent. Kept as read, flagged.
- PDF pp. 34–35, row 5 (plate 53E246A8): U printed 11.92, recomputed 11.90 — inside what rounding F to the nearest 100 allows.

`tests/test_real_world_trials.py` recomputes U and cos θ for every row and names these exceptions.

## Derived columns
`plate_thickness_in_DERIVED` = 3·(e/d). `DERIVED_VL_fps_*` = the limit velocity from F with d = 3 in and **m = 15 lb assumed**
for the M79 shot. The table does not print the weight; NPG Report 12-44 (p.2) and NPG Report 4-46 (Table I) both print 15.0 lb
for the 3" AP M79, and Okun's M79APCLC documentation uses W = 15. Not computed for the first page's projectiles (NPG 4-46 Table I
prints them: Comm Mk 3, 13.0 lb; AP Type A, 14.1 lb with an 11.1 % cap). The M79 rows run from e/d 0.0846 to 1.68, 0° to 49°, and
85,000 to 135,000 psi.

## How it is used in the validation
All 152 M79 rows are run through M79APCLC at its plate standard (quality 1.00, 25 % elongation; 3 in, 15 lb, T = 3 × e/d) and
compared with the limit velocity that follows from the corrected F (108 rows) and from the uncorrected F (152 rows). The eight
rows on plates the table marks as brittle or laminated are listed but kept out of the summary figures. Case construction:
`tests/real_world_trials.py` (`m79_cases`). Results: section 6 of `RESULTS.md` in this folder, generated.

The 19 rows of the first page are not run: M79APCLC is the program of the M79 shot, these are other projectiles (a Common and an
AP "Type A", some uncapped, some with the nose offset), and the table does not print their weights.

## Not transcribed
- Tables II–IV of the same report (PDF pp. 46–49).
- Companion reports seen (see `Docs/v2.1-research-request.md`): NPG 4-46 "Ballistic Summary Part II: The Scale Effect and the
  Ogive Effect" (AD0310002; Tables III–VII incl. 37 mm, 2-pdr, 3" experimental noses and AP bombs vs Class B); NPG 1-43 and 3-44
  "Penetration Mechanisms I/II" (ADA955286, ADA955280; uncapped projectiles at 0°); NPG 7-43 flat-nosed (ADA955288); NPG Memo
  1-47 (ADA955277; 3" M62 and Mk 29-2 capped AP vs 3" Class B at 30° and 45°, per-impact tables in Appendix I).
