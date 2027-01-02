"""What survival, dose-response and forest plots must never do: pick the wrong column, misread a coding,
print a number that says something else than the data, or cover the curves."""

from __future__ import annotations

import itertools
import json
import re
import time

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from figwright import biostats, offline, plot
from figwright.plotting import bio as plot_bio
from figwright.plotting.effect_columns import curve_names
from figwright.plotting.forest import ratio_ticks
from figwright.plotting.forest_columns import is_ratio
from test_plot_bio import dose_table, forest_table, survival_table, texts

SINGLE = {"width": 85 / 25.4, "height": 64 / 25.4, "font_size": 8, "line_width": 1.2, "marker_size": 3}


@pytest.fixture
def draw(monkeypatch):
    """Draw a chart and keep its axes: ``ax, info = draw(table, kind, **spec)``."""
    kept = {}
    real = plot_bio.draw
    monkeypatch.setattr(plot_bio, "draw", lambda ax, *rest: (kept.update(ax=ax), real(ax, *rest)))

    def run(table, kind, theme=None, **spec):
        _, info = plot.render_plot(table, {"kind": kind, **spec}, theme, "png", dpi=60)
        return kept["ax"], info

    return run


def notes(info: dict) -> str:
    return " | ".join(info.get("notes") or [])


def patients(n=60, **columns):
    rng = np.random.default_rng(1)
    return pd.DataFrame({name: make(rng, n) for name, make in columns.items()})


def ages(rng, n):
    return rng.integers(30, 80, n)


def follow_up(rng, n):
    return rng.exponential(20, n).round(1) + 0.1


def codes(*values):
    return lambda rng, n: rng.choice(values, n)


# ------------------------------------------------------------- which column is which
def test_a_named_event_column_is_never_exchanged_for_another():
    table = patients(id=lambda rng, n: range(n), time=follow_up, status=codes(0, 1, 2), trt=codes(1, 2), sex=codes("m", "f"))
    with pytest.raises(plot.PlotError, match=r"'status' holds these values: 0, 1, 2\. Choose the one"):
        plot.render_plot(table, {"kind": "survival", "x": "time", "y": ["status"], "group": "sex"})
    with pytest.raises(plot.PlotError, match="'status' looks like the event column"):
        plot.render_plot(table, {"kind": "survival"})
    _, info = plot.render_plot(table, {"kind": "survival", "x": "time", "y": ["status"], "event_value": "2"})
    assert info["spec"]["y"] == ["status"] and sum(g["events"] for g in info["analysis"]["groups"]) == (table["status"] == 2).sum()
    assert "2 is the event and every other value counts as censored: 0, 1" in notes(info)


@pytest.mark.parametrize(("columns", "found"), [
    ({"age_years": ages, "smoking_status": codes("yes", "no"), "time": follow_up, "death": codes(0, 1)}, ("time", "death")),
    ({"年龄（岁）": ages, "性别": codes("男", "女"), "分组": codes("对照", "治疗"), "生存时间（月）": follow_up, "生存状态": codes("死亡", "存活")}, ("生存时间（月）", "生存状态", "分组")),
    ({"Age": ages, "Sex": codes("M", "F"), "OS_months": follow_up, "group": codes(0, 1), "OS_status": codes(0, 1)}, ("OS_months", "OS_status", "group")),
    ({"pack_years": ages, "PFS": follow_up, "OS": follow_up, "OS_event": codes(0, 1)}, ("OS", "OS_event")),
    ({"diagnosis_year": ages, "DFS.time": follow_up, "recurrence": codes("yes", "no"), "family_history": codes("yes", "no")}, ("DFS.time", "recurrence")),
])
def test_survival_columns_are_matched_by_what_they_are(columns, found):
    _, info = plot.render_plot(patients(**columns), {"kind": "survival"})
    spec = info["spec"]
    assert (spec["x"], *spec["y"], spec["group"])[:len(found)] == found
    assert f"time = '{found[0]}', event = '{found[1]}'" in notes(info)


@pytest.mark.parametrize("columns", [{"age": ages, "death": codes(0, 1)}, {"entry_date": codes("2020-01-02", "2021-03-04"), "death": codes(0, 1)}, {"time": follow_up, "male": codes(0, 1)}])
def test_survival_does_not_make_do_with_a_column_that_is_something_else(columns):
    with pytest.raises(plot.PlotError, match="A survival plot needs"):
        plot.render_plot(patients(**columns), {"kind": "survival"})


def test_a_time_column_with_text_in_it_is_named_with_the_cell():
    table = survival_table().astype({"weeks": object})
    table.loc[3, "weeks"] = ">36"
    with pytest.raises(plot.PlotError, match=r"'weeks' cannot be used as the follow-up time: 1 of its cells are not plain numbers, for example '>36'"):
        plot.render_plot(table, {"kind": "survival"})


def test_a_matched_column_is_open_again_and_a_chosen_one_is_not():
    table = survival_table(ward=["x", "y", "z"] * 14)
    spec = plot.normalize_spec({"kind": "survival"}, table)
    assert spec["guessed"] == {"x": "weeks", "y": ["relapse"], "group": "arm"}
    assert plot.normalize_spec(json.loads(json.dumps(spec)), table) == spec
    changed = plot.normalize_spec({**spec, "group": "ward"}, table)
    assert changed["group"] == "ward" and "group" not in changed["guessed"]
    assert plot.normalize_spec({**spec, "group": None}, table)["group"] is None


# --------------------------------------------------------------- the coding of events
def test_a_filter_cannot_change_what_an_event_is():
    table = pd.DataFrame({"time": range(5, 13), "status": [1, 1, 1, 1, 2, 2, 1, 2], "arm": list("AAAABBBB")})
    _, info = plot.render_plot(table, {"kind": "survival", "x": "time", "y": ["status"], "group": "arm", "filters": [{"column": "arm", "op": "in", "values": ["A"]}]})
    assert [(g["events"], g["n"]) for g in info["analysis"]["groups"]] == [(0, 4)]
    assert "2 was read as the event" in notes(info)


@pytest.mark.parametrize("named", [{}, {"y": ["statuss"]}, {"y": ["censored"]}])
@pytest.mark.parametrize("value", [0, 0.0, "0", "0.0", False])
def test_a_chosen_event_value_counts_even_when_the_column_was_found(named, value):
    table = survival_table()
    table["censored"] = 1 - table.pop("relapse")
    _, info = plot.render_plot(table, {"kind": "survival", "event_value": value, **named})
    assert info["spec"]["event_value"] == "0" and info["analysis"]["logrank"]["chi2"] == pytest.approx(16.793, abs=1e-3)


def test_a_chosen_event_value_that_is_not_there_is_an_error():
    with pytest.raises(plot.PlotError, match=r"'relapsed x+\.\.\.' does not occur in the event column 'relapse'"):
        plot.render_plot(survival_table(), {"kind": "survival", "event_value": "relapsed " + "x" * 500})


@pytest.mark.parametrize(("event", "censored"), [("已故", "健在"), ("病故", "带瘤生存"), ("去世", "在世"), ("1:DECEASED", "0:LIVING"), ("复发", "无事件")])
def test_more_words_for_an_event_are_known_and_reported(event, censored):
    table = survival_table()
    table["生存状态"] = [event if v else censored for v in table.pop("relapse")]
    table.loc[41, "生存状态"] = "失访"
    _, info = plot.render_plot(table, {"kind": "survival"})
    assert f"in '生存状态', {event} was read as the event and {censored}, 失访 as censored" in notes(info)
    assert info["spec"]["coding"] == {"event": [event], "censored": [censored, "失访"]}


@pytest.mark.parametrize("name", ["alive", "是否存活", "censored"])
def test_yes_in_a_column_of_survivors_is_not_an_event(name):
    table = survival_table()
    table[name] = ["no" if v else "yes" for v in table.pop("relapse")]
    _, info = plot.render_plot(table, {"kind": "survival"})
    assert info["analysis"]["logrank"]["chi2"] == pytest.approx(16.793, abs=1e-3) and "no was read as the event" in notes(info)


def test_an_empty_status_is_not_a_state():
    table = survival_table()
    table["status"] = ["dead" if v else "alive" for v in table.pop("relapse")]
    table.loc[[0, 1], "status"] = ["NA", "n/a"]
    _, info = plot.render_plot(table, {"kind": "survival"})
    assert sum(g["n"] for g in info["analysis"]["groups"]) == 40 and "2 row(s) without" in notes(info)


# --------------------------------------------------------------------- the statistics
def test_the_median_of_a_curve_flat_at_one_half_is_its_middle():
    days = np.array([10, 12, 14, 16, 18, 24, 26, 28, 30, 32])
    assert biostats.kaplan_meier(days, np.ones(10))["median"] == 21  # survfit in R gives 21 as well


def test_a_group_that_left_before_the_first_event_does_not_cancel_the_test():
    a, b, c = (np.arange(5, 15), np.ones(10)), (np.arange(12, 22), np.ones(10)), (np.array([1, 2]), np.zeros(2))
    two, three = biostats.logrank([a, b]), biostats.logrank([a, b, c])
    assert three["left_out"] == [2] and (three["chi2"], three["df"]) == pytest.approx((two["chi2"], 1))
    table = pd.DataFrame({"time": np.concatenate([a[0], b[0], c[0]]), "event": np.concatenate([a[1], b[1], c[1]]), "arm": ["A"] * 10 + ["B"] * 10 + ["C"] * 2})
    _, info = plot.render_plot(table, {"kind": "survival"})
    assert "nobody in it was still followed at the first event: 'C'" in notes(info)


def test_a_large_table_is_quick_and_agrees_with_scipy():
    rng = np.random.default_rng(5)
    groups = [(rng.integers(1, 3000, 100_000).astype(float), rng.random(100_000) < 0.4) for _ in range(2)]
    start = time.perf_counter()
    test, ratio, km = biostats.logrank(groups), biostats.hazard_ratio(*groups), biostats.kaplan_meier(*groups[0])
    assert time.perf_counter() - start < 3
    sample = [stats.CensoredData.right_censored(t, ~e) for t, e in groups]
    assert test["chi2"] == pytest.approx(stats.logrank(*sample).statistic ** 2, rel=1e-6) and 0.9 < ratio["hr"] < 1.1
    published = stats.ecdf(sample[0]).sf
    assert np.allclose(km["survival"], published.evaluate(km["time"]))


def test_one_huge_study_does_not_break_pooling():
    pooled = biostats.pool_random([1e-5, 1e5], [2.5e-4, 2.5e7])
    assert pooled["effect"] == pytest.approx(1e-5) and pooled["tau2"] == 0


def test_an_ec50_beyond_the_doses_is_hardly_ever_printed():
    rng, printed = np.random.default_rng(11), 0
    dose = np.repeat([0.1, 0.3, 1, 3, 10, 30], 3)
    for _ in range(30):
        fit = biostats.fit_logistic4(dose, 100 / (1 + 60 / dose) + rng.normal(0, 4, dose.size))
        printed += bool(fit and fit["determined"] and fit["inside"])
    assert printed <= 1


@pytest.mark.parametrize(("rows", "ratio", "places"), [
    ([(0.411, 0.134, 1.257), (1.012, 0.895, 1.145)], True, 2), ([(1.0021, 1.0009, 1.0033)], True, 4), ([(0.0004, -0.0012, 0.002)], False, 4),
    ([(12100, 9000, 15200)], False, 0), ([(0.05, 0.002, 1.2)], True, 3), ([(-0.03, -0.05, -0.01)], False, 2),
])
def test_an_interval_never_reads_like_its_estimate(rows, ratio, places):
    assert biostats.decimals(*zip(*rows, strict=True), ratio=ratio) == places


def test_numbers_are_written_with_the_same_precision():
    assert [biostats.number(v, zeros=True) for v in (0.4, 3.05795, 9.996, 3e-9, 4500000)] == ["0.400", "3.06", "10.0", "3.00×10⁻⁹", "4.50×10⁶"]
    assert biostats.fixed(-0.0004, 2) == "0.00"


# ----------------------------------------------------------------- survival, the picture
def test_the_band_reaches_the_last_event_and_captions_name_only_what_is_drawn(draw):
    ax, info = draw(survival_table(), "survival")
    ends = [band.get_paths()[0].vertices[:, 0].max() for band in ax.collections]
    assert ends == [23, 35] and "bands" in plot.caption(info) and "tick marks" in plot.caption(info)
    _, info = draw(pd.DataFrame({"time": [3, 5, 8], "event": [0, 0, 0]}), "survival")
    assert "bands" not in plot.caption(info)
    _, info = draw(pd.DataFrame({"time": [3, 5, 8, 9], "event": [1, 1, 1, 1]}), "survival")
    assert "censored" not in plot.caption(info) and "删失" not in plot.caption(info, "zh")


def _covers(ax, box) -> bool:
    """Whether a box touches a line or point drawn from the data."""
    from matplotlib.transforms import Bbox

    box = Bbox.from_extents(box.x0 + 1, box.y0 + 1, box.x1 - 1, box.y1 - 1)
    lines = [line for line in ax.lines if line.get_transform().contains_branch(ax.transData) and len(line.get_xdata())]
    paths = [line.get_transform().transform_path(line.get_path()) for line in lines]
    dots = [ax.transData.transform(c.get_offsets()) for c in ax.collections if len(c.get_offsets()) and c.get_offsets().any()]
    return any(p.intersects_bbox(box, filled=False) for p in paths) or any(box.contains(*xy) for group in dots for xy in group)


def arms(k: int, scale: float, names=None):
    rng = np.random.default_rng(k)
    rows = [{"time": round(float(t), 1) + 0.1, "event": int(rng.random() < 0.7), "arm": names[i] if names else f"Arm {i + 1}"} for i in range(k) for t in rng.exponential(scale * (1 + i / 3), 30)]
    return pd.DataFrame(rows)


def doses(names, x="Dose (µM)"):
    rng = np.random.default_rng(2)
    return pd.DataFrame([{x: d, "Viability (%)": 5 + 95 / (1 + d / (0.4 * 6**i)) + rng.normal(0, 3), "Compound": name}
                         for i, name in enumerate(names) for d in (0, 0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100) for _ in range(3)])


@pytest.mark.parametrize("size", [{}, SINGLE])
@pytest.mark.parametrize(("kind", "table"), [
    ("survival", arms(2, 20)), ("survival", arms(2, 400)), ("survival", arms(4, 20)), ("survival", survival_table()),
    ("dose", doses(["Erlotinib", "Gefitinib"])), ("dose", doses(["Compound 12b hydrochloride salt", "Compound 12c hydrochloride salt", "Vehicle"])),
])
def test_words_do_not_cover_the_data_or_leave_the_picture(draw, kind, table, size):
    ax, _ = draw(table, kind, **size)
    fig = ax.figure
    renderer = fig.canvas.get_renderer()
    words = [t for t in ax.texts if t.get_text() not in ("", "/")] + ([ax.get_legend()] if ax.get_legend() else [])
    for artist in words:
        box = artist.get_window_extent(renderer)
        assert not _covers(ax, box), artist
        assert box.x0 >= 0 and box.y0 >= 0 and box.x1 <= fig.bbox.width and box.y1 <= fig.bbox.height, artist
    if kind == "dose":
        assert ax.get_legend() and all("IC50" in t.get_text() for t in ax.get_legend().get_texts()[:2])


def test_the_hazard_ratio_says_which_way_it_goes():
    assert "HR 0.21 (95% CI 0.09 to 0.47) | 6-MP vs Placebo" in texts(plot.render_plot(survival_table(), {"kind": "survival"})[0])


def test_mono_curves_differ_in_their_dashes(draw):
    ax, _ = draw(arms(4, 20), "survival", "mono", **SINGLE)
    curves = [line for line in ax.lines if line.get_drawstyle() == "steps-post"]
    assert len({line.get_linestyle() for line in curves}) == 4
    samples = [line for line in ax.lines if not line.get_clip_on()]  # beside the names in the table under the axis
    assert ax.get_legend() or [line.get_linestyle() for line in samples] == [line.get_linestyle() for line in curves]
    ax, _ = draw(doses(["A", "B"]), "dose", "mono")
    assert len({line.get_linestyle() for line in ax.lines if len(line.get_xdata()) > 100}) == 2


def test_long_names_are_shortened_in_the_middle_and_stay_different(draw):
    names = ["Pembrolizumab plus platinum-based chemotherapy, arm A", "Pembrolizumab plus platinum-based chemotherapy, arm B"]
    ax, info = draw(arms(2, 20, names), "survival", **SINGLE)
    short = {t.get_text() for t in ax.texts if "…" in t.get_text() and " vs " not in t.get_text()}
    assert len(short) == 2 and all(s.startswith("Pem") for s in short) and [g["name"] for g in info["analysis"]["groups"]] == names


def test_more_arms_than_fit_are_reported_when_the_column_was_found():
    _, info = plot.render_plot(arms(9, 20), {"kind": "survival"})
    assert info["spec"]["group"] is None and "'arm' has more than the 8 groups" in notes(info)


def test_a_chart_too_low_for_its_arms_says_so(draw):
    _, info = draw(arms(8, 20), "survival", **SINGLE)
    assert re.search(r"the plot area is only \d+ mm high", notes(info))


# ----------------------------------------------------------------------- dose-response
@pytest.mark.parametrize("levels", [(3e-9, 1e-8, 3e-8), (1e-9, 1e-8, 1e-7, 1e-6), (2e6, 6e6, 1.8e7, 5.4e7), (0.94, 1.88, 3.75, 7.5, 15, 30), (1.23457, 3.7037, 11.1111, 33.3333, 100), (1500.5, 15625, 100000)])
def test_a_dose_label_says_the_dose_it_stands_at(draw, levels):
    ax, _ = draw(pd.DataFrame({"dose": levels * 2, "response": range(2 * len(levels))}), "dose")
    for at, label in zip(ax.get_xticks(), ax.get_xticklabels(), strict=True):
        m = re.fullmatch(r"\$(?:(.+)\\times)?10\^\{(-?\d+)\}\$", label.get_text())
        said = float(m[1] or 1) * 10.0 ** int(m[2]) if m else float(label.get_text())
        assert said == pytest.approx(at, rel=5e-3)


def test_replicates_beside_each_other_belong_to_one_curve():
    long = doses(["CmpdA", "CmpdB"], x="Conc")
    long["at"] = long.groupby(["Conc", "Compound"]).cumcount() + 1
    wide = long.pivot(index="Conc", columns=["Compound", "at"], values="Viability (%)")
    wide.columns = [f"{name}_{i}" for name, i in wide.columns]
    _, from_wide = plot.render_plot(wide.reset_index(), {"kind": "dose"})
    _, from_long = plot.render_plot(long, {"kind": "dose", "x": "Conc", "y": ["Viability (%)"], "group": "Compound"})
    a, b = (sorted((c["name"], c["n"], round(c["ec50"], 6)) for c in info["analysis"]["curves"]) for info in (from_wide, from_long))
    assert a == b and [name for name, _, _ in a] == ["CmpdA", "CmpdB"]


def test_numbered_columns_are_only_replicates_with_a_reason():
    assert curve_names(["A rep 1", "A rep 2"]) == ["A", "A"] and curve_names(["Viability", "Viability_2"]) == ["Viability"] * 2
    assert curve_names(["cmpd_1", "cmpd_2", "cmpd_3"]) == ["cmpd_1", "cmpd_2", "cmpd_3"]


def test_what_a_dose_fit_leaves_out_is_said():
    table = dose_table().assign(root2=1.0, shoot=range(24))
    _, info = plot.render_plot(table.rename(columns={"root": "response A", "shoot": "response B"}), {"kind": "dose"})
    assert "not used: 'response B'" in notes(info)
    means = dose_table().groupby("conc", as_index=False).mean().rename(columns={"root": "mean response"})
    assert "looks like averages" in notes(plot.render_plot(means, {"kind": "dose"})[1])
    holes = dose_table()
    holes.loc[[0, 5], "root"] = None
    assert "2 row(s) without a dose, a response or a compound were left out" in notes(plot.render_plot(holes, {"kind": "dose"})[1])


def test_age_is_not_a_dose():
    with pytest.raises(plot.PlotError, match="A dose-response plot needs"):
        plot.render_plot(patients(age=ages, OS=follow_up, bmi=ages), {"kind": "dose"})


def test_a_linear_dose_axis_shows_the_curve_from_zero(draw):
    ax, _ = draw(dose_table(), "dose", logx=False)
    (curve,) = [line for line in ax.lines if len(line.get_xdata()) > 100]
    assert (curve.get_xdata()[0], curve.get_xdata()[-1]) == (0, 30)


def test_the_unit_and_hidden_replicates_are_in_the_caption():
    svg, info = plot.render_plot(doses(["Erlotinib"]), {"kind": "dose", "points": False})
    assert re.search(r"IC50 0\.\d{3} µM \(0\.\d{3} to 0\.\d{3}\)", texts(svg))
    assert "Points are means." in plot.caption(info) and "各点为均值。" in plot.caption(info, "zh")


# -------------------------------------------------------------------------------- forest
@pytest.mark.parametrize(("name", "ratio"), [("OR", 1), ("aOR", 1), ("adjusted_HR", 1), ("aHR", 1), ("relative_risk", 1), ("OR值", 1), ("相对风险", 1), ("Odds Ratio (95%)", 1), ("log_or", 0), ("lnRR", 0), ("SMD", 0), ("score", 0)])
def test_ratios_are_known_by_name(name, ratio):
    table = forest_table().rename(columns={"OR": name})
    spec = plot.normalize_spec({"kind": "forest"}, table)
    assert is_ratio(name) == bool(ratio) and spec["logx"] is bool(ratio) and spec["y"][0] == name


@pytest.mark.parametrize("names", [("year", "n", "OR", "lci", "uci"), ("year", "follow_up", "HR", "95% CI low", "95% CI high"), ("n", "p_value", "effect", "2.5 %", "97.5 %"), ("年份", "例数", "风险比", "下限", "上限"), ("year", "n", "beta", "ci_l", "ci_u")])
def test_forest_columns_are_not_the_year_or_the_sample_size(names):
    values = forest_table()
    table = pd.DataFrame(dict(zip(("study", *names), (values["study"], [2001, 2004, 2010], [40, 50, 60], values["OR"], values["lower"], values["upper"]), strict=True)))
    assert plot.normalize_spec({"kind": "forest"}, table)["y"] == list(names[2:])


def test_unnamed_limits_are_found_by_their_values_and_mismatches_name_the_columns():
    table = forest_table().rename(columns={"OR": "b1", "lower": "b2", "upper": "b3"})[["study", "b3", "b1", "b2"]]
    assert plot.normalize_spec({"kind": "forest"}, table)["y"] == ["b1", "b2", "b3"]
    with pytest.raises(plot.PlotError, match="read from 'lower' and the limits from 'OR' and 'upper'"):
        plot.render_plot(forest_table(), {"kind": "forest", "y": ["lower", "OR", "upper"]})


def test_small_effects_keep_their_digits_everywhere():
    table = pd.DataFrame({"study": list("AB"), "RR": [1.0021, 1.0013], "lower": [1.0009, 1.0002], "upper": [1.0033, 1.0024]})
    svg, info = plot.render_plot(table, {"kind": "forest", "fit": True})
    pooled = info["analysis"]["pooled"]
    assert "1.0021 [1.0009, 1.0033]" in texts(svg) and info["analysis"]["decimals"] == 4
    assert f"{pooled['effect']:.4f} (95% CI {pooled['low']:.4f}" in plot.caption(info) and "pooled on the log scale" in plot.caption(info)


def test_the_scale_is_questioned_when_the_intervals_say_otherwise():
    table = pd.DataFrame({"study": list("ABC"), "effect": [0.5, 2, 1.5], "lower": [0.2, 0.8, 0.6], "upper": [1.25, 5, 3.75]})
    assert "ratios need a log axis" in notes(plot.render_plot(table, {"kind": "forest"})[1])
    mild = pd.DataFrame({"study": list("ABC"), "effect": [0.5, 2, 1.5], "lower": [0.4, 1.6, 1.2], "upper": [0.625, 2.5, 1.875]})
    assert "turn on the log axis" in notes(plot.render_plot(mild, {"kind": "forest"})[1])
    assert "log axis" not in notes(plot.render_plot(mild, {"kind": "forest", "logx": True})[1])


def test_reference_rows_are_drawn_but_not_pooled():
    table = pd.concat([pd.DataFrame({"study": ["Stage I"], "OR": [1.0], "lower": [1.0], "upper": [1.0]}), forest_table()], ignore_index=True)
    svg, info = plot.render_plot(table, {"kind": "forest", "fit": True})
    alone = plot.render_plot(forest_table(), {"kind": "forest", "fit": True})[1]["analysis"]["pooled"]
    assert "1 (reference)" in texts(svg) and info["analysis"]["k"] == 3 and info["analysis"]["pooled"] == alone
    table.loc[1, ["lower", "upper"]] = 0.5
    with pytest.raises(plot.PlotError, match="The limits of 'A 2001' are equal"):
        plot.render_plot(table, {"kind": "forest"})


def test_a_study_without_a_name_is_called_after_its_row():
    table = forest_table()
    table.loc[1, "study"] = None
    svg, info = plot.render_plot(table, {"kind": "forest"})
    assert "Row 2" in texts(svg) and "1 row(s) without a name in 'study'" in notes(info)


def test_ratio_axes_have_a_few_round_ticks_with_one_among_them():
    for low, high in [(0.07, 6.5), (0.3, 1.2), (0.97, 1.05), (0.9995, 1.004), (0.5, 40), (1e-4, 1e4), (0.8, 1.3), (0.99, 8), (1e-9, 1e9)]:
        ticks = ratio_ticks(low, high)
        assert 3 <= len(ticks) <= 7 and 1 in ticks and ticks == sorted(ticks) and low <= ticks[0] and ticks[-1] <= high, (low, high, ticks)


@pytest.mark.parametrize("fit", [True, False])
@pytest.mark.parametrize("name", ["Trial {}", "International Randomised Multicentre Trial of Something Long {}"])
def test_a_forest_plot_fits_a_journal_column(draw, name, fit):
    rng = np.random.default_rng(4)
    effect, se = rng.normal(-0.3, 0.3, 12), rng.uniform(0.1, 0.5, 12)
    table = pd.DataFrame({"study": [name.format(i) for i in range(12)], "OR": np.exp(effect), "lower": np.exp(effect - 1.96 * se), "upper": np.exp(effect + 1.96 * se)})
    ax, _ = draw(table, "forest", fit=fit, **SINGLE)
    renderer, width = ax.figure.canvas.get_renderer(), ax.figure.bbox.width
    assert ax.get_window_extent().width >= 0.28 * width
    boxes = [t.get_window_extent(renderer) for t in ax.texts]
    assert min(b.x0 for b in boxes) >= 0 and max(b.x1 for b in boxes) <= width and min(t.get_fontsize() for t in ax.texts) >= 5
    assert len({t.get_text() for t in ax.texts if t.get_text().startswith(name[:5])}) == 12
    labels = [t.get_window_extent(renderer) for t in ax.get_xticklabels()]
    assert all(a.x1 < b.x0 for a, b in itertools.pairwise(labels))
    squares = [line.get_markersize() for line in ax.lines if line.get_marker() == "s"]
    assert max(squares) >= 5 > 1.2 == SINGLE["line_width"]


# ------------------------------------------------------------------- words and switches
def test_a_chinese_chart_gets_chinese_words():
    table = survival_table().rename(columns={"weeks": "随访时间（周）", "relapse": "复发", "arm": "分组"})
    shown = texts(plot.render_plot(table, {"kind": "survival"})[0])
    assert "风险人数" in shown and "生存率" in shown and "HR 0.21（95% CI 0.09 至 0.47）" in shown and "Number" not in shown
    assert "Number at risk" in texts(plot.render_plot(table, {"kind": "survival", "xlabel": "Weeks", "ylabel": "Survival"})[0])
    names = {"study": "研究", "OR": "比值比", "lower": "下限", "upper": "上限"}
    shown = texts(plot.render_plot(forest_table().rename(columns=names), {"kind": "forest", "fit": True})[0])
    assert "权重" in shown and "随机效应模型" in shown and "比值比（对数轴）" in shown


@pytest.mark.parametrize("off", [False, 0, "false", "no", "0", "off"])
def test_off_is_off_however_it_is_written(off):
    svg, info = plot.render_plot(survival_table(), {"kind": "survival", "at_risk": off, "stats": off, "error": off})
    assert "Number at risk" not in texts(svg) and info["analysis"]["logrank"] is None and not info["analysis"]["band"]
    assert plot.normalize_spec({"kind": "dose", "fit": off}, dose_table())["fit"] is False


def test_a_switch_that_is_neither_is_an_error():
    assert plot.normalize_spec({"kind": "survival", "at_risk": None}, survival_table())["at_risk"] is True
    with pytest.raises(plot.PlotError, match="'at_risk' must be true or false"):
        plot.normalize_spec({"kind": "survival", "at_risk": "maybe"}, survival_table())


@pytest.mark.parametrize(("sentence", "fit"), [("forest plot without pooling", False), ("forest plot, do not pool", False), ("森林图，不要合并", False), ("森林图，合并效应", True)])
def test_pooling_is_only_drawn_when_it_is_wanted(sentence, fit):
    assert offline.plot_edit(sentence, plot.describe(forest_table()), {"kind": "bar"})["fit"] is fit


@pytest.mark.parametrize(("sentence", "kind"), [("KM曲线", "survival"), ("KM curve", "survival"), ("存活曲线", "survival"), ("剂量-反应曲线", "dose"), ("dose–response curve", "dose"), ("concentration-response curve", "dose"), ("四参数拟合", "dose")])
def test_the_usual_names_of_these_charts_are_known_offline(sentence, kind):
    table = survival_table() if kind == "survival" else dose_table()
    assert offline.plot_edit(sentence, plot.describe(table), {"kind": "bar"})["kind"] == kind
