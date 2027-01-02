"""Nothing is pooled, left out or read in one of two ways without a word."""

from __future__ import annotations

import io

import numpy as np
import pandas as pd
import pytest
from openpyxl import Workbook

from figwright import plot
from figwright.plotting.bio_columns import read_states
from figwright.plotting.effect_columns import curve_names

RNG = np.random.default_rng(7)
N = 60
MONTHS, DEAD = np.round(RNG.exponential(20, N) + 0.5, 1), RNG.integers(0, 2, N)
ARM = np.where(np.arange(N) % 2, "Drug", "Placebo")


def read(text: str, name: str = "table.csv") -> tuple[pd.DataFrame, str]:
    df, how = plot.read_table(name, text.encode())
    return df, " | ".join(how["notes"])


def drawn(columns, kind: str = "survival", **spec) -> tuple[dict, str]:
    df = columns if isinstance(columns, pd.DataFrame) else plot.load_table("table.csv", pd.DataFrame(columns).to_csv(index=False).encode())
    info = plot.render_plot(df, {"kind": kind, **spec})[1]
    return info, " | ".join(info.get("notes") or [])


def events(info: dict) -> int:
    return sum(g["events"] for g in info["analysis"]["groups"])


# ------------------------------------------------------------------ reading
@pytest.mark.parametrize("name", ["Na", "NA", "NaN", "null", "N/A"])
def test_a_column_may_be_called_like_a_missing_value(name):
    assert read(f"{name}\n138\n141\n136\n")[0].to_dict("list") == {name: [138, 141, 136]}


def test_a_heading_with_spaces_over_one_column_is_one_name():
    assert read("Body weight (g)\n24.1\n25.3\n23.8\n")[0].to_dict("list") == {"Body weight (g)": [24.1, 25.3, 23.8]}
    assert read("group value\nA 1\nB 2\nC\n", "pasted.txt")[0]["value"].tolist()[:2] == [1, 2], "a table with spaces between its cells"


@pytest.mark.parametrize(("text", "values", "said"), [
    ("Gruppe;OD450\nA;0,452\nA;0,431\nB;0,213", [0.452, 0.431, 0.213], "'OD450' was read as the decimal sign: 0,452 is 0.452"),
    ("group;weight\nA;21,345\nA;20,981\nB;22,100", [21.345, 20.981, 22.1], "'weight' was read as the decimal sign: 21,345 is 21.345"),
    ("group\tcells\nA\t21,345\nA\t20,981\nB\t22,100", [21345, 20981, 22100], "'cells' was read as a thousands separator: 21,345 is 21345"),
    ('group,OD\nA,"0,452"\nA,"0,431"\nB,"1,213"', [0.452, 0.431, 1.213], "'OD' was read as the decimal sign"),
    ('group,cells\nA,"12,500"\nA,"13,250"\nB,"9,800"', [12500, 13250, 9800], "'cells' was read as a thousands separator: 12,500 is 12500"),
    ("Cells\n1,234\n5,678\n850", None, "'Cells' was read as a thousands separator: 1,234 is 1234"),
])
def test_how_a_comma_was_read_is_said(text, values, said):
    df, notes = read(text)
    assert df.iloc[:, -1].tolist() == pytest.approx(values or [1234, 5678, 850])
    assert said in notes
    again, how = plot.read_table("table.csv", plot.table_csv(df).encode())
    pd.testing.assert_frame_equal(again, df)
    assert how["notes"] == []


@pytest.mark.parametrize(("text", "values"), [
    ("group\tcells\nA\t1,212,500\nA\t13,250\nB\t900", [1212500, 13250, 900]),
    ('group,price\nA,"1,234.50"\nA,"13,250.00"\nB,900', [1234.5, 13250, 900]),
])
def test_a_comma_that_can_only_separate_thousands_needs_no_note(text, values):
    df, notes = read(text)
    assert df.iloc[:, 1].tolist() == values and notes == ""


def test_the_whole_table_writes_decimals_in_one_way():
    df, notes = read("group\tcells\tOD\nA\t21,345\t0.51\nB\t20,981\t1.25")
    assert df["cells"].tolist() == [21345, 20981], "this table has decimal points"
    df, notes = read('group,volume,OD\nA,"12,500","0,51"\nB,"13,250","1,2"')
    assert df["volume"].tolist() == [12.5, 13.25], "and this one decimal commas"
    df, notes = read("group;cells;OD\nA;12.500;0,51\nB;13.250;1,25")
    assert df["cells"].tolist() == [12500, 13250]
    assert "the point in 'cells' was read as a thousands separator" in notes


@pytest.mark.parametrize(("text", "values"), [
    ("City\tPopulation\tCases\nA\t1,234,567\t12,345\nB\t2,345,678\t23,456\nC\t987,654\t3,210", [12345, 23456, 3210]),  # two commas in one number, in another column
    ("Group\tCells\nWT\t850\nWT\t999\nWT\t1,234\nKO\t2,050\nKO\t1,785\nKO\t940", [850, 999, 1234, 2050, 1785, 940]),  # nobody writes 850 beside 1,234 for 1.234
    ("科室\t费用\n内科\t12,500\n外科\t23,800\n儿科\t8,640", [12500, 23800, 8640]),  # three places and always a zero at the end
    ("City\tPopulation\nA\t1,234\nB\t5,678\nC\t12,345", [1234, 5678, 12345]),  # nothing but the tab, which every spreadsheet writes
    ("City\tSites\tPopulation\nA\t5\t12,501\nB\t15\t1,203", [12501, 1203]),
])
def test_thousands_pasted_from_a_spreadsheet_are_recognised(text, values):
    df, notes = read(text, "pasted.txt")
    assert df.iloc[:, -1].tolist() == values
    assert "was read as a thousands separator" in notes and "decimal sign:" not in notes


def test_decimal_commas_pasted_from_a_spreadsheet_stay_decimal():
    assert read("g\tweight\tp\nA\t12,500\t0,031\nB\t13,250\t0,2\nC\t9,800\t1", "pasted.txt")[0]["weight"].tolist() == [12.5, 13.25, 9.8]
    assert read("g\tweight\nA\t12,5\nB\t13\nC\t9,125", "pasted.txt")[0]["weight"].tolist() == [12.5, 13, 9.125]
    assert read("g\tdose\tweight\nA\t12,5\t21,345\nB\t13\t20,981", "pasted.txt")[0]["weight"].tolist() == [21.345, 20.981], "12,5 speaks for the whole table"
    assert read("g\tdose\tcells\nA\t12,5 mg\t21,345\nB\t13 mg\t20,981", "pasted.txt")[0]["cells"].tolist() == [21345, 20981], "but not from a column of text"


def test_counts_and_measurements_pasted_from_a_spreadsheet():
    """What Excel puts on the clipboard: 1,234 for a count in English, 12,5 for a measurement in German."""
    for _ in range(150):
        n = int(RNG.integers(2, 12))
        counts = [int(v) for v in 10 ** RNG.uniform(3, 6, n)]
        rows = "\n".join(f"s{i}\t{v:,}\t{i}" for i, v in enumerate(counts))
        assert read(f"Sample\tReads\tLane\n{rows}")[0]["Reads"].tolist() == counts
        weights = [12.5, *(round(float(v), 2) for v in RNG.uniform(1, 90, n))]
        rows = "\n".join(f"s{i}\t{v:g}".replace(".", ",") for i, v in enumerate(weights))
        assert read(f"Probe\tGewicht\n{rows}")[0]["Gewicht"].tolist() == weights


# ------------------------------------------------------------------ survival
def test_a_survival_chart_says_what_time_and_event_are():
    info, notes = drawn({"OS (months)": MONTHS, "Death": DEAD, "Arm": ARM})
    assert "time = 'OS (months)', event = 'Death'" in notes
    assert "in 'Death', 1 was read as the event and 0 as censored" in notes
    assert "Time is OS (months); the event is Death = 1." in plot.caption(info)
    assert "随访时间取自「OS (months)」，「Death」中的 1 计为事件。" in plot.caption(info, "zh")
    assert "the follow-up time was read from 'OS (months)'" in drawn({"OS (months)": MONTHS, "Death": DEAD}, x="OS (months)", y=["Death"])[1]


def test_rows_that_outnumber_the_patients_are_counted():
    table = {"case_id": [f"C{i // 2}" for i in range(N)], "days_to_last_follow_up": MONTHS, "vital_status": np.where(DEAD, "Dead", "Alive")}
    assert "60 rows hold only 30 different values of 'case_id'" in drawn(table)[1]
    assert "different values" not in drawn({**table, "case_id": [f"C{i}" for i in range(N)]})[1]


@pytest.mark.parametrize("name", ["Study ID", "患者姓名", "Pt ID", "Sample ID", "Hospital No", "Tumor_Sample_Barcode", "样本编号", "Initials", "Rat", "Eye", "anything at all"])
@pytest.mark.parametrize("numbers", [False, True])
def test_two_rows_with_the_same_outcome_are_one_patient(name, numbers):
    who = np.repeat(np.arange(N), 2)
    table = {name: who + 1001 if numbers else [f"x{i}" for i in who], "Treatment line": np.tile([1, 2], N), "Age": RNG.integers(40, 80, 2 * N), "OS (months)": MONTHS[who], "Death": DEAD[who], "Arm": ARM[who]}
    notes = drawn(table)[1]
    assert f"{2 * N} rows hold only {N} different values of '{name}', and rows with the same value have the same time and event, so they look like rows of one patient" in notes
    assert "different values" not in drawn({**table, "OS (months)": RNG.permutation(MONTHS[who])} | {name: np.arange(2 * N)})[1]


def test_patients_with_several_times_are_still_counted_by_the_name_of_their_column():
    table = {"Patient ID": [f"P{i // 2}" for i in range(N)], "OS (months)": MONTHS, "Death": DEAD}
    assert "30 different values of 'Patient ID', and every row was counted as one patient; if a patient has several rows, keep one of them" in drawn(table)[1]


@pytest.mark.parametrize("label", ["{}", "M{}", "Mouse {:02}"])
def test_mice_numbered_in_each_group_are_different_mice(label):
    table = {"Mouse": [label.format(i % 10 + 1) for i in range(40)], "Group": np.repeat(["WT", "KO", "Drug", "Vehicle"], 10), "Survival (days)": MONTHS[:40], "Death": DEAD[:40]}
    assert "different values" not in drawn(table)[1]
    assert "different values" in drawn({**table, "Mouse": [label.format(i % 7 + 1) for i in range(40)]})[1]


def test_equal_outcomes_by_chance_make_no_patients():
    alive = np.where(np.arange(N) % 3, 60, MONTHS.clip(1, 59).round())
    table = {"Weight (g)": RNG.integers(18, 24, N), "Cage": np.arange(N) // 5, "Site": RNG.choice([f"H{i}" for i in range(12)], N), "Days": alive, "Death": (alive < 60).astype(int), "Arm": ARM}
    assert "different values" not in drawn(table)[1]


@pytest.mark.parametrize(("name", "values"), [
    ("Status (0=dead, 1=alive)", 1 - DEAD), ("Status (alive=1, dead=0)", 1 - DEAD), ("Dead(0)/Alive(1)", 1 - DEAD), ("Event (1=censored)", 1 - DEAD),
    ("Death (1=yes, 2=no)", 2 - DEAD), ("状态（0=死亡，1=删失）", 1 - DEAD), ("Relapse-free", np.where(DEAD, "No", "Yes")), ("Event-free", 1 - DEAD),
    ("生存状态（0死亡 1生存）", 1 - DEAD), ("死亡（0是 1否）", 1 - DEAD), ("是否存活（1是 0否）", 1 - DEAD), ("Status (0 dead, 1 alive)", 1 - DEAD), ("生存状态（1死亡，2存活）", 2 - DEAD), ("结局（1死亡，0存活）", DEAD), ("Status 1-alive 2-dead", 1 + DEAD),
    ("Status (dead 1, alive 2)", 2 - DEAD), ("Status (0/1 = dead/alive)", 1 - DEAD), ("生存状态(死亡0 存活1)", 1 - DEAD), ("Status (1. dead 2. alive)", 2 - DEAD),
    ("Alive status", np.where(DEAD, "no", "yes")), ("未复发", 1 - DEAD), ("Status (0=alive, 1=dead)", DEAD), ("Death", DEAD),
])
def test_the_heading_says_which_code_is_the_event(name, values):
    info, notes = drawn({"Follow-up (months)": MONTHS, name: values})
    assert events(info) == DEAD.sum()
    assert " was read as the event and " in notes


@pytest.mark.parametrize("name", ["Death within 1 year (0/1)", "Relapse (1 or 2 years)", "Death at 1 or 2 years", "Event 1"])
def test_other_numbers_in_a_heading_explain_no_codes(name):
    assert read_states(name, ["0", "1"]) == {"event": ["1"], "censored": ["0"]}


@pytest.mark.parametrize("name", ["Alive status", "Dead or alive", "Event (1=relapse, 2=death, 0=censored)", "Dead/Alive (0/1)", "Status (0 or 1, dead is 0)", "结局（0好转 1恶化）", "Status (0/1/9 dead/alive)"])
def test_a_heading_that_does_not_say_it_is_asked_about(name):
    values = RNG.integers(0, 3 if "2" in name else 2, N)
    with pytest.raises(plot.PlotError, match=r"holds these values: 0, 1.*choose the value that means the event happened"):
        drawn({"Follow-up (months)": MONTHS, name: values})


@pytest.mark.parametrize(("time", "event", "values"), [("PFS (months)", "Death", DEAD), ("EFS time (days)", "Vital Status", np.where(DEAD, "Dead", "Alive")), ("OS (months)", "Recurrence", DEAD), ("Time to response (weeks)", "Death", DEAD)])
def test_time_and_event_belong_to_one_end_point(time, event, values):
    assert f"'{time}' and '{event}' belong to different end points" in drawn({time: MONTHS, event: values})[1]
    both = {time: MONTHS, "Follow-up (months)": MONTHS + 1, event: values}
    info, notes = drawn(both)
    assert info["spec"]["x"] == "Follow-up (months)" and "different end points" not in notes


@pytest.mark.parametrize(("time", "event"), [("Graft survival (months)", "Graft loss"), ("移植肾存活时间（月）", "移植肾失功"), ("Implant survival (months)", "Implant failure"), ("Primary patency (months)", "Patency loss")])
def test_the_loss_of_a_graft_is_an_end_point_of_its_own(time, event):
    lost, said = 1 - DEAD, np.where(DEAD, "No", "Yes")
    info, notes = drawn({time: MONTHS, "Death": DEAD, event: said})
    assert (info["spec"]["x"], info["spec"]["y"], info["spec"]["group"]) == (time, [event], None) and events(info) == lost.sum()
    assert "different end points" not in notes
    info, _notes = drawn({"Patient survival (months)": MONTHS + 1, time: MONTHS, "Death": DEAD, event: said})
    assert (info["spec"]["x"], info["spec"]["y"], info["spec"]["group"]) == ("Patient survival (months)", ["Death"], None)
    assert f"'{time}' and 'Death' belong to different end points" in drawn({time: MONTHS, "Death": DEAD}, x=time, y=["Death"])[1]


@pytest.mark.parametrize("name", ["Treatment failure", "Rejection", "Complications", "Lost to follow-up", "并发症", "移植排斥"])
def test_what_happened_later_is_no_group(name):
    table = {"OS (months)": MONTHS, "Death": DEAD, name: np.where(RNG.random(N) < 0.4, "Yes", "No")}
    assert drawn(table)[0]["spec"]["group"] is None
    assert drawn({**table, "Heart failure type": np.where(ARM == "Drug", "HFrEF", "HFpEF")})[0]["spec"]["group"] == "Heart failure type"


def test_a_time_is_taken_with_its_own_event():
    table = {"PFS": MONTHS / 2, "Overall survival (months)": MONTHS, "Status": DEAD, "Progression": 1 - DEAD}
    assert drawn(table)[0]["spec"]["x"] == "Overall survival (months)", "the progression time has an event of its own"
    assert drawn(table, y=["Progression"])[0]["spec"]["x"] == "PFS"
    assert "different end points" not in drawn({"PFS (months)": MONTHS, "Progression or death": DEAD})[1]


def test_an_event_column_filled_in_for_the_dead_only_is_reported():
    _info, notes = drawn({"Follow-up (months)": MONTHS, "Death": np.where(DEAD, "Yes", None)})
    assert f"{N - DEAD.sum()} row(s) without an entry in 'Death' were left out, and all the others have the event" in notes


def test_the_randomised_arm_comes_before_any_other_group():
    table = {"redcap_data_access_group": np.where(RNG.random(N) < 0.5, "site a", "site b"), "Prior therapy": np.where(RNG.random(N) < 0.5, "x", "y"),
             "Risk group": np.where(RNG.random(N) < 0.5, "high", "low"), "Arm": ARM, "OS (months)": MONTHS, "Death": DEAD}
    assert drawn(table)[0]["spec"]["group"] == "Arm"


@pytest.mark.parametrize("missing", ["NA", "N/A"])
def test_na_is_no_arm(missing):
    arm = np.where(np.arange(N) < 12, missing, ARM)
    info, notes = drawn({"time": MONTHS, "status": DEAD, "arm": arm})
    assert sorted(g["name"] for g in info["analysis"]["groups"]) == ["Drug", "Placebo"]
    assert f"12 row(s) with '{missing}' in 'arm' were read as having no entry there" in notes
    info, notes = drawn({"arm": arm, "CRP": MONTHS}, "bar")
    assert f"12 row(s) have '{missing}' in 'arm' and were drawn as a group of that name" in notes


# ------------------------------------------------------------- dose-response
DOSES = np.tile(np.repeat([0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0], 3), 2)
HALF = DOSES.size // 2
VIABILITY = 100 / (1 + DOSES / np.repeat([3.0, 0.4], HALF)) + RNG.normal(0, 1, DOSES.size)


@pytest.mark.parametrize(("name", "levels"), [
    ("Time", ["24h", "72h"]), ("Time point", ["24 h", "72 h"]), ("时间", ["24小时", "72小时"]), ("Serum", ["0.1% FBS", "10% FBS"]), ("Glucose", ["5 mM", "25 mM"]),
    ("Exposure time", [24, 72]), ("pH", [6.5, 7.4]), ("Collagen", [0, 50]),
])
@pytest.mark.parametrize("chosen", [False, True])
def test_whatever_is_crossed_with_the_doses_is_named(name, levels, chosen):
    table = {"Conc (µM)": DOSES, "Viability (%)": VIABILITY, name: np.repeat(levels, HALF)}
    spec = {"x": "Conc (µM)", "y": ["Viability (%)"], "group": None} if chosen else {}
    _info, notes = drawn(table, "dose", **spec)
    assert f"rows that differ in '{name}' were fitted together in one curve" in notes
    assert "drawn together in one curve" in drawn(table, "dose", fit=False, **spec)[1]


@pytest.mark.parametrize("name", ["Rep", "Replicate", "Plate", "Experiment", "重复"])
def test_repeats_are_what_a_curve_is_made_of(name):
    assert "differ in" not in drawn({"Dose": DOSES[:HALF], "Viability": VIABILITY[:HALF], name: np.tile([1, 2, 3], HALF // 3)}, "dose")[1]


def test_an_unused_measurement_is_named_whoever_chose_the_columns():
    table = {"Dose (µM)": DOSES[:HALF], "Viability (%)": VIABILITY[:HALF], "LDH release": 100 - VIABILITY[:HALF], "ROS": RNG.random(HALF)}
    for spec in ({}, {"x": "Dose (µM)", "y": ["Viability (%)"]}):
        assert "only 'Viability (%)' was fitted; not used: 'LDH release', 'ROS'" in drawn(table, "dose", **spec)[1]


@pytest.mark.parametrize("heading", ["Viability (%)", "OD450", "细胞存活率（%）", "Compound A"])
def test_wells_under_one_merged_heading_are_replicates(heading):
    book = Workbook()
    rows = [[d, *VIABILITY[3 * i:3 * i + 3]] for i, d in enumerate(np.unique(DOSES).tolist())]
    for row in [["Dose (µM)", heading, None, None], *rows]:
        book.active.append(row)
    book.active.merge_cells("B1:D1")
    data = io.BytesIO()
    book.save(data)
    df = plot.load_table("plate.xlsx", data.getvalue())
    for spec in ({}, {"x": "Dose (µM)", "y": [heading, "column3", "column4"]}):
        info, notes = drawn(df, "dose", **spec)
        assert [c["n"] for c in info["analysis"]["curves"]] == [HALF]
        assert f"read as replicates of the same measurement: '{heading}', 'column3', 'column4'" in notes


def test_each_merged_heading_has_its_own_wells():
    over = {"column3": "Drug A", "column5": "Drug B"}
    assert curve_names(["Drug A", "column3", "Drug B", "column5"], over) == ["Drug A", "Drug A", "Drug B", "Drug B"]


# ---------------------------------------------------------------- other charts
def test_rows_below_merged_group_cells_are_counted():
    table = {"Genotype": ["WT", None, None, "KO", None, None], "Weight": [21, 25, 26, 18, 14, 13]}
    for kind in ("bar", "box", "violin"):
        assert "4 row(s) with a value but no entry in 'Genotype' were left out; if its cells were merged" in drawn(table, kind)[1]
    assert "no entry in 'Genotype'" in drawn({"Sex": list("FMFMFM"), **table}, "bar", x="Sex", group="Genotype")[1]
    assert drawn({**table, "Genotype": ["WT"] * 3 + ["KO"] * 3}, "bar")[1] == ""


def test_columns_beyond_the_first_few_are_named():
    wide = {f"group {c}": RNG.normal(10, 1, 8).round(3) for c in "ABCDEF"}
    assert "2 more numeric column(s) are not shown: 'group E', 'group F'" in drawn(wide, "bar")[1]
    assert "5 more numeric column(s) are not shown" in drawn(wide, "box")[1]
    assert "not shown" not in drawn({c: wide[c] for c in list(wide)[:4]}, "bar")[1]


def test_a_pie_says_what_its_slices_are():
    info, _notes = drawn({"stage": ["I", "II", "I", "III"], "CRP": [5, 9, 3, 12]}, "pie")
    assert plot.caption(info) == "Slices show the total of CRP for each stage."
    assert plot.caption(info, "zh") == "扇区为各「stage」的「CRP」合计。"
    info, _notes = drawn({"gene": [f"g{i}" for i in range(12)], "reads": range(1, 13)}, "pie")
    assert plot.caption(info) == "Slices show the total of reads for each gene; 'other' adds up the 3 smallest."


@pytest.mark.parametrize("name", ["Total", "Subtotal (95% CI)", "Overall (I² = 45%, p = 0.01)", "Random-effects model", "Pooled", "合计", "随机效应模型"])
def test_a_row_that_sums_up_others_is_not_pooled_again(name):
    studies = {"Study": ["Li 2020", "Total knee trial", "Overall survival study"], "OR": [0.8, 1.1, 0.7], "Lower": [0.6, 0.9, 0.5], "Upper": [1.067, 1.344, 0.98]}
    alone, _notes = drawn(studies, "forest", fit=True)
    summed, notes = drawn({"Study": [*studies["Study"], name], "OR": [*studies["OR"], 0.88], "Lower": [*studies["Lower"], 0.75], "Upper": [*studies["Upper"], 1.03]}, "forest", fit=True)
    assert summed["analysis"]["pooled"] == alone["analysis"]["pooled"] and summed["analysis"]["k"] == 3
    assert f"not pooled, because the name says that the row sums up others: '{name}'" in notes
    assert "not pooled" not in _notes


def test_two_rows_of_one_study_are_pointed_out():
    twice = {"Study": ["Li", "Wang", "Li", "Wang"], "Outcome": ["OS", "OS", "PFS", "PFS"], "HR": [0.8, 1.1, 0.7, 0.9], "Lower": [0.6, 0.9, 0.5, 0.7], "Upper": [1.067, 1.344, 0.98, 1.157]}
    assert "'Li', 'Wang': more than one row has this name" in drawn(twice, "forest", fit=True)[1]
