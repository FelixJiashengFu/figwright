"""Row filters asked for in a sentence, read with text rules ("only A, B", "score >= 20")."""

from __future__ import annotations

import re

_INTENT = re.compile(
    r"\b(?:filter|subset|only|keep|exclude|without|where|top\s+\d+|first\s+\d+|above|below|greater|less)\b|\bbetween\s+[-+]?\d"
    r"|筛选|过滤|只看|只保留|仅保留|排除|去掉.*组|大于|小于|高于|低于|前\s*\d+",
    re.IGNORECASE,
)
_CLEAR = re.compile(
    r"(?:clear|remove|reset|no|drop)\s+(?:all\s+)?filters?|(?:清除|取消|去掉|重置)(?:所有|全部)?筛选",
    re.IGNORECASE,
)
# Parts of a chart that "without ..." and "only ..." switch, as opposed to groups of rows.
_PART = (
    r"(?:the\s+|any\s+)?(?:error|stat|significan|point|dot|bracket|log\b|linear|confidence|ci\b|band|risk|at[\s-]risk|number|censor|fit|curve|pool|diamond"
    r"|title|legend|grid|label|line|trend|regression|hazard|axis|colou?r|outlier|误差|显著|散点|数据点|曲线|置信|风险|图例|标题)"
)
_LIST = r"[,，、]|\band\b|\bor\b|和|与"


def _values(text: str) -> list[str]:
    return [v.strip(" '\"“”「」") for v in re.split(_LIST, text) if v.strip(" '\"“”「」")]


def parse_filters(text: str, columns: list[dict], current: dict | None) -> tuple[list[dict] | None, bool]:
    """Common filter wordings as ``(filters or None, whether one was asked for but not understood)``."""
    text = text.strip()
    if not text:
        return None, False
    if _CLEAR.search(text):
        return [], False

    num_cols = [c["name"] for c in columns if c.get("type") == "number"]
    text_cols = [c["name"] for c in columns if c.get("type") != "number"]
    all_cols = [c["name"] for c in columns]
    found: list[dict] = []

    # 1. Numeric range: "<col> between A and B" or "<col> >= A" / "<= B" / "> A" / "< B"
    for col in sorted(num_cols, key=len, reverse=True):
        esc = re.escape(col)
        m = re.search(rf"{esc}\s*(?:between|介于|在)\s*([+-]?\d+(?:\.\d+)?)\s*(?:and|to|~|-|到|和|至)\s*([+-]?\d+(?:\.\d+)?)", text, re.IGNORECASE)
        if m:
            lo, hi = float(m.group(1)), float(m.group(2))
            if lo <= hi:
                found.append({"column": col, "op": "range", "min": lo, "max": hi})
                continue
        lo = hi = None
        m_lo = re.search(rf"{esc}\s*(?:>=|>|≥|above|greater than|over|at least|大于等于|大于|高于|不低于|>=)\s*([+-]?\d+(?:\.\d+)?)", text, re.IGNORECASE)
        m_hi = re.search(rf"{esc}\s*(?:<=|<|≤|below|less than|under|at most|小于等于|小于|低于|不超过|<=)\s*([+-]?\d+(?:\.\d+)?)", text, re.IGNORECASE)
        if m_lo:
            lo = float(m_lo.group(1))
        if m_hi:
            hi = float(m_hi.group(1))
        if (lo is not None or hi is not None) and (lo is None or hi is None or lo <= hi):
            found.append({"column": col, "op": "range", "min": lo, "max": hi})

    # 2. Top N rows or categories: "top 10", "first 20 rows", "前 10 行"
    m_top = re.search(r"(?:\b(?:top|first)\s+(\d+)(?:\s+(rows?|groups?|categories?))?\b|前\s*(\d+)\s*(行|个?分组|个?类别)?)", text, re.IGNORECASE)
    if m_top:
        n = int(m_top.group(1) or m_top.group(3))
        unit = (m_top.group(2) or m_top.group(4) or "").lower()
        if n >= 1:
            target_col = None
            if any(u in unit for u in ("group", "cat", "组", "类")):
                target_col = (current or {}).get("group") or (current or {}).get("x") or (text_cols[0] if text_cols else None)
            found.append({"op": "top_n", "n": n, "column": target_col, "by": None})

    # 3. Categorical inclusion / exclusion: "col = a, b", "col != a", or "only/keep/exclude <vals>"
    for col in sorted(all_cols, key=len, reverse=True):
        esc = re.escape(col)
        m_ne = re.search(rf"{esc}\s*(?:!=|not in|排除)\s*([^\.;；\n]+)", text, re.IGNORECASE)
        if m_ne:
            vals = _values(m_ne.group(1))
            if vals:
                found.append({"column": col, "op": "not_in", "values": vals})
                continue
        m_eq = re.search(rf"{esc}\s*(?:=|==|\bin\b)\s*([^\.;；\n]+)", text, re.IGNORECASE)
        if m_eq:
            raw_rhs = m_eq.group(1).strip()
            if not re.match(r"^[<>]", raw_rhs):
                vals = _values(raw_rhs)
                if vals:
                    found.append({"column": col, "op": "in", "values": vals})

    if not found:
        for op, pat in (
            ("not_in", r"(?:\b(?:exclude|without)\b|排除)\s+([^\.;；\n]+)"),
            ("in", r"(?:\b(?:only|keep)\b|只保留|仅保留|只看)\s+([^\.;；\n]+)"),
        ):
            m = re.search(pat, text, re.IGNORECASE)
            if not m:
                continue
            rhs = re.sub(r"^(?:rows?\s+where|groups?|categories?)\s+", "", m.group(1).strip(), flags=re.IGNORECASE)
            if re.match(_PART, rhs, re.IGNORECASE):
                continue
            vals = _values(rhs)
            if not vals:
                continue
            # Prefer a column whose examples match one of the values, else current group/x or first text column.
            target = None
            val_low = {v.lower() for v in vals}
            for c in columns:
                ex_low = {str(e).lower() for e in (c.get("examples") or [])}
                if val_low & ex_low:
                    target = c["name"]
                    break
            target = target or (current or {}).get("group") or (current or {}).get("x") or (text_cols[0] if text_cols else None)
            if target:
                found.append({"column": target, "op": op, "values": vals})
                break

    if found:
        return found, False
    # A filter was asked for in words these rules do not cover ("without error bars" is not one).
    cleaned = re.sub(rf"\b(?:no|without|remove|only|keep)\s+{_PART}\w*", "", text, flags=re.IGNORECASE)
    return None, bool(_INTENT.search(cleaned))
