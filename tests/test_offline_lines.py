"""Bars over treatments that become a line over time: one line for each treatment, and nothing leaves the chart without a word."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import figwright
from figwright import plot
from test_offline_sentences import draw

NOTES_JS = Path(figwright.__file__).parent / "web" / "notes.js"
NODE = shutil.which("node")


def growth_table() -> pd.DataFrame:
    rng = np.random.default_rng(1)
    table = pd.DataFrame([(day, group) for day in (0, 3, 7, 10) for group in ("Control", "Low", "High") for _ in range(4)], columns=["Day", "Group"])
    return table.assign(Volume=rng.normal(300, 60, 48).round(1), **{"Body weight": rng.normal(21, 1, 48).round(1)})


def cell_table() -> pd.DataFrame:
    rng = np.random.default_rng(2)
    table = pd.DataFrame([(hour, drug) for hour in (0, 6, 12, 24) for drug in ("对照", "药物A") for _ in range(4)], columns=["时间(h)", "处理"])
    return table.assign(吸光度=rng.normal(1, 0.1, 32).round(3), 细胞活力=rng.normal(80, 9, 32).round(1))


GROWTH, CELLS = growth_table(), cell_table()
MICE = GROWTH.assign(Mouse=[f"M{i % 12}" for i in range(48)])[["Mouse", *GROWTH.columns]]
LEFT_OUT = "offline demo: a chart with one line for each group shows one measurement. Left out: {0}. To show another one, write 'line chart of {0} by {1} over {2}'."
MEAN = "offline demo: each line is the mean over all values of '{1}'. For one line each, write 'line chart of {0} by {1} over {2}'."


def line(table: pd.DataFrame, sentence: str, spec: dict | None = None) -> tuple[tuple, list[str]]:
    """Kind, x, y and group after a sentence about the chart a table opens with, and the notes."""
    _, chart, notes = draw(table, sentence, spec or plot.normalize_spec({}, table))
    return (chart["kind"], chart["x"], chart["y"], chart["group"]), notes


@pytest.mark.parametrize("sentence", [
    "make it a line chart over time", "line chart over time", "change to a line chart", "改成折线图", "改成随时间变化的折线图", "换成折线图，横轴用 Day", "line chart over time, one line per group",
    "compare the groups over time", "plot the mean of each group over time",
])
def test_every_treatment_gets_its_line_when_there_are_several_measurements(sentence):
    assert line(GROWTH, sentence) == (("line", "Day", ["Volume"], "Group"), [LEFT_OUT.format("Body weight", "Group", "Day")])


def test_the_lines_are_the_means_of_the_treatments():
    _, chart, _ = draw(GROWTH, "make it a line chart over time", plot.normalize_spec({}, GROWTH))
    drawn = {s["name"]: s["values"] for s in plot.chart_data(GROWTH, chart)["series"]}
    assert drawn == {g: pytest.approx(rows.groupby("Day")["Volume"].mean().tolist()) for g, rows in GROWTH.groupby("Group")}


def test_the_groups_of_the_animals_take_the_place_of_the_animals():
    assert line(MICE, "line chart over time") == (("line", "Day", ["Volume"], "Group"), [LEFT_OUT.format("Body weight", "Group", "Day")])


@pytest.mark.parametrize("sentence", ["line chart of Body weight over time", "Body weight over time", "Body weight by Group over time", "Body weight 随时间变化的折线图", "line chart over time without Volume"])
def test_a_measurement_that_is_named_stays(sentence):
    assert line(GROWTH, sentence) == (("line", "Day", ["Body weight"], "Group"), [])


def test_a_table_with_one_measurement_needs_no_note():
    for sentence in ("change to a line chart", "line chart over time", "改成折线图"):
        assert line(GROWTH.drop(columns="Body weight"), sentence) == (("line", "Day", ["Volume"], "Group"), [])


@pytest.mark.parametrize("sentence", [
    "line chart over time of all measurements", "line chart over time with both measurements", "line chart of Volume and Body weight over time", "mean of all groups over time",
    "average across all groups over time", "line chart over time without groups", "所有指标随时间变化的折线图", "不分组，画随时间变化的折线图", "所有组的平均随时间的变化",
])
def test_all_measurements_or_the_mean_of_all_groups_can_be_asked_for(sentence):
    assert line(GROWTH, sentence) == (("line", "Day", ["Volume", "Body weight"], None), [MEAN.format("Volume", "Group", "Day")])


def test_the_mean_of_all_groups_of_one_measurement():
    assert line(GROWTH, "Volume over time averaged across groups") == (("line", "Day", ["Volume"], None), [MEAN.format("Volume", "Group", "Day")])


def test_nothing_is_averaged_when_one_group_is_left():
    assert line(GROWTH, "line chart over time, only Control") == (("line", "Day", ["Volume", "Body weight"], None), [])
    only = {**plot.normalize_spec({}, GROWTH), "filters": [{"column": "Group", "op": "in", "values": ["Low"]}]}
    assert line(GROWTH, "line chart over time", only) == (("line", "Day", ["Volume", "Body weight"], None), [])


def test_too_many_groups_for_lines_are_named():
    many = GROWTH.assign(Group=[f"G{i % 16}" for i in range(48)])
    assert line(many, "line chart over time") == (("line", "Day", ["Volume", "Body weight"], None), ["offline demo: each line is the mean over all values of 'Group'."])


def test_a_change_of_the_look_of_a_line_chart_brings_no_note():
    lines = {"kind": "line", "x": "Day", "y": ["Volume", "Body weight"]}
    assert line(GROWTH, "error bars SD", lines) == (("line", "Day", ["Volume", "Body weight"], None), [])


# ------------------------------------------------------------- names for the times
def timed(keys: list[str], levels: list[list], names: dict | None = None, rows: int = 5, **measured) -> pd.DataFrame:
    """Every combination of the levels a few times. ``names`` is a first column that names the values of the first key."""
    rng = np.random.default_rng(4)
    table = pd.DataFrame([row for row in product(*levels) for _ in range(rows)], columns=keys)
    for name, values in (names or {}).items():
        table.insert(0, name, table[keys[0]].map(dict(zip(levels[0], values, strict=True))))
    return table.assign(**{y: rng.normal(mean, spread, len(table)).round(1) for y, (mean, spread) in measured.items()})


NAMED = {
    "Visit": timed(["Week"], [[0, 4, 8, 12]], {"Visit": ["Baseline", "Follow-up 1", "Follow-up 2", "Final"]}, SBP=(140, 5), DBP=(85, 4)),
    "生育期": timed(["天数"], [[20, 45, 70, 95]], {"生育期": ["苗期", "拔节期", "抽穗期", "成熟期"]}, 株高=(60, 9), 叶面积=(30, 5)),
    "Phase": timed(["Month"], [[1, 2, 3, 4, 5, 6]], {"Phase": ["Before"] * 3 + ["After"] * 3}, Admissions=(50, 9), Deaths=(9, 2)),
    "Season": timed(["Month"], [[1, 3, 6, 9, 12]], {"Season": ["Winter", "Spring", "Summer", "Autumn", "Winter"]}, Rain=(40, 9), Flow=(9, 2)),
    "Quarter": timed(["Date"], [["2024-2-1", "2024-10-1", "2024-11-1", "2025-1-1"]], {"Quarter": ["Q1", "Q4", "Q4", "Q1 25"]}, pH=(7, 1), Nitrate=(9, 2)),
}


@pytest.mark.parametrize("label", NAMED)
@pytest.mark.parametrize("sentence", ["line chart over time", "change to a line chart", "改成折线图"])
def test_names_of_the_times_are_no_groups(label, sentence):
    table = NAMED[label]
    time, *measured = table.columns[1:]
    start = {"kind": "bar", "x": label, "y": measured}
    assert line(table, sentence, start) == (("line", time, measured, None), [])
    assert [len([v for v in s["values"] if v is not None]) for s in plot.chart_data(table, draw(table, sentence, start)[1])["series"]] == [table[time].nunique()] * 2


def test_every_line_has_more_than_one_point():
    for table in (*NAMED.values(), GROWTH, MICE):
        _, chart, _ = draw(table, "line chart over time", plot.normalize_spec({}, table))
        assert all(sum(v is not None for v in s["values"]) > 1 for s in plot.chart_data(table, chart)["series"])


def test_a_name_of_the_times_can_still_be_asked_for():
    assert line(NAMED["Phase"], "line chart of Deaths by Phase over Month") == (("line", "Month", ["Deaths"], "Phase"), [])


def test_the_treatments_beside_the_names_of_the_times():
    trial = timed(["Week", "Arm"], [[0, 4, 12], ["Placebo", "Drug"]], {"Visit": ["Baseline", "Week 4", "Final"]}, SBP=(140, 5), DBP=(85, 4))
    bars = {"kind": "bar", "x": "Visit", "y": ["SBP", "DBP"]}
    assert line(trial, "line chart over time", bars) == (("line", "Week", ["SBP", "DBP"], None), [MEAN.format("SBP", "Arm", "Week")])
    assert line(trial.drop(columns="DBP"), "line chart over time", bars) == (("line", "Week", ["SBP"], "Arm"), [])


def test_groups_with_days_of_their_own_are_groups():
    turns = pd.DataFrame([(group, day, 20 + day) for group, days in (("A", (1, 3, 5)), ("B", (2, 4, 6))) for day in days for _ in range(3)], columns=["Line", "Day", "Weight"])
    for table in (turns, turns.assign(Day=turns["Day"].map({1: 1, 3: 2, 5: 3, 2: 4, 4: 5, 6: 6})).rename(columns={"Line": "Treatment"})):
        assert line(table, "line chart over time") == (("line", "Day", ["Weight"], table.columns[0]), [])


# ------------------------------------------------------------- measured temperatures, levels and concentrations
@pytest.mark.parametrize(("others", "left"), [
    ({"Weight": (21, 2), "Temperature (°C)": (37, 0.4)}, "Temperature (°C)"), ({"Weight": (25, 3), "Glucose level": (6, 0.3)}, "Glucose level"), ({"体重": (20, 2), "血药浓度": (9, 0.3)}, "血药浓度"),
    ({"Body temperature": (37, 0.5), "Clinical score": (3, 1)}, "Clinical score"), ({"Moisture": (20, 3), "NO3 concentration": (12, 0.2)}, "NO3 concentration"),
])
def test_what_was_measured_never_leaves_without_a_word(others, left):
    table = timed(["Day", "Group"], [[0, 3, 7, 10], ["Mock", "Infected"]], **others)
    first = next(iter(others))
    assert line(table, "line chart over time", {"kind": "bar", "x": "Group", "y": [*others]}) == (("line", "Day", [first], "Group"), [LEFT_OUT.format(left, "Group", "Day")])
    assert line(table, f"line chart of {left} by Group over Day") == (("line", "Day", [left], "Group"), [])


def test_a_dose_is_no_measurement():
    doses = GROWTH.drop(columns="Body weight").assign(**{"Dose (mg)": GROWTH["Group"].map({"Control": 0, "Low": 5, "High": 50})})
    for ys in (["Volume", "Dose (mg)"], ["Dose (mg)", "Volume"]):
        assert line(doses, "line chart over time", {"kind": "bar", "x": "Group", "y": ys}) == (("line", "Day", ["Volume"], "Group"), [])


# ------------------------------------------------------------- lines that average groups
WEIGHED = timed(["Treatment", "Day", "Sex"], [["Control", "Drug"], [1, 8, 15], ["F", "M"]], Weight=(25, 3))


@pytest.mark.parametrize(("table", "first", "second"), [(WEIGHED, "line chart over time, only Control", "clear the filter"), (WEIGHED, "改成折线图，只看Control", "去掉筛选")])
def test_the_groups_are_there_when_the_filter_goes(table, first, second):
    _, chart, notes = draw(table, first, plot.normalize_spec({}, table))
    assert chart["group"] == "Treatment" and not notes
    assert line(table, second, chart) == (("line", "Day", ["Weight"], "Treatment"), [])


def test_a_line_that_becomes_a_mean_when_the_filter_goes_says_so():
    only = {"kind": "line", "x": "Day", "y": ["Volume", "Body weight"], "filters": [{"column": "Group", "op": "in", "values": ["Low"]}]}
    for sentence in ("clear the filter", "去掉筛选", "show all rows again, clear the filters"):
        assert line(GROWTH, sentence, only) == (("line", "Day", only["y"], None), [MEAN.format("Volume", "Group", "Day")])
    assert line(GROWTH, "only Control", only) == (("line", "Day", only["y"], None), [])
    assert line(GROWTH, "only Low and High", only) == (("line", "Day", ["Volume"], "Group"), [LEFT_OUT.format("Body weight", "Group", "Day")])


def test_a_line_chart_that_gets_groups_names_what_leaves():
    both = {"kind": "line", "x": "Day", "y": ["Volume", "Body weight"]}
    for sentence in ("one line per group", "by Group", "每组一条线"):
        assert line(GROWTH, sentence, both) == (("line", "Day", ["Volume"], "Group"), [LEFT_OUT.format("Body weight", "Group", "Day")])
    assert line(GROWTH, "line chart of Volume by Group over Day", both) == (("line", "Day", ["Volume"], "Group"), [])


def test_a_kept_split_says_what_its_lines_average():
    split = {"kind": "bar", "x": "Treatment", "y": ["Weight"], "group": "Sex"}
    assert line(WEIGHED, "line chart over time", split) == (("line", "Day", ["Weight"], "Sex"), [MEAN.format("Weight", "Treatment", "Day")])
    assert line(WEIGHED, "line chart of Weight by Sex over Day", split) == (("line", "Day", ["Weight"], "Sex"), [])


SITES = timed(["Date", "Site"], [["2024-01-05", "2024-02-05", "2024-03-05"], ["Upstream", "Downstream"]], Nitrate=(9, 2), pH=(7, 1))


@pytest.mark.parametrize("start", [None, {}])
def test_bars_over_the_dates_and_a_new_chart_hide_no_groups(start):
    one = SITES.drop(columns="pH")
    for table, sentence, expected, notes in (
        (one, "line chart over time", (["Nitrate"], "Site"), []), (SITES, "line chart of pH over time", (["pH"], "Site"), []), (SITES, "line chart over time", (["Nitrate", "pH"], None), [MEAN.format("Nitrate", "Site", "Date")]),
        (one, "line chart over time without groups", (["Nitrate"], None), [MEAN.format("Nitrate", "Site", "Date")]), (one, "line chart over time, only Upstream", (["Nitrate"], None), []),
    ):
        _, chart, said = draw(table, sentence, None if start is None else plot.normalize_spec(start, table))
        assert ((chart["kind"], chart["x"], chart["y"], chart["group"]), said) == (("line", "Date", *expected), notes)


def test_several_columns_of_groups_are_named():
    fields = timed(["Year", "Region", "Crop"], [[2020, 2021, 2022], ["North", "South"], ["Wheat", "Maize"]], Yield=(5, 1))
    note = "offline demo: each line is the mean over all groups of Region, Crop. For one line each, write 'line chart of Yield by Region over Year'."
    assert draw(fields, "line chart over time")[2] == [note]
    assert line(fields, "line chart of Yield by Region over Year") == (("line", "Year", ["Yield"], "Region"), [])
    assert line(fields.rename(columns={"Region": "Replicate"}), "line chart of Yield over time", {"kind": "bar", "x": "Year", "y": ["Yield"]}) == (("line", "Year", ["Yield"], "Crop"), [])


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_the_sentence_in_the_note_works_in_both_languages():
    cases = [(table, sentence, line(table, sentence)[1][0]) for table in (GROWTH, MICE, CELLS) for sentence in ("line chart over time", "line chart over time of all measurements")]
    script = (
        f"import {{ say }} from {json.dumps(NOTES_JS.as_uri())}; import {{ setLang }} from {json.dumps((NOTES_JS.parent / 'i18n.js').as_uri())};"
        "let raw = ''; for await (const part of process.stdin) raw += part; setLang('zh'); process.stdout.write(JSON.stringify(JSON.parse(raw).map(say)));"
    )
    done = subprocess.run([NODE, "--input-type=module", "-e", script], input=json.dumps([note for *_, note in cases]), capture_output=True, text=True, encoding="utf-8", timeout=40, check=False)
    assert done.returncode == 0, done.stderr
    for (table, sentence, note), chinese in zip(cases, json.loads(done.stdout), strict=True):
        y, group, x = re.search(r"write 'line chart of (.+) by (.+) over (.+)'\.$", note).groups()
        wrote = (f"line chart of {y} by {group} over {x}", re.search("请写「(.+)」", chinese)[1])
        start = plot.normalize_spec({}, table)
        for before in (start, draw(table, sentence, start)[1]):
            assert [line(table, said, before) for said in wrote] == [(("line", x, [y], group), [])] * 2
