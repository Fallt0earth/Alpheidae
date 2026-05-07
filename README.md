# Naval Penetration Simulator

Academic-historian tool for simulating naval armor penetration outcomes
(1905–1945, with future expansion pre-1905). Five user-selectable
penetration kernels, compound-angle-of-impact reduction, range-table
ballistic lookup, ±2.5% V / ±2.5° Ob epistemic uncertainty bracketing,
and explicit refusal of single-value answers for armors with no
documented Plate Quality Factor.

## In remembrance — Nathan Okun (d. 2024)

For decades, Nathan Okun freely shared his naval armor research with the
historian, wargaming, and naval-history communities. His FACEHARD and
M79APCLC programs, his metallurgy tables, his exhaustive *Major
Historical Naval Armor Penetration Formulae*, and his contributions to
the [navweaps](http://navweaps.com) and [combinedfleet](http://combinedfleet.com)
forums are the foundation on which this tool is built.

The FACEHARD and M79APCLC kernels in this application are **faithful
Python ports of his QuickBASIC source**, validated bit-for-bit against
his original compiled binaries (M79apclc.exe: 12/12 fixtures ±1 ft/s
parity; FACEHD80.EXE: 20/22 fixtures ±1 ft/s parity, 2 documented
limitations). The port is undertaken in gratitude for his work and to
ensure his methods remain accessible on modern systems long after the
original 16-bit binaries can no longer run natively.

The `Okun-Preservation-Bundle` ships Okun's original binaries inside
DOSBox-Staging so they remain runnable indefinitely across operating
systems and hardware generations.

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
- **Always-on uncertainty bracket** (Okun's recommended ±2.5% V / ±2.5° Ob);
  full 4-corner envelope per result.
- **Refusal of single-value answers** for armors with no documented PQF
  (Russian/Soviet, Austro-Hungarian, French WWI per Okun §7.5). Reports
  bounded ranges only, derived from the closest documented neighbors.
- **Audit trail and citations** for every calculation — every formula,
  intermediate value, and source URL is exposed in the GUI.
- **Penetration-vs-range chart** (matplotlib).

## Two deliverables

1. **`NavalPenetration.exe`** — the GUI simulator (this app).
2. **`Okun-Preservation-Bundle.zip`** — Okun's original `FACEHD80.EXE` +
   `M79apclc.exe` + DOSBox-Staging + cross-platform launchers (Windows /
   macOS / Linux). For bit-exact reproduction of his published results
   on modern systems.

## Building from source

```bash
# Setup
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e .[dev]

# Run from source
.venv/Scripts/python.exe -m navpen

# Run tests (179 pass, 2 xfail documented, 1 skipped)
.venv/Scripts/python.exe -m pytest

# Build single-file Windows .exe via PyInstaller
.venv/Scripts/python.exe -m PyInstaller build/pyinstaller_app.spec --clean
# Output: dist/NavalPenetration.exe

# Build the preservation bundle
.venv/Scripts/python.exe build/preservation_bundle/make_bundle.py
# Output: dist/Okun-Preservation-Bundle.zip
```

## Test status (current)

| Suite | Status |
|---|---|
| Compound-angle reducer | 53/53 |
| Classical kernels (De Marre, Krupp, USN) | 14/14 |
| M79APCLC port + ±1 ft/s parity vs M79apclc.exe | 35/35 |
| FACEHARD spike (leaf subroutines) | 33/33 |
| FACEHARD parity vs FACEHD80.EXE | 20/22 + 2 xfail (high-OB damage-state dispatch — documented) |
| Range tables | 10/10 |
| Uncertainty bracketing & unsourced-PQF refusal | 5/5 |
| Data loader | 6/6 |
| GUI smoke tests | 3/3 |
| **Total** | **179 pass, 2 xfail, 1 skipped** |

## Source attribution

- **Reference document:** `Docs/naval_penetration_data.md` (assembled with
  citations to navweaps, combinedfleet, BuOrd OP 770, G.Kdos. 100, USNTMJ
  reports, Bagnasco & de Toro, Jordan & Dumas, Garzke & Dulin)
- **FACEHARD source:** `Docs/facehard/` — Okun's FH80MAIN/SBM1/SBM2.BAS,
  FACEHD80.EXE, BRUN45.EXE (publicly distributed via combinedfleet.com)
- **M79APCLC source:** `Docs/M79APCLC/` — Okun's M79apclc.bas, M79apclc.exe
  (publicly distributed via navweaps.com)

## License

This project's own code is released under the MIT License (see `LICENSE`).
Okun's original BAS source and compiled binaries remain his work and are
included unmodified for preservation purposes; please credit him in any
derivative use.

## Disclaimer

This tool is intended for academic-historical research. Output values
carry epistemic uncertainty (Okun's recommended ±2.5% V / ±2.5° Ob bracket).
Armors with no documented Plate Quality Factor refuse single-value answers.
Verify against primary sources (BuOrd OP 770, G.Kdos. 100, USNTMJ reports,
NPG reports) before publication.
