"""Equal diameters use a shared local dimension, independent of face order."""
import math

from . import catalog, features, feature_history as history


class DiameterLimit(catalog.DesignError):
    def __init__(self, cause, size, maximum):
        self.targets = cause.split(" / ")
        super().__init__(
            f"{cause} · Diameter {size:g} exceeds the fixed-center limit of {maximum:.10g} mm.",
            f"{cause} · Ø{size:g} 超过当前孔位允许的上限 {maximum:.10g} mm。")


def groups(doc):
    """Exclude graph inputs and fields also used for position, pitch or stock."""
    reserved = {item[k] for item in doc["features"] for k in history.DIMENSIONS
                if k in item and k != "diameter"}
    return {item["id"]: item["diameter"] for item in doc["features"]
            if "diameter" in item and item["diameter"] not in reserved
            and "mm" in doc["fields"][item["diameter"]]}


def members(doc, key):
    fields = groups(doc)
    if key not in fields:
        history.reject("Select a hole or array with a local diameter only.", "请选择具有独立局部孔径的单孔或阵列。")
    return [name for name, field in fields.items() if field == fields[key]]


def _bounds(spec, keys):
    """Maximum diameter for fixed centers and hosts, considering every linked bore."""
    boxes = {op["id"]: features.Region(*op["origin"][:2], *op["size"][:2], 0)
             for op in spec["plan"]["ops"] if op["shape"] in ("box", "taper", "outline")}
    body = next(iter(boxes))
    ref = spec["reference"]
    active = {tag for tag, owner in ref["owners"].items() if owner in keys}
    from .inclined import Spine
    channels = {}
    for op in spec["plan"]["ops"]:
        x, y = op["origin"][:2]
        if op["shape"] == "inclined_channel":
            a, b = op["size"][:2]
            channels[op["id"]] = (Spine(x+a/2, y+b/2, a-b, op["slope"]), b/2)
        elif op["shape"] in ("round_channel", "vertical_channel"):
            a, b = op["size"][:2]
            r = min(a, b)/2
            channels[op["id"]] = (features.Region(x+r, y+r, a-2*r, b-2*r, 0), r)
    options = [(40.0, "Ø40")]
    for tag, bore in ref["bores"].items():
        if tag not in active:
            continue
        x, y, _ = bore["center"]
        host = bore["target"]
        for other, (axis, radius) in channels.items():
            options.append((2*(axis.distance(x, y)-radius-features.WEB), f"{tag} / {other}"))
        options.append((2*(boxes[host].margin(x, y)-features.WEB), f"{tag} / {host}"))
        if host == body:
            base = spec["plan"]["ops"][0]
            if base["shape"] == "outline":
                from .outline import clearance
                gap, edge = clearance(base["points"], x, y)
                options.append((2*(gap-features.WEB), f"{tag} / E{edge+1}"))
            if base["shape"] == "taper":
                for side, margin in features.slope_margins(*base["size"][:2], base["setbacks"], x, y):
                    options.append((2*(margin-features.WEB), f"{tag} / {side}"))
            for other, region in boxes.items():
                if other != body:
                    options.append((2*(region.distance(x, y)-features.WEB), f"{tag} / {other}"))
        for other, b in ref["bores"].items():
            if tag != other and (other not in active or tag < other):
                room = math.dist((x, y), b["center"][:2]) - features.WEB
                value = room if other in active else 2*(room-b["radius"])
                options.append((value, f"{tag} / {other}"))
    return options


def limit(spec, keys):
    return min(_bounds(spec, keys))


def inspect_link(spec, key, other, requested=None):
    """Only key leaves its old group. The entire receiving group changes together."""
    doc = spec["design"]
    source = members(doc, key)
    target = members(doc, other)
    if key in target:
        history.reject("Choose a different local diameter.", "请选择另一组局部孔径。")
    field = groups(doc)[other]
    size = spec["solved"][field]["mm"] if requested is None else catalog.length_mm(requested, field)
    if size < 1:
        history.reject("Minimum diameter is 1 mm.", "最小孔径为 1 mm。")
    joined = [*target, key]
    bounds = _bounds(spec, joined)
    maximum, first = min(bounds)
    ref = spec["reference"]
    affected = {tag: ref["owners"][tag] for tag in ref["bores"] if ref["owners"][tag] in joined}
    return dict(members=joined, stays=[k for k in source if k != key], holes=affected,
                diameter_mm=size, maximum_mm=maximum, limiting=first,
                conflicts=[cause.split(" / ") for cap, cause in sorted(bounds) if size > cap + 1e-9])


def change(doc, key, action, value=None, requested=None):
    spec = features.compile_design(doc)
    result = spec["design"]
    peers = members(result, key)
    fields = groups(result)
    name = fields[key]
    item = next(f for f in result["features"] if f["id"] == key)
    if action in ("share", "join_at"):
        report = inspect_link(spec, key, value, requested)
        if report["conflicts"]:
            raise DiameterLimit(report["limiting"], report["diameter_mm"], report["maximum_mm"])
        item["diameter"] = fields[value]
        history.prune(result)
        if requested is not None:
            # The intermediate link alone can collide. Validate only the complete proposal.
            result["fields"][fields[value]] = dict(mm=report["diameter_mm"], source="manual")
    elif action == "detach":
        if len(peers) < 2:
            history.reject("Diameter is already independent.", "该孔径已经独立。")
        for i in range(len(result["fields"])+1):
            new = f"diameter_{i}"
            if new not in result["fields"]:
                item["diameter"] = new
                result["fields"][new] = dict(mm=spec["solved"][name]["mm"], source="manual")
                break
    elif action == "size":
        size = catalog.length_mm(value, name)
        maximum, cause = limit(spec, peers)
        if size > maximum + 1e-9:
            raise DiameterLimit(cause, size, maximum)
        return history.edit(result, {name: size})
    else:
        raise ValueError("Unknown diameter edit")
    return features.compile_design(result)["design"]


def save(source, out, action, args):
    from .jobs import Runner
    from .projects import atomic_write, read_limited

    if out.suffix.lower() != ".json" or out.exists():
        raise ValueError("Choose a new JSON file")
    previous = history.History.unpack(read_limited(source, history.LIMIT))
    current = previous.change(change(previous.current, args[0], action, *args[1:]))
    data = current.pack()
    if history.History.unpack(data) != current:
        raise ValueError("History validation failed")
    with Runner() as runner:
        proof = features.receipt(current.current, runner.build(current.current))
    atomic_write(out, data)
    return {"revision": current.cursor+1, "members": members(current.current, args[0]), "receipt": proof}
