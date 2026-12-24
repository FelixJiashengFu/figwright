"""Proofs are standalone drawings. Never put a project, comments or source rows in the archive."""

import hashlib
import io
import json
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from figwright import __version__, chart_project, cli, render, variants
from figwright.export_share import ExportError
from figwright.server import create_app
from figwright.themes import THEMES


def inspect_proofs(data, kind, themes, excludes):
    with ZipFile(io.BytesIO(data)) as z:
        manifest = json.loads(z.read("manifest.json"))
        assert manifest["figwright"] == __version__ and manifest["kind"] == kind
        assert len(z.namelist()) == len(themes) + 1
        assert [p["theme"] for p in manifest["proofs"]] == themes
        for i, entry in enumerate(manifest["proofs"], 1):
            key = entry["theme"]
            assert entry["file"] == f"{i:02}-{key}.svg"
            data = z.read(entry["file"])
            assert hashlib.sha256(data).hexdigest() == entry["sha256"]
            assert ElementTree.fromstring(data).tag.endswith("}svg")
            assert THEMES[key]["bg"].encode() in data
            assert render.extract_scene_from_svg(data.decode()) is None
            for text in excludes:
                assert text not in data


def test_proofs_omit_notes_and_private_metadata(flow, tmp_path):
    flow["nodes"].append({"id": "note", "type": "note", "text": "UNPUBLISHED", "x": 1, "y": 1, "w": 200, "h": 60})
    flow["meta"]["private"] = "REVIEWER"
    source = tmp_path / "editable.json"
    original = json.dumps(flow)
    source.write_text(original, encoding="utf-8")
    out = tmp_path / "proofs.zip"
    themes = ["proof", "aurora", "atlas"]
    assert cli.main(["proofs", str(source), "--themes", *themes, "-o", str(out)]) == 0
    inspect_proofs(out.read_bytes(), "figure", themes, [b"UNPUBLISHED", b"REVIEWER"])
    assert source.read_text("utf-8") == original
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as c:
        r = c.post("/api/styles/proofs", json={"scene": flow, "themes": themes})
        assert r.headers["content-type"] == "application/zip"
        inspect_proofs(r.content, "figure", themes, [b"UNPUBLISHED", b"REVIEWER"])


def test_chart_proofs_use_theme_colors_without_embedding_csv(tmp_path):
    csv = "x,y,ignored\n1,1,UNPUBLISHED\n2,4,PRIVATE\n"
    spec = {"kind": "line", "x": "x", "y": ["y"], "palette": "viridis", "colors": ["#ab12cd"]}
    themes = ["orchid", "slate"]
    source = tmp_path / "data.fwchart.json"
    source.write_bytes(chart_project.dumps(csv, spec, "ink", "source-name"))
    out = tmp_path / "chart.zip"
    assert cli.main(["proofs", str(source), "--themes", *themes, "-o", str(out)]) == 0
    excludes = [b"UNPUBLISHED", b"PRIVATE", b"source-name", b"#ab12cd"]
    inspect_proofs(out.read_bytes(), "chart", themes, excludes)
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as c:
        r = c.post("/api/styles/proofs", json={"csv": csv, "spec": spec, "themes": themes})
        inspect_proofs(r.content, "chart", themes, excludes)
        assert c.post("/api/styles/proofs", json={"csv": csv, "scene": {}, "themes": themes}).status_code == 400
        assert c.post("/api/import", files={"file": (source.name, source.read_bytes())}).status_code == 400


@pytest.mark.parametrize("names", [None, "ink", [], ["ink", "ink"], [None], [{}], ["../bad"], list(THEMES)[:7]])
def test_invalid_proof_requests(names, flow):
    with pytest.raises(ExportError):
        variants.svg_proofs(names, scene=flow)


def test_archive_size_is_bounded(monkeypatch, flow):
    monkeypatch.setattr(variants, "MAX_BYTES", 12)
    with pytest.raises(ExportError, match="64 MiB"):
        variants.svg_proofs(["journal"], scene=flow)


def test_release_example_reproduces_the_observations():
    from pathlib import Path

    from figwright import plot

    root = Path(__file__).resolve().parents[1]
    frame, project = chart_project.loads((root / "examples/mauna-loa.fwchart.json").read_bytes())
    table = root / "src/figwright/data/mauna-loa-co2-2024-2026.csv"
    assert frame.equals(plot.load_table(table.name, table.read_bytes()))
    data = plot.chart_data(frame, project["spec"], project["theme"])
    assert [len(row["values"]) for row in data["series"]] == [12, 12, 10]
    assert project["spec"]["width"] * 25.4 == pytest.approx(183)
