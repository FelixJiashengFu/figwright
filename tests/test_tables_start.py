"""Which tables open as a survival, dose-response or forest plot before anybody has asked for one."""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from figwright import plot, plot_start, server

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
