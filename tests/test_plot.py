"""Charts and the statistics printed beside them.

A figure in a paper carries claims, so the numbers are checked against scipy
rather than against themselves, and the chart has to come out of matplotlib as
a real SVG, PNG and PDF.
"""

from __future__ import annotations

import io
import math
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
import pytest
from scipy import stats as sp

from figwright import plot


def frame(csv: str) -> pd.DataFrame:
    return plot.load_table("t.csv", csv.encode("utf-8"))


# ------------------------------------------------------------------ reading tables


def test_a_csv_is_read_with_its_types(table_csv):
    df = frame(table_csv)
    assert list(df.columns) == ["group", "dose", "value"] and len(df) == 12
    assert plot.is_number(df["value"]) and not plot.is_number(df["group"])


def test_a_tab_separated_file_is_read_too(table_csv):
    df = plot.load_table("t.tsv", table_csv.replace(",", "\t").encode("utf-8"))
    assert list(df.columns) == ["group", "dose", "value"]


def test_pasted_text_is_read(table_csv):
    assert len(plot.parse_text_table(table_csv.replace(",", "\t"))) == 12
    assert len(plot.parse_text_table(table_csv)) == 12  # commas work too


def test_a_quoted_delimiter_does_not_override_the_table_separator():
    df = plot.load_table("t.csv", b'"group, with, commas";value\nNA;1\nnull;2\nR;3\n')
    assert df.columns.tolist() == ["group, with, commas", "value"]
    assert df["group, with, commas"].tolist() == ["NA", "null", "R"]


def test_extra_cells_do_not_silently_shift_values_into_an_index():
    with pytest.raises(plot.PlotError, match="Data row 1 has 3 cells"):
        frame("group,value\na,1,2\nb,3,4\n")


def test_mixed_text_is_kept_and_nonfinite_numbers_are_missing():
    df = frame("kind,value\nA,1\nNA,inf\n9,-inf\n")
    assert df["kind"].tolist() == ["A", "NA", "9"]
    assert df["value"].isna().tolist() == [False, True, True]
    assert plot.describe(df)[1]["examples"] == [1.0]


def test_an_excel_file_is_read_by_sheet(tmp_path, table_csv):
    df = frame(table_csv)
    path = tmp_path / "book.xlsx"
    with pd.ExcelWriter(path) as writer:
        df.to_excel(writer, sheet_name="first", index=False)
        df.head(3).to_excel(writer, sheet_name="second", index=False)
    data = path.read_bytes()
    assert plot.sheet_names("book.xlsx", data) == ["first", "second"]
    assert len(plot.load_table("book.xlsx", data, sheet="second")) == 3


def test_amplified_xlsx_is_rejected_before_openpyxl(monkeypatch):
    import zipfile

    monkeypatch.setattr(plot, "MAX_UNZIPPED_BYTES", 128 * 1024)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/sharedStrings.xml", b"A" * (512 * 1024))
    data = buf.getvalue()

    def fail_if_called(*args, **kwargs):
        raise AssertionError("openpyxl should not be called for oversized archives")

    monkeypatch.setattr("openpyxl.load_workbook", fail_if_called)
    with pytest.raises(plot.PlotError, match="too large after decompression"):
        plot.load_table("amplified.xlsx", data)
    assert plot.sheet_names("amplified.xlsx", data) == []


def test_forged_header_xlsx_and_xlsm_are_rejected(monkeypatch):
    import struct
    import zipfile

    monkeypatch.setattr(plot, "MAX_UNZIPPED_BYTES", 128 * 1024)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/sharedStrings.xml", b"A" * (512 * 1024))
    raw = bytearray(buf.getvalue())
    cd_pos = raw.index(b"PK\x01\x02")
    struct.pack_into("<I", raw, 22, 1024)
    struct.pack_into("<I", raw, cd_pos + 24, 1024)
    data = bytes(raw)

    for name in ("forged.xlsx", "forged.xlsm"):
        with pytest.raises(plot.PlotError):
            plot.load_table(name, data)
        assert plot.sheet_names(name, data) == []


def test_stream_overrun_xlsx_is_rejected_at_max_unzipped_bytes(monkeypatch):
    import zipfile

    monkeypatch.setattr(plot, "MAX_UNZIPPED_BYTES", 128 * 1024)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/sharedStrings.xml", b"<sst/>")
    data = buf.getvalue()

    bytes_read = 0

    class OverrunStream(io.BytesIO):
        def read(self, size=-1):
            nonlocal bytes_read
            chunk = super().read(size)
            bytes_read += len(chunk)
            return chunk

    monkeypatch.setattr(
        zipfile.ZipFile,
        "open",
        lambda self, name, *args, **kwargs: OverrunStream(b"A" * (512 * 1024)),
    )
    with pytest.raises(plot.PlotError, match="too large after decompression"):
        plot.load_table("overrun.xlsx", data)
    assert bytes_read == plot.MAX_UNZIPPED_BYTES + 1
    assert plot.sheet_names("overrun.xlsm", data) == []


def test_xlsx_with_too_many_entries_is_rejected(monkeypatch):
    import zipfile

    monkeypatch.setattr(plot, "MAX_ZIP_ENTRIES", 10)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for i in range(11):
            zf.writestr(f"xl/entry_{i}.xml", b"<x/>")
    data = buf.getvalue()

    with pytest.raises(plot.PlotError, match="too many archive entries"):
        plot.load_table("many.xlsx", data)
    assert plot.sheet_names("many.xlsx", data) == []


def test_corrupted_xlsx_deflate_stream_raises_plot_error():
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/sharedStrings.xml", b"A" * 4096)
    raw = bytearray(buf.getvalue())
    data_offset = 30 + len(b"xl/sharedStrings.xml")
    raw[data_offset : data_offset + 8] = b"\xff\xfe\xfd\xfc\xfb\xfa\xf9\xf8"
    data = bytes(raw)

    with pytest.raises(plot.PlotError, match="invalid or corrupted archive"):
        plot.load_table("corrupt.xlsx", data)
    assert plot.sheet_names("corrupt.xlsx", data) == []


def test_a_utf8_bom_and_gbk_file_both_decode():
    assert "组" in plot.decode_text("组,值\na,1\n".encode("utf-8-sig"))
    assert "组" in plot.decode_text("组,值\na,1\n".encode("gbk"))


def test_a_file_that_is_not_a_table_is_refused():
    with pytest.raises(plot.PlotError):
        plot.load_table("x.csv", b"\x00\x01\x02binary nonsense")


def test_an_empty_table_is_refused():
    with pytest.raises(plot.PlotError):
        plot.load_table("x.csv", b"")


def test_describe_reports_type_and_spread(table_csv):
    cols = {c["name"]: c for c in plot.describe(frame(table_csv))}
    assert cols["value"]["type"] == "number" and cols["value"]["unique"] == 12
    assert cols["group"]["type"] == "text" and cols["group"]["unique"] == 3
    assert cols["dose"]["unique"] == 1


def test_table_csv_round_trips(table_csv):
    df = frame(table_csv)
    assert plot.table_csv(df).strip().splitlines()[0] == "group,dose,value"


# ------------------------------------------------------------------ choosing a chart


def test_a_column_that_never_changes_is_not_charted(table_csv):
    """"dose" is 1 in every row: it is a label, not the measurement."""
    spec = plot.normalize_spec({}, frame(table_csv))
    assert spec["y"] == ["value"] and spec["x"] == "group"


def test_the_constant_column_is_still_used_when_asked_for(table_csv):
    spec = plot.normalize_spec({"y": ["dose"]}, frame(table_csv))
    assert spec["y"] == ["dose"]


def test_a_table_of_only_constants_still_charts():
    spec = plot.normalize_spec({}, pd.DataFrame({"g": ["a", "b"], "v": [1, 1]}))
    assert spec["y"] == ["v"]


@pytest.mark.parametrize("kind", ["bar", "box", "violin", "line", "scatter", "hist", "pie", "heatmap"])
def test_every_chart_kind_normalises(kind, wide_csv):
    spec = plot.normalize_spec({"kind": kind}, frame(wide_csv))
    assert spec["kind"] == kind


def test_aliases_are_accepted(table_csv):
    assert plot.normalize_spec({"kind": "boxplot"}, frame(table_csv))["kind"] == "box"
    assert plot.normalize_spec({"type": "column"}, frame(table_csv))["kind"] == "bar"


def test_an_unknown_kind_says_what_is_available(table_csv):
    with pytest.raises(plot.PlotError) as err:
        plot.normalize_spec({"kind": "sankey"}, frame(table_csv))
    assert "bar" in str(err.value)


def test_a_column_name_that_does_not_exist_is_replaced_and_reported(table_csv):
    """A near-miss still draws a chart, but the figure must not quietly change meaning."""
    spec = plot.normalize_spec({"x": "nope", "y": ["also nope"]}, frame(table_csv))
    assert spec["x"] == "group" and spec["y"] == ["value"]
    assert sorted(spec["unknown"]) == ["also nope", "nope"]
    _svg, info = plot.render_plot(frame(table_csv), {"x": "nope"})
    assert any("no column called 'nope'" in n for n in info["notes"])
    assert any("group" in n for n in info["notes"])


def test_numbers_outside_their_range_are_clamped(table_csv):
    spec = plot.normalize_spec({"width": 900, "height": -4, "bins": 10**6}, frame(table_csv))
    assert 1 <= spec["width"] <= 40 and spec["height"] > 0 and spec["bins"] <= 400


# ------------------------------------------------------------------ statistics


def test_two_groups_get_a_t_test(table_csv):
    df = frame(table_csv)
    df = df[df["group"] != "high"]
    names, values = plot.group_values(df, "group", "value")
    out = plot.compare_groups(names, values)
    a, b = values
    expect = sp.ttest_ind(a, b, equal_var=False)
    assert "t" in out["test"].lower()
    assert out["comparisons"][0]["p"] == pytest.approx(float(expect.pvalue), rel=1e-9)


def test_three_groups_get_an_anova_and_pairwise_tests(table_csv):
    names, values = plot.group_values(frame(table_csv), "group", "value")
    out = plot.compare_groups(names, values)
    assert out["omnibus"]["test"].lower().startswith("one-way")
    assert out["omnibus"]["p"] == pytest.approx(float(sp.f_oneway(*values).pvalue), rel=1e-9)
    assert len(out["comparisons"]) == 3
    assert all(c["p_adj"] >= c["p"] - 1e-12 for c in out["comparisons"])


def test_the_nonparametric_option_uses_rank_tests(table_csv):
    names, values = plot.group_values(frame(table_csv), "group", "value")
    out = plot.compare_groups(names, values, test="nonparametric")
    assert "kruskal" in out["omnibus"]["test"].lower()
    assert out["omnibus"]["p"] == pytest.approx(float(sp.kruskal(*values).pvalue), rel=1e-9)
    assert "whitney" in out["test"].lower() or "wilcoxon" in out["test"].lower()
    a, b = values[0], values[1]
    expect = sp.mannwhitneyu(a, b, alternative="two-sided").pvalue
    first = next(c for c in out["comparisons"] if {c["a"], c["b"]} == {names[0], names[1]})
    assert first["p"] == pytest.approx(float(expect), rel=1e-9)


def test_holm_correction_steps_down_and_stays_monotonic():
    # 0.01*3 = 0.03; 0.03*2 = 0.06; 0.04*1 = 0.04 but cannot fall below 0.06.
    assert plot.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert plot.holm([0.2]) == pytest.approx([0.2])
    assert plot.holm([]) == []
    assert all(0 <= v <= 1 for v in plot.holm([0.4, 0.5, 0.6]))


@pytest.mark.parametrize("p,mark", [(0.2, "ns"), (0.04, "*"), (0.004, "**"), (0.0004, "***"), (0.00004, "****")])
def test_stars_follow_the_usual_thresholds(p, mark):
    assert plot.stars(p) == mark


def test_a_group_with_one_value_is_reported_not_tested():
    out = plot.compare_groups(["a", "b"], [np.array([1.0]), np.array([2.0, 3.0])])
    assert out["notes"]
    assert not out.get("comparisons") or out["comparisons"][0].get("p") is None


def test_identical_values_are_called_out_rather_than_giving_nan():
    out = plot.compare_groups(["a", "b"], [np.array([2.0, 2.0, 2.0]), np.array([2.0, 2.0, 2.0])])
    assert any("identical" in n for n in out["notes"])
    assert not out["comparisons"] and out["omnibus"] is None


def test_means_and_spread_are_right(table_csv):
    names, values = plot.group_values(frame(table_csv), "group", "value")
    out = plot.compare_groups(names, values)
    first = out["groups"][0]
    assert first["mean"] == pytest.approx(float(np.mean(values[0])))
    assert first["sd"] == pytest.approx(float(np.std(values[0], ddof=1)))
    assert plot.spread(values[0], "sem") == pytest.approx(float(sp.sem(values[0])))
    assert plot.spread(values[0], None) == 0


# ------------------------------------------------------------------ drawing


def test_a_chart_comes_out_as_valid_svg(table_csv):
    svg, info = plot.render_plot(frame(table_csv), plot.normalize_spec({"stats": True}, frame(table_csv)))
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert info["stats"]["comparisons"]


@pytest.mark.parametrize("fmt,magic", [("png", b"\x89PNG"), ("pdf", b"%PDF"), ("svg", b"<?xml")])
def test_every_export_format_is_what_it_claims(fmt, magic, table_csv):
    data, _info = plot.render_plot(frame(table_csv), plot.normalize_spec({}, frame(table_csv)), fmt=fmt, dpi=150)
    assert data[:5].startswith(magic)


def test_a_regression_line_reports_r_and_p(wide_csv):
    df = frame(wide_csv)
    spec = plot.normalize_spec({"kind": "scatter", "x": "conc", "y": ["signal"], "fit": True}, df)
    _svg, info = plot.render_plot(df, spec)
    fit = info["fit"]
    expect = sp.linregress(df["conc"], df["signal"])
    assert fit["r"] == pytest.approx(float(expect.rvalue), rel=1e-9)
    assert fit["p"] == pytest.approx(float(expect.pvalue), rel=1e-9)
    assert fit["r2"] == pytest.approx(float(expect.rvalue) ** 2, rel=1e-9)


def test_a_log_fit_uses_only_eligible_points_in_transformed_coordinates():
    df = pd.DataFrame({"dose": [0, 1, 10, 100], "signal": [1000, 2, 4, 6]})
    _svg, info = plot.render_plot(df, {"kind": "scatter", "x": "dose", "y": "signal", "fit": True, "logx": True})
    assert info["fit"]["n"] == 3
    assert info["fit"]["slope"] == pytest.approx(2.0)
    assert "log₁₀-transformed x" in plot.caption(info)


def test_a_log_axis_says_which_values_it_cannot_show():
    """A bar that silently disappears is worse than an ugly chart."""
    df = pd.DataFrame({"g": ["a", "b", "c"], "v": [0.0, 1.0, 10.0]})
    _svg, info = plot.render_plot(df, plot.normalize_spec({"logy": True}, df))
    assert info["notes"] and "log y axis" in info["notes"][0]
    _svg, info = plot.render_plot(df, plot.normalize_spec({}, df))
    assert not info.get("notes")


def test_a_caption_is_written_in_both_languages(table_csv):
    df = frame(table_csv)
    _svg, info = plot.render_plot(df, plot.normalize_spec({"stats": True, "error": "sem"}, df))
    zh, en = plot.caption(info, "zh"), plot.caption(info, "en")
    assert zh and en and zh != en
    assert "n =" in en or "n=" in en


def test_chart_data_can_be_read_back_as_numbers(table_csv):
    df = frame(table_csv)
    data = plot.chart_data(df, plot.normalize_spec({}, df))
    assert data and data["series"]
    assert len(data["series"][0]["values"]) == 3  # one bar per group


def test_long_form_lines_keep_group_order_sort_numeric_x_and_aggregate_replicates():
    df = frame("x,year,measurement\n3,2025,9\n1,2025,4\n1,2025,6\n2,2024,8\n1,2024,2\n")
    spec = {"kind": "line", "x": "x", "y": ["measurement"], "group": "year"}
    data = plot.chart_data(df, spec)
    assert data["spec"]["y"] == ["measurement"]
    first, second = data["series"]
    assert first["name"] == "2025" and first["x"] == [1.0, 3.0]
    assert first["values"] == [5.0, 9.0] and first["errors"] == pytest.approx([1.0, 0.0])
    assert second["name"] == "2024" and second["x"] == [1.0, 2.0]
    assert b"2025" in plot.render_plot(df, spec)[0]


def test_categorical_grouped_lines_export_gaps_as_missing_values():
    from pptx import Presentation

    from figwright.export_pptx import plot_to_pptx

    df = frame("period,value,group\nfirst,1,A\nmiddle,2,B\nlast,3,A\n")
    spec = {"kind": "line", "x": "period", "y": "value", "group": "group", "points": False}
    data = plot.chart_data(df, spec)
    assert data["categories"] == ["first", "middle", "last"]
    assert data["series"][0]["values"] == [1.0, None, 3.0]
    deck, _notes = plot_to_pptx(df, spec)
    chart = Presentation(io.BytesIO(deck)).slides[0].shapes[0].chart
    assert chart.series[0].values == (1.0, None, 3.0)


def test_histogram_auto_binning_is_bounded_even_for_a_far_outlier():
    df = pd.DataFrame({"value": [1.0, 1.01, 1.02, 1.03, 1.04, 1e15]})
    svg, _info = plot.render_plot(df, {"kind": "hist", "x": "value"})
    assert svg.strip().endswith(b"</svg>")


def test_oversized_png_is_rejected_before_rasterization(table_csv):
    with pytest.raises(plot.PlotError, match="80 megapixels"):
        plot.render_plot(frame(table_csv), {"width": 20, "height": 20}, fmt="png", dpi=1200)


def test_a_very_wide_table_is_charted_without_drawing_every_column():
    df = pd.DataFrame({f"c{i}": np.arange(5.0) + i for i in range(60)})
    spec = plot.normalize_spec({"kind": "heatmap"}, df)
    assert len(spec["y"]) <= 40
    svg, _ = plot.render_plot(df, spec)
    assert svg


def test_a_big_table_is_still_charted():
    df = pd.DataFrame({"g": np.repeat(list("abcd"), 5000), "v": np.random.default_rng(1).normal(size=20000)})
    svg, info = plot.render_plot(df, plot.normalize_spec({}, df))
    assert svg and info["spec"]["y"] == ["v"]


def test_missing_values_are_dropped_not_plotted_as_zero():
    df = pd.DataFrame({"g": ["a", "a", "b", "b"], "v": [1.0, math.nan, 3.0, 5.0]})
    data = plot.chart_data(df, plot.normalize_spec({}, df))
    first = data["series"][0]["values"]
    assert first[0] == pytest.approx(1.0) and first[1] == pytest.approx(4.0)
