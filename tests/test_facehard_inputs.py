"""FACEHARD inputs: the program's prompts and input gates, as ported.

Numbers are covered by the EXE corpus (test_facehard_bulk_parity.py). These
tests pin the INPUT side: which questions FACEHD80 asks for which projectile,
what it refuses, and how the kernel adapter turns a GUI shot into a run.
Each expectation cites the BAS lines it comes from.
"""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from alpheidae.calc.facehard.kernel import (
    FacehardKernel,
    round_striking_velocity,
)
from alpheidae.calc.facehard.nbl_pipeline import (
    FacehardInputs,
    caphd_for,
    compute_facehard_nbl_hbl,
    resolve_nose_coverings,
)
from alpheidae.calc.facehard.projectile_data import get_projectile
from alpheidae.calc.facehard.qb import f32
from alpheidae.calc.kernels import ShotInputs
from alpheidae.calc.result import Applicability


def _inputs(**kw) -> FacehardInputs:
    base = dict(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=30.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
    )
    base.update(kw)
    return FacehardInputs(**base)


# ------------------------------------------------------------- input gates


@pytest.mark.parametrize("field,value,cite", [
    ("plate_thickness_in", 0.0, "FH80SBM2.BAS:309"),
    ("plate_thickness_in", -1.0, "FH80SBM2.BAS:309"),
    ("diameter_in", 0.0, "FH80SBM2.BAS:329"),
    ("weight_lb", 0.0, "FH80SBM2.BAS:342"),
    ("striking_velocity_fps", 0.0, "FH80MAIN.BAS:421-427"),
    ("striking_velocity_fps", 4001.0, "FH80MAIN.BAS:421-427"),
    ("striking_velocity_fps", 1740.5, "FH80MAIN.BAS:421-427"),
    ("obliquity_deg", -5.0, "FH80SBM1.BAS:1023"),
    ("backing_wood_in", -50.0, "FH80SBM1.BAS:527"),
])
def test_inputs_facehd80_would_refuse_raise(field: str, value: float, cite: str) -> None:
    with pytest.raises(ValueError, match=cite.replace(".", r"\.")):
        compute_facehard_nbl_hbl(_inputs(**{field: value}))


@pytest.mark.parametrize("wb", [1349.0, 2700.5])
def test_body_weight_must_lie_between_half_and_total(wb: float) -> None:
    """IF ((WB < (WT / 2)) OR (WB > WT)) THEN GOTO BODYWT (FH80SBM2.BAS:366)."""
    with pytest.raises(ValueError, match=r"FH80SBM2\.BAS:366"):
        compute_facehard_nbl_hbl(_inputs(body_weight_lb=wb))


def test_backing_metal_type_and_plate_count_are_not_clamped() -> None:
    with pytest.raises(ValueError, match="backing metal type"):
        compute_facehard_nbl_hbl(_inputs(backing_metal_total_in=1.0, backing_metal_type=6))
    with pytest.raises(ValueError, match="backing plates"):
        compute_facehard_nbl_hbl(_inputs(backing_metal_total_in=1.0, backing_num_plates=0))
    # Without metal backing the two are not asked for at all (FH80MAIN.BAS:245).
    compute_facehard_nbl_hbl(_inputs(backing_metal_type=99, backing_num_plates=0))


def test_maximum_obliquity_is_75_or_80_on_thin_plate() -> None:
    """MAXOB = 75!: TPCAL = TP / D: IF (TPCAL < THIN) THEN MAXOB = 80!
    (FH80MAIN.BAS:434). 12 in vs a 16 in shell is thick (TPCAL .75); 2 in vs
    an 8 in shell is thin (TPCAL .25 < THIN .35)."""
    thick = compute_facehard_nbl_hbl(_inputs(obliquity_deg=75.0))
    assert thick.intermediates["MAXOB"] == 75.0
    with pytest.raises(ValueError, match="0 to 75"):
        compute_facehard_nbl_hbl(_inputs(obliquity_deg=75.5))

    thin = dict(plate_thickness_in=2.0, diameter_in=8.0, weight_lb=260.0,
                body_weight_lb=250.0, projectile_index=12, striking_velocity_fps=2500.0)
    out = compute_facehard_nbl_hbl(_inputs(obliquity_deg=80.0, **thin))
    assert out.intermediates["MAXOB"] == 80.0
    with pytest.raises(ValueError, match="0 to 80"):
        compute_facehard_nbl_hbl(_inputs(obliquity_deg=80.5, **thin))


def test_above_70_degrees_only_a_shattered_projectile_gets_through() -> None:
    """MO = 100 above 70 degrees (FH80SBM1.BAS:1305-1306) puts the unshattered
    rows far beyond 4000 ft/sec — FACEHD80 prints them as '>4000' — while the
    shatter rows stay finite. (EXE: N2 = 971, N3 = 849, H2 = 970, H3 = 848.)"""
    out = compute_facehard_nbl_hbl(_inputs(
        plate_thickness_in=2.0, diameter_in=8.0, weight_lb=260.0, body_weight_lb=250.0,
        projectile_index=12, striking_velocity_fps=2500.0, obliquity_deg=72.0))
    im = out.intermediates
    assert im["VLTRU"] > 4000 and im["VLND"] > 4000
    assert (im["VLSHAT"], im["VLSHATMAX"], im["VHSHAT"], im["VHSHATMAX"]) == (
        971.0, 849.0, 970.0, 848.0)
    assert out.markers["N2"] == "-!#-" and out.markers["H2"] == "-!#-"


# ------------------------------------------------------------ body weight


def test_body_weight_may_be_unknown_for_a_hard_capped_shell() -> None:
    """A hard-capped projectile's limits do not depend on WB: it enters only
    SOFTQPMAX (soft caps and hoods) and the WT = WB test."""
    with_wb = compute_facehard_nbl_hbl(_inputs(body_weight_lb=2000.0))
    another = compute_facehard_nbl_hbl(_inputs(body_weight_lb=2400.0))
    without = compute_facehard_nbl_hbl(_inputs(body_weight_lb=None))
    rows = ("VLTRU", "VLSHAT", "VLSHATMAX", "VLND", "VHTRU", "VHSHAT", "VHSHATMAX", "VHND",
            "VLMT", "VHOL")
    for key in rows:
        assert with_wb.intermediates[key] == another.intermediates[key] == \
            without.intermediates[key], key
    assert math.isnan(without.intermediates["SOFTQPMAX"])


def test_body_weight_is_required_for_a_soft_cap_or_hood() -> None:
    """SOFTQPMAX = f(WT, WB) (FH80SBM2.BAS:370) sets the quality of a soft-
    capped or hooded shell. Without WB the old port silently used WB = WT,
    i.e. a cap that weighs nothing (SOFTQPMAX = 1): 8-in soft-capped shell vs
    4 in of plate came out 6 % low (862 instead of 915 ft/sec)."""
    soft = dict(armor=19, nation=6, projectile_index=6, plate_thickness_in=4.0,
                diameter_in=8.0, weight_lb=277.4, obliquity_deg=10.0)
    assert abs(get_projectile(6, 6).apcap) == 1
    with pytest.raises(ValueError, match="soft AP cap or hood"):
        compute_facehard_nbl_hbl(_inputs(body_weight_lb=None, **soft))
    out = compute_facehard_nbl_hbl(_inputs(body_weight_lb=249.7, **soft))
    assert out.intermediates["VLTRU"] == 915.0


def test_softqpmax_uses_the_weight_as_fired() -> None:
    """A windscreen lost before impact lowers the impact weight (DEN) but not
    SOFTQPMAX, which is fixed from the weights as typed (FH80SBM2.BAS:370).
    EXE: US 8, 14 in, 1500 / 1100 lb, 50 lb windscreen removed, plate 19,
    10 in, 10 degrees -> N1 = 1434, N2 = 1924."""
    out = compute_facehard_nbl_hbl(_inputs(
        armor=19, projectile_index=8, plate_thickness_in=10.0, diameter_in=14.0,
        weight_lb=1500.0, body_weight_lb=1100.0, obliquity_deg=10.0,
        windscreen_removed=True, windscreen_weight_lb=50.0))
    assert out.intermediates["WT_IMPACT"] == 1450.0
    assert (out.intermediates["VLTRU"], out.intermediates["VLSHAT"]) == (1434.0, 1924.0)
    # 1 - (1.1 x 400/1500 - .0268) = .73347, to three decimals (by hand).
    assert out.intermediates["SOFTQPMAX"] == pytest.approx(0.733, abs=1e-7)


# -------------------------------------------------------- nose coverings


def test_caphd_classes() -> None:
    """FH80SBM2.BAS:344-353."""
    assert [caphd_for(6, p) for p in (7, 8, 9, 10)] == [0, 2, 2, 1]
    assert caphd_for(1, 20) == 0 and caphd_for(2, 10) == 0


@pytest.mark.parametrize("apcap,caphd,expected", [
    (2, 0, ("cap_removed", "windscreen_removed")),     # hard-capped: MAIN:317, 364
    (1, 0, ("cap_removed", "windscreen_removed")),     # soft-capped
    (-1, 0, ("cap_removed", "windscreen_removed")),    # hooded: MAIN:360, 364
    (0, 0, ("cap_removed", "windscreen_removed")),     # uncapped with windscreen
    (2, 2, ("cap_removed", "caphd_removed")),          # Japanese capped Type 91
    (2, 1, ("caphd_removed",)),                        # uncapped Type 91 w/ cap head
])
def test_which_questions_facehd80_asks(apcap: int, caphd: int, expected: tuple) -> None:
    nose = resolve_nose_coverings(apcap, caphd, 1000.0, 800.0)
    assert nose.asked == expected
    assert (nose.weight_lb, nose.hard, nose.caphdrmv, nose.capgone) == (1000.0, apcap, 0, False)


def test_no_question_when_body_weight_equals_total() -> None:
    """IF (WT = WB) THEN ... HARD = 0: GOTO CAPGONE (FH80MAIN.BAS:300-304)."""
    nose = resolve_nose_coverings(2, 0, 1000.0, 1000.0, cap_removed=True, windscreen_removed=True)
    assert nose.asked == () and nose.hard == 0 and nose.capgone


def test_cap_removed_sets_weight_to_body_weight() -> None:
    nose = resolve_nose_coverings(2, 0, 1000.0, 800.0, cap_removed=True)
    assert (nose.weight_lb, nose.hard, nose.capgone) == (800.0, 0, True)
    assert nose.asked == ("cap_removed",)          # the windscreen is not asked about


def test_windscreen_weight_rules() -> None:
    """IF ((WWT < 0) OR (WWT > (WT - WB)) OR ((APCAP <> 0) AND (WWT = (WT - WB))))
    (FH80MAIN.BAS:375-383): a capped or hooded shell cannot lose its whole
    nose-covering weight as windscreen; an uncapped one can."""
    ok = resolve_nose_coverings(2, 0, 1000.0, 800.0, windscreen_removed=True,
                                windscreen_weight_lb=50.0)
    assert (ok.weight_lb, ok.hard, ok.capgone) == (950.0, 2, False)
    with pytest.raises(ValueError, match="windscreen weight"):
        resolve_nose_coverings(2, 0, 1000.0, 800.0, windscreen_removed=True,
                               windscreen_weight_lb=200.0)
    with pytest.raises(ValueError, match="windscreen weight"):
        resolve_nose_coverings(2, 0, 1000.0, 800.0, windscreen_removed=True,
                               windscreen_weight_lb=250.0)
    bare = resolve_nose_coverings(0, 0, 1000.0, 800.0, windscreen_removed=True,
                                  windscreen_weight_lb=200.0)
    assert (bare.weight_lb, bare.hard, bare.capgone) == (800.0, 0, True)


def test_japanese_cap_head_questions() -> None:
    """Capped Type 91 (CAPHD 2): weight of windscreen + cap head is asked,
    0 <= WCHWT < WT - WB (FH80MAIN.BAS:345-352). Uncapped Type 91 (CAPHD 1):
    WT = WB (MAIN:336)."""
    capped = resolve_nose_coverings(2, 2, 1485.0, 1250.0, caphd_removed=True,
                                    caphd_windscreen_weight_lb=60.0)
    assert (capped.weight_lb, capped.hard, capped.caphdrmv) == (1425.0, 2, 1)
    with pytest.raises(ValueError, match="cap head weight"):
        resolve_nose_coverings(2, 2, 1485.0, 1250.0, caphd_removed=True,
                               caphd_windscreen_weight_lb=235.0)
    uncapped = resolve_nose_coverings(2, 1, 277.5, 210.0, caphd_removed=True)
    assert (uncapped.weight_lb, uncapped.hard, uncapped.capgone) == (210.0, 0, True)


def test_type91_uncapped_cap_head_removed_swaps_parameters() -> None:
    """The flag used to be ignored for Japan 10 unless the caller also passed
    body = total weight. EXE: plate 16, 6 in, 8 in shell 277.5 / 210 lb,
    20 degrees -> N1..N4 = 1445, 2014, 1666, 1269 with the cap head removed
    (1270, 1667, 1592, 1212 with it in place)."""
    base = dict(armor=16, nation=6, projectile_index=10, plate_thickness_in=6.0,
                diameter_in=8.0, weight_lb=277.5, body_weight_lb=210.0, obliquity_deg=20.0)
    removed = compute_facehard_nbl_hbl(_inputs(caphd_removed=True, **base))
    im = removed.intermediates
    assert (im["VLTRU"], im["VLSHAT"], im["VLSHATMAX"], im["VLND"]) == (
        1445.0, 2014.0, 1666.0, 1269.0)
    assert im["HARD"] == 0.0 and removed.projectile.braak == 2
    intact = compute_facehard_nbl_hbl(_inputs(**base))
    assert intact.intermediates["VLTRU"] == 1270.0


def test_a_covering_cannot_be_declared_removed_without_a_body_weight() -> None:
    with pytest.raises(ValueError, match="no body weight"):
        compute_facehard_nbl_hbl(_inputs(body_weight_lb=None, cap_removed=True))


def test_an_answer_to_a_question_not_asked_is_ignored_and_reported() -> None:
    out = compute_facehard_nbl_hbl(_inputs(caphd_removed=True))     # US shell: no cap head
    assert out.intermediates["CAPHDRMV"] == 0.0
    assert any("caphd_removed=True ignored" in line for line in out.audit)
    assert out.vlmt_nbl_fps == compute_facehard_nbl_hbl(_inputs()).vlmt_nbl_fps


# ------------------------------------------------- zone of mixed results


def test_zone_of_mixed_results_answer() -> None:
    """15 < OB <= 20 with a soft cap or hood: "Do you wish the projectile's
    SOFT AP cap or HOOD to work?" (FH80MAIN.BAS:536-545). EXE, answer N:
    N2 = N3 = 1553, H2 = H3 = 1414; answer Y: 1461 / 1330."""
    base = dict(projectile_index=9, plate_thickness_in=10.0, diameter_in=14.0,
                weight_lb=1400.0, body_weight_lb=1300.0, obliquity_deg=18.0,
                striking_velocity_fps=1800.0)
    works = compute_facehard_nbl_hbl(_inputs(**base))
    fails = compute_facehard_nbl_hbl(_inputs(softcap_works_in_zomr=False, **base))
    assert works.intermediates["ZOMR_ASKED"] == fails.intermediates["ZOMR_ASKED"] == 1.0
    assert (works.intermediates["VLSHAT"], works.intermediates["VHSHAT"]) == (1461.0, 1330.0)
    assert (fails.intermediates["VLSHAT"], fails.intermediates["VHSHAT"]) == (1553.0, 1414.0)
    outside = compute_facehard_nbl_hbl(_inputs(**{**base, "obliquity_deg": 25.0}))
    assert outside.intermediates["ZOMR_ASKED"] == 0.0


# ---------------------------------------------------------- CHANGEARMOR


def test_ub_override_is_truncated_and_rederives_thin_chill() -> None:
    """NEWVALUE = INT(NEWVALUE) (FH80SBM1.BAS:1366);
    IF (UB > 75) THEN THNCHL = 1 ELSE THNCHL = 0 (FH80MAIN.BAS:1765)."""
    out = compute_facehard_nbl_hbl(_inputs(user_ub_override=80.9))
    assert out.armor_params.ub == 80.0 and out.armor_params.thnchl == 1
    out = compute_facehard_nbl_hbl(_inputs(user_ub_override=75.9))
    assert out.armor_params.ub == 75.0 and out.armor_params.thnchl == 0
    explicit = compute_facehard_nbl_hbl(_inputs(user_ub_override=80.0, user_thnchl_override=0))
    assert explicit.armor_params.thnchl == 0


@pytest.mark.parametrize("kw,match", [
    (dict(user_ub_override=0.5), "UB override"),
    (dict(user_ub_override=101.0), "UB override"),
    (dict(user_q_override=0.05), "Q override"),
    (dict(user_qdam_override=1.2), "QDAM"),            # above Q = 1
    (dict(user_q_override=0.8), "QDAM"),               # Q lowered below QDAM
    (dict(user_cartwl_override=3), "CARTWL"),
    (dict(user_cmpnd_override=2), "CMPND"),
    (dict(user_thkthn_override=-1), "THKTHN"),
])
def test_override_values_facehd80_rejects(kw: dict, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        compute_facehard_nbl_hbl(_inputs(**kw))


def test_lowering_q_with_a_new_qdam_is_accepted() -> None:
    out = compute_facehard_nbl_hbl(_inputs(user_q_override=0.8, user_qdam_override=0.7))
    assert out.armor_params.q == pytest.approx(0.8, abs=1e-7)
    assert out.armor_params.qdam == pytest.approx(0.7, abs=1e-7)
    assert out.intermediates["TP"] == pytest.approx(9.6, abs=1e-6)   # 12 in x Q


# ------------------------------------------------------- kernel adapter


def _shot(armor, shell, **kw) -> ShotInputs:
    base = dict(
        projectile_diameter_in=16.0, projectile_weight_lb=2700.0,
        projectile_body_weight_lb=2000.0, striking_velocity_fps=1740.0,
        obliquity_deg=15.0, plate_thickness_in=12.0, armor=armor, shell=shell,
    )
    base.update(kw)
    return ShotInputs(**base)


@pytest.fixture
def iowa(armor_us_class_a_wwii, shell_us_ap_mk8):
    armor = armor_us_class_a_wwii.model_copy(update={"fh80_armor_index": 20})
    shell = shell_us_ap_mk8.model_copy(
        update={"fh80_nation_index": 1, "fh80_projectile_index": 20})
    return armor, shell


def test_round_striking_velocity_is_int_vs_plus_half() -> None:
    assert [round_striking_velocity(v) for v in (1739.49, 1739.5, 1740.0, 0.4)] == [
        1739, 1740, 1740, 0]


def test_kernel_takes_classes_from_the_records_and_rounds_vs(iowa) -> None:
    armor, shell = iowa
    res = FacehardKernel().compute(_shot(armor, shell, striking_velocity_fps=1739.98))
    assert res.applicability.level is Applicability.OK
    assert (res.naval_limit_fps, res.holing_limit_fps) == (1086.0, 988.0)
    assert res.striking_velocity_fps == 1739.98
    assert "entered as 1740" in res.notes[0]
    assert res.penetrates_nbl and res.models_holing_limit
    assert res.bracket.nbl_low_fps < 1086.0 < res.bracket.nbl_high_fps
    assert res.bracket.incomplete_reason == ""


def test_explicit_classes_override_the_records(iowa) -> None:
    armor, shell = iowa
    # US 18 = "6-in Mk 35-1-8 and 16-in Mk 8-1-5 (to 1944)": the earlier Mods.
    early = FacehardKernel(projectile_index=18).compute(_shot(armor, shell))
    late = FacehardKernel().compute(_shot(armor, shell))
    assert early.naval_limit_fps != late.naval_limit_fps


def test_kernel_refuses_without_a_projectile_class(iowa, shell_us_ap_mk8) -> None:
    armor, _ = iowa
    res = FacehardKernel().compute(_shot(armor, shell_us_ap_mk8))   # no fh80 indices
    assert res.is_refused
    assert "refusing rather than guessing" in res.applicability.message
    assert "projectile" in res.applicability.message


@pytest.mark.parametrize("kw,needle", [
    (dict(obliquity_deg=78.0), "0 to 75 degrees"),
    (dict(striking_velocity_fps=4500.0), "1 to 4000"),
    (dict(striking_velocity_fps=0.2), "1 to 4000"),
    (dict(projectile_diameter_in=0.0), "diameter"),
    (dict(plate_thickness_in=0.0), "thickness"),
    (dict(projectile_body_weight_lb=100.0), "body weight"),
])
def test_kernel_returns_refusal_frames_not_exceptions(iowa, kw: dict, needle: str) -> None:
    armor, shell = iowa
    res = FacehardKernel().compute(_shot(armor, shell, **kw))
    assert res.is_refused and math.isnan(res.naval_limit_fps)
    assert needle in res.applicability.message


def test_an_index_outside_okuns_tables_is_a_refusal(iowa) -> None:
    armor, shell = iowa
    res = FacehardKernel(projectile_index=99).compute(_shot(armor, shell))
    assert res.is_refused


def test_bracket_is_incomplete_next_to_the_obliquity_limit(iowa) -> None:
    armor, shell = iowa
    res = FacehardKernel().compute(_shot(armor, shell, obliquity_deg=74.0))
    assert not res.is_refused
    assert "76.5" in res.bracket.incomplete_reason
    assert any("INCOMPLETE" in n for n in res.notes)


def test_compute_shot_gives_limits_markers_and_damage(iowa) -> None:
    armor, shell = iowa
    shot = FacehardKernel().compute_shot(_shot(armor, shell))
    assert shot.damage_unavailable is None
    assert shot.limits.markers == shot.damage.limit_markers
    assert shot.damage.limit_markers["N4"] == "-!#-" and shot.damage.limit_markers["H4"] == "-!#-"
    assert (shot.damage.pentyp, shot.damage.vr_fps) == (6, 1137.0)


def test_compute_shot_withholds_damage_without_a_body_weight(iowa) -> None:
    """KETOTAL = .5 * WB * VS ^ 2 (FH80MAIN.BAS:1471): every post-impact
    velocity comes from WB. The old GUI substituted the total weight, which
    moved the Iowa remaining velocity from 1137 to 1184 ft/sec unannounced."""
    armor, shell = iowa
    shot = FacehardKernel().compute_shot(_shot(armor, shell, projectile_body_weight_lb=None))
    assert shot.result.naval_limit_fps == 1086.0          # limits unaffected
    assert shot.damage is None
    assert "BODY weight" in shot.damage_unavailable


def test_compute_shot_reports_facehd80s_own_run_time_stop(iowa) -> None:
    """Compound plate, US 6, VS 715: the original program stops with
    'Illegal function call'. The limits are still shown; the damage results
    carry that message instead of numbers FACEHD80 never produced."""
    armor, shell = iowa
    shot = FacehardKernel(1, 6, 2).compute_shot(_shot(
        armor, shell, projectile_diameter_in=12.0, projectile_weight_lb=870.0,
        projectile_body_weight_lb=800.0, striking_velocity_fps=715.0,
        obliquity_deg=30.0, plate_thickness_in=6.0))
    assert (shot.result.naval_limit_fps, shot.result.holing_limit_fps) == (711.0, 697.0)
    assert shot.damage is None
    assert "Illegal function call" in shot.damage_unavailable


def test_with_neighbor_quality_swaps_the_whole_armor_class(iowa) -> None:
    armor, shell = iowa
    vh = armor.model_copy(update={"id": "XX_VH", "fh80_armor_index": 16})
    kernel, inputs = FacehardKernel().with_neighbor_quality(_shot(armor, shell), vh)
    assert inputs.armor is vh
    direct = FacehardKernel(1, 20, 16).compute(replace(_shot(armor, shell), armor=vh))
    assert kernel.compute(inputs).naval_limit_fps == direct.naval_limit_fps
    no_index = armor.model_copy(update={"id": "XX_none", "fh80_armor_index": None})
    assert "no FACEHARD armor index" in FacehardKernel().with_neighbor_quality(
        _shot(armor, shell), no_index)


# ------------------------------------------- numbers no FACEHD80 prompt can give

_NAN = float("nan")
_INF = float("inf")


@pytest.mark.parametrize("field", [
    "plate_thickness_in", "diameter_in", "weight_lb", "body_weight_lb", "obliquity_deg",
    "striking_velocity_fps", "caphd_windscreen_weight_lb", "windscreen_weight_lb",
    "backing_wood_in", "backing_cement_in", "backing_metal_total_in",
    "user_ub_override", "user_q_override", "user_qdam_override",
])
@pytest.mark.parametrize("value", [_NAN, _INF, -_INF])
def test_a_not_a_number_or_infinite_input_is_refused(field: str, value: float) -> None:
    """Every comparison with a NaN is false, so it passes `x < 0` and
    `x > 0` gates alike: a NaN metal-backing thickness used to be computed
    as "no backing", and a NaN body weight got past the WT/2..WT test."""
    with pytest.raises(ValueError, match=f"{field} must be a finite number"):
        compute_facehard_nbl_hbl(_inputs(**{field: value}))


@pytest.mark.parametrize("vs", [_NAN, _INF, -_INF])
def test_kernel_refuses_a_non_finite_striking_velocity(iowa, vs: float) -> None:
    armor, shell = iowa
    res = FacehardKernel().compute(_shot(armor, shell, striking_velocity_fps=vs))
    assert res.is_refused and "1 to 4000" in res.applicability.message
    assert res.penetrates_nbl is False and res.penetrates_hbl is False


# ---------------------------------------- QuickBASIC arithmetic, as the EXE does it


def test_division_by_zero_and_what_follows_it() -> None:
    """EXE-observed (qb.py): x / 0 does not stop FACEHD80 - the quotient is
    infinite, 0 / 0 is not a number - and the program stops when the value
    is next raised with `^`: "Overflow" for an infinity, "Illegal function
    call" for a not-a-number."""
    from alpheidae.calc.facehard.qb import BasicRuntimeError, qb_div, qb_pow, qb_sqr

    assert qb_div(1500.0, 0.0, "x") == _INF
    assert qb_div(-3.0, 0.0, "x") == -_INF
    assert math.isnan(qb_div(0.0, 0.0, "x"))
    assert qb_div(6.0, 3.0, "x") == 2.0
    with pytest.raises(BasicRuntimeError) as overflow:
        qb_pow(qb_div(1500.0, 0.0, "x"), 2, "FH80SBM1.BAS:767")
    assert overflow.value.kind == "Overflow"
    with pytest.raises(BasicRuntimeError) as illegal:
        qb_pow(qb_sqr(-1.0), 2, "FH80MAIN.BAS:1484")
    assert illegal.value.kind == "Illegal function call"
    assert qb_pow(3.0, 2, "x") == 9.0


def test_single_precision_store() -> None:
    from alpheidae.calc.facehard.qb import BasicRuntimeError

    assert f32(0.1) == 0.10000000149011612
    assert f32(_INF) == _INF and math.isnan(f32(_NAN))
    with pytest.raises(BasicRuntimeError) as too_big:
        f32(1e39)                       # larger than any SINGLE
    assert too_big.value.kind == "Overflow"


def test_a_limit_of_zero_feet_per_second() -> None:
    """Plates of a few thousandths of an inch, where FACEHD80's limits
    truncate to 0 ft/sec. Both cases are in the stored corpus
    (bulk/review_thin) with what the EXE did:

      armor 5, US 3 (PLIM < .85), .001 in, OB 10: FH80SBM2.BAS:544 computes
        0 x (VLTRUWK / 0) and the EXE prints "H1> ... =-1.#IND ft/sec"
        -> the port stops with BasicNotANumber;
      armor 20, US 20, .0005 in, OB 30: the limits page would be zeros, but
        DEFLECCALC divides VS by the zero limit and squares it
        -> "Overflow", from the port's damage chain as from the EXE.
    """
    from alpheidae.calc.facehard.armor_info import FH80ArmorIndex
    from alpheidae.calc.facehard.damage import DamageInputs, compute_facehard_damage
    from alpheidae.calc.facehard.qb import BasicNotANumber, BasicRuntimeError

    with pytest.raises(BasicNotANumber, match=r"-1\.#IND"):
        compute_facehard_nbl_hbl(_inputs(
            armor=5, projectile_index=3, plate_thickness_in=0.001,
            obliquity_deg=10.0, striking_velocity_fps=1500.0))

    thin = _inputs(plate_thickness_in=0.0005, obliquity_deg=30.0, striking_velocity_fps=1.0)
    limits = compute_facehard_nbl_hbl(thin)
    assert limits.vlmt_nbl_fps == 0.0 and limits.vhol_hbl_fps == 0.0
    with pytest.raises(BasicRuntimeError) as stop:
        compute_facehard_damage(limits.intermediates, DamageInputs(
            vs_fps=1.0, ob_deg=30.0, plate_thickness_in=0.0005, diameter_in=16.0,
            body_weight_lb=2000.0, armor=limits.armor_params,
            armor_idx=int(FH80ArmorIndex(20)), proj=limits.projectile),
            markers=limits.markers)
    assert stop.value.kind == "Overflow"


def test_kernel_refuses_both_zero_limit_cases(iowa) -> None:
    armor, shell = iowa
    for kernel, thickness in ((FacehardKernel(), 0.0005),
                              (FacehardKernel(nation_index=1, projectile_index=3,
                                              armor_index=5), 0.001)):
        res = kernel.compute(_shot(armor, shell, plate_thickness_in=thickness,
                                   obliquity_deg=10.0, striking_velocity_fps=1500.0))
        assert res.is_refused
        assert "0 ft/sec" in res.applicability.message or "-1.#IND" in res.applicability.message


def test_the_ports_own_sanity_checks_are_errors_not_zeros() -> None:
    """Two checks have no BAS counterpart and cannot fire with FACEHD80's
    tables. Should a broken table ever reach them they raise; they used to
    return four zero limits, or a ValueError that reads as "FACEHD80
    re-prompts"."""
    from alpheidae.calc.facehard.nbl_pipeline import compute_shatter_velocities

    with pytest.raises(ArithmeticError, match="cannot produce"):
        compute_shatter_velocities(12.0, 1.2, 1.0, 1.3, 0.0, 0.5, 0.1)
