"""CI guardrail that flags new oversized Python/JavaScript files and prevents growth of legacy ones."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MAX_PYTHON_LINES = 500
MAX_JS_LINES = 750

# Existing modules grandfathered at their current line counts so they cannot grow further.
# Splitting these modules is tracked separately; any new file exceeding the default limit fails CI.
BASELINE_MAX_LINES: dict[str, int] = {
    "src/figwright/plotting/plot.py": 1524,
    "src/figwright/offline/offline.py": 740,
    "src/figwright/export_pptx.py": 1045,
    "src/figwright/cli.py": 698,
    "src/figwright/scene.py": 696,
    "src/figwright/render.py": 587,
    "src/figwright/icons.py": 583,
    "src/figwright/generate.py": 547,
    "src/figwright/store.py": 508,
    "tests/test_providers.py": 888,
    "tests/test_server.py": 746,
    "src/figwright/web/editor.js": 1274,
    "src/figwright/web/scene.js": 891,
    "src/figwright/web/plot.js": 892,
}


def count_lines(path: Path) -> int:
    with path.open(encoding="utf-8") as handle:
        return sum(1 for _ in handle)


def iter_targets(root: Path) -> list[tuple[Path, int]]:
    targets: list[tuple[Path, int]] = []
    for folder in ("src", "tests", "scripts"):
        base = root / folder
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.py")):
            targets.append((path, MAX_PYTHON_LINES))
    web_dir = root / "src" / "figwright" / "web"
    if web_dir.exists():
        for path in sorted(web_dir.rglob("*.js")):
            if "vendor" in path.parts:
                continue
            targets.append((path, MAX_JS_LINES))
    return targets


def check(root: Path = ROOT) -> list[str]:
    violations: list[str] = []
    for path, default_limit in iter_targets(root):
        rel = path.relative_to(root).as_posix()
        lines = count_lines(path)
        limit = BASELINE_MAX_LINES.get(rel, default_limit)
        if lines > limit:
            kind = "baseline ceiling" if rel in BASELINE_MAX_LINES else "max threshold"
            violations.append(f"{rel}: {lines} lines exceeds {kind} of {limit} lines")
    return violations


def main() -> int:
    violations = check()
    if violations:
        print("File size guardrail failed:", file=sys.stderr)
        for item in violations:
            print(f"  - {item}", file=sys.stderr)
        return 1
    print("File size guardrail passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
