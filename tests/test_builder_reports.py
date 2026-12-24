"""What the template builders say about content they leave out, cut or change."""

from __future__ import annotations

import json
import re
from itertools import pairwise
from pathlib import Path

import pytest

from figwright import lint, offline
from figwright import scene as S
from figwright.builders import BUILDERS
from figwright.builders.poster import MIN_HEIGHT
from figwright.builders.prisma import prisma_check, prisma_problems
from figwright.cli import main
from figwright.examples import EXAMPLES, TEMPLATE_FORMS

ROOT = Path(__file__).resolve().parents[1]
LONG = "word " * 900


def said(kind, content):
    return BUILDERS[kind](content)["meta"].get("warnings", [])


def texts(scene):
    return [n["text"] for n in scene["nodes"] if n.get("text")]


def box(content, name):
    return next(n["text"] for n in BUILDERS["prisma"](content)["nodes"] if n["id"] == name).split("\n")[1:]


def first_box(content):
    return box(content, "identified")


def arrows(kind, content):
    """The connections as the finished figure has them, by the text of the boxes at their ends."""
    scene = S.normalize_scene(BUILDERS[kind](content))
    boxes = {n["id"]: n.get("text") for n in scene["nodes"]}
    return [(boxes[e["from"]], boxes[e["to"]]) for e in scene["edges"] if isinstance(e["from"], str)]


# -------------------------------------------------------------- nothing to say
def _samples():
    for path in sorted((ROOT / "examples").glob("*.json")):
        if path.name.split(".")[0] in BUILDERS:
            yield pytest.param(path.name.split(".")[0], json.loads(path.read_text(encoding="utf-8")), id=path.name)
    for form in TEMPLATE_FORMS:
        if form["type"] == "builder":
            for lang, content in form["content"].items():
                yield pytest.param(form["kind"], content, id=f"{form['id']}-{lang}")
    for kind, by_lang in EXAMPLES.items():
        if kind in BUILDERS and kind != "prisma":  # the offline reader misses databases that are only named
            for lang, prompt in by_lang.items():
                yield pytest.param(kind, offline.content_for(kind, prompt), id=f"prompt-{kind}-{lang}")
    guide = (ROOT / "docs" / "templates.md").read_text(encoding="utf-8")
    for kind, block in re.findall(r"^## (\w+)\n.*?^```json\n(.*?)^```", guide, re.MULTILINE | re.DOTALL):
        yield pytest.param(kind, json.loads(block), id=f"guide-{kind}")


@pytest.mark.parametrize(("kind", "content"), list(_samples()))
def test_correct_content_gives_no_report(kind, content):
    assert BUILDERS[kind](content)["meta"] == {}


def test_the_guide_has_an_example_of_every_kind():
    guide = (ROOT / "docs" / "templates.md").read_text(encoding="utf-8")
    assert {k for k in BUILDERS if re.search(rf"^## {k}$", guide, re.MULTILINE)} == set(BUILDERS)


# ---------------------------------------------------------------------- PRISMA
def test_a_single_number_for_identified_is_the_total():
    for total in (1555, "1,555", 1555.0):
        numbers, warnings = prisma_check({"identified": total, "duplicates": 410})
        assert (numbers["identified_total"], numbers["screened"], warnings) == (1555, 1145, [])
    assert first_box({"identified": 1555}) == ["(n = 1,555)"]
    assert first_box({"identified": 1555, "lang": "zh"}) == ["（n = 1,555）"]
    assert prisma_check({"identified": 0})[0]["identified_total"] == 0
    assert prisma_problems({"identified": -5}) == ["Records identified from: '-5' is not a usable count. Give a whole number of 0 or more."]


def test_a_single_number_for_the_excluded_reports_is_their_total():
    numbers, warnings = prisma_check({"assessed": 160, "excluded_reports": 130})
    assert (numbers["reasons_total"], numbers["included_studies"], warnings) == (130, 30, [])
    assert "Reports excluded:\n(n = 130)" in texts(BUILDERS["prisma"]({"assessed": 160, "excluded_reports": 130}))


@pytest.mark.parametrize(("registers", "row"), [(20, "Registers (n = 20)"), ([{"name": "CENTRAL", "n": 20}], "CENTRAL (n = 20)"), ({"CENTRAL": 20}, "CENTRAL (n = 20)")])
def test_registers_are_counted_and_drawn_beside_named_databases(registers, row):
    content = {"identified": [{"name": "PubMed", "n": 1555}], "registers": registers, "duplicates": 10, "screened": 1565}
    numbers, warnings = prisma_check(content)
    assert (numbers["identified_total"], numbers["registers"], numbers["checked"], warnings) == (1575, 20, 1, [])
    assert first_box(content) == ["PubMed (n = 1,555)", row]
    assert prisma_check({**content, "screened": 1545})[1] == ["Records screened: expected 1575 - 10 = 1565, but 1545 was given."]


def test_registers_keep_their_chinese_label():
    assert first_box({"identified": [{"name": "知网", "n": 5}], "registers": 2}) == ["知网 （n = 5）", "注册库 （n = 2）"]
    assert first_box({"databases": 5, "registers": [{"name": "中国临床试验注册中心", "n": 2}]}) == ["数据库 （n = 5）", "中国临床试验注册中心 （n = 2）"]


def test_registers_are_part_of_a_total():
    content = {"identified": 1555, "registers": 20}
    numbers, warnings = prisma_check(content)
    assert (numbers["identified_total"], numbers["databases"], warnings) == (1555, 1535, [])
    assert first_box(content) == ["Databases (n = 1,535)", "Registers (n = 20)"]
    assert prisma_check({"identified": 10, "registers": 20})[1] == ["Databases: 10 - 20 is negative; check the numbers."]


def test_a_register_with_an_unknown_count_leaves_the_sum_open():
    content = {"identified": [{"name": "PubMed", "n": 5}], "registers": [{"name": "CENTRAL"}], "duplicates": 1}
    numbers, warnings = prisma_check(content)
    assert (numbers["identified_total"], numbers["screened"], warnings) == (None, None, [])
    assert first_box(content) == ["PubMed (n = 5)", "CENTRAL (n = ?)"]
    assert prisma_check({**content, "identified_total": 9})[0]["screened"] == 8


@pytest.mark.parametrize(("content", "warning"), [
    ({"identified": [{"name": "PubMed", "n": 5}], "identified_total": 9}, "Records identified from: the counts add up to 5, but 9 was given as the total."),
    ({"databases": 5, "registers": 2, "identified_total": 9}, "Records identified from: the counts add up to 7, but 9 was given as the total."),
    ({"identified": [{"name": "PubMed", "n": 5}], "databases": 6}, "Databases: the counts add up to 5, but 6 was given as the total."),
    ({"excluded_reports": [{"reason": "a", "n": 1}], "excluded_reports_total": 3}, "Reports excluded: the counts add up to 1, but 3 was given as the total."),
])
def test_a_total_that_differs_from_its_parts_is_reported(content, warning):
    numbers, warnings = prisma_check(content)
    assert warnings == [warning] and numbers["checked"] == 1


def test_one_row_may_stand_without_a_list_and_all_rows_share_the_box():
    assert first_box({"identified": {"name": "PubMed", "n": 5}}) == ["PubMed (n = 5)"]
    rows = [{"name": f"D{i}", "n": 1} for i in range(40)]
    assert prisma_problems({"identified": rows, "registers": rows}) == ["Records identified from: 80 rows were given and the figure holds 60. Combine the smaller ones."]
    assert prisma_problems({"registers": [20]}) == ["Registers: the count 20 has no name."]


@pytest.mark.parametrize("registers", [None, "?", "unknown"])
def test_what_the_databases_leave_of_the_total_came_from_registers(registers):
    content = {"identified": 1555, "databases": 1500, "registers": registers, "duplicates": 10}
    numbers, warnings = prisma_check(content)
    assert (numbers["identified_total"], numbers["registers"], numbers["screened"], warnings) == (1555, 55, 1545, [])
    assert first_box(content) == ["Databases (n = 1,500)", "Registers (n = 55)"]
    assert first_box({"identified": 1555, "databases": 1555}) == ["Databases (n = 1,555)", "Registers (n = 0)"]


@pytest.mark.parametrize(("content", "total"), [({"identified": 1000, "databases": 1500}, 1000), ({"identified": 1555, "databases": 1500, "registers": "none"}, 1555)])
def test_a_total_that_the_databases_contradict_is_reported(content, total):
    assert prisma_check(content)[1] == [f"Records identified from: the counts add up to 1500, but {total} was given as the total."]


def test_names_beside_a_total_are_drawn_and_added_up():
    content = {"identified": 1555, "sources": [{"name": "PubMed", "n": 1000}, {"name": "Embase", "n": 500}]}
    assert first_box(content) == ["PubMed (n = 1,000)", "Embase (n = 500)"]
    assert prisma_check(content)[1] == ["Records identified from: the counts add up to 1500, but 1555 was given as the total."]
    content = {"assessed": 160, "excluded_reports": 130, "reasons": [{"reason": "Wrong design", "n": 80}, {"reason": "No data", "n": 40}]}
    assert box(content, "assessed_out") == ["Wrong design (n = 80)", "No data (n = 40)"]
    assert prisma_check(content)[1] == ["Reports excluded: the counts add up to 120, but 130 was given as the total."]


def test_names_without_counts_keep_the_total_in_sight():
    assert first_box({"identified": 1555, "databases": ["PubMed", "Embase"]}) == ["(n = 1,555)", "PubMed (n = ?)", "Embase (n = ?)"]
    assert box({"excluded_reports": 130, "reasons": [{"reason": "a", "n": 80}, "b"]}, "assessed_out") == ["(n = 130)", "a (n = 80)", "b (n = ?)"]
    assert prisma_check({"excluded_reports": 50, "reasons": [{"reason": "a", "n": 80}, "b"]})[1] == ["Reports excluded: 50 - 80 is negative; check the numbers."]


@pytest.mark.parametrize("studies", [None, 6])
def test_more_reports_excluded_than_assessed_is_one_plain_message(studies):
    assert prisma_check({"assessed": 5, "excluded_reports": 50, "included_studies": studies})[1] == ["Included: 5 - 50 is negative; check the numbers."]


def test_two_lists_for_one_box_are_both_drawn():
    pubmed, embase = {"name": "PubMed", "n": 5}, {"name": "Embase", "n": 3}
    assert first_box({"identified": [pubmed], "sources": ["PubMed", pubmed, embase]}) == ["PubMed (n = 5)", "Embase (n = 3)"]
    assert first_box({"identified": [pubmed, pubmed]}) == ["PubMed (n = 5)"] * 2


def test_a_register_given_as_text_is_drawn_and_leaves_the_sum_open():
    content = {"identified": [{"name": "PubMed", "n": 1555}], "registers": "ClinicalTrials.gov"}
    assert first_box(content) == ["PubMed (n = 1,555)", "ClinicalTrials.gov (n = ?)"]
    assert prisma_check(content)[0]["screened"] is None
    assert first_box({**content, "registers": "?"}) == ["PubMed (n = 1,555)", "Registers (n = ?)"]
    assert first_box({**content, "registers": "不详", "lang": "zh"})[1] == "注册库 （n = ?）"
    for nothing in (None, "", " ", "-", "n/a", []):
        assert first_box({**content, "registers": nothing}) == ["PubMed (n = 1,555)"]
        assert prisma_check({**content, "registers": nothing})[0]["screened"] == 1555


@pytest.mark.parametrize(("content", "calculated"), [
    ({"identified": 1555}, {"screened": 1555}),
    ({"screened": 1145, "excluded": 980}, {"sought": 165, "assessed": 165}),
    ({"assessed": 160, "excluded_reports": 130}, {"included_studies": 30}),
    ({"assessed": 160, "excluded_reports": 130, "included_studies": 20}, {"included_reports": 30}),
    ({"assessed": 160, "excluded_reports": 130, "included_reports": 30}, {}),
    ({"screened": 1145, "sought": 165, "assessed": 160}, {}),
    ({"assessed": 160, "included_studies": 30}, {}),
    ({"identified": 1555, "screened": 1145}, {}),
])
def test_only_the_counts_that_the_guide_names_are_calculated(content, calculated):
    totals = {"identified": "identified_total", "excluded_reports": "reasons_total"}
    given = {totals.get(key, key): n for key, n in content.items()}
    numbers, warnings = prisma_check(content)
    assert {k: n for k, n in numbers.items() if isinstance(n, int) and k != "checked"} == {**given, **calculated} and warnings == []


# ----------------------------------------------------- flowcharts and pathways
@pytest.mark.parametrize("title", ["", "Signalling"])
@pytest.mark.parametrize("ids", ["n1 n2 n3 n4 n5 n6", "n6 n5 n4 n3 n2 n1", "title membrane nucleus n8 e1 e2", "title_ title n3 n3_ 3 节点"])
def test_every_arrow_runs_between_the_boxes_it_was_written_for(ids, title):
    ids = ids.split()
    texts_, types = ["EGF", "EGFR", "RAS", "ERK", "MYC", "Growth"], ["ligand", "receptor", "kinase", "kinase", "tf", "process"]
    pairs, expected = list(pairwise(ids)), list(pairwise(texts_))
    entities = [{"id": i, "name": name, "type": kind} for i, name, kind in zip(ids, texts_, types, strict=True)]
    relations = [{"from": a, "to": b, "type": "activate" if a != ids[0] else "bind"} for a, b in pairs]  # two types, so there is a legend
    assert arrows("pathway", {"title": title, "entities": entities, "relations": relations}) == expected
    nodes = [{"id": i, "text": text} for i, text in zip(ids, texts_, strict=True)]
    assert arrows("flowchart", {"title": title, "nodes": nodes, "edges": [{"from": a, "to": b} for a, b in pairs]}) == expected


def test_a_node_without_an_id_goes_by_its_number_unless_another_has_that_id():
    nodes = [{"id": "n2", "text": "First"}, {"text": "Second"}, {"id": "n4", "text": "Third"}, {"text": "Fourth"}, {"text": "Fifth"}]
    content = {"nodes": nodes, "edges": [{"from": "n2", "to": "n4"}, {"from": "n4", "to": "n5"}]}
    assert arrows("flowchart", content) == [("First", "Third"), ("Third", "Fifth")]
    assert said("flowchart", content) == []


@pytest.mark.parametrize("entities", [["EGFR", {"id": "x", "name": "EGFR"}], [{"id": "x", "name": "EGFR"}, "EGFR"], [{"id": "x", "name": "EGFR"}, {"id": "y", "name": "EGFR"}]])
def test_a_name_that_two_entities_have_is_reported(entities):
    content = {"entities": [*entities, {"id": "ras", "name": "RAS"}], "relations": [{"from": "EGFR", "to": "ras"}]}
    scene = BUILDERS["pathway"](content)
    last = [n["id"] for n in scene["nodes"] if n.get("text") == "EGFR"][-1]
    assert [e["from"] for e in scene["edges"]] == [last]
    assert scene["meta"]["warnings"] == ["Ids used by more than one box: 'EGFR'. Their connections go to the last of these boxes."]


@pytest.mark.parametrize(("kind", "first", "second", "detail"), [
    ("pathway", {}, {"type": "activate"}, None),
    ("pathway", {"type": "activate"}, {"type": "Phosphorylates "}, None),
    ("pathway", {"type": "->"}, {"relation": "activation"}, None),
    ("pathway", {"label": "P"}, {"label": "P", "head": "arrow"}, None),
    ("pathway", {}, {"label": "P"}, " (P, activate)"),
    ("pathway", {}, {"type": "wibble"}, " (wibble)"),
    ("flowchart", {}, {"dash": False}, None),
    ("flowchart", {"label": "Yes"}, {"text": "Yes"}, None),
    ("flowchart", {}, {"dash": True}, " (dashed)"),
    ("flowchart", {}, {"label": "No", "dash": True}, " (No, dashed)"),
    ("flowchart", {"label": "Yes"}, {}, ""),
])
def test_a_second_connection_is_a_loss_only_when_it_says_something_else(kind, first, second, detail):
    ends = {"from": "a", "to": "b"}
    boxes = [{"id": "a", "name": "A", "text": "A"}, {"id": "b", "name": "B", "text": "B"}]
    links = [{**ends, **first}, {**ends, **second}]
    content = {"entities": boxes, "relations": links} if kind == "pathway" else {"nodes": boxes, "edges": links}
    expected = [] if detail is None else [f"Only the first connection from one box to another is drawn; left out: 'a → b{detail}'."]
    assert said(kind, content) == expected


def test_a_flowchart_reports_every_node_and_edge_it_changes():
    content = {
        "direction": "RL",
        "nodes": [{"id": "a", "text": "A", "kind": "wormhole"}, {"id": "b", "text": "B"}, {"id": "b", "text": "B2"}, {"id": "c"}, ""],
        "edges": [{"from": "a", "to": "zzz"}, {"from": "a", "to": "b"}, {"from": "a", "to": "b"}, {"from": "a", "to": "b", "label": "No"}, {"from": "a", "to": "a"}, ["a", "b"], {"from": "a"}],
    }
    scene = BUILDERS["flowchart"](content)
    assert len(scene["nodes"]) == 3 and len(scene["edges"]) == 1
    assert scene["meta"]["warnings"] == [
        "Unknown direction 'RL': the flowchart runs from top to bottom. Use TB or LR.",
        "Nodes without text were left out: 'c'.",
        "Unknown node kinds were drawn as plain process boxes: 'wormhole'.",
        'Connections without both ends were left out: 2. Each needs a "from" and a "to".',
        "Connections to an unknown id were left out: 'a → zzz'. Check the ids.",
        "Connections from a box to itself were left out: 'a'.",
        "Only the first connection from one box to another is drawn; left out: 'a → b (No)'.",
        "Ids used by more than one box: 'b'. Their connections go to the last of these boxes.",
    ]


def test_a_pathway_reports_unknown_types_places_and_ends():
    content = {
        "entities": [{"id": "a", "name": "A"}, {"id": "b", "name": "B", "type": "wormhole", "location": "golgi"}, {"id": "q", "type": "gene"}],
        "relations": [{"from": "a", "to": "b", "type": "wibble"}, {"from": "a", "to": "zzz"}, {"from": "A", "to": "a"}, {"from": "a", "to": "b", "type": "inhibit"}, {"from": "B", "to": "a", "type": "binds"}],
    }
    assert said("pathway", content) == [
        "Entities without a name were left out: 'q'.",
        "Unknown entity types were drawn as proteins: 'wormhole'.",
        "Unknown locations were replaced by the usual one for the type: 'golgi → cytoplasm'.",
        "Connections to an unknown id were left out: 'a → zzz'. Check the ids.",
        "Connections from a box to itself were left out: 'A'.",
        "Only the first connection from one box to another is drawn; left out: 'a → b (inhibit)'.",
        "Unknown relation types were drawn as activation arrows: 'wibble'. Use activate, inhibit, bind, translocate, indirect or indirect_inhibit.",
    ]


def test_many_losses_of_one_kind_make_one_line():
    nodes = [{"id": f"n{i}", "text": f"N{i}", "kind": f"kind{i}"} for i in range(30)]
    warnings = said("flowchart", {"nodes": nodes, "edges": [{"from": "n0", "to": f"x{i}"} for i in range(30)]})
    assert warnings == [
        "Unknown node kinds were drawn as plain process boxes: 'kind0', 'kind1', 'kind2' and 27 more.",
        "Connections to an unknown id were left out: 'n0 → x0', 'n0 → x1', 'n0 → x2' and 27 more. Check the ids.",
    ]


def test_an_id_used_twice_is_only_reported_when_a_connection_needs_it():
    assert said("pathway", {"entities": ["EGFR", "EGFR"]}) == []


# --------------------------------------------- abstracts, workflows and posters
def test_an_abstract_reports_what_is_beyond_its_limits():
    panels = [{"icon": "flask"}, *({"heading": f"P{i}", "bullets": [f"{i}{b}" for b in "abcdef"]} for i in range(1, 7))]
    scene = BUILDERS["abstract"]({"panels": panels})
    assert [t for t in texts(scene) if t.startswith("P")] == ["P1", "P2", "P3", "P4"]
    assert scene["meta"]["warnings"] == [
        "Panels without a heading or bullets were left out: '#1'.",
        "An abstract holds 4 panels; left out: 'P5', 'P6'.",
        "A panel holds 4 bullets; left out: '1e', '1f', '2e' and 5 more.",
    ]


def test_things_of_the_same_name_are_all_counted():
    assert said("workflow", {"steps": [f"S{i}" for i in range(12)] + ["Wash", "Wash", "Wash", "Image"]}) == ["A workflow holds 12 steps; left out: 'Wash', 'Image' and 2 more."]
    assert said("abstract", {"panels": [{"heading": "Repeat"}] * 7}) == ["An abstract holds 4 panels; left out: 'Repeat' and 2 more."]
    assert said("flowchart", {"nodes": [{"text": t, "kind": "wormhole"} for t in "abcde"]}) == ["Unknown node kinds were drawn as plain process boxes: 'wormhole'."]


def test_a_workflow_reports_steps_and_icons():
    steps = [{"detail": "4 weeks"}, *({"title": f"S{i}"} for i in range(1, 15))]
    steps[1]["icon"] = "platelet"
    warnings = said("workflow", {"steps": steps})
    assert warnings[:2] == ["Steps without a title were left out: '4 weeks'.", "A workflow holds 12 steps; left out: 'S13', 'S14'."]
    assert re.fullmatch(r"Unknown icons were replaced: 'platelet → \w+'\.", warnings[2]) and len(warnings) == 3
    assert said("workflow", {"steps": [{"title": "Spin", "icon": "Mouse "}, {"title": "Wait", "icon": None}]}) == []


def test_a_poster_that_does_not_fit_says_how_much_taller_the_page_is():
    scene = BUILDERS["poster"]({"title": "T", "sections": [{"heading": f"S{i}", "body": LONG[:2400]} for i in range(8)]})
    percent = round(100 * (scene["height"] / MIN_HEIGHT - 1))
    assert percent > 50
    assert scene["meta"]["warnings"] == [f"The sections do not fit on one sheet even at the smallest text size, so the page is {percent}% taller than A-series paper. Shorten the text or take out a figure."]
    short = BUILDERS["poster"]({"title": "T", "sections": [{"heading": "S", "body": LONG[:2400]}]})
    assert short["height"] == MIN_HEIGHT and short["meta"] == {}


def test_a_poster_reports_cut_text_columns_and_pictures():
    sections = [{"heading": "Methods", "body": LONG, "figure": "https://example.org/a.png"}, {"note": "x"}, "loose", {"heading": "B", "figure": {"href": "data:image/png;base64,AAAA"}}]
    assert said("poster", {"title": "T", "columns": 7, "sections": sections}) == [
        "Sections without a heading, text or figure were left out: '#2', '#3'.",
        "Only pictures inside the file are drawn, so these figures are empty boxes: 'https://example.org/a.png'. Add the pictures in the editor.",
        "A poster has 1 to 4 columns: '7' was not used, 2 were drawn.",
        "Text over 2400 characters was cut: 'Methods'. Shorten it to show all of it.",
    ]
    for columns in (None, "", 0, "3", 2.0):
        assert said("poster", {"columns": columns, "sections": ["", {"heading": "A"}]}) == []


def test_a_section_with_several_figures_shows_them_all():
    picture = "data:image/png;base64,iVBORw0KGgo="
    figure = [{"href": picture, "caption": "Survival"}, "Dose", "https://example.org/a.png", "http codes by day", None]
    scene = BUILDERS["poster"]({"title": "T", "sections": [{"heading": "Results", "body": "x", "figure": figure}]})
    images = [n for n in scene["nodes"] if n["type"] == "image"]
    assert [(n.get("href"), n["name"]) for n in images] == [(picture, "Survival"), (None, "Dose"), ("https://example.org/a.png", "Results"), (None, "http codes by day")]
    assert {"Survival", "Dose", "http codes by day"} <= set(texts(scene))
    assert not lint.lint(S.normalize_scene(scene))
    assert scene["meta"]["warnings"] == ["Only pictures inside the file are drawn, so these figures are empty boxes: 'https://example.org/a.png'. Add the pictures in the editor."]
    assert not [n for n in BUILDERS["poster"]({"sections": [{"heading": "Results", "figure": []}]})["nodes"] if n["type"] == "image"]


@pytest.mark.parametrize(("kind", "content", "limit"), [
    ("flowchart", {"nodes": [{"text": LONG}]}, 240),
    ("flowchart", {"title": LONG, "nodes": ["a"]}, 160),
    ("workflow", {"steps": [{"title": "S", "detail": LONG}]}, 160),
    ("pathway", {"entities": [{"name": LONG}]}, 80),
    ("abstract", {"panels": [{"heading": "P", "bullets": [LONG]}]}, 110),
    ("abstract", {"panels": [{"heading": "P"}], "takeaway": LONG}, 260),
    ("prisma", {"title": LONG}, 160),
])
def test_text_that_is_cut_is_reported(kind, content, limit):
    assert said(kind, content) == [f"Text over {limit} characters was cut: 'word word word word word word w…'. Shorten it to show all of it."]


def test_a_long_abstract_title_is_drawn_in_full():
    title = ("word " * 40).strip()[:199]
    scene = BUILDERS["abstract"]({"title": title, "panels": [{"heading": "P"}]})
    assert scene["meta"] == {} and title in texts(scene)


# ---------------------------------------------------------------- on their way out
@pytest.mark.parametrize("kind", sorted(BUILDERS))
def test_content_that_is_no_object_is_refused(kind):
    with pytest.raises(ValueError, match="must be a JSON object"):
        BUILDERS[kind]([1, 2])


def test_reports_survive_the_scene_check_and_reach_the_command_line(tmp_path, capsys):
    content = {"entities": ["A", "B"], "relations": [{"from": "A", "to": "B", "type": "wibble"}]}
    assert S.normalize_scene(BUILDERS["pathway"](content))["meta"]["warnings"] == said("pathway", content)
    source = tmp_path / "p.json"
    source.write_text(json.dumps(content), encoding="utf-8")
    assert main(["template", "pathway", str(source), "-o", str(tmp_path / "p.svg")]) == 0
    captured = capsys.readouterr()
    assert "check: Unknown relation types were drawn as activation arrows: 'wibble'." in captured.out + captured.err
