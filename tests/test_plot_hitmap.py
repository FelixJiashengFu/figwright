"""Tests for SVG hit-map metadata across all 9 chart kinds, clean exports, and /api/plot/rows."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from figwright import plot, plot_hitmap
from figwright.server import create_app


def _svg_viewbox(svg_bytes: bytes) -> list[float]:
    m = re.search(rb'viewBox="([^"]+)"', svg_bytes)
    assert m, "SVG missing viewBox"
    return [float(x) for x in m.group(1).decode("ascii").split()]


def test_hitmap_viewbox_matches_matplotlib_svg():
    df = pd.DataFrame({"x": [1, 2, 3, 4], "y": [2.0, 4.5, 3.1, 6.2]})
    svg, info = plot.render_plot(df, {"kind": "scatter", "x": "x", "y": ["y"]}, include_hitmap=True)
    hm = info["hitmap"]
    assert hm is not None
    vb = _svg_viewbox(svg)
    assert hm["viewBox"][2] == pytest.approx(vb[2], abs=0.5)
    assert hm["viewBox"][3] == pytest.approx(vb[3], abs=0.5)
    assert len(hm["items"]) == 4
    assert [it["row"] for it in hm["items"]] == [0, 1, 2, 3]


@pytest.mark.parametrize("kind", ["bar", "box", "violin"])
def test_bar_box_violin_hitmap_has_points_and_summary_bars(kind: str):
    df = pd.DataFrame({
        "group": ["A", "A", "A", "B", "B", "B"],
        "val": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
    })
    _svg, info = plot.render_plot(df, {"kind": kind, "x": "group", "y": ["val"], "points": True}, include_hitmap=True)
    hm = info["hitmap"]
    assert hm["kind"] == kind
    assert hm["mode"] == "mixed"
    pts = [it for it in hm["items"] if it["t"] == "point"]
    bars = [it for it in hm["items"] if it["t"] == "bar"]
    assert len(pts) == 6
    assert {pt["row"] for pt in pts} == {0, 1, 2, 3, 4, 5}
    assert len(bars) == 2
    assert all(len(b["bbox"]) == 4 for b in bars)


def test_line_hitmap_maps_exact_row_indices():
    df = pd.DataFrame({
        "year": ["2024", "2024", "2025", "2025"],
        "month": [1, 2, 1, 2],
        "co2": [422.8, 424.5, 426.1, 427.9],
    })
    _svg, info = plot.render_plot(df, {"kind": "line", "x": "month", "y": ["co2"], "group": "year"}, include_hitmap=True)
    hm = info["hitmap"]
    assert hm["kind"] == "line"
    assert len(hm["items"]) == 4
    by_row = {it["row"]: it for it in hm["items"]}
    assert set(by_row) == {0, 1, 2, 3}
    assert by_row[3]["series"] == "2025"


def test_hist_hitmap_exposes_bin_edges_and_counts():
    df = pd.DataFrame({"x": [1.0, 1.5, 2.2, 2.8, 5.0, 5.1, 5.9]})
    _svg, info = plot.render_plot(df, {"kind": "hist", "x": "x", "bins": 4}, include_hitmap=True)
    hm = info["hitmap"]
    assert hm["kind"] == "hist"
    assert hm["mode"] == "bars"
    assert sum(int(next(f["v"] for f in it["fields"] if f["k"] == "Count")) for it in hm["items"]) == 7


def test_pie_hitmap_exposes_sub_3_percent_wedges():
    df = pd.DataFrame({
        "cat": ["Major", "Minor", "Tiny"],
        "val": [95.0, 4.0, 1.0],
    })
    _svg, info = plot.render_plot(df, {"kind": "pie", "x": "cat", "y": ["val"]}, include_hitmap=True)
    hm = info["hitmap"]
    assert hm["kind"] == "pie"
    assert hm["mode"] == "wedges"
    tiny = next(w for w in hm["items"] if w["label"] == "Tiny")
    assert tiny["pct"] == pytest.approx(1.0, abs=0.05)
    assert tiny["row"] == 2
    assert any(f["k"] == "%" and "1.00%" in f["v"] for f in tiny["fields"])


def test_dense_heatmap_hitmap_uses_constant_time_grid():
    rng = np.random.default_rng(7)
    nrows, ncols = 60, 14  # > 45 rows and > 12x12 cells
    data = {"gene": [f"GENE_{i + 1}" for i in range(nrows)]}
    for c in range(ncols):
        data[f"S{c + 1}"] = rng.normal(loc=10 + c, scale=2.0, size=nrows)
    df = pd.DataFrame(data)
    _svg, info = plot.render_plot(
        df,
        {"kind": "heatmap", "x": "gene", "y": [f"S{c + 1}" for c in range(ncols)], "zscore": True},
        include_hitmap=True,
    )
    hm = info["hitmap"]
    assert hm["kind"] == "heatmap"
    assert hm["mode"] == "heatmap"
    assert hm["items"] == []  # no per-cell coordinate list
    grid = hm["grid"]
    assert grid["nrows"] == 60
    assert grid["ncols"] == 14
    assert grid["rows"][55] == "GENE_56"
    assert grid["row_indices"][55] == 55
    assert grid["raw"][55][0] is not None
    assert grid["zscore"][55][0] is not None


def test_volcano_hitmap_includes_unlabeled_hits():
    df = pd.DataFrame({
        "gene": [f"G{i}" for i in range(30)],
        "log2fc": [2.5 if i < 15 else (-2.5 if i < 20 else 0.1) for i in range(30)],
        "pval": [10 ** (-(2 + i * 0.2)) if i < 20 else 0.5 for i in range(30)],
    })
    _svg, info = plot.render_plot(
        df,
        {"kind": "volcano", "x": "log2fc", "y": ["pval"], "label": "gene", "top_labels": 4},
        include_hitmap=True,
    )
    hm = info["hitmap"]
    assert hm["kind"] == "volcano"
    assert len(hm["items"]) == 30
    g12 = next(it for it in hm["items"] if it["label"] == "G12")
    assert g12["row"] == 12
    assert g12["series"] == "up"


def test_scatter_hitmap_bounded_on_20k_rows():
    rng = np.random.default_rng(1)
    n = 20_000
    df = pd.DataFrame({"x": rng.normal(size=n), "y": rng.normal(size=n)})
    _svg, info = plot.render_plot(df, {"kind": "scatter", "x": "x", "y": ["y"]}, include_hitmap=True)
    hm = info["hitmap"]
    assert hm["total_plotted"] == n
    assert hm["sampled"] is True
    assert len(hm["items"]) <= plot_hitmap.MAX_HITMAP_POINTS


def test_render_vs_export_and_paginated_rows_api():
    app = create_app()
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    csv_lines = ["gene,x,y"] + [f"Gene_{i + 1},{i},{i * 1.5}" for i in range(40)]
    csv_text = "\n".join(csv_lines)

    res_table = client.post("/api/plot/table", data={"text": csv_text})
    assert res_table.status_code == 200
    table_id = res_table.json()["table_id"]

    # /api/plot/render returns hitmap
    spec = {"kind": "scatter", "x": "x", "y": ["y"]}
    res_render = client.post("/api/plot/render", json={"table_id": table_id, "spec": spec, "lang": "en"})
    assert res_render.status_code == 200
    body = res_render.json()
    assert body["hitmap"] is not None
    assert len(body["hitmap"]["items"]) == 40

    # /api/plot/export omits hitmap and produces clean SVG/PNG/PDF/PPTX
    for fmt in ("svg", "png", "pdf", "pptx"):
        res_exp = client.post("/api/plot/export", json={"table_id": table_id, "spec": spec, "format": fmt})
        assert res_exp.status_code == 200
        assert len(res_exp.content) > 100
        if fmt == "svg":
            svg_txt = res_exp.content.decode("utf-8")
            assert "hit-ring" not in svg_txt
            assert "chart-tooltip" not in svg_txt
            assert "hitmap" not in svg_txt

    # /api/plot/image omits hitmap
    res_img = client.post("/api/plot/image", json={"table_id": table_id, "spec": spec})
    assert res_img.status_code == 200
    assert "hitmap" not in res_img.json()

    # /api/plot/rows pagination beyond row 12
    res_p2 = client.post("/api/plot/rows", json={"table_id": table_id, "page": 2, "page_size": 10})
    assert res_p2.status_code == 200
    p2 = res_p2.json()
    assert p2["total_rows"] == 40
    assert p2["page"] == 2
    assert p2["rows"][0]["index"] == 10
    assert p2["rows"][0]["values"][0] == "Gene_11"

    # /api/plot/rows search
    res_search = client.post("/api/plot/rows", json={"table_id": table_id, "query": "gene_29", "page_size": 10})
    assert res_search.status_code == 200
    sr = res_search.json()
    assert sr["matched_rows"] == 1
    assert sr["rows"][0]["index"] == 28

    # /api/plot/rows jump-to-row by 0-based index
    res_jump = client.post("/api/plot/rows", json={"table_id": table_id, "row": 33, "page_size": 10})
    assert res_jump.status_code == 200
    jp = res_jump.json()
    assert jp["target_found"] is True
    assert jp["page"] == 4
    assert any(r["index"] == 33 for r in jp["rows"])
