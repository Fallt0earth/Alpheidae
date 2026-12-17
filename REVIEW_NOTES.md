# REVIEW_NOTES.md — guidance for reviewers of the v2.1 change set

> **For a human or automated reviewer:** read this file before reviewing.
> It states what the project judges correctness against, what the present
> change set is and where the evidence for each part lies, the things that
> look like bugs but are the original programs' behaviour, the decisions
> that are waiting for the project owner, and where a reviewer's time is
> best spent.
>
> **Scope:** the v2.1.0 commit against its parent (`5b05ce9`, v2.0.0). In
> this file "`HEAD`" means that parent, the state before the cycle. The
> change set is several hundred paths (`git diff --stat 5b05ce9 v2.1.0`); `Docs/v2.1-CHECKPOINT.md` is the lead engineer's
> account of it, and this file follows that account where the tree bears
> it out.

## 0. The single most important thing

**Correctness is judged against the sources and the original
executables, not against physics intuition.** Alpheidae ports three
programs. The ports are meant to do what the programs do, mistakes
included.

| Source | Author | Language | Subsystem | Port location |
|---|---|---|---|---|
| `Docs/facehard/FH80MAIN.BAS` + `FH80SBM1.BAS` + `FH80SBM2.BAS` | Nathan Okun | QuickBASIC 4.5 | FACEHARD 8.0: face-hardened armor | `src/alpheidae/calc/facehard/` |
| `Docs/M79APCLC/M79apclc.bas` + `M79lprnt.bas` | Nathan Okun | QuickBASIC 4.5 | M79APCLC: homogeneous armor, uncapped shot | `src/alpheidae/calc/m79apclc.py` |
| `Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS` | William Jurens | Applesoft BASIC (Apple II) | KD-table exterior ballistics | `src/alpheidae/ballistics/kd/` |

(`Ballistics_Jurens_1984_Extra_Tables.BAS` in the same folder is a 2018
third-party extension. It is kept for reference and the port does not
follow it.)

Three rules follow, and a review should apply them in this order.

1. **The executable outranks a reading of the listing.** The two Okun
   programs exist as compiled executables (`FACEHD80.EXE`, `M79apclc.exe`,
   `M79lprnt.exe`) and run under DOSBox-Staging. Where a port and a
   reading of the BAS seem to disagree, the question is what the program
   prints. Several things in section 2 could only be settled that way.
2. **Where there is no executable, the listing run as text decides.**
   Jurens's listing cannot run under DOSBox. The tests carry a small
   Applesoft interpreter (`tests/kd_reference/applesoft.py`) that executes
   the listing's text.
3. **Where there is no program at all, the cited formula decides.** De
   Marre, Krupp All-Purpose and USN Empirical are formulas from the
   project's reference document (`Docs/naval_penetration_data.md`), not
   ports. They compute the formula as that document gives it, and refuse
   where the document gives no value to use (section 1e).

If a Python function disagrees with "what the physics should say", that
is not a finding. If it disagrees with the program, it is the most serious
finding there can be. Every ported function names the lines it ports
(`Port of FH80MAIN.BAS:805-879`); reading those lines beside the Python is
still the basic review activity, but the stored runs of the executables
are the arbiter.

To settle a doubt about FACEHARD on a machine with DOSBox-Staging:

```python
# from the repository root, with .venv/Scripts/python.exe
import sys; sys.path.insert(0, "tests/dosbox")
import fh_differential as fd
run = fd.FHRun(ta=12.0, armor=20, nation=1, proj=20, d=16.0, wt=2700.0,
               wb=2355.6, vs=1740, ob=15.0)
exe = fd.run_exe([run])[0]                         # runs FACEHD80.EXE
print(fd.differences(exe, fd.port_results(run)))   # [] means identical
```

## 1. What changed, by area

Each area gives what changed, where the evidence is, and the command that
checks it. Commands are for Git Bash from the repository root; in
PowerShell set `$env:QT_QPA_PLATFORM = "offscreen"` first and drop the
prefix.

### 1a. FACEHARD port (`src/alpheidae/calc/facehard/`)

- **Arithmetic.** Every store to a BASIC variable without `#` is rounded
  to single precision (`qb.f32`); literals without `#` are single
  constants; `PENCONST#` is the one double. The earlier port computed in
  double, which sends exact ties down the other branch.
- **Run-time behaviour** after the square root of a negative number and
  after a division by zero (`qb.py`, module docstring).
- **Inputs** now mirror the program's prompts (`FacehardInputs` in
  `nbl_pipeline.py`): weight as fired, body weight, the nose-covering
  questions, the 15–20° soft-cap answer, the eight armor parameters of
  CHANGEARMOR, backing, curved plate. Input the program asks for again
  raises `ValueError` naming the BAS line. Obliquity runs to the
  program's limit of 75° (80° on thin plate); at `HEAD` the port stopped
  at 70°.
- **Body weight.** Required for a soft-capped or hooded class; not needed
  for the limits of a hard-capped or uncapped class; always needed for
  the post-impact results. The port no longer puts the total weight in
  its place.
- **The printed screens** are ported (`report.py`, new), with QuickBASIC's
  number format and 80-column line filling (`qb.py`).
- **New files:** `qb.py`, `report.py`, `projectile_menu.py`.

Evidence: `tests/fixtures/facehard/bulk/` (stored runs of `FACEHD80.EXE`,
in 17 files: eleven from the harness's generators, six `review_*` files
designed by an independent reviewer to lie outside those generators),
`tests/fixtures/facehard/report_text_extra.jsonl.gz`, and the 64 named
fixtures. What the comparison covers, counted on the tree as of v2.1:

| What `FACEHD80.EXE` did | Runs | What the port does |
|---|---|---|
| printed its two result screens | 21,191 | prints both, character for character |
| asked again for an answer | 882 | refuses the same input (`ValueError`) |
| stopped: "Illegal function call" | 4 | stops with the same error |
| stopped: "Overflow" | 69 | stops with the same error |
| stopped: "Overflow", after a not-a-number | 96 | has already stopped at the not-a-number (`BasicNotANumber`) |
| printed `-1.#IND` for a limit | 102 | stops at the not-a-number; the page is **not** reproduced |

The last three rows are plates of .006 in and less, whose limits come out
as 0 ft/sec. The harness counts the last two as agreement
(`fh_differential.differences`); a reviewer should know that this is
agreement to refuse, not agreement on output. Through the kernel
(`FacehardKernel`) every shot whose limit comes out as 0 ft/sec is
refused.

```bash
.venv/Scripts/python.exe tests/dosbox/fh_differential.py check
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest -m facehard_parity
```

The first replays every stored run and prints the differences per file
(none expected). The second is the calculation gate (about 15 seconds); a
hook (`.claude/hooks/calc_gate.py`) runs it after every edit under
`src/alpheidae/calc/`. `tests/test_fh_differential_harness.py` tests the
comparison itself with deliberately wrong values.

### 1b. M79APCLC port (`src/alpheidae/calc/m79apclc.py`)

- Rewritten on the same single-precision rule. The module docstring
  states the rules, how each was settled against the executables, and
  what was not established.
- **No holing limit.** At `HEAD` the kernel reported 0.92 × the Navy
  limit, a ratio with no source. It now reports none.
- The kernel returns the program's printed values and sentences, and
  refuses what the program asks for again.
- **Scope warning.** The program is for an uncapped solid shot
  (M79apclc.bas:3-4, 13-14). For a shell whose record shows a cap, a
  windscreen or a filler the kernel returns WARN with the program's own
  words and a measured comparison (section 1g).
- One row of the companion program `M79lprnt` is ported
  (`m79lprnt_row`); its sweep over thicknesses is not.

Evidence: `tests/fixtures/m79apclc/exe_corpus.jsonl.gz` (12,177 runs of
`M79apclc.exe`, 450 of them an answer asked for again) and
`lprnt_exe_corpus.jsonl.gz` (3,042 runs of `M79lprnt.exe`, 225 asked
again), plus 63 named fixtures. Whole numbers are compared digit for
digit, other values to the seven significant digits the programs print.
`tests/test_m79_exe_corpus.py` also keeps counter-checks running: wrong
readings of the arithmetic (rounding the results of LOG, SIN, COS, SQR or
`^` to single precision before use; evaluating M79apclc.bas:80 as written)
must fail against the stored runs.

```bash
.venv/Scripts/python.exe tests/dosbox/m79_differential.py check
.venv/Scripts/python.exe tests/dosbox/m79_differential.py check --program lprnt
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest tests/test_m79_exe_corpus.py tests/test_m79apclc.py
```

`M79lprnt.exe` prints to a printer and stops under DOSBox with "Device
unavailable"; the harness loads a small resident program that redirects
the printer (`m79_differential.run_printing_batch`). That program is the
project's, not Okun's.

### 1c. Exterior ballistics (`src/alpheidae/ballistics/kd/`)

- **KD8 now follows the listing, not the article.** The listing never
  assigns array slots 37–40 (between Mach 2.5 and 2.75). At `HEAD`
  `data/drag_tables/kd8.csv` carried the article's values there; it now
  carries the slots as `0,0`, and `DragTable.cd_at` is the listing's
  lookup (BAS:940-970) statement for statement. See section 2.
- The drag-table files hold one row per array slot. Above a table's last
  anchor the lookup refuses (`KdOutOfRange`) where the listing would stop;
  below the first anchor it extrapolates as line 970 does.
- **The stepping is not ported, and that is stated.** The forces are the
  listing's (`kd_solver._make_rhs`: BAS:300, 740, 880-980, 1000-1060). The
  trajectory is integrated with scipy's RK45, not with the listing's
  three-pass predictor-corrector (BAS:1070-1760) and its three-point
  interpolation to altitude 0 (BAS:1830-2160).
- `estimator.py` (new) is the one entry point for views and holds the
  estimator's own choices: KD8, form factor 1.0, density law by nation.
  These are the project's choices, not Jurens's.

Evidence and what it shows:

- `tests/test_kd_bas_verbatim.py`: a Python transcription of the listing
  (`tests/kd_reference/jurens_3pass.py`) equals the listing executed as
  text to 12 significant digits on the seventeen stored scenarios, and the
  listing prints two forum-quoted runs of the original program digit for
  digit (with interval settings that are inferred, not documented) and the
  article's worked example within 0.02 %.
- `tests/test_kd_jurens_parity.py`: at a fixed 0.05 s interval the solver
  agrees with the listing within 0.041 % in range (gate 0.1 %). With the
  listing's step error extrapolated away the two agree to 1 part in 10^6
  with the solver at a tight tolerance, 2 in 10^5 at its default, and only
  2 in 10^4 for KD8 shots that start above Mach 2.5, where the listing's
  drag curve has a step.
- The solver is **not** expected to reproduce numbers the original program
  printed in its "auto-set intervals" mode. For the three such runs the
  project holds it is 0.40 %, 0.49 % and 0.97 % shorter in range, and the
  tests assert that gap as a gap.
- `tests/test_kd_drag_tables.py`: `kd8.csv` equals the listing's arrays
  slot for slot; `kd1.csv` and `kd7.csv` (article tables, not in the
  listing) equal a second, separate typing of the article's columns.

```bash
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest tests/test_kd_bas_verbatim.py tests/test_kd_jurens_parity.py tests/test_kd_solver.py tests/test_kd_drag_tables.py tests/test_kd_atmosphere.py tests/test_kd_estimator.py
.venv/Scripts/python.exe tools/validate_kd_vs_range_tables.py --all
```

The second command prints the estimator-against-range-tables report;
compare it with `Docs/v1.7-kd-validation-report.txt` (the file name is
historical). `Docs/exterior_ballistics_provenance.md` is the record for
this area, including the license trail: no file of the GPL-3 project
`master_exterior_ballistics` was read or installed.

### 1d. Geometry (`src/alpheidae/geometry/compound_angle.py`, `src/alpheidae/calc/bearing_sweep.py`)

- The detailed reduction now returns the exact angle between the line of
  flight and the plate normal for every target class. At `HEAD` a belt got
  Okun's short form, `cos θ = cos θv · cos θh`, which is exact only for a
  vertical plate or a broadside hit. The short-form value is still
  computed and reported beside the exact one.
- Size of the change: Iowa's belt (inclined 19°) at an angle of fall of
  28.25° and a target angle of 45° is 64.22° exactly against 61.32° by the
  short form; for the 16-inch Mk 8 on 12.1 in of Class A that is a
  FACEHARD limit of 3683 against 3020 ft/s.
- Conventions that changed: hull flare is referenced to the bow (+ = the
  plate faces the bow); pitch no longer subtracts from a vertical belt;
  deck slope, heel and pitch depend on target angle;
  `TRANSVERSE_BULKHEAD` is new.
- The bearing sweep is one physical situation seen from every bearing.
  Each bearing is reduced at its own target angle (0–180°); heel and yaw
  change sign on the port side.

Evidence: closed forms worked by hand, and two rigid-body models written
separately from the module — one in `tests/test_compound_angle.py` (300
random cases, agreement to 1e-8°), one in `tests/test_bearing_sweep.py`
(a single ship walked round by the firer, all seven target classes,
agreement to 1e-6°).

```bash
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest tests/test_compound_angle.py tests/test_bearing_sweep.py
```

### 1e. Literature kernels, uncertainty, refusals (`src/alpheidae/calc/`)

- **One refusal shape.** A kernel returns a `Result` with not-a-number
  limits and the reason (`result.refused_result`); it does not raise for
  input it can refuse. `uncertainty.compute_shot` is the entry point the
  views use and the backstop for anything a kernel did not anticipate.
- **No holing limit** from De Marre, Krupp, USN Empirical or M79APCLC (the
  0.92 × NBL of `HEAD` had no source).
- **De Marre** refuses any plate that is not homogeneous unless a C is
  supplied (the C = 1.50 that `HEAD` used for face-hardened plate had no
  source), and refuses beyond 30°. The application builds the kernel
  without a C, so in the application face-hardened plate is always
  refused.
- **USN Empirical** refuses face-hardened plate and always warns.
- **Krupp All-Purpose** answers at normal impact only. `HEAD` applied
  `V / cos(Ob)` up to 30°, a law with no source. The C-table is keyed on
  ids that exist in the data, and the single Ste. 42 coefficient is
  offered for APC shells only.
- **Uncertainty bracket** = the envelope over the eight points around the
  shot. A point the kernel refuses marks the bracket incomplete. Where a
  bracket point falls in FACEHARD's 15–20° zone and the shot as entered
  does not, the bracket covers both answers to the program's question.
- **Undocumented plate quality:** bounds from the neighbor armors the
  record names, by role (upper or lower); one anchor gives a one-sided
  bound; a formula with no plate-quality input gives no bound.

Evidence: the formulas as written in `Docs/naval_penetration_data.md`
§1.3, evaluated in the tests with separately typed arithmetic.

```bash
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest tests/test_classical_kernels.py tests/test_uncertainty.py tests/test_range_sweep.py
```

### 1f. Data (`data/`, `src/alpheidae/data/`)

- **Projectile classes.** `calc/facehard/projectile_menu.py` holds Okun's
  eight projectile menus byte for byte (102 entries). The FACEHARD class
  of 58 of the 91 shells changed: 31 to another class, 25 withdrawn, 2
  newly assigned. At `HEAD` 37 shells merely repeated their nation's
  index as the projectile index. As of v2.1, 50 shells carry a class,
  each with the menu entry and its BAS line quoted in the shell's notes;
  the other 41 have none, and FACEHARD refuses them until the user
  chooses one. Where a US shell's Mods fall under two of Okun's entries
  the record carries the class of the latest Mods (section 3).
- **Body weights.** The ten body weights at `HEAD` were all about 0.74 ×
  the total weight, with no source. Seven shells now carry a documented
  one (NPG Report 3-47 Table I; USNTMJ O-19); the rest are empty. Twelve
  shells with a class are soft-capped or hooded and have none, so FACEHARD
  refuses them until a body weight is entered.
- **Range tables.** 8 at `HEAD`, 37 now. `Docs/range_table_verification.md`
  is the record: 17 US tables from page images of BuOrd OP 1188 (the
  16-inch/50 table also against OP 770), 6 from Campbell, 14 as NavWeaps
  prints them. Two former tables were columns of computed penetration
  tables and are deleted. A table is used only for a shot at its own
  muzzle velocity (`registry.range_tables_for(..., mv_fps=)`).
- **Gun records** corrected against their cited pages (the checkpoint
  lists them).
- **Data layer.** Stricter models, errors reported per file, warnings
  instead of crashes for a user's own files, a named error when the data
  folder is missing, and a user's entries never overwritten silently.

```bash
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest tests/test_fh80_projectile_menu.py tests/test_fh80_projectile_mapping.py tests/test_range_table_data.py tests/test_data_loader.py tests/test_data_validation.py tests/test_data_registry.py tests/test_user_data_io.py
.venv/Scripts/python.exe tools/build_range_tables.py
```

The second command checks range-table CSVs against their as-printed
transcriptions under `Docs/reference_range_tables/transcriptions/`
(`--write` would rebuild them; do not use it to make a check pass). It
covers 33 of the 37 shipped tables. The four that predate this cycle
(British 14-inch Mk VII, German 28 cm and 38 cm, French 380 mm) have no
transcription file; `tests/test_range_table_data.py` guards them by a
digest of their cells only.

### 1g. The programs beside real plates (`Docs/test_validation_data/`, `tools/`, `tests/`)

- New datasets with provenance notes and builders; `RESULTS.md` is
  generated by `tools/export_real_world_trials_validation.py` and the same
  numbers are pinned in `tests/real_world_trials_pinned.py`.
- This is a measurement. It is not an acceptance test and nothing was
  tuned to it. The tests assert that the data files are as transcribed,
  that the port's output for every case equals the pinned value, and one
  loose sanity window that exists to catch a slip of units or convention.
- The exception is Okun's own printed FACEHARD 8.0 output: his 22 cases
  were run through `FACEHD80.EXE`, and the port must equal the program.
- `tests/test_m79apclc_real_world_validation.py` and the M79APCLC rows of
  `tests/test_brit_us_german_armor_validation.py` run M79APCLC on capped
  Navy shells. That is **outside the program's stated scope**. They are
  kept as a record of what the application gives when used that way, and
  the first one rebuilds from the data the sentence the kernel shows as
  its caution.

```bash
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest tests/test_real_world_trials.py tests/test_facehard_real_world_validation.py tests/test_brit_us_german_armor_validation.py tests/test_m79apclc_real_world_validation.py -s
```

(`-s` prints the per-plate tables.) Do not edit the pins to make a test
pass: when the port changes on purpose, re-run the export tool and read
the diff of `tests/real_world_trials_pinned.py` and `RESULTS.md`.

### 1h. GUI (`src/alpheidae/gui/`)

- The views take their limits from `uncertainty.compute_shot` (Calculation
  tab, range chart) and `bearing_sweep.sweep_full_circle` (bearing sweep).
  The Damage State tab additionally calls the kernels' own post-impact
  entry points (`FacehardKernel.compute_shot`, `M79APCLCKernel.run` and
  `table_row`). `gui/view_common.py` (new) holds the shared formatting.
- Calculation tab: FACEHARD's questions with the program's prompt text;
  one resolver for striking velocity and angle of fall (manual entry,
  then a range table for the selected muzzle velocity, then the KD
  estimator if its box is ticked); results cleared on every refusal.
- Damage State tab: FACEHD80's two screens verbatim.
- Charts: bounds drawn as bounds; a FACEHARD limit above 4000 ft/s is not
  drawn, as the program prints no number for it.
- Whole ft/s figures round half up, as the programs print.
- No text colour is set without its own background.
  `tests/test_gui_theme.py` measures the contrast of every tab under a
  dark and a light palette, offscreen; the native Windows dark theme
  itself is not part of any test.

The GUI tests take their expected numbers from the calculation layer for
the same shot; they check what is displayed, not the physics.

```bash
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest tests/test_gui_calc.py tests/test_gui_damage.py tests/test_gui_chart_bearing.py tests/test_gui_main_window.py tests/test_gui_theme.py tests/test_smoke_gui.py tests/test_user_data_dialogs.py
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m alpheidae --self-check report.txt
```

The second command is the unattended start-up check (`gui/app.py`,
`self_check`): it loads the shipped data, calculates the start-up shot,
draws the range chart and the bearing sweep, runs the estimator once,
writes `report.txt` and exits 0 or 1. It shows no window.

### 1i. Packaging, version, documents

- The preservation bundle's M79 folder lacked `BRUN45.EXE`, without which
  neither M79 program starts; it is added, and the launchers work from
  any folder (`build/preservation_bundle/make_bundle.py`).
- `build/rebuild_exe.ps1 -Smoke` builds the exe, runs its self-check and
  compares the report with a run from source.
- Version 2.1.0 in `pyproject.toml`, `src/alpheidae/__init__.py` and
  `CITATION.cff`.

```bash
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest tests/test_preservation_bundle.py tests/test_data_packaging.py
```

Not covered by any test: starting DOSBox, and building or running the
exe. The checkpoint records that a trial PyInstaller build of this tree
passed the self-check on the development machine with a report identical
to a run from source, and that it was not tried on a machine without
Python. The macOS and Linux launchers of the bundle have not been run on
those systems.

### The whole suite

```bash
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest
```

As of v2.1: 2,923 passed, none skipped, none expected to fail. (The one
skip the suite used to carry was a placeholder from before the port was
complete, `test_facehard_end_to_end_parity_vs_exe`; it was removed, the
comparison it stood for being the one described in section 1a.)
`.venv/Scripts/python.exe -m ruff check src/ tests/` reports style
findings (no undefined names or syntax errors); lint is not a gate here.

## 2. Looks like a bug, but is the program's behaviour

Each item below was checked against the listing, a stored run, or both.
Flagging one as a defect of the port costs everyone time. If you believe
the *program* does otherwise, capture a run that shows it.

### FACEHARD (`FACEHD80.EXE`, `FH80*.BAS`)

| What you will see | Why it is right |
|---|---|
| Values rounded to single precision after every assignment, and a threshold test that goes the "wrong" way on an exact tie | QuickBASIC stores a variable without `#` as a SINGLE. Labelled runs in `tests/dosbox/fh_edge_cases.json`: "THIN tie 6 x .9 / 12", "MAXOB at a THIN tie: 4.2 in / 12 in". |
| `57.29578` for degrees per radian, `.67` that is not 0.67 | The listing's literals, held as SINGLE constants (edge case "57.29578 vs pi/180 at OB 70"). |
| The square root of a negative energy does not stop the calculation | In the program it yields a not-a-number. The program stops ("Illegal function call") only when that value is next raised with `^`; where it only reaches a `<` test it reads as negative, and the screen says "Projectile Remaining Velocity NOT DEFINED". Edge cases "negative-energy corner"; `tests/test_facehard_bulk_parity.py::test_exe_run_time_error_and_not_defined_corner`. |
| A division by zero does not stop the calculation | The quotient is infinite, and the stop ("Overflow") comes at the next `^`. Zero times infinity prints as `-1.#IND`. Corpus file `review_thin`. |
| A limit shown as `>4000 ft/sec` with no number | FOURKCHK, FH80MAIN.BAS:1707-1717. |
| Striking velocity must be a whole number from 1 to 4000 | FH80MAIN.BAS:421-427. The kernel adapter rounds it (INT(VS + .5)) and says so. |
| Obliquity accepted to 75°, or to 80° on thin plate, and refused beyond | MAXOB, FH80MAIN.BAS:434. |
| The limits of a class-20 US shell jump when plate thickness times obliquity passes a threshold | FH80MAIN.BAS:725-734: for nation 1, projectile 20, when (TD/D)·OB exceeds 32.175 the program falls back to the quality figures of the next-best class. Edge case "Mk 8 DAMCHK tie (32.175)". |
| Between 15° and 20° a soft cap or hood works or fails according to a yes/no answer | The program asks the user (FH80MAIN.BAS:536-545). |
| An uncapped Japanese Type 91 shell with body weight equal to total weight is computed with different projectile constants | FH80MAIN.BAS:391-397 swaps in the pre-WWI uncapped parameters when the cap head is gone. |
| A body weight equal to the total weight changes the result of a capped shell | That is how the program is told the shell has no nose covering (FH80MAIN.BAS:300-304, `IF (WT = WB)` ... `HARD = 0`). |
| The eight limit rows do not move with striking velocity, but the limit marked as applying does | The rows are computed without VS; the dispatch (FH80MAIN.BAS:994-1178) and the row markers use it. |
| A hooded Common shell on Harvey plate gets the nose-breakage code that the comment reserves for "KC-type armors" | FH80SBM2.BAS:584 tests a variable `ARMOR` where the program's variable is `ARMR`. `ARMOR` is never assigned, so the exclusion of plates 3 and 4 never applies. 38 stored runs tell the two readings apart; the program agrees with the port on all of them. |
| `Nose Pieces & Upper Body= 91 ft/sec` and `Nose Pieces & Upper BodyARE VERY SLOW` | The string at FH80SBM2.BAS:1005 has no trailing blank (the one at :1020 has). |
| `WOOD = 12 CEMENT = 6.5 & METAL = 2` | FH80MAIN.BAS:1590-1591 prints no "& " between wood and cement. |
| `Windscreen stripped off by prior impact.  AP cap intact.` for a shell with no AP cap | FH80SBM2.BAS:434 says "Hood intact." only for a hooded class and "AP cap intact." for every other. |
| "If Proj not broken, it & Delta Plug have VERY SLOW Remaining Velocity" directly under a line giving that velocity as several hundred ft/sec | As the program prints it (edge case "VTOTAL case"). |
| `RARELY EFFECTIVE...` on a line of its own, a lone `ft/sec` on the next line | QuickBASIC starts a new line when an item would pass column 80. |
| An exact half is printed rounded up, not to the even digit | QuickBASIC's PRINT at seven significant digits; `tests/test_facehard_qb_print.py`. |
| Body damage reported for a shot that makes no hole, by a rule at the very end | RESULTSPRINT, FH80MAIN.BAS:1569-1571 (`BRK = 10: BDYDM = 1`). |
| Branches in the port that no test executes, each with a comment saying it can never be taken | They are the listing's own dead branches, ported so that the Python can be read beside the BAS. Each comment gives the argument. |

### M79APCLC (`M79apclc.exe`, `M79lprnt.exe`)

| What you will see | Why it is right |
|---|---|
| `_S_HALF_OVER_G = _sng(0.5 / 32.186)` where the listing reads `.5 * (WT / 32.186)` | The executable holds one single-precision constant, 0.5/32.186 (bytes `46 85 7E 3C`), and no 32.186; `M79lprnt.exe` holds 0.5/32.185 the same way. Evaluating the statement as written fails stored runs. `tests/test_m79apclc.py::test_energy_constant_is_the_one_compiled_into_the_exe` searches both executables for the bytes. This is the only place where the port rests on bytes of an executable; nothing was disassembled or decompiled. (The bundle's tests also look for two plain strings: the name `BRUN45` inside each program, and the identification string inside `BRUN45.EXE` that the bundle's attribution text quotes.) |
| `M79lprnt` uses 32.185 where `M79apclc` uses 32.186 | The two listings differ (M79lprnt.bas:101, 103; M79apclc.bas:80). |
| The listing in `Docs/M79APCLC/M79apclc.bas` does not compile: a `+` is missing at lines 96 and 124-125, and statements are broken across lines | The file is a re-wrapped copy and is left untouched. The executable confirms the `+ .5`. |
| A thickness of exactly .001 caliber is refused for a 3-inch shot and accepted for an 8-inch one | M79apclc.bas:36 compares an unrounded quotient of two SINGLEs with the SINGLE literal .001. Fixtures `min_thickness_3in_asked_again`, `min_thickness_8in_accepted`. |
| At a thickness exactly on a row boundary the "wrong" row of coefficients is chosen | Rows are chosen on single-precision T/D. Fixtures `row_tie_*`. |
| A striking velocity equal to the rounded limit "penetrates" with a remaining velocity of 0 | Penetration is decided on whole feet per second (M79apclc.bas:134). Fixtures `vs_at_rounded_nbl_*`. |
| Exactly 80° is computed as 79.9999°, and exactly 6 calibers as 5.99999 | M79apclc.bas:47 and :37. |
| The limit is slightly lower at 1° than at 0° | As the program computes it (16-inch, 2,700 lb, 12 in of plate: 1174 ft/s at 1°, 1175 at 0°). |
| A limit that rounds to 0 gives ratios of `-1.#IND` and `1.#INF`, and the program carries on | Fixture `nbl_rounds_to_zero`. |
| A number such as 1.5078125 prints as 1.507813 | PRINT rounds an exact half up. Fixture `t_over_d_print_tie`. |
| `M79lprnt` skips its plate-quality and elongation questions for a plate under .001 caliber | M79lprnt.bas:37 and :39. |
| No holing limit | The program computes the Navy ballistic limit only. |

### Exterior ballistics (Jurens's 1984 listing)

| What you will see | Why it is right |
|---|---|
| `data/drag_tables/kd8.csv` has four rows of `0,0`, and KD8 between Mach 2.5 and 2.75 is 0.104 × Mach / 2.75 | The listing never assigns M(37..40) / K(37..40); Applesoft holds them at 0 and the lookup at BAS:940-970 interpolates through them. The article prints .109 / .108 / .106 / .105 there; the program never loads them. For the 18 shipped guns above 2,821 ft/s this gives up to 22 ft/s more striking velocity and up to 1.3° less angle of fall than the article's values would. |
| KD8 has an anchor at Mach 0.3 that the article's column lacks | It is in the listing. |
| Below a table's first anchor the coefficient is extrapolated, not held | Line 970 at X = 1. |
| Above the last anchor the solver refuses | The listing stops with a subscript error there. |
| The solver's ranges are 0.4 to 1.0 % short of published runs of the original program | Section 1c. The tests assert the gap. |
| There is no KD2 table | The article's KD2 column is identical to its KD8 column, almost certainly a typesetting error; it is not shipped. |
| `Ballistics_Jurens_1984_Extra_Tables.BAS` is not used, though its tables are denser | It widens the arrays but keeps the 1984 search loop, so most of its slots are never read. `tests/test_kd_bas_verbatim.py` demonstrates this. |

### Deliberate refusals of the application (not program behaviour)

These are decisions of this cycle (section 3), not accidents:

- Krupp All-Purpose refuses every shot that is not at normal impact.
- De Marre and USN Empirical refuse face-hardened plate; De Marre
  refuses beyond 30°.
- No holing limit is shown for any kernel but FACEHARD.
- M79APCLC returns a warning with every shipped shell.
- FACEHARD refuses a shell with no class, and a soft-capped or hooded
  shell with no body weight.
- FACEHARD refuses plates so thin that the limit comes out as 0 ft/sec,
  where the program prints `-1.#IND` or stops.
- A range table for another muzzle velocity is not used; for twelve
  tables this means the first muzzle velocity offered shows "no range
  table" and names the selection that has one.
- An uncertainty bracket can be marked incomplete.
- The net obliquity of an inclined belt struck off the beam is larger
  than Okun's short form gives.

## 3. Decisions awaiting the owner

Taken so that the work could proceed; none is locked in. The checkpoint
(`Docs/v2.1-CHECKPOINT.md`, "Decisions made in this cycle that the owner
may want to reverse") is the authority; this is its list.

1. **KD8 follows Jurens's listing**, with its four unassigned slots, not
   the article's values. One CSV to change back, plus the tests that pin
   the listing's behaviour.
2. **The default class of a US shell whose Mods span two of Okun's
   entries is that of the latest Mods.** The 16-inch Mk 8 is US 20
   (Mods 6-8); for actions before late 1944 it should be run as US 18,
   which the class selector offers.
3. **The kernels receive the exact plate-normal angle**; Okun's cosine
   product is shown beside it. Off the beam against an inclined belt the
   two differ by degrees, which is hundreds of ft/s of limit.
4. **Hull flare is referenced to the bow**, and in a bearing sweep heel
   and yaw change sign on the port side.
5. **No holing limit from the single-limit kernels; Krupp at normal
   impact only; De Marre and USN Empirical refuse face-hardened plate.**
6. **M79APCLC warns on every capped or filled shell.**
7. **Soft-capped and hooded shells are refused by FACEHARD until a body
   weight is entered**; the 0.74 × total-weight values are gone.
8. **Two "range tables" retired**, and the gun-record corrections.
9. **One British 15-inch record unmapped** (the 4crh shell: its record
   names no Mark, and three of Okun's classes could apply).
10. **With several upper (or several lower) neighbor anchors the widest
    envelope is kept**, on the reading that an anchor is an estimate of a
    bound, not a proven bound.
11. **Version 2.1.0** — results differ from 2.0.0 for many shells, and
    the audit trail prints the version.
12. **The logo** is distributed under the repository's licence; the owner
    reports that its artist agreed to that.
13. **Wording.** The project's acknowledgment is "With gratitude to
    Nathan Okun for sharing his work". Two leftovers of other wording were
    brought into line with it: a sentence in the preservation bundle's
    text, and the copyright line of the validation data, which now reads
    "Copyright Nathan Okun; reproduced on NavWeaps.com with permission; no
    commercial use without authorization from NavWeaps".
14. **The uncertainty bracket moves the obliquity by 2.5 degrees.** Okun's
    sentence (NavWeaps, apShellVsArmor.php) says to move the striking
    velocity and the obliquity "by 2.5%" each; the application has always
    used degrees for the obliquity, which is the wider band. Kept, with
    the citation corrected (it had named a page that does not contain the
    sentence).
15. **HCWCALC**, Okun's program for capped shells on homogeneous plate, is
    published with source and executable and could be a fourth port.

## 4. Where a reviewer's time is best spent

In this order.

1. **Anything that would make a stored comparison weaker than it looks.**
   `tests/dosbox/fh_differential.py` (`parse_exe_output`, `in_step`,
   `differences`) decides what counts as agreement for 22,344 runs. Read
   it with the table of section 1a in mind: two kinds of run are accepted
   without the output being compared.
2. **The class of each shell.** The FACEHARD result depends more on the
   projectile class than on anything else in the data. Each mapped shell's
   notes quote Okun's menu entry; `tests/test_fh80_projectile_mapping.py`
   lists, as named exceptions, the records that disagree with their class
   in cap type or designation. Those exceptions deserve a reader who
   knows the shells.
3. **The decisions of section 3**, above all 1, 2 and 3: each changes
   numbers a historian will quote.
4. **Snapshots produced by the software itself.**
   `tests/fixtures/bearing_sweep/m79apclc_iowa_sts_8in_at_20kyd.json` and
   `tests/real_world_trials_pinned.py` guard against change. They are not
   independent evidence that the values are right.
5. **How the 14-inch Mk 16 Mod 4 test pools its shots**
   (`tests/test_facehard_real_world_validation.py`). It groups the 87
   shots by plate number and runs the port at the median thickness and
   obliquity of each group. Of the 20 plate numbers with more than one
   shot, 16 have shots that differ in thickness or obliquity (5A306A1 was
   fired at 20°, 30° and 35°; the number 8915 stands in the file under
   Midvale, on 11-inch plate, and under Bethlehem, on 17-inch plate, and
   the test, grouping by number alone, treats the five shots as one
   plate), and on 9 of the 17 numbers with shots on both sides a shot
   that failed is faster than one that penetrated. Until this cycle's last
   day the test counted "over-prediction" as 7 of 57, leaving out seven
   numbers on which the predicted limit is above a penetrating velocity
   and also below a failing one, and asserted a 15 % bound; it now counts
   by its own stated definition (14 of 57, with 29 under-predicted) and
   pins those figures as measured, and a second test,
   `test_facehard_shot_by_shot_against_the_mk16_trials`, does not pool. Shot by shot,
   each at its own thickness and obliquity, 37 of the 87 shots are on the
   side of the port's limit that their outcome requires (the generated
   file
   `Docs/test_validation_data/facehard_mk16mod4_predictions_vs_observed.csv`
   has the rows). This says nothing against the port, which is judged
   against the executable; it does bear on what the test's summary
   figures mean.
6. **The open list of the checkpoint**, which is the honest inventory of
   what is not done:
   - body weights are missing for 83 of the 91 shells, and classes for
     the 17 unmapped shells that are not HE or HC;
   - capped shells on homogeneous plate have no program of their own
     here. The checkpoint records that Okun's program for that case,
     HCWCALC, is published with source and executable; nothing of it is in
     the repository, and porting it is the owner's decision;
   - Okun's OBLICALC has not been seen; the reference document's
     statements about it are marked unverified;
   - Krupp's oblique curves (G.Kdos. 100) would let that kernel answer
     off the normal;
   - only the US range tables rest on the official documents; one British
     15-inch table (2,400 ft/s, 4crh) matches no recorded velocity of its
     shell; two HC tables print an elevation greater than the angle of
     fall in their first rows and are kept as reference only;
   - not reproduced by design: the state the original programs carry from
     one run to the next, the M79lprnt thickness sweep and its "P" mode,
     the M79apclc printer page;
   - not established: behaviour on a real 8087 as against
     DOSBox-Staging's arithmetic (a store within about 1e-16 of a
     single-precision rounding tie could differ); how FACEHD80 breaks its
     lines on its interactive 80 × 43 screen (the reference is redirected
     output); FACEHD80's "N" answer to its limits-page question;
   - limits of 0 ft/sec: the port refuses where the program prints
     `-1.#IND`;
   - the data models: `Shell.cap_type` uses `soft` for a hood as well as
     a soft AP cap and cannot record "not stated"; the armor model
     requires hardness and year fields that no kernel reads;
   - view-layer leftovers listed in the checkpoint (the damage tab
     repeating two print thresholds of `report.py`; the chart's fixed
     sample grid; `nbl_crossings` interpolating through limits the chart
     does not draw; expert angle mode assuming a vertical plate in the
     chart and sweep, which it says);
   - the PyInstaller build has not been tried on a machine without
     Python;
   - `image.png` in the repository root is a leftover from before the
     rename (ignored by git).

Lower priority: style. `ruff` reports findings in `src/` and `tests/`;
none is an undefined name.

## 5. Conventions to keep in mind

- **Angles** are stored from the normal (0° = square-on, 90° = grazing)
  inside the kernels. The conversion happens in
  `geometry/compound_angle.reduce_to_net_obliquity`, whose module
  docstring fixes every sign convention.
- **Refusal, not exception, and never a guess.** A kernel that cannot
  answer returns a refusal with its reason. A value that no source gives
  is left empty in the data, not estimated.
- **Strict models.** All Pydantic models use `extra="forbid"`: a new YAML
  field needs a model field.
- **Citations.** A numeric YAML field that can be traced carries a
  `_sources:` block. A shell's FACEHARD class must be the menu entry that
  names or classes it, quoted in its notes; `body_weight_lb` is left empty
  unless a document gives it.
- **Stored runs are not edited.** A port change that alters a stored
  comparison is wrong unless a fresh capture of the executable says
  otherwise.
- **Calculation before views.** The calculation layer is the gate; a
  view is to format, not to compute (the known leftovers are in the open
  list above).
- **Wording.** The acknowledgment is "With gratitude to Nathan Okun for
  sharing his work", with thanks to William Jurens for the 1984 paper and
  listing. Attribution stays in source headers, the README and the About
  tab.

Thanks for the review.
