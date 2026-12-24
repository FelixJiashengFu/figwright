"""Rows chosen in a sentence ("only stage I and II", "去掉 Low"): a value counts only when the table has it."""

from __future__ import annotations

import time

import pandas as pd
import pytest

from figwright import offline
from figwright.offline_filters import merge_filters
from test_offline_sentences import BARS, TABLES, WEIGHT, changes, described, draw, told

ARMS = {"kind": "box", "x": "arm", "y": ["value"]}
DOSES = {"kind": "dose", "x": "dose", "y": ["response"], "group": "compound"}


def keep(column: str, *values: str) -> dict:
    return {"column": column, "op": "in", "values": list(values)}


def drop(column: str, *values: str) -> dict:
    return {"column": column, "op": "not_in", "values": list(values)}


def span(column: str, low: float | None, high: float | None) -> dict:
    return {"column": column, "op": "range", "min": low, "max": high}


@pytest.mark.parametrize(("table", "spec", "sentence", "rules"), [
    ("stage", ARMS, "only stage I and II", [keep("stage", "I", "II")]),
    ("stage", ARMS, "only stages I and II", [keep("stage", "I", "II")]),
    ("stage", ARMS, "stage I and II only", [keep("stage", "I", "II")]),
    ("stage", ARMS, "only patients with stage I", [keep("stage", "I")]),
    ("stage", ARMS, "only stage I", [keep("stage", "I")]),
    ("stage", ARMS, "only stage i", [keep("stage", "I")]),
    ("stage", ARMS, "stage is II", [keep("stage", "II")]),
    ("stage", ARMS, "stage I, arm x", [keep("stage", "I"), keep("arm", "x")]),
    ("stage", ARMS, "exclude stage III", [drop("stage", "III")]),
    ("stage", ARMS, "remove stage III patients", [drop("stage", "III")]),
    ("stage", ARMS, "stage not III", [drop("stage", "III")]),
    ("stage", ARMS, "all stages except III", [drop("stage", "III")]),
    ("stage", ARMS, "only arm x and stage I", [keep("arm", "x"), keep("stage", "I")]),
    ("dose", DOSES, "only compound A", [keep("compound", "A")]),
    ("dose", DOSES, "exclude compound B", [drop("compound", "B")]),
    ("dose", DOSES, "exclude dose 0.01", [drop("dose", "0.01")]),
    ("lab", BARS, "only Control and High", [keep("treatment", "Control", "High")]),
    ("lab", BARS, "only the Control group", [keep("treatment", "Control")]),
    ("lab", BARS, "treatment in (Control, High)", [keep("treatment", "Control", "High")]),
    ("lab", BARS, "only time 0 and 24", [keep("time", "0", "24")]),
    ("lab", BARS, "exclude batches B1 and B2", [drop("batch", "B1", "B2")]),
    ("lab", BARS, "leave Low out", [drop("treatment", "Low")]),
    ("lab", BARS, "只画 Control 和 High", [keep("treatment", "Control", "High")]),
    ("lab", BARS, "只要 Control", [keep("treatment", "Control")]),
    ("lab", BARS, "去掉 Low", [drop("treatment", "Low")]),
    ("lab", BARS, "去除 Low", [drop("treatment", "Low")]),
    ("lab", BARS, "剔除 Low 组", [drop("treatment", "Low")]),
    ("lab", BARS, "不要 Low", [drop("treatment", "Low")]),
    ("lab", BARS, "把 Low 去掉", [drop("treatment", "Low")]),
    ("lab", BARS, "只看 batch B1", [keep("batch", "B1")]),
    ("mice", WEIGHT, "只保留对照组、高剂量组", [keep("组别", "对照组", "高剂量组")]),
    ("mice", WEIGHT, "只画对照和高剂量", [keep("组别", "对照组", "高剂量组")]),
    ("mice", WEIGHT, "去掉低剂量组", [drop("组别", "低剂量组")]),
    ("mice", WEIGHT, "除了低剂量组", [drop("组别", "低剂量组")]),
    ("mice", WEIGHT, "只看性别为男的数据", [keep("性别", "男")]),
    ("mice", WEIGHT, "性别不是男", [drop("性别", "男")]),
    ("mice", WEIGHT, "只看第7天", [keep("天数", "7")]),
])
def test_rows_are_chosen_by_the_values_of_the_table(table, spec, sentence, rules):
    assert changes(table, spec, sentence) == {"filters": rules}


@pytest.mark.parametrize(("sentence", "rules"), [
    ("只看对照组和高剂量组两组", [keep("组别", "对照组", "高剂量组")]), ("只看对照组和高剂量组两个组", [keep("组别", "对照组", "高剂量组")]), ("只看对照组和高剂量组这两组", [keep("组别", "对照组", "高剂量组")]),
    ("只画对照和高剂量两组", [keep("组别", "对照组", "高剂量组")]), ("只看对照组、低剂量组、高剂量组三组", [keep("组别", "对照组", "低剂量组", "高剂量组")]), ("去掉对照组和高剂量组两组", [drop("组别", "对照组", "高剂量组")]),
    ("只看对照组与高剂量组的比较", [keep("组别", "对照组", "高剂量组")]), ("只看对照组和高剂量组之间的对比", [keep("组别", "对照组", "高剂量组")]), ("只看对照组和高剂量组两组的体重", [keep("组别", "对照组", "高剂量组")]),
    ("只看对照组和高剂量组两组的平均体重", [keep("组别", "对照组", "高剂量组")]), ("只看对照组和高剂量组两个组的数据", [keep("组别", "对照组", "高剂量组")]),
])
def test_the_number_of_groups_is_no_part_of_the_last_one(sentence, rules):
    assert changes("mice", WEIGHT, sentence) == {"filters": rules}


def test_the_number_of_groups_before_what_is_asked_of_them():
    for sentence in ("只看对照组和高剂量组两组的显著性", "只看对照组和高剂量组两组的统计学差异", "只看对照组、高剂量组这两组的显著性差异"):
        assert changes("mice", WEIGHT, sentence) == {"filters": [keep("组别", "对照组", "高剂量组")], "stats": True}


def test_the_number_of_groups_after_names_in_letters():
    assert changes("lab", BARS, "只看 Control 和 High 两组") == changes("lab", BARS, "只看 Control 与 High 的比较") == {"filters": [keep("treatment", "Control", "High")]}


@pytest.mark.parametrize(("sentence", "expected"), [
    ("everything except Low", {"filters": [drop("treatment", "Low")]}), ("run ANOVA", {"stats": True}), ("画 viability 的柱状图，叠加数据点", {"y": ["viability"]}), ("画 viability 的柱状图，叠上散点", {"y": ["viability"]}),
])
def test_filler_words_need_no_note(sentence, expected):
    assert changes("lab", BARS, sentence) == expected


@pytest.mark.parametrize(("table", "spec", "sentence", "expected"), [
    ("dose", DOSES, "show only the mean ± SD", {"error": "sd"}),
    ("lab", BARS, "去掉误差线", {"error": None}),
    ("lab", BARS, "不要误差线", {"error": None}),
    ("lab", BARS, "only change the title to Foo", {"title": "Foo"}),
    ("lab", BARS, "only viability", {"y": ["viability"]}),
    ("lab", BARS, "only Control and High, log axis", {"filters": [keep("treatment", "Control", "High")], "logy": True}),
    ("lab", BARS, "only Control and High with SD error bars", {"filters": [keep("treatment", "Control", "High")], "error": "sd"}),
    ("lab", BARS, "去掉 Low，加显著性", {"filters": [drop("treatment", "Low")], "stats": True}),
    ("lab", BARS, "replace expression with viability, only Control", {"filters": [keep("treatment", "Control")], "y": ["viability"]}),
    ("mice", WEIGHT, "只看对照组，改成箱线图", {"filters": [keep("组别", "对照组")], "kind": "box"}),
    ("mice", WEIGHT, "只看对照组的血糖", {"filters": [keep("组别", "对照组")], "y": ["血糖"]}),
])
def test_what_is_no_value_is_no_filter(table, spec, sentence, expected):
    assert changes(table, spec, sentence) == expected


@pytest.mark.parametrize("sentence", ["only bars", "keep the bar chart", "keep the error bars", "只要误差线", "without a legend"])
def test_parts_of_the_chart_are_not_rows(sentence):
    before, after, notes = draw(TABLES["lab"], sentence, BARS)
    assert before == after and len(notes) == 1 and notes[0].startswith("offline demo: the chart was not changed")


@pytest.mark.parametrize(("table", "spec", "sentence", "name"), [
    ("stage", ARMS, "only stage IV", "IV"), ("stage", ARMS, "exclude stage I and IV", "IV"), ("lab", BARS, "only Control and Hgih", "Hgih"),
    ("lab", BARS, "treatment = Foo", "Foo"), ("mice", WEIGHT, "只看中剂量组", "中剂量组"),
])
def test_a_value_the_table_does_not_have_is_reported(table, spec, sentence, name):
    before, after, notes = draw(TABLES[table], sentence, spec)
    assert before == after, "part of a choice would be a wrong chart"
    assert len(notes) == 1 and f"no value called {name}." in notes[0]


def test_a_value_in_several_columns_needs_its_column():
    table = pd.DataFrame({"site": ["A", "B"] * 6, "arm": ["B", "C"] * 6, "sex": ["F", "M"] * 6, "score": range(12)})
    before, after, notes = draw(table, "only B", {"kind": "box", "x": "sex", "y": ["score"]})
    assert before == after and len(notes) == 1 and "'B' may belong to several columns: site, arm" in notes[0]
    _, after, notes = draw(table, "only B", {"kind": "box", "x": "arm", "y": ["score"]})
    assert after["filters"] == [keep("arm", "B")] and not notes, "the column on the chart comes first"
    _, after, _ = draw(table, "only site B", {"kind": "box", "x": "arm", "y": ["score"]})
    assert after["filters"] == [keep("site", "B")]


def test_a_value_that_was_left_alone_is_mentioned():
    for sentence in ("time course for B1", "hide the points for Control", "compare Control vs High"):
        assert [n for n in told("lab", BARS, sentence) if n.startswith("offline demo: nothing was done with '")], sentence


def test_without_every_value_the_filter_is_used_as_typed_and_says_so():
    """A column with many values comes with a few examples only, so the one asked for may be missing."""
    columns = [{**{k: v for k, v in c.items() if k != "values"}, "examples": c["examples"][:1]} for c in described(TABLES["lab"])]
    notes: list[str] = []
    assert offline.plot_edit("only stage High", columns, BARS, notes=notes)["filters"] == [keep("treatment", "stage High")]
    assert len(notes) == 1 and "Not all values of treatment could be checked" in notes[0]
    assert offline.plot_edit("only Control and High", columns, BARS)["filters"] == [keep("treatment", "Control", "High")]


@pytest.mark.parametrize(("sentence", "rules", "limits"), [
    ("expression >= 12", [span("expression", 12, None)], []),
    ("12 < expression <= 15", [span("expression", 12, 15)], ["12"]),
    ("expression > 12.5 and viability < 81", [span("expression", 12.5, None), span("viability", None, 81)], ["81"]),
    ("exclude expression below 12", [span("expression", 12, None)], []),
    ("expression between 12 and 15", [span("expression", 12, 15)], []),
    ("expression 大于 12.5 且小于 15.5", [span("expression", 12.5, 15.5)], []),
    ("time > 0", [span("time", 0, None)], ["0"]),
])
def test_ranges(sentence, rules, limits):
    """A range filter includes its ends, so a limit that rows lie on is reported."""
    table = TABLES["lab"]
    _, after, notes = draw(table, sentence, BARS)
    assert after["filters"] == rules
    column = rules[-1]["column"] if limits == ["81"] else rules[0]["column"]
    on_the_limit = [v for v in limits if (table[column] == float(v)).any()]
    assert [f"where {column} is exactly {v} were kept" in n for v, n in zip(on_the_limit, notes, strict=True)] == [True] * len(on_the_limit)


def test_the_largest_rows_are_taken_by_the_column_that_is_named():
    top = {"op": "top_n", "n": 5, "column": None, "by": "viability"}
    assert changes("lab", BARS, "top 5 by viability") == {"filters": [top]}
    assert changes("lab", BARS, "first 2 groups") == {"filters": [{"op": "top_n", "n": 2, "column": "treatment", "by": None}]}
    before, after, notes = draw(TABLES["lab"], "first 3 days", BARS)
    assert before == after and notes, "three days are not three rows"


def test_filters_add_up_and_can_be_taken_away():
    spec = {**BARS, "filters": [keep("treatment", "Control", "High")]}
    assert changes("lab", spec, "only batch B1")["filters"] == [keep("treatment", "Control", "High"), keep("batch", "B1")]
    assert changes("lab", spec, "only Low")["filters"] == [keep("treatment", "Low")]
    assert changes("lab", spec, "clear filters, only batch B1")["filters"] == [keep("batch", "B1")]
    assert changes("lab", spec, "清除筛选")["filters"] == []
    assert merge_filters([drop("a", "x")], [drop("a", "y")]) == [drop("a", "x", "y")]
    assert merge_filters([span("a", 5, None)], [span("a", None, 10)]) == [span("a", 5, 10)]
    before, after, notes = draw(TABLES["mice"], "取消只看对照组", WEIGHT)
    assert before == after and notes, "taking a choice back must not make it"


def test_a_cut_off_on_a_volcano_plot_hides_no_genes():
    table = pd.DataFrame({"gene": [f"g{i}" for i in range(20)], "log2FC": [i / 4 - 2.5 for i in range(20)], "padj": [0.001 * (i + 1) for i in range(20)]})
    _, chart, _ = draw(table, "volcano plot, padj < 0.01")
    assert chart["kind"] == "volcano" and not chart.get("filters") and chart["p_threshold"] == 0.01


def test_columns_of_a_filter_are_not_new_axes():
    _, chart, notes = draw(TABLES["lab"], "bar chart of viability by treatment at time 24")
    assert (chart["x"], chart["y"], chart["filters"]) == ("treatment", ["viability"], [keep("time", "24")]) and not notes


def test_wide_tables_and_long_requests_are_quick():
    table = pd.DataFrame({"sample": [f"S{i}" for i in range(60)], "group": ["A", "B"] * 30} | {f"GENE{i}": range(60) for i in range(3000)})
    columns = [{"name": c, "type": "number" if c.startswith("GENE") else "text", "unique": 60, "examples": list(table[c].head(4)), "values": [str(v) for v in table[c]]} for c in table]
    start = time.perf_counter()
    spec = offline.plot_spec("box plot of GENE77 by group, only A", columns)
    assert (spec["x"], spec["y"], spec["filters"]) == ("group", ["GENE77"], [keep("group", "A")])
    for sentence in ("only Control and " + "High and Low, " * 200, "treatment " * 300, "把" + "体重换成" * 300):
        offline.plot_edit(sentence, described(TABLES["mice" if "体重" in sentence else "lab"]), BARS)
    assert time.perf_counter() - start < 5
