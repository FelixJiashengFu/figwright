"""PRISMA counts out of a sentence, for the offline mode.

Reads "PubMed 820, Embase 640; duplicates removed 410; screened 1145" and the
Chinese equivalents. Every number is used once, so a count that one phrase has
claimed cannot turn up again in another box.
"""

from __future__ import annotations

import re
from typing import Any

_NUM = r"(\d{1,3}(?:[,，]\d{3})+(?!\d)|\d+)"
# Sources by name. A longer name stands before a shorter one that it contains.
_DATABASES = (
    r"PubMed|MEDLINE|Embase|Cochrane(?:\s+(?:Library|CENTRAL))?|CENTRAL|Web of Science|WoS|Scopus|CINAHL|PsycINFO|LILACS|AMED|"
    r"ERIC|ProQuest|IEEE Xplore|ScienceDirect|Google Scholar|SinoMed|CNKI|CBM|"
    r"中国生物医学文献(?:服务系统|数据库)|中国知网|知网|万方(?:数据库|数据)?|维普(?:数据库)?"
)
_REGISTERS = r"ClinicalTrials\.gov|(?:WHO\s+)?ICTRP|ISRCTN|ChiCTR|EudraCT|PROSPERO|中国临床试验注册中心"

_KEYS = [
    ("databases", r"databases?|数据库"),
    ("registers", r"registers?|registries|注册库|注册平台|登记"),
    # How many were found in the first place. Checked before the words below so
    # that "1200 records identified" is not read as a count of duplicates.
    ("identified_total", r"records? identified|identified|检索到|共检索|检索获得|检出|初步检索|初检"),
    # "900 after duplicates removed" is what is LEFT, not how many were removed.
    ("after_duplicates", r"去重后|查重后|除重后|剩余|after (?:removing )?duplicates?|after duplicates? (?:were |are )?removed"),
    ("duplicates", r"duplicates? records? removed|duplicates? removed|removed as duplicates?|去重(?!后)|重复记录|重复"),
    ("automation", r"automation|自动化"),
    ("other_removed", r"other reasons|其他原因"),
    ("not_retrieved", r"not retrieved|未获取|未能获取|无法获取|未获得全文"),
    ("sought", r"sought|retrieval|尝试获取|获取全文"),
    ("assessed", r"assessed|eligibility|全文评估|评估"),
    ("screened", r"screened|筛选(?!排除)|初筛(?!排除)"),
    # Before "excluded", whose Chinese word is a part of these.
    ("excluded_reports_total", r"(?:reports?|full[- ]texts?|articles?) excluded|excluded (?:after|at|during|on) full[- ]text|全文(?:评估|阅读|筛选)?后?排除|复筛排除"),
    ("excluded", r"records excluded|excluded (?:by|at|during|in) (?:title|abstract|screening|the title)|screened out|title and abstract|题目和摘要|筛选排除|初筛排除|标题摘要|排除"),
    ("included_studies", r"included|纳入"),
]
# "3 databases" says how many were searched, not how many records came out of them.
_SOURCES_SEARCHED = re.compile(
    r"\b\d{1,2}\s*(?:个|大|种)\s*(?:中英文|中文|英文|外文|电子|在线)*\s*(?:数据库|注册库|注册平台)|\b\d{1,2}\s+(?:electronic |online |bibliographic |major )*(?:databases|registers|registries)\b",
    re.IGNORECASE,
)
_YEARS = re.compile(
    r"\b(?:19|20)\d\d\s*(?:to|until|and|[-–—~至到])\s*(?:19|20)\d\d\b|(?<!\d)(?:19|20)\d\d\s*年|"
    r"\b(?:in|since|until|before|by|through|after)\s+(?:19|20)\d\d\b(?!\s*(?:records?|reports?|articles?|studies|papers?|duplicates?))",
    re.IGNORECASE,
)
# "full-text excluded 180 (wrong population 100, no control 60)"
_REASONS_IN_BRACKETS = re.compile(
    r"(?:reports? excluded|full[- ]text[^\d\n]{0,20}excluded|全文排除|全文阅读后排除|复筛排除)[^\d\n(（]{0,16}" + _NUM + r"?[^\n(（]{0,10}[(（]([^)）]+)[)）]",
    re.IGNORECASE,
)
# "assessed 160; excluded: wrong design 70, wrong outcome 48" and "reports excluded: wrong design 70, ..."
_REASONS_IN_A_LIST = re.compile(
    r"(?:(?:assessed|eligibility|评估)[^\n;；。]{0,30}?[;；,，。]\s*(?:excluded|排除)|(?:reports?|full[- ]texts?|articles?) excluded|全文(?:评估|阅读|筛选)?后?排除|复筛排除)"
    r"(?:原因)?\s*[:：]\s*([^;；。\n]+)",
    re.IGNORECASE,
)
# "screened 1145, excluded 980" and "1145 screened, 980 excluded"; the same for the full texts.
_THEN_EXCLUDED = r"[^\n;；。.]{0,30}?[,，\s]\s*(?:and\s+)?(?:(?:excluded|排除)\s*(?:\(?n\s*=\s*)?" + _NUM + "|" + _NUM + r"\s*(?:records? |reports? |articles? )?(?:were )?excluded)"
_SCREENED_THEN_EXCLUDED = re.compile(r"\bscreened\b" + _THEN_EXCLUDED, re.IGNORECASE)
# "980 excluded", when nothing before it speaks of full texts.
_JUST_EXCLUDED = re.compile(rf"^(?:(?!assess|eligib|full[- ]text|report)[\s\S])*?\b{_NUM}\s*(?:records?\s+)?(?:were\s+)?excluded\b(?!\s+\w+\s+full)", re.IGNORECASE)
_ASSESSED_THEN_EXCLUDED = re.compile(r"(?:\bassessed\b|评估)" + _THEN_EXCLUDED.replace(r"[,，\s]", r"[,，;；\s]"), re.IGNORECASE)


def _number(text: str) -> int:
    return int(re.sub(r"[,，]", "", text).strip() or 0)


Spans = list[tuple[int, int]]


def _free(span: tuple[int, int], taken: Spans) -> bool:
    return not any(a < span[1] and span[0] < b for a, b in taken)


def _named(names: str, text: str, taken: Spans) -> dict[str, int]:
    """Sources with a count of their own: "PubMed 检索到 820 篇", "Embase (n = 640)", "95 from Cochrane"."""
    out: dict[str, int] = {}
    # "PubMed 和 Embase 共 1200 篇" is one count for both, so it belongs to neither.
    before = rf"(?<![A-Za-z])({names})(?![A-Za-z])(?:(?!{names}|共|合计|总|total|altogether|together)[^\d\n。;；,，、]){{0,16}}?{_NUM}"
    after = rf"{_NUM}\s*(?:records?|articles?|papers?|studies|篇|条)?\s*(?:were )?(?:identified |found |retrieved )?(?:from|in|via|来自)\s*({names})(?![A-Za-z])"
    one_of_several = re.compile(rf"(?:{names})\s*(?:、|,|，|/|&|和|与|及|以及|,?\s*\band\b)\s*$", re.IGNORECASE)
    and_another = re.compile(rf"\s*(?:、|/|&|和|与|及|以及|,?\s*\band\b)\s*(?:{names})", re.IGNORECASE)
    for rx, name, count in ((after, 2, 1), (before, 1, 2)):
        for m in re.finditer(rx, text, re.IGNORECASE):
            shared = and_another.match(text, m.end()) if name == 2 else one_of_several.search(text, 0, m.start())
            if shared or m.group(name) in out or not _free(m.span(count), taken):
                continue
            out[m.group(name)] = _number(m.group(count))
            taken.append(m.span(count))
    return out


def _reasons(text: str) -> list[dict[str, Any]]:
    out = []
    for part in re.split(r"[,，;；、]", text):
        m = re.match(r"^\s*(?:and\s+)?(.+?)\s*[:：=]?\s*(?:\(?n\s*=\s*)?(\d[\d,]*)\s*(?:篇|条|项)?\s*\)?\s*$", part)
        if m and m.group(1).strip().lower() not in ("", "n", "共", "总计", "合计", "total"):
            out.append({"reason": m.group(1).strip(), "n": _number(m.group(2))})
    return out


def prisma_counts(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    taken: Spans = [m.span() for rx in (_SOURCES_SEARCHED, _YEARS) for m in rx.finditer(text)]
    for key, names in (("identified", _DATABASES), ("registers", _REGISTERS)):
        found = _named(names, text, taken)
        if found:
            out[key] = found
    listed = _REASONS_IN_A_LIST.search(text)
    reasons = _reasons(listed.group(1)) if listed else []
    if listed and reasons:
        taken.append(listed.span(1))
    for key, rx_then in (("excluded", _SCREENED_THEN_EXCLUDED), ("excluded_reports_total", _ASSESSED_THEN_EXCLUDED)):
        m = rx_then.search(text)
        group = m and (1 if m.group(1) else 2)
        if m and group and _free(m.span(group), taken):
            out[key] = _number(m.group(group))
            taken.append(m.span(group))
    for key, pat in _KEYS:
        if key in out:
            continue
        for rx in (rf"(?:{pat})[^\d\n。.;；,，]{{0,24}}?{_NUM}", rf"{_NUM}[^\d\n。.;；,，]{{0,14}}?(?:{pat})"):
            found_at = next(
                (m for m in re.finditer(rx, text, re.IGNORECASE) if _free(m.span(1), taken)), None
            )
            if found_at:
                out[key] = _number(found_at.group(1))
                taken.append(found_at.span(1))
                break
    if not {"identified", "identified_total", "databases", "registers"} & out.keys():
        # "PubMed and Embase 1200": the only count there is, for all of them together.
        for rx in (rf"(?:{_DATABASES})[^\d\n。;；]{{0,16}}?{_NUM}", rf"{_NUM}[^\d\n。;；,，]{{0,24}}?(?:from|in|来自)\s*(?:{_DATABASES})"):
            m = re.search(rx, text, re.IGNORECASE)
            if m and _free(m.span(1), taken):
                out["identified_total"] = _number(m.group(1))
                break
    if "excluded" not in out:
        m = _JUST_EXCLUDED.search(text)
        if m and _free(m.span(1), taken):
            out["excluded"] = _number(m.group(1))
    m = _REASONS_IN_BRACKETS.search(text)
    if m:
        bracketed = _reasons(m.group(2))
        if bracketed:
            reasons = bracketed
        elif m.group(1):
            out["excluded_reports_total"] = _number(m.group(1))
    if reasons:
        out["excluded_reports"] = reasons
    left = out.pop("after_duplicates", None)
    if left is not None:
        # The number left after de-duplication is PRISMA's "records screened"
        # box; the removed count is the difference, if we know what came in.
        out.setdefault("screened", left)
        total = out.get("identified_total")
        if total is None and "identified" in out:
            total = sum(out["identified"].values()) + (sum(out["registers"].values()) if isinstance(out.get("registers"), dict) else out.get("registers", 0))
        if total is not None and total >= left:
            out["duplicates"] = total - left
        elif out.get("duplicates") is not None and out["duplicates"] >= left:
            out.pop("duplicates")
    return out
