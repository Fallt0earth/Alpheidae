# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project mission

**Alpheidae** — academic-historian tool for naval armor penetration outcomes (1905–1945), the open-source successor to Nathan Okun's FACEHARD 8.0. Two deliverables shipped together:
- **`Alpheidae.exe`** (also packaged for the Microsoft Store as MSIX: `build/make_msix.py`, `build/STORE.md`) — PySide6 GUI exposing 5 selectable kernels: De Marre, Krupp All-Purpose, USN Empirical (Garzke-Dulin/Priestle), Okun M79APCLC (faithful port), Okun FACEHARD (faithful port of FH80*.BAS, ~5,000 lines QuickBASIC).
- **`Okun-Preservation-Bundle.zip`** — DOSBox-Staging wrapper around Okun's original `FACEHD80.EXE` + `M79apclc.exe` so they keep running after Windows drops 16-bit support. (Bundle name unchanged — it preserves Okun's binaries, distinct from the Alpheidae application.)

### Core goal: faithful BAS-source reproduction

**The overriding goal of this software is to duplicate the logic of the original QuickBASIC source files written by Nathan Okun and William Jurens.** Alpheidae is not a "ballistics framework inspired by" or a "modernized rewrite of" — it is a line-by-line port whose correctness is judged against the BAS files themselves, not against any independent physics intuition.

The three authoritative BAS sources, kept in-repo and treated as ground truth:

| Source | Author | Subsystem | Port location |
|---|---|---|---|
| `Docs/facehard/FH80MAIN.BAS` + `FH80SBM1.BAS` + `FH80SBM2.BAS` | Nathan Okun | FACEHARD penetration kernel (~5,000 lines) | `src/alpheidae/calc/facehard/` |
| `Docs/M79APCLC/M79apclc.bas` + `M79lprnt.bas` | Nathan Okun | M79APCLC: Navy ballistic limit and post-impact results on homogeneous plate | `src/alpheidae/calc/m79apclc.py` |
| `Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS` (+ `_Extra_Tables.BAS`, a 2018 third-party extension kept for reference only) | William Jurens | KD-table exterior ballistics (an Applesoft BASIC listing, not QuickBASIC) | `src/alpheidae/ballistics/kd/` |

**What "faithful" means in practice:**
- Every ported function carries a docstring citing its BAS source range (e.g., `Port of FH80MAIN.BAS:805-879`, `Port of Ballistics_Jurens_1984_Original.BAS:880-895`). When reviewing a port, you should be able to open the cited range and read it side-by-side with the Python.
- BAS tables (M[16]/MS[18] obliquity multipliers, KD-table M[40] drag arrays, armor parameter tables, projectile parameter tables) are transcribed byte-for-byte. Reference values published in papers/articles are second-priority to the actual array literals in the BAS.
- When the BAS has a bug, **we faithfully reproduce the bug** and document it. Example: the 1984 Jurens listing never assigns KD8 slots M(37..40)/K(37..40) (BAS:190-200); Applesoft holds them at 0, so the lookup (BAS:940-970) returns KD = 0.104·Mach/2.75 for 2.5 < Mach ≤ 2.75 instead of the article's .109/.108/.106/.105. The port reproduces the listing (`data/drag_tables/kd8.csv` carries the four slots as 0,0; `DragTable.cd_at` is the listing's loop) and `Docs/exterior_ballistics_provenance.md` documents the divergence from the article (up to +22 ft/s and −1.3° for the 18 guns above 2,821 ft/s).
- We never "fix up" or "modernize" the physics. If FH80 dispatches on `IF SHAT = 0 AND OB <= 45`, the port dispatches the same way — not with a "cleaner" rewrite.
- Parity is verified by running Okun's original `FACEHD80.EXE`, `M79apclc.exe` and `M79lprnt.exe` under DOSBox-Staging and comparing **every number they print** with the port, at **zero tolerance**. The stored EXE runs (`tests/fixtures/facehard/bulk/`, `tests/fixtures/m79apclc/*corpus.jsonl.gz`) are replayed by the test suite without DOSBox. **The EXE outranks any reading of the BAS**: where the two seem to disagree, run the EXE (see "EXE is ground truth" under Conventions). Jurens's listing is Applesoft and cannot run under DOSBox; it is checked by an interpreter of the listing text (`tests/kd_reference/applesoft.py`).
- The other kernels (De Marre, Krupp All-Purpose, USN Empirical) are independent literature implementations, not BAS ports — they are reference kernels for the historian to cross-check against the Okun ports.

**Anti-patterns** — things this project explicitly is not:
- Not a "ballistics library" with its own opinions about correct physics.
- Not a refactor that splits BAS subroutines into "cleaner" abstractions when doing so obscures the source mapping.
- Not a place to introduce alternative formulas because they "look more accurate."
- Not a sandbox for general-purpose modelling — every numeric output must trace to a BAS line or a cited primary source.

With gratitude to Nathan Okun for sharing his work, and to William Jurens for the 1984 exterior-ballistics paper and source listing. The FACEHARD/M79APCLC kernels and the KD-table integrator are gratitude ports of their work; preserve attribution in source headers, README, and the GUI About tab. The application name "Alpheidae" honors Okun's work as the spiritual successor to FACEHARD 8.0.

## Where to start each session

1. **`Docs/v2.1-CHECKPOINT.md`** — current state after the December 2026 full audit: what is established against the original programs, what changed and why, the decisions awaiting the owner, and the open list. Read this first. (Earlier cycles: `v1.7-CHECKPOINT.md`, `v1.6-CHECKPOINT.md`, `v1.5-CHECKPOINT.md`, `v1.4-CHECKPOINT.md`, `v1.3-CHECKPOINT.md` — history; where they disagree with v2.1, v2.1 is right.)
2. **`Docs/test_validation_data/RESULTS.md`** — the ports against real firing trials (generated; nothing tuned), and **`Docs/v2.1-research-request.md`** — the data still wanted.
3. **`Docs/naval_penetration_data.md`** — domain reference (formulae, sign conventions, validity envelopes, controversies).
4. **`Docs/facehard/FH80MAIN.BAS`** + `FH80SBM1.BAS` + `FH80SBM2.BAS` — Okun's actual QuickBASIC source, kept in-repo so port functions can cite BAS line ranges in docstrings (e.g., `# Port of FH80MAIN.BAS:805-879`).

## Commands

```bash
# Working environment is the project's venv (Python 3.11.4)
.venv/Scripts/python.exe -m alpheidae               # launch GUI from source
# OR (after editable install): alpheidae

# Tests — 2,952 passing, none skipped, as of v2.2; 0 xfailed. Every commit keeps this green.
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest tests/test_facehard_parity.py -v
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest -k "mk8" -v   # one keyword
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest -m facehard_parity  # the calc gate, ~15 s (a hook runs it on every edit under src/alpheidae/calc/)

# Lint
.venv/Scripts/python.exe -m ruff check src/ tests/

# Build single-file Windows exe (untested on clean VM — see build/SMOKETEST.md)
.venv/Scripts/python.exe -m PyInstaller build/pyinstaller_app.spec --clean
pwsh -File build/rebuild_exe.ps1 -Smoke             # the same build, then the exe's self-check compared with a run from source
.venv/Scripts/python.exe -m alpheidae --self-check report.txt   # the unattended check, from source

# Build the Microsoft Store (MSIX) package and test it inside a registered package (see build/STORE.md)
.venv/Scripts/python.exe build/make_msix.py --check

# Build preservation bundle (~250 KB without DOSBox; ~28 MB with)
.venv/Scripts/python.exe build/preservation_bundle/make_bundle.py
.venv/Scripts/python.exe build/preservation_bundle/make_bundle.py --copy-local-windows-dosbox

# The original programs under DOSBox-Staging (needed only to CAPTURE; the suite replays stored runs)
.venv/Scripts/python.exe tests/dosbox/fh_differential.py check                      # port vs every stored FACEHD80.EXE run
.venv/Scripts/python.exe tests/dosbox/fh_differential.py capture <profile> <seed> <n>  # new EXE runs into tests/fixtures/facehard/bulk/
.venv/Scripts/python.exe tests/dosbox/m79_differential.py check                     # same for M79apclc.exe (add --program lprnt for M79lprnt.exe)
.venv/Scripts/python.exe tests/dosbox/m79_differential.py run --seed <s> --n <n>    # fresh EXE runs, compared on the spot
.venv/Scripts/python.exe tests/dosbox/capture_facehard.py                           # the 64 named fixtures
.venv/Scripts/python.exe tests/dosbox/capture_m79apclc.py

# Generated documents and data (re-run after a deliberate change; read the diff)
.venv/Scripts/python.exe tools/export_real_world_trials_validation.py   # Docs/test_validation_data/RESULTS.md + tests/real_world_trials_pinned.py
.venv/Scripts/python.exe tools/build_range_tables.py                    # check range-table CSVs against their as-printed transcriptions (--write rebuilds)
.venv/Scripts/python.exe tools/validate_kd_vs_range_tables.py --all --json Docs/v1.7-kd-validation-report.json > Docs/v1.7-kd-validation-report.txt
```

DOSBox-Staging is auto-discovered via `find_dosbox_exe()` in `src/alpheidae/data/packaging.py` — searches `$ALPHEIDAE_DOSBOX_EXE` → `$DOSBOX_EXE` → standard Windows install paths → `dosbox` / `dosbox-staging` on `$PATH`. Override the env var if your install lives somewhere unusual.

`QT_QPA_PLATFORM=offscreen` is required for GUI smoke tests on headless runs. Without it, `tests/test_smoke_gui.py` will try to open a real window.

## Architecture

### Layered, with physics confined to `src/alpheidae/calc/`

The Python package is named `alpheidae`. The historical FACEHARD subsystem lives at `src/alpheidae/calc/facehard/` — that's the kernel named after Okun's algorithm, not the app. The two share a name by design (the app is named after its centerpiece kernel) but are different scopes.

```
data/                       Hand-curated YAML/CSV (31 armors, 53 guns / 91 shells, 37 range tables, 3 drag tables)
src/alpheidae/
  data/                     Pydantic models, YAML loader, registry, PyInstaller resource path
  citations.py, units.py    Foundation: Citation dataclass, explicit unit conversions
  geometry/compound_angle.py  The reducer — upstream of every kernel. Exact angle between line of flight and plate normal
  ballistics/range_table.py   Interpolation, sweep_range / sweep_samples, limit crossings
  ballistics/kd/            Jurens 1984: drag tables, atmospheres, solver, estimator.py (the views' entry point)
  calc/                     ONLY directory containing physics
    kernels.py              PenetrationKernel ABC, ShotInputs, shared helpers
    result.py               Result / BoundedResult / refused_result — the one refusal shape
    uncertainty.py          compute_shot(): THE entry point for views. ±2.5% V / ±2.5° Ob bracket; neighbor bounds for unsourced armor
    bearing_sweep.py        Full-circle sweep (each bearing reduced at its own target angle)
    de_marre.py / krupp_allpurpose.py / usn_empirical.py   Literature kernels (no holing limit; refuse outside their envelopes)
    m79apclc.py             Port of M79apclc.bas + one row of M79lprnt.bas, SINGLE-precision
    facehard/               FACEHARD subsystem — ports FH80*.BAS subroutine-by-subroutine
      qb.py                 QuickBASIC semantics: f32 (SINGLE), SQR/^/division run-time rules, PRINT formatting
      nbl_pipeline.py       Inputs (the program's prompts), limits chain, dispatch. Most load-bearing file
      damage.py             Post-impact results (PENTYP, exit angle, plugs, remaining velocity)
      effective_velocity.py "Effective" ballistic limit (page 2)
      report.py             The two result screens, character for character
      kernel.py             FacehardKernel adapter (indices from the shell / armor records)
      armor_info.py         Ports SUB ARMORINFO (25 armors, 1-indexed)
      projectile_data.py    Ports SUB ALLPROJDATA (102 projectile classes × 8 nations)
      projectile_menu.py    Okun's eight projectile menus, byte for byte — the authority for a shell's class
      scaling.py            Ports SUB SCALEFACTOR
      face_calc.py          Ports SUB FACECALC (variable BLT for Gruson/Harvey/Terni)
      thresholds.py         Ports thin/TRUTHIN threshold logic
    obliquity/fh80_table.py M[16]/MS[18] tables + 3-point quadratic interpolation
  gui/                      PySide6 — formatting only, no math (view_common.py holds the shared formatting)
  reports/                  (placeholder package — audit text is assembled in gui/)
tests/
  fixtures/facehard/        64 named FACEHD80.EXE captures (JSON) + bulk/ (22,344 EXE runs, jsonl.gz) + report_text_extra
  fixtures/m79apclc/        63 named captures + exe_corpus (12,177 M79apclc.exe runs) + lprnt_exe_corpus (3,042 M79lprnt.exe runs)
  fixtures/kd_solver/       17 runs of Jurens's listing (tests/kd_reference/ interprets the listing itself)
  dosbox/                   dosbox_batch.py (driver), fh_differential.py, m79_differential.py, capture_*.py
tools/                      Builders and exporters for generated data and documents
Docs/test_validation_data/  Firing-trial datasets with provenance; RESULTS.md (generated)
Docs/reference_range_tables/  As-printed transcriptions behind data/range_tables/
build/preservation_bundle/  make_bundle.py + DOSBox payload (gitignored under dosbox-staging/)
```

Kernel work always lands BEFORE GUI work — every commit must keep `pytest` green; the calc layer is the gate.

### FACEHARD pipeline (reading order for new sessions)

`compute_facehard_nbl_hbl` in [src/alpheidae/calc/facehard/nbl_pipeline.py](src/alpheidae/calc/facehard/nbl_pipeline.py) is the orchestrator. Stage order mirrors `FH80MAIN.BAS:700-925`:

0. Inputs as the program asks for them: total weight AS FIRED, body weight, the nose-covering questions (FH80MAIN.BAS:286-402, `resolve_nose_coverings`), CHANGEARMOR overrides (`_resolve_armor`), backing, curved plate, the 15–20° soft-cap answer. Input the program would re-ask raises `ValueError` citing the BAS line.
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

`FacehardOutputs.vlmt_nbl_fps` / `vhol_hbl_fps` are the dispatched values; `markers` carries the eight row markers. Raw `VLTRU`/`VHTRU` live in `intermediates` because that's what FH80 prints on the N1/H1 rows regardless of dispatch. `damage.compute_facehard_damage` and `report.report_lines` take it from there. Body weight: the limits of a hard-capped or uncapped class do not use it (`body_weight_lb=None` is legal there); a soft cap or hood needs it; all post-impact results need it. The port never substitutes the total weight.

### Parity layers (all at zero tolerance)

- **Bulk corpus** — `tests/test_facehard_bulk_parity.py` replays 22,344 stored FACEHD80.EXE runs (`tests/fixtures/facehard/bulk/*.jsonl.gz`: every armor × projectile pair, round numbers, branch angles, VS on a limit, backing, curved plate, nose coverings, CHANGEARMOR, 70–80°, labelled edge cases) and compares every printed number, the markers, and which prompt the EXE re-asked. `tests/dosbox/fh_differential.py` is the harness; `generate()` holds the profiles.
- **Named fixtures** — `tests/test_facehard_parity.py` over the 64 JSON fixtures (numeric rows, dispatch row, every printed number).
- **Screens** — `tests/test_facehard_report_text.py`: `report.py` reproduces both result screens character for character.
- **M79APCLC** — `tests/test_m79_exe_corpus.py` (both EXEs) and `tests/test_m79apclc.py`.

Adding FACEHARD coverage means: add a profile or labelled case (`tests/dosbox/fh_edge_cases.json`), capture with `fh_differential.py`, update the count pinned in the bulk test. A new EXE run that the port does not match is a port bug until shown otherwise.

## Conventions

### BAS-port discipline
- Every ported function has a docstring citing its BAS source range, e.g. `Port of FH80MAIN.BAS:805-879` (Okun FACEHARD), `Port of M79apclc.bas:412-440` (Okun M79APCLC), or `Port of Ballistics_Jurens_1984_Original.BAS:880-895` (Jurens KD-table). Search by line number when verifying fidelity.
- Use byte-for-byte tables (M[16]/MS[18] obliquity multipliers, KD-table M[40] drag arrays, armor parameters, projectile parameters). When in doubt, the BAS file in `Docs/facehard/`, `Docs/M79APCLC/`, or `Docs/Jurens_Ballistics/` is the authoritative reference — not the navweaps page, not the published article, not "what physics says it should be."
- **Reproduce BAS bugs faithfully.** When the original BAS has a latent bug (e.g., Jurens KD8 array slots M(37..40) unassigned, which makes the listing use KD = 0.104·Mach/2.75 between Mach 2.5 and 2.75), the port matches the BAS behavior and documents the divergence from the published article values. We are porting source code, not idealised physics.
- **No fabricated values.** The historian end-user verifies every number against primary sources; we'd rather refuse than guess.

### EXE is ground truth; arithmetic is SINGLE precision
- FACEHD80 and M79APCLC are compiled QuickBASIC 4.5. Every variable without a `#` is a SINGLE: **each assignment rounds to IEEE binary32, nothing inside an expression does** (`calc/facehard/qb.f32`, `m79apclc._sng`). Un-suffixed literals are SINGLE constants (`VXP = f32(1/f32(1.21))`); `PENCONST#` is the one DOUBLE in FACEHARD. A port line that computes in double where the BAS stores a SINGLE is a bug: exact ties (a 6-in plate of 0.90 quality against a 12-in shell falls on the thin side of a 0.45-caliber THIN threshold in the program, on the thick side in double) then take the wrong branch.
- Run-time rules were settled on the EXE, not from the manual: `SQR` of a negative yields a not-a-number and the program stops ("Illegal function call") only when that value is next raised with `^`; where it only reaches a `<` test it reads as negative. A division by zero does not stop the program either: the quotient is infinite and the stop ("Overflow") comes at the next `^`. `PRINT` rounds an exact half up. See `qb.py` and the module docstring of `m79apclc.py`.
- When a reading of the BAS and the EXE disagree, the EXE is right and the reading is wrong. Capture the case (`fh_differential.run_exe`) before changing the port.

### Refusals
Kernels never raise for input they can refuse: they return a `Result` with NaN limits and the reason (`result.refused_result`). Views take limits and verdicts from `uncertainty.compute_shot` (and the sweeps built on it) and from nowhere else; for the Damage tab the Calculation view also asks the two Okun kernels for their post-impact results (`FacehardKernel.compute_shot`, `M79APCLCKernel.run`). A formula with one limit reports NaN for the holing limit (`models_holing_limit`), never a fraction of the NBL. The uncertainty bracket is the envelope over the eight points around the shot (V and Ob each at −, 0, +); a point the kernel refuses marks it incomplete. An armor of undocumented quality gets one-sided or two-sided neighbor bounds, never a central value. Whole-ft/s comparisons and displays round half UP, as the programs print.

### Sign convention
All angles stored **from-normal** (0° = right-angles, 90° = grazing). Conversions from "from-face" / "angle of incidence below horizontal" / national conventions happen at the `compound_angle.reduce_to_net_obliquity` boundary and are recorded in `audit_notes`. Never expose from-face or from-horizontal angles past that boundary — the kernels assume from-normal. The detailed reduction is the exact angle between the line of flight and the plate normal; Okun's short form `cos θ = cos θv · cos θh` is reported beside it (`theta_net_cosine_product_deg`) and equals it only for a vertical plate or a broadside hit. Conventions (module docstring is the authority): belt inclination + = top edge outboard; hull flare + = plate faces toward the BOW; heel + = toward the firer; pitch + = bow up; target angle 0° = bow-on … 90° = broadside. The bearing sweep runs 0–360° as one physical situation: the port side mirrors the starboard, except that heel (the ship's) and yaw (the shell's) flip sign there.

### Citation discipline
Every numeric YAML field traceable to a primary or rigorous secondary source carries a `_sources:` block. Pydantic alias machinery converts `_sources:` → `sources` on load (`populate_by_name=True`). Unsourced PQFs (Russian/Soviet, Austro-Hungarian, French WWI per Reference Doc §7.5) MUST set `is_sourced: false` and list `pqf_neighbors` — the kernel then returns a `BoundedResult` with `central=None` and the GUI shows a red banner. A shell's `fh80_projectile_index` must be the entry of Okun's menu (`projectile_menu.py`) that names or classes the shell, with the menu text quoted in the shell's `notes`; where the menu does not settle it the index is null and FACEHARD refuses the shell (`tests/test_fh80_projectile_mapping.py` enforces both). `body_weight_lb` is the weight with every nose covering removed and is left empty unless a document gives it — never a fraction of the total.

### Pydantic strict mode (`extra="forbid"`)
Adding a YAML field requires adding it to the model — silent acceptance is off by design (defends against typo'd keys).

### Ranges & angles in range tables
CSVs store AoF in degrees from horizontal (matching navweaps convention). The compound-angle reducer converts to from-normal at use. A table is for ONE muzzle velocity (`mv_fps` in its sidecar) and is used only for a shot at that velocity. 33 of the 37 shipped CSVs are rebuilt from as-printed transcriptions under `Docs/reference_range_tables/transcriptions/` (`tools/build_range_tables.py`; the British 14-in, German 28 cm and 38 cm and French 380 mm tables have no transcription yet), and every table is pinned by digest in `tests/test_range_table_data.py`; `Docs/range_table_verification.md` records each table's source and what NavWeaps prints differently.

## Cut-corner notes (don't auto-compact these away)

The numbered list is the closure ledger of earlier cycles, kept so future sessions don't re-open closed items. The OPEN list as of v2.1 follows it; `Docs/v2.1-CHECKPOINT.md` has the detail.

1. ~~Vector-path obliquity diverges ~1° from cosine product~~ — superseded in v2.1: the exact plate-normal angle is the result, the cosine product is reported beside it (they differ by degrees for an inclined belt off the beam, not ~1°).
2. ~~`shtrmult_select` drops the NSSHAT condition~~ — closed by v1.4 Item 1.
3. ~~`_apply_proj_quality` simplifies SOFTQPMAX to 1.0~~ — closed by v1.4 Item 1 (full BAS:370-372 formula now used).
4. ~~CAPHDLOSS hardcoded to 0~~ — closed by v1.5 Item 9 (formula ported; GUI exposure deferred to v1.6 follow-on).
5. ~~Iowa range table is the only one with full row data~~ — closed in v2.1: 37 tables, 17 of them from BuOrd OP 1188 / OP 770 page images.
6. ~~DOSBox capture pipeline hardcodes the DOSBox-Staging path~~ — closed by v1.5 Item 9 (`find_dosbox_exe()`).
7. ~~Mk 8 override only plumbs PLM~~ — closed by v1.4 Item 3 (full clone via `dataclasses.replace`).
8. ~~VITRU is approximated as VLTRU~~ — closed by v1.4 Item 2 (full PNI/POIMOD chain).
9. ~~SHAT detection logic NOT ported~~ — closed by v1.4 Item 1 (SHAT=1 sub-trees + dispatch).
10. ~~VSCRIT (Cardonald critical velocity) hardcoded to 0~~ — closed by v1.5 Item 9 (BAS:925 formula).

Closures added in v1.5 not in the original numbered list: #11 (M79APCLC post-impact pieces) closed by Item 7; #12 (BEND=2 VR delta xfails) closed by Item 8 (parser bug fix).

Closures added in v1.6 close: VSCRIT damage-path (damage.py:947 was hardcoding 0 even though BL pipeline computed it correctly; now reads from intermediates); CURV (curved-plate) plumbed via `inputs.curved_plate` → CRVFLAG intermediate, GUI checkbox; ARMORBACK (wood/cement/metal backing) plumbed via 5 new fields, TEFF formula updated, GUI checkable group. The curved-plate rule above 45° (DAMAGESETUP's NOTEFLAG branches, once listed here as "SETMINEV alternative dispatch NOT ported") is ported in `effective_velocity.py` and covered by the `curved` corpus profile.

**Open as of v2.1** (detail in `Docs/v2.1-CHECKPOINT.md`, "Open list"):

1. **Body weights** are documented for 8 of 91 shells and **FACEHARD classes** for 50; the rest are empty on purpose (no source). `Docs/v2.1-research-request.md` lists what is wanted. Never fill either with an estimate.
2. **M79APCLC is the only homogeneous-plate port** and models an uncapped solid shot; it warns for every capped or filled shell. Okun's HCWCALC (capped shells on homogeneous plate) is published on NavWeaps with source and executable (`HCWCLCR6.zip`) but is not in the repo and not ported — adding a fourth port is the owner's decision.
3. **OBLICALC has never been seen.** The reducer computes the exact plate-normal angle; statements about what OBLICALC does are unverified.
4. **Krupp All-Purpose answers at normal impact only** (its oblique curves are not in hand).
5. **Not reproduced by design:** the original programs' multi-run session state, the M79lprnt thickness sweep, the M79apclc printer page. **Not established:** behaviour on a real 8087 (parity is under DOSBox-Staging).
6. **Limits of 0 ft/sec** (plates of a few thousandths of an inch): FACEHD80 prints "-1.#IND" or stops with "Overflow"; the port raises `BasicNotANumber` / `BasicRuntimeError` and the kernel refuses.
7. **PyInstaller build**: `dist/Alpheidae.exe` (rebuilt 17 December 2026) passes `Alpheidae.exe --self-check` on the development machine with the same report as a run from source; it is not tested on a clean machine.

## Test-corpus discipline

2,952 passing, 0 skipped, 0 xfailed as of v2.2. Every kernel change must keep this, and must keep the EXE corpora at zero differences — a port change that alters a stored comparison is wrong unless a fresh EXE capture says otherwise. `tests/real_world_trials_pinned.py` pins the ports' output on the firing-trial datasets: when the port changes on purpose, re-run `tools/export_real_world_trials_validation.py` and read the diff; never edit the pins by hand. Adding xfails requires explicit BAS-line documentation in `tests/test_facehard_parity.py:_KNOWN_PORT_GAPS` (currently empty).
