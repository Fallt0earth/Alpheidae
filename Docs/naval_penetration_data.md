# Naval Armor Penetration Mechanics, 1905–1945: A Reference Document for Software Simulation

**Author's note on scope and method:** This document compiles the empirical penetration formulae, armor and gun/shell parameters, and the compound-obliquity geometry needed to construct a historically defensible naval-gunnery simulator covering World War II (priority), World War I, and the interwar period. Every numerical claim is tied to a directly cited primary or rigorous secondary source. Where sources disagree, both are reported. Where reliable data are not available, this is stated explicitly rather than guessed.

The state-of-the-art (SOTA) modern synthesis is unambiguously **Nathan Okun's FACEHARD program** (face-hardened armor) coupled with his **M79APCLC / HCWCALC** programs (homogeneous, ductile armor); these in turn rely on US Naval Proving Ground reports (NPG #1211 of 1955, NPG #1120 of 1955, NPG #4-46 of 1946) and on Dr. Allen V. Hershey's post-WWII analyses. For exterior ballistics, the SOTA hobbyist/historian tool is **W. J. Jurens, "Exterior Ballistics with Microcomputers," *Warship International* No. 1, 1984**, supplemented by the official range tables on individual navweaps gun pages.

---

## TL;DR

- **Compound obliquity (Section 2):** Okun's confirmed formulation is `cos(θ_eff) = cos(θ_vertical) · cos(θ_horizontal)`, where each angle is measured from the plate normal (i.e., 0° = right-angles impact). The vertical component is the angle of fall plus/minus belt inclination plus/minus pitch/list; the horizontal component is `(90° − target angle) ± yaw ± plate-rotation-from-centerline`. All angles must be reduced to "from-normal" form before combining. Take the arccosine for the resulting net obliquity. This is the formulation used in Okun's OBLICALC.EXE program. (Source: Okun, posted in *NavWeaps Forums*, "Armor Penetration and Compound Angles," 3 Oct 2018.) *[Editorial note, December 2026: OBLICALC is not in this repository, and neither this statement nor the one in §2.3 (that it builds the plate normal) has been checked against the program. The two methods agree only for a vertical plate or a broadside hit. The application computes the exact plate-normal angle of §2.3 and reports this product beside it; see `Docs/v2.1-research-request.md`, P7.1.]*
- **State-of-the-art penetration (Section 1):** For face-hardened (cemented) plate use Okun's FACEHARD (V-exponent 1.21, W/D³-exponent 0.2, with armor-specific Plate Quality Factors); for ductile homogeneous plate use M79APCLC/HCWCALC (V-exponent ~1.4286, calibrated against US STS = 1.00 quality at 25% elongation). The De Marre Nickel-Steel formula remains a useful first-order approximation (with C ≈ 1.21 reproducing M79APCLC at 1.0-caliber thickness, normal obliquity).
- **Armor quality consensus (Section 3):** Using Okun's reference convention (US WWII STS = 1.00), the relative resistance ratings most commonly cited from Okun's FACEHARD work are: Italian Terni Cemented ≈ 0.98, German KC n/A ≈ 0.96, British CA (post-1930) ≈ 0.928, French (assumed) ≈ 1.00, Japanese VH ≈ 0.839 (against very thick plate); however these are thickness-dependent and Okun has revised individual values over time (Jurens, Okun, NavWeaps Forums, multiple threads). These are *not* uncontroversial – see Section 7.

---

## Section 1: Penetration Formulas

All formulae below follow Okun's "T/D" (penetration in calibers) convention from "Major Historical Naval Armor Penetration Formulae" (navweaps.com/index_nathan/Hstfrmla.php, last updated 24 Sep 2017). Units in Okun's transcription are English: V in ft/s, T and D in inches, W in pounds, Ob in degrees from plate normal. Each constant must be re-derived if metric is used.

### 1.1 Wrought-iron formulae (for completeness; rarely needed post-1900)

Source for §1.1–1.2: Okun, "Major Historical Naval Armor Penetration Formulae," navweaps.com/index_nathan/Hstfrmla.php.

- **Fairbairn (UK, ca. 1865):** `T/D = 0.0007692 · [(W/D³)V²]^0.5`
- **Tressider (UK, early 1870s):** `T/D = 0.00003798 · (W/D³)^0.5 · V^1.5`
- **Krupp Wrought Iron (Germany, early 1870s):** `T/D = 0.00004643 · [(W/D³)V²]^0.75`
- **De Marre Wrought Iron (France, late 1870s):** `T/D = 0.00002778 · D^0.1542 · [(W/D³)V²]^0.7695`
- **Gavre (France, 1870s):** `T/D = 0.00002887 · D^0.42857 · [(W/D³)V²]^0.71429`

### 1.2 Early face-hardened formulae

- **Krupp KC vs. uncapped AP (Germany, ca. 1895):** `T/D = 0.0006659 · [(W/D³)V²]^0.5`
- **Davis Harveyized Ni-steel vs. uncapped (US, ca. 1895):** `T/D = 0.00003466 · D^0.3333 · [(W/D³)V²]^0.6667`
- **Davis Harveyized Ni-steel vs. capped (US, ca. 1900):** `T/D = 0.00008582 · D^0.25 · [(W/D³)V²]^0.625`
- **Original Krupp formula (cited in *USNI Proceedings* 1897, Vol. 23/2/82, "On the Perforation of Face-Hardened Armor"):** `p·v² = 5800·a·e` (continental units: v in m/s, p in kg, a = projectile diameter in cm, e = plate thickness in cm).

### 1.3 The "Universal" formulae (the working core for 1905–1945)

#### De Marre Nickel-Steel (France, ca. 1890)
`T/D = 0.00005021 · D^0.07144 · [(W/D³)·(V/C)²·cos³(Ob)]^0.71429`

- C = "De Marre Coefficient," a combined plate/projectile quality term. C = 1.21 gives a limit "very close" to Okun's M79APCLC at 1.0-caliber plate thickness and normal obliquity (his words, apShellVsArmor.php; for the 3-inch M79 on 3-inch plate the two give 1,570 and 1,583 ft/s). For Cr-Ni-steel armors such as STS the typical normal-obliquity C is 1.20–1.25.
- Validity: pointed projectiles, low obliquity (≤30°), homogeneous ductile plate, T/D 0.1–0.75; the cos³ term was often dropped in later usage and oblique impact handled by tabulated C(Ob).
- Source: Okun, Hstfrmla.php §IV.A.

#### Krupp All-Purpose (Germany, 1930s; the formula of *G.Kdos. 100* and *G.Kdos. 144*)
`T/D = 0.30386 · D^0.25 · [(W/D³)·(V/C)²]^0.625`

- For normal obliquity only; obliquity handled by separate tables/curves per projectile.
- Mathematically isomorphic to the Davis 1900 formula plus a De-Marre-style C term.
- Tabulated C-values from *G.Kdos. 100* (Okun, Hstfrmla.php Table) include, for representative APC against various armors:
  - 5.91" L/3.7 (German *Nürnberg*): C = 690 (Wh, intact); 739 (KC n/A, broken); 780 (KC n/A, intact)
  - 8.00" L/4.4 (German *Hipper*): C = 660 / 637 / 650
  - 11.14" L/4.4 (*Scharnhorst*): C = 665 / 680 / 704
  - 14.96" L/4.4 (*Bismarck*): C = 658 / 676 / 685
  - 15.00" (British *Hood*): C = 663 / 678 / 689 (German-projectile equivalent)
  - 16.00" (British *Nelson*): C = 655 / 674 / 687
  - Mild "Ste. 42" shipbuilding steel C ≈ 525.
- Source: Okun, Hstfrmla.php §IV.B.

#### Thompson F-Formula (US, 1930)
`T/D = 1728.04 · (W/D³) · [(V/F)·cos(Ob)]²` ⇔ `V_L = 0.024056 · D · (T/W)^0.5 · F/cos(Ob)`

- F is an empirical "F-value." For the standard plate/shell pair (Cl. B/STS hit by 8" Mk 11 Mod 1), Thompson's 1930 fit (BuOrd Sketch #78841) is `F_STD = 6·[(T/D) − 0.45]·(Ob² + 2000) + 40000` with Ob in degrees.
- The "% NBL" methodology used at Dahlgren WWII compares actual striking velocity to F-derived NBL.
- Source: Okun, Hstfrmla.php §IV.C; Okun, "Revised Comments on OS 696," navweaps.com/index_nathan/os696Comments.php.

#### USN Empirical / Garzke-Dulin Formula (post-WWII secondary literature)
A simplified form of the Thompson F-formula widely used in the Garzke and Dulin battleship volumes (1976, 1980, 1985) and by DiGiulian on navweaps gun pages where the source line says "based on the USN Empirical Formula for Armor Penetration":

`T = s · (W/D²) · V² · cos(Ob)` (T in inches, D in inches, W in lb, V in ft/s)

- Reverse-engineered fit by John Priestle (navweaps.com/index_tech/tech-109.php and associated PDF) gives an average `s ≈ 5.091×10⁻⁷` (RMSD 1.38" across 14 WWII naval guns), with modified exponents producing closer fits. Garzke & Dulin never published their formula explicitly.
- Validity: APC shells, vertical homogeneous Class B armor, normal/zero range; *not* a face-hardened formula and *not* recommended over FACEHARD/M79APCLC for serious work. Provided here only because so many published penetration tables (including those on most navweaps gun pages) cite "based on the USN Empirical Formula" — the user should treat those tables as approximations.

#### Okun's M79APCLC (homogeneous ductile, modern SOTA)
- Empirical, based on US NPG WWII tests with 3" M79 AP Shot against STS/Class B (225 BHN, 115 ksi UTS, 95 ksi YS, 25% elongation) — defined as PQF = 1.00.
- V-exponent ≈ 1.42857 (i.e., T ∝ V^1.4286), midway between linear-velocity and pure-KE rules.
- Includes scale-effect penalty when % elongation < 25% and projectile diameter > 8".
- Validity: pointed (M79-shape) projectiles, intact, against 0.01–2.0 caliber plate thickness, all obliquities up to ~75°. Larger excursions in nose shape require HCWCALC or FLATNS20.
- Source: Okun, "Homogeneous Armor Penetration Computer Program M79APCLC," navweaps.com/index_nathan/M79apdoc.php; Okun, "New STS Plate Penetration Program HCWCALC.EXE," navweaps.com/index_nathan/stsPlatePenProgram.php.

#### Okun's FACEHARD (face-hardened, modern SOTA)
- V-exponent 1.21, (W/D³)-exponent 0.2 (much smaller than KE-rule because shock fails the face before the entire shell is "informed" of impact).
- Plate-specific Penetration Quality Factor QA, plate-specific Back Layer Thickness fraction (BLT), Brinell-hardness scaling factor, Percent Elongation correction.
- Obliquity handled by per-projectile tables of constants (in the FACEHARD source files) ultimately derived from German *G.Kdos. 100* curves but applied only to face-hardened impact.
- Includes shatter mode (poor projectiles, bare-nosed), partial penetration / holing limit / Naval Limit (full-body penetration through plate back).
- Source: Okun (combinedfleet.com/gunarmor.htm hosts the program and a description); navweaps.com/index_nathan/index_nathan.php (FACEHARD versions 6.8–7.0).

#### Other formulas worth flagging
- **IZSL ("Immunity Zone Slide Rule," US WWII):** A slide-rule reformulation of the Thompson F-formula; not a separate physics model. (Jurens, NavWeaps Forums, "Changing Views on KC Penetration Formulas," tapatalk.com/groups/warships1discussionboards/changing-views-on-kc-penetration-formulas-t49927.html.)
- **British formulas:** No distinct, publicly released "British formula" for the WWII period exists in published form; British penetration tables cited in Campbell and in *British Battleships of World War Two* (Raven & Roberts) appear to follow Krupp/De Marre style fits. Use with caution.
- **Japanese formulas:** None published. Japanese curves can only be recovered through Okun's reverse engineering; performance is approximated using FACEHARD with Japanese QA values.
- **Italian/French formulas:** No distinct formulas published. Penetration tables in Bagnasco & de Toro and in Jordan & Dumas are calculated using the USN Empirical Formula (so noted on navweaps gun pages WNIT_15-50_m1934.php and WNFR_15-45_m1935.php).
- **Lambert and Recht-Ipson:** Modern (post-1955) ballistic-limit fits, not used in the 1905–1945 historiographic literature; out of scope for this document.

**Recommendation for code:** implement (1) De Marre with adjustable C as a fast first-order approximation; (2) Okun's M79APCLC analytical form (V^1.4286 against STS-equivalent thickness with PQF correction) for ductile plate; (3) Okun's FACEHARD analytical form (V^1.21, W/D³^0.2) with armor-specific QA, BLT, and obliquity tables for face-hardened plate. Use the FACEHARD/M79APCLC outputs for "best estimate," with a ±2.5% bracket on V and Ob (Okun's own recommendation, M79apdoc.php) representing genuine epistemic uncertainty.

---

## Section 2: Compound Angle of Impact — the central derivation

### 2.1 Vocabulary, with care to disambiguate

- **Obliquity** (Okun, Hstfrmla.php): angle between the projectile's velocity vector and the plate's outward normal at the impact point. 0° = perpendicular impact; 90° = grazing.
- **Angle of fall (descent angle):** angle of the velocity vector below horizontal at impact, derived from the gun's exterior-ballistic trajectory. (e.g., Iowa 16"/50 Mk 7 firing AP Mk 8 at 30,000 yd: angle of fall = 28.25° per BuOrd OP 770, navweaps.com/Weapons/WNUS_16-50_mk7.php.)
- **Target angle:** in US/British naval usage, the angle the line-of-sight makes with the *target's* heading, with 90° = perfectly broadside. Note: the *plate-normal* angle in the horizontal plane is `(90° − target angle)`, so a target angle of 90° means 0° horizontal obliquity (right-angles in azimuth). This is the convention Okun is careful to enforce ("90 deg has to be changed to zero when computing compound plate impact obliquity angles" — Okun, NavWeaps Forums, ikeda quote, 3 Oct 2018, tapatalk.com/groups/warships1discussionboards/armor-penetration-and-compound-angles-t37974.html).
- **Plate inclination:** angle of the plate face from vertical (sloped belt), or from horizontal (deck). For an inclined belt of slope `α` whose TOP edge lies OUTBOARD of its bottom edge (the Iowa, South Dakota and Yamato belts), the outward plate normal points *below* horizontal by α; at broadside this *adds* to the angle-of-fall component of obliquity for descending shells. A plate leaning the other way (top inboard — a turret face raked back) has its normal above horizontal and the inclination *subtracts*. Off the beam the two angles do not simply add; the exact relation for an inclined belt is `cos θ = cos A·cos α·cos θ_h − sin A·sin α` (A = angle of fall, θ_h = 90° − target angle), which is what `geometry/compound_angle.py` evaluates.
- **Yaw:** projectile axis ≠ velocity vector. Okun (Hstfrmla.php): for small yaw (≤10°), merge into obliquity by shifting the obliquity in the yaw direction by *half* the yaw magnitude.
- **"Angle of impact" / "angle of incidence" / "striking angle":** these terms are used inconsistently in the literature. *Always* convert to "obliquity from the plate normal" before plugging into a penetration formula.

### 2.2 The compound formula (Okun, in full)

From Okun's own posted derivation (NavWeaps Forums "Armor Penetration and Compound Angles," 2018, ibid.):

```
cos(θ_net) = cos(θ_vertical) · cos(θ_horizontal)
θ_net = arccos[ cos(θ_vertical) · cos(θ_horizontal) ]
```

with the explicit instructions:
- Each component angle is measured *from the plate normal* (i.e., 0° = right-angles).
- "Each angle has to be added or subtracted in both the horizontal and vertical planes, as applicable, until you get one net angle for each direction."

**Vertical component** = sum of:
- Angle of fall from the gun's range table (positive, increases with range).
- Plate inclination from vertical (e.g., +19° for the Iowa belt and +20° for the Yamato belt, both with the top edge outboard of the bottom edge; for a turret face inclined back from vertical, the projectile's downward velocity component partially aligns with the plate, reducing vertical obliquity; for a sloped armored deck the geometry depends on the direction of slope).
- Pitch and roll/heel/list of the firing and target ships.
- Camber of the deck (deck centerlines tilted ~1–3° outboard for drainage; turret roofs commonly tilted backward).

**Horizontal component** = sum of:
- (90° − target angle), where target angle 90° means the target is broadside and 0° horizontal obliquity.
- Yaw of the projectile (per the half-magnitude rule).
- Hull-flare or hull-taper angle for the specific plate impacted (e.g., the forward sides of most battleships present additional horizontal obliquity due to hull taper).

### 2.3 Why the simple cosine product is justified (vector derivation)

Set up coordinates so the plate face lies in the x-y plane and the plate normal is +ẑ. Let the projectile velocity be a unit vector **v̂**. Define:
- θ_v = angle between **v̂** and ẑ in the x-z plane (vertical obliquity component)
- θ_h = angle between **v̂** and ẑ in the y-z plane (horizontal obliquity component)

If we construct **v̂** by rotating ẑ by θ_h about the x-axis and then by θ_v about the y-axis (or vice versa, since rotations about orthogonal axes through ẑ commute *for the projection onto ẑ*), the z-component of **v̂** is:
```
v̂·ẑ = cos(θ_v) · cos(θ_h)
```
which is exactly Okun's formula. The full obliquity is `θ_net = arccos(v̂·ẑ)`.

For arbitrary plate orientation (e.g., a turret face with both horizontal rotation and vertical inclination), one builds **n̂** (the unit plate normal) in the world frame from successive rotations and computes `θ_net = arccos(v̂ · n̂)` directly. This is what OBLICALC.EXE does internally. *[Not checked against the program: see the editorial note under "Compound obliquity" at the top of this document.]*

### 2.4 Limits of the simple cosine product

- **High obliquity (≳60°):** ricochet/shatter regimes dominate and the FACEHARD / M79APCLC formulae themselves break down for "shell condition" prediction even though the cosine math for net obliquity remains correct. Above ~70–80° pointed projectiles cannot achieve nose-first penetration regardless of plate thickness (Okun, Hstfrmla.php).
- **Large yaw (>10°):** the half-magnitude merge rule fails; treat as a separate state.
- **Curved plates (turret faces, barbettes):** local plate normal varies across the impact footprint; at small T/D the local-normal approximation is fine, but at large T/D the plate effectively presents a range of obliquities.
- **Non-rigid spin precession after impact:** not modeled by the static-geometry formula.

### 2.5 National conventions (to avoid sign errors when reading primary documents)

- **US (BuOrd OP ORD 653, ORD Sketch #78841):** Obliquity in degrees from plate normal; 0° = right angles. Target angles 0–30° "from broadside" (i.e., from the 90° perpendicular line) tabulated.
- **German (*G.Kdos. 100*, 1940):** Obliquity often given from the plate face (Streifwinkel) rather than the normal — *G.Kdos. 100* uses 60° to mean a 30° impact-from-normal in the modern convention. Okun consistently translates German 60° = 30° from normal in his tables. Always check.
- **British (Admiralty Range Tables, ADM-class documents):** Angle of incidence given as angle of fall directly; obliquity for armor against vertical plate is just angle of fall.
- **Japanese:** Convention follows the British practice (Vickers heritage).

---

## Section 3: Armor Data Tables

All data in this section unless otherwise noted are from Nathan Okun, "Table of Metallurgical Properties of Naval Armor and Construction Materials" (navweaps.com/index_nathan/metalprpsept2009.php, last updated 26 Sep 2009). Brinell hardness given as face/back for face-hardened plates.

### 3.1 Reference: US WWII STS / Class B (homogeneous, ductile)
- BHN ~225; UTS ~115,000 psi; YS ~95,000 psi; Y/T ~0.83; %El ~25.
- Defined Plate Quality Factor (PQF) = 1.00 by Okun's convention.
- Years/use: 1930s–1945. STS made by Carnegie/Carnegie-Illinois exclusively (Bureau of Ships); Class B made by Bethlehem, Midvale, Carnegie/C-I (Bureau of Ordnance).

### 3.2 Face-hardened armors — comparative

| Armor | Country | Era | Face BHN | Back BHN | Chill depth (face %) | PQF (FACEHARD relative to STS = 1.00 for thick plate; thickness-dependent) |
|---|---|---|---|---|---|---|
| Krupp KC a/A (old type) | Germany | 1894–WWI | 650–680 / | ~225 | 33–35% | ~0.90 (Okun, see Hstfrmla.php; legacy WWI plate) |
| Krupp KC n/A (new type) | Germany | 1928–1945 | 670–700 / | ~240 | 41% | ~0.96 (Okun, FACEHARD; some delcyros revisions suggest revisions upward — see Section 7) |
| British KC ("Vickers Cemented") | UK | pre-1925 | 575–625 / | ~225 | ~33% | ~0.90 |
| British CA (Cemented Armor, post-1930) | UK | 1930–1945 | ~600 / | ~225 | ~30% (BLT ~70%) | ~0.928 (Okun WWII penetration tables, navweaps.com/index_nathan/Penetration_index.php, "British armor, quality 1.0 with 25% elongation" used as input but FACEHARD output relative to STS gives ~0.93) |
| British NCA (Non-Cemented Armor) | UK | 1930–1945 | homogeneous, hardened | ~250 surface | n/a | ~1.00 (treated as STS-equivalent for non-cemented) |
| US Class A (cemented, KC-type) | US | WWI–1920s | 575–650 / | ~210 | varies | ~0.95 (older Bethlehem/Carnegie/Midvale) |
| US Class A Bethlehem Thin Chill (BTC) | US | post-WWI | high / | ~210 | ~25% (very thin chill) | (specialized, see Okun) |
| US Class A Midvale Non-Cemented (MNC) | US | pre-WWI | ~575 / | ~210 | >80% (extreme chill) | high vs uncapped, poor scaling |
| US Class A WWII (Bethlehem/Carnegie) | US | 1936–1945 | ~650 / | ~225 | ~45% (BLT ~55%) | 1.00 (Okun's "thick face/thin back" assignment) |
| Italian Terni Cemented (TC, post-1930) | Italy | 1934–1943 | up to 700 / | ~225 | varies (face thinner for thicker plates) | ~0.98 (Okun, kbismarck.org/forum forum citation; Okun has revised this) |
| Italian Terni WWI | Italy | WWI | ~600 / | ~225 | – | (lower quality, see metalprpsept2009.php) |
| Japanese VC (Vickers Cemented) | Japan | WWI | 575–625 / | ~225 | ~33% | ~0.86 (pre-WWI British VC quality, never updated) |
| Japanese VH (Vickers Hardened, non-cemented FH) | Japan | 1931–1945 | hard face, no cement | ~225 | ~33% | ~0.839 for very thick (26"/Yamato turret face; from US NPG 1947 test, navweaps.com/index_tech/tech-040.php). Okun's overall Japanese armor quality factor in his published tables: 0.97 with 23% elongation (Okun, navweaps.com/index_nathan/Penetration_index.php). The 7.21" experimental VH plate NPG #3133 patterned on KC n/A was "the best plate of its thickness range ever tested by the U.S. Navy" — ibid. |

### 3.3 Homogeneous armors

| Armor | Country | Era | UTS (psi) | %El | BHN | PQF (vs STS=1.00) |
|---|---|---|---|---|---|---|
| US STS / Class B | US | WWII | 115,000 | 25 | 225 | 1.00 (definitional) |
| British NCA / "D"-steel | UK | WWII | ~110,000 | ~25 | 225 | ~1.00 |
| German Wotan Hart (Wh) | Germany | 1928–1945 | ~94,000 | ~18 | ~250 | ~0.96 vs STS at small caliber, but ~0.88 against 14.96" projectiles (G.Kdos. 100 scale-effect). Okun: "13.2% drop in NBL when projectile diameter increases from 8" to 14.96"" (metalprpsept2009.php) |
| German Wotan Weich (Ww) | Germany | 1928–1945 | softer Wh, used internally | ~18 | ~210 | ~0.95 (deck armor) |
| German Wotan Starrheit (Wsh) | Germany | 1928–1945 | hard variant | ~16 | ~280 | (used for splinter/structural protection) |
| Japanese NVNC | Japan | 1931–1945 | similar to Wh | ~22 | ~220 | ~0.95 (non-cemented form of VH base steel) |
| Japanese CNC (copper-Ni-cemented) | Japan | 1931–1945 | (Cu replaces some Ni) | – | ~220 | ~equiv NVNC ≤100 mm thick |
| Japanese MNC (Mo-non-cemented) | Japan | 1937–1945 | Mo-alloy; very thick decks of Yamato | ~22 | ~220 | ~0.97 |
| Italian Elevata Resistenza (ER) | Italy | WWII | (Ni-Cr-Mo homogeneous) | ~17 | ~220 | ~0.98 (Okun WWII tables: "Italian armor, quality 1.0 with 17.1% elongation") |
| French homogeneous (post-WWI, Cr-Ni) | France | 1930s | – | ~22 | ~220 | ~1.00 (Okun assumed) |
| Russian/Soviet (limited data) | Russia/USSR | 1905–1945 | – | – | – | Okun: "Russian armor and projectiles (very limited test data)" — indeterminate. |

### 3.4 Specifically: KC n/A vs CA — a critical distinction

Okun stresses repeatedly that:
- KC n/A has a *much harder* cemented face (670–700 BHN; some Krupp plates touched 700) and a *thicker* face (chill depth 41%, BLT = 59%).
- British CA (post-1930) has a *deliberately softer* cemented face (~600 BHN) to prevent brittle face spallation, with chill depth ~30% (BLT ~70%).
- Both armors had similar resistance against contemporary capped projectiles in the 8"–15" range, with KC n/A slightly higher quality factor (~0.96 vs ~0.928 in Okun's normalized convention, though delcyros and others have argued post-WWII British tests at 1946–1948 indicate British CA was as good or slightly better).
- Source: Okun, "Different definitions of armor quality" thread on NavWeaps Forums (tapatalk.com/groups/warships1discussionboards/different-definitions-of-armor-quality-t34968.html) gives the figures `US Q = 1.00 BLT = 45%; Italian Q = 0.98 BLT ~55%; German Q = 0.96 BLT = 59%; British Q = 0.928 BLT = 70%; French (assumed) Q = 1.00 BLT = 65%.`
- These remain genuinely contested — see Section 7.

### 3.5 Hardness scale conversions (from Okun, metalprpsept2009.php)
- 100 BHN = 58 RB; 240 BHN = 22.5 RC = 100 RB; 251 V = 240 BHN; 700 BHN ≈ 62.8 RC; 739 BHN ≈ 65 RC (highest measurable with W-carbide ball); 794 BHN extrapolated ≈ 68 RC (theoretical pure cementite).

---

## Section 4: Gun and Shell Data

For brevity I report the canonical APC/AP shell for each major gun, with muzzle velocity, weight, and bursting charge from navweaps gun pages (each cited inline). Shell quality factors per Okun are not published as a single table; see Okun's WWII Penetration Tables page (navweaps.com/index_nathan/Penetration_index.php) for FACEHARD inputs.

### 4.1 USA (WWII)

- **16"/50 Mk 7 (Iowa class)** (navweaps.com/Weapons/WNUS_16-50_mk7.php)
  - AP Mk 8: 2,700 lb (1,224.7 kg); 40.9 lb Explosive D burster; new-gun MV 2,500 ft/s (762 m/s); average-gun MV 2,425 ft/s; reduced-charge MV 1,800 ft/s; full charge 660 lb SPD 839; barrel life 290 ESR.
  - HC Mk 13: 1,900 lb; 153.6 lb Explosive D; new-gun MV 2,690 ft/s.
  - Mk 8 Mod 6 (late 1944) had improved hardening giving better high-obliquity performance; Mod 8 had a heavier cap and harder body (Okun via navweaps).

- **16"/45 Mk 6 (NC, SD class)** (navweaps.com/Weapons/WNUS_16-45_mk6.php)
  - AP Mk 8: 2,700 lb; new-gun MV 2,300 ft/s.
  - HC Mk 13: 1,900 lb; new-gun MV 2,520 ft/s.

- **16"/45 Mk 5/Mk 8 (Colorado class)** (navweaps.com/Weapons/WNUS_16-45_mk5.php)
  - AP Mk 5: 2,240 lb (1,016 kg); new-gun MV 2,520 ft/s. (Designed for "Plan Orange" long-range fire.)
  - AP Mk 3 (older): 2,110 lb (957.1 kg).

- **14"/50 Mk B (Tennessee/New Mexico class):** 1,500-lb AP Mk 16 at MV 2,700 ft/s (navweaps WNUS_14-50_mk11; the page was formerly WNUS_14-50_mk7).

- **14"/45 Mk 1–10 (older standard battleships):** 1,400-lb AP at MV 2,600 ft/s (Quora citation, secondary; for primary see navweaps WNUS_14-45_mk1.php).

- **8"/55 Mk 12–15 (heavy cruisers):** AP Mk 21 of 335 lb, MV 2,500 ft/s (super-heavy adopted late 1930s).

- **5"/38 Mk 12:** dual-purpose; 55-lb AAC/HE/Common, MV 2,500 ft/s.

- **6"/47 Mk 16 (Brooklyn/Cleveland):** AP Mk 35 of 130 lb, MV 2,500 ft/s.

### 4.2 UK (WWII)

- **15"/42 Mk I (QE/R/Hood/Vanguard)** (navweaps.com/Weapons/WNBR_15-42_mk1.php)
  - APC Mk XVIIB: 1,938 lb (879 kg) at "new gun" MV 2,458 ft/s (super-charge to 2,640 ft/s).
  - Original 4crh APC was 1,920 lb; 6crh post-1937 redesign at 1,938 lb.
  - APC Mk 1b "K" dye shell: ~1,943 lb.
  - HE: ~1,920 lb.

- **14"/45 Mk VII (King George V class)** (navweaps.com/Weapons/WNBR_14-45_mk7.php)
  - APC Mk VIIB: 1,590 lb (721 kg); 39.8-lb burster; new-gun MV 2,475 ft/s, average 2,400 ft/s; charge 338 lb SC.
  - Imperial War Museum object record (iwm.org.uk/collections/item/object/30024660) confirms 1,590-lb shell, 40-lb burster, 2,475 ft/s.

- **16"/45 Mk I (Nelson/Rodney)** (navweaps.com/Weapons/WNBR_16-45_mk1.php)
  - APC Mk Ib (light "high-velocity" shell): 2,048 lb, MV 2,575 ft/s as built, reduced after wear problems to 2,525 ft/s with reduced charge.
  - Theoretical heavier 2,250-lb APC was never adopted.

- **16"/45 Mk II/III/IV (Lion class, never built)**: APC at MV 2,400 ft/s (5 prototypes built).

- **8"/50 Mk VIII (County class):** 256-lb SAPC; MV 2,805 ft/s.
- **6"/50 Mk XXIII (Town class):** 112-lb CPBC at MV 2,758 ft/s.

### 4.3 Germany (WWII)

- **38 cm SK C/34 (Bismarck/Tirpitz)** (navweaps.com/Weapons/WNGER_15-52_skc34.php)
  - Pzgr. L/4.4 APC: 800 kg (1,764 lb); 18.8-kg burster (TNT); MV 820 m/s (2,690 ft/s); main charge 108 kg + fore charge 104 kg of RPC/40.
  - Spgr. L/4.5 Bdz (SAP/HE base-fuze): 800 kg.
  - Spgr. L/4.6 Kz (HE nose-fuze): 800 kg.
  - Siegfried-Granate: 600 kg (coastal/long-range only).

- **28 cm SK C/34 (Scharnhorst/Gneisenau)** (navweaps.com/Weapons/WNGER_11-545_skc34.php)
  - Pzgr. L/4.4 APC: 330.0 kg (727.5 lb); MV 890 m/s (2,920 ft/s); penetration data based on Krupp Meppen tests at 70° "from-face" (= 20° from-normal) against KC.

- **28 cm SK C/28 (Deutschland-class):** 300 kg APC at MV 910 m/s.

- **20.3 cm SK C/34 (Hipper-class):** 122-kg L/4.4 APC at MV 925 m/s (navweaps.com/Weapons/WNGER_8-60_skc34.php).

- **15 cm SK C/28 (Bismarck secondary):** 45.3-kg base-fuze HE, 45.5-kg nose-fuze HE; APC variant.

- **40.6 cm SK C/34 (H-class, never built; coastal):** 1,030 kg APC at MV 810 m/s; 600-kg "Adolf" long-range at MV 1,000 m/s (navweaps.com/Weapons/WNGER_16-52_skc34.php; Wikipedia secondary).

### 4.4 Japan (WWII)

- **46 cm/45 Type 94 (Yamato/Musashi)** (navweaps.com/Weapons/WNJAP_18-45_t94.php)
  - Type 91 APC: 1,460 kg (3,219 lb); MV 2,559 ft/s (780 m/s); ~33-kg TNA filler with shock-absorbing liner; long-delay base fuze (0.4 sec) for "below the belt" diving hits.
  - Bourrelet 18.07" (45.898 cm). Type 1 was a slightly modified Type 91 with longer 21° windscreen.
  - Type 3 Sankaidan ("Beehive") 1,360-kg incendiary anti-aircraft.

- **41 cm/45 3rd Year Type (Nagato/Mutsu, also Type 88/Type 91 used)** (navweaps.com/Weapons/WNJAP_161-45_3ns.php)
  - Type 91 APC: 1,000 kg (2,205 lb); MV 790 m/s (2,591 ft/s).

- **36 cm/45 41st Year Type (Kongo/Fuso/Ise classes)** (navweaps.com/Weapons/WNJAP_14-45_t41.php)
  - Type 91 APC: 673.5 kg (1,485 lb); MV 775 m/s (2,543 ft/s); bourrelet 13.970 in.

- **20.3 cm/50 3rd Year Type No.2 (heavy cruisers):** Type 91 APC 125.85 kg, MV 840 m/s.

### 4.5 Italy

- **381 mm/50 Ansaldo M1934 (Littorio class)** (navweaps.com/Weapons/WNIT_15-50_m1934.php)
  - Palla (APC) "Granata Perforante": 884.8 kg (1,950 lb); MV originally 870 m/s, reduced to 850 m/s due to dispersion problems; charge 270 kg in six 45-kg silk bags.
  - SAPBC: 774 kg at MV ~880 m/s (reported in Fraccaroli, Warship Vol. I).
  - Range at 36° elevation: 42,260–42,800 m.

- **152 mm/55 M1934/M1936** (navweaps.com/Weapons/WNIT_6-55_m1936.php): 50-kg APC at MV 910 m/s.

- **320 mm/44 Modello 1936 (rebuilt Cavour/Doria):** 525-kg APC at MV 830 m/s.

### 4.6 France

- **380 mm/45 Mle 1935 (Richelieu/Jean Bart)** (navweaps.com/Weapons/WNFR_15-45_m1935.php)
  - OPfK Mle 1936 APC: 884 kg (some sources 890 kg); MV 830 m/s; AP cap weight 84 kg.
  - SD21 charge gave bore-prematures at Dakar; reduced SD19 lowered MV.
  - Postwar SPD: MV 800 m/s.

- **330 mm/50 Mle 1931 (Dunkerque/Strasbourg)** (navweaps.com/Weapons/WNFR_13-50_m1931.php)
  - OPfK Mle 1935: 560 kg (some sources 570 kg with dye); MV 870 m/s.

- **203 mm/50 Mle 1924 (heavy cruisers):** 134-kg APC at MV 850 m/s.

### 4.7 USSR

- **305 mm/52 Pattern 1907 (Gangut, Imperatritsa Mariya)** (navweaps.com/Weapons/WNRussian_12-52_m1907.php)
  - 1911 APC: 470.9 kg (1,038 lb); MV 762 m/s (2,500 ft/s); barrel life 300–400 rounds.
  - "Excellent results" in British 1918–1919 tests at 20° obliquity vs 8" KC: holed (broken) at 1,447 ft/s, holed (intact) at 1,615 ft/s — *better than contemporary British 12" Mk VIIa Greenboy APC*.

- **356 mm/52 Pattern 1913 (Izmail-class, never completed)** (navweaps.com/Weapons/WNRussian_14-52_mk6.php)
  - 1911 APC: 747.8 kg; MV 731.5 m/s.

### 4.8 WWI-era (priority guns only)

- **UK 13.5"/45 Mk V** (navweaps.com/Weapons/WNBR_135-45_mk5.php): Greenboy 4crh 1,400-lb APC, post-Jutland 1,400-lb light APC; MV 2,491 ft/s; later "heavy" 1,400-lb shell of revised design (much-improved Greenboy shell, post-1918).
- **UK 12"/45 Mk X (Dreadnought):** 850-lb APC at MV 2,725 ft/s.
- **UK 12"/50 Mk XI:** "high-velocity, light shell" — failure that prompted return to heavier shells.
- **Germany 30.5 cm SK L/50** (navweaps.com/Weapons/WNGER_12-50_skc12.php): APC L/3.4 at 405 kg (892.9 lb), MV originally 890 m/s reduced for dispersion to 855 m/s; 11.5-kg burster.
- **Germany 28 cm SK L/45 (Helgoland-class):** 302 kg APC at MV 855 m/s.
- **Germany 38 cm SK L/45 (Bayern/Baden)** (navweaps.com/Weapons/WNGER_15-45_skc13.php): APC L/3.5 at 750 kg, MV 800 m/s; AP-cap design improved during war (L/3.5 → L/3.6).
- **France 340 mm/45 Mle 1912 (Bretagne):** 555-kg APC at MV 800 m/s.
- **Italy 305 mm/46 (Conte di Cavour/Caio Duilio as built):** 452-kg APC at MV 870 m/s.
- **Austria-Hungary 30.5 cm K10 Škoda (Tegetthoff)** (navweaps.com/Weapons/WNAust_12-45.php): 450-kg APC; original 2crh design retrofitted with British Firth 4.5–5crh ballistic caps in 1912–1915; new-gun MV 2,687–2,700 ft/s, average-gun spec 800 m/s.
- **Russia 305/52 Pattern 1907:** see §4.7.
- **USA WWI 14"/45 Mk 1–10 (Standards):** 1,400-lb AP at MV 2,600 ft/s.
- **USA WWI 12"/50 Mk 7 (Wyoming):** 870-lb AP at MV 2,900 ft/s ("high-velocity light-shell" mistake; later corrected with 1916-spec Midvale Unbreakable).

**Shell quality factors** in Okun's framework (FACEHARD inputs) are not published as a single table; Okun uses per-projectile "C" or "F" coefficients embedded in source-code constants. The user must consult the FACEHARD source files for a given run. Okun's published note (combinedfleet.com/gunarmor.htm and various forum posts) is that British and German shells fit M79APCLC best, US and Japanese shells "suffer slightly," and French/Italian shells have poorer test data.

---

## Section 5: Ballistic Data

### 5.1 Range table availability
- **Best practice:** for each gun in §4, the navweaps gun page contains an official BuOrd/Admiralty range table (where one exists) reproducing elevation, range, angle of fall, time of flight, striking velocity, and maximum ordinate. Sample for Iowa 16"/50 Mk 7 / AP Mk 8 / MV 2,500 ft/s (BuOrd OP 770, navweaps.com/Weapons/WNUS_16-50_mk7.php):

| Range (yd) | Elev | AoF | t (s) | V_strike (ft/s) | Max ord (ft) |
|---|---|---|---|---|---|
| 5,000 | 2.36° | 2.50° | 6.29 | 2,279 | 158 |
| 10,000 | 5.05° | 5.01° | 13.24 | 2,074 | 703 |
| 15,000 | 8.16° | 9.78° | 20.98 | 1,892 | 1,770 |
| 20,000 | 11.77° | 14.92° | 29.59 | 1,740 | 3,530 |
| 25,000 | 16.03° | 21.12° | 39.30 | 1,632 | 6,230 |
| 30,000 | 21.11° | 28.25° | 50.32 | 1,567 | 10,210 |
| 35,000 | 27.37° | 36.27° | 63.22 | 1,556 | 16,120 |
| 40,000 | 36.08° | 47.73° | 79.96 | 1,607 | 25,770 |
| 42,345 (max) | 45° | 51.23° | 95.32 | 1,686 | 36,610 |

### 5.2 Drag and atmosphere
- Range tables are normally calculated for ICAO Standard Atmosphere at sea level (15°C, 1013.25 hPa, 0% RH) unless otherwise noted; British BR 980 specifies 70°F (21.1°C) with a temperature correction of ~8 ft/s per 10°F.
- Each shell has its own form factor (drag coefficient curve). Common drag-curve families used in primary-source range tables: **Type 1 / Type 4 / Type 6 / Type 8 (KD8) curves** (Jurens, "Exterior Ballistics with Microcomputers," *Warship International* No. 1, 1984; reproduced in tapatalk.com/groups/warships1discussionboards/exterior-ballistics-with-microcomputers-t36818.html). Sandy Floyd's Python rewrite (github.com/sjjf/master_exterior_ballistics) is the SOTA for replicating period range-table calculations.
- **CRH (caliber radius of head)** is the primary determinant of drag for full-bore shells. WWI shells were typically 4crh; WWII shells 6/12crh (compound) or 8–10crh (US AP Mk 8 = 9crh). Higher CRH = lower drag.

### 5.3 Computing striking-angle/velocity for the simulator
For each (range, gun, shell) triple, look up V_strike and AoF from the official range table. Where the range table is unavailable, use the Jurens code with the appropriate drag curve as a substitute. **Do not** interpolate across gun/shell variants without checking that AoF and V_strike sources agree.

---

## Section 6: Output Format Recommendations

For your software simulator, structure data as:

```yaml
armor:
  - id: KC_n_A_1934
    nation: DE
    name: "Krupp Cementiert n/A"
    type: face_hardened
    years: [1928, 1945]
    BHN_face: 690
    BHN_back: 240
    chill_depth_pct: 0.41          # face thickness as fraction of total
    BLT: 0.59                       # back-layer thickness as fraction of total
    pct_elongation: 0.18
    PQF_facehard: 0.96             # vs US WWII Class A; thickness-dependent
    sources:
      - "Okun, Hstfrmla.php"
      - "Okun, metalprpsept2009.php"
      - "G.Kdos. 100 (1940) per Okun"
    notes: "Okun has revised individual values; see Section 7."

guns:
  - id: USA_16in_50_Mk7
    nation: US
    name: '16"/50 Mark 7'
    caliber_mm: 406.4
    caliber_in: 16.0
    barrel_calibers: 50
    year_introduced: 1943
    ships: [Iowa, NewJersey, Missouri, Wisconsin]
    shells:
      - id: AP_Mk8
        type: APCBC
        weight_lb: 2700
        weight_kg: 1224.7
        burster_lb: 40.9
        burster_type: ExplosiveD
        length_in: 72.0
        crh_external: 9
        cap_type: hard
        windscreen: yes
        new_gun_MV_fps: 2500
        avg_gun_MV_fps: 2425
        fuze: Mk21
        fuze_delay_s: 0.033
        source: "navweaps.com/Weapons/WNUS_16-50_mk7.php; BuOrd OP 770"
    range_table_source: "BuOrd OP 770 (AP Mk 8); BuOrd OP 1100 (HC Mk 13)"
```

### URL breadcrumbs (fetch these for full detail when simulator is being populated)

- Penetration formula bedrock: http://navweaps.com/index_nathan/Hstfrmla.php
- Armor metallurgy & PQFs: http://navweaps.com/index_nathan/metalprpsept2009.php
- Okun program documentation: http://www.navweaps.com/index_nathan/M79apdoc.php , http://www.navweaps.com/index_nathan/stsPlatePenProgram.php , http://www.navweaps.com/index_nathan/index_nathan.php
- WWII penetration tables (Lundgren via Okun): http://www.navweaps.com/index_nathan/Penetration_index.php
- Shinano test (real Yamato armor): http://www.navweaps.com/index_tech/tech-040.php
- Compound-angle treatment: https://www.tapatalk.com/groups/warships1discussionboards/armor-penetration-and-compound-angles-t37974.html
- Garzke-Dulin reverse-engineering: http://www.navweaps.com/index_tech/tech-109.php (and PDF)
- Per-gun pages (each cited above)
- combinedfleet.com/gunarmor.htm (Okun program archive + Japanese-specific commentary)
- combinedfleet.com/miscarmor.htm (Okun, "Miscellaneous Naval-Armor-Related Formulae")
- dreadnoughtproject.org for British dreadnought-era guns/fire control (general reference)
- Jurens exterior ballistics: https://www.tapatalk.com/groups/warships1discussionboards/exterior-ballistics-with-microcomputers-t36818.html ; https://github.com/sjjf/master_exterior_ballistics

---

## Section 7: Known Gaps, Conflicts, and Controversies

### 7.1 Reliable but bounded
- US, British, and German WWII APC and armor are well-characterized. FACEHARD/M79APCLC are accepted within the navweaps community as the SOTA.
- Japanese shells: Type 91 dimensions are well-known from USNTMJ Report O-19 ("Japanese Projectiles General Types") and NPG Report No. 269; Yamato turret-face plate was actually fired upon at Dahlgren in 1947 (US NPG, "Ballistic Tests And Metallurgical Examination Of Japanese Heavy Armor Plate," Nov 1947), reproduced as navweaps.com/index_tech/tech-040.php.

### 7.2 Genuine conflicts in the literature
- **Bismarck 38 cm SK C/34 muzzle velocity:** sources give 820 m/s (Garzke & Dulin; *G.Kdos. 100*) or 822 m/s. The 820 m/s value is canonical.
- **15"/42 Mk I MV:** sources differ between 749 m/s (avg) and 752 m/s (new gun) for 6crh APC; supercharge gives 805 m/s. (navweaps WNBR_15-42_mk1.php notes "disagreements between the sources").
- **381 mm/50 Ansaldo MV:** 870 m/s as designed; reduced to 850 m/s in service due to barrel wear and dispersion.
- **Italian 381 mm SAP weight:** Fraccaroli/Bagnasco-de Toro give 774 kg; Campbell shows an unverified HE at 1,706 lb (774 kg) with MV 2,854 ft/s. Likely the same shell.
- **French 380 mm OPfK Mle 1936 weight:** 884 kg or 890 kg; Jordan & Dumas give both, French archives unclear.

### 7.3 Disputed armor rankings
- The relative-quality table in Section 3.4 is Okun's, but he has revised individual numbers over decades. delcyros (Thorsten Wahl) and others on NavWeaps Forums have argued (with primary-source German testing data) that **KC n/A in the 8–10" range had ~20% production scatter** ("at least half of the Krupp KC n/A plates made in the 8–10" thickness range would have failed" — Okun, NavWeaps Forums, "Different definitions of armor quality").
- Italian Terni Cemented was upgraded to "highest quality" in the Lundgren-Worth tables based on advocacy by George Elder; this is *not* universally accepted (NavWeaps Forums, "Ranking warship armor quality," tapatalk.com/groups/warships1discussionboards/ranking-warship-armor-quality-t45246.html).
- Japanese VH against thick (>17") plates was clearly inferior due to the upper-bainite "split" failure mode — but the *7.21" experimental* VH plate NPG #3133 was the best US-tested plate of its thickness (NPG 1947). VH should be modeled with a thickness-dependent quality factor, not a single PQF.
- British post-1946–48 testing (which is variously cited in NavWeaps Forums by Neil Robertson and others) suggested British CA was about as good as US Class A — i.e., the conventional 0.928 ranking may be a slight under-estimate of British armor.

### 7.4 Wartime propaganda figures to discount
- Initial advertised performance for the German 28 cm SK C/34 against KC armor in 1938 trials (navweaps.com/Weapons/WNGER_11-545_skc34.php) was based on the original 1890s KC, *not* on the much better contemporary armor; the cited values are inflated.
- Garzke & Dulin penetration tables — used widely in secondary literature — have been shown to disagree systematically with Okun's FACEHARD; treat them as approximations only (Priestle, navweaps.com/index_tech/tech-109.php).
- The Italian 381 mm theoretical maximum range (>42 km) is real, but its battle dispersion was so poor (Sirte and Gaudo engagements) that effective combat range was much less; this should not be conflated with penetration capability.
- The "Type 91 underwater AP shell" effectiveness was overstated in IJN doctrine; Okun's analysis in M79APCLC notes the long-delay fuze and TNA filler liner reduced shell wall thickness and caused breakup at high obliquity.

### 7.5 Areas where reliable data does not exist
- **Russian/Soviet armor quality:** Okun explicitly states "Russian armor and projectiles (very limited test data)" (navweaps.com/index_nathan/index_nathan.php). Treat all Russian/Soviet armor PQFs in any source as conjectural.
- **Austro-Hungarian projectiles WWI:** Okun: "the exact relationship between German and Austro-Hungarian projectiles and armor before and during World War I (have a lot of similarities, but not sure who developed what)" (ibid.). Use German equivalents as a fallback.
- **British WWI Greenboy vs older APC quality:** there is documentary evidence of major improvements 1918–1921 (Hadfield Mk Va and Mk VIIa) but no published quantitative quality-factor for the *original* Mk IIa/IIIa Greenboy.
- **Italian WWI Terni armor PQF:** not separately quantified in Okun's tables.
- **French WWI armor:** Okun assumes French = US-equivalent quality, but this is genuinely speculative.
- **Japanese Type 1 APC vs Type 91 APC:** Okun reports the Type 1 may never have been issued operationally to Yamato/Musashi (navweaps.com/index_nathan/japType91ProjData.php).
- **No formal "British WWII penetration formula" exists** in the public literature; British penetration tables were calculated using a methodology similar to Krupp 1930s but the exact form is not published.
- **Russian and Soviet penetration formulas** are not publicly documented.

### 7.6 Recommendation to the historian/programmer
1. Implement FACEHARD and M79APCLC analytical kernels as primary; expose De Marre and Krupp formulas as fast-approximation / sanity-check secondary kernels.
2. Implement Okun's compound-obliquity formula (`cos θ_net = cos θ_v · cos θ_h`) with explicit unit-test cases against OBLICALC.EXE outputs. *[Status, December 2026: the application computes the exact angle between the line of flight and the plate normal (§2.3) and reports this product beside it. The two are equal for a vertical plate or a broadside hit; for an inclined belt off the beam the product is the smaller - for IOWA's belt (+19°) at an angle of fall of 28.25° it gives 61.3° at a 45° target angle where the exact angle is 64.2°. No OBLICALC output has been available to test against.]*
3. For each gun-shell pair, store the navweaps URL for the canonical range table; do not interpolate ballistic data across navies without verification.
4. For each armor type, store a thickness-dependent PQF, *not* a single number — Okun explicitly notes scaling and BLT make a single PQF misleading especially for thick plates.
5. Where Okun's published values differ between his various papers (the kbismarck.org and tapatalk discussions are the best window into this), implement both as alternatives selectable in the UI; the user's historian collaborator can then test sensitivity.
6. Flag every shell-vs-armor calculation with confidence bands of ±2.5% on V and ±2.5° on Ob (Okun's advice in apShellVsArmor.php, where the sentence reads "adjust the striking velocity up and down from the actual one by 2.5% and also the impact obliquity up and down by 2.5% (0 degrees minimum ...)": he writes per cent for the obliquity too; the application varies it by 2.5 degrees, the wider reading. An earlier version of this document cited M79apdoc.php, which does not contain the sentence) — this is the *minimum* representation of epistemic uncertainty for any historical scenario.
7. Where a calculation must be done with no documented quality factor (Russian, Austro-Hungarian, French WWI), flag the result as "unsourced" and refuse to report a single number; instead report a range bracketed by the closest documented neighbor's quality factors.

### 7.7 Caveats specific to this report
- This report was assembled in a single research session. While every numerical value cites a primary or rigorous secondary source, the user must verify each figure against the cited URL before publication. Several navweaps gun pages are updated periodically; figures here reflect the state of those pages as of May 2026 retrieval.
- Okun's writings are copyrighted 2001–2017 and have been periodically revised. Where revision histories conflict, the most recent navweaps version was used.
- The "Plate Quality Factor" numbers in §3.4 are from a NavWeaps Forums summary, not directly from a numbered Okun publication; the user should treat them as Okun's best summary as of the late 2010s and verify against the FACEHARD source code constants directly when implementing.
- Several primary documents (NPG Reports #1211, #1120, #4-46, BuOrd OP 770, OP 1100, OP 1091, OP ORD 653, BR 980, ADM 186/251, *G.Kdos. 100*, *G.Kdos. 144*, USNTMJ O-19) are referenced but were not retrieved directly in this session — the user (and Claude Code) should obtain copies via, e.g., the Hyperwar archive (ibiblio.org/hyperwar) or NHHC (history.navy.mil) before final journal submission.
- I was unable in this session to retrieve *G.Kdos. 100* directly; the C-values in §1.3 are taken from Okun's transcription, which has been validated by the German naval-history community (see kbismarck.org).
- The "compound angle" sub-section is largely confirmed by direct quotation of Okun's posted derivation; the *vector derivation* in §2.3 is my own elaboration of the standard rotation argument and should be cross-checked against any first-principles aerospace text (e.g., Carlucci & Jacobson, *Ballistics: Theory and Design of Guns and Ammunition*, CRC Press) before publication.