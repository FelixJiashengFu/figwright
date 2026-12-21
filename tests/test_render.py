"""Rendering: the SVG must be well formed, carry its own scene back, and
rasterise. These tests also pin the promises the export dialog makes.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

import pytest

from figwright import render
from figwright import scene as S
from figwright.themes import THEMES, retheme


def parse(svg: str) -> ET.Element:
    return ET.fromstring(svg)


def test_svg_is_well_formed_xml(flow):
    root = parse(render.render_svg(flow))
    assert root.tag.endswith("svg")
    assert root.get("viewBox")


def test_every_node_is_drawn_with_its_id(flow):
    svg = render.render_svg(flow)
    for node in flow["nodes"]:
        assert f'data-id="{node["id"]}"' in svg


def test_text_is_escaped_not_injected():
    sc = S.normalize_scene({"nodes": [{"id": "a", "text": 'a & b < c > "d"', "w": 300, "h": 80}]})
    svg = render.render_svg(sc, embed_scene=False)
    parse(svg)  # would raise if the ampersand were left raw
    assert "&amp;" in svg


def test_the_scene_rides_along_in_the_svg_and_comes_back(flow):
    svg = render.render_svg(flow, embed_scene=True)
    back = render.extract_scene_from_svg(svg)
    assert back and len(back["nodes"]) == len(flow["nodes"])
    assert S.scene_hash(back) == S.scene_hash(flow)


def test_a_plain_svg_has_no_scene_to_extract():
    assert render.extract_scene_from_svg('<svg xmlns="http://www.w3.org/2000/svg"><rect/></svg>') is None


def test_an_embedded_picture_is_lifted_out_of_the_json_and_put_back():
    data = "data:image/png;base64," + "A" * 2000
    sc = S.normalize_scene({"nodes": [{"id": "pic", "type": "image", "href": data, "x": 0, "y": 0, "w": 100, "h": 100}]})
    svg = render.render_svg(sc, embed_scene=True)
    # The big base64 string appears once (in the <image>), not twice.
    assert svg.count("A" * 2000) == 1
    back = render.extract_scene_from_svg(svg)
    assert back["nodes"][0]["href"] == data


def test_scale_changes_the_pixel_size_but_not_the_coordinates(flow):
    small = parse(render.render_svg(flow, scale=1.0))
    big = parse(render.render_svg(flow, scale=2.0))
    assert small.get("viewBox") == big.get("viewBox")
    assert float(big.get("width").rstrip("px")) == pytest.approx(2 * float(small.get("width").rstrip("px")))


def test_sticky_notes_stay_out_of_the_figure_unless_asked_for(flow):
    """A note is a message to a co-author, not part of the published figure."""
    flow["nodes"].append({"id": "memo", "type": "note", "x": 10, "y": 10, "w": 160, "h": 60, "text": "ask the vet"})
    assert "ask the vet" not in render.render_svg(flow, embed_scene=False)
    assert "ask the vet" in render.render_svg(flow, embed_scene=False, include_notes=True)
    flow["edges"].append({"id": "question", "from": "memo", "to": [550, 300], "label": "private question"})
    exported = render.render_svg(flow)
    assert "private question" not in exported
    assert all(n["id"] != "memo" for n in render.extract_scene_from_svg(exported)["nodes"])
    assert render.extract_scene_from_svg(render.render_svg(flow, include_notes=True)) == flow


def test_a_hidden_picture_round_trips_through_svg():
    url = "data:image/png;base64," + "A" * 600
    sc = S.normalize_scene({"nodes": [{"id": "pic", "type": "image", "href": url, "hidden": True}]})
    svg = render.render_svg(sc)
    assert "<image" not in svg
    assert render.extract_scene_from_svg(svg) == sc


@pytest.mark.parametrize(("path", "normalized"), [
    ("M10 30 H40", "M0 15 L30 15"),
    ("M10 30 V50", "M10 0 L10 20"),
])
def test_straight_freeform_paths_get_a_drawable_viewbox(path, normalized):
    scene = S.normalize_scene({"nodes": [{"type": "path", "d": path, "stroke": "black"}]})
    assert scene["nodes"][0]["d"] == normalized
    assert normalized in render.render_svg(scene)


def test_png_rendering_produces_a_real_png(tiny_scene):
    png = render.render_png(tiny_scene, scale=1.0)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    bigger = render.render_png(tiny_scene, scale=2.0)
    assert len(bigger) > len(png)


@pytest.mark.parametrize("theme", list(THEMES))
def test_every_theme_renders(flow, theme):
    svg = render.render_svg(retheme(flow, theme), embed_scene=False)
    parse(svg)
    assert len(svg) > 500


def test_retheme_changes_colours_but_keeps_the_content(flow):
    other = retheme(flow, "coral")
    assert [n["text"] for n in other["nodes"]] == [n["text"] for n in flow["nodes"]]
    assert other["style"]["theme"] == "coral"
    assert other["style"]["stroke"] != flow["style"]["stroke"]


def test_sanitizer_strips_scripts_entities_and_remote_links():
    dirty = (
        '<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
        '<svg xmlns="http://www.w3.org/2000/svg"><script>evil()</script>'
        '<image href="http://tracker.example/p.png"/><rect fill="url(http://x/y)"/>'
        '<foreignObject><iframe src="x"/></foreignObject><circle r="5"/></svg>'
    )
    with pytest.raises(ValueError):
        render.sanitize_foreign_svg(dirty)  # entity declarations are refused outright
    clean = render.sanitize_foreign_svg(dirty.replace('<!ENTITY x SYSTEM "file:///etc/passwd">', ""))
    assert "<script" not in clean and "foreignObject" not in clean.lower()
    assert "tracker.example" not in clean
    assert "circle" in clean


def test_a_foreign_svg_can_be_rasterised():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="40" height="20" fill="#333"/></svg>'
    png = render.foreign_svg_to_png(svg)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_local_gradient_survives_svg_cleaning():
    svg = """<svg xmlns="http://www.w3.org/2000/svg"><rect fill="url('#gradient')"/></svg>"""
    assert "url('#gradient')" in render.sanitize_foreign_svg(svg)


def test_svg_import_preserves_print_unit_aspect_ratio_within_the_requested_size():
    from io import BytesIO

    from PIL import Image

    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="30mm" height="60mm" viewBox="0 0 20 40"><rect width="20" height="40"/></svg>'
    with Image.open(BytesIO(render.foreign_svg_to_png(svg, max_side=180))) as im:
        assert im.size == (90, 180)


def test_a_file_that_is_not_an_svg_is_refused():
    with pytest.raises(ValueError):
        render.foreign_svg_to_png("just some text")


def test_ids_in_the_svg_are_unique(flow):
    svg = render.render_svg(flow)
    ids = re.findall(r'\sid="([^"]+)"', svg)
    assert len(ids) == len(set(ids))


def _png_center_pixel(png_data: bytes) -> tuple[int, int, int, int]:
    from io import BytesIO

    from PIL import Image

    with Image.open(BytesIO(png_data)) as im:
        rgba = im.convert("RGBA")
        return rgba.getpixel((rgba.width // 2, rgba.height // 2))


def _imported_png_bytes(svg: str) -> tuple[int, bytes | None]:
    import base64

    from fastapi.testclient import TestClient

    from figwright.server import create_app

    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as client:
        resp = client.post("/api/import", files={"file": ("attack.svg", svg.encode("utf-8"), "image/svg+xml")})
        if resp.status_code != 200:
            return resp.status_code, None
        nodes = resp.json()["scene"]["nodes"]
        href = next(n["href"] for n in nodes if n.get("type") == "image")
        _, b64 = href.split(",", 1)
        return resp.status_code, base64.b64decode(b64)


def test_comment_quote_href_bypass_cannot_read_local_file(tmp_path):
    from PIL import Image

    canary = tmp_path / "canary.png"
    Image.new("RGBA", (10, 10), (255, 0, 0, 255)).save(canary)
    svg_local_read = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
        f'<!-- href=\'# --><image href="{canary}" width="10" height="10"/>'
        "</svg>"
    )
    cleaned = render.sanitize_foreign_svg(svg_local_read)
    assert str(canary) not in cleaned

    png = render.foreign_svg_to_png(svg_local_read)
    assert _png_center_pixel(png) != (255, 0, 0, 255)

    status, imported_png = _imported_png_bytes(svg_local_read)
    assert status in (200, 400)
    if status == 200:
        assert imported_png is not None
        assert _png_center_pixel(imported_png) != (255, 0, 0, 255)


def test_namespace_aliased_xlink_href_is_sanitized(tmp_path):
    from PIL import Image

    canary = tmp_path / "canary.png"
    Image.new("RGBA", (10, 10), (255, 0, 0, 255)).save(canary)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:x="http://www.w3.org/1999/xlink" width="10" height="10">'
        f'<defs><rect id="ok" width="10" height="10" fill="#00ff00"/></defs>'
        f'<use x:href="#ok"/><image x:href="{canary}" width="10" height="10"/>'
        "</svg>"
    )
    cleaned = render.sanitize_foreign_svg(svg)
    assert str(canary) not in cleaned
    assert "#ok" in cleaned

    png = render.foreign_svg_to_png(svg)
    assert _png_center_pixel(png) == (0, 255, 0, 255)


def test_nested_svg_data_uri_with_entity_is_stripped():
    import base64

    nested_svg = (
        '<!DOCTYPE svg [<!ENTITY fillcolor "#ff0000">]>'
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
        '<rect width="10" height="10" fill="&fillcolor;"/>'
        "</svg>"
    )
    data_uri = "data:image/svg+xml;base64," + base64.b64encode(nested_svg.encode("utf-8")).decode("ascii")
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
        f'<image href="{data_uri}" width="10" height="10"/>'
        "</svg>"
    )
    cleaned = render.sanitize_foreign_svg(svg)
    assert "data:image/svg" not in cleaned.lower()

    png = render.foreign_svg_to_png(svg)
    assert _png_center_pixel(png) != (255, 0, 0, 255)

    status, imported_png = _imported_png_bytes(svg)
    assert status in (200, 400)
    if status == 200:
        assert imported_png is not None
        assert _png_center_pixel(imported_png) != (255, 0, 0, 255)


def test_sanitizer_strips_event_handlers_disallowed_elements_and_css_external_refs():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:svg="http://www.w3.org/2000/svg" '
        'width="20" height="20" onload="alert(1)">'
        "<style>@import url('http://evil.example/a.css'); "
        ".a { fill: url(http://evil.example/g); stroke: url(#localStroke); }</style>"
        "<svg:SCRIPT>evil()</svg:SCRIPT>"
        "<foreignObject/>"
        '<animate attributeName="href" to="file:///etc/passwd"/>'
        '<set attributeName="href" to="file:///etc/passwd"/>'
        '<mpath href="file:///etc/passwd"/>'
        '<rect width="20" height="20" onclick="boom()" '
        'style="fill: url(http://evil.example/x); clip-path: url(#okClip)" '
        'filter="url(http://evil.example/f)" mask="url(#okMask)" '
        'marker-end="url(http://evil.example/m)"/>'
        "</svg>"
    )
    cleaned = render.sanitize_foreign_svg(svg)
    low = cleaned.lower()
    assert "onload" not in low
    assert "onclick" not in low
    assert "<script" not in low
    assert "foreignobject" not in low
    assert "<animate" not in low
    assert "<set" not in low
    assert "<mpath" not in low
    assert "@import" not in low
    assert "evil.example" not in low
    assert "url(#localStroke)" in cleaned
    assert "url(#okClip)" in cleaned
    assert "url(#okMask)" in cleaned


def test_valid_svg_with_local_refs_and_raster_data_uri_renders_cleanly():
    import base64
    from io import BytesIO

    from PIL import Image

    buf = BytesIO()
    Image.new("RGBA", (10, 10), (0, 0, 255, 255)).save(buf, format="PNG")
    png_uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20">'
        '<defs><linearGradient id="g"><stop offset="0%" stop-color="#00ff00"/></linearGradient></defs>'
        '<rect width="20" height="20" fill="url(#g)"/>'
        f'<image href="{png_uri}" x="5" y="5" width="10" height="10"/>'
        "</svg>"
    )
    png = render.foreign_svg_to_png(svg)
    assert _png_center_pixel(png) == (0, 0, 255, 255)


def test_malformed_svg_returns_400_on_import():
    bad_svg = '<svg xmlns="http://www.w3.org/2000/svg"><rect></svg>'
    with pytest.raises(ValueError):
        render.sanitize_foreign_svg(bad_svg)
    status, _ = _imported_png_bytes(bad_svg)
    assert status == 400

