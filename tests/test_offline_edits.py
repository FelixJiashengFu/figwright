"""Changing a figure from a sentence without a model: finding elements by name, adding steps, and saying what happened."""

from __future__ import annotations

import pytest

from figwright import offline
from figwright.builders import BUILDERS
from figwright.lint import lint
from figwright.ops import apply_ops
from figwright.scene import normalize_scene
from figwright.themes import label_color


def workflow(*steps: str) -> dict:
    return BUILDERS["workflow"]({"title": "", "steps": [{"title": s} for s in steps]})


@pytest.fixture
def lab():
    """The figure of the app's own example, two rows of cards."""
    return workflow("样本采集", "建库测序", "质检", "比对", "差异分析", "富集分析", "验证")


@pytest.fixture
def flow():
    nodes = [("start", "开始", "terminator"), ("seq", "测序", "process"), ("ok", "质检通过？", "decision"), ("run", "数据分析", "process"), ("end", "结束", "terminator")]
    edges = [("start", "seq", ""), ("seq", "ok", ""), ("ok", "run", "是"), ("ok", "seq", "否"), ("run", "end", "")]
    return BUILDERS["flowchart"]({"title": "", "nodes": [{"id": i, "text": t, "type": k} for i, t, k in nodes], "edges": [{"from": a, "to": b, "label": w} for a, b, w in edges]})


def change(scene: dict, sentence: str) -> tuple[dict, list[str]]:
    ops, notes = offline.refine(scene, sentence)
    after, _applied, skipped = apply_ops(scene, ops)
    assert not skipped
    return after, notes


def text_of(scene: dict, ident: str) -> str:
    """The label of a box, or of the card with this id."""
    node = next(n for n in scene["nodes"] if n["id"] == ident)
    return node.get("text") or next(n["text"] for n in scene["nodes"] if n.get("group") == ident and n["type"] == "text")


def arrows(scene: dict) -> set[tuple[str, str]]:
    return {(text_of(scene, e["from"]), text_of(scene, e["to"])) for e in scene["edges"]}


def card(scene: dict, label: str) -> dict:
    group = next(n["group"] for n in scene["nodes"] if n.get("text") == label)
    return next(n for n in scene["nodes"] if n["id"] == group)


# ----------------------------------------------------------- the app's own example
def test_the_example_in_the_chat_box_works_offline(lab):
    after, notes = change(lab, "把质检那个框改成橙色；在测序后面加一步 拼接")
    assert notes == ["recoloured “质检”", "added “拼接” after “建库测序”"]
    assert card(after, "质检")["fill"] == "#f08c2e"
    assert {("建库测序", "拼接"), ("拼接", "质检")} <= arrows(after) and ("建库测序", "质检") not in arrows(after)
    assert sorted(int(n["text"]) for n in after["nodes"] if n.get("role") == "step-number") == list(range(1, 9))
    number = next(n["text"] for n in after["nodes"] if n.get("role") == "step-number" and n["group"] == card(after, "拼接")["id"])
    assert number == "3"
    assert lint(after) == lint(lab)


def test_the_english_example_works_offline():
    scene = workflow("Sample collection", "Sequencing", "QC", "Differential expression")
    after, notes = change(scene, "make the QC box orange; add a step called Alignment after sequencing")
    assert notes == ["recoloured “QC”", "added “Alignment” after “Sequencing”"]
    assert {("Sequencing", "Alignment"), ("Alignment", "QC")} <= arrows(after) and lint(after) == lint(scene)


# --------------------------------------------------------------------- adding a step
@pytest.mark.parametrize("sentence", [
    "在测序后面加一步 比对", "在测序后面，加一步 比对", "在「测序」之后添加步骤：比对", "加一步比对在测序后面", "在质检通过？前面加一步 比对",
    "add a step called 比对 after 测序", 'after 测序, add a step called "比对"', "insert 比对 before 质检通过？", "add a 比对 step after the 测序 box",
])
def test_ways_to_ask_for_a_step(flow, sentence):
    after, notes = change(flow, sentence)
    assert len(notes) == 1 and notes[0].startswith("added “比对”")
    assert {("测序", "比对"), ("比对", "质检通过？"), ("质检通过？", "测序")} <= arrows(after)
    assert ("测序", "质检通过？") not in arrows(after) and lint(after) == lint(flow)


def test_a_step_after_the_last_one_or_before_the_first_extends_the_flow(flow, lab):
    after, _ = change(flow, "在结束后面加一步 归档；在开始前面加一步 立项")
    assert {("结束", "归档"), ("立项", "开始")} <= arrows(after) and lint(after) == lint(flow)
    archive = next(n for n in after["nodes"] if n.get("text") == "归档")
    assert archive["type"] == "rect"  # a step, not a second end
    assert archive["y"] + archive["h"] < after["height"]
    after, _ = change(lab, "在验证后面加一步 发表")
    assert ("验证", "发表") in arrows(after) and lint(after) == lint(lab)
    assert (after["width"], after["height"]) == (lab["width"], lab["height"])  # the second row had room


def test_a_long_name_gets_a_taller_box(lab):
    after, _ = change(lab, "在质检后面加一步 一个名字特别长的步骤用来看看文字会不会超出边框以及要不要换行")
    assert lint(after) == lint(lab)


def test_a_branch_is_not_guessed(flow):
    after, notes = change(flow, "在质检通过？后面加一步 比对")
    assert after == normalize_scene(flow) or after == flow
    assert notes == ["“质检通过？” leads to several elements (数据分析, 测序); say which one “比对” comes before"]


def test_a_heading_without_connectors_is_not_a_step():
    scene = normalize_scene({"nodes": [{"id": "h", "type": "text", "text": "Phase 1", "x": 20, "y": 20}, {"id": "a", "text": "A1", "x": 20, "y": 80}, {"id": "b", "text": "B1", "x": 20, "y": 200}], "edges": [{"from": "a", "to": "b"}]})
    ops, notes = offline.refine(scene, "add a step called X1 after Phase 1")
    assert ops == [] and notes == ["“Phase 1” is not connected to anything, so “X1” was not added"]


# ----------------------------------------------------------- nothing to change
@pytest.mark.parametrize(("sentence", "note"), [
    ("背景改为白色", "the background is already 白色"),
    ("把背景改成白色", "the background is already 白色"),
    ("background white", "the background is already white"),
    ("make the background white", "the background is already white"),
    ("换成墨蓝主题", "the figure already uses that theme"),
    ("连接样本采集和建库测序", "“样本采集” and “建库测序” are already connected"),
    ("删除 复核", "no element is called “复核”"),
    ("把复核那个框改成红色", "no element is called “复核”"),
    ("把复核改成审核", "no element is called “复核”"),
    ("在复核后面加一步 X", "no element is called “复核”"),
    ("删除 分析", "“分析” fits several elements (差异分析, 富集分析); use the full name"),
])
def test_a_command_with_nothing_to_change_says_why(lab, sentence, note):
    assert offline.refine(lab, sentence) == ([], [note])


def test_connecting_unknown_names_names_both(lab):
    assert offline.refine(lab, "连接 A 和 B") == ([], ["no element is called “A”", "no element is called “B”"])


@pytest.mark.parametrize("sentence", ["让它更有哲学意味", "把字体改成 Arial", "make it nicer", "整理一下", ""])
def test_a_sentence_that_is_not_understood_has_no_operations_and_no_notes(lab, sentence):
    assert offline.refine(lab, sentence) == ([], [])


def test_the_part_that_was_not_understood_is_named(lab):
    _, notes = change(lab, "把质检改成绿色；让它更有哲学意味")
    assert notes == ["recoloured “质检”", "not understood: “让它更有哲学意味”"]


# ------------------------------------------------------------- names and colours
@pytest.mark.parametrize(("sentence", "colour"), [
    ("背景改成浅灰", "#d6d8db"), ("把背景改成黑色", "#000000"), ("背景换成蓝色", "#2f6fb7"), ("set the background to light blue", "#cfe3f7"), ("背景改成 #eee", "#eeeeee"),
])
def test_the_background_takes_a_colour(lab, sentence, colour):
    after, notes = change(lab, sentence)
    assert after["background"] == colour and notes == ["updated the canvas"]


@pytest.mark.parametrize("sentence", ["把质检框改成蓝色", "把质检这个方框变成蓝色", "质检改成蓝色", "把质检的颜色改成蓝色", "make 质检 blue", "colour the 质检 step blue", "change the colour of 质检 to blue"])
def test_a_card_is_coloured_and_stays_readable(lab, sentence):
    after, notes = change(lab, sentence)
    words = next(n for n in after["nodes"] if n.get("text") == "质检")
    assert notes == ["recoloured “质检”"]
    assert card(after, "质检")["fill"] == "#2f6fb7" and words["color"] == label_color("#2f6fb7")


def test_deleting_a_step_takes_its_whole_card(lab):
    after, notes = change(lab, "删除质检这一步")
    gone = card(lab, "质检")["id"]
    assert notes == ["removed “质检”"] and not any(n.get("group") == gone or n["id"] == gone for n in after["nodes"])


def test_connectors_hold_the_card_not_its_label(lab):
    after, notes = change(lab, "连接 采集 到 验证")
    assert ("样本采集", "验证") in arrows(after) and notes == ["linked “样本采集” to “验证”"]
    assert after["edges"][-1]["from"] == card(after, "样本采集")["id"]


def test_a_name_with_a_command_in_it_stays_whole():
    scene = workflow("Lyse", "Wash and add buffer", "Spin")
    after, notes = change(scene, "connect Lyse and Spin, make Wash and add buffer red")
    assert notes == ["linked “Lyse” to “Spin”", "recoloured “Wash and add buffer”"]
    assert card(after, "Wash and add buffer")["fill"] == "#e53935"


def test_later_requests_see_what_earlier_ones_did(flow):
    after, notes = change(flow, "在测序后面加一步 比对，把比对改成绿色，把比对改成 序列比对")
    assert notes == ["added “比对” after “测序”", "recoloured “比对”", "renamed “比对” to “序列比对”"]
    assert next(n for n in after["nodes"] if n.get("text") == "序列比对")["fill"] == "#2e9e59"


def test_the_help_names_the_new_command():
    assert "后面加一步" in offline.REFINE_HELP["zh"] and "add a step called" in offline.REFINE_HELP["en"]
