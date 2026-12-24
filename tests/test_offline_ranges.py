"""Rows chosen by a number ("Age > 60", "年龄60以上的去掉", "first 20 patients"): the right side of the limit, or a clear message."""

from __future__ import annotations

import time

import pandas as pd
import pytest

from test_offline_filters import drop, keep, span
from test_offline_sentences import BARS, TABLES, draw

CLINIC = pd.DataFrame([
    (f"P{i:03d}", 40 + i % 35, "Male" if i % 2 else "Female", ["I", "II", "III", "IV"][i % 4], ["Placebo", "Treatment"][i % 2 if i % 5 else 0], 22 + (i % 11) * 0.9)
    for i in range(80)
], columns=["Patient ID", "Age", "Sex", "Stage", "Arm", "BMI"])
ZH_CLINIC = pd.DataFrame([
    (i + 1, 30 + i % 40, "男" if i % 2 else "女", ["实验组", "对照组"][i % 2 if i % 7 else 1], 4.5 + (i % 9) * 0.4) for i in range(60)
], columns=["编号", "年龄", "性别", "组别", "血红蛋白"])
SALES = pd.DataFrame([
    (2019 + y, r, p, 900 + 100 * y + 50 * i + j) for y in range(3) for i, r in enumerate(["North", "South"]) for j, p in enumerate(["A", "B", "C"])
], columns=["Year", "Region", "Product", "Sales"])
ANIMALS = pd.DataFrame([(g, f"{g[0]}{i}", d, 100 + 5 * i + d) for g in ("vehicle", "drug") for i in range(4) for d in (0, 7)], columns=["group", "animal", "day", "volume"])
OWN = {**TABLES, "clinic": CLINIC, "诊所": ZH_CLINIC, "sales": SALES, "animals": ANIMALS}
CHARTS = {
    "clinic": {"kind": "box", "x": "Arm", "y": ["BMI"]},
    "诊所": {"kind": "box", "x": "组别", "y": ["血红蛋白"]},
    "sales": {"kind": "bar", "x": "Region", "y": ["Sales"]},
    "animals": {"kind": "box", "x": "group", "y": ["volume"]},
    "lab": BARS,
}
UNREAD = "offline demo: filtering in natural language could not be fully parsed"


def asked(table: str, sentence: str) -> tuple[dict, list[str]]:
    """What the sentence changes on the usual chart of the table, and what the person is told."""
    before, after, notes = draw(OWN[table], sentence, CHARTS[table])
    return {k: after.get(k) for k in {*before, *after} - {"guessed"} if (before.get(k) or None) != (after.get(k) or None)}, notes


def first(n: int, column: str | None = None, by: str | None = None) -> dict:
    return {"op": "top_n", "n": n, "column": column, "by": by}


# ---------------------------------------- which side of the limit goes
@pytest.mark.parametrize("sentence", [
    "patients with BMI > 30 removed", "BMI above 30 out", "ignore BMI > 30", "skip BMI > 30", "discard BMI > 30", "cut BMI > 30", "eliminate BMI > 30", "omit BMI > 30",
    "take out BMI over 30", "leave BMI > 30 out", "BMI > 30 should be removed", "BMI > 30 excluded", "BMI > 30 filtered out", "filter out BMI > 30", "exclude BMI > 30",
])
def test_the_rows_beyond_a_limit_leave_the_chart(sentence):
    assert asked("clinic", sentence) == ({"filters": [span("BMI", None, 30.0)]}, [])


@pytest.mark.parametrize(("sentence", "rule"), [
    ("血红蛋白低于5的去掉", span("血红蛋白", 5.0, None)), ("忽略血红蛋白高于7的", span("血红蛋白", None, 7.0)),
    *((s, span("年龄", None, 60.0)) for s in (
        "把年龄大于60的去掉", "年龄大于60的不要", "年龄大于60的除外", "年龄大于60的不画", "年龄大于60的不显示", "年龄大于60的过滤掉", "过滤掉年龄大于60的", "滤掉年龄大于60的",
        "年龄大于60的人不要画", "年龄大于60的患者都去掉", "去掉年龄大于60的",
    )),
])
def test_the_rows_beyond_a_limit_leave_the_chart_in_chinese(sentence, rule):
    assert asked("诊所", sentence) == ({"filters": [rule]}, [])


@pytest.mark.parametrize(("table", "sentence"), [
    ("clinic", "BMI between 25 and 30 removed"), ("clinic", "exclude BMI between 25 and 30"), ("诊所", "年龄在40到60之间的去掉"),  # a hole in the middle is no range
    ("诊所", "年龄大于60 且 年龄小于40"),  # nobody is both
])
def test_what_a_range_cannot_say_is_reported(table, sentence):
    changed, notes = asked(table, sentence)
    assert not changed and len(notes) == 1 and notes[0].startswith(UNREAD)


@pytest.mark.parametrize("sentence", ["highlight BMI > 30", "colour patients with BMI > 30 red"])
def test_marked_rows_are_not_the_only_rows(sentence):
    assert "filters" not in asked("clinic", sentence)[0]


# ---------------------------------------- how a number is written
@pytest.mark.parametrize(("sentence", "low", "high"), [
    ("Sales > 1,000", 1000.0, None), ("Sales over 1,100", 1100.0, None), ("Sales between 1,000 and 2,000", 1000.0, 2000.0), ("Sales > 1,000,000", 1000000.0, None),
    ("Sales > 1000", 1000.0, None), ("Sales >= 950.5", 950.5, None),
])
def test_thousands_are_one_number(sentence, low, high):
    assert asked("sales", sentence)[0] == {"filters": [span("Sales", low, high)]}


def test_a_comma_after_the_limit_ends_it():
    assert asked("sales", "Sales >= 1,100, log axis")[0] == {"filters": [span("Sales", 1100.0, None)], "logy": True}
    assert asked("sales", "Sales between 1000 and 1200, log axis")[0] == {"filters": [span("Sales", 1000.0, 1200.0)], "logy": True}


def test_a_number_with_an_odd_comma_is_not_guessed():
    changed, notes = asked("sales", "Sales > 10,20")
    assert not changed and notes[0].startswith(UNREAD)


@pytest.mark.parametrize(("table", "sentence", "rule"), [
    ("clinic", "age 40-60", span("Age", 40.0, 60.0)), ("clinic", "Age 40 to 60", span("Age", 40.0, 60.0)), ("clinic", "Age from 40 to 60", span("Age", 40.0, 60.0)),
    ("clinic", "Age 40+", span("Age", 40.0, None)), ("clinic", "Age 60 and above", span("Age", 60.0, None)),
    ("诊所", "年龄40到60", span("年龄", 40.0, 60.0)), ("诊所", "年龄从40到60", span("年龄", 40.0, 60.0)), ("诊所", "年龄40-60", span("年龄", 40.0, 60.0)),
    ("诊所", "年龄60以上", span("年龄", 60.0, None)), ("诊所", "年龄60岁以上", span("年龄", 60.0, None)), ("诊所", "年龄60以下", span("年龄", None, 60.0)),
    ("sales", "Year 2020-2021", span("Year", 2020.0, 2021.0)), ("sales", "Year from 2020 to 2021", span("Year", 2020.0, 2021.0)), ("sales", "Year since 2020", span("Year", 2020.0, None)),
])
def test_a_column_with_limits_is_a_condition_and_not_the_measurement(table, sentence, rule):
    assert asked(table, sentence) == ({"filters": [rule]}, [])


@pytest.mark.parametrize(("table", "sentence", "rule", "limit"), [
    ("sales", "Year after 2019", span("Year", 2019.0, None), "Year is exactly 2019"), ("sales", "Year before 2021", span("Year", None, 2021.0), "Year is exactly 2021"),
    ("诊所", "年龄60以上的去掉", span("年龄", None, 60.0), "年龄 is exactly 60"), ("clinic", "age over 40", span("Age", 40.0, None), "Age is exactly 40"),
])
def test_a_limit_that_stays_on_the_chart_is_reported(table, sentence, rule, limit):
    changed, notes = asked(table, sentence)
    assert changed == {"filters": [rule]} and len(notes) == 1 and notes[0].startswith(f"offline demo: rows where {limit} were kept too")


def test_the_lowest_rows_are_not_the_measurement():
    changed, notes = asked("clinic", "bottom 10 by Age")
    assert not changed and notes[0].startswith(UNREAD)


# ---------------------------------------- "or", and a condition next to a group
@pytest.mark.parametrize(("table", "sentence"), [
    ("clinic", "Age < 50 or Age > 60"), ("clinic", "Age < 50 or > 60"), ("clinic", "Age less than 50 or more than 60"), ("clinic", "Age > 60 or BMI > 30"),
    ("clinic", "Age > 60 or Stage IV"), ("clinic", "only Male or Age > 60"), ("诊所", "年龄小于40或者年龄大于60"), ("诊所", "年龄小于40或大于60"), ("诊所", "年龄大于60或血红蛋白低于5"),
])
def test_or_between_two_conditions_draws_no_empty_chart(table, sentence):
    changed, notes = asked(table, sentence)
    assert not changed and len(notes) == 1 and notes[0].startswith("offline demo: no filter was added, because filters are combined with 'and'")


@pytest.mark.parametrize(("table", "sentence", "rule"), [
    ("clinic", "Stage I or II", keep("Stage", "I", "II")), ("clinic", "only Stage I or Stage II", keep("Stage", "I", "II")), ("sales", "only product A or B", keep("Product", "A", "B")),
])
def test_or_between_values_of_one_column_is_a_list(table, sentence, rule):
    assert asked(table, sentence) == ({"filters": [rule]}, [])


@pytest.mark.parametrize(("table", "sentence", "rules"), [
    ("clinic", "male patients with Age > 50", [keep("Sex", "Male"), span("Age", 50.0, None)]), ("clinic", "Male patients with Age > 50", [keep("Sex", "Male"), span("Age", 50.0, None)]),
    ("诊所", "年龄大于50岁的男性", [keep("性别", "男"), span("年龄", 50.0, None)]), ("诊所", "年龄大于50岁的女性", [keep("性别", "女"), span("年龄", 50.0, None)]),
])
def test_a_group_next_to_a_limit_counts_too(table, sentence, rules):
    changed, notes = asked(table, sentence)
    assert changed == {"filters": rules} and len(notes) == 1 and "were kept too" in notes[0]


def test_a_year_and_a_time_after_in_are_conditions():
    assert draw(SALES, "sales by product in 2021")[1]["filters"] == [keep("Year", "2021")]
    assert draw(TABLES["lab"], "viability by treatment on time 24")[1]["filters"] == [keep("time", "24")]


@pytest.mark.parametrize("sentence", ["add a reference line at 0", "start the y axis at 0", "y axis from 0 to 40", "ticks at 0, 24 and 48"])
def test_a_number_about_the_axis_is_no_filter(sentence):
    assert "filters" not in asked("lab", sentence)[0]


# ---------------------------------------- the first rows
@pytest.mark.parametrize(("table", "sentence", "rule"), [
    ("clinic", "first 20 patients", first(20)), ("clinic", "only the first 20 patients", first(20)), ("clinic", "first 20 rows", first(20)), ("clinic", "top 20 samples", first(20)),
    ("clinic", "first 20 points", first(20)), ("clinic", "first 10", first(10)), ("clinic", "only the first ten patients", first(10)),
    ("诊所", "只看前10个", first(10)), ("诊所", "前10条", first(10)), ("诊所", "前10名患者", first(10)), ("sales", "前5行", first(5)),
    ("sales", "top 2 products", first(2, "Product", "Sales")),  # the largest by what the chart shows, not the ones with the most rows
    ("animals", "first 3 animals", first(3, "animal")), ("animals", "only the first 3 mice", first(3, "animal")),  # each has a row per day
])
def test_the_first_rows_are_counted(table, sentence, rule):
    assert asked(table, sentence) == ({"filters": [rule]}, [])


@pytest.mark.parametrize(("table", "sentence"), [("lab", "first 24 h"), ("sales", "last 5 rows"), ("sales", "最后5行"), ("sales", "top 10%")])
def test_other_ends_of_the_table_are_reported(table, sentence):
    changed, notes = asked(table, sentence)
    assert not changed and notes[0].startswith(UNREAD)


@pytest.mark.parametrize(("sentence", "rule"), [("exclude Sales > 1,000", span("Sales", None, 1000.0)), ("without product A", drop("Product", "A"))])
def test_leaving_out_stays_the_other_side_of_keeping(sentence, rule):
    assert asked("sales", sentence) == ({"filters": [rule]}, [])


@pytest.mark.parametrize("pasted", ["12.5\n" * 3000, "1 " * 5000, " " * 20000, "\n" * 20000, "only " * 2000, "1," * 5000, "1、" * 3000, "10 mg/kg, " * 1500, "第1天" * 1500])
def test_a_pasted_column_does_not_hold_up_the_program(pasted):
    start = time.perf_counter()
    asked("clinic", pasted)
    assert time.perf_counter() - start < 8  # it took most of a minute
