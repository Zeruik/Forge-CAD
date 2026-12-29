"""Isolated two-recess desk tray experiment. No Forge history or package writes."""
from dataclasses import dataclass, replace
import json
import math
from pathlib import Path

from forge.inclined import Spine, is_angle


@dataclass(frozen=True)
class Recess:
    side: str
    inset: float
    y: float
    angle: str
    length: float
    radius: float
    depth: float

    def resolve(self, width, name):
        if self.side not in ("left", "right"):
            raise ValueError(name+" needs a surviving vertical side")
        if not is_angle(self.angle):
            raise ValueError(name+" needs a signed 10.0–80.0deg angle")
        for field in ("inset", "y", "length", "radius", "depth"):
            value = getattr(self, field)
            if type(value) not in (int, float) or not 1 <= value <= 600:
                raise ValueError(name+" invalid "+field)
        if self.depth > 23 or self.length < 2*self.radius+1:
            raise ValueError(name+" needs a 1 mm floor and straight span")
        cx = self.inset if self.side == "left" else width-self.inset
        line = Spine(cx, self.y, self.length-2*self.radius, self.angle)
        for x, y in ends(line):
            if min(x, width-x, y, 120-y) < self.radius+1-1e-9:
                raise ValueError(name+" violates the 1 mm tray rim")
        return line


def ends(line):
    return line.point(-line.span/2), line.point(line.span/2)


def separation(a, b):
    """Distance between finite segments, including an interior crossing."""
    def straddles(segment, other):
        (x, y), (u, v) = ends(segment)
        i, j = [(u-x)*(q-y)-(v-y)*(p-x) for p, q in ends(other)]
        return min(i, j) < 0 < max(i, j)
    if straddles(a, b) and straddles(b, a):
        return 0.
    return min(line.distance(*p) for line, other in ((a, b), (b, a)) for p in ends(other))


@dataclass(frozen=True)
class Mirror:
    source: str = "pen"
    datum: str = "tray.mid_x"


@dataclass(frozen=True)
class Tray:
    width: float = 200
    pen: Recess = Recess("right", 48, 60, "35.5deg", 76, 6, 7)
    pencil: Recess | Mirror = Mirror()

    def solve(self):
        if type(self.width) not in (int, float) or not 40 <= self.width <= 600:
            raise ValueError("tray.width outside 40–600 mm")
        if type(self.pen) is not Recess:
            raise ValueError("pen must be independent")
        a = self.pen.resolve(self.width, "pen")
        b = self.pencil
        if isinstance(b, Mirror):
            if b != Mirror():
                raise ValueError("pencil needs pen and tray.mid_x")
            b = replace(self.pen, side="left" if self.pen.side == "right" else "right",
                        angle=self.pen.angle.removeprefix("-") if self.pen.angle.startswith("-")
                        else "-"+self.pen.angle)
        if type(b) is not Recess:
            raise ValueError("pencil needs dimensions or one mirror link")
        line = b.resolve(self.width, "pencil")
        web = separation(a, line)-self.pen.radius-b.radius
        if web < 1-1e-9:
            raise ValueError(f"pen ↔ pencil clearance {web:.6f} mm, need 1 mm")
        return {"pen": (self.pen, a), "pencil": (b, line)}, web

    def detach(self):
        # Materialize the reflected side reference and dimensions in one edit.
        return replace(self, pencil=self.solve()[0]["pencil"][0])


def build(tray):
    """Prototype geometry only. Exercise low-level OCCT without changing production schemas."""
    from forge import kernel as k
    slots, web = tray.solve()
    width = tray.width
    volume = width*120*24
    ops = [dict(id="tray", shape="box", action="add", origin=[0, 0, 0], size=[width, 120, 24])]
    for key, (cut, axis) in slots.items():
        r = cut.radius
        volume -= cut.depth*(math.pi*r*r+2*r*axis.span)
        ops.append(dict(id=key, shape="inclined_channel", action="cut", slope=cut.angle,
                        origin=[axis.x-cut.length/2, axis.y-r, 24-cut.depth],
                        size=[cut.length, 2*r, cut.depth+1]))
    solid, tags = k._construct(ops)
    metrics = k._measure(solid, dict(bounds=[0, 0, 0, width, 120, 24], volume=volume))
    mesh, _ = k._mesh_for_export(solid, tags, volume)
    caps = [f for f in mesh["faces"] if f["type"] == "slot_end"]
    if len(caps) != 4:
        raise ValueError("expected two pairs of half cylinders")
    for tool in ops[1:]:
        owned = [f for f in caps if f.get("op") == tool["id"]]
        k._check_channel(owned, dict(ops=[tool]), solid, native=True)
    stl = k._stl_bytes(mesh)
    metrics.update(k._read_stl(stl, metrics))
    return stl, k._step_bytes(solid), dict(web=web, volume=metrics["volume"], stl=metrics["stl_volume"])


def cases():
    linked = Tray()
    separate = linked.detach()
    independent = replace(separate, pencil=Recess("left", 45, 68, "-55.0deg", 64, 4, 5))
    yield "linked", linked
    yield "wider", replace(linked, width=216, pen=replace(linked.pen, inset=52))
    yield "independent", independent
    yield "shifted", replace(linked, pen=replace(linked.pen, inset=51))
    yield "reversed", replace(separate, pencil=replace(separate.pencil, angle="35.5deg"))


def main(out):
    out.mkdir(exist_ok=False)
    for name, tray in cases():
        stl, step, metrics = build(tray)
        for ext, data in ((".stl", stl), (".step", step)):
            with (out / (name+ext)).open("xb") as f:
                f.write(data)
        print(name, json.dumps(metrics))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="New experiment directory")
    main(parser.parse_args().out)
