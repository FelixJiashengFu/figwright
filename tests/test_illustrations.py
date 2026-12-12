"""Image style selection and preview are local and match the provider's input."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from figwright import generate
from figwright.providers.mock import MockProvider
from figwright.server import create_app


@pytest.mark.parametrize("style", generate.IMAGE_STYLES)
def test_image_style_prompt_preserves_subject_and_excludes_labels(style):
    for redraw in [False, True]:
        prompt = generate.image_prompt("  A specimen\nfrom two angles  ", style, redraw=redraw)
        assert prompt.startswith(generate.IMAGE_STYLES[style])
        assert generate.NO_TEXT in prompt
        assert prompt.endswith("A specimen\nfrom two angles")
        assert ("Redraw the attached picture" in prompt) == redraw


def test_image_style_preview_matches_both_provider_calls(monkeypatch, shapes_png):
    calls = []

    def capture(self, prompt, size, reference):
        calls.append((prompt, reference))
        return shapes_png

    monkeypatch.setattr(MockProvider, "generate_image", capture)
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as client:
        meta = client.get("/api/meta").json()
        prefixes = meta["image_prompt_prefixes"]
        assert set(prefixes) == set(meta["image_styles"]) == set(generate.IMAGE_STYLES)
        assert not calls
    text = "A ball-and-stick model of water"
    generate.illustrate(text, style="molecular")
    generate.redraw_region(shapes_png, (10, 10, 60, 70), text, style="line")
    assert len(calls) == 2
    assert calls[0] == (prefixes["molecular"]["ill"] + text, None)
    assert calls[1][0] == prefixes["line"]["redraw"] + text
    assert calls[1][1] and calls[1][1] != shapes_png
