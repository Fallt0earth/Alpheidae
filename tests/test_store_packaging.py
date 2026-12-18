"""The Microsoft Store (MSIX) build: the parts that need no Windows SDK.

`build/make_msix.py` freezes the program as a folder, wraps it in a package
layout and packs it with makeappx. What can be checked here without the SDK
or a registered package: the package version, the identity file, the
manifest it renders, the logo files the manifest refers to, and the rule for
where a packaged program's user data really is on disk
(`packaging.on_disk_path`, established by experiment on a registered
package - see its docstring).
"""

from __future__ import annotations

import importlib.util
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image

from alpheidae.data import packaging

REPO = Path(__file__).resolve().parents[1]
NS = {
    "f": "http://schemas.microsoft.com/appx/manifest/foundation/windows10",
    "uap": "http://schemas.microsoft.com/appx/manifest/uap/windows10",
    "uap3": "http://schemas.microsoft.com/appx/manifest/uap/windows10/3",
    "desktop": "http://schemas.microsoft.com/appx/manifest/desktop/windows10",
    "rescap": "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities",
}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def make_msix():
    return _load("make_msix_under_test", REPO / "build" / "make_msix.py")


@pytest.fixture(scope="module")
def make_icons():
    return _load("make_icons_under_test", REPO / "tools" / "make_icons.py")


# ----------------------------------------------------------------- version


@pytest.mark.parametrize(("version", "expected"), [
    ("2.1.0", "2.1.0.0"), ("2.2", "2.2.0.0"), ("3", "3.0.0.0"), ("2.10.65535", "2.10.65535.0"),
])
def test_package_version_has_four_parts_and_a_zero_revision(make_msix, version, expected) -> None:
    assert make_msix.msix_version(version) == expected


@pytest.mark.parametrize("version", ["0.9.0", "2.1.0.1", "2.1.0rc1", "2.1.65536", "", "v2.1"])
def test_a_version_the_store_would_not_take_is_refused(make_msix, version) -> None:
    with pytest.raises(ValueError):
        make_msix.msix_version(version)


def test_the_package_version_is_the_programs_version(make_msix) -> None:
    import alpheidae

    assert make_msix.msix_version(make_msix.app_version()) == alpheidae.__version__ + ".0"


# ---------------------------------------------------------------- identity


def test_without_an_identity_file_the_development_identity_is_used(make_msix, tmp_path) -> None:
    identity, for_store = make_msix.load_identity(tmp_path / "identity.json")
    assert identity == make_msix.DEV_IDENTITY and for_store is False


def test_the_identity_file_is_read_and_checked(make_msix, tmp_path) -> None:
    path = tmp_path / "identity.json"
    good = {"name": "12345Someone.Alpheidae",
            "publisher": "CN=0A1B2C3D-0000-1111-2222-333344445555",
            "publisher_display_name": "Someone & Co"}
    path.write_text(json.dumps(good), encoding="utf-8")
    assert make_msix.load_identity(path) == (good, True)
    for broken in ({**good, "publisher": "0A1B2C3D"}, {**good, "name": "has spaces"},
                   {**good, "publisher_display_name": "  "},
                   {k: v for k, v in good.items() if k != "name"}):
        path.write_text(json.dumps(broken), encoding="utf-8")
        with pytest.raises(ValueError):
            make_msix.load_identity(path)


def test_the_example_identity_file_has_the_fields_the_build_reads(make_msix) -> None:
    example = json.loads((REPO / "build" / "msix" / "identity.example.json").read_text("utf-8"))
    assert set(make_msix.IDENTITY_KEYS) <= set(example)


# ---------------------------------------------------------------- manifest


def _manifest(make_msix, identity=None, version="2.1.0") -> ET.Element:
    text = make_msix.render_manifest(
        make_msix.TEMPLATE.read_text(encoding="utf-8"), identity or make_msix.DEV_IDENTITY, version)
    assert "{{" not in text
    return ET.fromstring(text.encode("utf-8"))


def test_the_manifest_carries_the_identity_and_version_it_is_given(make_msix) -> None:
    identity = {"name": "12345Someone.Alpheidae",
                "publisher": "CN=0A1B2C3D-0000-1111-2222-333344445555",
                "publisher_display_name": 'Someone & "Co" <Ltd>'}
    root = _manifest(make_msix, identity, "2.2.0")
    ident = root.find("f:Identity", NS)
    assert ident.attrib == {"Name": identity["name"], "Publisher": identity["publisher"],
                            "Version": "2.2.0.0", "ProcessorArchitecture": "x64"}
    # Escaped on the way in, intact on the way out.
    assert root.findtext("f:Properties/f:PublisherDisplayName", namespaces=NS) == (
        identity["publisher_display_name"])
    assert root.findtext("f:Properties/f:DisplayName", namespaces=NS) == "Alpheidae"


def test_the_manifest_describes_a_full_trust_desktop_program(make_msix) -> None:
    root = _manifest(make_msix)
    app = root.find("f:Applications/f:Application", NS)
    assert app.attrib["Executable"] == r"Alpheidae\Alpheidae.exe"
    assert app.attrib["EntryPoint"] == "Windows.FullTrustApplication"
    capabilities = [c.attrib["Name"] for c in root.find("f:Capabilities", NS)]
    assert capabilities == ["runFullTrust"]          # and nothing else is asked for
    family = root.find("f:Dependencies/f:TargetDeviceFamily", NS)
    assert family.attrib["Name"] == "Windows.Desktop"
    alias = root.find(".//desktop:ExecutionAlias", NS)
    assert alias.attrib["Alias"] == make_msix.ALIAS == "alpheidae.exe"


def test_every_logo_the_manifest_names_is_generated(make_msix, make_icons) -> None:
    root = _manifest(make_msix)
    visual = root.find(".//uap:VisualElements", NS)
    named = {root.findtext("f:Properties/f:Logo", namespaces=NS),
             visual.attrib["Square150x150Logo"], visual.attrib["Square44x44Logo"],
             root.find(".//uap:DefaultTile", NS).attrib["Wide310x150Logo"]}
    generated = set(make_icons.msix_asset_names())
    for logo in named:
        folder, _, filename = logo.rpartition("\\")
        assert folder == "Assets"
        stem = filename.removesuffix(".png")
        # The manifest names the logo without a qualifier; the resource index
        # resolves it to one of the scale-qualified files.
        for scale in make_icons.MSIX_SCALES:
            assert f"{stem}.scale-{scale}.png" in generated, logo


def test_the_logo_files_have_the_sizes_their_names_say(make_icons, tmp_path) -> None:
    master = tmp_path / "master.png"
    art = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
    art.paste((20, 120, 140, 255), (60, 60, 540, 540))
    art.save(master)
    written = make_icons.build_msix_assets(master, tmp_path / "Assets")
    assert sorted(p.name for p in written) == sorted(make_icons.msix_asset_names())
    for path in written:
        with Image.open(path) as im:
            if ".targetsize-" in path.name:
                size = int(path.name.split(".targetsize-")[1].split("_")[0].split(".")[0])
                assert im.size == (size, size), path.name
            else:
                base, scale = path.name.split(".scale-")
                width, height = make_icons.MSIX_SCALED[base][0]
                factor = int(scale.removesuffix(".png"))
                assert im.size == (width * factor // 100, height * factor // 100), path.name
            assert im.mode == "RGBA" and im.getchannel("A").getextrema()[1] == 255


def test_the_freeze_specification_has_the_folder_layout_the_package_wraps() -> None:
    spec = (REPO / "build" / "pyinstaller_app.spec").read_text(encoding="utf-8")
    assert 'os.environ.get("ALPHEIDAE_BUILD_LAYOUT"' in spec and "COLLECT(" in spec


# ------------------------------------------------ where user data really is


def _packaged(monkeypatch, tmp_path, family="Someone.Alpheidae_abc123") -> tuple[Path, Path]:
    roaming, local = tmp_path / "Roaming", tmp_path / "Local"
    roaming.mkdir()
    local.mkdir()
    monkeypatch.setenv("APPDATA", str(roaming))
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.setattr(packaging, "package_family_name", lambda: family)
    return roaming, local


def test_unpackaged_the_path_is_what_it_is(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(packaging, "package_family_name", lambda: None)
    path = tmp_path / "Roaming" / "alpheidae" / "user_data" / "guns" / "x.yaml"
    assert packaging.on_disk_path(path) == path


def test_this_test_process_has_no_package_identity() -> None:
    """Asked of Windows itself; a Store-installed Python would have one."""
    assert packaging.package_family_name() is None or "Python" in packaging.package_family_name()


def test_packaged_a_folder_not_yet_created_will_be_in_the_package_cache(
    monkeypatch, tmp_path,
) -> None:
    roaming, local = _packaged(monkeypatch, tmp_path)
    seen = roaming / "alpheidae" / "user_data" / "guns" / "x.yaml"
    assert packaging.on_disk_path(seen) == (
        local / "Packages" / "Someone.Alpheidae_abc123" / "LocalCache" / "Roaming"
        / "alpheidae" / "user_data" / "guns" / "x.yaml")


def test_packaged_an_existing_file_is_where_windows_says_it_is(monkeypatch, tmp_path) -> None:
    roaming, _ = _packaged(monkeypatch, tmp_path)
    existing = roaming / "alpheidae" / "user_data" / "guns" / "x.yaml"
    existing.parent.mkdir(parents=True)
    existing.write_text("id: X\n", encoding="utf-8")
    assert packaging.on_disk_path(existing) == existing.resolve()


def test_packaged_a_new_file_in_a_folder_that_exists_goes_where_that_folder_is(
    monkeypatch, tmp_path,
) -> None:
    """A folder left by an unpackaged copy of the program is written in place."""
    roaming, _ = _packaged(monkeypatch, tmp_path)
    (roaming / "alpheidae" / "user_data").mkdir(parents=True)
    new = roaming / "alpheidae" / "user_data" / "guns" / "x.yaml"
    assert packaging.on_disk_path(new) == (roaming / "alpheidae" / "user_data").resolve() / "guns" / "x.yaml"


def test_packaged_paths_outside_appdata_are_left_alone(monkeypatch, tmp_path) -> None:
    _packaged(monkeypatch, tmp_path)
    elsewhere = tmp_path / "Documents" / "export.csv"
    assert packaging.on_disk_path(elsewhere) == elsewhere


# --------------------------------------------------- third-party notices


@pytest.fixture(scope="module")
def notices_tool():
    return _load("make_third_party_notices_under_test",
                 REPO / "tools" / "make_third_party_notices.py")


def test_the_notices_name_every_runtime_dependency_and_carry_the_lgpl(notices_tool) -> None:
    """A frozen build carries these libraries inside it, so their notices
    must travel with it - above all the LGPL that Qt and PySide6 are under."""
    text = notices_tool.build()
    listed = {notices_tool._canonical(d.metadata["Name"]) for d in notices_tool.runtime_closure()}
    for declared in ("pyside6", "matplotlib", "numpy", "scipy", "pyyaml", "pydantic"):
        assert declared in listed, declared          # the project's own dependencies
    assert {"shiboken6", "pydantic-core"} <= listed  # and what they pull in
    assert "alpheidae" not in listed
    for name in listed:
        assert any(notices_tool._canonical(line.split()[0]) == name
                   for line in text.split("Components:")[1].split("=" * 78)[0].splitlines()
                   if line.strip()), name
    assert "GNU LESSER GENERAL PUBLIC LICENSE" in text and "GNU GENERAL PUBLIC LICENSE" in text
    assert "https://github.com/Fallt0earth/Alpheidae" in text      # where the source is


def test_the_about_tab_offers_the_third_party_licences(monkeypatch, tmp_path) -> None:
    from alpheidae.gui import about_panel
    from tests import gui_harness as gh

    gh.app()
    panel = about_panel.AboutPanel()
    assert panel.notices_button.text().startswith("Third-party licences")
    # Run from source: nothing is bundled, and the text says so.
    monkeypatch.setattr(about_panel, "resource_path", lambda _name: None)
    assert "running from source" in about_panel.third_party_notices()
    # Frozen build: the bundled file is what is shown.
    bundled = tmp_path / about_panel.NOTICES_FILE
    bundled.write_text("THIRD-PARTY NOTICES\nPySide6 6.x - LGPL-3.0-only\n", encoding="utf-8")
    monkeypatch.setattr(about_panel, "resource_path",
                        lambda name: bundled if name == about_panel.NOTICES_FILE else None)
    assert about_panel.third_party_notices() == bundled.read_text(encoding="utf-8")


# ------------------------------------- the dialog hands out on-disk paths


def test_user_entries_are_opened_at_their_place_on_disk(monkeypatch, tmp_path) -> None:
    """Installed from the Store the program sees its user data under %APPDATA%
    while the files are in the package's cache; the text editor - another
    program - must be given the real place, and the dialog must show it."""
    from alpheidae.gui import manage_user_entries_dialog as dialog_module
    from tests import gui_harness as gh

    gh.app()
    seen = tmp_path / "Roaming" / "alpheidae" / "user_data"
    real = tmp_path / "Local" / "Packages" / "Fam_x" / "LocalCache" / "Roaming" / "alpheidae" / "user_data"
    monkeypatch.setattr(dialog_module, "user_data_root", lambda: seen)
    monkeypatch.setattr(dialog_module, "on_disk_path",
                        lambda p: real / Path(p).relative_to(seen))
    opened: list[str] = []
    monkeypatch.setattr(dialog_module.os, "startfile", opened.append, raising=False)
    monkeypatch.setattr(dialog_module.sys, "platform", "win32")

    dialog_module._open_in_default_editor(seen / "guns" / "x.yaml")
    assert opened == [str(real / "guns" / "x.yaml")]

    dialog = dialog_module.ManageUserEntriesDialog()
    try:
        from PySide6.QtWidgets import QLabel

        header = " ".join(label.text() for label in dialog.findChildren(QLabel))
        assert str(real) in header and str(seen) not in header
    finally:
        dialog.close()


def test_the_self_check_says_whether_the_program_has_a_package_identity(tmp_path) -> None:
    from alpheidae.gui import app as app_module
    from tests import gui_harness as gh

    gh.app()
    report = tmp_path / "self_check.txt"
    assert app_module.self_check(report) == 0
    lines = report.read_text(encoding="utf-8").splitlines()
    assert lines[1].startswith("packaged build:") and lines[2].startswith("package identity:")
    if packaging.package_family_name() is None:
        assert lines[2] == "package identity: none"
        assert not any(line.startswith("package user data:") for line in lines)
