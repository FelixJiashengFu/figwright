"""PRISMA counts read from a sentence, without a model."""

import pytest

from figwright.builders import BUILDERS
from figwright.examples import EXAMPLES
from figwright.offline import prisma_content

THREE = {"PubMed": 820, "Embase": 640, "Cochrane": 95}


def counts(text):
    return {k: v for k, v in prisma_content(text).items() if k not in ("title", "lang")}


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_the_built_in_example_keeps_every_number_and_adds_up(lang):
    content = prisma_content(EXAMPLES["prisma"][lang])
    assert content["identified"] == THREE
    assert (content["screened"], content["excluded"], content["assessed"]) == (1145, 980, 160)
    assert [r["n"] for r in content["excluded_reports"]] == [70, 48, 12]
    assert not BUILDERS["prisma"](content, None)["meta"].get("warnings")


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ("检索 3 个数据库，共检索到 1555 篇，去重后 1145 篇", {"identified_total": 1555, "screened": 1145, "duplicates": 410}),
        ("Searching 3 databases identified 1,555 records. 410 duplicates removed.", {"databases": 1555, "duplicates": 410}),
        ("检索 PubMed、Embase 和 Scopus 共检索到 1200 条记录", {"identified_total": 1200}),
        ("PubMed and Embase 1200; duplicates removed 200", {"identified_total": 1200, "duplicates": 200}),
        ("1200 records from PubMed and Embase", {"identified_total": 1200}),
        ("820 records from PubMed and 640 from Embase", {"identified": {"PubMed": 820, "Embase": 640}}),
        ("PubMed (n = 820); ClinicalTrials.gov 20", {"identified": {"PubMed": 820}, "registers": {"ClinicalTrials.gov": 20}}),
        ("共检索到 1555 篇（PubMed 820，Embase 640，Cochrane 95）", {"identified": THREE, "identified_total": 1555}),
        ("MEDLINE via Ovid 500, CENTRAL 60", {"identified": {"MEDLINE": 500, "CENTRAL": 60}}),
        ("检索时间为 2010 年至 2024 年，中国知网 300 篇", {"identified": {"中国知网": 300}}),
        ("30 studies included in 2024", {"included_studies": 30}),
        ("PubMed 820，剩余 700 篇", {"identified": {"PubMed": 820}, "screened": 700, "duplicates": 120}),
    ],
)
def test_where_the_records_came_from(text, wanted):
    assert counts(text) == wanted


@pytest.mark.parametrize(
    "text",
    [
        "screened 1145, excluded 980; assessed 160, excluded 130",
        "1145 screened, 980 excluded; 160 assessed; 130 excluded",
        "筛选 1145 篇，排除 980 篇；评估 160 篇，排除 130 篇",
        "初筛排除 980 篇，筛选 1145 篇，全文评估 160 篇，全文排除 130 篇",
    ],
)
def test_the_two_kinds_of_exclusion_are_kept_apart(text):
    assert counts(text) == {"screened": 1145, "excluded": 980, "assessed": 160, "excluded_reports_total": 130}


@pytest.mark.parametrize("text", ["assessed 160; excluded: no control 70, wrong design 60", "reports excluded: no control 70, wrong design 60", "全文排除 130 篇（no control 70，wrong design 60）"])
def test_reasons_are_read_from_a_list_or_from_brackets(text):
    assert counts(text)["excluded_reports"] == [{"reason": "no control", "n": 70}, {"reason": "wrong design", "n": 60}]
