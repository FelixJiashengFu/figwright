"""Frontend module structure and Node.js 22 unit tests.

Checks two things:
1. All non-vendor ES modules under src/figwright/web/ form a directed acyclic
   graph with zero circular dependencies and no dangling relative imports.
2. The Node.js built-in test suite under tests/web/*.test.mjs passes without
   browser globals or external npm packages.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent
WEB_DIR = HERE.parent / "src" / "figwright" / "web"
WEB_TESTS_DIR = HERE / "web"
NODE = shutil.which("node")

_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/|//[^\n]*")
_IMPORT_RE = re.compile(
    r"""(?:^|[;\s])(?:import|export)\s+(?:[^'"]*?\s+from\s+)?['"]([^'"]+)['"]""",
    re.MULTILINE,
)


def _web_js_files() -> list[Path]:
    return sorted(
        path
        for path in WEB_DIR.rglob("*.js")
        if "vendor" not in path.relative_to(WEB_DIR).parts
    )


def _local_imports(path: Path) -> list[Path]:
    source = _COMMENT_RE.sub("", path.read_text(encoding="utf-8"))
    deps: list[Path] = []
    for spec in _IMPORT_RE.findall(source):
        if spec.startswith("."):
            deps.append((path.parent / spec).resolve())
    return deps


def test_web_modules_have_no_circular_dependencies():
    files = [p.resolve() for p in _web_js_files()]
    assert files, "expected non-vendor JS modules under src/figwright/web"

    graph: dict[Path, list[Path]] = {}
    for path in files:
        deps = _local_imports(path)
        for dep in deps:
            assert dep.exists(), f"{path.relative_to(WEB_DIR)} imports missing file {dep}"
        graph[path] = deps

    state: dict[Path, int] = {}  # 0=unvisited, 1=visiting, 2=visited
    stack: list[Path] = []
    cycles: list[str] = []

    def dfs(node: Path) -> None:
        state[node] = 1
        stack.append(node)
        for dep in graph.get(node, ()):
            dep_state = state.get(dep, 0)
            if dep_state == 1:
                idx = stack.index(dep)
                cycle = [p.relative_to(WEB_DIR).as_posix() for p in [*stack[idx:], dep]]
                cycles.append(" -> ".join(cycle))
            elif dep_state == 0:
                dfs(dep)
        stack.pop()
        state[node] = 2

    for node in files:
        if state.get(node, 0) == 0:
            dfs(node)

    assert not cycles, "Circular ES-module imports detected:\n" + "\n".join(cycles)


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_web_node_unit_tests():
    test_files = sorted(str(p) for p in WEB_TESTS_DIR.glob("*.test.mjs"))
    assert test_files, "expected Node test files under tests/web/"
    proc = subprocess.run(
        [NODE, "--test", *test_files],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert proc.returncode == 0, f"node --test failed:\n{proc.stdout}\n{proc.stderr}"
