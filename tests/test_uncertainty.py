"""Tests for the ±2.5% V / ±2.5° Ob bracket and the unsourced-PQF path.

The rules being pinned:

* An armor whose plate quality is undocumented never gets a single-value
  answer, from any kernel, by any route (`compute_shot` is the one entry
  point the views use).
* Neighbor bounds respect the neighbor's role: an `upper` anchor bounds the
  limit from above, a `lower` anchor from below. One anchor gives a
  one-sided bound — not a zero-width "range".
* Nothing in this path raises for a refusable situation; each comes back as
  a result object carrying its reason.
* A bracket whose perturbed corner the kernel refuses is marked incomplete.
"""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from alpheidae.calc.de_marre import DeMarreKernel
from alpheidae.calc.facehard.kernel import FacehardKernel
from alpheidae.calc.kernels import ShotInputs
from alpheidae.calc.krupp_allpurpose import KruppAllPurposeKernel
from alpheidae.calc.m79apclc import M79APCLCKernel, m79apclc_navy_ballistic_limit
from alpheidae.calc.result import Applicability, BoundedResult, Result, ResultBracket
from alpheidae.calc.uncertainty import (
    compute_bounded_via_neighbors,
    compute_shot,
    compute_with_full_bracket,
    unsourced_block,
)
from alpheidae.calc.usn_empirical import UsnEmpiricalKernel
from alpheidae.data.models import (
    Armor,
    ArmorType,
    PqfBlock,
    PqfNeighbor,
    PqfNeighborRelationship,
)
from alpheidae.data.registry import RegistryBundle

UPPER = PqfNeighborRelationship.UPPER
LOWER = PqfNeighborRelationship.LOWER


def _shot(armor, shell, **kw) -> ShotInputs:
    base = dict(
        projectile_diameter_in=12.0,
        projectile_weight_lb=1500.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=10.0,
        plate_thickness_in=10.0,
        armor=armor,
        shell=shell,
    )
    base.update(kw)
    return ShotInputs(**base)


def _homogeneous(armor_id: str, *, qa: float | None = None, pe: float = 0.25,
                 neighbors: list[tuple[str, PqfNeighborRelationship]] | None = None) -> Armor:
    if qa is not None:
        block = PqfBlock(is_sourced=True, value=qa)
    else:
        block = PqfBlock(is_sourced=False, pqf_neighbors=[
            PqfNeighbor(id=i, relationship=r) for i, r in (neighbors or [])])
    return Armor(
        id=armor_id, nation="XX", name=armor_id, type=ArmorType.HOMOGENEOUS,
        years=(1900, 1945), bhn=220.0, pct_elongation=pe, pqf_m79apclc=block,
    )


def _face_hardened(armor_id: str, *, fh80: int | None,
                   neighbors: list[tuple[str, PqfNeighborRelationship]] | None = None) -> Armor:
    if neighbors is None:
        block = PqfBlock(is_sourced=True, value=1.0)
    else:
        block = PqfBlock(is_sourced=False, pqf_neighbors=[
            PqfNeighbor(id=i, relationship=r) for i, r in neighbors])
    return Armor(
        id=armor_id, nation="XX", name=armor_id, type=ArmorType.FACE_HARDENED,
        years=(1900, 1945), bhn_face=600.0, bhn_back=225.0, chill_depth_pct=0.35,
        blt=0.65, pct_elongation=0.2, pqf_facehard=block, fh80_armor_index=fh80,
    )


def _nbl(qa: float, pe_pct: float, *, t=10.0, d=12.0, w=1500.0, ob=10.0) -> float:
    return m79apclc_navy_ballistic_limit(
        plate_thickness_in=t, diameter_in=d, weight_lb=w, obliquity_deg=ob,
        plate_quality_factor=qa, pct_elongation=pe_pct)


# --------------------------------------------------------------- full bracket


def test_full_bracket_spans_v_and_obliquity_corners(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    inp = _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, projectile_diameter_in=16.0,
                projectile_weight_lb=2700.0, obliquity_deg=15.0, plate_thickness_in=12.0)
    kernel = M79APCLCKernel()
    central = kernel.compute(inp)
    full = compute_with_full_bracket(kernel, inp)
    assert isinstance(full, Result)
    assert full.naval_limit_fps == central.naval_limit_fps
    assert full.bracket.perturbations == ("V±2.5%", "Ob±2.5°")
    assert full.bracket.incomplete_reason == ""
    # The four corners, each limit folded into striking-velocity space.
    corners = [
        _nbl(1.0, 25.0, t=12.0, d=16.0, w=2700.0, ob=15.0 + d_ob) / v
        for v in (1.025, 0.975) for d_ob in (2.5, -2.5)
    ]
    assert full.bracket.nbl_low_fps == pytest.approx(min(corners), rel=1e-6)
    assert full.bracket.nbl_high_fps == pytest.approx(max(corners), rel=1e-6)
    assert full.bracket.nbl_low_fps < full.naval_limit_fps < full.bracket.nbl_high_fps
    # M79APCLC has no holing limit, so there is nothing to bracket.
    assert math.isnan(full.holing_limit_fps)
    assert math.isnan(full.bracket.hbl_low_fps) and math.isnan(full.bracket.hbl_high_fps)


def test_full_bracket_clamps_obliquity_at_normal(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """Ob - 2.5° below 0° is the same impact mirrored: the low point is 0°.
    The envelope is over Ob = 0°, 1° and 3.5°, each at V -2.5 %, 0, +2.5 %."""
    inp = _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, obliquity_deg=1.0)
    full = compute_with_full_bracket(M79APCLCKernel(), inp)
    assert full.bracket.incomplete_reason == ""
    limits = [_nbl(1.0, 25.0, ob=ob) for ob in (0.0, 1.0, 3.5)]
    assert full.bracket.nbl_low_fps == pytest.approx(min(limits) / 1.025, rel=1e-6)
    assert full.bracket.nbl_high_fps == pytest.approx(max(limits) / 0.975, rel=1e-6)


def test_full_bracket_is_marked_incomplete_when_a_corner_is_refused(
    armor_us_class_a_wwii, shell_us_ap_mk8,
) -> None:
    """FACEHARD accepts 75° at most for this plate. At 74° the +2.5° corner
    has no answer; the bracket must say so instead of silently covering only
    the low side."""
    kernel = FacehardKernel(nation_index=1, projectile_index=20, armor_index=20)
    inp = _shot(armor_us_class_a_wwii, shell_us_ap_mk8, projectile_diameter_in=16.0,
                projectile_weight_lb=2700.0, projectile_body_weight_lb=2000.0,
                obliquity_deg=74.0, plate_thickness_in=12.0)
    full = compute_with_full_bracket(kernel, inp)
    assert isinstance(full, Result) and not full.is_refused
    assert "76.5" in full.bracket.incomplete_reason
    assert any("INCOMPLETE" in n for n in full.notes)


def test_full_bracket_leaves_a_refusal_alone(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    res = compute_with_full_bracket(
        M79APCLCKernel(), _shot(armor_us_class_a_wwii, shell_us_ap_mk8))
    assert isinstance(res, Result) and res.is_refused
    assert math.isnan(res.bracket.nbl_low_fps)


# ------------------------------------------------------- unsourced: no central


def test_every_kernel_refuses_a_central_value_for_unsourced_armor(shell_us_ap_mk8) -> None:
    """Each kernel is tried on a plate of its own kind, so that the refusal
    is for the undocumented quality and not for the wrong armor type."""
    homogeneous = _homogeneous("XX_unsourced", neighbors=[("XX_good", UPPER)])
    face_hardened = _face_hardened("XX_fh_unsourced", fh80=20, neighbors=[("XX_good", UPPER)])
    cases = [(k, homogeneous) for k in (
        M79APCLCKernel(), DeMarreKernel(), UsnEmpiricalKernel(), KruppAllPurposeKernel())]
    cases.append((FacehardKernel(1, 20, 20), face_hardened))
    for kernel, armor in cases:
        res = kernel.compute(_shot(armor, shell_us_ap_mk8))
        assert isinstance(res, Result), kernel.name
        assert res.is_refused and math.isnan(res.naval_limit_fps), kernel.name
        assert res.applicability.level is Applicability.REFUSE
        assert "unsourced" in res.applicability.message, kernel.name


def test_an_armor_is_undocumented_if_either_quality_block_is(shell_us_ap_mk8) -> None:
    """A plate with a documented FACEHARD quality and an undocumented M79APCLC
    one (or the reverse) is treated the same by the kernel and by
    `compute_shot`: no central value from either. Before, the kernel looked
    at its own block only and returned a number that `compute_shot` with a
    registry would have replaced by bounds."""
    armor = _face_hardened("XX_mixed", fh80=20).model_copy(update={
        "pqf_m79apclc": PqfBlock(is_sourced=False, pqf_neighbors=[
            PqfNeighbor(id="XX_good", relationship=UPPER)])})
    kernel = FacehardKernel(1, 20, 20)
    inp = _shot(armor, shell_us_ap_mk8, projectile_diameter_in=16.0,
                projectile_weight_lb=2700.0)
    assert kernel.compute(inp).is_refused
    without_registry = compute_shot(kernel, inp, None)
    assert isinstance(without_registry, Result) and without_registry.is_refused


def test_compute_shot_without_registry_refuses_rather_than_guessing(shell_us_ap_mk8) -> None:
    armor = _homogeneous("XX_unsourced", neighbors=[("XX_good", UPPER)])
    res = compute_shot(M79APCLCKernel(), _shot(armor, shell_us_ap_mk8), None)
    assert isinstance(res, Result) and res.is_refused


# ------------------------------------------------------- neighbor-based bounds


def test_single_upper_anchor_gives_a_one_sided_bound(shell_us_ap_mk8) -> None:
    """The shipped Russian homogeneous armor has one `upper` anchor (US STS).
    That is an upper bound only — it used to be reported as the zero-width
    "range" lo = hi."""
    good = _homogeneous("XX_good", qa=1.0)
    armor = _homogeneous("XX_unsourced", pe=0.20, neighbors=[("XX_good", UPPER)])
    registry = RegistryBundle(armors={good.id: good, armor.id: armor})
    res = compute_shot(M79APCLCKernel(), _shot(armor, shell_us_ap_mk8), registry)
    assert isinstance(res, BoundedResult)
    assert math.isnan(res.nbl_low_fps)
    assert res.has_any_bound and res.central_estimate is None
    assert "no lower anchor" in res.reason


def test_bounds_keep_the_plates_own_elongation(shell_us_ap_mk8) -> None:
    """M79APCLC takes plate quality and percent elongation separately. Only
    the QUALITY is borrowed from the neighbor: a 16-in shell against a plate
    of 20 % elongation loses 10.6 % to the scale effect whatever its quality
    factor (M79apclc.bas:68). Substituting the whole neighbor armor, as the
    old code did, replaced the plate's own elongation with the neighbor's."""
    good = _homogeneous("XX_good", qa=1.0, pe=0.25)
    armor = _homogeneous("XX_unsourced", pe=0.20, neighbors=[("XX_good", UPPER)])
    registry = RegistryBundle(armors={good.id: good, armor.id: armor})
    inp = _shot(armor, shell_us_ap_mk8, projectile_diameter_in=16.0,
                projectile_weight_lb=2700.0, plate_thickness_in=12.0, obliquity_deg=30.0)
    res = compute_shot(M79APCLCKernel(), inp, registry)
    own_pe = _nbl(1.0, 20.0, t=12.0, d=16.0, w=2700.0, ob=30.0)
    neighbor_pe = _nbl(1.0, 25.0, t=12.0, d=16.0, w=2700.0, ob=30.0)
    assert res.nbl_high_fps == pytest.approx(own_pe, rel=1e-6)
    assert own_pe == pytest.approx(0.8944 * neighbor_pe, rel=1e-3)


def test_upper_and_lower_anchors_each_bound_their_own_side(shell_us_ap_mk8) -> None:
    good = _homogeneous("XX_good", qa=1.0)
    poor = _homogeneous("XX_poor", qa=0.8)
    armor = _homogeneous("XX_unsourced",
                         neighbors=[("XX_poor", LOWER), ("XX_good", UPPER)])
    registry = RegistryBundle(armors={a.id: a for a in (good, poor, armor)})
    res = compute_shot(M79APCLCKernel(), _shot(armor, shell_us_ap_mk8), registry)
    assert isinstance(res, BoundedResult)
    assert res.nbl_low_fps == pytest.approx(_nbl(0.8, 25.0), rel=1e-6)
    assert res.nbl_high_fps == pytest.approx(_nbl(1.0, 25.0), rel=1e-6)
    assert res.nbl_low_fps < res.nbl_high_fps

    # Listing order must not matter.
    flipped = replace_neighbors(armor, [("XX_good", UPPER), ("XX_poor", LOWER)])
    registry2 = RegistryBundle(armors={a.id: a for a in (good, poor, flipped)})
    res2 = compute_shot(M79APCLCKernel(), _shot(flipped, shell_us_ap_mk8), registry2)
    assert (res2.nbl_low_fps, res2.nbl_high_fps) == (res.nbl_low_fps, res.nbl_high_fps)


def replace_neighbors(armor: Armor, neighbors) -> Armor:
    block = PqfBlock(is_sourced=False, pqf_neighbors=[
        PqfNeighbor(id=i, relationship=r) for i, r in neighbors])
    return armor.model_copy(update={"pqf_m79apclc": block})


def test_reversed_anchor_roles_are_reported_not_hidden(shell_us_ap_mk8) -> None:
    """If the 'lower' anchor needs MORE velocity than the 'upper' one the
    record is inconsistent for this shot: the span is shown and flagged."""
    good = _homogeneous("XX_good", qa=1.0)
    poor = _homogeneous("XX_poor", qa=0.8)
    armor = _homogeneous("XX_unsourced",
                         neighbors=[("XX_good", LOWER), ("XX_poor", UPPER)])
    registry = RegistryBundle(armors={a.id: a for a in (good, poor, armor)})
    res = compute_shot(M79APCLCKernel(), _shot(armor, shell_us_ap_mk8), registry)
    assert res.nbl_low_fps < res.nbl_high_fps
    assert any("reversed" in n for n in res.notes)


def test_several_anchors_of_one_kind_keep_the_widest_envelope(shell_us_ap_mk8) -> None:
    a1 = _homogeneous("XX_u1", qa=1.0)
    a2 = _homogeneous("XX_u2", qa=0.9)
    armor = _homogeneous("XX_unsourced", neighbors=[("XX_u2", UPPER), ("XX_u1", UPPER)])
    registry = RegistryBundle(armors={a.id: a for a in (a1, a2, armor)})
    res = compute_shot(M79APCLCKernel(), _shot(armor, shell_us_ap_mk8), registry)
    assert res.nbl_high_fps == pytest.approx(_nbl(1.0, 25.0), rel=1e-6)
    assert math.isnan(res.nbl_low_fps)


def test_missing_or_undocumented_neighbors_give_a_reasoned_refusal(shell_us_ap_mk8) -> None:
    other = _homogeneous("XX_other_unsourced", neighbors=[("XX_nowhere", UPPER)])
    armor = _homogeneous("XX_unsourced", neighbors=[
        ("DOES_NOT_EXIST", UPPER), ("XX_other_unsourced", LOWER)])
    registry = RegistryBundle(armors={a.id: a for a in (other, armor)})
    res = compute_shot(M79APCLCKernel(), _shot(armor, shell_us_ap_mk8), registry)
    assert isinstance(res, BoundedResult)
    assert not res.has_any_bound
    assert math.isnan(res.nbl_low_fps) and math.isnan(res.nbl_high_fps)
    assert "not in the armor registry" in res.reason
    assert "itself undocumented" in res.reason
    assert res.applicability.level is Applicability.REFUSE


def test_a_neighbor_the_kernel_refuses_is_left_out_and_named(shell_us_ap_mk8) -> None:
    """M79APCLC refuses plates with less than 10 % elongation; such a
    neighbor quality cannot be used... but the PLATE here has 5 %, so every
    neighbor run is refused and no NaN leaks into a min()/max()."""
    good = _homogeneous("XX_good", qa=1.0)
    armor = _homogeneous("XX_unsourced", pe=0.05, neighbors=[("XX_good", UPPER)])
    registry = RegistryBundle(armors={good.id: good, armor.id: armor})
    res = compute_shot(M79APCLCKernel(), _shot(armor, shell_us_ap_mk8), registry)
    assert not res.has_any_bound
    assert "XX_good" in res.reason and "elongation" in res.reason


def test_kernels_without_a_quality_term_cannot_bound(shell_us_ap_mk8) -> None:
    """De Marre, USN Empirical and Krupp take no plate-quality input: they
    would return the SAME number for every neighbor, a central value in
    disguise."""
    good = _homogeneous("XX_good", qa=1.0)
    armor = _homogeneous("XX_unsourced", neighbors=[("XX_good", UPPER)])
    registry = RegistryBundle(armors={good.id: good, armor.id: armor})
    for kernel in (DeMarreKernel(), UsnEmpiricalKernel(), KruppAllPurposeKernel()):
        res = compute_shot(kernel, _shot(armor, shell_us_ap_mk8), registry)
        assert isinstance(res, BoundedResult), kernel.name
        assert not res.has_any_bound, kernel.name
        assert "no plate-quality input" in res.reason, kernel.name


def test_facehard_on_unsourced_homogeneous_armor_does_not_raise(shell_us_ap_mk8) -> None:
    """This combination used to raise ValueError out of the GUI's compute
    path, leaving the previous shot's numbers on screen."""
    good = _homogeneous("XX_good", qa=1.0)
    armor = _homogeneous("XX_unsourced", neighbors=[("XX_good", UPPER)])
    registry = RegistryBundle(armors={good.id: good, armor.id: armor})
    res = compute_shot(FacehardKernel(1, 20, None), _shot(armor, shell_us_ap_mk8), registry)
    assert isinstance(res, BoundedResult) and not res.has_any_bound
    assert "not face-hardened" in res.reason


def test_facehard_bounds_use_each_neighbors_own_armor_class(shell_us_ap_mk8) -> None:
    """FACEHARD's plate quality is an armor index's whole parameter set, so
    each neighbor is run as its own FH80 armor — not as the index the kernel
    happened to be built with."""
    class_a = _face_hardened("XX_classA", fh80=20)     # US WWII Class A
    vh = _face_hardened("XX_vh", fh80=16)              # Japanese VH
    armor = _face_hardened("XX_unsourced_fh", fh80=None,
                           neighbors=[("XX_classA", UPPER), ("XX_vh", LOWER)])
    registry = RegistryBundle(armors={a.id: a for a in (class_a, vh, armor)})
    inp = _shot(armor, shell_us_ap_mk8, projectile_diameter_in=16.0,
                projectile_weight_lb=2700.0, projectile_body_weight_lb=2000.0,
                plate_thickness_in=12.0, obliquity_deg=20.0)
    kernel = FacehardKernel(nation_index=1, projectile_index=20)
    res = compute_shot(kernel, inp, registry)
    assert isinstance(res, BoundedResult) and res.has_any_bound

    direct_a = FacehardKernel(1, 20, 20).compute(replace(inp, armor=class_a))
    direct_vh = FacehardKernel(1, 20, 16).compute(replace(inp, armor=vh))
    assert res.nbl_high_fps == direct_a.naval_limit_fps
    assert res.nbl_low_fps == direct_vh.naval_limit_fps
    assert res.hbl_high_fps == direct_a.holing_limit_fps
    assert res.hbl_low_fps == direct_vh.holing_limit_fps
    assert direct_vh.naval_limit_fps < direct_a.naval_limit_fps


def test_bounded_builder_rejects_a_sourced_armor(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """Calling the bounded builder for a documented armor is a programming
    error (use kernel.compute / compute_shot)."""
    registry = RegistryBundle(armors={armor_us_sts_b_wwii.id: armor_us_sts_b_wwii})
    with pytest.raises(ValueError, match="sourced"):
        compute_bounded_via_neighbors(
            M79APCLCKernel(), _shot(armor_us_sts_b_wwii, shell_us_ap_mk8), registry)


def test_unsourced_block_prefers_the_block_of_the_armors_own_type() -> None:
    fh = _face_hardened("XX_fh", fh80=None, neighbors=[("a", UPPER)])
    assert unsourced_block(fh) is fh.pqf_facehard
    hom = _homogeneous("XX_h", neighbors=[("a", UPPER)])
    assert unsourced_block(hom) is hom.pqf_m79apclc
    assert unsourced_block(_homogeneous("XX_ok", qa=1.0)) is None


# ------------------------------------------------- the eight-point envelope


def test_full_bracket_keeps_the_velocity_band_when_an_obliquity_side_is_missing(
    armor_us_sts_b_wwii, shell_us_ap_mk8,
) -> None:
    """De Marre answers to 30°. At 27.6° the +2.5° side is refused; the four
    corners alone then gave [-5.55 %, +0.00 %] about the central value. The
    pure velocity band (the central obliquity at V ±2.5 %) belongs to it."""
    from alpheidae.calc.de_marre import de_marre_v_nbl

    inp = _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, obliquity_deg=27.6,
                projectile_diameter_in=16.0, projectile_weight_lb=2700.0,
                plate_thickness_in=8.0)
    full = compute_with_full_bracket(DeMarreKernel(), inp)
    central = de_marre_v_nbl(8.0, 16.0, 2700.0, 27.6, 1.21)
    low_side = de_marre_v_nbl(8.0, 16.0, 2700.0, 25.1, 1.21)
    assert full.naval_limit_fps == central
    assert "V+2.5%, Ob+2.5° (=30.1°)" in full.bracket.incomplete_reason
    assert "V+0.0%, Ob+2.5° (=30.1°)" in full.bracket.incomplete_reason
    assert full.bracket.nbl_high_fps == pytest.approx(central / 0.975, rel=1e-12)
    assert full.bracket.nbl_low_fps == pytest.approx(low_side / 1.025, rel=1e-12)


def test_facehard_bracket_covers_both_answers_to_a_question_nobody_was_asked(
    armor_de_kc_na, shell_us_ap_mk8,
) -> None:
    """A soft-capped shell at 14°: FACEHD80 asks "Do you wish the projectile's
    SOFT AP cap or HOOD to work?" only for 15 < OB <= 20, so not for this
    shot - but the Ob+2.5° side (16.5°) is inside the zone. The bracket must
    not depend on an answer that was never requested, and must say so.
    (US projectile 2, armor 10, 12 in 870 / 800 lb, 9 in plate, VS 1800:
    before the fix the high end was 2054 or 2713 ft/sec by the unasked flag.)"""
    kernel = FacehardKernel(nation_index=1, projectile_index=2, armor_index=10)

    def shot(ob: float, works: bool):
        return _shot(armor_de_kc_na, shell_us_ap_mk8, projectile_diameter_in=12.0,
                     projectile_weight_lb=870.0, projectile_body_weight_lb=800.0,
                     striking_velocity_fps=1800.0, obliquity_deg=ob,
                     plate_thickness_in=9.0, softcap_works_in_zomr=works)

    for ob in (14.0, 21.0):
        yes = compute_with_full_bracket(kernel, shot(ob, True))
        no = compute_with_full_bracket(kernel, shot(ob, False))
        assert yes.intermediates["ZOMR_ASKED"] == 0.0
        assert yes.naval_limit_fps == no.naval_limit_fps
        assert (yes.bracket.nbl_low_fps, yes.bracket.nbl_high_fps) == (
            no.bracket.nbl_low_fps, no.bracket.nbl_high_fps)
        assert sum("zone of mixed results" in n for n in yes.notes) == 1
        # the kernel's own Ob-only band (what the sweeps use) does the same
        band_yes, band_no = kernel.compute(shot(ob, True)), kernel.compute(shot(ob, False))
        assert (band_yes.bracket.nbl_low_fps, band_yes.bracket.nbl_high_fps) == (
            band_no.bracket.nbl_low_fps, band_no.bracket.nbl_high_fps)
        assert any("zone of mixed results" in n for n in band_yes.notes)

    at_14 = compute_with_full_bracket(kernel, shot(14.0, True))
    assert at_14.naval_limit_fps == 1980.0
    assert at_14.bracket.nbl_low_fps == pytest.approx(1914.1, abs=0.05)
    assert at_14.bracket.nbl_high_fps == pytest.approx(2712.8, abs=0.05)

    # Inside the zone the question IS put: the entered answer decides, and
    # there is nothing to add.
    yes, no = (compute_with_full_bracket(kernel, shot(17.0, w)) for w in (True, False))
    assert yes.intermediates["ZOMR_ASKED"] == no.intermediates["ZOMR_ASKED"] == 1.0
    assert (yes.naval_limit_fps, no.naval_limit_fps) == (2007.0, 2651.0)
    assert not any("zone of mixed results" in n for n in yes.notes + no.notes)


def test_facehard_refuses_a_limit_of_zero(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    """A plate of a thousandth of an inch: the limits truncate to 0 ft/sec.
    FACEHD80's own output is not usable there; the kernel says so instead of
    dividing by the limit."""
    kernel = FacehardKernel(nation_index=1, projectile_index=20, armor_index=20)
    res = compute_shot(kernel, _shot(
        armor_us_class_a_wwii, shell_us_ap_mk8, projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0, projectile_body_weight_lb=2000.0,
        plate_thickness_in=0.001, obliquity_deg=10.0))
    assert res.is_refused
    assert "truncates to 0 ft/sec" in res.applicability.message


def test_reversed_holing_order_between_anchors_is_said(shell_us_ap_mk8) -> None:
    """The HBL swap used to be silent while the NBL swap carried a note."""
    class Fixed(FacehardKernel):
        def with_neighbor_quality(self, inputs, neighbor):
            return self, replace(inputs, armor=neighbor)

        def compute(self, inputs):
            nbl, hbl = {"UP": (1322.0, 1155.0), "LO": (1308.0, 1281.0)}[inputs.armor.id]
            return Result(
                kernel="facehard", naval_limit_fps=nbl, holing_limit_fps=hbl,
                striking_velocity_fps=inputs.striking_velocity_fps,
                pct_nbl_of_strike=0.0, pct_hbl_of_strike=0.0,
                bracket=ResultBracket(nbl, nbl, hbl, hbl))

    def armor(armor_id: str, **kw) -> Armor:
        return Armor(id=armor_id, nation="US", name=armor_id, type=ArmorType.FACE_HARDENED,
                     years=(1900, 1945), bhn_face=600.0, bhn_back=220.0,
                     pct_elongation=0.2, **kw)

    registry = RegistryBundle(armors={
        "UP": armor("UP", pqf_facehard=PqfBlock(is_sourced=True, value=1.0)),
        "LO": armor("LO", pqf_facehard=PqfBlock(is_sourced=True, value=0.9)),
    })

    unknown = armor("XX", pqf_facehard=PqfBlock(is_sourced=False, pqf_neighbors=[
        PqfNeighbor(id="UP", relationship=PqfNeighborRelationship.UPPER),
        PqfNeighbor(id="LO", relationship=PqfNeighborRelationship.LOWER),
    ]))
    out = compute_shot(Fixed(), _shot(unknown, shell_us_ap_mk8), registry)
    assert isinstance(out, BoundedResult)
    assert (out.nbl_low_fps, out.nbl_high_fps) == (1308.0, 1322.0)
    assert (out.hbl_low_fps, out.hbl_high_fps) == (1155.0, 1281.0)
    assert any("reversed for the HOLING limit" in n for n in out.notes)
    assert not any(n.startswith("The neighbor ordering is reversed for this shot")
                   for n in out.notes)
