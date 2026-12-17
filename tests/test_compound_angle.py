"""Tests for the compound-angle reducer.

Sign convention is fully exercised: pure broadside, pure horizontal, the documented
Iowa belt example (reference doc §2.2), sign-flip variants, deck cases, yaw merge
and boundary warnings.

The net angle is checked against two references that share no code with the
reducer: closed forms derived by hand for single-effect cases, and an
independent rigid-body model built from standard rotation matrices in a
different frame (`_reference_obliquity`). Okun's cosine-product short form is
only an identity for a vertical plate or a broadside hit, and is tested as such.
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


def _inclined_belt_exact(aof: float, incl: float, theta_h: float) -> float:
    """Closed form for a side plate leaning `incl` (top outboard) hit at angle
    of fall `aof` and horizontal obliquity `theta_h`, from û·n̂ with
    n̂ = cos α·ŝ − sin α·k̂:  cos θ = cos A·cos α·cos θ_h − sin A·sin α."""
    a, i, h = (math.radians(x) for x in (aof, incl, theta_h))
    return math.degrees(math.acos(
        math.cos(a) * math.cos(i) * math.cos(h) - math.sin(a) * math.sin(i)
    ))


def _rot_x(a: float) -> list[list[float]]:
    c, s_ = math.cos(a), math.sin(a)
    return [[1, 0, 0], [0, c, -s_], [0, s_, c]]


def _rot_y(a: float) -> list[list[float]]:
    c, s_ = math.cos(a), math.sin(a)
    return [[c, 0, s_], [0, 1, 0], [-s_, 0, c]]


def _rot_z(a: float) -> list[list[float]]:
    c, s_ = math.cos(a), math.sin(a)
    return [[c, -s_, 0], [s_, c, 0], [0, 0, 1]]


def _matvec(m: list[list[float]], v: list[float]) -> list[float]:
    return [sum(m[r][c] * v[c] for c in range(3)) for r in range(3)]


def _reference_obliquity(inp: DetailedAngleInputs) -> float:
    """Independent rigid-body model. Right-handed ship frame X = bow,
    Y = port, Z = up, firer on the STARBOARD side (outboard = −Y). Attitude is
    the standard heading·pitch·roll product of rotation matrices:
      roll  +ρ about +X  → starboard (struck) side goes down;
      pitch  ψ bow-up    → rotation by −ψ about +Y;
      heading: bow at +TA from the line to the firer (firer at relative
      bearing TA to starboard)."""
    if inp.target_class is TargetClass.DECK:
        d = math.radians(inp.deck_inclination_deg)
        n_body = [0.0, -math.sin(d), math.cos(d)]
    else:
        a = math.radians(inp.belt_inclination_deg)
        p = math.radians(inp.hull_flare_deg)
        n_body = [math.cos(a) * math.sin(p), -math.cos(a) * math.cos(p), -math.sin(a)]
    n = _matvec(_rot_x(math.radians(inp.target_heel_deg)), n_body)
    n = _matvec(_rot_y(math.radians(-inp.target_pitch_deg)), n)
    n = _matvec(_rot_z(math.radians(inp.target_angle_deg)), n)
    aof = math.radians(inp.angle_of_fall_deg)
    y = math.radians(0.5 * inp.yaw_deg)
    u = [math.cos(aof) * math.cos(y), math.cos(aof) * math.sin(y), math.sin(aof)]
    dot = sum(a_ * b_ for a_, b_ in zip(u, n, strict=True))
    return math.degrees(math.acos(max(-1.0, min(1.0, dot))))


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
    # Exact: the 3° of horizontal obliquity acts on the inclined plate.
    assert _approx(out.theta_net_deg, _inclined_belt_exact(28.25, 19.0, 3.0))
    # Okun's short form on the component sums is reported alongside.
    product = math.degrees(math.acos(math.cos(math.radians(47.25)) * math.cos(math.radians(3.0))))
    assert _approx(out.theta_net_cosine_product_deg, product)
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


@pytest.mark.parametrize("pitch", [-10.0, -3.0, 5.0, 10.0])
@pytest.mark.parametrize("ta", [30.0, 60.0, 90.0, 135.0])
def test_target_pitch_does_not_change_vertical_belt_obliquity(pitch: float, ta: float) -> None:
    """A vertical side plate's normal is the athwartships axis, which is the
    axis the ship pitches about — so pitch cannot change its obliquity, at any
    target angle. (The old recipe subtracted the pitch angle outright.)"""
    level = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=20.0, target_angle_deg=ta)
    )
    pitched = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=20.0, target_angle_deg=ta,
                            target_pitch_deg=pitch)
    )
    assert _approx(pitched.theta_net_deg, level.theta_net_deg, tol=1e-8)
    assert _approx(pitched.theta_v_deg, 20.0)


def test_target_pitch_is_second_order_on_inclined_belt_at_broadside() -> None:
    """Inclined belt, broadside: cos θ = cos A·cos α − sin A·sin α·cos ψ, so a
    5° pitch moves the 30° obliquity by only 0.026° (second order). Off the
    beam the effect is first order: see the next test."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=20.0,
            belt_inclination_deg=10.0,
            target_pitch_deg=5.0,  # bow up
            target_angle_deg=90.0,
        )
    )
    a, i, q = math.radians(20.0), math.radians(10.0), math.radians(5.0)
    expected = math.degrees(math.acos(
        math.cos(a) * math.cos(i) - math.sin(a) * math.sin(i) * math.cos(q)
    ))
    assert _approx(out.theta_net_deg, expected)
    assert abs(out.theta_net_deg - 30.0) < 0.05
    assert _approx(out.theta_v_deg, 30.0)  # recipe sum: AoF + inclination


def test_target_pitch_is_first_order_on_an_inclined_belt_off_the_beam() -> None:
    """Off the beam pitch tips the inclined plate's normal toward or away
    from the line of fire: 5° of pitch on a 19° belt at a 60° target angle
    moves the obliquity by about a degree, in opposite senses for bow up and
    bow down. A vertical plate is unaffected at the same target angle."""
    def net(pitch: float, inclination: float) -> float:
        return reduce_to_net_obliquity(DetailedAngleInputs(
            angle_of_fall_deg=14.92, belt_inclination_deg=inclination,
            target_pitch_deg=pitch, target_angle_deg=60.0)).theta_net_deg

    level, bow_up, bow_down = net(0.0, 19.0), net(5.0, 19.0), net(-5.0, 19.0)
    assert level == pytest.approx(44.975, abs=0.002)
    assert bow_up == pytest.approx(43.826, abs=0.002)
    assert bow_down == pytest.approx(46.051, abs=0.002)
    assert net(5.0, 0.0) == pytest.approx(net(0.0, 0.0), abs=1e-9)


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
    # Exact plate-normal value: 55.44°. Okun's short form on the component
    # sums gives 53.99° — it under-states an outward-leaning belt off the beam.
    assert _approx(out.theta_net_deg, _inclined_belt_exact(28.25, 19.0, 30.0))
    assert _approx(out.theta_net_deg, 55.443857836, tol=1e-6)
    product = math.degrees(
        math.acos(math.cos(math.radians(47.25)) * math.cos(math.radians(30.0)))
    )
    assert _approx(out.theta_net_cosine_product_deg, product)
    assert out.theta_net_deg > out.theta_net_cosine_product_deg
    assert any("cosine-product short form" in n for n in out.audit_notes)


@pytest.mark.parametrize(
    ("aof", "incl", "ta", "expected"),
    [
        (28.25, 19.0, 45.0, 64.2242),   # Iowa at 30 kyd, 45° target angle
        (28.25, 19.0, 30.0, 74.7904),
        (40.0, 20.0, 45.0, 73.1922),    # Yamato-style belt, long range
        (14.92, 19.0, 90.0, 33.92),     # broadside: plain sum
    ],
)
def test_inclined_belt_off_the_beam_uses_exact_geometry(
    aof: float, incl: float, ta: float, expected: float,
) -> None:
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=aof, belt_inclination_deg=incl,
                            target_angle_deg=ta)
    )
    assert _approx(out.theta_net_deg, expected, tol=5e-4)
    assert _approx(out.theta_net_deg, _inclined_belt_exact(aof, incl, 90.0 - ta))


def test_cosine_product_is_exact_for_a_vertical_plate() -> None:
    """cos(θ_net) = cos(θ_v)·cos(θ_h) holds when the plate is vertical, with
    yaw and hull flare folded into θ_h."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(
            angle_of_fall_deg=22.0,
            target_angle_deg=75.0,
            yaw_deg=4.0,
            hull_flare_deg=3.0,
        )
    )
    assert _approx(out.theta_v_deg, 22.0)
    assert _approx(out.theta_h_deg, 15.0 - 3.0 + 2.0)
    cos_v = math.cos(math.radians(out.theta_v_deg))
    cos_h = math.cos(math.radians(out.theta_h_deg))
    assert _approx(math.cos(math.radians(out.theta_net_deg)), cos_v * cos_h, tol=1e-9)
    assert _approx(out.theta_net_deg, out.theta_net_cosine_product_deg, tol=1e-8)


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
    # ... and that angle is 90° - 70° = 20°, known without any code.
    assert _approx(vec.theta_net_deg, 20.0, tol=1e-9)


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
    # ... which is the angle of fall itself.
    assert _approx(vec.theta_net_deg, 25.0, tol=1e-9)


def test_belt_and_turret_face_share_the_exact_geometry() -> None:
    """Every side-plate class is built from the same plate normal, so a belt
    and a turret face with the same angles get the same (exact) obliquity —
    slightly above Okun's short form once the plate is inclined and the hit is
    off the beam."""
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
    assert _approx(scalar.theta_net_deg, vec.theta_net_deg, tol=1e-9)
    assert _approx(vec.theta_net_deg, _inclined_belt_exact(20.0, 15.0, 10.0))
    # Short form: θ_v = 35°, θ_h = 10° → 36.2°; exact is a little larger.
    assert 0.0 < vec.theta_net_deg - vec.theta_net_cosine_product_deg < 1.0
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
    # 27.2764447° from an independent rigid-body model (the one in
    # tests/test_bearing_sweep.py: world axes, Rodrigues rotations for heel
    # and pitch, a dot product). With the inclination's sign flipped the
    # answer would be 6.32°, so this pins the convention as well.
    assert _approx(out.theta_net_deg, 27.2764447, tol=1e-6)
    assert out.used_vector_path is True


# ----- Validation ---------------------------------------------------------------


def test_negative_aof_rejected() -> None:
    with pytest.raises(ValueError):
        reduce_to_net_obliquity(DetailedAngleInputs(angle_of_fall_deg=-5.0))


def test_target_angle_out_of_range_rejected() -> None:
    with pytest.raises(ValueError):
        reduce_to_net_obliquity(DetailedAngleInputs(target_angle_deg=200.0))


# ----- Conservation checks across a sweep --------------------------------------


def test_non_finite_input_rejected() -> None:
    """NaN used to slide through the clamp and come out as a 0° (normal) hit."""
    with pytest.raises(ValueError):
        reduce_to_net_obliquity(DetailedAngleInputs(angle_of_fall_deg=math.nan))
    with pytest.raises(ValueError):
        reduce_to_net_obliquity(DetailedAngleInputs(target_heel_deg=math.inf))


def test_angle_of_fall_above_90_rejected() -> None:
    with pytest.raises(ValueError):
        reduce_to_net_obliquity(DetailedAngleInputs(angle_of_fall_deg=120.0))


def test_target_class_string_is_coerced() -> None:
    """Qt hands back a plain str from combo.currentData(); 'deck' must not
    silently compute as a belt."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=30.0, target_class="deck")  # type: ignore[arg-type]
    )
    assert _approx(out.theta_net_deg, 60.0)
    with pytest.raises(ValueError):
        DetailedAngleInputs(target_class="keel")  # type: ignore[arg-type]


# ----- Conservation checks across a sweep --------------------------------------


@pytest.mark.parametrize("aof_deg", [0.0, 5.0, 10.0, 20.0, 30.0, 45.0])
@pytest.mark.parametrize("ta_deg", [90.0, 75.0, 60.0, 45.0])
def test_vertical_belt_sweep_matches_cosine_product(aof_deg: float, ta_deg: float) -> None:
    """Vertical belt: θ_net = arccos(cos AoF · cos(90° − TA)), computed here
    from the inputs rather than from the reducer's own components."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=aof_deg, target_angle_deg=ta_deg)
    )
    expected = math.degrees(math.acos(
        math.cos(math.radians(aof_deg)) * math.cos(math.radians(90.0 - ta_deg))
    ))
    assert _approx(out.theta_net_deg, expected, tol=1e-8)


@pytest.mark.parametrize("nominal", [15.0, 20.0, 30.0, 38.0, 45.0, 60.0])
def test_nominal_angles_come_out_exact(nominal: float) -> None:
    """arccos(cos 30°) is 29.999999999999993 in floating point; a kernel
    branch such as `OB >= 30` must not flip on that noise."""
    assert reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=nominal)
    ).theta_net_deg == nominal
    assert reduce_to_net_obliquity(
        DetailedAngleInputs(target_angle_deg=90.0 - nominal)
    ).theta_net_deg == nominal
    assert expert_obliquity(nominal, 0.0).theta_net_deg == nominal
    assert expert_obliquity(0.0, nominal).theta_net_deg == nominal


# ----- Independent rigid-body reference ----------------------------------------


def _random_cases() -> list[DetailedAngleInputs]:
    import random

    rng = random.Random(1905)
    cases = []
    for _ in range(300):
        cases.append(DetailedAngleInputs(
            angle_of_fall_deg=rng.uniform(0.0, 60.0),
            target_angle_deg=rng.uniform(0.0, 180.0),
            belt_inclination_deg=rng.uniform(-25.0, 25.0),
            deck_inclination_deg=rng.uniform(-5.0, 5.0),
            hull_flare_deg=rng.uniform(-20.0, 20.0),
            target_heel_deg=rng.uniform(-15.0, 15.0),
            target_pitch_deg=rng.uniform(-10.0, 10.0),
            yaw_deg=rng.uniform(-10.0, 10.0),
            target_class=rng.choice([TargetClass.BELT, TargetClass.DECK,
                                     TargetClass.TURRET_FACE]),
        ))
    return cases


def test_reducer_matches_independent_rotation_matrix_model() -> None:
    worst = 0.0
    for inp in _random_cases():
        worst = max(worst, abs(
            reduce_to_net_obliquity(inp).theta_net_deg - _reference_obliquity(inp)
        ))
    assert worst < 1e-8


# ----- Deck: slope, heel and pitch depend on target angle -----------------------


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"deck_inclination_deg": 10.0, "target_angle_deg": 90.0}, 60.0),
        ({"deck_inclination_deg": 10.0, "target_angle_deg": 0.0}, 70.3165),
        ({"target_heel_deg": 10.0, "target_angle_deg": 90.0}, 60.0),
        ({"target_pitch_deg": 10.0, "target_angle_deg": 90.0}, 70.3165),
        ({"target_pitch_deg": 10.0, "target_angle_deg": 0.0}, 80.0),
        ({"target_pitch_deg": 10.0, "target_angle_deg": 180.0}, 60.0),
    ],
)
def test_deck_attitude_depends_on_target_angle(kwargs: dict, expected: float) -> None:
    """AoF 20° on a deck (level: 70°). A deck sloped or heeled 10° toward a
    firer on the beam is 60°; the same slope does nothing for a firer ahead
    (70.32° = arccos(sin 20°·cos 10°)). Bow-up pitch turns the deck away from
    a firer ahead (80°) and toward one astern (60°)."""
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=20.0, target_class=TargetClass.DECK,
                            **kwargs)
    )
    assert _approx(out.theta_net_deg, expected, tol=5e-4)


# ----- Flare / yaw sign conventions, both sides of the beam ---------------------


def test_hull_flare_is_bow_referenced() -> None:
    """+10° flare = plate faces 10° toward the bow. Firer 30° forward of the
    beam (TA 60): 30 − 10 = 20°. Firer 30° abaft the beam (TA 120): 40°."""
    fwd = reduce_to_net_obliquity(
        DetailedAngleInputs(hull_flare_deg=10.0, target_angle_deg=60.0))
    aft = reduce_to_net_obliquity(
        DetailedAngleInputs(hull_flare_deg=10.0, target_angle_deg=120.0))
    assert _approx(fwd.theta_net_deg, 20.0)
    assert _approx(aft.theta_net_deg, 40.0)
    # An after-taper plate (negative flare) is the mirror image.
    assert _approx(reduce_to_net_obliquity(
        DetailedAngleInputs(hull_flare_deg=-10.0, target_angle_deg=120.0)
    ).theta_net_deg, 20.0)


def test_yaw_sign_is_the_same_for_every_side_plate_class() -> None:
    """+10° yaw shifts the approach 5° toward the bow: TA 60 → θ_h 35°, for a
    belt and a turret face alike (the two code paths used to disagree)."""
    for cls in (TargetClass.BELT, TargetClass.TURRET_FACE, TargetClass.BARBETTE):
        out = reduce_to_net_obliquity(
            DetailedAngleInputs(yaw_deg=10.0, target_angle_deg=60.0, target_class=cls))
        assert _approx(out.theta_net_deg, 35.0)


def test_heel_toward_firer_equals_belt_inclination() -> None:
    for ta in (90.0, 60.0, 130.0):
        heeled = reduce_to_net_obliquity(DetailedAngleInputs(
            angle_of_fall_deg=18.0, target_heel_deg=7.0, target_angle_deg=ta))
        inclined = reduce_to_net_obliquity(DetailedAngleInputs(
            angle_of_fall_deg=18.0, belt_inclination_deg=7.0, target_angle_deg=ta))
        assert _approx(heeled.theta_net_deg, inclined.theta_net_deg, tol=1e-8)


# ----- Faces the shell cannot reach ---------------------------------------------


def test_end_on_belt_cannot_be_struck() -> None:
    out = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=20.0, target_angle_deg=0.0))
    assert out.theta_net_deg == 90.0
    assert out.can_strike is False
    # An outward-leaning belt seen from ahead is beyond 90°: the shell would
    # have to arrive from behind the plate.
    out = reduce_to_net_obliquity(DetailedAngleInputs(
        angle_of_fall_deg=28.25, belt_inclination_deg=19.0, target_angle_deg=0.0))
    assert out.theta_net_deg > 90.0
    assert out.can_strike is False
    assert any("does not meet this plate" in n for n in out.audit_notes)


def test_transverse_bulkhead_faces_the_ship_end() -> None:
    """A bulkhead across the ship is square-on from ahead and edge-on from the
    beam — the reverse of a belt."""
    ahead = reduce_to_net_obliquity(DetailedAngleInputs(
        angle_of_fall_deg=20.0, target_angle_deg=0.0,
        target_class=TargetClass.TRANSVERSE_BULKHEAD))
    assert _approx(ahead.theta_net_deg, 20.0)
    quarter = reduce_to_net_obliquity(DetailedAngleInputs(
        angle_of_fall_deg=20.0, target_angle_deg=150.0,
        target_class=TargetClass.TRANSVERSE_BULKHEAD))
    expected = math.degrees(math.acos(
        math.cos(math.radians(20.0)) * math.cos(math.radians(30.0))))
    assert _approx(quarter.theta_net_deg, expected)
    beam = reduce_to_net_obliquity(DetailedAngleInputs(
        angle_of_fall_deg=20.0, target_angle_deg=90.0,
        target_class=TargetClass.TRANSVERSE_BULKHEAD))
    assert beam.can_strike is False


def test_longitudinal_bulkhead_is_belt_parallel() -> None:
    kw = {"angle_of_fall_deg": 20.0, "target_angle_deg": 70.0, "belt_inclination_deg": 5.0}
    belt = reduce_to_net_obliquity(DetailedAngleInputs(**kw))
    bulkhead = reduce_to_net_obliquity(
        DetailedAngleInputs(target_class=TargetClass.BULKHEAD, **kw))
    assert bulkhead.theta_net_deg == belt.theta_net_deg
    assert any("longitudinal" in n for n in bulkhead.audit_notes)
