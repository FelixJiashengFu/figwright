"""Which tables open as a survival, dose-response or forest plot before anybody has asked for one."""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from figwright import plot, server
from figwright.plotting import start as plot_start

RNG = np.random.default_rng(5)
N = 60
MONTHS, DEAD = np.round(RNG.exponential(20, N) + 0.5, 1), RNG.integers(0, 2, N)
ARM, FLAG = np.where(RNG.random(N) < 0.5, "Drug", "Placebo"), RNG.integers(0, 2, N)
DOSES = np.repeat([0.01, 0.1, 1.0, 10.0, 100.0], 6)
VIABILITY = np.round(100 / (1 + DOSES) + RNG.normal(0, 2, DOSES.size), 2)


def opened(columns: dict) -> pd.DataFrame:
    return plot.load_table("table.csv", pd.DataFrame(columns).to_csv(index=False).encode())


def start(columns: dict) -> tuple:
    found = plot_start.start(opened(columns))
    return (found["kind"], found["columns"]) if found else (None, [])


@pytest.fixture
def client():
    with TestClient(server.create_app(), base_url="http://localhost") as c:
        yield c


STATES = {
    "ECOG performance status": FLAG, "Smoking status": np.where(FLAG, "Yes", "No"), "ER status": FLAG, "HER2 status": FLAG, "Menopausal status": FLAG + 1,
    "Lymph node status": FLAG, "Diabetes status": np.where(FLAG, "yes", "no"), "Prior relapse": FLAG, "绝经状态": FLAG,
}


@pytest.mark.parametrize("name", STATES)
def test_only_an_event_is_an_event(name):
    table = {"Age": RNG.integers(30, 80, N), name: STATES[name], "Arm": ARM, "OS (months)": MONTHS}
    assert start(table) == (None, [])
    assert start({**table, "Death": DEAD}) == ("survival", ["OS (months)", "Death", "Arm"])


@pytest.mark.parametrize("name", ["Operation time (min)", "Prothrombin time (s)", "Hospital stay (days)", "手术时间（min）", "住院时间（天）", "Treatment duration (weeks)", "PFS (months)"])
def test_a_time_that_does_not_end_with_the_event_is_no_follow_up(name):
    other = np.round(RNG.exponential(9, N) + 1, 1)
    assert start({name: other, "Death": DEAD}) == (None, [])
    assert start({name: other, "Overall survival (months)": MONTHS, "Death": DEAD})[1][:2] == ["Overall survival (months)", "Death"]


def test_common_layouts_open_as_what_they_are():
    assert start({"AVAL": MONTHS, "CNSR": DEAD, "TRTP": ARM}) == ("survival", ["AVAL", "CNSR", "TRTP"])
    assert start({"time": MONTHS, "status": DEAD + 1}) == ("survival", ["time", "status"])
    assert start({"住院号": range(N), "年龄": RNG.integers(30, 80, N), "随访时间": MONTHS, "结局": np.where(DEAD, "死亡", "存活")}) == ("survival", ["随访时间", "结局"])
    assert start({"time": MONTHS, "status": np.where(DEAD, "A", "B")}) == (None, []), "nobody can tell which of the two is the event"
    assert start({"dose": DOSES, "viability": VIABILITY}) == ("dose", ["dose", "viability"])
    assert start({"study": list("abc"), "or": [0.8, 1.1, 0.7], "lower": [0.6, 0.9, 0.5], "upper": [1.0, 1.4, 1.0]}) == ("forest", ["or", "lower", "upper"])
    assert start({"study": list("abc"), "log HR": [-0.2, 0.1, -0.4], "HR": [0.82, 1.1, 0.67], "Lower": [0.6, 0.9, 0.5], "Upper": [1.0, 1.4, 1.0]})[1] == ["HR", "Lower", "Upper"]


@pytest.mark.parametrize("names", [("Control", "Low", "High"), ("Medium", "Low", "High"), ("Vehicle", "Low dose", "High dose"), ("HR", "BP low", "BP high"), ("Open", "Low", "High"), ("Result", "Reference lower limit", "Reference upper limit")])
def test_dose_groups_and_ranges_are_no_confidence_limits(names):
    middle = np.array([10.0, 12.0, 11.0, 13.0, 12.5])
    assert start(dict(zip(names, (middle, middle - 3, middle + 3), strict=True))) == (None, [])


def test_an_estimate_lies_inside_its_limits():
    table = {"study": list("abcd"), "OR": [0.8, 1.1, 0.7, 0.9], "Low": [0.6, 0.9, 0.5, 0.6], "High": [1.0, 1.4, 1.0, 1.2]}
    assert start(table)[0] == "forest"
    assert start({**table, "OR": [3, 4, 5, 6]}) == (None, [])


def test_a_dose_needs_a_response():
    conc = np.round(RNG.uniform(1, 9, 30), 2)
    assert start({"Glucose conc (mM)": conc, "Lactate conc (mM)": conc[::-1]}) == (None, []), "two measured concentrations"
    assert start({"Time (h)": np.tile([1, 2, 4, 8, 24, 48], 5), "Conc (ng/ml)": conc}) == (None, []), "a blood level"
    assert start({"Dose (mg)": DOSES, "Age": RNG.integers(20, 80, 30), "Weight": RNG.uniform(50, 90, 30)}) == (None, []), "a list of patients"
    for when in (np.tile(["24h", "72h"], 15), np.tile([24, 72], 15)):
        assert start({"Dose (µM)": DOSES, "Viability (%)": VIABILITY, "Time point": when}) == (None, []), "several curves"
    assert start({"Dose": DOSES, "OD1": VIABILITY, "OD2": VIABILITY + 1, "OD3": VIABILITY - 1}) == ("dose", ["Dose", "OD1", "OD2", "OD3"])


# ------------------------------------------------------- tables that only look like one of the three
MIDDLE = np.array([5.0, 1.2, 3.4, 2.2, 8.1])


def limits(estimate: str, low: str, high: str) -> dict:
    return {"Item": list("abcde"), estimate: MIDDLE, low: MIDDLE - 0.4, high: MIDDLE + 0.5}


@pytest.mark.parametrize("names", [
    ("Estimate", "Low", "High"), ("Estimate", "Lower", "Upper"), ("Mean", "LCL", "UCL"), ("Mean", "Lower limit", "Upper limit"), ("Prevalence", "Lower", "Upper"), ("Protein (g)", "Low", "High"), ("Median", "Q5", "Q95"), ("估计", "下限", "上限"), ("均值", "下限", "上限"),
])
def test_limits_that_nobody_calls_a_confidence_interval_do_not_make_a_forest_plot(names):
    assert start(limits(*names)) == (None, []), "a budget and a control chart have limits too"
    assert plot.normalize_spec({"kind": "forest"}, opened(limits(*names)))["y"] == list(names), "but it can be asked for"


@pytest.mark.parametrize("estimate", ["Vitamin B12 (pg/mL)", "G6PD activity", "Albumin/globulin ratio", "Debt ratio", "Price difference (%)"])
def test_a_ratio_or_a_difference_of_anything_is_no_effect(estimate):
    for low, high in (("Lower", "Upper"), ("Low", "High")):
        assert start(limits(estimate, low, high)) == (None, [])
        assert plot.normalize_spec({"kind": "forest"}, opened(limits(estimate, low, high)))["y"] == [estimate, low, high]
    assert start(limits(estimate, "95% CI lower", "95% CI upper"))[0] == "forest"
    assert start({**limits("Cmax ratio", "Lower", "Upper"), "Study": list("fghij")})[0] == "forest", "studies compare groups"


def test_a_reference_range_is_no_confidence_interval():
    for estimate in ("A/G ratio", "Ratio", "OR"):
        assert start({"Patient": list("abcde"), estimate: MIDDLE, "Lower limit": [1.1] * 5, "Upper limit": [8.5] * 5}) == (None, []), "the same limits for everybody"
    assert start({"Outcome": ["Death"], "OR": [0.8], "Lower": [0.6], "Upper": [1.1]})[0] == "forest", "one row has nothing to compare"


@pytest.mark.parametrize("names", [
    ("HR", "LCL", "UCL"), ("OR", "Low", "High"), ("SMD", "Lower", "Upper"), ("Mean difference", "Lower", "Upper"), ("Hedges' g", "Lower", "Upper"), ("Estimate", "CI low", "CI high"), ("estimate", "conf.low", "conf.high"), ("Estimate", "2.5 %", "97.5 %"),
    ("Mean", "95% CI lower", "95% CI upper"), ("效应值", "下限", "上限"), ("估计值", "置信区间下限", "置信区间上限"), ("RR", "95%CI下限", "95%CI上限"), ("MD", "CI start", "CI end"), ("coef", "[0.025", "0.975]"),
    ("Incidence rate ratio", "Lower", "Upper"), ("Std. Mean Difference", "Lower", "Upper"), ("Ratio", "Low", "High"), ("diff", "lwr", "upr"), ("B", "Lower", "Upper"), ("Between-group difference", "Lower", "Upper"),
])
def test_an_effect_or_a_confidence_interval_opens_as_a_forest_plot(names):
    assert start(limits(*names)) == ("forest", list(names))


LEVELS = np.array([0, 0.1, 0.3, 1, 3, 10, 30, 100])
RISING, FALLING, LINE = 100 * LEVELS / (3 + LEVELS), 100 / (1 + LEVELS / 3), 3 * LEVELS + 0.4


@pytest.mark.parametrize("dose", ["Concentration (µM)", "浓度 (µM)", "Dose (µM)"])
@pytest.mark.parametrize(("name", "readings"), [
    ("Peak area", LINE), ("峰面积", LINE), ("Uptake", RISING), ("rate", RISING), ("Velocity (µM/min)", RISING), ("V0 (µM/min)", RISING), ("v", RISING), ("反应速率", RISING),
])
def test_calibrations_and_kinetics_are_no_dose_response(dose, name, readings):
    table = {dose: LEVELS, name: readings.round(2)}
    assert start(table) == (None, [])
    assert plot.normalize_spec({"kind": "dose"}, opened(table))["y"] == [name]


@pytest.mark.parametrize("table", [
    {"[S] (mM)": LEVELS, "OD405": RISING}, {"S (mM)": LEVELS, "OD405": RISING}, {"[S]0 mM": LEVELS, "Response": RISING}, {"S mM": LEVELS, "Response": RISING}, {"Substrate (mM)": LEVELS, "Activity": RISING}, {"底物浓度 (mM)": LEVELS, "酶活性": RISING}, {"Standard (ng/ml)": LEVELS, "OD450": RISING}, {"标准品浓度 (ng/ml)": LEVELS, "OD450": RISING},
    {"Concentration (mg/L)": LEVELS, "Signal": LINE}, {"浓度 (mg/L)": LEVELS, "吸光度": LINE},
], ids=lambda table: " ".join(table))
def test_substrates_and_standards_are_no_doses(table):
    assert start(table) == (None, [])


@pytest.mark.parametrize(("name", "readings"), [
    ("Viability (%)", FALLING), ("Inhibition (%)", RISING), ("Inhibition rate (%)", RISING), ("抑制率（%）", RISING), ("Growth rate", FALLING), ("Response", RISING), ("Signal", RISING), ("OD450", FALLING), ("Luminescence", FALLING), ("Percent of control", FALLING),
    ("Glucose uptake (% of control)", RISING), ("Wound area (%)", FALLING), ("存活率", FALLING), ("细胞活力", FALLING),
])
def test_a_response_to_a_dose_still_opens_as_one(name, readings):
    for dose in ("Concentration (µM)", "Dose (µM)", "浓度 (µM)", "S1P (nM)", "S-ketamine (mg/kg)"):
        assert start({dose: LEVELS, name: readings.round(2)}) == ("dose", [dose, name])


def test_a_table_that_would_lose_most_of_its_rows_opens_as_before():
    first = [name if i % 8 == 0 else None for name in ("Gefitinib", "Erlotinib") for i in range(8)]
    dose = {"Dose (nM)": np.tile(LEVELS, 2), "Viability (%)": np.concatenate([FALLING, 100 / (1 + LEVELS / 20)]).round(1)}
    assert start({"Compound": first, **dose}) == (None, []), "the name stands in the first row of a merged cell"
    assert start({"Compound": np.repeat(["Gefitinib", "Erlotinib"], 8), **dose}) == ("dose", ["Dose (nM)", "Viability (%)", "Compound"])
    group = [name if i % 6 == 0 else None for name in ("Control", "Drug") for i in range(6)]
    mice = {"Days": [12, 14, 15, 17, 18, 20, 18, 22, 25, 30, 35, 40], "Event": [0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0]}
    assert start({"Group": group, **mice}) == (None, [])
    assert start({"Group": group, **mice, "Event": [1] * 10 + [0, 0]}) == (None, []), "nor when both names stand beside an event"
    assert start({"Group": ["Control"] * 6 + ["Drug"] * 6, **mice}) == ("survival", ["Days", "Event", "Group"])
    many = limits("OR", "Lower", "Upper")
    assert start({**many, "OR": [1.1, None, None, None, None]}) == (None, [])


def test_the_first_chart_is_the_one_the_kind_alone_gives(client):
    table = {"ECOG status": FLAG, "Operation time (min)": RNG.integers(60, 200, N), "Arm": ARM, "OS (months)": MONTHS, "Death": DEAD}
    reply = client.post("/api/plot/table", data={"text": pd.DataFrame(table).to_csv(index=False)}).json()
    assert reply["start"] == {"kind": "survival", "columns": ["OS (months)", "Death", "Arm"]}
    drawn = client.post("/api/plot/render", json={"table_id": reply["table_id"], "spec": {"kind": reply["start"]["kind"]}}).json()
    assert (drawn["spec"]["x"], drawn["spec"]["y"], drawn["spec"]["group"]) == ("OS (months)", ["Death"], "Arm")
    assert any(note.startswith("columns matched by name: time = 'OS (months)'") for note in drawn["notes"])
    assert client.post("/api/plot/table", data={"text": "group,Low,High\nA,1,2\nB,2,3"}).json()["start"] is None


def test_a_table_with_thousands_of_columns_is_decided_at_once():
    many = {f"gene {i}": RNG.normal(size=N) for i in range(3000)} | {f"PFS status {i}": np.where(FLAG, "x", "y") for i in range(2000)}
    df = pd.DataFrame({**many, "OS (months)": MONTHS, "Death": DEAD})
    began = time.perf_counter()
    plot_start.start(df)
    assert time.perf_counter() - began < 3
