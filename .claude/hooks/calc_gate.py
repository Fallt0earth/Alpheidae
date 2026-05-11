"""PostToolUse gate: run FACEHARD parity tests after edits to src/alpheidae/calc/.

Reads the Claude Code hook payload from stdin, filters to edits inside
src/alpheidae/calc/, and runs the facehard_parity-marked tests. Exits 2 with
stderr piped to Claude on failure so the model sees the regression.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def _file_paths(payload: dict) -> list[str]:
    tool_input = payload.get("tool_input", {}) or {}
    out: list[str] = []
    fp = tool_input.get("file_path")
    if isinstance(fp, str):
        out.append(fp)
    edits = tool_input.get("edits")
    if isinstance(edits, list):
        for e in edits:
            if isinstance(e, dict) and isinstance(e.get("file_path"), str):
                out.append(e["file_path"])
    return out


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0

    repo = Path(__file__).resolve().parents[2]
    calc_root = (repo / "src" / "alpheidae" / "calc").resolve()

    touched_calc = False
    for raw in _file_paths(payload):
        try:
            p = Path(raw).resolve()
        except OSError:
            continue
        try:
            p.relative_to(calc_root)
        except ValueError:
            continue
        touched_calc = True
        break

    if not touched_calc:
        return 0

    python = repo / ".venv" / "Scripts" / "python.exe"
    if not python.exists():
        print(f"calc_gate: venv python not found at {python}", file=sys.stderr)
        return 0

    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run(
        [str(python), "-m", "pytest", "-m", "facehard_parity",
         "-x", "--no-header", "-q", "--color=no"],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
    )

    if result.returncode == 0:
        return 0

    print("calc_gate: FACEHARD parity FAILED after calc/ edit", file=sys.stderr)
    if result.stdout:
        print(result.stdout, file=sys.stderr)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
