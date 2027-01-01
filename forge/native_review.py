"""Review complete native feature histories before bringing a copy into the editor."""
from copy import deepcopy

from . import catalog, features, outline
from .feature_history import History, LIMIT, position, reject, write_checked_copy
from .projects import decode, encode, read_limited, sha


def differences(a, b, path=""):
    """Compare only validated designs. Missing keys differ from a value of zero."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(a.keys() | b.keys()):
            field = f"{path}.{k}" if path else k
            if k not in a:
                yield dict(path=field, after=b[k])
            elif k not in b:
                yield dict(path=field, before=a[k])
            else:
                yield from differences(a[k], b[k], field)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from differences(x, y, f"{path}[{i}]")
    elif encode(a) != encode(b):
        yield dict(path=path, before=a, after=b)


def _migration(original, native, index):
    """A future codec cannot silently drop a previously recognized binding."""
    if encode(original) == encode(native):
        return []
    expected = deepcopy(original)
    if original["format"] == features.FORMAT and any(
            v.get("layout") == "symmetric" for v in original["fields"].values()):
        expected["format"] = features.V2
    driver = expected.get("driver")
    if driver and driver["schema"] == 1:
        driver.update(schema=2, relations={}, sources=dict.fromkeys(driver["params"], "import"))
    # Only equality-preserving integer/float spelling changes can remain.
    for change in differences(expected, native):
        a, b = change.get("before"), change.get("after")
        if type(a) not in (int, float) or type(b) not in (int, float) or a != b:
            reject(f"Revision {index} · unexpected conversion at {change['path']}. Keep the original.",
                   f"修订 {index} · {change['path']} 有未支持的转换。请保留原件。")
    return list(differences(original, native))


def _bindings(doc):
    """Display effective references without replacing their stored definitions."""
    driver = doc.get("driver", {})
    formulas = {k: dict(expression=v, mm=driver["params"][k])
                for k, v in driver.get("relations", {}).items()}
    rules = {k: doc[k]["rules"] for k in ("sketch", "ports") if k in doc}
    datums = {}
    for key in ("stop", "guide", "channel", "companion"):
        slot = doc.get("routing", {}).get(key, {})
        link = slot.get("datum") or doc.get(key)
        if link:
            profile = doc["features"][0]
            i = outline.stop_index(profile["points"], link, profile["id"])
            datums[key] = dict(edge=f"E{i+1}", **link)
            if slot:
                datums[key].update(mode="mirror" if "mirror" in slot else "independent",
                                   offset=slot.get("offset", "A.offset"))
    return dict(formulas=formulas, fields=doc["fields"], rules=rules, datums=datums)


def inspect(data):
    """Validate the complete timeline before presenting any of its contents."""
    timeline = History.unpack(data)
    obj = decode(data, LIMIT)
    sources = obj.get("revisions", [obj])
    rows = []
    previous = ops = None
    for i, (source, raw) in enumerate(zip(sources, timeline.revisions, strict=True)):
        doc = decode(raw)
        migration = _migration(source, doc, i+1)
        current = features.compile_design(doc)["plan"]["ops"]
        rows.append(dict(revision=i+1, role=position(i, timeline.cursor),
                         source=source["format"], native=doc["format"], migration=migration,
                         bindings=_bindings(doc), design_sha256=sha(raw),
                         same_operations=None if previous is None else ops == current,
                         changes=[] if previous is None else list(differences(previous, doc))))
        previous, ops = doc, current
    native = timeline.pack()
    report = dict(format="forge.native-review/1", source=obj["format"], source_sha256=sha(data),
                  native=decode(native, LIMIT)["format"], native_sha256=sha(native),
                  cursor=timeline.cursor, undo=timeline.cursor, redo=len(rows)-timeline.cursor-1,
                  revisions=rows, standalone="revisions" not in obj, saved=False,
                  scope="Full native timeline. Changes and operations compare adjacent revisions. "
                        "No solid rebuild, downgrade, authenticity or physical verification.")
    return timeline, report


def _compare(a, b):
    changed = []
    for i in range(max(len(a.revisions), len(b.revisions))):
        if i >= min(len(a.revisions), len(b.revisions)):
            changed.append(dict(revision=i+1, missing="source" if i >= len(a.revisions) else "against"))
        elif a.revisions[i] != b.revisions[i]:
            left, right = decode(a.revisions[i]), decode(b.revisions[i])
            ops = [features.compile_design(x)["plan"]["ops"] for x in (left, right)]
            changed.append(dict(revision=i+1, changes=list(differences(left, right)),
                                same_operations=ops[0] == ops[1]))
    return dict(matches=a == b, cursor=[a.cursor, b.cursor], differences=changed)


def run(path, *, out=None, reviewed=None, against=None):
    """The acknowledgment binds a copy to the exact bytes the user inspected."""
    if (out is None) != (reviewed is None) or (out is not None and against is not None):
        reject("To copy, use --reviewed SOURCE_SHA256 and -o NEW.json together, without --against.",
               "另存时请同时使用 --reviewed 原件摘要 和 -o 新文件.json，并省略 --against。")
    data = read_limited(path, LIMIT)
    history, report = inspect(data)
    if against is not None:
        raw = read_limited(against, LIMIT)
        try:
            other, peer = inspect(raw)
        except catalog.DesignError as exc:
            raise catalog.DesignError("Comparison file · "+exc.en, "对照文件 · "+exc.zh, exc.field) from exc
        report["comparison"] = dict(_compare(history, other), identical_input=data == raw,
                                    against_sha256=peer["source_sha256"],
                                    against_migrations=[r["revision"] for r in peer["revisions"] if r["migration"]])
    elif out is not None:
        checked = history.checked()
        if reviewed != report["source_sha256"] or read_limited(path, LIMIT) != data:
            reject("The source does not match the review. Review the file again.",
                   "原件与核对记录不符。请重新核对文件。")
        write_checked_copy(out, checked)
        report["saved"] = True
    return report
