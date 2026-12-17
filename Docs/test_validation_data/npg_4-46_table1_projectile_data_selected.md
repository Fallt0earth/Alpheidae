# NPG Report 4-46, Table I "Projectile Data": mass, % charge, % cap, % windshield of US projectiles (selected rows)

File: `npg_4-46_table1_projectile_data_selected.csv` (48 rows). Builder: `tools/build_trial_csv_npg_4_46_table1.py`.
This file is the P6.1 deliverable from a primary document (the request's `projectile_body_weights.csv` columns are
covered: shell, mass, cap and windshield as printed, DERIVED body weight, document, page, URL). It also answers P1 item 3.

## Source
- U.S. Naval Proving Ground, Dahlgren, **NPG Report No. 4-46, "Ballistic Summary - Part II. The Scale Effect and the Ogive
  Effect"**, 1 April 1946 (date and number from the report's first page, PDF p.4), by Lt. A. V. Hershey, USNR.
- DTIC AD0310002, 63 pp. Original URL https://apps.dtic.mil/sti/pdfs/AD0310002.pdf (not reachable from this session).
  Copy used: https://archive.org/download/DTIC_AD0310002/DTIC_AD0310002.pdf (item https://archive.org/details/DTIC_AD0310002),
  4,855,158 bytes, SHA-256 3c2e98beeb2779b9be86ad5e4ccbcaa28429e8d0fc3ce1ebad16567919e3d7b7, retrieved 17 December 2026.
  Table I is on PDF pp.26-27 (1-bit CCITT scan, 300 ppi; many digits are damaged, mostly 2, 3, 5, 6 and 8).
- Copyright: US Government work, public domain.

## What was transcribed (and what was not)
- From Table I, 48 of its rows: every 3-in projectile that NPG Reports 2-46, 6-44 and 12-44 fire (Comm Mk 3-5 and 3-7,
  AP Type A and A-1, AP M61, AP M62 twice, AP M79); and every row for the shells P5.7 / P6.1 ask body weights for:
  6-in Comm (Special Common) Mk 27 Mods 1-8, 6-in AP Mk 35 Mods 1-7, 8-in AP Mk 19 Mods 1-6, 8-in AP Mk 21 Mods 1-3,
  12-in AP Mk 15-6, 12-in AP Mk 18-1, 14-in AP Mk 16 Mods 2, 3, 4, 7, 8, 9, 10, 16-in AP Mk 5-4, 16-in AP Mk 8 Mods 1-6.
- Columns transcribed: Projectile, Mfr., Mass (lb), % Charge, % Cap, % WS, Cap Hardness.
- NOT transcribed: the other 66 of Table I's 114 rows (cal .50 to 37 mm, 2-pdr, the other 3-in rows, 4-in and 5-in
  Common, the other 6-in and 8-in Common and AP marks, 152 mm and 155 mm, the other 12-in, 14-in and 16-in rows, 18-in,
  two AP bombs); the ogive columns σ, b/a, b'/a and κ for every row;
  **Tables II-VII** (the request's P3.1 tables - not transcribed in this session; see the session report).

## Conventions
- Table I's own definitions (p.27, under the table): "% Charge = Weight of Explosive / Total Weight x 100"; "% Cap = Weight
  of Cap or Hood / Total Weight x 100"; "% WS = Weight of Windshield / Total Weight x 100". Manufacturer codes (same place):
  AF American Car and Foundry; BS Bethlehem Steel; BR British; BW Budd Wheel; CHEV Chevrolet Division, General Motors;
  CS Crucible Steel; FA Frankford Arsenal; FS Firth Sterling Steel; HP Harrisburg Pipe and Pipe Bending; IR Ingersoll Rand;
  LT The Letourneau Co.; MP Machine Products; MS The Midvale Co.; OLDS Oldsmobile Division, General Motors; PA Picatinny
  Arsenal; PR Princeton Range.
- `DERIVED_body_weight_lb` = Mass x (1 - %Cap/100 - %WS/100): the weight left when every nose covering is gone, i.e.
  FACEHARD's WB. Computed only where Mass, % Cap and % WS are all read without doubt (a `none` counts as 0). The
  percentages are printed to 0.1, so the derived weight carries up to ±0.1 % of the total (±2.7 lb at 2,700 lb).
- `[a|b|...]` = the readings still possible, none settled (order carries no meaning); `?` = unreadable; a `-` is printed
  as a dash.

## Verification done
1. **Against NPG Report 3-47 Table I** (the three shells the two reports share; body weights from the bundle's README):
   12-in AP Mk 18-1: derived 1002.1 lb, 3-47 1002.3 (-0.2); 14-in AP Mk 16-8: 1312.5, 1312.5 (0.0); 16-in AP Mk 8-6:
   2354.4, 2355.6 (-1.2, inside the ±2.7 lb rounding of the percentages). All three agree.
2. **Independent second keying.** A second reader, who did not see this transcription, keyed all of Table I (114 rows)
   from their own crops; the 48 selected rows were compared cell by cell (Mfr., Mass, % Charge, % Cap, % WS, Cap Hardness:
   288 cells; writing "53 R_C" for "53 Rc" is not counted as a difference - 7 cells).
   - 241 cells: both readings clear and equal.
   - 10 cells: both readers saw the same ambiguity (in 2 of them listing the alternatives in a different order); left
     unresolved.
   - 37 cells differ, nearly all on damaged digits. Rule applied (the NPG 2-46 rule): where one reading is clear and the
     other reader's ambiguous set contains it, the clear reading is used and the cell is flagged - 31 cells (one is the
     6" Comm Mk 27-2 % Cap, where the first reader saw only a faint mark and the second read a dash); otherwise the cell
     is left unresolved as the union of both readings - 6 cells. Every difference, with both readings, is in the row's
     `second_keying_differences` column. (A recount found two cells the first reconciliation had missed, 8" Mk 19-1 and
     19-5 mass, 260 against [2|8]60; they are included above and in the file.)
   - Consequently `DERIVED_body_weight_lb` is given for 34 rows and withheld for 14. For 9 of the 34 (8" Mk 19-1, 19-2
     and 19-3; 14" Mk 16-2, 16-7 and 16-8; 16" Mk 5-4, 8-2 and 8-4) at least one of the three inputs rests on one reader's
     clear reading against the other's ambiguous one: column `check_body_rests_on_one_clear_reading` = yes. The 14" Mk 16-8
     case is the one confirmed independently by NPG 3-47.

## Known ambiguities (also flagged per row)
- Unresolved after both keyings (16 cells) - Mfr.: 8" AP Mk 21-3 `C?`. Masses: 3" AP M61 `14.[6|8]`; 3" AP M62 (CHEV)
  `14.[8|6|5]`; 8" AP Mk 21-1 `33[5|3]`; 14" AP Mk 16-3 `1[8|5]00`; 14" AP Mk 16-9 `1[3|5]00`. % Cap: 12" Mk 15-6 `[6|8].2`; 14" Mk 16-3 `[6|8].5`;
  14" Mk 16-9 `11.[6|8]`. % WS: 6" Mk 35-2 `[2|3].[5|3]`; 6" Mk 35-5 `2.[5|3]`; 8" Mk 19-4 `[5|9|8].3`; 19-5
  `[5|3|9|8].0`; 19-6 `[5|6|8].3`; 16" Mk 8-1 and 8-3 `1.[8|6]`. These are glyph readings; no value is inferred from the
  other rows or from outside knowledge of the shells (e.g. that every 14" Mk 16 weighs 1,500 lb).
- So the two shells P6.1 wants first are only partly served: the 12-in AP Mk 15-6 (870 lb and % WS 0.6, each resting
  on one clear reading) has its % Cap unresolved between 6.2 and 8.2; the 6-in Special Common Mk 27 has body weights for Mods 1 and 3-8 but not Mod 2.
- 6" Comm Mk 27-2: % Charge printed as a dash; % Cap a dash in the second keying (the first reader saw only a faint
  mark) - no body weight derived.
- The 6-in rows (Comm Mk 27, AP Mk 35) are printed faintly; the second keying is the main check on them.
- What "Comm Mk 27" is in Okun's menu (US 13, Special Common with hood) is not stated here; the table gives only the hood
  ("% Cap = Weight of Cap or Hood") and windshield weights.
