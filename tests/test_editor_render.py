"""Regression tests for partitioned SVG layers and incremental DOM patching in editor.js.

Needs node on PATH; skipped when it is missing.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent
SCRIPT = HERE / "editor" / "test_editor_patching.mjs"
node = shutil.which("node")
pytestmark = pytest.mark.skipif(not node, reason="node is not installed")


def test_editor_incremental_patching_and_sync():
    proc = subprocess.run([node, str(SCRIPT)], check=False, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    assert "ALL EDITOR PATCHING TESTS PASSED" in proc.stdout
