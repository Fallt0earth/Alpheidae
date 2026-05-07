"""Entry point: `python -m navpen` launches the PySide6 GUI."""

from __future__ import annotations


def main() -> int:
    from navpen.gui.app import run_gui

    return run_gui()


if __name__ == "__main__":
    raise SystemExit(main())
