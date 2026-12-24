"""Which columns of a dose-response table are replicates, which one is the compound, and which doses are logarithms."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from figwright import plot
from figwright.plot_effect_columns import curve_names

DOSES = [0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]


def viability(dose: float, ec50: float = 3.0) -> float:
    return 5 + 90 / (1 + (dose / ec50) ** 1.2)


def wide(*names: str, dose: str = "浓度(μmol/L)", doses=DOSES) -> pd.DataFrame:
    return pd.DataFrame({dose: doses, **{n: [viability(d) + 0.4 * i for d in doses] for i, n in enumerate(names)}})


def labelled(labels, doses, column: str = "treatment") -> pd.DataFrame:
    return pd.DataFrame([{column: label, "dose": d, "response": viability(d) + 0.3 * k} for label, d in zip(labels, doses, strict=True) for k in range(3)])


def drawn(df, **spec):
    info = plot.render_plot(df, {"kind": "dose", **spec})[1]
    return info["spec"], info["analysis"]["curves"], " | ".join(info["notes"])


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
])
def test_a_numbered_measurement_is_fitted_together_and_the_note_says_so(names):
    spec, curves, notes = drawn(wide(*names))
    assert spec["y"] == names
    assert [c["n"] for c in curves] == [len(names) * len(DOSES)]
    assert "read as replicates of the same measurement: " + ", ".join(f"'{n}'" for n in names) in notes


@pytest.mark.parametrize("names", [
    ["OD450", "OD630"], ["JAK1", "JAK2", "JAK3"], ["Viability_24", "Viability_48", "Viability_72"], ["Inhibitor 1", "Inhibitor 2"], ["抑制剂1", "抑制剂2"],
    ["VEGF", "VEGF2"], ["A1", "A2", "B1", "B2"], ["A_24", "A_48", "B_24", "B_48"],
])
def test_numbers_that_do_not_count_replicates_keep_the_columns_apart(names):
    """Wavelengths, enzymes, hours and inhibitors: one curve through them would belong to none."""
    spec, curves, notes = drawn(wide(*names))
    assert curve_names(names) == names
    assert len(spec["y"]) == 1 and curves[0]["n"] == len(DOSES)
    assert f"only '{names[0]}' was fitted; not used: " in notes and f"'{names[1]}'" in notes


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
    assert f"'{column}' only gives each dose a name, so it was not used as the compound" in notes
    assert "no curve was fitted" not in notes
    assert plot.normalize_spec(spec, df) == spec


def test_two_controls_may_share_the_zero_dose():
    df = labelled(["DMSO", "Untreated", *(f"T{i}" for i in range(8))], [0, 0, *DOSES[:8]])
    assert drawn(df)[0]["group"] is None


def test_the_next_column_can_still_be_the_compound():
    df = pd.concat([labelled([f"T{i}" for i in range(9)], DOSES).assign(line=name) for name in ("HeLa", "A549")]).rename(columns={"line": "cell line"})
    spec, curves, notes = drawn(df)
    assert spec["group"] == "cell line"
    assert [c["n"] for c in curves] == [27, 27]
    assert "'treatment' only gives each dose a name" in notes


def test_compounds_that_share_their_doses_are_still_compounds():
    df = pd.concat([labelled([name] * 9, DOSES, "Drug") for name in ("5-FU", "2-DG")])
    spec, curves, notes = drawn(df)
    assert spec["group"] == "Drug"
    assert [c["name"] for c in curves] == ["5-FU", "2-DG"]
    assert "gives each dose a name" not in notes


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
@pytest.mark.parametrize("name", ["logM", "log M", "Log[Drug] (nM)", "log dose", "log10 concentration (nM)", "Log10(dose)", "lgC", "ln dose", "logConc", "LogDose", "对数浓度", "log浓度", "剂量（log10）"])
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


@pytest.mark.parametrize(("name", "doses"), [("LNCaP dose (nM)", DOSES), ("catalog conc", DOSES), ("Analog conc (nM)", DOSES), ("dose (log scale)", DOSES), ("dose", DOSES)])
def test_a_name_that_only_contains_the_letters_is_a_plain_dose(name, doses):
    assert drawn(wide("viability", dose=name, doses=doses))[1][0]["trusted"]


def test_the_plain_dose_is_taken_when_both_are_there():
    df = wide("viability", dose="dose")
    df.insert(0, "log dose", np.log10(DOSES))
    spec, curves, _notes = drawn(df)
    assert spec["x"] == "dose" and spec["y"] == ["viability"]
    assert curves[0]["ec50"] == pytest.approx(3.0, rel=0.05)
