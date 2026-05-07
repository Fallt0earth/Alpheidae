"""GUI smoke test: instantiate MainWindow, run a calculation programmatically."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

# Force offscreen Qt platform BEFORE PySide6 is imported anywhere
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from navpen.data.loader import load_all  # noqa: E402
from navpen.gui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication(["test"])
    yield app


@pytest.fixture(scope="module")
def registry():
    return load_all(Path(__file__).resolve().parents[1] / "data")


def test_mainwindow_constructs_and_runs_a_calculation(qapp, registry) -> None:
    """End-to-end: open MainWindow, click Calculate, verify NBL appears."""
    window = MainWindow(registry)
    cv = window.calc_view

    # Default selections: first gun (Iowa 16"/50), first shell, first armor.
    # Default range is 20000 yd, default thickness is 12 in. Pick US Class A.
    armor_idx = cv.armor_combo.findData("US_ClassA_WWII")
    if armor_idx >= 0:
        cv.armor_combo.setCurrentIndex(armor_idx)
    gun_idx = cv.gun_combo.findData("US_16in_50_Mk7")
    if gun_idx >= 0:
        cv.gun_combo.setCurrentIndex(gun_idx)
    cv.kernel_combo.setCurrentText("FACEHARD")

    # Trigger the calculation
    cv.calculate()

    # Result NBL should be a non-empty fps string
    text = cv.result_nbl.text()
    assert text != "—", f"NBL not populated; got: {text!r}"
    assert "fps" in text, f"NBL text missing 'fps': {text!r}"

    # Audit trail should mention the kernel
    audit = cv.audit_text.toPlainText()
    assert "FACEHARD" in audit or "facehard" in audit, "audit trail missing kernel name"


def test_mainwindow_unsourced_armor_shows_banner(qapp, registry) -> None:
    """Russian unsourced armor + M79APCLC must show the bounded banner."""
    window = MainWindow(registry)
    cv = window.calc_view
    armor_idx = cv.armor_combo.findData("RU_legacy_homog_unsourced")
    assert armor_idx >= 0, "Russian unsourced armor missing from registry"
    cv.armor_combo.setCurrentIndex(armor_idx)
    cv.kernel_combo.setCurrentText("M79APCLC")
    cv.override_check.setChecked(True)
    cv.vstrike_manual.setValue(2000.0)
    cv.aof_manual.setValue(10.0)
    cv.calculate()

    # In offscreen mode without window.show() the visibility chain isn't active,
    # so check isHidden (explicit hidden state) rather than isVisible.
    assert not cv.banner.isHidden(), "Unsourced-PQF banner should not be hidden"
    assert "undocumented" in cv.banner.text().lower()


def test_chart_view_plots_pen_vs_range(qapp, registry) -> None:
    """Trigger the chart view's plot method and verify it doesn't raise."""
    window = MainWindow(registry)
    window.chart_view.plot(
        gun_id="US_16in_50_Mk7", shell_id="US_AP_Mk8",
        armor_id="US_ClassA_WWII", plate_thickness_in=12.0,
        kernel_name="FACEHARD",
    )
    # The figure should have at least one axes after plotting
    assert len(window.chart_view.figure.axes) >= 1
