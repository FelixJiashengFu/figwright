"""Which column of a patient table holds the event, and where its follow-up times are."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from figwright import chart_project, plot


def patients(n: int = 60) -> pd.DataFrame:
    rng = np.random.default_rng(3)
    return pd.DataFrame({"time": rng.integers(20, 900, n).astype(float), "event": rng.integers(0, 2, n), "arm": np.where(rng.random(n) < 0.5, "A", "B")})


def drawn(df, **spec):
    svg, info = plot.render_plot(df, {"kind": "survival", **spec})
    return svg.decode("utf-8"), info, " | ".join(info["notes"])


def counts(info) -> dict:
    return {g["name"]: (g["n"], g["events"]) for g in info["analysis"]["groups"]}


TRUTH = counts(drawn(patients())[1])


# ------------------------------------------------------------------------- CDISC tables
def adtte(name: str = "CNSR") -> pd.DataFrame:
    p = patients()
    return pd.DataFrame({"USUBJID": [f"S-{i:03d}" for i in range(len(p))], "TRTP": p["arm"], "AVAL": p["time"], name: 1 - p["event"]})


@pytest.mark.parametrize("name", ["CNSR", "cnsr", "Cnsr"])
@pytest.mark.parametrize("chosen", [False, True])
def test_zero_is_the_event_in_a_cdisc_column(name, chosen):
    _svg, info, notes = drawn(adtte(name), **({"y": [name]} if chosen else {}))
    spec = info["spec"]
    assert (spec["x"], spec["y"], spec["group"]) == ("AVAL", [name], "TRTP")
    assert counts(info) == TRUTH
    assert f"in '{name}', 0 was read as the event and every other number as censored, which is how CDISC defines this column" in notes


def test_every_other_number_in_a_cdisc_column_is_a_kind_of_censoring():
    df = adtte()
    lost = df.index[df["CNSR"] == 1]
    df.loc[lost[::2], "CNSR"] = 2
    df.loc[lost[1::3], "CNSR"] = 3
    assert counts(drawn(df)[1]) == TRUTH


def test_a_cdisc_column_without_an_event_is_asked_about():
    df = adtte()
    df["CNSR"] += 1
    with pytest.raises(plot.PlotError, match="holds these values: 1, 2"):
        drawn(df)


def test_the_opposite_coding_can_be_chosen():
    df = adtte().assign(CNSR=patients()["event"])
    assert counts(drawn(df, y=["CNSR"], event_value="1")[1]) == TRUTH


@pytest.mark.parametrize("name", ["cnsr_flag", "censor", "Censored", "CNSRFL", "删失"])
def test_other_names_for_censoring_come_with_a_warning(name):
    _svg, _info, notes = drawn(adtte(name).rename(columns={"AVAL": "time"}), y=[name])
    assert f"in '{name}', 1 was read as the event; if 1 means censored there, choose 0 as the event value" in notes


def test_several_end_points_in_one_table_are_pointed_out():
    df = pd.concat([adtte().assign(PARAMCD="OS"), adtte().assign(PARAMCD="PFS")], ignore_index=True)
    assert "'PARAMCD' holds 2 end points, and the rows of all of them were drawn together" in drawn(df)[2]
    _svg, info, notes = drawn(df, filters=[{"column": "PARAMCD", "op": "in", "values": ["OS"]}])
    assert counts(info) == TRUTH and "end points" not in notes


# ---------------------------------------------------------------- times in two columns
def registry(empty=np.nan, dead: str = "days_to_death", alive: str = "days_to_last_follow_up") -> pd.DataFrame:
    p = patients()
    died = p["event"] == 1
    return pd.DataFrame({
        "case_id": [f"TCGA-{i:04d}" for i in range(len(p))], "vital_status": np.where(died, "Dead", "Alive"),
        dead: p["time"].where(died, empty), alive: p["time"].where(~died, empty), "gender": np.where(p["arm"] == "A", "male", "female"),
    })


def in_words(info) -> dict:
    return {{"male": "A", "female": "B"}[name]: numbers for name, numbers in counts(info).items()}


@pytest.mark.parametrize("spec", [{}, {"x": "days_to_death"}, {"x": "days_to_last_follow_up"}, {"x": "days_to_last_follow_up", "y": ["vital_status"], "group": "gender"}])
def test_the_dead_and_the_living_keep_their_times(spec):
    svg, info, notes = drawn(registry(), **spec)
    assert in_words(info) == TRUTH
    assert "the time was put together from two columns: 'days_to_death' for the rows with the event and 'days_to_last_follow_up' for the censored ones" in notes
    assert "left out" not in notes
    assert ">Time (days)<" in svg


def test_the_axis_of_a_combined_time_is_named_in_the_language_of_the_chart():
    df = registry(dead="死亡时间（天）", alive="末次随访时间（天）")
    svg, info, _notes = drawn(df, lang="zh", title="生存曲线")
    assert in_words(info) == TRUTH
    assert "时间（天）" in svg and "末次随访时间" not in svg


def test_empty_cells_of_the_gdc_are_empty():
    data = registry("'--").to_csv(index=False).encode()
    df = plot.load_table("clinical.csv", data)
    assert plot.is_number(df["days_to_death"])
    assert in_words(drawn(df)[1]) == TRUTH


def test_a_combined_time_survives_a_project_and_a_filter():
    df = registry()
    spec = plot.normalize_spec({"kind": "survival"}, df)
    assert spec["time_rest"] == "days_to_death"
    assert plot.normalize_spec(spec, df) == spec
    table, project = chart_project.loads(chart_project.dumps(plot.table_csv(df), spec))
    assert project["spec"] == spec and in_words(drawn(table, **project["spec"])[1]) == TRUTH
    _svg, info, notes = drawn(df, filters=[{"column": "vital_status", "op": "in", "values": ["Dead"]}])
    assert info["analysis"]["groups"][0]["events"] == info["analysis"]["groups"][0]["n"]
    assert "'days_to_death' for the rows with the event and 'days_to_last_follow_up' for the censored ones" in notes


def test_one_complete_time_is_left_alone():
    df = patients()
    spec = plot.normalize_spec({"kind": "survival"}, df)
    assert spec["x"] == "time" and spec["time_rest"] is None


@pytest.mark.parametrize(("dead", "hint"), [
    ("months_to_death", "; 'months_to_death' holds times for them: put all times in one column, in the same unit"),
    ("days_to_recurrence", ""),  # the status column records deaths, so these are no times for it
])
def test_times_that_do_not_belong_together_are_not_joined(dead, hint):
    _svg, info, notes = drawn(registry(dead=dead), x="days_to_last_follow_up")
    assert info["spec"]["time_rest"] is None
    lost = int(patients()["event"].sum())
    assert f"all {lost} row(s) without a time had the event, so the survival shown is too high{hint} | " in notes


def test_a_row_with_both_times_stops_the_joining():
    df = registry()
    df.loc[df.index[df["vital_status"] == "Dead"][0], "days_to_last_follow_up"] = 11.0
    _svg, info, notes = drawn(df, x="days_to_last_follow_up")
    assert info["spec"]["time_rest"] is None
    assert "row(s) without a time had the event, so the survival shown is too high; 'days_to_death' holds times for them" in notes


def test_a_relapse_among_the_living_is_not_their_follow_up():
    """days_to_recurrence is filled in for a few of the living only, so it could pass for their half of the time."""
    df = registry().rename(columns={"days_to_last_follow_up": "days_to_recurrence"})
    _svg, info, notes = drawn(df, x="days_to_death")
    assert info["spec"]["time_rest"] is None
    assert "are censored, so the survival shown is too low" in notes


def test_missing_times_of_the_censored_are_named_without_a_second_column():
    df = patients()
    df.loc[df["event"] == 0, "time"] = np.nan
    assert "are censored, so the survival shown is too low" in drawn(df)[2]
    df = patients()
    df.loc[[0, 1, 2], "time"] = np.nan  # a few of both kinds: the plain count is enough
    df.loc[[0, 1, 2], "event"] = [0, 1, 1]
    notes = drawn(df)[2]
    assert "3 row(s) without a time, an event status or a group were left out" in notes and "survival shown" not in notes


def test_a_time_of_death_beside_a_full_follow_up_is_pointed_out():
    df = registry()
    df["days_to_last_follow_up"] = df["days_to_last_follow_up"].fillna(df["days_to_death"] - 7)
    _svg, info, notes = drawn(df, x="days_to_last_follow_up")
    assert info["spec"]["time_rest"] is None
    assert "'days_to_death' holds a time for just the rows with the event, but they were drawn at their 'days_to_last_follow_up'" in notes
    df["days_to_last_follow_up"] = df["days_to_death"].fillna(df["days_to_last_follow_up"])
    assert "holds a time for just" not in drawn(df, x="days_to_last_follow_up")[2]
