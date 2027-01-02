"""CI guardrail enforcing module import boundaries inside ``src/figwright/``.

Checks:
1. No cross-module import of a single-underscore private symbol (``_foo``) from
   any ``figwright`` module.
2. No imports in either direction between ``figwright.plotting`` and
   ``figwright.offline`` (or the ``figwright.plot`` compatibility shim).
3. No deferred back-imports inside functions/methods targeting plotting entry
   points (``figwright.plot``, ``figwright.plotting``, ``figwright.plotting.plot``,
   or ``figwright.plotting.bio``).
4. No circular imports inside ``figwright.plotting`` or ``figwright.offline``.
"""

from __future__ import annotations

import ast
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = ROOT / "src" / "figwright"
PLOTTING_ENTRYPOINTS = frozenset(
    {
        "figwright.plot",
        "figwright.plotting",
        "figwright.plotting.plot",
        "figwright.plotting.bio",
    }
)


def module_name_for(path: Path, src_root: Path) -> str:
    rel = path.relative_to(src_root).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def resolve_import_from(path: Path, src_root: Path, node: ast.ImportFrom) -> str:
    if node.level == 0:
        return node.module or ""
    rel = path.relative_to(src_root).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    # For a regular module `a.b.c`, level=1 refers to package `a.b`.
    # For a package `__init__.py` (`a.b`), level=1 refers to `a.b` itself.
    is_init = path.name == "__init__.py"
    up = node.level - 1 if is_init else node.level
    base = parts[:-up] if up > 0 else parts
    if node.module:
        return ".".join([*base, *node.module.split(".")])
    return ".".join(base)


def _is_private_symbol(name: str) -> bool:
    return name.startswith("_") and not (name.startswith("__") and name.endswith("__"))


def _subpackage(mod: str) -> str | None:
    if mod == "figwright.plotting" or mod.startswith("figwright.plotting.") or mod == "figwright.plot":
        return "plotting"
    if mod == "figwright.offline" or mod.startswith("figwright.offline."):
        return "offline"
    return None


def _iter_imports(tree: ast.AST, in_function: bool = False):
    for child in ast.iter_child_nodes(tree):
        if isinstance(child, (ast.Import, ast.ImportFrom)):
            yield child, in_function
        elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield from _iter_imports(child, in_function=True)
        else:
            yield from _iter_imports(child, in_function=in_function)


def _find_cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    visited: set[str] = set()
    active: list[str] = []
    active_set: set[str] = set()
    cycles: list[list[str]] = []
    seen_canonical: set[tuple[str, ...]] = set()

    def dfs(node: str) -> None:
        visited.add(node)
        active.append(node)
        active_set.add(node)
        for nxt in sorted(graph.get(node, ())):
            if nxt in active_set:
                start = active.index(nxt)
                cycle = [*active[start:], nxt]
                canon = tuple(sorted(cycle[:-1]))
                if canon not in seen_canonical:
                    seen_canonical.add(canon)
                    cycles.append(cycle)
            elif nxt not in visited:
                dfs(nxt)
        active.pop()
        active_set.remove(node)

    for node in sorted(graph):
        if node not in visited:
            dfs(node)
    return cycles


def check(package_dir: Path = PACKAGE_DIR) -> list[str]:
    src_root = package_dir.parent
    violations: list[str] = []
    known_modules: set[str] = set()
    subpkg_graphs: dict[str, dict[str, set[str]]] = {
        "plotting": defaultdict(set),
        "offline": defaultdict(set),
    }

    py_files = sorted(package_dir.rglob("*.py"))
    for path in py_files:
        known_modules.add(module_name_for(path, src_root))

    for path in py_files:
        rel = path.relative_to(src_root).as_posix()
        mod = module_name_for(path, src_root)
        src_subpkg = _subpackage(mod)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

        for node, deferred in _iter_imports(tree):
            targets: list[tuple[str, str | None]] = []
            if isinstance(node, ast.ImportFrom):
                base_mod = resolve_import_from(path, src_root, node)
                if not base_mod.startswith("figwright"):
                    continue
                for alias in node.names:
                    name = alias.name
                    if _is_private_symbol(name):
                        violations.append(
                            f"{rel}:{node.lineno}: private cross-module import '{name}' from '{base_mod}'"
                        )
                    candidate = f"{base_mod}.{name}" if base_mod else name
                    if candidate in known_modules:
                        targets.append((candidate, name))
                    else:
                        targets.append((base_mod, name))
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("figwright"):
                        targets.append((alias.name, None))

            for target_mod, _sym in targets:
                dst_subpkg = _subpackage(target_mod)
                if src_subpkg in ("plotting", "offline") and dst_subpkg in ("plotting", "offline") and src_subpkg != dst_subpkg:
                    violations.append(
                        f"{rel}:{node.lineno}: forbidden cross-subpackage import from '{src_subpkg}' to '{target_mod}'"
                    )
                if deferred and src_subpkg == "plotting" and target_mod in PLOTTING_ENTRYPOINTS:
                    violations.append(
                        f"{rel}:{node.lineno}: deferred back-import into plotting entry point '{target_mod}'"
                    )
                if (
                    src_subpkg in ("plotting", "offline")
                    and dst_subpkg == src_subpkg
                    and target_mod != mod
                    and mod != "figwright.plot"
                    and target_mod != "figwright.plot"
                ):
                    subpkg_graphs[src_subpkg][mod].add(target_mod)

    for subpkg, graph in subpkg_graphs.items():
        for cycle in _find_cycles(graph):
            violations.append(f"circular import in '{subpkg}' subpackage: {' -> '.join(cycle)}")

    return violations


def main() -> int:
    violations = check()
    if violations:
        print("Import boundary check failed:", file=sys.stderr)
        for item in violations:
            print(f"  - {item}", file=sys.stderr)
        return 1
    print("Import boundary check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
