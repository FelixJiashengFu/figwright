"""Chinese text is set in Kai in every export, and keeps its bold."""

from __future__ import annotations

import io
import re
import zipfile

import matplotlib

matplotlib.use("Agg")

import pandas as pd
from matplotlib.figure import Figure

from figwright.export_pptx import plot_to_pptx
from figwright.fonts import CHINESE, KAI, name_chinese_font, thicken_chinese


def test_kai_comes_first():
    assert CHINESE[: len(KAI)] == KAI
    assert KAI[0] == "KaiTi"


def test_chinese_runs_ask_for_the_chinese_face_and_latin_ones_do_not():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg"><text font-family="Arial, KaiTi, SimHei" font-weight="bold" fill="#123456">'
        "qPCR 与免疫组化</text></svg>"
    )
    out = name_chinese_font(svg)
    assert re.search(r'<tspan font-family="KaiTi, SimHei"[^>]*stroke="#123456"[^>]*>与免疫组化</tspan>', out)
    assert ">qPCR <tspan" in out


def test_text_without_chinese_is_left_alone():
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><text font-family="Arial, KaiTi">qPCR</text></svg>'
    assert name_chinese_font(svg) == svg


def test_every_text_of_a_native_chart_names_kai():
    table = pd.DataFrame({"分组": ["对照", "对照", "给药", "给药"], "数值": [1.2, 1.4, 2.3, 2.6]})
    data, _ = plot_to_pptx(table, {"kind": "bar", "x": "分组", "y": ["数值"], "title": "给药后升高"})
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        name = next(n for n in z.namelist() if re.fullmatch(r"ppt/charts/chart\d*\.xml", n))
        xml = z.read(name).decode("utf-8")
    titles = re.findall(r"<c:title>.*?</c:title>", xml, re.DOTALL)
    assert len(titles) == 3
    for title in titles:
        assert re.search(r'<a:latin typeface="Arial"/><a:ea typeface="KaiTi"/></a:rPr>', title), title


def test_bold_chinese_in_a_picture_is_thickened_and_bold_latin_is_not():
    fig = Figure()
    chinese, latin, plain = (fig.text(0, at, words, weight=w) for at, words, w in ((0, "升高 2 倍", "bold"), (0.3, "Twofold", "bold"), (0.6, "分组", "normal")))
    thicken_chinese(fig)
    assert chinese.get_path_effects() and chinese.get_weight() == "normal"
    assert not latin.get_path_effects() and latin.get_weight() == "bold"
    assert not plain.get_path_effects()
