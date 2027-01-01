"""Read-only finite edit response for native rectangular feature plates."""
import re

from . import catalog, feature_history, features, graph, native_review
from .projects import decode, read_limited, sha

MENU_LIMIT = 16384
MAX_CASES = 24
MAX_EDITS = 8


def _require(test, en, zh):
    if not test:
        raise catalog.DesignError(en, zh)


def _load(raw):
    history, review = native_review.inspect(raw)
    design = history.current
    _require(design["format"] in (features.FORMAT, features.V2, features.V3, features.V4),
             "Probe supports active rectangular feature revisions v1–4.",
             "试改仅支持当前修订为 v1–4 的矩形基板。")
    spec = features.compile_design(design)
    driver = design.get("driver")
    inputs = dict(source_sha256=review["source_sha256"], native_sha256=review["native_sha256"],
                  current_sha256=spec["fingerprint"], cursor=history.cursor, redo=review["redo"],
                  converted_rows=[row["revision"] for row in review["revisions"] if row["migration"]],
                  format=design["format"], fields=design["fields"], features=design["features"],
                  driver=driver, direct_dependencies=graph.dependencies(driver) if driver else {})
    return spec, inputs, history


def _menu(data, designs):
    options = decode(data, MENU_LIMIT)
    cases = options.get("cases")
    _require(options.keys() == {"format", "cases"} and options["format"] == "forge.edit-probes/1"
             and type(cases) is list and 1 <= len(cases) <= MAX_CASES,
             "Use forge.edit-probes/1 with 1–24 cases.", "请提供含 1 至 24 组输入的 forge.edit-probes/1。")
    names = set()
    for i, case in enumerate(cases, 1):
        _require(type(case) is dict and case.keys() == {"id", "set"} and type(case["id"]) is str
                 and re.fullmatch("[a-z][a-z0-9_]{0,31}", case["id"]) and case["id"] not in names
                 and type(case["set"]) is dict and 1 <= len(case["set"]) <= MAX_EDITS,
                 f"Case {i} needs a unique short ID and 1–8 lengths.",
                 f"第 {i} 组需要唯一短标识和 1 至 8 项长度。")
        names.add(case["id"])
        for side, doc in zip(("A", "B"), designs):
            written = set()
            for name in case["set"]:
                field = doc["fields"].get(name)
                _require(field is not None, f"Case {i} · unknown field on {side}.",
                         f"第 {i} 组 · {side} 上没有该字段。")
                key = field.get("driver")
                _require("layout" not in field and key not in doc.get("driver", {}).get("relations", {}),
                         f"Case {i} · {side}.{name} is linked. Edit an independent input.",
                         f"第 {i} 组 · {side}.{name} 受约束，请修改独立输入。")
                if key:
                    _require(key not in written, f"Case {i} · {side} repeats driver {key}.",
                             f"第 {i} 组 · {side} 重复指定驱动量 {key}。")
                    written.add(key)
        yield case["id"], {k: catalog.length_mm(v, k) for k, v in case["set"].items()}


def _snapshot(spec):
    return dict(dimensions_mm={k: v["mm"] for k, v in spec["solved"].items()},
                driver_mm=spec["design"].get("driver", {}).get("params", {}),
                bores=spec["reference"]["bores"], bounds_mm=spec["plan"]["bounds"],
                volume_mm3=spec["plan"]["volume"])


def _try(spec, values):
    try:
        candidate = features.compile_design(feature_history.edit(spec["design"], values))
    except catalog.DesignError as error:
        issue = dict(en=error.en, zh=error.zh, field=error.field, code=getattr(error, "code", None),
                     conflicts=list(getattr(error, "conflicts", ())))
        if isinstance(error, feature_history.DriverLimit):
            issue["driver"] = error.context
        if getattr(error, "pitch", None):
            axis, requested, low, high = error.pitch
            issue["pitch_mm"] = dict(axis=axis, requested=requested, minimum=low, maximum=high)
        return dict(accepted=False, issue=issue), None
    ops = candidate["plan"]["ops"]
    changed = [a["id"] for a, b in zip(spec["plan"]["ops"], ops, strict=True) if a != b]
    dimensions = [k for k, v in candidate["solved"].items() if v["mm"] != spec["solved"][k]["mm"]]
    return dict(accepted=True, design_sha256=candidate["fingerprint"], changed_operations=changed,
                changed_dimensions=sorted(dimensions), **_snapshot(candidate)), ops


def _first_operation(a, b):
    """Expose a reproducible witness, including ID and order changes."""
    for i in range(max(len(a), len(b))):
        before = a[i] if i < len(a) else None
        after = b[i] if i < len(b) else None
        if before != after:
            return {"index": i, "a": before, "b": after}
    return None


def compare(left, right, menu):
    """Every case starts from both original active designs. No edits are committed."""
    a, first, history_a = _load(left)
    b, second, history_b = _load(right)
    cases = list(_menu(menu, (a["design"], b["design"])))
    baseline = dict(same_input=left == right, same_timeline=history_a == history_b,
                    same_definition=history_a.revisions[history_a.cursor] == history_b.revisions[history_b.cursor],
                    same_operations=a["plan"]["ops"] == b["plan"]["ops"],
                    first_operation=_first_operation(a["plan"]["ops"], b["plan"]["ops"]),
                    differences=list(native_review.differences(a["design"], b["design"])),
                    a=_snapshot(a), b=_snapshot(b))
    results = []
    witness = None if baseline["same_operations"] else {"baseline": True}
    moved = blocked = 0
    for name, values in cases:
        x, ops_x = _try(a, values)
        y, ops_y = _try(b, values)
        if ops_x is None and ops_y is None:
            outcome = "both_rejected"
            blocked += 1
        elif ops_x is None or ops_y is None:
            outcome = "different_domain"
        elif ops_x != ops_y:
            outcome = "different_operations"
        else:
            outcome = "matching_operations"
            if x["changed_operations"] and y["changed_operations"]:
                moved += 1
        if witness is None and outcome in ("different_domain", "different_operations"):
            witness = {"case": name, "outcome": outcome}
        results.append(dict(id=name, edit_mm=values, outcome=outcome, a=x, b=y,
                            first_operation=_first_operation(ops_x, ops_y) if outcome == "different_operations" else None))
    if witness:
        verdict, code = "different", 1
    elif not moved:
        verdict, code = "inconclusive", 3
    elif blocked:
        verdict, code = "match_with_rejections", 3
    else:
        verdict, code = "match_on_menu", 0
    return {"format": "forge.edit-response/1", "exit": code, "verdict": verdict, "first_difference": witness,
            "menu_sha256": sha(menu), "inputs": {"a": first, "b": second}, "baseline": baseline,
            "cases": results, "matching_changed_cases": moved, "both_rejected": blocked,
            "scope": "Only these independent edits on active revisions. Exact ordered operation comparison. "
                     "No solid rebuild, global equivalence, saved changes or safety assessment."}


def probe(left, right, menu):
    return compare(read_limited(left, feature_history.LIMIT), read_limited(right, feature_history.LIMIT),
                   read_limited(menu, MENU_LIMIT))
