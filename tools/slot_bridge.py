"""Read-only v15 fixture + isolated, source-bound two-slot edit history."""
from copy import deepcopy
from dataclasses import asdict, dataclass, replace
import io
import math
from pathlib import Path

from forge import feature_history as history, features, outline, routing
from forge.inclined import Spine, rotate
from forge.projects import atomic_write, decode, encode, read_limited, sha
from tools.tray_pair import separation

FORMAT = "lab.slot-bridge/1"
A, B = "tie_channel", "companion"


@dataclass(frozen=True)
class Edit:
    tie_channel: str
    # None means absent, mirror refers to A, a dimension drives B from the left.
    companion: str | None = None


def fixture():
    doc = routing.cable_box()
    spec = features.compile_design(doc)
    right = outline.edge_table(spec)[1]["ref"]
    cut = dict(ends="round", axis="inclined", edge=right, offset="30", center_y="108",
               length="60", width="10", depth="6", slope="-35.5deg")
    request = dict(revision=spec["fingerprint"], window=routing.DEFAULT["window"], channel=cut)
    return history.History.first(doc).change(routing.apply(doc, request)).pack()


@dataclass(frozen=True)
class Bridge:
    source: bytes
    rows: tuple[Edit, ...]
    cursor: int

    @classmethod
    def open(cls, source, sidecar=None):
        old = history.History.unpack(source)
        if decode(source, history.LIMIT)["format"] != history.V15 or old.current != history.History.unpack(fixture()).current:
            raise ValueError("Select the original v15 tray at its -35.5 degree revision")
        obj = cls(source, (Edit("30"),), 0)
        if sidecar is None:
            return obj
        record = decode(sidecar, 16384)
        rows, index = record.get("rows"), record.get("cursor")
        if (record.get("format") != FORMAT or record.get("source") != sha(source)
                or type(index) is not int or type(rows) is not list or not 0 <= index < len(rows) <= 32
                or any(type(r) is not dict or r.keys() != {A, B} for r in rows)):
            raise ValueError("Wrong source or unsupported graph")
        loaded = cls(source, tuple(Edit(**r) for r in rows), index)
        if loaded.rows[0] != obj.rows[0] or loaded.pack() != sidecar:
            raise ValueError("Invalid initial revision or digest")
        for row in loaded.rows:  # includes undone revisions
            loaded.plan(row)
        return loaded

    def pack(self):
        body = dict(format=FORMAT, source=sha(self.source), cursor=self.cursor, rows=[asdict(r) for r in self.rows])
        return encode(dict(body, sha256=sha(encode(body))))

    def move(self, delta):
        if delta not in (-1, 1) or not 0 <= self.cursor+delta < len(self.rows):
            raise ValueError("No such revision")
        return replace(self, cursor=self.cursor+delta)

    def preview(self, row):
        self.plan(row)
        if row == self.rows[self.cursor]:
            return self
        if self.cursor >= 31:
            raise ValueError("32 revision limit")
        return replace(self, rows=self.rows[:self.cursor+1]+(row,), cursor=self.cursor+1)

    def plan(self, row=None):
        row = self.rows[self.cursor] if row is None else row
        doc = history.History.unpack(self.source).current
        original = features.compile_design(doc)
        plan = deepcopy(original["plan"])
        base = [op for op in plan["ops"] if op["id"] != A]
        edges = outline.edge_table(original)
        slots, axes = {}, {}
        for key, inset in ((A, row.tie_channel), (B, row.companion)):
            if key == B and inset is None:
                continue
            if key == B and inset == "mirror":
                inset = row.tie_channel
            if type(inset) is not str or not 1 <= len(inset) <= 32:
                raise ValueError(key+" needs an inward distance")
            cut = doc["routing"]["channel"].copy()
            datum = cut.pop("datum")
            if key == B:
                # This template alone has opposite full-height rectangular sides.
                cut["slope"] = cut["slope"].removeprefix("-")
                datum = dict(start=[0, 150], end=[0, 0])
            edge, = [e for e in edges if e["start"] == datum["start"] and e["end"] == datum["end"]]
            cut.update(edge=edge["ref"], offset=inset)
            try:
                candidate = routing.apply(doc, dict(revision=original["fingerprint"],
                                                    window=doc["routing"]["window"], channel=cut))
            except ValueError as exc:
                raise ValueError(key+" · "+str(exc).replace(A, key)) from exc
            spec = features.compile_design(candidate)
            op, = [op for op in spec["plan"]["ops"] if op["id"] == A]
            slots[key] = dict(op, id=key)
            x, y = op["origin"][:2]
            axes[key] = Spine(x+30, y+5, 50, op["slope"])
            if (key == A and axes[key].x <= 100) or (key == B and axes[key].x >= 100):
                raise ValueError(key+" crossed the tray midline")
            if key == B:
                gap = separation(axes[A], axes[B])-10
                if gap < 1-1e-9:
                    raise ValueError(f"{A} / {B} gap {gap:.4f} mm below 1 mm")
                plan["volume"] -= (500+25*math.pi)*6
        if B in slots:
            # The original single-tool check list is not evidence for the new solid.
            plan.pop("checks", None)
        plan["ops"] = base + list(slots.values())
        return plan, axes


def assign(ops, faces, *, native):
    """Conservative bijection. Reject a locally ambiguous cap even if other caps could disambiguate."""
    caps = [f for f in faces if f["type"] == "slot_end"]
    groups = {}
    for op in ops:
        key = op["id"]
        if key not in (A, B) or key in groups:
            raise ValueError("Unknown or duplicate slot identity")
        groups[key] = []
        x, y, z = op["origin"]
        length, width, height = op["size"]
        r, d = width/2, height-1
        for sign in (-1, 1):
            tip = x if sign < 0 else x+length
            centre = rotate(op, tip-sign*r, y+r, z+d/2)
            end = rotate(op, tip, y+r, z+d/2)
            matches = [f for f in caps if f["inward"] and abs(f["axis"][2]) >= 1-1e-9
                       and max(math.dist(f["center"], centre), math.dist(f["tip"], end),
                               abs(f["depth"]-d), abs(f["radius"]-r)) < 1e-5]
            if len(matches) != 1 or (native and matches[0]["op"] != key):
                raise ValueError(key+" missing, ambiguous or misattributed cap")
            groups[key].append(matches[0])
    owned = [id(face) for pair in groups.values() for face in pair]
    if len(set(owned)) != len(owned) or len(owned) != len(caps):
        raise ValueError("Reused or extra cap")
    return groups


def build(plan):
    from forge import kernel as k
    solid, tags = k._construct(plan["ops"])
    metrics = k._measure(solid, plan)
    mesh, _ = k._mesh_for_export(solid, tags, metrics["volume"])
    step = k._step_bytes(solid)
    reader = k.STEPControl_Reader()
    if (reader.ReadStream("tray.step", io.BytesIO(step)) != k.IFSelect_RetDone
            or reader.NbRootsForTransfer() != 1 or reader.TransferRoots() != 1):
        raise ValueError("Cannot read one STEP solid")
    restored = k._single(reader.OneShape())
    actual = k._measure(restored, plan)
    faces = [k._describe(f) for f in k._faces(restored)]
    cuts = [op for op in plan["ops"] if op["id"] in (A, B)]
    for shape, rows, native in ((solid, mesh["faces"], True), (restored, faces, False)):
        pairs = assign(cuts, rows, native=native)
        for op in cuts:
            k._check_channel(pairs[op["id"]], dict(ops=[op]), shape, native=native)
    k._check_step_features([f for f in faces if f["type"] == "cylinder"], k._check_features(mesh["faces"], plan))
    stl = k._stl_bytes(mesh)
    k._read_stl(stl, metrics)
    return step, stl, actual["volume"], faces


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--fixture", action="store_true")
    parser.add_argument("--edits", type=Path)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    if args.fixture:
        if args.export or args.edits:
            parser.error("Use a new fixture path alone")
        atomic_write(args.source, fixture())
    else:
        state = Bridge.open(read_limited(args.source, history.LIMIT),
                            read_limited(args.edits, 16384) if args.edits else None)
        plan, axes = state.plan()
        print({key: asdict(line) for key, line in axes.items()})
        if args.export:
            step, stl, volume, _ = build(plan)
            args.export.mkdir(exist_ok=False)
            atomic_write(args.export/"tray.step", step)
            atomic_write(args.export/"tray.stl", stl)
            print("STEP mm3", volume)
