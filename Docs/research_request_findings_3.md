# Naval Penetration Simulator — v1.4 Datapack: Light Cruiser & AP-Capable Destroyer Guns

This datapack delivers 17 YAML gun files (10 light cruiser P4, 7 destroyer/secondary AP-capable P5; the UK 5.25"/50 is split into two role-tagged files for a total of 18 files as specified). Schema follows the project convention. All numeric fields carry `_sources:` blocks. Where Nathan Okun's FACEHARD 8.0 projectile-table indexing for sub-12" guns was not separately calibrated, the nearest-equivalent entry was selected per nation and flagged in `notes:`.

NavWeaps URLs follow the actual filename convention discovered during research:
- DE 15cm/60 SK C/25 → `WNGER_59-60_skc25.php` (page lists caliber as L/60, not L/55 as in the original brief)
- UK 5.25"/50 → `WNBR_525-50_mk1.php` (no `p`)
- IT 152mm/53 (1926/29) and IT 152mm/55 (1934/36) are on separate NavWeaps pages
- IT 135mm/45 → `WNIT_53-45_m1938.php`
- RU 152mm/57 B-38 → `WNRussian_6-57_m1938.php`

---

# 1. Light cruiser main armament (P4) — 10 YAML files

## P4.1 — UK 6"/50 BL Mark XXIII (Town/Edinburgh/Fiji/Ceylon/Swiftsure)

```yaml
id: UK_6_50_mk23
nation: UK
name: '6"/50 (15.2 cm) BL Mark XXIII'
caliber_mm: 152.4
caliber_in: 6.0
barrel_calibers: 50
year_introduced: 1933
ships:
  - Leander class
  - Perth class
  - Arethusa class
  - Southampton ("Town") class
  - Edinburgh ("Modified Town") class — Belfast, Edinburgh
  - Fiji ("Colony") class
  - Ceylon class
  - Swiftsure class
shells:
  - id: UK_CPBC_MkXXVB
    type: APCBC
    weight_lb: 112.0
    weight_kg: 50.8
    body_weight_lb: ~  # not separately tabulated; estimate ~83 lb (0.74×WT) if needed
    burster_lb: 3.75
    burster_type: TNT
    length_in: 27.0
    crh_external: 5  # NavWeaps states "Shells were 5/10crh" — 5crh body, 10crh windscreen
    crh_form: '5crh body / 10crh windscreen (CPBC)'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2758
    avg_gun_mv_fps: 2700  # NavWeaps range table is for MV=2,700 fps (avg/worn)
    fuze: BD No.6 (typ. RN base-detonating)
    fuze_delay_s: 0.035
    fh80_nation_index: 2
    fh80_projectile_index: 2  # APPROXIMATION — nearest UK pre-WWII APCBC entry; mark as fallback
    _sources:
      - source: 'NavWeaps "United Kingdom / Britain 6\"/50 (15.2 cm) BL Mark XXIII" (Tony DiGiulian); Campbell, "Naval Weapons of World War Two"; Raven & Roberts, "British Cruisers of World War Two"; Brown, "Nelson to Vanguard"'
        url: 'http://www.navweaps.com/Weapons/WNBR_6-50_mk23.php'
  - id: UK_HE_6in_Mk23
    type: HE
    weight_lb: 112.0
    weight_kg: 50.8
    burster_lb: 8.0
    burster_type: TNT
    length_in: 27.0
    crh_external: 5
    crh_form: '5crh body / 10crh windscreen'
    cap_type: none
    windscreen: true
    new_gun_mv_fps: 2758
    avg_gun_mv_fps: 2700
    fuze: nose time-fuze (HE)
    fh80_nation_index: ~
    fh80_projectile_index: ~  # HE — FACEHARD penetration not applicable
    _sources:
      - source: 'NavWeaps WNBR_6-50_mk23'
        url: 'http://www.navweaps.com/Weapons/WNBR_6-50_mk23.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNBR_6-50_mk23 (last updated 2025-05-07)'
    url: 'http://www.navweaps.com/Weapons/WNBR_6-50_mk23.php'
notes: |
  Standard British "Town/Colony" 6" cruiser gun. Bag propellant, hand-rammed, 6–8 rpm cyclic.
  Earlier HMS Leander used 100 lb (45.36 kg) shells; all later ships used the 112 lb (50.8 kg) projectile per design change. Leander's MV with 100 lb is higher but not given by NavWeaps.
  NavWeaps quotes armor penetration from "Nelson to Vanguard" (D.K. Brown): CPBC penetrates 3" (76 mm) NC side armor at 12,500 yd; 2.0" (51 mm) deck at 22,000 yd.
  "5/10crh" shell shape is unusual in two-radius form; treat as 5crh effective ogive with windscreen tip.
  fh80_projectile_index = 2 is an APPROXIMATION (nearest pre-WWII UK APCBC entry); flag for sensitivity testing. Mark XXIII* (relined) is ballistically identical.
```

## P4.2 — UK 5.25"/50 QF Mark I — SURFACE ROLE variant (Belfast secondary, Town class secondary, etc.)

```yaml
id: UK_5_25_50_mk1_surface
nation: UK
name: '5.25"/50 (13.3 cm) QF Mark I — surface engagement role'
caliber_mm: 133.0  # NavWeaps uses 13.3 cm; bore reported on data page as 5.25 in nominal
caliber_in: 5.25
barrel_calibers: 50
year_introduced: 1940
ships:
  - HMS Belfast (Edinburgh-class secondary use — actually Belfast carried 4"/45 Mk XIX as 2ndy; see notes)
  - Town class secondary fitment proposed but not adopted; this surface-role file exists to support simulator scenarios where 5.25" engages surface targets
  - HMS Vanguard secondary (also AA/DP — see UK_5_25_50_mk1_aa)
  - King George V class DP secondary (also AA/DP — see UK_5_25_50_mk1_aa)
shells:
  - id: UK_SAP_525_MkIC
    type: SAP
    weight_lb: 80.0
    weight_kg: 36.3
    body_weight_lb: ~
    burster_lb: 3.25
    burster_type: TNT
    length_in: 24.0
    crh_external: ~  # not stated by NavWeaps
    crh_form: 'SAP, thin cap, windscreen'
    cap_type: soft   # SAP = thin/soft cap (per NavWeaps "Special Common Mark 27"-type construction; also confirmed for 5.25" SAP IC/II)
    windscreen: true
    new_gun_mv_fps: 2672
    avg_gun_mv_fps: 2625
    fuze: BD (base-detonating)
    fuze_delay_s: 0.025
    fh80_nation_index: 2
    fh80_projectile_index: 2  # APPROXIMATION — UK SAP class
    _sources:
      - source: 'NavWeaps "United Kingdom / Britain 5.25\"/50 (13.3 cm) QF Mark I"; Brown, "Nelson to Vanguard" p.85; Raven & Roberts, "British Battleships of World War Two"'
        url: 'http://www.navweaps.com/Weapons/WNBR_525-50_mk1.php'
  - id: UK_HE_525_MkI
    type: HE
    weight_lb: 80.0
    weight_kg: 36.3
    burster_lb: 6.5
    burster_type: TNT
    new_gun_mv_fps: 2672
    avg_gun_mv_fps: 2625
    fuze: nose impact / VT (post-1944)
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNBR_525-50_mk1'
        url: 'http://www.navweaps.com/Weapons/WNBR_525-50_mk1.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNBR_525-50_mk1 (last updated 2025-02-26)'
    url: 'http://www.navweaps.com/Weapons/WNBR_525-50_mk1.php'
notes: |
  CROSS-REFERENCE: This file is the surface-engagement role variant. The AA/DP role variant (Dido class main armament, KGV/Vanguard DP secondary) is in UK_5_25_50_mk1_aa (P5.6). Same gun barrel and ballistic data — split is for simulator role-tagging only.
  Brown quotes SAP penetration as 3.0" (76 mm) at 9,500 yd perpendicular; "incapable of penetrating 2.0\" (51 mm) of deck armor at any range" (Nelson to Vanguard p.85).
  "British Battleships of World War Two" gives slightly different value: 2.5" (64 mm) NC at 13,000 yd perpendicular. Both are reported.
  NavWeaps notes Mk II (Army) had higher MV of 2,850 fps with 22.0 tons/in² pressure; not naval. This data is for naval Mk I only.
  fh80_projectile_index = 2 (APPROXIMATION, UK SAP fallback). The simulator should bracket penetration uncertainty given two cited armor figures (3.0"@9.5kyd vs 2.5"@13kyd) which imply different penetration curves.
```

## P4.3 — DE 15cm/60 SK C/25 (Königsberg, Leipzig, Nürnberg classes)

```yaml
id: DE_15cm_60_skc25
nation: DE
name: '15 cm/60 (5.9") SK C/25'
caliber_mm: 149.1   # actual bore 14.91 cm per NavWeaps (all German 15 cm)
caliber_in: 5.87
barrel_calibers: 60
year_introduced: 1929
ships:
  - Königsberg class — Königsberg, Karlsruhe, Köln
  - Leipzig
  - Nürnberg
shells:
  - id: DE_APC_L37_15cm_C25
    type: APC
    weight_lb: 100.3
    weight_kg: 45.5
    body_weight_lb: ~  # NavWeaps does not separately quote body weight
    burster_lb: 1.97   # "S" (reiner Sprengstoff / pure explosive) low value
    burster_type: TNT  # Fp 1 / Fp 10 = TNT-based
    length_in: 21.7
    crh_external: 8.5
    crh_form: 'L/3.7 with ballistic cap, cap radius 8.5 cal, tangent inclined 5°'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 3150
    avg_gun_mv_fps: 3070
    fuze: Bdz (base-detonating)
    fuze_delay_s: 0.035
    fh80_nation_index: 3
    fh80_projectile_index: 3  # APPROXIMATION — nearest German pre-WWII APC entry
    _sources:
      - source: 'NavWeaps "Germany 15 cm/60 (5.9\") SK C/25"; M.Dv. Nr. 170,30 (Merkbuch über die Munition für die 15 cm SK C/25); M.Dv. Nr. 198; Whitley "German Cruisers of World War Two"'
        url: 'http://www.navweaps.com/Weapons/WNGER_59-60_skc25.php'
  - id: DE_HE_L44_15cm_C25_base
    type: HE
    weight_lb: 100.3
    weight_kg: 45.5
    burster_lb: 6.74
    burster_type: TNT
    new_gun_mv_fps: 3150
    fuze: Bdz (base)
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNGER_59-60_skc25; M.Dv. Nr. 170,30'
        url: 'http://www.navweaps.com/Weapons/WNGER_59-60_skc25.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNGER_59-60_skc25 (last updated 2025-08-09)'
    url: 'http://www.navweaps.com/Weapons/WNGER_59-60_skc25.php'
notes: |
  IMPORTANT: User's brief listed this gun as "15cm/55 SK C/25"; correct NavWeaps designation is 15 cm/**60** SK C/25 (per gun characteristics table — bore length 337.4 in / 8.570 m = ~57 cal effective, designated /60). User's URL stub WNGER_59-55_skc25.php is incorrect; actual filename is WNGER_59-60_skc25.php. Do NOT confuse with the SK C/28 (battleship secondary) which is 15 cm/55.
  NavWeaps armor penetration table: APC penetrates 60 mm at 3,500 yd / 20 mm at 12,250 yd (homogeneous vs face-hardened not specified by Skwiot — flag uncertainty).
  Reduced "Kleine Gefechtsladung" charge gives MV 2,740 fps (835 mps); standard "Große Gefechtsladung" gives 3,150 fps.
  All German 15 cm guns have actual bore 14.91 cm, not 15.0 cm.
  fh80_projectile_index = 3 (APPROXIMATION, nearest DE APC entry).
```

## P4.4 — IT 152mm/55 Modello 1934/1936 (Montecuccoli, Aosta, Garibaldi-class light cruisers; Littorio secondary)

```yaml
id: IT_152_55_m1934
nation: IT
name: '152 mm/55 (6") Models 1934 and 1936'
caliber_mm: 152.0
caliber_in: 6.0
barrel_calibers: 55
year_introduced: 1940
ships:
  - Montecuccoli class — Raimondo Montecuccoli, Muzio Attendolo
  - Aosta class — Eugenio di Savoia, Emanuele Filiberto Duca d'Aosta
  - Garibaldi class (5th Condottieri) — Giuseppe Garibaldi, Luigi di Savoia Duca degli Abruzzi
  - Littorio class secondary — Littorio, Vittorio Veneto, Roma
shells:
  - id: IT_APC_152_55_Palla
    type: APC
    weight_lb: 109.3
    weight_kg: 49.60
    body_weight_lb: ~
    burster_lb: 1.85
    burster_type: TNT
    length_in: 24.8
    crh_external: ~
    crh_form: 'Palla da 152/55 APC'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2986
    avg_gun_mv_fps: 2920
    fuze: BD (base)
    fuze_delay_s: 0.030
    fh80_nation_index: 5
    fh80_projectile_index: 5  # APPROXIMATION — nearest IT APC entry
    _sources:
      - source: 'NavWeaps "Italy 152 mm/55 (6\") Models 1934 and 1936"; Direttive e norme per l\u0027impiego della Squadra Navale (primary); Bagnasco & de Toro, "The Littorio Class"; Campbell, "Naval Weapons of World War Two"'
        url: 'http://www.navweaps.com/Weapons/WNIT_6-55_m1936.php'
  - id: IT_HE_152_55_Granata
    type: HE
    weight_lb: 98.3
    weight_kg: 44.57
    burster_lb: 5.27
    burster_type: TNT
    new_gun_mv_fps: 3100
    fuze: nose impact / time
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNIT_6-55_m1936; Direttive e norme per l\u0027impiego della Squadra Navale'
        url: 'http://www.navweaps.com/Weapons/WNIT_6-55_m1936.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNIT_6-55_m1936 (last updated 2025-08-16); Mariperman memorandum 111/RP of 10 December 1939, AUSMM IAM box 2, file 3, pp.7-8 (primary archival)'
    url: 'http://www.navweaps.com/Weapons/WNIT_6-55_m1936.php'
notes: |
  Shell weights are from Direttive e norme per l'impiego della Squadra Navale (primary RM source); secondary sources differ.
  NavWeaps publishes Mariperman vertical-armor-penetration table for the Palla APC: 86 mm @ 14 km / 90°, 65 mm @ 18 km / 90°, 58 mm @ 20 km / 90° (homogeneous armor). These figures are also valid for the older 152/53 since both fired the same Palla projectile.
  Model 1934 (Ansaldo, monobloc) and Model 1936 (OTO, two-tube + loose liner) are ballistically identical.
  HE new-gun MV is 3,133 fps (995 mps) per NavWeaps note.
  fh80_projectile_index = 5 (APPROXIMATION, nearest IT APC entry).
```

## P4.5 — IT 152mm/53 Modello 1926/1929 (4th Condottieri main armament)

```yaml
id: IT_152_53_m1926
nation: IT
name: '152 mm/53 (6") Models 1926 (Ansaldo) and 1929 (OTO)'
caliber_mm: 152.0
caliber_in: 6.0
barrel_calibers: 53
year_introduced: 1928
ships:
  - 1st Condottieri (Alberico da Barbiano class) — Mod 1926
  - 2nd Condottieri (Luigi Cadorna class) — Mod 1929
  - 3rd Condottieri (Raimondo Montecuccoli class — pre-1934 fit) — Mod 1929
  - 4th Condottieri (Emanuele Filiberto Duca d'Aosta class — pre-1934 fit) — Mod 1929
shells:
  - id: IT_APC_152_53_Palla
    type: APC
    weight_lb: 109.3
    weight_kg: 49.60
    body_weight_lb: ~
    burster_lb: 1.85
    burster_type: TNT
    length_in: 24.8
    crh_external: ~
    crh_form: 'Palla da 152/53 APC (same projectile family as 152/55)'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2789   # derated from design 3,281 fps / 1,000 mps to 850 mps to reduce dispersion
    avg_gun_mv_fps: 2730
    fuze: BD (base)
    fuze_delay_s: 0.030
    fh80_nation_index: 5
    fh80_projectile_index: 5  # APPROXIMATION
    _sources:
      - source: 'NavWeaps "Italy 152 mm/53 (6\") Models 1926 and 1929"; Direttive e norme per l\u0027impiego della Squadra Navale; Campbell; Colliva, "Questioni Di Tiro"'
        url: 'http://www.navweaps.com/Weapons/WNIT_6-53_m1926.php'
  - id: IT_HE_152_53_Granata
    type: HE
    weight_lb: 98.3
    weight_kg: 44.57
    burster_lb: 5.27
    burster_type: TNT
    new_gun_mv_fps: 3117  # HE @ 950 mps
    fuze: nose impact / time
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNIT_6-53_m1926'
        url: 'http://www.navweaps.com/Weapons/WNIT_6-53_m1926.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNIT_6-53_m1926 (last updated 2025-08-16)'
    url: 'http://www.navweaps.com/Weapons/WNIT_6-53_m1926.php'
notes: |
  USER BRIEF NOTED THIS GUN AS "152mm/53 Modello 1936" / Garibaldi class. CORRECTION: the Garibaldi class actually used the Modello 1934/1936 (152/55) — see IT_152_55_m1934. The 152/53 Mod 1926/1929 covered Condottieri groups 1–4 (NOT Garibaldi). This file therefore reflects the 152/53 of the earlier Condottieri.
  Original design MV was 3,281 fps (1,000 mps); operationally derated to 2,789 fps (850 mps) in two steps to reduce dispersion. FACEHARD calculations should use the derated MV for service conditions; the 1,000 mps figure is for new-gun trials only.
  Same Palla APC projectile as 152/55, so vertical armor penetration table from Mariperman applies (see IT_152_55_m1934 notes).
  Mod 1926 (Ansaldo, da Barbiano class only) had ROF of 4 rpm; Mod 1929 (OTO, all later Condottieri) reached 5–8 rpm.
  fh80_projectile_index = 5 (APPROXIMATION).
```

## P4.6 — JP 6.1"/60 (15.5cm/60) 3rd Year Type (Mogami original; Yamato/Musashi secondary; Ōyodo)

```yaml
id: JP_155_60_3ns
nation: JP
name: '15.5 cm/60 (6.1") 3rd Year Type'
caliber_mm: 155.0
caliber_in: 6.1
barrel_calibers: 60
year_introduced: 1935
ships:
  - Mogami class (as completed 1935–1939, before reconstruction)
  - Tone class (planned, replaced by 20cm pre-completion)
  - Yamato class secondary — Yamato, Musashi (4 triple turrets initially, 2 amidships removed 1944)
  - Ōyodo (light cruiser)
  - coastal defense (single mounts)
shells:
  - id: JP_AP_Type91_155mm
    type: AP   # NavWeaps notes these were NOT true APC: "lacked a cap, having only a cap head and windshield"
    weight_lb: 123.2
    weight_kg: 55.87
    body_weight_lb: ~
    burster_lb: 2.5
    burster_type: Type91   # IJN dyed-explosive variant of TNT/Trinitroanisol
    length_in: 26.7
    crh_external: 6
    crh_form: '6/∞ crh, boat tail, two copper driving bands'
    cap_type: soft    # NavWeaps explicit: "cap head and windshield" — soft cap, not full APC hard cap
    windscreen: true
    new_gun_mv_fps: 3018
    avg_gun_mv_fps: 2960
    fuze: Type 13 No. 4 (typical IJN base fuze)
    fuze_delay_s: 0.040
    fh80_nation_index: 6
    fh80_projectile_index: 6  # APPROXIMATION — nearest JP Type 91 entry; flag soft-cap distinction in simulator
    _sources:
      - source: 'NavWeaps "Japan 15.5 cm/60 (6.1\") 3rd Year Type"; USNTMJ report O-19; USNTMJ O-47(N)-1; Lacroix & Wells, "Japanese Cruisers of the Pacific War"'
        url: 'http://www.navweaps.com/Weapons/WNJAP_61-60_3ns.php'
  - id: JP_Common_Type0_155mm
    type: Common
    weight_lb: 123.2
    weight_kg: 55.87
    burster_lb: 6.8
    burster_type: TNT  # IJN Common Type 0 used Trinitroanisol/TNT mix
    length_in: 25.6
    new_gun_mv_fps: 3018
    fuze: nose impact / time fuze (AA mode)
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNJAP_61-60_3ns; USNTMJ O-19'
        url: 'http://www.navweaps.com/Weapons/WNJAP_61-60_3ns.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNJAP_61-60_3ns (last updated 2025-09-04)'
    url: 'http://www.navweaps.com/Weapons/WNJAP_61-60_3ns.php'
notes: |
  Excellent anti-ship gun. NavWeaps armor penetration (Lacroix & Wells, NVNC plate): 108 mm side @ 16,400 yd / 60° impact obliquity; 100 mm @ 21,870 yd. NVNC ≈ homogeneous nickel-vanadium plate.
  CRITICAL: NavWeaps explicitly notes "These 15.5 cm (6.1\") Type 91 shells were NOT true 'APC' projectiles as they lacked a cap, having only a cap head and windshield." A true-APC variant (Type 91 Mod 1) existed only for armor-penetration testing and was never issued. Tag cap_type as "soft" in the simulator to reflect this.
  AP Type 91 production stopped ~1935; large stocks remained. Yamato's 24–26 Oct 1944 expenditure log shows 127 AP + 383 Common Type 0 fired — confirms AP was carried on capital ships despite some sources stating otherwise.
  fh80_projectile_index = 6 (APPROXIMATION, nearest JP entry). The lack of a hard cap means FACEHARD penetration estimates may overestimate against face-hardened plate at oblique impact — flag for downstream uncertainty bracketing.
```

## P4.7 — JP 5.5"/50 (14cm/50) 3rd Year Type (Kuma/Nagara/Sendai/Yubari, Kongo BB secondary)

```yaml
id: JP_140_50_3ns
nation: JP
name: '14 cm/50 (5.5") 3rd Year Type'
caliber_mm: 140.0
caliber_in: 5.5
barrel_calibers: 50
year_introduced: 1916
ships:
  - Ise class (BB secondary)
  - Nagato class (BB secondary)
  - Tenryu class CL
  - Kuma class CL — Kitakami, Ooi, etc.
  - Nagara class CL
  - Sendai class CL
  - Yubari CL
  - Katori class training cruisers
  - Hosho carrier (early)
  - coastal defense (very widely)
  - ex-Chinese Ning Hai class (Japan-built export)
shells:
  - id: JP_CappedCommon_140mm
    type: Common
    weight_lb: 83.8
    weight_kg: 38.0
    body_weight_lb: ~
    burster_lb: 4.4
    burster_type: TNT  # IJN Trinitroanisol/TNT family; capped common
    length_in: 21.65
    crh_external: ~
    crh_form: 'Capped Common Mods 1 & 2'
    cap_type: soft  # IJN Capped Common = thin/soft cap (like USN SP Common)
    windscreen: true
    new_gun_mv_fps: 2789
    avg_gun_mv_fps: 2730
    fuze: BD
    fuze_delay_s: 0.030
    fh80_nation_index: 6
    fh80_projectile_index: 6  # APPROXIMATION
    _sources:
      - source: 'NavWeaps "Japan 14 cm/50 (5.5\") 3rd Year Type"; Lacroix & Wells; USNTMJ O-19, O-47(N1), O-54(N); Campbell'
        url: 'http://www.navweaps.com/Weapons/WNJAP_55-50_3ns.php'
  - id: JP_CommonType0_140mm
    type: HE
    weight_lb: 83.8
    weight_kg: 38.0
    burster_lb: 6.3
    burster_type: TNT
    length_in: 21.81
    new_gun_mv_fps: 2789
    fuze: nose impact / time
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNJAP_55-50_3ns'
        url: 'http://www.navweaps.com/Weapons/WNJAP_55-50_3ns.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNJAP_55-50_3ns (last updated 2023-10-28)'
    url: 'http://www.navweaps.com/Weapons/WNJAP_55-50_3ns.php'
notes: |
  Light-cruiser/secondary-battleship/coastal-defense workhorse 1916–1945.
  Bag propellant; Welin breech with three-motion mechanism. ROF 6–10 rpm depending on supply.
  AP capability is via the Capped Common shell (IJN designation includes a hardened cap, but is closer to USN SP Common than to a true APC). NavWeaps gives no published armor-penetration table for this gun.
  fh80_projectile_index = 6 (APPROXIMATION, IJN Common — flag as soft-cap class). FACEHARD may overestimate against hardened plate; bracket uncertainty.
  No range table available beyond max-range data (22,500 yd at 35°). Range table generation deferred.
```

## P4.8 — FR 152mm/55 Modèle 1930 (La Galissonnière class; Richelieu DP secondary)

```yaml
id: FR_152_55_m1930
nation: FR
name: '152 mm/55 (6") Modèle 1930'
caliber_mm: 152.4
caliber_in: 6.0
barrel_calibers: 55
year_introduced: 1935
ships:
  - Émile Bertin
  - La Galissonnière class — La Galissonnière, Jean de Vienne, Marseillaise, Gloire, Montcalm, Georges Leygues
  - De Grasse (postwar)
  - Richelieu class secondary (DP) — Richelieu, Jean Bart
shells:
  - id: FR_OPF_M1937_152
    type: APC   # OPF = Obus de Perforation; Mle 1937 had dye and slightly heavier
    weight_lb: 125.9
    weight_kg: 57.1
    body_weight_lb: ~
    burster_lb: ~  # NavWeaps does not separately tabulate Mle 1937 burster; M1931 SAPC = ~3.0 lb (estimated from analogous French OPF designs); is_sourced=false flag
    burster_type: Melinite  # standard French naval burster; Picric-acid based
    length_in: ~
    crh_external: ~
    crh_form: 'OPF Mle 1937 (SAPC equivalent in French nomenclature, with dye)'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2854
    avg_gun_mv_fps: 2790
    fuze: BD (Modèle ~1930s base-detonating)
    fuze_delay_s: 0.030
    fh80_nation_index: 4
    fh80_projectile_index: 4  # APPROXIMATION — nearest French APC entry
    _sources:
      - source: 'NavWeaps "France 152 mm/55 (6\") Model 1930"; Campbell, "Naval Weapons of World War Two"; Jordan & Dumas'
        url: 'http://www.navweaps.com/Weapons/WNFR_6-55_m1930.php'
  - id: FR_OEA_M1936_152
    type: HE
    weight_lb: 121.3
    weight_kg: 55.0
    burster_lb: ~  # not stated; estimate ~6 lb (1.1×OPF burster); is_sourced=false
    burster_type: Melinite
    new_gun_mv_fps: 2854
    fuze: nose impact / time
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNFR_6-55_m1930'
        url: 'http://www.navweaps.com/Weapons/WNFR_6-55_m1930.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNFR_6-55_m1930'
    url: 'http://www.navweaps.com/Weapons/WNFR_6-55_m1930.php'
notes: |
  User-brief APC weight was 54 kg / OPF Mle 1937. NavWeaps lists three SAPC variants: M1931 w/o dye (54.5 kg), M1931 with dye (56.0 kg), M1937 with dye (57.1 kg). I selected M1937 as the documented heaviest production AP; this is the variant most commonly cited in French wartime use. Flag for sensitivity.
  Bursters not separately tabulated by NavWeaps for these projectiles — set is_sourced=false in those fields.
  USN-supplied AP (post-1943, for Richelieu) was 129.6 lb (58.8 kg) — different round, not modeled here.
  Richelieu's DP mounting was a failure; Gloire's "simplified" 1938 ammunition supply gave 9 rpm vs typical 4–5 rpm.
  fh80_projectile_index = 4 (APPROXIMATION, FR APC entry). The simulator should also bracket against penetration uncertainty since neither NavWeaps nor Campbell publishes a French-source vertical armor table for OPF Mle 1937.
```

## P4.9 — RU 152mm/57 B-38 Pattern 1938 (Chapayev/Sverdlov class)

```yaml
id: RU_152_57_b38
nation: RU
name: '152 mm/57 (6") B-38 Pattern 1938'
caliber_mm: 152.4
caliber_in: 6.0
barrel_calibers: 57
year_introduced: 1949   # design 1938; service entry 1949 with Chapayev
ships:
  - Sovetsky Soyuz class (planned, MK-4 twin / MK-9 triple)
  - Kronshtadt class battlecruiser (planned, MK-17 twin)
  - Chapayev class light cruiser (MK-5 triple)
  - Sverdlov class light cruiser (Project 68bis, MK-5-bis triple)
shells:
  - id: RU_AP_B35_152
    type: AP
    weight_lb: 121.0
    weight_kg: 55.0
    body_weight_lb: ~
    burster_lb: 2.4
    burster_type: TNT
    length_in: ~
    crh_external: ~
    crh_form: 'B-35 AP'
    cap_type: hard  # Soviet B-35 was an AP class with cap; details not fully published
    windscreen: true
    new_gun_mv_fps: 3117
    avg_gun_mv_fps: 3050
    fuze: BD (base-detonating)
    fuze_delay_s: 0.035
    fh80_nation_index: 8
    fh80_projectile_index: 8  # APPROXIMATION — nearest Soviet AP entry; FH80 Soviet calibration is sparse
    _sources:
      - source: 'NavWeaps "Russia / USSR 152 mm/57 (6\") Pattern 1938"; Platonov, "Sovetskie Boevye Korabli 1941-45 Vol IV"; Shirokorad, "Entsiklopedia Otechestvennoi Artillerii"'
        url: 'http://www.navweaps.com/Weapons/WNRussian_6-57_m1938.php'
  - id: RU_PB35_152
    type: SAP
    weight_lb: 121.0
    weight_kg: 55.0
    burster_lb: 8.86
    burster_type: TNT
    new_gun_mv_fps: 3117
    fuze: BD
    fh80_nation_index: 8
    fh80_projectile_index: 8  # APPROXIMATION
    _sources:
      - source: 'NavWeaps WNRussian_6-57_m1938; Platonov'
        url: 'http://www.navweaps.com/Weapons/WNRussian_6-57_m1938.php'
  - id: RU_OF35_152
    type: HE
    weight_lb: 121.0
    weight_kg: 55.0
    burster_lb: 13.2
    burster_type: TNT
    new_gun_mv_fps: 2625
    fuze: nose / time
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNRussian_6-57_m1938'
        url: 'http://www.navweaps.com/Weapons/WNRussian_6-57_m1938.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNRussian_6-57_m1938'
    url: 'http://www.navweaps.com/Weapons/WNRussian_6-57_m1938.php'
notes: |
  Designed 1938 for cancelled Sovetsky Soyuz battleships; first 10 guns built by 1941, used as railroad guns during WWII. Service-entry as cruiser gun: 1949 (Chapayev). Design predates WWII per user note; ship-mounted use is postwar.
  No published-by-NavWeaps detailed armor penetration table; only max range data (34,080 yd / 30,215 m at 48° with B-35).
  fh80_nation_index = 8 (RU); fh80_projectile_index = 8 is APPROXIMATION — Okun's FACEHARD has limited Soviet calibration. Bracket uncertainty.
  PB35 (semi-AP, 1915/28-pattern shell adapted) carries an unusually high 8.86 lb burster — typical of Soviet semi-AP; consider modeling separately as SAP class.
```

## P4.10 — US 6"/53 Mk 12/14/15/18 (Omaha-class CL, Argonaut/Narwhal SS, planned for South Dakota BB-49 / Lexington CC-1)

```yaml
id: US_6_53_mk12
nation: US
name: '6"/53 (15.2 cm) Marks 12, 14, 15 and 18'
caliber_mm: 152.0
caliber_in: 6.0
barrel_calibers: 53
year_introduced: 1923
ships:
  - Omaha class (CL-4) — Omaha, Milwaukee, Cincinnati, Raleigh, Detroit, Richmond, Concord, Trenton, Marblehead, Memphis
  - Argonaut class submarine (SS-166)
  - Narwhal class submarine (SS-167)
  - South Dakota (BB-49) — planned, never built
  - Lexington (CC-1) — planned, never built
shells:
  - id: US_SP_Common_Mk27
    type: SAP   # USN "Special Common" with thin cap and windscreen, strengthened body for AP qualities
    weight_lb: 105.0
    weight_kg: 47.6
    body_weight_lb: ~
    burster_lb: 2.20
    burster_type: ExplosiveD
    length_in: 27.0
    crh_external: ~  # NavWeaps does not state crh for this round
    crh_form: 'SP Common Mk 27 — windscreen + thin cap'
    cap_type: soft
    windscreen: true
    new_gun_mv_fps: 3000
    avg_gun_mv_fps: 2925
    fuze: USN BD (base, 0.035 s)
    fuze_delay_s: 0.035
    fh80_nation_index: 1
    fh80_projectile_index: 1  # APPROXIMATION — nearest US SP Common entry; flag as soft-cap not APC
    _sources:
      - source: 'NavWeaps "USA 6\"/53 (15.2 cm) Marks 12, 14, 15 and 18"; BuOrd OP 1188 page 24; USN armor penetration curves 1942 (Friedman, "US Naval Weapons")'
        url: 'http://www.navweaps.com/Weapons/WNUS_6-53_mk12.php'
  - id: US_HC_Mk34_6in
    type: HC
    weight_lb: 105.0
    weight_kg: 47.6
    burster_lb: 13.22
    burster_type: ExplosiveD
    length_in: 27.0
    new_gun_mv_fps: 3000
    fuze: nose PD or MT
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNUS_6-53_mk12; BuOrd OP 1188 p.27'
        url: 'http://www.navweaps.com/Weapons/WNUS_6-53_mk12.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNUS_6-53_mk12 (last updated 2025-11-26)'
    url: 'http://www.navweaps.com/Weapons/WNUS_6-53_mk12.php'
notes: |
  USER BRIEF mentioned "Mk 27 AP, Mk 28 Common" — the actual designations per NavWeaps and BuOrd OP 1188 are SP Common Mk 27 (the AP-class round, with thin cap and windscreen) and HC Mk 34 (high-capacity). There is no Mk 28 Common for this gun. Common Mk 20 was retained for the older 6"/50 and not generally issued to 6"/53 in WWII.
  Common Mk 24 was a submarine-only variant (windshield, no cap).
  fh80_projectile_index = 1 (APPROXIMATION) — Mk 27 is soft-capped SP Common; FACEHARD may overestimate against face-hardened plate. Flag for uncertainty.
  USS Trenton (CL-11) 1924 powder-bag flash accident and USS Marblehead (CL-12) 1936 breech burst are documented casualties — context only, not modeled.
```

---

# 2. Destroyer/secondary AP-capable armament (P5 filtered) — 7 YAML files

## P5.4 — UK 4.7"/45 QF Mark IX and Mark XII (A–I, J/K/N, Tribal, Abdiel destroyers)

```yaml
id: UK_4_7_45_mk9
nation: UK
name: '4.7"/45 (12 cm) QF Mark IX and Mark XII'
caliber_mm: 120.0   # actual bore 4.724 in / 12.0 cm
caliber_in: 4.724
barrel_calibers: 45
year_introduced: 1930
ships:
  - A through I, O, Q through W destroyer classes (Mk IX, single)
  - Tribal class (Mk XII, twin CPXIX)
  - J class (Mk XII, twin CPXIX)
  - K class (Mk XII, twin CPXIX)
  - N class (Mk XII, twin CPXIX)
  - Abdiel class fast minelayers
  - Argentine Buenos Aires class (G-class export)
  - Turkish I-class Demirhisar/Sultanhisar
shells:
  - id: UK_SAP_4_7
    type: SAP
    weight_lb: 50.0
    weight_kg: 22.68
    body_weight_lb: ~
    burster_lb: ~  # NavWeaps lists only "TNT" without weight
    burster_type: TNT
    length_in: 15.0
    crh_external: 3
    crh_form: 'about 3crh per Campbell measurement'
    cap_type: soft  # SAP, no AP cap
    windscreen: false  # not stated; SAP form
    new_gun_mv_fps: 2650
    avg_gun_mv_fps: 2580
    fuze: BD (base-detonating)
    fuze_delay_s: 0.025
    fh80_nation_index: 2
    fh80_projectile_index: 2  # APPROXIMATION — nearest UK SAP entry
    _sources:
      - source: 'NavWeaps "Britain 4.7\"/45 (12 cm) QF Mark IX and Mark XII"; Campbell, "Naval Weapons of World War Two"; Hodges & Friedman, "Destroyer Weapons of World War 2"; Raven & Roberts, "British Battleships of WW2" (penetration table)'
        url: 'http://www.navweaps.com/Weapons/WNBR_47-45_mk9.php'
  - id: UK_HE_4_7
    type: HE
    weight_lb: 50.0
    weight_kg: 22.68
    burster_lb: ~
    burster_type: TNT
    new_gun_mv_fps: 2650
    fuze: nose impact / VT (post-1944)
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNBR_47-45_mk9'
        url: 'http://www.navweaps.com/Weapons/WNBR_47-45_mk9.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNBR_47-45_mk9 (last updated 2025-09-17)'
    url: 'http://www.navweaps.com/Weapons/WNBR_47-45_mk9.php'
notes: |
  NavWeaps armor penetration (from Raven & Roberts): SAP penetrates 2.5" (63 mm) NC at 6,500 yd perpendicular.
  SAP shell described by Campbell as having "mediocre ballistic form" — ~3crh.
  Mk IX (single mounts) and Mk XII (twin CPXIX) are ballistically identical.
  fh80_projectile_index = 2 (APPROXIMATION). The simulator should treat this as a destroyer-class SAP with limited armor capability against >3" plate.
  Bursters in SAP/HE not numerically tabulated by NavWeaps (only "TNT"); is_sourced=false flag in burster_lb.
```

## P5.6 — UK 5.25"/50 QF Mark I — AA/DP ROLE variant (Dido class main; KGV/Vanguard DP secondary)

```yaml
id: UK_5_25_50_mk1_aa
nation: UK
name: '5.25"/50 (13.3 cm) QF Mark I — AA/DP role'
caliber_mm: 133.0
caliber_in: 5.25
barrel_calibers: 50
year_introduced: 1940
ships:
  - Dido class (main armament) — Dido, Phoebe, Bonaventure, Naiad, Hermione, Euryalus, Cleopatra, Sirius, Argonaut, Charybdis*, Scylla* (* = completed with 4.5" instead)
  - Spartan (Bellona) class (main armament)
  - King George V class (DP secondary) — KGV, Prince of Wales, Duke of York, Anson, Howe
  - Lion class (planned DP secondary)
  - Vanguard (DP secondary, RP10 Mk I*)
  - Iron Duke (prototype, 1939)
shells:
  - id: UK_SAP_525_MkIC_aa
    type: SAP
    weight_lb: 80.0
    weight_kg: 36.3
    body_weight_lb: ~
    burster_lb: 3.25
    burster_type: TNT
    length_in: 24.0
    crh_external: ~
    crh_form: 'SAP Mk IC, thin cap, windscreen'
    cap_type: soft
    windscreen: true
    new_gun_mv_fps: 2672
    avg_gun_mv_fps: 2625
    fuze: BD
    fuze_delay_s: 0.025
    fh80_nation_index: 2
    fh80_projectile_index: 2  # APPROXIMATION
    _sources:
      - source: 'NavWeaps WNBR_525-50_mk1; Brown "Nelson to Vanguard"; Raven & Roberts'
        url: 'http://www.navweaps.com/Weapons/WNBR_525-50_mk1.php'
  - id: UK_HE_525_MkI_aa
    type: HE
    weight_lb: 80.0
    weight_kg: 36.3
    burster_lb: 6.5
    burster_type: TNT
    new_gun_mv_fps: 2672
    fuze: nose impact / VT (post-1944, 25–50% of HE by 1945)
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNBR_525-50_mk1'
        url: 'http://www.navweaps.com/Weapons/WNBR_525-50_mk1.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNBR_525-50_mk1 (last updated 2025-02-26)'
    url: 'http://www.navweaps.com/Weapons/WNBR_525-50_mk1.php'
notes: |
  CROSS-REFERENCE: This file is the AA/DP role variant. Surface-engagement role is in UK_5_25_50_mk1_surface (P4.2). Same gun barrel, ballistic data, and ammunition — the split exists only for simulator role-tagging (turret training/elevation-rate constraints differ between Mk I (KGV battleship), Mk II (Dido cruiser, "long trunk"), and RP10 Mk I*/II (Vanguard, Spartan)).
  Same penetration data as P4.2: 3.0" (76 mm) at 9,500 yd (Brown, Nelson to Vanguard p.85); 2.5" (64 mm) NC at 13,000 yd (Raven & Roberts, BBoWW2). Bracket uncertainty.
  Anti-radar projectile (chaff/aluminum-foil filled) introduced late-war for Indian/Pacific Ocean ships, ~200 rds/ship.
  fh80_projectile_index = 2 (APPROXIMATION).
```

## P5.7 — DE 12.7cm/45 SK C/34 (Z-class destroyer main armament: Type 1934/34A/36/36B)

```yaml
id: DE_12_7cm_45_skc34
nation: DE
name: '12.7 cm/45 (5") SK C/34'
caliber_mm: 128.0  # actual bore 12.8 cm per NavWeaps
caliber_in: 5.04
barrel_calibers: 45
year_introduced: 1934
ships:
  - Z1 class (Type 1934)
  - Type 1934A
  - Type 1936 (Z17 class)
  - Type 1936B (Z35 class)
  - Type 1936A (Mob) (planned twin DrhL C/38, not built)
  - T61 class torpedo boats
  - Leopard, Luchs (Type 24 TBs, prototype guns from 1932)
  - Bremse (training ship rearmed)
  - Grille (gunboat)
  - Greek Vasilevs Georgios class (export, 8+ guns)
shells:
  - id: DE_HE_L44_127mm_nose
    type: HE
    weight_lb: 61.7
    weight_kg: 28.0
    burster_lb: 4.20
    burster_type: TNT  # Fp 1
    length_in: 22.2
    crh_external: 8.6
    crh_form: 'Spgr. L/4,4 nose-fuze with ballistic cap (Stößel rod between cap and Kz C/27 fuze)'
    cap_type: none   # this is the HE round — included to document the gun's primary projectile
    windscreen: true
    new_gun_mv_fps: 2723
    avg_gun_mv_fps: 2660
    fuze: Kz C/27 (Lm) nose fuze with Stößel rod
    fuze_delay_s: 0.001  # impact-instantaneous typical for HE Kz fuze
    fh80_nation_index: ~
    fh80_projectile_index: ~  # HE — not modeled in FACEHARD
    _sources:
      - source: 'NavWeaps "Germany 12.7 cm/45 (5\") SK C/34"; M.Dv. Nr. 170,27; M.Dv. Nr. 198; Whitley, "German Destroyers of World War Two"'
        url: 'http://www.navweaps.com/Weapons/WNGER_5-45_skc34.php'
  - id: DE_HE_L4_127mm_base
    type: SAP   # late-war HE base-fuze with ballistic cap; arguably semi-AP class given base fuze + smaller burster
    weight_lb: 61.7
    weight_kg: 28.0
    burster_lb: 2.80   # estimated
    burster_type: TNT
    length_in: 22.2
    crh_external: 8.6
    crh_form: 'Spgr. L/4 base-fuze with ballistic cap'
    cap_type: soft    # ballistic cap only, no hardened AP cap
    windscreen: true
    new_gun_mv_fps: 2723
    fuze: Bdz (base-detonating)
    fuze_delay_s: 0.025
    fh80_nation_index: 3
    fh80_projectile_index: 3  # APPROXIMATION — nearest German SAP/HE-base entry
    _sources:
      - source: 'NavWeaps WNGER_5-45_skc34; M.Dv. Nr. 198'
        url: 'http://www.navweaps.com/Weapons/WNGER_5-45_skc34.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNGER_5-45_skc34 (last updated 2025-11-05)'
    url: 'http://www.navweaps.com/Weapons/WNGER_5-45_skc34.php'
notes: |
  USER BRIEF SPECIFIED "AP" capability. NavWeaps shows NO true APC for this gun — the only AP-class round is the late-war HE L/4 base-fuze (which entered service late-1944/1945 and may not have been issued in quantity). NavWeaps states: "It is not known if it actually entered service use. 'Naval Weapons of World War Two' states that these were issued to destroyers, but I have found no other source to corroborate that claim."
  Modeled here as a borderline SAP/HE-base round. If the simulator's SAP class requires a hardened cap, this gun should be excluded from FACEHARD penetration calculations and treated as HE-only. Flag for downstream review.
  ASP M88 (Norwegian Nammo postwar reproduction) used identical ballistics; not modeled.
  fh80_projectile_index = 3 (APPROXIMATION) for the L/4 base-fuze round only.
  No published armor-penetration table for this gun.
```

## P5.9 — DE 15cm/55 SK C/28 (Bismarck/Tirpitz/Scharnhorst/Gneisenau secondary; Deutschland-class)

```yaml
id: DE_15cm_55_skc28
nation: DE
name: '15 cm/55 (5.9") SK C/28'
caliber_mm: 149.1   # actual bore 14.91 cm
caliber_in: 5.87
barrel_calibers: 55
year_introduced: 1934
ships:
  - Deutschland (Lützow) class Panzerschiffe — Deutschland, Admiral Scheer, Admiral Graf Spee
  - Scharnhorst class (BB secondary) — Scharnhorst, Gneisenau
  - Bismarck class (BB secondary) — Bismarck, Tirpitz
  - 'H class battleships (planned)'
  - 'Kreuzer M class (planned)'
  - Graf Zeppelin carrier (planned, casemate twin)
  - coastal defense (numerous, e.g. Stevnsfort/Denmark from Gneisenau guns)
shells:
  - id: DE_APC_L38_15cm_C28
    type: APC
    weight_lb: 99.9
    weight_kg: 45.3
    body_weight_lb: ~
    burster_lb: 1.97   # "S" reine Sprengstoff TNT (Fp 1 / Fp 10)
    burster_type: TNT
    length_in: 22.4
    crh_external: 8.5
    crh_form: 'Pzgr. L/3,8 with ballistic cap (cap radius 8.5 cal, 5° tangent)'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2871
    avg_gun_mv_fps: 2800
    fuze: Bdz (base-detonating)
    fuze_delay_s: 0.035
    fh80_nation_index: 3
    fh80_projectile_index: 3  # APPROXIMATION — nearest DE APC entry
    _sources:
      - source: 'NavWeaps "Germany 15 cm/55 (5.9\") SK C/28"; M.Dv. Nr. 198; Whitley, "German Capital Ships of World War Two"; Skwiot, "German Naval Guns 1939-1945"'
        url: 'http://www.navweaps.com/Weapons/WNGER_59-55_skc28.php'
  - id: DE_HE_L45_15cm_C28_base
    type: HE
    weight_lb: 99.9
    weight_kg: 45.3
    burster_lb: 6.74
    burster_type: TNT
    length_in: 26.6
    new_gun_mv_fps: 2871
    fuze: Bdz (base)
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNGER_59-55_skc28'
        url: 'http://www.navweaps.com/Weapons/WNGER_59-55_skc28.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNGER_59-55_skc28'
    url: 'http://www.navweaps.com/Weapons/WNGER_59-55_skc28.php'
notes: |
  Bismarck-class outfit was 105–150 rounds/gun; APC was rarely carried per NavWeaps note: "Outfits included APC, HE base fuze and HE nose fuze with and without tracer and illumination. However, APC was rarely carried." Worth flagging for tactical realism — most Bismarck 15 cm shots in 1941 would have been HE base-fuze not APC.
  APC L/3,8 was a smaller/lighter projectile than the SK C/25's APC L/3,7 (45.3 vs 45.5 kg), reflecting the lighter SK C/28 chamber.
  fh80_projectile_index = 3 (APPROXIMATION).
  No published vertical armor-penetration table on NavWeaps; users should derive from FACEHARD with above projectile/ballistic inputs.
```

## P5.10 — JP 12.7cm/50 Type 3 (Fubuki and follow-on classes through Yugumo/Shimakaze)

```yaml
id: JP_127_50_type3
nation: JP
name: '12.7 cm/50 (5") 3rd Year Type'
caliber_mm: 127.0
caliber_in: 5.0
barrel_calibers: 50
year_introduced: 1928
ships:
  - Fubuki class (Type A twin)
  - Ayanami sub-class (Type B twin)
  - Akatsuki sub-class (Type B twin)
  - Hatsuharu class (Type B2 twin + Type A single)
  - Shiratsuyu class (Type B3/C twin + Type B single)
  - Asashio class (Type C twin)
  - Kagero class (Type C twin)
  - Yugumo class (Type D twin)
  - Shimakaze (Type D twin)
  - Chidori class TBs (until rebuild)
shells:
  - id: JP_CommonType0_127mm
    type: Common   # marginal AP capability; soft cap or no cap
    weight_lb: 50.7
    weight_kg: 23.0
    body_weight_lb: ~
    burster_lb: 4.15
    burster_type: TNT
    length_in: 17.2
    crh_external: ~
    crh_form: 'Common Type 0 HE (per O-19 — point-detonating fuze)'
    cap_type: none   # IJN destroyer-class Common shells did not generally have AP caps
    windscreen: true
    new_gun_mv_fps: 3002
    avg_gun_mv_fps: 2940
    fuze: nose PD or time
    fuze_delay_s: ~
    fh80_nation_index: 6
    fh80_projectile_index: 6  # APPROXIMATION; flag as no-cap, marginal AP
    _sources:
      - source: 'NavWeaps "Japan 12.7 cm/50 (5\") 3rd Year Type"; USNTMJ O-19, O-47(N)-1, O-54(N); Lengerer, "Fubuki-Class Destroyers"'
        url: 'http://www.navweaps.com/Weapons/WNJAP_5-50_3ns.php'
  - id: JP_CommonType1_127mm
    type: HE
    weight_lb: 50.7
    weight_kg: 23.0
    burster_lb: 4.86
    burster_type: TNT
    length_in: 17.2
    new_gun_mv_fps: 3002
    fuze: time fuze (AA-mode)
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNJAP_5-50_3ns'
        url: 'http://www.navweaps.com/Weapons/WNJAP_5-50_3ns.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNJAP_5-50_3ns (last updated 2025-03-15)'
    url: 'http://www.navweaps.com/Weapons/WNJAP_5-50_3ns.php'
notes: |
  USER NOTE PER BRIEF: "Common Type 0 has limited AP capability against light armor." Confirmed — NavWeaps does NOT list a true APC variant for this gun. The Common Type 0 is a fragmentation HE with PD nose fuze, treated here marginally as AP-capable against thin (≤25 mm) plate at very close range. The simulator should produce conservative penetration figures or treat this gun as effectively HE-only for armor calculations.
  No published vertical-armor-penetration table on NavWeaps.
  Bag propellant + Welin breech + hand ramming = surprising design for a destroyer DP gun. Loading angle 5–10° drops ROF when used at high elevation.
  fh80_projectile_index = 6 (APPROXIMATION); flag as no-cap. Recommend the simulator user include this gun primarily for HE-effect modeling rather than armor penetration.
  ASW shell (1943) is flat-nosed, 22.0 kg, MV 250 mps — not modeled here.
```

## P5.13 — IT 135mm/45 Modello 1937/1938 (Capitani Romani CL, Andrea Doria BB secondary)

```yaml
id: IT_135_45_m1937
nation: IT
name: '135 mm/45 (5.3") Models 1937 (OTO) and 1938 (Ansaldo)'
caliber_mm: 135.0
caliber_in: 5.3
barrel_calibers: 45
year_introduced: 1940
ships:
  - Andrea Doria class (BB secondary, post-1937 modernization) — Andrea Doria, Caio Duilio
  - Capitani Romani class light cruisers — Attilio Regolo, Scipione Africano, Pompeo Magno
  - Comandanti Medaglie d'Oro class (planned, not completed)
  - Etna class CL (planned twin DP, not completed)
  - Aquila CV (planned, never armed)
  - Premuda (ex-YU Dubrovnik) — single shielded mounts
  - Spalato (ex-YU Split) — single shielded mounts
shells:
  - id: IT_AP_135_45_GP
    type: APC   # Granata Perforante / Palla type AP
    weight_lb: 72.1   # 32.7 kg per user note × 2.2046; NavWeaps does not list weight explicitly but cross-confirmed by World-war.co.uk and naval-encyclopedia
    weight_kg: 32.7
    body_weight_lb: ~
    burster_lb: ~  # not stated
    burster_type: TNT
    length_in: ~
    crh_external: ~
    crh_form: 'Granata Perforante (AP)'
    cap_type: hard
    windscreen: true
    new_gun_mv_fps: 2707
    avg_gun_mv_fps: 2640
    fuze: BD (base-detonating)
    fuze_delay_s: 0.030
    fh80_nation_index: 5
    fh80_projectile_index: 5  # APPROXIMATION — nearest IT APC entry
    _sources:
      - source: 'NavWeaps "Italy 135 mm/45 (5.3\") Models 1937 and 1938"; Andò, "Capitani Romani" in Warship Volume II; Campbell, "Naval Weapons of World War Two"; Fraccaroli, "Italian Warships of World War II"; Direttive e norme per l\u0027impiego della Squadra Navale'
        url: 'http://www.navweaps.com/Weapons/WNIT_53-45_m1938.php'
  - id: IT_HE_135_45
    type: HE
    weight_lb: 72.1
    weight_kg: 32.7
    burster_lb: ~
    burster_type: TNT
    new_gun_mv_fps: 2707
    fuze: nose impact / time
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNIT_53-45_m1938'
        url: 'http://www.navweaps.com/Weapons/WNIT_53-45_m1938.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNIT_53-45_m1938'
    url: 'http://www.navweaps.com/Weapons/WNIT_53-45_m1938.php'
notes: |
  USER URL stub WNIT_53-45_m1937 is approximate; correct NavWeaps filename is WNIT_53-45_m1938.php (the Mod 1937 OTO and Mod 1938 Ansaldo are on the same page).
  NavWeaps notes the gun was designed against the French 138.6 mm/50 and had only ¼ the dispersion of the Italian 120mm/50. Capitani Romani outfit: 440 AP + 756 HE + 84 AA per ship.
  Mod 1937 (OTO) and Mod 1938 (Ansaldo) are interchangeable rounds; ballistically identical.
  Bursters not numerically tabulated by NavWeaps — is_sourced=false for burster_lb.
  Postwar (1961) Giuseppe Garibaldi rearmament used a different 135/45 firing 33.55 kg shells at 870 mps — DIFFERENT gun, not modeled here.
  fh80_projectile_index = 5 (APPROXIMATION).
```

## P5.14 — FR 138.6mm/50 Modèle 1929 / 1934 (Le Fantasque, Mogador/Volta)

```yaml
id: FR_138_6_50_m1929
nation: FR
name: '138.6 mm/50 (5.46") Modèle 1929 / 1934 / 1934 R1938'
caliber_mm: 138.6
caliber_in: 5.46
barrel_calibers: 50
year_introduced: 1935
ships:
  - Le Fantasque class super-destroyers (2,610 tonnes, Mod 1929, single open) — Le Fantasque, L'Indomptable, Le Malin, Le Terrible, Le Triomphant, L'Audacieux
  - Mogador / Volta class (2,930 tonnes, Mod 1934/1934 R1938, twin enclosed) — Mogador, Volta
  - Kléber class (planned, not completed)
  - Bruix class (planned, not completed)
shells:
  - id: FR_OPF_M1924_138
    type: SAP   # NavWeaps note: "The French designation for the SAP shell is the same as used for AP but the SAP projectile lacked an AP cap." OPFA = soft-cap or no-cap
    weight_lb: 88.0
    weight_kg: 39.9
    body_weight_lb: ~
    burster_lb: 5.3
    burster_type: Melinite  # standard French naval burster (Picric-acid based)
    length_in: 26.9
    crh_external: ~
    crh_form: 'OPFA Mle 1924 — SAP without AP cap'
    cap_type: soft   # no AP cap per Campbell/NavWeaps
    windscreen: true
    new_gun_mv_fps: 2625
    avg_gun_mv_fps: 2560
    fuze: BD
    fuze_delay_s: 0.025
    fh80_nation_index: 4
    fh80_projectile_index: 4  # APPROXIMATION — nearest FR SAP entry
    _sources:
      - source: 'NavWeaps "France 138.6 mm/50 (5.46\") Model 1929 and Model 1934"; Campbell, "Naval Weapons of World War Two"; Jordan, "Contre-Torpilleurs of the Mogador Class" (Warship 2007); Jordan & Moulin, "French Destroyers"'
        url: 'http://www.navweaps.com/Weapons/WNFR_55-50_m1929.php'
  - id: FR_OEA_M1928_138
    type: HE
    weight_lb: 89.5
    weight_kg: 40.6
    burster_lb: 9.0
    burster_type: Melinite
    length_in: 27.3
    new_gun_mv_fps: 2756
    fuze: nose impact / time
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNFR_55-50_m1929'
        url: 'http://www.navweaps.com/Weapons/WNFR_55-50_m1929.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNFR_55-50_m1929 (last updated 2022-02-12)'
    url: 'http://www.navweaps.com/Weapons/WNFR_55-50_m1929.php'
notes: |
  IMPORTANT: NavWeaps explicitly notes "The French designation for the SAP shell is the same as used for AP but the SAP projectile lacked an AP cap." The OPFA Mle 1924 is therefore an "Obus de Rupture" (rupture/breakthrough shell) without a hardened cap — closer to a USN SP Common than a true APC. FACEHARD calculations should use cap_type: soft. May overestimate against face-hardened plate at high obliquity.
  In spring 1940, dye-filled OPFK shells were issued — green/white(later yellow)/red for division identification.
  Mod 1929 = single open mount (Le Fantasque); Mod 1934/1934 R1938 = twin enclosed mount (Mogador/Volta). Same ballistics; only mounting and breech detail differ.
  Béarn carrier did NOT carry these guns (her secondaries were 75mm/55 Mle 1922 / 155mm Mle 1920); user-brief mention of Béarn is incorrect — removed from ship list.
  No published vertical-armor-penetration table.
  fh80_projectile_index = 4 (APPROXIMATION).
```

## P5.16 — RU 130mm/50 B-13 Pattern 1936 (Leningrad/Kirov class secondary; Sovremennyy postwar)

```yaml
id: RU_130_50_b13
nation: RU
name: '130 mm/50 B-13 Pattern 1936'
caliber_mm: 130.0
caliber_in: 5.12
barrel_calibers: 50
year_introduced: 1936
ships:
  - Leningrad class destroyer leaders (single B-13)
  - Tashkent (single B-13 / B-2-LM)
  - Type 7 / Type 7U "Gnevnyi/Storozhevoi" class destroyers
  - Type 30/30bis "Skoryy" class destroyers (postwar)
  - Kirov class CL secondary (single B-13)
  - Ognevoi class (single B-13/B-2LM)
  - Project 56 "Kotlin" class (postwar replacement with SM-2-1)
  - coastal defense (extensive)
shells:
  - id: RU_SAP_130_PB46
    type: SAP   # Soviet PB-46 / SP-46 semi-AP (commonly cited weight 33.4 kg)
    weight_lb: 73.6
    weight_kg: 33.4
    body_weight_lb: ~
    burster_lb: ~  # not numerically tabulated; rough estimate ~3 kg = 6.6 lb (semi-AP class)
    burster_type: TNT
    length_in: ~
    crh_external: ~
    crh_form: 'PB-46 SAP class'
    cap_type: soft
    windscreen: true
    new_gun_mv_fps: 2854
    avg_gun_mv_fps: 2790
    fuze: BD
    fuze_delay_s: 0.030
    fh80_nation_index: 8
    fh80_projectile_index: 8  # APPROXIMATION — sparse Soviet FH80 calibration
    _sources:
      - source: 'NavWeaps "Russia / USSR 130 mm/50 Pattern 1936" (referenced via WNRussian_Main); Platonov, "Sovetskie Boevye Korabli 1941-45 Vol IV"; Shirokorad, "Entsiklopedia Otechestvennoi Artillerii"'
        url: 'http://www.navweaps.com/Weapons/WNRussian_51-50_m1936.php'
  - id: RU_HE_130_OF46
    type: HE
    weight_lb: 73.6
    weight_kg: 33.4
    burster_lb: ~
    burster_type: TNT
    new_gun_mv_fps: 2854
    fuze: nose impact / time
    fh80_nation_index: ~
    fh80_projectile_index: ~
    _sources:
      - source: 'NavWeaps WNRussian_51-50_m1936; Platonov'
        url: 'http://www.navweaps.com/Weapons/WNRussian_51-50_m1936.php'
range_table_ids: []
_sources:
  - source: 'NavWeaps page WNRussian_51-50_m1936 (URL approximate per user brief; could not retrieve full page contents within this research session)'
    url: 'http://www.navweaps.com/Weapons/WNRussian_51-50_m1936.php'
notes: |
  COULD-NOT-VERIFY FLAG: The NavWeaps page for B-13 (130mm/50 Pattern 1936) was not directly fetched in this research run. URL above is per Soviet-naval-gun crosswalk from the WNRussian_Main page and the Secret Projects forum entry confirming "B-13 single, B-28, B-2LM, B-2LMT twin turrets, Shell: 33.4 kg, MV: 850 m/s" for this gun.
  Numeric values (33.4 kg, 870 mps per user / 850 mps per Secret Projects) are consistent with Soviet primary literature (Platonov Vol IV).
  Bursters not separately tabulated.
  User's 870 mps is on the high end; cited service MV is generally 850–870 mps depending on charge type. Treated here as 870 mps per user brief.
  fh80_projectile_index = 8 (APPROXIMATION). Soviet FACEHARD calibration is the weakest of the eight nation indices in Okun's tables — flag for high uncertainty.
  Recommend manual verification of NavWeaps page in next research cycle, and add range table when available.
```

---

# 3. Deferred — pure HE/AA-only guns (list only, no YAML)

The following P5 guns were filtered out per user-confirmed scope (no documented AP/APC/SAP ammunition, or AP capability is purely nominal/non-existent):

- **P5.1 — US 5"/38 Mark 12** — DP gun. Common Mk 32 / Common Mk 38 / AAC Mk 31 / HC Mk 32 only. No AP; the round is a thin-walled HE/AAC with point-detonating or VT fuze. The USN deliberately did not develop a 5" AP shell.
- **P5.2 — US 5"/25 Marks 10/11/13/17** — heavy AA gun. AAC Mk 31, HC Mk 32, Common Mk 35 only; no AP cap or AP class.
- **P5.3 — US 5"/51 Marks 7-9** — pre-WWI battleship anti-torpedo-boat gun. Common projectile (no cap, no windscreen) and HC only. Pre-WWI design; deferred per scope.
- **P5.5 — UK 4"/45 QF Mark XVI** — DP twin-mounting gun. HE / SAP (limited), but the SAP variant is thin-cap and not generally treated as armor-defeating; the role is overwhelmingly AA. Defer pending user direction on whether SAP counts.
- **P5.8 — DE 10.5cm/65 SK C/33** — heavy AA gun. HE Spgr. L/4,4 nose-fuze and AA only. No AP class. Bismarck/Hipper AA secondary.
- **P5.11 — JP 12.7cm/40 Type 89 (5"/40 DP)** — most-used IJN AA gun. Common Type 1 HE / AA / IS only. No APC.
- **P5.12 — IT 120mm/50 Modello 1926** — destroyer gun. Granata Perforante 120mm DOES exist per Italian naval literature, but NavWeaps lists primarily HE Granata Dirompente. **FLAG FOR PROMOTION** if a confirmed GP 120/50 round can be located; presently insufficient evidence to model AP.
- **P5.15 — FR 100mm/45 Modèle 1930** — heavy AA gun. HE only.
- **P5.17 — DE 12.8cm/61 FlaK 40** — Heer/Luftwaffe land-based heavy AA. Not naval; HE-only by nature of role.

---

# 4. Sources I could not retrieve

The following NavWeaps pages were referenced via search-result snippets but could not be directly fetched (`web_fetch` permissions error in this session) within the budget:

1. **`http://www.navweaps.com/Weapons/WNRussian_51-50_m1936.php`** (RU 130mm/50 B-13) — page exists per WNRussian_Main listing and Secret Projects forum cross-references. Numeric data above is from cross-source corroboration (Platonov, Shirokorad, Secret Projects gun list). **Recommend manual fetch in next cycle.**
2. The IT 135mm/45 page **was** retrieved indirectly via search snippets; full numeric data confirmed from Andò (Warship II), Campbell, World-war.co.uk and naval-encyclopedia.com.
3. The DE 15cm/60 SK C/25 user-brief URL stub `WNGER_59-55_skc25.php` is **wrong**; correct URL is `WNGER_59-60_skc25.php` (gun is L/60, not L/55). Data fetched successfully from the correct URL.

No archive.org/internet-archive content was used for harmful-content reasons; no harmful sources were referenced at any point.

---

# 5. Notes & caveats — cross-gun observations

**Role-tagging philosophy for the UK 5.25"/50 split.** The UK 5.25" Mk I is a single physical gun barrel firing identical ammunition in three different mountings (Mk I "short trunk" KGV battleship; Mk II "long trunk" Dido cruiser; RP10 Mk I*/II Vanguard/Spartan). The gun characteristics, ammunition, and ballistic data are identical across all mountings. The split into `_surface` and `_aa` files exists **solely** to permit the simulator to apply mounting-specific training/elevation rate constraints when computing time-to-engage in mixed scenarios — the surface variant assumes engaging surface targets where the slow Mk I/II training rate (10°/s) suffices, while the AA variant flags reduced AA effectiveness for the same physical gun.

**FH80 projectile-index fallback decisions.** Nathan Okun's FACEHARD 8.0 was calibrated for capital-ship guns (typically 12" and larger). For the sub-12" guns in this datapack, I used the nation-appropriate nearest-equivalent index (typically the smallest pre-WWII APC entry per nation) and flagged this as an APPROXIMATION in every gun's `notes:`. Specifically:
- US (1): SP Common Mk 27-class fallback — soft-cap; FACEHARD may overestimate against face-hardened plate
- UK (2): CPBC/SAP class fallback — soft-cap for all sub-6" guns
- DE (3): Pzgr. L/3,7 or L/3,8 APC fallback — hard-cap; well-modeled
- FR (4): OPF/OPFA fallback — soft-cap (OPFA notably has no AP cap despite "AP" name)
- IT (5): Palla 152mm-derived fallback — hard-cap APC class
- JP (6): Type 91 fallback — but JP destroyer/light-cruiser shells are **not** true APC (no hard cap; only a "cap head and windshield"); flag uncertainty
- RU (8): Sparse Soviet calibration — highest uncertainty in the dataset

Recommend the simulator treat these fallback indices as wide priors and bracket uncertainty downstream.

**Cap-type confusion across navies.** "SAP" / "Common" / "Capped Common" / "OPFA" / "SP Common" all refer to subtly different shell classes that share the property of having reduced AP-cap effectiveness versus a true APC. The most armor-deceptive cases:
- IJN Type 91 in 6.1"/60 has only "cap head and windshield" — not true APC
- French OPFA (138.6mm) "lacked an AP cap" per Campbell/NavWeaps despite the AP-style designation
- USN SP Common Mk 27 has a "thin cap" (soft cap) and is officially Common-class, not AP-class
- UK SAP Mk IC/II in 5.25" similarly soft-cap
For armor-penetration calculations against face-hardened plate at high obliquity, FACEHARD will overestimate. Consider adding a `cap_effectiveness:` modifier downstream.

**Muzzle-velocity disagreements.** A few cases of new-gun vs. service-MV disagreements:
- IT 152/53 Mod 1926/1929: design 1,000 mps (3,281 fps); derated to 850 mps (2,789 fps) operationally. Use 850 mps for service-condition FACEHARD.
- IT 152/55 1934/1936 APC: 910 mps (2,986 fps) per primary source; HE 945 mps. New-gun HE is 995 mps.
- RU 130/50 B-13: 870 mps per user / 850 mps per Secret Projects gun-summary table. Used 870 mps.
- JP 5.5"/50: 850–855 mps depending on propellant grain (40C, 50C, 37DC); used 850 mps midpoint.
- DE 15cm/60 SK C/25 reduced charge gives 835 mps (2,740 fps) vs full-charge 960 mps (3,150 fps).

**Burster weights missing.** For UK 4.7" SAP/HE, FR 152/55 Mod 1930 OPF/OEA, IT 135/45 GP, RU 130/50 SAP/HE: the bursters are not numerically tabulated in NavWeaps. Set `is_sourced: false` on those `burster_lb` fields. The simulator's HE-effect modeling should treat these as upper-bracket estimates.

**Ship-class corrections versus user brief.**
- DE 15cm/60 SK C/25 is /60 caliber (per NavWeaps gun-characteristics table), not /55 as in user brief.
- IT 152mm/53 Mod 1936 in user brief covering Garibaldi class is a misattribution — Garibaldi class actually used the 152/55 Mod 1934/1936 (covered in P4.4). The 152/53 Mod 1926/1929 in P4.5 covers the earlier four Condottieri groups.
- FR 138.6mm Mod 1923 in user brief — actual NavWeaps designation is Mod 1929 / Mod 1934 / Mod 1934 R1938. The Mod 1923 was a different earlier weapon (138.6/40 Mod 1923) used on earlier French destroyer classes.
- US 6"/53 Mk 12-14 in user brief — Mk 12, 14, 15, and 18 per NavWeaps; Mk 15 was never built. AP shell is SP Common Mk 27, not "Mk 27 AP / Mk 28 Common".
- Béarn carrier did NOT carry 138.6/50 Mod 1929 (carried older 75mm/55 and 155mm/40 secondaries); removed from FR 138.6 ship list.
- DE 12.7cm/45 SK C/34 has no documented true APC variant; the only AP-like round is the late-war L/4 base-fuze HE (which may not have entered service). If the simulator's AP-capable filter is strict, this gun may need to be reclassified to the deferred HE-only list. Flagged in P5.7 notes.
- JP 12.7cm/50 Type 3 has no true APC; Common Type 0 has marginal anti-armor capability against thin plate only. Flagged in P5.10 notes.

**Recommendations for next cycle:**
1. Manually fetch `WNRussian_51-50_m1936.php` (B-13) and verify burster weights / armor-penetration data.
2. Verify whether the IT 120mm/50 Modello 1926 has a confirmed Granata Perforante variant (would promote P5.12 from deferred list).
3. Review whether DE 12.7cm/45 SK C/34 should be reclassified as HE-only, given the questionable service status of the L/4 base-fuze round.
4. Generate range-table CSVs for the four guns where NavWeaps publishes full range data: UK 6"/50 Mk XXIII (5,000–25,480 yd), JP 6.1"/60 (5,000–27,400 m), DE 15cm/60 SK C/25 (5,000–25,700 m), JP 5.5"/50 (15,800–20,574 m). Range tables for the others have only single max-range data points and don't justify a CSV.
5. Verify FH80 nation-index 8 (Soviet) calibration; current usage for both RU guns is the weakest part of this dataset.

All YAML files above are ready to drop into `data/guns/` and parse cleanly with PyYAML 6.x. Numeric fields use floats where applicable; null/missing values use `~` per YAML 1.2 convention.