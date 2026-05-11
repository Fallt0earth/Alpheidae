"""Tests for ±2.5% V/Ob bracket envelope and unsourced-PQF refusal logic."""

from __future__ import annotations

import math

import pytest

from alpheidae.calc.kernels import ShotInputs
from alpheidae.calc.m79apclc import M79APCLCKernel
from alpheidae.calc.result import BoundedResult, Result
from alpheidae.calc.uncertainty import (
    compute_bounded_via_neighbors,
    compute_with_full_bracket,
)
from alpheidae.data.models import (
    Armor,
    ArmorType,
    PqfBlock,
    PqfNeighbor,
    PqfNeighborRelationship,
)
from alpheidae.data.registry import RegistryBundle


def test_full_bracket_widens_around_central(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    inp = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=15.0,
        plate_thickness_in=12.0,
        armor=armor_us_sts_b_wwii,
        shell=shell_us_ap_mk8,
    )
    result = compute_with_full_bracket(M79APCLCKernel(), inp)
    assert isinstance(result, Result)
    # Full bracket must span both V and Ob perturbations
    assert result.bracket.nbl_low_fps <= result.naval_limit_fps <= result.bracket.nbl_high_fps
    assert result.bracket.hbl_low_fps <= result.holing_limit_fps <= result.bracket.hbl_high_fps


def test_full_bracket_widens_more_than_obliquity_only(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """The full ±2.5°+±2.5%V envelope is wider than the kernel's default Ob-only one."""
    inp = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=15.0,
        plate_thickness_in=12.0,
        armor=armor_us_sts_b_wwii,
        shell=shell_us_ap_mk8,
    )
    kernel = M79APCLCKernel()
    central_only = kernel.compute(inp)
    assert isinstance(central_only, Result)
    full = compute_with_full_bracket(kernel, inp)
    assert isinstance(full, Result)
    # Full envelope is at least as wide
    assert full.bracket.nbl_high_fps - full.bracket.nbl_low_fps >= \
        central_only.bracket.nbl_high_fps - central_only.bracket.nbl_low_fps


def test_unsourced_pqf_returns_bounded_with_neighbors(
    shell_us_ap_mk8, armor_us_sts_b_wwii,
) -> None:
    """An unsourced homogeneous armor with neighbors → BoundedResult bracket."""
    # Build a fake "unsourced French WWI homogeneous" armor whose neighbors are
    # the documented US STS (sourced).
    neighbor = armor_us_sts_b_wwii  # sourced PQF=1.00

    armor_unsourced = Armor(
        id="FR_WWI_homog_estimated",
        nation="FR",
        name="French WWI Homogeneous (no documented PQF, per Okun §7.5)",
        type=ArmorType.HOMOGENEOUS,
        years=(1900, 1918),
        bhn=220.0,
        pct_elongation=0.22,
        pqf_m79apclc=PqfBlock(
            is_sourced=False,
            pqf_neighbors=[
                PqfNeighbor(id=neighbor.id, relationship=PqfNeighborRelationship.UPPER),
                PqfNeighbor(id=neighbor.id, relationship=PqfNeighborRelationship.LOWER),
            ],
        ),
    )

    registry = RegistryBundle(armors={
        neighbor.id: neighbor,
        armor_unsourced.id: armor_unsourced,
    })

    inp = ShotInputs(
        projectile_diameter_in=12.0,
        projectile_weight_lb=1500.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=10.0,
        plate_thickness_in=10.0,
        armor=armor_unsourced,
        shell=shell_us_ap_mk8,
    )

    result = compute_bounded_via_neighbors(M79APCLCKernel(), inp, registry)
    assert isinstance(result, BoundedResult)
    assert math.isfinite(result.nbl_low_fps)
    assert math.isfinite(result.nbl_high_fps)
    assert "PQF undocumented" in result.reason
    assert result.central_estimate is None  # by design


def test_unsourced_with_no_neighbors_returns_nan_bounded(
    shell_us_ap_mk8,
) -> None:
    """Unsourced armor with EMPTY neighbor list → NaN-bounded with explanation."""
    # We can't construct a pydantic Armor with is_sourced=False AND empty
    # pqf_neighbors (model_validator forbids), but we can test the function's
    # defensive path by constructing a registry where the named neighbor is
    # missing.
    armor_unsourced = Armor(
        id="UNK_armor",
        nation="UN",
        name="Unknown",
        type=ArmorType.HOMOGENEOUS,
        years=(1900, 1945),
        bhn=220.0,
        pct_elongation=0.22,
        pqf_m79apclc=PqfBlock(
            is_sourced=False,
            pqf_neighbors=[
                PqfNeighbor(id="DOES_NOT_EXIST", relationship=PqfNeighborRelationship.UPPER),
            ],
        ),
    )
    registry = RegistryBundle(armors={armor_unsourced.id: armor_unsourced})

    inp = ShotInputs(
        projectile_diameter_in=12.0,
        projectile_weight_lb=1500.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=10.0,
        plate_thickness_in=10.0,
        armor=armor_unsourced,
        shell=shell_us_ap_mk8,
    )

    result = compute_bounded_via_neighbors(M79APCLCKernel(), inp, registry)
    assert isinstance(result, BoundedResult)
    assert math.isnan(result.nbl_low_fps)
    assert math.isnan(result.nbl_high_fps)


def test_full_bracket_passes_through_bounded(
    shell_us_ap_mk8, armor_us_sts_b_wwii,
) -> None:
    """compute_with_full_bracket on a BoundedResult input is a no-op."""
    # Build the same unsourced-armor scenario
    neighbor = armor_us_sts_b_wwii
    armor_unsourced = Armor(
        id="FR_WWI_homog_estimated_2",
        nation="FR",
        name="French WWI Homogeneous (unsourced)",
        type=ArmorType.HOMOGENEOUS,
        years=(1900, 1918),
        bhn=220.0,
        pct_elongation=0.22,
        pqf_m79apclc=PqfBlock(
            is_sourced=False,
            pqf_neighbors=[
                PqfNeighbor(id=neighbor.id, relationship=PqfNeighborRelationship.UPPER),
            ],
        ),
    )
    inp = ShotInputs(
        projectile_diameter_in=12.0,
        projectile_weight_lb=1500.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=10.0,
        plate_thickness_in=10.0,
        armor=armor_unsourced,
        shell=shell_us_ap_mk8,
    )
    # M79APCLCKernel returns a stub BoundedResult for is_sourced=False
    res = compute_with_full_bracket(M79APCLCKernel(), inp)
    assert isinstance(res, BoundedResult)
