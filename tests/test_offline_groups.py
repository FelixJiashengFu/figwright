"""Groups that a sentence speaks of are drawn apart, or a note says that they are not.

Every case runs on a new chart, and where it matters also on the chart the
interface starts with: bars of up to four number columns over the first text
column, which may hold the names of the animals.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from figwright import offline, plot

UNUSED = "offline demo: these words were not used: "


def maze_table() -> pd.DataFrame:
    rng = np.random.default_rng(1)
    table = pd.DataFrame([(f"m{i}", ("WT", "Het", "KO")[i % 3], ("F", "M")[i // 3 % 2], day) for i in range(12) for day in range(1, 6)], columns=["mouse", "genotype", "sex", "trial_day"])
    return table.assign(latency_s=rng.normal(40, 8, 60).round(1), distance_cm=rng.normal(900, 80, 60).round(), swim_speed=rng.normal(20, 2, 60).round(1))


def weather_table() -> pd.DataFrame:
    rng = np.random.default_rng(2)
    table = pd.DataFrame([(city, year, day) for city in ("Oslo", "Rome", "Cairo") for year in (2020, 2021, 2022, 2023) for day in range(1, 8)], columns=["city", "year", "day"])
    return table.assign(temperature=rng.normal(12, 6, 84).round(1), rain=rng.normal(50, 9, 84).round(1))


def tumour_table() -> pd.DataFrame:
    rng = np.random.default_rng(3)
    table = pd.DataFrame([(f"{group[0]}{i}", group, day) for group in ("对照", "模型", "低剂量", "高剂量") for i in range(4) for day in (0, 7, 14, 21)], columns=["鼠号", "组别", "给药天数"])
    return table.assign(肿瘤体积=rng.normal(400, 60, 64).round(1), 体重=rng.normal(21, 1, 64).round(2))


def field_table() -> pd.DataFrame:
    rng = np.random.default_rng(4)
    table = pd.DataFrame([(kind, water) for kind in ("甲", "乙", "丙") for water in ("灌溉", "干旱", "对照") for _ in range(5)], columns=["品种", "水分处理"])
    return table.assign(产量=rng.normal(8, 1, 45).round(2), 株高=rng.normal(95, 6, 45).round(1))


def trial_table() -> pd.DataFrame:
    rng = np.random.default_rng(5)
    return pd.DataFrame({
        "OS_months": rng.exponential(18, 90).round(1) + 0.3, "OS_event": rng.integers(0, 2, 90), "Treatment": ["Chemo", "Chemo + IO"] * 45, "Stage": ["II", "III", "IV"] * 30, "Age": [35 + i % 50 for i in range(90)],
    })


def clinic_table() -> pd.DataFrame:
    rng = np.random.default_rng(6)
    return pd.DataFrame({
        "生存时间": rng.exponential(18, 90).round(1) + 0.3, "是否死亡": rng.integers(0, 2, 90), "治疗方式": ["手术", "化疗"] * 45, "分期": ["II期", "III期", "IV期"] * 30, "年龄": [35 + i % 50 for i in range(90)],
    })


def ward_table() -> pd.DataFrame:
    rng = np.random.default_rng(7)
    return pd.DataFrame({"分组": ["治疗组", "对照组"] * 30, "性别": ["男", "男", "女", "女"] * 15, "疗效": ["有效", "无效", "显效"] * 20, "年龄": [30 + i % 45 for i in range(60)], "收缩压": rng.normal(130, 12, 60).round()})


def score_table() -> pd.DataFrame:
    rng = np.random.default_rng(8)
    table = pd.DataFrame([(f"S{i}", ("CBT", "Waitlist")[i % 2], session) for i in range(20) for session in ("pre", "post", "follow-up")], columns=["participant", "group", "session"])
    return table.assign(anxiety=rng.normal(25, 4, 60).round(1), depression=rng.normal(18, 3, 60).round(1))


TABLES = {
    "maze": maze_table(), "weather": weather_table(), "tumour": tumour_table(), "field": field_table(), "trial": trial_table(), "clinic": clinic_table(), "ward": ward_table(), "scores": score_table(),
}
# What the interface draws when a table is opened, before anything is typed.
START = {
    "maze": {"kind": "bar", "x": "mouse", "y": ["trial_day", "latency_s", "distance_cm", "swim_speed"]},
    "weather": {"kind": "bar", "x": "city", "y": ["year", "day", "temperature", "rain"]},
    "tumour": {"kind": "bar", "x": "鼠号", "y": ["给药天数", "肿瘤体积", "体重"]},
    "field": {"kind": "bar", "x": "品种", "y": ["产量", "株高"]},
    "trial": {"kind": "survival", "x": "OS_months", "y": ["OS_event"], "group": "Treatment"},
    "clinic": {"kind": "survival", "x": "生存时间", "y": ["是否死亡"], "group": "治疗方式"},
    "ward": {"kind": "bar", "x": "分组", "y": ["年龄", "收缩压"]},
    "scores": {"kind": "bar", "x": "participant", "y": ["anxiety", "depression"]},
}
BOTH = ("new", "start")


def draw(table: str, sentence: str, spec: dict | str | None = None) -> tuple[dict, list[str]]:
    """The settled chart, and what the person is told about it."""
    spec = {"new": None, "start": START[table]}[spec] if isinstance(spec, str) else spec
    notes: list[str] = []
    current = plot.normalize_spec(spec, TABLES[table]) if spec else None
    out = plot.normalize_spec(offline.plot_edit(sentence, plot.describe(TABLES[table], values=True), current, notes=notes), TABLES[table])
    plot.render_plot(TABLES[table], out)
    return out, notes


def places(spec: dict) -> tuple:
    return spec["x"], spec["y"], spec.get("group")


def rows(spec: dict) -> dict:
    return {rule["column"]: rule.get("values") for rule in spec.get("filters") or []}


def quiet(table: str, sentence: str, spec: dict | str | None = None) -> dict:
    out, notes = draw(table, sentence, spec)
    assert not notes, notes
    return out


# Groups that were picked out are there to be compared.
@pytest.mark.parametrize("path", BOTH)
@pytest.mark.parametrize(("table", "sentence", "expected", "kept"), [
    ("maze", "line chart of latency over trial days, only WT and KO", ("trial_day", ["latency_s"], "genotype"), {"genotype": ["WT", "KO"]}),
    ("maze", "line chart of latency over trial days in WT vs KO", ("trial_day", ["latency_s"], "genotype"), {"genotype": ["WT", "KO"]}),
    ("maze", "compare latency in WT and KO over the trial days", ("trial_day", ["latency_s"], "genotype"), {"genotype": ["WT", "KO"]}),
    ("maze", "exclude Het, latency over trial days as a line chart", ("trial_day", ["latency_s"], "genotype"), {"genotype": ["Het"]}),
    ("tumour", "只画模型和高剂量组的肿瘤体积折线图", ("给药天数", ["肿瘤体积"], "组别"), {"组别": ["模型", "高剂量"]}),
    ("tumour", "只看模型和高剂量，画肿瘤体积随天数的曲线", ("给药天数", ["肿瘤体积"], "组别"), {"组别": ["模型", "高剂量"]}),
])
def test_picked_groups_are_not_averaged_into_one_line(path, table, sentence, expected, kept):
    out = quiet(table, sentence, path)
    assert (out["kind"], places(out), rows(out)) == ("line", expected, kept)


@pytest.mark.parametrize("path", BOTH)
def test_picked_groups_stand_beside_each_other_in_bars(path):
    assert places(quiet("field", "各品种在灌溉和干旱下的产量", path)) == ("品种", ["产量"], "水分处理")


def test_picked_groups_without_a_place_are_mentioned():
    out, notes = draw("maze", "scatter of latency vs swim speed, by sex, only WT and KO")
    assert out["group"] == "sex"
    assert notes == ["offline demo: WT, KO are drawn together, because the chart has no place left for genotype. To compare them, use genotype for the groups or the x axis."]


def test_one_day_is_no_line():
    _, notes = draw("maze", "line chart of latency over trial days by genotype, only day 5")
    assert notes == ["offline demo: only 5 is left of trial_day on the x axis, so there is no line to draw. Ask for a bar chart to compare the groups."]


def test_one_group_alone_needs_no_legend():
    assert places(quiet("maze", "line chart of latency over trial days, only WT")) == ("trial_day", ["latency_s"], None)


# "By group" without the name of a column.
@pytest.mark.parametrize(("table", "sentence", "group"), [
    ("tumour", "肿瘤体积折线图，按组", "组别"), ("tumour", "肿瘤体积随给药天数的折线图，每组一条线", "组别"), ("scores", "line chart of anxiety over sessions, one line per group", "group"),
])
@pytest.mark.parametrize("path", BOTH)
def test_the_only_column_of_groups_is_taken(path, table, sentence, group):
    assert quiet(table, sentence, path)["group"] == group


def test_the_groups_of_survival_curves():
    assert quiet("trial", "survival curves for the two groups")["group"] == "Treatment"
    assert quiet("trial", "one curve per group", START["trial"] | {"group": None})["group"] == "Treatment"


@pytest.mark.parametrize("path", BOTH)
@pytest.mark.parametrize(("table", "sentence", "words", "column"), [
    ("maze", "line chart of latency over trial days by group", "by group", "genotype"), ("maze", "latency over trial days, one line per group", "per group", "genotype"),
    ("maze", "latency over trial days for each condition", "for each condition", "genotype"),
])
def test_groups_nobody_named_are_mentioned(path, table, sentence, words, column):
    _, notes = draw(table, sentence, path)
    assert notes == [f"offline demo: '{words}' was not used, because the sentence does not name the column that holds the groups. Write its name, for example 'by {column}'."]


def test_a_guess_among_two_columns_of_groups_is_mentioned():
    out, notes = draw("field", "各组的产量")
    assert out["x"] == "品种" and len(notes) == 1 and "'by 水分处理'" in notes[0]


@pytest.mark.parametrize("path", BOTH)
@pytest.mark.parametrize(("table", "sentence", "animals"), [("maze", "latency over trial days, one line per animal", "mouse"), ("tumour", "肿瘤体积随给药天数的折线图，每只动物一条曲线", "鼠号")])
def test_a_line_for_each_animal_is_drawn_or_mentioned(path, table, sentence, animals):
    out, notes = draw(table, sentence, path)
    assert (out["group"] == animals) != any(f"'by {animals}'" in note for note in notes)


# The start chart has the years and days among its bars; they choose rows all the same.
@pytest.mark.parametrize("path", BOTH)
@pytest.mark.parametrize(("table", "sentence", "kept"), [
    ("weather", "只看2023年", {"year": ["2023"]}), ("weather", "only 2020", {"year": ["2020"]}), ("weather", "only day 5", {"day": ["5"]}), ("weather", "rain by city, only 2021 and 2022", {"year": ["2021", "2022"]}),
    ("weather", "rain by city in 2021", {"year": ["2021"]}), ("tumour", "第14天各组肿瘤体积", {"给药天数": ["14"]}), ("maze", "latency by genotype at day 5", {"trial_day": ["5"]}),
])
def test_a_year_or_a_day_chooses_rows(path, table, sentence, kept):
    assert rows(quiet(table, sentence, path)) == kept


@pytest.mark.parametrize("path", BOTH)
@pytest.mark.parametrize(("sentence", "said"), [("latency by genotype at 5 min", "5 min"), ("latency by genotype at hour 5", "hour 5"), ("latency by genotype, only week 5", "week 5")])
def test_a_time_in_another_unit_is_no_day(path, sentence, said):
    out, notes = draw("maze", sentence, path)
    assert not out.get("filters") and len(notes) == 1 and said in notes[0]


# "Top 2" is the largest two of something, and the chart shows that something.
@pytest.mark.parametrize("path", BOTH)
@pytest.mark.parametrize(("sentence", "y", "by"), [("top 2 cities by rain", ["rain"], "rain"), ("rain by city, top 2 cities", ["rain"], "rain"), ("temperature by city, top 2 cities by rain", ["temperature"], "rain")])
def test_the_largest_groups_say_by_what(path, sentence, y, by):
    out = quiet("weather", sentence, path)
    assert out["y"] == y and [(r["column"], r["op"], r["n"], r["by"]) for r in out["filters"]] == [("city", "top_n", 2, by)]


# From one session to another is no exchange of columns.
@pytest.mark.parametrize("path", BOTH)
@pytest.mark.parametrize(("table", "sentence", "measured", "said"), [
    ("scores", "change in anxiety from pre to post in each group", "anxiety", "pre"), ("maze", "change in latency from day 1 to day 5 in each genotype", "latency_s", "day 1 to day 5"),
])
def test_a_change_from_one_time_to_another_is_mentioned(path, table, sentence, measured, said):
    out, notes = draw(table, sentence, path)
    assert out["y"] == [measured] and not out.get("filters") and len(notes) == 1 and said in notes[0]


@pytest.mark.parametrize("path", BOTH)
def test_a_column_is_not_exchanged_with_itself(path):
    assert "session" in places(quiet("scores", "change in anxiety from session to session", path))


# Ages are no survival times.
@pytest.mark.parametrize(("table", "sentence", "kind", "expected"), [
    ("trial", "age by treatment", "box", ("Treatment", ["Age"], None)), ("trial", "compare age between the two treatments", "box", ("Treatment", ["Age"], None)),
    ("clinic", "比较两种治疗方式的年龄", "box", ("治疗方式", ["年龄"], None)), ("clinic", "各分期患者的年龄", "box", ("分期", ["年龄"], None)), ("trial", "survival by stage", "survival", ("OS_months", ["OS_event"], "Stage")),
])
@pytest.mark.parametrize("path", BOTH)
def test_a_measurement_beside_survival_times(path, table, sentence, kind, expected):
    out = quiet(table, sentence, path)
    assert (out["kind"], places(out)) == (kind, expected)


@pytest.mark.parametrize("path", BOTH)
@pytest.mark.parametrize(("table", "sentence", "name", "time"), [("trial", "survival by age", "Age", "OS_months"), ("trial", "survival by age group", "Age", "OS_months"), ("clinic", "不同年龄组的生存曲线", "年龄", "生存时间")])
def test_fifty_ages_are_no_groups(path, table, sentence, name, time):
    out, notes = draw(table, sentence, path)
    assert out["kind"] == "survival" and out["x"] == time and out.get("group") != name
    assert notes == [f"offline demo: '{name}' was not used, because its 50 different values are too many for groups. Add a column that puts them into a few groups, and name that one."]


# 分组 is a verb here, and also the name of a column.
@pytest.mark.parametrize("path", BOTH)
@pytest.mark.parametrize(("sentence", "expected"), [
    ("收缩压按性别分组", ("性别", ["收缩压"], None)), ("按性别分组比较收缩压", ("性别", ["收缩压"], None)), ("按疗效分组的年龄箱线图", ("疗效", ["年龄"], None)), ("按分组比较收缩压", ("分组", ["收缩压"], None)),
])
def test_the_verb_is_not_the_column(path, sentence, expected):
    assert places(quiet("ward", sentence, path)) == expected


BAR = {"kind": "bar", "x": "genotype", "y": ["latency_s"]}
BOX = {"kind": "box", "x": "genotype", "y": ["latency_s"]}
WARD = {"kind": "box", "x": "疗效", "y": ["收缩压"]}


@pytest.mark.parametrize(("table", "spec", "sentence", "expected"), [
    ("ward", {"kind": "box", "x": "分组", "y": ["收缩压"]}, "换成按疗效分组", ("疗效", ["收缩压"], None)),
    ("maze", BAR, "split by sex", ("genotype", ["latency_s"], "sex")), ("maze", BOX, "split it by sex and hide the points", ("genotype", ["latency_s"], "sex")),
    ("ward", WARD, "再按性别分开", ("疗效", ["收缩压"], "性别")), ("ward", WARD, "把性别也加进去", ("疗效", ["收缩压"], "性别")),
    ("maze", BAR, "show distance too", ("genotype", ["latency_s", "distance_cm"], None)), ("field", {"kind": "bar", "x": "品种", "y": ["产量"]}, "株高也画上", ("品种", ["产量", "株高"], None)),
])
def test_an_addition_replaces_nothing(table, spec, sentence, expected):
    assert places(quiet(table, sentence, spec)) == expected


def test_a_second_measurement_without_a_place_is_mentioned():
    spec = {"kind": "line", "x": "trial_day", "y": ["latency_s"], "group": "genotype"}
    out, notes = draw("maze", "latency and distance in one plot", spec)
    assert places(out) == ("trial_day", ["latency_s"], "genotype") and notes == [f"{UNUSED}'distance'. Check the chart, or set them in the chart settings."]


def test_bars_become_lines_and_a_colour_does_not():
    assert quiet("maze", "换成曲线，x 用 trial_day", BAR)["kind"] == "line"
    assert draw("maze", "换成蓝色曲线", BAR)[0]["kind"] == "bar"


def test_minutes_are_not_a_minimum():
    _, notes = draw("maze", "latency by genotype after 5 min")
    assert not any("the minimum" in note for note in notes)


def test_the_share_of_a_named_measurement_is_what_a_pie_shows():
    assert places(quiet("ward", "各疗效的收缩压占比饼图")) == ("疗效", ["收缩压"], None)


@pytest.mark.parametrize("sentence", ["latency by genotype, highlight ABC12 in the chart", "latency by genotype, day 5 in WT"])
def test_a_number_in_front_of_in_is_not_a_size(sentence):
    usual = draw("maze", "latency by genotype")[0]
    out = draw("maze", sentence)[0]
    assert (out["width"], out["height"]) == (usual["width"], usual["height"])


# Words that the chart answers need no note.
@pytest.mark.parametrize(("table", "sentence"), [
    ("maze", "learning curves: latency over trial days for each genotype"), ("maze", "effect of genotype on latency"), ("maze", "bar chart of latency by genotype with SEM and individual points"), ("maze", "scatter of latency vs swim speed, points coloured by sex"),
    ("maze", "line chart of the daily latency of WT, Het and KO over trial days"), ("trial", "survival curves by treatment with p value and confidence bands"), ("scores", "distribution of anxiety in each group"),
    ("tumour", "各组肿瘤体积柱状图，标出p值"), ("tumour", "分析组别对肿瘤体积的影响"), ("tumour", "各组间体重的差异"), ("ward", "男女收缩压的分布"), ("field", "不同品种的产量，颜色区分水分处理"), ("tumour", "画肿瘤体积的生长曲线，每组一条线"),
])
def test_an_understood_sentence_has_no_note(table, sentence):
    quiet(table, sentence)
