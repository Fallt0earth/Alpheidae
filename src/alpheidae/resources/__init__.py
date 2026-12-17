"""Bundled icon and graphical resources.

Loaded at runtime via `importlib.resources` so the same code path works
in editable installs (`pip install -e .`) and PyInstaller-frozen builds
(_MEIPASS extraction).

`alpheidae.png` / `alpheidae.ico` are derived from the logo master in
`assets/branding/` by `tools/make_icons.py` — regenerate them with that
script rather than editing them by hand.
"""

from __future__ import annotations

from importlib.resources import as_file, files
from pathlib import Path


def resource_path(name: str) -> Path | None:
    """Filesystem path of a bundled resource, or None if it is missing.

    Both supported layouts (editable/regular install and the PyInstaller
    one-file build) keep resources as real files on disk, so the path stays
    valid after the `as_file` context exits.
    """
    candidate = files(__name__) / name
    if not candidate.is_file():
        return None
    with as_file(candidate) as path:
        return Path(path)
