"""Tests for native small-multiples faceting, grouped statistics, and per-group scatter regressions."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile

import pandas as pd
import pytest

from figwright import chart_project, cli, export_pptx, plot
from figwright.themes import DEFAULT_THEME


def _multi_factor_df() -> pd.DataFrame:
    rows = []
    for tissue, offset in (("Liver", 12.0), ("Kidney", 6.0), ("Brain", 0.0)):
        for dose, d_off in (("Low", 20.0), ("Med", 34.0), ("High", 46.0)):
            for rep in range(4):
                rows.append({
                    "tissue": tissue,
                    "dose": dose,
                    "treatment": "Control",
                    "expression": d_off + offset + rep * 1.4,
                    "conc": 1.0 + rep * 2.5 + (0.0 if dose == "Low" else 4.0 if dose == "Med" else 8.0),
                    "signal": 10.0 + offset + 2.0 * (1.0 + rep * 2.5) + (0.5 if dose == "Med" else 1.0 if dose == "High" else 0.0),
                })
                rows.append({
                    "tissue": tissue,
                    "dose": dose,
                    "treatment": "Treated",
                    "expression": d_off + offset + 22.0 + rep * 1.6,
                    "conc": 1.0 + rep * 2.5 + (0.0 if dose == "Low" else 4.0 if dose == "Med" else 8.0),
                    "signal": 25.0 + offset + 4.2 * (1.0 + rep * 2.5) + (1.0 if dose == "Med" else 2.0 if dose == "High" else 0.0),
                })
    return pd.DataFrame(rows)


def _scatter_grouped_df() -> pd.DataFrame:
    rows = []
    for cell_line, slope, intercept in (("HeLa", 2.5, 5.0), ("HEK293", 5.0, 12.0), ("A549", -1.5, 40.0)):
        for i in range(6):
            x = float(i + 1)
            y = intercept + slope * x + (0.2 if i % 2 == 0 else -0.2)
            rows.append({"cell_line": cell_line, "concentration": x, "signal": y})
    return pd.DataFrame(rows)


@pytest.mark.parametrize("kind", ["bar", "box", "violin", "line", "scatter", "hist"])
def test_facet_col_renders_all_supported_kinds(kind: str) -> None:
    df = _multi_factor_df()
    spec: dict = {"kind": kind, "facet_col": "tissue", "facet_wrap": 3, "title": f"Faceted {kind}"}
    if kind in ("bar", "box", "violin"):
        spec.update(x="dose", y=["expression"], group="treatment", stats=True)
    elif kind == "line":
        spec.update(x="dose", y=["expression"], group="treatment")
    elif kind == "scatter":
        spec.update(x="conc", y=["signal"], group="treatment", fit=True)
    elif kind == "hist":
        spec.update(x="expression", group="treatment")

    svg, info = plot.render_plot(df, spec, fmt="svg")
    assert svg.startswith(b"<?xml") or b"<svg" in svg
    assert len(info["facets"]) == 3
    assert [p["label"] for p in info["facets"]] == ["Liver", "Kidney", "Brain"]
    assert b"Liver" in svg and b"Kidney" in svg and b"Brain" in svg
    assert "Faceted by tissue" in plot.caption(info, "en")
    assert "按「tissue」分面展示" in plot.caption(info, "zh")

    png, _ = plot.render_plot(df, spec, fmt="png", dpi=100)
    assert png.startswith(b"\x89PNG")
    pdf, _ = plot.render_plot(df, spec, fmt="pdf")
    assert pdf.startswith(b"%PDF")


def test_facet_row_and_2d_grid_and_scales() -> None:
    df = _multi_factor_df()
    # 2D grid with one missing cell to ensure graceful empty panel handling
    trimmed = df[~((df["tissue"] == "Brain") & (df["treatment"] == "Treated"))].copy()
    for scales in ("fixed", "free_y", "free"):
        svg, info = plot.render_plot(
            trimmed,
            {"kind": "bar", "x": "dose", "y": ["expression"], "facet_col": "tissue", "facet_row": "treatment", "facet_scales": scales},
            fmt="svg",
        )
        assert b"<svg" in svg
        assert len(info["facets"]) == 6
        empty = [p for p in info["facets"] if p["n"] == 0]
        assert len(empty) == 1
        assert empty[0]["facet_row"] == "Treated"
        assert empty[0]["facet_col"] == "Brain"


def test_facet_cardinality_guardrail_and_disallowed_kinds() -> None:
    many = pd.DataFrame({
        "panel": [f"P{i:02d}" for i in range(17)],
        "cat": ["A"] * 17,
        "val": [float(i + 1) for i in range(17)],
    })
    with pytest.raises(plot.PlotError, match=r"up to 16 panels.*Filter panel"):
        plot.render_plot(many, {"kind": "bar", "x": "cat", "y": ["val"], "facet_col": "panel"})

    df = _multi_factor_df()
    for bad_kind in ("pie", "heatmap"):
        spec = {"kind": bad_kind, "facet_col": "tissue"}
        if bad_kind == "pie":
            spec.update(x="dose", y=["expression"])
        else:
            spec.update(x="dose", y=["expression", "signal"])
        _svg, info = plot.render_plot(df, spec, fmt="svg")
        assert info["spec"]["facet_col"] is None
        assert any("Faceting is not supported" in n for n in info.get("notes", []))


@pytest.mark.parametrize("kind", ["bar", "box", "violin"])
def test_grouped_stats_summaries_and_within_stratum_comparisons(kind: str) -> None:
    df = _multi_factor_df()
    liver = df[df["tissue"] == "Liver"]
    svg, info = plot.render_plot(
        liver,
        {"kind": kind, "x": "dose", "y": ["expression"], "group": "treatment", "stats": True},
        fmt="svg",
    )
    assert b"<svg" in svg
    st = info["stats"]
    assert st["grouped"] is True
    assert len(st["groups"]) == 6  # 3 doses * 2 treatments
    assert all({"name", "category", "group", "n", "mean", "sd", "median"} <= set(g) for g in st["groups"])
    assert len(st["comparisons"]) == 3  # Control vs Treated within Low, Med, High
    assert {c["category"] for c in st["comparisons"]} == {"Low", "Med", "High"}
    assert all(c["p_adj"] >= c["p"] - 1e-12 for c in st["comparisons"])
    assert any(c["stars"] in ("*", "**", "***", "****") for c in st["comparisons"])
    assert "Holm-adjusted" in st["test"]
    assert "Statistics:" in plot.caption(info, "en")
    assert "统计检验：" in plot.caption(info, "zh")


def test_grouped_scatter_per_group_regression_and_ungrouped_preserved() -> None:
    df = _scatter_grouped_df()

    # Ungrouped preserves info["fit"]
    _svg_u, info_u = plot.render_plot(df, {"kind": "scatter", "x": "concentration", "y": ["signal"], "fit": True})
    assert "fit" in info_u
    assert "fits" not in info_u
    assert info_u["fit"]["n"] == len(df)

    # Grouped computes per-group fits in info["fits"]
    svg_g, info_g = plot.render_plot(df, {"kind": "scatter", "x": "concentration", "y": ["signal"], "group": "cell_line", "fit": True})
    assert b"<svg" in svg_g
    assert "fit" not in info_g
    fits = info_g["fits"]
    assert len(fits) == 3
    by_group = {f["group"]: f for f in fits}
    assert by_group["HeLa"]["slope"] == pytest.approx(2.5, abs=0.1)
    assert by_group["HEK293"]["slope"] == pytest.approx(5.0, abs=0.1)
    assert by_group["A549"]["slope"] == pytest.approx(-1.5, abs=0.1)
    assert all(f["n"] == 6 and f["r2"] > 0.95 for f in fits)
    assert "Per-group linear regression" in plot.caption(info_g, "en")
    assert "分组线性回归" in plot.caption(info_g, "zh")


def test_pptx_grouped_scatter_trendlines_and_faceted_png_fallback() -> None:
    df_sc = _scatter_grouped_df()
    spec_sc = {"kind": "scatter", "x": "concentration", "y": ["signal"], "group": "cell_line", "fit": True}
    cd = plot.chart_data(df_sc, spec_sc)
    assert cd is not None and cd["fit"] is True
    pptx_bytes, notes = export_pptx.plot_to_pptx(df_sc, spec_sc)
    assert not any("fit line was left out" in n for n in notes)
    with zipfile.ZipFile(io.BytesIO(pptx_bytes)) as zf:
        chart_xml = zf.read("ppt/charts/chart1.xml").decode("utf-8")
        assert chart_xml.count("<c:trendline>") == 3

    df_fac = _multi_factor_df()
    spec_fac = {"kind": "bar", "x": "dose", "y": ["expression"], "group": "treatment", "facet_col": "tissue"}
    assert plot.chart_data(df_fac, spec_fac) is None
    pptx_fac, notes_fac = export_pptx.plot_to_pptx(df_fac, spec_fac)
    assert any("faceted small-multiples" in n and "300 dpi" in n for n in notes_fac)
    with zipfile.ZipFile(io.BytesIO(pptx_fac)) as zf:
        assert any(name.startswith("ppt/media/image") for name in zf.namelist())


def test_legacy_fwchart_project_loads_without_facet_keys() -> None:
    df = _multi_factor_df()
    csv_text = plot.table_csv(df)
    norm = plot.normalize_spec({"kind": "bar", "x": "dose", "y": ["expression"]}, df)
    legacy_spec = {k: v for k, v in norm.items() if k not in ("facet_col", "facet_row", "facet_wrap", "facet_scales")}
    legacy_project = {
        "app": "figwright-chart",
        "schema": 1,
        "version": "0.3.0",
        "theme": DEFAULT_THEME,
        "source": "legacy.csv",
        "csv_sha256": hashlib.sha256(csv_text.encode("utf-8")).hexdigest(),
        "spec": legacy_spec,
        "csv": csv_text,
    }
    loaded_df, loaded_proj = chart_project.loads(json.dumps(legacy_project).encode("utf-8"))
    assert len(loaded_df) == len(df)
    assert loaded_proj["spec"]["facet_col"] is None
    assert loaded_proj["spec"]["facet_wrap"] == 3
    assert loaded_proj["spec"]["facet_scales"] == "fixed"


def test_cli_and_mcp_faceting(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    df = _multi_factor_df()
    csv_file = tmp_path / "tissues.csv"
    df.to_csv(csv_file, index=False)
    out_svg = tmp_path / "faceted.svg"

    rc = cli.main([
        "plot", str(csv_file), "-o", str(out_svg),
        "--kind", "bar", "--x", "dose", "--y", "expression",
        "--group", "treatment", "--facet", "tissue",
        "--facet-wrap", "3", "--facet-scales", "fixed", "--stats",
    ])
    assert rc == 0
    svg_text = out_svg.read_text(encoding="utf-8")
    assert "Liver" in svg_text and "Kidney" in svg_text and "Brain" in svg_text

    from figwright.mcp_server import build_server

    server = build_server()
    tool = next(t for t in server._tool_manager.list_tools() if t.name == "plot_table")
    res = tool.fn(
        table_file=str(csv_file),
        spec={
            "kind": "bar", "x": "dose", "y": ["expression"],
            "group": "treatment", "facet_col": "tissue", "stats": True,
        },
        name="mcp_faceted",
    )
    report = json.loads(res[0])
    assert len(report["facets"]) == 3
    assert all("stats" in f and len(f["stats"]["comparisons"]) == 3 for f in report["facets"])

    sc_csv = tmp_path / "scatter.csv"
    _scatter_grouped_df().to_csv(sc_csv, index=False)
    res_sc = tool.fn(
        table_file=str(sc_csv),
        spec={"kind": "scatter", "x": "concentration", "y": ["signal"], "group": "cell_line", "fit": True},
        name="mcp_scatter",
    )
    report_sc = json.loads(res_sc[0])
    assert len(report_sc["fits"]) == 3
