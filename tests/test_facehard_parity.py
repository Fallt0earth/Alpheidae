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

from navpen.calc.facehard.nbl_pipeline import FacehardInputs, compute_facehard_nbl_hbl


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
