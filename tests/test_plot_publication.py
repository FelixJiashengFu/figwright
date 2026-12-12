"""Physical figure sizing and redundant encodings in the workshop and exports."""

import io
import json
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pptx import Presentation
from pptx.enum.dml import MSO_LINE_DASH_STYLE, MSO_PATTERN
from pptx.util import Pt

from figwright import cli, export_pptx, plot
from figwright.server import create_app


TABLE = "x,condition,y\n1,A,1\n1,A,5\n2,A,2\n1,B,2\n2,B,1\n"
STYLE = {
    "x": "x", "y": ["y"], "group": "condition", "colors": [None, "#AB32EF"],
    "font_size": 8, "line_width": 1.2, "marker_size": 4, "line_style": "contrast",
    "width": 85 / 25.4, "height": 64 / 25.4, "grid": "both",
}


@pytest.fixture
def df():
    return plot.load_table("groups.csv", TABLE.encode())


@pytest.mark.parametrize("value", ["#abcdef", ["#f00"], [1], ["#abcd12 "], ["red"], [None] * 201])
def test_color_overrides_are_bounded_rgb(value, df):
    with pytest.raises(plot.PlotError, match="RRGGBB"):
        plot.normalize_spec({"colors": value}, df)


def test_style_defaults_and_numeric_limits(df):
    spec = plot.normalize_spec({
        "font_size": None, "line_width": 300, "marker_size": -4,
        "grid": "bad", "cmap": "bad", "line_style": "unknown",
    }, df)
    assert spec["font_size"] is None
    assert spec["line_width"] == 6 and spec["marker_size"] == 2
    assert spec["grid"] == "theme" and spec["cmap"] == spec["line_style"] == "auto"
    assert plot.normalize_spec(spec, df) == spec


def test_web_reports_actual_colors_in_legend_order():
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as client:
        r = client.post("/api/plot/render", json={"csv": TABLE, "spec": dict(STYLE, kind="line", palette="viridis")})
    assert r.status_code == 200
    result = r.json()
    assert [s["label"] for s in result["series_styles"]] == ["A", "B"]
    assert result["series_styles"][1]["color"] == "#ab32ef"
    assert all(s["color"] in result["svg"] for s in result["series_styles"])
    assert "stroke-dasharray" in result["svg"]
    assert "stroke-width: 1.2" in result["svg"]
    assert float(ET.fromstring(result["svg"]).attrib["width"][:-2]) == pytest.approx(85 / 25.4 * 72)


def test_cli_preserves_physical_chart_dimensions(tmp_path):
    inp = tmp_path / "groups.csv"
    inp.write_text(TABLE, encoding="utf-8")
    out = tmp_path / "chart.png"
    assert cli.main(["plot", str(inp), "--spec", json.dumps(dict(STYLE, kind="line")),
                     "--dpi", "300", "-o", str(out)]) == 0
    with Image.open(out) as im:
        assert im.size == pytest.approx((85 / 25.4 * 300, 64 / 25.4 * 300), abs=1)


@pytest.mark.parametrize("kind", ["line", "bar", "scatter"])
def test_print_styles_reach_native_series_and_do_not_change_data(df, kind):
    spec = dict(STYLE, kind=kind)
    data, _ = export_pptx.plot_to_pptx(df, spec)
    chart = Presentation(io.BytesIO(data)).slides[0].shapes[0].chart
    old = plot.chart_data(df, {"kind": kind, "x": "x", "y": ["y"], "group": "condition"})
    assert [list(s.values) for s in chart.series] == [s["values"] for s in old["series"]]
    assert chart.font.size == Pt(8)
    assert chart.value_axis.tick_labels.font.size == Pt(7)
    assert chart.category_axis.has_major_gridlines and chart.value_axis.has_major_gridlines
    series = chart.series[1]
    if kind == "bar":
        assert series.format.fill.pattern == MSO_PATTERN.UPWARD_DIAGONAL
        assert str(series.format.fill.back_color.rgb) == "AB32EF"
        svg, _ = plot.render_plot(df, spec)
        assert b"<pattern" in svg
    else:
        assert chart.series[0].marker.style != series.marker.style
        assert series.marker.size == 4
        assert str(series.marker.format.fill.fore_color.rgb) == "AB32EF"
    if kind == "line":
        assert series.format.line.dash_style == MSO_LINE_DASH_STYLE.DASH
        assert series.format.line.width == Pt(1.2)


def test_single_series_bars_edit_categories_and_disable_theme_grid(df):
    spec = dict(STYLE, kind="bar", group=None, grid="none")
    data, _ = export_pptx.plot_to_pptx(df, spec, "blueprint")
    chart = Presentation(io.BytesIO(data)).slides[0].shapes[0].chart
    assert not chart.category_axis.has_major_gridlines and not chart.value_axis.has_major_gridlines
    assert chart.series[0].points[1].format.fill.pattern == MSO_PATTERN.UPWARD_DIAGONAL
    assert plot.series_dash(1, "mono", "theme", "solid") == "-"


def test_native_doughnut_color_overrides_keep_percentages(df):
    data, _ = export_pptx.plot_to_pptx(df, dict(STYLE, kind="pie"))
    with ZipFile(io.BytesIO(data)) as deck:
        root = ET.fromstring(deck.read("ppt/charts/chart1.xml"))
    flags = root.findall(".//{*}showPercent")
    assert flags and all(f.attrib["val"] == "1" for f in flags)
    assert all(f.attrib["val"] == "0" for f in root.findall(".//{*}showVal"))


def test_heatmap_color_map_affects_pixels(df):
    spec = {"kind": "heatmap", "y": ["x", "y"], "x": "condition"}
    images = [plot.render_plot(df, dict(spec, cmap=c), fmt="png", dpi=72)[0] for c in ("magma", "cividis")]
    assert images[0] != images[1]


def test_plot_suggestion_preserves_local_styling_without_disclosing_it(monkeypatch, df):
    from figwright import generate
    from figwright.providers.base import ChatResult, Provider

    class Scripted(Provider):
        def chat(self, system, user, **kwargs):
            assert "marker_size" not in user and "#AB32EF" not in user
            return ChatResult(text='{"kind":"hist","x":"y"}')

    provider = Scripted({"id": "scripted", "type": "openai", "model": "stub"})
    monkeypatch.setattr(generate, "provider_for_role", lambda *args: provider)
    current = dict(STYLE, kind="line", stats=True)
    result, _ = generate.suggest_plot("histogram", plot.describe(df), current, cfg={})
    assert result["kind"] == "hist" and result["x"] == "y"
    assert not {"y", "group", "stats"}.intersection(result)
    for key in ("colors", "grid", "line_style", "font_size", "width", "height", "line_width", "marker_size"):
        assert result[key] == STYLE[key]


def test_plot_suggestion_switching_palette_clears_custom_colors(monkeypatch, df):
    from figwright import generate
    from figwright.providers.mock import MockProvider

    mock = MockProvider({"id": "mock", "type": "mock", "model": ""})
    monkeypatch.setattr(generate, "provider_for_role", lambda *args: mock)
    result, _ = generate.suggest_plot("换成灰度配色", plot.describe(df), dict(STYLE, kind="line"), cfg={})
    assert result["palette"] == "mono" and result["colors"] == []
    assert result["font_size"] == STYLE["font_size"]
