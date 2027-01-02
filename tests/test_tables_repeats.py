"""Dose-response tables: what counts as a repeat, what was measured, and doses in two units."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from figwright import plot
from figwright.plotting import start as plot_start
from figwright.plotting.repeats import named_repeat, numbers_repeats

RNG = np.random.default_rng(11)
LEVELS = np.array([0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0])
DOSES = np.tile(np.repeat(LEVELS, 3), 2)
HALF = DOSES.size // 2
VIABILITY = np.round(100 / (1 + DOSES / np.repeat([3.0, 0.4], HALF)) + RNG.normal(0, 1, DOSES.size), 2)
TWICE = {"Dose (µM)": DOSES, "Viability (%)": VIABILITY}
ONCE = {name: column[:HALF] for name, column in TWICE.items()}


def opened(columns) -> pd.DataFrame:
    return plot.load_table("table.csv", pd.DataFrame(columns).to_csv(index=False).encode())


def drawn(columns, kind: str = "dose", **spec) -> tuple[dict, str]:
    info = plot.render_plot(opened(columns), {"kind": kind, **spec})[1]
    return info, " | ".join(info["notes"])


# ------------------------------------------------------------- readings and codes under the name of a compound
CONC = [0, 0.01, 0.1, 1, 10, 100]
READINGS = {"whole numbers": ([100, 99, 92, 61, 22, 5], [100, 100, 97, 88, 55, 14]), "decimals": ([100.2, 99.4, 92.3, 61.1, 22.2, 5.1], [100.1, 100.1, 97.2, 88.4, 55.0, 14.9])}


@pytest.mark.parametrize("kind", READINGS)
@pytest.mark.parametrize("names", [("Drug A", "Drug B"), ("Compound 1", "Compound 2"), ("药物A", "药物B"), ("WT cells", "KO cells"), ("HeLa cells", "A549 cells"), ("Control", "Treated"), ("处理组", "对照组"), ("Inhibitor A", "Inhibitor B"), ("Cisplatin", "Taxol")])
def test_the_readings_of_a_drug_are_not_the_names_of_compounds(names, kind):
    """Drug B has 100 twice, so it could pass for a column of labels."""
    table = {"Concentration (µM)": CONC, **dict(zip(names, READINGS[kind], strict=True))}
    info, notes = drawn(table)
    assert (info["spec"]["y"], info["spec"]["group"]) == ([names[0]], None) and f"not used: '{names[1]}'" in notes
    both = drawn(table, y=list(names))[0]
    assert [c["ec50"] for c in both["analysis"]["curves"]] == [pytest.approx(1.7, abs=0.1), pytest.approx(15, abs=1)]
    assert both["spec"]["group"] is None and drawn(table, y=[names[1]])[0]["spec"]["group"] is None
    assert plot_start.start(opened(table)) is None


@pytest.mark.parametrize("name", ["Drug A", "Drug", "Compound 1", "药物A", "WT cells", "Treated"])
def test_a_single_column_under_the_name_of_a_drug_is_its_response(name):
    table = {"Dose (µM)": CONC, name: [100, 100, 92, 61, 22, 5]}
    info, _notes = drawn(table)
    assert (info["spec"]["y"], info["spec"]["group"]) == ([name], None)
    assert plot_start.start(opened(table)) == {"kind": "dose", "columns": ["Dose (µM)", name]}


def test_a_drug_that_does_nothing_is_no_column_of_codes():
    """Whole readings from 98 to 101 repeat at almost every dose."""
    rng = np.random.default_rng(4)
    for reps in (1, 2, 3):
        dose = np.repeat(LEVELS, reps)
        for _ in range(20):
            table = {"Dose (µM)": dose, "Drug A": np.round(100 / (1 + dose) + rng.normal(0, 1, dose.size)), "Drug B": rng.integers(98, 102, dose.size)}
            assert plot.normalize_spec({"kind": "dose"}, opened(table))["group"] is None
            ratio = np.round(100 - 100 * table["Drug B"] / 101, 1)
            assert plot.normalize_spec({"kind": "dose"}, opened({**table, "Inhibition (%)": ratio}))["group"] is None, "a response beside both of them"


@pytest.mark.parametrize("name", ["Treatment", "Drug", "Group", "化合物", "Cell line"])
def test_numbers_that_each_have_a_series_of_doses_are_codes(name):
    blocks = {**TWICE, name: np.repeat([1, 2], HALF)}
    assert drawn(blocks)[0]["spec"]["group"] == name
    order = np.argsort(DOSES, kind="stable")  # dose by dose, with both compounds at each
    assert drawn({column: np.asarray(values)[order] for column, values in blocks.items()})[0]["spec"]["group"] == name
    assert plot_start.start(opened(blocks)) == {"kind": "dose", "columns": ["Dose (µM)", "Viability (%)", name]}
    apart = {"Dose (µM)": np.r_[LEVELS[:4], LEVELS[3:]], name: [1] * 4 + [2] * 5, "Viability (%)": np.arange(90, 0, -10)}
    assert drawn(apart)[0]["spec"]["group"] == name, "each compound has doses of its own"
    vehicle = {"Dose (µM)": [0, 0, *DOSES[:HALF]], "Viability (%)": [100, 99, *VIABILITY[:HALF]], "Treated": [0, 0] + [1] * HALF}
    assert drawn(vehicle)[0]["spec"]["group"] is None, "1 for every dose tells nothing apart"
    scores = {"Dose (µM)": np.repeat(LEVELS, 3), "Treated": np.tile([0, 1, 2], LEVELS.size)}
    assert drawn(scores)[0]["spec"]["y"] == ["Treated"], "nothing else was measured"


def uneven(name, labels, animals=(5, 9), response="Viability (%)", doses=(0, *LEVELS), order="dose", halves=(3.0, 0.4, 20.0)) -> dict:
    """Several groups with a dose series each, and a different number of rows at every dose."""
    rng = np.random.default_rng(len(name))
    rows = [(d, label, round(100 / (1 + d / half) + rng.normal(0, 1), 2)) for d in doses for label, half in zip(labels, halves, strict=False) for _ in range(rng.integers(*animals))]
    if order == "random":
        rng.shuffle(rows := np.array(rows, dtype=object))
    return dict(zip(("Dose (µM)", name, response), (list(column) for column in zip(*rows, strict=True)), strict=True))


@pytest.mark.parametrize("order", ["dose", "random"])
@pytest.mark.parametrize(("name", "labels"), [("Treatment", (0, 1)), ("Group", (1, 2, 3)), ("Compound", (101, 102)), ("Strain", (129, 57)), ("Compound ID", (2041, 2077, 2090)), ("组别", (0, 1))])
def test_codes_do_not_need_the_same_number_of_wells_at_every_dose(name, labels, order):
    for animals in ((5, 9), (2, 4)):
        table = uneven(name, labels, animals, order=order)
        info = drawn(table)[0]
        assert info["spec"]["group"] == name and [c["n"] for c in info["analysis"]["curves"]] == [table[name].count(label) for label in dict.fromkeys(sorted(table[name], key=table[name].index))]
        assert plot_start.start(opened(table)) == {"kind": "dose", "columns": ["Dose (µM)", "Viability (%)", name]}
    if labels[0] in (0, 1):
        assert drawn(uneven(name, labels, response="Tumour weight (g)", doses=(0, 10, 30), order=order))[0]["spec"]["group"] == name, "two doses and a response without a telling name"


@pytest.mark.parametrize("order", ["dose", "random"])
@pytest.mark.parametrize(("name", "labels"), [("Exposure", ("24h", "72h")), ("Incubation", ("24 h", "48 h", "72 h")), ("作用时间", ("24h", "48h")), ("Glucose", ("5 mM", "25 mM")), ("O2", ("1%", "21%")), ("Exposure (h)", (24, 72)), ("Clone", ("786-O", "769-P"))])
def test_a_pooled_condition_is_named_when_wells_are_missing(name, labels, order):
    for animals in ((5, 9), (2, 4)):
        info, notes = drawn(uneven(name, labels, animals, order=order))
        assert info["spec"]["group"] is None and f"rows that differ in '{name}' were fitted together in one curve" in notes
    short = {"Dose (µM)": [1, 1, 10, 10, 100], name: [*labels[:2], *labels[:2], labels[0]], "Viability (%)": [90, 80, 60, 50, 20]}
    assert f"rows that differ in '{name}' were" in drawn(short)[1], "one well of six is missing"


@pytest.mark.parametrize("order", ["dose", "random"])
def test_a_second_cell_line_with_a_number_in_its_name_is_named(order):
    for labels in (("786-O", "769-P"), ("4T1", "67NR"), (1, 2)):
        one, two = (uneven("Cell line", labels, (2, 4), order=order, halves=halves) for halves in ((3.0, 0.4), (30.0, 4.0)))
        table = {"Drug": ["Paclitaxel"] * len(one["Dose (µM)"]) + ["Cisplatin"] * len(two["Dose (µM)"]), **{c: one[c] + two[c] for c in one}}
        info, notes = drawn(table)
        assert info["spec"]["group"] == "Drug" and "rows that differ in 'Cell line' were fitted together in one curve" in notes


# ---------------------------------------------------------------- conditions and repeats
@pytest.mark.parametrize(("name", "labels"), [
    ("实验分组", ("常氧", "缺氧")), ("实验条件", ("24小时", "72小时")), ("Experiment", ("normoxia", "hypoxia")), ("Experiment", ("24 h", "72 h")), ("Experiment condition", ("normoxia", "hypoxia")), ("Cells per well", (2000, 20000)),
    ("Seeding density (cells/well)", (2000, 20000)), ("培养板", ("胶原包被", "普通")), ("孔密度", (2000, 8000)), ("接种密度(个/孔)", (2000, 8000)), ("血小板来源", ("健康人", "患者")), ("Plate format", (96, 384)), ("Plate", (96, 384)),
    ("Run time (h)", (24, 72)), ("Plate", ("HeLa_24h", "HeLa_72h")), ("Passage", (5, 25)), ("代次", ("P5", "P25")), ("Batch", ("siRNA1", "siRNA2")), ("实验", ("敲低", "对照")),
])
def test_a_condition_is_named_even_if_its_heading_has_a_word_for_repeats(name, labels):
    _info, notes = drawn({**TWICE, name: np.repeat(labels, HALF)}, group=None)
    assert f"rows that differ in '{name}' were fitted together in one curve; if they are not repeats of the same measurement" in notes


@pytest.mark.parametrize(("name", "labels", "said"), [
    ("Replicate", (1, 2, 3), False), ("Rep", ("R1", "R2", "R3"), False), ("Biological replicate", ("A", "B", "C"), False), ("复孔", (1, 2, 3), False), ("重复次数", ("第一次", "第二次", "第三次"), False), ("Well", ("A1", "A2", "A3"), False),
    ("Experiment", (1, 2, 3), True), ("Exp. No.", ("Exp 1", "Exp 2", "Exp 3"), True), ("Plate", ("Plate 1", "Plate 2", "Plate 3"), True), ("Date", ("2025-03-01", "2025-03-08", "2025-04-02"), True), ("Column", (1, 2, 3), True),
    ("实验次数", (1, 2, 3), True), ("批号", ("20250301", "20250308", "20250402"), True), ("Run", (4, 5, 6), True),
])
def test_plain_numbers_of_repeats_are_no_unused_response(name, labels, said):
    info, notes = drawn({**ONCE, name: np.tile(labels, HALF // 3)})
    assert info["analysis"]["curves"][0]["n"] == HALF
    assert "not used" not in notes and "differ in" not in notes
    assert (f"read as numbers of repeats, whose rows share one curve: '{name}'; if they stand for different conditions" in notes) is said


def test_only_a_whole_name_and_plain_labels_make_a_repeat():
    assert all(named_repeat(c) for c in ("Rep #", "Technical replicate", "Plate ID", "Experiment date", "n", "实验批次", "平行样", "孔号"))
    assert not any(named_repeat(c) for c in ("Repetition time", "Plate format", "Cells per well", "Run time (h)", "Platelets", "N-cadherin", "孔径", "平板电脑", "Expression", "Column temperature", "Trial drug"))
    table = pd.DataFrame({"Run": [1, 5, 9, 1], "Exp": ["1", "2b", "3", "4"], "Plate": [None] * 4, "Batch": ["a", "b", "c", None]})
    assert [c for c in table if numbers_repeats(table, c)] == ["Batch"]


def test_the_rows_of_a_plate_are_no_names_for_the_dose():
    rows = {"Row": np.repeat(list("ABCDEFGH"), 3), "Column": np.tile([1, 2, 3], 8), **ONCE}
    info, notes = drawn(rows)
    assert info["spec"]["group"] is None and "a name for each dose" not in notes and "not used" not in notes


# --------------------------------------------------------------------- what was measured
def test_a_condition_in_percent_is_not_the_response():
    info, notes = drawn({"Dose (µM)": DOSES, "Serum (%)": np.repeat([1, 10], HALF), "Viability (%)": VIABILITY})
    assert info["spec"]["y"] == ["Viability (%)"] and "rows that differ in 'Serum (%)' were fitted together" in notes
    info, _notes = drawn({"Dose (µM)": DOSES[:HALF], "Confluence (%)": RNG.integers(60, 95, HALF), "Viability": VIABILITY[:HALF]})
    assert info["spec"]["y"] == ["Viability"]
    for name, levels in (("Serum (%)", (0, 10)), ("O2 (%)", (1, 21)), ("DMSO (%)", (0.1, 0.5))):
        for response in ("OD450", "Luminescence", "Tumour weight (g)"):
            table = uneven(name, levels, (2, 4), response)
            info, notes = drawn(table)
            assert info["spec"]["y"] == [response] and f"rows that differ in '{name}' were fitted together" in notes
            assert plot_start.start(opened(table)) in (None, {"kind": "dose", "columns": ["Dose (µM)", response]})


@pytest.mark.parametrize("name", ["Viability, high glucose (%)", "Viability, low glucose (%)", "OD450 KO low passage", "Viability, error-prone line (%)", "Viability day 3 (%)", "Plate 1 HeLa", "Signal upper chamber", "血小板计数"])
def test_every_unused_measurement_is_named(name):
    assert f"only 'Viability (%)' was fitted; not used: '{name}'" in drawn({**ONCE, name: 100 - VIABILITY[:HALF]})[1]


def test_low_and_high_glucose_are_two_measurements():
    info, notes = drawn({"Dose (µM)": DOSES[:HALF], "Viability, low glucose (%)": VIABILITY[:HALF], "Viability, high glucose (%)": VIABILITY[HALF:]})
    assert info["spec"]["y"] == ["Viability, low glucose (%)"] and "not used: 'Viability, high glucose (%)'" in notes


@pytest.mark.parametrize("name", ["SD", "Viability SD (%)", "Viability (SEM)", "SEM viability", "95% CI lower", "CI high", "标准差", "Std. error", "Sample ID", "No.", "Animal"])
def test_a_spread_or_a_number_for_each_row_is_no_unused_measurement(name):
    values = np.arange(1, HALF + 1) if name in ("Sample ID", "No.") else np.tile([1, 2, 3], HALF // 3) if name == "Animal" else RNG.random(HALF).round(3)
    info, notes = drawn({name: values, "Dose (µM)": DOSES[:HALF], "Tumour volume": VIABILITY[:HALF]})
    assert info["spec"]["y"] == ["Tumour volume"] and "not used" not in notes


# -------------------------------------------------------------------------- mixed units
@pytest.mark.parametrize(("name", "units"), [("Conc unit", ("nM", "µM")), ("Unit", ("nmol/L", "uM")), ("单位", ("nM", "μM")), ("standard_units", ("ug.mL-1", "nM")), ("Dose units", ("mg/kg", "µg/kg")), ("剂量单位", ("纳摩尔", "微摩尔"))])
def test_doses_in_two_units_have_no_common_axis(name, units):
    table = {**TWICE, name: np.repeat(units, HALF)}
    assert plot_start.start(opened(table)) is None, "the table opens as another chart"
    for spec in ({}, {"group": name}):
        with pytest.raises(plot.PlotError, match=rf"The rows have different units in '{name}': .+\. Convert them to one unit first, or filter the table to one of them\."):
            drawn(table, **spec)
    info, _notes = drawn(table, filters=[{"column": name, "op": "in", "values": [units[0]]}])
    assert info["analysis"]["curves"][0]["n"] == HALF


def test_one_unit_may_be_written_in_two_ways():
    for name, labels in (("Unit", ("µM", "uM")), ("Unit", ("umol/L", "μM")), ("Size", ("L", "M")), ("Cell line", ("HeLa", "A549")), ("Unit", ("Ward 1", "Ward 2"))):
        assert drawn({**TWICE, name: np.repeat(labels, HALF)})[0]["analysis"]["curves"]


def test_follow_up_in_days_and_months_is_not_drawn():
    n = 40
    table = {"Follow-up": np.arange(1, n + 1), "Death": np.tile([0, 1], n // 2), "Time unit": np.tile(["days", "days", "months", "months"], n // 4)}
    assert plot_start.start(opened(table)) is None
    with pytest.raises(plot.PlotError, match="different units in 'Time unit': days, months"):
        drawn(table, "survival")
    assert drawn({**table, "Time unit": np.tile(["d", "days"], n // 2)}, "survival")[0]["analysis"]["groups"]
