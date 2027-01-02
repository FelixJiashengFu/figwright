"""Ordinary tables and requests that a rule made for a rarer one has read wrongly before."""

from __future__ import annotations

import datetime as dt
import io

import numpy as np
import pandas as pd
import pytest
from openpyxl import Workbook

from figwright import plot
from figwright.plotting import start as plot_start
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
    ("Ort;Anzahl\nA;1.097\nB;356\nC;81\nD;8.229\nE;440", [1097, 356, 81, 8229, 440]),
    ("Sample\tViability (%)\nCtrl\t100\nT1\t89.534\nT2\t17.887", [100, 89.534, 17.887]),
    ("Dose\tResponse (%)\n0\t100\n1\t85.231\n2\t41.050\n3\t0", [100, 85.231, 41.05, 0]),
    ("Rat\tWeight (g)\n1\t252\n2\t248.312\n3\t251.125", [252, 248.312, 251.125]),
])
def test_a_control_of_one_makes_no_thousands_of_the_other_numbers(text, values):
    assert read(text).iloc[:, 1].tolist() == values


@pytest.mark.parametrize("name", ["Dose (nM)", "Conc", "Inhibitor (nM)"])
@pytest.mark.parametrize("top", [300, 900, 150])
@pytest.mark.parametrize("untreated", [[], [0]])
def test_a_dilution_series_keeps_its_decimals(name, top, untreated):
    doses = [round(top / 3**k, 3) for k in range(5)] + untreated
    table = read(f"{name}\tMFI\n" + "\n".join(f"{dose if dose == int(dose) else format(dose, '.3f')}\t{120 + 85 * k}".replace(".0\t", "\t") for k, dose in enumerate(doses)))
    assert table[name].tolist() == doses


def test_an_eightfold_dilution_keeps_its_decimals():
    assert read("Conc (µM)\tRLU\n0\t2100\n600\t140\n75\t310\n9.375\t980\n1.172\t1850")["Conc (µM)"].tolist() == [0, 600, 75, 9.375, 1.172]


def test_counts_that_may_be_thousands_or_decimals_are_named_in_a_note():
    _, how = plot.read_table("table.csv", b"Ort;Anzahl\nA;845.312\nB;950\nC;12.480\nD;310")
    assert any("Anzahl" in note and "point" in note for note in how["notes"])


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


@pytest.mark.parametrize("times", [[24, 24, 24, 24], [0, 24, 24, 24]])
def test_the_untreated_lane_keeps_its_dose_beside_a_single_time(times):
    rows = zip(times, ["-", 1, 10, 100], [1.02, 0.85, 0.52, 0.11], strict=True)
    table = read("Time (h)\tInhibitor (uM)\tSignal\n" + "\n".join("\t".join(map(str, row)) for row in rows))
    assert table["Inhibitor (uM)"].tolist() in (["-", "1", "10", "100"], [0, 1, 10, 100])


@pytest.mark.parametrize("time", ["Time point", "Zeit (h)", "h", "Date"])
def test_a_dash_is_no_reading_under_other_names_of_a_time(time):
    table = read(f"{time}\tDrug release (%)\tSD\n0\t-\t-\n1\t12.4\t1.1\n2\t21.8\t1.9\n4\t38.5\t2.2\n8\t57.1\t2.8\n12\t70.3\t3.0")
    assert table["Drug release (%)"].dropna().tolist() == [12.4, 21.8, 38.5, 57.1, 70.3]


@pytest.mark.parametrize("name", ["Drug release (%)", "药物累积释放率（%）", "Treatment A"])
def test_a_dash_at_the_start_of_a_time_course_is_no_reading(name):
    table = read(f"Time (h)\t{name}\tSD\n0\t-\t-\n1\t12.4\t1.1\n2\t21.8\t1.9\n4\t38.5\t2.2\n8\t57.1\t2.8\n12\t70.3\t3.0\n24\t88.6\t2.5")
    assert table[name].dropna().tolist() == [12.4, 21.8, 38.5, 57.1, 70.3, 88.6]


@pytest.mark.parametrize("text", ["Table 1\nGroup,Median,IQR\nC,9,3;18\nB,3,1;28\nA,4,1;27", "Group,Median,IQR\nC,9,3;18\nB,3,1;28\nA,4,1;27"])
def test_ranges_with_a_semicolon_do_not_cut_a_table_with_commas(text):
    table = read(text, "table.csv")
    assert list(table) == ["Group", "Median", "IQR"]
    assert table["Median"].tolist() == [9, 3, 4]


def workbook(number_format: str) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.append(["Collected", "Arm", "Glucose"])
    for day in (1, 8, 15):
        for i in range(4):
            sheet.append([dt.datetime(2024, 3, day, 8, 10 * i), "AB"[i % 2], 5 + i / 10])
            sheet.cell(sheet.max_row, 1).number_format = number_format
    data = io.BytesIO()
    book.save(data)
    return data.getvalue()


def visits(number_format: str) -> pd.DataFrame:
    return plot.load_table("visits.xlsx", workbook(number_format))


@pytest.mark.parametrize("shown", ["yyyy-mm-dd", "[$-409]d\\-mmm\\-yyyy;@", 'yyyy"年"m"月"d"日"', "mm/dd/yy"])
def test_a_workbook_that_shows_only_days_is_read_in_days(shown):
    said = plot.read_table("visits.xlsx", workbook(shown))[1]["notes"]
    assert said == ["the time of day in 'Collected' was left out, because the workbook shows only the date; to keep it, give the cells a format with hours"]
    assert visits(shown)["Collected"].unique().tolist() == ["2024-03-01", "2024-03-08", "2024-03-15"]


@pytest.mark.parametrize("shown", ["yyyy-mm-dd h:mm", "[$-409]m/d/yy h:mm AM/PM;@", "mm:ss.0", "yyyy-mm-dd hh:mm:ss"])
def test_a_workbook_that_shows_the_time_keeps_it(shown):
    assert plot.read_table("visits.xlsx", workbook(shown))[1]["notes"] == []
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


@pytest.mark.parametrize("negative", ["—", "/", "-"])
def test_a_rare_positive_marker_keeps_both_groups(negative):
    positive = np.arange(80) % 5 == 0
    table = pd.DataFrame({"Patient": range(1, 81), "HER2": np.where(positive, "+", negative), "OS (months)": np.round(RNG.exponential(np.where(positive, 6, 25)) + 0.5, 1), "Status": np.where(positive, 1, np.arange(80) % 2)})
    assert plot_start.start(table)["columns"] == ["OS (months)", "Status", "HER2"]


def test_signs_that_only_the_dead_have_are_no_groups():
    dead = np.arange(60) % 2
    table = pd.DataFrame({"Patient": range(1, 61), "Group": ["A", "A", "B", "B"] * 15, "Treatment after relapse": np.where(dead == 1, np.array(["+", "-"])[np.arange(60) // 2 % 2], "/"),
                          "OS (months)": np.round(RNG.exponential(20, 60) + 0.5, 1), "Status": dead})
    assert plot_start.start(table)["columns"] == ["OS (months)", "Status", "Group"]


def test_the_number_of_treated_animals_is_no_compound():
    dose = np.tile(np.repeat([1, 3, 10, 30, 100], 3), 2)
    substance, treated = np.repeat(["Imidacloprid", "Spinosad"], 15), np.random.default_rng(3).integers(28, 31, 30)
    dead = np.round(treated * dose / (dose + np.where(substance == "Spinosad", 40, 5))).astype(int)
    table = pd.DataFrame({"Insecticide": substance, "Dose (mg/L)": dose, "Treated": treated, "Dead": dead, "Mortality (%)": (100 * dead / treated).round(1)})
    assert plot.normalize_spec({"kind": "dose"}, table)["group"] == "Insecticide"


@pytest.mark.parametrize("name", ["Group", "Treatment group"])
def test_numbered_groups_with_a_positive_control_are_compounds(name):
    rows = [(1, 0)] * 6 + [(g, d) for g in (2, 3) for d in (1, 3, 10, 30) for _ in range(6)] + [(4, 10)] * 6
    table = pd.DataFrame(rows, columns=[name, "Dose (mg/kg)"])
    table["Tumor volume (mm3)"] = np.round(900 / (1 + table["Dose (mg/kg)"] / (4 * table[name])) + RNG.normal(0, 25, len(table)), 1)
    found = plot_start.start(table)
    assert (found["kind"], found["columns"]) == ("dose", ["Dose (mg/kg)", "Tumor volume (mm3)", name])


@pytest.mark.parametrize("solvent", ["Vehicle", "Solvent", "Medium"])
def test_numbered_compounds_beside_their_solvent_are_compounds(solvent):
    rows = [(1, 0)] * 6 + [(c, d) for c in (2, 3) for d in (1, 3, 10, 30) for _ in range(6)] + [(4, 10)] * 6
    table = pd.DataFrame(rows, columns=["Compound", "Dose (mg/kg)"])
    table.insert(1, solvent, np.where(table["Compound"] % 2 == 0, "DMSO", "Saline"))
    table["Tumor volume (mm3)"] = np.round(900 / (1 + table["Dose (mg/kg)"] / (4 * table["Compound"])) + RNG.normal(0, 25, len(table)), 1)
    found = plot_start.start(table)
    assert (found["kind"], found["columns"]) == ("dose", ["Dose (mg/kg)", "Tumor volume (mm3)", "Compound"])


def test_readings_of_a_control_group_are_no_compounds():
    dose = np.repeat([1, 3, 10, 30, 100], 4)
    table = pd.DataFrame({"Dose (mg/kg)": dose, "Control group": np.tile([3, 4, 4, 3], 5), "Treatment group": np.repeat([4, 3, 2, 1, 0], 4)})
    spec = plot.normalize_spec({"kind": "dose"}, table)
    assert spec.get("group") is None


@pytest.mark.parametrize("name", ["Heart rate (bpm)", "Apoptosis rate", "Glucose uptake", "Mortality rate"])
def test_a_rate_can_answer_to_a_dose(name):
    dose = np.repeat([0.1, 1, 3, 10, 30, 100], 5)
    table = pd.DataFrame({"Dose (mg/kg)": dose, name: np.round(400 / (1 + dose / 8) + RNG.normal(0, 6, dose.size), 1)})
    assert plot_start.start(table)["kind"] == "dose"


@pytest.mark.parametrize("unit", ["%", "M", "million", "m", "units"])
@pytest.mark.parametrize("booster", [True, False])
def test_vaccine_doses_are_no_dose(unit, booster):
    doses = {"First dose": [81, 75, 66, 90, 58, 71, 85, 62], "Second dose": [77, 70, 60, 86, 50, 65, 80, 55], "Booster": [50, 41, 30, 66, 20, 35, 52, 25]}
    table = pd.DataFrame({"Country": list("ABCDEFGH"), **{f"{name} ({unit})": values for name, values in doses.items() if booster or name != "Booster"}})
    assert plot_start.start(table) is None


def test_a_booster_dose_in_micrograms_is_a_dose():
    dose = np.repeat([1, 3, 10, 30, 100, 300], 4)
    table = pd.DataFrame({"Booster dose (µg)": dose, "Antibody titer": np.round(1000 * dose / (dose + 12) + RNG.normal(0, 10, 24), 1)})
    assert plot_start.start(table)["kind"] == "dose"


@pytest.mark.parametrize(("label", "names"), [("Factor", ["Low", "Center", "High"]), ("Variable", ["Result", "Lower limit", "Upper limit"])])
def test_levels_and_limits_of_variables_are_no_forest(label, names):
    middle = np.array([60, 7, 20, 13.2])
    table = pd.DataFrame({label: ["Temperature", "pH", "Time", "Hemoglobin"], **dict(zip(sorted(names, key=lambda n: ("High" in n or "Upper" in n) - ("Low" in n)), (middle * 0.7, middle, middle * 1.3), strict=True))})
    assert plot_start.start(table) is None


@pytest.mark.parametrize(("label", "effect", "low", "high"), [("Study", "Estimate", "Lower", "Upper"), ("Subgroup", "Point estimate", "LCL", "UCL"), ("Study", "Prevalence", "Lower", "Upper"),
                         ("Study or Subgroup", "Estimate", "Lower", "Upper"), ("First author, year", "Estimate", "Lower", "Upper"), ("研究名称", "Estimate", "Lower", "Upper"), ("作者（年份）", "Estimate", "Lower", "Upper")])
def test_studies_with_an_estimate_and_limits_are_a_forest(label, effect, low, high):
    value = np.array([0.2, 0.31, 0.28, 0.4, 0.35])
    table = pd.DataFrame({label: [f"Smith {y}" for y in range(2010, 2015)], effect: value, low: value - 0.1, high: value + 0.12})
    assert plot_start.start(table)["kind"] == "forest"


@pytest.mark.parametrize("label", ["Study site", "Trial temperature", "研究地点", "试验条件"])
def test_low_and_high_of_a_study_site_are_no_forest(label):
    value = np.array([20.0, 31, 28, 40, 35])
    assert plot_start.start(pd.DataFrame({label: list("ABCDE"), "Low": value - 5, "Center": value, "High": value + 6})) is None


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


@pytest.mark.parametrize("sentence", ["Treatment vs Reaction time (s)", "Treatment versus Reaction time (s)", "box plot of Treatment vs Reaction time (s)"])
@pytest.mark.parametrize("others", [["Score"], []])
def test_a_time_can_be_what_was_measured(sentence, others):
    table = pd.DataFrame({"Treatment": np.repeat(["A", "B", "C"], 12), **{c: RNG.normal(20, 3, 36).round(3) for c in ("Reaction time (s)", *others)}})
    assert chart(table, sentence)[1:3] == ("Treatment", ["Reaction time (s)"])


@pytest.mark.parametrize("sentence", ["Treatment vs Recovery time (days)", "box plot of Treatment vs Recovery time (days)", "bar chart of Treatment versus Recovery time (days)"])
@pytest.mark.parametrize("others", [["Pain score"], []])
def test_a_measured_time_can_be_in_whole_days(sentence, others):
    days = np.repeat([5, 6, 7, 8, 9], [10, 14, 13, 8, 5])
    table = pd.DataFrame({"Treatment": np.tile(["A", "B"], 25), "Recovery time (days)": days, **{c: RNG.normal(5, 1, 50).round(2) for c in others}})
    assert chart(table, sentence)[1:3] == ("Treatment", ["Recovery time (days)"])


@pytest.mark.parametrize("name", ["Glucose level", "Lactate concentration", "Body temperature"])
@pytest.mark.parametrize("sentence", ["difference in {} between Control and Drug", "the difference in {} between groups"])
def test_a_difference_in_a_level_is_about_the_level(name, sentence):
    table = pd.DataFrame({"Group": np.repeat(["Control", "Drug"], 6), name: RNG.normal(20, 3, 12).round(1), "Score": RNG.normal(5, 1, 12).round(1)})
    assert chart(table, sentence.format(name))[1:3] == ("Group", [name])


@pytest.mark.parametrize("sentence", ["compare doses", "compare the doses", "bar chart comparing doses"])
@pytest.mark.parametrize("others", [["Sex"], []])
def test_doses_are_compared_when_an_animal_was_lost(sentence, others):
    table = pd.DataFrame({"Dose (mg/kg)": np.repeat([0, 10, 30, 100], [6, 6, 5, 6]), **{c: np.array(["F", "M"])[np.arange(23) % 2] for c in others}, "Weight": RNG.normal(20, 2, 23).round(2)})
    assert chart(table, sentence)[1:3] == ("Dose (mg/kg)", ["Weight"])


@pytest.mark.parametrize("sentence", ["compare doses", "compare the doses", "compare all doses", "bar chart comparing doses"])
@pytest.mark.parametrize("name", ["Dose (mg/kg)", "Temperature"])
def test_doses_that_are_compared_are_not_what_was_measured(name, sentence):
    table = pd.DataFrame({name: np.repeat([0, 10, 30, 100], 6), "Sex": ["F", "M"] * 12, "Weight": RNG.normal(20, 2, 24).round(2)})
    assert chart(table, sentence.replace("doses", "doses" if "Dose" in name else "temperatures"))[1:3] == (name, ["Weight"])


@pytest.mark.parametrize("name", ["Site", "Species", "Cell line", "采样点"])
def test_two_sites_sampled_in_turn_are_two_lines(name):
    days = pd.date_range("2024-03-01", periods=12, freq="3D").repeat(3)
    table = pd.DataFrame({"Date": days.strftime("%Y-%m-%d"), name: np.repeat(["River", "Lake"] * 6, 3), "Nitrate": RNG.normal(np.repeat([5, 14] * 6, 3), 1).round(2)})
    assert chart(table, "line chart of Nitrate over Date")[3] == name


@pytest.mark.parametrize("name", ["Drug", "Genotype", "Country", "药物"])
@pytest.mark.parametrize("sentence", ["line chart of Mean over Day", "line chart of Mean over Day without error bars"])
def test_a_summary_of_several_drugs_keeps_a_line_for_each(name, sentence):
    table = pd.DataFrame([(d, g) for d in range(6) for g in ("A", "B", "C")], columns=["Day", name]).assign(Mean=RNG.normal(20, 3, 18).round(2), SD=RNG.normal(2, 0.3, 18).round(2))
    assert chart(table, sentence) == ("line", "Day", ["Mean"], name)


def test_a_group_called_control_is_no_preposition():
    table = pd.DataFrame({"组别": np.repeat(["对照组", "给药组"], 15), "评分": RNG.normal(5, 1, 30).round(2), "血药浓度": RNG.normal(20, 3, 30).round(2)})
    assert chart(table, "比较对照组和给药组的血药浓度")[1:3] == ("组别", ["血药浓度"])


@pytest.mark.parametrize("name", ["Weekday", "Weather"])
def test_a_line_over_dates_is_not_cut_at_the_weekdays(name):
    days = pd.date_range("2024-03-01", periods=28).repeat([2, *[1] * 27])
    label = days.day_name() if name == "Weekday" else np.array(["Sun", "Rain", "Cloud"])[days.day % 3]
    table = pd.DataFrame({"Date": days.strftime("%Y-%m-%d"), name: label, "Visitors": RNG.integers(80, 300, len(days))})
    assert chart(table, "line chart of Visitors over Date") == ("line", "Date", ["Visitors"], None)


@pytest.mark.parametrize("name", ["Workday", "Sky", "是否周末", "工作日", "假期"])
def test_two_rows_a_day_make_one_line_over_the_dates(name):
    days = pd.date_range("2024-03-01", periods=28).repeat(2)
    table = pd.DataFrame({"日期": days.strftime("%Y-%m-%d"), name: np.where(days.dayofweek > 4, "是", "否"), "客流量": RNG.integers(80, 300, len(days))})
    assert chart(table, "客流量随日期变化的折线图") == ("line", "日期", ["客流量"], None)


@pytest.mark.parametrize(("name", "wells"), [("Vial", 1), *((name, wells) for name in ("Experiment", "Batch", "Donor", "批次", "Flask", "Clone", "Volunteer", "志愿者") for wells in (1, 3))])
def test_the_mean_over_experiments_is_drawn_when_it_is_asked_for(name, wells):
    table = pd.DataFrame([(t, f"E{i}") for t in range(9) for i in (1, 2, 3) for _ in range(wells)], columns=["Time (h)", name])
    table["OD600"] = (0.1 * 1.4 ** table["Time (h)"] + RNG.normal(0, 0.02, len(table))).round(3)
    spreads = ["SEM", "error bars", "standard deviation", "standard error", "95% CI", "95% confidence intervals"]
    for sentence in (*(f"line chart of mean OD600 over time with {spread}" for spread in spreads), "OD600随时间变化的均值折线图，加95%置信区间"):
        assert chart(table, sentence) == ("line", "Time (h)", ["OD600"], None), sentence


@pytest.mark.parametrize("name", ["Mouse", "Flask", "Volunteer", "Clone", "Dish", "Cage", "培养瓶", "志愿者"])
@pytest.mark.parametrize("sentence", ["line chart of OD600 over time with SEM", "line chart of mean OD600 over time", "OD600随时间变化的折线图，加误差棒"])
def test_one_value_of_each_flask_needs_only_the_mean_or_its_error(name, sentence):
    table = pd.DataFrame([(t, f"F{i}") for t in range(5) for i in (1, 2, 3, 4)], columns=["Time (h)", name])
    table["OD600"] = (0.1 * 1.4 ** table["Time (h)"] + RNG.normal(0, 0.02, len(table))).round(3)
    assert chart(table, sentence) == ("line", "Time (h)", ["OD600"], None)


MICE = pd.DataFrame({"组别": np.repeat(["对照", "模型", "给药"], 8), "性别": ["雌", "雄"] * 12, "体重": RNG.normal(21, 1, 24).round(1), "血糖": RNG.normal(8, 1, 24).round(1)})


@pytest.mark.parametrize("sentence", ["各组体重的箱线图，做统计", "各组体重的箱线图，统计", "各组体重的箱线图，做一下统计", "各组体重的箱线图，给出统计结果。", "加箱线图和统计", "各组体重的箱线图、统计", "各组体重的箱线图，还要做统计", "各组体重的箱线图，最后做统计"])
def test_statistics_at_the_end_are_the_test(sentence):
    _, after, notes = draw(MICE, sentence)
    assert after.get("stats") is True
    assert not any("统计" in n for n in notes)


@pytest.mark.parametrize("sentence", ["统计各组体重", "各组体重的箱线图，不做统计", "各组体重的箱线图，不要统计", "各组体重的箱线图，不统计", "对体重进行统计", "按组别做统计，画体重的柱状图", "各组体重的统计", "对体重做统计", "体重的描述性统计", "各组体重的箱线图，没有统计", "各组体重的箱线图，无需统计"])
def test_other_statistics_are_no_test(sentence):
    assert not draw(MICE, sentence)[1].get("stats")


GROWTH = pd.DataFrame([(d, g) for d in (0, 3, 7, 10) for g in ("Control", "Low", "High") for _ in range(4)], columns=["Day", "Group"]).assign(Volume=RNG.normal(300, 60, 48).round(1))


@pytest.mark.parametrize("sentence", ["show the mean Volume for all groups over time", "line chart with all groups combined in one figure", "combine all groups in one line chart over time"])
def test_groups_side_by_side_are_not_pooled(sentence):
    assert chart(GROWTH, sentence, {"kind": "bar", "x": "Group", "y": ["Volume"]})[3] == "Group" or chart(GROWTH, sentence, {"kind": "bar", "x": "Group", "y": ["Volume"]})[1] == "Group"


@pytest.mark.parametrize("sentence", ["line chart of the mean of all groups over time", "line chart over time, all groups pooled", "line chart over time without groups", "average all groups in one line chart over time", "line chart over time with all groups averaged in one plot", "所有组的平均值随时间变化的折线图"])
def test_groups_are_pooled_on_request(sentence):
    assert chart(GROWTH, sentence, {"kind": "bar", "x": "Group", "y": ["Volume"]}) == ("line", "Day", ["Volume"], None)
