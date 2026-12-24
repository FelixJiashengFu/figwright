"""Every message the Python side can show has a Chinese translation in notes.js.

The engine speaks English and the browser translates by pattern, so a new error
or note is easy to add and easy to forget. This test reads the messages out of
the source, fills the blanks with sample values and runs each one through the
real translator.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "figwright"
NOTES = PACKAGE / "web" / "notes.js"
NODE = shutil.which("node")

# These speak to a terminal, a tool client or a language model, not to the browser.
_NOT_THE_BROWSER = {"cli.py", "console.py", "mcp_server.py", "prompts.py", "server.py", "examples.py"}
# Lists whose entries the interface shows.
_SHOWN = re.compile(r"note|warning|problem|applied|skipped|steps|fixes|message", re.IGNORECASE)
# Raised for programmers; nothing a user does reaches them.
_INTERNAL = {
    "Non-finite JSON number",  # caught at once and reported as "not valid JSON"
    "No offline builder for {}.",
    "No addresses returned for {}",
}


# Blanks that hold something other than a number or a name.
_WORDS = {"unit": "groups", "axis": "x", "part": "dose", "column": "'7'", "word": "EC50", "who": " of 7", "example": ", for example '>10'", "hint": "; '7' holds times for them: put all times in one column, in the same unit"}


def _sample(value: ast.FormattedValue) -> str:
    """Something the blank could hold: numbers are formatted the way the source formats them."""
    word = _WORDS.get(ast.unparse(value.value))
    if word:
        return word
    if isinstance(value.value, ast.IfExp) and _text(value.value.body):
        return _text(value.value.body)[1]
    if isinstance(value.value, ast.Call) and ast.unparse(value.value.func) == "tag":
        return "'7'"  # plot_bio_columns.tag puts names in quotes
    spec = "".join(part.value for part in value.format_spec.values if isinstance(part, ast.Constant)) if value.format_spec else ""
    for number in (7, 7.0):
        try:
            text = format(number, spec)
            break
        except ValueError:
            text = "7"
    return repr(text) if value.conversion == ord("r") else text


def _text(node: ast.AST) -> tuple[str, str] | None:
    """A string literal as ``(template, sample)``, or None when it is not one."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value, node.value
    if isinstance(node, ast.JoinedStr):
        parts = [(p.value, p.value) if isinstance(p, ast.Constant) else ("{}", _sample(p)) for p in node.values]
        return "".join(p[0] for p in parts), "".join(p[1] for p in parts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _text(node.left), _text(node.right)
        if left or right:
            left, right = left or ("{}", "7"), right or ("{}", "7")
            return left[0] + right[0], left[1] + right[1]
    return None


def _texts(node: ast.AST) -> list[tuple[str, str]]:
    if isinstance(node, ast.IfExp):
        return _texts(node.body) + _texts(node.orelse)
    if isinstance(node, (ast.List, ast.Tuple)):
        return [t for item in node.elts for t in _texts(item)]
    if isinstance(node, ast.BoolOp):
        return [t for item in node.values for t in _texts(item)]
    if isinstance(node, ast.ListComp):
        return _texts(node.elt)
    if isinstance(node, ast.Subscript):
        return _texts(node.value)
    found = _text(node)
    return [found] if found else []


class _Constants(ast.NodeTransformer):
    """Write out module constants that stand inside a message."""

    def __init__(self, tree: ast.Module):
        self.texts = {
            node.targets[0].id: node.value for node in tree.body
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
            and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
        }

    def visit_FormattedValue(self, node: ast.FormattedValue) -> ast.AST:
        return self.texts.get(node.value.id, node) if isinstance(node.value, ast.Name) else node


def _messages(tree: ast.Module) -> list[tuple[int, str, str]]:
    out: list[tuple[int, str, str]] = []
    tree = _Constants(tree).visit(tree)

    def take(node: ast.AST) -> None:
        out.extend((node.lineno, *t) for t in _texts(node))

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = ast.unparse(node.func)
            if name.endswith("Error"):
                for arg in [*node.args, *(k.value for k in node.keywords)]:
                    take(arg)
            elif isinstance(node.func, ast.Attribute) and (node.func.attr == "note" or (node.func.attr in ("append", "extend", "insert") and _SHOWN.search(name))):
                for arg in node.args:
                    take(arg)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(_SHOWN.search(ast.unparse(t)) for t in targets) and isinstance(node.value, (ast.List, ast.JoinedStr, ast.ListComp, ast.Subscript)):
                take(node.value)
        elif isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values, strict=True):
                if isinstance(key, ast.Constant) and isinstance(key.value, str) and _SHOWN.search(key.value):  # {"message": "..."}, {"notes": [...]}
                    take(value)
        elif isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple):
            for item in node.value.elts:
                if isinstance(item, ast.List):
                    take(item)
        elif isinstance(node, ast.FunctionDef) and _SHOWN.search(node.name):
            for item in ast.walk(node):
                if isinstance(item, ast.Return) and item.value is not None:
                    take(item.value)
    return [m for m in out if " " in m[1].strip() and not m[1].startswith("<")]  # "<" is markup around a message


def collect() -> dict[str, str]:
    """``{sample message: where it comes from}`` for the whole package."""
    found: dict[str, str] = {}
    for path in sorted(PACKAGE.rglob("*.py")):
        if path.name in _NOT_THE_BROWSER:
            continue
        for line, template, sample in _messages(ast.parse(path.read_text(encoding="utf-8"))):
            if template not in _INTERNAL and not re.search(r"[\u4e00-\u9fff]", template):
                found.setdefault(sample, f"{path.relative_to(PACKAGE).as_posix()}:{line}")
    return found


def test_the_collector_sees_the_different_ways_a_message_is_written():
    seen = {m[1] for m in _messages(ast.parse('''
NEEDS = "It needs a column."
def f(n, bad):
    notes = ["made in a list", f"with a {n} inside"]
    notes.append(f"added {n} later")
    issues.append({"code": "x", "message": f"'{n}' is off."})
    info["stats"] = {"notes": ["kept in a dict", f"{n} of them"], "test": "not a message"}
    out = {"notes": notes or ["nothing to say"]}
    pen.note("drawn beside it")
    notes = [f"{c} looks odd" for c in bad][:1]
    if bad:
        raise PlotError(f"No {n!r} here." if n else "Nothing here.")
        raise PlotError(f"{NEEDS} Choose one.")
    return scene, ["no operations given"]

def coding_note(name):
    return f"{name} was read as the event" if name else None
'''))}
    assert seen == {"made in a list", "drawn beside it", "{} looks odd", "with a {} inside", "added {} later", "'{}' is off.", "kept in a dict", "{} of them", "nothing to say", "No {} here.", "Nothing here.", "no operations given", "{} was read as the event", "It needs a column. Choose one."}


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_every_engine_message_has_a_chinese_translation():
    found = collect()
    assert len(found) > 250, "the collector no longer finds the messages"
    script = (
        f"import {{ say }} from {json.dumps(NOTES.as_uri())};"
        f"import {{ setLang }} from {json.dumps((NOTES.parent / 'i18n.js').as_uri())};"
        "let raw = ''; for await (const part of process.stdin) raw += part;"
        "setLang('zh');"
        "process.stdout.write(JSON.stringify(JSON.parse(raw).map(say)));"
    )
    proc = subprocess.run(
        [NODE, "--input-type=module", "-e", script],
        input=json.dumps(list(found)), capture_output=True, text=True, encoding="utf-8", timeout=40, check=False,
    )
    assert proc.returncode == 0, proc.stderr
    said = dict(zip(found, json.loads(proc.stdout), strict=True))
    english = [f"{found[text]}  {text}" for text, out in said.items() if not re.search(r"[\u4e00-\u9fff]", out)]
    assert not english, "No Chinese in notes.js for:\n" + "\n".join(english)
    half = [f"{found[text]}  {out}" for text, out in said.items() if re.search(r"\b(the|and|was|were|is|are|of|to)\b", out)]
    assert not half, "Half translated:\n" + "\n".join(half)
