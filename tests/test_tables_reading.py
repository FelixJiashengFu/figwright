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


# --------------------------------------------------------------------------- separators
GENES = [("Apoptosis", "TP53, BAX, CASP3, BCL2", "870"), ("Cell cycle", "CDK1, CCNB1, PLK1", "1,234"), ("DNA repair", "BRCA1, ATM, RAD51", "2,310")]


@pytest.mark.parametrize("sep", ["\t", ";"])
def test_commas_in_the_cells_do_not_cut_the_table(sep):
    df, how = plot.read_table("t.txt", "\n".join(sep.join(row) for row in [("Pathway", "Genes", "Reads"), *GENES]).encode())
    assert df["Genes"].tolist() == [genes for _, genes, _ in GENES] and df["Reads"].tolist() == [870, 1234, 2310] and how["header_row"] == 1


@pytest.mark.parametrize(("text", "columns", "values"), [
    ("City\tN\nBoston, MA\t5\nReno, NV\t6\nAmes, IA\t7", ["City", "N"], [5, 6, 7]),
    ("Table 2, by city\nSurvey of June, 2024\nCity\tN\nBoston, MA\t5\nReno, NV\t6", ["City", "N"], [5, 6]),  # one comma in every line but the header
    ("City, state\tNote\tN\nBoston, MA\tok\nReno, NV\t\t6\nAmes, IA\t\t7", ["City, state", "Note", "N"], [None, 6, 7]),  # a row without its last cell
    ("Dose, mg\tOD, 450 nm\n0,5\t1,2\n0,7\t1,3", ["Dose, mg", "OD, 450 nm"], [1.2, 1.3]),  # as many commas in each line as in the next
    ("Messung 3, Platte 2\nLabor 5, Raum 7\nGruppe;OD\nA;0,452\nB;0,431", ["Gruppe", "OD"], [0.452, 0.431]),
    ("Probe;0,5 mM;1,5 mM\nA;0,452;0,431\nB;0,213;0,3", ["Probe", "0,5 mM", "1,5 mM"], [0.431, 0.3]),
    ("Gene,Terms,N\nTP53,x;y;z,5\nBAX,x;w;z,6\nJUN,y;w;z,7", ["Gene", "Terms", "N"], [5, 6, 7]),
    ('Name,Place,N\nAnn,"Leeds;\tUK, north",5\nBo,"Reno;\tNV, west",6', ["Name", "Place", "N"], [5, 6]),
    ("a,b,c\t\n1,2,3\t\n4,5,6\t", ["a", "b", "c"], [3, 6]),  # a tab that ends every line
    ("name dose\nA 1.5\nB 2.5\nC 3.5", ["name", "dose"], [1.5, 2.5, 3.5]),
    # a unit after a comma in every heading and a decimal comma in every row
    ("Время, ч;Масса, г\n0,5;1,2\n1,5;2,5\n2,5;3,9", ["Время, ч", "Масса, г"], [1.2, 2.5, 3.9]),
    ("Zeit,h;Wert,nm;pH\n0,5;10,5;7,1\n1,5;12,5;7,2", ["Zeit,h", "Wert,nm", "pH"], [7.1, 7.2]),
    ("Count,Sample; batch\n5,c.35G>A; p.G12D\n6,c.34G>T; p.G12C", ["Count", "Sample; batch"], ["c.35G>A; p.G12D", "c.34G>T; p.G12C"]),
    # a comma in the title, in a heading and in every row, and no tab in the title
    ("Table 1. Uptake, by city\nCity\tDose, mg\tUptake\nBoston, MA\t5\t12.5\nReno, NV\t20\t11.9", ["City", "Dose, mg", "Uptake"], [12.5, 11.9]),
])
def test_the_separator_cuts_the_header_and_the_rows_alike(text, columns, values):
    df = plot.load_table("t.txt", text.encode())
    assert df.columns.tolist() == columns
    assert [None if pd.isna(v) else v for v in df.iloc[:, -1]] == values


@pytest.mark.parametrize(("text", "values"), [
    ("Cell count\n1,234\n5,678\n12,345", [1234, 5678, 12345]), ("Cells\n1,234,567\n850\n-\n12,345", [1234567, 850, 12345]),
    ("Gewicht\n12,5\n13\n9,125", [12.5, 13, 9.125]), ('"Cells, all"\n1,234\n5,678', [1234, 5678]),
])
def test_one_column_of_numbers_with_commas_is_one_column(text, values):
    df = plot.load_table("t.txt", text.encode())
    assert df.shape[1] == 1 and df.iloc[:, 0].tolist() == values


# --------------------------------------------------------------------------- headers
def test_a_row_with_a_missing_value_is_no_header():
    df, how = plot.read_table("t.csv", b",value\nctrl,NA\nA,5\nB,6")
    assert df["value"].isna().tolist() == [True, False, False] and df.iloc[:, 0].tolist() == ["ctrl", "A", "B"] and how["notes"] == []
    df, how = plot.read_table("t.csv", b"Series,\nctrl,NA\nA,5\nB,6")
    assert df["Series"].tolist() == ["ctrl", "A", "B"] and how["header_row"] == 1


@KINDS
@pytest.mark.parametrize("header", [["Mouse", "WT", "Het", "Null"], ["Day", "Ctrl", "NA", "ACh"]])
def test_a_genotype_and_a_drug_may_be_called_null_and_na(kind, header):
    df, how = read([["Litter sizes", None, None, None], header, [1, 5, 6, 7], [2, 5.5, 6.5, 8]], kind)
    assert df.columns.tolist() == header and how["header_row"] == 2 and all(plot.is_number(df[c]) for c in header)
    df, how = read([["Sample", None, None, None], ["A", "NA", "WT", "x"], ["B", 5, "KO", "y"]], kind)  # here it is a missing value
    assert how["header_row"] == 1 and len(df) == 2


@KINDS
def test_a_heading_missing_over_the_names_is_no_title(kind):
    df, how = read([[None, "group"], ["s1", "WT"], ["s2", "KO"], ["s3", 5]], kind)
    assert df["group"].astype(str).tolist() == ["WT", "KO", "5"] and how == {"header_row": 1, "notes": []}


@KINDS
@pytest.mark.parametrize("header", [["ID", "Na", "K", "Cl"], ["Gene", "Tumor", "NAT", "Blood"]])
def test_sodium_and_normal_tissue_are_names_below_a_title(kind, header):
    df, how = read([["Table 1", None, None, None], header, ["A", 138, 4, 101], ["B", 141, 5, 99]], kind)
    assert df.columns.tolist() == header and how["header_row"] == 2


# --------------------------------------------------------------------------- dates
DAY = dt.datetime(2024, 5, 1)


@pytest.mark.parametrize(("cells", "texts"), [
    ([DAY, DAY + dt.timedelta(1), None], ["2024-05-01", "2024-05-02", None]),
    ([DAY, DAY.replace(hour=4), DAY.replace(hour=8, minute=30)], ["2024-05-01 00:00", "2024-05-01 04:00", "2024-05-01 08:30"]),
    ([DAY.replace(hour=4), DAY.replace(hour=4, second=5)], ["2024-05-01 04:00:00", "2024-05-01 04:00:05"]),
    ([DAY.replace(microsecond=v) for v in (0, 40000, 80000)], ["2024-05-01 00:00:00.000", "2024-05-01 00:00:00.040", "2024-05-01 00:00:00.080"]),
    ([DAY.date(), DAY.replace(hour=6), "unknown"], ["2024-05-01 00:00", "2024-05-01 06:00", "unknown"]),
    ([DAY, "unknown", DAY + dt.timedelta(1)], ["2024-05-01", "unknown", "2024-05-02"]),
])
def test_a_workbook_keeps_the_time_of_day(cells, texts):
    df = plot.load_table("t.xlsx", as_xlsx([["time", "value"], *([v, i] for i, v in enumerate(cells))]))
    assert [None if pd.isna(v) else v for v in df["time"]] == texts


def test_hourly_readings_of_a_workbook_are_not_one_point_a_day():
    df = plot.load_table("t.xlsx", as_xlsx([["time", "value"], *([DAY + dt.timedelta(hours=4 * i), i] for i in range(18))]))
    assert len(plot.chart_data(df, {"kind": "line"})["series"][0]["values"]) == 18


# --------------------------------------------------------------------------- minus signs and dashes
@KINDS
def test_a_printed_minus_sign_is_a_minus(kind):
    df, _ = read([["gene", "log2FC", "p", "change"], ["A", "\u22121.5", "1.2e\u22125", "\u2212"], ["B", "2.25", "0.03", "up"]], kind)
    assert df["log2FC"].tolist() == [-1.5, 2.25] and df["p"].tolist() == [1.2e-5, 0.03] and df["change"].tolist() == ["\u2212", "up"]


@KINDS
@pytest.mark.parametrize("dash", ["-", "\u2013", "\u2014", "\u2212"])
def test_a_dash_among_numbers_is_an_empty_cell(kind, dash):
    df, _ = read([["name", "value", "sign"], ["A", "5.5", dash], ["B", dash, "+"], ["C", "-3", dash]], kind)
    assert plot.is_number(df["value"]) and df["value"].isna().tolist() == [False, True, False] and df["value"][2] == -3
    assert df["sign"].tolist() == [dash, "+", dash]


LEVELS = [
    ("Drug (nM)", ["-", "-", 10, 10, 100, 100]), ("Drug", ["-", "-", "-", 10, 10, 100]), ("Dose", [100, 10, 1, "-"]), ("Dose", ["-", 0.1, 1, 10]),
    ("Grade", [1, 2, 3, "-"]), ("Week", ["-", 1, 2, 3]), ("LPS (ng/ml)", ["-", 1, 10, "-", 1, 10, "-", 1]),
]


@KINDS
@pytest.mark.parametrize(("name", "cells"), LEVELS)
def test_a_dash_among_doses_or_grades_is_a_group(kind, name, cells):
    df, how = read([[name, "signal"], *([v, 50 + 3.5 * i] for i, v in enumerate(cells))], kind)
    assert df[name].tolist() == [str(v) for v in cells]
    assert [n for n in how["notes"] if f"{cells.count('-')} cell(s) with only a dash in '{name}' were kept as a group of their own" in n]
    assert "-" in plot.chart_data(df, {"kind": "bar"})["categories"]
    pd.testing.assert_frame_equal(plot.load_table("t.csv", plot.table_csv(df).encode()), df)


def test_levels_may_stand_behind_the_names_of_wells():
    df = plot.load_table("t.txt", b"Well\tInhibitor\tSubstrate\tRate\nA1\t-\t1\t5.1\nA2\t-\t2\t7.9\nA3\t5\t1\t2.2\nA4\t5\t2\t3.6")
    assert df["Inhibitor"].tolist() == ["-", "-", "5", "5"] and plot.is_number(df["Rate"])
    note = plot.render_plot(df, {"kind": "bar", "x": "Well", "y": ["Inhibitor"]})[1]["notes"][0]
    assert note.startswith("'Inhibitor' was not used as a column of numbers, because '-' is not a number")


@pytest.mark.parametrize(("text", "name", "empty"), [
    ("Group,Signal\nA,3\nA,3\nA,-\nB,4\nB,4\nB,-", "Signal", 2),  # nothing was measured beside it
    ("Control,Treated\n5.1,6.1\n5.3,6.4\n5.6,6.3\n-,6.0", "Control", 1),
    ("Time (h),IL-6 (pg/ml),TNF (pg/ml)\n0,-,5\n2,30,80\n4,120,200", "IL-6 (pg/ml)", 1),
    ("Donor,IL-6 (pg/ml),IL-10 (pg/ml)\nA,72.3,23.4\nB,22.8,2.4\nC,22.8,17.8\nD,-,3.9", "IL-6 (pg/ml)", 1),
    ("ID,Q1,Q2,Age\n1,4,3,31\n2,4,-,45\n3,5,4,52\n4,2,4,28\n5,4,4,39\n6,3,3,61", "Q2", 1),
])
def test_a_dash_among_measurements_is_empty_and_said_so(text, name, empty):
    df, how = plot.read_table("t.csv", text.encode())
    assert plot.is_number(df[name]) and int(df[name].isna().sum()) == empty
    assert how["notes"] == [f"{empty} cell(s) with only a dash in '{name}' were read as empty; if a dash stands for zero or for no treatment, write 0"]


@pytest.mark.parametrize(("sep", "name"), [("\t", "t.txt"), (",", "t.csv")])
def test_a_dash_of_the_accounting_format_is_zero(sep, name):
    cells = [("Forest", " 1,204 "), ("Forest", " -   "), ("Forest", " 998 "), ("Meadow", " 310 "), ("Meadow", " -   "), ("Meadow", " 275 ")]
    text = "\n".join(sep.join(f'"{v}"' if sep in v else v for v in row) for row in [("Habitat", "Beetles"), *cells])
    df, how = plot.read_table(name, text.encode())
    assert df["Beetles"].tolist() == [1204, 0, 998, 310, 0, 275] and "2 cell(s) with only a dash in 'Beetles' were read as 0" in how["notes"][-1]


def test_a_dash_between_spaces_is_no_accounting_format():
    df, how = plot.read_table("t.csv", b"Site , Count\nA , 1204 \nB , - \nC , 998 ")
    assert df["Count"].isna().tolist() == [False, True, False] and "were read as empty" in how["notes"][0]


# --------------------------------------------------------------------------- points for thousands
@pytest.mark.parametrize("sep", ["\t", ";"])
def test_a_point_separates_thousands_beside_small_whole_numbers(sep):
    table = [("Station", "Anzahl", "Eier"), ("A", "1.234", "2.310"), ("B", "850", "1.045"), ("C", "12.345", "3.500")]
    df, how = plot.read_table("t.csv", "\n".join(map(sep.join, table)).encode())
    assert df["Anzahl"].tolist() == [1234, 850, 12345] and df["Eier"].tolist() == [2310, 1045, 3500]
    assert how["notes"] == ["the point in 'Anzahl', 'Eier' was read as a thousands separator, because the numbers without one are whole and below 1000: 1.234 is 1234; if it is the decimal sign, give every number its decimals"]


@pytest.mark.parametrize(("text", "values"), [
    ("Vial,Mass\nA,1.234\nB,2\nC,3.456", [1.234, 2, 3.456]),  # no German spreadsheet cuts at commas
    ("Vial;Mass\nA;1.234\nB;2.5\nC;3", [1.234, 2.5, 3]), ("Vial\tMass\nA\t1.234\nB\t0.982\nC\t2", [1.234, 0.982, 2]),
    ("Vial\tp\tMass\nA\t0.05\t1.234\nB\t0.2\t2", [1.234, 2]), ("Vial\tMass\nA\t1.234\nB\t1.198", [1.234, 1.198]),
])
def test_other_points_are_decimal_signs(text, values):
    df, how = plot.read_table("t.txt", text.encode())
    assert df["Mass"].tolist() == values and how["notes"] == []


def test_a_semicolon_table_of_pointed_numbers_is_to_be_checked():
    df, how = plot.read_table("t.csv", b"Stadt;Einwohner\nAachen;249.070\nBonn;336.465\nUlm;128.928")
    assert df["Einwohner"].tolist() == [249.07, 336.465, 128.928]
    assert how["notes"] == ["the point in 'Einwohner' was read as the decimal sign; if it separates thousands, so that 249.070 is 249070, take the points out of the numbers"]


@pytest.mark.parametrize("cell", ["nd", "."])
def test_other_signs_for_a_missing_value_stay_text(cell):
    assert plot.load_table("t.csv", f"name,value\nA,5\nB,{cell}\nC,7".encode())["value"].tolist() == ["5", cell, "7"]


# --------------------------------------------------------------------------- workbooks that are too large
def test_a_workbook_that_is_too_large_can_be_saved_as_csv(monkeypatch):
    assert plot.MAX_UNZIPPED_BYTES == 150 * 1024 * 1024
    monkeypatch.setattr(plot, "MAX_UNZIPPED_BYTES", 1024)
    with pytest.raises(plot.PlotError, match=r"too large after decompression\. Save the sheet as CSV"):
        plot.read_table("t.xlsx", as_xlsx([HEADER, *ROWS]))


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


GENE_TABLE = pd.DataFrame({"gene": ["A", "B", "C"], "mean": [5.0, 6.0, 7.0], "log2FC": ["1.5", "NA", "<0.1"], "p": [0.01, 0.2, 0.03], "none": [None, None, None]})


@pytest.mark.parametrize("spec", [
    {"kind": "volcano", "x": "log2FC", "y": ["p"]}, {"kind": "scatter", "x": "LOG2FC", "y": ["p"]}, {"kind": "scatter", "x": "p", "y": "log2FC"}, {"kind": "hist", "x": "log2FC"},
    *({"kind": kind, "x": "gene", "y": ["log2FC", "p"]} for kind in ("bar", "line", "box", "violin", "pie", "heatmap")),
])
def test_a_named_column_without_numbers_is_said_to_be_left_out(spec):
    info = plot.render_plot(GENE_TABLE, spec)[1]
    assert info["spec"]["x"] != "log2FC" and "log2FC" not in info["spec"]["y"]
    assert [n for n in info["notes"] if "'log2FC' was not used as a column of numbers, because '<0.1' is not a number" in n]
    assert not [n for n in plot.render_plot(GENE_TABLE, info["spec"])[1].get("notes") or [] if "column of numbers" in n]


def test_an_empty_column_and_a_list_are_explained_too():
    assert "'none' was not used as a column of numbers, because it is empty" in plot.render_plot(GENE_TABLE, {"kind": "bar", "y": ["none"]})[1]["notes"][-1]
    df = plot.load_table("t.csv", b'id,tools,n\na,3,1\nb,"1,2",2')
    assert "because '1,2' is not a number" in plot.render_plot(df, {"kind": "bar", "x": "id", "y": ["tools"]})[1]["notes"][-1]


@pytest.mark.parametrize("spec", [{"kind": "bar", "x": "gene", "y": ["mean"]}, {"kind": "hist", "x": "gene", "y": ["mean"]}, {"kind": "bar"}])
def test_a_column_used_as_names_needs_no_numbers(spec):
    assert not [n for n in plot.render_plot(GENE_TABLE, spec)[1].get("notes") or [] if "column of numbers" in n]


def test_the_tracing_note_names_no_setting_that_is_not_there():
    from PIL import Image, ImageDraw

    from figwright import vectorize

    picture = Image.new("RGB", (1440, 900), "white")
    ImageDraw.Draw(picture).rectangle((200, 200, 700, 600), fill="#1f77b4")
    out = io.BytesIO()
    picture.save(out, "PNG")
    assert "traced at 1400 x 875 px (the original is 1440 x 900)" in vectorize.vectorize(out.getvalue(), colors=2)["notes"]
