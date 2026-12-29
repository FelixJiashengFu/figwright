"""Tests for scripts/check_file_sizes.py baselines, coverage, and anti-slack ratchet."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts" / "check_file_sizes.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("check_file_sizes", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_repo_passes_with_zero_stale_slack():
    mod = _load_module()
    assert mod.check(ROOT) == []
    assert "src/figwright/web/plot.js" not in mod.BASELINE_MAX_LINES
    for rel, ceiling in mod.BASELINE_MAX_LINES.items():
        actual = mod.count_lines(ROOT / rel)
        assert ceiling == actual, f"{rel}: expected 0 slack ({actual}), got baseline {ceiling}"


def test_iter_targets_includes_css_and_mjs():
    mod = _load_module()
    rels = {path.relative_to(ROOT).as_posix() for path, _ in mod.iter_targets(ROOT)}
    css_files = {p.relative_to(ROOT).as_posix() for p in (ROOT / "src" / "figwright" / "web").rglob("*.css") if "vendor" not in p.parts}
    mjs_files = {p.relative_to(ROOT).as_posix() for p in (ROOT / "tests" / "web").rglob("*.mjs")}
    assert len(css_files) >= 5
    assert len(mjs_files) >= 12
    assert css_files <= rels
    assert mjs_files <= rels


def test_ratchet_fails_on_excess_slack(tmp_path: Path):
    mod = _load_module()
    target = tmp_path / "src" / "big.py"
    target.parent.mkdir(parents=True)
    target.write_text("x = 1\n" * 510, encoding="utf-8")

    # Within 20-line slack tolerance passes
    assert mod.check(tmp_path, {"src/big.py": 530}) == []
    # Exceeding 20-line slack tolerance fails
    violations = mod.check(tmp_path, {"src/big.py": 531})
    assert any("max slack 20" in v for v in violations)


def test_ratchet_fails_when_baseline_at_or_below_default(tmp_path: Path):
    mod = _load_module()
    target = tmp_path / "src" / "small.py"
    target.parent.mkdir(parents=True)
    target.write_text("x = 1\n" * 490, encoding="utf-8")

    violations = mod.check(tmp_path, {"src/small.py": 500})
    assert any("at or below default threshold" in v for v in violations)

    violations_below = mod.check(tmp_path, {"src/small.py": 495})
    assert any("at or below default threshold" in v for v in violations_below)


def test_ratchet_fails_on_stale_missing_entry(tmp_path: Path):
    mod = _load_module()
    (tmp_path / "src").mkdir()
    violations = mod.check(tmp_path, {"src/removed.py": 600})
    assert any("does not match any tracked file" in v for v in violations)
