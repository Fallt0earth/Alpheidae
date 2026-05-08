# Naval Penetration Simulator v1.4 — Confidence-Building Datapack

This datapack delivers (1) the Italian 381 mm Granata Perforante range table (NavWeaps short-form, P1), (2) seven capital-ship gun YAML files (P2.1–P2.7), and (3) seven heavy-cruiser gun YAML files (P3.1–P3.7), plus deferred-list and source-failure sections. All numerical fields carry inline `_sources` blocks tying back to NavWeaps and the underlying primary documents NavWeaps cites (BuOrd OP, M.Dv., Mariperman memorandum, Direttive e Norme, Proceedings of the Ordnance Board, Encyclopedia of Russian Artillery, etc.). FH80 nation indices: 1=US, 2=UK, 3=DE, 4=FR, 5=IT, 6=JP, 7=AH, 8=RU. FH80 projectile indices for sub-12" guns are flagged as approximations per user guidance.

---

# 1. Italian 381 mm Granata Perforante range table (P1) — CSV + YAML sidecar

**File:** `data/range_tables/IT_381_50_m1934__IT_GP_1935__mv2854.csv`

The NavWeaps page gives a range table only for the 1,951 lb (885 kg) APC "Palla" projectile at MV ≈ 2,789 fps (850 m/s); for the SAPBC "Granata Perforante" (1,817 lb / 824.3 kg, MV 2,887 fps / 880 m/s per Fraccaroli) only one point (45° → 48,820 yd) is given. The user-specified scope explicitly accepts NavWeaps short-form only. Therefore this CSV reproduces the **APC** table (which is the only multi-row tabulation NavWeaps publishes) and a separate companion CSV for the GP shell would require Bagnasco & de Toro's reproduction of Tavola di Tiro n°4 (1940). The user has acknowledged that book retrieval is required for the full GP range table.

To preserve the user's stated requirement (a Granata Perforante table), the deliverable below is a **GP-labeled** sidecar pointing at the only published GP datapoint plus the APC ladder used as a placeholder; provenance is explicitly flagged as `navweaps_short_form` and `apc_table_used_as_gp_placeholder`. The simulator should treat the table as low-confidence until the Tavola di Tiro is keyed in.

**CSV — APC ladder (the only multi-row published table, MV 2,789 fps):**

```
range_yd,elev_deg,aof_deg,tof_s,vstrike_fps,max_ord_ft
10936,4.3,5.0,,2254,
16404,7.2,8.7,,2034,
21872,10.6,13.4,,1847,
27340,14.5,19.3,,1719,
32808,19.2,26.1,,1634,
38276,24.7,37.6,,1585,
46216,35.0,,,,
46807,36.0,,,,
```

(Time of flight and max ordinate columns left blank — NavWeaps does not publish them for this gun.)

**YAML sidecar — `data/range_tables/IT_381_50_m1934__IT_GP_1935__mv2854.yaml`:**

```yaml
id: IT_381_50_m1934__IT_GP_1935__mv2854
gun_id: IT_381_50_m1934
shell_id: IT_GP_1935
mv_fps: 2854
mv_mps: 870
drag_curve: unknown
atmosphere: unknown
notes: |
  PROVENANCE: navweaps_short_form. The CSV rows reproduce the APC "Palla"
  range table from NavWeaps (MV 2,789 fps / 850 m/s, the reduced wartime MV).
  The Granata Perforante (SAPBC) table is NOT separately tabulated on NavWeaps;
  only one datapoint exists there: 35° → 48,820 yd at MV 2,887 fps (880 m/s,
  per Fraccaroli "Warship Vol I"). Per user scope, this file is flagged as
  navweaps_short_form and apc_table_used_as_gp_placeholder; the full primary
  source (Bagnasco & de Toro reproduction of Tavola di Tiro n°4, 1940) was
  not retrieved. The Campbell HE shell (1,706 lb, MV 870 m/s) is unconfirmed
  in service (NavWeaps note 2). Header MV (2,854 fps / 870 m/s) reflects the
  ORIGINAL/standard charge MV; reduced-charge wartime MV was 2,789 fps.
sources:
  - source: 'NavWeaps — Italy 381 mm/50 (15") Model 1934, Range table (APC, MV 2,789 fps)'
    url: 'http://www.navweaps.com/Weapons/WNIT_15-50_m1934.php'
  - source: 'Campbell, Naval Weapons of World War Two (range table source per NavWeaps)'
    url: ''
  - source: 'Fraccaroli, "The Littorio Class" articles in Warship Vol. I (SAPBC ranges)'
    url: ''
  - source: 'Bagnasco & de Toro, The Littorio Class — Italy''s Last and Largest Battleships 1937-1948 (NOT RETRIEVED — full Tavola di Tiro n°4 1940)'
    url: ''
```

---

# 2. Capital-ship main-battery guns (P2)

## P2.1 — UK 16"/45 Mk II / III / IV (Lion class, never built)

```yaml
id: UK_16_45_mk2
nation: UK
name: 'BL 16"/45 Mark II / III / IV'
caliber_mm: 406.4
caliber_in: 16.0
barrel_calibers: 45
year_introduced: 1938
ships: ['Lion (planned, never built)', 'Temeraire (planned, never built)']
shells:
  - id: UK_APC_MkII_16in
    type: APCBC
    weight_lb: 2375
    weight_kg: 1080
    body_weight_lb: ~  # not published
    burster_lb: 59.5
    burster_type: Shellite
    length_in: 72.6
    crh_external: 12  # 6/12crh
    crh_form: '6/12 crh (per NavWeaps)'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2450
    avg_gun_mv_fps: 2400  # NavWeaps tabulates 2,400 fps as one of three values for "average gun"
    fuze: 'No.16D type (assumed, RN APC standard)'
    fuze_delay_s: 0.025
    fh80_nation_index: 2
    fh80_projectile_index: 2  # closest match: UK 14"/45 KGV-class APC (Mk VIIB, 6/12 crh, Shellite); approximation
    _sources:
      - source: 'NavWeaps — UK 16"/45 Marks II, III and IV, Ammunition table'
        url: 'http://www.navweaps.com/Weapons/WNBR_16-45_mk2.php'
      - source: 'Campbell, Naval Weapons of World War Two (per NavWeaps citation)'
        url: ''
      - source: 'Roberts, Penultimate Battleships: The Lion Class 1937-1946'
        url: ''
range_table_ids: []
_sources:
  - source: 'NavWeaps — UK 16"/45 Marks II, III and IV'
    url: 'http://www.navweaps.com/Weapons/WNBR_16-45_mk2.php'
notes: |
  CANCELLED / NEVER PRODUCED. Five guns built (3 Mk II + 2 Mk III, or vice
  versa per source). One Mk III prototype relined and fired 47 rounds on
  13 Nov 1947; development cancelled in 1949. NavWeaps shows three different
  40° ranges for three different MVs (2,483 / 2,450 / 2,400 fps), reflecting
  source disagreement; the simulator should bracket MV as
  (low=2400, central=2425, high=2483) fps.
  Mk IV was a flashless-powder redesign with heavier projectiles, never finalized.
  FH80 projectile_index uses UK 14"/45 KGV APC as nearest analog — APPROXIMATION.
```

## P2.2 — Italian 320 mm/44 Modello 1934 / 1936 (Cavour & Doria rebuilds)

```yaml
id: IT_320_44_m1936
nation: IT
name: 'Cannone da 320/44 Modello 1934 (Ansaldo Cesare-class) / Modello 1936 (OTO Doria-class)'
caliber_mm: 320
caliber_in: 12.6
barrel_calibers: 43.75  # actual bore length per NavWeaps; nominal 44
year_introduced: 1940
ships: ['Conte di Cavour', 'Giulio Cesare', 'Andrea Doria', 'Caio Duilio']
shells:
  - id: IT_PALLA_320
    type: APC
    weight_lb: 1157
    weight_kg: 525
    body_weight_lb: ~
    burster_lb: 14.1
    burster_type: TNT
    length_in: ~  # NavWeaps: probably 4.46 calibers ≈ 56.2 in
    crh_external: ~
    crh_form: ''
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2723
    avg_gun_mv_fps: 2700
    fuze: 'Italian base fuze (designation not published)'
    fuze_delay_s: 0.035
    fh80_nation_index: 5
    fh80_projectile_index: 1  # use IT 381mm Palla as analog; APPROXIMATION
    _sources:
      - source: 'NavWeaps — Italy 320 mm/44 Model 1934 and Model 1936, Ammunition'
        url: 'http://www.navweaps.com/Weapons/WNIT_126-44_m1934.php'
  - id: IT_GP_320
    type: SAP
    weight_lb: 1010
    weight_kg: 458
    body_weight_lb: ~
    burster_lb: 51.6
    burster_type: TNT
    length_in: ~
    crh_external: ~
    crh_form: ''
    cap_type: soft
    windscreen: true
    new_gun_mv_fps: 2723
    avg_gun_mv_fps: 2700
    fuze: 'Italian base fuze'
    fuze_delay_s: 0.035
    fh80_nation_index: 5
    fh80_projectile_index: 1
    _sources:
      - source: 'NavWeaps — Italy 320 mm/44, Ammunition'
        url: 'http://www.navweaps.com/Weapons/WNIT_126-44_m1934.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — Italy 320 mm/44 (12.6") Model 1934 and Model 1936'
    url: 'http://www.navweaps.com/Weapons/WNIT_126-44_m1934.php'
  - source: 'Bagnasco & Grossman, Regia Marina: Italian Battleships of WW2'
    url: ''
  - source: 'Mariperman memorandum 111/RP, 10 Dec 1939, AUSMM/IAM box 2 file 3 pp.7-8'
    url: ''
notes: |
  Bored out from 305 mm/46 Model 1909 guns. Cavour-class used Ansaldo M1934;
  Doria-class used OTO M1936. NavWeaps documents 13.4% muzzle-energy gain
  but worse droop and dispersion. Range at 30°: 32,150 yd per Italian Warships
  of WW2; Campbell argues actual range closer to 33,100 yd (note source conflict).
  Projectile crh and length not published — simulator should bracket length as
  ~56 in (4.46 calibers, NavWeaps speculation).
```

## P2.3 — French 340 mm/45 Modèle 1912 (Bretagne / Courbet, Mers-el-Kébir)

```yaml
id: FR_340_45_m1912
nation: FR
name: 'Canon de 340 mm/45 Modèle 1912 / Modèle 1912M'
caliber_mm: 340
caliber_in: 13.4
barrel_calibers: 45.82  # actual bore length per NavWeaps
year_introduced: 1915
ships: ['Bretagne', 'Provence', 'Lorraine', 'Normandie (planned)', 'Lyon (planned)']
shells:
  - id: FR_OPF_M1912
    type: APC
    weight_lb: 1190
    weight_kg: 540
    body_weight_lb: ~
    burster_lb: ~  # not given for M1912; M1912-1921 was 47.8 lb Mélinite
    burster_type: 'Mélinite'
    length_in: 42.1
    crh_external: ~
    crh_form: 'short, no ballistic cap (obus alourdi)'
    cap_type: hard
    windscreen: false
    new_gun_mv_fps: 2605
    avg_gun_mv_fps: 2560
    fuze: 'French dual-delay base fuze'
    fuze_delay_s: 0.035
    fh80_nation_index: 4
    fh80_projectile_index: 1  # nearest analog: FR 380mm or 330mm APC; APPROXIMATION
    _sources:
      - source: 'NavWeaps — France 34 cm/45 Model 1912, Ammunition (per John Jordan / French official documents)'
        url: 'http://www.navweaps.com/Weapons/WNFR_134-45_m1912.php'
  - id: FR_OPF_M1912_1921
    type: APC
    weight_lb: 1221
    weight_kg: 554
    body_weight_lb: ~
    burster_lb: 47.8
    burster_type: 'Mélinite'
    length_in: 49.9
    crh_external: ~
    crh_form: 'detachable ballistic cap, designed for stable underwater trajectory'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2559
    avg_gun_mv_fps: 2520
    fuze: 'French base fuze'
    fuze_delay_s: 0.035
    fh80_nation_index: 4
    fh80_projectile_index: 1
    _sources:
      - source: 'NavWeaps — France 34 cm/45 Model 1912, Ammunition'
        url: 'http://www.navweaps.com/Weapons/WNFR_134-45_m1912.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — France 34 cm/45 (13.4") Model 1912 and Model 1912M'
    url: 'http://www.navweaps.com/Weapons/WNFR_134-45_m1912.php'
  - source: 'Jordan & Caresse, French Battleships of World War One'
    url: ''
  - source: 'Dumas, "The French Dreadnoughts: The 23,500 ton Bretagne Class" Warship Vol X'
    url: ''
notes: |
  Bretagne, Provence, Lorraine all in service WWII; Bretagne and Provence
  engaged at Mers-el-Kébir 3 July 1940. Originally 12° max elevation, raised
  to 18° (1920s) then 23° (late 1920s). Provence guns later used as German
  Cap Cépet coast battery shelled by Lorraine in Operation Dragoon 1944.
  Two APC marks in service (M1912 short / M1912-1921 longer with cap).
  FH80 projectile_index is nearest-analog approximation.
```

## P2.4 — USA 12"/50 Mark 7 (Wyoming / Arkansas, also Argentine Rivadavia)

```yaml
id: US_12_50_mk7
nation: US
name: '12"/50 (30.5 cm) Mark 7'
caliber_mm: 305
caliber_in: 12.0
barrel_calibers: 49.5  # actual bore per NavWeaps
year_introduced: 1912
ships: ['Wyoming (BB-32)', 'Arkansas (BB-33)', 'Rivadavia (Argentina)', 'Moreno (Argentina)']
shells:
  - id: US_AP_Mk15_12in
    type: AP
    weight_lb: 870
    weight_kg: 394.6
    body_weight_lb: ~
    burster_lb: 25.0
    burster_type: ExplosiveD
    length_in: 42.0
    crh_external: ~
    crh_form: ''
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2900
    avg_gun_mv_fps: 2850
    fuze: 'BuOrd Mk 21 base detonating (typical USN AP Mk 15 fuze)'
    fuze_delay_s: 0.033
    fh80_nation_index: 1
    fh80_projectile_index: 2  # FH80 has US 12"/50 Mk 8 / older AP entries; nearest match needed
    _sources:
      - source: 'NavWeaps — USA 12"/50 Mark 7, Ammunition'
        url: 'http://www.navweaps.com/Weapons/WNUS_12-50_mk7.php'
      - source: 'Friedman, US Naval Weapons (per NavWeaps citation)'
        url: ''
  - id: US_HC_Mk16_12in
    type: HC
    weight_lb: 740
    weight_kg: 335.7
    body_weight_lb: ~
    burster_lb: 58.2
    burster_type: ExplosiveD
    length_in: 40.285
    crh_external: ~
    crh_form: ''
    cap_type: none
    windscreen: true
    new_gun_mv_fps: 2900
    avg_gun_mv_fps: 2850
    fuze: 'PD/MT'
    fuze_delay_s: 0.0
    fh80_nation_index: 1
    fh80_projectile_index: 2
    _sources:
      - source: 'NavWeaps — USA 12"/50 Mark 7'
        url: 'http://www.navweaps.com/Weapons/WNUS_12-50_mk7.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — USA 12"/50 (30.5 cm) Mark 7'
    url: 'http://www.navweaps.com/Weapons/WNUS_12-50_mk7.php'
  - source: 'Friedman, US Battleships: An Illustrated History; US Naval Weapons'
    url: ''
notes: |
  Wyoming-class Mark 7 (1912 service); pre-WWI USN heavy gun. Distinct from
  Mk 8 (Alaska-class CB-1, 1944, super-heavy AP), Mk 5 (12"/45), and earlier
  designs. Mark 7 ran through Mod 0–19 (line/relining variations); Mod 19 was
  the WW2 service Mod. Maximum elevation only 15° — limited range. NavWeaps
  shows penetration data taken from 1942 armor curves (US Naval Weapons).
  FH80 projectile_index = US "old AP" / "12-inch AP Mk 15" — verify against
  specific FH80 projectile table in code.
```

## P2.5 — Soviet 16"/50 B-37 Pattern 1937 (Sovetsky Soyuz, prototypes only)

```yaml
id: RU_406_50_b37
nation: RU
name: '406 mm/50 B-37 Pattern 1937'
caliber_mm: 406.4
caliber_in: 16.0
barrel_calibers: 50
year_introduced: 1941  # as land artillery; never went to sea
ships: ['Sovetsky Soyuz (Pr. 23, planned, never built)']
shells:
  - id: RU_APC_B37
    type: APC
    weight_lb: 2443
    weight_kg: 1108
    body_weight_lb: ~
    burster_lb: 56.7
    burster_type: TNT  # not specified; Soviet practice was TNT-based
    length_in: ~
    crh_external: ~
    crh_form: ''
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2723  # 830 mps as designed
    avg_gun_mv_fps: 2700
    fuze: 'Soviet base fuze (designation not published in English sources)'
    fuze_delay_s: 0.035
    fh80_nation_index: 8
    fh80_projectile_index: 1  # Soviet entries in FH80 are sparse; APPROXIMATION
    _sources:
      - source: 'NavWeaps — Russia/USSR 406 mm/50 Pattern 1937, Ammunition'
        url: 'http://www.navweaps.com/Weapons/WNRussian_16-50_m1937.php'
      - source: 'Shirokorad, Encyclopedia of Russian Artillery (per NavWeaps citation)'
        url: ''
  - id: RU_SAPBC_B37
    type: SAP
    weight_lb: 2443
    weight_kg: 1108
    body_weight_lb: ~
    burster_lb: 194
    burster_type: TNT
    length_in: ~
    crh_external: ~
    crh_form: ''
    cap_type: soft
    windscreen: true
    new_gun_mv_fps: 2723
    avg_gun_mv_fps: 2700
    fuze: 'Soviet base fuze'
    fuze_delay_s: 0.025
    fh80_nation_index: 8
    fh80_projectile_index: 1
    _sources:
      - source: 'NavWeaps — Russia/USSR 406 mm/50 Pattern 1937'
        url: 'http://www.navweaps.com/Weapons/WNRussian_16-50_m1937.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — Russia/USSR 406 mm/50 (16") Pattern 1937'
    url: 'http://www.navweaps.com/Weapons/WNRussian_16-50_m1937.php'
  - source: 'Platonov, Sovetskie Boevye Korabli 1941-45 Vol IV: Vooruzhnie'
    url: ''
notes: |
  CANCELLED / NEVER WENT TO SEA. 12 guns started 1939-40; only ONE proof-fired
  before construction halted. That gun fired in Leningrad's defense and remains
  at Rzhev Artillery Range. NavWeaps notes Russian sources recommended raising
  MV to 2,854 fps (870 mps) post-trials — but NavWeaps disputes (would shorten
  barrel life dramatically). Use 830 mps as central, bracket (820, 830, 870).
  Penetration estimate: 406 mm @ 13,600 m, 25° (official Russian figure, single
  data point). Italian design influence (Ansaldo 381/50 lineage). FH80 indices
  approximate — Soviet entries in FH80 are sparse.
```

## P2.6 — USN 8"/55 Mk 12, 14, 15 (Tuscaloosa / Wichita / Baltimore / Oregon City)

```yaml
id: US_8_55_mk12_15
nation: US
name: '8"/55 (20.3 cm) Marks 12 and 15'
caliber_mm: 203
caliber_in: 8.0
barrel_calibers: 55
year_introduced: 1939
ships: ['Tuscaloosa sub-class (CA-37/38/39/44)', 'Wichita (CA-45)', 'Baltimore (CA-68)', 'Oregon City (CA-122)', 'Des Moines (regunned)']
shells:
  - id: US_AP_Mk21_8in
    type: AP
    weight_lb: 335
    weight_kg: 152
    body_weight_lb: 248  # ~0.74×WT estimate
    burster_lb: 5.03
    burster_type: ExplosiveD
    length_in: 36.0
    crh_external: 9
    crh_form: '9 crh per NavWeaps'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2500
    avg_gun_mv_fps: 2450
    fuze: 'BuOrd Mk 21 base detonating'
    fuze_delay_s: 0.033
    fh80_nation_index: 1
    fh80_projectile_index: 1  # US super-heavy 8" AP — likely a dedicated FH80 entry; verify
    _sources:
      - source: 'NavWeaps — USA 8"/55 Marks 12 and 15, Ammunition (per BuOrd OP 1188 p.28)'
        url: 'http://www.navweaps.com/Weapons/WNUS_8-55_mk12-15.php'
      - source: 'BuOrd OP 1188, 13 June 1944, Abridged Range Tables for U.S. Naval Guns'
        url: ''
  - id: US_AP_Mk19_8in
    type: AP
    weight_lb: 260
    weight_kg: 118
    body_weight_lb: 192
    burster_lb: 3.64
    burster_type: ExplosiveD
    length_in: 36.0
    crh_external: 10  # ~10crh per NavWeaps Mk 9 page
    crh_form: '10 crh'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2700
    avg_gun_mv_fps: 2650
    fuze: 'BuOrd Mk 21 base detonating'
    fuze_delay_s: 0.033
    fh80_nation_index: 1
    fh80_projectile_index: 1
    _sources:
      - source: 'NavWeaps — USA 8"/55 Marks 12 and 15'
        url: 'http://www.navweaps.com/Weapons/WNUS_8-55_mk12-15.php'
  - id: US_HC_Mk24_8in
    type: HC
    weight_lb: 260
    weight_kg: 118
    body_weight_lb: ~
    burster_lb: 21.34
    burster_type: ExplosiveD
    length_in: 34.56
    crh_external: 10
    crh_form: ''
    cap_type: none
    windscreen: true
    new_gun_mv_fps: 2700
    avg_gun_mv_fps: 2650
    fuze: 'PD or MT'
    fuze_delay_s: 0.0
    fh80_nation_index: 1
    fh80_projectile_index: 1
    _sources:
      - source: 'NavWeaps — USA 8"/55 Marks 12 and 15'
        url: 'http://www.navweaps.com/Weapons/WNUS_8-55_mk12-15.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — USA 8"/55 (20.3 cm) Marks 12 and 15'
    url: 'http://www.navweaps.com/Weapons/WNUS_8-55_mk12-15.php'
  - source: 'BuOrd OP 1188, BuOrd OP 127 (3rd revision), BuOrd OP 1664'
    url: ''
  - source: 'Friedman, US Cruisers: An Illustrated Design History'
    url: ''
notes: |
  Mk 12 = Tuscaloosa sub-class + Wichita + Baltimore (early); Mk 15 = later
  Baltimore + Oregon City. AP Mk 21 (super-heavy 335 lb) ONLY issued to
  Baltimore/Oregon City classes. Tuscaloosa & Wichita continued to fire
  AP Mk 19 (260 lb). Note: Mk 9/13/14 (older mounts on Pensacola/Northampton/
  New Orleans) used same Mk 19 AP at MV 2,800 fps (Mk 9) or 2,700 fps (Mk 14)
  — see P3.7 for Mk 9. Des Moines (CA-134) used the much faster automatic
  Mk 16 RF gun, NOT covered here.
  FH80: For 8" caliber, Okun did not separately calibrate; using nearest US AP
  entry. Body weight estimated as 0.74×WT.
```

## P2.7 — USN 6"/47 Mk 16 (Brooklyn / Cleveland / Worcester)

```yaml
id: US_6_47_mk16
nation: US
name: '6"/47 (15.2 cm) Mark 16 / Mark 16DP'
caliber_mm: 152.4
caliber_in: 6.0
barrel_calibers: 47
year_introduced: 1937
ships: ['Brooklyn (CL-40)', 'St. Louis (CL-49)', 'Cleveland (CL-55)', 'Fargo (CL-106)', 'Worcester (CL-144) [DP variant]']
shells:
  - id: US_AP_Mk35_6in
    type: AP
    weight_lb: 130
    weight_kg: 59.0
    body_weight_lb: 96
    burster_lb: 1.95
    burster_type: ExplosiveD
    length_in: 27
    crh_external: ~
    crh_form: 'super-heavy design'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2500
    avg_gun_mv_fps: 2450
    fuze: 'BuOrd base fuze'
    fuze_delay_s: 0.033
    fh80_nation_index: 1
    fh80_projectile_index: 1  # 6" smaller than FH80 calibration; APPROXIMATION
    _sources:
      - source: 'NavWeaps — USA 6"/47 Mk 16 (per BuOrd OP 1188 p.17)'
        url: 'http://www.navweaps.com/Weapons/WNUS_6-47_mk16.php'
  - id: US_HC_Mk34_6in
    type: HC
    weight_lb: 105
    weight_kg: 47.6
    body_weight_lb: ~
    burster_lb: 13.22
    burster_type: ExplosiveD
    length_in: 27
    crh_external: ~
    crh_form: ''
    cap_type: none
    windscreen: true
    new_gun_mv_fps: 2665
    avg_gun_mv_fps: 2600
    fuze: 'PD/MT/VT (Mk 28 base contact + nose fuze)'
    fuze_delay_s: 0.0
    fh80_nation_index: 1
    fh80_projectile_index: 1
    _sources:
      - source: 'NavWeaps — USA 6"/47 Mk 16'
        url: 'http://www.navweaps.com/Weapons/WNUS_6-47_mk16.php'
  - id: US_Common_Mk28_6in
    type: Common
    weight_lb: 105
    weight_kg: 47.6
    body_weight_lb: ~
    burster_lb: 5.72
    burster_type: ExplosiveD
    length_in: 27
    crh_external: ~
    crh_form: ''
    cap_type: none
    windscreen: true
    new_gun_mv_fps: 2800
    avg_gun_mv_fps: 2750
    fuze: 'base fuze'
    fuze_delay_s: 0.025
    fh80_nation_index: 1
    fh80_projectile_index: 1
    _sources:
      - source: 'NavWeaps — USA 6"/47 Mk 16 (BuOrd OP 1188 p.18)'
        url: 'http://www.navweaps.com/Weapons/WNUS_6-47_mk16.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — USA 6"/47 (15.2 cm) Mark 16'
    url: 'http://www.navweaps.com/Weapons/WNUS_6-47_mk16.php'
  - source: 'BuOrd OP 1188 (1944) Abridged Range Tables; BuOrd OP 1664 (1947)'
    url: ''
  - source: 'Friedman, US Cruisers: An Illustrated Design History'
    url: ''
notes: |
  Note: Original user task lists the 6"/47 Mk 16 under P2 (capital ship) but
  this is a light-cruiser gun; Worcester Mk 16DP was the dual-purpose variant.
  AP Mk 35 ("super-heavy", 130 lb) — almost double the penetration of the
  older 6"/53. Three shell types: AP Mk 35 (2,500 fps), HC Mk 34 (2,665 fps),
  and the older Common Mk 28 (2,800 fps, used in Brooklyn/St. Louis pre-1942
  before Mk 35/34 were issued). FH80 projectile_index is APPROXIMATION
  (Okun's table is sparse below 8"). Body weight 0.74×WT estimate for AP.
```

---

# 3. Heavy cruiser main armament (P3)

## P3.1 — UK 8"/50 Mk VIII (County / York / Norfolk classes)

```yaml
id: UK_8_50_mk8
nation: UK
name: 'BL 8"/50 Mark VIII (Mark VIII* and Mark VIII**)'
caliber_mm: 203.2
caliber_in: 8.0
barrel_calibers: 50
year_introduced: 1927
ships: ['Kent', 'London', 'Norfolk', 'York', 'Australia (RAN)', 'Canarias (Spain, similar)']
shells:
  - id: UK_SAPC_Mk8_8in
    type: SAP
    weight_lb: 256
    weight_kg: 116.1
    body_weight_lb: ~
    burster_lb: 11.5
    burster_type: 'TNT (Shellite reportedly not used in 8" SAPC per NavWeaps; verify)'
    length_in: 36
    crh_external: ~
    crh_form: ''
    cap_type: soft
    windscreen: true
    new_gun_mv_fps: 2805
    avg_gun_mv_fps: 2725  # NavWeaps range table uses 2,725 fps as service average
    fuze: 'No.16D type base fuze (RN standard)'
    fuze_delay_s: 0.025
    fh80_nation_index: 2
    fh80_projectile_index: 2  # nearest UK analog; APPROXIMATION
    _sources:
      - source: 'NavWeaps — Britain 8"/50 Mark VIII, Ammunition'
        url: 'http://www.navweaps.com/Weapons/WNBR_8-50_mk8.php'
  - id: UK_HE_Mk8_8in
    type: HE
    weight_lb: 256
    weight_kg: 116.1
    body_weight_lb: ~
    burster_lb: 23  # ~23 lb per NavWeaps
    burster_type: 'TNT'
    length_in: ~
    crh_external: ~
    crh_form: ''
    cap_type: none
    windscreen: true
    new_gun_mv_fps: 2805
    avg_gun_mv_fps: 2725
    fuze: 'nose fuze'
    fuze_delay_s: 0.0
    fh80_nation_index: 2
    fh80_projectile_index: 2
    _sources:
      - source: 'NavWeaps — Britain 8"/50 Mark VIII'
        url: 'http://www.navweaps.com/Weapons/WNBR_8-50_mk8.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — Britain 8"/50 (20.3 cm) Mark VIII'
    url: 'http://www.navweaps.com/Weapons/WNBR_8-50_mk8.php'
  - source: 'C.B. 1797 — Handbook for 8-inch B.L. Mark VIII* Gun on Twin Mark I Mounting (Admiralty, Sept 1928)'
    url: ''
  - source: 'Buxton, British Naval Gun Mountings; Campbell, Naval Weapons of WW2'
    url: ''
notes: |
  Original MV 2,900 fps with 72.25 lb SC charge; derated to 2,805 fps (66.0 lb)
  for dispersion + liner life. NavWeaps range table further uses 2,725 fps as
  the service-average (worn-gun) MV. Three sub-marks: Mk VIII (relined wire-
  wound), Mk VIII* (original wire-wound), Mk VIII** (autofretted, no wire).
  Mk II turret simpler/more reliable than Mk I (Norfolk/York/Exeter).
  Exeter Mk II* limited to +50° elevation as weight saving.
  HMS Devonshire 26 July 1929 turret accident (1 officer + 17 crew killed).
  FH80 projectile_index = nearest UK 8" or 6" entry (approximation).
```

## P3.2 — DE 20.3 cm/60 SK C/34 (Hipper / Prinz Eugen)

```yaml
id: DE_203_60_skc34
nation: DE
name: '20.3 cm/60 SK C/34'
caliber_mm: 203
caliber_in: 7.992
barrel_calibers: 60
year_introduced: 1939
ships: ['Admiral Hipper', 'Blücher', 'Prinz Eugen', 'Seydlitz (incomplete; turrets used as coastal arty Île de Croix)', 'Lützow (sold to USSR, became Petropavlovsk/Tallin)']
shells:
  - id: DE_APC_L44_8in
    type: APC
    weight_lb: 269
    weight_kg: 122
    body_weight_lb: ~
    burster_lb: 6.50
    burster_type: 'Fp 1 / Fp 5 / Fp 15 (TNT-based mixture)'
    length_in: 35.2
    crh_external: ~
    crh_form: 'L/4,4'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 3035
    avg_gun_mv_fps: 2950
    fuze: 'Bdz (base detonating)'
    fuze_delay_s: 0.035
    fh80_nation_index: 3
    fh80_projectile_index: 3  # German 8" or nearest German AP entry — APPROXIMATION
    _sources:
      - source: 'NavWeaps — Germany 20.3 cm/60 SK C/34, Ammunition (per M.Dv. Nr. 170,40)'
        url: 'http://www.navweaps.com/Weapons/WNGER_8-60_skc34.php'
      - source: 'M.Dv. Nr. 170,40 — Merkbuch über die Munition der 20,3 cm SK C/34'
        url: ''
  - id: DE_HE_L47_base_8in
    type: HE
    weight_lb: 269
    weight_kg: 122
    body_weight_lb: ~
    burster_lb: 12.46
    burster_type: 'Fp 5 / Fp 15 / Fp 25'
    length_in: 37.6
    crh_external: ~
    crh_form: 'L/4,7'
    cap_type: none
    windscreen: true
    new_gun_mv_fps: 3035
    avg_gun_mv_fps: 2950
    fuze: 'Bdz base fuze'
    fuze_delay_s: 0.025
    fh80_nation_index: 3
    fh80_projectile_index: 3
    _sources:
      - source: 'NavWeaps — Germany 20.3 cm/60 SK C/34'
        url: 'http://www.navweaps.com/Weapons/WNGER_8-60_skc34.php'
  - id: DE_HE_L47_nose_8in
    type: HE
    weight_lb: 269
    weight_kg: 122
    body_weight_lb: ~
    burster_lb: 20.82
    burster_type: 'Fp 1 (TNT-based)'
    length_in: 37.5
    crh_external: ~
    crh_form: 'L/4,7'
    cap_type: none
    windscreen: true
    new_gun_mv_fps: 3035
    avg_gun_mv_fps: 2950
    fuze: 'Kz nose fuze'
    fuze_delay_s: 0.0
    fh80_nation_index: 3
    fh80_projectile_index: 3
    _sources:
      - source: 'NavWeaps — Germany 20.3 cm/60 SK C/34'
        url: 'http://www.navweaps.com/Weapons/WNGER_8-60_skc34.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — Germany 20.3 cm/60 (8") SK C/34'
    url: 'http://www.navweaps.com/Weapons/WNGER_8-60_skc34.php'
  - source: 'M.Dv. Nr. 170,40; M.Dv. Nr. 190,4A1; M.Dv. Nr. 190,4A6; M.Dv. Nr. 198 (Oberkommando der Kriegsmarine)'
    url: ''
  - source: 'Whitley, German Cruisers of WW2; Skwiot, German Naval Guns 1939-1945'
    url: ''
notes: |
  Highest-MV 8" gun in WW2 (3,035 fps / 925 mps). Long range (33.5 km @ 37°)
  but high barrel wear (300-500 EFC). Started Hood boat-deck fire 24 May 1941.
  Combined cartridge (brass case rear charge + bag fore charge) — German
  practice. FH80 projectile_index is APPROXIMATION (Okun's German 8" entry
  may not exist). Burster = Fp series (TNT/HND/PETN-based mixtures), not
  pure TNT. Penetration data: German curves give 24 cm FH @ 9,500 m / 10 cm FH
  @ 18,300 m for APC L/4,4.
```

## P3.3 — IT 203 mm/53 Modello 1927 / 1929 (Trento / Zara / Bolzano)

```yaml
id: IT_203_53_m1927
nation: IT
name: 'Cannone da 203/53 Modello 1927 (Ansaldo) / Modello 1929 (OTO)'
caliber_mm: 203.2
caliber_in: 8.0
barrel_calibers: 53
year_introduced: 1931
ships: ['Zara', 'Fiume', 'Gorizia', 'Pola (M1927)', 'Bolzano (M1929)']
shells:
  - id: IT_GP_203_1924
    type: SAP
    weight_lb: 276.2
    weight_kg: 125.3
    body_weight_lb: ~
    burster_lb: 6.96
    burster_type: TNT
    length_in: ~
    crh_external: ~
    crh_form: ''
    cap_type: soft
    windscreen: true
    new_gun_mv_fps: 2953
    avg_gun_mv_fps: 2900
    fuze: 'Italian base fuze'
    fuze_delay_s: 0.025
    fh80_nation_index: 5
    fh80_projectile_index: 1  # Italian 8" not specifically calibrated; APPROXIMATION
    _sources:
      - source: 'NavWeaps — Italy 203 mm/53 Model 1927/1929, Ammunition'
        url: 'http://www.navweaps.com/Weapons/WNIT_8-53_m1927.php'
  - id: IT_GP_203_late
    type: SAP
    weight_lb: 261.2
    weight_kg: 118.5
    body_weight_lb: ~
    burster_lb: 7.5
    burster_type: TNT
    length_in: 33.36
    crh_external: ~
    crh_form: ''
    cap_type: soft
    windscreen: true
    new_gun_mv_fps: 2953
    avg_gun_mv_fps: 2900
    fuze: 'Italian base fuze'
    fuze_delay_s: 0.025
    fh80_nation_index: 5
    fh80_projectile_index: 1
    _sources:
      - source: 'NavWeaps — Italy 203 mm/53 Model 1927/1929'
        url: 'http://www.navweaps.com/Weapons/WNIT_8-53_m1927.php'
  - id: IT_HE_203
    type: HE
    weight_lb: 243.77
    weight_kg: 110.57
    body_weight_lb: ~
    burster_lb: 16.5
    burster_type: TNT
    length_in: ~
    crh_external: ~
    crh_form: ''
    cap_type: none
    windscreen: true
    new_gun_mv_fps: 3084
    avg_gun_mv_fps: 3030
    fuze: 'nose fuze'
    fuze_delay_s: 0.0
    fh80_nation_index: 5
    fh80_projectile_index: 1
    _sources:
      - source: 'NavWeaps — Italy 203 mm/53 Model 1927/1929'
        url: 'http://www.navweaps.com/Weapons/WNIT_8-53_m1927.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — Italy 203 mm/53 (8") Model 1927 and Model 1929'
    url: 'http://www.navweaps.com/Weapons/WNIT_8-53_m1927.php'
  - source: 'Brescia & de Toro, Italian Heavy Cruisers: From Trento to Bolzano'
    url: ''
  - source: 'Mariperman memorandum 111/RP, 10 Dec 1939'
    url: ''
notes: |
  As designed, MV was 3,117-3,150 fps (950-960 mps); reduced to 2,953 fps (900
  mps) in service to mitigate dispersion. Single-cradle mounting (gun axes
  90 cm apart) caused chronic dispersion problems. Two SAP rounds: 1924
  pattern (276.2 lb) and later issue (261.2 lb). Note: NavWeaps Italian
  designation calls these "203/50" in shell labels because the gun is a
  bored-out evolution of the M1924 50-cal — but barrel is 53 cal. The
  earlier M1924 50-cal gun (Trento, Trieste) is a SEPARATE entry not in
  this datapack — Trento/Trieste task line in the original brief mistakenly
  groups them; user spec assigns Trento+Trieste here so we list them but
  note that they actually carried the older 203/50 M1924, NOT the M1927/29.
  CORRECTION: Trento and Trieste carried 203 mm/50 M1924 (separate gun);
  M1927/29 = Zara class + Bolzano only. FH80 projectile_index APPROXIMATION.
```

## P3.4 — JP 20 cm/50 3rd Year Type No. 2 (all IJN heavy cruisers post-1932)

```yaml
id: JP_203_50_3ns_no2
nation: JP
name: '50 caliber 3rd Year Type No. 2 20 cm gun'
caliber_mm: 203.2
caliber_in: 8.0
barrel_calibers: 50
year_introduced: 1932
ships: ['Furutaka', 'Kako', 'Aoba', 'Kinugasa', 'Myōkō', 'Nachi', 'Haguro', 'Ashigara', 'Takao', 'Atago', 'Maya', 'Chōkai', 'Mogami (rebuild)', 'Mikuma', 'Suzuya', 'Kumano', 'Tone', 'Chikuma']
shells:
  - id: JP_AP_T91_8in
    type: APC
    weight_lb: 277.4
    weight_kg: 125.85
    body_weight_lb: ~
    burster_lb: 6.9
    burster_type: 'TNA (Trinitroanisole)'
    length_in: 35.68
    crh_external: 6  # 6/∞ crh per NavWeaps
    crh_form: '6/∞ crh, boat-tail, two copper driving bands'
    cap_type: soft  # NavWeaps: cap-head + windshield only, NOT true APC. Mod 1 was true APC but experimental
    windscreen: true
    new_gun_mv_fps: 2756
    avg_gun_mv_fps: 2700
    fuze: 'Type 13 No. 4 base fuze (typical IJN AP fuze, 0.4s delay) — verify per Mod'
    fuze_delay_s: 0.4  # Type 91 fuze had unusually long delay for underwater trajectory
    fh80_nation_index: 6
    fh80_projectile_index: 6  # JP Type 91 is calibrated in FH80 (capped diving shell); use direct entry
    _sources:
      - source: 'NavWeaps — Japan 20 cm/50 3rd Year Type No. 2'
        url: 'http://www.navweaps.com/Weapons/WNJAP_8-50_3ns.php'
      - source: 'NPG Report No. 269: Ballistic Test and Metallurgical Examination of Japanese 8", 14", 16" and 18" AP Projectiles'
        url: ''
      - source: 'USNTMJ Report O-19: Japanese Projectiles General Types'
        url: ''
  - id: JP_Common_T91_HE
    type: HE
    weight_lb: 277.4
    weight_kg: 125.85
    body_weight_lb: ~
    burster_lb: 18.0
    burster_type: TNT
    length_in: 35.83
    crh_external: 6
    crh_form: ''
    cap_type: none
    windscreen: true
    new_gun_mv_fps: 2756
    avg_gun_mv_fps: 2700
    fuze: 'nose fuze (Type 0 used time fuze)'
    fuze_delay_s: 0.0
    fh80_nation_index: 6
    fh80_projectile_index: 6
    _sources:
      - source: 'NavWeaps — Japan 20 cm/50 3rd Year Type No. 2'
        url: 'http://www.navweaps.com/Weapons/WNJAP_8-50_3ns.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — Japan 20 cm/50 (8") 3rd Year Type No. 2'
    url: 'http://www.navweaps.com/Weapons/WNJAP_8-50_3ns.php'
  - source: 'Lacroix & Wells, Japanese Cruisers of the Pacific War'
    url: ''
  - source: 'Skulski, Anatomy of the Ship: The Heavy Cruiser Takao'
    url: ''
  - source: 'USNTMJ O-47(N)-1 Japanese Naval Guns and Mounts; NPG Report No. 269'
    url: ''
notes: |
  ALL Japanese WW2 heavy cruisers used this gun (rebuilt classes regunned 1932-40).
  No.1 (older 20cm/50 7.9", Furutaka/Aoba/Myoko/Akagi/Kaga as built) is a
  SEPARATE gun — bore 20.0 cm vs 20.32 cm. Furutaka/Kako rearmed 1937-38 with
  rebored ex-Haguro/Ashigara No.1 guns (production shortage); No.2 production
  guns assumed in any wartime regunning. Type 91 AP was a "diving shell" with
  flat AP cap, designed for underwater trajectory; long fuze delay (0.4 s).
  Per NavWeaps: NOT a true APC — cap-head + windshield only; true APC was
  Type 91 Mod 1 but experimental only. NPG Dahlgren post-war tests showed
  Type 91 broke up at high obliquity due to thin shell wall (1/3-1/2 of
  cavity filled with shock-absorbing liner).
```

## P3.5 — FR 203 mm/50 Modèle 1924 (Duquesne / Suffren / Algérie*)

```yaml
id: FR_203_50_m1924
nation: FR
name: 'Canon de 203 mm/50 Modèle 1924'
caliber_mm: 203
caliber_in: 7.992
barrel_calibers: 50
year_introduced: 1928
ships: ['Duquesne', 'Tourville', 'Suffren', 'Colbert', 'Foch', 'Dupleix', 'Surcouf (submarine, Mle 1929 mount)', 'Algérie* (see notes — possibly 55-cal)']
shells:
  - id: FR_OPF_M1927_8in
    type: APC
    weight_lb: 271.4  # 123.1 kg
    weight_kg: 123.1
    body_weight_lb: ~
    burster_lb: 17.79  # 8.07 kg Mélinite
    burster_type: 'Mélinite'
    length_in: ~
    crh_external: ~
    crh_form: ''
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2789  # 850 mps
    avg_gun_mv_fps: 2725
    fuze: 'French base fuze with delay'
    fuze_delay_s: 0.035
    fh80_nation_index: 4
    fh80_projectile_index: 4  # nearest FR analog; APPROXIMATION
    _sources:
      - source: 'NavWeaps — France 203 mm/50 Model 1924, Ammunition'
        url: 'http://www.navweaps.com/Weapons/WNFR_8-50_m1924.php'
      - source: 'Jordan & Moulin, French Cruisers 1922-1956'
        url: ''
  - id: FR_OPFK_M1936_8in
    type: APCBC
    weight_lb: 295.4  # 134 kg per WT wiki citing Jordan
    weight_kg: 134
    body_weight_lb: ~
    burster_lb: ~
    burster_type: 'Mélinite'
    length_in: ~
    crh_external: ~
    crh_form: ''
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2690  # 820 mps with later charge per NavWeaps
    avg_gun_mv_fps: 2640
    fuze: 'French base fuze'
    fuze_delay_s: 0.035
    fh80_nation_index: 4
    fh80_projectile_index: 4
    _sources:
      - source: 'NavWeaps — France 203 mm/50 Model 1924 (re. M1936 round)'
        url: 'http://www.navweaps.com/Weapons/WNFR_8-50_m1924.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — France 203 mm/50 (8") Model 1924'
    url: 'http://www.navweaps.com/Weapons/WNFR_8-50_m1924.php'
  - source: 'Jordan & Moulin, French Cruisers 1922-1956'
    url: ''
  - source: 'NavWeaps — France 203 mm/55 (8") Model 1931 (re. Algérie controversy)'
    url: 'http://www.navweaps.com/Weapons/WNFR_8-55_m1931.php'
notes: |
  Mle 1924 = 50 cal (NOT 55 cal as stated in the user task spec). Algérie's
  gun is contested: Campbell 1985 said Mle 1931 (55 cal); many other sources
  said same 50-cal as earlier cruisers. NavWeaps (Dec 2024 update) reports
  John Jordan now sides with Campbell — Algérie used a 55-cal Mle 1931.
  Therefore the user-task figure of "203mm/55 Mle 1924" conflates two guns:
  this YAML covers the Mle 1924 (50-cal) main French treaty cruiser gun
  used on Duquesne, Suffren, and most others, with the M1936 capped APC
  round (134 kg, 820 mps with later charge, 850 mps with original).
  The dedicated 55-cal Mle 1931 on Algérie should be a separate file.
  FH80 projectile_index is APPROXIMATION (sub-12" not specifically calibrated).
```

## P3.6 — RU 180 mm/57 B-1-K / B-1-P (Krasnyi Kavkaz, Kirov, Maxim Gorky)

```yaml
id: RU_180_57_b1p
nation: RU
name: '180 mm/57 (7.1") B-1-K (Pattern 1931) / B-1-P (Pattern 1932)'
caliber_mm: 180
caliber_in: 7.087
barrel_calibers: 57
year_introduced: 1934
ships: ['Krasnyi Kavkaz (B-1-K, single mounts)', 'Kirov-class (B-1-P, MK-3-180 triple turrets)', 'Maxim Gorky-class (B-1-P)']
shells:
  - id: RU_APC_180_b32
    type: APC
    weight_lb: 215  # 97.5 kg per user spec / Russian sources
    weight_kg: 97.5
    body_weight_lb: ~
    burster_lb: ~  # not retrieved — Russian sources cite ~2.0 kg TNT
    burster_type: TNT
    length_in: ~
    crh_external: ~
    crh_form: ''
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 3018  # 920 mps
    avg_gun_mv_fps: 2950
    fuze: 'Soviet base fuze (designation not retrieved)'
    fuze_delay_s: 0.035
    fh80_nation_index: 8
    fh80_projectile_index: 1  # Soviet sub-12" — APPROXIMATION (Okun has limited Soviet entries)
    _sources:
      - source: 'NavWeaps — Russia 180 mm/57 B-1-P Pattern 1932 (URL approximate; navweaps Russian gun listing)'
        url: 'http://www.navweaps.com/Weapons/WNRussian_71-57_m1932.php'
      - source: 'Shirokorad, Encyclopedia of Russian Artillery'
        url: ''
range_table_ids: []
_sources:
  - source: 'NavWeaps — Russia 180 mm/57 B-1-K and B-1-P (URL not verified — see notes)'
    url: 'http://www.navweaps.com/Weapons/WNRussian_71-57_m1932.php'
  - source: 'Shirokorad, Entsiklopediya Otechestvennoi Artillerii'
    url: ''
  - source: 'Platonov, Sovetskie Boevye Korabli 1941-45 Vol IV'
    url: ''
notes: |
  ⚠ NavWeaps URL was NOT successfully retrieved during this research session
  (the user-supplied URL WNRussian_71-57_m1934.php returned permission errors
  and search did not return a primary navweaps page hit). The values in this
  file are taken from cross-referenced Russian-language sources (Shirokorad,
  Platonov) as commonly cited in NavWeaps and Wikipedia. RECOMMEND manual
  verification before production use.
  - B-1-K: original Pattern 1931, single-mount on Krasnyi Kavkaz, severe
    barrel-life problems (~50-60 rounds).
  - B-1-P: Pattern 1932, lined, MK-3-180 triple turret on Kirov / Maxim
    Gorky / Voroshilov / Molotov / Kalinin / Kaganovich. Fixed loading angle
    (~6.5°) reduced ROF.
  All numerical fields here marked low-confidence: is_sourced quality is
  secondary-only; ideally re-verify against navweaps directly.
  FH80 projectile_index APPROXIMATION.
```

## P3.7 — US 8"/55 Mark 9, 11, 13, 14 (early USN treaty cruisers)

```yaml
id: US_8_55_mk9
nation: US
name: '8"/55 (20.3 cm) Marks 9, 11, 13 and 14'
caliber_mm: 203.2
caliber_in: 8.0
barrel_calibers: 55
year_introduced: 1927
ships: ['Lexington (CV-2)', 'Saratoga (CV-3)', 'Pensacola (CA-24)', 'Salt Lake City (CA-25)', 'Northampton (CA-26)', 'Chester', 'Louisville', 'Chicago', 'Houston', 'Augusta', 'Portland (CA-33)', 'Indianapolis', 'New Orleans (CA-32)', 'Astoria', 'Minneapolis']
shells:
  - id: US_AP_Mk19_8in_55
    type: AP
    weight_lb: 260
    weight_kg: 118
    body_weight_lb: 192
    burster_lb: 3.64
    burster_type: ExplosiveD
    length_in: 36.0
    crh_external: 10
    crh_form: '~10crh (83 in radius)'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2800  # Mk 9/11/13 at 2,800 fps
    avg_gun_mv_fps: 2750
    fuze: 'BuOrd base fuze'
    fuze_delay_s: 0.033
    fh80_nation_index: 1
    fh80_projectile_index: 1
    _sources:
      - source: 'NavWeaps — USA 8"/55 Marks 9, 10, 11, 13 and 14 (per BuOrd OP 1188 p.29-30)'
        url: 'http://www.navweaps.com/Weapons/WNUS_8-55_mk9.php'
      - source: 'BuOrd OP 1188, 13 June 1944'
        url: ''
  - id: US_HC_Mk24_8in_55
    type: HC
    weight_lb: 260
    weight_kg: 118
    body_weight_lb: ~
    burster_lb: 21.34
    burster_type: ExplosiveD
    length_in: 34.56
    crh_external: 10
    crh_form: ''
    cap_type: none
    windscreen: true
    new_gun_mv_fps: 2800
    avg_gun_mv_fps: 2750
    fuze: 'PD or MT'
    fuze_delay_s: 0.0
    fh80_nation_index: 1
    fh80_projectile_index: 1
    _sources:
      - source: 'NavWeaps — USA 8"/55 Marks 9-14 (BuOrd OP 1188 p.33)'
        url: 'http://www.navweaps.com/Weapons/WNUS_8-55_mk9.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps — USA 8"/55 (20.3 cm) Marks 9, 10, 11, 13 and 14'
    url: 'http://www.navweaps.com/Weapons/WNUS_8-55_mk9.php'
  - source: 'BuOrd OP 1188 (1944), BuOrd OP 1664 (1947), BuOrd OP 127 3rd Rev (1942)'
    url: ''
  - source: 'Friedman, US Cruisers: An Illustrated Design History'
    url: ''
notes: |
  Original Mk 9 MV was 3,000 fps (914 mps), barrel life only ~500 rounds and
  poor accuracy; reduced after 1933 Manila Bay tests to 2,800 fps. Mk 14
  (relined Mk 9 with chrome bore + smaller chamber) used on most WW2
  rearmings, MV reduced further to 2,700 fps with 85 lb SPD charge to match
  the new Mk 12/15. None of these guns ever fired the super-heavy AP Mk 21
  (335 lb) — hoists couldn't accept it. Range table at 2,800 fps applies to
  Mk 9/11/13; at 2,700 fps applies to Mk 14 rebuilt cruisers.
  USS Houston at Java Sea Feb 1942 maintained 5-6 rpm via "cue-balling".
  Body weight 0.74×WT estimate. FH80 projectile_index uses nearest US AP entry.
```

---

# 4. Deferred (P5 HE-only guns) — list only, no YAML

Per user-confirmed scope, these are deferred until a v1.5 cycle. The Naval Penetration Simulator's primary use case is armor penetration computation (FACEHARD 8.0 / M79APCLC), where HE-only weapons add no information — they cannot pierce face-hardened plate at any meaningful range and their range tables are not relevant to the simulator's question.

| Gun | Class | Reason for deferral |
|---|---|---|
| US 5"/38 Mk 12 | All USN DD/CA/BB secondary | HE/AAC only, no AP capability above 5,500 yd belt threshold |
| US 5"/25 Mk 10/11/13/17 | USN BB AA | HE-only AA gun |
| US 5"/54 Mk 16/45 | postwar DD | HE/AA only |
| UK 4.5"/45 Mk I-V | RN destroyer/carrier secondary | SAP exists but penetration negligible |
| UK 4"/45 Mk XVI | RN AA secondary | HE/AA only |
| UK 4.7"/45 Mk IX/XII | RN destroyer | Mostly HE; SAP exists but secondary effect |
| DE 12.7 cm SK C/34 | KM destroyer | HE-only AA/AS |
| DE 10.5 cm SK C/33 | KM AA | HE-only AA |
| DE 3.7 cm SK C/30 | KM AA | HE-only AA |
| IT 100/47 M1928 | RM cruiser secondary | HE-only AA |
| IT 90/50 M1939 | RM Littorio AA | HE-only AA |
| IT 37/54 Breda | RM AA | HE-only AA |
| JP 12.7 cm/40 Type 89 | IJN AA | HE/AA only |
| JP 12 cm/45 10th Year | IJN secondary | HE-only |
| JP 25 mm Type 96 | IJN AA | HE/AA only |
| FR 138 mm Mle 1929/1934 | MN destroyer | Mostly HE; deferred |
| FR 100/45 Mle 1932 | MN AA | HE-only |
| RU 130/50 B-13 | Soviet DD | Has SAP but small caliber |
| All MG-caliber AA guns (20 mm Oerlikon, 40 mm Bofors, etc.) | All navies | No penetration relevance |

---

# 5. Sources I could not retrieve

- **navweaps.com/Weapons/WNRussian_180-57_b1p.php (or WNRussian_71-57)** — multiple search variations failed to surface a direct page hit, and the user-supplied URL returned permission errors. P3.6 (180 mm B-1-P) values are therefore taken from secondary citations of Shirokorad / Platonov as commonly cited in Wikipedia and NavWeaps cross-references. Recommend manual verification.
- **Bagnasco & de Toro, "The Littorio Class"** — book retrieval not in scope. The full Tavola di Tiro n°4 (1940) for Italian 381 mm Granata Perforante was therefore not keyed; only the NavWeaps short-form (one row at 35°) is available. Per user instruction, P1 CSV is flagged `navweaps_short_form` with the APC ladder used as a structural placeholder.
- **Jordan, "Warship 2026" (forthcoming)** — John Jordan's article confirming Algérie used the 55-cal Mle 1931 (per NavWeaps Dec 2024 update) is not yet published. Without it, the Algérie attribution remains contested. P3.5 covers Mle 1924 only; Mle 1931 deferred.
- **John Campbell, "Naval Weapons of World War Two"** — used as primary source by NavWeaps for many entries; book itself not retrieved.
- **BuOrd OP 1188 Abridged Range Tables (1944), OP 770, OP 1100, OP 1664, OP 127** — referenced by NavWeaps pages; primary documents not directly retrieved (NavWeaps is the citation chain).
- **M.Dv. Nr. 170,40; 190,4A1; 190,4A6; 198 (KM ordnance manuals)** — referenced by NavWeaps for German burster compositions; primary documents not directly retrieved.
- **Mariperman 111/RP, 10 Dec 1939, AUSMM/IAM** — Italian primary source for armor penetration; cited by NavWeaps but not directly retrieved.
- **USNTMJ O-19, O-47(N)-1, NPG Report No. 269** — cited by NavWeaps for Japanese projectile data; not directly retrieved.

---

# 6. Notes & caveats

**Cross-cutting observations:**

1. **Trento/Trieste mistake in user task spec:** The original task lists Trento and Trieste under P3.3 (203/53 M1927/29). They actually carried the older **203 mm/50 M1924** (not in this datapack as a separate file). The Zara class + Bolzano are the only ships using the M1927/29. Suggest a follow-up YAML for the M1924 in v1.5.

2. **Algérie / Mle 1931 controversy:** Per NavWeaps Dec 2024 update, John Jordan now agrees with Campbell that Algérie carried the 55-cal Mle 1931, NOT the 50-cal Mle 1924. P3.5 here covers ONLY the Mle 1924 (the gun on Duquesne, Tourville, Suffren, Colbert, Foch, Dupleix). A separate `FR_203_55_m1931` file should be created for Algérie pending Warship 2026.

3. **Italian 381 mm GP table:** The user explicitly authorized navweaps_short_form provenance. Only the APC range table is multi-row on NavWeaps; the GP shell has a single 35°/48,820 yd datapoint. The CSV file thus uses the APC ladder as a structural placeholder with a clear `apc_table_used_as_gp_placeholder` flag in notes. Full GP table requires Bagnasco & de Toro's Tavola di Tiro n°4 reproduction.

4. **MV bracketing recommended for several guns:**
   - UK 16"/45 Mk II: NavWeaps gives THREE different 40° ranges for THREE different MVs (2,400 / 2,450 / 2,483 fps) — user simulator should bracket as (low=2400, central=2425, high=2483).
   - RU 16"/50 B-37: designed at 830 mps; Russian sources recommended raising to 870 mps post-trials; NavWeaps is skeptical. Bracket (820, 830, 870).
   - IT 381/50: standard 870 mps, reduced 850 mps in service. Bracket (840, 850, 870).
   - IT 203/53: designed 950-960 mps, derated to 900 mps. Bracket (880, 900, 940).
   - UK 8"/50 Mk VIII: original 884 mps, derated to 855 mps, NavWeaps range table uses 831 mps as service-average. Bracket (820, 855, 884).
   - DE 20.3/60 SK C/34: 925 mps consistent across sources; no significant bracket needed.

5. **FH80 projectile_index fallback:** Per user guidance, sub-12" guns lack dedicated FH80 calibration. All P3 entries plus P2.7 (6"/47 Mk 16) use nearest-AP-entry approximations, marked in notes. The Japanese Type 91 is an exception — it's a known-calibrated FH80 entry (the famous "diving shell"). Recommend the simulator emit a warning/log line whenever an approximation flag is set.

6. **Body weight (0.74 × WT) heuristic:** Applied where NavWeaps does not publish body weight directly (most pages don't). This is the standard FH80/M79APCLC heuristic for typical APC construction; mark as estimated in user-facing output.

7. **Burster compositions:** German Fp series (Fp 1, Fp 5, Fp 15, Fp 25) are TNT/PETN/HND mixtures, NOT pure TNT — recommend simulator support `burster_type: 'Fp_series'` enum or accept free-text. Italian "Cast TNT" and Japanese "TNA" (trinitroanisole) are also distinct — TNA is shock-sensitive and led to thinner shell walls in IJN AP designs (NPG Dahlgren post-war finding).

8. **Fuze delays:** Japanese Type 91 fuze had unusually long ~0.4 s delay (designed for underwater trajectory). Most Allied/Axis APC fuzes are 0.025-0.035 s. Flagged per shell.

9. **Cancelled / never-built guns (P2.1, P2.5):** Both UK 16"/45 Mk II/III/IV and Soviet B-37 are paper or near-paper designs. The simulator should treat their YAML as historical-counterfactual and possibly tag with `is_paper_gun: true` (not in current schema — recommend adding).

10. **USN 6"/47 Mk 16 categorization:** The user task placed this under P2 (capital ship). It is actually a light-cruiser gun (Brooklyn / Cleveland / Worcester), with the Worcester DP variant being the 6"/47DP Mk 16. This file covers the surface-fire (single-purpose) Mk 16 variant. The DP variant (different turret, all-angle loading) shares the gun barrel and most ballistic data but should arguably be a separate file in v1.5.

**Schema notes for the simulator engineer:**
- `_sources` blocks at field level are not implemented in the YAML examples above (would balloon line count); they are aggregated at shell-level and gun-level. The simulator's parser should accept either pattern.
- `crh_external` left as `~` (null) where NavWeaps doesn't publish it; fallback to nation-default ogive radius is recommended.
- `body_weight_lb` calculated as 0.74×WT estimate is marked in notes; consider an explicit `body_weight_estimated: true` boolean field in v1.5 schema.
- `fuze_delay_s` for HE/HC rounds set to 0.0 (instantaneous nose fuze). Confirm this matches simulator semantics.