"""Tests for the classical penetration kernels: De Marre, USN Empirical, Krupp.

These three are literature formulas, not BAS ports. The tests pin (a) the
formula as written in Docs/naval_penetration_data.md §1.3, evaluated here
with separately typed arithmetic, (b) each kernel's validity envelope and its
refusal behaviour — a refusal is a NaN result frame, never an exception and
never a number — and (c) for Krupp, that every table key names a shell and an
armor that actually exist in data/.
"""

from __future__ import annotations

import math

import pytest

from alpheidae.calc.de_marre import DeMarreKernel, de_marre_v_nbl
from alpheidae.calc.kernels import ShotInputs
from alpheidae.calc.krupp_allpurpose import (
    KRUPP_C_TABLE,
    KRUPP_C_UNMAPPED_ROWS,
    KruppAllPurposeKernel,
    PlateState,
    krupp_v_nbl,
    lookup_krupp_C,
)
from alpheidae.calc.result import Applicability
from alpheidae.calc.uncertainty import compute_shot
from alpheidae.calc.usn_empirical import UsnEmpiricalKernel, usn_empirical_v_nbl
from alpheidae.data.loader import load_all
from alpheidae.data.models import (
    Armor,
    ArmorType,
    PqfBlock,
    PqfNeighbor,
    PqfNeighborRelationship,
    ShellType,
)


def _shot(armor, shell, *, ob: float = 0.0, t: float = 12.0, d: float = 16.0,
          w: float = 2700.0, vs: float = 2000.0) -> ShotInputs:
    return ShotInputs(
        projectile_diameter_in=d,
        projectile_weight_lb=w,
        projectile_body_weight_lb=None,
        striking_velocity_fps=vs,
        obliquity_deg=ob,
        plate_thickness_in=t,
        armor=armor,
        shell=shell,
    )


@pytest.fixture
def armor_unsourced_homogeneous() -> Armor:
    return Armor(
        id="RU_legacy_homog_unsourced",
        nation="RU",
        name="Russian/Soviet legacy homogeneous (PQF undocumented)",
        type=ArmorType.HOMOGENEOUS,
        years=(1907, 1945),
        bhn=220.0,
        pct_elongation=0.20,
        pqf_m79apclc=PqfBlock(
            is_sourced=False,
            pqf_neighbors=[
                PqfNeighbor(id="US_STS_ClassB_WWII",
                            relationship=PqfNeighborRelationship.UPPER),
            ],
        ),
    )


def _all_kernels():
    return [DeMarreKernel(), UsnEmpiricalKernel(), KruppAllPurposeKernel()]


# ----- De Marre -----------------------------------------------------------------


def test_de_marre_round_trip_at_normal_obliquity() -> None:
    """Solve V from T,D,W,C,Ob then plug back into the formula and recover T."""
    D, W, C, Ob = 16.0, 2700.0, 1.21, 0.0
    T = 12.0
    v = de_marre_v_nbl(T, D, W, Ob, C)
    # Formula: T/D = 0.00005021 · D^0.07144 · [(W/D³)·(V/C)²·cos³(Ob)]^0.71429
    w_d3 = W / D**3
    inner = (w_d3 * (v / C) ** 2 * math.cos(math.radians(Ob)) ** 3) ** 0.71429
    t_recovered = D * 0.00005021 * D ** 0.07144 * inner
    assert abs(t_recovered - T) < 1e-6


@pytest.mark.parametrize("ob", [0.0, 10.0, 20.0, 30.0])
def test_de_marre_round_trip_at_obliquity(ob: float) -> None:
    D, W, C, T = 14.0, 1500.0, 1.21, 7.0
    v = de_marre_v_nbl(T, D, W, ob, C)
    inner = ((W / D**3) * (v / C) ** 2 * math.cos(math.radians(ob)) ** 3) ** 0.71429
    assert abs(D * 0.00005021 * D ** 0.07144 * inner - T) < 1e-6


def test_de_marre_obliquity_increases_v_required() -> None:
    """Higher obliquity → higher V required for same T."""
    D, W, C = 12.0, 1500.0, 1.21
    T = 8.0
    v0 = de_marre_v_nbl(T, D, W, 0.0, C)
    v20 = de_marre_v_nbl(T, D, W, 20.0, C)
    assert v20 > v0
    # The formula's obliquity law is V ∝ cos(Ob)^-1.5.
    assert v20 / v0 == pytest.approx(math.cos(math.radians(20.0)) ** -1.5, rel=1e-12)


def test_de_marre_kernel_refuses_high_obliquity(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """Outside the Ob ≤ 30° envelope the kernel gives no number at all."""
    res = DeMarreKernel().compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, ob=40.0))
    assert res.applicability.level is Applicability.REFUSE
    assert math.isnan(res.naval_limit_fps)
    assert res.is_refused


def test_de_marre_refuses_face_hardened_without_a_coefficient(
    armor_us_class_a_wwii, shell_us_ap_mk8,
) -> None:
    """The reference gives De Marre C only for homogeneous Cr-Ni steel. The
    kernel used to substitute C = 1.50 for every face-hardened plate ("rough"),
    which ran 28-45 % above FACEHARD; it now refuses."""
    res = DeMarreKernel().compute(_shot(armor_us_class_a_wwii, shell_us_ap_mk8, ob=10.0))
    assert res.applicability.level is Applicability.REFUSE
    assert "face-hardened" in res.applicability.message
    assert math.isnan(res.naval_limit_fps)


def test_de_marre_face_hardened_with_explicit_coefficient(
    armor_us_class_a_wwii, shell_us_ap_mk8,
) -> None:
    res = DeMarreKernel(C_override=1.4).compute(
        _shot(armor_us_class_a_wwii, shell_us_ap_mk8, ob=10.0))
    assert res.applicability.level is Applicability.WARN
    assert res.intermediates["C_de_marre"] == 1.4
    assert res.naval_limit_fps == pytest.approx(
        de_marre_v_nbl(12.0, 16.0, 2700.0, 10.0, 1.4))


def test_de_marre_default_coefficient_for_homogeneous(
    armor_us_sts_b_wwii, shell_us_ap_mk8,
) -> None:
    """C = 1.21 (reference §1.3) is used for homogeneous armor. For 16 in of
    STS and the 16-in 2,700-lb shell at normal impact that is about 1,326 fps,
    worked here step by step."""
    res = DeMarreKernel().compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, t=16.0))
    assert res.intermediates["C_de_marre"] == 1.21
    t_over_d = 16.0 / 16.0
    bracket = (t_over_d / (0.00005021 * 16.0 ** 0.07144)) ** (1.0 / 0.71429)
    expected = 1.21 * math.sqrt(bracket / (2700.0 / 16.0 ** 3))
    assert res.naval_limit_fps == pytest.approx(expected, rel=1e-12)
    assert res.naval_limit_fps == pytest.approx(1325.86, abs=0.01)
    # T/D = 1.0 is outside the stated 0.1-0.75 envelope → warned, not refused.
    assert res.applicability.level is Applicability.WARN


def test_de_marre_bracket_spans_the_central_value(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    res = DeMarreKernel().compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, ob=15.0, t=10.0))
    assert res.bracket.nbl_low_fps < res.naval_limit_fps < res.bracket.nbl_high_fps
    assert res.bracket.nbl_low_fps == pytest.approx(de_marre_v_nbl(10.0, 16.0, 2700.0, 12.5, 1.21))
    assert res.bracket.nbl_high_fps == pytest.approx(de_marre_v_nbl(10.0, 16.0, 2700.0, 17.5, 1.21))


# ----- No holing limit from single-limit formulas -------------------------------


def test_single_limit_formulas_do_not_report_a_holing_limit(
    armor_us_sts_b_wwii, armor_de_kc_na, shell_us_ap_mk8, shell_de_38cm_apc,
) -> None:
    """None of the three formulas has a holing limit. Earlier versions reported
    0.92 × NBL "per Okun convention" (De Marre, Krupp) or HBL = NBL (USN);
    neither has a source, and the 0.92 drove a "PARTIAL (holes plate)" verdict."""
    results = [
        DeMarreKernel().compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, ob=10.0)),
        UsnEmpiricalKernel().compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, ob=10.0)),
        KruppAllPurposeKernel().compute(
            _shot(armor_de_kc_na, shell_de_38cm_apc, d=14.96, w=1764.0, t=14.0)),
    ]
    for res in results:
        assert math.isfinite(res.naval_limit_fps)
        assert math.isnan(res.holing_limit_fps)
        assert math.isnan(res.pct_hbl_of_strike)
        assert math.isnan(res.bracket.hbl_low_fps) and math.isnan(res.bracket.hbl_high_fps)
        assert res.models_holing_limit is False
        assert res.penetrates_hbl is False
        assert any("holing limit" in n for n in res.notes)


# ----- Refusals are frames, not exceptions --------------------------------------


@pytest.mark.parametrize("ob", [90.0, 90.0000001, 95.0, 120.0])
def test_grazing_or_unreachable_face_is_refused_not_raised(
    armor_us_sts_b_wwii, armor_de_kc_na, shell_us_ap_mk8, shell_de_38cm_apc, ob: float,
) -> None:
    """Obliquity ≥ 90° used to raise ValueError out of compute(); the GUI had
    no handler, so the previous shot's numbers stayed on screen."""
    cases = [
        (DeMarreKernel(), _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, ob=ob)),
        (UsnEmpiricalKernel(), _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, ob=ob)),
        (KruppAllPurposeKernel(),
         _shot(armor_de_kc_na, shell_de_38cm_apc, d=14.96, w=1764.0, t=14.0, ob=ob)),
    ]
    for kernel, inp in cases:
        res = kernel.compute(inp)
        assert res.applicability.level is Applicability.REFUSE
        assert math.isnan(res.naval_limit_fps)
        assert math.isnan(res.bracket.nbl_low_fps)
        assert "does not strike" in res.applicability.message


def test_bracket_near_grazing_is_incomplete_not_clamped(
    armor_us_sts_b_wwii, shell_us_ap_mk8,
) -> None:
    """At 89° the +2.5° side no longer strikes the plate. The old bracket
    evaluated 89.9° instead and still called it ±2.5°."""
    res = UsnEmpiricalKernel().compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, ob=89.0))
    assert math.isfinite(res.naval_limit_fps)
    assert "91.5" in res.bracket.incomplete_reason
    assert res.bracket.nbl_high_fps == res.naval_limit_fps
    assert res.bracket.nbl_low_fps == pytest.approx(
        usn_empirical_v_nbl(12.0, 16.0, 2700.0, 86.5))


def test_bracket_does_not_reach_outside_the_kernels_envelope(
    armor_us_sts_b_wwii, armor_de_kc_na, shell_us_ap_mk8, shell_de_38cm_apc,
) -> None:
    """De Marre stops at 30°: at 29° the +2.5° side is one the kernel itself
    would refuse. Krupp answers at normal impact only, so its +2.5° side is
    always missing and its band is the single value."""
    dm = DeMarreKernel().compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, ob=29.0, t=8.0))
    assert "31.5" in dm.bracket.incomplete_reason
    assert dm.bracket.nbl_high_fps == dm.naval_limit_fps
    kr = KruppAllPurposeKernel().compute(
        _shot(armor_de_kc_na, shell_de_38cm_apc, d=14.96, w=1764.0, t=14.0, ob=0.0))
    assert "Ob+2.5° (=2.5°)" in kr.bracket.incomplete_reason
    assert "normal-impact formula" in kr.bracket.incomplete_reason
    assert kr.bracket.nbl_low_fps == kr.bracket.nbl_high_fps == kr.naval_limit_fps
    # Below 0° the impact is the mirror image: the low side is 0°, complete.
    low = DeMarreKernel().compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, ob=1.0, t=8.0))
    assert low.bracket.incomplete_reason == ""
    assert low.bracket.nbl_low_fps == pytest.approx(de_marre_v_nbl(8.0, 16.0, 2700.0, 0.0, 1.21))


def test_unsourced_armor_gets_no_central_value_from_any_kernel(
    armor_unsourced_homogeneous, shell_us_ap_mk8,
) -> None:
    """Okun §7.5: no single-value answer for an armor without a documented
    plate quality. This has to hold inside each kernel — the range chart and
    the bearing sweep call compute() directly."""
    for kernel in _all_kernels():
        res = kernel.compute(_shot(armor_unsourced_homogeneous, shell_us_ap_mk8, ob=10.0))
        assert res.applicability.level is Applicability.REFUSE
        assert math.isnan(res.naval_limit_fps)
        assert "unsourced" in res.applicability.message


# ----- USN Empirical ------------------------------------------------------------


def test_usn_empirical_formula_self_consistency() -> None:
    """Plug V back into T = s·(W/D²)·V²·cos(Ob) and recover T."""
    D, W, Ob = 14.0, 1500.0, 10.0
    T = 9.0
    v = usn_empirical_v_nbl(T, D, W, Ob)
    s = 5.091e-7
    t_check = s * (W / D**2) * v**2 * math.cos(math.radians(Ob))
    assert abs(t_check - T) < 1e-6


def test_usn_empirical_kernel_warns_always(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """USN Empirical must always warn — it's a reverse-engineered approximation."""
    res = UsnEmpiricalKernel().compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8))
    assert res.applicability.level is Applicability.WARN
    # 12 in of plate, 16-in 2,700-lb shell, normal impact:
    assert res.naval_limit_fps == pytest.approx(
        math.sqrt(12.0 / (5.091e-7 * (2700.0 / 256.0))), rel=1e-12)


def test_usn_empirical_refuses_face_hardened_plate(
    armor_us_class_a_wwii, shell_us_ap_mk8,
) -> None:
    """Reference §1.3: "*not* a face-hardened formula". The kernel takes no
    armor input at all, so it used to answer for a Class A plate exactly as
    for STS (and at any obliquity)."""
    res = UsnEmpiricalKernel().compute(_shot(armor_us_class_a_wwii, shell_us_ap_mk8))
    assert res.applicability.level is Applicability.REFUSE
    assert "not a face-hardened formula" in res.applicability.message
    assert math.isnan(res.naval_limit_fps)


# ----- Krupp All-Purpose --------------------------------------------------------


# naval_penetration_data.md §1.3: "C = (Wh, intact); (KC n/A, broken); (KC n/A, intact)"
_DOC_ROWS = {
    "DE_APC_L37_15cm_C25": (690.0, 739.0, 780.0),      # 5.91" L/3.7 (Nürnberg)
    "DE_APC_L44_8in": (660.0, 637.0, 650.0),           # 8.00" L/4.4 (Hipper)
    "DE_283mm_skc34_L44_apc": (665.0, 680.0, 704.0),   # 11.14" L/4.4 (Scharnhorst)
    "DE_380mm_skc34_L44_apc": (658.0, 676.0, 685.0),   # 14.96" L/4.4 (Bismarck)
}


def test_krupp_C_table_matches_reference_doc() -> None:
    for shell_id, (wh, kc_broken, kc_intact) in _DOC_ROWS.items():
        assert lookup_krupp_C(shell_id, "DE_Wotan_Hart", PlateState.HOMOGENEOUS) == wh
        assert lookup_krupp_C(shell_id, "DE_KCnA_1934", PlateState.BROKEN) == kc_broken
        assert lookup_krupp_C(shell_id, "DE_KCnA_1934", PlateState.INTACT) == kc_intact
    assert lookup_krupp_C("anything", "DE_Ste42", PlateState.HOMOGENEOUS) == 525.0
    assert len(KRUPP_C_TABLE) == 3 * len(_DOC_ROWS) + 1
    # The two British-gun rows are recorded but not usable for lookup.
    assert KRUPP_C_UNMAPPED_ROWS == (
        ('15.00" (British Hood)', 663.0, 678.0, 689.0),
        ('16.00" (British Nelson)', 655.0, 674.0, 687.0),
    )


def test_krupp_table_ids_exist_in_the_registry() -> None:
    """The table used to be keyed on ids that no data file defines
    (DE_Wh_homogeneous, DE_15cm_skc25_L37_apc, ...), so 15 of its 19 rows
    could never be reached. Ste. 42 is the one deliberate exception."""
    registry = load_all()
    shell_ids = {s.id for g in registry.guns.values() for s in g.shells}
    for key in KRUPP_C_TABLE:
        if key.shell_id == "*_any_apc":
            assert key.armor_id == "DE_Ste42"
            continue
        assert key.shell_id in shell_ids, key
        assert key.armor_id in registry.armors, key


def test_krupp_homogeneous_plate_is_reachable_with_the_default_kernel() -> None:
    """The GUI builds KruppAllPurposeKernel() (INTACT). A Wh plate has a single
    row, which must be found whatever state is requested."""
    assert lookup_krupp_C("DE_380mm_skc34_L44_apc", "DE_Wotan_Hart", PlateState.INTACT) == 658.0
    assert lookup_krupp_C("DE_380mm_skc34_L44_apc", "DE_Wotan_Hart", PlateState.BROKEN) == 658.0
    registry = load_all()
    gun = next(g for g in registry.guns.values()
               if any(s.id == "DE_380mm_skc34_L44_apc" for s in g.shells))
    shell = next(s for s in gun.shells if s.id == "DE_380mm_skc34_L44_apc")
    res = KruppAllPurposeKernel().compute(_shot(
        registry.armors["DE_Wotan_Hart"], shell, d=14.96, w=1764.0, t=6.0))
    assert res.applicability.level is Applicability.OK
    assert res.intermediates["C_krupp"] == 658.0


def test_krupp_refuses_undocumented_pair(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    """No documented C-value for US shell vs US armor → refuse."""
    res = KruppAllPurposeKernel().compute(_shot(armor_us_class_a_wwii, shell_us_ap_mk8))
    assert res.applicability.level is Applicability.REFUSE
    assert math.isnan(res.naval_limit_fps)


def test_krupp_bismarck_vs_kcna_intact(armor_de_kc_na, shell_de_38cm_apc) -> None:
    """38cm SK C/34 APC vs 14 in KC n/A, projectile intact, normal impact:
    documented C = 685 (reference §1.3) gives 1,351 fps, worked step by step."""
    kw = dict(d=14.96, w=1764.0)
    res = KruppAllPurposeKernel().compute(_shot(armor_de_kc_na, shell_de_38cm_apc, t=14.0, **kw))
    assert res.applicability.level is Applicability.OK
    assert res.intermediates["C_krupp"] == 685.0
    inner = ((14.0 / 14.96) / (0.30386 * 14.96 ** 0.25)) ** (1.0 / 0.625)
    expected = 685.0 * math.sqrt(inner / (1764.0 / 14.96 ** 3))
    assert res.naval_limit_fps == pytest.approx(expected, rel=1e-12)
    assert res.naval_limit_fps == pytest.approx(1351.05, abs=0.01)
    # Monotonicity: thicker plate → higher V_NBL
    thicker = KruppAllPurposeKernel().compute(
        _shot(armor_de_kc_na, shell_de_38cm_apc, t=18.0, **kw))
    assert thicker.naval_limit_fps > res.naval_limit_fps
    # The "broken" row is the lower limit.
    broken = KruppAllPurposeKernel(PlateState.BROKEN).compute(
        _shot(armor_de_kc_na, shell_de_38cm_apc, t=14.0, **kw))
    assert broken.intermediates["C_krupp"] == 676.0
    assert broken.naval_limit_fps < res.naval_limit_fps


def test_krupp_answers_at_normal_impact_only(armor_de_kc_na, shell_de_38cm_apc) -> None:
    """Reference §1.3: "For normal obliquity only; obliquity handled by
    separate tables/curves per projectile." Those curves are not in hand, so
    any off-normal shot is refused - no V/cos(Ob) or other unsourced law."""
    kw = dict(d=14.96, w=1764.0, t=14.0)
    r0 = KruppAllPurposeKernel().compute(_shot(armor_de_kc_na, shell_de_38cm_apc, ob=0.0, **kw))
    assert r0.applicability.level is Applicability.OK
    assert krupp_v_nbl(14.0, 14.96, 1764.0, 685.0) == r0.naval_limit_fps
    assert "cos_Ob" not in r0.intermediates
    for ob in (0.01, 2.5, 10.0, 30.0, 45.0, -5.0):
        res = KruppAllPurposeKernel().compute(
            _shot(armor_de_kc_na, shell_de_38cm_apc, ob=ob, **kw))
        assert res.applicability.level is Applicability.REFUSE, ob
        assert math.isnan(res.naval_limit_fps)
        assert "normal-impact formula" in res.applicability.message
        assert "for normal obliquity only; obliquity handled by separate" in (
            res.applicability.message)


def test_krupp_reports_the_row_it_used(armor_de_kc_na, shell_de_38cm_apc) -> None:
    """A Wh plate has one row; asking for BROKEN must not be echoed back as
    if a 'broken' coefficient had been found."""
    registry = load_all()
    wh = registry.armors["DE_Wotan_Hart"]
    res = KruppAllPurposeKernel(PlateState.BROKEN).compute(
        _shot(wh, shell_de_38cm_apc, d=14.96, w=1764.0, t=6.0))
    assert res.intermediates["C_krupp"] == 658.0
    assert res.intermediates["plate_state"] == "homogeneous"
    assert res.intermediates["plate_state_asked"] == "broken"
    kc = KruppAllPurposeKernel(PlateState.BROKEN).compute(
        _shot(armor_de_kc_na, shell_de_38cm_apc, d=14.96, w=1764.0, t=14.0))
    assert kc.intermediates["plate_state"] == kc.intermediates["plate_state_asked"] == "broken"


def test_krupp_ste42_coefficient_is_for_apc_only(shell_de_38cm_apc) -> None:
    """The reference lists the single Ste. 42 value among those "for
    representative APC"; an HE shell does not get it."""
    ste42 = Armor(
        id="DE_Ste42", nation="DE", name="Ste. 42 shipbuilding steel",
        type=ArmorType.HOMOGENEOUS, years=(1930, 1945), bhn=140.0, pct_elongation=0.25,
        pqf_m79apclc=PqfBlock(is_sourced=True, value=0.8),
    )
    apc = KruppAllPurposeKernel().compute(_shot(ste42, shell_de_38cm_apc, d=14.96, w=1764.0, t=2.0))
    assert apc.applicability.level is Applicability.OK
    assert apc.intermediates["C_krupp"] == 525.0
    he = shell_de_38cm_apc.model_copy(update={"id": "DE_test_he", "type": ShellType.HE})
    res = KruppAllPurposeKernel().compute(_shot(ste42, he, d=14.96, w=1764.0, t=2.0))
    assert res.applicability.level is Applicability.REFUSE
    assert "no documented C-value" in res.applicability.message


# ----- Inputs no formula can take ---------------------------------------------------

_NAN = float("nan")
_INF = float("inf")


@pytest.mark.parametrize("field,value", [
    ("t", 0.0), ("t", -1.0), ("t", _NAN), ("t", _INF), ("t", 1e-300),
    ("d", 0.0), ("d", -16.0), ("d", _NAN), ("d", _INF),
    ("w", 0.0), ("w", -1.0), ("w", _NAN), ("w", _INF),
    ("vs", -1.0), ("vs", _NAN), ("vs", _INF),
    ("ob", _NAN), ("ob", _INF), ("ob", 90.0), ("ob", 135.0),
])
def test_literature_kernels_refuse_what_they_cannot_compute(
    armor_us_sts_b_wwii, armor_de_kc_na, shell_us_ap_mk8, shell_de_38cm_apc,
    field: str, value: float,
) -> None:
    """Nothing raises and nothing non-finite comes back as a number: every
    hostile input is a refusal frame with a reason. (Comparisons with a
    not-a-number are all false, so `x <= 0` style gates let it through.)"""
    shots = [
        (DeMarreKernel(), _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, **{"t": 8.0, field: value})),
        (UsnEmpiricalKernel(),
         _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, **{"t": 8.0, field: value})),
        (KruppAllPurposeKernel(),
         _shot(armor_de_kc_na, shell_de_38cm_apc, **{"d": 14.96, "w": 1764.0, "t": 14.0, field: value})),
    ]
    for kernel, shot in shots:
        res = kernel.compute(shot)
        if field == "t" and value == 1e-300 and not res.is_refused:
            # A positive, finite thickness: a formula may still evaluate it
            # (USN Empirical gives about 1e-150 ft/sec). Where the exponent
            # underflows the limit to zero it is a refusal like the rest.
            assert math.isfinite(res.naval_limit_fps) and res.naval_limit_fps > 0
        else:
            assert res.is_refused, (kernel.name, field, value)
            assert res.applicability.message
            assert math.isnan(res.naval_limit_fps)
        assert res.penetrates_nbl in (True, False)
        via_views = compute_shot(kernel, shot)
        assert via_views.penetrates_nbl in (True, False)


def test_views_entry_point_turns_an_unexpected_exception_into_a_refusal(
    armor_us_sts_b_wwii, shell_us_ap_mk8,
) -> None:
    """`compute_shot` is the views' backstop: a kernel that raises anyway
    gives a refused point with the reason, not an exception in a chart."""
    class Broken(DeMarreKernel):
        name = "broken"

        def compute(self, inputs):
            raise ZeroDivisionError("float division by zero")

    shot = _shot(armor_us_sts_b_wwii, shell_us_ap_mk8, t=8.0)
    for full in (True, False):
        res = compute_shot(Broken(), shot, full_bracket=full)
        assert res.is_refused
        assert "broken cannot take these inputs (ZeroDivisionError" in res.applicability.message


@pytest.mark.parametrize("override", [0.0, -1.0, _NAN, _INF])
def test_coefficient_overrides_are_validated(
    armor_us_sts_b_wwii, shell_us_ap_mk8, override: float,
) -> None:
    for kernel in (DeMarreKernel(C_override=override), UsnEmpiricalKernel(s_override=override)):
        res = kernel.compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, t=8.0))
        assert res.is_refused
        assert "coefficient" in res.applicability.message


def test_de_marre_needs_a_coefficient_for_any_plate_that_is_not_homogeneous(
    shell_us_ap_mk8,
) -> None:
    """Wrought iron used to get the homogeneous C = 1.21 with level OK."""
    iron = Armor(
        id="XX_wrought_iron", nation="UK", name="wrought iron",
        type=ArmorType.WROUGHT_IRON, years=(1860, 1880), bhn=105.0, pct_elongation=0.25,
    )
    res = DeMarreKernel().compute(_shot(iron, shell_us_ap_mk8, t=8.0))
    assert res.is_refused and "wrought-iron" in res.applicability.message
    given = DeMarreKernel(C_override=1.0).compute(_shot(iron, shell_us_ap_mk8, t=8.0))
    assert given.applicability.level is Applicability.WARN
    assert "wrought-iron" in given.applicability.message


def test_a_negative_obliquity_is_the_mirror_image(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    for kernel in (DeMarreKernel(), UsnEmpiricalKernel()):
        plus = kernel.compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, t=8.0, ob=12.0))
        minus = kernel.compute(_shot(armor_us_sts_b_wwii, shell_us_ap_mk8, t=8.0, ob=-12.0))
        assert not minus.is_refused
        assert minus.naval_limit_fps == plus.naval_limit_fps
        assert (minus.bracket.nbl_low_fps, minus.bracket.nbl_high_fps) == (
            plus.bracket.nbl_low_fps, plus.bracket.nbl_high_fps)
        assert minus.bracket.incomplete_reason == plus.bracket.incomplete_reason == ""
