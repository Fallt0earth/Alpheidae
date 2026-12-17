"""The Okun Preservation Bundle, as build/preservation_bundle/make_bundle.py
writes it: what is in the zip, and what its launchers and texts say.

The bundle is built into a temporary directory (never into dist/) and without
the DOSBox-Staging payload. Nothing here starts DOSBox: whether the programs
actually run in it is a manual check (build/SMOKETEST.md).
"""

from __future__ import annotations

import importlib.util
import re
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MAKE_BUNDLE = REPO / "build" / "preservation_bundle" / "make_bundle.py"


@pytest.fixture(scope="module")
def make_bundle():
    spec = importlib.util.spec_from_file_location("make_bundle_under_test", MAKE_BUNDLE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def bundle(make_bundle, tmp_path_factory):
    """(zip path, {archive name: bytes}) of a freshly built bundle."""
    out = tmp_path_factory.mktemp("bundle") / "Okun-Preservation-Bundle.zip"
    dosbox_files = make_bundle.build_bundle(out, include_dosbox=False)
    assert dosbox_files == 0
    with zipfile.ZipFile(out) as zf:
        assert zf.testzip() is None
        return out, {name: zf.read(name) for name in zf.namelist()}


def _text(bundle, name: str) -> str:
    return bundle[1][name].decode("utf-8")


# ----- contents --------------------------------------------------------------------


def test_bundle_file_list(bundle) -> None:
    assert sorted(bundle[1]) == sorted([
        "facehard/FH80MAIN.BAS",
        "facehard/FH80SBM1.BAS",
        "facehard/FH80SBM2.BAS",
        "facehard/FACEHD80.EXE",
        "facehard/BRUN45.EXE",
        "facehard/CHANGELOG.rtf",
        "m79apclc/M79apclc.bas",
        "m79apclc/M79apclc.exe",
        "m79apclc/M79lprnt.bas",
        "m79apclc/M79lprnt.exe",
        "m79apclc/BRUN45.EXE",
        "dosbox_facehard.conf",
        "dosbox_m79apclc.conf",
        "Run_FACEHARD.bat",
        "Run_M79APCLC.bat",
        "Run_FACEHARD.command",
        "Run_M79APCLC.command",
        "Run_FACEHARD.sh",
        "Run_M79APCLC.sh",
        "README.txt",
        "ATTRIBUTION.txt",
    ])


def test_every_compiled_program_has_the_runtime_module_beside_it(bundle) -> None:
    """Each of Okun's EXEs is a QuickBASIC 4.5 program that loads BRUN45.EXE
    from its own folder; without it the program stops at once with "Error in
    loading RTM: BRUN45.EXE - Cannot find file in PATH". DOSBox mounts one
    program folder as C:, so the module must be in that folder."""
    files = bundle[1]
    programs = [
        name for name in files
        if name.lower().endswith(".exe") and not name.endswith("/BRUN45.EXE")
    ]
    assert sorted(programs) == [
        "facehard/FACEHD80.EXE", "m79apclc/M79apclc.exe", "m79apclc/M79lprnt.exe",
    ]
    runtime = (REPO / "Docs" / "facehard" / "BRUN45.EXE").read_bytes()
    for program in programs:
        # the program really is one that asks for the run-time module
        assert b"BRUN45" in files[program], program
        folder = program.rsplit("/", 1)[0]
        beside = f"{folder}/BRUN45.EXE"
        assert beside in files, f"{program} has no BRUN45.EXE in {folder}/"
        assert files[beside] == runtime


def test_okun_files_are_bundled_byte_for_byte(bundle, make_bundle) -> None:
    for archive_name, source in make_bundle.OKUN_FILES.items():
        assert bundle[1][archive_name] == source.read_bytes(), archive_name


def test_posix_launchers_are_executable_in_the_zip(bundle) -> None:
    with zipfile.ZipFile(bundle[0]) as zf:
        for info in zf.infolist():
            mode = (info.external_attr >> 16) & 0o777
            if info.filename.endswith((".command", ".sh")):
                assert mode == 0o755, info.filename
        assert not [i.filename for i in zf.infolist() if i.filename.startswith("dosbox-staging/")]


def test_default_output_is_the_dist_zip_and_the_test_did_not_write_it(bundle, make_bundle) -> None:
    assert make_bundle.OUTPUT_ZIP == REPO / "dist" / "Okun-Preservation-Bundle.zip"
    assert bundle[0] != make_bundle.OUTPUT_ZIP
    assert REPO not in bundle[0].parents


def test_missing_source_file_stops_the_build(make_bundle, tmp_path, monkeypatch) -> None:
    broken = dict(make_bundle.OKUN_FILES)
    broken["m79apclc/BRUN45.EXE"] = tmp_path / "no_such_BRUN45.EXE"
    monkeypatch.setattr(make_bundle, "OKUN_FILES", broken)
    with pytest.raises(SystemExit, match=re.escape("m79apclc/BRUN45.EXE")):
        make_bundle.build_bundle(tmp_path / "out.zip", include_dosbox=False)
    assert not (tmp_path / "out.zip").exists()


# ----- launchers: independent of the working directory ------------------------------


def test_dosbox_configs_do_not_mount_anything(bundle) -> None:
    """A `mount C .\\facehard` in [autoexec] is resolved against whatever
    directory DOSBox was started from. The configs carry display settings
    only; the launchers do the mounting."""
    for name in ("dosbox_facehard.conf", "dosbox_m79apclc.conf"):
        conf = _text(bundle, name).lower()
        assert "mount" not in conf, name
        assert "[autoexec]" not in conf, name
        assert "[sdl]" in conf and "[cpu]" in conf, name


@pytest.mark.parametrize(
    ("launcher", "folder", "host_exe", "dos_exe", "conf"),
    [
        ("Run_FACEHARD.bat", "facehard", "FACEHD80.EXE", "FACEHD80.EXE", "dosbox_facehard.conf"),
        ("Run_M79APCLC.bat", "m79apclc", "M79apclc.exe", "M79APCLC.EXE", "dosbox_m79apclc.conf"),
    ],
)
def test_windows_launcher_switches_to_its_own_folder(
    bundle, launcher, folder, host_exe, dos_exe, conf,
) -> None:
    raw = bundle[1][launcher]
    assert b"\n" not in raw.replace(b"\r\n", b""), "the .bat must use CRLF line ends throughout"
    lines = raw.decode("ascii").split("\r\n")
    # the folder switch comes before anything that uses a relative path
    assert lines.index('pushd "%~dp0"') < lines.index(f'if not exist "{folder}\\{host_exe}" goto missing')
    [run_line] = [line for line in lines if line.startswith('"%DBX%"')]
    assert run_line.startswith(
        f'"%DBX%" -conf "{conf}" -c "mount C {folder}" -c "C:" -c "{dos_exe}"'
    )
    assert lines.index('pushd "%~dp0"') < lines.index(run_line)
    # the program file named in the launcher is one the zip contains
    assert f"{folder}/{host_exe}" in bundle[1]
    assert f"{folder}/BRUN45.EXE" in bundle[1]
    # no parenthesised blocks: a ")" in the extraction path would end one early
    assert not [line for line in lines if line.strip() in ("(", ")") or line.rstrip().endswith("(")]
    assert lines.count("popd") == 3     # one for each way out


@pytest.mark.parametrize(
    ("launcher", "folder", "host_exe", "dos_exe", "conf"),
    [
        ("Run_FACEHARD.sh", "facehard", "FACEHD80.EXE", "FACEHD80.EXE", "dosbox_facehard.conf"),
        ("Run_M79APCLC.sh", "m79apclc", "M79apclc.exe", "M79APCLC.EXE", "dosbox_m79apclc.conf"),
        ("Run_FACEHARD.command", "facehard", "FACEHD80.EXE", "FACEHD80.EXE", "dosbox_facehard.conf"),
        ("Run_M79APCLC.command", "m79apclc", "M79apclc.exe", "M79APCLC.EXE", "dosbox_m79apclc.conf"),
    ],
)
def test_posix_launcher_uses_absolute_paths_from_its_own_location(
    bundle, launcher, folder, host_exe, dos_exe, conf,
) -> None:
    raw = bundle[1][launcher]
    assert b"\r" not in raw, "shell scripts must use LF line ends"
    text = raw.decode("ascii")
    assert text.startswith("#!/bin/bash\n")
    assert 'HERE="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"' in text
    assert f'CONF="$HERE/{conf}"' in text
    assert f'-c "mount C \\"$HERE/{folder}\\"" -c "C:" -c "{dos_exe}"' in text
    assert f'if [ ! -f "$HERE/{folder}/{host_exe}" ]; then' in text
    assert '"$@" -conf "$CONF"' in text
    # nothing is mounted by a path relative to the current directory
    assert "mount C ./" not in text and "mount C .\\" not in text
    # the exact-case file name the launcher tests for is in the zip
    assert f"{folder}/{host_exe}" in bundle[1]


def test_macos_launcher_passes_the_arguments_through_open(bundle) -> None:
    """`open -a` starts the application with / as its working directory, so
    this path in particular depends on the absolute mount."""
    text = _text(bundle, "Run_FACEHARD.command")
    assert 'launch open -W -a "$HERE/dosbox-staging/macos/DOSBox-Staging.app" --args' in text
    assert "launch dosbox-staging" in text


# ----- texts ------------------------------------------------------------------------


def test_readme_names_the_runtime_module_in_both_folders(bundle) -> None:
    readme = _text(bundle, "README.txt")
    facehard_part, m79_part = readme.split("m79apclc/\n", 1)
    facehard_listing = " ".join(facehard_part.split("facehard/\n", 1)[1].split())
    assert "BRUN45.EXE QuickBASIC 4.5 run-time module. FACEHD80.EXE loads it" in facehard_listing
    m79_listing = " ".join(m79_part.split("dosbox_facehard.conf", 1)[0].split())
    assert "BRUN45.EXE QuickBASIC 4.5 run-time module, the same file as in facehard/." in m79_listing
    assert "M79apclc.exe and M79lprnt.exe load it when they start" in m79_listing
    assert 'stop with "Error in loading RTM" if it is not in this folder' in m79_listing
    # every bundled file is mentioned
    for name in bundle[1]:
        base = name.rsplit("/", 1)[-1]
        if base.startswith("Run_"):
            assert base.rsplit(".", 1)[0] in readme
        else:
            assert base in readme, base


def test_bundle_texts_state_the_repository_licence(bundle) -> None:
    """The repository is CC BY-NC 4.0 (LICENSE, pyproject.toml)."""
    attribution = _text(bundle, "ATTRIBUTION.txt")
    assert "Creative Commons Attribution-NonCommercial 4.0" in attribution
    assert "CC BY-NC 4.0" in attribution
    for name, data in bundle[1].items():
        if name.endswith((".txt", ".bat", ".sh", ".command", ".conf")):
            assert not re.search(r"\bMIT\b", data.decode("utf-8")), name


def test_bundle_texts_make_no_statement_about_okuns_death(bundle) -> None:
    """Nothing in the repository supports one. The texts thank him; they do
    not say whether he is alive."""
    for name in ("README.txt", "ATTRIBUTION.txt"):
        text = _text(bundle, name).lower()
        for phrase in ("passing", "passed away", "died", "death", "the late ", "in memory", "memoriam"):
            assert phrase not in text, (name, phrase)


def test_bundle_texts_describe_the_validation_as_it_is(bundle) -> None:
    readme = " ".join(_text(bundle, "README.txt").split())
    assert "bit-for-bit" not in readme.lower() and "bit for bit" not in readme.lower()
    assert (
        "reproduces both screens FACEHD80.EXE prints - its results and its "
        "ballistic-limits pages - character for character on more than 21,000 "
        "real runs of the original program"
    ) in readme
    assert "tests/fixtures/facehard/bulk/" in readme
    assert "tests/dosbox/fh_differential.py" in readme


def test_the_corpus_the_readme_cites_exists_and_prints_more_than_21000_screens() -> None:
    import gzip
    import json

    bulk = REPO / "tests" / "fixtures" / "facehard" / "bulk"
    assert (REPO / "tests" / "dosbox" / "fh_differential.py").is_file()
    screens = 0
    for path in sorted(bulk.glob("*.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                if line.strip() and json.loads(line)["exe"]["outcome"] == "results":
                    screens += 1
    # "more than 21,000": the runs in which the original program PRINTS its
    # screens (in the rest it asks again or stops, and there is no screen to
    # reproduce). The README sentence in make_bundle.py must stay true, and
    # should be brought up to date if the corpus grows by much.
    assert 21000 < screens <= 25000, screens


def test_attribution_identifies_the_runtime_module_from_the_file_itself(bundle) -> None:
    """The sentence about BRUN45.EXE quotes what the binary says about itself."""
    attribution = " ".join(_text(bundle, "ATTRIBUTION.txt").split())
    runtime = bundle[1]["facehard/BRUN45.EXE"]
    assert b"Microsoft (R) QuickBASIC Compiler Runtime Version 4.50" in runtime
    assert b"(C) Copyright Microsoft Corporation, 1982-1988." in runtime
    assert (
        '"Microsoft (R) QuickBASIC Compiler Runtime Version 4.50, (C) Copyright '
        'Microsoft Corporation, 1982-1988"'
    ) in attribution
