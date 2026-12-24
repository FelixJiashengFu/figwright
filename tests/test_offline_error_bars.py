"""Error bars: the kind that is asked for is the kind that is set, and the caption speaks only of bars that are drawn."""

from __future__ import annotations

import io

import numpy as np
import pandas as pd
import pytest

from figwright import plot
from figwright.export_pptx import plot_to_pptx
from test_offline_sentences import BARS, TABLES, WEIGHT, draw

SUMMARY = pd.DataFrame({"Treatment": ["Control", "Drug A", "Drug B"], "Mean": [10.2, 14.6, 18.9], "SD": [1.1, 1.7, 2.2], "n": [8, 8, 8]})
均值 = pd.DataFrame({"组别": ["对照组", "给药组"], "平均值": [10.2, 14.6], "标准差": [1.1, 1.7]})
SALES = pd.DataFrame({"Region": ["North", "South", "East"], "Sales": [120, 95, 143]})
CURVE = pd.DataFrame({"Hour": [0, 2, 4, 6], "OD": [0.1, 0.2, 0.5, 0.9], "SD": [0.01, 0.02, 0.05, 0.08]})
REPEATED = pd.DataFrame({"Treatment": ["Control", "Drug"] * 5, "Weight": np.arange(20.0, 30.0), "SD": np.arange(1.0, 2.0, 0.1)})
SINGLE = "No error bars, because each bar is a single value."
NO_COLUMN = "offline demo: error bars are calculated from several rows and cannot be taken from a column, so '{}' was not used for them."


def after(table: pd.DataFrame, sentence: str, spec: dict | None = None) -> tuple[list, str | None, list[str]]:
    _, chart, notes = draw(table, sentence, spec or plot.normalize_spec({}, table))
    return chart["y"], chart["error"], notes


def rendered(table: pd.DataFrame, spec: dict) -> dict:
    return plot.render_plot(table, spec)[1]


# ------------------------------------------------------------- the caption
@pytest.mark.parametrize("error", ["sem", "sd", "ci95"])
def test_bars_of_single_values_have_no_error_bars_and_the_caption_says_none(error):
    from pptx import Presentation

    spec = {"kind": "bar", "x": "Region", "y": ["Sales"], "error": error}
    info = rendered(SALES, spec)
    assert info.get("error") is None and plot.caption(info, "en") == plot.caption(info, "zh") == ""
    assert plot.chart_data(SALES, spec)["error"] is None
    assert (info.get("notes") or []) == ([] if error == "sem" else [SINGLE])  # nobody asked for the SEM
    data, _ = plot_to_pptx(SALES, spec, caption=plot.caption(info))
    slide = Presentation(io.BytesIO(data)).slides[0]
    spoken = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
    assert "±" not in spoken + "".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)
    assert not [e for shape in slide.shapes if shape.has_chart for e in shape.chart._chartSpace.iter() if str(e.tag).endswith("}errBars")]


@pytest.mark.parametrize(("error", "name"), [("sem", "SEM"), ("sd", "SD"), ("ci95", "95% CI")])
def test_one_error_bar_is_enough_for_the_caption(error, name):
    table = pd.concat([SALES, pd.DataFrame({"Region": ["North"], "Sales": [130]})])
    spec = {"kind": "bar", "x": "Region", "y": ["Sales"], "error": error}
    info = rendered(table, spec)
    assert (info["error"], plot.chart_data(table, spec)["error"], info.get("notes")) == (error, error, None)
    assert plot.caption(info, "en") == f"Data are shown as mean ± {name}." and plot.caption(info, "zh") == f"数据以均值 ± {name} 表示。"


def test_equal_values_have_no_error_bar_but_are_no_single_values():
    table = pd.DataFrame({"Region": ["North", "North", "South", "South"], "Sales": [5, 5, 7, 7]})
    info = rendered(table, {"kind": "bar", "x": "Region", "y": ["Sales"], "error": "sd"})
    assert info.get("error") is None and not info.get("notes") and plot.caption(info) == ""


def test_a_filter_can_leave_single_values():
    spec = {"kind": "bar", "x": "Treatment", "y": ["Weight"], "error": "sd"}
    assert SINGLE not in rendered(REPEATED, spec).get("notes", [])
    assert SINGLE in rendered(REPEATED, {**spec, "filters": [{"column": "Weight", "op": "range", "max": 21}]})["notes"]


# ------------------------------------------------------------- SD next to "error bars"
@pytest.mark.parametrize("sentence", [
    "bar chart of Mean by Treatment with SD error bars", "bar chart of Mean by Treatment, use the SD column for error bars", "Mean by Treatment, error bars: SD", "plot Mean with SD as the error bars",
    "Mean ± SD by Treatment", "画 Mean 的柱状图，误差棒用 SD", "画 Mean 的柱状图，SD 作为误差线",
])
def test_sd_beside_error_bars_is_their_kind_and_no_measurement(sentence):
    assert after(SUMMARY, sentence) == (["Mean"], "sd", [NO_COLUMN.format("SD")])


@pytest.mark.parametrize("sentence", ["add error bars SD", "error bars from the SD column", "make the error bars SD", "把误差棒设为 SD", "用 SD 画误差棒"])
def test_the_measurements_stay_when_only_the_error_bars_are_named(sentence):
    y = plot.normalize_spec({}, SUMMARY)["y"]
    assert after(SUMMARY, sentence) == (y, "sd", [NO_COLUMN.format("SD")])
    assert "Mean" in y


def test_a_chinese_column_of_standard_deviations():
    for sentence in ("画平均值的柱状图，误差棒用标准差", "画平均值的柱状图，标准差作为误差线"):
        assert after(均值, sentence) == (["平均值"], "sd", [NO_COLUMN.format("标准差")])
    assert after(均值, "把标准误改成标准差")[1] == "sd"


def test_a_column_called_sd_can_still_be_drawn():
    assert after(SUMMARY, "bar chart of SD by Treatment") == (["SD"], "sem", [])
    assert after(SUMMARY, "change Mean to SD", {"kind": "bar", "x": "Treatment", "y": ["Mean"]})[:2] == (["SD"], "sem")
    assert after(均值, "画标准差的柱状图") == (["标准差"], "sem", [])


def test_a_column_of_that_name_beside_several_rows_needs_no_note():
    assert after(REPEATED, "bar chart of Weight by Treatment with SD error bars") == (["Weight"], "sd", [])


def test_asking_for_error_bars_that_cannot_be_drawn_is_answered():
    single = "offline demo: no error bars, because each bar is a single value."
    assert after(SALES, "add error bars") == (["Sales"], "sem", [single])
    assert after(SALES, "误差棒用标准误")[2] == [single]
    assert after(CURVE, "line chart of OD over Hour with SD error bars") == (["OD"], "sd", [NO_COLUMN.format("SD"), single.replace("bar is", "point is")])
    assert after(SALES, "bar chart of Sales by Region", {"kind": "box", "x": "Region", "y": ["Sales"]})[2] == []


# ------------------------------------------------------------- from one kind to another
@pytest.mark.parametrize(("sentence", "now", "error"), [
    ("change error bars from SEM to SD", "sem", "sd"), ("change error bars from SD to SEM", "sd", "sem"), ("replace SD error bars with SEM", "sd", "sem"), ("switch from SD to 95% CI", "sd", "ci95"),
    ("error bars SE", "sd", "sem"), ("CI error bars", "sem", "ci95"), ("SEM error bars instead of SD", "sd", "sem"),
])
def test_the_old_kind_of_error_bars_counts_as_read(sentence, now, error):
    assert after(TABLES["lab"], sentence, {**BARS, "error": now}) == (BARS["y"], error, [])


@pytest.mark.parametrize(("sentence", "now", "error"), [
    ("把标准误改成标准差", "sem", "sd"), ("把标准差改成标准误", "sd", "sem"), ("把误差棒从标准差换成标准误", "sd", "sem"), ("误差线由SD改为95% CI", "sd", "ci95"), ("误差棒用SE", "sd", "sem"),
    ("用标准误代替标准差", "sd", "sem"), ("用标准差代替标准误", "sem", "sd"), ("用标准误替换标准差", "sd", "sem"), ("以标准误取代标准差", "sd", "sem"), ("误差棒用标准误来代替标准差", "sd", "sem"), ("把标准差替换为标准误", "sd", "sem"),
])
def test_the_old_kind_of_error_bars_counts_as_read_in_chinese(sentence, now, error):
    assert after(TABLES["mice"], sentence, {**WEIGHT, "error": now}) == (WEIGHT["y"], error, [])
