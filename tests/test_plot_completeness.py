"""Reopening a chart or changing formats must keep the observations behind it."""

import io
from xml.etree import ElementTree
from zipfile import ZipFile

import pandas as pd
import pytest

from figwright import chart_project, export_pptx, plot


def test_case_sensitive_labels_survive_an_edit_round_trip():
    df = plot.load_table("values.csv", b"category,value\n True,1\n False,3\n TRUE,5\n FALSE,4\n")
    spec = {"kind": "bar", "x": "category", "y": ["value"]}
    restored, _ = chart_project.loads(chart_project.dumps(plot.table_csv(df), spec))
    data = plot.chart_data(restored, spec)
    assert data["categories"] == ["True", "False", "TRUE", "FALSE"]
    assert data["series"][0]["values"] == [1, 3, 5, 4]


@pytest.mark.parametrize("kind,limit", [("scatter", 10), ("hist", 6), ("bar", 8), ("box", 8), ("violin", 8)])
def test_group_limits_are_explicit(kind, limit):
    df = pd.DataFrame({"x": range(limit + 1), "value": range(limit + 1), "group": range(limit + 1)})
    spec = {"kind": kind, "x": "x", "y": ["value"], "group": "group", "fit": True}
    with pytest.raises(plot.PlotError, match=f"{limit} groups"):
        plot.render_plot(df, spec)
    if kind in ("scatter", "bar"):
        with pytest.raises(plot.PlotError, match=f"{limit} groups"):
            plot.chart_data(df, spec)


@pytest.mark.parametrize("kind,limit", [("bar", 40), ("heatmap", 200)])
def test_row_and_category_limits_are_explicit(kind, limit):
    df = pd.DataFrame({"x": range(limit + 1), "value": range(limit + 1)})
    with pytest.raises(plot.PlotError, match=f"up to {limit}"):
        plot.render_plot(df, {"kind": kind, "x": "x", "y": ["value"]})


def test_large_native_scatter_keeps_the_last_point():
    df = pd.DataFrame({"x": range(4001), "y": [1] * 4000 + [1234]})
    spec = {"kind": "scatter", "x": "x", "y": ["y"], "fit": True}
    deck, _ = export_pptx.plot_to_pptx(df, spec)
    # python-pptx resolves each index by scanning all points. Read the cache once.
    with ZipFile(io.BytesIO(deck)) as z:
        root = ElementTree.fromstring(z.read("ppt/charts/chart1.xml"))
    values = root.findall(".//{*}yVal//{*}pt/{*}v")
    assert len(values) == len(df)
    assert float(values[-1].text) == 1234


def test_negative_totals_are_not_silently_removed_from_a_pie():
    df = pd.DataFrame({"x": ["a", "b"], "y": [3, -1]})
    with pytest.raises(plot.PlotError, match="negative"):
        plot.chart_data(df, {"kind": "pie", "x": "x", "y": "y"})
