"""The text rules say what they drew and what they did not use.

A guess that nobody notices is worse than no chart: "at 10 uM" must not draw
every concentration without a word, and a dose that is only a condition must not
become the measurement.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import figwright
from figwright import generate, offline, plot
from figwright.offline import notes as offline_notes
from figwright.providers.mock import MockProvider

NOTES_JS = Path(figwright.__file__).parent / "web" / "notes.js"
NODE = shutil.which("node")
UNUSED = "offline demo: these words were not used: "


def clinic_table() -> pd.DataFrame:
    """120 patients: more names than the text rules check one by one."""
    rng = np.random.default_rng(1)
    n = 120
    return pd.DataFrame({
        "patient_id": [f"P{i:03d}" for i in range(n)], "sex": ["Male", "Female"] * 60, "stage": ["I", "II", "III", "IV"] * 30, "hospital": ["North", "South", "East"] * 40,
        "smoker": ["yes", "no", "no", "yes", "no"] * 24, "CRP": rng.permutation(n) / 4 + 5, "BMI": rng.permutation(n) / 8 + 18, "age": [30 + i % 50 for i in range(n)],
    })


def rat_table() -> pd.DataFrame:
    rng = np.random.default_rng(2)
    rows = [(g, d, day) for g in ("Vehicle", "CompoundX") for d in (0, 5, 10, 20) for day in (1, 7, 14) for _ in range(3)]
    table = pd.DataFrame(rows, columns=["group", "dose", "day"])
    return table.assign(weight=rng.normal(250, 9, len(rows)).round(2), glucose=rng.normal(6, 1, len(rows)).round(3))


def lab_table() -> pd.DataFrame:
    rng = np.random.default_rng(3)
    table = pd.DataFrame([(b, t) for b in ("B1", "B2") for t in ("Control", "Drug A", "Drug B") for _ in range(5)], columns=["batch", "treatment"])
    return table.assign(viability=rng.normal(80, 9, 30).round(2), ROS=rng.normal(5, 1, 30).round(3))


def catalyst_table() -> pd.DataFrame:
    rng = np.random.default_rng(4)
    table = pd.DataFrame([(c, t) for c in ("Pd/C", "Pt/C", "Ni") for t in (60, 80, 100) for _ in range(3)], columns=["Catalyst", "Temperature"])
    return table.assign(Yield=rng.normal(70, 9, 27).round(2))


def screen_table() -> pd.DataFrame:
    rng = np.random.default_rng(5)
    table = pd.DataFrame([(c, d, r) for c in ("Cisplatin", "Erlotinib") for d in (0.1, 1, 10, 100) for r in (1, 2, 3)], columns=["compound", "concentration_uM", "replicate"])
    return table.assign(inhibition=rng.uniform(0, 100, 24).round(2))


def score_table() -> pd.DataFrame:
    rng = np.random.default_rng(6)
    table = pd.DataFrame([(g, t) for g in ("实验组", "对照组") for t in (20, 37, 42) for _ in range(5)], columns=["组别", "温度"])
    return table.assign(得分=rng.normal(60, 8, 30).round(1), 反应时间=rng.normal(400, 40, 30).round(1))


def drug_table() -> pd.DataFrame:
    rng = np.random.default_rng(7)
    table = pd.DataFrame([(f"M{i}", g, d) for i, (g, d) in enumerate((g, d) for g in ("模型组", "给药组") for d in (0, 5, 10) for _ in range(4))], columns=["动物编号", "组别", "剂量"])
    return table.assign(体重=rng.normal(22, 1, 24).round(2), 存活率=rng.uniform(40, 99, 24).round(1))


def gene_table() -> pd.DataFrame:
    rng = np.random.default_rng(8)
    return pd.DataFrame({"gene": [f"GENE{i}" for i in range(60)], "log2FC": rng.normal(0, 2, 60).round(3), "padj": rng.uniform(0, 1, 60).round(4)})


def sales_table() -> pd.DataFrame:
    return pd.DataFrame([(p, r, y, y - 2000 + len(r), 0.1 * len(p) + y % 7) for p in ("Tea", "Coffee") for r in ("East", "West") for y in range(2018, 2025)], columns=["product", "region", "year", "sales", "margin"])


TABLES = {
    "clinic": clinic_table(), "rats": rat_table(), "lab": lab_table(), "cat": catalyst_table(), "screen": screen_table(), "scores": score_table(), "drug": drug_table(), "genes": gene_table(), "sales": sales_table(),
}
RATS = {"kind": "bar", "x": "group", "y": ["weight"]}
SCORES = {"kind": "bar", "x": "组别", "y": ["得分"]}
CLINIC = {"kind": "bar", "x": "stage", "y": ["CRP"]}
LAB = {"kind": "bar", "x": "treatment", "y": ["viability"]}


def draw(table: str, sentence: str, spec: dict | None = None) -> tuple[dict, dict, list[str]]:
    """The settled chart before and after the sentence, and what the person is told."""
    before = plot.normalize_spec(spec, TABLES[table]) if spec else {}
    notes: list[str] = []
    after = offline.plot_edit(sentence, plot.describe(TABLES[table], values=True), before, notes=notes)
    return before, plot.normalize_spec(after, TABLES[table]), notes


def chart(table: str, sentence: str) -> tuple:
    """``(kind, x, y, group, filters)`` of a new chart, which must raise no question."""
    _, after, notes = draw(table, sentence)
    assert not notes, notes
    return after["kind"], after["x"], after["y"], after.get("group"), rows(after)


def rows(spec: dict) -> dict:
    return {r["column"]: r.get("values") or (r.get("min"), r.get("max")) for r in spec.get("filters") or []}


def changes(table: str, spec: dict, sentence: str) -> dict:
    before, after, notes = draw(table, sentence, spec)
    assert not notes, notes
    return {k: rows(after) if k == "filters" else after.get(k) for k in {*before, *after} - {"guessed"} if (before.get(k) or None) != (after.get(k) or None)}


# ------------------------------------------------------- what is left is named
@pytest.mark.parametrize(("table", "spec", "sentence", "words"), [
    ("clinic", None, "CRP by stage for patients over 60", "'over 60'"),
    ("clinic", None, "CRP by stage for patients under 50", "'under 50'"),
    ("clinic", None, "box plot of CRP by stage in women", "'women'"),
    ("clinic", None, "60岁以上患者的CRP，按stage分组", "'60岁以上'"),
    ("clinic", None, "age distribution of women", "'women'"),
    ("clinic", CLINIC, "only male patients who smoke", "'smoke'"),
    ("rats", None, "weight at the highest dose by group", "'highest dose'"),
    ("screen", None, "bar chart of inhibition at 20 uM by compound", "'at 20 uM'"),
    ("lab", LAB, "make the bars blue and use SD", "'blue'"),
    ("lab", None, "viability and TNF by treatment", "'TNF'"),
    ("lab", None, "各treatment的凋亡率", "'凋亡率'"),
    ("lab", None, "box plot of viability by treatment, 15% trimmed", "'15% trimmed'"),
])
def test_words_that_no_rule_used_are_named(table, spec, sentence, words):
    notes = draw(table, sentence, spec)[2]
    assert notes == [f"{UNUSED}{words}. Check the chart, or set them in the chart settings."]


def test_a_filter_that_is_not_understood_names_its_words():
    for sentence, words in (("CRP by stage in patients older than 60", "'older than 60'"), ("survivors only, CRP by stage", "'survivors'")):
        notes = draw("clinic", sentence)[2]
        assert len(notes) == 1 and "could not be fully parsed" in notes[0] and notes[0].endswith(f"Not used: {words}."), notes


def test_a_long_rest_stays_short():
    note = draw("lab", "viability by treatment, " + ", ".join(f"word{i}" for i in range(40)))[2]
    assert len(note) == 1 and "35 more" in note[0] and len(note[0]) < 200


@pytest.mark.parametrize(("table", "spec", "sentence"), [
    ("lab", None, "Please show me a bar chart of the viability for each treatment with SD error bars, thanks"),
    ("lab", None, "请帮我画一张柱状图，比较不同treatment的viability，误差线用标准差"),
    ("lab", LAB, "把柱状图改成箱线图，加上显著性标记"), ("lab", None, "用柱状图表示各treatment的viability"), ("lab", None, "viability按treatment，用图表展示"),
    ("lab", LAB, "could you turn it into a violin plot and hide the points?"),
    ("clinic", CLINIC, "make the y axis logarithmic and use a colour blind friendly palette"),
    ("clinic", CLINIC, "80 mm wide, font size 8, 95% CI"),
])
def test_an_understood_sentence_raises_no_question(table, spec, sentence):
    assert not draw(table, sentence, spec)[2]


# ----------------------------------------- a column in any grammatical number
@pytest.mark.parametrize(("table", "sentence", "x", "y"), [
    ("lab", "viability of all treatments with ANOVA", "treatment", "viability"), ("lab", "compare viability across treatments", "treatment", "viability"),
    ("lab", "compare viability between treatments", "treatment", "viability"), ("lab", "viability for different treatments", "treatment", "viability"),
    ("sales", "margins by product", "product", "margin"), ("cat", "yields by catalyst", "Catalyst", "Yield"), ("cat", "yield across catalysts", "Catalyst", "Yield"),
    ("clinic", "box plot of CRP for all stages", "stage", "CRP"), ("drug", "各组体重", "组别", "体重"), ("drug", "不同组的体重", "组别", "体重"), ("drug", "每组存活率", "组别", "存活率"), ("drug", "体重分别按组别", "组别", "体重"),
])
def test_a_plural_or_each_group_is_the_column(table, sentence, x, y):
    assert chart(table, sentence) == ("box", x, [y], None, {})


@pytest.mark.parametrize(("table", "spec", "sentence", "expected"), [
    ("rats", {**RATS, "y": ["glucose"]}, "show weights by dose", {"x": "dose", "y": ["weight"]}),
    ("rats", {**RATS, "y": ["glucose"]}, "weights by group on day 14", {"y": ["weight"], "filters": {"day": ["14"]}}),
    ("lab", LAB, "make it a box plot of ROS across batches", {"kind": "box", "x": "batch", "y": ["ROS"]}),
])
def test_a_plural_in_a_change(table, spec, sentence, expected):
    assert changes(table, spec, sentence) == expected


# ------------------------------------------------ a condition is a filter only
@pytest.mark.parametrize(("table", "sentence", "expected"), [
    ("screen", "bar chart of inhibition at 10 uM by compound", ("bar", "compound", ["inhibition"], None, {"concentration_uM": ["10"]})),
    ("screen", "bar chart of inhibition at 1 µM for each compound", ("bar", "compound", ["inhibition"], None, {"concentration_uM": ["1"]})),  # and no replicate 1
    ("screen", "各compound在10 uM的inhibition柱状图", ("bar", "compound", ["inhibition"], None, {"concentration_uM": ["10"]})),
    ("cat", "Yield at 100 °C by Catalyst", ("box", "Catalyst", ["Yield"], None, {"Temperature": ["100"]})),
    ("cat", "100度时各Catalyst的Yield", ("box", "Catalyst", ["Yield"], None, {"Temperature": ["100"]})),
    ("rats", "bar chart of weight by group for 10 mg/kg", ("bar", "group", ["weight"], None, {"dose": ["10"]})),
    ("rats", "weight by group at the 10 mg/kg dose", ("box", "group", ["weight"], None, {"dose": ["10"]})),
    ("rats", "weight of each group at 20 mg/kg on day 14", ("box", "group", ["weight"], None, {"dose": ["20"], "day": ["14"]})),
    ("drug", "剂量为10时各组的存活率", ("box", "组别", ["存活率"], None, {"剂量": ["10"]})),
    ("drug", "10 mg/kg时各组存活率", ("box", "组别", ["存活率"], None, {"剂量": ["10"]})),
    ("scores", "温度为37时各组的得分", ("box", "组别", ["得分"], None, {"温度": ["37"]})),
    ("scores", "20度和37度下的得分按组别", ("box", "组别", ["得分"], "温度", {"温度": ["20", "37"]})),  # two temperatures that were picked are drawn apart
    ("sales", "sales from 2019 to 2021 by product", ("box", "product", ["sales"], None, {"year": (2019, 2021)})),  # no sale is a number like that
    ("scores", "温度37的得分按组别", ("box", "组别", ["得分"], None, {"温度": ["37"]})),
])
def test_a_number_with_a_unit_chooses_the_rows(table, sentence, expected):
    assert chart(table, sentence) == expected


@pytest.mark.parametrize(("spec", "table", "sentence", "expected"), [
    (RATS, "rats", "at the 10 mg/kg dose", {"filters": {"dose": ["10"]}}), (RATS, "rats", "for the 10 mg/kg dose, use SD", {"filters": {"dose": ["10"]}, "error": "sd"}),
    (RATS, "rats", "drop the 0 dose", {"filters": {"dose": ["0"]}}), (RATS, "rats", "for the day 14 time point", {"filters": {"day": ["14"]}}),
    (SCORES, "scores", "把42度的去掉", {"filters": {"温度": ["42"]}}), (SCORES, "scores", "只看20和37两个温度", {"filters": {"温度": ["20", "37"]}}),
])
def test_a_dose_that_is_a_condition_changes_the_rows_only(spec, table, sentence, expected):
    assert changes(table, spec, sentence) == expected


@pytest.mark.parametrize("sentence", ["show the 5 and 20 mg/kg doses", "only high dose", "only the lower doses", "show all doses again", "remove the zero dose", "for the highest dose", "at the highest dose", "last day only", "delete the control dose", "up to dose level two"])
def test_a_dose_that_cannot_be_looked_up_never_becomes_the_measurement(sentence):
    before, after, notes = draw("rats", sentence, RATS)
    assert (after["x"], after["y"], after.get("filters")) == (before["x"], before["y"], before.get("filters"))
    assert notes


def test_numbers_about_the_look_are_no_conditions():
    for sentence, expected in (("180 mm wide and 90 mm tall", {"width": 7.087, "height": 3.543}), ("increase the font size to 12", {"font_size": 12}), ("line width 1", {"line_width": 1})):
        assert changes("rats", RATS, sentence) == expected


# --------------------------------------------------- what is drawn along what
@pytest.mark.parametrize(("table", "sentence", "kind", "x", "y"), [
    ("cat", "Yield vs Temperature", "line", "Temperature", "Yield"), ("cat", "effect of Temperature on Yield", "line", "Temperature", "Yield"),
    ("cat", "how does Yield change with Temperature", "line", "Temperature", "Yield"), ("cat", "scatter plot of Yield vs Temperature", "scatter", "Temperature", "Yield"),
    ("cat", "effect of Temperature on Yield for Ni", "line", "Temperature", "Yield"), ("scores", "温度对得分的影响", "line", "温度", "得分"), ("scores", "得分和温度的关系", "line", "温度", "得分"),
])
def test_one_measurement_along_a_few_values_is_a_line(table, sentence, kind, x, y):
    _, after, notes = draw(table, sentence)
    assert (after["kind"], after["x"], after["y"]) == (kind, x, [y])
    assert not notes or (sentence.endswith("for Ni") and "nothing was done with 'Ni'" in notes[0])


@pytest.mark.parametrize(("sentence", "x", "y"), [
    ("viability vs ROS", "ROS", "viability"), ("plot ROS against viability", "viability", "ROS"), ("viability as a function of ROS", "ROS", "viability"),
    ("scatter coloured by treatment, viability vs ROS", "ROS", "viability"), ("ROS对viability的影响", "ROS", "viability"), ("ROS和viability的关系", "ROS", "viability"),
])
def test_two_measurements_are_points(sentence, x, y):
    _, after, notes = draw("lab", sentence)
    assert (after["kind"], after["x"], after["y"], notes) == ("scatter", x, [y], [])


def test_a_trend_line_belongs_to_points():
    assert chart("lab", "I'd like to see how viability relates to ROS, with a trend line")[:3] == ("scatter", "viability", ["ROS"])


def test_the_days_that_begin_or_end_an_interval_are_reported():
    for sentence, words in (("weight over the first 7 days by group", "first 7 days"), ("weight from day 7 on by group", "from day 7")):
        _, after, notes = draw("rats", sentence)
        assert not rows(after) and len(notes) == 1 and f"'{words}'" in notes[0], notes


def test_a_line_for_each_group_along_the_temperature():
    assert chart("cat", "Yield as a function of Temperature, one line per Catalyst") == ("line", "Temperature", ["Yield"], "Catalyst", {})


@pytest.mark.parametrize("sentence", ["make dose the x axis", "x axis should be dose", "replace the group axis with dose", "move dose to the x axis", "dose on the x axis"])
def test_a_column_goes_to_the_x_axis(sentence):
    assert changes("rats", RATS, sentence) == {"x": "dose"}


@pytest.mark.parametrize("sentence", ["把温度改为横轴", "温度改成横轴", "把温度换到x轴", "温度放到横轴", "横轴改为温度"])
def test_a_column_goes_to_the_x_axis_in_chinese(sentence):
    assert changes("scores", SCORES, sentence) == {"x": "温度"}


# ------------------------------------------------------------- volcano plots
@pytest.mark.parametrize(("sentence", "threshold"), [
    ("volcano plot with fold change > 2 and p < 0.05", 1), ("volcano plot, fold change cutoff 1.5", 0.585), ("火山图，差异倍数2倍", 1), ("火山图 FC>2", 1), ("volcano plot, 4-fold change", 2),
])
def test_a_fold_change_is_turned_into_its_logarithm(sentence, threshold):
    _, after, notes = draw("genes", sentence)
    assert after["fc_threshold"] == pytest.approx(threshold) and len(notes) == 1 and "was drawn as |log2FC| >= " in notes[0]


def test_a_logarithm_stays_as_it_was_written():
    for sentence in ("volcano plot with log2FC > 2", "volcano plot, |log2FC| >= 2 and padj < 0.05", "火山图，log2FC大于2"):
        _, after, notes = draw("genes", sentence)
        assert after["fc_threshold"] == 2 and not notes


# ---------------------------------------- counts and other missing statistics
@pytest.mark.parametrize(("sentence", "asked", "shown"), [
    ("number of patients per stage", "the number of rows", "the median and the spread of CRP"), ("各stage的患者人数柱状图", "the number of rows", "the mean of CRP, BMI, age"),
    ("max CRP by stage", "the maximum", "the median and the spread of CRP"), ("bar chart of median CRP by stage", "the median", "the mean of CRP"),
    ("bar chart of the total CRP by stage", "the total", "the mean of CRP"), ("各stage的比例，饼图", "shares of the rows", "the total of CRP in each slice"),
])
def test_a_statistic_that_cannot_be_drawn_is_named(sentence, asked, shown):
    assert f"offline demo: {asked} cannot be drawn with text rules. The chart shows {shown} instead." in draw("clinic", sentence)[2]


def test_a_pie_of_categories_says_what_it_adds_up():
    _, after, notes = draw("clinic", "pie chart of stage")
    assert (after["kind"], after["x"], after["y"]) == ("pie", "stage", ["CRP"])
    assert notes == ["offline demo: the slices of the pie show the total of CRP, not how many rows there are. To show something else, name its column."]
    assert not draw("clinic", "median CRP by stage")[2]  # a box plot does show it


# ------------------------------------------------------------- names of rows
def test_a_patient_number_is_no_group():
    for sentence in ("scatter plot of CRP and BMI", "scatter of age against BMI"):
        assert draw("clinic", sentence)[1].get("group") != "patient_id"
    assert draw("clinic", "compare CRP between the sexes")[1]["x"] == "sex"
    assert draw("drug", "体重的箱线图")[1]["x"] == "组别"


@pytest.mark.parametrize("sentence", ["only women", "只看女性", "只看III期和IV期", "only women under 50"])
def test_a_word_is_no_patient_number(sentence):
    before, after, notes = draw("clinic", sentence, CLINIC)
    assert after == before and len(notes) == 1 and "no value called" in notes[0]


def test_a_patient_number_is_still_a_patient_number():
    _, after, notes = draw("clinic", "exclude P117", CLINIC)
    assert rows(after) == {"patient_id": ["P117"]} and len(notes) == 1


def test_the_rows_of_a_yes_or_no_column():
    for sentence, sign, values in (("only smokers", "in", ["yes"]), ("only non-smokers", "in", ["no"]), ("exclude smokers", "not_in", ["yes"])):
        _, after, notes = draw("clinic", sentence, CLINIC)
        assert [(r["column"], r["op"], r["values"]) for r in after["filters"]] == [("smoker", sign, values)] and not notes
    assert changes("clinic", CLINIC, "only male smokers") == {"filters": {"sex": ["Male"], "smoker": ["yes"]}}


# ----------------------------------------------------------------- the rest
def test_a_bare_scatter_or_box_before_a_colour():
    assert changes("lab", LAB, "viability vs ROS as scatter coloured by treatment") == {"kind": "scatter", "x": "ROS", "group": "treatment"}
    assert changes("lab", LAB, "as box coloured by batch") == {"kind": "box", "group": "batch"}


def test_a_second_measurement_beside_groups_is_explained():
    _, after, notes = draw("rats", "add glucose", {"kind": "line", "x": "day", "y": ["weight"], "group": "group"})
    assert after["y"] == ["glucose"]
    assert notes == ["offline demo: this chart shows one measurement, so 'glucose' took the place of 'weight'. A bar or line chart without groups can show both."]
    assert draw("clinic", "also show BMI", {**CLINIC, "kind": "box"})[2] == [notes[0].replace("glucose", "BMI").replace("weight", "CRP")]


# ------------------------------------------------------------- the first note
def suggested(monkeypatch, table: str, sentence: str, current: dict | None = None) -> list[str]:
    monkeypatch.setattr(generate, "provider_for_role", lambda role, cfg: MockProvider({"id": "mock", "type": "mock", "model": ""}))
    return generate.suggest_plot(sentence, plot.describe(TABLES[table], values=True), current, cfg={})[1]["notes"]


FIRST = (
    ("clinic", "bar chart of CRP by hospital, grouped by sex, only stage I and II", "bar chart, x = hospital, y = CRP, group = sex, only stage in [I, II]",
     "柱状图，横轴「hospital」，纵轴「CRP」，分组「sex」，只画「stage」为「I」、「II」的行"),
    # The two catalysts that are left get a line each, not one line through their mean.
    ("cat", "Yield vs Temperature without Ni", "line chart, x = Temperature, y = Yield, group = Catalyst, only Catalyst not in [Ni]", "折线图，横轴「Temperature」，纵轴「Yield」，分组「Catalyst」，不画「Catalyst」为「Ni」的行"),
    ("clinic", "pie chart of the CRP by stage", "pie chart, slices = stage, size = total of CRP", "饼图，扇区「stage」，大小是「CRP」的总和"),
    ("clinic", "histogram of BMI, age between 40 and 60", "histogram, x = BMI, only age from 40 to 60", "直方图，横轴「BMI」，只画「age」从 40 到 60 的行"),
    ("genes", "volcano plot, p < 0.01", "volcano plot, x = log2FC, y = padj, cut-offs |log2FC| >= 1 and p < 0.01", "火山图，横轴「log2FC」，纵轴「padj」，界线是 |log2FC| ≥ 1、p < 0.01"),
)


@pytest.mark.parametrize(("table", "sentence", "english"), [case[:3] for case in FIRST])
def test_the_first_note_says_what_is_drawn(monkeypatch, table, sentence, english):
    assert suggested(monkeypatch, table, sentence)[0] == f"offline demo, no AI model used: {english}"


def test_a_long_list_is_cut_in_the_first_note():
    spec = {"kind": "bar", "x": "well", "y": ["signal"], "filters": [{"column": "well", "op": "in", "values": [f"A{i}" for i in range(1, 13)]}]}
    note = offline.described(spec, [{"name": "well", "type": "text"}, {"name": "signal", "type": "number"}])
    assert note == "offline demo, no AI model used: bar chart, x = well, y = signal, only well in [A1, A2, A3 and 9 more]"


def test_an_unchanged_chart_is_not_described(monkeypatch):
    notes = suggested(monkeypatch, "clinic", "make it nicer", plot.normalize_spec(CLINIC, TABLES["clinic"]))
    assert len(notes) == 1 and notes[0].startswith("offline demo: the chart was not changed")


# What offline_groups says about groups that are not drawn apart.
GROUPS = {
    "offline demo: 'by group' was not used, because the sentence does not name the column that holds the groups. Write its name, for example 'by genotype'.":
        "离线演示：没有用上「by group」，因为句子里没有写分组在哪一列。请写出那一列的列名，例如「按 genotype」。",
    "offline demo: 'Age' was not used, because its 50 different values are too many for groups. Add a column that puts them into a few groups, and name that one.":
        "离线演示：没有用上「Age」，因为它有 50 个不同的值，分组太多。请在表格里加一列，把这些值归成几组，再写那一列的列名。",
    "offline demo: WT, KO are drawn together, because the chart has no place left for genotype. To compare them, use genotype for the groups or the x axis.":
        "离线演示：「WT」、「KO」合在一起画了，因为图上没有位置放「genotype」。要比较它们，请把「genotype」放到分组或横轴上。",
    "offline demo: only 5 is left of trial_day on the x axis, so there is no line to draw. Ask for a bar chart to compare the groups.":
        "离线演示：横轴「trial_day」只剩下 5 这一个值，所以画不成线。要比较各组，请改用柱状图。",
}


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_the_notes_in_chinese():
    long = "bar chart, x = well, y = signal, only well in [A1, A2, A3 and 9 more], only the top 5 rows by signal"
    pairs = {f"offline demo, no AI model used: {english}": f"离线演示，没有用到 AI：{chinese}" for *_, english, chinese in FIRST} | {
        f"offline demo, no AI model used: {long}": "离线演示，没有用到 AI：柱状图，横轴「well」，纵轴「signal」，只画「well」为「A1」、「A2」、「A3」等 12 个的行，只画「signal」最大的 5 行",
        f"{UNUSED}'women', 'at 10 uM'. Check the chart, or set them in the chart settings.": "离线演示：这些词没有用上：「women」、「at 10 uM」。请核对图表，或在图表设置里选。",
        "offline demo: the median cannot be drawn with text rules. The chart shows the mean of CRP instead.": "离线演示：内置规则画不出中位数。图上显示的是「CRP」的平均值。",
        "offline demo: fold change 2 was drawn as |log2FC| >= 1.": "离线演示：差异倍数 2 按 |log2FC| ≥ 1 来画。",
        **GROUPS,
    }
    asked = {f"offline demo: {name} cannot be drawn with text rules. The chart shows {shown.format('CRP')} instead." for _, name, _ in offline_notes._STATISTICS for shown in offline_notes._SHOWN.values()}
    asked |= {f"offline demo, no AI model used: {kind}" for kind in offline_notes._KINDS.values()}
    script = (
        f"import {{ say }} from {json.dumps(NOTES_JS.as_uri())}; import {{ setLang }} from {json.dumps((NOTES_JS.parent / 'i18n.js').as_uri())};"
        "let raw = ''; for await (const part of process.stdin) raw += part; setLang('zh'); process.stdout.write(JSON.stringify(JSON.parse(raw).map(say)));"
    )
    done = subprocess.run([NODE, "--input-type=module", "-e", script], input=json.dumps([*pairs, *asked]), capture_output=True, text=True, encoding="utf-8", timeout=40, check=False)
    assert done.returncode == 0, done.stderr
    said = json.loads(done.stdout)
    assert said[: len(pairs)] == list(pairs.values())
    assert not [text for text in said[len(pairs):] if re.search("[a-z]", text)]
