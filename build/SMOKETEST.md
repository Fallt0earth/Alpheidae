# Smoke test checklist — clean Windows VM

Manual steps for verifying `Alpheidae.exe` on a Windows machine
without Python or any project dependencies installed.

The point of the checklist is that the packaged program behaves like a run
from source (`.venv/Scripts/python.exe -m alpheidae`) of the same commit.
Where a step names a number, run the same inputs from source first and
compare: the two must agree exactly. Labels and wording on screen may have
moved since this file was written; the things to check have not.

## Prerequisites
- Fresh Windows 10/11 VM (or laptop with no Python install)
- `dist/Alpheidae.exe` copied to the Desktop
  (built with `.venv/Scripts/python.exe -m PyInstaller build/pyinstaller_app.spec --clean`
  or `build/rebuild_exe.ps1`)

## Before the manual steps: the unattended check

`Alpheidae.exe --self-check report.txt` starts the program without showing
a window, does what a first-time user does (Calculate on the start-up shot,
plot it against range, sweep it round the compass, one run of the KD-table
trajectory estimator), writes what it found to `report.txt` and exits: exit
code 0 and a last line `RESULT: OK`, or 1 and `RESULT: FAILED (...)` naming
the step. The same flag works from source
(`.venv/Scripts/python.exe -m alpheidae --self-check report.txt`), and the
two reports must agree on every line but the second ("packaged build:").

`build/rebuild_exe.ps1 -Smoke` runs both and compares them. On the clean
machine, run the exe with the flag and compare `report.txt` with the one
from the build machine. A build that passes this has loaded its data and
used Qt, matplotlib and SciPy; the steps below are what it cannot see: the
window on a real screen, the dialogs, the user-data folder.

## Steps

1. **Launch:** double-click `Alpheidae.exe`. The main window should
   open within a few seconds. The status bar lists how many armors, guns and
   range tables were loaded: all three numbers must be non-zero and equal
   the number of `*.yaml` files in `data/armors/`, `data/guns/` and
   `data/range_tables/` of the commit that was built.
   If the program exits at once instead, the data did not load — see
   "If the window never appears" below.

2. **Calculation tab — happy path:**
   - Gun: `US — 16"/50 Mark 7 (1943)`
   - Shell: `US_AP_Mk8` (APCBC, 2700 lb)
   - Muzzle velocity: new gun (2500 ft/s)
   - Range: `20000 yd` (the Iowa range table gives V_strike 1740 fps and an
     angle of fall of about 14.9°)
   - Armor: `US — U.S. Class A (WWII, ...)`
   - Thickness: `12.0 in`
   - Angles: detailed inputs, default broadside (target angle 90°)
   - Kernel: `FACEHARD`
   - Click **Calculate**

   Expected: NBL 1085 fps and HBL 987 fps (what the FACEHARD port gives for
   a 16 in, 2700 lb, 2000 lb-body AP Mk 8 at 1740 ft/s and 14.92° against
   12 in of U.S. Class A; confirm against a run from source), a verdict of
   complete penetration, an audit trail that shows the compound-angle
   reduction and the FACEHARD intermediates, and a citation list.

3. **Pen vs Range tab:**
   - Click the plot-versus-range button on the Calculation tab. The app
     switches to the chart tab.
   - The chart shows the striking-velocity curve and the NBL and HBL curves
     over the range table's span.
   - Use the matplotlib toolbar **Save** button to export a PNG to the Desktop.
   - Confirm the PNG opens in Windows Photos.

4. **Unsourced-PQF refusal:**
   - Back on the Calculation tab, change Armor to `RU — Russian/Soviet legacy
     homogeneous (PQF undocumented)`.
   - Kernel: `M79APCLC`
   - Override V_strike and angle of fall by hand: V_strike = 2000, AoF = 10°.
   - Click **Calculate**.

   Expected: a red banner saying that this armor's plate quality factor is
   undocumented; no single NBL/HBL value — only a bound derived from the
   US STS neighbor armor; no YES/NO verdict.

5. **User data folder:**
   - Data ▸ Add Armor…: every numeric field starts "(not set)". Press Save
     with the form empty: the dialog stays open and lists what is missing.
     Cancel.
   - Data ▸ Manage User Entries… opens and shows the user data directory
     (`%APPDATA%\alpheidae\user_data`).

6. **About tab:**
   - Switch to About. Confirm the "With Gratitude — Nathan Okun"
     section is visible and respectful, with attribution links to navweaps
     and combinedfleet that open in the system browser.

If all six steps pass, the build is clean.

## If the window never appears

The exe is built without a console (`console=False` in
`build/pyinstaller_app.spec`), so an error at start-up has nowhere to print.
Run `Alpheidae.exe --self-check report.txt` first: an error inside the
program's own code is written to the report with its traceback. If no
report appears, the program did not get as far as its own code (a missing
DLL, an import error): temporarily set `console=True` in the spec, rebuild,
and start the exe from a terminal to see the message. A missing or incomplete `data` folder in the
build is reported as "Alpheidae could not find its data files" with the
folder it looked in.

## Preservation bundle (separate deliverable)

`dist/Okun-Preservation-Bundle.zip` is checked on a machine with
DOSBox-Staging installed:

1. Extract the zip into a folder whose name contains a space.
2. From a *different* folder (for example by a shortcut, or `cmd` in
   `C:\`), start `Run_FACEHARD.bat`: FACEHARD's first prompt appears.
3. Same for `Run_M79APCLC.bat`: M79APCLC's title and first prompt appear.
   The failure this step guards against is the message
   `Error in loading RTM: BRUN45.EXE - Cannot find file in PATH`.
4. Leave each program; at the DOSBox prompt type `EXIT`.

`tests/test_preservation_bundle.py` checks the zip's contents and the
launcher texts without DOSBox; it does not start the programs.
