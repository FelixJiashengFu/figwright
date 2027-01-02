"""Values of the table that a sentence names, for the filters of :mod:`figwright.offline_filters`.

A name counts as a value only when the table has it. A value ends where the next
column or the next part of the request begins: "只看对照组体重" chooses the group
and draws the weight.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..table_shared import format_value
from .kinds import AMOUNT, PERIOD_WORDS, is_condition, is_time
from .sentence import QUOTED, Request, has, yes_no

# Parts of a chart that "without ..." and "only ..." switch, as opposed to groups of rows.
PART = (
    r"(?:(?:the|any|an?)\s+)?(?:error|group|stat|significan|point|dot|bracket|log\b|linear|confidence|ci\b|band|risk|at[\s-]risk|number|censor|fit|curve|pool|diamond|bars?\b|means?\b|medians?\b|averages?\b|sd\b|sem\b"
    r"|title|legend|grid|label|line|trend|p[\s-]?values?\b|stars?\b|asterisk|regression|hazard|axis|colou?r|误差|显著|散点|数据点|曲线|置信|风险|图例|标题|均值|平均)"
)
# What is no value but the next thing asked for, or not about rows at all: "only A and B, greyscale", "only change the title".
REQUEST = (
    r"(?<![a-z])(?:charts?|plots?|graphs?|figures?|bars?|box(?:es)?|violins?|lines?|curves?|histograms?|pies?|scatter|heat\s*maps?|error|sd|sem|ci|means?|medians?|averages?|stat\w*|signif\w*"
    r"|tests?|anova|p[\s-]?values?|stars?|asterisks?|points?|dots?|labels?|titles?|legends?|ax[ie]s|scales?|log\w*|linear|colou?r\w*|palettes?|gr[ae]y\w*|mono\w*|black|white|red|blue|green|viridis|okabe|widths?|heights?|mm|cm|inch\w*"
    r"|fonts?|text|sizes?|big\w*|large\w*|small\w*|thick\w*|thin\w*|bold\w*|fit\w*|trend\w*|regress\w*|group\w*|split|sort\w*|filter\w*|add|show|hide|use|make|change|set|draw|display|remove|drop|keep|with|without"
    r"|no|not|none|on|off|true|false|by|it|this|that|between|from|[xy]|rest|same|current|everything|one|two|three|if|when|first|last|top|each|every|please|also|then|grid|background|theme|pool\w*|diamond|risk|censor\w*|hazard|band|bins?|threshold|outliers?)(?![a-z])"
    r"|图|误差|均值|平均|标准|显著|检验|统计|散点|数据点|曲线|线|柱|标[签题注]|轴|坐标|对数|颜?色|灰|黑白|[宽高]度?\s*\d|字[号体]|粗|细|[大小]一?[点些]|拟合|趋势|回归|分组|排序|按|横|纵|改|换|加|去|不|用|显示|画|请|合并|风险|删失|置信|网格|背景|主题|筛选"
)
NUMBER = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?"
GROUPED = r"[+-]?\d{1,3}(?:,\d{3})+(?!,?\d)(?:\.\d+)?"  # 1,000
_SEPARATOR = r"(?:\s*(?:[,，、/&+]|(?<![a-z])(?:and|or|vs\.?|versus)(?![a-z])|以及|和|与|或者?|及|跟))+\s*"
EITHER = r"(?:(?<![a-z])or(?![a-z])|或者?是?|要么)"
LEAD = (
    r"\s*(?:[(（\[【]|(?:the|any|all|both|those|only|just|show|plot|draw|display|use|include|rows?|samples?|patients?|groups?|data|values?|where|with|whose|from|for|in|of|is|are|want(?:\s+to)?|need(?:\s+to)?|would\s+like(?:\s+to)?|see|look\s+at|compare)(?![a-z])"
    r"|[:：=]+|为|是|等于|显示|展示|画|看|用(?!药)|想|需要|限于?|比较|保留|留下|所有|全部|那些|的)\s*"
)
_ROWS = (
    r"(?:groups?|rows?|samples?|patients?|subjects?|participants?|animals?|mice|mouse|rats?|cells?|arms?|cohorts?|people|persons?|individuals?|volunteers?|ones|tumou?rs?|cases?|visits?)(?![a-z])"
    r"|(?<!分)组|病人|患者|受试者|动物|小鼠|大鼠|样本|样品|人群|者"
)
NOUNS = (
    r"(?:\s*(?:(?:groups?|rows?|samples?|patients?|subjects?|participants?|animals?|mice|rats?|cells?|arms?|levels?|values?|data|conditions?|cohorts?|categor(?:y|ies)|curves?|lines?|bars?|box(?:es)?|violins?|people|persons?|individuals?|volunteers?|time\s*points?)(?![a-z])"
    r"|性(?!别)|[大小]?鼠|组别?|样本|样品|数据|行|类别?|病人|患者|受试者|动物|小鼠|大鼠|细胞|水平|的(?=\s*(?:数据|样本|组|行|病人|患者|[,，。;；]|$))))*"
)
TIMES = r"(?:hours?|hrs?|h|days?|d|weeks?|wks?|months?|years?|yrs?|minutes?|mins?|min|小时|天|日|周|个?月|年|分钟)(?![a-z])"
UNITS = r"[nuµμmp]?M|[nuµμmk]?g(?:/(?:m?L|kg|m[2²]))?|(?:mg|µg|μg|ug)\s*kg-1|m?L|U/m?L|IU|[cmnµμk]m|[km]?Gy|ppm|ppb|rpm|°\s*C|℃|degrees?(?:\s+C(?:elsius)?)?|deg\s*C|°|s|%|岁|摄氏度|度|分(?![组层面别钟期析布类])"
UNIT = rf"(?:\s*(?:{TIMES}|(?:{UNITS})(?![a-z])))?"
# "10两个剂量", "42两组": how many values were listed.
_BOTH = r"(?:\s*(?:这)?[两三四五六七八九十]\s*个?)?"
_DROP_AFTER = (
    r"除外|去掉|去除|剔除|排除|排掉|删掉|删除|移除|隐藏|拿掉|忽略|过滤掉|滤掉|滤除|筛掉|舍去|舍弃|丢掉|丢弃|跳过|略去"
    r"|不(?:要|画|看|用|显示|考虑|纳入|算|计|统计|包括|包含|取)"
)
_PAST = r"(?:excluded|removed|omitted|dropped|discarded|eliminated|ignored|skipped|deleted|hidden|gone|cut|(?:left|taken|filtered|thrown)\s+(?:out|away))"
# What is said after the rows to leave them out: "Low excluded", "BMI > 30 should be removed", "把年龄大于60的去掉".
LEFT_OUT = (
    rf"(?:\s*(?:都|全部?|就|也|先|应该?|需要?|要|请|一律)\s*)*\s*(?:{_DROP_AFTER})(?:画|显示)?[了吧掉]*(?=\s*(?:$|[,，。;；.!！\n]|并|再|然后|后))"
    rf"|(?:\s+(?:is|are|was|were|be|been|get|got|should|must|need|needs|to|have|has|can|all|also))*\s+(?:{_PAST}|out(?!\s+of(?![a-z])))(?![a-z])"
)
_END = (
    r"(?=\s*(?:$|[,，、;；。:：.!?！？)）\]】\n&+/]|(?:and|or|with|without|in|for|on|by|as|using|from|only|please|plus|then|but|except|excluding|not|at|when|where|whose|who|that|which|across|over|is|are|was|were|should|must|needs?|out|vs|versus"
    rf"|{_PAST})(?![a-z])|以及|和|与|或|及|跟|并|再|然后|同时|且|但|用|画|做|来|了|吧|这|那|都|就|也|全|各|每|随|在|以外|之外|外|除外|按|显示|时|下|处理|{_DROP_AFTER}))"
)
# "only" and "exclude" always mean rows, so a value that is not found is reported; the other words may mean a part of the chart.
VERBS = (
    r"(?P<out>(?<![a-z])exclud(?:e|ing)(?![a-z])|排除)"
    r"|(?P<maybe_out>(?<![a-z])(?:filter\s+out|without|no|not(?!\s+only)|remov(?:e|ing)|drop(?:ping)?|hid(?:e|ing)|omit(?:ting)?|delet(?:e|ing)|except(?:\s+for)?|(?:other|rather)\s+than|(?:apart|aside)\s+from|all\s+(?:[a-z]+\s+){0,2}but|every(?:one|body|thing)\s+but"
    r"|(?:leav(?:e|ing)|tak(?:e|ing)|cut(?:ting)?|throw(?:ing)?)\s+(?:out|away)|cut(?!\s*-?\s*off)|ignor(?:e|ing)|skip(?:ping)?|discard(?:ing)?|eliminat(?:e|ing)|get(?:ting)?\s+rid\s+of|(?:don['’]?t|do\s+not)\s+(?:show|plot|draw|use|include))(?![a-z])"
    r"|去掉|去除|剔除|删掉|删除|移除|隐藏|拿掉|忽略|过滤掉|滤掉|滤除|筛掉|舍去|舍弃|丢掉|丢弃|跳过|略去|除了?|不要|不(?:画|看|用|显示|包括|包含|含|取|考虑|纳入|统计)|(?<![组性类级区分特差个])别(?:画|看|用|显示|要))"
    r"|(?P<only>(?<![a-z])only(?![a-z])|[只仅](?:保留|看|留))"
    r"|(?P<maybe_only>(?<![a-z])(?:just|keep|restrict(?:ed)?\s+to|limit(?:ed)?\s+to|filter\s+(?:to|for|by))(?![a-z])|(?<![每一两二三四五六七八九十几\d])[只仅](?:画|要|显示|展示|用|取|分析|比较|绘制|选|有|包括|考虑|纳入|统计)?|保留|留下|筛选出?)"
)
DROP_VERB = rf"(?:{VERBS.partition('|(?P<only>')[0]})"
# "between day 0 and day 14", "relative to day 0", "higher in Control": no choice of rows.
NOT_AT = r"(?:(?<![a-z])(?:to|from|than|with|against|vs\.?|versus|until|till|after|before|since|between|through|by|higher|lower|greater|less|more|better|worse|different|(?:chang|increas|decreas)\w*)|比较?|相对于?|从|自|到|至|介于|[-–~])\s*$"
# "from 0 to 24 h", "第7天之后", "within 24 h": an interval, not one time.
SPAN_BEFORE = rf"(?:(?<![a-z])(?:within|during|over|up\s+to|first|last)|\d\s*(?:{TIMES}\s*)?(?:to|and|-|–|~|到|至))\s*(?:the\s+)?$"
SPAN_AFTER = r"\s*(?:(?:to|on(?=\s*(?:$|[,.;]|(?:by|for|per|in)(?![a-z])))|onwards?|or\s+later|and\s+later)(?![a-z])|[-–~]|到|至|[之以]?[后前]|起)"
# "start the y axis at 0", "a line at 24", "the colour of compound B" and "label stage I" are about a part of the chart.
LOOKS = r"colou?r|highlight|label|rename|call|legend|title|order|bold|thick|dash|(?<![a-z])(?:axis|axes|ticks?|marks?|markers?|annotat\w*|limits?|scale|font|size|width|height|(?:reference|vertical|horizontal|dott?ed|threshold|cut-?off|v|h)\s*-?lines?|a\s+line)(?![a-z])|颜色|突出|标注|标签|标记|改名|图例|标题|顺序|加粗|轴|坐标|刻度|参考线|[横竖直虚]线|字[号体]"
# "only high viability" is about the viability, though a group may be called High.
_AMOUNT = r"(?:high|higher|low|lower|medium|mid|middle|moderate|normal|strong|weak|large|small|good|poor|positive|negative|高|低|中|大|小|强|弱|好|差|正常|阳性|阴性)"
# Where a name that is not in the table stops.
_STOP = rf"{_SEPARATOR}|{VERBS}|(?<![a-z])(?:by|with|for|in|on|at|of|over|across|per|from|using|as|where|whose|when|who|is|are|please|then)(?![a-z])|的?[各每]|的(?=随)|随|在|中的|按"


@dataclass
class Found:
    """What the sentence says about rows."""

    rules: list[dict] | None = None  # None: nothing; an empty list: take the filters away
    clear: bool = False  # the filters that are there go first
    unread: bool = False  # a filter was asked for in words these rules do not cover
    idle: str | None = None  # a value of the table that no filter took
    loose: list[tuple[int, int, dict[int, list[str]]]] = field(default_factory=list)  # all of them: where they stand, and which columns have them
    either: bool = False  # two conditions joined by "or", which filters cannot say
    notes: list[str] = field(default_factory=list)
    rest: str = ""  # the request without the filters, columns as marker characters
    said: str = ""  # the request with the column names written out
    left: str = ""  # the same with blanks for what a filter took
    spans: dict[int, tuple[int, int]] = field(default_factory=dict)  # where the columns stand in it: start: (end, column number)
    known: re.Pattern = re.compile("(?!)")  # the values of the table


@dataclass
class Item:
    value: str
    column: int | None  # the column named beside it
    holders: dict[int, list[str]]  # column number: how the table writes the value
    rows: bool = False  # a name the table does not have, but said of rows: "treated groups"
    either: bool = False  # after "or"

    @property
    def known(self) -> bool:
        return any(self.holders.values())

    @property
    def columns(self) -> set[int]:
        return set(self.holders) if self.column is None else {self.column}


_AGE = r"(?<![a-z])ages?(?![a-z])|年龄"


def _unit(text: str) -> str:
    """One spelling for each unit: "µM" and "uM", "°C" and "度"."""
    text = re.sub("[µμ]", "u", text.strip()).replace(" ", "")
    return "°C" if re.fullmatch(r"°C?|℃|deg(?:rees?)?C?(?:elsius)?|摄氏度|度", text, re.IGNORECASE) else text if re.fullmatch("[a-z]?M", text) else text.casefold()


def fits_unit(written: str, name: str) -> int:
    """How well a number with this unit goes with a column: "10 nM" is no value of "concentration_uM" (0), "10 uM" may be one of "level" (1) and is meant for a "dose" (2)."""
    unit = _unit(written)
    if not unit:
        return 1
    if re.fullmatch(TIMES, unit, re.IGNORECASE):
        own_times = [words for words in PERIOD_WORDS if has(rf"(?<![a-z])(?:{words})(?![a-z])", name)]
        if own_times and not has(_AGE, name) and not any(re.fullmatch(words, unit, re.IGNORECASE) for words in own_times):
            return 0  # "at 5 min" is no value of "trial_day"
        return 2 * (is_time(name) or bool(has(_AGE, name)))
    if unit == "岁":
        return 2 * bool(has(_AGE, name))
    own = re.search(rf"[(（\[_ ]({UNITS.replace('/', '[/_]')})[)）\]]?\s*$", name, re.IGNORECASE)
    if own:
        own_unit = _unit(own.group(1).replace("_", "/"))
        return 2 * (own_unit == unit or own_unit.startswith(f"{unit}/"))  # "20 mg" of a dose in mg/kg
    warm, amount = bool(has(r"temp|温", name)), bool(has(AMOUNT, name))
    if unit == "°C":
        return 2 if warm else int(not (is_time(name) or amount))
    return 2 if amount and unit != "%" else int(not is_time(name) and not warm)


class Reader:
    """The sentence next to the values of the table."""

    def __init__(self, req: Request, text: str, columns: list[dict], current: dict):
        self.text, self.said, self.columns = text, text, columns  # ``text`` has blanks for what a filter took
        self.cuts: list[tuple[int, int]] = []
        self.missed: list[tuple[int, int]] = []  # cut out, though no filter came of it
        self.spans = {a: (b, i) for a, b, i in req.spelled(req.marked)[1]}
        for a, (b, i) in self.spans.items():
            if is_time(columns[i]["name"]) and (m := re.compile(r"\s*points?(?![a-z])|点", re.IGNORECASE).match(text, b)):
                self.spans[a] = m.end(), i  # "the time point 24 h"
            elif m := re.compile(r"\s*(?:成绩|分数|水平|(?:levels?|values?)(?![a-z]))", re.IGNORECASE).match(text, b):
                self.spans[a] = m.end(), i  # 数学成绩大于80
        low = text.casefold()
        for i in (i for i, c in enumerate(columns) if str(c["name"]).casefold() == "age"):
            self.spans |= {m.start(): (m.end(), i) for m in re.finditer(r"(?<![a-z0-9_])aged(?![a-z0-9_])", text, re.IGNORECASE)}
        on_chart = [current.get("group"), current.get("x")]
        # What is measured is no condition. The first chart of a table shows its years and doses on y as well, and "only 2023" still means the year.
        self.drawn = {i for i, c in enumerate(columns) if c["name"] in (current.get("y") or []) and not is_condition(str(c["name"]))}
        self.near = [i for name in on_chart for i, c in enumerate(columns) if name and c["name"] == name]
        self.checked: set[int] = set()  # columns whose every value is known
        self.numbers: dict[int, set[str]] = {}
        spellings: dict[str, dict[int, list[str]]] = {}
        for i, c in enumerate(columns):
            seen = list(dict.fromkeys(format_value(v, True) if c.get("type") == "number" else str(v) for v in c.get("values") or c.get("examples") or []))
            # Examples are cut at 40 characters, and examples of numbers are rounded.
            if "values" in c or (c.get("type") != "number" and len(seen) >= int(c.get("unique") or 0) and all(len(v) < 40 for v in seen)):
                self.checked.add(i)
            if c.get("type") == "number":
                self.numbers[i] = set(seen)
                continue
            for value in seen:
                short = re.sub(r"(?<=\S)组$|\s+group$", "", value, flags=re.IGNORECASE)
                for written in {value, short if short not in seen else value, *self._rows_named(c, value)}:
                    if written.strip() and re.split(r"[\s_-]", written.strip())[0].casefold() in low:
                        spellings.setdefault(self.fold(written), {}).setdefault(i, []).append(value)
        self.spellings = spellings
        words = [r"[\s_-]+".join(map(re.escape, w.split(" "))) for w in sorted(spellings, key=len, reverse=True)]
        # "only females" and "controls" are the values Female and Control.
        ends = (r"s?(?![a-z0-9_])" if re.search("[a-rt-z]{3}$", w, re.IGNORECASE) else "(?![a-z0-9_])" if re.search("[a-z0-9_]$", w, re.IGNORECASE) else "" for w in words)
        body = "|".join(rf"{'(?<![a-z0-9_])' if re.match('[a-z0-9_]', w, re.IGNORECASE) else ''}{w}{end}" for w, end in zip(words, ends, strict=True))
        self.known = re.compile(body or "(?!)", re.IGNORECASE)

    @staticmethod
    def _rows_named(column: dict, value: str) -> list[str]:
        """"smokers" and "non-smokers" are the rows of the column "smoker" with yes and with no."""
        pair, name = yes_no(column), str(column["name"]).replace("_", " ")
        return [] if not pair or not re.search("[a-z]{3}$", name, re.IGNORECASE) else [f"{name}s"] if value == pair[0] else [f"non-{name}s", f"non {name}s", f"non{name}s"]

    @staticmethod
    def fold(value: str) -> str:
        return re.sub(r"(?<=\w)[\s_-]+(?=\w)", " ", value.strip()).casefold()

    def match(self, pattern: str, pos: int) -> re.Match | None:
        return re.compile(pattern, re.IGNORECASE).match(self.text, pos)

    def skip(self, pos: int) -> int:
        return self.match(r"\s*", pos).end()

    def blank(self, a: int, b: int) -> None:
        self.text = self.text[:a] + " " * (b - a) + self.text[b:]

    def take(self, a: int, b: int, own: set[int] | None = None) -> None:
        """Cut a filter out of the request. With ``own``, the columns it is about, other columns stay: "viability in Control" still asks for viability."""
        for start, (end, i) in sorted(self.spans.items()):
            axis = r"(?:(?<![a-z])(?<!filter )(?<!filtered )(?:by|per|each|every|across)\s+(?:the\s+|each\s+)?|[按各每]个?|不同的?)$"  # "by batch without B1"
            if own is not None and a <= start and end <= b and (i not in own or has(axis, self.said[:start])):
                self.cuts.append((a, start))
                self.blank(a, start)
                a = end
        self.cuts.append((a, b))
        self.blank(a, b)

    def miss(self, a: int, b: int) -> None:
        """Cut out a wish that no filter can fulfil. It is named at the end."""
        self.missed.append((a, b))
        self.take(a, b)

    def live(self, a: int, b: int) -> bool:
        """Whether no filter has taken this stretch."""
        return self.text[a:b] == self.said[a:b]

    def clause(self, pos: int) -> tuple[int, int]:
        """Where the clause around ``pos`` starts and ends."""
        start = max(self.said.rfind(c, 0, pos) for c in ",，;；。\n") + 1
        return start, next((at for at in range(pos, len(self.said)) if self.said[at] in ",，;；。\n"), len(self.said))

    def ends(self, pos: int) -> bool:
        """Whether a value may stop here: "a" in "without a legend" is no value."""
        after = self.match(r"\s*(?:的\s*|['’]s\s+)?", pos).end()  # "Control 的体重", "男性体重", "第14天的各组"
        compared = r"\s*(?:之间|组间)?\s*的?\s*(?:比较|对比|差异|差别|区别)(?=\s*(?:$|[,，。;；\n图柱箱]))"  # "A 与 B 的比较"
        return bool(self.match(_END, pos) or self.match(compared, pos) or self.match(rf"\s*的\s*(?:[各每随]|{_DROP_AFTER}|(?:柱|条形|箱|折线|小提琴|散点|直方|热|饼)[状形线]?图)", pos)) or after in self.spans

    def holders(self, written: str) -> dict[int, list[str]]:
        """Which columns hold a value, and the value as each writes it. The same letters win over the same word in other letters."""
        word = self.fold(written)
        found = self.spellings.get(word) or (self.spellings.get(word[:-1]) if len(word) > 3 and word.endswith("s") else None) or {}
        return {i: [v for v in values if v == written] or values for i, values in found.items()}

    def value(self, pos: int, column: int | None) -> tuple[Item, int] | None:
        if m := self.match(QUOTED, pos):
            inner = m.group()[1:-1].strip()
            holders = self.holders(inner)
            if column in self.numbers and re.fullmatch(NUMBER, inner, re.IGNORECASE):
                holders = self.number(inner, column)
            return (Item(inner, column if column in holders else None, holders), m.end()) if holders else None
        if (m := self.match(rf"(?:第\s*(?P<n>{NUMBER})\s*(?P<of>天|日|周|个?月|年|小时)|(?P<of2>day|week|month|year|hour)\s+(?P<n2>{NUMBER}))(?P<value>(?=)){NOUNS}", pos)) and self.ends(m.end()):
            holders = self.times(m.group("n") or m.group("n2"), m.group("of") or m.group("of2"))
            if holders:
                return Item(m.string[pos : m.start("value")], None, holders), m.end()
        m = self.known.match(self.text, pos)
        if hit := None if m and column in self.holders(m.group()) else self.written_number(pos, column):
            return hit
        if m:
            end = self.match(NOUNS, m.end()).end()
            both = self.match(rf"\s*(?:这|共)?[两二三四五六七八九十]\s*[个种]?{NOUNS}", end)
            if counted := bool(both) and (self.ends(both.end()) or bool(self.match(r"\s*的", both.end()))):
                end = both.end()  # "A和B两组", 甲和乙两个品种, 甲和乙两组的显著性
            if other := self.known.search(self.text, m.end(), end):
                end, counted = other.start(), False
            holders = self.holders(m.group())
            after = self.spans.get(self.skip(end))
            if after and after[1] in holders:  # "the Control and High treatments"
                return Item(m.group(), after[1], holders), after[0]
            if counted or self.ends(end) or self.known.match(self.text, self.skip(end)):  # "male smokers"
                return Item(m.group(), column if column in holders else None, holders), end
        return None

    def written_number(self, pos: int, column: int | None) -> tuple[Item, int] | None:
        for number in (GROUPED, NUMBER):
            if not (m := self.match(number, pos)):
                continue
            written = m.group().replace(",", "")
            holders = self.number(written, column) if column in self.numbers else {}
            if not holders and (self.match(rf"\s*{TIMES}", m.end()) or re.fullmatch(r"(?:19|20)\d\d", written)):
                holders = self.times(written)  # "viability 24 h", "product in 2021"
            if not holders and column is None:
                holders = self.number(written, None)
            unit = self.match(UNIT, m.end())
            fits = {i: 2 if i == column else fits_unit(unit.group(), str(self.columns[i]["name"])) for i in holders}
            holders = {i: v for i, v in holders.items() if fits[i] == max(fits.values()) > 0}
            end = self.match(_BOTH + NOUNS, unit.end()).end()
            after = self.spans.get(self.skip(end))
            if after and after[1] in holders:  # "the 24 h time point", "0剂量组"
                holders = {after[1]: holders[after[1]]}
                end = self.match(NOUNS, after[0]).end()
            unchecked = number == NUMBER and not holders and column in self.numbers and column not in self.checked
            if (holders or unchecked) and self.ends(end):
                return Item(m.group(), column if unchecked or column in holders else None, holders), end
        return None

    def measured(self, items: list[Item], end: int) -> bool:
        """Whether the only value is an amount of the measurement behind it: "high viability", but not "High group viability"."""
        after = self.spans.get(self.skip(end))
        amount = len(items) == 1 and re.fullmatch(_AMOUNT, items[0].value, re.IGNORECASE) and self.text[:end].rstrip().endswith(items[0].value)
        return bool(amount and after and after[1] in self.numbers and not is_time(self.columns[after[1]]["name"]))

    def number(self, written: str, column: int | None) -> dict[int, list[str]]:
        """A number is a value of the column named beside it, or else of the columns on the chart, or else of one with few different values."""
        value = format_value(written, True)
        if column in self.numbers:
            return {column: [value]} if value in self.numbers[column] else {}
        have = [i for i, values in self.numbers.items() if value in values]
        return {i: [value] for i in [i for i in have if i in self.near] or [i for i in have if i in self.checked and i not in self.drawn and len(self.numbers[i]) <= 20]}

    def times(self, written: str, period: str = "") -> dict[int, list[str]]:
        """The columns of times that hold a number of such periods: "24 h", "第7天"."""
        return {i: values for i, values in self.number(written, None).items() if is_time(self.columns[i]["name"]) and fits_unit(period, str(self.columns[i]["name"]))}

    def loose(self) -> list[tuple[int, int, dict[int, list[str]]]]:
        """The values of the table that no filter took: "time course for B1", "compare WT and KO"."""
        sized = r"(?:mm|cm|inch(?:es)?|毫米|厘米)\s*$"  # "60 mm high"
        out = []
        for m in self.known.finditer(self.text):
            in_name = any(a <= m.start() < b for a, (b, _) in self.spans.items())
            kind = self.match("[性生组者]", m.end()) if re.match("[\u4e00-\u9fff]", m.group()) else None  # 男性
            holders = self.holders(m.group())
            word = len(m.group()) > 1 or kind or (m.group() not in "aI" and (m.start() or self.known.match(self.text, m.end())) and any(m.group() in values for values in holders.values()))
            if word and not in_name and not re.fullmatch(REQUEST, m.group(), re.IGNORECASE) and not has(sized, self.text[max(0, m.start() - 12) : m.start()]):
                out.append((m.start(), kind.end() if kind else m.end(), holders))
        return out

    def idle(self) -> str | None:
        """The first value that no filter took, or a time: "sales by product, 2021"."""
        if loose := self.loose():
            return self.text[loose[0][0] : loose[0][1]].removesuffix("组")
        at = rf"第\s*(?P<a>{NUMBER})\s*(?:天|日|周|个?月|年|小时)|(?<![a-z])(?:day|week|month|year|hour)\s+(?P<b>{NUMBER})|(?<![\w.])(?P<c>{NUMBER})\s*{TIMES}|(?:(?<![a-z])(?:in|at|on|for|during)\s+|[,，;；\n]\s*)(?P<d>{NUMBER})(?=\s*(?:$|[,，;；。\n]))"
        for m in re.finditer(at, self.text, re.IGNORECASE):
            number = next(v for v in m.groupdict().values() if v)
            period = re.search(TIMES, m.group().replace(number, " "), re.IGNORECASE)
            if not self.times(number, period.group() if period else ""):
                continue
            # Only the words nearby count, and a pasted column has thousands of numbers.
            before = self.text[max(0, m.start() - 80) : m.start()]
            before = before if m.group()[0] in ",，" else before[max(0, self.clause(m.start())[0] - max(0, m.start() - 80)) :]
            interval = has(rf"{NOT_AT}|{SPAN_BEFORE}", before + m.group()[: m.group().index(number)]) or has(rf"{NOT_AT}|{SPAN_BEFORE}", before) or self.match(SPAN_AFTER, m.end())
            if not interval and not has(LOOKS, before):
                return number if m.group("d") else m.group().strip()
        return None

    def unchecked(self, items: list[Item], column: int | None) -> list[int]:
        """The columns a name that was not found may still belong to, because not all their values are known here."""
        near = [i for i in self.near if i not in self.numbers]
        beside = [i for item in items for i in (item.holders if item.column is None else [item.column])]
        every = [i for i in range(len(self.columns)) if i not in self.numbers]
        among = [column] if column is not None else beside or [i for i in near if i not in self.checked] or every
        return [i for i in dict.fromkeys(among) if i not in self.checked and i not in self.numbers]

    def alike(self, word: str, i: int) -> bool:
        """Whether a name could be a value of a column whose values are not all known: it looks like the examples."""
        examples = [str(v) for v in self.columns[i].get("examples") or []]

        def shape(text: str) -> str:
            return re.sub(r"\d+", "0", text).casefold()

        if examples and all(has(r"\d", v) for v in examples):
            return shape(word) in map(shape, examples)
        chinese = "[\u4e00-\u9fff]"
        return not examples or any(bool(has(chinese, v)) == bool(has(chinese, word)) for v in examples)

    def piece(self, pos: int, limit: int) -> tuple[str, str]:
        """The words at ``pos`` that are no value, up to the next part of the request, and what they are about.

        "rows" for a name with a word such as "patients" ("treated groups"), "chart" for a part of the chart, or else "name".
        """
        limit = min([limit, pos + 120, *(a for a in self.spans if a > pos)])  # no name is longer
        words = re.split(_STOP, self.text[pos:limit], maxsplit=1, flags=re.IGNORECASE)[0]
        first = re.match(rf"\s*(?:{REQUEST}|{PART})", words, re.IGNORECASE)
        asked = first or has(REQUEST, words)
        if has(r"^\s*(?:the\s+)?(?:(?:same|current|existing|original|label|mark|show|hide|use|make|change|set|draw|display|add)(?![a-z])|现有|当前|原来|标)", words):
            return words, "chart"  # "keep the same groups", "only label the significant ones"
        for part in (words, words[: asked.start()] if asked and not first else ""):  # "中剂量组柱状图" is about the group
            noun = has(rf"(?:{_ROWS})(?:\s+[a-z]?\d+)?\s*$", part)
            if noun and part[: noun.start()].strip():
                return part, "rows"
        return words, "chart" if asked else "name"

    def values(self, pos: int, column: int | None = None, limit: int | None = None) -> tuple[list[Item], list[Item], int]:
        """The values listed from ``pos``, the names there that are no value, and where the list ends (before ``limit``)."""
        items: list[Item] = []
        unknown: list[Item] = []
        limit = min(limit or len(self.text), m.start() if (m := re.compile(r"[;；。\n]|\.(?:\s|$)").search(self.text, pos)) else len(self.text))
        stop = pos
        either, fillers = False, 0
        if m := self.match(r"\s*(?:and|和|且)(?![a-z])", pos):
            pos = m.end()
        while pos < limit:
            pos = self.skip(pos)
            if hit := self.value(pos, column):
                item, pos = hit
                item.either = either
                items.append(item)
                stop = pos
            elif pos in self.spans:
                pos, column = self.spans[pos]
                pos = self.match(r"(?:\s*(?:(?:columns?|variables?|measurements?|readings?|data)(?![a-z])|列|数据|指标))?", pos).end()
                continue
            elif fillers < 12 and (m := self.match(LEAD, pos)) and m.end() > pos:
                pos, fillers = m.end(), fillers + 1
                continue
            else:
                piece, about = self.piece(pos, limit)
                if not piece.strip() or about == "chart":
                    break
                raw = piece.strip(" '\"“”「」『』").strip()
                if maybe := [i for i in self.unchecked(items, column) if self.alike(raw, i)]:
                    items.append(Item(raw, maybe[0] if len(maybe) == 1 else None, {i: [] for i in maybe} if len(maybe) > 1 else {}))
                else:
                    unknown.append(Item(raw, column, {}, about == "rows"))
                pos += len(piece)
                stop = pos
            m = self.match(_SEPARATOR, pos)
            if not m and items and self.known.match(self.text, self.skip(pos)) and items[-1].known:
                continue  # "male smokers" are two conditions
            if not m:
                break
            pos, either = m.end(), bool(has(EITHER, m.group()))
        return items, unknown, min(stop, limit)

    def place(self, op: str, items: list[Item], notes: list[str]) -> list[dict]:
        """The filters for some values. Without its column's name a value belongs to the column on the chart, or to the only column that has it."""
        names = [c["name"] for c in self.columns]
        loose = [item for item in items if item.column is None and item.holders]
        common = set.intersection(*(set(item.holders) for item in loose)) if loose else set()
        out: dict[int, list[str]] = {}
        for item in items:
            column = item.column
            if column is None and item.holders:
                choices = sorted(common or item.holders)
                near = [i for i in dict.fromkeys(self.near) if i in choices]
                if len(choices) > 1 and len(near) != 1:
                    where = ", ".join(names[i] for i in choices[:6])
                    notes.append(f"offline demo: no filter was added, because '{item.value}' may belong to several columns: {where}. Write the column in front of it, for example '{names[choices[0]]} {item.value}'.")
                    return []
                column = (near or choices)[0]
            if column is None:
                continue
            if not item.holders.get(column):
                notes.append(f"offline demo: the filter uses '{item.value}' as it was typed. Not all values of {names[column]} could be checked, so look at how many rows are left.")
            out.setdefault(column, []).extend(item.holders.get(column) or [item.value])
        return [{"column": names[i], "op": op, "values": list(dict.fromkeys(values))} for i, values in out.items()]

__all__ = [
    "DROP_VERB",
    "EITHER",
    "GROUPED",
    "LEAD",
    "LEFT_OUT",
    "LOOKS",
    "NOT_AT",
    "NOUNS",
    "NUMBER",
    "PART",
    "REQUEST",
    "SPAN_AFTER",
    "SPAN_BEFORE",
    "TIMES",
    "UNIT",
    "UNITS",
    "VERBS",
    "Found",
    "Item",
    "Reader",
    "fits_unit",
]
