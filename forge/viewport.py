"""Orthographic viewer for the kernel's outward-wound, indexed mesh.

A plane partition built once per mesh gives the Qt raster painter (and picking)
the same back-to-front order. No GPU, numerical runtime or CAD imports here.
"""

from collections import defaultdict

from .dimensions import paint_dimensions
from dataclasses import dataclass
from math import ceil, cos, floor, hypot, log10, radians, sin

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget


_EPS = 1e-7  # mm, below mesh tolerances
_ANGLES = {"iso": (30, 36), "interior": (27, 69), "front": (0, 0), "right": (90, 0), "top": (0, 90)}
_XYZ = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _minus(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _normal(a, b, c):
    x, y, z = _minus(b, a)
    u, v, w = _minus(c, a)
    i, j, k = y*w - z*v, z*u - x*w, x*v - y*u
    length = hypot(i, j, k)
    return (i/length, j/length, k/length) if length else (0, 0, 0)


def _basis(yaw, pitch):
    a, b = radians(yaw), radians(pitch)
    # World +Z is up. The third vector points toward the eye.
    right = cos(a), sin(a), 0.0
    down = sin(a)*sin(b), -cos(a)*sin(b), -cos(b)
    eye = sin(a)*cos(b), -cos(a)*cos(b), sin(b)
    return right, down, eye


@dataclass(slots=True)
class _Piece:
    indices: tuple
    face: int
    normal: tuple
    # Incoming edge tags: 1 crease, -1 inside corner, 0 invisible, or the
    # adjacent facet normal for a view-dependent curved silhouette.
    tags: tuple


def _rings(pieces):
    """Cancel shared edges and chain the remaining directed edges into loops.

    Keeping the winding of every loop lets Qt fill an outer profile and its
    holes together. Calling the rasterizer once per triangle is much slower.
    """
    boundary = {}
    for piece in pieces:
        for k, b in enumerate(piece.indices):
            a = piece.indices[k-1]
            if (b, a) in boundary:
                del boundary[b, a]
            else:
                boundary[a, b] = piece.tags[k]
    outgoing = defaultdict(list)
    for (a, b), tag in boundary.items():
        outgoing[a].append((b, tag))
    rings = []
    while outgoing:
        start = v = next(iter(outgoing))
        path = [(v, 0)]
        while v in outgoing:
            edge = outgoing[v].pop()
            if not outgoing[v]:
                del outgoing[v]
            path.append(edge)
            v = edge[0]
            if v == start:
                break
        rings.append(path)
    return rings


@dataclass(slots=True)
class _Cell:
    layers: tuple = ()
    normal: tuple = ()
    back: "_Cell | None" = None
    front: "_Cell | None" = None

    def ordered(self, eye):
        pending = [self]
        while pending:
            cell = pending.pop()
            if isinstance(cell, tuple):
                yield from cell
                continue
            if cell is None:
                continue
            if cell.normal and _dot(cell.normal, eye) > 0:
                pending.extend((cell.front, cell.layers, cell.back))
            else:
                pending.extend((cell.back, cell.layers, cell.front))


class _Mesh:
    """Cache geometry, mesh adjacency and the visibility partition."""

    def __init__(self, mesh):
        self.faces = mesh["faces"]
        self.points = [tuple(v) for v in mesh["vertices"]]
        self.low = tuple(map(min, zip(*self.points)))
        self.high = tuple(map(max, zip(*self.points)))
        self.center = tuple((a+b)/2 for a, b in zip(self.low, self.high))
        self.span = max(_minus(self.high, self.low))
        self.root = _Cell()
        pieces = []
        neighbors = {}
        for a, b, c, face in mesh["triangles"]:
            normal = _normal(self.points[a], self.points[b], self.points[c])
            if not any(normal):
                continue
            pieces.append(_Piece((a, b, c), face, normal, ()))
            for i, j, k in ((a, b, c), (b, c, a), (c, a, b)):
                neighbors[i, j] = (face, normal, k)
        for part in pieces:
            tags = []
            for k, j in enumerate(part.indices):
                i = part.indices[k-1]
                adjacent = neighbors.get((j, i))
                if adjacent is None:
                    tag = 1
                else:
                    face, normal, opposite = adjacent
                    if _dot(part.normal, normal) > 1 - 1e-10:
                        tag = 0
                    elif face == part.face:
                        tag = normal
                    else:
                        across = _minus(self.points[opposite], self.points[i])
                        tag = -1 if _dot(across, part.normal) > _EPS else 1
                tags.append(tag)
            part.tags = tuple(tags)
        self.wire = mesh.get("edges") or [
            [self.points[p.indices[k-1]], self.points[j]]
            for p in pieces for k, j in enumerate(p.indices)
            if p.tags[k] in (1, -1)
        ]
        self.floor = _rings(
            p for p in pieces
            if all(abs(self.points[i][2] - self.low[2]) < _EPS for i in p.indices)
        )
        self._partition(pieces)
        self.offsets = [_minus(p, self.center) for p in self.points]
        # Cache view-independent planar outlines. Curved surfaces need
        # the visible arc of their triangles at the current camera angle.
        stack = [self.root]
        while stack:
            cell = stack.pop()
            cell.layers = tuple(
                (face, group[0].normal, _rings(group), ()) if self.faces[face]["type"] == "plane"
                else (face, group[0].normal, None, group) for face, group in cell.layers
            )
            stack.extend(child for child in (cell.front, cell.back) if child)

    def _nested(self, groups):
        """Far bore walls precede near post walls on a common radial axis."""
        ordered = []
        for index in groups:
            f = self.faces[index]
            if f["type"] != "cylinder" or not {"axis", "origin", "radius", "inward"} <= f.keys():
                return ()
            if not ordered:
                axis, anchor = f["axis"], f["origin"]
            offset = _minus(f["origin"], anchor)
            radial = _minus(offset, tuple(_dot(offset, axis)*a for a in axis))
            if hypot(*radial) > _EPS or abs(_dot(f["axis"], axis)) < 1 - 1e-10:
                return ()
            ordered.append((-f["radius"] if f["inward"] else f["radius"], index))
        return tuple((i, groups[i]) for _, i in sorted(ordered))

    def _divider(self, groups):
        # A single plane or cylinder has disjoint front-facing patches.
        if len(groups) == 1:
            face = self.faces[next(iter(groups))]
            if face["type"] in ("plane", "cylinder", "slot_end"):
                return None

        # Separate planar faces before dealing with the more detailed rounds.
        for face, group in groups.items():
            if self.faces[face]["type"] == "plane":
                piece = group[0]
                return piece.normal, _dot(piece.normal, self.points[piece.indices[0]])

        # Cut between spatially separate bores instead of slicing each with
        # many tangent planes from its neighbors.
        if len(groups) > 1:
            for axis in range(3):
                ranges = []
                for group in groups.values():
                    coords = [self.points[i][axis] for p in group for i in p.indices]
                    ranges.append((min(coords), max(coords)))
                ranges.sort()
                hi = ranges[0][1]
                for start, end in ranges[1:]:
                    if hi + 2*_EPS < start:
                        return _XYZ[axis], (start + hi)*0.5
                    hi = max(hi, end)

        # For nested rounds remove outer patches first to minimize splits.
        outer = max(groups, key=lambda f: self.faces[f].get("radius", 0))
        p = groups[outer][0]
        return p.normal, _dot(p.normal, self.points[p.indices[0]])

    def _split(self, part, distances, cuts):
        """Clip a polygon on both sides. Never stroke the new interior cut."""
        sides = [[], []]
        for k, j in enumerate(part.indices):
            i, tag = part.indices[k-1], part.tags[k]
            a, b = distances[i], distances[j]
            if (a < -_EPS and b > _EPS) or (a > _EPS and b < -_EPS):
                key = (i, j) if i < j else (j, i)
                if key not in cuts:
                    t = a / (a - b)
                    cuts[key] = len(self.points)
                    self.points.append(tuple(
                        x + t * (y-x) for x, y in zip(self.points[i], self.points[j])
                    ))
                sides[a > 0].append((cuts[key], tag))
                sides[b > 0].append((cuts[key], 0))
            if b <= _EPS:
                sides[0].append((j, 0 if abs(b) <= _EPS and a > _EPS else tag))
            if b >= -_EPS:
                sides[1].append((j, 0 if abs(b) <= _EPS and a < -_EPS else tag))
        return [_Piece(indices, part.face, part.normal, tags)
                for indices, tags in (zip(*side) for side in sides)]

    def _partition(self, pieces):
        todo = [(self.root, pieces)]
        while todo:
            cell, parts = todo.pop()
            groups = defaultdict(list)
            for p in parts:
                groups[p.face].append(p)
            if len(groups) > 1 and (nested := self._nested(groups)):
                cell.layers = nested
                continue
            divider = self._divider(groups) if len(parts) > 1 else None
            if divider is None:
                cell.layers = tuple(groups.items())
                continue
            cell.normal, intercept = divider
            distances = {
                i: _dot(self.points[i], cell.normal) - intercept
                for i in {i for p in parts for i in p.indices}
            }
            back, front, middle, cuts = [], [], defaultdict(list), {}
            for p in parts:
                ds = [distances[i] for i in p.indices]
                neg, pos = min(ds) < -_EPS, max(ds) > _EPS
                if neg and pos:
                    a, b = self._split(p, distances, cuts)
                    back.append(a)
                    front.append(b)
                elif neg:
                    back.append(p)
                elif pos:
                    front.append(p)
                else:
                    middle[p.face].append(p)
            cell.layers = tuple(middle.items())
            if front:
                cell.front = _Cell()
                todo.append((cell.front, front))
            if back:
                cell.back = _Cell()
                todo.append((cell.back, back))


def _tint(value, selected, hovered):
    """Tone-map a satin finish, preserving the shading under selection."""
    v = max(33, min(249, round(value)))
    if selected:
        rgb = (217 + (v-178)*0.58, 116 + (v-178)*0.88, 60 + (v-178)*0.80)
    elif hovered:
        rgb = (v*0.82 + 53, v*0.82 + 29, v*0.82 + 11)
    else:
        rgb = (1.12*v - 30, v, 0.94*v + 14)
    return QColor(*(max(0, min(255, round(c))) for c in rgb))


def _stroke(color, width):
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


@dataclass(slots=True)
class _Layer:
    face: int
    path: QPainterPath
    bounds: QRectF
    normal: tuple
    edges: QPainterPath
    corners: QPainterPath


class _Frame:
    """Projected surface paths and crisp creases for one camera position."""

    def __init__(self, mesh, basis, scale, origin):
        self.mesh = mesh
        self.right, self.down, self.eye = basis
        self.scale, self.origin = scale, origin
        self.layers = []
        self._surface = None
        self._appearance = None
        if mesh is None:
            return
        # Each orbit projects the same centred coordinates at full precision.
        self._gradients = {}
        ox, oy = origin.x(), origin.y()
        rx, ry, _ = self.right
        dx, dy, dz = self.down
        self.xy = [QPointF(ox + scale*(x*rx + y*ry), oy + scale*(x*dx + y*dy + z*dz))
                   for x, y, z in mesh.offsets]
        for face, normal, rings, pieces in mesh.root.ordered(self.eye):
            if rings is None:
                rings = _rings(p for p in pieces if _dot(p.normal, self.eye) > 1e-9)
            elif _dot(normal, self.eye) <= 1e-9:
                continue
            path = QPainterPath()
            path.setFillRule(Qt.FillRule.WindingFill)
            edges, corners = QPainterPath(), QPainterPath()
            for ring in rings:
                poly = QPolygonF([self.xy[i] for i, tag in ring])
                path.addPolygon(poly)
                edges.moveTo(self.xy[ring[0][0]])
                corners.moveTo(self.xy[ring[0][0]])
                for i, tag in ring[1:]:
                    if tag and (not isinstance(tag, tuple) or _dot(tag, self.eye) <= 1e-9):
                        edges.lineTo(self.xy[i])
                    else:
                        edges.moveTo(self.xy[i])
                    if tag == -1:
                        corners.lineTo(self.xy[i])
                    else:
                        corners.moveTo(self.xy[i])
            if not path.isEmpty():
                self.layers.append(_Layer(face, path, path.boundingRect(), normal, edges, corners))

    def pan_to(self, origin):
        """Pan in screen space while dragging, preserving every visible contour."""
        delta = origin - self.origin
        self.origin = origin
        self._surface = self._appearance = None
        if self.mesh is None:
            return
        if isinstance(self.xy, list):
            self.xy = QPolygonF(self.xy)
        self.xy.translate(delta)
        for layer in self.layers:
            layer.path.translate(delta)
            layer.edges.translate(delta)
            layer.corners.translate(delta)
            layer.bounds.translate(delta)

    def project(self, p):
        d = _minus(p, self.mesh.center)
        return QPointF(self.origin.x() + self.scale * _dot(d, self.right),
                       self.origin.y() + self.scale * _dot(d, self.down))

    def pick(self, pos):
        for layer in reversed(self.layers):
            if layer.bounds.contains(pos) and layer.path.contains(pos):
                return layer.face
        return -1

    def _light(self, n):
        return (172 + 34*n[2] - 23*_dot(n, self.right)
                - 25*_dot(n, self.down) + 9*_dot(n, self.eye))

    def _material(self, layer, selected, hovered):
        face = self.mesh.faces[layer.face]
        if face["type"] in ("cylinder", "slot_end") and all(k in face for k in ("axis", "origin", "radius")):
            # Evaluate a continuous circular normal field in screen space.
            # Both walls of a bore use the same axis but the inward-facing
            # arc has the opposite lateral slope to a convex post.
            axis = face["axis"]
            dx, dy = _dot(axis, self.right), _dot(axis, self.down)
            length = hypot(dx, dy)
            if length > 1e-8:
                direction = QPointF(-dy/length, dx/length)
                center = self.project(face["origin"])
                span = direction * (self.scale * face["radius"])
                inward = face.get("inward", False)
                # Parallel bores/posts share lighting, never position or size.
                key = tuple(axis), inward, selected, hovered
                if key in self._gradients:
                    grad = QLinearGradient(self._gradients[key])
                    grad.setStart(center - span)
                    grad.setFinalStop(center + span)
                    return grad
                grad = QLinearGradient(center - span, center + span)
                across = [(dx*b - dy*a)/length for a, b in zip(self.right, self.down)]
                depth = _dot(axis, self.eye)
                front = [(a - b*depth)/length for a, b in zip(self.eye, axis)]
                for angle in range(-90, 91, 9):
                    u, t = sin(radians(angle)), cos(radians(angle))
                    nx = -u if inward else u
                    n = [x*nx + y*t for x, y in zip(across, front)]
                    light = self._light(n)
                    if inward:
                        light = 0.84 * light - 28 - 30*abs(u)**4
                    else:
                        light += 23*max(0, 1 - abs(u+0.45)*2)**2 + 12*u**8
                    grad.setColorAt(0.5*(u+1), _tint(light, selected, hovered))
                self._gradients[key] = grad
                return grad
        # Keep the same color at each world point even on split surfaces.
        h = self.scale * self.mesh.span
        delta = QPointF(0.27*h, 0.56*h)
        grad = QLinearGradient(self.origin - delta, self.origin + delta)
        light = self._light(layer.normal)
        for pos, tone in ((0.0, 20), (0.48, 3), (1.0, -18)):
            grad.setColorAt(pos, _tint(light + tone, selected, hovered))
        return grad

    def model(self, painter, mode, selection, hover, dark, fast=False):
        if self.mesh is None:
            return
        if mode == "wire":
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            pen = _stroke(QColor(190, 204, 207, 115) if dark else QColor(51, 66, 72, 88), 1)
            pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            for points in self.mesh.wire:
                painter.drawPolyline(QPolygonF([self.project(p) for p in points]))

            # Erase occluded strokes on a separate transparent layer. The
            # dashed original geometry remains underneath as hidden lines.
            ratio = painter.device().devicePixelRatioF()
            visible = QImage(painter.window().size()*ratio, QImage.Format.Format_ARGB32_Premultiplied)
            visible.setDevicePixelRatio(ratio)
            visible.fill(0)
            with QPainter(visible) as lines:
                self._layers(lines, mode, selection, hover, dark, fast)
            painter.drawImage(0, 0, visible)
        else:
            self._layers(painter, mode, selection, hover, dark, fast)

    def _layers(self, painter, mode, selection, hover, dark, fast):
        for layer in self.layers:
            selected, hovered = layer.face in selection, layer.face == hover
            active = selected or hovered
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, mode == "solid")
            if mode != "wire":
                painter.fillPath(layer.path, self._material(layer, selected, hovered))
            else:
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                painter.fillPath(layer.path, Qt.GlobalColor.white)
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
                if active:
                    painter.fillPath(layer.path, QColor(217, 116, 60, 95 if selected else 46))

            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if mode != "wire" and not fast:
                if not layer.corners.isEmpty():
                    self._occlusion(painter, layer)
                painter.strokePath(layer.edges, _stroke(QColor(255, 255, 248, 75), 2.6))

            if mode != "solid" or active:
                color = "#A14A1D" if active else "#3D4B50"
                if mode == "wire" and dark:
                    color = "#F89351" if active else "#E6EBEC"
                painter.strokePath(layer.edges, _stroke(QColor(color), 1.55 if active else 1.05))


    def _occlusion(self, painter, layer):
        """Soft falloff from reentrant creases, clipped to their own face."""
        reach = min(44, self.scale * self.mesh.span * 0.054)
        mask = layer.corners
        rect = mask.boundingRect().adjusted(-reach, -reach, reach, reach)
        rect = rect.intersected(QRectF(painter.window()))
        if rect.isEmpty() or reach < 2:
            return
        pixel = max(1.0, reach/6)
        w, h = ceil(rect.width()/pixel), ceil(rect.height()/pixel)
        shadow = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        shadow.fill(0)
        with QPainter(shadow) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.scale(w/rect.width(), h/rect.height())
            p.translate(-rect.topLeft())
            for radius, alpha in ((1.9, 10), (1.35, 12), (0.85, 18), (0.43, 24), (0.2, 26)):
                p.strokePath(mask, _stroke(QColor(27, 35, 40, alpha), radius*reach))
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setClipPath(layer.path)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(rect, shadow)
        painter.restore()

    def backdrop(self, painter, rect, dark):
        radius = hypot(rect.width(), rect.height()) * 0.56
        grad = QRadialGradient(rect.center(), max(1, radius))
        grad.setColorAt(0, QColor("#2D3639" if dark else "#FEFDF8"))
        grad.setColorAt(1, QColor("#22282B" if dark else "#F3F3EF"))
        painter.fillRect(rect, grad)

        # Measured grid on the XY floor. At near-horizontal elevations the
        # floor is edge-on, so use a vertical drafting plane instead.
        flat = abs(self.eye[2]) < 0.18 or self.mesh is None
        if flat:
            anchor = self.origin
            axes = QPointF(1, 0), QPointF(0, 1)
        else:
            x, y, _ = self.mesh.center
            anchor = self.project((x, y, self.mesh.low[2]))
            axes = QPointF(self.right[0], self.down[0]), QPointF(self.right[1], self.down[1])
        spacing = 28 / self.scale
        base = 10 ** floor(log10(spacing))
        step = next(t*base for t in (1, 2, 5, 10) if t*base >= spacing) * self.scale
        major, minor = [], []
        corners = [rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()]
        for across, along in (axes, axes[::-1]):
            normal = QPointF(-along.y(), along.x()) / along.manhattanLength()
            # Parallel lines at integer multiples of a nice world distance.
            norm = hypot(normal.x(), normal.y())
            normal /= norm
            dist = abs(QPointF.dotProduct(across, normal)) * step
            d0 = QPointF.dotProduct(anchor, normal)
            bounds = [QPointF.dotProduct(c, normal) - d0 for c in corners]
            offset = QPointF(-normal.y(), normal.x()) * (radius*2.1)
            middle = rect.center()
            for k in range(ceil(min(bounds)/dist), floor(max(bounds)/dist)+1):
                center = middle + normal * (d0 + k*dist - QPointF.dotProduct(middle, normal))
                (major if k % 5 == 0 else minor).append(QLineF(center-offset, center+offset))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for group, alpha in ((minor, 14), (major, 28)):
            ink = QColor(211, 223, 225, alpha) if dark else QColor(83, 99, 104, alpha)
            painter.setPen(QPen(ink, 0.9))
            if group:
                painter.drawLines(group)

    def shadow(self, painter, rect, dark):
        if self.mesh is None or self.eye[2] <= 0.06 or not self.mesh.floor:
            return
        # Two low-resolution masks from the true contact triangles give
        # shallow occlusion without painting through holes in the floor.
        floor = QPainterPath()
        floor.setFillRule(Qt.FillRule.WindingFill)
        for ring in self.mesh.floor:
            floor.addPolygon(QPolygonF([self.xy[i] for i, _ in ring]))
        reach = min(25, max(4, self.mesh.span*self.scale*0.036))
        base = QColor("#080C0E" if dark else "#26363D")
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for pixel, alpha, dx, dy in ((reach, 0.16, reach*0.53, reach*0.38),
                                     (reach*0.34, 0.25, reach*0.11, reach*0.12)):
            w = max(2, ceil(rect.width()/pixel))
            h = max(2, ceil(rect.height()/pixel))
            mask = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
            mask.fill(0)
            with QPainter(mask) as p:
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.scale(w/rect.width(), h/rect.height())
                p.translate(dx, dy)
                p.fillPath(floor, base)
            painter.setOpacity(alpha * min(1, self.eye[2]*4))
            painter.drawImage(rect, mask)
        painter.restore()

    def _paint_scene(self, painter, rect, mode, selection, hover, dark, fast):
        self.backdrop(painter, rect, dark)
        if mode != "wire" and not fast:
            self.shadow(painter, rect, dark)
        self.model(painter, mode, selection, hover, dark, fast)

    def scene(self, painter, rect, mode, selection, hover, dark, fast):
        # Keep at most one full-resolution resting view (8 MiB maximum).
        # Input, dimensions and the orientation triad always use live geometry.
        ratio = painter.device().devicePixelRatioF()
        size = rect.size().toSize() * ratio
        if fast or self.mesh is None or size.width()*size.height() > 2_097_152:
            self._paint_scene(painter, rect, mode, selection, hover, dark, fast)
            return
        appearance = (size, ratio, mode, frozenset(selection), hover, dark)
        # Paint once directly. Only a second, identical repaint earns a
        # cache allocation, so a single hover or camera change stays cheap.
        if self._appearance != appearance:
            self._surface = None
            self._appearance = appearance
            self._paint_scene(painter, rect, mode, selection, hover, dark, fast)
            return
        if self._surface is None:
            image = QImage(size, QImage.Format.Format_RGB32)
            if image.isNull():
                self._paint_scene(painter, rect, mode, selection, hover, dark, fast)
                return
            image.setDevicePixelRatio(ratio)
            with QPainter(image) as canvas:
                self._paint_scene(canvas, rect, mode, selection, hover, dark, fast)
            self._surface = image
        painter.drawImage(0, 0, self._surface)

    def triad(self, painter, rect, dark):
        if rect.width() < 180 or rect.height() < 210:
            return
        center = QPointF(57, rect.height()-91)
        colors = ("#FA8C62", "#7BCEAA", "#7BAEEC") if dark else ("#B45230", "#23815E", "#396DAA")
        painter.save()
        glyphs = (
            ((-3,-4,3,4), (-3,4,3,-4)),
            ((-3,-4,0,0), (3,-4,0,0), (0,0,0,4)),
            ((-3,-4,3,-4), (3,-4,-3,4), (-3,4,3,4)),
        )
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for axis in sorted(range(3), key=self.eye.__getitem__):
            v = QPointF(self.right[axis], self.down[axis])
            if v.manhattanLength() < 0.26:
                continue
            tip = center + v*27
            label = tip + v*(10 / hypot(v.x(), v.y()))
            ink = QColor(colors[axis])
            painter.setPen(_stroke(ink, 1.8))
            painter.drawLine(center, tip)
            painter.setBrush(ink)
            painter.drawEllipse(tip, 1.4, 1.4)
            painter.setPen(_stroke(ink, 1.4))
            for x0, y0, x1, y1 in glyphs[axis]:
                painter.drawLine(label+QPointF(x0, y0), label+QPointF(x1, y1))
        painter.setPen(QPen(QColor("#B9C5C9" if dark else "#52636C"), 1.6))
        painter.setBrush(QColor("#22282B" if dark else "#FCFCF9"))
        painter.drawEllipse(center, 2.8, 2.8)
        painter.restore()


class Viewport(QWidget):
    """Interactive CAD canvas. All public coordinates and picks use Qt DIPs."""

    dimensionPicked = Signal(str)
    faceSelected = Signal(int)
    viewChanged = Signal(str)
    zoomChanged = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self._mesh = self._frame = None
        self._dark = False
        self._dimensions = False
        self.dimension_regions = {}
        self._dim_hover = ""
        self._mode = "edges"
        self._selection = set()
        self._rim_marks = ()
        self._hover = -1
        self._press = None
        self._dragging = False
        self._view = "iso"
        self._angles = _ANGLES[self._view]
        self._reference = self._angles
        self._zoom = 1.0
        self._pan = QPointF()
        self.set_language("en")

    def set_mesh(self, mesh: dict | None, reset: bool = True):
        self._mesh = _Mesh(mesh) if mesh and mesh.get("triangles") else None
        self._rim_marks = ()
        self._selection.clear()
        self._end_drag()
        if reset:
            self.set_view("iso")
        else:
            self._invalidate()

    def set_view(self, name: str):
        if name != "fit":
            if name not in _ANGLES:
                raise ValueError("Unknown view")
            self._view = name
            self._angles = _ANGLES[name]
        self._reference = self._angles
        self._zoom = 1.0
        self._pan = QPointF()
        self._invalidate()
        self.viewChanged.emit(self._view)
        self.zoomChanged.emit(self._zoom)

    def set_mode(self, name: str):
        if name not in ("solid", "edges", "wire"):
            raise ValueError("Unknown display mode")
        self._mode = name
        self.update()

    def set_dimensions(self, enabled: bool):
        self._dimensions = enabled
        self.dimension_regions.clear()
        self._dim_hover = ""
        self._invalidate()

    def camera_state(self):
        return self._view, self._reference, self._angles, self._zoom, QPointF(self._pan)

    def restore_camera(self, state):
        self._view, self._reference, self._angles, self._zoom, self._pan = state
        self._invalidate()
        self.viewChanged.emit(self._view)
        self.zoomChanged.emit(self._zoom)

    def set_dark(self, dark: bool):
        self._dark = dark
        self.update()

    def set_language(self, lang: str):
        self.setAccessibleName("三维视图" if lang == "zh" else "3D view")
        self.setAccessibleDescription(
            "左键选择或拖动旋转，右键拖动平移，滚轮缩放，双击适合窗口。"
            if lang == "zh" else
            "Click to select, drag to orbit, right-drag to pan, wheel to zoom, double-click to fit."
        )

    def select_face(self, face_id: int):
        self._rim_marks = ()
        self._selection = {face_id} if self._mesh and 0 <= face_id < len(self._mesh.faces) else set()
        self.update()

    def select_op(self, op_id: str):
        self.select_ops({op_id} if op_id else set())

    def select_ops(self, ids):
        self._rim_marks = ()
        self._selection.clear()
        if self._mesh and ids:
            for index, face in enumerate(self._mesh.faces):
                if face.get("op") in ids or ids.intersection(face.get("ops", ())):
                    self._selection.add(index)
        self.update()

    def mark_rims(self, rims):
        """Pin diagnostics to trusted bore mouths even when the wall is edge-on."""
        self.select_ops(set(rims))
        self._rim_marks = tuple(((*item["xy_mm"], item["depth_mm"]), item["diameter_mm"]/2)
                                for item in rims.values())

    def _paint_marks(self, painter, frame):
        # Screen-space annotations only. Never change depth, mesh or pick targets.
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(Qt.NoBrush)
        for point, radius in self._rim_marks:
            center = frame.project(point)
            size = max(10.0, min(22.0, frame.scale * radius + 5))
            for color, width in (("#FFFFFF", 4.5), ("#D33812", 2.5)):
                painter.setPen(_stroke(QColor(color), width))
                painter.drawEllipse(center, size, size)
                for direction in (QPointF(1, 0), QPointF(-1, 0), QPointF(0, 1), QPointF(0, -1)):
                    painter.drawLine(center + direction * size, center + direction * (size + 3))
        painter.restore()

    def _invalidate(self, pan_only=False):
        if pan_only and self._frame is not None:
            self._frame.pan_to(self._center() + self._pan)
        else:
            self._frame = None
        self.dimension_regions.clear()
        self._dim_hover = ""
        self._hover = -1
        self.update()

    def _center(self):
        return QPointF(self.width()/2, self.height()/2 + 2)

    def _camera(self):
        if self._frame is None:
            scale = 4
            if self._mesh:
                # Preserve the fitted scale during orbit and resize. The
                # overlay margins reserve 52 px above and 48 px below.
                x, y, _ = _basis(*self._reference)
                size = _minus(self._mesh.high, self._mesh.low)
                w = sum(abs(a*b) for a, b in zip(size, x))
                h = sum(abs(a*b) for a, b in zip(size, y))
                margin = 85 if self._dimensions else 40
                scale = min(max(32, self.width()-margin)*0.88/max(w, _EPS),
                            max(32, self.height()-100)*0.83/max(h, _EPS))
            self._frame = _Frame(self._mesh, _basis(*self._angles), scale*self._zoom,
                                 self._center() + self._pan)
        return self._frame

    def resizeEvent(self, event):
        self._invalidate()
        super().resizeEvent(event)

    def paintEvent(self, event):
        frame = self._camera()
        rect = QRectF(self.rect())
        with QPainter(self) as painter:
            frame.scene(painter, rect, self._mode, self._selection, self._hover, self._dark, self._dragging)
            if self._rim_marks:
                self._paint_marks(painter, frame)
            frame.triad(painter, rect, self._dark)
            if self._dimensions and not self._dragging:
                self.dimension_regions = paint_dimensions(painter, frame, rect, self._dark, self._dim_hover)

    def _pick(self, face):
        self.select_face(face)
        self.faceSelected.emit(face)

    def _orbit(self, yaw, pitch):
        self._angles = yaw % 360, max(-90, min(90, pitch))
        self._view = "custom"
        self._invalidate()
        self.viewChanged.emit("custom")

    def _magnify(self, factor, anchor):
        scale = min(24, max(0.12, self._zoom*factor))
        offset = anchor - self._center()
        self._pan = offset + (self._pan-offset) * (scale/self._zoom)
        self._zoom = scale
        self._invalidate()
        self.zoomChanged.emit(scale)

    def wheelEvent(self, event):
        delta = event.angleDelta().y() / 120 or event.pixelDelta().y() / 90
        self._magnify(1.18 ** min(10, max(-10, delta)), event.position())
        event.accept()

    def mousePressEvent(self, event):
        if event.button() not in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton,
                                  Qt.MouseButton.RightButton):
            return super().mousePressEvent(event)
        self._press = event.position()
        self._start_pan = self._pan
        self._start_angles = self._angles
        self._panning = (event.button() != Qt.MouseButton.LeftButton
                         or bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
        self._dragging = False
        event.accept()

    def mouseMoveEvent(self, event):
        point = event.position()
        if self._press is None:
            dimension = next((k for k, r in self.dimension_regions.items() if r.contains(point)), "")
            if dimension != self._dim_hover:
                self._dim_hover = dimension
                self.setCursor(Qt.PointingHandCursor) if dimension else self.unsetCursor()
                self.update()
            face = -1 if dimension else self._camera().pick(point)
            if face != self._hover:
                self._hover = face
                self.update()
            return
        delta = point - self._press
        if not self._dragging and delta.manhattanLength() < 4:
            return
        self._dragging = True
        if self._panning:
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self._pan = self._start_pan + delta
            self._invalidate(pan_only=True)
        else:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            a, b = self._start_angles
            self._orbit(a + delta.x()*0.42, b + delta.y()*0.42)
        event.accept()

    def _end_drag(self):
        if self._dragging and self._panning:
            # Reproject once at rest to remove any accumulated roundoff.
            self._frame = None
        self._press = None
        self._dragging = False
        self.unsetCursor()
        self.update()

    def mouseReleaseEvent(self, event):
        if self._press is not None and not self._dragging and not self._panning:
            dim = next((k for k, r in self.dimension_regions.items() if r.contains(event.position())), "")
            if dim:
                self.dimensionPicked.emit(dim)
            else:
                self._pick(self._camera().pick(event.position()))
        self._end_drag()
        event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._end_drag()
            self.set_view("fit")
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def leaveEvent(self, event):
        self._hover = -1
        self._dim_hover = ""
        self.update()
        super().leaveEvent(event)

    def keyPressEvent(self, event):
        key = event.key()
        a, b = self._angles
        turns = {Qt.Key.Key_Left: (-10, 0), Qt.Key.Key_Right: (10, 0),
                 Qt.Key.Key_Up: (0, 10), Qt.Key.Key_Down: (0, -10)}
        if event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
            return super().keyPressEvent(event)
        if key in turns:
            dx, dy = turns[key]
            self._orbit(a+dx, b+dy)
        elif key in (Qt.Key.Key_F, Qt.Key.Key_I):
            self.set_view("fit" if key == Qt.Key.Key_F else "iso")
        elif key in (Qt.Key.Key_Equal, Qt.Key.Key_Plus, Qt.Key.Key_Minus):
            self._magnify(1/1.18 if key == Qt.Key.Key_Minus else 1.18, self._center())
        elif key == Qt.Key.Key_Escape:
            self._end_drag()
            self._pick(-1)
        else:
            return super().keyPressEvent(event)
        event.accept()
