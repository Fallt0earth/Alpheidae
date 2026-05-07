# Smoke test checklist — clean Windows VM

Manual steps for verifying `NavalPenetration.exe` on a Windows machine
without Python or any project dependencies installed.

## Prerequisites
- Fresh Windows 10/11 VM (or laptop with no Python install)
- `dist/NavalPenetration.exe` copied to the Desktop

## Steps

1. **Launch:** double-click `NavalPenetration.exe`. The main window should
   open within 5 seconds. Status bar should read e.g.
   *"7 armors • 5 guns • 1 range tables loaded"*.

2. **Calculation tab — happy path:**
   - Gun: `US — 16"/50 Mark 7 (1943)`
   - Shell: `US_AP_Mk8 — APCBC 2700 lb`
   - MV: ◉ new gun
   - Range: `20000 yd` (V_strike auto-fills to ~1740 fps, AoF to 14.92°)
   - Armor: `US — U.S. Class A (WWII, ...)`
   - Thickness: `12.0 in`
   - Angles: ◉ Detailed; default broadside (target_angle = 90°)
   - Kernel: `FACEHARD`
   - Click **Calculate**

   Expected: NBL ≈ 1086 fps, HBL ≈ 988 fps; "Penetration: YES (NBL)";
   audit trail shows compound-angle reduction, ARMORINFO/SCALEFACTOR/SETOBMULT
   intermediates; citation list links to navweaps.

3. **Pen vs Range tab:**
   - Click **Plot vs Range →** on Calc tab. App switches to chart tab.
   - Chart shows three curves (V_strike red dashed, NBL blue, HBL green) and
     a vertical gray line at the V_strike=NBL crossover range.
   - Use the matplotlib toolbar **Save** button to export PNG to Desktop.
   - Confirm PNG opens in Windows Photos.

4. **Unsourced-PQF banner:**
   - Back on Calc tab, change Armor to `RU — Russian/Soviet legacy
     homogeneous (PQF undocumented)`.
   - Kernel: `M79APCLC`
   - Check **Override V_strike & AoF**, set V_strike = 2000, AoF = 10°.
   - Click **Calculate**.

   Expected: Red banner at top of result pane reading "This armor's plate
   quality factor is undocumented in the historical record (Okun §7.5)…";
   NBL/HBL show *n/a (bounded)* with a fps range derived from the US STS
   neighbor; "Penetration: INDETERMINATE".

5. **About tab:**
   - Switch to About. Confirm "In Remembrance — Nathan Okun (d. 2024)"
     section is visible and respectful, with attribution links to navweaps
     and combinedfleet that open in the system browser.

If all five steps pass, the build is clean.
