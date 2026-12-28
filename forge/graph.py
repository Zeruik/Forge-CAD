"""Version 2 parameter dependencies, strictly checked proposals and reversible patches.

The public representation contains only plain JSON values. Formula programs
are rebuilt locally from a closed grammar and never read from the document.
"""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
import json
import re
from typing import NamedTuple

from forge import catalog


Error = catalog.DesignError
_V1 = frozenset(("schema", "unit", "kind", "params"))
_V2 = _V1 | {"relations", "sources"}
_DIRECT = frozenset(("default", "manual", "rules", "import"))
_SOURCES = _DIRECT | {"derived"}

# These limits apply independently, including after canonical formatting.
_MAX_BYTES = 32_768
_MAX_CHARS = 256
_MAX_TOKENS = 96
_MAX_DEPTH = 16
_MAX_BITS = 256
_MAX_MAGNITUDE = 10**12
_MAX_POWER = 8


def _check(ok, en, zh, field=None):
    if not ok:
        raise Error(en, zh, field)


def _mapping(obj, allowed, *, subset=False):
    if type(obj) is not dict or len(obj) > len(allowed):
        return False
    return (subset or len(obj) == len(allowed)) and all(
        type(k) is str and len(k) <= 32 and k in allowed for k in obj
    )


def _number(value):
    return type(value) in (float, int) and -_MAX_MAGNITUDE <= value <= _MAX_MAGNITUDE


def _tag(value, allowed):
    return type(value) is str and len(value) <= 32 and value in allowed


def _source(source):
    _check(_tag(source, _DIRECT),
           "Choose a direct source. Derived values require a formula.",
           "请选择直接来源，派生尺寸必须使用公式。")


def _fields(doc):
    _check(type(doc) is dict and type(doc.get("schema")) is int
           and doc["schema"] in (1, 2)
           and _mapping(doc, _V1 if doc["schema"] == 1 else _V2)
           and type(doc["unit"]) is str and doc["unit"] == "mm"
           and _tag(doc["kind"], catalog.PARTS),
           "Expected a version 1 or 2 part in mm with exactly the required fields.",
           "需要字段完整、以毫米为单位的第 1 或第 2 版零件。")
    fields = catalog.PARTS[doc["kind"]]["fields"]
    _check(_mapping(doc["params"], fields) and all(_number(x) for x in doc["params"].values()),
           "Provide every solved size as a finite number in mm.",
           "必须以有限的毫米数值提供全部已解算尺寸。")
    if doc["schema"] == 2:
        _check(_mapping(doc["relations"], fields, subset=True) and _mapping(doc["sources"], fields),
               "Check the relation and source fields.", "请核对依赖关系和参数来源字段。")
    return fields


# Each term is a rational magnitude times mm raised to an integer power.
# Bare literals are scalars. Values become floats only at named field boundaries.
class _Quantity(NamedTuple):
    magnitude: Fraction
    power: int


def _bounded(q, field):
    x = q.magnitude
    _check(abs(q.power) <= _MAX_POWER and abs(x) <= _MAX_MAGNITUDE
           and max(x.numerator.bit_length(), x.denominator.bit_length()) <= _MAX_BITS,
           f"{field} exceeds the arithmetic limits.",
           f"{field} 超出算术或量纲范围。", field)
    return q


def _combine(op, left, right, field):
    a, p = left
    b, q = right
    if op in ("+", "-"):
        _check(p == q,
               f"{field} cannot add or subtract unlike units (mm^{p} and mm^{q}).",
               f"{field} 的加减项量纲不同（mm^{p} 和 mm^{q}）。", field)
        result = _Quantity(a + b if op == "+" else a - b, p)
    elif op == "*":
        result = _Quantity(a * b, p + q)
    else:
        _check(b != 0, f"{field} divides by zero.", f"{field} 的除数为零。", field)
        result = _Quantity(a / b, p - q)
    return _bounded(result, field)


_PRECEDENCE = {"+": 1, "-": 1, "*": 2, "/": 2}
_UNITS = {1: "mm", 10: "cm", 1000: "m", 0.001: "um", 25.4: "in"}
_TOKEN = re.compile(
    r"(?P<number>(?:[0-9]{1,12}(?:\.[0-9]{1,12})?|\.[0-9]{1,12})(?![0-9.]))"
    rf"|(?P<unit>{catalog.UNIT})(?![a-zA-Z0-9_])"
    r"|(?P<name>[a-z][a-z0-9_]{0,31})(?![a-zA-Z0-9_])"
    r"|(?P<op>[+*/()\-])"
)


def _lex(text, field):
    pos = 0
    count = 0
    while pos < len(text):
        if text[pos] in " \t":
            pos += 1
            continue
        match = _TOKEN.match(text, pos)
        _check(match, f"{field} has an invalid token at character {pos + 1}.",
               f"{field} 的第 {pos + 1} 个字符处有不支持的符号。", field)
        count += 1
        _check(count <= _MAX_TOKENS, f"{field} has too many terms.",
               f"{field} 的公式项数超限。", field)
        yield match.lastgroup, match[0]
        pos = match.end()
    yield "end", ""


class _Term(NamedTuple):
    text: str
    precedence: int = 4
    depth: int = 1

    def grouped(self, minimum):
        return f"({self.text})" if self.precedence < minimum else self.text


class _Formula:
    """Precedence parser emitting canonical infix text and a bounded postfix program."""

    def __init__(self, text, field, fields):
        _check(type(text) is str and 0 < len(text) <= _MAX_CHARS,
               f"{field} needs a formula of 1–{_MAX_CHARS} characters.",
               f"{field} 需要 1 至 {_MAX_CHARS} 个字符的公式。", field)
        self.field = field
        self.fields = fields
        self.tokens = iter(_lex(text, field))
        self.token = next(self.tokens)
        self.refs = []
        self.code = []
        self.text = self._expression(0, 1).text
        self._syntax(self.token[0] == "end")
        _check(len(self.text) <= _MAX_CHARS,
               f"{field} is too long after formatting.", f"{field} 格式化后的公式过长。", field)

    def _syntax(self, ok):
        _check(ok, f"Check the operators and parentheses for {self.field}.",
               f"请核对 {self.field} 的运算符和括号。", self.field)

    def _depth(self, depth):
        _check(depth <= _MAX_DEPTH,
               f"{self.field} exceeds {_MAX_DEPTH} levels of nesting.",
               f"{self.field} 超过 {_MAX_DEPTH} 层嵌套。", self.field)

    def _pop(self):
        self._syntax(self.token[0] != "end")
        current = self.token
        self.token = next(self.tokens)
        return current

    def _literal(self, kind, token):
        decimal = token if kind == "number" else "1"
        whole, _, tail = decimal.partition(".")
        label = str(int(whole or "0"))
        if digits := tail.rstrip("0"):
            label += "." + digits
        value = Fraction(decimal)
        power = 0
        if kind == "unit" or self.token[0] == "unit":
            unit = token if kind == "unit" else self._pop()[1]
            factor = catalog.length_mm("1" + unit)
            value *= Fraction(str(factor))
            label += " " + _UNITS[factor]
            power = 1
        self.code.append(_bounded(_Quantity(value, power), self.field))
        return _Term(label)

    def _expression(self, minimum, depth):
        self._depth(depth)
        kind, token = self._pop()
        if token == "(":
            left = self._expression(0, depth + 1)
            self._syntax(self._pop()[1] == ")")
        elif token in ("+", "-"):
            operand = self._expression(3, depth + 1)
            left = operand
            if token == "-":
                self.code.append("negate")
                left = _Term("-" + operand.grouped(4), 3, operand.depth + 1)
        elif kind == "name":
            if token not in self.fields:
                # Echo only identifiers from our catalogue, never arbitrary input.
                known = any(token in p["fields"] for p in catalog.PARTS.values())
                path = f"{self.field} -> {token}" if known else self.field
                raise Error(f"{path} refers to a field unavailable on this part.",
                            f"{path} 引用了当前零件没有的字段。", self.field)
            if token not in self.refs:
                self.refs.append(token)
            self.code.append(token)
            left = _Term(token)
        else:
            self._syntax(kind in ("number", "unit"))
            left = self._literal(kind, token)

        self._depth(left.depth)
        while (prec := _PRECEDENCE.get(self.token[1], -1)) >= minimum:
            op = self._pop()[1]
            right = self._expression(prec + 1, depth + 1)
            self.code.append(op)
            # Preserve the original evaluation order, including a right-nested sum.
            left = _Term(f"{left.grouped(prec)} {op} {right.grouped(prec + 1)}",
                         prec, max(left.depth, right.depth) + 1)
            self._depth(left.depth)
        return left

    def solve(self, values):
        stack = []
        for item in self.code:
            if isinstance(item, _Quantity):
                stack.append(item)
            elif item == "negate":
                value, power = stack.pop()
                stack.append(_Quantity(-value, power))
            elif item in _PRECEDENCE:
                right = stack.pop()
                stack.append(_combine(item, stack.pop(), right, self.field))
            else:
                stack.append(_bounded(_Quantity(Fraction(str(values[item])), 1), self.field))
        result, = stack
        _check(result.power == 1,
               f"{self.field} needs a length. The formula returns mm^{result.power}.",
               f"{self.field} 必须是长度，当前公式量纲为 mm^{result.power}。", self.field)
        return float(result.magnitude)


def _ordered(fields, formulas):
    """Topological order, or the actual closed path through the active DFS stack."""
    done = []
    active = []

    def visit(key):
        if key in done:
            return
        if key in active:
            path = " -> ".join(active[active.index(key):] + [key])
            raise Error(f"Dependency cycle {path}.", f"循环引用 {path}。", key)
        active.append(key)
        if key in formulas:
            for parent in formulas[key].refs:
                visit(parent)
        active.pop()
        done.append(key)

    # Only catalogue fields can become graph nodes.
    for field in fields:
        visit(field)
    return done


def _resolve(doc, *, recompute=False):
    fields = _fields(doc)
    params = {k: float(doc["params"][k]) for k in fields}
    if doc["schema"] == 1:
        sources = dict.fromkeys(fields, "import")
        bindings = {}
    else:
        sources = {k: doc["sources"][k] for k in fields}
        bindings = doc["relations"]

    formulas = {}
    for key in fields:
        source = sources[key]
        _check(_tag(source, _SOURCES) and (source == "derived") == (key in bindings),
               f"{key} has a missing or inconsistent source.",
               f"{key} 的来源缺失或与公式不一致。", key)
        _check(source != "default" or params[key] == fields[key]["default"],
               f"{key} differs from its declared default.",
               f"{key} 与声明的默认值不同。", key)
        if key in bindings:
            formula = _Formula(bindings[key], key, fields)
            _check(formula.text == bindings[key],
                   f"{key} has a noncanonical stored formula.",
                   f"{key} 的存储公式格式不规范。", key)
            formulas[key] = formula

    for key in _ordered(fields, formulas):
        if key in formulas:
            solved = formulas[key].solve(params)
            _check(recompute or solved == params[key],
                   f"{key} is stale. Its value does not match its formula.",
                   f"{key} 已过期，记录值与公式计算值不一致。", key)
            params[key] = solved

    # Run the original part checks once, after the complete simultaneous edit.
    solved = catalog.design(doc["kind"], params)
    solved.update(schema=2, relations={k: f.text for k, f in formulas.items()}, sources=sources)
    return solved, formulas


def upgrade(design: dict, source="import") -> dict:
    """Migrate a complete v1 document. Reopening v2 preserves existing provenance."""
    _source(source)
    doc = validate(design)
    if design["schema"] == 1 and source != "import":
        doc["sources"] = dict.fromkeys(doc["params"], source)
        return validate(doc)
    return doc


def validate(doc: dict) -> dict:
    """Return a detached v2 document, rechecking all solved values. Never repair silently."""
    return _resolve(doc)[0]


def flatten(doc: dict) -> dict:
    """Produce a checked v1 snapshot for the existing kernel, without graph metadata."""
    solved = validate(doc)
    return {"schema": 1, "kind": solved["kind"], "unit": "mm", "params": solved["params"]}


def dependencies(doc: dict) -> dict:
    """Direct input fields for each named dimension, in first-use order."""
    solved, formulas = _resolve(doc)
    return {k: list(formulas[k].refs) if k in formulas else [] for k in solved["params"]}


def edit(doc: dict, changes: dict, source="manual") -> dict:
    """Bind with '=…', freeze with None or edit an independent value in one transaction."""
    _source(source)
    proposed = validate(doc)
    fields = catalog.PARTS[proposed["kind"]]["fields"]
    _check(_mapping(changes, fields, subset=True), "Unknown or invalid edit field.",
           "修改包含未知或无效字段。")
    relations = proposed["relations"]
    for field in fields:
        if field not in changes:
            continue
        value = changes[field]
        if type(value) is str and value.startswith("="):
            _check(len(value) <= _MAX_CHARS + 1,
                   f"{field} exceeds the {_MAX_CHARS} character formula limit.",
                   f"{field} 的公式超过 {_MAX_CHARS} 字符限制。", field)
            formula = _Formula(value[1:], field, fields)
            relations[field] = formula.text
            proposed["sources"][field] = "derived"
            continue
        if value is None:
            _check(field in relations, f"{field} has no formula to remove.",
                   f"{field} 没有可解除的公式。", field)
            # Keep the old solved value even if another change edits an ancestor.
            del relations[field]
        else:
            _check(field not in relations,
                   f"{field} is derived. Unbind it before overriding its value.",
                   f"{field} 是派生尺寸，请先解绑再直接修改。", field)
            proposed["params"][field] = catalog.length_mm(value, field)
        proposed["sources"][field] = source
    return _resolve(proposed, recompute=True)[0]


def _pairs(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate key")
    return result


def loads(raw: str | bytes) -> dict:
    """Read one bounded UTF-8 design while rejecting duplicate keys at every level."""
    try:
        if type(raw) not in (str, bytes) or len(raw) > _MAX_BYTES:
            raise ValueError()
        if type(raw) is bytes:
            raw = raw.decode("utf-8")
        if len(raw.encode("utf-8")) > _MAX_BYTES:
            raise ValueError()
        doc = json.loads(raw, object_pairs_hook=_pairs)
    except (ValueError, RecursionError):
        raise Error("Invalid, duplicate-key or oversized design JSON.",
                    "工程 JSON 无效、键名重复或文件过大。") from None
    return validate(doc)


def _canonical(solved):
    return json.dumps(solved, sort_keys=True, allow_nan=False, ensure_ascii=False,
                      separators=(",", ":")) + "\n"


def dumps(doc: dict) -> str:
    """Serialize an independently checked, metadata-preserving v2 document."""
    return _canonical(validate(doc))


def _hash(solved):
    return sha256(_canonical(solved).encode("utf-8")).hexdigest()


def fingerprint(doc: dict) -> str:
    """Identify the entire v2 state, including sources and bindings."""
    return _hash(validate(doc))


def _state(doc, field):
    return (doc["params"][field], doc["sources"][field], doc["relations"].get(field))


def _rows(a, b):
    _check(a["kind"] == b["kind"], "Compare two versions of the same part type.",
           "请比较同一类型零件的两个版本。")
    rows = []
    for k in a["params"]:
        old, origin, binding = _state(a, k)
        new, source, relation = _state(b, k)
        if (old, origin, binding) != (new, source, relation):
            rows.append({
                "field": k, "before": old, "after": new,
                "before_source": origin, "source": source,
                "before_relation": binding, "relation": relation,
            })
    return rows


def diff(before: dict, after: dict) -> list[dict]:
    """Report direct, downstream and metadata-only changes in stable catalogue order."""
    return _rows(validate(before), validate(after))


def _patch(a, b):
    return {"schema": 1, "kind": a["kind"], "base": _hash(a), "target": _hash(b),
            "changes": _rows(a, b)}


def make_patch(before: dict, after: dict) -> dict:
    """A JSON transaction bound to both its source and destination fingerprints."""
    return _patch(validate(before), validate(after))


_PATCH_KEYS = frozenset(("schema", "kind", "base", "target", "changes"))
_ROW_KEYS = frozenset(("field", "before", "after", "before_source", "source",
                       "before_relation", "relation"))


def _valid_row(row, fields):
    return (_mapping(row, _ROW_KEYS) and _tag(row["field"], fields)
            and _number(row["before"]) and _number(row["after"])
            and _tag(row["before_source"], _SOURCES) and _tag(row["source"], _SOURCES)
            and all(x is None or (type(x) is str and 0 < len(x) <= _MAX_CHARS)
                    for x in (row["before_relation"], row["relation"])))


def apply_patch(doc: dict, patch: dict, *, reverse=False) -> dict:
    """Verify both fingerprints, all row states and the solved target before returning a copy."""
    current = validate(doc)
    fields = current["params"]
    _check(type(reverse) is bool and _mapping(patch, _PATCH_KEYS)
           and type(patch["schema"]) is int and patch["schema"] == 1
           and type(patch["kind"]) is str and patch["kind"] == current["kind"]
           and all(type(h) is str and re.fullmatch("[a-f0-9]{64}", h)
                   for h in (patch["base"], patch["target"]))
           and type(patch["changes"]) is list and len(patch["changes"]) <= len(fields)
           and all(_valid_row(row, fields) for row in patch["changes"]),
           "Invalid transaction structure or part type.", "事务结构或零件类型无效。")
    _check(_hash(current) == patch["target" if reverse else "base"],
           "Stale transaction. The current design has changed.",
           "事务基线已过期，当前工程已发生变化。")

    candidate = {**current, "params": fields.copy(), "sources": current["sources"].copy(),
                 "relations": current["relations"].copy()}
    for row in patch["changes"]:
        key = row["field"]
        candidate["params"][key] = row["before" if reverse else "after"]
        candidate["sources"][key] = row["before_source" if reverse else "source"]
        binding = row["before_relation" if reverse else "relation"]
        if binding is None:
            candidate["relations"].pop(key, None)
        else:
            candidate["relations"][key] = binding
    result = validate(candidate)
    expected = _patch(result, current) if reverse else _patch(current, result)
    _check(patch == expected, "The rows or target fingerprint do not match the transaction.",
           "差异记录或目标指纹与事务不一致。")
    return result
