"""Sentences that name a group next to the measurement, a new axis title, or a time: the measurement stays, and nothing is dropped in silence."""

from __future__ import annotations

import pandas as pd
import pytest

from test_offline_filters import drop, keep
from test_offline_ranges import CLINIC, SALES, UNREAD, ZH_CLINIC
from test_offline_sentences import BARS, TABLES, WEIGHT, draw

# One time only, and a second measurement.
TUMOUR = pd.DataFrame([(g, f"m{i + 6 * j}", 72, 400 - 100 * j + 9 * i, 25 - j + i / 5) for j, g in enumerate(["vehicle", "drug"]) for i in range(1, 7)],
                      columns=["group", "animal", "timepoint_h", "tumour_volume_mm3", "body_weight_g"])
CO2 = pd.DataFrame([(y, m, 400 + 2.5 * (y - 2020) + m % 6) for y in (2024, 2025, 2026) for m in range(1, 13)], columns=["year", "month", "co2_ppm"])
OWN = {**TABLES, "clinic": CLINIC, "诊所": ZH_CLINIC, "sales": SALES, "tumour": TUMOUR, "co2": CO2}
BMI = {"kind": "box", "x": "Arm", "y": ["BMI"]}
SOLD = {"kind": "bar", "x": "Region", "y": ["Sales"]}
OVER_DAYS = {"kind": "line", "x": "天数", "group": "组别"}
OVER_TIME = {"kind": "line", "x": "time", "group": "treatment"}
UNKNOWN = "offline demo: no filter was added, because the table has no value called "
UNCHANGED = "offline demo: the chart was not changed"
NO_TIMES = "offline demo: nothing is drawn over time, because the table has no column of times"


def new(table: str, sentence: str) -> tuple[tuple, list[str]]:
    """Kind, x, y, group and filters of a new chart, and what the person is told."""
    _, chart, notes = draw(OWN[table], sentence)
    return tuple(chart.get(k) or None for k in ("kind", "x", "y", "group", "filters")), notes


def edit(table: str, spec: dict, sentence: str) -> tuple[dict, list[str]]:
    before, after, notes = draw(OWN[table], sentence, spec)
    return {k: after.get(k) for k in {*before, *after} - {"guessed"} if (before.get(k) or None) != (after.get(k) or None)}, notes


# ---------------------------------------- a filter next to the measurement
@pytest.mark.parametrize(("table", "sentence", "expected"), [
    ("lab", "box plot of viability in Control", ("box", "treatment", ["viability"], None, [keep("treatment", "Control")])),
    ("lab", "bar chart of viability without Control", ("bar", "treatment", ["viability"], None, [drop("treatment", "Control")])),
    ("clinic", "violin plot of BMI without P001", ("violin", "Sex", ["BMI"], None, [drop("Patient ID", "P001")])),
    ("clinic", "Age in Placebo and Treatment", ("box", "Arm", ["Age"], None, [keep("Arm", "Placebo", "Treatment")])),
    ("mice", "体重只看对照组", ("box", "组别", ["体重"], None, [keep("组别", "对照组")])),
    ("mice", "体重去掉低剂量组", ("box", "组别", ["体重"], None, [drop("组别", "低剂量组")])),
    ("tumour", "body_weight_g without m1 by group", ("box", "group", ["body_weight_g"], None, [drop("animal", "m1")])),
    ("mice", "只看第14天各组体重柱状图", ("bar", "组别", ["体重"], None, [keep("天数", "14")])),
    ("mice", "只看男性各组体重柱状图", ("bar", "组别", ["体重"], None, [keep("性别", "男")])),
    ("lab", "viability by treatment at 24 h only", ("box", "treatment", ["viability"], None, [keep("time", "24")])),
    ("mice", "只看第14天的各组体重", ("box", "组别", ["体重"], None, [keep("天数", "14")])),
    ("mice", "只看高剂量组体重随天数变化", ("line", "天数", ["体重"], None, [keep("组别", "高剂量组")])),
    ("sales", "sales by region where product is A", ("box", "Region", ["Sales"], None, [keep("Product", "A")])),
    ("lab", "only the High group viability over time", ("line", "time", ["viability"], None, [keep("treatment", "High")])),
])
def test_a_filter_leaves_the_measurement_alone(table, sentence, expected):
    assert new(table, sentence) == (expected, [])


def test_a_histogram_of_some_rows():
    _, chart, notes = draw(TABLES["lab"], "histogram of viability in Control")
    assert (chart["kind"], chart["x"], chart["filters"], notes) == ("hist", "viability", [keep("treatment", "Control")], [])


@pytest.mark.parametrize(("table", "spec", "sentence", "expected"), [
    ("lab", BARS, "show viability in Control", {"y": ["viability"], "filters": [keep("treatment", "Control")]}),
    ("lab", BARS, "plot viability without Low", {"y": ["viability"], "filters": [drop("treatment", "Low")]}),
    ("mice", WEIGHT, "血糖只看对照组", {"y": ["血糖"], "filters": [keep("组别", "对照组")]}),
    ("mice", WEIGHT, "只看男性血糖", {"y": ["血糖"], "filters": [keep("性别", "男")]}),
    ("mice", WEIGHT, "低剂量组就不要了", {"filters": [drop("组别", "低剂量组")]}),
    ("clinic", BMI, "where Sex is Female and Stage is II", {"filters": [keep("Sex", "Female"), keep("Stage", "II")]}),
    ("clinic", BMI, "whose Sex is Female", {"filters": [keep("Sex", "Female")]}),
    ("sales", SOLD, "only North except A", {"filters": [keep("Region", "North"), drop("Product", "A")]}),
    ("sales", SOLD, "only North but not A", {"filters": [keep("Region", "North"), drop("Product", "A")]}),
])
def test_a_filter_and_a_measurement_in_one_edit(table, spec, sentence, expected):
    assert edit(table, spec, sentence) == (expected, [])


@pytest.mark.parametrize(("table", "sentence", "x"), [
    ("lab", "box plot of viability, exclude B1", "treatment"), ("lab", "viability by treatment without B1", "treatment"), ("tumour", "box plot of tumour_volume_mm3, exclude m1", "group"),
    ("mice", "体重箱线图，去掉男性", "组别"), ("lab", "box plot of viability, only B1 and B2", "batch"),
])
def test_one_value_left_out_does_not_choose_the_axis(table, sentence, x):
    (_, axis, _, group, rules), notes = new(table, sentence)
    assert (axis, group, len(rules), notes) == (x, None, 1, [])


def test_two_values_that_were_picked_are_drawn_apart():
    """They were pooled in one box before, and nothing said so."""
    (_, axis, _, group, rules), notes = new("lab", "box plot of viability by treatment, only B1 and B2")
    assert (axis, group, len(rules), notes) == ("treatment", "batch", 1, [])


def test_the_axis_is_not_the_column_with_one_group_left():
    assert new("clinic", "box plot of BMI excluding Male")[0][1] != "Sex"


@pytest.mark.parametrize(("table", "sentence", "note"), [
    ("mice", "只看中剂量组体重柱状图", f"{UNKNOWN}中剂量组."), ("lab", "only treated groups, bar chart of viability by batch", f"{UNKNOWN}treated groups."),
    ("clinic", "women only, by Stage", UNREAD), ("clinic", "smokers only, violin plot", UNREAD), ("mice", "只看用药组", f"{UNKNOWN}用药组."),
])
def test_an_only_that_was_not_understood_is_reported(table, sentence, note):
    (_, _, y, _, rules), notes = new(table, sentence)
    assert y and rules is None and len(notes) == 1 and notes[0].startswith(note), notes


@pytest.mark.parametrize(("table", "spec", "sentence"), [
    ("lab", BARS, "I only want a box plot"), ("lab", BARS, "I only want to see viability"), ("lab", BARS, "only the viability column"), ("lab", BARS, "not only expression but also viability"),
    ("lab", BARS, "only label the significant ones"), ("lab", BARS, "keep the same groups, box plot"), ("mice", WEIGHT, "不仅看体重，还看血糖"), ("mice", WEIGHT, "我只想看血糖"),
])
def test_only_about_the_chart_is_no_filter(table, spec, sentence):
    changed, notes = edit(table, spec, sentence)
    assert changed and "filters" not in changed and not notes, notes


# ---------------------------------------- a measurement that is refused
@pytest.mark.parametrize("sentence", [
    "remove expression and add viability", "plot viability but not expression", "viability only, no expression", "don't show expression, add viability", "no expression, show viability",
])
def test_a_refused_measurement_goes(sentence):
    assert edit("lab", BARS, sentence) == ({"y": ["viability"]}, [])


@pytest.mark.parametrize("sentence", ["去掉体重，加上血糖", "只看血糖不看体重", "体重不要了，换血糖", "不画体重，画血糖", "别画体重，加血糖"])
def test_a_refused_measurement_goes_in_chinese(sentence):
    assert edit("mice", WEIGHT, sentence) == ({"y": ["血糖"]}, [])


# ---------------------------------------- the same column on both sides of "change ... to"
@pytest.mark.parametrize(("table", "spec", "sentence", "title"), [
    ("clinic", BMI, "change BMI to BMI (kg/m2)", "BMI (kg/m2)"), ("诊所", {"kind": "box", "x": "组别", "y": ["血红蛋白"]}, "把血红蛋白改成血红蛋白(g/dL)", "血红蛋白(g/dL)"),
    ("mice", WEIGHT, "把体重改成体重(g)", "体重(g)"), ("lab", {**BARS, "y": ["viability"]}, "change viability to Viability (%)", "Viability (%)"),
    ("lab", BARS, "change expression to Expression (a.u.)", "Expression (a.u.)"),
])
def test_a_unit_added_to_a_column_is_its_axis_title(table, spec, sentence, title):
    assert edit(table, spec, sentence) == ({"ylabel": title}, [])


@pytest.mark.parametrize("sentence", [
    "change expression to be shown over time", "turn expression into a time course", "convert expression to a time course", "change expression bars to time series lines",
    "replace the expression bars with a time course", "change expression bars to a line chart over time", "change expression to a line chart against time",
])
def test_a_measurement_changed_into_a_time_course_stays(sentence):
    assert edit("lab", BARS, sentence) == (OVER_TIME, [])


@pytest.mark.parametrize("sentence", [
    "把体重柱状图改成随天数变化的折线图", "把体重改成随天数变化", "将体重图改为随天数变化的曲线", "把体重改成横轴为天数的折线图", "把体重改成对天数作图", "改成体重随天数变化的折线图",
])
def test_a_measurement_changed_into_a_time_course_stays_in_chinese(sentence):
    assert edit("mice", WEIGHT, sentence) == (OVER_DAYS, [])


def test_a_box_plot_becomes_a_time_course():
    assert edit("mice", {**WEIGHT, "kind": "box"}, "把体重箱线图改成随天数的折线图") == (OVER_DAYS, [])
    assert edit("lab", BARS, "change expression to viability over time") == ({**OVER_TIME, "y": ["viability"]}, [])


# ---------------------------------------- the axes
@pytest.mark.parametrize("sentence", ["以天数为横轴画体重", "以天数为横轴，体重为纵轴", "用天数当横轴，体重当纵轴", "天数在横轴，体重在纵轴", "体重为纵轴，天数为横轴", "体重在y轴，天数在x轴"])
def test_the_column_before_the_word_axis(sentence):
    (_, x, y, group, _), notes = new("mice", sentence)
    assert (x, y, group, notes) == ("天数", ["体重"], None, [])


@pytest.mark.parametrize("sentence", ["天数为横轴", "以天数为横轴", "天数在横轴", "把天数放在横轴"])
def test_the_column_before_the_word_axis_in_an_edit(sentence):
    assert edit("mice", WEIGHT, sentence) == ({"x": "天数"}, [])


@pytest.mark.parametrize("sentence", [
    "violin plot of expression grouped by treatment, split by batch", "violin plot of expression split by batch, grouped by treatment", "violin plot of expression grouped by treatment and batch",
])
def test_grouped_by_one_and_split_by_the_other(sentence):
    assert new("lab", sentence) == (("violin", "treatment", ["expression"], "batch", None), [])


@pytest.mark.parametrize(("sentence", "expected"), [("control group viability over time", "treatment"), ("the Control group viability", None)])
def test_the_word_group_before_a_measurement_is_no_group(sentence, expected):
    (_, _, y, group, _), notes = new("lab", sentence)  # a line over time gets the treatments with or without that word
    assert (y, group) == (["viability"], expected) and "nothing was done with" in notes[0]


def test_a_group_column_that_is_named():
    assert new("lab", "bar chart, x treatment, y viability, group batch") == (("bar", "treatment", ["viability"], "batch", None), [])


# ---------------------------------------- over time
@pytest.mark.parametrize("sentence", ["plot tumour volume mm3 over time", "tumour_volume_mm3 over time by group", "time course of tumour_volume_mm3"])
def test_without_different_times_no_line_joins_the_groups(sentence):
    (kind, x, y, _, _), notes = new("tumour", sentence)
    assert (kind, x, y) == ("box", "group", ["tumour_volume_mm3"]) and len(notes) == 1 and notes[0].startswith(NO_TIMES)


@pytest.mark.parametrize(("sentence", "x", "group"), [
    ("co2_ppm over the months for each year", "month", "year"), ("co2_ppm over the months", "month", None), ("co2_ppm over the years", "year", None), ("co2_ppm over time", "year", None),
    ("co2_ppm over the months, coloured by year", "month", "year"),
])
def test_the_period_in_the_sentence_is_the_axis(sentence, x, group):
    assert new("co2", sentence) == (("line", x, ["co2_ppm"], group, None), [])


# ---------------------------------------- titles
@pytest.mark.parametrize(("sentence", "expected"), [
    ("x label Drug and y label Expression", {"xlabel": "Drug", "ylabel": "Expression"}), ("xlabel Time (h) ylabel Expression", {"xlabel": "Time (h)", "ylabel": "Expression"}),
    ("x label Drug, y label Expression", {"xlabel": "Drug", "ylabel": "Expression"}), ("横轴标题 药物 纵轴标题 表达量", {"xlabel": "药物", "ylabel": "表达量"}),
    ("x label Drug and y label Expression and title: Fig 1", {"xlabel": "Drug", "ylabel": "Expression", "title": "Fig 1"}),
    ("rename the x axis to Drug and the y axis to Level", {"xlabel": "Drug", "ylabel": "Level"}), ("x label: Drug and dose, y label: Mean and SD", {"xlabel": "Drug and dose", "ylabel": "Mean and SD"}),
    ("标题：药物实验 横轴：药物 纵轴：表达", {"title": "药物实验", "xlabel": "药物", "ylabel": "表达"}), ("title Role of x and y axis genes", {"title": "Role of x and y axis genes"}),
    ("标题 红色荧光蛋白", {"title": "红色荧光蛋白"}), ("title Red blood cells", {"title": "Red blood cells"}),
])
def test_one_label_ends_where_the_next_begins(sentence, expected):
    assert edit("lab", BARS, sentence) == (expected, [])


@pytest.mark.parametrize("sentence", ["标题 红色", "标题改成红色", "标题 黑体", "标题 居左", "标题 靠左", "title red", "title to red", "move the title to the left", "move the title to the bottom", "put the title on the right"])
def test_the_look_of_the_title_is_not_its_text(sentence):
    changed, notes = edit("lab", BARS, sentence)
    assert not changed and len(notes) == 1 and notes[0].startswith(UNCHANGED)
