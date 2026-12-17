"""Every text the views draw must be readable on a dark theme and on a light one.

A text colour of our own is only ever set together with its own background
(the banner styles of `gui.view_common`); all other text takes its colour
from the widget palette. A hard-coded grey or dark blue is fine on a light
theme and all but invisible on a dark one — the shell-record notes on the
Calculation tab and the "Kernel:" line of the Damage tab once were.

Three guards:

1. every tab, in the states that bring its hints and banners up, is rendered
   under a dark and under a light palette, and the contrast of each text
   against what is behind it is measured on the pixels
   (`gui_harness.unreadable_text`);
2. the same for the user-data dialogs;
3. the source of `alpheidae.gui` is searched for a style sheet that sets a
   text colour without setting the background it is meant for.
"""

from __future__ import annotations

import ast
import dataclasses
import re
from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel, QWidget

from alpheidae.gui.manage_user_entries_dialog import ManageUserEntriesDialog
from alpheidae.gui.user_data_dialogs import AddArmorDialog, AddGunDialog
from tests import gui_harness as gh
from tests.gui_harness import isolated_user_data  # noqa: F401  (autouse fixture)

pytestmark = pytest.mark.gui

IOWA, MK8 = "US_16in_50_Mk7", "US_AP_Mk8"
CLASS_A, STS = "US_ClassA_WWII", "US_STS_ClassB_WWII"

#: Below this a text is hard to read (WCAG asks 4.5:1 for body text and 3:1
#: for large text; 3:1 is the floor used here for anything shown at all).
MINIMUM_CONTRAST = 3.0

GUI_SOURCES = sorted((gh.REPO_ROOT / "src" / "alpheidae" / "gui").glob("*.py"))


@pytest.fixture(params=["dark", "light"])
def theme(request):
    """Run the test under a dark and under a light palette, then put the
    application back as it was."""
    application = gh.app()
    palette, style = application.palette(), application.style().objectName()
    application.setStyle("Fusion")          # a style that takes its colours from the palette
    application.setPalette(gh.theme_palette(dark=request.param == "dark"))
    yield request.param
    application.setPalette(palette)
    application.setStyle(style)


def _assert_every_tab_readable(window, state: str) -> None:
    tabs = window._tabs
    current = tabs.currentIndex()
    problems: list[str] = []
    for index in range(tabs.count()):
        tabs.setCurrentIndex(index)
        gh.app().processEvents()
        problems += [f"[{state} / {tabs.tabText(index)}] {p}"
                     for p in gh.unreadable_text(window, minimum=MINIMUM_CONTRAST)]
    tabs.setCurrentIndex(current)
    assert not problems, "\n".join(problems)


# ---------------------------------------------------------------------------
# The checker itself
# ---------------------------------------------------------------------------


def test_the_contrast_check_catches_what_it_is_there_for(theme) -> None:
    """The defects this guard exists for — grey and dark-blue text of our
    own, on whatever the theme puts behind it — must be reported on a dark
    theme, and palette-following text and self-contained banners must not."""
    from PySide6.QtWidgets import QVBoxLayout

    from alpheidae.gui.view_common import (
        BANNER_INFO_STYLE,
        BANNER_REFUSAL_STYLE,
        BANNER_WARNING_STYLE,
        secondary,
    )

    host = QWidget()
    layout = QVBoxLayout(host)

    def label(name: str, text: str, style: str = "") -> QLabel:
        widget = QLabel(text)
        widget.setObjectName(name)
        if style:
            widget.setStyleSheet(style)
        layout.addWidget(widget)
        return widget

    label("plain", "Text in the palette's own colour")
    secondary(label("secondary", "Explanatory text in the palette's subdued colour"))
    label("refusal", "A refusal banner", BANNER_REFUSAL_STYLE)
    label("warning", "A warning banner", BANNER_WARNING_STYLE)
    label("info", "An information banner", BANNER_INFO_STYLE)
    label("grey", "Hard-coded grey text", "color:#444;")
    label("navy", "Hard-coded dark blue text", "color:#225; padding:4px;")
    label("red", "Hard-coded red text", "color:#900; font-weight:bold;")
    label("markup", "Normal text <span style='color:#666;'>and a grey passage</span>")
    host.resize(520, 420)
    host.show()
    gh.app().processEvents()

    flagged = {p.split(" ", 1)[0] for p in gh.unreadable_text(host, minimum=MINIMUM_CONTRAST)}
    host.close()
    if theme == "dark":
        assert flagged == {"grey", "navy", "red", "markup"}
    else:
        assert flagged == set()


def test_explanatory_text_follows_a_change_of_theme() -> None:
    """`view_common.secondary` takes its colour from the palette, so text
    created under one theme stays readable when the theme is switched."""
    from alpheidae.gui.view_common import secondary

    application = gh.app()
    palette, style = application.palette(), application.style().objectName()
    application.setStyle("Fusion")
    try:
        application.setPalette(gh.theme_palette(dark=False))
        host = QWidget()
        note = secondary(QLabel("An explanatory sentence under a value.", host))
        note.setGeometry(10, 10, 420, 28)
        host.resize(440, 48)
        host.show()
        application.processEvents()
        light = gh.text_contrast(note)

        application.setPalette(gh.theme_palette(dark=True))
        application.processEvents()
        dark = gh.text_contrast(note)
        host.close()
    finally:
        application.setPalette(palette)
        application.setStyle(style)

    assert light is not None and dark is not None
    # Softer than the theme's own text (21:1 / 16:1), far above the floor.
    assert 4.5 <= light[0] < 21.0 and light[2] == 0xF0F0F0
    assert 4.5 <= dark[0] < 16.3 and dark[2] == 0x202020
    assert _is_light(dark[1]) and not _is_light(light[1])


def _is_light(rgb: int) -> bool:
    return gh.contrast_ratio(rgb, 0x000000) > gh.contrast_ratio(rgb, 0xFFFFFF)


def test_contrast_ratio_is_the_wcag_ratio() -> None:
    assert gh.contrast_ratio(0x000000, 0xFFFFFF) == pytest.approx(21.0)
    assert gh.contrast_ratio(0xFFFFFF, 0x000000) == pytest.approx(21.0)
    assert gh.contrast_ratio(0x777777, 0x777777) == pytest.approx(1.0)
    assert gh.contrast_ratio(0x444444, 0x202020) < 2.0 < gh.contrast_ratio(0x909090, 0x202020)


# ---------------------------------------------------------------------------
# 1. The main window, tab by tab, state by state
# ---------------------------------------------------------------------------


def test_every_tab_is_readable_in_every_state(theme) -> None:
    curated = gh.curated_registry()
    registry = dataclasses.replace(
        gh.with_shell(curated, IOWA, MK8, body_weight_lb=None,
                      notes="FH80 class US #20: which Mods the default stands for."),
        user_data_warnings=("guns/zz_bad.yaml: 1 validation error for Gun",),
        curated_data_warnings=("range table 'zz': a note on the shipped data",),
    )
    window = gh.main_window(registry)
    window.resize(1280, 900)
    window.show()
    cv, dv = window.calc_view, window.damage_view
    try:
        _assert_every_tab_readable(window, "start-up")
        assert gh.shown(window.user_warning_label)

        # FACEHARD without a body weight: the amber hint at the field, the
        # shell-record notes, the helper sentences, the warning in the result
        # pane, the red "unavailable" banner and marker note on the Damage tab.
        gh.select(cv.gun_combo, IOWA)
        gh.select(cv.armor_combo, CLASS_A)
        cv.kernel_combo.setCurrentText("FACEHARD")
        gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
        cv.calculate()
        assert gh.shown(cv.body_weight_hint) and gh.shown(cv.fh_class_notes)
        assert gh.shown(cv.warn_banner) and gh.shown(dv.damage_unavailable_banner)
        assert gh.shown(dv.limits_marker_note)
        _assert_every_tab_readable(window, "FACEHARD, no body weight")

        # A body weight outside FACEHD80's gate: red hint, red refusal banner,
        # empty Damage tab.
        cv.body_weight_spin.setValue(100.0)
        cv.calculate()
        assert gh.shown(cv.banner) and "refuse" in cv.body_weight_hint.text()
        _assert_every_tab_readable(window, "FACEHARD refused")

        # A complete FACEHARD shot: FACEHD80's screens, limits table, fields.
        cv.body_weight_spin.setValue(2000.0)
        cv.calculate()
        assert dv.pentyp_value.text().startswith("PENTYP = ")
        cv._on_plot_clicked()
        cv._on_sweep_clicked()
        _assert_every_tab_readable(window, "FACEHARD")

        # M79APCLC with its long warning — on all four result tabs.
        gh.select(cv.armor_combo, STS)
        cv.kernel_combo.setCurrentText("M79APCLC")
        cv.thickness_spin.setValue(8.0)
        cv.calculate()
        cv._on_plot_clicked()
        cv.expert_radio.setChecked(True)        # brings up the sweep's geometry note
        cv._on_sweep_clicked()
        assert gh.shown(window.bearing_view.geometry_label)
        _assert_every_tab_readable(window, "M79APCLC")

        # No result at all.
        cv.armor_combo.setCurrentIndex(-1)
        cv.calculate()
        assert cv.result_verdict.text().startswith("NO RESULT")
        _assert_every_tab_readable(window, "no result")
    finally:
        window.close()


# ---------------------------------------------------------------------------
# 2. The user-data dialogs
# ---------------------------------------------------------------------------


def test_the_user_data_dialogs_are_readable(theme) -> None:
    registry = gh.curated_registry()
    dialogs = (
        AddGunDialog(set(registry.guns)),
        AddArmorDialog(set(registry.armors)),
        ManageUserEntriesDialog(load_warnings=(
            "guns/zz_bad.yaml: 1 validation error for Gun: caliber_in must be > 0",)),
    )
    problems: list[str] = []
    for dialog in dialogs:
        dialog.show()
        gh.app().processEvents()
        problems += [f"[{type(dialog).__name__}] {p}"
                     for p in gh.unreadable_text(dialog, minimum=MINIMUM_CONTRAST)]
        dialog.close()
    assert not problems, "\n".join(problems)


# ---------------------------------------------------------------------------
# 3. The source: no text colour without its background
# ---------------------------------------------------------------------------

_TEXT_COLOUR = re.compile(r"(?<![-\w])color\s*:", re.IGNORECASE)
_BACKGROUND = re.compile(r"background(-color)?\s*:", re.IGNORECASE)


def _string_literals(path: Path) -> list[tuple[int, str]]:
    """(line, text) of every string literal of a module, adjacent pieces of
    one concatenated literal joined."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [
        (node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]


@pytest.mark.parametrize("path", GUI_SOURCES, ids=lambda p: p.name)
def test_no_gui_module_sets_a_text_colour_without_its_background(path) -> None:
    """A `color:` in a style sheet or in rich text must come with the
    `background` it was chosen for, in the same declaration: such a pair
    reads the same on every theme. A `color:` alone is drawn on whatever the
    theme puts behind it."""
    offenders = [
        f"{path.name}:{line}: {' '.join(text.split())[:90]!r}"
        for line, text in _string_literals(path)
        if _TEXT_COLOUR.search(text) and not _BACKGROUND.search(text)
    ]
    assert not offenders, (
        "text colour without a background of its own (use the palette — "
        "view_common.secondary() — or one of view_common's banner styles):\n"
        + "\n".join(offenders)
    )


def test_the_gui_sources_were_found() -> None:
    names = {p.name for p in GUI_SOURCES}
    assert {"calc_view.py", "damage_view.py", "chart_view.py", "bearing_view.py",
            "main_window.py", "about_panel.py", "view_common.py",
            "user_data_dialogs.py", "manage_user_entries_dialog.py"} <= names
