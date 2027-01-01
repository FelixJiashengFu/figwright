"""CI guardrail that flags new oversized files, prevents growth of legacy ones, and ratchets stale baselines."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MAX_PYTHON_LINES = 500
MAX_JS_LINES = 750
MAX_CSS_LINES = 700
MAX_MJS_LINES = 500
MAX_BASELINE_SLACK = 20

# Existing modules grandfathered at their current line counts so they cannot grow further.
# Splitting these modules is tracked separately; any new file exceeding the default limit fails CI.
BASELINE_MAX_LINES: dict[str, int] = {
    "src/figwright/plot.py": 1378,
    "src/figwright/offline.py": 671,
    "src/figwright/export_pptx.py": 986,
    "src/figwright/cli.py": 698,
    "src/figwright/scene.py": 696,
    "src/figwright/render.py": 581,
    "src/figwright/icons.py": 583,
    "src/figwright/generate.py": 541,
    "src/figwright/store.py": 504,
    "tests/test_providers.py": 888,
    "tests/test_server.py": 746,
    "src/figwright/web/editor.js": 1165,
    "src/figwright/web/scene.js": 891,
}


def count_lines(path: Path) -> int:
    with path.open(encoding="utf-8") as handle:
        return sum(1 for _ in handle)


def _collect_targets(base: Path, pattern: str, limit: int, *, skip_vendor: bool = False) -> list[tuple[Path, int]]:
    if not base.exists():
        return []
    return [
        (path, limit)
        for path in sorted(base.rglob(pattern))
        if not (skip_vendor and "vendor" in path.parts)
    ]


def iter_targets(root: Path) -> list[tuple[Path, int]]:
    targets: list[tuple[Path, int]] = []
    for folder in ("src", "tests", "scripts"):
        targets.extend(_collect_targets(root / folder, "*.py", MAX_PYTHON_LINES))
    web_dir = root / "src" / "figwright" / "web"
    targets.extend(_collect_targets(web_dir, "*.js", MAX_JS_LINES, skip_vendor=True))
    targets.extend(_collect_targets(web_dir, "*.css", MAX_CSS_LINES, skip_vendor=True))
    targets.extend(_collect_targets(root / "tests" / "web", "*.mjs", MAX_MJS_LINES))
    return targets


def check(root: Path = ROOT, baselines: dict[str, int] | None = None) -> list[str]:
    active_baselines = BASELINE_MAX_LINES if baselines is None else baselines
    violations: list[str] = []
    seen: set[str] = set()
    for path, default_limit in iter_targets(root):
        rel = path.relative_to(root).as_posix()
        seen.add(rel)
        lines = count_lines(path)
        if rel in active_baselines:
            baseline = active_baselines[rel]
            if baseline <= default_limit:
                violations.append(
                    f"{rel}: baseline ceiling {baseline} is at or below default threshold {default_limit}; remove from BASELINE_MAX_LINES"
                )
            if lines > baseline:
                violations.append(f"{rel}: {lines} lines exceeds baseline ceiling of {baseline} lines")
            elif baseline - lines > MAX_BASELINE_SLACK:
                slack = baseline - lines
                violations.append(
                    f"{rel}: baseline ceiling {baseline} exceeds actual {lines} lines by {slack} (max slack {MAX_BASELINE_SLACK}); tighten BASELINE_MAX_LINES"
                )
        elif lines > default_limit:
            violations.append(f"{rel}: {lines} lines exceeds max threshold of {default_limit} lines")
    for rel in sorted(active_baselines):
        if rel not in seen:
            violations.append(f"{rel}: stale BASELINE_MAX_LINES entry does not match any tracked file")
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
