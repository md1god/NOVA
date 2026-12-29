import unittest

from nova.errors import NovaError
from nova.graphics import (
    GRAPHICS_FORMAT,
    Canvas,
    Circle,
    Color,
    Line,
    NullBackend,
    PpmBackend,
    Rect,
    Scene,
    SvgBackend,
    get_backend,
    list_backends,
    render,
    shape_from_dict,
)


class ColorAndCanvasTests(unittest.TestCase):
    def test_color_validation(self):
        self.assertEqual(Color(1, 2, 3).to_dict(), {"r": 1, "g": 2, "b": 3, "a": 255})
        self.assertEqual(Color(1, 2, 3, 4).rgba_tuple(), (1, 2, 3, 4))
        with self.assertRaisesRegex(NovaError, "color.r"):
            Color(-1, 0, 0)
        with self.assertRaisesRegex(NovaError, "color.a"):
            Color(0, 0, 0, 256)
        with self.assertRaisesRegex(NovaError, "color.g must be an int"):
            Color(0, True, 0)  # bool rejected

    def test_color_from_dict(self):
        self.assertEqual(Color.from_dict({"r": 10, "g": 20, "b": 30}), Color(10, 20, 30, 255))
        self.assertEqual(Color.from_dict({"r": 10, "g": 20, "b": 30, "a": 0}), Color(10, 20, 30, 0))
        with self.assertRaisesRegex(NovaError, "missing 'r'"):
            Color.from_dict({"g": 1, "b": 2})
        with self.assertRaisesRegex(NovaError, "unknown field"):
            Color.from_dict({"r": 1, "g": 2, "b": 3, "nope": 1})
        with self.assertRaisesRegex(NovaError, "color must be an object"):
            Color.from_dict([1, 2, 3])

    def test_canvas_validation_and_roundtrip(self):
        c = Canvas(100, 50, background=Color(1, 2, 3))
        self.assertEqual(Canvas.from_dict(c.to_dict()), c)
        with self.assertRaisesRegex(NovaError, "canvas.width"):
            Canvas(0, 10)
        with self.assertRaisesRegex(NovaError, "canvas.height"):
            Canvas(10, 5000)
        with self.assertRaisesRegex(NovaError, "canvas missing 'height'"):
            Canvas.from_dict({"width": 1})


class ShapeTests(unittest.TestCase):
    def test_shape_roundtrip(self):
        shapes = [
            Rect(1, 2, 3, 4, fill=Color(10, 20, 30), stroke=Color(1, 1, 1), stroke_width=2),
            Circle(5, 6, 7, fill=Color(9, 8, 7)),
            Line(0, 0, 9, 9, stroke=Color(255, 0, 0), stroke_width=3),
        ]
        for shape in shapes:
            self.assertEqual(shape_from_dict(shape.to_dict()), shape)

    def test_shape_validation(self):
        with self.assertRaisesRegex(NovaError, "unsupported shape kind"):
            shape_from_dict({"kind": "triangle"})
        with self.assertRaisesRegex(NovaError, "rect missing 'width'"):
            shape_from_dict({"kind": "rect", "x": 0, "y": 0, "height": 1})
        with self.assertRaisesRegex(NovaError, "rect.width must be >= 0"):
            Rect(0, 0, -1, 1)
        with self.assertRaisesRegex(NovaError, "circle.radius must be >= 0"):
            Circle(0, 0, -1)
        with self.assertRaisesRegex(NovaError, "line.stroke must be a Color"):
            Line(0, 0, 1, 1, stroke="red")  # type: ignore[arg-type]
        with self.assertRaisesRegex(NovaError, "rect has unknown field"):
            shape_from_dict({"kind": "rect", "x": 0, "y": 0, "width": 1, "height": 1, "z": 0})

    def test_scene_roundtrip_and_validation(self):
        scene = Scene(
            canvas=Canvas(20, 10, background=Color(255, 255, 255)),
            shapes=[Rect(1, 1, 5, 5, fill=Color(255, 0, 0)), Line(0, 0, 19, 9, stroke=Color(0, 0, 0))],
        )
        d = scene.to_dict()
        self.assertEqual(d["format"], GRAPHICS_FORMAT)
        self.assertEqual(Scene.from_dict(d), scene)

        with self.assertRaisesRegex(NovaError, "unsupported scene format"):
            Scene.from_dict({"format": "nope", "canvas": {"width": 1, "height": 1}, "shapes": []})
        with self.assertRaisesRegex(NovaError, "scene.canvas must be a Canvas"):
            Scene(canvas={"width": 1, "height": 1})  # type: ignore[arg-type]
        with self.assertRaisesRegex(NovaError, "scene.shapes\\[0\\]"):
            Scene(canvas=Canvas(1, 1), shapes=["nope"])  # type: ignore[list-item]


class BackendDispatchTests(unittest.TestCase):
    def test_list_and_get_backend(self):
        self.assertEqual(list_backends(), ["null", "ppm", "svg"])
        self.assertIsInstance(get_backend("svg"), SvgBackend)
        self.assertIsInstance(get_backend("ppm"), PpmBackend)
        self.assertIsInstance(get_backend("null"), NullBackend)
        with self.assertRaisesRegex(NovaError, "unknown graphics backend"):
            get_backend("opengl")
        with self.assertRaisesRegex(NovaError, "backend name must be a non-empty string"):
            get_backend("")

    def test_render_dispatch(self):
        scene = Scene(Canvas(2, 2), [])
        out = render(scene, backend="null")
        self.assertEqual(out.backend, "null")
        self.assertEqual(out.content_type, "text/plain")
        with self.assertRaisesRegex(NovaError, "scene must be a Scene"):
            render({"not": "a scene"}, backend="svg")  # type: ignore[arg-type]


class SvgBackendTests(unittest.TestCase):
    def test_svg_renders_deterministically(self):
        scene = Scene(
            canvas=Canvas(10, 6, background=Color(255, 255, 255)),
            shapes=[
                Rect(1, 1, 3, 2, fill=Color(255, 0, 0), stroke=Color(0, 0, 0), stroke_width=1),
                Circle(7, 3, 2, fill=Color(0, 0, 255)),
                Line(0, 5, 9, 5, stroke=Color(0, 128, 0), stroke_width=1),
            ],
        )
        a = SvgBackend().render(scene)
        b = SvgBackend().render(scene)
        self.assertEqual(a.data, b.data)
        self.assertEqual(a.content_type, "image/svg+xml")
        self.assertIn('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="6"', a.data)
        self.assertIn('<rect x="0" y="0" width="10" height="6" fill="rgb(255,255,255)" />', a.data)
        self.assertIn('<rect x="1" y="1" width="3" height="2" fill="rgb(255,0,0)" stroke="rgb(0,0,0)" stroke-width="1" />', a.data)
        self.assertIn('<circle cx="7" cy="3" r="2" fill="rgb(0,0,255)" />', a.data)
        self.assertIn('<line x1="0" y1="5" x2="9" y2="5" stroke="rgb(0,128,0)" stroke-width="1" stroke-linecap="square" />', a.data)
        self.assertTrue(a.data.endswith("</svg>\n"))

    def test_svg_alpha_color(self):
        scene = Scene(Canvas(1, 1), [Rect(0, 0, 1, 1, fill=Color(10, 20, 30, 128))])
        out = SvgBackend().render(scene).data
        self.assertIn('fill="rgba(10,20,30,0.501961)"', out)


class PpmBackendTests(unittest.TestCase):
    def _pixels(self, ppm: str) -> list[list[tuple[int, int, int]]]:
        lines = ppm.strip().splitlines()
        self.assertEqual(lines[0], "P3")
        w, h = map(int, lines[1].split())
        self.assertEqual(lines[2], "255")
        rows = []
        for y in range(h):
            nums = list(map(int, lines[3 + y].split()))
            self.assertEqual(len(nums), w * 3)
            rows.append([tuple(nums[i:i+3]) for i in range(0, len(nums), 3)])
        return rows

    def test_ppm_renders_background_and_rect(self):
        scene = Scene(
            canvas=Canvas(4, 3, background=Color(255, 255, 255)),
            shapes=[Rect(1, 1, 2, 1, fill=Color(255, 0, 0))],
        )
        out = PpmBackend().render(scene)
        self.assertEqual(out.content_type, "image/x-portable-pixmap")
        px = self._pixels(out.data)
        # row 0: all white
        self.assertEqual(px[0], [(255, 255, 255)] * 4)
        # row 1: white, red, red, white
        self.assertEqual(px[1], [(255, 255, 255), (255, 0, 0), (255, 0, 0), (255, 255, 255)])
        # row 2: all white
        self.assertEqual(px[2], [(255, 255, 255)] * 4)

    def test_ppm_line_rasterization(self):
        scene = Scene(Canvas(5, 1, background=Color(0, 0, 0)), [Line(0, 0, 4, 0, stroke=Color(0, 255, 0))])
        px = self._pixels(PpmBackend().render(scene).data)
        self.assertEqual(px[0], [(0, 255, 0)] * 5)

    def test_ppm_circle_rasterization(self):
        # radius 0 should draw a single point
        scene = Scene(Canvas(3, 3, background=Color(0, 0, 0)), [Circle(1, 1, 0, fill=Color(255, 255, 0))])
        px = self._pixels(PpmBackend().render(scene).data)
        self.assertEqual(px[1][1], (255, 255, 0))
        # corners remain background
        self.assertEqual(px[0][0], (0, 0, 0))
        self.assertEqual(px[2][2], (0, 0, 0))

    def test_ppm_alpha_blending(self):
        # semi-transparent red over white -> blended pink-ish
        scene = Scene(Canvas(1, 1, background=Color(255, 255, 255)), [Rect(0, 0, 1, 1, fill=Color(255, 0, 0, 128))])
        px = self._pixels(PpmBackend().render(scene).data)
        # 255*128/255 + 255*127/255 = 128 + 127 = 255 red, 0 + 127 = 127 green/blue
        self.assertEqual(px[0][0], (255, 127, 127))

    def test_ppm_deterministic(self):
        scene = Scene(Canvas(8, 8, background=Color(10, 10, 10)), [Circle(4, 4, 2, fill=Color(1, 2, 3))])
        self.assertEqual(PpmBackend().render(scene).data, PpmBackend().render(scene).data)


class NullBackendTests(unittest.TestCase):
    def test_null_backend_lists_commands(self):
        scene = Scene(Canvas(2, 2), [Line(0, 0, 1, 1, stroke=Color(1, 2, 3))])
        out = NullBackend().render(scene)
        self.assertEqual(out.backend, "null")
        self.assertIn("canvas 2x2", out.data)
        self.assertIn("'kind': 'line'", out.data)


class AbstractionTests(unittest.TestCase):
    def test_same_scene_renders_across_backends(self):
        # The core abstraction property: one scene, multiple backends.
        scene = Scene(
            canvas=Canvas(5, 5, background=Color(255, 255, 255)),
            shapes=[
                Rect(0, 0, 2, 2, fill=Color(0, 0, 0)),
                Circle(3, 3, 1, fill=Color(200, 100, 50)),
                Line(0, 4, 4, 0, stroke=Color(0, 0, 255)),
            ],
        )
        svg = render(scene, "svg")
        ppm = render(scene, "ppm")
        null = render(scene, "null")
        self.assertEqual(svg.backend, "svg")
        self.assertEqual(ppm.backend, "ppm")
        self.assertEqual(null.backend, "null")
        # All outputs are non-empty and contain evidence of the same scene.
        self.assertIn('width="5"', svg.data)
        self.assertIn("P3\n5 5\n255", ppm.data)
        self.assertIn("canvas 5x5", null.data)
        # Null backend exposes the canonical shape count/order.
        self.assertEqual(null.data.count("\n"), 1 + len(scene.shapes))  # canvas line + 3 shapes + trailing newline


if __name__ == "__main__":
    unittest.main()

