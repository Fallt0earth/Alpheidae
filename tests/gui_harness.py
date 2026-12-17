"""Harness shared by the GUI tests (tests/test_smoke_gui.py, tests/test_gui_*.py).

Two guarantees, both made HERE so that no GUI test has to remember them:

1. Qt runs on the offscreen platform — the environment variable is set when
   this module is imported, which every GUI test module does, and that is
   before any QApplication exists (the platform is chosen when the
   application object is created).

2. No GUI test can read or write the real per-user data directory
   (`%APPDATA%\\alpheidae` on Windows): the autouse fixture
   `isolated_user_data` points the user-data location at a fresh temporary
   directory for every test. A GUI test module gets it by importing it:

       from tests.gui_harness import isolated_user_data  # noqa: F401

   tests/conftest.py carries the same redirection for the whole suite; the
   GUI modules — the ones that open windows whose menus save, delete and
   reload user data — keep their own so that the guarantee travels with them.

The rest are plain helpers, not fixtures: registries with one known
difference from the shipped data, drivers for the windows, readers of what
the windows DISPLAY, and the measurement of text contrast on rendered
widgets (for the light / dark theme tests).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import dataclasses
import functools
import re
import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPalette
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QCheckBox,
    QComboBox,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QRadioButton,
    QTableWidget,
    QTextEdit,
    QToolButton,
    QWidget,
)

from alpheidae.calc.kernels import ShotInputs
from alpheidae.data.loader import load_all
from alpheidae.data.registry import RegistryBundle
from alpheidae.geometry.compound_angle import (
    DetailedAngleInputs,
    reduce_to_net_obliquity,
)
from alpheidae.gui.main_window import MainWindow

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"

#: `shot_as_entered(body_weight_lb=RECORD)`: take the shell record's value.
RECORD = object()


@pytest.fixture(autouse=True)
def isolated_user_data(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Point the per-user data directory at an empty temporary directory.

    `alpheidae.data.packaging.user_data_root()` (and the legacy v1.7 root)
    read `%APPDATA%` on Windows, `$XDG_DATA_HOME` on Linux and the home
    directory on macOS. With these redirected, a window whose Data menu
    saves, deletes or reloads user entries works inside `tmp_path` only.
    Returns the directory that stands in for `%APPDATA%`.
    """
    root = tmp_path / "appdata"
    root.mkdir()
    monkeypatch.setenv("APPDATA", str(root))
    monkeypatch.setenv("XDG_DATA_HOME", str(root))
    if sys.platform == "darwin":
        monkeypatch.setenv("HOME", str(root))
    return root


def app() -> QApplication:
    """The one QApplication of the test process."""
    return QApplication.instance() or QApplication(["alpheidae-tests"])


@functools.lru_cache(maxsize=1)
def curated_registry() -> RegistryBundle:
    """The data shipped in the repository, without any user data."""
    return load_all(DATA_DIR, user_root=False)


# ----- Registries with one known difference -----------------------------------
#
# The curated data changes (body weights get sourced, range tables are added).
# A test that needs a particular property of a record — "this shell has no
# body weight", "there is no range table" — states it by deriving a registry
# that has it, instead of relying on which curated record happens to.


def with_shell(
    registry: RegistryBundle, gun_id: str, shell_id: str, **updates: object,
) -> RegistryBundle:
    """The registry with one shell record changed in the given fields."""
    gun = registry.guns[gun_id]
    assert any(s.id == shell_id for s in gun.shells), f"{shell_id!r} not in {gun_id!r}"
    shells = [s.model_copy(update=updates) if s.id == shell_id else s for s in gun.shells]
    return dataclasses.replace(
        registry, guns={**registry.guns, gun_id: gun.model_copy(update={"shells": shells})})


def without_range_tables(registry: RegistryBundle) -> RegistryBundle:
    """The registry with no range table at all."""
    return dataclasses.replace(registry, range_tables={})


def with_only_range_table(
    registry: RegistryBundle, table_id: str, **updates: object,
) -> RegistryBundle:
    """The registry with a single range table: `table_id`, changed in the
    given fields (for example `mv_fps`, to make it a table for another
    muzzle velocity)."""
    table = registry.range_tables[table_id].model_copy(update=updates)
    return dataclasses.replace(registry, range_tables={table.id: table})


def main_window(registry: RegistryBundle | None = None) -> MainWindow:
    """A fresh MainWindow on the curated registry (or the one given)."""
    app()
    return MainWindow(registry if registry is not None else curated_registry())


def select(combo: QComboBox, data: object) -> None:
    """Select the combo entry whose item data is `data`; fail if absent."""
    index = combo.findData(data)
    assert index >= 0, f"{data!r} is not in the list ({combo.count()} entries)"
    combo.setCurrentIndex(index)


def shot_as_entered(
    registry: RegistryBundle,
    gun_id: str,
    shell_id: str,
    armor_id: str,
    *,
    v_fps: float,
    aof_deg: float,
    thickness_in: float,
    body_weight_lb: object = RECORD,
    angles: dict[str, object] | None = None,
    **facehard_answers: object,
) -> ShotInputs:
    """The shot a set of Calculation-tab entries describes, assembled HERE,
    independently of the view: detailed angle mode, the reducer applied to
    the angle of fall and `angles` (DetailedAngleInputs fields), weight as
    fired, the record's body weight unless one is given. Tests compute this
    shot with the calc layer and compare the numbers with what the tab
    displays."""
    gun = registry.guns[gun_id]
    shell = registry.shell(gun_id, shell_id)
    breakdown = reduce_to_net_obliquity(
        DetailedAngleInputs(angle_of_fall_deg=aof_deg, **(angles or {})))
    return ShotInputs(
        projectile_diameter_in=gun.caliber_in,
        projectile_weight_lb=shell.weight_lb,
        projectile_body_weight_lb=(
            shell.body_weight_lb if body_weight_lb is RECORD else body_weight_lb),
        striking_velocity_fps=v_fps,
        obliquity_deg=breakdown.theta_net_deg,
        plate_thickness_in=thickness_in,
        armor=registry.armors[armor_id],
        shell=shell,
        obliquity_breakdown=breakdown,
        **facehard_answers,
    )


def one_line(text: str) -> str:
    """A caption without the line breaks put in to keep it narrow."""
    return " ".join(text.split())


def shown(widget) -> bool:
    """True when the widget is not explicitly hidden. (Without `show()` on
    the top-level window `isVisible()` is False for everything, so tests ask
    whether the widget itself was hidden.)"""
    return not widget.isHidden()


def manual_shot(cv, *, v_fps: float, aof_deg: float) -> None:
    """Enter striking velocity and angle of fall by hand on the Calc tab."""
    cv.override_check.setChecked(True)
    cv.vstrike_manual.setValue(v_fps)
    cv.aof_manual.setValue(aof_deg)


def result_pane(cv) -> dict[str, str]:
    """Everything the Calculation tab's result pane displays, by name."""
    return {
        "nbl": cv.result_nbl.text(),
        "nbl_bracket": cv.result_nbl_bracket.text(),
        "hbl": cv.result_hbl.text(),
        "hbl_bracket": cv.result_hbl_bracket.text(),
        "vstrike": cv.result_vstrike.text(),
        "pct": cv.result_pct.text(),
        "verdict": cv.result_verdict.text(),
        "banner": cv.banner.text() if shown(cv.banner) else "",
        "warning": cv.warn_banner.text() if shown(cv.warn_banner) else "",
        "citations": cv.citations_label.text(),
        "audit": cv.audit_text.toPlainText(),
    }


def displayed_text(cv) -> str:
    """All text of the result pane in one string (for "never shows X")."""
    return "\n".join(result_pane(cv).values())


def table_row(table: QTableWidget, row: int) -> list[str]:
    return [table.item(row, c).text() for c in range(table.columnCount())]


def table_column(table: QTableWidget, column: int) -> list[str]:
    return [table.item(r, column).text() for r in range(table.rowCount())]


class MessageBoxes:
    """What the code under test showed in message boxes, instead of the
    boxes themselves (a modal box would block an unattended test)."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []   # (kind, title, text)

    def of_kind(self, kind: str) -> list[str]:
        return [text for k, _title, text in self.calls if k == kind]

    @property
    def texts(self) -> list[str]:
        return [text for _k, _title, text in self.calls]


def capture_message_boxes(monkeypatch: pytest.MonkeyPatch) -> MessageBoxes:
    """Replace QMessageBox.information / warning / critical with recorders."""
    boxes = MessageBoxes()

    def recorder(kind: str):
        def show(_parent, title, text, *_args, **_kwargs):
            boxes.calls.append((kind, str(title), str(text)))
            return QMessageBox.StandardButton.Ok
        return staticmethod(show)

    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, recorder(kind))

    kinds = {
        QMessageBox.Icon.Information: "information",
        QMessageBox.Icon.Warning: "warning",
        QMessageBox.Icon.Critical: "critical",
    }

    def exec_recorded(box: QMessageBox) -> int:
        # A box built as an object and shown with exec(): its text and the
        # scrolling details behind "Show Details…" are what the user can read.
        text = box.text()
        if box.detailedText():
            text += "\n" + box.detailedText()
        boxes.calls.append((kinds.get(box.icon(), "other"), box.windowTitle(), text))
        return int(QMessageBox.StandardButton.Ok.value)

    monkeypatch.setattr(QMessageBox, "exec", exec_recorded)
    return boxes


# ----- Is the text readable? ---------------------------------------------------
#
# The program runs on light and on dark desktop themes. These helpers render a
# widget and measure, on the pixels, the contrast between its text and what is
# behind it (WCAG 2 contrast ratio: 1 = invisible, 21 = black on white).


def theme_palette(dark: bool) -> QPalette:
    """A complete light or dark palette, the same on every machine."""
    window, base, text = (
        ("#202020", "#2b2b2b", "#ffffff") if dark else ("#f0f0f0", "#ffffff", "#000000"))
    palette = QPalette()
    roles = QPalette.ColorRole
    for role, colour in (
        (roles.Window, window), (roles.WindowText, text),
        (roles.Base, base), (roles.AlternateBase, "#323232" if dark else "#e9e9e9"),
        (roles.Text, text), (roles.Button, "#333333" if dark else "#e1e1e1"),
        (roles.ButtonText, text), (roles.ToolTipBase, base), (roles.ToolTipText, text),
        (roles.Highlight, "#3a6ea5"), (roles.HighlightedText, "#ffffff"),
        (roles.Link, "#6ea8fe" if dark else "#0000ee"),
        (roles.LinkVisited, "#c58af9" if dark else "#551a8b"),
    ):
        palette.setColor(role, QColor(colour))
    # Qt's own default for subdued text: the text colour at half strength.
    subdued = QColor(text)
    subdued.setAlpha(128)
    palette.setColor(roles.PlaceholderText, subdued)
    return palette


def _luminance(rgb: int) -> float:
    def channel(value: int) -> float:
        c = value / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (0.2126 * channel((rgb >> 16) & 0xFF) + 0.7152 * channel((rgb >> 8) & 0xFF)
            + 0.0722 * channel(rgb & 0xFF))


def contrast_ratio(rgb_a: int, rgb_b: int) -> float:
    """WCAG 2 contrast ratio of two 0xRRGGBB colours."""
    lighter, darker = sorted((_luminance(rgb_a), _luminance(rgb_b)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def rendered_colours(widget: QWidget, *, skip_left: int = 0, inset: int = 3) -> dict[int, int]:
    """0xRRGGBB -> pixel count of a widget as it is drawn, leaving out a
    frame of `inset` pixels (borders) and `skip_left` pixels on the left (a
    check-box indicator)."""
    image = widget.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    pixels = np.frombuffer(image.constBits(), dtype=np.uint32).reshape(
        image.height(), image.bytesPerLine() // 4)[:, :image.width()]
    inner = pixels[inset:image.height() - inset, inset + skip_left:image.width() - inset]
    if inner.size == 0:
        return {}
    values, counts = np.unique(inner & 0xFFFFFF, return_counts=True)
    return {int(v): int(n) for v, n in zip(values, counts, strict=True)}


def text_contrast(widget: QWidget, *, skip_left: int = 0) -> tuple[float, int, int] | None:
    """(contrast, text colour, background colour) of a widget as drawn: the
    background is the colour covering most of it, the text the colour that
    stands out most from it. None when nothing but background is drawn."""
    colours = rendered_colours(widget, skip_left=skip_left)
    if len(colours) < 2:
        return None
    background = max(colours, key=colours.get)
    marks = [c for c, n in colours.items() if c != background and n >= 3]
    if not marks:
        return None
    text = max(marks, key=lambda c: contrast_ratio(c, background))
    return contrast_ratio(text, background), text, background


def unreadable_text(root: QWidget, *, minimum: float = 3.0) -> list[str]:
    """Every piece of text under `root` that is shown, enabled and drawn with
    a contrast below `minimum`: a description of each, empty when all is
    readable. Looks at labels, buttons / check boxes and text boxes — and, for
    rich-text labels, at every colour the markup itself sets."""
    problems: list[str] = []

    def describe(widget: QWidget, text: str) -> str:
        name = widget.objectName() or type(widget).__name__
        return f"{name} {' '.join(text.split())[:60]!r}"

    for widget in root.findChildren(QWidget):
        if not widget.isVisibleTo(root) or not widget.isEnabled():
            continue
        if widget.width() < 8 or widget.height() < 8:
            continue
        skip_left = 0
        if isinstance(widget, QLabel):
            text, target = widget.text(), widget
        elif isinstance(widget, QAbstractButton):
            if isinstance(widget, QToolButton) and (
                    widget.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly):
                continue                  # an icon, not text (chart toolbars)
            text, target = widget.text(), widget
            if isinstance(widget, (QCheckBox, QRadioButton)):
                skip_left = 22            # the indicator has colours of its own
        elif isinstance(widget, (QPlainTextEdit, QTextEdit)):
            text, target = widget.toPlainText(), widget.viewport()
        else:
            continue
        if not text.strip():
            continue
        measured = text_contrast(target, skip_left=skip_left)
        if measured is None:
            continue
        contrast, colour, background = measured
        if contrast < minimum:
            problems.append(
                f"{describe(widget, text)}: text #{colour:06x} on #{background:06x} "
                f"= {contrast:.2f}:1")
        if isinstance(widget, QLabel):
            # A rich-text label can colour one passage by itself.
            for declared in _markup_colours(text):
                ratio = contrast_ratio(declared, background)
                if ratio < minimum:
                    problems.append(
                        f"{describe(widget, text)}: markup colour #{declared:06x} on "
                        f"#{background:06x} = {ratio:.2f}:1")
    return problems


def _markup_colours(text: str) -> list[int]:
    """Colours set inside rich text (`color:#666`, `<font color=...>`)."""
    found = []
    for match in re.finditer(
            r"(?<![-\w])color\s*[:=]\s*['\"]?\s*(#[0-9a-fA-F]{3,8}|[a-zA-Z]+)", text):
        colour = QColor(match.group(1))
        if colour.isValid():
            found.append(colour.rgb() & 0xFFFFFF)
    return found
