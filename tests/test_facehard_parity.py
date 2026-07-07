"""End-to-end FACEHARD parity tests against captured FACEHD80.EXE outputs.

Two layers of parity checks:

1. **Numeric parity** — port reproduces the printed N1/N4/H1/H4 row values
   (which always show VLTRU/VLND/VHTRU/VHND regardless of which row carries
   the active dispatch marker). Compared via `intermediates`.
2. **Dispatch parity** — port's VLMT/VHOL (post FH80MAIN.BAS:994-1178
   dispatch) match the velocity displayed on FH80's `-!#-` or `-!-` row.
   Verifies the dispatch picks the same row as FH80.

Tolerance: ±1 ft/s.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pytest

from alpheidae.calc.facehard.armor_info import ARMOR_TABLE, FH80ArmorIndex
from alpheidae.calc.facehard.damage import DamageInputs, compute_facehard_damage
from alpheidae.calc.facehard.nbl_pipeline import FacehardInputs, compute_facehard_nbl_hbl
from alpheidae.calc.facehard.projectile_data import get_projectile


def _load_facehard_fixtures() -> list[dict]:
    fixtures_dir = Path(__file__).parent / "fixtures" / "facehard"
    if not fixtures_dir.exists():
        return []
    return [json.loads(p.read_text()) for p in sorted(fixtures_dir.glob("*.json"))]


_FH_FIXTURES = _load_facehard_fixtures()

# Cases that require FACEHARD subroutines NOT yet ported in the happy-path
# pipeline. Each entry is the fixture name with a short reason. Marked xfail
# so the suite stays green while the limitation is documented in code.
# v1.1 closed both Iowa Mk 8 high-OB cases via the US Mk 8 extreme-conditions
# override (FH80MAIN.BAS:725-734). Empty dict = no known gaps in current corpus.
_KNOWN_PORT_GAPS: dict[str, str] = {}


def _maybe_xfail(fixture: dict) -> dict:
    name = fixture["name"]
    if name in _KNOWN_PORT_GAPS:
        fixture = {**fixture, "_xfail_reason": _KNOWN_PORT_GAPS[name]}
    return fixture


_FH_FIXTURES = [_maybe_xfail(f) for f in _FH_FIXTURES]


@pytest.mark.regression
@pytest.mark.facehard_parity
@pytest.mark.parametrize(
    "fixture",
    _FH_FIXTURES,
    ids=[f["name"] for f in _FH_FIXTURES] if _FH_FIXTURES else ["no_fixtures"],
)
def test_facehard_parity_vs_exe(fixture: dict, request) -> None:
    if "_xfail_reason" in fixture:
        request.node.add_marker(pytest.mark.xfail(reason=fixture["_xfail_reason"], strict=True))
    if not _FH_FIXTURES:
        pytest.skip("No FACEHARD fixtures captured — run tests/dosbox/capture_facehard.py")

    inp = fixture["inputs"]
    # FACEHD80 reports four NBL/HBL variants per case. Our port returns:
    #   vlmt_nbl_fps = VLTRU (corresponds to N1 — Navy BL with damage)
    #   vhol_hbl_fps = VHTRU (corresponds to H1 — Holing BL with damage)
    # Plus VLND/VHND in intermediates (corresponding to N4 / H4 undamaged).
    expected_n1 = fixture["expected_n1_nbl_with_damage_fps"]
    expected_n4 = fixture["expected_n4_nbl_undamaged_fps"]
    expected_h1 = fixture["expected_h1_hbl_with_damage_fps"]
    expected_h4 = fixture["expected_h4_hbl_undamaged_fps"]

    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=inp["armor_index"],
        nation=inp["nation_index"],
        projectile_index=inp["projectile_index"],
        plate_thickness_in=inp["plate_thickness_in"],
        diameter_in=inp["diameter_in"],
        weight_lb=inp["weight_lb"],
        obliquity_deg=inp["obliquity_deg"],
        body_weight_lb=inp.get("body_weight_lb"),
        striking_velocity_fps=inp.get("striking_velocity_fps", 0.0),
        caphd_removed=inp.get("caphd_removed", False),
        curved_plate=inp.get("curved_plate", False),
    ))

    # Parity compares against the *printed* N1/H1 rows in FH80's output,
    # which always show VLTRU / VHTRU regardless of which row carries the
    # active dispatch marker. Use the raw intermediates rather than VLMT /
    # VHOL (those are post-dispatch and may be smaller in lid cases).
    port_vltru = int(out.intermediates["VLTRU"])
    port_vlnd = int(out.intermediates["VLND"])
    port_vhtru = int(out.intermediates["VHTRU"])
    port_vhnd = int(out.intermediates["VHND"])

    failures: list[str] = []
    if abs(port_vltru - expected_n1) > 1:
        failures.append(f"VLTRU/N1: port={port_vltru} exe={expected_n1} delta={port_vltru-expected_n1}")
    if abs(port_vlnd - expected_n4) > 1:
        failures.append(f"VLND/N4: port={port_vlnd} exe={expected_n4} delta={port_vlnd-expected_n4}")
    if abs(port_vhtru - expected_h1) > 1:
        failures.append(f"VHTRU/H1: port={port_vhtru} exe={expected_h1} delta={port_vhtru-expected_h1}")
    if abs(port_vhnd - expected_h4) > 1:
        failures.append(f"VHND/H4: port={port_vhnd} exe={expected_h4} delta={port_vhnd-expected_h4}")

    assert not failures, (
        f"FACEHARD parity FAIL [{fixture['name']}]:\n  "
        + "\n  ".join(failures)
    )


# ----- Dispatch (VLMT/VHOL) parity -----------------------------------------

# Match e.g. "N1> Navy BL ... = 1592 ft/sec -!-" / " -!#-" / " -#-" / no marker.
_MARKER_RE = re.compile(
    r"(N[1-4]|H[1-4])>.*?=\s*(\d+)\s*ft/sec\s*(-!#-|-!-|-#-|)"
)


def _extract_active_marker(rows: list[tuple[str, str, str]], block: str) -> tuple[str, int] | None:
    """Find the row in `block` ('N' or 'H') that carries -!#- or -!-.

    Returns (row_id, value_fps) or None if no impact marker is present.
    """
    for row_id, value, marker in rows:
        if row_id.startswith(block) and marker in ("-!#-", "-!-"):
            return row_id, int(value)
    return None


@pytest.mark.regression
@pytest.mark.facehard_parity
@pytest.mark.parametrize(
    "fixture",
    _FH_FIXTURES,
    ids=[f["name"] for f in _FH_FIXTURES] if _FH_FIXTURES else ["no_fixtures"],
)
def test_facehard_dispatch_picks_same_row_as_exe(fixture: dict) -> None:
    """Ensure VLMT/VHOL match FH80's `-!-` / `-!#-` impact-pen marker rows."""
    if "_xfail_reason" in fixture:
        pytest.skip(f"Numeric parity blocked: {fixture['_xfail_reason']}")
    if not _FH_FIXTURES:
        pytest.skip("No FACEHARD fixtures captured")

    inp = fixture["inputs"]
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=inp["armor_index"],
        nation=inp["nation_index"],
        projectile_index=inp["projectile_index"],
        plate_thickness_in=inp["plate_thickness_in"],
        diameter_in=inp["diameter_in"],
        weight_lb=inp["weight_lb"],
        obliquity_deg=inp["obliquity_deg"],
        body_weight_lb=inp.get("body_weight_lb"),
        striking_velocity_fps=inp.get("striking_velocity_fps", 0.0),
        caphd_removed=inp.get("caphd_removed", False),
        curved_plate=inp.get("curved_plate", False),
    ))

    rows = _MARKER_RE.findall(fixture["raw_output_tail"])
    nbl_marker = _extract_active_marker(rows, "N")
    hbl_marker = _extract_active_marker(rows, "H")
    assert nbl_marker is not None, f"[{fixture['name']}] no NBL impact marker found"
    assert hbl_marker is not None, f"[{fixture['name']}] no HBL impact marker found"

    nbl_row, nbl_val = nbl_marker
    hbl_row, hbl_val = hbl_marker
    port_vlmt = int(out.vlmt_nbl_fps)
    port_vhol = int(out.vhol_hbl_fps)

    failures = []
    if abs(port_vlmt - nbl_val) > 1:
        failures.append(
            f"VLMT: FH80 selected {nbl_row}={nbl_val} fps, port produced {port_vlmt} fps"
        )
    if abs(port_vhol - hbl_val) > 1:
        failures.append(
            f"VHOL: FH80 selected {hbl_row}={hbl_val} fps, port produced {port_vhol} fps"
        )
    assert not failures, (
        f"FACEHARD dispatch FAIL [{fixture['name']}]:\n  " + "\n  ".join(failures)
    )


# ----- Damage state parity (PENTYP / EX / plug weights / plug+residual vels) -


@pytest.mark.regression
@pytest.mark.facehard_parity
@pytest.mark.parametrize(
    "fixture",
    _FH_FIXTURES,
    ids=[f["name"] for f in _FH_FIXTURES] if _FH_FIXTURES else ["no_fixtures"],
)
def test_facehard_damage_parity_vs_exe(fixture: dict, request) -> None:
    """Compare damage-state outputs (PENTYP, EX, plug weights, VNPLUG, VR)
    against captured FACEHD80 page-1 output.

    Tolerances:
      - EX: ±0.05° (BAS prints to 2 decimals)
      - NORMPLUGWT: ±0.5 lb (BAS prints to 1 decimal)
      - DELTAPLUGWT: ±0.5 lb
      - VNPLUG: ±1 fps (BAS uses INT)
      - VR: ±2 fps (small accumulated rounding through energy chain)
    """
    if "_xfail_reason" in fixture:
        pytest.skip(f"Numeric parity blocked: {fixture['_xfail_reason']}")
    if "_xfail_damage_reason" in fixture:
        request.node.add_marker(pytest.mark.xfail(
            reason=fixture["_xfail_damage_reason"], strict=True,
        ))
    if not _FH_FIXTURES:
        pytest.skip("No FACEHARD fixtures captured")
    if "expected_damage" not in fixture:
        pytest.skip("Fixture lacks expected_damage; re-run capture_facehard.py")

    inp = fixture["inputs"]
    bas = fixture["expected_damage"]

    bl = compute_facehard_nbl_hbl(FacehardInputs(
        armor=inp["armor_index"],
        nation=inp["nation_index"],
        projectile_index=inp["projectile_index"],
        plate_thickness_in=inp["plate_thickness_in"],
        diameter_in=inp["diameter_in"],
        weight_lb=inp["weight_lb"],
        obliquity_deg=inp["obliquity_deg"],
        body_weight_lb=inp.get("body_weight_lb"),
        striking_velocity_fps=inp.get("striking_velocity_fps", 0.0),
        caphd_removed=inp.get("caphd_removed", False),
        curved_plate=inp.get("curved_plate", False),
    ))

    # Use bl.projectile (post-Mk-8-override clone) rather than re-fetching
    # via get_projectile() — closes cut corner #6 for the damage chain.
    armor_idx = FH80ArmorIndex(inp["armor_index"])
    dmg_inputs = DamageInputs(
        vs_fps=inp.get("striking_velocity_fps", 0.0),
        ob_deg=inp["obliquity_deg"],
        plate_thickness_in=inp["plate_thickness_in"],
        diameter_in=inp["diameter_in"],
        body_weight_lb=inp.get("body_weight_lb", inp["weight_lb"]),
        armor=ARMOR_TABLE[armor_idx],
        armor_idx=int(armor_idx),
        proj=bl.projectile,
    )
    out = compute_facehard_damage(bl.intermediates, dmg_inputs)

    failures: list[str] = []

    # PENTYP — exact match required (categorical)
    if bas.get("pentyp") is not None and bas["pentyp"] != out.pentyp:
        failures.append(
            f"PENTYP: bas={bas['pentyp']} port={out.pentyp}"
        )

    # EX — None means BAS printed "NOT DEFINED" (port returns -1)
    if bas["ex_deg"] is None:
        if out.ex_deg >= 0:
            failures.append(f"EX: bas=None port={out.ex_deg:.2f}")
    else:
        if abs(bas["ex_deg"] - out.ex_deg) > 0.05:
            failures.append(
                f"EX: bas={bas['ex_deg']:.2f} port={out.ex_deg:.2f}"
            )

    # Plug weights
    if bas["normplugwt_lb"] is not None and abs(
        bas["normplugwt_lb"] - out.normplugwt_lb
    ) > 0.5:
        failures.append(
            f"NORMPLUGWT: bas={bas['normplugwt_lb']:.1f} port={out.normplugwt_lb:.1f}"
        )
    if bas["deltaplugwt_lb"] is not None and abs(
        bas["deltaplugwt_lb"] - out.deltaplugwt_lb
    ) > 0.5:
        failures.append(
            f"DELTAPLUGWT: bas={bas['deltaplugwt_lb']:.1f} port={out.deltaplugwt_lb:.1f}"
        )

    # VNPLUG — None means BAS printed no normal-plug-velocity row (no holing)
    if bas["vnplug_fps"] is None:
        if out.vnplug_fps > 0:
            failures.append(f"VNPLUG: bas=None port={out.vnplug_fps:.0f}")
    else:
        if abs(bas["vnplug_fps"] - out.vnplug_fps) > 1:
            failures.append(
                f"VNPLUG: bas={bas['vnplug_fps']} port={out.vnplug_fps:.0f}"
            )

    # VR — None means BAS printed "Projectile Remaining Velocity NOT DEFINED"
    # OR the impact was a partial pen (PENTYP<6) where only VDPLUG is defined.
    if bas["vr_fps"] is None:
        if out.vr_fps > 0:
            failures.append(f"VR: bas=None port={out.vr_fps:.0f}")
    else:
        if abs(bas["vr_fps"] - out.vr_fps) > 2:
            failures.append(
                f"VR: bas={bas['vr_fps']} port={out.vr_fps:.0f}"
            )

    # VDPLUG — separately tracked (PENTYP<6 partial pen carries this even
    # when VR is sentinel-undefined). For PENTYP=6 with intact body, BAS
    # parser sets vdplug=vr; tolerance comparison is the same.
    if bas.get("vdplug_fps") is not None:
        if out.vdplug_fps < 0:
            failures.append(
                f"VDPLUG: bas={bas['vdplug_fps']} port=undefined"
            )
        elif abs(bas["vdplug_fps"] - out.vdplug_fps) > 2:
            failures.append(
                f"VDPLUG: bas={bas['vdplug_fps']} port={out.vdplug_fps:.0f}"
            )

    assert not failures, (
        f"FACEHARD damage parity FAIL [{fixture['name']}]:\n  "
        + "\n  ".join(failures)
    )


@pytest.mark.regression
@pytest.mark.facehard_parity
@pytest.mark.parametrize(
    "fixture",
    _FH_FIXTURES,
    ids=[f["name"] for f in _FH_FIXTURES] if _FH_FIXTURES else ["no_fixtures"],
)
def test_facehard_effective_bl_parity_vs_exe(fixture: dict) -> None:
    """The rendered Effective-Ballistic-Limit line (SETUPSECPG MINEV chain +
    DAMAGESETUP + SCPGPRNT, ported in effective_velocity.py) must appear
    VERBATIM in the captured FACEHD80.EXE page-2 output, including
    QuickBASIC's STR$ leading-space formatting. The NOTE lines that FH80
    prints after it must appear too."""
    if "_xfail_reason" in fixture:
        pytest.skip(f"Numeric parity blocked: {fixture['_xfail_reason']}")
    if not _FH_FIXTURES:
        pytest.skip("No FACEHARD fixtures captured")
    raw = fixture.get("raw_output_tail", "")
    if "'Effective' Ballistic Limit =" not in raw:
        pytest.skip("Fixture raw tail lacks the EBL line; re-capture needed")

    inp = fixture["inputs"]
    bl = compute_facehard_nbl_hbl(FacehardInputs(
        armor=inp["armor_index"],
        nation=inp["nation_index"],
        projectile_index=inp["projectile_index"],
        plate_thickness_in=inp["plate_thickness_in"],
        diameter_in=inp["diameter_in"],
        weight_lb=inp["weight_lb"],
        obliquity_deg=inp["obliquity_deg"],
        body_weight_lb=inp.get("body_weight_lb"),
        striking_velocity_fps=inp.get("striking_velocity_fps", 0.0),
        caphd_removed=inp.get("caphd_removed", False),
        curved_plate=inp.get("curved_plate", False),
    ))
    armor_idx = FH80ArmorIndex(inp["armor_index"])
    out = compute_facehard_damage(bl.intermediates, DamageInputs(
        vs_fps=inp.get("striking_velocity_fps", 0.0),
        ob_deg=inp["obliquity_deg"],
        plate_thickness_in=inp["plate_thickness_in"],
        diameter_in=inp["diameter_in"],
        body_weight_lb=inp.get("body_weight_lb", inp["weight_lb"]),
        armor=ARMOR_TABLE[armor_idx],
        armor_idx=int(armor_idx),
        proj=bl.projectile,
    ))

    # Whitespace-normalized comparison: QuickBASIC's 80-column console
    # wraps a PRINT item that won't fit on the current line (e.g. the long
    # "RARELY EFFECTIVE..." EFFPRINT1$ wraps after "... Limit ="), and DOS
    # output uses CRLF. Collapsing whitespace runs keeps the comparison
    # content-exact while tolerating console geometry.
    norm_raw = " ".join(raw.split())
    for expected in [out.ebl_line, *out.ebl_notes]:
        norm_expected = " ".join(expected.split())
        assert norm_expected in norm_raw, (
            f"EBL text not found in FH80 page-2 output:\n"
            f"  expected: {norm_expected!r}\n"
            f"  tail: ...{norm_raw[-800:]!r}"
        )
