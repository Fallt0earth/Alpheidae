"""QApplication entrypoint for the Alpheidae GUI."""

from __future__ import annotations

import sys
from importlib.resources import as_file, files

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from alpheidae import __version__
from alpheidae.data.loader import DataValidationError, load_all
from alpheidae.data.packaging import migrate_legacy_user_data
from alpheidae.gui.main_window import MainWindow


def _load_app_icon() -> QIcon:
    """Locate the bundled icon via importlib.resources.

    Works identically in editable installs and PyInstaller-frozen builds —
    `files()` resolves to the package's on-disk siblings either way.
    """
    pkg = files("alpheidae.resources")
    # Prefer the multi-resolution .ico on Windows for crisp small sizes;
    # fall back to the .png on platforms where .ico is awkward.
    for name in ("alpheidae.ico", "alpheidae.png"):
        candidate = pkg / name
        if candidate.is_file():
            with as_file(candidate) as path:
                return QIcon(str(path))
    return QIcon()  # silent fallback — Qt uses default if empty


def run_gui(argv: list[str] | None = None) -> int:
    """Entry point: load data, open MainWindow, run the Qt event loop."""
    argv = argv if argv is not None else sys.argv
    app = QApplication(argv)
    app.setApplicationName("Alpheidae")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(_load_app_icon())

    # One-shot migration from v1.7 ($APPDATA\facehard2\user_data) into the
    # new alpheidae location. Idempotent — writes a marker on completion
    # so subsequent launches are a no-op stat() check.
    migration_msg = migrate_legacy_user_data()

    try:
        registry = load_all()
    except DataValidationError as e:
        # In a production launch we'd show a native error dialog; for v1 print
        # to stderr and exit non-zero.
        print(f"Data validation failed:\n{e}", file=sys.stderr)
        return 2

    window = MainWindow(registry)
    if migration_msg:
        # Surface the migration via the status bar so the historian sees
        # confirmation that v1.7 saved entries carried forward.
        window.statusBar().showMessage(migration_msg, 15000)
    window.show()
    return app.exec()
