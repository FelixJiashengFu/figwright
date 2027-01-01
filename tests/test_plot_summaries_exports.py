"""Tests for live filtered summaries, histogram/volcano analysis, and CSV exports across Web, CLI, and MCP."""

from __future__ import annotations

import asyncio
import csv
import io
import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from figwright import chart_project, cli, plot
from figwright import mcp_server as M
from figwright.plot_filters import PlotError
from figwright.server import create_app

VOLCANO_CSV = "\n".join([
    "gene,group,log2FC,pvalue",
    "BRCA1,A,2.5,1e-6",
    "TP53,A,-2.2,2e-5",
    "MYC,A,1.8,5e-4",
    "EGFR,B,-1.5,0.002",
    "AKT1,A,0.3,0.4",
    "PTEN,B,-0.2,0.5",
    "BAD_P,A,3.0,0",
    "MISS_FC,B,,0.01",
])

HIST_CSV = "\n".join([
    "group,value",
    "Ctrl,10",
    "Ctrl,12",
    "Ctrl,14",
    "Ctrl,16",
    "Ctrl,18",
    "Treat,20",
    "Treat,22",
    "Treat,24",
    "Treat,26",
    "Treat,28",
])


def _read_csv_rows(data: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"))))


def test_describe_includes_numeric_stats_and_missing():
    df = pd.DataFrame({
        "label": ["a", "b", None, "a"],
        "score": [1.0, 2.0, 6.0, None],
        "empty_num": [float("nan"), float("nan"), float("nan"), float("nan")],
    })
    cols = {c["name"]: c for c in plot.describe(df)}

    assert cols["label"]["type"] == "text"
    assert cols["label"]["rows"] == 3
    assert cols["label"]["missing"] == 1
    assert cols["label"]["unique"] == 2
    assert "min" not in cols["label"]

    assert cols["score"]["type"] == "number"
    assert cols["score"]["rows"] == 3
    assert cols["score"]["missing"] == 1
    assert cols["score"]["min"] == 1.0
    assert cols["score"]["max"] == 6.0
    assert cols["score"]["mean"] == 3.0
    assert cols["score"]["median"] == 2.0

    assert cols["empty_num"]["type"] == "number"
    assert cols["empty_num"]["missing"] == 4
    assert cols["empty_num"]["min"] is None
    assert cols["empty_num"]["max"] is None
    assert cols["empty_num"]["mean"] is None
    assert cols["empty_num"]["median"] is None


def test_histogram_analysis_ungrouped_and_grouped():
    df = plot.load_table("hist.csv", HIST_CSV.encode("utf-8"))

    _svg, info = plot.render_plot(df, {"kind": "hist", "x": "value", "bins": 5}, None, "svg")
    analysis = info["analysis"]
    assert analysis["kind"] == "hist"
    assert analysis["bins"] == 5
    overall = analysis["overall"]
    assert overall["n"] == 10
    assert overall["bins"] == 5
    assert overall["min"] == 10.0
    assert overall["max"] == 28.0
    assert overall["mean"] == 19.0
    assert overall["median"] == 19.0
    assert overall["q25"] < overall["median"] < overall["q75"]
    assert overall["sd"] > 0
    assert analysis["groups"] == []

    _svg2, info2 = plot.render_plot(df, {"kind": "hist", "x": "value", "group": "group", "bins": 5}, None, "svg")
    groups = {g["name"]: g for g in info2["analysis"]["groups"]}
    assert set(groups) == {"Ctrl", "Treat"}
    assert groups["Ctrl"]["mean"] == 14.0
    assert groups["Treat"]["mean"] == 24.0


def test_tabular_export_helpers_and_errors():
    df = plot.load_table("volcano.csv", VOLCANO_CSV.encode("utf-8"))
    spec = {
        "kind": "volcano",
        "x": "log2FC",
        "y": ["pvalue"],
        "label": "gene",
        "fc_threshold": 1.0,
        "p_threshold": 0.05,
        "filters": [{"column": "group", "op": "in", "values": ["A"]}],
    }

    csv_bytes, fmeta = plot.export_filtered_csv(df, spec)
    frows = _read_csv_rows(csv_bytes)
    assert fmeta["rows"] == 5
    assert len(frows) == 5
    assert all(r["group"] == "A" for r in frows)

    stats_bytes, smeta = plot.export_stats_csv(df, spec)
    srows = _read_csv_rows(stats_bytes)
    assert smeta["rows"] == 3
    by_cat = {r["category"]: int(r["count"]) for r in srows}
    assert by_cat == {"up": 2, "down": 1, "not_significant": 1}

    hits_bytes, hmeta = plot.export_volcano_hits_csv(df, spec)
    hrows = _read_csv_rows(hits_bytes)
    assert hmeta["rows"] == 3
    assert [r["gene"] for r in hrows] == ["BRCA1", "TP53", "MYC"]
    assert [r["direction"] for r in hrows] == ["up", "down", "up"]

    with pytest.raises(PlotError, match="only available for volcano"):
        plot.export_volcano_hits_csv(df, {"kind": "bar", "x": "group", "y": ["log2FC"]})

    with pytest.raises(PlotError, match="No significant volcano hits"):
        plot.export_volcano_hits_csv(df, {**spec, "fc_threshold": 10.0})

    with pytest.raises(PlotError, match="no computed statistics"):
        plot.export_stats_csv(df, {"kind": "bar", "x": "group", "y": ["log2FC"], "stats": False})

    hist_df = plot.load_table("hist.csv", HIST_CSV.encode("utf-8"))
    hstats_bytes, _ = plot.export_stats_csv(hist_df, {"kind": "hist", "x": "value", "group": "group"})
    hsrows = _read_csv_rows(hstats_bytes)
    assert [r["group"] for r in hsrows] == ["Overall", "Ctrl", "Treat"]


def test_web_render_filtered_table_and_csv_exports():
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as client:
        up = client.post("/api/plot/table", files={"file": ("volcano.csv", VOLCANO_CSV.encode("utf-8"), "text/csv")})
        assert up.status_code == 200
        table = up.json()
        table_id = table["table_id"]
        assert table["rows"] == 8

        filtered_spec = {
            "kind": "volcano",
            "x": "log2FC",
            "y": ["pvalue"],
            "label": "gene",
            "filters": [{"column": "group", "op": "in", "values": ["A"]}],
        }
        r1 = client.post("/api/plot/render", json={"table_id": table_id, "spec": filtered_spec})
        assert r1.status_code == 200
        body = r1.json()
        assert body["counts"] == {"up": 2, "down": 1, "not_significant": 1}
        assert any("Rows left out of the volcano plot: 1" in n for n in body["notes"])
        assert body["table"]["rows"] == 5
        assert body["table"]["total_rows"] == 8
        assert body["table"]["filtered"] is True
        assert len(body["table"]["preview"]["rows"]) == 5
        fc_col = next(c for c in body["table"]["columns"] if c["name"] == "log2FC")
        assert fc_col["min"] == -2.2
        assert fc_col["max"] == 3.0
        assert fc_col["missing"] == 0

        # Clearing filters restores unfiltered table view
        r2 = client.post("/api/plot/render", json={"table_id": table_id, "spec": {**filtered_spec, "filters": []}})
        assert r2.status_code == 200
        assert r2.json()["table"]["rows"] == 8
        assert r2.json()["table"]["filtered"] is False

        # Tabular CSV exports
        for fmt, expected_rows in (("csv", 5), ("stats_csv", 3), ("volcano_hits_csv", 3)):
            exp = client.post("/api/plot/export", json={"table_id": table_id, "spec": filtered_spec, "format": fmt})
            assert exp.status_code == 200, exp.text
            assert "text/csv" in exp.headers["content-type"]
            assert len(_read_csv_rows(exp.content)) == expected_rows

        # .fwchart.json still embeds the complete unfiltered CSV and passes validation
        proj = client.post("/api/plot/export", json={"table_id": table_id, "spec": body["spec"], "format": "project", "source": "volcano.csv"})
        assert proj.status_code == 200
        loaded_df, loaded_proj = chart_project.loads(proj.content)
        assert len(loaded_df) == 8
        assert loaded_proj["spec"]["filters"]


def test_cli_filtered_describe_and_csv_exports(tmp_path, capsys):
    src = tmp_path / "volcano.csv"
    src.write_text(VOLCANO_CSV, encoding="utf-8")

    rc = cli.main(["plot", str(src), "--filter", "group=A", "--describe"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "5 of 8 rows (filtered)" in out
    assert "Min" in out and "Max" in out and "Mean" in out and "Median" in out and "Miss" in out

    f_csv = tmp_path / "filtered.csv"
    s_csv = tmp_path / "stats.csv"
    h_csv = tmp_path / "hits.csv"
    rc2 = cli.main([
        "plot", str(src),
        "--kind", "volcano", "--x", "log2FC", "--y", "pvalue",
        "--filter", "group=A",
        "--export-csv", str(f_csv),
        "--export-stats", str(s_csv),
        "--export-hits", str(h_csv),
    ])
    assert rc2 == 0
    assert len(_read_csv_rows(f_csv.read_bytes())) == 5
    assert len(_read_csv_rows(s_csv.read_bytes())) == 3
    assert [r["gene"] for r in _read_csv_rows(h_csv.read_bytes())] == ["BRCA1", "TP53", "MYC"]


def test_mcp_filtered_describe_counts_and_export(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    server = M.build_server()
    src = tmp_path / "volcano.csv"
    src.write_text(VOLCANO_CSV, encoding="utf-8")
    hist_src = tmp_path / "hist.csv"
    hist_src.write_text(HIST_CSV, encoding="utf-8")

    def call(name, **args):
        res = asyncio.run(server.call_tool(name, args))
        assert not getattr(res, "isError", False), res
        return json.loads(next(c.text for c in res.content if getattr(c, "text", None)))

    desc = call("describe_table", table_file=str(src), filters=[{"column": "group", "op": "in", "values": ["A"]}])
    assert desc["rows"] == 5
    assert desc["filter"]["active"] is True
    fc = next(c for c in desc["columns"] if c["name"] == "log2FC")
    assert fc["min"] == -2.2 and fc["max"] == 3.0 and fc["missing"] == 0

    volc = call("plot_table", table_file=str(src), spec={"kind": "volcano", "x": "log2FC", "y": ["pvalue"], "label": "gene"}, filters=[{"column": "group", "op": "in", "values": ["A"]}])
    assert volc["counts"] == {"up": 2, "down": 1, "not_significant": 1}

    hist = call("plot_table", table_file=str(hist_src), spec={"kind": "hist", "x": "value", "group": "group"})
    assert hist["analysis"]["kind"] == "hist"
    assert len(hist["analysis"]["groups"]) == 2

    exp_hits = call("export_table_data", table_file=str(src), export_kind="volcano_hits_csv", spec={"kind": "volcano", "x": "log2FC", "y": ["pvalue"], "label": "gene"}, filters=[{"column": "group", "op": "in", "values": ["A"]}])
    assert exp_hits["rows"] == 3
    assert Path(exp_hits["saved"]).is_file()
    assert [r["gene"] for r in _read_csv_rows(Path(exp_hits["saved"]).read_bytes())] == ["BRCA1", "TP53", "MYC"]
