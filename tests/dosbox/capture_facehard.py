"""Capture FACEHD80.EXE outputs via DOSBox-Staging for FACEHARD parity tests.

Drives Okun's original FACEHD80.EXE with scripted inputs and parses N1/N4
(NBL with/without damage) and H1/H4 (HBL with/without damage) values.

Run manually:
    .venv/Scripts/python.exe tests/dosbox/capture_facehard.py
"""

from __future__ import annotations

import dataclasses
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# v1.5 Item 9: path discovery via env var > standard install locations.
# Override with $NAVPEN_DOSBOX_EXE or $DOSBOX_EXE if your install is elsewhere.
import sys as _sys

_sys.path.insert(0, str(REPO_ROOT / "src"))
from alpheidae.data.packaging import find_dosbox_exe  # noqa: E402

DOSBOX_EXE = find_dosbox_exe()
if DOSBOX_EXE is None:
    raise SystemExit(
        "Could not locate dosbox.exe. Set $NAVPEN_DOSBOX_EXE to the absolute "
        "path, or install DOSBox-Staging in a standard location."
    )
FH_EXE = REPO_ROOT / "Docs" / "facehard" / "FACEHD80.EXE"
BRUN45_EXE = REPO_ROOT / "Docs" / "facehard" / "BRUN45.EXE"
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures" / "facehard"
FIXTURES_DIR.mkdir(parents=True, exist_ok=True)


@dataclasses.dataclass(frozen=True)
class FHCase:
    """One FACEHD80 scenario."""

    name: str
    plate_thickness_in: float
    armor_index: int          # 1-25 per ARMORINFO
    nation_index: int         # 1-8
    projectile_index: int     # per-nation projectile index
    diameter_in: float
    weight_lb: float
    body_weight_lb: float     # WB; constraint: WT/2 <= WB <= WT
    striking_velocity_fps: int
    obliquity_deg: int
    # Answers to the nose-coverings prompt block (FH80MAIN.BAS:318-388).
    # Default ("N", "N") covers every path that asks two questions:
    #   capped non-JP:      "AP Cap removed?"          + "only Windscreen removed?"
    #   uncapped non-JP:    "Hood+Windscreen removed?" + "only Windscreen removed?"
    #   JP proj 8/9 (CAPHD=2): "AP Cap removed?"       + "Windscreen and Cap Head removed?"
    # JP proj 10 (CAPHD=1) skips the AP-cap question (MAIN:318 `CAPHD <> 1`)
    # and asks ONLY the cap-head question → ("N",).
    # Cap-head removal on JP 8/9: ("N", "Y", "0") — the "0" answers the
    # combined windscreen+cap-head weight prompt (WCHWT=0 keeps WT unchanged).
    nose_lines: tuple[str, ...] = ("N", "N")
    # Mirrors CAPHDRMV=1 runs; consumed by the parity tests to set
    # FacehardInputs.caphd_removed.
    caphd_removed: bool = False
    # Answers "Y" to "Is plate strongly curved...?" (FH80MAIN.BAS:229);
    # consumed by the parity tests to set FacehardInputs.curved_plate.
    curved_plate: bool = False


# Diverse FACEHARD cases. Each must:
#   - Use only "happy path" parameters (no AP cap removal, no curved plate, no backing)
#   - Avoid shatter regime (we'll capture those separately later)
#   - Stay below OB=70° (above which unshattered penetration is impossible)
CASES: list[FHCase] = [
    # 1. Iowa AP Mk 8 vs WWII Class A — the validated reference case
    FHCase("iowa_ap8_wwiicla_12in_0deg", 12.0, 20, 1, 20, 16.0, 2700.0, 2000.0, 2000, 0),
    FHCase("iowa_ap8_wwiicla_12in_15deg", 12.0, 20, 1, 20, 16.0, 2700.0, 2000.0, 2000, 15),
    FHCase("iowa_ap8_wwiicla_12in_30deg", 12.0, 20, 1, 20, 16.0, 2700.0, 2000.0, 2000, 30),
    FHCase("iowa_ap8_wwiicla_12in_45deg", 12.0, 20, 1, 20, 16.0, 2700.0, 2000.0, 2000, 45),
    FHCase("iowa_ap8_wwiicla_12in_60deg", 12.0, 20, 1, 20, 16.0, 2700.0, 2000.0, 2000, 60),
    # 2. Iowa AP Mk 8 vs WWII Class A improved (1944+) — armor 21
    FHCase("iowa_ap8_wwiicla2_14in_0deg", 14.0, 21, 1, 20, 16.0, 2700.0, 2000.0, 2000, 0),
    FHCase("iowa_ap8_wwiicla2_14in_30deg", 14.0, 21, 1, 20, 16.0, 2700.0, 2000.0, 2000, 30),
    # 3. Bismarck 38cm vs KCNA2 (armor 10, DE proj 15)
    FHCase("bismarck_38cm_kcna2_14in_0deg", 14.0, 10, 3, 15, 14.96, 1764.0, 1300.0, 2200, 0),
    FHCase("bismarck_38cm_kcna2_14in_30deg", 14.0, 10, 3, 15, 14.96, 1764.0, 1300.0, 2200, 30),
    FHCase("bismarck_38cm_kcna2_14in_45deg", 14.0, 10, 3, 15, 14.96, 1764.0, 1300.0, 2200, 45),
    # 4. Scharnhorst 28.3cm vs KCNA2
    FHCase("scharnhorst_283cm_kcna2_10in_0deg", 10.0, 10, 3, 14, 11.14, 727.5, 540.0, 2400, 0),
    FHCase("scharnhorst_283cm_kcna2_10in_30deg", 10.0, 10, 3, 14, 11.14, 727.5, 540.0, 2400, 30),
    # 5. KGV 14" APC vs British CA
    FHCase("kgv_14in_ca_12in_0deg", 12.0, 14, 2, 16, 14.0, 1590.0, 1180.0, 2000, 0),
    FHCase("kgv_14in_ca_12in_30deg", 12.0, 14, 2, 16, 14.0, 1590.0, 1180.0, 2000, 30),
    # 6. Yamato 46cm Type 91 (capped) vs VH (Vickers Hardened, armor 16, JP proj 9)
    FHCase("yamato_46cm_vh_16in_0deg", 16.0, 16, 6, 9, 18.07, 3219.0, 2400.0, 2000, 0),
    FHCase("yamato_46cm_vh_16in_30deg", 16.0, 16, 6, 9, 18.07, 3219.0, 2400.0, 2000, 30),
    # 7. Italian 381 mm APC (the 1,950-lb "Palla"; IT proj 12 = Italian-design
    #    15-38cm APC) vs Terni (armor 15)
    FHCase("littorio_381mm_terni_12in_0deg", 12.0, 15, 5, 12, 15.0, 1950.0, 1450.0, 2300, 0),
    FHCase("littorio_381mm_terni_12in_30deg", 12.0, 15, 5, 12, 15.0, 1950.0, 1450.0, 2300, 30),
    # 8. Richelieu 380mm vs French (armor 25, FR proj 8 = French 1940 APC)
    FHCase("richelieu_380mm_french_12in_0deg", 12.0, 25, 4, 8, 14.96, 1949.0, 1450.0, 2200, 0),
    FHCase("richelieu_380mm_french_12in_30deg", 12.0, 25, 4, 8, 14.96, 1949.0, 1450.0, 2200, 30),
    # 9. WWI 30.5cm L/3,4 (DE proj 8 lumps in 30.5) vs KCAA1911 (BADEN-era, armor 8)
    FHCase("wwi_305cm_kcaa1911_8in_0deg", 8.0, 8, 3, 8, 12.0, 893.0, 660.0, 2700, 0),
    # 10. Russian 12"/52 vs AHKC (Witkowitz, armor 11) — RU proj 6 (tough-capped)
    FHCase("russian_12in_ahkc_8in_20deg", 8.0, 11, 8, 6, 12.0, 1038.0, 770.0, 1700, 20),

    # ---- v1.2 batch — new gun/armor combinations (matches v1.1 YAML expansion) ----

    # 11. Hood / QE 15"/42 Mk XVIIB APC (BR proj 16) vs British CA (armor 14)
    FHCase("hood_15in_ca_12in_0deg", 12.0, 14, 2, 16, 15.0, 1938.0, 1450.0, 2200, 0),
    FHCase("hood_15in_ca_12in_30deg", 12.0, 14, 2, 16, 15.0, 1938.0, 1450.0, 2200, 30),
    FHCase("hood_15in_ca_12in_45deg", 12.0, 14, 2, 16, 15.0, 1938.0, 1450.0, 2200, 45),
    # 12. Nelson 16"/45 Mk Ib (BR proj 15) vs British CA
    FHCase("nelson_16in_ca_14in_0deg", 14.0, 14, 2, 15, 16.0, 2048.0, 1525.0, 2300, 0),
    FHCase("nelson_16in_ca_14in_30deg", 14.0, 14, 2, 15, 16.0, 2048.0, 1525.0, 2300, 30),
    # 13. Nagato 41cm Type 91 (JP proj 9) vs VH
    FHCase("nagato_41cm_vh_14in_0deg", 14.0, 16, 6, 9, 16.14, 2205.0, 1635.0, 2200, 0),
    FHCase("nagato_41cm_vh_14in_30deg", 14.0, 16, 6, 9, 16.14, 2205.0, 1635.0, 2200, 30),
    # 14. Kongo 36cm Type 88 (JP proj 8) vs VH
    FHCase("kongo_36cm_vh_10in_0deg", 10.0, 16, 6, 8, 14.0, 1485.0, 1115.0, 2200, 0),
    FHCase("kongo_36cm_vh_10in_30deg", 10.0, 16, 6, 8, 14.0, 1485.0, 1115.0, 2200, 30),
    # 15. Cross-nation: Iowa AP Mk 8 vs Yamato VH
    FHCase("iowa_ap8_vh_16in_0deg", 16.0, 16, 1, 20, 16.0, 2700.0, 2000.0, 2000, 0),
    FHCase("iowa_ap8_vh_16in_30deg", 16.0, 16, 1, 20, 16.0, 2700.0, 2000.0, 2000, 30),
    # 16. Cross-nation: Yamato 46cm vs WWII Class A
    FHCase("yamato_46cm_wwiicla_16in_0deg", 16.0, 20, 6, 9, 18.07, 3219.0, 2400.0, 2000, 0),
    FHCase("yamato_46cm_wwiicla_16in_30deg", 16.0, 20, 6, 9, 18.07, 3219.0, 2400.0, 2000, 30),
    # 17. Cross-nation: Bismarck 38cm vs WWII Class A
    FHCase("bismarck_38cm_wwiicla_14in_30deg", 14.0, 20, 3, 15, 14.96, 1764.0, 1300.0, 2200, 30),
    # 18. Cross-nation: KGV 14" vs KC n/A
    FHCase("kgv_14in_kcna2_12in_30deg", 12.0, 10, 2, 16, 14.0, 1590.0, 1180.0, 2000, 30),
    # 19. US projectile class 17 with 14-in 1,500-lb inputs vs WWII Class A.
    #     LABEL NOTE: the menu gives class 17 as "8-in Mk 19-4-6 APC"; the 14-in
    #     Mk 16 is class 19 (Mods 1-6) / 20 (Mods 7-11), FH80SBM2.BAS:1354-1359.
    #     Kept as captured (case name included): parity does not depend on which
    #     historical shell a class stands for.
    FHCase("us_14_50_mk16_wwiicla_10in_0deg", 10.0, 20, 1, 17, 14.0, 1500.0, 1125.0, 2300, 0),
    FHCase("us_14_50_mk16_wwiicla_10in_30deg", 10.0, 20, 1, 17, 14.0, 1500.0, 1125.0, 2300, 30),
    # 20. US projectile class 16 with 14-in 1,400-lb inputs vs US Class A WWI
    #     (armor 19). LABEL NOTE: the menu gives class 16 as "3-in Mk 29-1/30-1
    #     (to 1944) and 8-in Mk 19-1-3 (to 1941) & ACD Mk 20-1 APC" (hard cap), not
    #     a WWI 14-in shell (those are the soft-capped classes 8 / 9). Kept as
    #     captured.
    FHCase("us_14_45_wwicla_8in_0deg", 8.0, 19, 1, 16, 14.0, 1400.0, 1050.0, 2400, 0),
    # 21. Bayern 38cm SK L/45 (DE proj 8, apcap=3 thin-cap) vs BR_WWI_KC (armor 12)
    FHCase("bayern_38cm_brwwikc_12in_0deg", 12.0, 12, 3, 8, 14.96, 1653.0, 1250.0, 2300, 0),
    FHCase("bayern_38cm_brwwikc_12in_30deg", 12.0, 12, 3, 8, 14.96, 1653.0, 1250.0, 2300, 30),
    # 22. Tegetthoff 30.5cm K10 (AH proj 8, apcap=3, plim=0.83 < 0.85)
    #     vs AHKC (armor 11) — exercises the weak-projectile VLTRUWK branch
    FHCase("tegetthoff_305cm_ahkc_8in_30deg", 8.0, 11, 7, 8, 12.0, 992.0, 745.0, 2200, 30),
    # 23. (Dropped) Dunkerque 330mm vs DE KCNA2 at 30° entered shatter regime;
    #     FH80 doesn't print N1 in that regime, and our happy-path port doesn't
    #     model it. Recapture as part of v1.3 shatter-regime work.
    # 24. KGV high-OB stress test
    FHCase("kgv_14in_ca_12in_45deg", 12.0, 14, 2, 16, 14.0, 1590.0, 1180.0, 2000, 45),

    # ---- v1.3 batch — Bug 001 (Harvey VDF→VHSHAT) + Bug 002 (BEND OBCRIT +6) ----

    # 25. Hood 15" APC vs HARVEY_NIS at TA=8 (VDFTHIN=0 boundary)
    FHCase("hood_15in_harvey_nis_8in_0deg",  8.0, 4, 2, 16, 15.0, 1938.0, 1450.0, 1900,  0),
    FHCase("hood_15in_harvey_nis_8in_30deg", 8.0, 4, 2, 16, 15.0, 1938.0, 1450.0, 1900, 30),
    # 26. Hood 15" APC vs HARVEY_MS at TA=6 (thin → nonzero VDFTHIN, ~12% VHSHAT delta vs pre-fix)
    FHCase("hood_15in_harvey_ms_6in_0deg",   6.0, 3, 2, 16, 15.0, 1938.0, 1450.0, 1800,  0),
    FHCase("hood_15in_harvey_ms_6in_30deg",  6.0, 3, 2, 16, 15.0, 1938.0, 1450.0, 1800, 30),
    # 27. US class 16 (BEND=0 hard-capped APC; see the label note at 20) with
    #     14-in inputs vs US Class A WWI (idx 19, SOFTSHAT=0)
    #     Baseline for SOFTSHAT=0 path; OBCRIT bonus does NOT fire (BEND=0).
    FHCase("us_14_45_wwicla_8in_30deg",      8.0, 19, 1, 16, 14.0, 1400.0, 1050.0, 2200, 30),
    # 28. KGV 14" APC (BR proj 16, BEND=1) vs WWI_CLA (idx 19, SOFTSHAT=0) — fires
    #     the OBCRIT +6° bonus restored by Bug 002.
    FHCase("kgv_14in_wwicla_8in_30deg",      8.0, 19, 2, 16, 14.0, 1590.0, 1180.0, 2000, 30),

    # ---- v1.4 batch — SHAT=1 dispatch sub-trees (FH80MAIN.BAS:998-1012, 1180-1193)
    #     Item 1 / cut corner #2. These cases fire SHAT=1 detection in our port:
    #     proj.apcap=0/-1 (uncapped/hood) → HARD=0/-1 → SHAT=1 vs all FH armors;
    #     proj.apcap=1 (soft cap) → SHAT=1 at OB > 20° or vs SOFTSHAT=1 armor.

    # 29. US Midvale tough-steel AP uncapped (US proj 5, apcap=0; menu dates
    #     1895-1910) vs KCAA1906 (armor 7, "Improved KC for DREADNOUGHT-type
    #     ships (1906-1910)", FH80SBM2.BAS:942; KCAA1894 is armor 6) — pre-cap
    #     path. SHAT=1 + HARD≠2 sub-tree.
    FHCase("us_pre1900_ap_kcaa1906_8in_15deg", 8.0, 7, 1, 5, 12.0, 850.0, 700.0, 2400, 15),
    FHCase("us_pre1900_ap_kcaa1906_8in_30deg", 8.0, 7, 1, 5, 12.0, 850.0, 700.0, 2400, 30),
    # 30. US post-1911 soft-capped APC (US proj 8, apcap=1, cardonald=2)
    #     vs WWII Class A (armor 20) at OB=30° — soft cap fails at OB > 20°.
    FHCase("us_softcap_wwiicla_12in_30deg",   12.0, 20, 1, 8, 14.0, 1500.0, 1100.0, 2200, 30),
    # 31. British post-WWI CPBC/SAP class with hood (BR proj 11, apcap=-1) with
    #     8-in 256-lb inputs vs KCNA2 (SOFTSHAT=1) — interwar Hood-only path.
    #     SHAT=1 + HARD≠2 sub-tree. LABEL NOTE: the 8-in Mk 1B SAPC itself is BR
    #     proj 12 (hard cap, FH80SBM1.BAS:692); the case name is kept as captured.
    FHCase("br_8in_sapc_kcna2_8in_25deg",      8.0, 10, 2, 11, 8.0, 256.0, 200.0, 2700, 25),

    # ---- v1.6 batch — VSCRIT dispatch (cut corner #8 closure regression) ----
    # 32. British 15" Mk 17B 'Cardonald' (BR proj 17, cardonald=1, bend=1, critagl=-38)
    #     vs BR_WWI_KC (armor 12, SOFTSHAT=2). For BEND=1 with SOFTSHAT≠0,
    #     OBCRIT = |critagl| = 38° (no +6 bonus because cartwl=0). At OB=50°
    #     we trigger BENDLOGIC's `ob_deg > obcrit` branch which dispatches on
    #     VSCRIT — the rare path closed by v1.5 Item 9 + v1.6 damage fix.
    FHCase("cardonald_15in_brwwikc_8in_0deg",   8.0, 12, 2, 17, 15.0, 1920.0, 1450.0, 2100,  0),
    FHCase("cardonald_15in_brwwikc_8in_30deg",  8.0, 12, 2, 17, 15.0, 1920.0, 1450.0, 2100, 30),
    FHCase("cardonald_15in_brwwikc_8in_50deg",  8.0, 12, 2, 17, 15.0, 1920.0, 1450.0, 2100, 50),

    # ---- v1.7 review batch — pins the July 2026 BAS-fidelity fixes ----
    # 33. JP proj 10 (uncapped 20.3cm Type 91, CAPHD=1) with cap head IN
    #     PLACE vs VH — fires the `CAPHD=1 AND HARD=2 → SHAT=1` branch
    #     (FH80MAIN.BAS:519-521) that was dead code while the port had
    #     caphd=2. Note nose_lines: CAPHD=1 skips the AP-cap question.
    FHCase("jp10_type91_caphead_vh_6in_20deg", 6.0, 16, 6, 10, 8.0, 277.5,
           210.0, 2000, 20, nose_lines=("N",)),
    # 34. JP proj 2 (DEFAULT3 uncapped, PLIM=0.7) vs WWII Class A
    #     (SOFTSHAT=1) at OB=0 — SHTRMULTSELECT takes the 1.4 branch, whose
    #     worst-case clamps are scoped OUT by the BAS block-IF (SBM2:1188-95).
    #     The pre-review port clamped 1.4 → 0.7/0.607 ≈ 1.153 here.
    FHCase("jp_default3_wwiicla_8in_0deg", 8.0, 20, 6, 2, 12.0, 850.0,
           700.0, 2400, 0),
    # 35. JP proj 8 (Type 88 APC, CAPHD=2) with Windscreen + Cap Head
    #     REMOVED vs VH — CAPHDLOSS = 0.045 applies to PLM/PDM
    #     (FH80MAIN.BAS:442-448). Pre-review the port had caphd=0 for
    #     proj 8, making removal a silent no-op. WCHWT entered as 0 so WT
    #     is unchanged.
    FHCase("jp8_type88_caphdrmv_vh_10in_0deg", 10.0, 16, 6, 8, 14.0, 1485.0,
           1115.0, 2200, 0, nose_lines=("N", "Y", "0"), caphd_removed=True),
    # 36. Full decap (WT = WB): the EXE takes GOTO CAPGONE at MAIN:304
    #     BEFORE the nose-coverings prompt block → zero nose prompts.
    #     JP proj 10 decapped additionally swaps to modified-DEFAULT3
    #     parameters (FH80MAIN.BAS:392-397).
    FHCase("jp10_type91_decap_vh_6in_20deg", 6.0, 16, 6, 10, 8.0, 277.5,
           277.5, 2000, 20, nose_lines=()),
    # 37. Non-JP full decap: US soft-capped APC with WT = WB → HARD=0 →
    #     SHAT=1 vs SOFTSHAT=1 plate (also rides the SHTRMULT 1.4 branch).
    FHCase("us_softcap_decap_wwiicla_12in_15deg", 12.0, 20, 1, 8, 14.0,
           1500.0, 1500.0, 2200, 15, nose_lines=()),
    # 38. Curved plate at OB > 45 — SETMINEV/DAMAGESETUP curved-plate rule
    #     (the v1.8 Item 4 dispatch alternative). Strong steel proj →
    #     CRVFLAG=1; EBL NOTEFLAG=4 path (gap between effective limit and
    #     the curved-plate velocity region → "... ft/sec *AND* BETWEEN
    #     HOLING BL & NAVY BL").
    FHCase("iowa_ap8_wwiicla_curved_12in_60deg", 12.0, 20, 1, 20, 16.0,
           2700.0, 2000.0, 2000, 60, curved_plate=True),
    # 39. Curved plate + complete shatter (uncapped steel AP, HARD=0) —
    #     MINEV1=-1 flag → EBL NOTEFLAG=2 path ("BETWEEN HOLING BL & NAVY
    #     BL" with the complete-shatter NOTE4 variant). A BEND=1
    #     non-Cardonald case would exercise NOTEFLAG=2 via MINEV3=-1, but
    #     its NBL exceeds FH80's 4000 fps print ceiling (">4000 ft/sec"),
    #     which the N-row parser cannot capture.
    FHCase("us_pre1900_ap_wwiicla_curved_8in_50deg", 8.0, 20, 1, 5, 12.0,
           850.0, 700.0, 2400, 50, curved_plate=True),
]


def build_input_script(case: FHCase) -> bytes:
    """Build CRLF-terminated input for one FACEHD80 run.

    Required prompt sequence (after consuming the welcome answer):
      1. "Show DEFINITIONS..." → N
      2. plate_thickness                  (TA)
      3. armor selection                  (1-25)
      4. "modify armor parameters?"       → N
      5. "strongly curved?"               → N
      6. "backing material?"              → N
      7. nation selection                 (1-8)
      8. projectile selection             (per-nation index)
      9. projectile diameter              (D)
     10. projectile total weight          (WT)
     11. projectile body weight           (WB)
     12. "AP Cap removed?"                → N
     13. "Windscreen removed?"            → N
     14. striking velocity                (VS)
     15. obliquity                        (OB)
     16. "DISPLAY CALCULATED... LIMITS?"  → Y  (so we can parse N1/N4/H1/H4)
     17. "ANOTHER RUN?"                   → N
    """
    lines = [
        "N",                                     # definitions screen
        f"{case.plate_thickness_in}",
        f"{case.armor_index}",
        "N",                                     # modify armor parameters?
        "Y" if case.curved_plate else "N",       # strongly curved?
        "N",                                     # backing material?
        f"{case.nation_index}",
        f"{case.projectile_index}",
        f"{case.diameter_in}",
        f"{case.weight_lb}",
        f"{case.body_weight_lb}",
        *case.nose_lines,                        # nose-coverings prompt block
        f"{case.striking_velocity_fps}",
        f"{case.obliquity_deg}",
        "Y",                                     # display BL?
        "N",                                     # another run?
    ]
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def build_dosbox_conf(work_dir: Path) -> str:
    return f"""[sdl]
fullscreen = false
output = texture
windowresolution = 1024x768

[render]
aspect = false

[cpu]
core = auto

[autoexec]
mount C "{work_dir}"
mount D "{work_dir}"
C:
FACEHD80.EXE < D:\\INPUT.TXT > D:\\OUTPUT.TXT
exit
"""


# Patterns for parsing FACEHD80 output limits block
_N1_RE = re.compile(r"N1>.*?=\s*(\d+)\s*ft/sec", re.IGNORECASE)
_N4_RE = re.compile(r"N4>.*?=\s*(\d+)\s*ft/sec", re.IGNORECASE)
_H1_RE = re.compile(r"H1>.*?=\s*(\d+)\s*ft/sec", re.IGNORECASE)
_H4_RE = re.compile(r"H4>.*?=\s*(\d+)\s*ft/sec", re.IGNORECASE)

# Damage-state output parsers (Page 1 of FH80's report).
# Exit angle: "Exit = 27.01" or "Exit = NOT DEFINED" (when VS<HBL with no
# nose break — see FH80MAIN.BAS:1205, IMPACTPRNT line 417).
_EX_DEFINED_RE = re.compile(
    r"Obliquity\s*=\s*[\d.]+\s*&\s*Exit\s*=\s*([\d.]+)", re.IGNORECASE
)
_EX_NOT_DEFINED_RE = re.compile(
    r"Obliquity\s*=\s*[\d.]+\s*&\s*Exit\s*=\s*NOT\s+DEFINED", re.IGNORECASE
)
# Plug weights: "Normal = 817.3 & Delta = 100.1"
# OR the no-plugs message "No plugs ejected from plate."
_PLUGS_RE = re.compile(
    r"Plug Weights,\s*pounds:\s*Normal\s*=\s*([-\d.]+)\s*&\s*Delta\s*=\s*([-\d.]+)",
    re.IGNORECASE,
)
_NO_PLUGS_RE = re.compile(r"No plugs ejected from plate\.", re.IGNORECASE)
# Normal plug velocity: "Normal Plug Velocity = 1212 ft/sec"
_VNPLUG_RE = re.compile(
    r"Normal Plug Velocity\s*=\s*(\d+)\s*ft/sec", re.IGNORECASE
)
# "Proj Remaining Velocity:" line — wording varies by PENTYP and damage state.
# FH80 SBM2 lines 1115-1130 print BSNS1$ (VDPLUG label) then optionally BSNS2$
# (VR label) on a SECOND line. So when the projectile breaks in two, BAS
# emits two separate `Proj Remaining Velocity:` lines, NOT one combined line:
#
#     Proj Remaining Velocity: All Nose Pieces & Delta Plug = 1332 ft/sec
#     Proj Remaining Velocity: Body Pieces = 1307 ft/sec
#
# Single-velocity cases ("Entire Projectile", "All Pieces") emit one line
# where both VR and VDPLUG equal the printed number.
_VR_LINE_RE = re.compile(
    r"Proj Remaining Velocity:\s*([^\n\r]+?)(?=\r?\n|$)", re.IGNORECASE
)
_VR_NUMS_RE = re.compile(r"=\s*(\d+)\s*ft/sec", re.IGNORECASE)
# Labels for the BAS BSNS2$ row (the second line) — these always carry VR.
# Distilled from FH80SBM2.BAS:1015-1115. Label categories that appear ONLY
# in the second-row BSNS2$ position:
#   - "Lower Body " / "Lower Body Pieces "       (SHAT=0 OB<45 BDYDM)
#   - "Body Pieces "                             (SHAT=1 OB<45 BDYDM)
#   - "Nose Pieces & Upper Body " / "Nose & ..." (SHAT=0 OB>=45)
#   - "Most Nose Pieces "                        (SHAT=1 OB>=45)
_VR_SECOND_LINE_LABELS = (
    "Body Pieces",
    "Lower Body",
    "Most Nose Pieces",
    "Nose & Upper Body",
    "Nose Pieces & Upper Body",
)
_VR_NOT_DEFINED_RE = re.compile(
    r"Projectile Remaining Velocity\s+NOT DEFINED", re.IGNORECASE
)
_VR_VERY_SLOW_RE = re.compile(
    r"Proj Remaining Velocity:[^\n\r]*\bARE VERY SLOW\b", re.IGNORECASE,
)

# PENTYP descriptors — first line of PENPRINT output uniquely identifies the
# penetration type (FH80SBM2.BAS:793-818).
_PENTYP_PATTERNS: list[tuple[int, re.Pattern[str]]] = [
    (0, re.compile(r"NO HOLING OF PLATE:\s*Only impact shock", re.IGNORECASE)),
    (1, re.compile(r"NO HOLING OF PLATE:\s*Impact shock.*splinters",
                   re.IGNORECASE)),
    (2, re.compile(r"PLATE HOLED.*INTACT PROJECTILE REJECTED", re.IGNORECASE)),
    (3, re.compile(r"PLATE HOLED.*DAMAGED PROJECTILE REJECTED", re.IGNORECASE)),
    (4, re.compile(r"PARTIAL PENETRATION:.*Broken-up lower body",
                   re.IGNORECASE)),
    (5, re.compile(r"PARTIAL PENETRATION:.*Broken-up nose", re.IGNORECASE)),
    (6, re.compile(r"COMPLETE PENETRATION ACHIEVED", re.IGNORECASE)),
]


def parse_damage_state(text: str) -> dict:
    """Extract damage-state numeric/categorical outputs from FH80 page 1."""
    out: dict = {}

    # PENTYP — first matching descriptor wins
    out["pentyp"] = None
    for code, pat in _PENTYP_PATTERNS:
        if pat.search(text):
            out["pentyp"] = code
            break

    # Exit angle
    m_ex = _EX_DEFINED_RE.search(text)
    if m_ex:
        out["ex_deg"] = float(m_ex.group(1))
    elif _EX_NOT_DEFINED_RE.search(text):
        out["ex_deg"] = None  # FH80 sentinel — VS<HBL with no nose break
    else:
        out["ex_deg"] = "PARSE_ERROR"

    # Plug weights
    m_p = _PLUGS_RE.search(text)
    if m_p:
        out["normplugwt_lb"] = float(m_p.group(1))
        out["deltaplugwt_lb"] = float(m_p.group(2))
    elif _NO_PLUGS_RE.search(text):
        out["normplugwt_lb"] = 0.0
        out["deltaplugwt_lb"] = 0.0
    else:
        out["normplugwt_lb"] = None
        out["deltaplugwt_lb"] = None

    # Normal plug velocity
    m_vnp = _VNPLUG_RE.search(text)
    out["vnplug_fps"] = int(m_vnp.group(1)) if m_vnp else None

    # Remaining velocity / delta-plug velocity — BAS prints up to two
    # `Proj Remaining Velocity:` lines (FH80SBM2.BAS:1115-1130):
    #   - One-line case (PENTYP=6 intact, or PENTYP<6 single-piece partial pen):
    #     VR = VDPLUG = the printed number.
    #   - Two-line case (body break OR SHAT=1 with nose+body splitting):
    #     line 1 carries BSNS1$ → VDPLUG, line 2 carries BSNS2$ → VR. Identify
    #     the VR line by its BSNS2$ label (Body Pieces / Lower Body / etc.).
    out["vr_fps"] = None
    out["vdplug_fps"] = None
    if _VR_NOT_DEFINED_RE.search(text):
        pass  # both stay None
    else:
        # Collect all "Proj Remaining Velocity:" lines (zero, one, or two).
        all_lines = _VR_LINE_RE.findall(text)
        parsed: list[tuple[str, int | None]] = []
        for line in all_lines:
            nums = [int(m.group(1)) for m in _VR_NUMS_RE.finditer(line)]
            value = nums[0] if nums else None  # `ARE VERY SLOW` → None
            parsed.append((line, value))

        if not parsed:
            return out

        if len(parsed) == 1:
            line, val = parsed[0]
            if val is None:
                # "ARE VERY SLOW" — treat as 0 fps for both VR and VDPLUG
                # when PENTYP=6, else as VDPLUG only.
                val = 0
            if out["pentyp"] == 6:
                out["vr_fps"] = val
                out["vdplug_fps"] = val
            else:
                out["vdplug_fps"] = val
        else:
            # Two-line case: assign by BSNS2$ label match. First line is
            # always VDPLUG; if any line matches a known VR label, that's VR.
            vr_val: int | None = None
            vdplug_val: int | None = None
            for line, val in parsed:
                stripped_val = 0 if val is None else val
                if any(label in line for label in _VR_SECOND_LINE_LABELS):
                    vr_val = stripped_val
                else:
                    if vdplug_val is None:
                        vdplug_val = stripped_val
            # Fallback: if no VR label matched (rare; defensive), assume
            # second line is VR per BAS structure.
            if vr_val is None and len(parsed) >= 2:
                vr_val = 0 if parsed[1][1] is None else parsed[1][1]
            if vdplug_val is None:
                vdplug_val = 0 if parsed[0][1] is None else parsed[0][1]
            out["vr_fps"] = vr_val
            out["vdplug_fps"] = vdplug_val

    return out


def run_case(case: FHCase) -> dict:
    with tempfile.TemporaryDirectory(prefix="fhcap_") as tmp:
        work = Path(tmp)
        shutil.copy(FH_EXE, work / "FACEHD80.EXE")
        shutil.copy(BRUN45_EXE, work / "BRUN45.EXE")
        (work / "INPUT.TXT").write_bytes(build_input_script(case))
        (work / "dosbox.conf").write_text(build_dosbox_conf(work))

        result = subprocess.run(
            [str(DOSBOX_EXE), "-conf", str(work / "dosbox.conf"), "-exit"],
            capture_output=True,
            timeout=120,
            check=False,
        )

        out_path = work / "OUTPUT.TXT"
        if not out_path.exists():
            raise RuntimeError(
                f"DOSBox produced no OUTPUT.TXT for {case.name!r}; "
                f"stderr tail:\n{result.stderr.decode(errors='replace')[-300:]}"
            )
        text = out_path.read_text(encoding="ascii", errors="replace")

    n1 = _N1_RE.search(text)
    n4 = _N4_RE.search(text)
    h1 = _H1_RE.search(text)
    h4 = _H4_RE.search(text)
    if not (n1 and n4 and h1 and h4):
        raise RuntimeError(
            f"Could not parse N1/N4/H1/H4 from output for case {case.name!r}.\n"
            f"Last 500 chars:\n{text[-500:]}"
        )

    damage = parse_damage_state(text)

    return {
        "name": case.name,
        "inputs": dataclasses.asdict(case),
        "expected_n1_nbl_with_damage_fps": int(n1.group(1)),
        "expected_n4_nbl_undamaged_fps": int(n4.group(1)),
        "expected_h1_hbl_with_damage_fps": int(h1.group(1)),
        "expected_h4_hbl_undamaged_fps": int(h4.group(1)),
        "expected_damage": damage,
        "raw_output_tail": text[-6000:],
    }


def main() -> None:
    if not all(p.exists() for p in (DOSBOX_EXE, FH_EXE, BRUN45_EXE)):
        raise SystemExit("Missing DOSBox / FACEHD80 / BRUN45 binaries")
    # Optional argv name-prefix filters: capture only matching cases
    # (e.g. `capture_facehard.py jp10_ jp8_` re-captures two fixtures).
    filters = _sys.argv[1:]
    cases = [
        c for c in CASES
        if not filters or any(c.name.startswith(f) for f in filters)
    ]
    print(f"Capturing {len(cases)} FACEHARD fixtures via DOSBox-Staging...")

    summary = []
    for i, case in enumerate(cases, 1):
        print(f"  [{i:2d}/{len(cases)}] {case.name:40s} ", end="", flush=True)
        try:
            result = run_case(case)
        except Exception as e:
            print(f"FAILED: {e}")
            continue
        out_file = FIXTURES_DIR / f"{case.name}.json"
        out_file.write_text(json.dumps(result, indent=2))
        print(
            f"N4={result['expected_n4_nbl_undamaged_fps']:4d} "
            f"H4={result['expected_h4_hbl_undamaged_fps']:4d} fps"
        )
        summary.append(result)

    print(f"\nCaptured {len(summary)} / {len(cases)} fixtures.")
    print(f"Fixtures saved to: {FIXTURES_DIR}")


if __name__ == "__main__":
    main()
