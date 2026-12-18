"""QApplication entrypoint for the Alpheidae GUI."""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from alpheidae import __version__
from alpheidae.ballistics.kd import estimate_at_range
from alpheidae.data.loader import DataValidationError, load_all
from alpheidae.data.packaging import (
    migrate_legacy_user_data,
    on_disk_path,
    package_family_name,
    user_data_root,
)
from alpheidae.gui.main_window import MainWindow
from alpheidae.resources import resource_path


def _load_app_icon() -> QIcon:
    """Locate the bundled icon via importlib.resources.

    Works identically in editable installs and PyInstaller-frozen builds —
    `files()` resolves to the package's on-disk siblings either way.
    """
    # Prefer the multi-resolution .ico on Windows for crisp small sizes;
    # fall back to the .png on platforms where .ico is awkward.
    for name in ("alpheidae.ico", "alpheidae.png"):
        path = resource_path(name)
        if path is not None:
            return QIcon(str(path))
    return QIcon()  # silent fallback — Qt uses default if empty


def _startup_failure(what: str, detail: str) -> None:
    """Say why the application cannot start.

    The frozen build has no console (`console=False`), so a message printed
    to stderr alone would leave the user with a program that silently does
    not open; a dialog is shown as well.
    """
    if sys.stderr is not None:
        print(f"{what}:\n{detail}", file=sys.stderr)
    QMessageBox.critical(
        None, "Alpheidae cannot start",
        f"{what}.\n\n{detail}",
    )


def open_main_window() -> MainWindow | None:
    """Load the data and show the main window.

    Returns None — after telling the user why, in a dialog and on stderr —
    when the curated data cannot be loaded. Needs a running QApplication.
    User-data files that failed to load do not stop the program: they are
    listed in a dialog once the window is up, and the status bar keeps an
    indicator.
    """
    # One-shot migration from v1.7 ($APPDATA\\facehard2\\user_data) into the
    # new alpheidae location. Idempotent — writes a marker on completion
    # so subsequent launches are a no-op stat() check. It reports a user-data
    # folder it cannot use as a message instead of raising.
    migration_msg = migrate_legacy_user_data()

    try:
        registry = load_all()
    except DataValidationError as e:
        _startup_failure("The data files could not be loaded", str(e))
        return None
    except OSError as e:
        _startup_failure("A data file could not be read", str(e))
        return None

    window = MainWindow(registry)
    if migration_msg:
        # Surface the migration via the status bar so the historian sees
        # confirmation that v1.7 saved entries carried forward.
        window.statusBar().showMessage(migration_msg, 15000)
    window.show()
    if registry.user_data_warnings:
        # User files that did not load: say which and why, once the window is
        # up (the status bar keeps a permanent indicator afterwards).
        window.show_user_data_warnings()
    return window


#: `Alpheidae.exe --self-check report.txt` (or `python -m alpheidae
#: --self-check report.txt`): start, check and exit, with nobody at the screen.
SELF_CHECK_FLAG = "--self-check"


def _package_user_data_line() -> str:
    """Where the user's saved entries are on disk when the program runs as an
    installed package (`packaging.on_disk_path`); nothing is written."""
    seen = user_data_root()
    actual = on_disk_path(seen)
    how = "as the program sees it" if actual == seen else "redirected by Windows"
    return f"package user data: {actual} ({how})"


def self_check(report_path: Path) -> int:
    """Unattended start-up check, for a packaged build above all.

    Loads the shipped data, builds the main window WITHOUT showing it, and
    does what a first-time user does: Calculate on the start-up shot, plot
    it against range, sweep it round the compass. It also runs the KD-table
    estimator once, so that every heavy dependency of the packaged program
    (Qt, matplotlib, SciPy) has been used. What it found goes to
    `report_path` - the packaged program has no console to print to.

    Returns 0 when every step gave a result, 1 otherwise; the report says
    which step did not. Needs a running QApplication. The numbers in the
    report are for comparing a packaged build with a run from source of the
    same commit: the two must agree exactly.
    """
    lines = [
        f"Alpheidae {__version__} self-check",
        f"packaged build: {'yes' if getattr(sys, 'frozen', False) else 'no (run from source)'}",
        f"package identity: {package_family_name() or 'none'}",
    ]
    checks: dict[str, bool] = {}
    try:
        if package_family_name() is not None:
            lines.append(_package_user_data_line())
        registry = load_all(user_root=False)
        lines.append(
            f"data: {len(registry.armors)} armors, {len(registry.guns)} guns, "
            f"{len(registry.range_tables)} range tables")
        checks["icon"] = not _load_app_icon().isNull()
        lines.append(f"application icon: {'found' if checks['icon'] else 'MISSING'}")

        window = MainWindow(registry)
        view = window.calc_view
        gun_id, shell_id = view.gun_combo.currentData(), view.shell_combo.currentData()
        lines.append(
            f"start-up shot: {gun_id} / {shell_id} against "
            f"{view.armor_combo.currentData()}, kernel {view.kernel_combo.currentText()}")

        view.calc_button.click()
        nbl = view.result_nbl.text()
        checks["calculation"] = any(ch.isdigit() for ch in nbl)
        lines.append(f"Navy limit shown: {nbl}")
        lines.append(f"verdict shown: {view.result_verdict.text()}")

        view.plot_button.click()
        curves = sum(len(ax.lines) for ax in window.chart_view.figure.axes)
        window.chart_view.canvas.draw()
        checks["chart"] = curves > 0
        lines.append(f"chart against range: {curves} curves drawn")

        view.sweep_button.click()
        bearings = window.bearing_view.table.rowCount()
        window.bearing_view.canvas.draw()
        checks["bearing sweep"] = bearings > 0
        lines.append(f"bearing sweep: {bearings} bearings")

        gun = registry.guns[gun_id]
        shell = next(sh for sh in gun.shells if sh.id == shell_id)
        estimate = estimate_at_range(
            caliber_mm=gun.caliber_mm, mass_kg=shell.weight_kg,
            mv_fps=shell.new_gun_mv_fps, range_yd=20000.0, nation=gun.nation)
        checks["KD estimator"] = estimate.vstrike_fps > 0
        lines.append(
            f"KD estimator at 20,000 yd: {estimate.vstrike_fps:.1f} fps, "
            f"angle of fall {estimate.aof_deg:.2f} deg")
        window.close()
    except Exception as exc:        # the report file is the only channel there is
        checks["an error stopped it"] = False
        lines.append(f"FAILED with {type(exc).__name__}: {exc}")
        lines.append(traceback.format_exc())
    failed = [name for name, passed in checks.items() if not passed]
    ok = bool(checks) and not failed
    lines.append("RESULT: OK" if ok else "RESULT: FAILED" + (
        f" ({', '.join(failed)})" if failed else ""))
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if ok else 1


def run_gui(argv: list[str] | None = None) -> int:
    """Entry point: load data, open MainWindow, run the Qt event loop.

    With `--self-check <file>` it does the unattended check instead and
    exits (see `self_check`)."""
    argv = argv if argv is not None else sys.argv
    report: Path | None = None
    if SELF_CHECK_FLAG in argv:
        at = argv.index(SELF_CHECK_FLAG)
        if at + 1 >= len(argv):
            return 2                                  # no file named
        report = Path(argv[at + 1])
        argv = argv[:at] + argv[at + 2:]
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName("Alpheidae")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(_load_app_icon())

    if report is not None:
        return self_check(report)

    window = open_main_window()
    if window is None:
        return 2
    return app.exec()
