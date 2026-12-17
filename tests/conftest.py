"""Shared pytest fixtures for kernel and data-layer tests."""

from __future__ import annotations

import sys

import pytest

from alpheidae.data.models import (
    Armor,
    ArmorType,
    CapType,
    PqfBlock,
    PqfNeighbor,
    PqfNeighborRelationship,
    Shell,
    ShellType,
)


@pytest.fixture(autouse=True)
def _suite_isolated_user_data(tmp_path_factory, monkeypatch):
    """No test reads or writes the real per-user data directory.

    `load_all()` merges the entries a user saved under `%APPDATA%\\alpheidae`
    (`$XDG_DATA_HOME` on Linux, the home directory on macOS). A test that
    loads the registry would otherwise depend on what the person running the
    suite has saved, and a GUI test could write there. Some modules carry
    their own copy of this fixture; this one covers every other module.
    """
    base = tmp_path_factory.mktemp("appdata")
    monkeypatch.setenv("APPDATA", str(base))
    monkeypatch.setenv("XDG_DATA_HOME", str(base))
    if sys.platform == "darwin":
        monkeypatch.setenv("HOME", str(base))
    return base


@pytest.fixture
def armor_us_class_a_wwii() -> Armor:
    """Reference face-hardened armor (US Class A WWII, PQF=1.00 with 25% El)."""
    return Armor(
        id="US_ClassA_WWII",
        nation="US",
        name="US Class A WWII (Bethlehem/Carnegie)",
        type=ArmorType.FACE_HARDENED,
        years=(1936, 1945),
        bhn_face=650.0,
        bhn_back=225.0,
        chill_depth_pct=0.45,
        blt=0.55,
        pct_elongation=0.25,
        pqf_facehard=PqfBlock(is_sourced=True, value=1.00),
    )


@pytest.fixture
def armor_us_sts_b_wwii() -> Armor:
    """Reference homogeneous (US STS / Class B, PQF=1.00 with 25% El)."""
    return Armor(
        id="US_STS_ClassB_WWII",
        nation="US",
        name="US STS / Class B WWII",
        type=ArmorType.HOMOGENEOUS,
        years=(1930, 1945),
        bhn=225.0,
        pct_elongation=0.25,
        pqf_m79apclc=PqfBlock(is_sourced=True, value=1.00),
    )


@pytest.fixture
def armor_de_kc_na() -> Armor:
    """Krupp KC n/A face-hardened (PQF≈0.96 vs STS at thick plate)."""
    return Armor(
        id="DE_KCnA_1934",
        nation="DE",
        name="Krupp Cementiert n/A (KC n/A)",
        type=ArmorType.FACE_HARDENED,
        years=(1928, 1945),
        bhn_face=690.0,
        bhn_back=240.0,
        chill_depth_pct=0.41,
        blt=0.59,
        pct_elongation=0.18,
        pqf_facehard=PqfBlock(is_sourced=True, value=0.96),
    )


@pytest.fixture
def armor_unsourced_russian() -> Armor:
    """Russian/Soviet armor: PQF unsourced; must trigger BoundedResult path."""
    return Armor(
        id="RU_legacy_1907",
        nation="RU",
        name="Russian legacy 1907 (Okun: 'very limited test data')",
        type=ArmorType.FACE_HARDENED,
        years=(1907, 1945),
        bhn_face=600.0,
        bhn_back=225.0,
        chill_depth_pct=0.33,
        blt=0.67,
        pct_elongation=0.18,
        pqf_facehard=PqfBlock(
            is_sourced=False,
            pqf_neighbors=[
                PqfNeighbor(id="DE_KCnA_1934", relationship=PqfNeighborRelationship.UPPER),
                PqfNeighbor(id="BR_VC_pre1925", relationship=PqfNeighborRelationship.LOWER),
            ],
        ),
    )


@pytest.fixture
def shell_us_ap_mk8() -> Shell:
    """Iowa AP Mk 8 (16"/50): 2,700 lb, 9-CRH external."""
    return Shell(
        id="US_AP_Mk8",
        type=ShellType.APCBC,
        weight_lb=2700.0,
        weight_kg=1224.7,
        burster_lb=40.9,
        burster_type="ExplosiveD",
        length_in=72.0,
        crh_external=9.0,
        crh_form="9crh",
        cap_type=CapType.HARD,
        windscreen=True,
        new_gun_mv_fps=2500.0,
        avg_gun_mv_fps=2425.0,
        fuze="Mk21",
        fuze_delay_s=0.033,
    )


@pytest.fixture
def shell_de_38cm_apc() -> Shell:
    """Bismarck 38 cm SK C/34: Pzgr. L/4.4 APC, 800 kg."""
    return Shell(
        id="DE_380mm_skc34_L44_apc",
        type=ShellType.APCBC,
        weight_lb=1764.0,
        weight_kg=800.0,
        burster_lb=41.4,  # 18.8 kg
        burster_type="TNT",
        length_in=66.9,  # L/4.4 of 380 mm = 1672 mm
        crh_external=4.4,
        crh_form="4.4crh",
        cap_type=CapType.HARD,
        windscreen=True,
        new_gun_mv_fps=2690.0,
    )


@pytest.fixture
def shell_us_3in_m79() -> Shell:
    """Reference projectile for M79APCLC: 3" M79 AP Shot (Army), 15 lb.

    Used as the calibration reference in Okun's M79APCLC; PQF=1.00 STS at 25% El.
    """
    return Shell(
        id="US_3in_M79_AP",
        type=ShellType.AP,
        weight_lb=15.0,
        weight_kg=6.804,
        length_in=12.0,
        crh_external=1.667,
        crh_form="1.667crh tangent ogive",
        cap_type=CapType.NONE,
        windscreen=False,
    )
