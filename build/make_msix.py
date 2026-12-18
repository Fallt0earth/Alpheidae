"""Build the Microsoft Store (MSIX) package of Alpheidae.

    .venv/Scripts/python.exe build/make_msix.py              # dist/Alpheidae_<version>_x64.msix
    .venv/Scripts/python.exe build/make_msix.py --check      # ... then register it, self-check, unregister
    .venv/Scripts/python.exe build/make_msix.py --register   # ... and leave it registered for this user
    .venv/Scripts/python.exe build/make_msix.py --unregister # remove a registered development package

What it does:

1. Freezes the program as a FOLDER (build/pyinstaller_app.spec with
   ALPHEIDAE_BUILD_LAYOUT=onedir) under build/msix/stage/.
2. Assembles the package layout under build/msix/layout/: the program
   folder, the logo assets (tools/make_icons.py), AppxManifest.xml rendered
   from build/msix/AppxManifest.xml.in, and resources.pri (makepri).
3. Packs it with makeappx into dist/.

The package is NOT signed here. The Microsoft Store signs what it publishes;
upload the .msix as it is. Its identity (Name, Publisher, publisher display
name) must be exactly what Partner Center shows under "Product identity":
put the three values in build/msix/identity.json (see identity.example.json).
Without that file a development identity is used, good for --check and
--register on a machine with Developer Mode on, and useless for the Store.

Needs the Windows SDK (makeappx.exe, makepri.exe); set
ALPHEIDAE_WINDOWS_SDK_BIN to the folder that holds them if they are not
under "Program Files (x86)\\Windows Kits\\10\\bin".
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

REPO_ROOT = Path(__file__).resolve().parents[1]
MSIX_DIR = REPO_ROOT / "build" / "msix"
TEMPLATE = MSIX_DIR / "AppxManifest.xml.in"
IDENTITY_FILE = MSIX_DIR / "identity.json"
STAGE = MSIX_DIR / "stage"
LAYOUT = MSIX_DIR / "layout"
DIST = REPO_ROOT / "dist"

DISPLAY_NAME = "Alpheidae"
DESCRIPTION = ("Naval armor penetration, 1905-1945: faithful ports of Nathan Okun's "
               "FACEHARD and M79APCLC programs, for historians.")

#: Used when build/msix/identity.json is absent. Registers under Developer
#: Mode; the Store would reject it.
DEV_IDENTITY = {
    "name": "Alpheidae.Development",
    "publisher": "CN=Alpheidae development build",
    "publisher_display_name": "Alpheidae (development build)",
}
IDENTITY_KEYS = ("name", "publisher", "publisher_display_name")
ALIAS = "alpheidae.exe"


def msix_version(version: str) -> str:
    """'2.2.0' -> '2.2.0.0'. A package version has four parts; the Store
    keeps the fourth for itself, so it is always 0 here."""
    parts = version.split(".")
    if not (1 <= len(parts) <= 3) or not all(p.isdigit() for p in parts):
        raise ValueError(f"cannot make a package version from {version!r}: "
                         "expected up to three numeric parts")
    numbers = [int(p) for p in parts] + [0] * (3 - len(parts))
    if numbers[0] == 0:
        raise ValueError("a Store package version cannot start with 0")
    if any(n > 65535 for n in numbers):
        raise ValueError(f"each part of a package version is at most 65535: {version!r}")
    return ".".join(str(n) for n in numbers) + ".0"


def load_identity(path: Path = IDENTITY_FILE) -> tuple[dict[str, str], bool]:
    """(identity, is_store_identity)."""
    if not path.is_file():
        return dict(DEV_IDENTITY), False
    data = json.loads(path.read_text(encoding="utf-8"))
    missing = [k for k in IDENTITY_KEYS if not str(data.get(k, "")).strip()]
    if missing:
        raise ValueError(f"{path}: missing {', '.join(missing)}")
    identity = {k: str(data[k]).strip() for k in IDENTITY_KEYS}
    if not re.fullmatch(r"[A-Za-z0-9.\-]{3,50}", identity["name"]):
        raise ValueError(f"{path}: name {identity['name']!r} is not a package identity name "
                         "(letters, digits, '.', '-'; 3 to 50 characters)")
    if not identity["publisher"].startswith("CN="):
        raise ValueError(f"{path}: publisher must be the 'CN=...' string Partner Center shows")
    return identity, True


def render_manifest(template: str, identity: dict[str, str], version: str) -> str:
    """The manifest text; raises if a field is left unfilled or it is not XML."""
    fields = {
        "IDENTITY_NAME": identity["name"],
        "PUBLISHER": identity["publisher"],
        "PUBLISHER_DISPLAY_NAME": identity["publisher_display_name"],
        "VERSION": msix_version(version),
        "DISPLAY_NAME": DISPLAY_NAME,
        "DESCRIPTION": DESCRIPTION,
    }
    text = template
    for key, value in fields.items():
        text = text.replace("{{" + key + "}}", escape(value, {'"': "&quot;"}))
    left = re.findall(r"\{\{\w+\}\}", text)
    if left:
        raise ValueError(f"manifest template has unfilled fields: {sorted(set(left))}")
    ET.fromstring(text.encode("utf-8"))                 # well-formed, or it raises
    return text


def find_sdk_tool(name: str) -> Path:
    """makeappx.exe / makepri.exe from the newest installed Windows SDK."""
    override = os.environ.get("ALPHEIDAE_WINDOWS_SDK_BIN")
    if override:
        candidate = Path(override) / name
        if candidate.is_file():
            return candidate
        raise FileNotFoundError(f"{name} not found in ALPHEIDAE_WINDOWS_SDK_BIN={override}")
    roots = [Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Windows Kits" / "10" / "bin"]
    found: list[tuple[tuple[int, ...], Path]] = []
    for root in roots:
        for path in root.glob(f"10.*/x64/{name}"):
            found.append((tuple(int(p) for p in path.parts[-3].split(".")), path))
    if not found:
        on_path = shutil.which(name)
        if on_path:
            return Path(on_path)
        raise FileNotFoundError(
            f"{name} not found: install the Windows SDK (winget install "
            "Microsoft.WindowsSDK.10.0.26100) or set ALPHEIDAE_WINDOWS_SDK_BIN")
    return max(found)[1]


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, capture_output=True, text=True, **kwargs)
    if result.returncode != 0:
        tail = "\n".join((result.stdout + "\n" + result.stderr).strip().splitlines()[-25:])
        raise SystemExit(f"FAILED ({result.returncode}): {' '.join(str(c) for c in cmd[:3])} ...\n{tail}")
    return result


def app_version() -> str:
    sys.path.insert(0, str(REPO_ROOT / "src"))
    try:
        from alpheidae import __version__
    finally:
        sys.path.pop(0)
    return __version__


def freeze_app_folder() -> Path:
    """PyInstaller, folder layout -> build/msix/stage/dist/Alpheidae/."""
    if STAGE.exists():
        shutil.rmtree(STAGE)
    # The licence notices of what gets frozen in; the spec bundles the file.
    run([sys.executable, str(REPO_ROOT / "tools" / "make_third_party_notices.py")], cwd=REPO_ROOT)
    env = {**os.environ, "ALPHEIDAE_BUILD_LAYOUT": "onedir"}
    run([sys.executable, "-m", "PyInstaller", str(REPO_ROOT / "build" / "pyinstaller_app.spec"),
         "--clean", "--noconfirm", "--distpath", str(STAGE / "dist"),
         "--workpath", str(STAGE / "work")], env=env, cwd=REPO_ROOT)
    folder = STAGE / "dist" / "Alpheidae"
    if not (folder / "Alpheidae.exe").is_file():
        raise SystemExit(f"PyInstaller reported success but {folder / 'Alpheidae.exe'} is missing")
    return folder


def write_logo_assets(out_dir: Path) -> None:
    sys.path.insert(0, str(REPO_ROOT / "tools"))
    try:
        import make_icons
    finally:
        sys.path.pop(0)
    make_icons.build_msix_assets(make_icons.DEFAULT_MASTER, out_dir)


def make_resource_index(layout: Path) -> None:
    """resources.pri: lets 'Assets\\StoreLogo.png' in the manifest resolve to
    the scale- and size-qualified files. Only the Assets folder is indexed."""
    makepri = find_sdk_tool("makepri.exe")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        pri_root = tmp_path / "root"
        shutil.copytree(layout / "Assets", pri_root / "Assets")
        config = tmp_path / "priconfig.xml"
        run([str(makepri), "createconfig", "/cf", str(config), "/dq", "en-US", "/o"])
        # One package, one index: drop the block that would split the scales
        # into separate resource-pack files.
        text = re.sub(r"<packaging>.*?</packaging>", "", config.read_text(encoding="utf-8"),
                      flags=re.S)
        config.write_text(text, encoding="utf-8")
        run([str(makepri), "new", "/pr", str(pri_root), "/cf", str(config),
             "/mn", str(layout / "AppxManifest.xml"), "/of", str(layout / "resources.pri"), "/o"])


def assemble_layout(app_folder: Path, identity: dict[str, str], version: str) -> Path:
    if LAYOUT.exists():
        shutil.rmtree(LAYOUT)
    LAYOUT.mkdir(parents=True)
    shutil.copytree(app_folder, LAYOUT / "Alpheidae")
    write_logo_assets(LAYOUT / "Assets")
    (LAYOUT / "AppxManifest.xml").write_text(
        render_manifest(TEMPLATE.read_text(encoding="utf-8"), identity, version),
        encoding="utf-8", newline="\r\n")
    make_resource_index(LAYOUT)
    return LAYOUT


def pack(layout: Path, version: str) -> Path:
    DIST.mkdir(exist_ok=True)
    out = DIST / f"Alpheidae_{msix_version(version)}_x64.msix"
    run([str(find_sdk_tool("makeappx.exe")), "pack", "/d", str(layout), "/p", str(out), "/o"])
    return out


# ------------------------------------------------- development registration


def _powershell(script: str) -> subprocess.CompletedProcess:
    return run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script])


def unregister(identity: dict[str, str]) -> None:
    _powershell(f"Get-AppxPackage -Name '{identity['name']}' | Remove-AppxPackage")


def register(layout: Path) -> None:
    """Register the layout for the current user (needs Developer Mode)."""
    _powershell(f"Add-AppxPackage -Register '{layout / 'AppxManifest.xml'}'")


def self_check_registered() -> None:
    """Run the REGISTERED package's self-check through its execution alias
    and compare the report with a run from source."""
    alias = Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "WindowsApps" / ALIAS
    if not alias.exists():
        raise SystemExit(f"execution alias {alias} is missing: is the package registered?")
    with tempfile.TemporaryDirectory() as tmp:
        packaged, source = Path(tmp) / "packaged.txt", Path(tmp) / "source.txt"
        subprocess.run([str(alias), "--self-check", str(packaged)], timeout=180, check=False)
        if not packaged.is_file():
            raise SystemExit("the packaged program wrote no self-check report")
        run([sys.executable, "-m", "alpheidae", "--self-check", str(source)], cwd=REPO_ROOT)
        how_run = re.compile(r"^package(d build| identity| user data):")
        a = [ln for ln in packaged.read_text(encoding="utf-8").splitlines() if not how_run.match(ln)]
        b = [ln for ln in source.read_text(encoding="utf-8").splitlines() if not how_run.match(ln)]
        print(packaged.read_text(encoding="utf-8").rstrip())
        if "package identity: none" in packaged.read_text(encoding="utf-8"):
            raise SystemExit("the program ran WITHOUT package identity")
        if a != b:
            raise SystemExit("self-check of the package differs from a run from source:\n"
                             + "\n".join(sorted(set(a) ^ set(b))))
        print("Identical to a run from source.")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--skip-freeze", action="store_true",
                    help="reuse build/msix/stage from the last run instead of running PyInstaller")
    ap.add_argument("--register", action="store_true",
                    help="register the built layout for this user (Developer Mode)")
    ap.add_argument("--check", action="store_true",
                    help="register, run the packaged self-check, unregister")
    ap.add_argument("--unregister", action="store_true",
                    help="only remove a registered package of this identity")
    args = ap.parse_args(argv)

    identity, for_store = load_identity()
    if args.unregister:
        unregister(identity)
        print(f"unregistered {identity['name']}")
        return
    version = app_version()
    print(f"Alpheidae {version} -> package version {msix_version(version)}")
    print(f"identity: {identity['name']} / {identity['publisher']}"
          + ("" if for_store else "   (DEVELOPMENT identity: not for the Store)"))
    app_folder = (STAGE / "dist" / "Alpheidae") if args.skip_freeze else freeze_app_folder()
    if not (app_folder / "Alpheidae.exe").is_file():
        raise SystemExit(f"{app_folder} holds no Alpheidae.exe; run without --skip-freeze")
    layout = assemble_layout(app_folder, identity, version)
    package = pack(layout, version)
    print(f"wrote {package} ({package.stat().st_size / 1e6:.1f} MB), unsigned")
    if args.check or args.register:
        unregister(identity)
        register(layout)
        print(f"registered {identity['name']} for this user")
        if args.check:
            try:
                self_check_registered()
            finally:
                unregister(identity)
                print("unregistered again")
    if not for_store:
        print("NOTE: built with the development identity. For the Store, fill "
              "build/msix/identity.json from Partner Center and build again.")


if __name__ == "__main__":
    main()
