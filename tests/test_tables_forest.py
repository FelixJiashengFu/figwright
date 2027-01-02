"""Forest plots: rows that sum up others, and the confidence level of the limits."""

from __future__ import annotations

import math
import re
from statistics import NormalDist

import numpy as np
import pandas as pd
import pytest

from figwright import biostats, plot
from figwright.plotting.forest_columns import confidence
from figwright.plotting.forest_sums import is_sum

NAMES = ["Smith 2010", "Chen 2012", "Garcia 2013", "Kim 2015", "Novak 2017", "Ali 2019", "Rossi 2021"]
RATIOS, ERRORS = np.array([0.72, 0.95, 0.81, 0.6, 1.05, 0.88, 0.78]), np.array([0.12, 0.2, 0.15, 0.3, 0.18, 0.1, 0.22])


def limits(ratios, errors, level: float = 95):
    z = NormalDist().inv_cdf(0.5 + level / 200)
    return (ratios * np.exp(-z * errors)).round(3), (ratios * np.exp(z * errors)).round(3)


def drawn(names, ratios, errors, level: float = 95, low: str = "Lower 95% CI", high: str = "Upper 95% CI", **more) -> tuple[str, dict, str]:
    lower, upper = limits(np.asarray(ratios), np.asarray(errors), level)
    table = pd.DataFrame({"Study": names, "OR": np.round(ratios, 3), low: lower, high: upper, **more})
    svg, info = plot.render_plot(plot.load_table("t.csv", table.to_csv(index=False).encode()), {"kind": "forest", "fit": True})
    return svg.decode("utf-8"), info, " | ".join(info["notes"])


ALONE = drawn(NAMES, RATIOS, ERRORS)[1]["analysis"]["pooled"]
POOL = biostats.pool_random(np.log(RATIOS), ERRORS)
TOTAL, TOTAL_ERROR = math.exp(POOL["effect"]), POOL["se"]


# ------------------------------------------------------------------ rows that sum up others
@pytest.mark.parametrize("name", [
    "Overall (I-squared = 45.2%, p = 0.070)", "Overall, DL (I2 = 45.2%, p = 0.07)", "Overall, IV (I² = 45.2%, p = 0.070)", "D+L Overall", "I-V Overall", "D+L pooled OR", "RE Model for All Studies",
    "RE Model (Q = 12.1, df = 6, p = 0.06; I² = 50%)", "Common effect model", "Pooled odds ratio", "Combined OR", "Summary OR", "Meta-analysis", "Total (M-H, Random, 95% CI)", "Overall (tau2 = 0.02)",
    "Sub-total", "TOTAL", "All studies", "All patients", "ITT population", "Overall cohort", "总计", "合计(95%CI)", "总体(I²=45%)", "合并OR值", "合并效应量", "随机效应模型(REML)", "所有患者", "总人群", "Meta分析", "总效应量", "荟萃分析",
])
def test_the_names_that_programs_give_to_a_total(name):
    _svg, info, notes = drawn([*NAMES, name], [*RATIOS, 0.9], [*ERRORS, 0.11])
    assert info["analysis"]["pooled"] == ALONE and info["analysis"]["k"] == 7
    assert "not pooled, because the name says that the row sums up others: " in notes


@pytest.mark.parametrize("name", ["Average", "Weighted mean of trials", "Gesamt", "Totaal", "X", "全部研究的结果如下"])
@pytest.mark.parametrize("at", [0, 7])
def test_a_total_is_found_by_its_numbers_whatever_it_is_called(name, at):
    rows = [list(v) for v in (NAMES, RATIOS, ERRORS)]
    for row, value in zip(rows, (name, TOTAL, TOTAL_ERROR), strict=True):
        row.insert(at, value)
    _svg, info, notes = drawn(*rows)
    assert info["analysis"]["pooled"] == ALONE
    assert f"not pooled, because the numbers are the result of pooling other rows: '{name}'" in notes


def test_the_total_of_each_subgroup_is_found_by_its_numbers():
    rows, group = [], []
    for part, (a, b) in {"EU": (0, 3), "US": (3, 7)}.items():
        pool = biostats.pool_random(np.log(RATIOS[a:b]), ERRORS[a:b])
        rows += [*zip(NAMES[a:b], RATIOS[a:b], ERRORS[a:b], strict=True), (f"{part} result", math.exp(pool["effect"]), pool["se"])]
        group += [part] * (b - a + 1)
    names, ratios, errors = zip(*rows, strict=True)
    lower, upper = limits(np.array(ratios), np.array(errors))
    table = pd.DataFrame({"Study": names, "OR": np.round(ratios, 3), "Lower": lower, "Upper": upper, "Region": group})
    info = plot.render_plot(table, {"kind": "forest", "fit": True, "group": "Region"})[1]
    assert info["analysis"]["k"] == 7 and "'EU result', 'US result'" in " | ".join(info["notes"])


@pytest.mark.parametrize("name", ["Overall survival", "Total knee trial", "Pooled plasma", "合计划研究"])
def test_a_name_that_only_begins_like_a_total_is_pooled_with_a_word_of_warning(name):
    _svg, info, notes = drawn([*NAMES, name], [*RATIOS, 1.6], [*ERRORS, 0.2])
    assert info["analysis"]["k"] == 8
    assert f"pooled like any other row, although it may sum up others: '{name}'; if it does, take it out of the table" in notes


def test_a_total_by_another_method_is_pointed_out():
    _svg, info, notes = drawn([*NAMES, "Average"], [*RATIOS, TOTAL * 1.02], [*ERRORS, TOTAL_ERROR * 0.93])
    assert info["analysis"]["k"] == 8 and "it may sum up others: 'Average'" in notes


def test_studies_are_not_taken_for_totals():
    for names in (NAMES, [f"All{c}" for c in "ABCDEFG"], ["Allen", "Overalls Inc.", "Combes", "Summers", "Totaro", "Poole", "Meta"]):
        _svg, info, notes = drawn(names, RATIOS, ERRORS)
        assert info["analysis"]["pooled"] == ALONE and "sum" not in notes.replace("Summers", "")
    assert not is_sum("ALL") and not is_sum("Random House 2010") and not is_sum("")


# ------------------------------------------------------------------------ the confidence level
@pytest.mark.parametrize(("low", "high", "level"), [
    ("90% CI lower", "90% CI upper", 90), ("CI90 low", "CI90 high", 90), ("Lower (99%)", "Upper (99%)", 99), ("90%置信区间下限", "90%置信区间上限", 90), ("L95", "U95", 95), ("LCL", "UCL", 95), ("2.5 %", "97.5 %", 95),
    ("5 %", "95 %", 90), ("0.5%", "99.5%", 99), ("lower_0.95", "upper_0.95", 95), ("lower.0.9", "upper.0.9", 90), ("90% CI lower", "upper", 90), ("Ki67 lower", "Ki67 upper", 95), ("Month 60 lower", "Month 60 upper", 95),
    ("[0.025", "0.975]", 95), ("[0.05", "0.95]", 90), ("0.005", "0.995", 99), ("l-90% CI", "u-90% CI", 90), ("X5..", "X95..", 90), ("Q2.5", "Q97.5", 95), ("[95% conf.", "interval]", 95),
])
def test_the_names_of_the_limits_say_their_level(low, high, level):
    assert confidence(low, high) == level


@pytest.mark.parametrize(("level", "low", "high"), [(90, "90% CI lower", "90% CI upper"), (99, "99% CI lower", "99% CI upper"), (90, "90%CI下限", "90%CI上限")])
def test_limits_of_another_level_are_named_and_pooled_as_what_they_are(level, low, high):
    svg, info, _notes = drawn(NAMES, RATIOS, ERRORS, level, low, high)
    out, z = info["analysis"], NormalDist().inv_cdf(0.5 + level / 200)
    assert out["level"] == level
    assert out["pooled"]["effect"] == pytest.approx(TOTAL, rel=2e-3) and out["pooled"]["i2"] == pytest.approx(POOL["i2"], abs=1.5)
    assert out["pooled"]["low"] == pytest.approx(TOTAL * math.exp(-z * TOTAL_ERROR), rel=5e-3)
    assert f"[{level}% CI]" in svg and "95% CI" not in re.sub(r"<title>.*?</title>", "", svg)
    english, chinese = (str(plot.caption(info, lang)) for lang in ("en", "zh"))
    assert f"lines {level}% CIs" in english and f"({level}% CI " in english and f"横线为 {level}% CI" in chinese and f"（{level}% CI " in chinese
    assert "95%" not in english + chinese


OTHERS = {"Year": [2010, 2012, 2013, 2015, 2017, 2019, 2021], "Weight": [14.0, 15.1, 13.2, 14.4, 14.6, 14.9, 13.8], "SE": ERRORS, "z": np.log(RATIOS) / ERRORS}


@pytest.mark.parametrize(("estimate", "low", "high"), [
    ("Mean", "CI start", "CI end"), ("Effect Estimate", "CI Start", "CI End"), ("HR", "L95", "U95"), ("coef", "[0.025", "0.975]"), ("OR", "0.025", "0.975"), ("OR", "CI from", "CI to"), ("Estimate", "l-95% CI", "u-95% CI"),
    ("Estimate", "Q2.5", "Q97.5"), ("estimate", "X2.5..", "X97.5.."), ("b", "LLCI", "ULCI"), ("RR", "lwr", "upr"), ("Haz. ratio", "[95% conf.", "interval]"), ("OR", "CI_min", "CI_max"),
])
def test_the_usual_headings_of_limits_are_found_among_other_numbers(estimate, low, high):
    lower, upper = limits(RATIOS, ERRORS)
    table = pd.DataFrame({"Subgroup": None, "Study": NAMES, **OTHERS, estimate: RATIOS, low: lower, high: upper})
    info = plot.render_plot(plot.load_table("t.csv", table.to_csv(index=False).encode()), {"kind": "forest"})[1]
    assert (info["spec"]["x"], info["spec"]["y"], info["analysis"]["level"]) == ("Study", [estimate, low, high], 95)


def test_the_names_come_from_the_column_that_tells_the_rows_apart():
    lower, upper = limits(RATIOS, ERRORS)
    numbers = {"OR": RATIOS, "Lower": lower, "Upper": upper}
    for table, name in (({"Subgroup": ["A"] * 4 + ["B"] * 3, "Study": NAMES}, "Study"), ({"Trial": ["ABC-1"] * 7, "Subgroup": NAMES}, "Subgroup"), ({"Study": NAMES, "Subgroup": NAMES}, "Study"),
                        ({"Trial registration": [f"NCT{i}" for i in range(7)], "Study": [NAMES[0], *NAMES[:6]], "Study notes": list("abcdefg")}, "Study"), ({"作者": [NAMES[0], *NAMES[:6]], "研究类型": list("abcdefg")}, "作者"),
                        ({"Study name": [NAMES[0], *NAMES[:6]], "Study notes": list("abcdefg")}, "Study name"), ({"Author": ["Smith"] * 3 + ["Lee"] * 4, "Trial": NAMES}, "Trial")):
        assert plot.normalize_spec({"kind": "forest"}, pd.DataFrame({**table, **numbers}))["x"] == name


def test_limits_of_two_levels_are_not_mixed():
    low90, high90 = limits(RATIOS, ERRORS, 90)
    low95, high95 = limits(RATIOS, ERRORS, 95)
    table = pd.DataFrame({"Study": NAMES, "OR": RATIOS, "90% CI lower": low90, "95% CI lower": low95, "95% CI upper": high95, "90% CI upper": high90})
    info = plot.render_plot(table, {"kind": "forest"})[1]
    assert info["spec"]["y"] == ["OR", "90% CI lower", "90% CI upper"] and info["analysis"]["level"] == 90
    with pytest.raises(plot.PlotError, match="'90% CI lower' and '95% CI upper' name different confidence levels"):
        plot.render_plot(table, {"kind": "forest", "y": ["OR", "90% CI lower", "95% CI upper"]})
