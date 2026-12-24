"""PRISMA 2020 flow diagram for systematic reviews.

The box structure and wording follow the PRISMA 2020 flow diagram for new
systematic reviews that searched databases and registers (Page MJ et al.,
"The PRISMA 2020 statement", BMJ 2021;372:n71, CC BY 4.0). The Chinese labels
are our own translation.

Besides drawing, :func:`prisma_check` does the arithmetic reviewers do by hand:
it fills in numbers that follow from the others and reports any that do not add up.
Every row and count it is given is either used or complained about, because a
number that is quietly left out changes the totals.
"""

from __future__ import annotations

import math
import re
from itertools import pairwise
from typing import Any

from ..text import text_width
from .common import MARGIN, Canvas, as_list, clean, has_cjk

BOX_W = 310.0
COL_GAP = 64.0
ROW_GAP = 34.0
PHASE_W = 30.0
PHASE_GAP = 16.0
MAX_ROWS = 60  # databases, or reasons, in one box
MAX_NAME = 200  # characters
MAX_COUNT = 10**12
# Text in place of the count of databases or registers; any other text without a digit is a name.
WORDS = {
    **dict.fromkeys(("", "-", "–", "—", "/", "n/a", "na", "null", "nan", "not applicable", "不适用"), ""),
    **dict.fromkeys(("none", "no", "nil", "无", "没有"), "none"),
    **dict.fromkeys(("unknown", "unclear", "not known", "not reported", "not given", "not stated", "not available", "nr", "tbd", "未知", "不详", "不明", "不清楚", "未报告", "未提供", "待定"), "unknown"),
}
COUNTS = ("databases", "registers", "duplicates", "automation", "other_removed", "screened", "excluded", "sought", "not_retrieved", "assessed", "included_studies", "included_reports")

_T = {
    "en": {
        "identification": "Identification",
        "screening": "Screening",
        "included": "Included",
        "identified": "Records identified from:",
        "databases": "Databases",
        "registers": "Registers",
        "removed": "Records removed before screening:",
        "duplicates": "Duplicate records removed",
        "automation": "Records marked as ineligible by automation tools",
        "other_removed": "Records removed for other reasons",
        "screened": "Records screened",
        "excluded": "Records excluded",
        "sought": "Reports sought for retrieval",
        "not_retrieved": "Reports not retrieved",
        "assessed": "Reports assessed for eligibility",
        "excluded_reports": "Reports excluded:",
        "included_studies": "Studies included in review",
        "included_reports": "Reports of included studies",
        "n": "(n = {})",
    },
    "zh": {
        "identification": "识别",
        "screening": "筛选",
        "included": "纳入",
        "identified": "检索获得的记录：",
        "databases": "数据库",
        "registers": "注册库",
        "removed": "筛选前剔除的记录：",
        "duplicates": "重复记录",
        "automation": "自动化工具判定为不合格的记录",
        "other_removed": "因其他原因剔除的记录",
        "screened": "筛选的记录",
        "excluded": "排除的记录",
        "sought": "尝试获取全文的报告",
        "not_retrieved": "未能获取的报告",
        "assessed": "评估合格性的报告",
        "excluded_reports": "排除的报告：",
        "included_studies": "纳入研究",
        "included_reports": "纳入研究的报告",
        "n": "（n = {}）",
    },
}


def label(key: str, lang: str) -> str:
    """The name of a box or count, the same in the figure, the form and the messages."""
    return _T[lang][key].rstrip(":：")


def _bare(value: Any) -> bool:
    """Whether ``value`` is a number standing where a list of names could be: the total."""
    if isinstance(value, str):
        return bool(re.fullmatch(r"[-+]?[\d\s,，.]*\d[\d\s,，.]*", value.strip()))
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _says(value: Any) -> str:
    """What stands in place of the count of databases or registers: ``names``, ``unknown``, ``none``, or ``""`` for a count or nothing."""
    if isinstance(value, (list, tuple, dict)):
        return "names"
    if not isinstance(value, str) or any(ch.isdigit() for ch in value):
        return ""
    word = value.strip(" \t\r\n.。()（）").lower()
    return WORDS.get(word, "names" if word.strip("?？ ") else "unknown")


def _added(rows: list[tuple[str, int | None]]) -> int | None:
    """The counts of ``rows`` added up, or None while one of them is unknown."""
    counts = [n for _name, n in rows if n is not None]
    return sum(counts) if rows and len(counts) == len(rows) else None


def _agree(warnings: list[str], what: str, added: int | None, total: int | None) -> int | None:
    """The total to go on: what the parts add up to, if that is known. A different total that was given is reported."""
    if added is None:
        return total
    if total is not None and added != total:
        warnings.append(f"{what}: the counts add up to {added}, but {total} was given as the total.")
    return added


def _count(value: Any) -> int | None:
    """The number of records in ``value``, or None when it is blank or text without a digit, such as "unknown". Anything else is a ValueError."""
    if isinstance(value, str):
        digits = "".join(value.split()).replace(",", "").replace("，", "")
        if not any(ch.isdigit() for ch in digits):
            return None
        if not digits.isdecimal() or len(digits) > 20:
            raise ValueError(value)
        value = int(digits)
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= MAX_COUNT or value != int(value):
        raise ValueError(value)
    return int(value)


def _read(content: dict) -> tuple[dict, list[str], list[str]]:
    """``(numbers, problems, notes)``: what was given, entries that cannot be used, and names that were shortened."""
    problems: list[str] = []
    notes: list[str] = []

    def number(value: Any, what: str) -> int | None:
        try:
            return _count(value)
        except ValueError:
            problems.append(f"{what}: '{clean(value, 40)}' is not a usable count. Give a whole number of 0 or more.")
            return None

    def rows(value: Any, key: str, name_keys: tuple[str, ...]) -> list[tuple[str, int | None]]:
        out: list[tuple[str, int | None]] = []
        if isinstance(value, dict) and not any(k in value for k in name_keys):
            value = [{"name": k, "n": v} for k, v in value.items()]
        for raw in as_list(value):
            row = raw if isinstance(raw, dict) else {"name" if isinstance(raw, str) else "n": raw}
            name = next((clean(row[k], 10_000) for k in name_keys if row.get(k)), "")
            n = number(row.get("n", row.get("count", row.get("value"))), clean(name, 60) or label(key, "en"))
            if name:
                if len(name) > MAX_NAME:
                    name = name[: MAX_NAME - 1].rstrip() + "…"
                    notes.append(f"A name longer than {MAX_NAME} characters was shortened: {name[:60]}…")
                out.append((name, n))
            elif n is not None:
                problems.append(f"{label(key, 'en')}: the count {n} has no name.")
        return out

    def rows_or_total(key: str, others: tuple[str, ...], name_keys: tuple[str, ...]) -> tuple[list[tuple[str, int | None]], int | None]:
        """The rows under any of these keys, and the total: from its own key, or the number that stands in place of a list."""
        found: list[tuple[str, int | None]] = []
        total = number(content.get(f"{key}_total"), label(key, "en"))
        for source in (key, *others):
            value = content.get(source)
            if source in COUNTS and source not in named:
                continue  # read as a count of its own
            if _bare(value):
                total = _agree(notes, label(key, "en"), number(value, label(key, "en")), total)
            elif value:
                have = {name for name, _n in found}  # the same row under two keys is one row
                found += [row for row in rows(value, key, name_keys) if row not in found and (row[1] is not None or row[0] not in have)]
        return found, total

    source_keys = ("name", "source", "database", "register")
    named = {key for key in ("databases", "registers") if _says(content.get(key)) == "names"}
    d: dict[str, Any] = {key: None if key in named else number(content.get(key), label(key, "en")) for key in COUNTS}
    if d["included_studies"] is None:
        d["included_studies"] = number(content.get("included"), label("included_studies", "en"))
    d["sources"], d["identified_total"] = rows_or_total("identified", ("sources", "databases"), source_keys)
    d["register_rows"] = rows(content["registers"], "registers", source_keys) if "registers" in named else []
    if d["register_rows"]:
        d["registers"] = _added(d["register_rows"])
    elif d["sources"] and _says(content.get("registers")) == "unknown":
        d["register_rows"] = [("", None)]  # drawn below the databases, and the sum stays open
    elif _says(content.get("registers")) == "none":
        d["registers"] = 0
    d["reasons"], d["reasons_total"] = rows_or_total("excluded_reports", ("reasons",), ("reason", "name"))
    for key, n in (("identified", len(d["sources"]) + len(d["register_rows"])), ("excluded_reports", len(d["reasons"]))):
        if n > MAX_ROWS:
            problems.append(f"{label(key, 'en')}: {n} rows were given and the figure holds {MAX_ROWS}. Combine the smaller ones.")
    return d, problems, notes


def prisma_problems(content: dict) -> list[str]:
    """Entries that have to be corrected before the diagram can be drawn."""
    return _read(content)[1]


def prisma_check(content: dict) -> tuple[dict, list[str]]:
    """Return ``(numbers, warnings)``: derived values filled in, inconsistencies listed.

    ``numbers["checked"]`` is how many sums could be compared with a number that was given.
    Raises ValueError for an entry that is not a count or has no name.
    """
    d, problems, warnings = _read(content)
    if problems:
        raise ValueError(problems[0])
    d["checked"] = 0

    def agree(key: str, counts: list[int | None], total: int | None) -> int | None:
        """What ``counts`` add up to, or the total that was given while one of them is unknown."""
        if None in counts or not counts:
            known = sum(n for n in counts if n is not None)
            if total is not None and known > total:
                warnings.append(f"{label(key, 'en')}: {total} - {known} is negative; check the numbers.")
            return total
        d["checked"] += total is not None
        return _agree(warnings, label(key, "en"), sum(counts), total)

    total, registers = d["identified_total"], d["registers"]
    sources = [n for _name, n in d["sources"]]
    databases = agree("databases", sources, d["databases"])
    # Named registers show their own counts; next to named databases, registers count only when they are mentioned.
    unnamed = d["register_rows"] == [("", None)] or not (d["register_rows"] or sources)
    if total is not None and registers is not None and d["databases"] is None and not sources:
        # Only the total and the registers were given: the other records came from the databases.
        identified = total
        if total >= registers:
            d["databases"] = total - registers
        else:
            warnings.append(f"{label('databases', 'en')}: {total} - {registers} is negative; check the numbers.")
    elif total is not None and registers is None and unnamed and databases is not None and total >= databases:
        # The other way round: what the databases leave of the total came from the registers.
        identified, d["registers"], d["register_rows"] = total, total - databases, []
    else:
        parts = [databases] if databases is not None else sources or [None if registers is None else 0]
        parts += [n for _name, n in d["register_rows"]] or [registers or 0]
        identified = agree("identified", parts, total)
    d["identified_total"] = identified
    removed_parts = [d["duplicates"], d["automation"], d["other_removed"]]
    removed = sum(v or 0 for v in removed_parts) if any(v is not None for v in removed_parts) else None
    d["removed_total"] = removed
    reasons_total = agree("excluded_reports", [n for _name, n in d["reasons"]], d["reasons_total"])
    d["reasons_total"] = reasons_total

    def derive(key: str, a: int | None, b: int | None, what: str) -> None:
        if a is None or b is None:
            return
        expect = a - b
        d["checked"] += d[key] is not None
        if d[key] is None:
            if expect >= 0:
                d[key] = expect
            else:
                warnings.append(f"{what}: {a} - {b} is negative; check the numbers.")
        elif d[key] != expect:
            warnings.append(f"{what}: expected {a} - {b} = {expect}, but {d[key]} was given.")

    derive("screened", identified, removed if removed is not None else (0 if identified is not None and d["screened"] is None else None), "Records screened")
    derive("sought", d["screened"], d["excluded"], "Reports sought for retrieval")
    derive("assessed", d["sought"], d["not_retrieved"] if d["not_retrieved"] is not None else (0 if d["assessed"] is None and d["sought"] is not None else None), "Reports assessed for eligibility")
    if d["assessed"] is not None and reasons_total is not None:
        expect = d["assessed"] - reasons_total
        d["checked"] += d["included_reports"] is not None or d["included_studies"] is not None
        if d["included_reports"] is not None:
            if d["included_reports"] != expect:
                warnings.append(f"Reports of included studies: expected {d['assessed']} - {reasons_total} = {expect}, but {d['included_reports']} was given.")
        elif expect < 0:
            warnings.append(f"Included: {d['assessed']} - {reasons_total} is negative; check the numbers.")
        elif d["included_studies"] is None:
            d["included_studies"] = expect
        elif d["included_studies"] < expect:
            d["included_reports"] = expect  # several reports can describe one study
        elif d["included_studies"] > expect:
            warnings.append(f"Studies included: {d['included_studies']} is more than the {expect} reports left after exclusions.")
    return d, warnings


def _fmt(n: int | None) -> str:
    return "?" if n is None else f"{n:,}"


def build_prisma(content: dict, theme: str | None = None) -> dict:
    """Build a PRISMA 2020 flow diagram. See :func:`prisma_check` for the accepted numbers."""
    d, warnings = prisma_check(content)
    lang = str(content.get("lang") or "").lower()
    c = Canvas(theme, "prisma", content.get("title"), 160)
    c.notes += warnings
    title = c.scene["title"]
    if lang not in ("zh", "en"):
        lang = "zh" if has_cjk(title, *(name for name, _n in d["sources"] + d["register_rows"] + d["reasons"])) else "en"
    T = _T[lang]
    fs = 14.0

    def n(v: int | None) -> str:
        return T["n"].format(_fmt(v))

    def line(label: str, v: int | None) -> str:
        return f"{label} {n(v)}"

    src_lines = [line(name, v) for name, v in d["sources"]] or [line(T["databases"], d["databases"])]
    if d["register_rows"]:
        src_lines += [line(name or T["registers"], v) for name, v in d["register_rows"]]
    elif d["registers"] is not None or not d["sources"]:
        src_lines.append(line(T["registers"], d["registers"]))
    if not d["sources"] and not d["register_rows"] and d["databases"] is None and d["registers"] is None and d["identified_total"] is not None:
        # Only the total is known: say that, rather than two boxes of "?".
        src_lines = [n(d["identified_total"])]
    elif d["identified_total"] is not None and any(v is None for _name, v in d["sources"] + d["register_rows"]):
        src_lines.insert(0, n(d["identified_total"]))  # the rows do not show what they add up to
    removed_lines = [line(T["duplicates"], d["duplicates"]), line(T["automation"], d["automation"]), line(T["other_removed"], d["other_removed"])]
    reason_lines = [line(name, v) for name, v in d["reasons"]] or [n(d["reasons_total"])]
    if d["reasons_total"] is not None and any(v is None for _name, v in d["reasons"]):
        reason_lines.insert(0, n(d["reasons_total"]))
    included = f"{T['included_studies']}\n{n(d['included_studies'])}"
    if d["included_reports"] is not None:
        included += f"\n{T['included_reports']}\n{n(d['included_reports'])}"

    rows: list[tuple[str, str, str, str | None, str]] = [
        # (phase, id, left text, right text, right alignment)
        ("identification", "identified", T["identified"] + "\n" + "\n".join(src_lines), T["removed"] + "\n" + "\n".join(removed_lines), "left"),
        ("screening", "screened", f"{T['screened']}\n{n(d['screened'])}", f"{T['excluded']}\n{n(d['excluded'])}", "center"),
        ("screening", "sought", f"{T['sought']}\n{n(d['sought'])}", f"{T['not_retrieved']}\n{n(d['not_retrieved'])}", "center"),
        ("screening", "assessed", f"{T['assessed']}\n{n(d['assessed'])}", T["excluded_reports"] + "\n" + "\n".join(reason_lines), "left"),
        ("included", "included", included, None, "center"),
    ]

    width = 2 * MARGIN + PHASE_W + PHASE_GAP + 2 * BOX_W + COL_GAP
    top = c.title(title, width, fs=22) if title else MARGIN
    x_left = MARGIN + PHASE_W + PHASE_GAP
    x_right = x_left + BOX_W + COL_GAP
    inner = BOX_W - 24

    y = top
    spans: dict[str, list[float]] = {}
    for i, (phase, rid, left, right, ralign) in enumerate(rows):
        lh = c.text_size(left, inner, fs)[1] + 24
        rh = c.text_size(right, inner, fs)[1] + 24 if right else 0.0
        h = max(lh, rh, 58.0)
        lalign = "left" if (i == 0) else "center"
        c.add("rect", x_left, y + (h - lh) / 2, BOX_W, lh, id=rid, text=left, fontSize=fs, align=lalign, fill=c.bg, stroke=c.line, strokeWidth=1.5, role="prisma-box")
        if right:
            c.add("rect", x_right, y + (h - rh) / 2, BOX_W, rh, id=f"{rid}_out", text=right, fontSize=fs, align=ralign, fill=c.bg, stroke=c.line, strokeWidth=1.5, role="prisma-side")
            c.edge(rid, f"{rid}_out", fromSide="right", toSide="left", width=1.5)
        spans.setdefault(phase, [y, y + h])[1] = y + h
        y += h + ROW_GAP
    for a, b in pairwise(rows):
        c.edge(a[1], b[1], fromSide="bottom", toSide="top", width=1.5)

    # Rotated phase labels down the left edge.
    for _k, phase in enumerate(("identification", "screening", "included")):
        y0, y1 = spans[phase]
        length = y1 - y0
        cx, cy = MARGIN + PHASE_W / 2, (y0 + y1) / 2
        # A short phase (one row of boxes) needs a smaller label, or the word would wrap.
        label_fs = max(8.0, min(float(fs), (length - 24) / max(0.1, text_width(T[phase], 1.0, True))))
        c.add("rect", cx - length / 2, cy - PHASE_W / 2, length, PHASE_W, id=f"phase_{phase}", text=T[phase], rotation=-90, fill=c.soft(0), stroke=c.strong(0), strokeWidth=1.5, fontSize=round(label_fs, 1), fontWeight="bold", role="phase")

    return c.finish(width, y - ROW_GAP + MARGIN)
