"""Signed ratio or bounded angle from +X. Distances are to the finite spine, before adding the radius."""
from dataclasses import dataclass
import math
import re

from . import outline

SLOPES = ("3:4", "3:-4")


def is_angle(value):
    # One spelling per tenth of a degree. No implicit wrapping or axis reversal.
    return type(value) is str and bool(re.fullmatch(r"-?(?:[1-7][0-9]\.[0-9]|80\.0)deg", value))


def direction(slope):
    if slope in SLOPES:
        return .6, .8 if slope == SLOPES[0] else -.8
    if not is_angle(slope):
        raise ValueError("Expected a signed ratio or bounded angle")
    theta = math.radians(float(slope[:-3]))
    return math.cos(theta), math.sin(theta)


def rotate(op, x, y, z, *, inverse=False):
    """Map the horizontal construction plane around the centre of its local box."""
    u, v = direction(op["slope"])
    if inverse:
        v = -v
    cx = op["origin"][0]+op["size"][0]/2
    cy = op["origin"][1]+op["size"][1]/2
    a, b = x-cx, y-cy
    return cx+u*a-v*b, cy+v*a+u*b, z


@dataclass(frozen=True)
class Spine:
    x: float
    y: float
    span: float
    slope: str

    def point(self, distance):
        u, v = direction(self.slope)
        return self.x+u*distance, self.y+v*distance

    def distance(self, x, y, length=0, width=0):
        u, v = direction(self.slope)
        half = self.span/2

        def point_gap(a, b):
            t = max(-half, min(half, u*(a-self.x)+v*(b-self.y)))
            return math.dist((a, b), self.point(t))

        if length == width == 0:
            return point_gap(x, y)
        # Slab intersection includes zero-width outline segments. Otherwise
        # the closest pair contains a spine end or a rectangle corner.
        tx = sorted(((x-self.x)/u, (x+length-self.x)/u))
        ty = sorted(((y-self.y)/v, (y+width-self.y)/v))
        if max(-half, tx[0], ty[0]) <= min(half, tx[1], ty[1]):
            return 0.0
        gap = min(point_gap(a, b) for a in (x, x+length) for b in (y, y+width))
        for a, b in (self.point(-half), self.point(half)):
            gap = min(gap, math.hypot(max(x-a, a-x-length, 0), max(y-b, b-y-width, 0)))
        return gap

    def separation(self, other):
        """Minimum distance between two closed finite spines, including crossings."""
        def ends(line):
            return line.point(-line.span/2), line.point(line.span/2)

        def straddles(a, b):
            (x, y), (u, v) = ends(a)
            i, j = [(u-x)*(q-y)-(v-y)*(p-x) for p, q in ends(b)]
            return min(i, j) < 0 < max(i, j)

        if straddles(self, other) and straddles(other, self):
            return 0.
        return min(a.distance(*p) for a, b in ((self, other), (other, self)) for p in ends(b))

    def require_inside(self, loop, radius):
        inside, _ = outline.clearance(loop, self.x, self.y)
        gap, i = min((self.distance(min(x, a), min(y, b), abs(a-x), abs(b-y)), j)
                     for j, ((x, y), (a, b)) in enumerate(zip(loop, loop[1:])))
        if inside <= 0 or gap-radius < 1-1e-9:
            raise outline.OutlineError("Sloping channel · leave 1 mm inside the rim.",
                                       "斜槽须在轮廓内且留出至少 1 mm。", i)
