"""One-off extractor: pull gun YAML blocks from research_request_findings_*.md
and write each to data/guns/<id>.yaml.

Skips the Italian 381mm range-table sidecar (P1 — already integrated as
Finding 1). Skips already-existing gun IDs unless --overwrite is passed.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
GUNS_DIR = REPO_ROOT / "data" / "guns"

# Known sidecar IDs that aren't gun YAMLs (range-table sidecars, etc.)
NON_GUN_IDS = {
    "IT_381_50_m1934__IT_GP_1935__mv2854",  # range-table sidecar from finding 1
}


_YAML_BLOCK_RE = re.compile(r"```yaml\n(.*?)\n```", re.DOTALL)


def extract_blocks(md_path: Path) -> list[tuple[str, dict]]:
    """Return list of (raw_text, parsed_dict) for every ```yaml block in the file.

    Logs a warning for blocks that fail to parse but continues so we see all
    issues at once.
    """
    text = md_path.read_text(encoding="utf-8")
    out: list[tuple[str, dict]] = []
    for i, m in enumerate(_YAML_BLOCK_RE.finditer(text)):
        raw = m.group(1)
        try:
            parsed = yaml.safe_load(raw)
        except yaml.YAMLError as e:
            head = raw.splitlines()[0] if raw else "(empty)"
            print(f"WARN: block {i} in {md_path.name} ({head!r}) failed to parse: {e}",
                  file=sys.stderr)
            continue
        if not isinstance(parsed, dict):
            continue
        out.append((raw, parsed))
    return out


def is_gun_block(parsed: dict) -> bool:
    """Heuristic: gun YAMLs have a `shells` list with at least one entry."""
    if "shells" not in parsed:
        return False
    if not isinstance(parsed["shells"], list):
        return False
    return True


def filename_for(gun_id: str) -> str:
    """Convert a gun id (mixed case) to the snake_case filename convention."""
    return gun_id.lower() + ".yaml"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--overwrite", action="store_true",
                        help="Replace existing files (default: skip existing)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print what would be written; don't touch disk")
    args = parser.parse_args()

    md_files = [
        REPO_ROOT / "Docs" / "research_request_findings_2.md",
        REPO_ROOT / "Docs" / "research_request_findings_3.md",
    ]

    existing_ids = {p.stem for p in GUNS_DIR.glob("*.yaml")}

    written: list[str] = []
    skipped_existing: list[str] = []
    skipped_non_gun: list[str] = []

    for md in md_files:
        if not md.exists():
            print(f"WARN: {md} not found", file=sys.stderr)
            continue
        for raw, parsed in extract_blocks(md):
            gun_id = parsed.get("id")
            if not gun_id:
                continue
            if gun_id in NON_GUN_IDS:
                skipped_non_gun.append(f"{gun_id} (non-gun sidecar)")
                continue
            if not is_gun_block(parsed):
                skipped_non_gun.append(f"{gun_id} (no shells block)")
                continue
            fname = filename_for(gun_id)
            target = GUNS_DIR / fname
            if target.exists() and not args.overwrite:
                # Match against case-folded existing names
                if fname.lower() in {p.lower() for p in existing_ids}:
                    skipped_existing.append(f"{gun_id} -> {fname} (exists)")
                    continue
            if args.dry_run:
                print(f"DRY: would write {target} ({len(raw)} bytes)")
            else:
                target.write_text(raw + "\n", encoding="utf-8")
                print(f"WROTE {target.relative_to(REPO_ROOT)}")
            written.append(gun_id)

    print()
    print(f"Summary: {len(written)} written, "
          f"{len(skipped_existing)} skipped (existing), "
          f"{len(skipped_non_gun)} skipped (non-gun)")
    if skipped_existing:
        print("  Existing skipped:")
        for s in skipped_existing:
            print(f"    {s}")
    if skipped_non_gun:
        print("  Non-gun skipped:")
        for s in skipped_non_gun:
            print(f"    {s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
