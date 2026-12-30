"""F19 candidate. Self-contained forks, explicit directed sides and immutable checkpoints."""
from dataclasses import asdict, dataclass, replace
import math
import re

from forge import catalog, features, outline, routing
from forge.inclined import Spine
from forge.projects import atomic_write, decode, encode, read_limited, sha
from tools.slot_bridge import A, B, Bridge, history
from tools.slot_review import Review, LIMIT
from tools.tray_pair import separation

FORMAT = "lab.slot-work/1"
LEFT, RIGHT = "outline.left", "outline.right"
MIRROR = "mirror.tie_channel"
MODES = ("off", MIRROR, LEFT, RIGHT)


@dataclass(frozen=True)
class Draft:
    right: str
    binding: str = "off"
    inset: str | None = None
    depth: str | None = None

    @classmethod
    def legacy(cls, row):
        if row.companion is None:
            return cls(row.tie_channel)
        if row.companion == "mirror":
            return cls(row.tie_channel, MIRROR)
        return cls(row.tie_channel, LEFT, row.companion, "6")


def resolve(source, row):
    if row.binding not in MODES:
        raise ValueError("Missing B reference · 请重选 B 基准")
    if row.binding in ("off", MIRROR) and (row.inset is not None or row.depth is not None):
        raise ValueError("B has conflicting dimensions · 联动时不可另设 B 尺寸")
    doc = history.History.unpack(source).current
    original = features.compile_design(doc)
    profile = doc["features"][0]["id"]
    table = outline.edge_table(original)
    plan = original["plan"].copy()
    ops = [op for op in plan["ops"] if op["id"] != A]
    slots, axes = {}, {}
    for key in (A, B):
        if key == B and row.binding == "off":
            continue
        linked = key == B and row.binding == MIRROR
        side = RIGHT if key == A else LEFT if linked else row.binding
        inset, depth = (row.right, "6") if key == A or linked else (row.inset, row.depth)
        if not all(type(v) is str and 1 <= len(v) <= 32 for v in (inset, depth)):
            raise ValueError(key+" needs dimensions")
        # The exact fixture is checked at import. Never substitute an edge by ordinal.
        start, end = ((200, 0), (200, 150)) if side == RIGHT else ((0, 150), (0, 0))
        matches = [e for e in table if tuple(e["start"]) == start and tuple(e["end"]) == end]
        if len(matches) != 1:
            raise ValueError(key+" missing or ambiguous datum")
        edge = matches[0]
        cut = doc["routing"]["channel"].copy()
        cut.pop("datum")
        cut.update(edge=edge["ref"], offset=inset, depth=depth)
        if key == B:
            cut["slope"] = cut["slope"].removeprefix("-")
        try:
            candidate = routing.apply(doc, dict(revision=original["fingerprint"],
                                                window=doc["routing"]["window"], channel=cut))
            spec = features.compile_design(candidate)
        except catalog.DesignError as exc:
            raise ValueError(key+" · "+exc.en.replace(A, key)+" / "+exc.zh.replace(A, key)) from exc
        tool, = [t for t in spec["plan"]["ops"] if t["id"] == A]
        op = dict(tool, id=key)
        x, y, z = op["origin"]
        length, width, height = op["size"]
        cx, cy = x+length/2, y+width/2
        if (key == A and cx <= 100) or (key == B and cx >= 100):
            raise ValueError(key+" crosses the tray midline · 槽中心越过中线")
        axes[key] = Spine(cx, cy, length-width, op["slope"])
        driver = dict(side=side, profile=profile, start=edge["start"], end=edge["end"],
                      source=A if linked else None, midline=100 if linked else None)
        slots[key] = dict(driver=driver, inset=inset, depth_input=depth,
                          geometry=dict(x=cx, y=cy, radius=width/2, angle=op["slope"],
                                        length=length, floor=z, depth=height-1))
        if key == B:
            gap = separation(axes[A], axes[B])-width
            if gap < 1-1e-9:
                raise ValueError(f"A ↔ B gap {gap:.4f} mm below 1 mm")
            plan["volume"] -= ((length-width)*width+math.pi*(width/2)**2)*(height-1)
            plan.pop("checks", None)
        ops.append(op)
    plan["ops"] = ops
    return plan, slots


def changes(old, new):
    result = {}
    for key in (A, B):
        if key not in old or key not in new:
            if key in old or key in new:
                result[key] = ["added" if key in new else "removed"]
            continue
        result[key] = [name for name in ("driver", "geometry") if old[key][name] != new[key][name]]
        if not result[key] and old[key] != new[key]:
            result[key].append("expression")
    return result


@dataclass(frozen=True)
class Work:
    source: bytes
    rows: tuple[Draft, ...]
    cursor: int

    @property
    def current(self):
        return self.rows[self.cursor]

    def solved(self):
        return resolve(self.source, self.current)

    def fingerprint(self):
        # Redo is preserved in the work file, but not a dependency of the active solid.
        return sha(encode(dict(format=FORMAT, source=sha(self.source), row=asdict(self.current))))

    def move(self, delta):
        if delta not in (-1, 1) or not 0 <= self.cursor+delta < len(self.rows):
            raise ValueError("No such revision")
        return replace(self, cursor=self.cursor+delta)

    def preview(self, row):
        if row == self.current:
            return self
        if self.cursor >= 31:
            raise ValueError("32 revision limit")
        resolve(self.source, row)
        return Work(self.source, self.rows[:self.cursor+1]+(row,), self.cursor+1)

    def pack(self):
        body = dict(format=FORMAT, source=self.source.decode("utf8"),
                    rows=[asdict(r) for r in self.rows], cursor=self.cursor)
        data = encode(dict(body, sha256=sha(encode(body))))
        if len(data) > LIMIT:
            raise ValueError("Work file too large")
        return data

    @classmethod
    def unpack(cls, data):
        raw = decode(data, LIMIT)
        rows, i = raw.get("rows"), raw.get("cursor")
        if (raw.get("format") != FORMAT or type(raw.get("source")) is not str
                or type(rows) is not list or type(i) is not int or not 0 <= i < len(rows) <= 32
                or any(type(r) is not dict or r.keys() != Draft.__annotations__.keys() for r in rows)):
            raise ValueError("Unsupported or damaged workspace")
        work = cls(raw["source"].encode(), tuple(Draft(**r) for r in rows), i)
        if work.pack() != data or work.rows[0] != Draft("30"):
            raise ValueError("Damaged history")
        Bridge.open(work.source)
        for row in work.rows:
            resolve(work.source, row)
        return work

    @classmethod
    def load(cls, source, edits=None):
        data = read_limited(source, LIMIT)
        if decode(data, LIMIT).get("format") == FORMAT:
            if edits is not None:
                raise ValueError("Do not mix work and overlay files")
            return cls.unpack(data)
        old = Review.load(source, edits).graph
        result = cls(old.source, tuple(map(Draft.legacy, old.rows)), old.cursor)
        # Refuse imports whose geometry would change, including redo.
        for prior, row in zip(old.rows, result.rows, strict=True):
            plan = resolve(result.source, row)[0]
            if plan["ops"] != old.plan(prior)[0]["ops"]:
                raise ValueError("Different geometry on import")
        return result


class Journal:
    """New folder only. Exclusive append prevents two editors replacing one another."""
    def __init__(self, folder, state, sequence, warning=False):
        self.folder, self.state, self.sequence, self.warning = folder, state, sequence, warning

    @classmethod
    def start(cls, folder, state):
        folder.mkdir(exist_ok=False)
        atomic_write(folder/"000000.work", state.pack())
        return cls(folder, state, 0)

    @classmethod
    def resume(cls, folder):
        if folder.is_symlink():
            raise ValueError("Expected an experiment directory")
        base = folder/"000000.work"
        if base.is_symlink():
            raise ValueError("Invalid base")
        original = Work.unpack(read_limited(base, LIMIT))
        last = max(int(p.stem) for p in folder.iterdir() if re.fullmatch(r"[0-9]{6}\.work", p.name))
        for n in range(last, max(-1, last-2), -1):
            p = folder/f"{n:06}.work"
            try:
                if p.is_symlink():
                    raise ValueError("Unexpected link")
                state = Work.unpack(read_limited(p, LIMIT)) if n else original
            except (ValueError, OSError):
                continue
            if state.source != original.source:
                raise ValueError("Mismatched source")
            return cls(folder, state, last, n != last)
        raise ValueError("Both recent states invalid. Reopen a saved copy.")

    def advance(self, state):
        if self.warning:
            raise ValueError("Recovered previous state. Save a new copy and fork.")
        if state.source != self.state.source or self.sequence >= 999999:
            raise ValueError("Invalid session transition")
        current = self.folder/f"{self.sequence:06}.work"
        if current.is_symlink() or read_limited(current, LIMIT) != self.state.pack():
            raise ValueError("Checkpoint changed. Save a new copy and reopen.")
        next_path = self.folder/f"{self.sequence+1:06}.work"
        atomic_write(next_path, state.pack())
        self.state = state
        self.sequence += 1
