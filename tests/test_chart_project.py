"""Portable, data-bearing chart projects shared by the app and CLI."""

import hashlib
import io
import json

import pytest
from fastapi.testclient import TestClient
from pptx import Presentation

from figwright import __version__, chart_project, cli, plot
from figwright.server import create_app
from figwright.themes import THEMES


@pytest.mark.parametrize("kind", plot.KINDS)
def test_project_reopens_with_render_settings_and_complete_data(kind, wide_csv):
    more = {"survival": ("time,event", "5,1"), "forest": ("low,high", "-99,99")}.get(kind)
    if more:  # these two kinds need columns the shared table does not have
        head, *rows = wide_csv.splitlines()
        wide_csv = "\n".join([f"{head},{more[0]}", *(f"{row},{more[1]}" for row in rows)]) + "\n"
    spec = {
        "kind": kind, "title": "图 A", "colors": ["#0a2a32", None, "#c04d7a"],
        "width": 3.5, "height": 2.3, "line_style": "contrast", "grid": "both",
        "font_size": 9, "line_width": 1.25, "marker_size": 5,
    }
    data = chart_project.dumps(wide_csv, spec, "blueprint", "本地试验")
    df, project = chart_project.loads(data)
    assert len(df) == 14  # The app preview stops at row 12.
    assert project["spec"] == plot.normalize_spec(spec, df)
    assert project["spec"]["colors"] == spec["colors"]
    assert project["source"] == "本地试验"
    assert project["version"] == __version__
    assert project["theme"] == "blueprint"
    assert project["csv"] == wide_csv
    assert project["csv_sha256"] == hashlib.sha256(wide_csv.encode()).hexdigest()


@pytest.mark.parametrize("field,value", [
    ("schema", 2), ("schema", True), ("theme", "absent"), ("theme", []),
    ("app", "figwright"), ("spec", []), ("spec", {"kind": "line"}),
    ("version", None), ("source", "x" * 1025), ("source", ["https://example.com"]),
    ("csv", "x,y\n0,1"), ("csv_sha256", None),
])
def test_project_rejects_incompatible_files(table_csv, field, value):
    project = json.loads(chart_project.dumps(table_csv, {}))
    project[field] = value
    with pytest.raises(plot.PlotError):
        chart_project.loads(json.dumps(project).encode())


@pytest.mark.parametrize("data", [b"[1]", b"{}", b"not json", b"\x80", b"[" * 2000 + b"]" * 2000])
def test_malformed_projects_get_a_readable_error(data):
    with pytest.raises(plot.PlotError):
        chart_project.loads(data)


def test_refuses_reinterpreted_settings_and_missing_columns(table_csv):
    project = json.loads(chart_project.dumps(table_csv, {"x": "group", "y": ["value"]}))
    for changes in ({"y": ["unknown"]}, {"width": 10000}, {"colors": ["not a color"]}, {"fit": "no"}):
        tampered = {**project, "spec": {**project["spec"], **changes}}
        with pytest.raises(plot.PlotError):
            chart_project.loads(json.dumps(tampered).encode())
    with pytest.raises(plot.PlotError):
        chart_project.dumps(table_csv, {"x": "oops"})


def test_project_and_embedded_csv_have_independent_size_limits(monkeypatch, table_csv):
    data = chart_project.dumps(table_csv, {})
    monkeypatch.setattr(chart_project, "MAX_BYTES", len(data) - 1)
    with pytest.raises(plot.PlotError, match="40 MiB"):
        chart_project.loads(data)
    with pytest.raises(plot.PlotError, match="40 MiB"):
        chart_project.dumps(table_csv, {})
    monkeypatch.setattr(chart_project, "MAX_BYTES", len(data))
    monkeypatch.setattr(plot, "MAX_BYTES", 8)
    with pytest.raises(plot.PlotError, match="table is larger"):
        chart_project.loads(data)


@pytest.mark.parametrize("table", [
    '"time (s)"\n10\n11\n', '"|label",signal\nNA,3\n"a, b",2',
    '"A\tB",signal\nNA,3\nb,2', '"part;two;units",signal\nNA,3\nb,2',
])
def test_ambiguous_headers_survive_cleaned_csv_and_project_round_trip(table):
    original = plot.load_table("data.csv", table.encode())
    spec = {"kind": "hist" if len(original.columns) == 1 else "bar"}
    project = chart_project.dumps(plot.table_csv(original), spec)
    reloaded, _ = chart_project.loads(project)
    assert original.equals(reloaded)


def test_cli_to_browser_to_native_chart(tmp_path, wide_csv, capsys):
    raw = tmp_path / "table.csv"
    raw.write_text(wide_csv, encoding="utf-8")
    path = tmp_path / "signal.fwchart.json"
    svg = tmp_path / "signal.svg"
    assert cli.main(["plot", str(raw), "-o", str(svg), "--theme", "blueprint", "--kind", "line",
                     "--x", "conc", "--y", "signal", "--error", "none", "--save-project", str(path)]) == 0
    assert "complete imported table" in capsys.readouterr().err
    assert THEMES["blueprint"]["bg"] in svg.read_text("utf-8")
    raw.unlink()  # The project must reopen without the original CSV.
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as client:
        r = client.post("/api/plot/table", files={"file": (path.name, path.read_bytes())})
        assert r.status_code == 200, r.text
        table = r.json()
        assert table["rows"] == 14 and len(table["preview"]["rows"]) == 12
        project = table["project"]
        assert project["source"] == "table.csv" and str(tmp_path) not in path.read_text("utf-8")
        assert project["theme"] == "blueprint"
        assert project["spec"]["error"] is None
        project["spec"]["title"] = "Signal"
        project["source"] = "https://example.org/data"
        response = client.post("/api/plot/export", json={"format": "project", "csv": table["csv"], **project})
        assert response.status_code == 200, response.text
        assert "Signal.fwchart.json" in response.headers["Content-Disposition"]
        path.write_bytes(response.content)
        assert client.post("/api/plot/table", files={"file": (path.name, b"{}")}).status_code == 400
        assert client.post("/api/plot/export", json={"format": "project", "csv": wide_csv, "theme": "nope"}).status_code == 400
    out = tmp_path / "signal.pptx"
    copy = tmp_path / "variant.fwchart.json"
    assert cli.main(["plot", str(path), "-o", str(out), "--theme", "journal", "--spec", '{"font_size":9}',
                     "--save-project", str(copy)]) == 0
    chart = Presentation(io.BytesIO(out.read_bytes())).slides[0].shapes[0].chart
    assert len(chart.series) == 1
    assert len(chart.series[0].values) == 14
    _, saved = chart_project.loads(copy.read_bytes())
    assert saved["theme"] == "journal" and saved["spec"]["font_size"] == 9
    assert saved["spec"]["kind"] == "line" and saved["spec"]["title"] == "Signal"
    assert saved["source"] == "https://example.org/data"
    assert saved["csv"] == table["csv"]


def test_cli_project_source_and_input_guards(tmp_path, table_csv, capsys):
    raw = tmp_path / "study.csv"
    raw.write_text(table_csv, encoding="utf-8")
    out = tmp_path / "chart.svg"
    project = tmp_path / "my.fwchart.json"
    args = ["plot", str(raw), "-o", str(out)]
    assert cli.main([*args, "--save-project", str(project), "--source", "Dataset 1"]) == 0
    before = project.read_bytes()
    assert json.loads(before)["source"] == "Dataset 1"
    assert cli.main(["plot", str(project), "-o", str(out), "--save-project", str(project)]) == 1
    assert before == project.read_bytes()
    assert cli.main(["plot", str(project), "-o", str(out), "--sheet", "2"]) == 1
    assert cli.main([*args, "--save-project", str(tmp_path / "chart.json")]) == 1
    assert cli.main([*args, "--spec", "[]"]) == 1
    assert cli.main(["export", str(project), "-o", str(out)]) == 1
    assert "figwright plot" in capsys.readouterr().err


def test_cli_archives_one_worksheet_and_names_its_source(tmp_path):
    from openpyxl import Workbook

    book = Workbook()
    book.active.title = "Data"
    book.active.append(["Sample", "R"])
    book.active.append(["A", 15])
    book.active.append(["B", 25])
    book.create_sheet("Unrelated").append(["Other worksheet"])
    source = tmp_path / "assay.xlsx"
    book.save(source)
    path = tmp_path / "plot.fwchart.json"
    assert cli.main(["plot", str(source), "-o", str(tmp_path / "plot.svg"), "--save-project", str(path)]) == 0
    df, project = chart_project.loads(path.read_bytes())
    assert project["source"] == "assay.xlsx · Data"
    assert df["R"].tolist() == [15, 25]
    assert "Other worksheet" not in project["csv"]


@pytest.mark.parametrize("name", ["file.fwchart (1).json", "file.FWCHART 2.JSON", "renamed.json"])
def test_browser_copies_and_renamed_json_work_in_both_commands_and_the_app(tmp_path, table_csv, name):
    from zipfile import ZipFile

    project = chart_project.dumps(table_csv, {"kind": "bar", "y": ["value"]}, "blueprint")
    path = tmp_path / name
    path.write_bytes(project)
    svg, proofs = tmp_path / "output.svg", tmp_path / "comparison.zip"
    assert cli.main(["plot", str(path), "-o", str(svg)]) == 0
    assert THEMES["blueprint"]["bg"] in svg.read_text("utf-8")
    assert cli.main(["proofs", str(path), "-o", str(proofs), "--themes", "ink"]) == 0
    with ZipFile(proofs) as archive:
        assert json.loads(archive.read("manifest.json"))["kind"] == "chart"
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as client:
        response = client.post("/api/plot/table", files={"file": (name, project)})
        assert response.status_code == 200, response.text
        assert response.json()["project"]["theme"] == "blueprint"


def test_project_detection_preserves_normal_json_tables_and_nested_app_values(tmp_path):
    assert chart_project.is_project("file.fwchart (10).json")
    assert chart_project.is_project("file.fwchart 3.json")
    assert chart_project.is_project("plain.json", b'\xef\xbb\xbf { "schema": 1, "app": "figwright-chart" }')
    assert not chart_project.is_project("plain.json", b'{"details": {"app": "figwright-chart"}}')
    assert not chart_project.is_project("plain.csv", b'{"app": "figwright-chart"}')
    raw = b'[{"app": "figwright-chart", "value": 2}, {"app": "other", "value": 6}]'
    assert not chart_project.is_project("table.json", raw)
    table = tmp_path / "table.json"
    table.write_bytes(raw)
    assert cli.main(["plot", str(table), "-o", str(tmp_path / "output.svg")]) == 0
