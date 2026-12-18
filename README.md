<p align="center">
  <img src="src/alpheidae/resources/alpheidae.png" width="240"
       alt="Alpheidae logo: a pistol shrimp in a striped sailor shirt, bursting out of a riveted armor-plate frame">
</p>

# Alpheidae

> The open-source successor to Nathan Okun's FACEHARD 8.0.

Academic-historian tool for simulating naval armor penetration outcomes
(1905–1945, with future expansion pre-1905). Five user-selectable
penetration kernels, compound-angle-of-impact reduction, range-table
ballistic lookup, ±2.5% V / ±2.5° Ob epistemic uncertainty bracketing,
and explicit refusal of single-value answers for armors with no
documented Plate Quality Factor. This is version 2.2.0.

The name is taken from *Alpheidae*, the pistol-shrimp family — the
snapping-claw shockwave is a fitting metaphor for armor-piercing
ballistics. The historical centrepiece is Okun's **FACEHARD** algorithm,
ported statement by statement from his QuickBASIC source and compared
with his original compiled program on stored runs (the next section says
exactly what that comparison covers); the original `FACEHD80.EXE` is
preserved unmodified in the `Okun-Preservation-Bundle` that ships
alongside this application.

## What is established, and what is not

The two Okun ports are judged against his original programs, run under
the DOSBox-Staging emulator, and against nothing else. The runs are
stored in the repository and replayed by the test suite, so no emulator
is needed to check them. As of v2.1:

- **FACEHARD.** `tests/fixtures/facehard/bulk/` holds 22,344 runs of
  `FACEHD80.EXE`.
  - In 21,191 the program printed its two result screens, and the port
    prints both screens character for character.
  - In 882 it asked again for an answer it would not take, and the port
    refuses the same input.
  - In 73 it stopped with a QuickBASIC run-time error ("Illegal function
    call" or "Overflow"), and the port stops with the same error.
  - In the remaining 198 — plates of a few thousandths of an inch, whose
    limits come out as 0 ft/sec — the program's arithmetic produces a
    not-a-number: it then either prints `-1.#IND` in place of a limit
    (102 runs) or stops with "Overflow" a few steps later (96). The port
    stops at the not-a-number and refuses the shot; it does **not**
    reproduce what the program does after it.

  The same character-for-character comparison holds on 60 further
  captures of sentences the program rarely prints and on the 64 named
  scenarios. The harness that drives the program and compares is
  `tests/dosbox/fh_differential.py`; the stored runs are replayed by
  `tests/test_facehard_bulk_parity.py` and
  `tests/test_facehard_report_text.py`.
- **M79APCLC.** Every number `M79apclc.exe` printed on 12,177 stored runs,
  and `M79lprnt.exe` on 3,042 (one table row each), is reproduced — whole
  numbers digit for digit, the others to the seven significant digits the
  programs print — and the port refuses the answers the programs asked
  for again (450 and 225 of those runs). Harness:
  `tests/dosbox/m79_differential.py`; replayed by
  `tests/test_m79_exe_corpus.py`.
- **Exterior ballistics.** Jurens's listing is Applesoft BASIC and cannot
  be run under DOSBox. The tests execute the listing as text with a small
  interpreter (`tests/kd_reference/applesoft.py`) and compare the port's
  drag-table lookup and atmosphere formulas with it value for value. The
  trajectory is not stepped the way the listing steps it, and the port
  does not reproduce the ranges the original program printed (see
  Acknowledgments).
- **The other three kernels** are formulas from the literature. There is
  no program to compare them with; the tests hold them to the formula as
  the reference document gives it.
- **Not established:** how the original programs behave on a real 8087
  coprocessor, as against DOSBox-Staging's arithmetic; how FACEHD80 breaks
  its lines on its interactive screen (the stored screens are redirected
  output); FACEHD80's "N" answer to its limits-page question. Not
  reproduced by design: the programs' state from one run to the next
  ("RETURN repeats the previous value", "ANOTHER RUN"), M79lprnt's sweep
  over thicknesses (one table row is ported) and the printer page of
  M79apclc.

Whether Okun's programs agree with plates that were actually fired at is
a different question from whether the ports agree with his programs. It
is measured, not assumed, in `Docs/test_validation_data/RESULTS.md`.

## Acknowledgments

Alpheidae stands on the shoulders of two foundational figures in
naval ballistics and armor research:

- **W. J. Jurens** — His 1984 article *"Exterior Ballistics with
  MICROCOMPUTERS"* (Warship International No. 1, 1984) provided the
  algorithmic foundation for this project's exterior ballistics module.
  The KD8 drag table shipped is the one in his **program listing**, slot
  for slot — including four slots between Mach 2.5 and 2.75 that the
  listing never assigns, which make the program use a lower drag
  coefficient there than the article's printed table shows. The port
  reproduces the program; the article's values are not used. The KD1 and
  KD7 tables are transcribed from the article's printed tables, which the
  listing does not contain (KD2 omitted — the article's KD2 column is
  identical to its KD8 column, almost certainly a 1984 typesetting
  error). The forces, the three atmosphere laws and the table lookup
  follow the listing statement by statement. The trajectory is integrated
  with scipy's adaptive RK45, not with the listing's own stepping scheme:
  the three published runs of the original program that the project holds
  are 0.4 to 1.0 % longer in range than this module gives for the same
  inputs, and the tests assert that gap. All of this is documented in
  `Docs/exterior_ballistics_provenance.md`. Jurens granted permission
  for non-commercial reproduction of his program; this implementation is
  independent Python 3 work written from his published listing and
  article.

- **Nathan Okun** — His decades of work on naval armor
  penetration, distributed via NavWeaps.com (Tony DiGiulian's site),
  is the basis of this project's FACEHARD and M79APCLC porting work.
  The ports are written from his QuickBASIC source listings, kept
  unmodified in `Docs/facehard/` and `Docs/M79APCLC/`: the algorithms,
  the projectile and armor tables and the wording of the printed results
  are his. They are checked by running his original executables under
  DOSBox-Staging and comparing what they print. The executables were not
  decompiled or disassembled; one constant in `M79apclc.exe` (and its
  counterpart in `M79lprnt.exe`) was located by its byte pattern, to
  settle how one statement of the listing was compiled (see the module
  docstring of `src/alpheidae/calc/m79apclc.py`).

Anyone redistributing or building on Alpheidae is asked to preserve
these acknowledgments out of respect for the underlying work.

With gratitude to Nathan Okun for sharing his work, and to William
Jurens for the 1984 paper and listing.

## Features

- **Five penetration kernels**, user-selectable per calculation:
  - **FACEHARD** (Okun; port of `FH80MAIN.BAS`, `FH80SBM1.BAS`,
    `FH80SBM2.BAS`) — face-hardened armor. The Calculation tab puts the
    program's own questions in the program's own words: the projectile
    class from Okun's menus, weight as fired and body weight, the
    nose-covering questions, the 15–20° soft-cap question, curved plate,
    backing. The Damage State tab shows the program's two result screens
    verbatim. Input the program would ask for again is refused with the
    program's rule.
  - **M79APCLC** (Okun; port of `M79apclc.bas`) — homogeneous ductile
    armor: Navy ballistic limit, exit angle, remaining velocity. The
    program models an uncapped solid shot ("no AP cap, hood, or
    windscreen, and no explosive filler cavity"). For a shell whose record
    shows a cap, a windscreen or a filler — every shell shipped as of
    v2.1 — the result carries a warning that quotes the program's own
    scope and a measured comparison: on 46 measured limits of capped US
    Navy AP against Class B plate the program's limit was a median 6.6 %
    below the measured one at 0–36° obliquity and 11.2 % above it at
    50–65°.
  - **De Marre Nickel-Steel** (ca. 1890) — homogeneous plate, with
    C = 1.21. It refuses face-hardened plate, for which no C is on
    record, and refuses beyond 30° obliquity. (The kernel accepts a C
    from a caller; the application has no field for one.)
  - **Krupp All-Purpose** (G.Kdos. 100, with the documented per-pair
    C-table) — answers at normal impact only. The reference gives the
    formula "for normal obliquity only"; the German oblique curves are
    not in hand, and no substitute is applied.
  - **USN Empirical / Garzke-Dulin** (Priestle's reverse-engineered fit)
    — refuses face-hardened plate, and every answer carries a warning.
  - Only FACEHARD computes a holing limit. The other four give one limit
    each, and no holing figure is shown for them.
- **Compound angle of impact.** The kernels receive the exact angle
  between the shell's line of flight and the plate normal, worked out from
  the historical inputs (angle of fall, belt or deck inclination, target
  angle, hull flare, the ship's heel and pitch, projectile yaw at half
  magnitude) for a belt, deck, turret face, barbette, conning tower or
  longitudinal or transverse bulkhead. Okun's short form,
  `cos(θ_net) = cos(θ_v)·cos(θ_h)`, is shown beside it; the two agree for
  a vertical plate or a broadside hit and differ by degrees for an
  inclined belt struck off the beam. A raw θ_v / θ_h expert mode applies
  the short form directly.
- **Range tables.** 37 published range tables, for 27 of the 53 guns (as
  of v2.1): 17 US Navy tables read from page images of BuOrd OP 1188 (the
  16-inch/50 table also from OP 770), 6 from Campbell's *Naval Weapons of
  World War Two*, and 14 as the NavWeaps gun pages print them. No official
  table of another navy was seen. A table is used only for a shot at its
  own muzzle velocity, with straight-line interpolation between printed
  rows; striking velocity and angle of fall can also be entered by hand.
  `Docs/range_table_verification.md` records where every table comes from.
- **KD-table exterior-ballistics estimator** — opt-in, for shots no range
  table covers: Jurens's KD8 table at a form factor of 1.0, with no
  adjustment to the shell. Set against the 37 shipped range tables, its
  median error per table has a median of 3.2 % in striking velocity and
  0.78° in angle of fall (the worst tables: 9.6 % and 1.78°); with a
  form factor fitted to each table, 1.9 % and 0.31°
  (`Docs/v1.7-kd-validation-report.txt`). Its values are marked as
  estimates wherever they are used.
- **Uncertainty bracket** on every result (±2.5% V / ±2.5° Ob, after Okun's
  advice to vary both about the actual impact; his sentence gives 2.5% for
  each, the degrees are this program's reading): the envelope over the
  eight combinations around the shot. A
  combination the kernel cannot answer marks the bracket incomplete, with
  the reason, instead of shrinking it.
- **No single value for armor of undocumented plate quality.** Such an
  armor gets bounds computed from the documented neighbor armors its
  record names, each an upper or a lower anchor; one anchor gives a
  one-sided bound. A formula with no plate-quality input gives no bound.
- **Refusal rather than a guess.** A kernel that cannot answer returns no
  number and says why. FACEHARD needs a projectile class from Okun's
  menus, and for a soft-capped or hooded class a body weight. As of v2.1,
  50 of the 91 shipped shells carry a class; FACEHARD refuses the other
  41 until the user chooses one, and 12 of the 50 (soft-capped or hooded
  classes with no body weight on record) until a body weight is entered.
  Only 8 shells have a documented body weight. Without one FACEHARD still
  gives the limits of a hard-capped or uncapped shell, but not its
  post-impact results.
- **Audit trail and citations** for every calculation — the inputs, the
  angle reduction, the intermediate values and the sources are shown in
  the GUI.
- **Penetration-vs-range chart** (matplotlib), from the range table or,
  if selected, the estimator.
- **Polar / wind-rose pen-vs-bearing chart** with table view and CSV
  export — one ship in one attitude seen from every bearing.
- **User-defined guns and armors** via in-app Add / Manage Entries
  dialogs, persisted under `%APPDATA%\alpheidae\user_data\`.

## Two deliverables

1. **`Alpheidae.exe`** — the GUI simulator (this app).
2. **`Okun-Preservation-Bundle.zip`** — Okun's original `FACEHD80.EXE`
   and `M79apclc.exe` (with `M79lprnt.exe`, his source files, and the
   QuickBASIC run-time module `BRUN45.EXE` that the programs need),
   launchers for Windows, macOS and Linux, and a copy of DOSBox-Staging
   if the builder is given one. It is for running his programs
   themselves on current systems. The commands of the Windows launchers
   were run by hand under DOSBox-Staging in December 2026 (M79APCLC to a
   result, FACEHARD as far as mounting its folder); the macOS and Linux
   launchers have not been run on those systems. `M79lprnt.exe` prints
   to a printer, which DOSBox does not provide, so it has no launcher.
   (Bundle name unchanged — it preserves Okun's binaries, which are
   distinct from the Alpheidae application.)

## Building from source

```bash
# Setup (Python 3.11 or later)
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e .[dev]

# Run from source
.venv/Scripts/python.exe -m alpheidae
# OR (after editable install): alpheidae

# Run the tests (the offscreen platform keeps the GUI tests from opening windows)
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest

# The calculation gate alone: the ports against the stored runs of the
# original programs (about 15 seconds)
QT_QPA_PLATFORM=offscreen .venv/Scripts/python.exe -m pytest -m facehard_parity

# Unattended start-up check: loads the data, calculates the start-up shot,
# draws both charts, runs the estimator once, writes a report, exits 0 or 1
.venv/Scripts/python.exe -m alpheidae --self-check report.txt

# Build single-file Windows .exe via PyInstaller
.venv/Scripts/python.exe -m PyInstaller build/pyinstaller_app.spec --clean
# Output: dist/Alpheidae.exe
# Or build and then compare the exe's self-check with a run from source:
pwsh -File build/rebuild_exe.ps1 -Smoke

# Build the preservation bundle
.venv/Scripts/python.exe build/preservation_bundle/make_bundle.py
# Output: dist/Okun-Preservation-Bundle.zip
```

The supported ways to run Alpheidae are an editable install of a source
checkout and the PyInstaller build: the `data/` folder sits beside the
package, not inside it. DOSBox-Staging is needed only to capture new
runs of the original programs, never to run the tests.

A PyInstaller build of the v2.1 tree passed the self-check on the
development machine, with a report identical to a run from source. It
has not been tried on a machine without Python; `build/SMOKETEST.md` is
the checklist for that.

### Microsoft Store package

`build/make_msix.py` builds the MSIX package for the Microsoft Store (the
Store signs what it publishes, so an install from it raises no SmartScreen
warning) and can test it inside a registered package:

```bash
.venv/Scripts/python.exe build/make_msix.py --check
```

`build/STORE.md` has the whole procedure: the identity values from Partner
Center, the submission fields and the listing text. `PRIVACY.md` is the
privacy policy the listing links to.

## What the tests establish

As of v2.2 the suite has 2,952 passing tests, none skipped. What each
layer shows, and against what evidence:

- **FACEHARD against `FACEHD80.EXE`**
  (`tests/test_facehard_bulk_parity.py`,
  `tests/test_facehard_report_text.py`, `tests/test_facehard_parity.py`).
  Evidence: stored runs of the original program. Shows that the port
  prints what the program prints and declines what the program declines,
  as set out above. `tests/test_fh_differential_harness.py` feeds the
  comparison itself deliberately wrong values, to show that it would
  notice.
- **M79APCLC against `M79apclc.exe` and `M79lprnt.exe`**
  (`tests/test_m79_exe_corpus.py`, `tests/test_m79apclc.py`). Evidence:
  stored runs of both programs. The same tests show that plausible wrong
  readings of the program's arithmetic (rounding intermediate results to
  single precision too early) fail against the stored runs.
- **Tables and menus against the listings**
  (`tests/test_fh80_projectile_menu.py`, `tests/test_facehard_spike.py`,
  `tests/test_kd_drag_tables.py`). Evidence: the text of the BASIC
  files, read at test time. Okun's eight projectile menus and the KD8
  drag table equal their listings entry for entry.
- **Exterior ballistics against Jurens's listing**
  (`tests/test_kd_bas_verbatim.py`, `tests/test_kd_jurens_parity.py`,
  `tests/test_kd_solver.py`, `tests/test_kd_atmosphere.py`). Evidence:
  the listing executed as text. Shows that the solver integrates the
  listing's equations — within 0.1 % of the listing at a fixed 0.05 s
  step — and states by how much it differs from published runs of the
  original program.
- **Shipped data** (`tests/test_range_table_data.py`,
  `tests/test_fh80_projectile_mapping.py`, `tests/test_data_loader.py`,
  `tests/test_data_validation.py`). Evidence: the as-printed
  transcriptions of the range tables and the text of Okun's menus. Shows
  that no range-table cell can change unnoticed (33 of the 37 tables are
  also rebuilt from their transcriptions), and holds every shell's
  FACEHARD class to what the menu says of it in calibre, Mark, Mod and
  cap; the records that disagree with their class in one of these are
  listed in the test as named exceptions.
- **Geometry** (`tests/test_compound_angle.py`,
  `tests/test_bearing_sweep.py`). Evidence: closed forms worked by hand
  and two separately written rigid-body models. Shows that the net
  obliquity is the angle between line of flight and plate normal under
  the stated sign conventions.
- **Literature kernels, uncertainty and refusals**
  (`tests/test_classical_kernels.py`, `tests/test_uncertainty.py`,
  `tests/test_facehard_inputs.py`). Evidence: the formulas as the
  reference document gives them, and the programs' input rules. Shows
  that each formula is computed as written, that every kernel refuses
  outside its stated range instead of raising or returning a number, and
  that undocumented armor never gets a central value.
- **The ports beside real plates** (`tests/test_real_world_trials.py`,
  `tests/test_facehard_real_world_validation.py`,
  `tests/test_brit_us_german_armor_validation.py`,
  `tests/test_m79apclc_real_world_validation.py`). Evidence: transcribed
  firing trials and acceptance specifications. These measure; they are
  not an acceptance test and nothing was tuned to them. They fix the
  port's output for every row so that a change shows up, and they check
  that the port equals `FACEHD80.EXE` on the cases Okun himself
  published. Among them is the table M79APCLC was built on, Hershey's
  3-inch M79 firings (NPG Report 2-46, all 152 rows, keyed twice from the
  scan): the port is a median 0.2 % from the measured limit on the 106
  rows the report corrects to a standard plate, level up to 35° of
  obliquity and about 2.6 % high from there to 49°.
- **The GUI** (`tests/test_gui_*.py`, `tests/test_smoke_gui.py`,
  `tests/test_user_data_dialogs.py`). Evidence: the calculation layer.
  Shows that each tab displays what the calculation layer returns for the
  same shot, that every tab and dialog runs end to end offscreen, and
  that text stays readable on a dark and on a light theme.
- **Packaging** (`tests/test_preservation_bundle.py`,
  `tests/test_data_packaging.py`). Shows what the bundle contains and
  that the version numbers agree. No test starts DOSBox or builds the
  exe.

## Where to read more

- `Docs/v2.1-CHECKPOINT.md` — what the December 2026 audit established
  and changed, the decisions awaiting the owner, and the open list.
- `Docs/test_validation_data/RESULTS.md` — the ports against real firing
  trials.
- `Docs/range_table_verification.md` — the source of every range table,
  and what NavWeaps prints differently from the documents it cites.
- `Docs/exterior_ballistics_provenance.md` — the Jurens listing, the drag
  tables and the license trail.
- `Docs/v2.1-research-request.md` — the data still wanted.

## Source attribution

- **Reference document:** `Docs/naval_penetration_data.md` (assembled with
  citations to navweaps, combinedfleet, BuOrd OP 770, G.Kdos. 100, USNTMJ
  reports, Bagnasco & de Toro, Jordan & Dumas, Garzke & Dulin)
- **FACEHARD source:** `Docs/facehard/` — Okun's FH80MAIN/SBM1/SBM2.BAS
  and FACEHD80.EXE (publicly distributed via combinedfleet.com), with
  BRUN45.EXE, Microsoft's QuickBASIC 4.5 run-time module, which the
  compiled programs load
- **M79APCLC source:** `Docs/M79APCLC/` — Okun's M79apclc.bas and
  M79lprnt.bas with their executables (publicly distributed via
  navweaps.com)
- **Exterior-ballistics source:** `Docs/Jurens_Ballistics/` — Jurens's
  1984 listing, and a 2018 third-party extension kept for reference only
- **Range tables:** `Docs/reference_range_tables/` — the as-printed
  transcriptions behind `data/range_tables/`
- **Firing trials:** `Docs/test_validation_data/` — each dataset with a
  note on where it came from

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
carry epistemic uncertainty (a ±2.5% V / ±2.5° Ob bracket, after Okun).
Armors with no documented Plate Quality Factor refuse single-value answers.
Verify against primary sources (BuOrd OP 770, G.Kdos. 100, USNTMJ reports,
NPG reports) before publication.
