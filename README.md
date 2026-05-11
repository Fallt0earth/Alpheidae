# Alpheidae

> The open-source successor to Nathan Okun's FACEHARD 8.0.

Academic-historian tool for simulating naval armor penetration outcomes
(1905–1945, with future expansion pre-1905). Five user-selectable
penetration kernels, compound-angle-of-impact reduction, range-table
ballistic lookup, ±2.5% V / ±2.5° Ob epistemic uncertainty bracketing,
and explicit refusal of single-value answers for armors with no
documented Plate Quality Factor.

The name is taken from *Alpheidae*, the pistol-shrimp family — the
snapping-claw shockwave is a fitting metaphor for armor-piercing
ballistics. The historical centrepiece is Okun's **FACEHARD** algorithm,
faithfully ported from QuickBASIC and validated bit-for-bit against his
original compiled binary; the original `FACEHD80.EXE` is preserved
verbatim in the `Okun-Preservation-Bundle` that ships alongside this
application.



## Acknowledgments

Alpheidae stands on the shoulders of two foundational figures in
naval ballistics and armor research:

- **W. J. Jurens** — His 1984 article *"Exterior Ballistics with
  MICROCOMPUTERS"* (Warship International No. 1, 1984) provided the
  algorithmic foundation for this project's exterior ballistics module.
  The drag function tables (KD1, KD7, KD8) are transcribed from that
  article (KD2 omitted — the article's KD2 column is byte-identical to
  KD8, almost certainly a 1984 typesetting error; documented in
  `Docs/exterior_ballistics_provenance.md`). Jurens granted permission
  for non-commercial reproduction of his program; this implementation is
  independent Python 3 work written from his published specification.

- **Nathan Okun** — His decades of work on naval armor
  penetration, distributed via NavWeaps.com (Tony DiGiulian's site),
  is the basis of this project's FACEHARD and M79APCLC porting work.
  The algorithms, projectile data tables, and armor quality factors
  derive from Okun's published articles. This implementation is
  independent Python work; Okun's compiled binaries were not
  decompiled.

Anyone redistributing or building on Alpheidae is asked to preserve
these acknowledgments out of respect for the underlying work.

## Features

- **Five penetration kernels**, user-selectable per calculation:
  - **FACEHARD** (Okun, faithful port) — face-hardened armor
  - **M79APCLC** (Okun, faithful port) — homogeneous ductile armor
  - **De Marre Nickel-Steel** (1890, with adjustable C)
  - **Krupp All-Purpose** (G.Kdos. 100, with documented per-pair C-table)
  - **USN Empirical / Garzke-Dulin** (Priestle reverse-engineering fit)
- **Compound angle of impact** per Okun's `cos(θ_net) = cos(θ_v)·cos(θ_h)`,
  with both detailed historical inputs (angle of fall, belt inclination,
  target angle, ship pitch/heel, projectile yaw at half-magnitude, hull
  flare) and a raw θ_v / θ_h expert mode.
- **Range-table ballistic lookup** with linear or cubic-spline interpolation,
  plus manual V_strike / AoF override.
- **KD-table exterior-ballistics estimator** (v1.7) — opt-in fallback
  Jurens-1984 KD8 trajectory integrator (scipy `solve_ivp` RK45) for the
  ~45 guns in the corpus that lack a published range table. Validated
  against the 8 published tables: median ~5% V_strike / ~0.85° AoF with
  default form factor (see `Docs/v1.7-kd-validation-report.txt`).
- **Always-on uncertainty bracket** (Okun's recommended ±2.5% V / ±2.5° Ob);
  full 4-corner envelope per result.
- **Refusal of single-value answers** for armors with no documented PQF
  (Russian/Soviet, Austro-Hungarian, French WWI per Okun §7.5). Reports
  bounded ranges only, derived from the closest documented neighbors.
- **Audit trail and citations** for every calculation — every formula,
  intermediate value, and source URL is exposed in the GUI.
- **Penetration-vs-range chart** (matplotlib) — falls back to the KD8
  estimator when no range table is available.
- **Polar / wind-rose pen-vs-bearing chart** with table view and CSV
  export — historian-feedback feature for at-a-glance "is this ship
  vulnerable broadside vs bow-on at this range" reads.
- **User-defined guns and armors** via in-app Add / Manage Entries
  dialogs, persisted under `%APPDATA%\alpheidae\user_data\`.

## Two deliverables

1. **`Alpheidae.exe`** — the GUI simulator (this app).
2. **`Okun-Preservation-Bundle.zip`** — Okun's original `FACEHD80.EXE` +
   `M79apclc.exe` + DOSBox-Staging + cross-platform launchers (Windows /
   macOS / Linux). For bit-exact reproduction of his published results
   on modern systems. (Bundle name unchanged — it preserves Okun's
   binaries, which are distinct from the Alpheidae application.)

## Building from source

```bash
# Setup
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e .[dev]

# Run from source
.venv/Scripts/python.exe -m alpheidae
# OR (after editable install): alpheidae

# Run tests (535 pass, 1 skipped, 0 xfailed as of v1.7 close)
.venv/Scripts/python.exe -m pytest

# Build single-file Windows .exe via PyInstaller
.venv/Scripts/python.exe -m PyInstaller build/pyinstaller_app.spec --clean
# Output: dist/Alpheidae.exe

# Build the preservation bundle
.venv/Scripts/python.exe build/preservation_bundle/make_bundle.py
# Output: dist/Okun-Preservation-Bundle.zip
```

## Test status (current — v1.7 close)

535 pass, 1 skipped, 0 xfailed. Headline gates:

| Suite | Status |
|---|---|
| Compound-angle reducer | 53/53 |
| Classical kernels (De Marre, Krupp, USN) | 14/14 |
| M79APCLC port + ±1 ft/s parity + post-impact analytics | 49/49 |
| FACEHARD spike (leaf subroutines) | 43/43 + 1 skipped |
| FACEHARD parity (numeric + dispatch + damage) vs FACEHD80.EXE | 162/162 across 57 fixtures |
| Range tables | 10/10 |
| KD-table exterior ballistics (atmosphere + drag tables + solver) | 41/41 |
| Uncertainty bracketing & unsourced-PQF refusal | 5/5 |
| Data loader (53 guns, 31 armors, 8 range tables) + user-data migration | 21/21 |
| GUI smoke (incl. polar wind-rose, KD fallback chart) | 20/20 |
| Bearing sweep engine | 25/25 |

## Source attribution

- **Reference document:** `Docs/naval_penetration_data.md` (assembled with
  citations to navweaps, combinedfleet, BuOrd OP 770, G.Kdos. 100, USNTMJ
  reports, Bagnasco & de Toro, Jordan & Dumas, Garzke & Dulin)
- **FACEHARD source:** `Docs/facehard/` — Okun's FH80MAIN/SBM1/SBM2.BAS,
  FACEHD80.EXE, BRUN45.EXE (publicly distributed via combinedfleet.com)
- **M79APCLC source:** `Docs/M79APCLC/` — Okun's M79apclc.bas, M79apclc.exe
  (publicly distributed via navweaps.com)

## License

This project's own code is released under the **Creative Commons
Attribution-NonCommercial 4.0 International** license (CC BY-NC 4.0; see
`LICENSE`). The NonCommercial clause matches the spirit of the upstream
references: W. J. Jurens's 1983 personal license on the BASIC ballistics
program is non-commercial, and Okun's NavWeaps articles were freely
shared with the community. Okun's original BAS source and compiled
binaries remain his work and are included unmodified for preservation
purposes; please credit him in any derivative use.

## Disclaimer

This tool is intended for academic-historical research. Output values
carry epistemic uncertainty (Okun's recommended ±2.5% V / ±2.5° Ob bracket).
Armors with no documented Plate Quality Factor refuse single-value answers.
Verify against primary sources (BuOrd OP 770, G.Kdos. 100, USNTMJ reports,
NPG reports) before publication.
