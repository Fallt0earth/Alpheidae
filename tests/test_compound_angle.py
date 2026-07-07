"""Tests for the compound-angle reducer.

Sign convention is fully exercised: pure broadside, pure horizontal, the documented
Iowa belt example (reference doc §2.2), sign-flip variants, deck cases, yaw merge,
boundary warnings, and vector-path consistency vs the cosine product on simple
cases (within 1e-9).
"""

from __future__ import annotations

import math

import pytest

from alpheidae.geometry.compound_angle import (
    DetailedAngleInputs,
    TargetClass,
    expert_obliquity,
    reduce_to_net_obliquity,
    reduce_via_vector,
)


def _approx(a: float, b: float, tol: float = 1e-6) -> bool:
    return abs(a - b) <= tol


# ----- Pure broadside / pure horizontal -------------------------------------------


def test_pure_normal_impact_zero_obliquity() -> None:
    """Vertical belt, broadside (90°), no AoF, no other terms → θ_net = 0."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=0.0,
            target_angle_deg=90.0,
            target_class=TargetClass.BELT,
        )
    )
    assert _approx(out.theta_v_deg, 0.0)
    assert _approx(out.theta_h_deg, 0.0)
    assert _approx(out.theta_net_deg, 0.0)


def test_pure_horizontal_30deg() -> None:
    """Target angle 60° (i.e., 30° aspect from broadside), no other terms."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=0.0,
            target_angle_deg=60.0,
            target_class=TargetClass.BELT,
        )
    )
    assert _approx(out.theta_v_deg, 0.0)
    assert _approx(out.theta_h_deg, 30.0)
    assert _approx(out.theta_net_deg, 30.0)


def test_pure_vertical_aof_only() -> None:
    """AoF = 20° vs vertical belt, no other terms → θ_v = 20°, θ_h = 0°."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=20.0, target_angle_deg=90.0)
    )
    assert _approx(out.theta_v_deg, 20.0)
    assert _approx(out.theta_h_deg, 0.0)
    assert _approx(out.theta_net_deg, 20.0)


# ----- Iowa belt example (reference doc §2.2) -----------------------------------


def test_iowa_belt_example() -> None:
    """Iowa belt: AoF=28.25°, belt_incl=+19° (top edge toward firer),
    broadside → θ_v = 28.25 + 19 = 47.25° (reference doc §2.2: inclination
    ADDS to the angle-of-fall component for descending shells)."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=28.25,
            belt_inclination_deg=19.0,
            target_angle_deg=90.0,
        )
    )
    assert _approx(out.theta_v_deg, 47.25)
    assert _approx(out.theta_h_deg, 0.0)
    assert _approx(out.theta_net_deg, 47.25)


def test_iowa_belt_with_yaw() -> None:
    """Iowa belt as above plus 6° yaw → half-magnitude rule gives θ_h = 3°."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=28.25,
            belt_inclination_deg=19.0,
            target_angle_deg=90.0,
            yaw_deg=6.0,
        )
    )
    assert _approx(out.theta_v_deg, 47.25)
    assert _approx(out.theta_h_deg, 3.0)
    expected = math.degrees(math.acos(math.cos(math.radians(47.25)) * math.cos(math.radians(3.0))))
    assert _approx(out.theta_net_deg, expected)
    assert any("Yaw +6.00°" in n for n in out.audit_notes)


# ----- Yaw half-magnitude -------------------------------------------------------


def test_yaw_only_10_deg() -> None:
    """10° yaw with otherwise broadside → θ_h = 5°."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(target_angle_deg=90.0, yaw_deg=10.0)
    )
    assert _approx(out.theta_h_deg, 5.0)


def test_yaw_negative_sign() -> None:
    """Negative yaw: half-magnitude still applied; |θ_h| reported."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(target_angle_deg=90.0, yaw_deg=-8.0)
    )
    assert _approx(out.theta_h_deg, 4.0)


def test_yaw_above_validity_warns() -> None:
    """Yaw > 10° produces a warning in audit_notes."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(target_angle_deg=90.0, yaw_deg=15.0)
    )
    assert any("|yaw|=15.0°" in n and "exceeds" in n for n in out.audit_notes)


# ----- Sign flips ---------------------------------------------------------------


def test_belt_top_away_from_firer_reduces_obliquity() -> None:
    """Belt with top tilted AWAY from the firer (-15°, e.g. a sloped-back
    plate) and 20° AoF: the shell's downward path partially aligns with the
    plate normal → θ_v = 20 - 15 = 5°."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=20.0,
            belt_inclination_deg=-15.0,
            target_angle_deg=90.0,
        )
    )
    assert _approx(out.theta_v_deg, 5.0)


def test_target_pitch_bow_up_reduces_belt_obliquity() -> None:
    """Bow-up pitch is subtracted per Okun's additive recipe (the vector
    path models the aspect-dependence exactly)."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=20.0,
            belt_inclination_deg=10.0,
            target_pitch_deg=5.0,  # bow up
            target_angle_deg=90.0,
        )
    )
    # θ_v = 20 + 10 - 5 = 25
    assert _approx(out.theta_v_deg, 25.0)


def test_target_heel_toward_firer_increases_belt_obliquity() -> None:
    """Heel toward firer tilts the struck plate's top toward the firer —
    same geometry as belt inclination, the normal rotates DOWN and θ_v
    grows."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=15.0,
            belt_inclination_deg=0.0,
            target_heel_deg=10.0,
            target_angle_deg=90.0,
        )
    )
    # θ_v = 15 + 10 = 25
    assert _approx(out.theta_v_deg, 25.0)


def test_target_angle_from_other_side() -> None:
    """target_angle 120° (target's bow rotated past beam) gives θ_h = |90-120| = 30°."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(target_angle_deg=120.0)
    )
    assert _approx(out.theta_h_deg, 30.0)


# ----- Deck cases ---------------------------------------------------------------


def test_deck_pure_overhead() -> None:
    """Deck hit by vertical-descending shell: AoF=90 → θ_v = 0."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=90.0,
            target_class=TargetClass.DECK,
            target_angle_deg=90.0,
        )
    )
    assert _approx(out.theta_v_deg, 0.0)
    assert _approx(out.theta_net_deg, 0.0)


def test_deck_grazing_low_aof() -> None:
    """Deck hit by shell at 20° AoF: θ_v = 90 - 20 = 70°."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=20.0,
            target_class=TargetClass.DECK,
            target_angle_deg=90.0,
        )
    )
    assert _approx(out.theta_v_deg, 70.0)


def test_deck_with_inclination() -> None:
    """Deck sloped 5° down outboard, AoF=30°: θ_v = (90-30) - 5 = 55°."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=30.0,
            deck_inclination_deg=5.0,
            target_class=TargetClass.DECK,
            target_angle_deg=90.0,
        )
    )
    assert _approx(out.theta_v_deg, 55.0)


# ----- Hull flare ---------------------------------------------------------------


def test_hull_flare_adds_to_h_obliquity() -> None:
    """Broadside hit on flared bow plate: 12° flare adds to θ_h."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            target_angle_deg=90.0,
            hull_flare_deg=12.0,
        )
    )
    assert _approx(out.theta_h_deg, 12.0)


# ----- Compound combinations ----------------------------------------------------


def test_iowa_with_30_target_angle() -> None:
    """Iowa belt geometry but target at 60° aspect (30° from broadside)."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=28.25,
            belt_inclination_deg=19.0,
            target_angle_deg=60.0,
        )
    )
    assert _approx(out.theta_v_deg, 47.25)
    assert _approx(out.theta_h_deg, 30.0)
    expected = math.degrees(
        math.acos(math.cos(math.radians(47.25)) * math.cos(math.radians(30.0)))
    )
    assert _approx(out.theta_net_deg, expected)


def test_compound_obliquity_satisfies_cosine_identity() -> None:
    """Verify cos(θ_net) = cos(θ_v)·cos(θ_h) for an arbitrary case."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=22.0,
            belt_inclination_deg=15.0,
            target_angle_deg=75.0,
            yaw_deg=4.0,
            hull_flare_deg=3.0,
        )
    )
    cos_v = math.cos(math.radians(out.theta_v_deg))
    cos_h = math.cos(math.radians(out.theta_h_deg))
    assert _approx(math.cos(math.radians(out.theta_net_deg)), cos_v * cos_h, tol=1e-9)


# ----- Boundary warnings --------------------------------------------------------


def test_near_ricochet_warning_emitted() -> None:
    """θ_net in (70°, 80°) emits ricochet/shatter regime note."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=20.0,
            target_angle_deg=20.0,  # → θ_h = 70°
        )
    )
    # θ_v = 20°, θ_h = 70° → cos = cos(20)·cos(70) → θ_net ≈ 71.7°
    assert 70.0 < out.theta_net_deg < 80.0
    assert any("ricochet" in n.lower() for n in out.audit_notes)


def test_extreme_obliquity_warning() -> None:
    """θ_net ≥ 80° emits the stronger ricochet-dominant note."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=15.0,
            target_angle_deg=10.0,  # θ_h = 80°
        )
    )
    assert out.theta_net_deg >= 80.0
    assert any("ricochet-dominant" in n for n in out.audit_notes)


# ----- Expert mode --------------------------------------------------------------


def test_expert_mode_simple_cosine() -> None:
    out = expert_obliquity(theta_v_deg=20.0, theta_h_deg=30.0)
    expected = math.degrees(
        math.acos(math.cos(math.radians(20.0)) * math.cos(math.radians(30.0)))
    )
    assert _approx(out.theta_net_deg, expected)
    assert out.used_vector_path is False


def test_expert_mode_zero_zero() -> None:
    out = expert_obliquity(0.0, 0.0)
    assert _approx(out.theta_net_deg, 0.0)


def test_expert_mode_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError):
        expert_obliquity(-1.0, 30.0)
    with pytest.raises(ValueError):
        expert_obliquity(30.0, 95.0)


# ----- Vector path consistency --------------------------------------------------


def test_vector_path_matches_cosine_product_for_pure_horizontal() -> None:
    """For a perfectly vertical plate (belt_incl=0, AoF=0), the vector path
    reduces to a pure horizontal-azimuth angle and must match the scalar
    cosine path exactly."""
    scalar = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=0.0, target_angle_deg=70.0)
    )
    vec = reduce_via_vector(
        DetailedAngleInputs(
            angle_of_fall_deg=0.0,
            target_angle_deg=70.0,
            target_class=TargetClass.TURRET_FACE,
        )
    )
    assert _approx(scalar.theta_net_deg, vec.theta_net_deg, tol=1e-9)


def test_vector_path_matches_cosine_product_for_pure_vertical() -> None:
    """For a vertical belt with no azimuth and no inclination, vector path
    reduces to a pure vertical AoF and must match scalar exactly."""
    scalar = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=25.0, target_angle_deg=90.0)
    )
    vec = reduce_via_vector(
        DetailedAngleInputs(
            angle_of_fall_deg=25.0,
            target_angle_deg=90.0,
            target_class=TargetClass.TURRET_FACE,
        )
    )
    assert _approx(scalar.theta_net_deg, vec.theta_net_deg, tol=1e-9)


def test_vector_path_close_to_cosine_product_on_simple_belt() -> None:
    """Combined azimuth + belt-incl + AoF: the vector path uses sequential
    rotations of the plate normal in world frame while the cosine product uses
    plate-aligned θ_v / θ_h decomposition — these are different geometric
    decompositions and need not agree exactly, but should agree within ~1° for
    small angles. Documented in module docstring."""
    inp_scalar = DetailedAngleInputs(
        angle_of_fall_deg=20.0,
        belt_inclination_deg=15.0,
        target_angle_deg=80.0,
    )
    scalar = reduce_to_net_obliquity(inp_scalar)
    vec = reduce_via_vector(
        DetailedAngleInputs(
            angle_of_fall_deg=20.0,
            belt_inclination_deg=15.0,
            target_angle_deg=80.0,
            target_class=TargetClass.TURRET_FACE,
        )
    )
    # Scalar: θ_v = 20+15 = 35°, θ_h = 10° → θ_net ≈ 36.3°. Vector path should
    # land within ~1°.
    assert abs(scalar.theta_net_deg - vec.theta_net_deg) < 1.0
    assert 30.0 < vec.theta_net_deg < 40.0
    # The belt rotation (+15 = top edge toward firer) must push the normal
    # DOWN, increasing θ_net vs an unrotated vertical plate.
    no_belt = reduce_via_vector(
        DetailedAngleInputs(
            angle_of_fall_deg=20.0,
            belt_inclination_deg=0.0,
            target_angle_deg=80.0,
            target_class=TargetClass.TURRET_FACE,
        )
    )
    assert vec.theta_net_deg > no_belt.theta_net_deg, (
        "belt_inclination_deg=+15 (top edge toward firer) must increase "
        "θ_net for a descending shell"
    )


def test_vector_path_negative_inclination_reduces_obliquity() -> None:
    """A sloped-back turret face (top edge away from firer = negative
    inclination) aligns the shell's downward path with the plate normal,
    reducing θ_net."""
    sloped_back = reduce_via_vector(
        DetailedAngleInputs(
            angle_of_fall_deg=20.0,
            belt_inclination_deg=-15.0,
            target_angle_deg=90.0,
            target_class=TargetClass.TURRET_FACE,
        )
    )
    assert _approx(sloped_back.theta_net_deg, 5.0, tol=1e-6)


def test_deck_obliquity_is_azimuth_independent() -> None:
    """A flat deck's normal is vertical — target angle (azimuth aspect) must
    not change deck obliquity. Bow-on and broadside give the same θ_net."""
    broadside = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=30.0,
            target_class=TargetClass.DECK,
            target_angle_deg=90.0,
        )
    )
    bow_on = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=30.0,
            target_class=TargetClass.DECK,
            target_angle_deg=0.0,
        )
    )
    assert _approx(broadside.theta_net_deg, 60.0)
    assert _approx(bow_on.theta_net_deg, 60.0)
    assert _approx(bow_on.theta_h_deg, 0.0)


def test_vector_path_handles_pitch_and_heel() -> None:
    """Pitch and heel both rotate the plate normal; vector path is the safe model."""
    out = reduce_via_vector(
        DetailedAngleInputs(
            angle_of_fall_deg=10.0,
            belt_inclination_deg=15.0,
            target_pitch_deg=3.0,
            target_heel_deg=2.0,
            target_angle_deg=85.0,
            target_class=TargetClass.TURRET_FACE,
        )
    )
    # Sanity: should be a small positive obliquity
    assert 0.0 <= out.theta_net_deg <= 30.0
    assert out.used_vector_path is True


# ----- Validation ---------------------------------------------------------------


def test_negative_aof_rejected() -> None:
    with pytest.raises(ValueError):
        reduce_to_net_obliquity(DetailedAngleInputs(angle_of_fall_deg=-5.0))


def test_target_angle_out_of_range_rejected() -> None:
    with pytest.raises(ValueError):
        reduce_to_net_obliquity(DetailedAngleInputs(target_angle_deg=200.0))


# ----- Conservation checks across a sweep --------------------------------------


@pytest.mark.parametrize("aof_deg", [0.0, 5.0, 10.0, 20.0, 30.0, 45.0])
@pytest.mark.parametrize("ta_deg", [90.0, 75.0, 60.0, 45.0])
def test_compound_identity_holds_across_sweep(aof_deg: float, ta_deg: float) -> None:
    """For a sweep of (AoF, target_angle), the cosine identity must hold exactly."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=aof_deg, target_angle_deg=ta_deg)
    )
    cos_check = (
        math.cos(math.radians(out.theta_v_deg)) * math.cos(math.radians(out.theta_h_deg))
    )
    assert _approx(math.cos(math.radians(out.theta_net_deg)), cos_check, tol=1e-9)
