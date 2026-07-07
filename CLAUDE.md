# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project mission

**Alpheidae** — academic-historian tool for naval armor penetration outcomes (1905–1945), the open-source successor to Nathan Okun's FACEHARD 8.0. Two deliverables shipped together:
- **`Alpheidae.exe`** — PySide6 GUI exposing 5 selectable kernels: De Marre, Krupp All-Purpose, USN Empirical (Garzke-Dulin/Priestle), Okun M79APCLC (faithful port), Okun FACEHARD (faithful port of FH80*.BAS, ~5,000 lines QuickBASIC).
- **`Okun-Preservation-Bundle.zip`** — DOSBox-Staging wrapper around Okun's original `FACEHD80.EXE` + `M79apclc.exe` so they keep running after Windows drops 16-bit support. (Bundle name unchanged — it preserves Okun's binaries, distinct from the Alpheidae application.)

### Core goal: faithful BAS-source reproduction

**The overriding goal of this software is to duplicate the logic of the original QuickBASIC source files written by Nathan Okun and William Jurens.** Alpheidae is not a "ballistics framework inspired by" or a "modernized rewrite of" — it is a line-by-line port whose correctness is judged against the BAS files themselves, not against any independent physics intuition.

The three authoritative BAS sources, kept in-repo and treated as ground truth:

| Source | Author | Subsystem | Port location |
|---|---|---|---|
| `Docs/facehard/FH80MAIN.BAS` + `FH80SBM1.BAS` + `FH80SBM2.BAS` | Nathan Okun | FACEHARD penetration kernel (~5,000 lines) | `src/alpheidae/calc/facehard/` |
| `Docs/M79APCLC/M79apclc.bas` + `M79lprnt.bas` | Nathan Okun | M79APCLC post-impact damage kernel | `src/alpheidae/calc/m79apclc.py` |
| `Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS` + `_Extra_Tables.BAS` | William Jurens | KD-table exterior ballistics integrator | `src/alpheidae/ballistics/kd/` |

**What "faithful" means in practice:**
- Every ported function carries a docstring citing its BAS source range (e.g., `Port of FH80MAIN.BAS:805-879`, `Port of Ballistics_Jurens_1984_Original.BAS:880-895`). When reviewing a port, you should be able to open the cited range and read it side-by-side with the Python.
- BAS tables (M[16]/MS[18] obliquity multipliers, KD-table M[40] drag arrays, armor parameter tables, projectile parameter tables) are transcribed byte-for-byte. Reference values published in papers/articles are second-priority to the actual array literals in the BAS.
- When the BAS has a bug, **we faithfully reproduce the bug** and document it. Example: Jurens KD8 array slots M(37..40) are uninitialized in the original BAS; the v1.7 port matches that behavior and documents the divergence from the published article values.
- We never "fix up" or "modernize" the physics. If FH80 dispatches on `IF SHAT = 0 AND OB <= 45`, the port dispatches the same way — not with a "cleaner" rewrite.
- Numeric parity is verified by running Okun's original `FACEHD80.EXE` and `M79apclc.exe` under DOSBox and comparing the port output against captured fixtures (`tests/fixtures/facehard/`, `tests/fixtures/m79apclc/`). Tolerance is ±1 ft/s.
- The other kernels (De Marre, Krupp All-Purpose, USN Empirical) are independent literature implementations, not BAS ports — they are reference kernels for the historian to cross-check against the Okun ports.

**Anti-patterns** — things this project explicitly is not:
- Not a "ballistics library" with its own opinions about correct physics.
- Not a refactor that splits BAS subroutines into "cleaner" abstractions when doing so obscures the source mapping.
- Not a place to introduce alternative formulas because they "look more accurate."
- Not a sandbox for general-purpose modelling — every numeric output must trace to a BAS line or a cited primary source.

With gratitude to Nathan Okun for sharing his work, and to William Jurens for the 1984 exterior-ballistics paper and source listing. The FACEHARD/M79APCLC kernels and the KD-table integrator are gratitude ports of their work; preserve attribution in source headers, README, and the GUI About tab. The application name "Alpheidae" honors Okun's work as the spiritual successor to FACEHARD 8.0.

## Where to start each session

1. **`Docs/v1.7-CHECKPOINT.md`** — current state, v1.7 priorities, "I cut corners here" notes that capture cut-corners that would otherwise be lost across compactions. Read this first. (Earlier cycles: `v1.6-CHECKPOINT.md`, `v1.5-CHECKPOINT.md`, `v1.4-CHECKPOINT.md`, `v1.3-CHECKPOINT.md`.)
2. **`Docs/v1.6-CHECKPOINT.md`** — previous cycle handoff covering polar chart, 32 new guns, Item 7 follow-on, CURV+ARMORBACK, Manage Entries dialog.
3. **`Docs/naval_penetration_data.md`** — domain reference (formulae, sign conventions, validity envelopes, controversies).
4. **`Docs/facehard/FH80MAIN.BAS`** + `FH80SBM1.BAS` + `FH80SBM2.BAS` — Okun's actual QuickBASIC source, kept in-repo so port functions can cite BAS line ranges in docstrings (e.g., `# Port of FH80MAIN.BAS:805-879`).

## Commands

```bash
# Working environment is the project's venv (Python 3.11.4)
.venv/Scripts/python.exe -m alpheidae               # launch GUI from source
# OR (after editable install): alpheidae

# Tests — must remain ≥ 486 passing, 0 xfailed (current as of v1.6 close)
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest tests/test_facehard_parity.py -v
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest -k "mk8" -v   # one keyword
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest -m regression  # gate marker

# Lint
.venv/Scripts/python.exe -m ruff check src/ tests/

# Build single-file Windows exe (untested on clean VM — see build/SMOKETEST.md)
.venv/Scripts/python.exe -m PyInstaller build/pyinstaller_app.spec --clean

# Build preservation bundle (~250 KB without DOSBox; ~28 MB with)
.venv/Scripts/python.exe build/preservation_bundle/make_bundle.py
.venv/Scripts/python.exe build/preservation_bundle/make_bundle.py --copy-local-windows-dosbox

# Capture FACEHARD parity fixtures via DOSBox (requires DOSBox-Staging installed)
.venv/Scripts/python.exe tests/dosbox/capture_facehard.py
.venv/Scripts/python.exe tests/dosbox/capture_m79apclc.py
```

DOSBox-Staging is auto-discovered via `find_dosbox_exe()` in `src/alpheidae/data/packaging.py` — searches `$ALPHEIDAE_DOSBOX_EXE` → `$DOSBOX_EXE` → standard Windows install paths → `dosbox` / `dosbox-staging` on `$PATH`. Override the env var if your install lives somewhere unusual.

`QT_QPA_PLATFORM=offscreen` is required for GUI smoke tests on headless runs. Without it, `tests/test_smoke_gui.py` will try to open a real window.

## Architecture

### Layered, with physics confined to `src/alpheidae/calc/`

The Python package is named `alpheidae`. The historical FACEHARD subsystem lives at `src/alpheidae/calc/facehard/` — that's the kernel named after Okun's algorithm, not the app. The two share a name by design (the app is named after its centerpiece kernel) but are different scopes.

```
data/                       Hand-curated YAML/CSV (armors, guns, shells, range tables)
src/alpheidae/
  data/                     Pydantic models, YAML loader, registry, PyInstaller resource path
  citations.py, units.py    Foundation: Citation dataclass, explicit unit conversions
  geometry/compound_angle.py  The reducer — upstream of every kernel (highest bug density)
  ballistics/range_table.py   Linear/cubic interpolation + sweep_range()
  calc/                     ONLY directory containing physics
    kernels.py              PenetrationKernel ABC, ShotInputs, shared helpers
    de_marre.py / krupp_allpurpose.py / usn_empirical.py / m79apclc.py
    facehard/               FACEHARD subsystem — ports FH80*.BAS subroutine-by-subroutine
      nbl_pipeline.py       Most architecturally load-bearing file in calc layer
      armor_info.py         Ports SUB ARMORINFO (25 armors, 1-indexed)
      projectile_data.py    Ports SUB ALLPROJDATA (~150 projectiles × 8 nations)
      scaling.py            Ports SUB SCALEFACTOR
      face_calc.py          Ports SUB FACECALC (variable BLT for Gruson/Harvey/Terni)
      thresholds.py         Ports thin/TRUTHIN threshold logic
    obliquity/fh80_table.py M[16]/MS[18] tables + 3-point quadratic interpolation
    uncertainty.py          ±2.5% V / ±2.5° Ob bracketing; PQF-gap range builder
  gui/                      PySide6 — formatting only, no math
  reports/                  (placeholder — audit text is currently assembled in gui/calc_view.py)
tests/
  fixtures/facehard/        Captured FACEHD80.EXE outputs (44 cases, JSON)
  fixtures/m79apclc/        Captured M79APCLC.EXE outputs (12 cases, JSON)
  dosbox/capture_*.py       Scripts that drive the DOS binaries via DOSBox to produce fixtures
build/preservation_bundle/  make_bundle.py + DOSBox payload (gitignored under dosbox-staging/)
```

Kernel work always lands BEFORE GUI work — every commit must keep `pytest` green; the calc layer is the gate.

### FACEHARD pipeline (reading order for new sessions)

`compute_facehard_nbl_hbl` in [src/alpheidae/calc/facehard/nbl_pipeline.py](src/alpheidae/calc/facehard/nbl_pipeline.py) is the orchestrator. Stage order mirrors `FH80MAIN.BAS:700-925`:

1. ARMORINFO + projectile lookup → Q, QDAM, UB, SOFTSHAT, etc.
2. SCALEFACTOR (SC = AZ·D^BZ + CZ branched on UB)
3. PPLUS bonus + PLM (proj quality with cap-loss adjustment)
4. **US Mk 8 extreme-conditions override** (FH80MAIN.BAS:725-734) — `_apply_us_mk8_extreme_conditions`
5. SETOBMULT (M[]/MS[] interpolation → MO, MSHAT, MSHATTHK)
6. PROJQMODS → POLMOD, POIMOD
7. PNL/PNLPR clamps; PNI = min(PDM, PNL)
8. VLND, VLTRU computed via `(TEFF·MO/(PENCONST·PNL·POLMOD))^VXP`
9. **PLIM<0.85 weak-projectile branch**: VLTRUWK = (MSHAT/MO)^VXP·VLTRU; SWAPFLG decides whether VLTRU also swaps
10. MODIFYVDF → VHTRU, VHND (Harvey / BEND=1 / standard / weak-bodied / PLIM<0.85)
11. PNLSHAT/PSHMAX/SHATVDF → VLSHAT, VLSHATMAX, VHSHAT, VHSHATMAX
12. **Damage-state dispatch (FH80MAIN.BAS:994-1178 SHAT=0)** → `dispatch_shat0` returns final VLMT/VHOL by selecting from the {VLTRU, VLSHAT, VLSHATMAX, VLND} family per shatter-regime "lid" rules. OB ≤ 45 + BEND=0 gets the NBL+HBL lid; OB > 45 or BEND=1 gets HBL-only.

`FacehardOutputs.vlmt_nbl_fps` / `vhol_hbl_fps` are the dispatched values. Raw `VLTRU`/`VHTRU` live in `intermediates` because that's what FH80 prints on the N1/H1 rows regardless of dispatch — parity tests compare against those.

### Two parity layers

`tests/test_facehard_parity.py` runs both for every captured fixture:

- **Numeric parity** (`test_facehard_parity_vs_exe`) — port reproduces N1/N4/H1/H4 row values within ±1 ft/s. Compared against `intermediates["VLTRU"]` etc.
- **Dispatch parity** (`test_facehard_dispatch_picks_same_row_as_exe`) — port's VLMT/VHOL match the velocity that carries FH80's `-!#-` or `-!-` impact marker. Verifies the dispatch picks the same row as FH80.

Adding a fixture means: add a `FHCase` to `tests/dosbox/capture_facehard.py`, run the script, both parity tests automatically pick it up.

## Conventions

### BAS-port discipline
- Every ported function has a docstring citing its BAS source range, e.g. `Port of FH80MAIN.BAS:805-879` (Okun FACEHARD), `Port of M79apclc.bas:412-440` (Okun M79APCLC), or `Port of Ballistics_Jurens_1984_Original.BAS:880-895` (Jurens KD-table). Search by line number when verifying fidelity.
- Use byte-for-byte tables (M[16]/MS[18] obliquity multipliers, KD-table M[40] drag arrays, armor parameters, projectile parameters). When in doubt, the BAS file in `Docs/facehard/`, `Docs/M79APCLC/`, or `Docs/Jurens_Ballistics/` is the authoritative reference — not the navweaps page, not the published article, not "what physics says it should be."
- **Reproduce BAS bugs faithfully.** When the original BAS has a latent bug (e.g., Jurens KD8 array slots M(37..40) uninitialized at Mach 2.55-2.70), the port matches the BAS behavior and documents the divergence from the published article values. We are porting source code, not idealised physics.
- **No fabricated values.** The historian end-user verifies every number against primary sources; we'd rather refuse than guess.

### Sign convention
All angles stored **from-normal** (0° = right-angles, 90° = grazing). Conversions from "from-face" / "angle of incidence below horizontal" / national conventions happen at the `compound_angle.reduce_to_net_obliquity` boundary and are recorded in `audit_notes`. Never expose from-face or from-horizontal angles past that boundary — the kernels assume from-normal.

### Citation discipline
Every numeric YAML field traceable to a primary or rigorous secondary source carries a `_sources:` block. Pydantic alias machinery converts `_sources:` → `sources` on load (`populate_by_name=True`). Unsourced PQFs (Russian/Soviet, Austro-Hungarian, French WWI per Reference Doc §7.5) MUST set `is_sourced: false` and list `pqf_neighbors` — the kernel then returns a `BoundedResult` with `central=None` and the GUI shows a red banner.

### Pydantic strict mode (`extra="forbid"`)
Adding a YAML field requires adding it to the model — silent acceptance is off by design (defends against typo'd keys).

### Ranges & angles in range tables
CSVs store AoF in degrees from horizontal (matching navweaps convention). The compound-angle reducer converts to from-normal at use.

## Cut-corner notes (don't auto-compact these away)

These are documented in `Docs/v1.6-CHECKPOINT.md` and replicated here for pre-compaction durability. As of v1.5 close, only #1 remains in the open list — the rest are kept here with strikethrough as a closure ledger so future sessions don't re-open them.

1. **Vector-path obliquity diverges ~1° from cosine product** on simple cases by design (Okun's formula assumes cosine-product convention; vector path is for arbitrary plate normals). Documented in `geometry/compound_angle.py` and `test_vector_path_close_to_cosine_product_on_simple_belt`.
2. ~~`shtrmult_select` drops the NSSHAT condition~~ — closed by v1.4 Item 1.
3. ~~`_apply_proj_quality` simplifies SOFTQPMAX to 1.0~~ — closed by v1.4 Item 1 (full BAS:370-372 formula now used).
4. ~~CAPHDLOSS hardcoded to 0~~ — closed by v1.5 Item 9 (formula ported; GUI exposure deferred to v1.6 follow-on).
5. **Iowa range table is the only one with full row data** — historian gets manual V_strike / AoF override for everything else. Item 5 data expansion (kicked to v1.6) addresses this.
6. ~~DOSBox capture pipeline hardcodes the DOSBox-Staging path~~ — closed by v1.5 Item 9 (`find_dosbox_exe()`).
7. ~~Mk 8 override only plumbs PLM~~ — closed by v1.4 Item 3 (full clone via `dataclasses.replace`).
8. ~~VITRU is approximated as VLTRU~~ — closed by v1.4 Item 2 (full PNI/POIMOD chain).
9. ~~SHAT detection logic NOT ported~~ — closed by v1.4 Item 1 (SHAT=1 sub-trees + dispatch).
10. ~~VSCRIT (Cardonald critical velocity) hardcoded to 0~~ — closed by v1.5 Item 9 (BAS:925 formula).

Closures added in v1.5 not in the original numbered list: #11 (M79APCLC post-impact pieces) closed by Item 7; #12 (BEND=2 VR delta xfails) closed by Item 8 (parser bug fix).

Closures added in v1.6 close: VSCRIT damage-path (damage.py:947 was hardcoding 0 even though BL pipeline computed it correctly; now reads from intermediates); CURV (curved-plate) plumbed via `inputs.curved_plate` → CRVFLAG intermediate, GUI checkbox; ARMORBACK (wood/cement/metal backing) plumbed via 5 new fields, TEFF formula updated, GUI checkable group. SETMINEV alternative dispatch for curved plates above 45° (BAS:2018-2028) NOT ported — documented limitation in damage.py module docstring.

## Test-corpus discipline

486 passing, 1 skipped, 0 xfailed as of v1.6 close (Items 1 + 5 done; Item 7 follow-on + CAPHDLOSS GUI + Item 10 follow-on + VSCRIT corpus + CURV + ARMORBACK shipped — polar/wind-rose chart, 32 new guns, M79APCLC in Damage tab, JP Type 91 diving-shell support, Manage User Entries dialog, 3 Cardonald 15" parity fixtures). Every kernel change must keep this. Adding xfails requires explicit BAS-line documentation in `tests/test_facehard_parity.py:_KNOWN_PORT_GAPS` (currently empty).
