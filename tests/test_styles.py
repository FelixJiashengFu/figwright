"""End-to-end invariants for styles, including old documents and native charts."""

from __future__ import annotations

import io
import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from PIL import Image
from pptx import Presentation

from figwright import export_pptx, generate, offline, plot, render
from figwright.builders import BUILDERS
from figwright.scene import normalize_scene
from figwright.themes import THEMES, label_color, retheme, style_for_theme

EXAMPLES = Path(__file__).parent.parent / "examples"


@pytest.mark.parametrize("kind", BUILDERS)
@pytest.mark.parametrize("lang", ["", ".zh"])
def test_build_and_restyle_are_equivalent(kind, lang):
    data = json.loads((EXAMPLES / f"{kind}{lang}.json").read_text(encoding="utf-8"))
    build = BUILDERS[kind]
    original = normalize_scene(build(data, "ink"))
    current = original
    for name in THEMES:
        current = normalize_scene(retheme(current, name))
        assert current == normalize_scene(build(data, name))
    assert normalize_scene(retheme(current, "ink")) == original


def test_user_overrides_survive_style_changes(tiny_scene):
    style = tiny_scene["style"]
    style.update(fontFamily="Custom", fontSize=19, strokeWidth=4, cornerRadius=17, textColor="#ba1234")
    style["palette"][2] = "#424242"
    tiny_scene["nodes"][0].update(fill="#123456", rx=23, strokeWidth=5)
    tiny_scene["background"] = "none"
    changed = retheme(tiny_scene, "blueprint")
    for key in ("fontFamily", "fontSize", "strokeWidth", "cornerRadius", "textColor"):
        assert changed["style"][key] == style[key]
    assert changed["style"]["palette"][2] == "#424242"
    assert changed["style"]["palette"][1] == THEMES["blueprint"]["strong"][1]
    assert changed["nodes"][0] == tiny_scene["nodes"][0]
    assert changed["background"] == "none"
    assert tiny_scene["style"]["theme"] == "forest"


def test_legacy_white_number_on_light_accent_gets_readable_ink():
    scene = BUILDERS["workflow"]({"steps": ["First", "Second"]}, "ink")
    badge = next(n for n in scene["nodes"] if n.get("text") == "2")
    badge.pop("role")
    badge.update(fill=THEMES["ink"]["strong"][1], stroke="none", color="#ffffff")  # how older versions drew it
    target = retheme(scene, "blueprint")
    changed = next(n for n in target["nodes"] if n.get("text") == "2")
    assert changed["color"] == label_color(changed["fill"]) == "#000000"
    assert target["nodes"][0]["fill"] == target["background"]


@pytest.mark.parametrize("name", THEMES)
def test_offline_style_commands_in_both_languages(name):
    for command in (f"换成{THEMES[name]['label']['zh']}风格", f"Use the {name} style"):
        assert {"op": "set_theme", "theme": name} in offline.refine_ops({}, command)


def test_illustration_styles_keep_editable_labels_out_of_image_prompts():
    for name in ("isometric", "blueprint", "engraving", "collage", "cutaway"):
        prompt = generate.image_prompt("a flask", name)
        assert prompt.startswith(generate.IMAGE_STYLES[name])
        assert generate.NO_TEXT in prompt and "a flask" in prompt


def test_chart_paper_is_consistent_and_series_stay_editable():
    df = plot.parse_text_table("x,y,z\n1,3,2\n2,5,6\n3,8,7")
    spec = {"kind": "line", "x": "x", "y": ["y", "z"], "title": "Trend"}
    theme = THEMES["blueprint"]
    svg, info = plot.render_plot(df, spec, "blueprint")
    assert all(c.encode() in svg for c in (theme["bg"], theme["ink"], *theme["strong"][:2]))
    png, _ = plot.render_plot(df, spec, "blueprint", "png", dpi=80)
    with Image.open(io.BytesIO(png)) as img:
        assert bytes(img.getpixel((0, 0))[:3]).hex() == theme["bg"][1:]
    data, _ = export_pptx.plot_to_pptx(df, info["spec"], "blueprint")
    chart = Presentation(io.BytesIO(data)).slides[0].shapes[0].chart
    assert len(chart.series) == 2
    assert chart.series[0].marker.style != chart.series[1].marker.style
    with ZipFile(io.BytesIO(data)) as z:
        for part in ("ppt/slides/slide1.xml", "ppt/charts/chart1.xml"):
            assert theme["bg"][1:].upper().encode() in z.read(part)


def test_figure_style_survives_svg_reopen(flow):
    styled = normalize_scene(retheme(flow, "journal"))
    assert styled["style"] == style_for_theme("journal")
    assert normalize_scene(render.extract_scene_from_svg(render.render_svg(styled))) == styled
