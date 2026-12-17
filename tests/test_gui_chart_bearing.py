"""What the Pen-vs-Range chart and the Bearing Sweep tab DISPLAY.

Both tabs are driven from the Calculation tab's buttons, as a user does.
Curves, table cells and counts are compared with the calc layer's own sweep
of the same shot (`range_table.sweep_range` / `sweep_samples` /
`nbl_crossings`, `bearing_sweep.sweep_full_circle`).
"""

from __future__ import annotations

import csv
import dataclasses
import math

import numpy as np
import pytest

from alpheidae.ballistics.kd import estimate_sweep
from alpheidae.ballistics.range_table import nbl_crossings, sweep_range, sweep_samples
from alpheidae.calc.bearing_sweep import sweep_full_circle
from alpheidae.calc.de_marre import DeMarreKernel
from alpheidae.calc.facehard.kernel import FacehardKernel
from alpheidae.calc.m79apclc import M79APCLCKernel
from alpheidae.calc.result import Applicability, BoundedResult, Result
from alpheidae.calc.uncertainty import compute_shot
from alpheidae.geometry.compound_angle import DetailedAngleInputs, reduce_to_net_obliquity
from alpheidae.gui import bearing_view as bearing_view_module
from alpheidae.gui import chart_view as chart_view_module
from alpheidae.gui.chart_view import PlotRequest
from tests import gui_harness as gh
from tests.gui_harness import isolated_user_data  # noqa: F401  (autouse fixture)

pytestmark = pytest.mark.gui

IOWA, MK8 = "US_16in_50_Mk7", "US_AP_Mk8"
CLASS_A, STS = "US_ClassA_WWII", "US_STS_ClassB_WWII"
UNSOURCED = "RU_legacy_homog_unsourced"
WB = 2000.0

FIVE_DEGREES = 3        # index of "5.0° (72 bearings)" in the resolution list
CEILING = 4000.0        # FACEHD80 prints a limit above this as ">4000 ft/sec"


def _whole(value: float) -> int:
    """BASIC's INT(x + .5): how the original programs print a velocity."""
    return math.floor(value + 0.5)


def _setup(cv, *, armor=CLASS_A, kernel="FACEHARD", thickness=12.0) -> None:
    gh.select(cv.gun_combo, IOWA)
    gh.select(cv.armor_combo, armor)
    cv.kernel_combo.setCurrentText(kernel)
    cv.thickness_spin.setValue(thickness)
    cv.body_weight_spin.setValue(WB)


def _iowa_table(reg):
    tables = reg.range_tables_for(IOWA, MK8, reg.shell(IOWA, MK8).new_gun_mv_fps)
    assert tables, "precondition: a range table for the 16-in Mk 8 at its new-gun MV"
    return tables[0]


def _expected_points(reg, kernel, armor_id, *, thickness, angles=None, **answers):
    """The calc layer's sweep of the chart's shot over the Iowa range table."""
    table = _iowa_table(reg)

    def inputs_at(lkp):
        return gh.shot_as_entered(
            reg, IOWA, MK8, armor_id, v_fps=lkp.vstrike_fps, aof_deg=lkp.aof_deg,
            thickness_in=thickness, body_weight_lb=WB, angles=angles, **answers)

    ranges = np.linspace(table.rows[0].range_yd, table.rows[-1].range_yd, 50)
    return sweep_range(
        table, [float(r) for r in ranges], inputs_at,
        lambda inp: compute_shot(kernel, inp, reg, full_bracket=False),
    )


def _lines(chart) -> dict[str, np.ndarray]:
    """label -> y-data of every labelled line of the chart."""
    (ax,) = chart.figure.axes
    return {
        line.get_label(): np.asarray(line.get_ydata(), dtype=float)
        for line in ax.get_lines() if not line.get_label().startswith("_")
    }


def _column(points, name: str) -> np.ndarray:
    return np.array(
        [np.nan if getattr(p, name) is None else getattr(p, name) for p in points],
        dtype=float,
    )


def _clipped(values: np.ndarray) -> np.ndarray:
    """A FACEHARD curve as it may be drawn: nothing above FACEHD80's ceiling."""
    with np.errstate(invalid="ignore"):
        return np.where(values > CEILING, np.nan, values)


# ---------------------------------------------------------------------------
# Pen-vs-range chart
# ---------------------------------------------------------------------------


def test_the_chart_draws_the_calc_layers_sweep_of_the_shot_entered() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv, chart = window.calc_view, window.chart_view
    _setup(cv, thickness=12.25)
    cv.target_angle.setValue(80.0)
    cv.belt_inc.setValue(5.0)
    cv.deck_inc.setValue(1.0)
    cv.target_heel.setValue(3.0)
    cv.target_pitch.setValue(1.0)
    cv.flare_spin.setValue(-5.0)
    cv.yaw_spin.setValue(2.0)
    cv._on_plot_clicked()

    assert window._tabs.currentWidget() is chart
    angles = {"target_angle_deg": 80.0, "belt_inclination_deg": 5.0,
              "deck_inclination_deg": 1.0, "target_heel_deg": 3.0, "target_pitch_deg": 1.0,
              "hull_flare_deg": -5.0, "yaw_deg": 2.0}
    points = _expected_points(reg, FacehardKernel(), CLASS_A, thickness=12.25, angles=angles)
    lines = _lines(chart)
    assert list(lines)[:3] == ["V_strike", "NBL (FACEHARD)", "HBL (FACEHARD)"]
    np.testing.assert_allclose(lines["V_strike"], _column(points, "vstrike_fps"), equal_nan=True)
    np.testing.assert_allclose(
        lines["NBL (FACEHARD)"], _clipped(_column(points, "nbl_fps")), equal_nan=True)
    np.testing.assert_allclose(
        lines["HBL (FACEHARD)"], _clipped(_column(points, "hbl_fps")), equal_nan=True)

    # The title line says which data, which shot and which geometry.
    title = chart.title_label.text()
    table = _iowa_table(reg)
    for text in (
        f"range table {table.id} (table MV {_whole(table.mv_fps)} fps)",
        '12.25" US_ClassA_WWII',
        "Kernel: FACEHARD",
        "Compound angle applied per point: belt, target angle 80.0°",
        "belt incl +5.00°", "deck incl +1.00°", "heel +3.00°", "pitch +1.00°",
        "hull flare -5.00°", "yaw +2.00°",
    ):
        assert text in title, text
    (ax,) = chart.figure.axes
    assert '(12.25")' in ax.get_title()


def test_every_crossing_of_v_strike_and_nbl_is_worded_from_the_calc_layer() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv, chart = window.calc_view, window.chart_view
    _setup(cv)
    cv._on_plot_clicked()

    points = _expected_points(reg, FacehardKernel(), CLASS_A, thickness=12.0)
    crossings = nbl_crossings(points)
    title = chart.title_label.text()
    (ax,) = chart.figure.axes
    verticals = [line for line in ax.get_lines() if line.get_label().startswith("_")]
    assert len(verticals) == len(crossings)
    if not crossings:
        assert "V_strike does not cross the NBL within the plotted ranges" in title
    for crossing in crossings:
        side = (
            "penetrates at shorter ranges — outer edge of a vulnerable zone"
            if crossing.penetrates_inside
            else "penetrates at longer ranges — inner edge of a vulnerable zone"
        )
        assert f"~{crossing.range_yd:.0f} yd ({side})" in title
    if crossings:
        assert "interpolated between sweep samples" in title


def test_a_change_of_verdict_inside_a_gap_is_said_not_called_no_crossing(monkeypatch) -> None:
    """Where the kernel gives no value at the samples between a penetrating
    one and a non-penetrating one, there is a crossing but no range for it.
    The chart must say that, not "does not cross"."""
    import alpheidae.gui.chart_view as chart_module

    window = gh.main_window()
    cv, chart = window.calc_view, window.chart_view
    _setup(cv)
    monkeypatch.setattr(chart_module, "nbl_crossings", lambda points: [])
    monkeypatch.setattr(
        chart_module, "nbl_crossing_gaps", lambda points: [(24000.0, 31000.0, True)])
    cv._on_plot_clicked()
    title = chart.title_label.text()
    assert "does not cross the NBL" not in title
    assert ("V_strike crosses the NBL somewhere between 24000 and 31000 yd "
            "(penetrates at 24000 yd, the reverse at 31000 yd; no value in between)") in title


def test_a_formula_without_a_holing_limit_gets_no_hbl_curve() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv, chart = window.calc_view, window.chart_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    cv._on_plot_clicked()

    points = _expected_points(reg, DeMarreKernel(), STS, thickness=8.0)
    lines = _lines(chart)
    assert list(lines) == ["V_strike", "NBL (De Marre)"]
    np.testing.assert_allclose(lines["NBL (De Marre)"], _column(points, "nbl_fps"),
                               equal_nan=True)
    title = chart.title_label.text()
    assert "HBL not modelled by this formula" in title
    refused = [p for p in points if p.refused]
    if refused:
        assert f"{len(refused)} of {len(points)} ranges have no value: " in title
        assert refused[0].refusal_reason in title


def test_undocumented_plate_quality_is_drawn_as_bounds_never_as_an_nbl_curve() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv, chart = window.calc_view, window.chart_view
    _setup(cv, armor=UNSOURCED, kernel="M79APCLC", thickness=8.0)
    cv._on_plot_clicked()

    points = _expected_points(reg, M79APCLCKernel(), UNSOURCED, thickness=8.0)
    assert all(p.nbl_fps is None for p in points)
    high = _column(points, "nbl_high_fps")
    assert np.any(np.isfinite(high)), "precondition: an upper bound from a neighbor armor"

    lines = _lines(chart)
    assert not any(label.startswith("NBL (") for label in lines)
    bound_label = "NBL upper BOUND (neighbor armor; plate quality undocumented)"
    assert bound_label in lines
    np.testing.assert_allclose(lines[bound_label], high, equal_nan=True)
    if not np.any(np.isfinite(_column(points, "nbl_low_fps"))):
        assert not any("lower BOUND" in label for label in lines)
    title = chart.title_label.text()
    bounded = [p for p in points if p.nbl_high_fps is not None or p.nbl_low_fps is not None]
    assert f"{len(bounded)} of {len(points)} ranges: BOUNDS only, no NBL — " in title


def test_facehard_limits_above_4000_are_clipped_out_and_the_legend_says_so() -> None:
    reg = gh.curated_registry()
    # A geometry in which the limit passes FACEHD80's 4000 ft/sec somewhere
    # along the range table, but not everywhere.
    found = None
    for belt_inclination in (19.0, 25.0, 12.0, 30.0, 5.0):
        candidate = _expected_points(reg, FacehardKernel(), CLASS_A, thickness=12.0,
                                     angles={"belt_inclination_deg": belt_inclination})
        nbl = _column(candidate, "nbl_fps")
        above = int(np.count_nonzero(_clipped(nbl) != nbl) - np.count_nonzero(np.isnan(nbl)))
        if 0 < above < int(np.count_nonzero(np.isfinite(nbl))):
            found = (belt_inclination, candidate, nbl, above)
            break
    assert found is not None, "precondition: a sweep partly beyond 4000 ft/sec"
    belt_inclination, points, nbl, n_above = found

    window = gh.main_window()
    cv, chart = window.calc_view, window.chart_view
    _setup(cv)
    cv.belt_inc.setValue(belt_inclination)
    cv._on_plot_clicked()

    lines = _lines(chart)
    note = (f"NBL >4000 ft/sec at {n_above} of {len(points)} ranges: "
            "not drawn (FACEHD80 prints no number)")
    assert note in lines                                # a legend entry
    drawn = lines["NBL (FACEHARD)"]
    np.testing.assert_allclose(drawn, _clipped(nbl), equal_nan=True)
    assert np.nanmax(drawn) <= CEILING
    (ax,) = chart.figure.axes
    assert ax.get_ylim()[1] < CEILING * 1.1             # no hidden value sets the axis
    assert (f"NBL is >4000 ft/sec at {n_above} of {len(points)} ranges"
            in chart.title_label.text())


def test_expert_angle_mode_chart_says_which_geometry_it_assumes() -> None:
    window = gh.main_window()
    cv, chart = window.calc_view, window.chart_view
    _setup(cv)
    cv.expert_radio.setChecked(True)
    cv.theta_v_spin.setValue(40.0)
    cv.theta_h_spin.setValue(30.0)
    cv._on_plot_clicked()
    title = chart.title_label.text()
    assert "Expert mode: assumes vertical belt at 90° target angle (obliquity = AoF)" in title
    assert "the θ_v / θ_h entered on the Calculation tab are not used" in title


def test_without_a_range_table_the_previous_chart_is_cleared_and_the_reason_shown() -> None:
    curated = gh.curated_registry()
    window = gh.main_window()
    cv, chart = window.calc_view, window.chart_view
    _setup(cv)
    cv._on_plot_clicked()
    assert len(chart.figure.axes) == 1

    # The same window after the data lost its range tables (as after a reload).
    bare = gh.without_range_tables(curated)
    cv.replace_registry(bare)
    chart.registry = bare
    cv._on_plot_clicked()
    assert chart.figure.axes == []
    text = chart.title_label.text()
    assert text.startswith(f"No range table for {IOWA} / {MK8}.")
    assert "Tick 'Estimate AoF + V_strike via KD-table'" in text


def test_a_table_for_another_muzzle_velocity_is_named_not_plotted() -> None:
    curated = gh.curated_registry()
    new_gun_mv = curated.shell(IOWA, MK8).new_gun_mv_fps
    reg = gh.with_only_range_table(
        curated, _iowa_table(curated).id, id="zz_other_mv", mv_fps=new_gun_mv - 150.0)
    window = gh.main_window(reg)
    cv, chart = window.calc_view, window.chart_view
    _setup(cv)
    cv._on_plot_clicked()
    assert chart.figure.axes == []
    text = chart.title_label.text()
    assert f"No range table for {IOWA} / {MK8} at MV {_whole(new_gun_mv)} fps" in text
    assert f"zz_other_mv is for MV {_whole(new_gun_mv - 150.0)} fps" in text


def test_the_kd_estimator_chart_is_the_calc_layers_estimate_sweep_and_says_estimate() -> None:
    reg = gh.without_range_tables(gh.curated_registry())
    gun, shell = reg.guns[IOWA], reg.shell(IOWA, MK8)
    window = gh.main_window(reg)
    cv, chart = window.calc_view, window.chart_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    cv.kd_estimate_check.setChecked(True)
    cv._on_plot_clicked()

    kd = estimate_sweep(
        caliber_mm=gun.caliber_mm, mass_kg=shell.weight_kg, mv_fps=shell.new_gun_mv_fps,
        ranges_yd=[float(r) for r in np.linspace(1000.0, 50000.0, 50)], nation=gun.nation)
    kernel = DeMarreKernel()
    points = sweep_samples(
        ((p.range_yd, p.vstrike_fps, p.aof_deg, p.refusal_reason if p.refused else None)
         for p in kd),
        lambda v, aof: gh.shot_as_entered(reg, IOWA, MK8, STS, v_fps=v, aof_deg=aof,
                                          thickness_in=8.0, body_weight_lb=WB),
        lambda inp: compute_shot(kernel, inp, reg, full_bracket=False),
    )
    lines = _lines(chart)
    np.testing.assert_allclose(lines["V_strike"], _column(points, "vstrike_fps"), equal_nan=True)
    np.testing.assert_allclose(lines["NBL (De Marre)"], _column(points, "nbl_fps"),
                               equal_nan=True)
    title = chart.title_label.text()
    assert "KD8 estimator (FF=1, " in title
    assert (f"MV {_whole(shell.new_gun_mv_fps)} fps) — an ESTIMATE, not range-table values"
            in title)
    if any(p.refused for p in kd):
        assert "ranges have no value: " in title


def test_the_kd_chart_without_a_muzzle_velocity_is_refused_in_words() -> None:
    reg = gh.with_shell(gh.without_range_tables(gh.curated_registry()), IOWA, MK8,
                        supercharge_mv_fps=None)
    window = gh.main_window(reg)
    cv, chart = window.calc_view, window.chart_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    cv.kd_estimate_check.setChecked(True)
    cv._on_plot_clicked()
    assert len(chart.figure.axes) == 1
    cv.mv_radio_super.click()
    cv._on_plot_clicked()
    assert chart.figure.axes == []
    assert "no muzzle velocity is set for the selected MV mode" in chart.title_label.text()


def test_an_exception_while_plotting_clears_the_chart(monkeypatch) -> None:
    window = gh.main_window()
    cv, chart = window.calc_view, window.chart_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    cv._on_plot_clicked()
    assert len(chart.figure.axes) == 1

    def boom(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(chart_view_module, "sweep_range", boom)
    cv._on_plot_clicked()                       # must not raise
    assert chart.figure.axes == []
    assert chart.title_label.text() == "Chart could not be drawn (RuntimeError): boom"
    assert not gh.shown(chart.warning_label)


def test_a_chart_request_from_record_ids_uses_the_shells_new_gun_mv() -> None:
    reg = gh.curated_registry()
    request = PlotRequest.for_records(
        reg, gun_id=IOWA, shell_id=MK8, armor_id=STS, plate_thickness_in=8.0,
        kernel_name="De Marre")
    assert request.mv_fps == reg.shell(IOWA, MK8).new_gun_mv_fps
    assert request.mv_mode == "new gun"
    window = gh.main_window()
    window.chart_view.plot(request)
    assert len(window.chart_view.figure.axes) == 1
    assert _iowa_table(reg).id in window.chart_view.title_label.text()


def _m79_warning(reg) -> str:
    """M79APCLC's WARN statement for the Iowa shell, or "" if it has none."""
    result = compute_shot(
        M79APCLCKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, STS, v_fps=1740.0, aof_deg=14.92, thickness_in=8.0),
        reg,
    )
    assert isinstance(result, Result) and not result.is_refused
    if result.applicability.level is not Applicability.WARN:
        return ""
    return result.applicability.message


def test_the_kernels_warning_is_shown_with_the_chart() -> None:
    reg = gh.curated_registry()
    message = _m79_warning(reg)
    if not message:
        pytest.skip("M79APCLC raises no warning for this shell")
    window = gh.main_window()
    cv, chart = window.calc_view, window.chart_view
    _setup(cv, armor=STS, kernel="M79APCLC", thickness=8.0)
    cv._on_plot_clicked()

    points = _expected_points(reg, M79APCLCKernel(), STS, thickness=8.0)
    answered = sum(1 for p in points if p.nbl_fps is not None)
    assert gh.shown(chart.warning_label)
    assert chart.warning_label.wordWrap()       # the statement is some 700 characters
    assert chart.warning_label.text() == (
        f"Kernel warning ({answered} of {len(points)} ranges): {message}")

    # A kernel without a warning takes the banner away again.
    cv.kernel_combo.setCurrentText("De Marre")
    cv._on_plot_clicked()
    assert not gh.shown(chart.warning_label)


# ---------------------------------------------------------------------------
# Bearing sweep
# ---------------------------------------------------------------------------


def _sweep(window):
    """Click "Sweep all bearings" at 5-degree steps."""
    cv, bv = window.calc_view, window.bearing_view
    bv.resolution_combo.setCurrentIndex(FIVE_DEGREES)
    cv._on_sweep_clicked()
    assert window._tabs.currentWidget() is bv
    return bv


def _expected_rows(reg, kernel, armor_id, *, v_fps, aof_deg, thickness, **angles):
    """The calc layer's own sweep of the shot the Calculation tab holds."""
    base = gh.shot_as_entered(reg, IOWA, MK8, armor_id, v_fps=v_fps, aof_deg=aof_deg,
                              thickness_in=thickness, body_weight_lb=WB)
    return sweep_full_circle(
        kernel, base, DetailedAngleInputs(angle_of_fall_deg=aof_deg, **angles),
        step_deg=5.0, registry=reg,
    )


def _scatter_counts(bv) -> dict[str, int]:
    (ax,) = bv.figure.axes
    return {c.get_label(): len(c.get_offsets()) for c in ax.collections}


def _legend_labels(bv) -> list[str]:
    (legend,) = bv.figure.legends
    return [t.get_text() for t in legend.get_texts()]


def _input_summary(bv) -> str:
    return next(t.get_text() for t in bv.figure.texts if t.get_text().startswith("Inputs"))


def test_the_sweep_table_and_markers_are_the_calc_layers_rows() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, thickness=4.75)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.belt_inc.setValue(10.0)
    cv.target_heel.setValue(2.0)
    bv = _sweep(window)

    rows = _expected_rows(reg, FacehardKernel(), CLASS_A, v_fps=1740.0, aof_deg=14.92,
                          thickness=4.75, belt_inclination_deg=10.0, target_heel_deg=2.0)
    assert bv.table.rowCount() == len(rows) == 72

    n_pen = 0
    for r, row in enumerate(rows):
        cells = gh.table_row(bv.table, r)
        assert cells[0] == f"{row.bearing_deg:.1f}"
        assert cells[4] == f"{row.obliquity_breakdown.theta_net_deg:.2f}"
        assert cells[5] == "1740"
        if isinstance(row.result, Result):
            nbl, hbl = row.result.naval_limit_fps, row.result.holing_limit_fps
            assert cells[6] == (">4000" if nbl > CEILING else str(_whole(nbl)))
            assert cells[7] == (">4000" if hbl > CEILING else str(_whole(hbl)))
            # No percentage of a limit FACEHD80 gives no number for.
            assert cells[8] == (
                "—" if nbl > CEILING else f"{row.result.pct_nbl_of_strike:.1f}")
            assert cells[10] == ("Y" if row.result.penetrates_nbl else "N")
            assert cells[11] == ("Y" if row.result.penetrates_hbl else "N")
            n_pen += row.result.penetrates_nbl
        else:
            assert cells[6:12] == ["—"] * 6
            assert cells[12] == row.refusal_reason
    assert n_pen > 0, "precondition: the shot penetrates at some bearings"

    # Chart markers follow the table's verdict (finding 21), not a second rule.
    counts = _scatter_counts(bv)
    assert counts.get("penetrates", 0) == gh.table_column(bv.table, 10).count("Y") == n_pen
    n_above = sum(1 for row in rows if isinstance(row.result, Result)
                  and row.result.naval_limit_fps > CEILING)
    n_safe = sum(1 for row in rows if isinstance(row.result, Result)
                 and not row.result.penetrates_nbl) - n_above
    assert counts.get("safe", 0) == n_safe
    if n_above:
        assert counts["safe — NBL >4000 ft/sec (no number)"] == n_above
        (ax,) = bv.figure.axes
        assert ax.get_ylim()[1] <= CEILING * 1.05 + 1e-6

    status = bv.status_label.text()
    n_refused = sum(1 for row in rows if row.result is None)
    assert '(4.75")' in status                  # finding 20: not rounded to 4.8
    assert "V_strike = 1740 fps (manual override)" in status
    assert "kernel = FACEHARD" in status
    assert f"72 bearings  ({n_pen} penetrate NBL, {n_refused} refused)" in status
    assert not gh.shown(bv.geometry_label)


def test_a_sweep_without_a_holing_limit_shows_not_modelled_and_empty_csv_cells(
    tmp_path,
) -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    bv = _sweep(window)

    rows = _expected_rows(reg, DeMarreKernel(), STS, v_fps=1740.0, aof_deg=14.92,
                          thickness=8.0)
    answered = [r for r, row in enumerate(rows) if isinstance(row.result, Result)]
    assert answered, "precondition: De Marre answers near the beam"
    for r in answered:
        cells = gh.table_row(bv.table, r)
        assert cells[6] == str(_whole(rows[r].result.naval_limit_fps))
        assert cells[7] == "not modelled"
        assert cells[9] == "—" and cells[11] == "—"     # no % and no verdict for HBL
        assert cells[12] == "HBL not modelled by this formula"
    assert "nan" not in " ".join(
        " ".join(gh.table_row(bv.table, r)) for r in range(bv.table.rowCount())).lower()

    out = tmp_path / "sweep.csv"
    bv._write_csv(out)
    with out.open(encoding="utf-8-sig", newline="") as f:
        table = list(csv.reader(f))
    header = next(i for i, row in enumerate(table) if row and row[0] == "Bearing (°)")
    data = table[header + 1:]
    assert len(data) == 72
    for r in answered:
        assert data[r][7] == "" and data[r][9] == "" and data[r][11] == ""
        assert data[r][6] == f"{rows[r].result.naval_limit_fps:.1f}"
    assert not any("nan" in cell.lower() for row in data for cell in row)


def test_a_sweep_over_undocumented_plate_quality_shows_bounds_only() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=UNSOURCED, kernel="M79APCLC", thickness=8.0)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    bv = _sweep(window)

    rows = _expected_rows(reg, M79APCLCKernel(), UNSOURCED, v_fps=1740.0, aof_deg=14.92,
                          thickness=8.0)
    bounded = [r for r, row in enumerate(rows) if isinstance(row.result, BoundedResult)]
    assert bounded, "precondition: bounded rows"
    for r in bounded:
        result = rows[r].result
        cells = gh.table_row(bv.table, r)
        assert math.isnan(result.nbl_low_fps) and math.isfinite(result.nbl_high_fps)
        assert cells[6] == f"≤ {_whole(result.nbl_high_fps)} (upper bound only)"
        assert cells[7] == "not modelled by this formula"
        assert cells[8:12] == ["—"] * 4                 # no percentage, no verdict
        assert cells[12] == result.reason
    assert f"{len(bounded)} bounded only (plate quality undocumented)" in bv.status_label.text()
    assert "0 penetrate NBL" in bv.status_label.text()
    labels = _legend_labels(bv)
    assert "NBL upper BOUND (plate quality undocumented)" in labels
    assert "NBL" not in labels                          # no NBL trace for this armor
    assert _scatter_counts(bv).get("penetrates", 0) == 0


def test_expert_angle_mode_sweep_says_it_is_not_the_calculated_geometry(tmp_path) -> None:
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.expert_radio.setChecked(True)
    cv.theta_v_spin.setValue(40.0)
    cv.theta_h_spin.setValue(30.0)
    bv = _sweep(window)

    assert gh.shown(bv.geometry_label)
    note = bv.geometry_label.text()
    assert "Expert angle mode" in note and "NOT used here" in note
    assert "vertical side plate" in note
    assert "Geometry:  vertical plate (expert mode — see tab)" in _input_summary(bv)
    out = tmp_path / "sweep.csv"
    bv._write_csv(out)
    assert "# Geometry note," in out.read_text(encoding="utf-8-sig")

    # Back in detailed mode the note goes away.
    cv.detailed_radio.setChecked(True)
    bv = _sweep(window)
    assert not gh.shown(bv.geometry_label)


def test_the_wind_rose_carries_a_second_legend_summarising_the_inputs() -> None:
    """The historian's request: a short-form summary of gun / shell, range,
    angle of shell fall, armour thickness and armour type on the chart."""
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, thickness=12.25)
    cv.range_spin.setValue(20000.0)
    bv = _sweep(window)

    summary = _input_summary(bv)
    gun, shell = reg.guns[IOWA], reg.shell(IOWA, MK8)
    for text in (
        f"Gun:       {gun.name}",
        f"Shell:     {MK8}  ({shell.weight_lb:.0f} lb)",
        "Range:     20,000 yd",
        "AoF:       ",
        'Plate:     12.25"  US_ClassA_WWII (FH)',
        "V_strike:  ",
        "Kernel:    FACEHARD",
    ):
        assert text in summary, text
    # ... next to the chart's own legend of what the marks mean.
    assert "NBL" in _legend_labels(bv)
    assert any(label.startswith("V_strike = ") for label in _legend_labels(bv))
    # The full circle is swept: every bearing has its own row.
    assert bv.table.rowCount() == 72
    assert gh.table_column(bv.table, 0)[:3] == ["0.0", "5.0", "10.0"]

    # Manual override: there is no range to state.
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.kernel_combo.setCurrentText("M79APCLC")
    gh.select(cv.armor_combo, STS)
    bv = _sweep(window)
    summary = _input_summary(bv)
    assert "Range:     (manual override)" in summary
    assert "AoF:       14.92°" in summary
    assert "US_STS_ClassB_WWII (homog.)" in summary


def test_the_wind_rose_legend_is_outside_the_plot() -> None:
    """The legend box must not sit on the polar plot's radial labels or
    bearing ticks, whatever the proportions of the chart area."""
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    bv = _sweep(window)
    (ax,) = bv.figure.axes
    assert ax.get_legend() is None              # not drawn inside the axes
    (legend,) = bv.figure.legends

    for width, height in ((12.0, 5.0), (9.0, 6.0), (7.0, 7.0), (6.0, 9.0)):
        bv.figure.set_size_inches(width, height)
        bv.figure.canvas.draw()
        renderer = bv.figure.canvas.get_renderer()
        box = legend.get_window_extent(renderer)
        plot = ax.get_tightbbox(renderer)       # the circle with its tick labels
        assert not box.overlaps(plot), (width, height)
        assert box.x0 >= plot.x1 - 1.0, (width, height)
        # ... and the chart's title is clear of the legend as well.
        title = bv.figure._suptitle.get_window_extent(renderer)
        assert not box.overlaps(title), (width, height)


def test_the_csv_export_identifies_the_shot(tmp_path) -> None:
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, thickness=4.75)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.target_heel.setValue(2.0)
    cv.backing_group.setChecked(True)
    cv.backing_wood_spin.setValue(3.0)
    bv = _sweep(window)
    out = tmp_path / "sweep.csv"
    bv._write_csv(out)
    with out.open(encoding="utf-8-sig", newline="") as f:
        head = {row[0]: row[1:] for row in csv.reader(f) if row and row[0].startswith("#")}

    assert head["# Gun"][1] == IOWA
    assert head["# Shell"] == [MK8]
    assert head["# Armor"] == [CLASS_A]
    assert head["# Plate thickness (in)"] == ["4.750"]
    assert head["# Kernel"] == ["FACEHARD"]
    assert head["# FACEHARD projectile class"][0].startswith("UNITED STATES ")
    assert head["# Body weight WB"] == [f"{WB:g} lb"]
    assert head["# Nose coverings lost before impact"] == ["none"]
    assert head["# Backing"] == ["wood 3 in"]
    assert head["# V_strike (fps)"] == ["1740.0"]
    assert head["# V_strike source"] == ["manual override"]
    assert head["# Range (yd)"] == [""]
    assert head["# AoF (deg)"] == ["14.920"]
    assert head["# Target heel (deg; starboard side, sign flipped for port bearings)"] == [
        "2.000"]
    assert head["# Target plate class"] == ["belt"]
    assert head["# Bearing step (deg)"] == ["5"]


def test_the_kernels_warning_is_shown_with_the_sweep_and_exported(tmp_path) -> None:
    reg = gh.curated_registry()
    message = _m79_warning(reg)
    if not message:
        pytest.skip("M79APCLC raises no warning for this shell")
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="M79APCLC", thickness=8.0)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    bv = _sweep(window)

    rows = _expected_rows(reg, M79APCLCKernel(), STS, v_fps=1740.0, aof_deg=14.92,
                          thickness=8.0)
    warned = [row for row in rows if isinstance(row.result, Result)
              and row.result.applicability.level is Applicability.WARN]
    assert warned and {row.result.applicability.message for row in warned} == {message}
    assert gh.shown(bv.warning_label)
    assert bv.warning_label.wordWrap()
    assert bv.warning_label.text() == (
        f"Kernel warning ({len(warned)} of {len(rows)} bearings): {message}")
    # On screen the limit is the number M79apclc.exe prints.
    r = rows.index(warned[0])
    assert gh.table_row(bv.table, r)[6] == str(
        int(warned[0].result.intermediates["NBL_printed"]))

    out = tmp_path / "sweep.csv"
    bv._write_csv(out)
    with out.open(encoding="utf-8-sig", newline="") as f:
        head = {row[0]: row[1:] for row in csv.reader(f) if row and row[0].startswith("#")}
    assert head["# Kernel warning"] == [
        f"Kernel warning ({len(warned)} of {len(rows)} bearings): {message}"]

    # A kernel without a warning takes the banner away again.
    cv.kernel_combo.setCurrentText("De Marre")
    bv = _sweep(window)
    assert not gh.shown(bv.warning_label)


def test_a_failed_sweep_does_not_leave_the_previous_one_on_screen(monkeypatch) -> None:
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    bv = _sweep(window)
    assert bv.table.rowCount() == 72 and len(bv.figure.axes) == 1
    assert bv.export_button.isEnabled()

    def boom(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(bearing_view_module, "sweep_full_circle", boom)
    cv._on_sweep_clicked()                      # must not raise
    assert bv.table.rowCount() == 0
    assert bv.figure.axes == []
    assert bv.status_label.text() == "Sweep failed (RuntimeError): boom"
    assert not bv.export_button.isEnabled()
    assert not gh.shown(bv.warning_label)


def test_a_sweep_of_a_gun_the_registry_no_longer_has_is_cleared_with_the_reason() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    bv = _sweep(window)
    assert bv.table.rowCount() == 72

    bv.registry = dataclasses.replace(
        reg, guns={k: v for k, v in reg.guns.items() if k != IOWA})
    bv._on_rerun()
    assert bv.table.rowCount() == 0 and bv.figure.axes == []
    assert f"Registry no longer has {IOWA!r}" in bv.status_label.text()


def test_the_sweep_row_at_the_calculation_tabs_bearing_is_its_own_result() -> None:
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.target_angle.setValue(75.0)
    cv.calculate()
    shown_nbl = cv.result_nbl.text()
    assert shown_nbl.endswith(" fps")
    bv = _sweep(window)
    row = next(r for r in range(bv.table.rowCount())
               if gh.table_row(bv.table, r)[0] == "75.0")
    cells = gh.table_row(bv.table, row)
    assert f"{cells[6]} fps" == shown_nbl
    breakdown = reduce_to_net_obliquity(DetailedAngleInputs(
        angle_of_fall_deg=14.92, target_angle_deg=75.0))
    assert cells[4] == f"{breakdown.theta_net_deg:.2f}"
