"""Survival, dose-response and forest plots: matching columns, drawing, captions, and saying what is wrong."""

from __future__ import annotations

import json
import re

import pandas as pd
import pytest

from figwright import offline, plot
from figwright.examples import TEMPLATE_FORMS
from figwright.plotting import start as plot_start
from test_biostats import PLACEBO, RYEGRASS, SIX_MP


def survival_table(**extra):
    rows = [{"weeks": t, "relapse": e, "arm": arm} for arm, (time, event) in (("Placebo", PLACEBO), ("6-MP", SIX_MP)) for t, e in zip(time, event, strict=True)]
    return pd.DataFrame(rows).assign(**extra)


def dose_table():
    return pd.DataFrame([{"conc": d, "root": v} for d, values in RYEGRASS.items() for v in values])


def forest_table():
    return pd.DataFrame({"study": ["A 2001", "B 2004", "C 2010"], "OR": [0.5, 0.8, 0.65], "lower": [0.3, 0.6, 0.4], "upper": [0.8333, 1.0667, 1.05625]})


def texts(svg: bytes) -> str:
    return " | ".join(re.findall(r">([^<>]+)</text>", svg.decode("utf-8")))


# ------------------------------------------------------------------------ survival
def test_survival_finds_its_columns_and_reports_the_published_result():
    svg, info = plot.render_plot(survival_table(patient=range(42)), {"kind": "kaplan-meier"})
    spec = info["spec"]
    assert (spec["kind"], spec["x"], spec["y"], spec["group"], spec["error"]) == ("survival", "weeks", ["relapse"], "arm", "ci95")
    shown = texts(svg)
    assert "Placebo (n = 21)" in shown and "Number at risk" in shown and "HR 0.21 (95% CI 0.09 to 0.47)" in shown
    english, chinese = plot.caption(info), plot.caption(info, "zh")
    assert "χ² = 16.79" in english and "6-MP 23 (95% CI 13 to not reached)" in english
    assert "χ² = 16.79" in chinese and "未达到" in chinese
    json.dumps(info["analysis"], allow_nan=False)


def test_survival_switches_are_respected():
    svg, info = plot.render_plot(survival_table(), {"kind": "survival", "group": None, "at_risk": False, "stats": False, "error": None})
    assert info["spec"]["group"] is None and "Number at risk" not in texts(svg)
    assert info["analysis"]["logrank"] is None and "confidence" not in plot.caption(info)


@pytest.mark.parametrize(("event", "censored"), [("dead", "alive"), ("Yes", "No"), ("死亡", "删失"), (2, 1), (True, False), (1.0, 0.0)])
def test_event_codings_give_the_same_curve(event, censored):
    table = survival_table()
    table["status"] = [event if v else censored for v in table.pop("relapse")]
    _, info = plot.render_plot(table, {"kind": "survival", "x": "weeks", "y": ["status"]})
    assert info["analysis"]["logrank"]["chi2"] == pytest.approx(16.793, abs=1e-3)


def chosen(table: pd.DataFrame) -> tuple:
    spec = plot.normalize_spec({"kind": "survival"}, table)
    return spec["x"], spec["y"][0], spec["group"]


@pytest.mark.parametrize("cause", ["死因", "Reason for death", "Site of relapse group", "Salvage treatment"])
def test_a_column_for_the_dead_only_is_not_the_group(cause):
    table = survival_table()
    table[cause] = ["ab"[i % 2] if dead else None for i, dead in enumerate(table["relapse"])]
    table = table[["weeks", "relapse", cause, "arm"]]
    assert chosen(table) == ("weeks", "relapse", "arm")
    assert chosen(table.drop(columns="arm").assign(sex=["F", "M"] * 21)) == ("weeks", "relapse", "sex")
    assert plot.normalize_spec({"kind": "survival", "group": cause}, table)["group"] == cause, "unless somebody chooses it"


def test_a_group_that_only_the_events_have_is_mentioned():
    table = survival_table()
    table["arm"] = table["arm"].where(table["relapse"] == 1)
    _, info = plot.render_plot(table, {"kind": "survival"})
    assert info["spec"]["group"] is None and [g["n"] for g in info["analysis"]["groups"]] == [42]
    assert "'arm' is empty for (nearly) all censored rows, so all rows were drawn as one curve; if its cells were merged" in " | ".join(info["notes"])


@pytest.mark.parametrize("name", ["diag.time", "diag_time", "DiagTime", "dx_time"])
def test_the_time_since_the_diagnosis_is_not_the_follow_up(name):
    table = survival_table()[["relapse", "arm", "weeks"]]
    table.insert(0, name, range(1, 43))
    assert chosen(table.rename(columns={"weeks": "stime"})) == ("stime", "relapse", "arm")
    assert chosen(table.rename(columns={"weeks": "Months from diagnosis"})) == ("Months from diagnosis", "relapse", "arm")


@pytest.mark.parametrize("name", [
    "Overall survival from initial diagnosis (months)", "OS since first diagnosis (months)", "Time from initial diagnosis (months)", "Survival from the diagnosis (months)", "Survival post-diagnosis (months)", "Diagnosis-to-death interval (days)",
    "Time between diagnosis and death (days)", "OS_dx", "DxToDeath_days", "Time_from_initial_dx", "确诊后生存时间（月）", "确诊至死亡时间（天）", "诊断后随访时间",
])
def test_a_time_that_runs_from_the_diagnosis_is_the_follow_up(name):
    table = survival_table().rename(columns={"weeks": name, "relapse": "Death"})
    assert chosen(table) == (name, "Death", "arm")
    if "OS" in name or "survival" in name.lower():
        table.insert(0, "PFS (months)", (table[name] / 2 + 0.1).round(1))
        assert chosen(table) == (name, "Death", "arm"), "and not the time of another end point"
        assert plot_start.start(table) == {"kind": "survival", "columns": [name, "Death", "arm"]}


@pytest.mark.parametrize("name", ["Time to diagnosis (months)", "Time from first symptom to diagnosis (months)", "Diagnosis time", "Interval diagnosis-treatment (months)", "诊断时间（月）", "确诊时间"])
def test_a_time_that_ends_with_the_diagnosis_is_not(name):
    table = survival_table()[["relapse", "arm", "weeks"]].rename(columns={"weeks": name})
    with pytest.raises(plot.PlotError, match="No numeric column is named like a follow-up time"):
        chosen(table)


def test_one_animal_without_a_group_does_not_hide_the_groups():
    table = pd.DataFrame({"Mouse": range(1, 13), "Group": ["Vehicle"] * 6 + ["Drug"] * 5 + [None], "Day": [10, 12, 14, 15, 17, 20, 21, 24, 26, 30, 33, 40], "Death": [1] * 11 + [0]})
    assert plot_start.start(table) == {"kind": "survival", "columns": ["Day", "Death", "Group"]}
    _, info = plot.render_plot(table, {"kind": "survival"})
    assert [g["median"] for g in info["analysis"]["groups"]] == [14.5, 26] and "1 row(s) without a time, an event status or a group were left out" in info["notes"]


def test_an_arm_in_numbers_has_several_patients_in_each():
    table = survival_table()
    assert chosen(table.assign(arm=[1] * 21 + [2] * 21))[2] == "arm"
    few = table.iloc[:9].assign(arm=[1.2, 3.4, 1.2, 2.2, 5.1, 4.4, 3.4, 2.0, 1.9]).rename(columns={"arm": "drug"})
    assert chosen(few)[2] is None, "levels of a drug that were measured"


def test_the_event_value_can_be_chosen():
    table = survival_table()
    table["censored"] = 1 - table.pop("relapse")
    _, plain = plot.render_plot(table, {"kind": "survival"})
    assert any("choose 0 as the event value" in n for n in plain["notes"])
    _, chosen = plot.render_plot(table, {"kind": "survival", "y": ["censored"], "event_value": 0})
    assert chosen["analysis"]["logrank"]["chi2"] == pytest.approx(16.793, abs=1e-3)
    with pytest.raises(plot.PlotError, match="does not occur"):
        plot.render_plot(table, {"kind": "survival", "y": ["censored"], "event_value": "7"})


def test_survival_refuses_tables_it_would_misread():
    with pytest.raises(plot.PlotError, match="zero or more"):
        plot.render_plot(survival_table(weeks=-1.0), {"kind": "survival", "x": "weeks"})
    with pytest.raises(plot.PlotError, match="event column"):
        plot.render_plot(pd.DataFrame({"a": [1.5, 2.5], "b": [3.5, 4.5]}), {"kind": "survival"})


def test_survival_copes_without_events_or_censoring():
    table = pd.DataFrame({"time": [3, 5, 8, 9], "event": [0, 0, 1, 1], "arm": ["a", "a", "b", "b"]})
    _, info = plot.render_plot(table, {"kind": "survival", "group": "arm"})
    assert info["analysis"]["hr"] is None and info["analysis"]["groups"][0]["median"] is None


# ------------------------------------------------------------------- dose-response
def test_dose_response_marks_the_published_ic50_and_places_the_zero_dose():
    svg, info = plot.render_plot(dose_table(), {"kind": "dose", "error": "sem"})
    (curve,) = info["analysis"]["curves"]
    assert curve["word"] == "IC50" and curve["ec50"] == pytest.approx(3.05795, abs=1e-3) and curve["trusted"]
    shown = texts(svg)
    assert "IC50 3.06 (2.69 to 3.47)" in shown and shown.startswith("0 | 0.94")
    assert "Hill slope -2.98" in plot.caption(info) and "四参数" in plot.caption(info, "zh")


def test_an_undetermined_ec50_is_not_printed():
    table = pd.DataFrame({"dose": [1, 1, 3, 3, 10, 10, 30, 30], "response": [1, 1.2, 2.1, 1.9, 4.2, 3.9, 9.6, 10.4]})
    svg, info = plot.render_plot(table, {"kind": "dose"})
    assert not any(c["trusted"] for c in info["analysis"]["curves"]) and "EC50" not in texts(svg)
    assert any("EC50" in n or "no curve" in n for n in info["notes"])
    json.dumps(info["analysis"], allow_nan=False)


def test_dose_response_needs_real_doses():
    with pytest.raises(plot.PlotError, match="Log-transformed"):
        plot.render_plot(pd.DataFrame({"dose": [-2, -1, 0, 1, 2], "y": [1, 2, 3, 4, 5]}), {"kind": "dose"})


def test_rows_below_a_merged_compound_are_named_as_the_reason():
    doses, falling = [0, 1, 10, 100, 1000, 10000], [100, 97, 80, 45, 12, 4]
    table = pd.DataFrame({"Compound": ["Gefitinib", *[None] * 5, "Erlotinib", *[None] * 5], "Dose (nM)": doses * 2, "Viability (%)": falling * 2})
    with pytest.raises(plot.PlotError, match=re.escape("at least one dose above zero, but the 10 row(s) with such a dose and a response have no entry in 'Compound'; if its cells were merged over several rows, write the entry in each row.")):
        plot.render_plot(table, {"kind": "dose"})
    _, info = plot.render_plot(table[table["Dose (nM)"] > 0].assign(Compound=["Gefitinib", *[None] * 4, "Erlotinib", *[None] * 4]), {"kind": "dose"})
    assert any(n.startswith("most rows have no entry in 'Compound'; if its cells were merged") for n in info["notes"])
    with pytest.raises(plot.PlotError, match=re.escape("a response beside the doses above zero, and none of these 10 row(s) has one")):
        plot.render_plot(table.assign(Compound="Gefitinib", **{"Viability (%)": [100, *[None] * 5] * 2}), {"kind": "dose", "x": "Dose (nM)", "y": ["Viability (%)"]})
    with pytest.raises(plot.PlotError, match=r"needs at least one dose above zero\.$"):
        plot.render_plot(table.assign(Compound="Gefitinib", **{"Dose (nM)": 0}), {"kind": "dose", "x": "Dose (nM)", "y": ["Viability (%)"]})


# -------------------------------------------------------------------------- forest
def test_forest_plot_reads_ratios_and_pools_only_on_request():
    svg, info = plot.render_plot(forest_table(), {"kind": "forest"})
    assert info["spec"]["y"] == ["OR", "lower", "upper"] and info["spec"]["logx"] is True
    assert info["analysis"]["pooled"] is None and "Random-effects" not in texts(svg)
    svg, info = plot.render_plot(forest_table(), {"kind": "forest", "fit": True})
    assert "Random-effects model" in texts(svg) and 0.5 < info["analysis"]["pooled"]["effect"] < 0.8
    assert "DerSimonian" in plot.caption(info)


def test_forest_plot_refuses_swapped_columns():
    with pytest.raises(plot.PlotError, match="not inside its own limits"):
        plot.render_plot(forest_table(), {"kind": "forest", "y": ["lower", "OR", "upper"]})
    with pytest.raises(plot.PlotError, match="above zero"):
        plot.render_plot(forest_table().assign(lower=-0.1), {"kind": "forest"})


def test_forest_plot_groups_studies_and_warns_about_the_wrong_scale():
    table = forest_table().assign(region=["EU", "US", "EU"])
    svg, _ = plot.render_plot(table, {"kind": "forest", "group": "region"})
    assert re.search(r"EU \| .*A 2001.*C 2010.*US \| .*B 2004", texts(svg).replace("\u00a0", " "))
    wide = pd.DataFrame({"study": ["A", "B"], "OR": [1, 2], "lower": [0.1, 0.2], "upper": [10, 20]})
    _, info = plot.render_plot(wide, {"kind": "forest", "logx": False})
    assert any("lopsided" in n for n in info["notes"])


# ------------------------------------------------------------------------- shared
@pytest.mark.parametrize("kind", ["survival", "dose", "forest"])
@pytest.mark.parametrize("theme", ["mono", "midnight", None])
def test_every_theme_and_format_draws(kind, theme):
    table = {"survival": survival_table, "dose": dose_table, "forest": forest_table}[kind]()
    from figwright.themes import THEMES

    for fmt, magic in (("svg", b"<?xml"), ("png", b"\x89PNG"), ("pdf", b"%PDF")):
        data, _ = plot.render_plot(table, {"kind": kind, "fit": True}, theme if theme in THEMES else None, fmt, dpi=60)
        assert data.startswith(magic)


@pytest.mark.parametrize("kind", ["survival", "dose", "forest"])
def test_a_returned_spec_draws_the_same_chart_again(kind):
    table = {"survival": survival_table, "dose": dose_table, "forest": forest_table}[kind]()
    first, info = plot.render_plot(table, {"kind": kind, "fit": True})
    second, _ = plot.render_plot(table, info["spec"])
    assert texts(first) == texts(second)


@pytest.mark.parametrize(("sentence", "kind"), [("画生存曲线", "survival"), ("Kaplan-Meier by arm", "survival"), ("fit the IC50", "dose"), ("剂量反应曲线", "dose"), ("make a forest plot", "forest"), ("森林图，合并效应", "forest")])
def test_offline_sentences_choose_the_chart(sentence, kind):
    spec = offline.plot_edit(sentence, plot.describe(survival_table()), {"kind": "bar", "x": "arm", "y": ["weeks"], "fit": False, "stats": False, "palette": "okabe"})
    assert spec["kind"] == kind and spec["palette"] == "okabe"
    assert "x" not in spec and "stats" not in spec  # left for the table to decide


def test_offline_sentences_edit_these_charts():
    current = plot.normalize_spec({"kind": "survival"}, survival_table())
    columns = plot.describe(survival_table())
    assert offline.plot_edit("去掉风险人数表", columns, current)["at_risk"] is False
    assert offline.plot_edit("hide the confidence band", columns, current)["error"] is None
    assert offline.plot_edit("去掉风险人数表", columns, current)["x"] == "weeks"
    back = offline.plot_edit("改成箱线图", columns, current)
    assert back["kind"] == "box" and back["x"] == "arm" and "at_risk" not in back


def test_chart_templates_use_columns_that_exist_and_name_their_source():
    for tpl in (t for t in TEMPLATE_FORMS if t["type"] == "plot"):
        _, info = plot.render_plot(plot.load_table("t.csv", tpl["csv"].encode()), tpl["spec"])
        assert not info["spec"]["unknown"], tpl["id"]
        assert tpl.get("source", "").startswith("https://") or "编的" in tpl["desc"]["zh"], tpl["id"]
