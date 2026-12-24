"""Declarative spec filters and column summaries across engine, projects, CLI, MCP, server, and assistant."""

from __future__ import annotations

import asyncio
import io
import json

import pytest
from fastapi.testclient import TestClient
from pptx import Presentation

from figwright import chart_project, cli, export_pptx, generate, offline, plot, prompts
from figwright import mcp_server as M
from figwright.server import create_app


def _many_groups_csv(n_groups: int = 15, per_group: int = 4) -> str:
    rows = ["treatment,batch,score"]
    for g in range(1, n_groups + 1):
        for i in range(per_group):
            batch = "B1" if i % 2 == 0 else "B2"
            rows.append(f"G{g},{batch},{g * 10 + i}")
    return "\n".join(rows) + "\n"


def _large_heatmap_csv(n_rows: int = 220) -> str:
    rows = ["gene,m1,m2,m3"]
    for i in range(1, n_rows + 1):
        rows.append(f"gene_{i},{i},{i * 2},{i * 0.5}")
    return "\n".join(rows) + "\n"


# ------------------------------------------------------------------ core engine


def test_filter_operators_and_provenance():
    csv = _many_groups_csv(15, 4)
    df = plot.load_table("exp.csv", csv.encode())

    # Without filters, 15 groups exceeds the 8-group cap for box/bar grouped charts.
    with pytest.raises(plot.PlotError, match="up to 8 groups"):
        plot.render_plot(df, {"kind": "box", "x": "batch", "y": ["score"], "group": "treatment"})

    # Categorical inclusion resolves the cap cleanly.
    spec = {
        "kind": "box",
        "x": "treatment",
        "y": ["score"],
        "stats": True,
        "filters": [
            {"column": "treatment", "op": "in", "values": ["G1", "G2", "G3", "G4"]},
            {"column": "batch", "op": "not_in", "values": ["B2"]},
        ],
    }
    svg, info = plot.render_plot(df, spec)
    assert svg.startswith(b"<?xml") or b"<svg" in svg
    assert info["filter"] == {
        "total_rows": 60,
        "kept_rows": 8,
        "rules": ["treatment in [G1, G2, G3, G4]", "batch not in [B2]"],
        "active": True,
    }
    assert any("Filtered to 8 of 60 rows" in n for n in info["notes"])
    assert "Filtered to 8 of 60 rows" in plot.caption(info, "en")
    assert "筛选后保留 8 / 60 行（treatment 为 G1、G2、G3、G4；batch 不为 B2）" in plot.caption(info, "zh")
    assert len(info["stats"]["groups"]) == 4
    assert all(g["n"] == 2 for g in info["stats"]["groups"])


def test_range_and_top_n_filters_resolve_heatmap_cap():
    df = plot.load_table("hm.csv", _large_heatmap_csv(220).encode())
    with pytest.raises(plot.PlotError, match="up to 200 rows"):
        plot.render_plot(df, {"kind": "heatmap", "x": "gene", "y": ["m1", "m2", "m3"]})

    # top_n by numeric column
    svg, info = plot.render_plot(df, {
        "kind": "heatmap",
        "x": "gene",
        "y": ["m1", "m2", "m3"],
        "filters": [
            {"column": "m1", "op": "range", "min": 50, "max": 200},
            {"op": "top_n", "n": 25, "by": "m2"},
        ],
    })
    assert b"<svg" in svg
    assert info["filter"]["total_rows"] == 220
    assert info["filter"]["kept_rows"] == 25
    assert info["spec"]["filters"] == [
        {"column": "m1", "op": "range", "min": 50.0, "max": 200.0},
        {"op": "top_n", "n": 25, "column": None, "by": "m2"},
    ]


def test_top_n_categories_and_numeric_string_matching():
    df = plot.load_table("exp.csv", _many_groups_csv(12, 3).encode())
    # Top 4 treatments by mean score should pick G12, G11, G10, G9.
    spec = plot.normalize_spec({"kind": "bar", "x": "treatment", "y": ["score"], "filters": [{"op": "top_n", "n": 4, "column": "treatment", "by": "score"}]}, df)
    filtered, meta = plot.apply_filters(df, spec)
    assert meta["kept_rows"] == 12
    assert set(filtered["treatment"]) == {"G12", "G11", "G10", "G9"}

    # Numeric column with 'in' filter matches integer-formatted string cleanly.
    num_df = plot.load_table("years.csv", b"year,val\n2020,1.5\n2021,2.5\n2022,3.5\n")
    num_spec = plot.normalize_spec({"kind": "bar", "x": "year", "y": ["val"], "filters": [{"column": "year", "op": "in", "values": ["2020", "2022"]}]}, num_df)
    kept, _ = plot.apply_filters(num_df, num_spec)
    assert kept["year"].tolist() == [2020, 2022]


def test_filter_validation_and_zero_row_error():
    df = plot.load_table("exp.csv", _many_groups_csv(4, 2).encode())
    with pytest.raises(plot.PlotError, match="Unknown filter operator"):
        plot.normalize_spec({"filters": [{"column": "treatment", "op": "eval", "values": ["G1"]}]}, df)
    with pytest.raises(plot.PlotError, match="numeric column"):
        plot.normalize_spec({"filters": [{"column": "treatment", "op": "range", "min": 1}]}, df)
    with pytest.raises(plot.PlotError, match="greater than max"):
        plot.normalize_spec({"filters": [{"column": "score", "op": "range", "min": 50, "max": 10}]}, df)
    with pytest.raises(plot.PlotError, match="positive integer"):
        plot.normalize_spec({"filters": [{"op": "top_n", "n": 0}]}, df)
    with pytest.raises(plot.PlotError, match="No rows match the active filters"):
        plot.render_plot(df, {"kind": "bar", "x": "treatment", "y": ["score"], "filters": [{"column": "treatment", "op": "in", "values": ["NONEXISTENT"]}]})


# ------------------------------------------------------------------ export parity


def test_svg_png_pdf_and_pptx_use_same_filtered_rows():
    df = plot.load_table("exp.csv", _many_groups_csv(10, 3).encode())
    spec = {
        "kind": "bar",
        "x": "treatment",
        "y": ["score"],
        "filters": [{"column": "treatment", "op": "in", "values": ["G1", "G2", "G3"]}],
    }
    svg, info = plot.render_plot(df, spec, fmt="svg")
    png, _ = plot.render_plot(df, spec, fmt="png", dpi=100)
    pdf, _ = plot.render_plot(df, spec, fmt="pdf")
    assert b"<svg" in svg and png.startswith(b"\x89PNG") and pdf.startswith(b"%PDF")

    data = plot.chart_data(df, spec)
    assert data is not None
    assert data["categories"] == ["G1", "G2", "G3"]

    pptx_bytes, _notes = export_pptx.plot_to_pptx(df, spec, caption=plot.caption(info, "en"))
    prs = Presentation(io.BytesIO(pptx_bytes))
    chart = prs.slides[0].shapes[0].chart
    assert len(chart.series[0].values) == 3
    assert "Filtered to 9 of 30 rows" in prs.slides[0].notes_slide.notes_text_frame.text


# ------------------------------------------------------------------ chart projects


def test_chart_project_roundtrip_with_filters_and_v1_compat():
    csv = _many_groups_csv(12, 3)
    spec = {
        "kind": "box",
        "x": "treatment",
        "y": ["score"],
        "filters": [{"column": "treatment", "op": "in", "values": ["G1", "G2", "G3", "G4"]}],
    }
    blob = chart_project.dumps(csv, spec, "journal", "lab.csv")
    df, proj = chart_project.loads(blob)
    assert len(df) == 36  # Full raw table preserved!
    assert proj["csv"] == csv
    assert proj["spec"]["filters"] == spec["filters"]

    # Simulate an existing schema v1 project saved without a "filters" key.
    legacy = json.loads(chart_project.dumps(csv, {"kind": "bar", "x": "batch", "y": ["score"]}))
    del legacy["spec"]["filters"]
    df_old, proj_old = chart_project.loads(json.dumps(legacy).encode("utf-8"))
    assert len(df_old) == 36
    assert proj_old["spec"]["filters"] == []


# ------------------------------------------------------------------ CLI


def test_cli_describe_and_repeatable_filter(tmp_path, capsys):
    raw = tmp_path / "exp.csv"
    raw.write_text(_many_groups_csv(12, 3), encoding="utf-8")

    # --describe without -o prints column summary and succeeds
    assert cli.main(["plot", str(raw), "--describe"]) == 0
    out = capsys.readouterr().out
    assert "36 rows x 3 columns" in out
    assert "treatment" in out and "number" in out and "text" in out

    # Neither -o nor --describe fails cleanly
    assert cli.main(["plot", str(raw)]) == 1

    # Repeatable --filter resolves >8 group cap
    svg = tmp_path / "filtered.svg"
    assert cli.main([
        "plot", str(raw), "-o", str(svg),
        "--kind", "box", "--x", "batch", "--y", "score", "--group", "treatment",
        "--filter", "treatment=G1,G2,G3,G4",
        "--filter", "score>=10",
    ]) == 0
    stdout = capsys.readouterr().out
    assert svg.is_file() and b"<svg" in svg.read_bytes()
    assert "Filtered to 12 of 36 rows" in stdout


# ------------------------------------------------------------------ MCP


def test_mcp_plot_table_filters(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    srv = M.build_server()
    tools = {t.name: t for t in asyncio.run(srv.list_tools())}
    assert "filters" in tools["plot_table"].description

    csv_path = tmp_path / "exp.csv"
    csv_path.write_text(_many_groups_csv(12, 3), encoding="utf-8")
    res = asyncio.run(srv.call_tool("plot_table", {
        "table_file": str(csv_path),
        "spec": {"kind": "box", "x": "batch", "y": ["score"], "group": "treatment"},
        "filters": [{"column": "treatment", "op": "in", "values": ["G1", "G2", "G3"]}],
    }))
    assert not getattr(res, "isError", False)
    rep = json.loads(res.content[0].text)
    assert rep["filter"]["kept_rows"] == 9
    assert rep["filter"]["total_rows"] == 36
    assert "Filtered to 9 of 36 rows" in rep["caption"]


# ------------------------------------------------------------------ Server API


def test_server_table_filter_options_and_render_filter_meta():
    csv = _many_groups_csv(12, 3)
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as client:
        r = client.post("/api/plot/table", data={"text": csv})
        assert r.status_code == 200, r.text
        table = r.json()
        assert len(table["columns"]) == 3
        assert table["filter_options"]["treatment"]["values"][:3] == ["G1", "G2", "G3"]
        assert table["filter_options"]["score"]["min"] == 10.0

        r2 = client.post("/api/plot/render", json={
            "csv": table["csv"],
            "spec": {
                "kind": "bar", "x": "treatment", "y": ["score"],
                "filters": [{"column": "treatment", "op": "in", "values": ["G1", "G2"]}],
            },
            "lang": "en",
        })
        assert r2.status_code == 200, r2.text
        body = r2.json()
        assert body["filter"]["kept_rows"] == 6
        assert body["filter"]["total_rows"] == 36
        assert "Filtered to 6 of 36 rows" in body["caption"]["en"]
        assert "筛选后保留 6 / 36 行" in body["caption"]["zh"]


# ------------------------------------------------------------------ Assistant & Offline


def test_prompts_and_offline_filter_parsing():
    assert '"filters"' in prompts.PLOT_SYSTEM

    cols = [
        {"name": "treatment", "type": "text", "unique": 12, "rows": 36, "examples": ["G1", "G2", "G3", "G4"]},
        {"name": "score", "type": "number", "unique": 30, "rows": 36, "examples": [10, 11, 20, 21]},
    ]
    current = {"kind": "box", "x": "treatment", "y": ["score"], "filters": []}

    # Supported offline numeric range
    notes: list[str] = []
    ed = offline.plot_edit("score >= 20", cols, current, notes=notes)
    assert ed["filters"] == [{"column": "score", "op": "range", "min": 20.0, "max": None}]
    assert not notes

    # Supported offline categorical inclusion
    ed2 = offline.plot_edit("only G1, G2", cols, current, notes=notes)
    assert ed2["filters"] == [{"column": "treatment", "op": "in", "values": ["G1", "G2"]}]

    # Supported offline top N
    ed3 = offline.plot_edit("top 15 rows", cols, current, notes=notes)
    assert ed3["filters"] == [{"op": "top_n", "n": 15, "column": None, "by": None}]

    # Clear filters
    ed4 = offline.plot_edit("clear filters", cols, ed2, notes=notes)
    assert ed4["filters"] == []

    # Unparseable filter phrase produces a clear offline note
    notes2: list[str] = []
    offline.plot_edit("filter out the outliers using z-score", cols, current, notes=notes2)
    assert any("could not be fully parsed" in n for n in notes2)

    # suggest_plot in offline mode returns the note
    _spec, info = generate.suggest_plot("filter out outliers", cols, current, cfg={"roles": {"text": {"provider": "mock", "model": "mock"}}})
    assert any("could not be fully parsed" in n for n in info["notes"])
