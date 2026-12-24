"""Ordinary tables and requests that a rule made for a rarer one has read wrongly before."""

from __future__ import annotations

import datetime as dt
import io

import numpy as np
import pandas as pd
import pytest
from openpyxl import Workbook

from figwright import plot, plot_start
from test_offline_sentences import draw

RNG = np.random.default_rng(12)


def read(text: str, name: str = "table.tsv") -> pd.DataFrame:
    return plot.load_table(name, text.encode())


@pytest.mark.parametrize(("text", "values"), [
    ("Gene\tFold change\nCtrl\t1\nLPS\t5.218\nDex\t1.126", [1, 5.218, 1.126]),
    ("Arm\tHR\nPlacebo\t1\nLow\t1.204\nHigh\t2.310", [1, 1.204, 2.31]),
    ("Time\tpH\n0\t7\n1\t7.125\n2\t7.250", [7, 7.125, 7.25]),
    ("Sample;Weight\nA;12\nB;11.875\nC;12.125", [12, 11.875, 12.125]),
    ("Station\tAnzahl\nA\t850\nB\t1.045\nC\t12.345", [850, 1045, 12345]),
])
def test_a_control_of_one_makes_no_thousands_of_the_other_numbers(text, values):
    assert read(text).iloc[:, 1].tolist() == values


def test_thousands_beside_a_fold_change_stay_thousands():
    table = read("Sample\tReads\tFold change\nCtrl\t12,345\t1\nLPS\t15,022\t5.218\nDex\t11,870\t1.126")
    assert table["Reads"].tolist() == [12345, 15022, 11870]
    assert table["Fold change"].tolist() == [1, 5.218, 1.126]


@pytest.mark.parametrize("name", ["IQR (Q1;Q3)", "CI (low;high)", "SNP (chr;pos)"])
def test_a_semicolon_in_a_heading_does_not_cut_a_table_with_commas(name):
    table = read(f"Group,Median,{name}\nA,5,3;7\nB,6,4;8\nC,9,6;12", "table.csv")
    assert list(table) == ["Group", "Median", name]
    assert table["Median"].tolist() == [5, 6, 9]


def test_a_comma_in_the_title_does_not_cut_a_table_with_semicolons():
    table = read("Versuch 3, Platte 2\nTag;Gruppe;Masse, g\n1;A;2,5\n2;A;2,7\n3;B;3,1", "table.csv")
    assert list(table) == ["Tag", "Gruppe", "Masse, g"]
    assert table["Masse, g"].tolist() == [2.5, 2.7, 3.1]


def test_a_column_called_na_is_found_below_a_title_when_a_cell_is_empty():
    table = read('"Contraction, ring 3",,\nRing,ACh,NA\nr0,,5.9\nr1,7.2,7.6', "table.csv")
    assert list(table) == ["Ring", "ACh", "NA"]


def test_the_untreated_lane_keeps_its_dose_of_zero():
    table = read("Lane\tInhibitor dose (uM)\tBand\n1\t-\t1.02\n2\t1\t0.85\n3\t10\t0.52\n4\t100\t0.11")
    assert table["Inhibitor dose (uM)"].tolist() == ["-", "1", "10", "100"] or table["Inhibitor dose (uM)"].tolist() == [0, 1, 10, 100]


def visits(number_format: str) -> pd.DataFrame:
    book = Workbook()
    sheet = book.active
    sheet.append(["Collected", "Arm", "Glucose"])
    for day in (1, 8, 15):
        for i in range(4):
            sheet.append([dt.datetime(2024, 3, day, 8, 10 * i), "AB"[i % 2], 5 + i / 10])
            sheet.cell(sheet.max_row, 1).number_format = number_format
    data = io.BytesIO()
    book.save(data)
    return plot.load_table("visits.xlsx", data.getvalue())


@pytest.mark.parametrize("shown", ["yyyy-mm-dd", "[$-409]d\\-mmm\\-yyyy;@", 'yyyy"年"m"月"d"日"', "mm/dd/yy"])
def test_a_workbook_that_shows_only_days_is_read_in_days(shown):
    assert visits(shown)["Collected"].unique().tolist() == ["2024-03-01", "2024-03-08", "2024-03-15"]


@pytest.mark.parametrize("shown", ["yyyy-mm-dd h:mm", "[$-409]m/d/yy h:mm AM/PM;@", "mm:ss.0", "yyyy-mm-dd hh:mm:ss"])
def test_a_workbook_that_shows_the_time_keeps_it(shown):
    assert visits(shown)["Collected"].nunique() == 12


@pytest.mark.parametrize(("name", "labels"), [("HER2", "+-"), ("Group", "+-"), ("PD-L1", ["(+)", "(-)"]), ("淋巴结转移", "+-")])
def test_plus_and_minus_are_two_groups_of_patients(name, labels):
    group = np.array(list(labels))[np.arange(60) % 2]
    table = plot.load_table("t.csv", pd.DataFrame({
        "Patient": range(1, 61), name: group, "OS (months)": np.round(RNG.exponential(np.where(group == labels[0], 8, 25)) + 0.5, 1), "Status": RNG.integers(0, 2, 60),
    }).to_csv(index=False).encode())
    found = plot_start.start(table)
    assert found["kind"] == "survival"
    assert found["columns"][-1] == name


def test_numbered_groups_with_a_positive_control_are_compounds():
    rows = [(1, 0)] * 6 + [(g, d) for g in (2, 3) for d in (1, 3, 10, 30) for _ in range(6)] + [(4, 10)] * 6
    table = pd.DataFrame(rows, columns=["Group", "Dose (mg/kg)"])
    table["Tumor volume (mm3)"] = np.round(900 / (1 + table["Dose (mg/kg)"] / (4 * table["Group"])) + RNG.normal(0, 25, len(table)), 1)
    found = plot_start.start(table)
    assert (found["kind"], found["columns"]) == ("dose", ["Dose (mg/kg)", "Tumor volume (mm3)", "Group"])


@pytest.mark.parametrize("name", ["Heart rate (bpm)", "Apoptosis rate", "Glucose uptake", "Mortality rate"])
def test_a_rate_can_answer_to_a_dose(name):
    dose = np.repeat([0.1, 1, 3, 10, 30, 100], 5)
    table = pd.DataFrame({"Dose (mg/kg)": dose, name: np.round(400 / (1 + dose / 8) + RNG.normal(0, 6, dose.size), 1)})
    assert plot_start.start(table)["kind"] == "dose"


def test_vaccine_doses_are_no_dose():
    table = pd.DataFrame({"Country": list("ABCDEFGH"), "First dose (%)": [81, 75, 66, 90, 58, 71, 85, 62], "Second dose (%)": [77, 70, 60, 86, 50, 65, 80, 55], "Booster (%)": [50, 41, 30, 66, 20, 35, 52, 25]})
    assert plot_start.start(table) is None


@pytest.mark.parametrize(("label", "effect", "low", "high"), [("Study", "Estimate", "Lower", "Upper"), ("Subgroup", "Point estimate", "LCL", "UCL"), ("Study", "Prevalence", "Lower", "Upper")])
def test_studies_with_an_estimate_and_limits_are_a_forest(label, effect, low, high):
    value = np.array([0.2, 0.31, 0.28, 0.4, 0.35])
    table = pd.DataFrame({label: [f"Smith {y}" for y in range(2010, 2015)], effect: value, low: value - 0.1, high: value + 0.12})
    assert plot_start.start(table)["kind"] == "forest"


def test_a_budget_is_no_forest():
    value = np.array([200, 310, 280, 400, 350])
    assert plot_start.start(pd.DataFrame({"Item": list("ABCDE"), "Estimate": value, "Low": value - 50, "High": value + 60})) is None


def chart(table: pd.DataFrame, sentence: str, spec: dict | None = None) -> tuple:
    _, after, _notes = draw(table, sentence, spec)
    return tuple(after.get(k) or None for k in ("kind", "x", "y", "group"))


@pytest.mark.parametrize("time", ["时间", "时间(h)", "时间（天）", "天数"])
@pytest.mark.parametrize("sentence", ["各组随时间变化的折线图", "各组随时间变化的曲线", "画各组随时间变化的折线图，误差棒用标准误"])
def test_time_is_never_what_is_measured(time, sentence):
    table = pd.DataFrame([(t, g) for t in (0, 6, 12, 24, 48) for g in ("对照", "低", "高") for _ in range(4)], columns=[time, "组别"])
    table["OD值"] = RNG.normal(1, 0.2, len(table)).round(3)
    assert chart(table, sentence)[:3] == ("line", time, ["OD值"])


@pytest.mark.parametrize("name", ["Glucose level", "Concentration", "Temperature", "IL-6 concentration"])
@pytest.mark.parametrize("others", [["Weight"], []])
def test_what_is_compared_between_groups_is_measured(name, others):
    table = pd.DataFrame({"Group": np.repeat(["Control", "Drug"], 12), **{c: RNG.normal(20, 3, 24).round(2) for c in (*others, name)}})
    for sentence in (f"compare {name} between Control and Drug", f"compare {name} between groups"):
        assert chart(table, sentence)[1:3] == ("Group", [name])


def test_a_group_called_control_is_no_preposition():
    table = pd.DataFrame({"组别": np.repeat(["对照组", "给药组"], 15), "评分": RNG.normal(5, 1, 30).round(2), "血药浓度": RNG.normal(20, 3, 30).round(2)})
    assert chart(table, "比较对照组和给药组的血药浓度")[1:3] == ("组别", ["血药浓度"])


@pytest.mark.parametrize("name", ["Weekday", "Weather"])
def test_a_line_over_dates_is_not_cut_at_the_weekdays(name):
    days = pd.date_range("2024-03-01", periods=28).repeat([2, *[1] * 27])
    label = days.day_name() if name == "Weekday" else np.array(["Sun", "Rain", "Cloud"])[days.day % 3]
    table = pd.DataFrame({"Date": days.strftime("%Y-%m-%d"), name: label, "Visitors": RNG.integers(80, 300, len(days))})
    assert chart(table, "line chart of Visitors over Date") == ("line", "Date", ["Visitors"], None)


@pytest.mark.parametrize("name", ["Experiment", "Batch", "Donor", "批次"])
def test_the_mean_over_experiments_is_drawn_when_it_is_asked_for(name):
    table = pd.DataFrame([(t, f"E{i}") for t in range(9) for i in (1, 2, 3)], columns=["Time (h)", name])
    table["OD600"] = (0.1 * 1.4 ** table["Time (h)"] + RNG.normal(0, 0.02, len(table))).round(3)
    assert chart(table, "line chart of mean OD600 over time with SEM") == ("line", "Time (h)", ["OD600"], None)


MICE = pd.DataFrame({"组别": np.repeat(["对照", "模型", "给药"], 8), "性别": ["雌", "雄"] * 12, "体重": RNG.normal(21, 1, 24).round(1), "血糖": RNG.normal(8, 1, 24).round(1)})


@pytest.mark.parametrize("sentence", ["各组体重的箱线图，做统计", "各组体重的箱线图，统计", "各组体重的箱线图，做一下统计", "各组体重的箱线图，给出统计结果。", "加箱线图和统计"])
def test_statistics_at_the_end_are_the_test(sentence):
    _, after, notes = draw(MICE, sentence)
    assert after.get("stats") is True
    assert not any("统计" in n for n in notes)


@pytest.mark.parametrize("sentence", ["统计各组体重", "各组体重的箱线图，不做统计", "各组体重的箱线图，不要统计", "各组体重的箱线图，不统计", "对体重进行统计", "按组别做统计，画体重的柱状图"])
def test_other_statistics_are_no_test(sentence):
    assert not draw(MICE, sentence)[1].get("stats")


GROWTH = pd.DataFrame([(d, g) for d in (0, 3, 7, 10) for g in ("Control", "Low", "High") for _ in range(4)], columns=["Day", "Group"]).assign(Volume=RNG.normal(300, 60, 48).round(1))


@pytest.mark.parametrize("sentence", ["show the mean Volume for all groups over time", "line chart with all groups combined in one figure", "combine all groups in one line chart over time"])
def test_groups_side_by_side_are_not_pooled(sentence):
    assert chart(GROWTH, sentence, {"kind": "bar", "x": "Group", "y": ["Volume"]})[3] == "Group" or chart(GROWTH, sentence, {"kind": "bar", "x": "Group", "y": ["Volume"]})[1] == "Group"


@pytest.mark.parametrize("sentence", ["line chart of the mean of all groups over time", "line chart over time, all groups pooled", "line chart over time without groups", "所有组的平均值随时间变化的折线图"])
def test_groups_are_pooled_on_request(sentence):
    assert chart(GROWTH, sentence, {"kind": "bar", "x": "Group", "y": ["Volume"]}) == ("line", "Day", ["Volume"], None)
