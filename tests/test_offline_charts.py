"""What the text rules make of real sentences about charts: which kind, which columns, which settings."""

from __future__ import annotations

import pandas as pd
import pytest

from figwright import offline, plot
from test_plot_bio import dose_table, forest_table, survival_table


def groups_table():
    return pd.DataFrame({"treatment": list("aabbcc"), "survival_rate": [80, 82, 60, 64, 71, 70], "EC50": [1, 2, 3, 4, 5, 6.0]})


def cohort_table():
    """Survival data whose columns carry units, with a second number and a second way to group."""
    table = survival_table(sex=["M", "F"] * 21, age=[30 + i % 17 for i in range(42)])
    return table.rename(columns={"weeks": "生存时间（月）", "sex": "性别", "age": "年龄(岁)"})


def curves_table():
    table = dose_table()
    return table.assign(cmp=["A" if i % 2 else "B" for i in range(len(table))])


def regions_table():
    return forest_table().assign(region=["EU", "EU", "US"])


def edit(table: pd.DataFrame, spec: dict, sentence: str) -> tuple[dict, dict, list[str]]:
    """The settled chart before and after the sentence, and what the person is told."""
    before = plot.normalize_spec(spec, table)
    notes: list[str] = []
    after = offline.plot_edit(sentence, plot.describe(table), before, notes=notes)
    return before, plot.normalize_spec(after, table), notes


def changes(table: pd.DataFrame, spec: dict, sentence: str) -> dict:
    before, after, notes = edit(table, spec, sentence)
    assert not notes, notes
    return {k: after.get(k) for k in {*before, *after} - {"guessed"} if (before.get(k) or None) != (after.get(k) or None)}


BARS = {"kind": "bar", "x": "treatment", "y": ["EC50"]}


# ------------------------------------------------- a topic is not a chart kind
@pytest.mark.parametrize(("sentence", "expected"), [
    ('change the title to "Cell survival after treatment"', {"title": "Cell survival after treatment"}),
    ("title: Survival at day 30", {"title": "Survival at day 30"}),
    ("标题改成 细胞生存率", {"title": "细胞生存率"}),
    ("把标题改成“剂量效应曲线”", {"title": "剂量效应曲线"}),
    ("set y label to Survival (%)", {"ylabel": "Survival (%)"}),
    ("y轴改成 生存率(%)", {"ylabel": "生存率(%)"}),
    ("纵轴标题改成 总生存率", {"ylabel": "总生存率"}),
    ("横轴标题改成 RR", {"xlabel": "RR"}),
    ("rename the y axis to IC50 (µM)", {"ylabel": "IC50 (µM)"}),
])
def test_words_in_a_title_do_not_change_the_chart(sentence, expected):
    assert changes(groups_table(), BARS, sentence) == expected


@pytest.mark.parametrize(("sentence", "kind", "y"), [
    ("bar chart of survival rate by treatment", "bar", "survival_rate"),
    ("bar chart of survival_rate", "bar", "survival_rate"),
    ("用柱状图画各组生存率", "bar", None),
    ("剂量效应柱状图", "bar", None),
    ("dose-response bar chart", "bar", None),
    ("box plot of EC50 by treatment", "box", "EC50"),
    ("EC50 箱线图", "box", "EC50"),
    ("细胞存活率 vs 生存分数 箱线图", "box", None),
    ("heatmap of patient survival", "heatmap", None),
    ("line chart of survival over time", "line", None),
    ("use EC50 as the y axis", "box", "EC50"),
    ("plot survival by treatment", "box", None),
    ("生存率", "box", None),
])
def test_a_named_chart_wins_over_its_topic(sentence, kind, y):
    table = groups_table()
    spec = plot.normalize_spec(offline.plot_spec(sentence, plot.describe(table)), table)
    assert spec["kind"] == kind
    assert y is None or spec["y"][0] == y


@pytest.mark.parametrize("sentence", ["use EC50 as the y axis", "用 EC50 作纵轴", "plot survival_rate", "生存率", "add error bars for survival", "突出生存率", "IC50"])
def test_a_passing_mention_keeps_the_kind_of_an_existing_chart(sentence):
    assert edit(groups_table(), BARS, sentence)[1]["kind"] == "bar"


# --------------------------------------------- the names people use for the new charts
@pytest.mark.parametrize("current", [None, {"kind": "bar"}])
@pytest.mark.parametrize(("table", "kind", "sentences"), [
    (survival_table, "survival", [
        "KM曲线", "KM curve by arm", "存活曲线", "画生存曲线", "无进展生存曲线", "生存分析", "对数秩检验", "Kaplan–Meier plot", "log rank test", "PFS curve",
        "OS 曲线", "survival plot", "survival analysis", "plot survival by arm",
    ]),
    (dose_table, "dose", [
        "量效曲线", "剂量-反应曲线", "剂量响应曲线", "剂量效应曲线", "浓度响应曲线", "dose–response curve", "dose response", "concentration-response curve", "4PL fit",
        "四参数拟合", "fit the IC50", "拟合 IC50", "计算 EC50", "IC50 曲线",
    ]),
    (forest_table, "forest", [
        "森林图", "forest plot", "forest plot of metastasis-free survival by subgroup", "forest plot of metabolic traits", "森林图：各亚组总生存期", "meta-analysis",
    ]),
])
def test_the_medical_charts_are_known_by_their_usual_names(table, kind, sentences, current):
    data = table()
    current = current and plot.normalize_spec(current, data)
    found = {s: offline.plot_edit(s, plot.describe(data), current)["kind"] for s in sentences}
    assert found == dict.fromkeys(sentences, kind)


@pytest.mark.parametrize(("sentence", "pooled"), [
    ("forest plot", False), ("森林图", False), ("forest plot of metabolic traits", False), ("forest plot of metastasis-free survival", False),
    ("forest plot without pooling", False), ("森林图，不要合并", False), ("forest plot, no meta-analysis", False),
    ("森林图，合并效应", True), ("forest plot with a pooled estimate", True), ("荟萃分析", True), ("meta 分析森林图", True),
])
def test_studies_are_pooled_only_when_asked(sentence, pooled):
    table = forest_table()
    spec = plot.normalize_spec(offline.plot_spec(sentence, plot.describe(table)), table)
    assert (spec["kind"], spec["fit"]) == ("forest", pooled)


# ------------------------------------------------------- editing the medical charts
SURVIVAL = {"kind": "survival", "x": "生存时间（月）", "y": ["relapse"], "group": "arm"}


@pytest.mark.parametrize(("sentence", "expected"), [
    ("标题改成 6-MP 缓解曲线", {"title": "6-MP 缓解曲线"}),
    ("title: trend in relapse", {"title": "trend in relapse"}),
    ("把曲线加粗", {"line_width": 2.52}),
    ("曲线换成黑白", {"palette": "mono"}),
    ("no error bars", {"error": None}),
    ("去掉置信区间", {"error": None}),
    ("hide the confidence band", {"error": None}),
    ("make the curve thicker, no error bars", {"line_width": 2.52, "error": None}),
    ("group by 性别", {"group": "性别"}),
    ("按性别分组", {"group": "性别"}),
    ("不要分组", {"group": None}),
    ("hide the number at risk table", {"at_risk": False}),
    ("去掉风险人数表", {"at_risk": False}),
    ("不显示删失", {"points": False}),
    ("remove the log-rank test", {"stats": False}),
    ("make the axis labels bigger", {"font_size": 11.5}),
    ("改成单栏宽度 89 mm", {"width": 3.504}),
    ("宽 89 mm，高 60 mm", {"width": 3.504, "height": 2.362}),
])
def test_edits_of_a_survival_chart_change_only_what_they_name(sentence, expected):
    assert changes(cohort_table(), SURVIVAL, sentence) == expected


@pytest.mark.parametrize("sentence", ["用生存时间（月）做横轴", "用生存时间(月)做横轴", "横轴用生存时间", "把横轴换成生存时间（月）", "use 生存时间（月） as the x axis"])
def test_a_column_with_a_unit_can_be_put_on_an_axis(sentence):
    _, after, notes = edit(cohort_table(), {**SURVIVAL, "x": "年龄(岁)"}, sentence)
    assert not notes and (after["kind"], after["x"]) == ("survival", "生存时间（月）")


@pytest.mark.parametrize(("sentence", "expected"), [
    ("标题改成 生长曲线", {"title": "生长曲线"}),
    ("把拟合曲线加粗", {"line_width": 2.52}),
    ("去掉拟合曲线", {"fit": False}),
    ("no fit", {"fit": False}),
    ("show SD error bars", {"error": "sd"}),
    ("误差线用标准误", {"error": "sem"}),
    ("group by cmp", {"group": "cmp"}),
    ("按 cmp 分组", {"group": "cmp"}),
    ("use a linear x axis", {"logx": False}),
    ("dose on a linear axis", {"logx": False}),
    ("x轴改为线性", {"logx": False}),
    ("用线性轴", {"logx": False}),
    ("linear axis", {"logx": False}),
    ("不要对数轴", {"logx": False}),
    ("remove the log scale", {"logx": False}),
])
def test_edits_of_a_dose_response_chart_change_only_what_they_name(sentence, expected):
    assert changes(curves_table(), {"kind": "dose", "group": None}, sentence) == expected


@pytest.mark.parametrize(("sentence", "expected"), [
    ("group by region", {"group": "region"}),
    ("按 region 分组", {"group": "region"}),
    ("合并效应", {"fit": True}),
    ("linear axis", {"logx": False}),
    ("横轴标题改成 OR (95% CI)", {"xlabel": "OR (95% CI)"}),
    ("标题改成 荟萃分析", {"title": "荟萃分析"}),
])
def test_edits_of_a_forest_plot_change_only_what_they_name(sentence, expected):
    assert changes(regions_table(), {"kind": "forest"}, sentence) == expected


def test_a_column_that_is_named_is_no_longer_a_guess():
    before, after, _ = edit(survival_table(), {"kind": "survival"}, "group by arm, title: Relapse")
    assert before["group"] == after["group"] == "arm" and after["title"] == "Relapse"
    assert "group" in before["guessed"] and "group" not in after["guessed"]


def test_another_chart_from_a_survival_chart_measures_the_time_by_group():
    _, after, _ = edit(survival_table(), {"kind": "survival"}, "改成箱线图")
    assert (after["kind"], after["x"], after["y"]) == ("box", "arm", ["weeks"])


# ------------------------------------------------------------------ ordinary charts
@pytest.mark.parametrize(("spec", "sentence", "expected"), [
    (BARS, "不要对数轴", None),
    ({**BARS, "logy": True}, "不要对数轴", {"logy": False}),
    ({**BARS, "logy": True}, "用线性坐标", {"logy": False}),
    (BARS, "y 轴取对数", {"logy": True}),
    (BARS, "把误差线去掉", {"error": None}),
    (BARS, "make the lines thicker", {"line_width": 2.52}),
    (BARS, "改成箱线图，加显著性", {"kind": "box", "stats": True}),
    (BARS, "改成箱线图，加显著性标记，纵轴改成对数", {"kind": "box", "stats": True, "logy": True}),
    (BARS, "变成小提琴图", {"kind": "violin"}),
    (BARS, "不要箱线图，用小提琴图", {"kind": "violin"}),
    (BARS, "use SD error bars and a log y axis", {"error": "sd", "logy": True}),
    (BARS, "只看 a 和 b", {"filters": [{"column": "treatment", "op": "in", "values": ["a", "b"]}]}),
    ({"kind": "scatter", "x": "EC50", "y": ["survival_rate"]}, "加一条趋势线", {"fit": True}),
    ({"kind": "scatter", "x": "EC50", "y": ["survival_rate"], "fit": True}, "去掉趋势线", {"fit": False}),
])
def test_edits_of_an_ordinary_chart(spec, sentence, expected):
    if expected is None:
        before, after, notes = edit(groups_table(), spec, sentence)
        assert before == after and notes
    else:
        assert changes(groups_table(), spec, sentence) == expected


def test_a_column_name_does_not_choose_the_chart():
    table = pd.DataFrame({"Line": list("aabb"), "box_score": [3, 4, 5, 6.0], "violin": [1, 2, 3, 4.0]})
    spec = offline.plot_spec("bar chart of violin by Line", plot.describe(table))
    assert (spec["kind"], spec["x"], spec["y"]) == ("bar", "Line", ["violin"])
    after = edit(table, spec, "plot box_score")[1]
    assert (after["kind"], after["x"], after["y"]) == ("bar", "Line", ["box_score"])


@pytest.mark.parametrize("table_and_spec", [(groups_table, BARS), (survival_table, {"kind": "survival"}), (curves_table, {"kind": "dose"})])
@pytest.mark.parametrize("sentence", ["colour compound B red", "换成蓝色曲线", "把网格去掉", "make it wider"])
def test_a_sentence_that_changes_nothing_says_so(table_and_spec, sentence):
    make, spec = table_and_spec
    before, after, notes = edit(make(), spec, sentence)
    assert before == after, sentence
    assert len(notes) == 1 and notes[0].startswith("offline demo: the chart was not changed")
