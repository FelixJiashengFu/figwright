"""What a table says about itself, to the interface, to the offline rules and to a model."""

import json

import pandas as pd
import pytest

from figwright import generate, plot
from test_generate import Scripted, demo, use

TABLE = pd.DataFrame({"stage": ["I"] * 6 + ["II", "III", "IV", "Low"], "score": range(10)})


def test_the_examples_of_a_column_are_different_values():
    stage = plot.describe(TABLE)[0]
    assert stage["examples"] == ["I", "II", "III", "IV"]
    assert "values" not in stage


def test_a_small_number_is_not_shown_as_zero():
    column = plot.describe(pd.DataFrame({"p": [1.584893e-7, 0.0, 0.00575441, 12345.678912]}))[0]
    assert column["examples"] == [1.58e-7, 0.0, 0.00575, 12345.6789]


def test_only_the_offline_rules_see_every_value(monkeypatch):
    columns = plot.describe(TABLE, values=True)
    assert columns[0]["values"] == ["I", "II", "III", "IV", "Low"]
    model = use(monkeypatch, Scripted(json.dumps({"kind": "bar", "x": "stage", "y": ["score"]})))
    generate.suggest_plot("bars by stage", columns)
    _system, user = model.calls[0]
    assert "III" in user and "Low" not in user


def test_rows_a_volcano_plot_cannot_place_are_reported():
    df = pd.DataFrame({"log2FC": [1.5, -2.0, 0.1, 3.0], "p": [0.01, 0.001, 0.5, 0.0]})
    _data, info = plot.render_plot(df, {"kind": "volcano", "x": "log2FC", "y": ["p"]}, None, "svg")
    assert [n for n in info["notes"] if n.startswith("Rows left out of the volcano plot: 1.")]
    _data, info = plot.render_plot(df[:3], {"kind": "volcano", "x": "log2FC", "y": ["p"]}, None, "svg")
    assert not [n for n in info.get("notes") or [] if "volcano" in n]


@pytest.mark.parametrize("ask", ["去掉 Low", "exclude Low"])
def test_a_value_far_down_the_table_is_known_to_the_offline_rules(monkeypatch, ask):
    demo(monkeypatch)
    spec, _about = generate.suggest_plot(ask, plot.describe(TABLE, values=True), {"kind": "bar", "x": "stage", "y": ["score"]})
    assert spec["filters"] == [{"column": "stage", "op": "not_in", "values": ["Low"]}]
