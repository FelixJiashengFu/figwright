"""Survival, dose-response and forest plots: matching columns, drawing, captions, and saying what is wrong."""

from __future__ import annotations

import json
import re

import pandas as pd
import pytest

from figwright import offline, plot
from figwright.examples import TEMPLATE_FORMS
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
