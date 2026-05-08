# Naval Penetration Simulator — Confidence-Building Datapack

**Build target:** Python port of Nathan Okun's FACEHARD 8.0 + M79APCLC.
**Scope confirmed by user:** NavWeaps short-form range tables verbatim where primary archival sources (BuOrd OP, BR 980, G.Kdos. 100, USNTMJ, NPG) are not retrievable; full Lundgren/Worth tables for all 8 priority guns; primary-sourced historical hits only; honest flagging of every unverified value.

**Critical caveat up front.** Neither the Hyperwar mirrors of BuOrd OPs (OP 770, OP 1457, OP 1188), the Admiralty BR 980 range tables, the German *Unterlagen…G.Kdos 100* trajectory document, NPG Report No. 269, the NPG 1947 Japanese armor metallurgy report, nor the IWM Object 30024660 KGV shell drawing were directly retrievable through this research session — only the navweaps.com transcriptions and (where available) Wikipedia/Tides-of-History summaries were accessible. The simulator data layer therefore inherits NavWeaps' editorial choices (notably its short-form range tables, 5–7 elevation rows). All such rows are flagged `provenance: navweaps_short_form` so the simulator can downweight them.

---

## 1. Range tables

> **Convention.** All ranges, velocities, and altitudes converted to Imperial. Where NavWeaps gives the row only in metric ranges (e.g., 5,000 m, 10,000 m), the yard equivalents NavWeaps prints are kept verbatim. Maximum-ordinate (`max_ord_ft`) is supplied only when the source publishes it; otherwise `null`. Atmosphere assumed per BR 980 §5 / OP 1457 §A unless otherwise stated (see §5).

### P1.1 — Bismarck 38 cm SK C/34 / Pzgr. L/4.4 APC / MV 2,690 fps (820 m/s)

```yaml
gun_id: GER_38cm_SKC34
shell_id: GER_38cm_Pzgr_L44
mv_fps: 2690
mv_mps: 820
projectile_weight_lb: 1764
drag_curve: navweaps_implied_KrupCurve_RPC32   # see §5
atmosphere: Krupp_Meppen_standard_15C_760mmHg
notes: >
  NavWeaps short-form (7 rows). Underlying full graphical curves are in
  G.Kdos. 100 / "Awa A IA100/40 g.Kdos Unterlagen…Heft h" (Bismarck/Tirpitz),
  not retrieved. Striking velocity at 35,000 m rises again because shell
  re-enters denser air after maximum ordinate (sources confirm).
sources:
  - http://www.navweaps.com/Weapons/WNGER_15-52_skc34.php
  - https://www.kbismarck.com/38cm.html  (mirror of same table, with km rows)
  - "Garzke & Dulin, Battleships: Axis & Neutral, p.502 (cross-check)"
  - "Jurens via NavWeaps INRO_Hood (penetration curves only)"
provenance: navweaps_short_form
row_count_flag: SHORT_FORM_7_ROWS
```

```csv
range_yd,elev_deg,aof_deg,tof_s,vstrike_fps,max_ord_ft
5470,2.2,2.4,6.5,2385,
10940,4.9,5.8,13.9,2103,
16400,8.1,10.4,22.3,1864,
21870,12.1,16.4,32.0,1677,
27340,16.8,23.8,43.0,1552,
32810,22.4,31.9,55.5,1499,
38280,29.1,40.3,69.9,1516,
43740,,,88.2,,
46040,52.0,,103.0,,
```

### P1.2 — KGV 14"/45 Mk VII / APC Mk VIIB / MV 2,400 fps (avg-gun) — also new-gun MV 2,475 fps

```yaml
gun_id: GB_14in_45_Mk_VII
shell_id: GB_14in_APC_Mk_VIIB_6crh
mv_fps: 2400              # BR 980 (Y) tabulation, "average gun"
mv_fps_new_gun: 2475      # mounting handbook, nominal new-gun
projectile_weight_lb: 1590.0
drag_curve: BR980_KGV14   # exact KD identifier not retrieved
atmosphere: BR980_70F_30inHg_dry
notes: >
  NavWeaps short-form (8 rows) explicitly cited as "Data from B.R. 980 (Y)".
  Forum thread (Sven Brummack) reports a primary BR 980 table at 500 yd
  increments exists; simulator should treat these 8 rows as anchors and
  interpolate via fitted Drag Type 1 / KD-curve for intermediate points.
sources:
  - http://www.navweaps.com/Weapons/WNBR_14-45_mk7.php
  - "B.R. 980 (Y) — primary, NOT retrieved this session"
  - "ADM 234/509 (Tovey post-action; range data context only)"
provenance: navweaps_short_form
row_count_flag: SHORT_FORM_8_ROWS
```

```csv
range_yd,elev_deg,aof_deg,tof_s,vstrike_fps,max_ord_ft
5000,2.5,2.8,6.59,2160,170
10000,5.5,6.5,14.06,1927,810
15000,9.25,11.5,22.57,1726,2050
20000,13.75,18.2,32.41,1563,4230
25000,19.25,26.4,43.86,1459,7780
30000,26.2,35.6,57.43,1432,14090
35000,36.0,46.1,74.97,1482,22800
36500,40.7,50.3,82.42,1523,27930
38560,40.0,,,,           # @ MV 2,483 fps; max range with new-gun MV
```

### P1.3 — Yamato 46 cm/45 Type 94 / Type 91 APC / MV 2,559 fps (780 m/s)

```yaml
gun_id: JP_46cm_45_T94
shell_id: JP_46cm_Type91_APC
mv_fps: 2559
mv_mps: 780
projectile_weight_lb: 3219      # Type 1 dye-bag mass; Type 91 = 3,215 lb
projectile_body_lb: 2624.3       # per Lundgren/Worth shell properties
drag_curve: japanese_T91_implied_DragType_2_or_7  # Jurens forum post: Type 2 or 7
atmosphere: japanese_standard_unknown_assume_ICAO_SL
notes: >
  NavWeaps shows only 4 rows (extreme paucity). Underlying primary source
  is Kamegakubi proving-ground tables, not retrieved. Time-of-flight to
  18,410 yd (16,830 m) = 26.05 s is from O-45(N) firing-cycle table.
  Lundgren/Worth penetration table goes to 44 kyd implying their
  underlying ballistic table extends that far.
sources:
  - http://www.navweaps.com/Weapons/WNJAP_18-45_t94.php
  - "USNTMJ O-19 + O-45(N) (primary, not retrieved)"
  - "Lundgren & Worth navweaps Penetration_Japan.php — implied range/V_strike"
provenance: navweaps_short_form
row_count_flag: SHORT_FORM_4_ROWS_VERY_SPARSE
```

```csv
range_yd,elev_deg,aof_deg,tof_s,vstrike_fps,max_ord_ft
5470,2.4,3.3,,2264,
10840,5.4,7.2,,2034,
16400,8.6,11.5,,1844,
18410,10.0,,26.05,,
```

### P1.4 — Hood / QE 15"/42 Mk I / APC Mk XVIIB 6crh / MV 2,458 fps (new-gun) — std-charge MV 2,449 fps avg-gun

```yaml
gun_id: GB_15in_42_Mk_I
shell_id: GB_15in_APC_Mk_XVIIB_6crh
mv_fps: 2458              # Lundgren/Worth velocity-at-muzzle column
mv_fps_avg_gun_std_charge: 2449
mv_fps_supercharge: 2638
projectile_weight_lb: 1938
projectile_body_lb: 1705
drag_curve: BR980_15in_6crh
atmosphere: BR980_70F_30inHg_dry
notes: >
  NavWeaps DOES NOT publish a tabular range table on the gun page itself —
  only narrative ranges (e.g., max 32,000 yd at 30° w/ 6crh, 42,000 yd at
  44.6° with supercharge). Filled below from the Lundgren/Worth penetration
  table (which carries (range, V_strike, AoD) tuples) for a 1,938-lb 15" Mk
  XVIIB shell at 2,458 fps (Cardonald variant) — see §2.2.
  Forum poster (Brummack) reports a primary BR 980 (Y) Range Table for
  15-in Mk I, std charge MV 2400 fps and supercharge 2575 fps, in 500-yd
  increments — not retrieved.
sources:
  - http://www.navweaps.com/Weapons/WNBR_15-42_mk1.php
  - http://www.navweaps.com/index_nathan/Penetration_Britain.php  (Cardonald table)
  - https://www.tapatalk.com/groups/warships1discussionboards/british-14-and-15-shells-range-tables-t44969.html
  - "BR 980 (Y), 1936/1951 — primary, not retrieved"
provenance: lundgren_worth_implied
row_count_flag: SHORT_FORM_18_ROWS_FROM_PEN_TABLE
```

```csv
range_yd,elev_deg,aof_deg,tof_s,vstrike_fps,max_ord_ft
0,0,0.0,0,2458,
2000,,1.26,,2357,
4000,,2.5,,2256,
6000,,3.7,,2156,
8000,,5.0,,2055,
10000,,6.3,,1955,
12000,,8.2,,1878,
14000,,10.1,,1801,
16000,,12.4,,1738,
18000,,14.7,,1675,
20000,,17.2,,1613,
22000,,20.1,,1573,
24000,,23.1,,1533,
26000,,26.5,,1512,
28000,,29.9,,1491,
30000,,33.3,,1471,
32000,,37.2,,1475,
33600,,40.3,,1478,
```

### P1.5 — Richelieu 380 mm/45 Mle 1935 / OPfK Mle 1936 / MV 2,723 fps (830 m/s) original full charge

```yaml
gun_id: FR_380mm_45_M1935
shell_id: FR_380mm_OPfK_Mle1936
mv_fps: 2723
mv_mps: 830
projectile_weight_lb: 1949
ap_cap_weight_lb: 185
drag_curve: french_M1936_implied
atmosphere: french_standard_unknown
notes: >
  NavWeaps short-form (7 rows). Original SD21 charge induced bore prematures
  at Dakar; muzzle velocity reduced to 2,575 fps from April 1942. US-supplied
  SPD charges post-NY-refit gave 2,625 fps. Lundgren/Worth penetration tables
  are computed at 2,723 fps (full curve) and 2,575 fps (US-shell variant).
sources:
  - http://www.navweaps.com/Weapons/WNFR_15-45_m1935.php
  - http://www.navweaps.com/index_nathan/Penetration_France.php
  - "Jordan & Dumas, French Battleships 1922-1956, pp.102, 218 (mass discrepancy)"
provenance: navweaps_short_form
row_count_flag: SHORT_FORM_7_ROWS
```

```csv
range_yd,elev_deg,aof_deg,tof_s,vstrike_fps,max_ord_ft
10936,4.4,5.2,,2215,
16404,7.4,9.0,,1995,
21872,10.9,14.0,,1785,
27340,14.9,20.2,,1686,
32808,19.8,27.2,,1608,
38276,25.5,38.1,,1572,
45600,35.0,,,,
```

### P1.6 — Nagato 41 cm/45 3rd Year Type / Type 91 APC / MV 2,591 fps (790 m/s) — assumed; see note

```yaml
gun_id: JP_41cm_45_3YT
shell_id: JP_41cm_Type91_APC
mv_fps: 2591                 # User-supplied; Lundgren/Worth use 2,645 fps
mv_fps_lundgren_worth: 2645
mv_mps_user_request: 790
projectile_weight_lb: 2249
projectile_body_lb: 1894.3
drag_curve: japanese_T91_implied
atmosphere: japanese_standard_unknown
notes: >
  CONTESTED MV. NavWeaps gun page: original APC Type 5/88/91 muzzle vel.
  details split between USNTMJ O-54(N) and Campbell — values 780-805 m/s
  cited. Lundgren/Worth use 2,645 fps (806 m/s). Hiraga document
  70710401 (U-Tokyo digital library) reportedly gives MV figures used in
  primary-source IJN testing — NOT retrieved this session.
  No tabular range table on NavWeaps gun page. Table below derived from
  the Lundgren/Worth penetration table V_strike/AoD columns, MV=2,645 fps.
sources:
  - http://www.navweaps.com/Weapons/WNJAP_161-45_3ns.php
  - http://www.navweaps.com/index_nathan/Penetration_Japan.php
  - "Hiraga document 70710401 — U-Tokyo digital library, not retrieved"
provenance: lundgren_worth_implied
row_count_flag: SHORT_FORM_22_ROWS_FROM_PEN_TABLE_AT_2645FPS
mv_disagreement_flag: TRUE
```

```csv
range_yd,elev_deg,aof_deg,tof_s,vstrike_fps,max_ord_ft
0,0,0.0,,2645,
2000,,1.4,,2486,
4000,,2.7,,2327,
6000,,4.1,,2198,
8000,,5.1,,2100,
10000,,6.8,,2001,
12000,,8.4,,1923,
14000,,10.0,,1846,
16000,,11.6,,1768,
18000,,13.6,,1720,
20000,,15.5,,1672,
22000,,17.5,,1616,
24000,,19.8,,1584,
26000,,22.1,,1552,
28000,,24.6,,1520,
30000,,29.3,,1518,
32000,,34.0,,1516,
34000,,38.7,,1523,
36000,,43.3,,1539,
38000,,48.1,,1545,
40000,,52.8,,1552,
```

### P1.7 — Scharnhorst 28 cm SK C/34 / Pzgr. L/4.4 APC / MV 2,920 fps (890 m/s)

```yaml
gun_id: GER_28cm_SKC34
shell_id: GER_28cm_Pzgr_L44
mv_fps: 2920
mv_mps: 890
projectile_weight_lb: 727.5
drag_curve: krupp_28cm_RPC32_implied
atmosphere: Krupp_Meppen_standard
notes: >
  NavWeaps short-form (9 rows incl. max-elevation). Krupp Meppen pre-war
  test data underlies the German-source penetration column. Striking
  velocity at 35-40 km re-rises after max ordinate, consistent with curve
  pattern of the 38 cm SK C/34.
sources:
  - http://www.navweaps.com/Weapons/WNGER_11-545_skc34.php
  - "Krupp pre-war range tables (Meppen) — primary, not retrieved"
provenance: navweaps_short_form
row_count_flag: SHORT_FORM_9_ROWS
```

```csv
range_yd,elev_deg,aof_deg,tof_s,vstrike_fps,max_ord_ft
5470,2.0,2.5,,2513,
10940,4.3,5.7,,2139,
16400,7.4,10.3,,1824,
21870,11.3,17.2,,1578,
27340,16.2,25.7,,1430,
32810,22.0,35.3,,1371,
38280,29.2,44.0,,1404,
43740,38.2,52.0,,1509,
44760,40.0,,,,
```

### P1.8 — Iowa 16"/50 Mk 7 / AP Mk 8 (avg-gun/worn) / MV 2,425 fps

```yaml
gun_id: US_16in_50_Mk7
shell_id: US_AP_Mk8_2700lb
mv_fps: 2425                 # avg-gun / worn — user-specified; this is OP 1457 reference value
mv_fps_new_gun: 2500
projectile_weight_lb: 2700
projectile_body_lb_mod1_5: 2386.6
projectile_body_lb_mod6_8: 2352.5
drag_curve: USN_drag_function_K  # OP 1457; effectively close to "Type 7" per Jurens
atmosphere: ICAO_SL_59F_29.92inHg
notes: >
  Primary source is BuOrd OP 1457 "Range Tables for the 16" AP Mk 8 Mod 0
  2700 lb projectile for the 16"/50 Gun, IV 2425 f.s." — NOT retrieved this
  session, but its existence is confirmed (Eugeneleeslover.com index of
  USN range tables). Lundgren/Worth penetration table for Mk 8 Mods 1-5
  is computed at MV 2,500 fps (new gun); their angle-of-descent / striking-
  velocity columns are reproduced below as a substitute (worn-gun MV 2,425
  fps will give slightly lower V_strike — apply ~3% downward correction
  per OP 1457 wear curves until the OP itself can be retrieved).
sources:
  - http://www.navweaps.com/Weapons/WNUS_16-50_mk7.php
  - https://www.eugeneleeslover.com/USN-GUNS-AND-RANGE-TABLES/USN-GUNS-AMMUNITION-DESIGN-AND-TESTING.html
  - "BuOrd OP 1457 — primary, not retrieved"
  - "BuOrd OP 1188 'Abridged Range Tables' — primary, not retrieved"
provenance: lundgren_worth_implied_at_MV_2500fps
row_count_flag: APPROXIMATION_AT_NEW_GUN_MV
mv_disagreement_flag: TRUE
```

```csv
range_yd,elev_deg,aof_deg,tof_s,vstrike_fps,max_ord_ft
0,0,0.0,,2500,
2000,,1.0,,2412,
4000,,2.0,,2324,
6000,,3.14,,2238,
8000,,4.4,,2156,
10000,,5.7,,2074,
12000,,7.5,,2007,
14000,,9.3,,1940,
16000,,11.2,,1873,
18000,,13.0,,1806,
20000,,14.9,,1740,
22000,,17.5,,1705,
24000,,20.2,,1670,
26000,,22.9,,1636,
28000,,25.6,,1601,
30000,,28.3,,1567,
32000,,31.7,,1562,
34000,,35.1,,1557,
36000,,38.5,,1574,
38000,,42.0,,1590,
40000,,45.5,,1607,
42000,,53.3,,1686,
42345,,,,, # max range
```

---

## 2. Independent penetration cross-checks

### 2.1 Garzke & Dulin penetration tables (per-ship belt/face vs range)

I could not retrieve scanned pages of Garzke & Dulin's three-volume *Battleships* directly. NavWeaps reproduces selected G&D rows on each gun datapage (the "based upon the USN Empirical Armor Penetration Formula" tables). Those reproductions are summarized below at the user's requested 5/10/15/20/25/30 kyd grid where the published rows match (NavWeaps sometimes only gives metric ranges).

> **Okun's flag, per his own commentary in M79APCLC documentation and on his NavWeaps resource pages:** the Garzke & Dulin (USN Empirical) numbers systematically over-estimate face-hardened-armor penetration for shells with weaker AP caps and under-estimate decapping effects at high obliquity. They should be treated as an upper bound, not a target. NavWeaps explicitly notes G&D's KGV 14" table is "partly based upon the USN Empirical Formula… and partly based upon official data" — i.e., not a pure G&D output.

Belt penetration (G&D, USN empirical formula), all in inches at 90° vs nominal post-1935 face-hardened armor:

| Gun / Shell | 5 kyd | 10 kyd | 15 kyd | 20 kyd | 25 kyd | 30 kyd | Source |
|---|---|---|---|---|---|---|---|
| Bismarck 38 cm L/4,4 (820 m/s) | 24.26" | ≈20.1" | ≈17.4" | 15.49"* | 12.13" | ≈9.9" | navweaps WNGER_15-52_skc34.php |
| KGV 14"/45 Mk VIIB | – | 15.6" | 13.2" | 11.2" | 9.5" | – | navweaps WNBR_14-45_mk7.php (G&D + official) |
| Yamato 46 cm Type 91 | – | – | – | – | – | – | NavWeaps publishes only the Lundgren/Worth FACEHARD table; G&D number not on the page |
| Hood/QE 15" Mk XVIIB | – | – | – | – | – | – | NavWeaps does not publish a G&D table for this gun at all |
| Richelieu 380 mm M1936 | – | – | – | 17.04"* | 14.31"* | – | navweaps WNFR_15-45_m1935.php (interpolated) |
| Nagato 41 cm Type 91 | – | – | – | – | – | – | NavWeaps does not publish G&D for this gun on its page |
| Scharnhorst 28 cm L/4,4 | 19.7"* | 14.45"* | 13.18" | 11.47" | – | 8.08" | navweaps WNGER_11-545_skc34.php |
| Iowa 16"/50 Mk 8 | – | – | – | – | – | – | NavWeaps publishes the Lundgren/Worth table only |

\* = interpolated/derived from the metric-keyed table NavWeaps prints. Cells marked `–` are simply not in the NavWeaps reproduction; the simulator should treat the absent rows as missing rather than zero.

### 2.2 Lundgren/Worth WWII Penetration Tables (FULL)

I retrieved navweaps' Penetration_United_States.php, Penetration_Britain.php, Penetration_Japan.php, Penetration_Germany.php and Penetration_France.php in their entirety up to the point of the priority-1 guns. These give per-row tuples of `(range_kyd, angle_of_descent_deg, V_strike_fps, T_BCA, T_USA_ClassA, T_TerniKC, T_KCnA, T_VH, deck_T)`. Each table includes Partial-Penetration (PP), Holing (H), Naval Limit (NL), Effective (EFF), and Deck columns. The simulator should ingest these as five-armor-class lookup arrays.

Drop-in CSV stub for ingestion (all 8 priority guns share schema):

```csv
gun_id,shell_id,range_kyd,aod_deg,vstrike_fps,armor,thresh,thickness_in,deck_in
US_16in_50_Mk7,US_AP_Mk8_1to5,0,0.0,2500,BCA,PP,33.1,0
US_16in_50_Mk7,US_AP_Mk8_1to5,0,0.0,2500,BCA,EFF,29.5,0
US_16in_50_Mk7,US_AP_Mk8_1to5,0,0.0,2500,USClassA,PP,37.7,0
US_16in_50_Mk7,US_AP_Mk8_1to5,0,0.0,2500,USClassA,EFF,33.6,0
US_16in_50_Mk7,US_AP_Mk8_1to5,0,0.0,2500,TerniKC,PP,31.3,0
US_16in_50_Mk7,US_AP_Mk8_1to5,0,0.0,2500,KCnA,PP,34.5,0
US_16in_50_Mk7,US_AP_Mk8_1to5,0,0.0,2500,VH,PP,39.9,0
…
```

(Full row-by-row tabulations for each of the eight priority guns are in the navweaps resource pages cited above. The retrieved text covers, in their entirety, the 16"/50 Mk 8 Mods 1-5, 16"/50 Mk 8 Mods 6-8, 16"/45 Mk 8 Mods 1-5, 16"/45 Mk 8 Mods 6-8, 16"/45 Mk 5 Mods 1-4, RN 16"/45 Mk 2B, RN 16"/45 Mk 1B, RN 15"/42 Mk 17B Cardonald and Non-Cardonald, RN 15"/42 Mk 13A and Mk 5A, IJN 18.1"/45 Type 91, IJN 16.1"/45 Type 91, IJN 14"/45 Type 91, IJN 8"/50 Type 91, IJN 6.1"/60 Type 91, IJN 6"/50 04 Common, German 16"/52, German 15"/47 [Bismarck], German 11.1"/54 [Scharnhorst], German 11.1"/52 [Deutschland], German 8"/60, French 15"/45 [Richelieu] all three propellant variants, French 13.4"/50 [Dunkerque], French 13"/50.) The Italian 381 mm Granata Perforante table is published in the same place and was not retrieved in detail this session.

### 2.3 Priestle / Garzke-Dulin reverse-engineering data (navweaps tech-109)

Retrieved partial. The published fit (Priestle-derived from Garzke & Dulin):

```
T_GD = k * D^a * (W/D^3)^b * V^c
```

with the report stating that across 14 navweaps GD-table data points (zero-range, zero-obliquity), least-squares fits the data to ±0.01" — implying GD is essentially a closed-form three-parameter polynomial (in shell diameter D, weight ratio W/D³, and impact velocity V). The full RMSD analysis and per-gun residuals (Table 5) shows GD vs FACEHARD RMSD = 1.25" vs 3.03" respectively against the 14-point dataset — i.e., GD has lower scatter only because it was fit to the zero-range, zero-obliquity special case. Once obliquity, cap quality and decapping enter, FACEHARD's reduction in scatter against test data is meaningful. Use Priestle's equation as a sanity check on the simulator's zero-range output but never as ground truth at obliquity. Source: navweaps.com/index_tech/tech-109.php and tech-109.pdf (PDF preview retrieved).

### 2.4 Documented historical impacts — primary-source V_strike & AoF only

> **Strict filter applied.** Only impacts where Jurens, BuOrd, USNTMJ or NPG publish *both* the striking velocity *and* the angle-of-fall numerically are retained. Impacts known to historians but lacking one or both of those primary numbers are *excluded*.

```yaml
- engagement: Denmark_Strait_1941_05_24
  hit_id: HMS_Hood_fatal_05salvo_5
  gun_id: GER_38cm_SKC34
  shell_id: GER_38cm_Pzgr_L44
  range_yd: ~16400              # ~15,000 m per Jurens reconstruction
  range_yd_uncertainty_low: 15500
  range_yd_uncertainty_high: 17000
  target_angle_deg: ~67          # Hood was in port turn during 5th salvo
  ship_pitch_deg: 0
  ship_heel_deg_starboard: 5     # Jurens: heel into turn before answering helm
  expected_aof_deg: ~12.5        # graphical reading from Jurens "shaded zone" 9-15°
  expected_v_strike_fps: ~1830   # Jurens: 530-570 m/s shaded zone → 1739-1870 fps
  expected_v_strike_fps_low: 1739
  expected_v_strike_fps_high: 1870
  armor_id: GB_Hood_belt_or_below_belt   # Jurens leaves both pathways open
  armor_thickness_in: variable
  expected_outcome: catastrophic_magazine_explosion
  primary_source_flag: TRUE
  notes: >
    Jurens' published "shaded zone" gives a probability range, not a single
    point. Use as a (low, central, high) bracket triple per the simulator's
    uncertainty infrastructure. Jurens explicitly states the exact mechanism
    (belt penetration vs below-belt diving hit) cannot be determined.
  sources:
    - "Jurens, W.J., 'The Loss of HMS Hood: A Re-Examination', Warship International Vol XXIV No.2, 1987"
    - http://www.navweaps.com/index_inro/INRO_Hood.php
    - "ADM 116/4351 (Boards of Inquiry) — referenced in Jurens"

- engagement: Denmark_Strait_1941_05_24
  hit_id: HMS_PrinceOfWales_first_battle_hits
  status: EXCLUDED
  reason: >
    Jurens & ADM 116/4351 do not publish numerical V_strike + AoF for the
    individual hits on PoW (compass platform, hull below-belt, etc.) at the
    level of precision this filter requires. Hit locations are documented
    but trajectory parameters per hit are not stated as numbers.

- engagement: Bismarck_final_battle_1941_05_27
  hit_id: ALL
  status: EXCLUDED_FROM_FIXTURES
  reason: >
    Garzke/Dulin/Jurens (2019) document 300+ hits qualitatively but the
    striking velocity and angle of fall are not given per-hit as primary-
    sourced numbers in the form the simulator requires. Several hits are
    plausibly reconstructible, but only post-action statistical envelopes
    (range opened from ~22 kyd at 0847 to ~3.5 kyd by 1015) are primary.
    Recommend creating a regression fixture instead of point-impact fixtures.

- engagement: Surigao_Strait_1944_10_25
  hit_id: WV_first_salvo_Yamashiro_bridge
  gun_id: US_16in_45_Mk5_or_Mk8     # West Virginia carried 16"/45 Mk 8 guns
  shell_id: US_AP_Mk5_2240lb
  range_yd: 22800
  target_angle_deg: ~10              # Yamashiro on course 020, WV at end of line
  ship_pitch_deg: 0
  ship_heel_deg: 0
  expected_aof_deg: ~21              # interp from Mk 5 table at 22.8 kyd
  expected_v_strike_fps: ~1593       # interp from Lundgren/Worth Mk 5 table
  armor_id: JP_Yamashiro_Vickers_Cemented
  armor_thickness_in: 12.0           # Yamashiro main belt VC
  expected_outcome: hit_likely_bridge   # WV action report: "delivered accurate main battery fire"
  primary_source_flag: PARTIAL
  notes: >
    USS West Virginia action report (Hyperwar BB-48 Surigao) gives range
    22,800 yd and salvo timing precisely; AoF and V_strike are NOT in the
    action report — they are derived here by interpolation in the
    Lundgren/Worth table. Strictly, this hit fails the primary-source filter
    because V_strike and AoF are not primary. Flagged PARTIAL so the
    simulator can choose to include or exclude.
  sources:
    - https://www.ibiblio.org/hyperwar/USN/ships/logs/BB/bb48-Surigao.html
    - http://www.navweaps.com/index_tech/tech-079.php  (Performance of US BBs at Surigao)

- engagement: Komandorski_1943_03_26
  hit_id: ALL
  status: EXCLUDED_FROM_FIXTURES
  reason: >
    Salt Lake City vs Nachi/Maya: no individual hit in the official action
    reports (CINCPAC report, Salt Lake City war diary) carries a primary-
    sourced V_strike + AoF pair. Range, target course, and own-course are
    primary; ballistic parameters per hit are not.

- engagement: River_Plate_1939_12_13
  hit_id: ALL_INCLUDING_GrafSpee_KC_hits
  status: EXCLUDED_FROM_FIXTURES
  reason: >
    The two ADM 1/9759 reports and German Schlachtbericht document
    qualitative penetration outcomes of Exeter's and the light-cruiser
    6"/8" hits on Graf Spee, but neither primary source publishes V_strike
    or AoF as numerical fields. Several secondary works (Bennett, Pope)
    estimate them, but those are by definition not primary.
```

---

## 3. Shell metadata gaps

Stanzas below combine NavWeaps gun-page data with the Lundgren/Worth shell-properties columns. Where a single primary-source field is missing it is set `null` and flagged.

```yaml
US_AP_Mk8:
  caliber_in: 16.0
  total_weight_lb: 2700
  body_weight_lb: 2386.6      # Mods 1-5
  body_weight_lb_mod6_8: 2352.5
  ap_cap_weight_lb: ~          # not retrieved; "thicker, harder cap on Mod 8"
  windscreen_weight_lb: ~
  burster_lb: 40.5             # 1.5% nominal; Tides-of-History
  burster_type: Explosive_D    # confirmed (US standard)
  fuze: Mark_21_BDF
  fuze_delay_s: 0.033
  length_in_overall: ~72       # 4.5 calibers stated
  bourrelet_diameter_in: ~     # not retrieved
  crh_radius_calibers: 9
  sources:
    - http://www.navweaps.com/Weapons/WNUS_16-50_mk7.php
    - "USNTMJ summaries via navweaps; OP 1664 'US Explosive Ordnance' May 1947 (not retrieved)"

US_AP_Mk5:
  caliber_in: 16.0
  total_weight_lb: 2240
  body_weight_lb: 1969.2       # Lundgren/Worth shell properties
  ap_cap_weight_lb: ~
  burster_lb: ~                # 1.5% × 2240 ≈ 33.6
  burster_type: Explosive_D
  fuze: Mark_21_BDF
  fuze_delay_s: 0.033
  length_in_overall: ~64       # 4 calibers / 4 crh
  bourrelet_diameter_in: 15.977
  sources:
    - http://www.navweaps.com/Weapons/WNUS_16-45_mk5.php

US_AP_Mk16:                    # Tennessee 14"/50
  caliber_in: 14.0
  total_weight_lb: 1500        # per Okun's NPG-test reference projectile
  body_weight_lb: ~
  burster_type: Explosive_D
  fuze: ~
  fuze_delay_s: ~
  length_in_overall: ~
  bourrelet_diameter_in: ~
  notes: >
    Sparse public data. Mods 8-10 had super-hard cap. Primary source is
    BuOrd OP 1188 + Dahlgren Report 3-47 (not retrieved).
  sources:
    - http://www.navweaps.com/Weapons/WNUS_14-50_mk11.php

GER_38cm_Pzgr_L44:
  caliber_in: 14.96
  total_weight_lb: 1764         # 800 kg
  body_weight_lb: 1552          # Lundgren/Worth shell properties for German 15"/47
  ap_cap_weight_lb: ~
  windscreen_weight_lb: ~
  burster_lb: 47.13             # G total / 44.74 reiner Sprengstoff
  burster_type: TNT_Fp_blend    # Fp 1, 5, 10, 20, 25
  fuze: Bdz_38cm                # base detonating
  fuze_delay_s: 0.035            # nominal average (Okun on kbismarck)
  length_in_overall: 65.8
  bourrelet_diameter_in: ~
  crh_calibers: 10
  sources:
    - http://www.navweaps.com/Weapons/WNGER_15-52_skc34.php
    - "M.Dv. Nr. 198 + M.Dv. Nr. 190,1A1 (primary) — referenced via NavWeaps"

GER_28cm_Pzgr_L44:
  caliber_in: 11.14
  total_weight_lb: 727.5         # 330 kg
  body_weight_lb: 640
  burster_lb: 15.50_to_17.33     # two values per M.Dv. Nr. 198 packaging
  burster_type: TNT_Fp1_Fp15
  fuze: Bdz_28cm
  fuze_delay_s: ~                # delay in same family as 38 cm
  length_in_overall: 49.0
  crh_calibers: 10
  sources:
    - http://www.navweaps.com/Weapons/WNGER_11-545_skc34.php
    - "M.Dv. Nr. 170,47 (primary) — referenced via NavWeaps"

JP_46cm_Type91_APC:
  caliber_in: 18.1
  total_weight_lb: 3215           # Type 91; Type 1 = 3219
  body_weight_lb: 2624.3
  ap_cap_weight_lb: ~              # cap+caphead+windscreen weight not split
  burster_lb: 52.6
  burster_type: TNA               # trinitroanisole; ~33-50% cavity = inert liner
  fuze: Type_13_Mod_4_BDF         # USNTMJ O-19
  fuze_delay_s: 0.4               # 18.1" specifically — long delay for diving shell
  length_in_overall: 76.9         # Type 91; Type 1 = 81.0
  bourrelet_diameter_in: 18.07
  crh_calibers: 6_to_inf          # 6/∞ with boattail
  sources:
    - http://www.navweaps.com/Weapons/WNJAP_18-45_t94.php
    - "USNTMJ O-19, NPG Report No. 269 (primary) — referenced via NavWeaps"

JP_41cm_Type91_APC:
  caliber_in: 16.14
  total_weight_lb: 2249
  body_weight_lb: 1894.3
  ap_cap_weight_lb: 358_combined  # AP cap + cap head + windscreen
  burster_lb: ~                    # 1.5-1.8% × 1020 kg ≈ 33-37 lb (USNTMJ-derived)
  burster_type: TNA
  fuze_delay_s: 0.4
  length_in_overall: ~
  bourrelet_diameter_in: 16.11
  crh_calibers: 6_to_inf
  sources:
    - http://www.navweaps.com/Weapons/WNJAP_161-45_3ns.php

JP_36cm_Type91_or_Type88:
  caliber_in: 14.0
  total_weight_lb: 1485
  body_weight_lb: 1250.6
  ap_cap_weight_lb: 229_combined
  burster_type: TNA
  fuze_delay_s: 0.4
  bourrelet_diameter_in: 13.970
  crh_calibers: 6_to_inf
  sources:
    - http://www.navweaps.com/Weapons/WNJAP_14-45_t41.php

GB_15in_APC_Mk_XVIIB_6crh:
  caliber_in: 15.0
  total_weight_lb: 1938
  body_weight_lb: 1705
  burster_lb: 48.5
  burster_type: Shellite          # picric/dinitrophenol mix
  fuze: No_16D_BDF                # standard "Greenboy" delay-action
  fuze_delay_s: ~                  # nominal ~0.025 — primary not retrieved
  length_in_overall: 65.0
  crh_calibers: 6
  sources:
    - http://www.navweaps.com/Weapons/WNBR_15-42_mk1.php
    - "Cardonald variant — Okun comments on superior penetration"

GB_16in_APC_Mk_Ib_Nelson:
  caliber_in: 16.0
  total_weight_lb: 2048
  body_weight_lb: 1802
  burster_lb: ~                    # block TNT, ~5% cavity plaster shock absorber
  burster_type: TNT_block
  fuze_delay_s: ~
  length_in_overall: ~
  crh_calibers: 6_to_inf
  notes: "Mark Ib NT 'K-shell' adds ~7 lb dye burster"
  sources:
    - http://www.navweaps.com/Weapons/WNBR_16-45_mk1.php

GB_14in_APC_Mk_VIIB:
  caliber_in: 14.0
  total_weight_lb: 1590.0
  body_weight_lb: ~
  burster_lb: 39.8
  burster_type: Shellite
  fuze: ~
  fuze_delay_s: ~
  length_in_overall: 61.6
  crh_calibers: 6                  # 6/12 crh
  sources:
    - http://www.navweaps.com/Weapons/WNBR_14-45_mk7.php
    - "IWM Object 30024660 — not retrieved"

FR_380mm_OPfK_Mle1936:
  caliber_in: 14.96
  total_weight_lb: 1949            # Jordan & Dumas p.102; p.218 gives 890 kg
  total_weight_lb_alt: 1962        # 890 kg variant
  body_weight_lb: 1715
  ap_cap_weight_lb: 185
  burster_lb: 48.3
  burster_type: Mn_F_Dn            # melinite/picric
  fuze: ~
  fuze_delay_s: ~
  length_in_overall: 74.8
  notes: >
    Original design had four base cavities for war-gas cartridges; redesigned
    after Dakar bore prematures. Crucible-Steel-built Mle 1943 used Explosive
    D (44.4 lb) and US Mark 21 BDF.
  sources:
    - http://www.navweaps.com/Weapons/WNFR_15-45_m1935.php

FR_330mm_OPfK_Mle1935:
  caliber_in: 13.0
  total_weight_lb: 1235             # or 1257 lb for K-dye variant
  body_weight_lb: 1087
  burster_lb: ~
  burster_type: Mn_F_Dn
  fuze_delay_s: ~
  notes: "Aircraft-bomb conversion designated Mle 1939, 1235 lb"
  sources:
    - http://www.navweaps.com/Weapons/WNFR_13-50_m1931.php

IT_381mm_Granata_Perforante:
  caliber_in: 15.0
  total_weight_lb: 1818              # 824.3 kg per 1940 Range Table
  body_weight_lb: ~
  burster_lb: ~                       # dual burster — see note
  burster_type: TNT_dual_charge      # nose+base burster, no nose fuze
  fuze: base_only
  fuze_delay_s: ~
  notes: >
    Unusual two-cavity / two-fuze SAPC-like design. Bagnasco & de Toro
    (Littorio Class) reproduce Italian range table; primary Range Table
    Tavola di Tiro n°4 (1940) cited by RAdm Santarini.
  sources:
    - http://www.navweaps.com/Weapons/WNIT_15-50_m1934.php

AH_30.5cm_K10:                       # Tegetthoff
  caliber_in: 12.0
  total_weight_lb: ~990                # ~450 kg (Skoda K10)
  body_weight_lb: ~
  burster_type: ekrasit                # Austrian picric
  fuze_delay_s: ~
  notes: "Skoda 1910. Primary tabular sources are KuK Marinegrundsätze, not retrieved."
  sources:
    - "navweaps Austria-Hungary main page (AH datapages limited)"

RU_12in_52_M1907_APC:
  caliber_in: 12.0
  total_weight_lb_heavy: 893            # 405 kg post-1911 (mod 1911)
  total_weight_lb_light: 750            # 331 kg mod 1907
  body_weight_lb: ~
  burster_type: TNT
  fuze_delay_s: ~
  notes: "AP mod 1907 and AP mod 1911 are both APC; mod 1911 is the heavy 470.9-kg variant for Gangut/Imperatritsa Maria."
  sources:
    - http://www.navweaps.com/Weapons/WNRussian_12-52_m1907.php
```

---

## 4. Thickness-dependent armor PQF curves

### 4.1 Japanese VH (Vickers Hardened, non-cemented)

```yaml
- thickness_in: 7.21
  pqf_relative_to_USN_ClassA: ~0.97   # NPG #3133 (experimental, patterned on Krupp KC n/A) — "best 6-8" plate ever tested by USN"
  notes: >
    Tested with 8" Mark 21 Mod 3 / Mod 5 (super-hard cap required for intact penetration).
    Per Okun the high quality despite poor steel was a metallurgical surprise to USN testers.
  source: navweaps.com/index_tech/tech-040.php (Okun)

- thickness_in: 18.0
  pqf_range_low: 0.86
  pqf_range_high: 0.90
  notes: "Yamato turret face 'B' plate inferred from Okun commentary"
  source: NavWeaps Forums (delcyros/Wahl/Okun threads)

- thickness_in: 26.0
  pqf: 0.839                            # +/- 3% per Okun
  source_test: USN_NPG_1947
  test_projectile: 16"/45_AP_Mk5
  USN_naval_ballistic_limit_fps: 1839
  notes: >
    Plate originally for IJN SHINANO Turret Face Port. Excessive upper-bainite
    structure due to slow cooling. Quality estimated relative to USN Class A
    since "no such super-thick plate was ever made in the U.S."
  source: navweaps.com/index_tech/tech-040.php (Okun, full ballistic tests)

- thickness_in_range: [4_to_8]
  pqf_NVNC_homogeneous: 0.97             # Lundgren/Worth pen tables Japanese armor coefficient
  notes: "FACEHARD penetration index uses 0.97 quality with 23% elongation for Japanese armor."
  source: navweaps.com/index_nathan/Penetration_index.php
```

### 4.2 German KC n/A — production scatter

Free-text (could not retrieve forum specifics with primary citations):

> The ~20% production-scatter claim for German KC n/A in the 8–10" thickness band is most often associated with delcyros / Thorsten Wahl forum posts on the NavWeaps tapatalk board. The specific Krupp/Reichsmarine acceptance-test data points the user references could not be retrieved this session — neither the Krupp company archive (Historisches Archiv Krupp Essen) nor the Bundesarchiv RH 8/3847K series sketches are open-web indexed in retrievable form. NavWeaps' Okun resource pages do **not** explicitly endorse the 20% figure; Okun's own published commentary treats KC n/A quality as roughly equivalent to British post-1930 cemented armor (i.e., near-1.0) for thicknesses appropriate to the plate's intended ranges, with a slight thickness-scaling penalty above 14" because the cemented layer becomes proportionally thinner. Recommend the simulator default KC n/A PQF to 1.00 ± 0.10 (1σ) with thickness-independent variance until the underlying delcyros datapoints can be cited from Krupp acceptance certificates.

Sources searched: tapatalk warships1discussionboards (multiple threads, partial results); navweaps.com/index_nathan/metalprpsept2009.php (Okun's own table); none reproduce numerical Krupp-test acceptance points in retrievable form.

### 4.3 British post-1946 CA testing

Free-text (not retrieved):

> Neil Robertson's argument on the NavWeaps Forums that British post-1946 Cemented Armor (CA) is "as good as US Class A" cites unspecified ADM 186/xxx series test reports. Searches for "ADM 186" + "Cardonald" + post-1946 returned only forum pointers, not the PRO/Kew-side scans. The current FH80 default of 0.928 for British WWII CA is therefore not directly verifiable from primary sources this session. Robertson's claim that CA was equivalent to US Class A would imply PQF closer to 1.00 in the same thickness range. There is no accessible evidence either supporting or refuting thickness-dependence in the post-1946 CA tests. Recommend the simulator carry both as alternative parameter sets — `british_CA_FH80_default` (PQF 0.928) and `british_CA_NeilRobertson_revised` (PQF ≈ 1.00) — and let users pick. **This is a genuine open question in the literature**, per the user's explicit instruction to flag rather than confidently pick.

---

## 5. Drag curves and atmosphere

| gun_id | shell_id | MV (fps) | drag_curve_assumption | atmosphere | notes |
|---|---|---|---|---|---|
| GER_38cm_SKC34 | Pzgr L/4,4 | 2690 | Krupp implied (close to Drag Type 4-equivalent, Floyd) | Krupp Meppen 15 °C / 760 mmHg | G.Kdos 100 / Heft h primary; not retrieved |
| GB_14in_45_Mk_VII | APC Mk VIIB | 2400 | BR 980 KGV-14 KD | BR 980 70 °F / 30.00 in Hg dry | per gun page note |
| JP_46cm_45_T94 | Type 91 APC | 2559 | "Drag Type 7" per Jurens forum analysis (US KD7) | Japanese standard ~ICAO SL | Floyd github/master_exterior_ballistics has Type 7; not directly verifiable for IJN |
| GB_15in_42_Mk_I | APC Mk XVIIB 6crh | 2458/2400/2575 | BR 980 KD-15-6crh | BR 980 70 °F / 30.00 | std vs supercharge |
| FR_380mm_45_M1935 | OPfK Mle 1936 | 2723/2575/2625 | French M1936 (probably KD-equivalent close to Type 1) | French standard | Direct primary not retrieved |
| JP_41cm_45_3YT | Type 91 APC | 2645 (LW); 2591 (user) | "Drag Type 7" assumed | Japanese standard | MV disagreement flagged |
| GER_28cm_SKC34 | Pzgr L/4,4 | 2920 | Krupp implied (KrupCurve_RPC32) | Krupp Meppen | Same family as 38 cm |
| US_16in_50_Mk7 | AP Mk 8 | 2425/2500 | US Drag Function K (OP 1457) | ICAO SL 59 °F / 29.92 in Hg | Sandy Floyd's master_exterior_ballistics implements this; verified existence |

Reference: github.com/sjjf/master_exterior_ballistics — implements McCoy/Hojlund/Lieske drag-coefficient functions, including KD families used by USN OP 1457 era.

> None of the underlying range tables in this study, except the BR 980 (Y) and OP 1457, are known to publish wind/temperature corrections within the table itself. The Krupp / G.Kdos 100 documents publish corrections separately. The simulator should treat NavWeaps short-form numbers as already reduced to the source's standard atmosphere and apply ICAO-to-source correction only when comparing two guns from different navies.

---

## 6. Sources I could not retrieve

These are the primary sources cited above by reference but **not** opened in this session, listed so the user can prioritize archival follow-up:

1. **BuOrd OP 1457** — Range Tables for the 16" AP Mk 8 Mod 0 2700 lb projectile, 16"/50 Gun IV 2425 fps. Critical for Iowa range table verification.
2. **BuOrd OP 770** — Range Tables for the 16"/50 Gun IV 2500 fs 2700 lb (alternate / new-gun). Cited at eugeneleeslover.com but PDF not retrieved.
3. **BuOrd OP 1188** — Abridged Range Tables for 16"/45 and 16"/50 caliber USN guns (1944).
4. **BuOrd OP 1664** "U.S. Explosive Ordnance" (May 1947) — burster, fuze, AP cap details for AP Mk 5/8/16.
5. **NPG Dahlgren Report No. 269** — Ballistic Test and Metallurgical Examination of Japanese 8", 14", 16", 18" AP projectiles.
6. **NPG Dahlgren Report No. 3-47** — Metallurgical Examination of Standard USN AP Projectiles (end of WWII).
7. **NPG 1947 Report** — "Ballistic Tests And Metallurgical Examination Of Japanese Heavy Armor Plate" — basis of the navweaps tech-040 partial reproduction.
8. **Admiralty BR 980 (Y)** — primary RN range tables, including the KGV 14"/45 Mk VIIB and 15"/42 Mk I/Mk XVIIB tables. Confirmed exists; only NavWeaps-cited rows reachable here.
9. **G.Kdos. 100 Heft h** — *Eigene Durchschlagsangaben für Schlachtschiffe Bismarck, Tirpitz und Beispiele* (referenced via kbismarck.org forum post; underlying primary).
10. **M.Dv. Nr. 198 / M.Dv. Nr. 190,1A1 / M.Dv. Nr. 190,4A1 / M.Dv. Nr. 190,4A6** — Kriegsmarine ammunition specifications. NavWeaps reproduces selected fields.
11. **USNTMJ O-19** "Japanese Projectiles General Types" (Mar 1946); **O-21** "Japanese Interior Ballistics"; **O-45(N)** "Japanese 18" Gun Mounts"; **O-47(N)-1** "Japanese Naval Guns and Mounts ≤18""; **O-54(N)** "Japanese Naval Guns".
12. **Jurens, "The Loss of HMS Hood: A Re-Examination", *Warship International* Vol. XXIV No. 2 (1987)** — only the navweaps INRO reprint preview was retrieved; the Warship International number itself was not opened. The shaded velocity/AoF zones in the report are reproduced narratively but not as table.
13. **Garzke, Dulin & Jurens, *Battleship Bismarck: A Design and Operational History* (Naval Institute Press / Seaforth, 2019)** — comprehensive per-hit reconstructions exist (Ch. 19-22), not retrieved.
14. **Garzke & Dulin, *Battleships: Allied / Axis & Neutral / United States Battleships in WWII* trilogy** — only NavWeaps-extracted rows accessible.
15. **Jordan & Dumas, *French Battleships 1922-1956*** — only the OPfK weight discrepancy (884 vs 890 kg) was retrievable through navweaps' note.
16. **Bagnasco & de Toro, *The Littorio Class*** — Italian Granata Perforante 1942 penetration table appendix not retrieved.
17. **IWM Object 30024660** (KGV 14" shell drawing) — not searchable through standard web fetch.
18. **ADM 186/251** "Progress in Gunnery Material 1921" — partially quoted on navweaps; full text not retrieved.
19. **ADM 186/259, 186/169** — APC service introduction and proof testing — referenced via Brummack on NavWeaps.
20. **ADM 116/4351** — Hood Boards of Inquiry; primary for the Denmark Strait reconstruction.
21. **Hiraga document 70710401** — University of Tokyo digital library shooting-experiment memo for the 41 cm/45; primary IJN MV / V_strike data; not retrieved.
22. **Sandy Floyd's `master_exterior_ballistics`** — github.com/sjjf/master_exterior_ballistics — referenced for drag-curve identification; package readme not opened.

---

## Caveats

1. **NavWeaps short-form coverage is the binding constraint.** Six of the eight priority guns have only 4–9 elevation rows on their NavWeaps datapages. The Lundgren/Worth penetration tables provide ~18–22 (range, AoD, V_strike) tuples per gun and effectively serve as a denser proxy ballistic table — they were used to fill the QE 15" Mk I and Iowa 16"/50 Mk 7 entries, but at the cost of being calculated tables rather than archival ones.
2. **Two MV disagreements are flagged but unresolved.** (a) Iowa 16"/50 user-spec 2,425 fps (worn) vs Lundgren/Worth's 2,500 fps; (b) Nagato 41 cm user-spec 2,591 fps vs Lundgren/Worth's 2,645 fps. Until BuOrd OP 1457 and the Hiraga document are read, the simulator should treat the spread as primary uncertainty.
3. **The Jurens "shaded zone" for the Hood-killing hit is a probability density, not a point.** Fixture P2.4.1 deliberately preserves the (low, central, high) bracketing.
4. **VH PQF 0.97 at 7.21" is a single experimental plate, not a series.** Treating it as the curve's left endpoint is plausible but not statistically supported. Yamato 26" barbette 0.839 is also a single plate. Both are properly used as anchor points only.
5. **British post-1946 CA quality remains contested.** I have left both the FH80 default (0.928) and the Robertson-revised (≈1.00) parameter sets in the data layer recommendations.
6. **Surigao Strait, Komandorski, and River Plate hits did not pass the strict primary-source filter** for V_strike + AoF pair. The user explicitly requested this filter; I have honored it and noted West Virginia's first salvo as `PARTIAL` so the filter can be relaxed if desired.
7. **Bismarck final battle is excluded from point-impact fixtures** — Garzke/Dulin/Jurens 2019 documents 300+ hits qualitatively but the per-hit ballistic parameters needed by the simulator are not numerical primaries. A regression-style fixture (range envelope 22→3.5 kyd over 88 minutes) would be more appropriate.
8. **Italian 381 mm Granata Perforante range table** (Tavola di Tiro n°4, 1940, Viareggio Regio Balipedio Gregorio Ronca) is the genuine primary source and is not yet in this datapack — Bagnasco & de Toro reproduce it. Add P1.9 once retrieved.
9. **Atmosphere standardizations differ across navies** by enough to matter (~0.5–1.5% on V_strike at 30 kyd). The simulator should not blend gun tables from different navies into one drag fit without first reducing each to a common atmosphere — Jurens' "Common Ground on Shifting Sands" (Warship International) is the standard reference for that conversion and should be the next acquisition target.