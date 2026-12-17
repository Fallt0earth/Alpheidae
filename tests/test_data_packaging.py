"""Where the program finds its data, and the packaging metadata that has to
agree with it (pyproject.toml, CITATION.cff, the PyInstaller spec).
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

import pytest

import alpheidae
from alpheidae.data import packaging
from alpheidae.data.loader import DataRootMissingError, load_all

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _isolated_user_data(tmp_path_factory, monkeypatch) -> Path:
    """No test in this module can reach the real per-user data directory.

    (Module-local copy; the same fixture belongs in tests/conftest.py so it
    covers the whole suite.)
    """
    base = tmp_path_factory.mktemp("appdata")
    monkeypatch.setenv("APPDATA", str(base))           # Windows
    monkeypatch.setenv("XDG_DATA_HOME", str(base))     # Linux
    if sys.platform == "darwin":
        monkeypatch.setenv("HOME", str(base))
    assert base in packaging.user_data_root().parents
    return base


# ----- data_root() -------------------------------------------------------------


def test_data_root_in_a_source_checkout_is_the_repo_data_folder(monkeypatch) -> None:
    monkeypatch.delenv(packaging.DATA_DIR_ENV_VAR, raising=False)
    assert packaging.data_root() == REPO / "data"
    assert "source checkout" in packaging.describe_data_root_source()


def test_data_root_environment_variable_takes_precedence(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("ALPHEIDAE_DATA_DIR", str(tmp_path / "elsewhere"))
    assert packaging.DATA_DIR_ENV_VAR == "ALPHEIDAE_DATA_DIR"
    assert packaging.data_root() == tmp_path / "elsewhere"
    assert "ALPHEIDAE_DATA_DIR" in packaging.describe_data_root_source()
    # also in a frozen build
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "meipass"), raising=False)
    assert packaging.data_root() == tmp_path / "elsewhere"


def test_empty_environment_variable_is_ignored(monkeypatch) -> None:
    monkeypatch.setenv("ALPHEIDAE_DATA_DIR", "")
    assert packaging.data_root() == REPO / "data"


def test_data_root_in_a_frozen_build_is_under_meipass(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv(packaging.DATA_DIR_ENV_VAR, raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert packaging.data_root() == tmp_path / "data"
    assert "unpacked by the Alpheidae program" in packaging.describe_data_root_source()


def test_frozen_build_without_its_data_stops_with_a_clear_error(tmp_path, monkeypatch) -> None:
    """What a build that forgot the `datas` entries would do at start-up:
    an error that names the folder, not an empty registry."""
    monkeypatch.delenv(packaging.DATA_DIR_ENV_VAR, raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    with pytest.raises(DataRootMissingError) as excinfo:
        load_all(user_root=False)
    text = str(excinfo.value)
    assert str(tmp_path / "data") in text
    assert "unpacked by the Alpheidae program" in text


def test_non_editable_install_layout_stops_with_a_clear_error(tmp_path, monkeypatch) -> None:
    """In a regular `pip install`, packaging.py sits in site-packages and the
    folder three levels up holds no `data`. Simulate that location."""
    monkeypatch.delenv(packaging.DATA_DIR_ENV_VAR, raising=False)
    fake_module = tmp_path / "Lib" / "site-packages" / "alpheidae" / "data" / "packaging.py"
    fake_module.parent.mkdir(parents=True)
    fake_module.write_text("", encoding="utf-8")
    monkeypatch.setattr(packaging, "__file__", str(fake_module))
    assert packaging.data_root() == tmp_path / "Lib" / "data"
    with pytest.raises(DataRootMissingError) as excinfo:
        load_all(user_root=False)
    text = str(excinfo.value)
    assert "pip install -e" in text and "ALPHEIDAE_DATA_DIR" in text


def test_pyinstaller_spec_ships_every_folder_data_root_serves() -> None:
    spec = (REPO / "build" / "pyinstaller_app.spec").read_text(encoding="utf-8")
    for sub in ("armors", "guns", "range_tables", "drag_tables"):
        assert f'(str(DATA_DIR / "{sub}"),' in spec, sub
        assert f'"data/{sub}")' in spec, sub


# ----- migrate_legacy_user_data() ------------------------------------------------


def test_migration_with_unusable_appdata_reports_instead_of_raising(tmp_path, monkeypatch) -> None:
    """%APPDATA% pointing at a FILE used to raise FileExistsError out of
    run_gui(). The migration now reports the problem and lets start-up go on."""
    not_a_folder = tmp_path / "afile"
    not_a_folder.write_text("x", encoding="utf-8")
    monkeypatch.setenv("APPDATA", str(not_a_folder))
    monkeypatch.setattr("sys.platform", "win32")

    message = packaging.migrate_legacy_user_data()

    assert message is not None
    assert "cannot be used" in message
    assert str(not_a_folder / "alpheidae" / "user_data") in message
    assert "cannot be saved" in message
    assert not_a_folder.read_text(encoding="utf-8") == "x"
    # and the loader copes with the same situation (default user root)
    curated = tmp_path / "data"
    (curated / "armors").mkdir(parents=True)
    (curated / "guns").mkdir()
    registry = load_all(curated)
    assert registry.user_gun_ids == frozenset()
    assert registry.user_data_warnings == ()


def test_migration_failure_while_writing_the_marker_is_reported(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr("sys.platform", "win32")

    def failing_touch(self, *args, **kwargs):
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(Path, "touch", failing_touch)
    message = packaging.migrate_legacy_user_data()
    assert message is not None and "Permission denied" in message


# ----- packaging metadata --------------------------------------------------------


def _pyproject() -> dict:
    return tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))


def test_versions_agree() -> None:
    """pyproject.toml, the package and CITATION.cff name one version."""
    version = _pyproject()["project"]["version"]
    assert alpheidae.__version__ == version
    cff = (REPO / "CITATION.cff").read_text(encoding="utf-8")
    [cff_version] = re.findall(r"(?m)^version:\s*(\S+)\s*$", cff)
    assert cff_version.strip("\"'") == version


def test_declared_package_data_exists() -> None:
    """Every package-data pattern matches at least one file (`py.typed` was
    listed for years without existing)."""
    package_data = _pyproject()["tool"]["setuptools"]["package-data"]
    for package, patterns in package_data.items():
        package_dir = REPO / "src" / Path(*package.split("."))
        for pattern in patterns:
            assert list(package_dir.glob(pattern)), f"{package}: {pattern} matches nothing"


def test_license_is_stated_consistently() -> None:
    """The repository is CC BY-NC 4.0; nothing in the packaging says otherwise."""
    assert _pyproject()["project"]["license"]["text"] == "CC-BY-NC-4.0"
    license_head = (REPO / "LICENSE").read_text(encoding="utf-8")[:400]
    assert "Attribution-NonCommercial 4.0 International" in license_head
