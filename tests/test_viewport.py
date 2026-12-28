"""Exercise the native CAD canvas without a display, CAD imports or a GPU."""

import unittest
from math import cos, sin, tau

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from forge.viewport import Viewport


def _cube():
    # Outward winding. Face IDs 0..5 correspond to -Z,+Z,-Y,+X,+Y,-X.
    sides = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
    return {
        "vertices": [[x, y, z] for z in (0, 10)
                     for x, y in ((0, 0), (10, 0), (10, 10), (0, 10))],
        "faces": [{"type": "plane", "op": str(i), "ops": [str(i), "body"]} for i in range(6)],
        "triangles": [tri for f, (a, b, c, d) in enumerate(sides)
                      for tri in ([a, b, c, f], [a, c, d, f])],
    }


def _aperture():
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    triangles = []
    for a in range(4):
        b = (a+1) % 4
        triangles.extend(([a, b, b+4, 0], [a, b+4, a+4, 0]))
    return {
        "vertices": [[x*s, y*s, z] for s, z in ((10, 5), (4, 5), (2, 0))
                     for x, y in corners],
        "triangles": triangles + [[8, 9, 10, 1], [8, 10, 11, 1]],
        "faces": [{"type": "plane"}, {"type": "plane"}],
    }


def _tube():
    """Coaxial bore and boss with outward-wound end rings."""
    n = 24
    vertices = [[r*cos(tau*i/n), r*sin(tau*i/n), z]
                for r in (5, 2) for z in (0, 6) for i in range(n)]
    triangles = []
    for i in range(n):
        j = (i+1) % n
        for a, b, c, d, face in (
            (i, j, n+j, n+i, 0),
            (2*n+i, 3*n+i, 3*n+j, 2*n+j, 1),
            (n+i, n+j, 3*n+j, 3*n+i, 2),
            (i, 2*n+i, 2*n+j, j, 3),
        ):
            triangles.extend(([a, b, c, face], [a, c, d, face]))
    return {
        "vertices": vertices, "triangles": triangles,
        "faces": [{"type": "cylinder", "axis": [0, 0, 1], "origin": [0, 0, 0],
                   "inward": i == 1, "radius": r} for i, r in enumerate((5, 2))]
                 + [{"type": "plane"}, {"type": "plane"}],
    }


class ViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["forge-test", "-platform", "offscreen"])

    def setUp(self):
        self.canvas = Viewport()
        self.canvas.resize(480, 420)
        self.canvas.set_mesh(_cube())
        self.canvas.show()
        self.app.processEvents()
        self.addCleanup(self.canvas.close)
        self.center = QPoint(240, 212)
        self.picks = []
        self.canvas.faceSelected.connect(self.picks.append)

    def click(self, point):
        QTest.mouseClick(self.canvas, Qt.MouseButton.LeftButton, pos=point)
        return self.picks[-1]

    def test_visible_face_and_clear(self):
        for view, face in (("top", 1), ("front", 2), ("right", 3)):
            with self.subTest(view=view):
                self.canvas.set_view(view)
                self.assertEqual(self.click(self.center), face)
        self.assertEqual(self.click(QPoint(8, 8)), -1)
        self.canvas.select_op("body")
        self.assertEqual(self.canvas._selection, set(range(6)))
        self.canvas.select_op("3")
        self.assertEqual(self.canvas._selection, {3})
        QTest.keyClick(self.canvas, Qt.Key.Key_Escape)
        self.assertEqual(self.canvas._selection, set())

    def test_aperture_reveals_far_face_and_background(self):
        self.canvas.set_mesh(_aperture())
        self.canvas.set_view("top")
        for mode in ("solid", "edges", "wire"):
            self.canvas.set_mode(mode)
            self.assertEqual(self.click(self.center), 1)
            self.assertEqual(self.click(self.center + QPoint(40, 0)), -1)
            self.assertEqual(self.click(self.center + QPoint(90, 0)), 0)

    def test_depth_order_changes_inside_a_projected_triangle(self):
        # Two crossing surfaces, with the same screen centroid. Neither
        # storage order nor sorting entire triangles by center can work.
        mesh = {
            "vertices": [[x, y, z] for slope in (0, 1)
                         for x, y, z in ((-8, -8, -slope*8), (8, -8, slope*8), (0, 8, 0))],
            "triangles": [[0, 1, 2, 0], [3, 4, 5, 1]],
            "faces": [{"type": "plane"}, {"type": "plane"}],
        }
        for triangles in (mesh["triangles"], mesh["triangles"][::-1]):
            self.canvas.set_mesh(dict(mesh, triangles=triangles))
            self.canvas.set_view("top")
            self.assertEqual(self.click(self.center + QPoint(-21, 21)), 0)
            self.assertEqual(self.click(self.center + QPoint(21, 21)), 1)

    def test_concentric_cylinders_and_rim_occlusion(self):
        c = self.canvas
        c.set_mesh(_tube())
        c.set_view("top")
        self.assertEqual(self.click(self.center), -1)
        c.set_view("front")
        self.assertEqual(self.click(self.center), 0)
        c._orbit(0, 45)
        c.set_view("fit")
        frame = c._camera()
        # The upper bore wall is exposed. The lower point on the same
        # wall is behind the rim, projected onto the top annular face.
        self.assertEqual(self.click(frame.project((0, 2, 5)).toPoint()), 1)
        self.assertEqual(self.click(frame.project((0, 2, 1)).toPoint()), 2)
        self.assertEqual(self.click(frame.project((0, -5, 3)).toPoint()), 0)
        for mode in ("solid", "edges", "wire"):
            c.set_mode(mode)
            self.assertFalse(c.grab().isNull())

    def test_orbit_pan_zoom_and_fit(self):
        c = self.canvas
        views, zooms = [], []
        c.viewChanged.connect(views.append)
        c.zoomChanged.connect(zooms.append)
        for button in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            end = self.center + QPoint(51, 19)
            QTest.mousePress(c, button, pos=self.center)
            QTest.mouseMove(c, end)
            QTest.mouseRelease(c, button, pos=end)
        self.assertIn("custom", views)
        self.assertEqual(c._pan, QPointF(51, 19))
        self.assertFalse(self.picks)
        point = QPointF(self.center + QPoint(23, 12))
        before = (point - c._camera().origin) / c._camera().scale
        wheel = QWheelEvent(point, c.mapToGlobal(point), QPoint(), QPoint(0, 120),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                            Qt.ScrollPhase.ScrollUpdate, False)
        self.app.sendEvent(c, wheel)
        self.assertGreater(zooms[-1], 1)
        after = (point - c._camera().origin) / c._camera().scale
        self.assertLess((before-after).manhattanLength(), 1e-8)
        anchored_pan = QPointF(c._pan)
        c.set_mesh(_cube(), reset=False)
        self.assertEqual(c._pan, anchored_pan)
        QTest.mouseDClick(c, Qt.MouseButton.LeftButton, pos=self.center)
        self.assertEqual(zooms[-1], 1)
        self.assertEqual(c._pan, QPointF())
        self.assertEqual(views[-1], "custom")
        QTest.keyClick(c, Qt.Key.Key_I)
        self.assertEqual(views[-1], "iso")

    def test_native_raster_modes_themes_and_selection(self):
        c = self.canvas
        c.set_view("front")
        c.set_language("zh")
        self.assertIn("三维", c.accessibleName())
        c.set_language("en")
        for dark in (False, True):
            c.set_dark(dark)
            for mode in ("solid", "edges", "wire"):
                with self.subTest(dark=dark, mode=mode):
                    c.set_mode(mode)
                    c.select_face(-1)
                    image = c.grab().toImage()
                    ratio = image.devicePixelRatio()
                    sample = self.center * ratio
                    base = image.pixelColor(sample)
                    self.assertEqual(image.pixelColor(2, 2).lightness() < 128, dark)
                    c.select_face(2)
                    selected = c.grab().toImage().pixelColor(sample)
                    self.assertNotEqual(selected, base)
                    self.assertGreater(selected.red(), selected.blue())

    def test_resting_cache_preserves_pixels_and_live_dimensions(self):
        c = self.canvas
        c.set_mesh(_tube())
        c.set_view("interior")
        c.set_dimensions(True)
        for dark in (False, True):
            c.set_dark(dark)
            for mode in ("solid", "wire", "edges"):
                with self.subTest(mode=mode, dark=dark):
                    c.set_mode(mode)
                    c.select_face(2 if dark else -1)
                    first = c.grab().toImage()
                    labels = dict(c.dimension_regions)
                    self.assertTrue(labels)
                    self.assertEqual(first, c.grab().toImage())
                    self.assertIsNotNone(c._camera()._surface)
                    self.assertEqual(first, c.grab().toImage())
                    self.assertEqual(labels, c.dimension_regions)
        picked = []
        c.dimensionPicked.connect(picked.append)
        key, region = next(iter(labels.items()))
        QTest.mouseClick(c, Qt.LeftButton, pos=region.center().toPoint())
        self.assertEqual(picked, [key])
        c.set_dimensions(False)
        c.grab()
        self.assertFalse(c.dimension_regions)

    def test_pan_translates_paths_then_reprojects_exact_camera(self):
        c = self.canvas
        c.set_mesh(_tube())
        c.set_view("interior")
        saved = c.camera_state()
        initial = c.grab().toImage()
        points = [QPointF(x, y) for x in range(7, 480, 13) for y in range(2, 420, 11)]
        expected = [c._camera().pick(p) for p in points]
        QTest.mousePress(c, Qt.RightButton, pos=self.center)
        for delta in (QPoint(20, 14), QPoint(-12, 24), QPoint(66, -18)):
            QTest.mouseMove(c, self.center + delta)
            self.assertEqual([c._camera().pick(p+delta) for p in points], expected)
        QTest.mouseRelease(c, Qt.RightButton, pos=self.center+delta)
        self.assertEqual([c._camera().pick(p+delta) for p in points], expected)
        c.restore_camera(saved)
        self.assertEqual(c.camera_state(), saved)
        self.assertEqual(initial, c.grab().toImage())

    def test_large_logical_area_skips_raster_cache(self):
        frame = self.canvas._camera()
        target = QImage(64, 64, QImage.Format_RGB32)
        with QPainter(target) as painter:
            for _ in range(2):
                frame.scene(painter, QRectF(0, 0, 2050, 1024), "edges", set(), -1, False, False)
        self.assertIsNone(frame._surface)

    def test_empty_mesh_resize_and_invalid_commands(self):
        c = self.canvas
        c.set_mesh(None)
        c.resize(100, 80)
        self.assertFalse(c.grab().isNull())
        self.assertEqual(self.click(QPoint(39, 40)), -1)
        with self.assertRaises(ValueError):
            c.set_view("sideways")
        with self.assertRaises(ValueError):
            c.set_mode("missing")
        c.select_face(123)
        self.assertEqual(c._selection, set())


if __name__ == "__main__":
    unittest.main()
