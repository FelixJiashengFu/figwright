"""Footnotes below a table, empty cells, and filters on a column that is not there."""

from __future__ import annotations

import datetime as dt
import io

import pandas as pd
import pytest

from figwright import chart_project, plot

HEADER = ["id", "time", "event", "arm"]
ROWS = [[1, 5.5, 1, "A"], [2, 8, 0, "A"], [3, 12, 1, "B"], [4, 3.25, 1, "B"], [5, 9, 0, "A"]]


def as_csv(rows) -> bytes:
    return "\n".join(",".join("" if v is None else f'"{v}"' if "," in str(v) else str(v) for v in row) for row in rows).encode()


def as_xlsx(rows) -> bytes:
    from openpyxl import Workbook

    book = Workbook()
    for row in rows:
        book.active.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def read(rows, kind: str):
    return plot.read_table(f"t.{kind}", as_csv(rows) if kind == "csv" else as_xlsx(rows))


KINDS = pytest.mark.parametrize("kind", ["csv", "xlsx"])


# --------------------------------------------------------------------------- footnotes
@KINDS
@pytest.mark.parametrize("line", [
    "Note: follow-up to 2024-06", "Notes. Two patients withdrew", "Source: registry export", "* p < 0.05", "† censored", "注：随访至 2024 年 6 月", "备注: 缺失 2 例", "数据来源：本院", "说明：n 为例数",
    "Abbreviations: OS, overall survival", "withdrew consent", "随访至 2024 年", "3 independent experiments", "3 次独立实验", "2 wells per dose", "5 patients in total", "2024 年随访数据", "6 patients", "30 例",
    "1) Patient 3 withdrew",
])
@pytest.mark.parametrize("gap", [0, 1])
def test_a_line_of_text_below_the_table_is_no_data(kind, line, gap):
    df, how = read([HEADER, *ROWS, *[[None] * 4] * gap, [line, None, None, None]], kind)
    assert len(df) == len(ROWS)
    assert [plot.is_number(df[c]) for c in HEADER] == [True, True, True, False]
    assert how == {"header_row": 1, "notes": ["1 row(s) of footnotes at the end of the table were left out"]}
    again, how = plot.read_table("t.csv", plot.table_csv(df).encode())
    pd.testing.assert_frame_equal(again, df)
    assert how["notes"] == []


@KINDS
def test_a_marked_line_ends_a_table_of_names(kind):
    """The first column is text here, so only the mark tells the footnote from a patient."""
    rows = [["patient", "time", "event"], ["Chen", 5, 1], ["Wang", 8, 0], ["Li", 9, 1]]
    df, how = read([*rows, ["注：时间以月计", None, None], ["缺失值已删除", None, None]], kind)
    assert df["patient"].tolist() == ["Chen", "Wang", "Li"] and "2 row(s) of footnotes" in how["notes"][0]
    df, how = read([*rows, ["Zhao", None, None]], kind)
    assert df["patient"].tolist()[-1] == "Zhao" and how["notes"] == []


@KINDS
def test_numbered_footnotes_go_together(kind):
    df, how = read([HEADER, *ROWS, ["1) Patient 3 withdrew", None, None, None], ["2) Patient 4 died", None, None, None]], kind)
    assert len(df) == len(ROWS) and plot.is_number(df["id"]) and "2 row(s) of footnotes" in how["notes"][0]


def test_a_footnote_that_was_cut_at_its_commas():
    data = as_csv([HEADER, *ROWS]) + b"\nNote: OS, overall survival; NR, not reached\n"
    df, how = plot.read_table("t.csv", data)
    assert len(df) == len(ROWS) and plot.is_number(df["time"]) and how["notes"]


@KINDS
def test_dates_keep_their_type_when_a_footnote_goes(kind):
    rows = [["date", "value"], *([dt.date(2024, 1, d) if kind == "xlsx" else f"2024-01-{d:02d}", d * 1.5] for d in (1, 2, 3))]
    df, how = read([*rows, ["until the end of the study", None]], kind)
    assert df["date"].tolist() == ["2024-01-01", "2024-01-02", "2024-01-03"] and how["notes"]


@KINDS
@pytest.mark.parametrize("rows", [
    *([["time", "value"], [12, 1], [24, 2], [cell, None]] for cell in (
        ">36", "12 h", "3+", "8 months", "3 mg/kg", "<0.1 ng/ml", "5 ± 2", "12 (3-24)", "2024-05-01x", "12:30", "5-FU", "1.2 × 10^3", "24 个月", "3 年")),  # measurements that are no plain numbers
    [["name", "value"], ["a", 1], ["b", 2], ["c", None]],
    [["gene", "group"], ["NOTCH1", "A"], ["TP53", "B"], ["NOTE1", "B"]],
    [["question", "answer"], ["Sex", "F"], ["Smoker", "no"], ["Notes", "none"]],
    [["day", "value"], [1, 4], [2, 5], ["Total", 9]],
])
def test_a_last_row_of_data_stays(kind, rows):
    df, how = read(rows, kind)
    assert len(df) == len(rows) - 1 and how["notes"] == []


@KINDS
def test_a_title_above_and_a_note_below_are_both_left_out(kind):
    df, how = read([["Table 1. Follow-up", None, None, None], HEADER, *ROWS, ["see the protocol", None, None, None]], kind)
    assert len(df) == len(ROWS) and how["header_row"] == 2 and len(how["notes"]) == 2


def test_the_row_limit_still_counts_every_row(monkeypatch):
    monkeypatch.setattr(plot, "MAX_ROWS", 5)
    with pytest.raises(plot.PlotError, match="limit"):
        plot.read_table("t.xlsx", as_xlsx([HEADER, *ROWS, ["Note: x", None, None, None], [7, 1, 1, "A"]]))


def test_two_dashes_are_an_empty_cell_among_numbers():
    df = plot.load_table("t.csv", b"arm,days,code\nA,'--,--\nB,12,x\n'--,--,y\nA,30,z\n")
    assert df["days"].isna().tolist() == [True, False, True, False] and plot.is_number(df["days"])
    assert df["arm"].isna().tolist() == [False, False, True, False]
    assert df["code"].tolist() == ["--", "x", "y", "z"]


# --------------------------------------------------------------------- unknown columns
TABLE = pd.DataFrame({"sex": ["M", "F", "M", "F"], "v": [1.0, 2.0, 3.0, 4.0]})


@pytest.mark.parametrize("rule", [
    {"column": "zzz", "op": "in", "values": ["M"]}, {"column": "zzz", "op": "not_in", "values": ["M"]}, {"column": "zzz", "op": "range", "min": 1},
    {"column": "zzz", "op": "top_n", "n": 2}, {"op": "top_n", "n": 2, "by": "zzz"},
])
def test_a_filter_on_a_missing_column_is_an_error_that_names_the_columns(rule):
    with pytest.raises(plot.PlotError, match=r"A filter uses the column 'zzz', which is not in this table\. .*the columns are: sex, v$"):
        plot.render_plot(TABLE, {"kind": "bar", "x": "sex", "y": ["v"], "filters": [rule]})


def test_a_filter_still_finds_a_column_written_in_capitals():
    info = plot.render_plot(TABLE, {"kind": "bar", "filters": [{"column": "SEX", "op": "in", "values": ["M"]}]})[1]
    assert info["spec"]["filters"] == [{"column": "sex", "op": "in", "values": ["M"]}] and info["filter"]["kept_rows"] == 2


def test_a_long_list_of_columns_is_cut_short():
    wide = pd.DataFrame({f"c{i}": [1.0, 2.0] for i in range(120)})
    with pytest.raises(plot.PlotError) as told:
        plot.normalize_spec({"filters": [{"column": "x" * 500, "op": "in", "values": ["1"]}]}, wide)
    assert "c29, ..." in str(told.value) and "c30" not in str(told.value) and len(str(told.value)) < 400


def test_a_project_with_a_filter_on_a_lost_column_says_which():
    spec = plot.normalize_spec({"kind": "bar", "x": "sex", "y": ["v"]}, TABLE)
    spec["filters"] = [{"column": "arm", "op": "in", "values": ["A"]}]
    with pytest.raises(plot.PlotError, match="A filter uses the column 'arm'"):
        chart_project.dumps(plot.table_csv(TABLE), spec)


def test_an_unknown_group_is_said_to_be_left_out():
    info = plot.render_plot(TABLE, {"kind": "bar", "x": "sex", "y": ["v"], "group": "zzz"})[1]
    assert info["spec"]["group"] is None
    assert any(n.startswith("There is no column called 'zzz' in this table, so the chart was drawn without it or with another one") for n in info["notes"])


def test_the_tracing_note_names_no_setting_that_is_not_there():
    from PIL import Image, ImageDraw

    from figwright import vectorize

    picture = Image.new("RGB", (1440, 900), "white")
    ImageDraw.Draw(picture).rectangle((200, 200, 700, 600), fill="#1f77b4")
    out = io.BytesIO()
    picture.save(out, "PNG")
    assert "traced at 1400 x 875 px (the original is 1440 x 900)" in vectorize.vectorize(out.getvalue(), colors=2)["notes"]
