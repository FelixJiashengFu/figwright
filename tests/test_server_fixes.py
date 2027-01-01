"""Behaviour of the engine and its API that once went wrong without saying so."""

from __future__ import annotations

import io
import json
import re
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from PIL import Image
from pptx import Presentation

from figwright import config, export_share, generate, plot, prompts, render
from figwright.builders.prisma import MAX_ROWS, label, prisma_check
from figwright.examples import TEMPLATE_FORMS
from figwright.routers.charts import _KIND_ZH
from figwright.scene import normalize_scene
from figwright.server import create_app
from figwright.themes import THEMES

WEB = Path(__file__).parents[1] / "src/figwright/web"
SURVIVAL = "months,status,arm\n" + "\n".join(f"{i},{i % 2},{'A' if i < 7 else 'B'}" for i in range(1, 13))


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as c:
        yield c


def ok(response):
    assert response.status_code == 200, response.text
    return response


def download_name(response) -> str:
    return unquote(re.search(r"filename\*=UTF-8''(\S+)", response.headers["content-disposition"])[1])


# ------------------------------------------------------------------ settings
def test_a_settings_file_held_by_another_program_is_tried_again(monkeypatch):
    real, refused = config.os.replace, []

    def replace(src, dst):
        if len(refused) < 3:
            refused.append(dst)
            raise PermissionError(5, "Access is denied")
        real(src, dst)

    monkeypatch.setattr(config.os, "replace", replace)
    config.patch_config({"lang": "en"})
    assert len(refused) == 3 and config.load_config()["lang"] == "en"


def test_the_page_can_tell_a_chosen_language_from_the_default(client):
    assert client.get("/api/meta").json()["lang_chosen"] is False
    ok(client.put("/api/config", json={"house_style": {"fontSize": 14}}))  # saving something else is not a choice
    meta = client.get("/api/meta").json()
    assert meta["lang"] == "zh" and meta["lang_chosen"] is False
    ok(client.put("/api/config", json={"lang": "zh"}))
    assert client.get("/api/meta").json()["lang_chosen"] is True


@pytest.mark.parametrize("raw", ['{"providers": {"openai": {"api_key": "sk-keep-me"', "[]", '"text"', "null"])
def test_damaged_config_fails_closed_on_write_and_stays_readable_for_defaults(client, raw):
    cpath = config.config_path()
    cpath.parent.mkdir(parents=True, exist_ok=True)
    cpath.write_text(raw, encoding="utf-8")

    with pytest.raises(config.ConfigError):
        config.load_config(strict=True)
    with pytest.raises(config.ConfigError):
        config.patch_config({"lang": "en"})
    assert cpath.read_text(encoding="utf-8") == raw

    put = client.put("/api/config", json={"lang": "en"})
    assert put.status_code == 400 and put.json()["error"]["code"] == "config"
    assert cpath.read_text(encoding="utf-8") == raw

    # Read-only callers remain resilient and fall back to defaults.
    assert config.load_config()["lang"] == "zh"
    assert ok(client.get("/api/config")).json()["lang"] == "zh"
    assert ok(client.get("/api/meta")).json()["lang"] == "zh"


def test_unreadable_config_fails_closed_without_wiping_saved_keys(client, monkeypatch):
    config.patch_config({"providers": {"openai": {"api_key": "sk-keep-this-key-1234"}}})
    cpath = config.config_path()
    original = cpath.read_text(encoding="utf-8")
    real_read_text = Path.read_text

    def fail_config(self, *args, **kwargs):
        if self == cpath:
            raise OSError("disk read failed")
        return real_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", fail_config)
    with pytest.raises(config.ConfigError):
        config.patch_config({"lang": "en"})
    put = client.put("/api/config", json={"lang": "en"})
    assert put.status_code == 400 and put.json()["error"]["code"] == "config"

    monkeypatch.setattr(Path, "read_text", real_read_text)
    assert cpath.read_text(encoding="utf-8") == original
    assert config.provider_settings(config.load_config(), "openai")["api_key"] == "sk-keep-this-key-1234"


def test_missing_config_initializes_cleanly_on_patch(client):
    cpath = config.config_path()
    assert not cpath.exists()
    out = ok(client.put("/api/config", json={"lang": "en"})).json()
    assert out["lang"] == "en" and cpath.is_file()


def test_damaged_versions_endpoints_return_500_and_preserve_file(client, tiny_scene):
    pid = ok(client.post("/api/projects", json={"name": "vtest", "scene": tiny_scene})).json()["id"]
    vpath = config.projects_dir() / f"{pid}.versions.json"
    raw = '[{"rev": 1, "scene":'
    vpath.write_text(raw, encoding="utf-8")

    snap = client.post(f"/api/projects/{pid}/versions", json={"label": "new"})
    assert snap.status_code == 500 and snap.json()["error"]["code"] == "damaged"
    assert vpath.read_text(encoding="utf-8") == raw

    save = client.put(f"/api/projects/{pid}", json={"scene": tiny_scene, "snapshot": True, "label": "before"})
    assert save.status_code == 500 and save.json()["error"]["code"] == "damaged"
    assert vpath.read_text(encoding="utf-8") == raw

    listed = client.get(f"/api/projects/{pid}/versions")
    assert listed.status_code == 500 and listed.json()["error"]["code"] == "damaged"
    assert vpath.read_text(encoding="utf-8") == raw


# -------------------------------------------------------------------- PRISMA
def test_the_prisma_form_uses_the_words_of_the_figure(client):
    fields = next(t for t in TEMPLATE_FORMS if t["id"] == "prisma")["fields"]
    content = {"identified": [{"name": "PubMed", "n": 100}], "excluded_reports": [{"reason": "x", "n": 1}], "included_reports": 5, "included_studies": 4}
    for lang in ("zh", "en"):
        scene = ok(client.post("/api/template", json={"kind": "prisma", "content": {**content, "lang": lang}})).json()["scene"]
        drawn = "\n".join(n.get("text") or "" for n in scene["nodes"])
        for field in fields:
            assert field["label"][lang] in drawn, field["id"]
    assert label("duplicates", "zh") == "重复记录"


def test_every_prisma_row_is_counted_drawn_or_refused():
    rows = [{"name": f"Database {i}", "n": 10} for i in range(13)]
    assert prisma_check({"identified": rows})[0]["identified_total"] == 130
    drawn = generate.BUILDERS["prisma"]({"identified": rows})
    assert "Database 12 (n = 10)" in next(n["text"] for n in drawn["nodes"] if n["id"] == "identified")
    with pytest.raises(ValueError, match="61 rows were given"):
        prisma_check({"identified": [{"name": f"D{i}", "n": 1} for i in range(MAX_ROWS + 1)]})
    long = "Records found by hand in the reference lists of the included studies and of earlier reviews, 1990-2024"
    assert prisma_check({"identified": [{"name": long, "n": 1}]})[0]["sources"] == [(long, 1)]
    numbers, warnings = prisma_check({"identified": [{"name": "x" * 300, "n": 1}]})
    assert numbers["sources"][0][0].endswith("…") and any("was shortened" in w for w in warnings)


@pytest.mark.parametrize("bad", [10**400, "9" * 5000, "²", "①", -50, 12.5, "-50"])
def test_an_unusable_prisma_count_is_named(client, bad):
    out = ok(client.post("/api/prisma/check", json={"content": {"duplicates": bad}}))
    assert out.headers["cache-control"] == "no-store"
    assert out.json()["problems"] == 1 and out.json()["warnings"][0].startswith("Duplicate records removed: '")
    refused = client.post("/api/template", json={"kind": "prisma", "content": {"duplicates": bad}})
    assert refused.status_code == 400 and "Give a whole number of 0 or more." in refused.json()["error"]["message"]


def test_a_prisma_count_needs_a_name_and_nothing_checked_is_said(client):
    def check(content):
        return ok(client.post("/api/prisma/check", json={"content": content})).json()

    assert check({"identified": [{"name": "", "n": 500}]})["warnings"] == ["Records identified from: the count 500 has no name."]
    assert check({}) == {"numbers": {}, "warnings": [], "problems": 0, "checked": 0}
    assert check({"identified": [{"name": "PubMed", "n": 9}], "duplicates": 2, "screened": 7})["checked"] == 1
    refused = client.post("/api/prisma/check", json={"content": ["PubMed"]})
    assert refused.status_code == 400 and refused.json()["error"]["message"] == "The template content must be a JSON object."


# ------------------------------------------------------- templates and projects
def test_a_template_is_not_logged_as_generated_from_text(client):
    scene = ok(client.post("/api/template", json={"kind": "workflow", "content": {"steps": ["Lyse", "Spin"]}})).json()["scene"]
    assert [step["action"] for step in export_share.provenance(scene)] == ["template"]
    assert "由模板创建" in export_share.record_html(scene, "zh") and "由文字描述生成" not in export_share.record_html(scene, "zh")
    scene["meta"]["provenance"] = [{"action": "generate", "provider": "local", "model": "template"}]  # an older file
    assert "Created from a template" in export_share.record_html(scene, "en")


def test_a_copy_takes_the_name_the_page_sends(client, tiny_scene):
    pid = ok(client.post("/api/projects", json={"name": "测试图", "scene": tiny_scene})).json()["id"]
    assert ok(client.post(f"/api/projects/{pid}/duplicate", json={"name": "测试图（副本）"})).json()["name"] == "测试图（副本）"
    assert ok(client.post(f"/api/projects/{pid}/duplicate")).json()["name"] == "测试图 (copy)"


# -------------------------------------------------------------------- tables
HEADER = ["病例号", "分组", "随访时间（月）", "状态"]
PATIENTS = [[f"P{i}", "A" if i % 2 else "B", i + 3, i % 2] for i in range(8)]


def workbook(rows) -> bytes:
    book = Workbook()
    for row in rows:
        book.active.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def upload(client, name, data, **form):
    return client.post("/api/plot/table", files={"file": (name, data)}, data=form)


def test_a_title_above_the_header_is_left_out_and_reported(client):
    data = workbook([["XX医院胃癌术后随访登记表"], ["单位：月"], HEADER, *PATIENTS, ["注：1 = 死亡，0 = 删失"]])
    table = ok(upload(client, "胃癌随访.xlsx", data)).json()
    assert [c["name"] for c in table["columns"]] == HEADER and table["rows"] == 8 and table["header_row"] == 3
    assert [c["type"] for c in table["columns"]] == ["text", "text", "number", "number"]
    assert table["notes"] == ["row 3 was read as the header; 2 row(s) above it were left out", "1 row(s) of footnotes at the end of the table were left out"]
    picked = ok(upload(client, "胃癌随访.xlsx", data, header="2")).json()
    assert picked["header_row"] == 2 and picked["columns"][0]["name"] == "单位：月"
    refused = upload(client, "胃癌随访.xlsx", data, header="99")
    assert refused.status_code == 400 and refused.json()["error"]["message"] == "There is no row 99 to use as the header."


@pytest.mark.parametrize(("text", "columns", "row"), [
    ("Follow-up table\n\na,b,c\n1,2,3\n4,5,6\n", ["a", "b", "c"], 3),
    ("# exported 2026\nx,y\n1,2\n3,4\n", ["x", "y"], 2),
    ("a,b,c\n1,2,3\n", ["a", "b", "c"], 1),
    (",s1,s2,s3\ng1,1,2,3\n", ["column1", "s1", "s2", "s3"], 1),
    ("x,,\n1,2,3\n4,5,6\n", ["x", "column2", "column3"], 1),  # nothing below looks like names
    (",Drug A,,Drug B,\ntime,mean,sd,mean,sd\n1,2,3,4,5\n", ["column1", "Drug A", "column3", "Drug B", "column5"], 1),  # two header rows: not guessed
])
def test_only_a_plain_title_moves_the_header(text, columns, row):
    table, read = plot.read_table("t.csv", text.encode())
    assert list(table.columns) == columns and read["header_row"] == row and bool(read["notes"]) == (row > 1)


# -------------------------------------------------------------------- charts
def test_a_filter_that_removes_nothing_is_not_mentioned():
    table = plot.parse_text_table("group,y\nA,1\nA,2\nB,3\nB,4")
    spec = {"kind": "bar", "x": "group", "y": ["y"], "filters": [{"column": "group", "op": "in", "values": ["A", "B"]}]}
    info = plot.render_plot(table, spec)[1]
    assert "筛选" not in plot.caption(info, "zh") and "Filtered" not in plot.caption(info, "en")
    assert not any("Filtered" in note for note in info.get("notes") or [])
    spec["filters"].append({"column": "y", "op": "range", "min": 2, "max": None})
    assert "筛选后保留 3 / 4 行（group 为 A、B；y ≥ 2）。" in plot.caption(plot.render_plot(table, spec)[1], "zh")


def test_charts_are_saved_as_journal_bitmaps(client):
    table = ok(upload(client, "trial.csv", SURVIVAL)).json()
    body = {"table_id": table["table_id"], "spec": {"kind": "survival", "x": "months", "y": ["status"], "group": "arm", "width": 3.5, "height": 2.5}, "dpi": 300}
    r = ok(client.post("/api/plot/export", json={**body, "format": "tiff"}))
    assert r.headers["content-type"] == "image/tiff" and download_name(r).endswith(".tif")
    with Image.open(io.BytesIO(r.content)) as img:
        assert (img.format, img.mode, img.size, img.info["compression"]) == ("TIFF", "RGB", (1050, 750), "tiff_lzw")
        assert [round(v) for v in img.info["dpi"]] == [300, 300]
    with Image.open(io.BytesIO(ok(client.post("/api/plot/export", json={**body, "format": "png"})).content)) as img:
        assert img.mode == "RGB" and [round(v) for v in img.info["dpi"]] == [300, 300]


def test_an_untitled_chart_is_named_after_its_table(client):
    def name(table, lang="zh", fmt="svg", **spec):
        body = {"table_id": table["table_id"], "format": fmt, "lang": lang, "spec": {"kind": "survival", **spec}}
        return download_name(ok(client.post("/api/plot/export", json=body)))

    table = ok(upload(client, "胃癌随访_干净.csv", SURVIVAL)).json()
    assert name(table) == "胃癌随访_干净-生存曲线.svg"
    assert name(table, "en", "pdf") == "胃癌随访_干净-survival.pdf"
    assert name(table, title="总生存") == "总生存.svg"
    pasted = ok(client.post("/api/plot/table", data={"text": SURVIVAL})).json()
    assert name(pasted) == "chart.svg"
    body = {"table_id": table["table_id"], "format": "project", "lang": "en", "source": "trial.xlsx · Sheet1", "spec": plot.normalize_spec({"kind": "survival"}, plot.parse_text_table(SURVIVAL))}
    assert download_name(ok(client.post("/api/plot/export", json=body))) == "trial-survival.fwchart.json"
    menu = re.search(r"plotKind: \{\s*zh: \{(.*?)\}", (WEB / "i18n.js").read_text(encoding="utf-8"), re.DOTALL)[1]
    assert set(_KIND_ZH) == set(plot.KINDS) and dict(re.findall(r"(\w+): '([^']+)'", menu)) == _KIND_ZH


def test_bold_chinese_is_thickened_in_pictures_and_not_in_svg(monkeypatch):
    asked = []
    monkeypatch.setattr(plot, "thicken_chinese", lambda fig: asked.append(fig.axes[0].title.get_text()))
    table = plot.parse_text_table("group,y\nA,1\nA,2\nB,3\nB,4")
    for fmt, times in (("svg", 0), ("png", 1), ("tiff", 2), ("pdf", 3)):
        plot.render_plot(table, {"kind": "bar", "title": "升高 2 倍"}, None, fmt, dpi=80)
        assert asked == ["升高 2 倍"] * times


# ---------------------------------------------------------- charts by a model
def test_recolouring_a_survival_chart_keeps_what_counts_as_an_event(monkeypatch):
    table = plot.parse_text_table(SURVIVAL)
    current = plot.normalize_spec({"kind": "survival", "x": "months", "y": ["status"], "group": "arm", "event_value": "0", "at_risk": False}, table)

    def answer(**spec):
        monkeypatch.setattr(generate, "provider_for_role", lambda *_: SimpleNamespace(offline=False, id="stub", model="", close=lambda: None))
        monkeypatch.setattr(generate, "_chat_json", lambda *_a, **_k: dict(spec))
        return generate.suggest_plot("use the mono palette", plot.describe(table), current)[0]

    before = plot.render_plot(table, current)[1]["analysis"]["groups"]
    for reply in ({"kind": "km", "x": "months", "y": "status", "group": "arm"}, {"kind": "survival", "x": "months", "group": "arm", "event_value": None}):
        spec = answer(**reply, palette="mono")
        assert spec["event_value"] == "0" and spec["at_risk"] is False
        assert plot.render_plot(table, spec)[1]["analysis"]["groups"] == before
    assert answer(kind="survival", y=["status"], event_value="1", at_risk=True)["event_value"] == "1"
    assert "event_value" not in answer(kind="survival", y=["months"]) and "event_value" not in answer(kind="bar", y=["status"])


def test_the_chart_prompt_agrees_with_itself():
    shape, rules = prompts.PLOT_SYSTEM.split("Rules:")
    assert '"event_value"' in shape and '"at_risk"' in shape
    assert '"logx" true unless the request asks for a linear dose axis' in rules
    general = next(line for line in rules.splitlines() if 'set "stats" to true only' in line)
    assert general.startswith("- For bar, box and violin,")


# ------------------------------------------------------------- printed size
def test_the_chosen_width_reaches_every_editable_format(client, flow):
    body = {"scene": normalize_scene(flow), "print_width_mm": 89}
    ratio = flow["height"] / flow["width"]
    svg = ok(client.post("/api/export", json={**body, "format": "svg"})).text
    width, height = (float(v) for v in re.search(r'<svg [^>]*width="([\d.]+)mm" height="([\d.]+)mm"', svg).groups())
    assert width == 89 and height == pytest.approx(89 * ratio, abs=0.02)
    assert normalize_scene(render.extract_scene_from_svg(svg)) == body["scene"]  # it opens again at the same canvas size
    small, full = (Presentation(io.BytesIO(ok(client.post("/api/export", json={**kind, "format": "pptx"})).content)) for kind in (body, {"scene": body["scene"]}))
    assert (small.slide_width / 36000, small.slide_height / 36000) == pytest.approx((89, 89 * ratio), abs=0.01)
    text = [[r.font.size.pt for shape in deck.slides[0].shapes if shape.has_text_frame for p in shape.text_frame.paragraphs for r in p.runs] for deck in (small, full)]
    assert text[0] and text[0] == pytest.approx([size * small.slide_width / full.slide_width for size in text[1]], abs=0.25)
    assert f"@page{{size:89.00mm {89 * ratio:.2f}mm" in export_share.print_html(flow, width_mm=89)
    plain = ok(client.post("/api/export", json={"scene": body["scene"], "format": "svg"})).text
    assert re.search(r'<svg [^>]*width="[\d.]+" height="[\d.]+"', plain)
    for odd in (10**400, -5, 0, "89"):
        assert "mm" not in ok(client.post("/api/export", json={**body, "print_width_mm": odd, "format": "svg"})).text[:300]


# -------------------------------------------------------------- step numbers
def contrast(a: str, b: str) -> float:
    def light(colour):
        channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2] + 0.05

    high, low = sorted((light(a), light(b)), reverse=True)
    return high / low


@pytest.mark.parametrize("theme", THEMES)
def test_step_numbers_have_one_readable_colour(theme):
    content = json.loads((Path(__file__).parents[1] / "examples/workflow.json").read_text(encoding="utf-8"))
    badges = [n for n in generate.BUILDERS["workflow"](content, theme)["nodes"] if n.get("role") == "step-number"]
    assert len(badges) == 6 and len({n["color"] for n in badges}) == 1
    assert min(contrast(n["color"], n["fill"]) for n in badges) >= 4.5
    assert [n["stroke"] for n in badges] == THEMES[theme]["strong"]


def test_a_placed_chart_keeps_its_printed_size_when_saved():
    from figwright.scene import normalize_scene

    made = {"w": 89, "h": 67, "pt": 7.5}
    picture = {"id": "a", "type": "image", "x": 0, "y": 0, "w": 200, "h": 150, "href": "data:image/png;base64,AAAA"}
    kept = normalize_scene({"nodes": [picture | {"print": made}]})["nodes"][0]
    assert kept["print"] == made
    for broken in ({"w": 89, "h": 67}, made | {"pt": 0}, made | {"w": "wide"}, "89", None):
        assert "print" not in normalize_scene({"nodes": [picture | {"print": broken}]})["nodes"][0]


@pytest.mark.parametrize(("test", "word"), [("parametric", "Welch t 检验"), ("nonparametric", "Mann–Whitney U 检验")])
def test_chinese_captions_name_the_test_in_chinese(test, word):
    frame = plot.load_table("t.csv", ("组,值\n" + "".join(f"甲,{v}\n乙,{v + 3}\n" for v in range(1, 9))).encode())
    _, info = plot.render_plot(frame, {"kind": "bar", "x": "组", "y": ["值"], "stats": True, "test": test}, fmt="svg")
    text = plot.caption(info, "zh")
    assert word in text and "test" not in text and "。 " not in text
