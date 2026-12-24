"""How tables name the animals and wells that got no drug."""

from __future__ import annotations

import re

from .plot_bio_columns import _plain

NO_DRUG = re.compile(r"(?:neg(?:ative)?|vehicle|veh|dmso|pbs|saline|control|ctrl|ctl|blank|untreated|mock|sham|solvent|medium|placebo|溶剂|溶媒|空白|正常|模型|对照|阴性|生理盐水|假手术|未处理| )+")


def untreated(name: str) -> bool:
    """'Vehicle', 'Control group (n=5)', 'No drug' and '对照组'."""
    bare = re.sub(r"[(（\[].*|\d+|(?<![a-z])(?:groups?|arms?|scores?|mean)(?![a-z])|组", " ", _plain(name)).strip()
    return bool(NO_DRUG.fullmatch(bare) or re.match(r"model$|(?:no|non|without)[ -](?:drug|treat|compound|inhibitor)", bare))
