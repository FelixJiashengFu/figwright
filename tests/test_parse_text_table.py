"""Unit and regression tests for header-bounded detection and single-pass C-engine CSV parsing."""

from __future__ import annotations

import csv

import pandas as pd
import pytest

from figwright import plot


def test_empty_and_null_byte_inputs_are_rejected():
    for empty in ("", "   \n\r\n  "):
        with pytest.raises(plot.PlotError, match=r"The table is empty\."):
            plot.parse_text_table(empty)
    with pytest.raises(plot.PlotError, match="binary data"):
        plot.parse_text_table("a,b\n1,\x002\n")


def test_markdown_pipe_tables_valid_and_invalid():
    md = "| group | value |\n| --- | ---: |\n| A | 1.5 |\n| B | 2.5 |\n"
    df = plot.parse_text_table(md)
    assert df.columns.tolist() == ["group", "value"]
    assert df["group"].tolist() == ["A", "B"]
    assert df["value"].tolist() == [1.5, 2.5]

    with pytest.raises(plot.PlotError, match="no data rows"):
        plot.parse_text_table("| group | value |\n| --- | --- |\n")

    with pytest.raises(plot.PlotError, match="different number of cells"):
        plot.parse_text_table("| group | value |\n| --- | --- |\n| A | 1 | extra |\n")


def test_quoted_commas_escaped_quotes_and_newlines_in_headers_and_cells():
    text = '"col, 1";"col\n2";"col ""3"""\n"a, b";"line1\nline2";10\n"c, d";"x""y";20\n'
    df = plot.parse_text_table(text)
    assert df.columns.tolist() == ["col, 1", "col\n2", 'col "3"']
    assert df["col, 1"].tolist() == ["a, b", "c, d"]
    assert df["col\n2"].tolist() == ["line1\nline2", 'x"y']
    assert df['col "3"'].tolist() == [10, 20]


@pytest.mark.parametrize(
    ("text", "expected_cols", "expected_vals"),
    [
        ("group\tvalue\nA\t1\nB\t2\n", ["group", "value"], [1, 2]),
        ("group;value\nA;1\nB;2\n", ["group", "value"], [1, 2]),
        ("group,value\nA,1\nB,2\n", ["group", "value"], [1, 2]),
        ("group value\nA 1.5\nB 2.5\n", ["group", "value"], [1.5, 2.5]),
    ],
)
def test_separators_tab_semicolon_comma_and_whitespace(text, expected_cols, expected_vals):
    df = plot.parse_text_table(text)
    assert df.columns.tolist() == expected_cols
    assert df["value"].tolist() == expected_vals


def test_single_column_fallback_and_table_csv_round_trips():
    df_single = plot.parse_text_table("sample\nalpha\nbeta\n")
    assert df_single.columns.tolist() == ["sample"]
    assert df_single["sample"].tolist() == ["alpha", "beta"]

    df_spaced = pd.DataFrame({"Body weight (g)": ["low", "high"]})
    rt_spaced = plot.parse_text_table(plot.table_csv(df_spaced))
    assert rt_spaced.columns.tolist() == ["Body weight (g)"]
    assert rt_spaced["Body weight (g)"].tolist() == ["low", "high"]

    df_pipe = pd.DataFrame({"|pipe": [1, 2], "value": [3, 4]})
    rt_pipe = plot.parse_text_table(plot.table_csv(df_pipe))
    assert rt_pipe.columns.tolist() == ["|pipe", "value"]
    assert rt_pipe["|pipe"].tolist() == [1, 2]


def test_short_ragged_rows_are_accepted():
    df = plot.parse_text_table("a,b,c\n1,2\n3,4,5\n")
    assert df.columns.tolist() == ["a", "b", "c"]
    assert df["c"].isna().tolist() == [True, False]
    assert df["c"].iloc[1] == 5


def test_ragged_row_1_and_ragged_later_row_report_exact_errors():
    with pytest.raises(plot.PlotError, match=r"Data row 1 has 3 cells but the header has 2\."):
        plot.parse_text_table("group,value\na,1,2\nb,3,4\n")

    with pytest.raises(plot.PlotError, match=r"Data row 3 has 3 cells but the header has 2\."):
        plot.parse_text_table("group,value\na,1\nb,2\nc,3,4\nd,5\n")


def test_max_rows_and_max_cols_limits_are_enforced(monkeypatch):
    monkeypatch.setattr(plot, "MAX_ROWS", 5)
    rows_csv = "a,b\n" + "".join(f"r{i},{i}\n" for i in range(6))
    with pytest.raises(plot.PlotError, match=r"The table exceeds the 5-row limit\."):
        plot.parse_text_table(rows_csv)

    monkeypatch.setattr(plot, "MAX_COLS", 4)
    cols_csv = "c1,c2,c3,c4,c5\n1,2,3,4,5\n"
    with pytest.raises(plot.PlotError, match=r"The table exceeds the 4-column limit\."):
        plot.parse_text_table(cols_csv)


def test_case_sensitive_booleans_and_literal_na_null_survive_round_trip():
    raw = "label,value\nTrue,1\nTRUE,2\nFalse,3\nFALSE,4\nNA,5\nnull,6\n"
    df = plot.parse_text_table(raw)
    assert df["label"].tolist() == ["True", "TRUE", "False", "FALSE", "NA", "null"]
    again = plot.parse_text_table(plot.table_csv(df))
    pd.testing.assert_frame_equal(again, df)


@pytest.mark.parametrize("sep", [",", "\t", ";"])
def test_single_pass_c_engine_and_bounded_csv_reader_on_valid_tables(monkeypatch, sep):
    real_read_csv = pd.read_csv
    real_csv_reader = csv.reader
    engines_used: list[str | None] = []
    rows_iterated = 0

    def tracking_read_csv(*args, **kwargs):
        engines_used.append(kwargs.get("engine"))
        return real_read_csv(*args, **kwargs)

    def tracking_csv_reader(*args, **kwargs):
        reader = real_csv_reader(*args, **kwargs)

        def gen():
            nonlocal rows_iterated
            for row in reader:
                rows_iterated += 1
                yield row

        return gen()

    monkeypatch.setattr(pd, "read_csv", tracking_read_csv)
    monkeypatch.setattr(csv, "reader", tracking_csv_reader)

    lines = [sep.join(["group", "dose", "value"])] + [sep.join([f"g{i % 3}", str(i), str(i * 1.5)]) for i in range(50)]
    df = plot.parse_text_table("\n".join(lines) + "\n")

    assert len(df) == 50
    assert engines_used == ["c"]
    assert rows_iterated == 2
