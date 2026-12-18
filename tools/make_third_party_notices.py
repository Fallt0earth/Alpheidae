"""Write the third-party notices that ship with a frozen build of Alpheidae.

    .venv/Scripts/python.exe tools/make_third_party_notices.py [OUT]

A frozen build (Alpheidae.exe, the Microsoft Store package) carries Python,
Qt and the scientific libraries inside it, and their licences ask that the
notices travel with the binary. This lists every distribution the program
depends on at run time - found by walking the installed metadata from the
project's own dependencies - with its version, licence and the licence
texts its wheel ships, plus Python itself.

Default output: src/alpheidae/resources/THIRD-PARTY-NOTICES.txt, which the
PyInstaller spec bundles when it is there and the About tab shows. The file
depends on the versions installed, so it is generated at build time and not
kept in git.
"""

from __future__ import annotations

import re
import sys
from importlib import metadata
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO_ROOT / "src" / "alpheidae" / "resources" / "THIRD-PARTY-NOTICES.txt"
PROJECT = "alpheidae"
# A licence file by its name, or anything a wheel puts under dist-info/licenses/.
LICENCE_FILE = re.compile(r"(^|/)(licen[cs]e|copying|notice|authors)[^/]*$|^licenses/.+", re.I)

HEADER = """\
THIRD-PARTY NOTICES

Alpheidae is distributed with the software listed below. Each component
remains under its own licence, reproduced here as its distribution ships it.

Qt and PySide6 (Qt for Python) are used under the GNU Lesser General Public
License, version 3. Alpheidae does not modify them. You may replace them
with your own builds: Alpheidae's complete source is public at
https://github.com/Fallt0earth/Alpheidae and runs from source against any
compatible PySide6 (see the README, "Building"). The source of Qt and
PySide6 is available from https://download.qt.io/official_releases/ .
"""


def _canonical(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def runtime_closure(root: str = PROJECT) -> list[metadata.Distribution]:
    """`root`'s run-time dependencies, recursively, as installed."""
    from packaging.requirements import Requirement

    seen: dict[str, metadata.Distribution] = {}
    queue = [root]
    while queue:
        name = queue.pop()
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        key = _canonical(dist.metadata["Name"])
        if key in seen:
            continue
        seen[key] = dist
        for line in dist.requires or []:
            req = Requirement(line)
            if req.marker is not None and not req.marker.evaluate({"extra": ""}):
                continue
            queue.append(req.name)
    seen.pop(_canonical(root), None)
    return sorted(seen.values(), key=lambda d: _canonical(d.metadata["Name"]))


def licence_of(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    expression = meta.get("License-Expression")
    if expression:
        return expression
    classifiers = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or []
                   if c.startswith("License ::")]
    if classifiers:
        return "; ".join(dict.fromkeys(classifiers))
    declared = (meta.get("License") or "").strip()
    return declared.splitlines()[0][:120] if declared else "see the licence text below"


def licence_texts(dist: metadata.Distribution) -> list[tuple[str, str]]:
    out = []
    for f in dist.files or []:
        path = str(f).replace("\\", "/")
        if ".dist-info/" in path and LICENCE_FILE.search(path.split(".dist-info/")[1]):
            try:
                out.append((path.split(".dist-info/")[1], f.read_text(encoding="utf-8")))
            except (OSError, UnicodeDecodeError):
                continue
    return out


def build() -> str:
    parts = [HEADER]
    dists = runtime_closure()
    parts.append("Components:\n" + "\n".join(
        f"  {d.metadata['Name']} {d.version} - {licence_of(d)}" for d in dists)
        + f"\n  Python {sys.version.split()[0]} - Python Software Foundation License\n")
    for d in dists:
        meta = d.metadata
        home = meta.get("Home-page") or next(
            (u.split(",", 1)[1].strip() for u in meta.get_all("Project-URL") or []
             if u.lower().startswith(("homepage", "home", "source", "repository"))), "")
        parts.append("=" * 78 + f"\n{meta['Name']} {d.version}\nLicence: {licence_of(d)}\n"
                     + (f"{home}\n" if home else ""))
        for name, text in licence_texts(d):
            parts.append(f"--- {name} ---\n{text.rstrip()}\n")
    # The Qt for Python wheels name their licences but ship only the
    # commercial-licence reference; the texts Alpheidae uses them under are
    # kept in build/licenses/ (from https://www.gnu.org/licenses/).
    parts.append("=" * 78 + "\nQt and PySide6: the licence texts\n")
    for name in ("LGPL-3.0.txt", "GPL-3.0.txt"):
        parts.append(f"--- {name} ---\n"
                     + (REPO_ROOT / "build" / "licenses" / name).read_text(encoding="utf-8").rstrip()
                     + "\n")
    python_licence = Path(sys.base_prefix) / "LICENSE.txt"
    parts.append("=" * 78 + f"\nPython {sys.version.split()[0]}\nhttps://www.python.org/\n")
    if python_licence.is_file():
        parts.append(python_licence.read_text(encoding="utf-8", errors="replace").rstrip() + "\n")
    return "\n".join(parts)


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    text = build()
    out.write_text(text, encoding="utf-8", newline="\n")
    names = re.findall(r"^  (\S+) \S+ - ", text, re.M)
    print(f"wrote {out} ({len(text) / 1024:.0f} KB): {len(names)} components")


if __name__ == "__main__":
    main()
