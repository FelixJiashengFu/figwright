"""Which columns of a dose-response table are replicates, which one is the compound, and which doses are logarithms."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from figwright import plot
from figwright.plotting.effect_columns import curve_names

DOSES = [0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]


def viability(dose: float, ec50: float = 3.0) -> float:
    return 5 + 90 / (1 + (dose / ec50) ** 1.2)


def wide(*names: str, dose: str = "浓度(μmol/L)", doses=DOSES) -> pd.DataFrame:
    return pd.DataFrame({dose: doses, **{n: [viability(d) + 0.4 * i for d in doses] for i, n in enumerate(names)}})


def apart(*names: str, dose: str = "dose", ec50=(2.0, 8.0, 20.0, 50.0)) -> pd.DataFrame:
    """Columns that have nothing in common but the dose: pooled, their EC50 would belong to none of them."""
    return pd.DataFrame({dose: DOSES, **{n: [viability(d, e) for d in DOSES] for n, e in zip(names, ec50, strict=False)}})


def labelled(labels, doses, column: str = "treatment") -> pd.DataFrame:
    return pd.DataFrame([{column: label, "dose": d, "response": viability(d) + 0.3 * k} for label, d in zip(labels, doses, strict=True) for k in range(3)])


def drawn(df, **spec):
    info = plot.render_plot(df, {"kind": "dose", **spec})[1]
    return info["spec"], info["analysis"]["curves"], " | ".join(info.get("notes", []))


# ------------------------------------------------------------------------- replicates
@pytest.mark.parametrize("names", [
    ["复孔1", "复孔2", "复孔3"], ["副孔1", "副孔2", "副孔3"], ["複孔 1", "複孔 2"], ["复孔一", "复孔二"], ["平行1", "平行2", "平行3"], ["平行样1", "平行样2"],
    ["重复1", "重复2"], ["重复孔1", "重复孔2"], ["Rep 1", "Rep 2"], ["Replicate A", "Replicate B"], ["药物A复孔1", "药物A复孔2"], ["Viability rep 1 (%)", "Viability rep 2 (%)"],
])
def test_columns_with_a_word_for_replicates_are_fitted_together(names):
    spec, curves, notes = drawn(wide(*names))
    assert spec["y"] == names
    assert [c["n"] for c in curves] == [len(names) * len(DOSES)]
    assert curves[0]["trusted"]
    assert "read as replicates" not in notes and "not used" not in notes


@pytest.mark.parametrize("names", [
    ["OD1", "OD2", "OD3"], ["吸光度1", "吸光度2", "吸光度3"], ["Viability1", "Viability2", "Viability3"], ["存活率1", "存活率2"], ["Absorbance_1", "Absorbance_2"],
    ["OD450_1", "OD450_2"], ["荧光强度（1）", "荧光强度（2）"], ["Viability 1 (%)", "Viability 2 (%)"], ["Plate 1", "Plate 2"], ["第1次", "第2次", "第3次"], ["Viability", "Viability.1"],
    ["OD值1", "OD值2", "OD值3"], ["抑制率（%）1", "抑制率（%）2"], ["% inhibition 1", "% inhibition 2"], ["Inhibition rate 1", "Inhibition rate 2"], ["% of control 1", "% of control 2"],
    ["Viability (24 h) 1", "Viability (24 h) 2"], ["Drug A viability 1", "Drug A viability 2"], ["OD 450 nm 1", "OD 450 nm 2"],
])
def test_a_numbered_measurement_is_fitted_together_and_the_note_says_so(names):
    spec, curves, notes = drawn(wide(*names))
    assert spec["y"] == names
    assert [c["n"] for c in curves] == [len(names) * len(DOSES)]
    assert "read as replicates of the same measurement: " + ", ".join(f"'{n}'" for n in names) in notes


@pytest.mark.parametrize("names", [
    ["OD450", "OD630"], ["JAK1", "JAK2", "JAK3"], ["A549_1", "A549_2"], ["Viability_24", "Viability_48", "Viability_72"], ["Inhibitor 1", "Inhibitor 2"], ["抑制剂1", "抑制剂2"],
    ["VEGF", "VEGF2"], ["A1", "A2", "B1", "B2"], ["A_24", "A_48", "B_24", "B_48"],
])
def test_numbers_that_do_not_count_replicates_keep_the_columns_apart(names):
    """Wavelengths, enzymes, hours and inhibitors: one curve through them would belong to none."""
    spec, curves, notes = drawn(wide(*names))
    assert curve_names(names) == names
    assert len(spec["y"]) == 1 and curves[0]["n"] == len(DOSES)
    assert f"only '{names[0]}' was fitted; not used: " in notes and f"'{names[1]}'" in notes


@pytest.mark.parametrize("names", [
    ["Viability_drug1", "Viability_drug2"], ["Viability drug 1", "Viability drug 2"], ["Response to drug 1", "Response to drug 2"], ["% inhibition compound1", "% inhibition compound2"],
    ["viability_inhibitor1", "viability_inhibitor2"], ["抑制率_化合物1", "抑制率_化合物2"], ["存活率-细胞1", "存活率-细胞2"], ["Viability_patient1", "Viability_patient2"], ["response_clone1", "response_clone2"],
    ["Viability_siRNA1", "Viability_siRNA2"], ["Viability_D1", "Viability_D2"], ["存活率D1", "存活率D2", "存活率D3"], ["Viability week1", "Viability week2"], ["存活率组1", "存活率组2"], ["存活率（组1）", "存活率（组2）"],
    ["Viability 1 (days)", "Viability 2 (days)", "Viability 3 (days)"], ["OD 1 (h)", "OD 2 (h)"], ["存活率1（天）", "存活率2（天）"], ["Inhibition HDAC1", "Inhibition HDAC2"], ["Activity CYP1", "Activity CYP2"],
    ["Response EGFR1", "Response EGFR2"], ["Intensity_ch1", "Intensity_ch2"], ["Responder 1", "Responder 2"], ["Signal peptide 1", "Signal peptide 2"],
    ["HeLa drug 1", "HeLa drug 2", "A549 drug 1", "A549 drug 2"], ["A 1 (h)", "A 2 (h)", "B 1 (h)", "B 2 (h)"], ["Viability day 1", "Viability day 2"], ["Viability passage 1", "Viability passage 2"],
])
def test_a_number_that_belongs_to_a_drug_a_day_or_an_enzyme_counts_no_replicates(names):
    df = apart(*names)
    spec, curves, notes = drawn(df)
    assert spec["y"] == names[:1] and curves[0]["n"] == len(DOSES) and curves[0]["ec50"] == pytest.approx(2.0, rel=0.01)
    assert f"only '{names[0]}' was fitted; not used: '{names[1]}'" in notes
    _spec, curves, notes = drawn(df, x="dose", y=names)  # chosen by hand, each column has a curve of its own
    assert [(c["name"], c["n"]) for c in curves] == [(n, len(DOSES)) for n in names]
    assert [c["ec50"] for c in curves] == pytest.approx([2.0, 8.0, 20.0, 50.0][: len(names)], rel=0.01)
    assert "read as replicates" not in notes


@pytest.mark.parametrize("names", [["存活率（复孔1）", "存活率（复孔2）"], ["存活率（第1次）", "存活率（第2次）"]])
def test_a_replicate_in_brackets_leaves_a_whole_name(names):
    assert curve_names(names) == ["存活率", "存活率"]
    assert curve_names(["Viability (rep 1)", "Viability (rep 2)"]) == ["Viability"] * 2


def test_replicates_of_two_compounds_give_two_curves():
    names = ["药物A复孔1", "药物A复孔2", "药物B复孔1", "药物B复孔2"]
    _spec, curves, _notes = drawn(wide(*names))
    assert [(c["name"], c["n"]) for c in curves] == [("药物A", 18), ("药物B", 18)]


@pytest.mark.parametrize("names", [["复孔1", "复孔2", "复孔3", "平均值", "SD"], ["Rep 1", "Rep 2", "Rep 3", "Mean viability", "SEM"]])
def test_single_wells_are_fitted_rather_than_their_average(names):
    spec, curves, notes = drawn(wide(*names))
    assert spec["y"] == names[:3] and curves[0]["n"] == 27
    assert "looks like averages" not in notes and "not used" not in notes


def test_the_dose_in_a_second_unit_is_no_response():
    df = wide("OD1", "OD2", dose="Dose (nM)").assign(**{"Dose (uM)": [d / 1000 for d in DOSES]})
    assert drawn(df)[0]["y"] == ["OD1", "OD2"]


@pytest.mark.parametrize("other", [["nM", [d * 1000 for d in DOSES]], ["Conc (mM)", [round(d / 1000, 4) for d in DOSES]], ["log conc", np.log10(DOSES)], ["lognM", np.log10(DOSES) + 3], ["Stock (mM)", [10] * 9]])
def test_the_dose_in_other_words_is_no_response_either(other):
    df = apart("Luciferase", dose="Drug (uM)")
    df.insert(1, *other)
    spec, _curves, notes = drawn(df)
    assert (spec["x"], spec["y"]) == ("Drug (uM)", ["Luciferase"]) and "not used" not in notes


@pytest.mark.parametrize(("dose", "names"), [
    ("Dose (mg/kg)", ["IL-6 (pg/ml)", "Body weight (g)"]), ("Dose (mg/kg)", ["Glucose (mmol/L)", "Insulin (mU/L)"]), ("剂量(mg/kg)", ["血糖(mmol/L)", "体重(g)"]), ("剂量(mg/kg)", ["IL-6浓度(pg/ml)", "体重(g)"]),
    ("Dose (mg/kg)", ["Cytokine concentration", "Cell number"]), ("Dose (mg)", ["Plasma conc (ng/ml)", "Effect"]), ("Dose (uM)", ["cAMP (nM)", "Total protein"]), ("dose", ["IL-6 (pg/ml)", "TNF-a (pg/ml)"]), ("dose", ["IL-6 (pg/ml) 1", "IL-6 (pg/ml) 2"]),
])
@pytest.mark.parametrize("dose_first", [True, False])
def test_a_measured_concentration_is_a_response(dose, names, dose_first):
    df = apart(*names, dose=dose, ec50=(2.0, 50.0))
    spec, curves, notes = drawn(df if dose_first else df[[*names, dose]])
    assert (spec["x"], spec["y"]) == (dose, names[:1])
    assert curves[0]["trusted"] and curves[0]["ec50"] == pytest.approx(2.0, rel=0.01)
    assert f"only '{names[0]}' was fitted; not used: '{names[1]}'" in notes


def test_replicates_of_a_measured_concentration_are_all_fitted():
    spec, curves, notes = drawn(apart("IL-6 (pg/ml) rep1", "IL-6 (pg/ml) rep2", "LDH", ec50=(2.0, 2.0, 50.0)))
    assert spec["y"] == ["IL-6 (pg/ml) rep1", "IL-6 (pg/ml) rep2"] and curves[0]["n"] == 18
    assert "not used: 'LDH'" in notes


def test_a_dose_that_was_typed_with_its_unit_is_not_replaced_by_a_response():
    df = apart("IL-6 (pg/ml)", "TNF-a (pg/ml)")
    df["dose"] = [f"{d} mg/kg" for d in DOSES]
    with pytest.raises(plot.PlotError, match=r"'dose' cannot be used as the dose: 9 of its cells are not plain numbers, for example '0.01 mg/kg'"):
        drawn(df)


# ------------------------------------------------------------------ rows of a long table
def long(*columns: dict, ec50=(2.0, 8.0)) -> pd.DataFrame:
    return pd.DataFrame([{**labels, "dose": d, "response": viability(d, e)} for labels, e in zip(columns, ec50, strict=True) for d in DOSES])


@pytest.mark.parametrize("column", ["Compound name", "Drug ID", "Cell line name", "化合物编号", "药物名称", "Inhibitors", "Cpd"])
def test_the_name_or_number_of_a_compound_tells_the_curves_apart(column):
    spec, curves, _notes = drawn(long({column: "BAY-1"}, {column: "BAY-2"}))
    assert spec["group"] == column and [round(c["ec50"], 2) for c in curves] == [2.0, 8.0]
    with pytest.raises(plot.PlotError, match=r"supports up to 8 groups\. Found 9"):
        drawn(long(*({column: f"BAY-{i}"} for i in range(9)), ec50=[3.0] * 9))


@pytest.mark.parametrize(("column", "labels"), [("cell line", ("HeLa", "A549")), ("Time (h)", (24, 72)), ("Inhibitor B (nM)", (0, 10)), ("细胞系", ("HeLa", "A549"))])
def test_rows_that_share_a_curve_without_being_repeats_are_pointed_out(column, labels):
    df = long(*({"compound": "X", column: label} for label in labels))
    warning = f"rows that differ in '{column}' were fitted together in one curve; if they are not repeats of the same measurement"
    _spec, curves, notes = drawn(df, x="dose", y=["response"], group="compound")
    assert curves[0]["n"] == 18 and warning in notes
    assert "fitted together" not in drawn(df, x="dose", y=["response"], group="compound", filters=[{"column": column, "op": "in", "values": [str(labels[0])]}])[2]


@pytest.mark.parametrize("column", ["replicate", "plate", "重复", "Experiment", "date"])
def test_repeats_need_no_warning(column):
    assert "fitted together" not in drawn(long({column: "a"}, {column: "b"}))[2]


def test_a_second_name_for_the_compound_mixes_nothing():
    df = long({"compound": "X", "target": "EGFR"}, {"compound": "Y", "target": "JAK2"})
    assert "fitted together" not in drawn(df)[2]


def test_a_day_or_a_spread_is_still_no_replicate():
    with pytest.raises(plot.PlotError, match="needs a numeric dose column and a numeric response column"):
        drawn(wide("Day 1", "Day 2", "Day 3"))
    assert drawn(wide("SD 1", "SD 2", "OD 1", "OD 2"))[0]["y"] == ["OD 1", "OD 2"]


# ------------------------------------------------------------------- a name for each dose
@pytest.mark.parametrize("column", ["treatment", "Group", "组别", "处理"])
@pytest.mark.parametrize("labels", [["Vehicle", *(f"T{i}" for i in range(8))], [f"G{i}" for i in range(6)], ["溶剂", "极低", "低", "中", "高", "极高", "最高"]])
def test_a_label_for_each_dose_is_not_the_compound(column, labels):
    df = labelled(labels, [0, *DOSES[: len(labels) - 1]], column)
    spec, curves, notes = drawn(df)
    assert spec["group"] is None
    assert [c["n"] for c in curves] == [len(df)]
    assert f"'{column}' was read as a name for each dose and not as the compound; if its labels are different compounds, choose it as the compound" in notes
    assert "no curve was fitted" not in notes
    assert plot.normalize_spec(spec, df) == spec


@pytest.mark.parametrize(("labels", "doses"), [
    (["DMSO", "cisplatin", "taxol", "5-FU", "imatinib", "gefitinib"], [0, 1, 3, 10, 30, 100]), (["溶剂", "顺铂", "紫杉醇", "5-FU", "奥沙利铂", "吉非替尼"], [0, 1, 3, 10, 30, 100]),
    (["模型组", "低剂量组", "中剂量组", "高剂量组", "超高剂量组", "阳性药组"], [0, 3, 10, 30, 100, 5]), (["control", "low", "mid", "high", "max", "positive control"], [0, 3, 10, 30, 100, 5]),
    (["G1", "G2", "G3", "G4", "G5", "G6"], [0, 3, 10, 30, 100, 5]), (["DMSO", "Compound 1", "Compound 2", "Compound 3", "Compound 4"], [0, 1, 3, 10, 30]), (["metformin", "minocycline", "midazolam", "maxalt"], [1, 3, 10, 30]),
])
@pytest.mark.parametrize("column", ["treatment", "Group", "组别"])
@pytest.mark.parametrize("step", [1, 3])
def test_a_drug_among_the_labels_is_never_a_dose_of_another(labels, doses, column, step):
    spec, curves, notes = drawn(labelled(labels, doses, column).iloc[::step])
    assert spec["group"] == column and not curves
    assert f"'{column}' has only one dose for each of its labels, so no curve can be fitted" in notes and "a name for each dose" not in notes


@pytest.mark.parametrize(("column", "labels"), [
    ("剂量组", ["空白", "低剂量", "中剂量", "高剂量", "阳性药"]), ("Dose group", ["vehicle", "low", "mid", "high", "cisplatin"]), ("Arm", ["Placebo", "5 mg", "10 mg", "20 mg", "Aspirin 100 mg"]),
    ("Compound ID", ["DMSO", "BAY-7", "BAY-2", "BAY-9", "BAY-4"]),
])
@pytest.mark.parametrize("step", [1, 3])
def test_other_headings_do_not_hide_a_second_drug(column, labels, step):
    spec, curves, _notes = drawn(labelled(labels, [0, 1, 3, 10, 30], column).iloc[::step])
    assert spec["group"] == column and not curves


@pytest.mark.parametrize("step", [1, 3])
def test_names_that_may_be_drugs_or_people_are_pointed_out(step):
    _spec, curves, notes = drawn(labelled(["DMSO", "cisplatin", "taxol", "imatinib", "gefitinib"], [0, 1, 3, 10, 30], "Name").iloc[::step])
    assert curves and "rows that differ in 'Name' were fitted together in one curve" in notes


@pytest.mark.parametrize(("column", "labels"), [("Cell ID", [f"cell_{i}" for i in range(18)]), ("Patient", [f"P{i:02}" for i in range(18)]), ("Dose group", [f"{d} mg" for d in DOSES for _ in range(2)])])
def test_cells_and_patients_with_a_dose_each_make_one_curve(column, labels):
    df = pd.DataFrame({column: labels, "dose": np.repeat(DOSES, 2), "response": [viability(d) + 0.2 * k for d in DOSES for k in range(2)]})
    spec, curves, notes = drawn(df)
    assert spec["group"] is None and curves[0]["n"] == 18 and curves[0]["trusted"] and "fitted together" not in notes


@pytest.mark.parametrize("labels", [
    ["Low dose", "Mid dose", "High dose", "Max dose"], ["黄芪低剂量组", "黄芪中剂量组", "黄芪高剂量组", "黄芪超高剂量组"], ["Compound X 1 µM", "Compound X 3 µM", "Compound X 10 µM", "Compound X 30 µM"],
    ["100 ng/ml", "300 ng/ml", "1 µg/ml", "3 µg/ml"], ["B组", "C组", "D组", "E组"], ["二组", "三组", "四组", "五组"], ["G5", "G4", "G3", "G2"], ["vehicle", "T1", "T2", "T3"], ["MK-2206 low", "MK-2206 mid", "MK-2206 high", "MK-2206 max"],
])
def test_labels_that_say_how_high_the_dose_is_do_not_stop_the_fit(labels):
    spec, curves, _notes = drawn(labelled(["PBS", *labels], [0, 1, 3, 10, 30], "Group"))
    assert spec["group"] is None and curves[0]["n"] == 15


def test_two_controls_may_share_the_zero_dose():
    df = labelled(["DMSO", "Untreated", *(f"T{i}" for i in range(8))], [0, 0, *DOSES[:8]])
    assert drawn(df)[0]["group"] is None


def test_the_next_column_can_still_be_the_compound():
    df = pd.concat([labelled([f"T{i}" for i in range(9)], DOSES).assign(line=name) for name in ("HeLa", "A549")]).rename(columns={"line": "cell line"})
    spec, curves, notes = drawn(df)
    assert spec["group"] == "cell line"
    assert [c["n"] for c in curves] == [27, 27]
    assert "'treatment' was read as a name for each dose" in notes


def test_compounds_that_share_their_doses_are_still_compounds():
    df = pd.concat([labelled([name] * 9, DOSES, "Drug") for name in ("5-FU", "2-DG")])
    spec, curves, notes = drawn(df)
    assert spec["group"] == "Drug"
    assert [c["name"] for c in curves] == ["5-FU", "2-DG"]
    assert "a name for each dose" not in notes


@pytest.mark.parametrize("name", ["Cell viability (%)", "Cell count", "细胞存活率"])
def test_a_rounded_measurement_of_cells_is_the_response(name):
    df = pd.DataFrame([{"dose": d, name: round(viability(d) / 10) * 10} for d in DOSES for _ in range(3)])
    spec, curves, _notes = drawn(df)
    assert (spec["y"], spec["group"]) == ([name], None) and curves[0]["n"] == 27


def test_different_drugs_at_one_dose_each_are_never_joined_by_a_curve():
    _spec, curves, notes = drawn(labelled(["cisplatin", "taxol", "5-FU", "imatinib", "gefitinib"], DOSES[:5], "Drug"))
    assert not curves
    assert notes.count("no curve can be fitted") == 1 and "no curve was fitted" not in notes
    with pytest.raises(plot.PlotError, match=r"'Drug' has only one dose for each of its labels.*put the compound in a column of its own"):
        drawn(labelled([f"drug {c}" for c in "abcdefghi"], DOSES, "Drug"))


def test_a_label_column_the_user_chose_is_used_and_the_problem_is_named():
    df = labelled([f"G{i}" for i in range(6)], DOSES[:6])
    spec, curves, notes = drawn(df, group="treatment")
    assert spec["group"] == "treatment" and not curves
    assert notes.count("'treatment' has only one dose for each of its labels") == 1


# ------------------------------------------------------------------------- logarithms
@pytest.mark.parametrize("name", [
    "logM", "log M", "Log[Drug] (nM)", "log dose", "log10 concentration (nM)", "Log10(dose)", "lgC", "ln dose", "logConc", "LogDose", "对数浓度", "log浓度", "剂量（log10）",
    "log10nM", "lognM", "loguM", "logmM", "logng/ml", "logarithm of dose", "Logarithmic dose", "dose (logarithm)", "log-transformed dose", "logCmpd (nM)", "DoseLog", "ConcLog10", "logA", "logX", "log_10 dose", "10^x nM",
])
def test_logarithms_are_not_fitted_as_doses(name):
    df = wide("viability", dose=name, doses=list(np.linspace(1, 5, 9)))
    for spec in ({}, {"x": name, "y": ["viability"]}):
        with pytest.raises(plot.PlotError, match=r"holds logarithms, going by its name.*10\^x"):
            drawn(df, **spec)


@pytest.mark.parametrize(("name", "power"), [("-log[M]", "10^-x"), ("dose (-log10 M)", "10^-x"), ("浓度负对数", "10^-x"), ("dose-log10", "10^x")])
def test_the_way_back_from_a_negative_logarithm_has_its_sign(name, power):
    with pytest.raises(plot.PlotError) as told:
        drawn(wide("viability", dose=name, doses=list(np.linspace(4, 9, 9))))
    assert f"with {power} for a log10 value" in str(told.value)


@pytest.mark.parametrize(("name", "doses"), [("LNCaP dose (nM)", DOSES), ("catalog conc", DOSES), ("Analog conc (nM)", DOSES), ("dose", DOSES),
                                             *((n, DOSES[:8]) for n in ("LN-229 dose (nM)", "LN-18 conc (nM)", "LG-268 dose (nM)", "LGD-4033 (nM)", "Dose (log-spaced)", "log-phase dose", "half-log dose"))])
def test_a_name_that_only_contains_the_letters_is_a_plain_dose(name, doses):
    _spec, curves, notes = drawn(wide("viability", dose=name, doses=doses))
    assert curves[0]["trusted"] and "logarithm" not in notes


@pytest.mark.parametrize("name", ["dose (log scale)", "Dose (µM, log scale)", "Dose (log2 dilution)", "Ln-DOTA conc", "dose_LG"])
@pytest.mark.parametrize("doses", [DOSES, DOSES[:8]])
def test_numbers_that_go_up_by_factors_are_doses_whatever_their_name(name, doses):
    _spec, curves, notes = drawn(wide("viability", dose=name, doses=doses))
    assert curves[0]["ec50"] == pytest.approx(3.0, rel=0.05)
    assert f"'{name}' was read as plain doses, going by its numbers, although its name speaks of a logarithm" in notes


@pytest.mark.parametrize("doses", [[0.01, 0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4], [0, 0.5, 1, 1.5, 2, 2.5, 3], [1, 3, 10, 20]])
def test_numbers_that_could_be_logarithms_are_taken_at_their_name(doses):
    """The first spans a factor of 400, but in steps. The last is too short to tell, so the user is asked."""
    with pytest.raises(plot.PlotError, match="holds logarithms, going by its name"):
        drawn(wide("viability", dose="log dose", doses=doses))


def test_the_plain_dose_is_taken_when_both_are_there():
    df = wide("viability", dose="dose")
    df.insert(0, "log dose", np.log10(DOSES))
    spec, curves, _notes = drawn(df)
    assert spec["x"] == "dose" and spec["y"] == ["viability"]
    assert curves[0]["ec50"] == pytest.approx(3.0, rel=0.05)
