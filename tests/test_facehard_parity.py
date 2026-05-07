"""End-to-end FACEHARD parity tests against captured FACEHD80.EXE outputs.

The Python port (`compute_facehard_nbl_hbl`) must reproduce the **N4** (Navy BL
if unshattered/undeformed body) and **H4** (Holing BL undeformed) values that
FACEHD80.EXE marks with `-!#-` (the "default" reported values for the
unshatter happy path).

Tolerance: ±1 ft/s (FACEHD80 displays integer fps via INT(VLTRU + something);
double-precision Python floor matches BAS INT for these values).
"""

from __future__ import annotations

import json
import math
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
_KNOWN_PORT_GAPS = {
    "iowa_ap8_wwiicla_12in_45deg":
        "high-OB damage-state dispatch (FH80MAIN.BAS:1050+) not yet ported",
    "iowa_ap8_wwiicla_12in_60deg":
        "high-OB damage-state dispatch (FH80MAIN.BAS:1050+) not yet ported",
    "kgv_14in_ca_12in_0deg":
        "BEND=1 projectile MODIFYVDF branch (FH80SBM2.BAS:514-526) not yet ported",
    "kgv_14in_ca_12in_30deg":
        "BEND=1 projectile MODIFYVDF branch (FH80SBM2.BAS:514-526) not yet ported",
}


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
    ))

    port_vltru = int(out.vlmt_nbl_fps)
    port_vlnd = int(out.intermediates["VLND"])
    port_vhtru = int(out.vhol_hbl_fps)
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
