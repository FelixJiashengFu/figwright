"""What the workbench asks the server for: template previews, the PRISMA check, chart analyses."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from figwright.examples import TEMPLATE_FORMS
from figwright.server import create_app
from figwright.themes import THEMES

PREVIEWED = [t["id"] for t in TEMPLATE_FORMS if t["type"] in ("builder", "plot")]


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as c:
        yield c


@pytest.mark.parametrize("tid", PREVIEWED)
def test_every_template_has_a_preview(client, tid):
    r = client.get(f"/api/templates/{tid}/preview.svg", params={"lang": "en"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml")
    assert "<svg" in r.text and "<script" not in r.text
    assert "default-src 'none'" in r.headers["content-security-policy"]


def test_previews_follow_the_language_and_the_style(client):
    def get(**params):
        return client.get("/api/templates/abstract/preview.svg", params=params).text

    assert "Problem" in get(lang="en") and "问题" in get(lang="zh")
    first, second = sorted(THEMES)[:2]
    assert get(theme=first) != get(theme=second)


def test_unknown_templates_are_refused(client):
    for tid in ("nope", "illustration", "..%2f..%2fetc"):
        assert client.get(f"/api/templates/{tid}/preview.svg").status_code == 404


def test_prisma_check_answers_without_drawing(client):
    content = {"sources": [{"name": "PubMed", "n": 820}, {"name": "Embase", "n": 640}], "duplicates": 410, "screened": 1050}
    out = client.post("/api/prisma/check", json={"content": content}).json()
    assert out["warnings"] == [] and out["numbers"]["screened"] == 1050
    out = client.post("/api/prisma/check", json={"content": {**content, "screened": 1145}}).json()
    assert len(out["warnings"]) == 1 and "1145" in out["warnings"][0]
    assert client.post("/api/prisma/check", json={"content": "PubMed"}).status_code == 400


def test_prisma_diagram_keeps_the_names_it_was_given(client):
    # The form used to send lists as text, and the diagram lost every database and reason.
    content = {"sources": [{"name": "Web of Science", "n": 300}], "excluded_reports": [{"reason": "Wrong population", "n": 7}]}
    r = client.post("/api/template", json={"kind": "prisma", "content": {**content, "lang": "en"}})
    assert r.status_code == 200, r.text
    texts = " ".join(n.get("text") or "" for n in r.json()["scene"]["nodes"])
    assert "Web of Science" in texts and "Wrong population" in texts


def test_render_route_returns_the_analysis(client):
    csv = "weeks,relapse,arm\n" + "\n".join(f"{t},{e},{a}" for t, e, a in [(1, 1, "a"), (4, 1, "a"), (6, 0, "a"), (5, 1, "b"), (9, 1, "b"), (12, 0, "b")])
    r = client.post("/api/plot/render", json={"csv": csv, "spec": {"kind": "survival"}})
    assert r.status_code == 200, r.text
    assert r.json()["analysis"]["logrank"]["df"] == 1
