# U.S. Naval Technical Mission to Japan reports O-16 "Japanese Heavy Armor" and O-19 "Japanese Projectiles — General Types"

Files:
- `usntmj_o16_japanese_armor_acceptance_spec.csv` — 32 rows: Japanese armor acceptance-test velocities (SPECIFICATION).
- `usntmj_o19_type91_projectile_proof_conditions.csv` — 5 rows: Type 91 AP projectile proof conditions actually used (SPECIFICATION,
  with the report's statement of the margin above the limit velocity).
- `usntmj_o19_table18_type91_penetrating_capabilities.csv` — 5 rows: Table XVIII "Penetrating Capabilities" (meaning not defined).
- `usntmj_o16_20cm_type91_limit_FM_vs_obliquity.csv` — 10 rows: limit "Figure of Merit" vs obliquity for the 20 cm Type 91 against
  homogeneous armor (a Japanese summary of measured limits).
- `usntmj_type91_projectile_data.csv` — 10 rows: Type 91 dimensions/weights (O-19 Table IX; O-16 p. 17).
Builder: `tools/build_trial_csv_small_sets.py` (function `usntmj`).

## Sources (retrieved 2026-12-17 from fischer-tropsch.org; scanned, no text layer; read by eye)
- U.S. Naval Technical Mission to Japan, Report **O-16**, "Japanese Heavy Armor" (Ordnance Targets), 56 pp. (RESTRICTED, since
  released): https://www.fischer-tropsch.org/primary_documents/gvt_reports/USNAVY/USNTMJ%20Reports/USNTMJ-200E-0184-0239%20Report%200-16.pdf
  Used: pp. 17–21 (K. Ballistic Tests), Enclosure (B) pp. 29–33 ("Translation of Specifications for the Inspection and Testing of
  Armor Plate"). PDF page = report page + 2 (PDF p. 19 and p. 20 are both report p. 18).
- Report **O-19**, "Japanese Projectiles — General Types", 73 pp.:
  https://www.fischer-tropsch.org/primary_documents/gvt_reports/USNAVY/USNTMJ%20Reports/USNTMJ-200E-0344-0416%20Report%200-19.pdf
  Used: Table IX (p. 30), pp. 50–52 and 55 (M. Ballistic Test), Table XVII (p. 52), Table XVIII (p. 53, printed sideways).
- Copyright: US Government works, public domain.
- Index page: http://www.fischer-tropsch.org/primary_documents/gvt_reports/USNAVY/USNTMJ%20Reports/USNTMJ_toc.htm

## Conventions
- Obliquity: O-16 Enclosure (B) defines "impact angle means the angle of intersection of the trajectory and the normal to the plate
  surface" — from the NORMAL (same as the repo). Standard: vertical protection 20° (30° when the 46 cm projectile was used); horizontal
  protection 55° (65° for plates under 50 mm).
- Velocities are printed in m/s; `*_fps_CONVERTED` columns multiply by 3.28084 (O-19 p. 52 prints its own f/s values, kept as printed).
- Japanese DeMarre "critical velocity": `Vd = 1530·D^0.75·T^0.70 / P^0.50` (m/s; D, T in decimetres; P kg) ≈ `1020·D^0.75·T^0.70/P^0.50`
  (ft/s, in, lb). Limit velocity = F.M. × Vd; specification velocity = F.M.s × Vd.

## What the numbers mean
- **Armor acceptance (O-16)**: plates were fired at with Type 91 AP at the tabulated velocity and passed if (20°/30°) "the projectile
  penetrates no deeper into the plate than the shoulder of the projectile (meaning forward bourrelet ...)" or (≥ 55°) "the plate is not
  penetrated, but a fragment of the projectile may penetrate the back of the plate" — i.e. a LOWER bound on the plate's limit, with a
  much stricter (near-zero-penetration) criterion at 20° than the US "half the projectile through" rule. O-16 p. 21: "No distinction is
  made ... between face-hardened and homogeneous armor"; "most vertical armor heavier than 275mm (11") is face-hardened"; "no failures
  occurred during acceptance tests ... the specifications were too mild"; "the projectiles were tested at the same obliquities at 12%
  to 18% above the armor specification velocities".
- **Projectile proof (O-19 p. 52)**: Vs is the specification striking velocity for "a complete penetration with the explosive cavity
  intact"; "The specification velocities were claimed to be approximately 40 m/s or 130 f/s above the limit velocity except for the
  18" projectile which had close to 200 f/s margin" (p. 55) and "the F.M.s exceeds the F.M. by roughly 10 %" (p. 51). So
  limit ≈ Vs − 130 f/s (14", 16", 8") and ≈ Vs − 200 f/s (18") — *claimed by Japanese personnel, approximate*.
- **F.M. table (O-16 pp. 18–19)**: "limit F.M. values of the 20cm (8") projectile, Type 91, against homogeneous armor (NVNC and MNC)
  for all obliquities ... found in NavTechJap Document No. ND50-3178"; "based on criteria similar to that used by the U.S. Navy, i.e.,
  a major portion of the projectile penetrating with zero remaining velocity." No plate thicknesses/shots are given; the report says the
  F.M. "had a negligible variation with e/d at constant obliquity".
- **Table XVIII**: armor type/thickness/"mean impact velocity"/"striking angle" per calibre under the heading "Penetrating
  Capabilities". The table does not say whether these are proof conditions or measured averages; thickness/angle pairs coincide with
  Table XVII specification conditions (18": 560 mm at 16.5°; 14": 410 mm at 16.5°; 8": 165 mm at 30°).

## Ambiguities / source errors
- Table A prints "475mm" between the 400 mm and 350 mm rows (value 375 m/s) — evident misprint for 375 mm; kept with a flag.
- Table B prints two 50 mm rows for the 15.5 cm shell: 230 m/s (55°) and 330 m/s (65°, starred) — as printed.
- "40cm Type 94" is the 46 cm (18.1") projectile (security designation). O-16 p. 17 and O-19 Table IX differ slightly in weights
  (3210 vs 3215 lb; 2245 vs 2242; 1482 vs 1480) — both recorded.
- Table XVIII labels the 15.5 cm gun "6.1/65 cal" (the gun was 60 calibres) and gives a 60° striking angle for it, whereas Table XVII
  lists 100 mm NVNC at 30°/15° — as printed.
- Table IX "Cap & Windshield" weights "include all three components where applicable: the cap, cap-head, and windshield ... approximations
  to the nearest pound"; "?" for the 46 cm and 15.5 cm.
- O-16 Enclosure (E) (pp. 51–53) is the inventory of plates shipped to the US (JE50-31xx numbers, gauges, prior impacts) — not
  transcribed; it identifies the plates of NPG Report 5-47 (e.g. JE50-3133 7" VH "No impacts"; JE50-3109 15" VH; JE50-3113 15" VH).

## Mapping notes (written before the validation was run; what is run is in the last section)
| Rows | Kernel | Inputs | Confidence |
|---|---|---|---|
| O-19 proof: 380 mm VH / 41 cm at 20° 1575 f/s; 330 mm VH / 36 cm at 20° 1591 f/s; 410 mm VH / 46 cm at 30° 1723 f/s | FACEHARD | armor 16 (VH); projectile Japan menu 9 "30.5 & 51cm (Proposed) & 36, 41, & 46cm Type 91/1 APC with Cap Head"; D/WT from Table IX; WB ≈ WT − cap&windshield (41 cm: 2242 − 358; 36 cm: 1480 − 229). Expect FH80 effective limit ≤ Vs and NBL ≈ Vs − 130 (−200 for 46 cm). | Medium (margins are hearsay-level; plates are "VH ... with about 30% chill"). |
| O-16 side-protection table ≥ 250 mm | FACEHARD | armor 16; same projectiles. Criterion is "no deeper than the forward bourrelet" at 20° — far below NBL; compare with FH80 holing/partial limits, not NBL. | Low–medium. |
| O-16 horizontal table; 1943 modification; O-19 8"/6" proof on NVNC; F.M. table | M79APCLC | homogeneous NVNC/MNC/CNC; 20 cm and 15.5 cm Type 91 are uncapped flat-nosed bodies with cap-head (Japan menu 10 in FH80 terms) — nose shape differs from the M79 ogive | Low: trend check for obliquity dependence (F.M. 1.30 at 0° → 2.91 at 70°). |

## How it is used in the validation
O-19 proof conditions: the three VH rows are upper bounds on the Navy limit (armor entry 16, Japanese projectile entry 9;
thickness = printed millimetres / 25.4; diameter and weight from Table IX; no body weight is needed for a hard-capped shell
with its nose coverings in place). The report's "Vs is about 130 f/s above the limit" is shown beside them as a claimed limit.
O-16 side-armor table: the five rows over 275 mm with a printed velocity and an unambiguous thickness are lower bounds on the
holing and Navy limits, as VH. Everything else in these five files (horizontal protection, the 20 cm and 15.5 cm shells against
NVNC, the F.M. table, Table XVIII) is homogeneous plate or undefined and is not run.
Case construction: `tests/real_world_trials.py`. Results: `RESULTS.md` in this folder. Where two classes are named, both are run and reported; neither is preferred.
