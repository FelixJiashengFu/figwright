"""What the command line prints on a console that is not UTF-8."""

from __future__ import annotations

import codecs
import os
import subprocess
import sys
from pathlib import Path

import pytest

from figwright.console import fallback_for


@pytest.mark.parametrize(("encoding", "shown"), [("gbk", "I2 = 92%, R2 = 0.98, log2, χ2, -2.98 – 样本 1 × 2"), ("ascii", "I2 = 92%, R2 = 0.98, log2, ?2, -2.98 - ?? 1 x 2"), ("utf-8", "I² = 92%, R² = 0.98, log₂, χ², −2.98 – 样本 1 × 2")])
def test_captions_print_on_any_code_page(encoding, shown):
    assert through_console("I² = 92%, R² = 0.98, log₂, χ², −2.98 – 样本 1 × 2", encoding) == shown


def through_console(text, encoding):
    """What a stream in this code page shows, by the handler the app registers for it."""
    codecs.register_error("figwright-test", fallback_for(encoding))
    return text.encode(encoding, "figwright-test").decode(encoding)


@pytest.mark.parametrize("encoding", ["cp1251", "cp1253", "cp874", "cp866", "koi8-r", "cp437", "mac-roman", "cp1252", "gbk", "cp932", "ascii"])
def test_no_code_page_can_stop_a_chart(encoding):
    """Table-based code pages all call themselves "charmap" in the error, which once hid the real one."""
    shown = through_console("Température 5 ± 1 °C · 2 × 10⁵ – Протé", encoding)
    assert "5 " in shown and "2 " in shown and ("10⁵" in shown or "10^5" in shown)


@pytest.mark.parametrize(("text", "shown"), [
    ("dose ½ (10⁵ cells), 10⁻⁵ M, 1½ h", "dose 1/2 (10^5 cells), 10^-5 M, 1 1/2 h"),
    ("m², cm⁻², ¹³C, H₂O, log₁₀, 5₁₀", "m2, cm-2, 13C, H2O, log10, 5 10"),
])
def test_a_number_keeps_its_value_when_the_console_cannot_show_it(text, shown):
    assert through_console(text, "gbk") == shown


def test_only_stdout_is_rewritten_and_messages_keep_the_exact_name(tmp_path):
    table = tmp_path / "t.csv"
    table.write_text("Température,v\nA,1\nB,2\n", encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "cp1251"}
    command = [sys.executable, "-m", "figwright", "plot", str(table), "-o", str(tmp_path / "t.svg"), "--kind", "bar"]
    out = subprocess.run(command, check=False, capture_output=True, env=env)
    assert out.returncode == 0, out.stderr.decode("cp1251")
    assert "Temp\\xe9rature" in out.stderr.decode("cp1251")


def test_a_chart_is_not_lost_to_the_code_page(tmp_path):
    table = Path(__file__).parents[1] / "src/figwright/data/bcg-vaccine-trials-1994.csv"
    env = {**os.environ, "PYTHONIOENCODING": "gbk"}
    command = [sys.executable, "-m", "figwright", "plot", str(table), "-o", str(tmp_path / "forest.svg"), "--kind", "forest", "--fit"]
    out = subprocess.run(command, check=False, capture_output=True, env=env)
    assert out.returncode == 0, out.stderr.decode("gbk", "replace")
    assert "I2 = 92%" in out.stdout.decode("gbk")
