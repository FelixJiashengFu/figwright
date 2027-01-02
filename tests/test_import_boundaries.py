"""Tests for the AST import boundary checker and subpackage layout."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_checker():
    spec = importlib.util.spec_from_file_location("check_imports", ROOT / "scripts" / "check_imports.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_real_package_has_no_import_boundary_violations():
    checker = _load_checker()
    assert checker.check(ROOT / "src" / "figwright") == []


def test_flat_top_level_module_count_stays_within_target():
    top_level = sorted((ROOT / "src" / "figwright").glob("*.py"))
    assert len(top_level) <= 37


def test_checker_flags_private_cross_module_import(tmp_path: Path):
    pkg = tmp_path / "src" / "figwright"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "a.py").write_text("def _secret():\n    return 1\n", encoding="utf-8")
    (pkg / "b.py").write_text("from .a import _secret\n", encoding="utf-8")
    checker = _load_checker()
    violations = checker.check(pkg)
    assert any("private cross-module import '_secret'" in v for v in violations)


def test_checker_flags_plotting_offline_cross_import(tmp_path: Path):
    pkg = tmp_path / "src" / "figwright"
    (pkg / "plotting").mkdir(parents=True)
    (pkg / "offline").mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "plotting" / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "offline" / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "plotting" / "a.py").write_text("from ..offline import b\n", encoding="utf-8")
    (pkg / "offline" / "b.py").write_text("VALUE = 1\n", encoding="utf-8")
    checker = _load_checker()
    violations = checker.check(pkg)
    assert any("forbidden cross-subpackage import" in v for v in violations)


def test_checker_flags_deferred_plotting_back_import(tmp_path: Path):
    pkg = tmp_path / "src" / "figwright"
    (pkg / "plotting").mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "plotting" / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "plotting" / "plot.py").write_text("X = 1\n", encoding="utf-8")
    (pkg / "plotting" / "helper.py").write_text("def f():\n    from .plot import X\n    return X\n", encoding="utf-8")
    checker = _load_checker()
    violations = checker.check(pkg)
    assert any("deferred back-import" in v for v in violations)
