"""Range sweeps for the pen-vs-range chart (calc-layer side).

`sweep_range` walks a range table, `sweep_samples` takes ballistics from
anywhere else (the KD estimator), and `nbl_crossings` finds where the
striking-velocity curve meets the limit curve. The chart only draws what
these return.
"""

from __future__ import annotations

import math

import pytest

from alpheidae.ballistics.range_table import (
    LimitCrossing,
    SweepPoint,
    nbl_crossing_gaps,
    nbl_crossings,
    sweep_samples,
)
from alpheidae.calc.kernels import ShotInputs
from alpheidae.calc.m79apclc import M79APCLCKernel, m79apclc_navy_ballistic_limit
from alpheidae.calc.uncertainty import compute_shot
from alpheidae.data.models import (
    Armor,
    ArmorType,
    PqfBlock,
    PqfNeighbor,
    PqfNeighborRelationship,
)
from alpheidae.data.registry import RegistryBundle


def _pt(r: float, vs: float, nbl: float | None) -> SweepPoint:
    return SweepPoint(range_yd=r, vstrike_fps=vs, aof_deg=10.0, nbl_fps=nbl,
                      hbl_fps=None, refused=nbl is None, refusal_reason=None)


def test_single_crossing_is_interpolated_between_samples() -> None:
    # V_strike falls 100 ft/s per 5,000 yd; the limit rises 100: they meet
    # halfway between the 10,000 and 15,000 yd samples.
    pts = [_pt(5000, 2000, 1700), _pt(10000, 1900, 1800), _pt(15000, 1800, 1900),
           _pt(20000, 1700, 2000)]
    assert nbl_crossings(pts) == [LimitCrossing(range_yd=12500.0, penetrates_inside=True)]


def test_every_crossing_is_reported_with_its_direction() -> None:
    """A deck is beaten only by plunging fire: the zone opens at long range.
    A belt-and-deck style double crossing must yield both edges, in order —
    the chart used to report only the first."""
    pts = [_pt(5000, 2000, 1500), _pt(10000, 1800, 1900),      # stops penetrating
           _pt(15000, 1700, 1900), _pt(20000, 1650, 1500)]     # penetrates again
    out = nbl_crossings(pts)
    assert [c.penetrates_inside for c in out] == [True, False]
    assert out[0].range_yd == pytest.approx(5000 + 5000 * 500 / 600)
    assert out[1].range_yd == pytest.approx(15000 + 5000 * 200 / 350)


def test_a_gap_is_never_bridged_and_a_tie_counts_as_penetrating() -> None:
    pts = [_pt(5000, 2000, 1500), _pt(10000, float("nan"), None), _pt(15000, 1500, 1900)]
    assert nbl_crossings(pts) == []
    # VS exactly on the limit penetrates (VS >= NBL), so there is no crossing
    # between a tie and a penetrating sample.
    assert nbl_crossings([_pt(5000, 2000, 1500), _pt(10000, 1800, 1800)]) == []
    assert nbl_crossings([_pt(10000, 1800, 1800), _pt(15000, 1700, 1900)]) == [
        LimitCrossing(range_yd=10000.0, penetrates_inside=True)]


def test_crossing_verdicts_are_the_whole_foot_per_second_ones() -> None:
    """A single calculation says "penetrates" when VS and the limit, each
    taken to the whole ft/sec, satisfy VS >= limit (Result.penetrates_nbl).
    VS 1799.6 against a limit of 1800.4 is therefore a penetration (1800 vs
    1800) although the raw difference is negative; the chart must not put a
    crossing where the calculation tab shows none."""
    assert nbl_crossings([_pt(5000, 2000.0, 1500.0), _pt(10000, 1799.6, 1800.4)]) == []
    # ... and the next sample, clearly below, gives the crossing, kept inside
    # its interval even though the raw differences have the same sign.
    out = nbl_crossings([_pt(10000, 1799.6, 1800.4), _pt(15000, 1700.0, 1900.0)])
    assert len(out) == 1 and out[0].penetrates_inside
    assert 10000.0 <= out[0].range_yd <= 15000.0
    # An exact half rounds UP, as the programs print: 1799.5 -> 1800.
    assert nbl_crossings([_pt(5000, 2000.0, 1500.0), _pt(10000, 1799.5, 1800.0)]) == []


def test_a_change_of_verdict_across_a_gap_is_reported_without_a_range() -> None:
    gap = _pt(10000, float("nan"), None)
    changed = [_pt(5000, 2000, 1500), gap, _pt(15000, 1500, 1900)]
    assert nbl_crossings(changed) == []
    assert nbl_crossing_gaps(changed) == [(5000, 15000, True)]
    # Same verdict on both sides of the gap: nothing to report.
    same = [_pt(5000, 2000, 1500), gap, gap, _pt(20000, 1950, 1900)]
    assert nbl_crossing_gaps(same) == []
    # A gap at either end has no far side.
    assert nbl_crossing_gaps([gap, _pt(5000, 2000, 1500), _pt(10000, 1500, 1900), gap]) == []
    # Without gaps the two functions never both speak for one interval.
    plain = [_pt(5000, 2000, 1500), _pt(10000, 1500, 1900)]
    assert nbl_crossing_gaps(plain) == [] and len(nbl_crossings(plain)) == 1


def _homogeneous(armor_id: str, block: PqfBlock) -> Armor:
    return Armor(id=armor_id, nation="XX", name=armor_id, type=ArmorType.HOMOGENEOUS,
                 years=(1900, 1945), bhn=220.0, pct_elongation=0.25, pqf_m79apclc=block)


def test_sweep_samples_runs_the_kernel_per_sample(shell_us_ap_mk8) -> None:
    armor = _homogeneous("XX_sts", PqfBlock(is_sourced=True, value=1.0))
    kernel = M79APCLCKernel()

    def build(vs: float, aof: float) -> ShotInputs:
        return ShotInputs(
            projectile_diameter_in=16.0, projectile_weight_lb=2700.0,
            projectile_body_weight_lb=None, striking_velocity_fps=vs,
            obliquity_deg=aof, plate_thickness_in=8.0, armor=armor, shell=shell_us_ap_mk8)

    samples = [(10000.0, 2074.0, 5.7, None), (20000.0, 1740.0, 14.92, None),
               (60000.0, float("nan"), float("nan"), "beyond maximum range")]
    pts = sweep_samples(samples, build, lambda inp: compute_shot(kernel, inp, None))
    assert [p.range_yd for p in pts] == [10000.0, 20000.0, 60000.0]
    assert pts[0].nbl_fps == pytest.approx(
        m79apclc_navy_ballistic_limit(8.0, 16.0, 2700.0, 5.7, 1.0, 25.0))
    assert pts[1].nbl_fps == pytest.approx(
        m79apclc_navy_ballistic_limit(8.0, 16.0, 2700.0, 14.92, 1.0, 25.0))
    assert pts[0].hbl_fps is None            # M79APCLC has no holing limit
    assert pts[2].refused and pts[2].refusal_reason == "beyond maximum range"
    assert not pts[0].refused and pts[0].refusal_reason is None


def test_sweep_samples_reports_refusals_and_bounds(shell_us_ap_mk8) -> None:
    good = _homogeneous("XX_good", PqfBlock(is_sourced=True, value=1.0))
    unsourced = _homogeneous("XX_unsourced", PqfBlock(is_sourced=False, pqf_neighbors=[
        PqfNeighbor(id="XX_good", relationship=PqfNeighborRelationship.UPPER)]))
    registry = RegistryBundle(armors={good.id: good, unsourced.id: unsourced})
    kernel = M79APCLCKernel()

    def build_for(armor: Armor):
        def build(vs: float, aof: float) -> ShotInputs:
            return ShotInputs(
                projectile_diameter_in=16.0, projectile_weight_lb=2700.0,
                projectile_body_weight_lb=None, striking_velocity_fps=vs,
                obliquity_deg=aof, plate_thickness_in=8.0, armor=armor,
                shell=shell_us_ap_mk8)
        return build

    def compute(inp: ShotInputs):
        return compute_shot(kernel, inp, registry)

    # A kernel refusal (M79APCLC stops at 80 degrees) is a gap with its reason.
    refused = sweep_samples([(40000.0, 1600.0, 85.0, None)], build_for(good), compute)[0]
    assert refused.refused and refused.nbl_fps is None
    assert "80" in refused.refusal_reason

    # Undocumented plate quality: no value, but the bound that exists.
    bounded = sweep_samples([(20000.0, 1740.0, 14.92, None)], build_for(unsourced), compute)[0]
    assert bounded.refused and bounded.nbl_fps is None
    assert bounded.nbl_low_fps is None
    assert bounded.nbl_high_fps == pytest.approx(
        m79apclc_navy_ballistic_limit(8.0, 16.0, 2700.0, 14.92, 1.0, 25.0))
    assert "undocumented" in bounded.refusal_reason
    assert math.isnan(bounded.vstrike_fps) is False
