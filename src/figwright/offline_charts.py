"""Choosing and changing a chart from a sentence, with text rules instead of a model.

:mod:`figwright.offline_sentence` separates titles, quotes and column names from
the request, so only the request itself is matched here. A chart that exists
changes its kind only when a chart is asked for: "make the curve thicker" is not
a line chart, and "Cell survival" on an axis is not a survival curve.
"""

from __future__ import annotations

from typing import Any

from .offline_columns import CATEGORIES, _by, columns_for, exchanges, left_out, related
from .offline_filters import Found, merge_filters, parse_filters
from .offline_groups import crowded, is_id, is_person, keep_apart, name_groups, other_chart, ranked, unnamed_note
from .offline_kinds import BIO, FLAT, is_condition, is_time, kind_of, number_columns, timeless
from .offline_notes import fold_note, statistic_note
from .offline_rest import leftovers, rest_notes
from .offline_sentence import Request, has, read
from .offline_settings import error_bars, label_column, left_out_notes, look, settings, wanted


def _effects(names: list[str]) -> tuple[str | None, str | None]:
    """The fold change and p value columns of a table of differential expression."""
    low = {n.lower(): n for n in names}
    change = next((low[k] for k in ("log2fc", "log2foldchange", "logfc") if k in low), None)
    return change, next((low[k] for k in ("padj", "p.adj", "fdr", "pvalue", "p_value", "p.value", "p") if k in low), None)


def _new_spec(req: Request, columns: list[dict], kind: str | None, found: Found | None = None) -> dict[str, Any]:
    """A chart for the table from scratch, with the columns that were named and sensible ones for the rest. ``found`` holds the filters it gets."""
    label = label_column(req)
    if kind in BIO:
        # The table decides the rest, so nothing is filled in here.
        return {"kind": kind, **columns_for(kind, req, columns, {}, label), **settings(kind, req, {}), **req.labels}
    off = left_out(req, kind or "bar")
    usable = [c for c in columns if c["name"] not in off] or columns
    names = [c["name"] for c in usable]
    numeric = number_columns(usable)
    # A numeric column holding one repeated value is a label ("dose = 1 everywhere"),
    # not the thing measured, so it is the last choice when nothing was named.
    uniq = {c["name"]: int(c.get("unique") or 0) for c in columns}
    # Two groups that were picked, or only named, are there to be compared. One that is left out says nothing about the axis, unless only one other remains.
    rules = (found.rules if found else None) or []
    loose = [i for *_, holders in (found.loose if found else []) for i in holders]
    chosen = next((r["column"] for r in rules if r["op"] == "in" and len(r["values"]) > 1), None) or next((req.names[i] for i in loose if loose.count(i) > 1), None)
    poor = {r["column"] for r in rules if r["op"] == "not_in" and uniq[r["column"]] - len(r["values"]) < 2}
    ids = {c["name"] for c in usable if is_id(c)}
    if kind in ("box", "violin"):  # patient numbers that never repeat are no groups
        poor |= {c["name"] for c in usable if c.get("unique") == c.get("rows")}
    categorical = sorted((n for n in names if n not in numeric), key=lambda n: (n != chosen, n in ids, n in poor))
    set_up = {n for n in numeric if is_condition(n) and uniq[n] <= CATEGORIES}  # doses and days were chosen, not measured
    measured = sorted((n for n in numeric if n not in ids), key=lambda n: (n in set_up, -uniq[n])) or numeric
    varying = [c for c in measured if uniq[c] > 1] or measured
    varying = [c for c in varying if c not in set_up] or varying
    change, p = _effects(names)
    if kind is None and change and p:
        kind = "volcano"
    if kind is None and (pair := related(req, columns, None)):
        kind = _along(pair, columns)
    picked = chosen if chosen in numeric and not set(categorical) - ids else None  # "group 0 vs group 2" in a table of numbers
    across = columns_for("bar", req, columns, {}, label).get("x") or picked if kind is None else None
    if kind is None and numeric and (categorical or across) and (error_bars(req, None)[1] or req.find(_MEAN)):
        kind = "bar"  # a box plot has no error bars, and shows the median
    if kind is None:
        if numeric and (categorical or picked or across in _by(req.said, req)):
            first = next(c for c in columns if c["name"] == (across or categorical[0]))
            repeated = first.get("unique", 0) and first.get("rows", 0) and first["unique"] < first["rows"]
            kind = "box" if repeated else "bar"
        else:
            kind = "scatter" if len(measured) >= 2 else "hist" if numeric else "bar"
    asked = columns_for(kind, req, columns, {}, label)
    first_name = next((n for n in names if n not in ids), names[0] if names else None)
    spec: dict[str, Any] = {"title": "", "kind": kind}
    x = asked.get("x")
    if kind == "volcano":
        p = p or (numeric[1] if len(numeric) > 1 else None)
        spec.update(x=x or change or (numeric[0] if numeric else None), y=asked.get("y") or ([p] if p else []), label=label or (categorical[0] if categorical else None))
    elif kind in FLAT:
        x = x or picked or (categorical or [first_name])[0]
        ys = [c for c in varying if c != x]
        spec.update(x=x, y=ys[:6] if kind == "bar" else ys[:1])
    elif kind == "line":
        spec.update(x=x or next((n for n in names if is_time(n) and uniq[n] > 1), first_name))
        spec["y"] = [c for c in varying if c != spec["x"]][:6]
    elif kind == "scatter":
        pool = varying if len(varying) > 1 else measured
        y = (asked.get("y") or [None])[0]
        x = x or next((c for c in pool if c != y), None)
        spec.update(x=x, y=[y] if y else [c for c in pool if c != x][:1])
        groups = [n for n in categorical if n not in ids and 1 < uniq[n] <= 10]
        if groups:
            spec["group"] = groups[0]
    elif kind == "hist":
        spec.update(x=x or (varying or [None])[0], y=[])
    elif kind == "heatmap":
        spec.update(x=x or (categorical[0] if categorical else None), y=numeric)
    spec.update(asked | settings(kind, req, {}) | req.labels)
    return spec


def plot_spec(prompt: str, columns: list[dict]) -> dict:
    """Choose a chart for a table. ``columns`` is ``[{"name", "type", "unique"}]``, best with every distinct value of a column under ``"values"``."""
    return plot_edit(prompt, columns)


def _new_kind(current: dict, fresh: dict, columns: list[dict], asked: dict, each: bool) -> dict:
    """Another kind of chart for the same data: the columns stay where they still make sense."""
    kind, was = fresh["kind"], current.get("kind")
    unique = {c["name"]: int(c.get("unique") or 0) for c in columns}
    numbers = number_columns(columns)
    if {kind, was} & set(BIO):
        # Keep the look; the columns mean something else in these charts.
        keep = ("theme", "palette", "font_size", "line_width", "marker_size", "grid", "line_style", "width", "height", "filters", "title")
        out = {k: current[k] for k in keep if k in current} | {k: v for k, v in fresh.items() if v not in (None, "", [])}
        if was == "dose" and kind in ("scatter", "line"):  # doses against responses, as before
            out.update({k: current.get(k) for k in ("x", "y", "group") if k not in asked})
        elif kind in FLAT and was in BIO:
            # The same measurement for the same groups: times, responses or estimates.
            x, y, group = current.get("x"), current.get("y") or [], current.get("group")
            places = {"survival": (group, [x], None), "forest": (x, y[:1], None), "dose": (x, y, group) if unique.get(x, 0) <= 20 else (group, y, None)}[was]
            out.update({k: v for k, v in zip(("x", "y", "group"), places, strict=True) if k not in asked and v not in (None, [None], [])})
        return out
    out = {**current, "kind": kind}
    if kind in FLAT and was in (*FLAT, "line") and current.get("y"):
        return out | asked
    drawn = [c for c in ([current.get("x")] if was == "hist" else current.get("y") or []) if c in numbers]
    for key in ("x", "y", "group", "label"):
        if fresh.get(key) not in (None, "", []):
            out[key] = fresh[key]
    # The measurement on show stays on show unless another one was named.
    if drawn and kind == "hist" and "x" not in asked:
        out["x"] = drawn[0]
    elif drawn and "y" not in asked and (kind == "line" or kind in FLAT):
        out["y"] = [c for c in drawn if c != out["x"]][:6 if kind in ("line", "bar") else 1] or out["y"]
    elif drawn and "y" not in asked and kind == "scatter":
        pool = [out["x"], *(out["y"] or [])]
        if "x" not in asked:
            out["x"] = next((c for c in pool if c != drawn[0]), out["x"])
        out["y"] = [c for c in (*drawn, *pool) if c != out["x"]][:1]
    if kind == "line":
        out["y"] = asked.get("y") or out["y"]
        before = current.get("x")
        # Bars over treatments become one line for each treatment, not the mean of them all.
        if "x" in asked and was in FLAT and not out.get("group") and len(out["y"]) == 1 and before not in (*numbers, out["x"]) and 1 < unique.get(before, 0) <= 12 and (each or not any(c["name"] == before and is_id(c) for c in columns)):
            out["group"] = before
    return out


_MEAN = r"(?<![a-z])(?:means?|averages?|averaged)(?![a-z])|平均值?|均值|均数"


def _along(pair: tuple, columns: list[dict]) -> str | None:
    """How one measurement is drawn along another when no chart was named: points, or a line when the second one has few values, such as doses."""
    x = next(c for c in columns if c["name"] == pair[1])
    if x.get("type") != "number":
        return None
    few = CATEGORIES if is_condition(pair[1]) else 8  # scores in whole numbers have few values as well
    return "line" if 1 < int(x.get("unique") or 0) <= few and int(x.get("unique") or 0) < int(x.get("rows") or 0) else "scatter"


def _axis_titles(req: Request, spec: dict) -> dict[str, str]:
    """The title for the axis a renamed column stands on: "change BMI to BMI (kg/m2)"."""
    out = {}
    for name, title in req.renamed.items():
        if spec.get("y") == [name] and spec.get("kind") not in ("survival", "forest"):
            out["ylabel"] = title
        elif spec.get("x") == name:
            out["xlabel"] = title
    return out


def _choose(req: Request, swaps: list, columns: list[dict], current: dict, found: Found) -> dict:
    """The chart after the sentence, apart from filters."""
    kind = kind_of(req, columns, current.get("kind"))
    pair = related(req, columns, None) if current.get("kind") not in (*BIO, "volcano", "heatmap", None) else None
    if not kind and pair and _along(pair, columns) == "scatter":
        kind = "scatter"  # bars have no place for a second measurement
    if not kind and current.get("kind") == "survival":
        kind = other_chart(req, columns)
    if not current:
        out = _new_spec(req, columns, kind, found)
        return out | _axis_titles(req, out) | look(req, {}) | req.labels
    was = current.get("kind")
    kind = kind or was
    label = label_column(req)
    alike = kind == was or {kind, was} <= {*FLAT, "line"}  # a column can take the place of another only where places mean the same
    asked = columns_for(kind, req, columns, current, label, swaps if alike else None)
    out = current | asked if kind == was else _new_kind(current, _new_spec(req, columns, kind), columns, asked, any(map(is_person, req.unnamed)))
    chosen = settings(kind, req, current)
    out.update(chosen | look(req, current))
    if isinstance(out.get("guessed"), dict):  # what the sentence names is no longer a guess
        out["guessed"] = {k: v for k, v in out["guessed"].items() if k not in asked and k not in chosen}
    if label:
        out["label"] = label
    # A title written for one column would be wrong on another.
    for axis in ("x", "y"):
        if current.get(f"{axis}label") and out.get(axis) != current.get(axis):
            out[f"{axis}label"] = ""
    return out | _axis_titles(req, out) | req.labels


# On a volcano plot "p < 0.01" moves the cut-off line; it does not hide the other genes.
_CUT_OFFS = r"^[pq]$|p[\s_.-]?(?:val|adj)|adj[\s_.-]?p|q[\s_.-]?val|fdr|fc$|fold"


def plot_edit(prompt: str, columns: list[dict], current: dict | None = None, *, notes: list[str] | None = None) -> dict:
    """Change an existing chart from a sentence ("改成箱线图，加显著性", "no error bars, log scale").

    Without a current chart this is :func:`plot_spec`. With one, only what the
    sentence mentions changes; everything else is kept. ``notes`` collects what
    the person should be told, such as that nothing was understood.
    """
    current = current or {}
    req = read(prompt, columns)
    name_groups(req, columns, current)
    swaps = exchanges(req, fresh=not current)
    whole = req.marked
    kind = kind_of(req, columns, current.get("kind")) or current.get("kind")
    volcano = kind == "volcano" or (not kind and all(_effects([c["name"] for c in columns])))
    # A column named in a filter is not a new axis, so the filters are taken out first.
    found = parse_filters(req, columns, current, thresholds=_CUT_OFFS if volcano else "")
    req.settle(found.rest)
    out = _choose(req, swaps, columns, current, found)
    new_notes = [*statistic_note(req, out, columns, current), *fold_note(req, out)]
    if out.get("kind"):
        new_notes += left_out_notes(out["kind"], wanted(out["kind"], req, current))
    if not current:  # a value may be in several columns, and the ones on the chart come first
        req.settle(whole)
        found = parse_filters(req, columns, out, thresholds=_CUT_OFFS if volcano else "")
    named = req.columns(whole)
    ranked(out, found, columns, current, named)
    new_notes += [*crowded(req, out, found, columns, current, named), *keep_apart(out, found, columns, current, named)]
    if out.get("kind") not in BIO and not is_time(out.get("x")) and timeless(req, columns):
        new_notes.append("offline demo: nothing is drawn over time, because the table has no column of times, or only one time in it. If there is one under another name, write 'x axis' and its name.")
    new_notes += [*unnamed_note(req, out, found, columns, current, named), *found.notes]
    if found.rules or found.clear:
        out["filters"] = merge_filters([] if found.clear else current.get("filters") or [], found.rules or [])
    more = [c for c in req.added if current.get("kind") == out.get("kind") and c in (out.get("y") or []) and c not in (current.get("y") or [])]
    lost = [c for c in current.get("y") or [] if c not in (out.get("y") or []) and c not in req.away]
    if more and lost:
        new_notes.append(f"offline demo: this chart shows one measurement, so '{more[0]}' took the place of '{lost[0]}'. A bar or line chart without groups can show both.")
    rest = leftovers(req, found, out, columns)
    last_notes = rest_notes(rest, found)
    if current:
        names = {c["name"] for c in columns}
        out.update({key: None for key in ("x", "group", "label") if out.get(key) and out[key] not in names})
        if isinstance(out.get("y"), list):
            out["y"] = [c for c in out["y"] if c in names]
        same = all((out.get(k) or None) == (current.get(k) or None) for k in {*out, *current} - {"guessed"})
        if not new_notes and same and not any(has("fully parsed|nothing was done", note) for note in last_notes):
            last_notes = [(  # nothing was understood, and that says it all
                "offline demo: the chart was not changed. Either it already looks like that, or the sentence was not understood. The text rules know chart types, "
                "columns for the axes and groups, titles, error bars, significance, fitted curves, log axes, greyscale and colour-blind safe colours, "
                "line width, text size, a size in mm, and filters."
            )]
    if notes is not None:
        notes += new_notes + last_notes
    return out
