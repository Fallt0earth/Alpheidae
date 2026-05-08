"""QApplication entrypoint for the Naval Penetration Simulator GUI."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from facehard2 import __version__
from facehard2.data.loader import DataValidationError, load_all
from facehard2.gui.main_window import MainWindow


def run_gui(argv: list[str] | None = None) -> int:
    """Entry point: load data, open MainWindow, run the Qt event loop."""
    argv = argv if argv is not None else sys.argv
    app = QApplication(argv)
    app.setApplicationName("Naval Penetration Simulator")
    app.setApplicationVersion(__version__)

    try:
        registry = load_all()
    except DataValidationError as e:
        # In a production launch we'd show a native error dialog; for v1 print
        # to stderr and exit non-zero.
        print(f"Data validation failed:\n{e}", file=sys.stderr)
        return 2

    window = MainWindow(registry)
    window.show()
    return app.exec()
