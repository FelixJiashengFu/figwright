"""Sentences that name columns, swap them, or set a title, in both languages: what the text rules draw."""

from __future__ import annotations

import pandas as pd
import pytest

from figwright import offline, plot
from test_plot_bio import forest_table


def lab_table():
    rows = [
        (t, 10 + i * 3 + b + h / 10, 90 - i * 7 - b * 2, h, f"B{b}")
        for i, t in enumerate(["Control", "Low", "High"]) for b in (1, 2, 3) for h in (0, 24, 48)
    ]
    return pd.DataFrame(rows, columns=["treatment", "expression", "viability", "time", "batch"])


def mouse_table():
    rows = [
        (g, d, 20 + i * 2 + d / 7, 5 + i + d / 10, s)
        for i, g in enumerate(["对照组", "低剂量组", "高剂量组"]) for d in (0, 7, 14) for s in ("男", "女")
    ]
    return pd.DataFrame(rows, columns=["组别", "天数", "体重", "血糖", "性别"])


def dose_response_table():
    rows = [(d, 100 / (1 + (d / k) ** 1.2), c) for c, k in (("A", 1.0), ("B", 5.0)) for d in (0.01, 0.1, 1, 10, 100) for _ in range(2)]
    return pd.DataFrame(rows, columns=["dose", "response", "compound"])


def follow_up_table():
    return pd.DataFrame([(5 + i, i % 2, g) for g in ("A", "B") for i in range(8)], columns=["time", "event", "group"])


def stage_table():
    arms = [(s, a) for s in ("I", "II", "III") for a in ("x", "y") for _ in range(3)]
    return pd.DataFrame([(f"P{i}", s, a, 10 + i * 1.5) for i, (s, a) in enumerate(arms)], columns=["patient", "stage", "arm", "value"])


TABLES = {
    "lab": lab_table(),
    "mice": mouse_table(),
    "dose": dose_response_table(),
    "剂量": dose_response_table().set_axis(["剂量", "反应", "化合物"], axis=1),
    "follow-up": follow_up_table(),
    "随访": follow_up_table().set_axis(["时间", "事件", "分组"], axis=1),
    "forest": forest_table(),
    "stage": stage_table(),
}
BARS = {"kind": "bar", "x": "treatment", "y": ["expression"]}
WEIGHT = {"kind": "bar", "x": "组别", "y": ["体重"]}


def described(table: pd.DataFrame) -> list[dict]:
    """The columns with every distinct value, as the program describes them to the text rules."""
    return plot.describe(table, values=True)


def draw(table: pd.DataFrame, sentence: str, spec: dict | None = None) -> tuple[dict, dict, list[str]]:
    """The settled chart before and after the sentence, and what the person is told."""
    before = plot.normalize_spec(spec, table) if spec else {}
    notes: list[str] = []
    return before, plot.normalize_spec(offline.plot_edit(sentence, described(table), before, notes=notes), table), notes


def new_chart(table: str, sentence: str, *keys: str) -> tuple:
    _, chart, notes = draw(TABLES[table], sentence)
    assert not notes, notes
    return tuple(chart.get(k) or None for k in ("kind", "x", "y", "group", *keys))


def changes(table: str, spec: dict, sentence: str) -> dict:
    before, after, notes = draw(TABLES[table], sentence, spec)
    assert not notes, notes
    return {k: after.get(k) for k in {*before, *after} - {"guessed"} if (before.get(k) or None) != (after.get(k) or None)}


def told(table: str, spec: dict | None, sentence: str) -> list[str]:
    return draw(TABLES[table], sentence, spec)[2]


# ---------------------------------------- one column takes the place of another
@pytest.mark.parametrize("sentence", [
    "replace expression with viability", "change expression to viability", "swap expression for viability", "switch from expression to viability",
    "substitute viability for expression", "use viability instead of expression", "instead of expression use viability", "viability, not expression",
    "change y from expression to viability", "replace the expression column by the viability column", "expression -> viability",
])
def test_a_replaced_column_leaves_the_chart(sentence):
    assert changes("lab", BARS, sentence) == {"y": ["viability"]}


@pytest.mark.parametrize("sentence", [
    "把体重换成血糖", "把体重改成血糖", "纵轴由体重改为血糖", "将体重替换为血糖", "体重换成血糖", "用血糖代替体重", "把纵轴从体重改成血糖", "不要体重，改用血糖", "画血糖而不是体重",
])
def test_a_replaced_column_leaves_the_chart_in_chinese(sentence):
    assert changes("mice", WEIGHT, sentence) == {"y": ["血糖"]}


@pytest.mark.parametrize(("spec", "sentence", "expected"), [
    (BARS, "replace treatment with batch", {"x": "batch"}),
    (BARS, "change the x axis from treatment to batch", {"x": "batch"}),
    ({**BARS, "group": "batch"}, "replace batch with time", {"group": "time"}),
    ({**BARS, "group": "batch"}, "swap treatment and batch", {"x": "batch", "group": "treatment"}),
    ({**BARS, "y": ["expression", "viability"]}, "replace expression with time", {"y": ["time", "viability"]}),
    ({"kind": "scatter", "x": "expression", "y": ["viability"]}, "replace expression with time", {"x": "time"}),
    ({"kind": "scatter", "x": "expression", "y": ["viability"]}, "swap expression and viability", {"x": "viability", "y": ["expression"]}),
    ({"kind": "hist", "x": "expression"}, "change expression to viability", {"x": "viability"}),
    ({"kind": "line", "x": "time", "y": ["expression"], "group": "treatment"}, "change treatment to batch", {"group": "batch"}),
    (BARS, "change the bar chart of expression to a box plot of viability", {"kind": "box", "y": ["viability"]}),
    (BARS, "replace expression with viability and add SD error bars", {"y": ["viability"], "error": "sd"}),
])
def test_the_new_column_stands_where_the_old_one_was(spec, sentence, expected):
    assert changes("lab", spec, sentence) == expected


@pytest.mark.parametrize("sentence", ["互换组别和性别", "组别和性别互换", "把组别换成性别"])
def test_two_columns_on_the_chart_trade_places(sentence):
    assert changes("mice", {**WEIGHT, "group": "性别"}, sentence) == {"x": "性别", "group": "组别"}


@pytest.mark.parametrize("sentence", ["rename expression to viability", "change the label of expression to viability", "sort treatment by viability"])
def test_a_new_name_or_order_is_not_a_new_column(sentence):
    before, after, notes = draw(TABLES["lab"], sentence, BARS)
    assert before == after and notes[0].startswith("offline demo: the chart was not changed")


@pytest.mark.parametrize("sentence", ["add viability", "also show viability"])
def test_an_added_column_joins_the_others(sentence):
    assert changes("lab", BARS, sentence) == {"y": ["expression", "viability"]}


# ------------------------------------------------------------- x and the groups
@pytest.mark.parametrize("sentence", [
    "bar chart, x=treatment, y=viability, group=batch", "bar chart, x: treatment, y: viability, group: batch", "bar chart, x treatment, y viability, group batch",
    "bar chart of viability by treatment grouped by batch", "bar chart of viability by treatment split by batch", "bar chart grouped by batch, x is treatment, y is viability",
    "bar chart of viability by treatment, coloured by batch", "bar chart of viability grouped by treatment and batch",
])
def test_the_split_column_is_the_group_when_another_is_on_x(sentence):
    assert new_chart("lab", sentence) == ("bar", "treatment", ["viability"], "batch")


@pytest.mark.parametrize(("table", "sentence", "expected"), [
    ("lab", "box plot of viability by treatment split by batch", ("box", "treatment", ["viability"], "batch")),
    ("lab", "violin plot of viability by treatment grouped by batch", ("violin", "treatment", ["viability"], "batch")),
    ("lab", "bar chart of viability grouped by batch", ("bar", "batch", ["viability"], None)),
    ("lab", "box plot of viability by batch", ("box", "batch", ["viability"], None)),
    ("lab", "line chart, x=time, y=viability, group=treatment", ("line", "time", ["viability"], "treatment")),
    ("mice", "柱状图，横轴组别，纵轴体重，按性别分组", ("bar", "组别", ["体重"], "性别")),
    ("mice", "按组别画体重箱线图，按性别分组", ("box", "组别", ["体重"], "性别")),
    ("mice", "按性别分组的体重箱线图", ("box", "性别", ["体重"], None)),
    ("mice", "柱状图 横轴=组别 纵轴=血糖 分组=性别", ("bar", "组别", ["血糖"], "性别")),
])
def test_the_places_named_for_a_new_chart(table, sentence, expected):
    assert new_chart(table, sentence) == expected


@pytest.mark.parametrize(("spec", "sentence", "expected"), [
    (BARS, "group by batch, x treatment", {"group": "batch"}),
    (BARS, "x=treatment, group=batch", {"group": "batch"}),
    (BARS, "x batch, group treatment", {"x": "batch", "group": "treatment"}),
    (BARS, "group by batch", {"x": "batch"}),
    ({**BARS, "group": "batch"}, "group by time", {"group": "time"}),
    ({**BARS, "group": "batch"}, "don't group by batch", {"group": None}),
])
def test_the_places_named_for_a_chart_that_is_there(spec, sentence, expected):
    assert changes("lab", spec, sentence) == expected


# ----------------------------------------- a method written with column names
@pytest.mark.parametrize(("table", "sentence", "expected"), [
    ("dose", "dose response", ("dose", "dose", ["response"], "compound")),
    ("dose", "plot dose response for each compound", ("dose", "dose", ["response"], "compound")),
    ("dose", "dose-response", ("dose", "dose", ["response"], "compound")),
    ("剂量", "剂量反应", ("dose", "剂量", ["反应"], "化合物")),
    ("剂量", "剂量-反应关系", ("dose", "剂量", ["反应"], "化合物")),
    ("follow-up", "time to event by group", ("survival", "time", ["event"], "group")),
    ("follow-up", "time-to-event analysis", ("survival", "time", ["event"], "group")),
    ("随访", "各分组的生存分析", ("survival", "时间", ["事件"], "分组")),
    ("dose", "bar chart of response by dose", ("bar", "dose", ["response"], None)),
    ("dose", "box plot of response by compound", ("box", "compound", ["response"], None)),
])
def test_a_method_whose_words_are_column_names(table, sentence, expected):
    assert new_chart(table, sentence) == expected


def test_a_column_of_survival_times_with_events_is_no_box_plot():
    table = pd.DataFrame({"PFS": range(5, 21), "status": [0, 1] * 8, "arm": list("AB") * 8})
    _, chart, _ = draw(table, "PFS by arm")
    assert (chart["kind"], chart["x"], chart["y"], chart["group"]) == ("survival", "PFS", ["status"], "arm")
    _, chart, _ = draw(table, "box plot of PFS by arm")
    assert (chart["kind"], chart["x"], chart["y"]) == ("box", "arm", ["PFS"])


# ------------------------------------------------------------------ error bars
@pytest.mark.parametrize(("table", "sentence", "expected"), [
    ("lab", "expression by treatment with error bars", ("bar", "treatment", ["expression"], None, "sem")),
    ("lab", "mean expression per batch with SD error bars", ("bar", "batch", ["expression"], None, "sd")),
    ("lab", "mean ± SEM of expression by treatment", ("bar", "treatment", ["expression"], None, "sem")),
    ("lab", "show viability by treatment with 95% CI", ("bar", "treatment", ["viability"], None, "ci95")),
    ("mice", "体重按组别，误差线用标准差", ("bar", "组别", ["体重"], None, "sd")),
    ("mice", "各组体重均值加误差棒", ("bar", "组别", ["体重"], None, "sem")),
    ("lab", "expression over time with SD", ("line", "time", ["expression"], "treatment", "sd")),
])
def test_error_bars_choose_a_chart_that_has_them(table, sentence, expected):
    assert new_chart(table, sentence, "error") == expected


def test_without_error_bars_is_no_reason_for_bars():
    assert new_chart("lab", "expression by treatment without error bars")[0] == "box"


@pytest.mark.parametrize(("spec", "sentence", "kind", "part"), [
    (None, "box plot of expression by treatment with error bars", "box", "no error bars"),
    (None, "箱线图，expression 按 treatment，加误差线", "box", "no error bars"),
    ({"kind": "scatter", "x": "expression", "y": ["viability"]}, "with SD error bars", "scatter", "no error bars"),
    ({"kind": "line", "x": "time", "y": ["expression"]}, "add significance", "line", "no significance marks"),
    (BARS, "log x axis", "bar", "cannot draw the logarithmic axis"),
])
def test_a_setting_the_chart_does_not_have_is_reported(spec, sentence, kind, part):
    _, chart, notes = draw(TABLES["lab"], sentence, spec)
    assert chart["kind"] == kind and [n for n in notes if part in n] == notes and len(notes) == 1


# ------------------------------------------------------- switching things off
@pytest.mark.parametrize(("sentence", "after"), [
    ("no stats", False), ("turn off the stats", False), ("turn the stats off", False), ("stats off", False), ("stats: no", False), ("remove statistics", False),
    ("undo the stats", False), ("取消统计", False), ("去掉统计检验", False), ("add stats", True), ("stats on", True), ("show statistics", True), ("加统计", True),
])
def test_stats_are_switched_on_and_off(sentence, after):
    for start in (True, False):
        before, chart, notes = draw(TABLES["lab"], sentence, {**BARS, "stats": start})
        assert bool(chart["stats"]) is after
        assert (before == chart) == bool(notes) == (start is after)


@pytest.mark.parametrize("sentence", [
    "统计各组体重", "按组别统计平均体重，画柱状图", "各组体重统计", "统计一下各组的体重", "统计各组的平均体重",
    "对各组体重进行统计，画柱状图", "按组别做统计，画体重的柱状图", "对体重进行统计",
])
def test_to_summarise_is_no_test(sentence):
    _, chart, notes = draw(TABLES["mice"], sentence, {**WEIGHT, "y": ["血糖"]})
    assert (chart["kind"], chart["y"], chart["stats"], notes) == ("bar", ["体重"], False, [])


@pytest.mark.parametrize(("sentence", "after"), [
    ("统计检验", True), ("对各组体重做统计检验", True), ("各组有没有统计学差异", True), ("标出统计学意义", True), ("标出显著性", True), ("做统计分析", True), ("加上统计标记", True), ("组间统计比较", True),
    ("加统计", True), ("加上统计", True), ("显示统计结果", True), ("进行统计分析", True), ("进行统计检验", True), ("进行统计学分析", True),
    ("不要统计", False), ("不做统计", False), ("不进行统计", False), ("不进行统计检验", False), ("去掉统计学差异", False),
])
def test_a_test_is_asked_for_in_chinese(sentence, after):
    assert changes("mice", {**WEIGHT, "stats": not after}, sentence) == {"stats": after}


@pytest.mark.parametrize("sentence", [
    "undo log axis", "undo the log axis", "cancel the log scale", "turn off the log axis", "turn the log axis off", "switch off the log scale", "log scale off",
    "get rid of the log axis", "no log axis", "remove the log axis", "撤销对数轴", "取消对数轴", "把对数坐标撤销", "关掉对数轴", "不要对数轴",
])
def test_an_undone_log_axis_is_off(sentence):
    assert changes("lab", {**BARS, "logy": True}, sentence) == {"logy": False}
    before, after, notes = draw(TABLES["lab"], sentence, BARS)
    assert before == after and not after["logy"] and notes


def test_the_log_axis_stays_when_something_else_goes():
    _, after, notes = draw(TABLES["lab"], "log axis and grid off", BARS)
    assert after["logy"] is True and len(notes) == 1 and "'grid'" in notes[0]  # the rules cannot take the grid away, and say so
    assert changes("lab", {**BARS, "stats": True}, "log axis, no stats") == {"logy": True, "stats": False}


# ---------------------------------------------------------------------- titles
@pytest.mark.parametrize(("table", "spec", "sentence", "title"), [
    ("forest", {"kind": "forest"}, "title Meta-analysis of trials", "Meta-analysis of trials"),
    ("lab", {"kind": "scatter", "x": "expression", "y": ["viability"]}, "title Viability vs expression", "Viability vs expression"),
    ("lab", BARS, "title Size distribution of particles", "Size distribution of particles"),
    ("lab", BARS, "add a title Text mining results", "Text mining results"),
    ("lab", BARS, "the title is Viability vs expression", "Viability vs expression"),
    ("lab", BARS, "title Off-target effects", "Off-target effects"),
    ("lab", BARS, "title: Bigger is better", "Bigger is better"),
    ("lab", BARS, "group expression by treatment, title Expression by Treatment", "Expression by Treatment"),
    ("mice", WEIGHT, "标题 体重变化", "体重变化"),
    ("mice", WEIGHT, "标题 太阳辐射的影响", "太阳辐射的影响"),
    ("mice", WEIGHT, "加个标题 只看对照组", "只看对照组"),
])
def test_a_title_needs_no_to_and_no_colon(table, spec, sentence, title):
    assert changes(table, spec, sentence) == {"title": title}


@pytest.mark.parametrize(("sentence", "expected"), [
    ("y label Survival (%)", {"ylabel": "Survival (%)"}),
    ("y axis label Log expression", {"ylabel": "Log expression"}),
    ("title Trial A, log axis", {"title": "Trial A", "logy": True}),
    ("title font size 14", {"font_size": 14.0}),
])
def test_other_words_about_labels(sentence, expected):
    assert changes("lab", BARS, sentence) == expected


@pytest.mark.parametrize("sentence", [
    "title off", "title bigger", "title in bold", "title in the middle", "title 14 pt", "title none", "title and legend off", "标题 去掉", "标题 大一点", "标题 不显示", "标题 居中",
])
def test_what_is_said_about_the_title_is_no_title(sentence):
    _, chart, _ = draw(TABLES["lab"], sentence, {**BARS, "title": "Before"})
    assert chart["title"] in ("Before", "")


# ------------------------------------------------------------- lines over time
def test_another_kind_of_chart_keeps_the_measurement_that_is_shown():
    assert changes("mice", WEIGHT, "改成折线图，横轴用天数") == {"kind": "line", "x": "天数", "group": "组别"}
    assert changes("lab", BARS, "line chart over time") == {"kind": "line", "x": "time", "group": "treatment"}
    assert changes("mice", WEIGHT, "改成箱线图，横轴用天数") == {"kind": "box", "x": "天数"}
    assert changes("mice", WEIGHT, "改成散点图，横轴用天数") == {"kind": "scatter", "x": "天数", "group": "组别"}
    assert changes("mice", WEIGHT, "改成折线图，横轴用天数，纵轴用血糖") == {"kind": "line", "x": "天数", "y": ["血糖"], "group": "组别"}


@pytest.mark.parametrize(("table", "sentence", "expected"), [
    ("lab", "time course of viability", ("line", "time", ["viability"], "treatment")),
    ("lab", "time course of expression for each treatment", ("line", "time", ["expression"], "treatment")),
    ("lab", "viability over time by treatment", ("line", "time", ["viability"], "treatment")),
    ("lab", "time series of viability", ("line", "time", ["viability"], "treatment")),
    ("lab", "line chart of viability vs time", ("line", "time", ["viability"], "treatment")),
    ("mice", "体重的时间进程", ("line", "天数", ["体重"], "组别")),
    ("mice", "各组别体重随时间变化", ("line", "天数", ["体重"], "组别")),
])
def test_a_time_course_is_a_line_along_the_time(table, sentence, expected):
    assert new_chart(table, sentence) == expected


@pytest.mark.parametrize(("table", "spec", "sentence", "expected"), [
    ("lab", BARS, "time course", {"kind": "line", "x": "time", "group": "treatment"}),
    ("lab", BARS, "show the time course of viability", {"kind": "line", "x": "time", "y": ["viability"], "group": "treatment"}),
    ("lab", BARS, "time course of viability by batch", {"kind": "line", "x": "time", "y": ["viability"], "group": "batch"}),
    ("mice", WEIGHT, "画体重随时间的变化", {"kind": "line", "x": "天数", "group": "组别"}),
])
def test_a_time_course_changes_the_chart_that_is_there(table, spec, sentence, expected):
    assert changes(table, spec, sentence) == expected
