"""Offline English and Chinese proposals for the three built-in parts.

Every token must belong to a supported phrase. The result is data for review,
never code, a tool invocation, or an instruction to export a file.
"""

from __future__ import annotations

from collections import deque
from decimal import Decimal
import math
import re
from typing import NamedTuple

from .catalog import FULLWIDTH, NUMBER, PARTS, UNIT, DesignError, design, length_mm, plan


class _Token(NamedTuple):
    tag: str
    value: str = ""
    unit: str = ""


class _Change(NamedTuple):
    value: float
    direction: int = 0
    target: bool = False


_PARTS = {
    "bracket": (
        "bracket", "l bracket", "l-bracket", "l shaped bracket", "l-shaped bracket",
        "angle bracket", "mounting bracket", "right angle bracket", "right-angle bracket",
        "支架", "直角支架", "机械支架", "安装支架", "l支架", "l形支架", "l型支架", "角码",
    ),
    "enclosure": (
        "enclosure", "open enclosure", "open-top enclosure", "case", "housing", "box",
        "外壳", "开口外壳", "敞口外壳", "壳体", "盒子", "盒体", "机壳",
    ),
    "fixture": (
        "fixture", "locating fixture", "jig", "clamp", "夹具", "定位夹具", "台式夹具",
    ),
}

_FIELDS = {
    "length": ("length", "long", "长度", "长", "总长"),
    "width": ("width", "wide", "depth", "宽度", "宽", "总宽"),
    "height": ("height", "tall", "high", "高度", "高", "总高"),
    "thickness": (
        "thickness", "thick", "wall", "wall thickness", "plate thickness", "base thickness",
        "厚度", "厚", "壁厚", "板厚", "底厚", "底板厚度", "底座厚度",
    ),
    "hole": (
        "hole", "holes", "hole diameter", "mounting hole diameter", "mounting holes",
        "hole size", "diameter", "diameter holes", "diameter mounting holes", "bore", "孔径", "孔直径", "安装孔径", "安装孔孔径", "安装孔直径",
        "直径", "通孔直径", "安装孔", "孔", "通孔",
    ),
    "spacing": ("hole pitch", "hole spacing", "pitch", "spacing", "孔距", "孔间距", "孔中心距"),
    "offset": ("offset", "corner inset", "hole offset", "inset", "孔中心边距", "孔边距", "边距"),
    "boss": ("boss diameter", "boss", "boss od", "柱外径", "柱径", "安装柱外径", "安装柱直径"),
    "boss_height": ("boss height", "boss_height", "柱高", "安装柱高度", "安装柱高"),
    "gap": ("jaw opening", "opening", "gap", "jaw gap", "开口", "开口宽度", "钳口间距", "间隙"),
    "jaw": ("jaw thickness", "jaw", "钳口厚度", "钳口厚", "夹爪厚度"),
}

# Match longer phrases first, e.g. "hole spacing" before "hole".
_WORDS = {
    phrase: _Token(tag, key)
    for tag, groups in (("part", _PARTS), ("field", _FIELDS))
    for key, aliases in groups.items()
    for phrase in aliases
}
for _tag, _aliases in {
    "please": ("please", "请", "请帮我", "帮我", "给我", "我想要", "我要"),
    "create": (
        "make", "make me", "create", "design", "build", "generate", "new", "draw",
        "做", "做个", "做一个", "建", "创建", "建一个", "新建", "设计", "生成", "画",
    ),
    "edit": ("edit", "change", "set", "update", "make it", "make the", "把", "将", "修改", "设定", "调整"),
    "current": ("this", "这个", "当前", "当前的"),
    "from": ("from", "从", "由"),
    "article": ("a", "an", "the", "一个", "个", "一件"),
    "join": ("with", "and", ", and", "of", "'s", "’s", "带", "带有", "和", "并", "的", "，", ",", "、", ";", "；"),
    "target": ("to", "到", "至", "改到", "改为", "改成", "调到", "调整为"),
    "colon": (":", "："),
    "assign": ("=", "is", "设为", "设置为", "为"),
    "up": ("increase", "increase by", "add", "+=", "增加", "增大", "加上", "加"),
    "down": ("decrease", "decrease by", "reduce", "reduce by", "-=", "减少", "减小", "减去", "减"),
    "by": ("by",),
    "times": ("×", "x", "*"),
    "dimensions": ("dimensions", "size", "长宽高", "尺寸"),
    "diameter": ("ø", "φ", "⌀", "∅"),
    "mounts": ("four mounting holes", "4 mounting holes", "带安装孔", "带有安装孔"),
    "four": ("four holes", "4 holes"),
}.items():
    for _alias in _aliases:
        _WORDS[_alias] = _Token(_tag)

for _shortcut, _field in {
    "加宽": "width", "加长": "length", "加高": "height", "加厚": "thickness",
    "wider": "width", "longer": "length", "taller": "height", "thicker": "thickness",
}.items():
    _WORDS[_shortcut] = _Token("grow", _field)
for _shortcut, _field in {
    "缩窄": "width", "缩短": "length", "降低": "height", "减薄": "thickness",
    "narrower": "width", "shorter": "length", "thinner": "thickness",
}.items():
    _WORDS[_shortcut] = _Token("shrink", _field)

_WORD = re.compile("|".join(
    re.escape(word) + (r"(?![a-z])" if "a" <= word[-1] <= "z" else "")
    for word in sorted(_WORDS, key=len, reverse=True)
))
_VALUE = re.compile(rf"({NUMBER})(?:\s*({UNIT}))?")
_HOLES_ZH = re.compile(
    rf"(?:带有?\s*)?[4四]\s*个\s*(?:直径|孔径|[øφ⌀∅])\s*为?\s*"
    rf"({NUMBER})\s*({UNIT})?\s*的?\s*(安装)?通?孔(?![径距中间边直])"
)
_HOLES_EN = re.compile(
    rf"\b(?:four|4)\s+({NUMBER})\s*({UNIT})\s+(?:diameter\s+)?(mounting\s+)?holes\b"
)
_COUNT_ZH = re.compile(r"(?:带有?\s*)?[4四]\s*个?\s*(安装)?通?孔(?![径距中间边直])")


def _syntax():
    return DesignError(
        "Use a part and named dimensions, e.g. bracket, width 60 mm. Check units and wording.",
        "请指定零件和尺寸，例如“支架，宽度 60 mm”。请检查单位及表述。",
    )


def _lex(text):
    if type(text) is not str or len(text) > 512 or not text.strip():
        raise DesignError(
            "Describe one part or edit in 1–512 characters.",
            "请用 1 至 512 个字符描述一个零件或一次修改。",
        )
    text = " ".join(text.lower().translate(FULLWIDTH).split())
    if text.endswith(("。", ".", "!", "！")):
        text = text[:-1]
    text = re.sub(r"l\s*(形|型)?\s*支架", r"l\1支架", text)
    text = re.sub(r"(?<=[0-9])\s*([a-zμµ]{0,12})x(?=\s*[0-9.])", r"\1 × ", text)
    pos = 0
    while pos < len(text):
        if text[pos] == " ":
            pos += 1
        elif pattern := _HOLES_ZH.match(text, pos) or _HOLES_EN.match(text, pos):
            yield _Token("mounts" if pattern[3] else "four")
            yield _Token("field", "hole")
            yield _Token("number", pattern[1], pattern[2] or "")
            pos = pattern.end()
        elif count := _COUNT_ZH.match(text, pos):
            yield _Token("mounts" if count[1] else "four")
            pos = count.end()
        elif word := _WORD.match(text, pos):
            yield _WORDS[word[0]]
            pos = word.end()
        elif value := _VALUE.match(text, pos):
            yield _Token("number", value[1], value[2] or "")
            pos = value.end()
            if pos < len(text) and (text[pos].isdigit() or text[pos] == "."):
                raise _syntax()
            if text[pos:pos + 1] == " ":
                pos += 1
            if pos < len(text) and text[pos].isalpha() and not _WORD.match(text, pos):
                raise DesignError(
                    "Unsupported unit or wording after a size. Use mm, cm, m, µm or inches.",
                    "数值后的单位或表述无法识别，请使用毫米、厘米、米、微米或英寸。",
                )
        else:
            raise _syntax()


class _Request:
    def __init__(self, text):
        self.tokens = deque(_lex(text))
        self.kind = None
        self.changes: dict[str, _Change] = {}
        self.baselines: dict[str, float] = {}
        self.holes = None
        self.edit = self.create = False

    def _take(self, *tags):
        if self.tokens and self.tokens[0].tag in tags:
            return self.tokens.popleft()
        return None

    def _need(self, *tags):
        token = self._take(*tags)
        if not token:
            raise _syntax()
        return token

    def _put(self, field, number, sign=0, target=False):
        if field in self.changes:
            raise DesignError(
                "Supply each dimension only once.", "同一尺寸只能指定一次。", field,
            )
        mm = length_mm(number.value + number.unit, field)
        if sign and mm <= 0:
            raise DesignError(
                "Specify a positive change.", "增减量必须大于零。", field,
            )
        self.changes[field] = _Change(mm, sign, target)

    def _triplet(self, first):
        second = self._need("number")
        self._need("times", "by")
        third = self._need("number")
        sizes = (first, second, third)
        if first.unit or second.unit:
            if any(not q.unit for q in sizes):
                raise DesignError(
                    "Give all three units, or one unit after the last size.",
                    "请逐项标明单位，或只在三项尺寸末尾统一标注单位。",
                )
        for field, q in zip(("length", "width", "height"), sizes):
            self._put(field, q._replace(unit=q.unit or third.unit))

    def _part(self, part):
        if self.kind:
            raise DesignError("Describe one part at a time.", "请一次只描述一个零件。")
        self.kind = part.value

    def _field_change(self):
        op = self._take("up", "down")
        if op:
            self._take("article")
            if part := self._take("part"):
                self._part(part)
        field = self._need("field").value
        op = op or self._take("up", "down")
        sign = (1 if op.tag == "up" else -1) if op else 0
        if self._take("from"):
            before = self._need("number")
            self._need("target")
            after = self._need("number")
            if before.unit and not after.unit:
                raise _syntax()
            self.baselines[field] = length_mm(before.value + (before.unit or after.unit), field)
            self.edit = True
            self._put(field, after, sign, target=True)
            return

        target = bool(self._take("target"))
        if not target:
            if op:
                self._take("by")
            else:
                self._take("assign", "colon")
        if field in ("hole", "boss"):
            self._take("diameter")
        self._put(field, self._need("number"), sign, target)

    def _change(self):
        if self._take("dimensions"):
            self._take("assign", "colon", "target")
            first = self._need("number")
            self._need("times", "by")
            self._triplet(first)
        elif first := self._take("number"):
            if self._take("times", "by"):
                self._triplet(first)
                return
            field = self._need("field", "grow", "shrink")
            if field.value == "hole" and not first.unit:
                raise DesignError(
                    "Give the hole diameter with units, e.g. 8 mm holes.",
                    "请标明孔径和单位，例如“孔径 8 mm”。",
                    "hole",
                )
            self._put(field.value, first, {"grow": 1, "shrink": -1}.get(field.tag, 0))
        elif shortcut := self._take("grow", "shrink"):
            target = bool(self._take("target"))
            if not target:
                self._take("by")
            sign = 1 if shortcut.tag == "grow" else -1
            self._put(shortcut.value, self._need("number"), sign, target)
        elif self._take("diameter"):
            self._put("hole", self._need("number"))
            if self.tokens and self.tokens[0] == _Token("field", "hole"):
                self.tokens.popleft()
        else:
            self._field_change()

    def parse(self, current, linked=None):
        self._take("please")
        self.create = bool(self._take("create"))
        self.edit = bool(self._take("edit"))
        if self._take("current"):
            self.edit = True
        self._take("article")
        while self.tokens:
            if part := self._take("part"):
                self._part(part)
                if self._take("colon") and not self.tokens:
                    raise _syntax()
            elif count := self._take("four", "mounts"):
                if self.holes:
                    raise DesignError("Specify one hole pattern.", "请只指定一种孔位布局。")
                self.holes = count.tag
            else:
                if self._take("edit"):
                    self.edit = True
                    self._take("article")
                self._change()
            if self._take("join"):
                self._take("article")
                if not self.tokens:
                    raise _syntax()

        relative = any(change.direction for change in self.changes.values())
        if not self.kind and not self.changes:
            raise _syntax()
        if self.create and (relative or not self.kind or self.edit):
            raise _syntax()
        # A named part starts from defaults. Field-only and explicit edits
        # preserve the current design and may not silently change its type.
        params = {}
        editing = not self.kind or relative or self.edit
        if editing:
            if current is None:
                raise DesignError(
                    "Choose a part before editing dimensions.", "修改尺寸前请先选择零件。",
                )
            plan(current)
            if self.kind and self.kind != current["kind"]:
                raise DesignError(
                    "The edit names a different part.", "修改指令与当前零件类型不一致。",
                )
            self.kind = current["kind"]
            params = current["params"].copy()
        if self.holes == "four" and self.kind == "fixture":
            raise DesignError(
                "The fixture has four mounting holes plus two coaxial bores.",
                "夹具有四个安装孔和两个同轴定位孔。",
            )
        for key, change in self.changes.items():
            if key not in PARTS[self.kind]["fields"]:
                raise DesignError(
                    "That dimension is unavailable for this part.",
                    "所选零件不支持该尺寸。",
                    key,
                )
            if key in self.baselines and not math.isclose(
                self.baselines[key], params[key], rel_tol=0.0, abs_tol=1e-9,
            ):
                raise DesignError(
                    "The starting size differs from the current design. Review it before editing.",
                    "指令中的初始尺寸与当前设计不一致，请核对后再修改。",
                    key,
                )
            value, sign, target = change
            if sign and target:
                if sign * (value - params[key]) <= 0:
                    raise DesignError(
                        "The target conflicts with the requested direction.",
                        "指定的目标尺寸与要求的增减方向矛盾。",
                        key,
                    )
            elif sign:
                value = float(Decimal(str(params[key])) + sign * Decimal(str(value)))
            params[key] = value
        if linked is not None and editing:
            from . import graph
            return graph.edit(linked, {key: params[key] for key in self.changes}, source="rules")
        return design(self.kind, params)


def parse(text: str, current: dict | None = None, *, linked=None) -> dict:
    """Translate a complete supported request to a validated proposal without mutating current."""
    return _Request(text).parse(current, linked)
