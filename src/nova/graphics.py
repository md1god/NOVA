"""Deterministic graphics abstraction and software rendering backends.

This module provides a small, backend-independent scene description (canvas,
colors, and draw commands) plus concrete rendering backends. It is a library
layer: pure data in, rendered output out, no device/OS/window dependency.

The abstraction is intentionally minimal (U10-1): it proves a stable scene model
can be rendered by more than one backend without changing the scene.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, Sequence

from .errors import ErrorCategory, ErrorCode, NovaError

GRAPHICS_FORMAT = "nova.graphics.scene/0.1"


def _err(message: str, *, code: str = ErrorCode.INVALID_INPUT) -> NovaError:
    return NovaError(message, code=code, category=ErrorCategory.VALIDATION)


def _check_int(name: str, value: Any, *, minimum: int | None = None, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _err(f"{name} must be an int")
    if minimum is not None and value < minimum:
        raise _err(f"{name} must be >= {minimum}")
    if maximum is not None and value > maximum:
        raise _err(f"{name} must be <= {maximum}")
    return value


def _check_color_component(name: str, value: Any) -> int:
    return _check_int(name, value, minimum=0, maximum=255)


@dataclass(frozen=True)
class Color:
    r: int
    g: int
    b: int
    a: int = 255

    def __post_init__(self) -> None:
        _check_color_component("color.r", self.r)
        _check_color_component("color.g", self.g)
        _check_color_component("color.b", self.b)
        _check_color_component("color.a", self.a)

    def to_dict(self) -> dict[str, int]:
        return {"r": self.r, "g": self.g, "b": self.b, "a": self.a}

    @staticmethod
    def from_dict(data: Any) -> "Color":
        if not isinstance(data, dict):
            raise _err("color must be an object")
        allowed = {"r", "g", "b", "a"}
        extra = set(data) - allowed
        if extra:
            raise _err(f"color has unknown field(s): {sorted(extra)!r}")
        for k in ("r", "g", "b"):
            if k not in data:
                raise _err(f"color missing {k!r}")
        return Color(r=data["r"], g=data["g"], b=data["b"], a=data.get("a", 255))

    def rgb_tuple(self) -> tuple[int, int, int]:
        return (self.r, self.g, self.b)

    def rgba_tuple(self) -> tuple[int, int, int, int]:
        return (self.r, self.g, self.b, self.a)


def _color_arg(value: Any, name: str) -> Color:
    if isinstance(value, Color):
        return value
    if isinstance(value, dict):
        try:
            return Color.from_dict(value)
        except NovaError as e:
            raise _err(f"{name}: {e.message}") from e
    raise _err(f"{name} must be a Color or color object")


@dataclass(frozen=True)
class Canvas:
    width: int
    height: int
    background: Color = Color(255, 255, 255, 255)

    def __post_init__(self) -> None:
        _check_int("canvas.width", self.width, minimum=1, maximum=4096)
        _check_int("canvas.height", self.height, minimum=1, maximum=4096)
        _color_arg(self.background, "canvas.background")

    def to_dict(self) -> dict[str, Any]:
        return {
            "width": self.width,
            "height": self.height,
            "background": self.background.to_dict(),
        }

    @staticmethod
    def from_dict(data: Any) -> "Canvas":
        if not isinstance(data, dict):
            raise _err("canvas must be an object")
        allowed = {"width", "height", "background"}
        extra = set(data) - allowed
        if extra:
            raise _err(f"canvas has unknown field(s): {sorted(extra)!r}")
        for k in ("width", "height"):
            if k not in data:
                raise _err(f"canvas missing {k!r}")
        bg = Color.from_dict(data["background"]) if "background" in data else Color(255, 255, 255, 255)
        return Canvas(width=data["width"], height=data["height"], background=bg)


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int
    fill: Color = Color(0, 0, 0, 255)
    stroke: Color | None = None
    stroke_width: int = 1

    def __post_init__(self) -> None:
        _check_int("rect.x", self.x)
        _check_int("rect.y", self.y)
        _check_int("rect.width", self.width, minimum=0)
        _check_int("rect.height", self.height, minimum=0)
        _color_arg(self.fill, "rect.fill")
        if self.stroke is not None:
            _color_arg(self.stroke, "rect.stroke")
        _check_int("rect.stroke_width", self.stroke_width, minimum=0, maximum=1024)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "kind": "rect",
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "fill": self.fill.to_dict(),
            "stroke_width": self.stroke_width,
        }
        if self.stroke is not None:
            d["stroke"] = self.stroke.to_dict()
        return d


@dataclass(frozen=True)
class Circle:
    cx: int
    cy: int
    radius: int
    fill: Color = Color(0, 0, 0, 255)
    stroke: Color | None = None
    stroke_width: int = 1

    def __post_init__(self) -> None:
        _check_int("circle.cx", self.cx)
        _check_int("circle.cy", self.cy)
        _check_int("circle.radius", self.radius, minimum=0)
        _color_arg(self.fill, "circle.fill")
        if self.stroke is not None:
            _color_arg(self.stroke, "circle.stroke")
        _check_int("circle.stroke_width", self.stroke_width, minimum=0, maximum=1024)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "kind": "circle",
            "cx": self.cx,
            "cy": self.cy,
            "radius": self.radius,
            "fill": self.fill.to_dict(),
            "stroke_width": self.stroke_width,
        }
        if self.stroke is not None:
            d["stroke"] = self.stroke.to_dict()
        return d


@dataclass(frozen=True)
class Line:
    x1: int
    y1: int
    x2: int
    y2: int
    stroke: Color = Color(0, 0, 0, 255)
    stroke_width: int = 1

    def __post_init__(self) -> None:
        for name, value in (("line.x1", self.x1), ("line.y1", self.y1), ("line.x2", self.x2), ("line.y2", self.y2)):
            _check_int(name, value)
        _color_arg(self.stroke, "line.stroke")
        _check_int("line.stroke_width", self.stroke_width, minimum=0, maximum=1024)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": "line",
            "x1": self.x1,
            "y1": self.y1,
            "x2": self.x2,
            "y2": self.y2,
            "stroke": self.stroke.to_dict(),
            "stroke_width": self.stroke_width,
        }


Shape = Rect | Circle | Line


def shape_from_dict(data: Any) -> Shape:
    if not isinstance(data, dict):
        raise _err("shape must be an object")
    kind = data.get("kind")
    if kind == "rect":
        allowed = {"kind", "x", "y", "width", "height", "fill", "stroke", "stroke_width"}
        extra = set(data) - allowed
        if extra:
            raise _err(f"rect has unknown field(s): {sorted(extra)!r}")
        for k in ("x", "y", "width", "height"):
            if k not in data:
                raise _err(f"rect missing {k!r}")
        return Rect(
            x=data["x"],
            y=data["y"],
            width=data["width"],
            height=data["height"],
            fill=Color.from_dict(data["fill"]) if "fill" in data else Color(0, 0, 0, 255),
            stroke=Color.from_dict(data["stroke"]) if "stroke" in data else None,
            stroke_width=data.get("stroke_width", 1),
        )
    if kind == "circle":
        allowed = {"kind", "cx", "cy", "radius", "fill", "stroke", "stroke_width"}
        extra = set(data) - allowed
        if extra:
            raise _err(f"circle has unknown field(s): {sorted(extra)!r}")
        for k in ("cx", "cy", "radius"):
            if k not in data:
                raise _err(f"circle missing {k!r}")
        return Circle(
            cx=data["cx"],
            cy=data["cy"],
            radius=data["radius"],
            fill=Color.from_dict(data["fill"]) if "fill" in data else Color(0, 0, 0, 255),
            stroke=Color.from_dict(data["stroke"]) if "stroke" in data else None,
            stroke_width=data.get("stroke_width", 1),
        )
    if kind == "line":
        allowed = {"kind", "x1", "y1", "x2", "y2", "stroke", "stroke_width"}
        extra = set(data) - allowed
        if extra:
            raise _err(f"line has unknown field(s): {sorted(extra)!r}")
        for k in ("x1", "y1", "x2", "y2"):
            if k not in data:
                raise _err(f"line missing {k!r}")
        return Line(
            x1=data["x1"],
            y1=data["y1"],
            x2=data["x2"],
            y2=data["y2"],
            stroke=Color.from_dict(data["stroke"]) if "stroke" in data else Color(0, 0, 0, 255),
            stroke_width=data.get("stroke_width", 1),
        )
    raise _err(f"unsupported shape kind: {kind!r}")


@dataclass(frozen=True)
class Scene:
    canvas: Canvas
    shapes: tuple[Shape, ...]

    def __init__(self, canvas: Canvas, shapes: Sequence[Shape] = ()):  # type: ignore[override]
        if not isinstance(canvas, Canvas):
            raise _err("scene.canvas must be a Canvas")
        normalized: list[Shape] = []
        for i, shape in enumerate(shapes):
            if not isinstance(shape, (Rect, Circle, Line)):
                raise _err(f"scene.shapes[{i}] must be a Rect, Circle, or Line")
            normalized.append(shape)
        object.__setattr__(self, "canvas", canvas)
        object.__setattr__(self, "shapes", tuple(normalized))

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": GRAPHICS_FORMAT,
            "canvas": self.canvas.to_dict(),
            "shapes": [s.to_dict() for s in self.shapes],
        }

    @staticmethod
    def from_dict(data: Any) -> "Scene":
        if not isinstance(data, dict):
            raise _err("scene must be an object")
        allowed = {"format", "canvas", "shapes"}
        extra = set(data) - allowed
        if extra:
            raise _err(f"scene has unknown field(s): {sorted(extra)!r}")
        fmt = data.get("format", GRAPHICS_FORMAT)
        if fmt != GRAPHICS_FORMAT:
            raise _err(f"unsupported scene format: {fmt!r}")
        if "canvas" not in data:
            raise _err("scene missing 'canvas'")
        shapes_data = data.get("shapes", [])
        if not isinstance(shapes_data, list):
            raise _err("scene.shapes must be a list")
        shapes = [shape_from_dict(s) for s in shapes_data]
        return Scene(canvas=Canvas.from_dict(data["canvas"]), shapes=shapes)


@dataclass(frozen=True)
class RenderResult:
    backend: str
    content_type: str
    data: str

    def to_dict(self) -> dict[str, str]:
        return {"backend": self.backend, "content_type": self.content_type, "data": self.data}


class RenderBackend(Protocol):
    name: str

    def render(self, scene: Scene) -> RenderResult:
        ...


def _svg_color(color: Color) -> str:
    if color.a == 255:
        return f"rgb({color.r},{color.g},{color.b})"
    alpha = round(color.a / 255, 6)
    # normalize formatting (drop trailing zeros cleanly)
    alpha_str = format(alpha, ".6f").rstrip("0").rstrip(".")
    return f"rgba({color.r},{color.g},{color.b},{alpha_str})"


class SvgBackend:
    """Render a scene to deterministic SVG markup."""

    name = "svg"

    def render(self, scene: Scene) -> RenderResult:
        if not isinstance(scene, Scene):
            raise _err("scene must be a Scene")
        c = scene.canvas
        lines: list[str] = []
        lines.append('<?xml version="1.0" encoding="UTF-8"?>')
        lines.append(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{c.width}" height="{c.height}" '
            f'viewBox="0 0 {c.width} {c.height}" shape-rendering="crispEdges">'
        )
        lines.append(
            f'  <rect x="0" y="0" width="{c.width}" height="{c.height}" fill="{_svg_color(c.background)}" />'
        )
        for shape in scene.shapes:
            if isinstance(shape, Rect):
                attrs = (
                    f'x="{shape.x}" y="{shape.y}" width="{shape.width}" height="{shape.height}" '
                    f'fill="{_svg_color(shape.fill)}"'
                )
                if shape.stroke is not None and shape.stroke_width > 0:
                    attrs += f' stroke="{_svg_color(shape.stroke)}" stroke-width="{shape.stroke_width}"'
                lines.append(f"  <rect {attrs} />")
            elif isinstance(shape, Circle):
                attrs = f'cx="{shape.cx}" cy="{shape.cy}" r="{shape.radius}" fill="{_svg_color(shape.fill)}"'
                if shape.stroke is not None and shape.stroke_width > 0:
                    attrs += f' stroke="{_svg_color(shape.stroke)}" stroke-width="{shape.stroke_width}"'
                lines.append(f"  <circle {attrs} />")
            elif isinstance(shape, Line):
                attrs = (
                    f'x1="{shape.x1}" y1="{shape.y1}" x2="{shape.x2}" y2="{shape.y2}" '
                    f'stroke="{_svg_color(shape.stroke)}" stroke-width="{shape.stroke_width}" '
                    f'stroke-linecap="square"'
                )
                lines.append(f"  <line {attrs} />")
            else:  # pragma: no cover - Scene validates shape types
                raise _err(f"unsupported shape type: {type(shape).__name__}")
        lines.append("</svg>")
        return RenderResult(backend=self.name, content_type="image/svg+xml", data="\n".join(lines) + "\n")


def _blend(dst: list[int], idx: int, color: Color) -> None:
    # Alpha blend color over dst pixel (RGB buffer).
    if color.a <= 0:
        return
    if color.a >= 255:
        dst[idx] = color.r
        dst[idx + 1] = color.g
        dst[idx + 2] = color.b
        return
    a = color.a / 255.0
    inv = 1.0 - a
    dst[idx] = int(round(color.r * a + dst[idx] * inv))
    dst[idx + 1] = int(round(color.g * a + dst[idx + 1] * inv))
    dst[idx + 2] = int(round(color.b * a + dst[idx + 2] * inv))


def _set_pixel(buf: list[int], width: int, height: int, x: int, y: int, color: Color) -> None:
    if x < 0 or y < 0 or x >= width or y >= height:
        return
    _blend(buf, (y * width + x) * 3, color)


def _draw_line(buf: list[int], width: int, height: int, x1: int, y1: int, x2: int, y2: int, color: Color) -> None:
    # Bresenham's line algorithm (deterministic integer rasterization).
    dx = abs(x2 - x1)
    dy = -abs(y2 - y1)
    sx = 1 if x1 < x2 else -1
    sy = 1 if y1 < y2 else -1
    err = dx + dy
    x, y = x1, y1
    while True:
        _set_pixel(buf, width, height, x, y, color)
        if x == x2 and y == y2:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x += sx
        if e2 <= dx:
            err += dx
            y += sy


def _draw_rect(buf: list[int], width: int, height: int, rect: Rect) -> None:
    if rect.width <= 0 or rect.height <= 0:
        return
    x0, y0 = rect.x, rect.y
    x1, y1 = rect.x + rect.width - 1, rect.y + rect.height - 1
    # fill
    for yy in range(max(0, y0), min(height, y1 + 1)):
        for xx in range(max(0, x0), min(width, x1 + 1)):
            _set_pixel(buf, width, height, xx, yy, rect.fill)
    # stroke (outline) - drawn after fill
    if rect.stroke is not None and rect.stroke_width > 0:
        sw = rect.stroke_width
        for t in range(sw):
            # top and bottom
            for xx in range(x0, x1 + 1):
                _set_pixel(buf, width, height, xx, y0 + t, rect.stroke)
                _set_pixel(buf, width, height, xx, y1 - t, rect.stroke)
            # left and right
            for yy in range(y0, y1 + 1):
                _set_pixel(buf, width, height, x0 + t, yy, rect.stroke)
                _set_pixel(buf, width, height, x1 - t, yy, rect.stroke)


def _draw_circle(buf: list[int], width: int, height: int, circle: Circle) -> None:
    cx, cy, r = circle.cx, circle.cy, circle.radius
    if r < 0:
        return
    # Filled circle using horizontal spans (deterministic).
    x = 0
    y = r
    d = 1 - r
    def span(yy: int, x0: int, x1: int, color: Color) -> None:
        if yy < 0 or yy >= height:
            return
        for xx in range(max(0, x0), min(width - 1, x1) + 1):
            _set_pixel(buf, width, height, xx, yy, color)

    def fill_spans(xv: int, yv: int) -> None:
        span(cy + yv, cx - xv, cx + xv, circle.fill)
        span(cy - yv, cx - xv, cx + xv, circle.fill)
        span(cy + xv, cx - yv, cx + yv, circle.fill)
        span(cy - xv, cx - yv, cx + yv, circle.fill)

    fill_spans(x, y)
    while x < y:
        if d < 0:
            d += 2 * x + 3
        else:
            d += 2 * (x - y) + 5
            y -= 1
        x += 1
        fill_spans(x, y)

    # Stroke outline using midpoint circle points.
    if circle.stroke is not None and circle.stroke_width > 0:
        # Simple outline: draw 8-way symmetric points; thicken by drawing rings.
        for t in range(circle.stroke_width):
            rr = r + t
            if rr < 0:
                continue
            ox, oy, od = 0, rr, 1 - rr
            def plot8(xv: int, yv: int) -> None:
                for px, py in (
                    (cx + xv, cy + yv), (cx - xv, cy + yv), (cx + xv, cy - yv), (cx - xv, cy - yv),
                    (cx + yv, cy + xv), (cx - yv, cy + xv), (cx + yv, cy - xv), (cx - yv, cy - xv),
                ):
                    _set_pixel(buf, width, height, px, py, circle.stroke)  # type: ignore[arg-type]
            plot8(ox, oy)
            while ox < oy:
                if od < 0:
                    od += 2 * ox + 3
                else:
                    od += 2 * (ox - oy) + 5
                    oy -= 1
                ox += 1
                plot8(ox, oy)


class PpmBackend:
    """Render a scene to a deterministic ASCII PPM (P3) raster image.

    This is a real software renderer: it rasterizes shapes into a pixel buffer
    (RGB) and encodes the buffer as a PPM. It supports the same scene model as
    other backends. Alpha is composited over the canvas/background.
    """

    name = "ppm"

    def render(self, scene: Scene) -> RenderResult:
        if not isinstance(scene, Scene):
            raise _err("scene must be a Scene")
        w, h = scene.canvas.width, scene.canvas.height
        bg = scene.canvas.background
        # Flattened RGB buffer, row-major, top-to-bottom.
        buf: list[int] = [bg.r, bg.g, bg.b] * (w * h)
        # If background has alpha, composite over opaque white? No - background is
        # the canvas itself; we treat it as the starting color. For alpha < 255 we
        # composite over transparent-black-equivalent but that would be surprising.
        # Keep deterministic: if bg alpha < 255, blend against white (default canvas).
        if bg.a < 255:
            buf = [255, 255, 255] * (w * h)
            # blend bg over white
            for y in range(h):
                for x in range(w):
                    _set_pixel(buf, w, h, x, y, bg)

        for shape in scene.shapes:
            if isinstance(shape, Rect):
                _draw_rect(buf, w, h, shape)
            elif isinstance(shape, Circle):
                _draw_circle(buf, w, h, shape)
            elif isinstance(shape, Line):
                _draw_line(buf, w, h, shape.x1, shape.y1, shape.x2, shape.y2, shape.stroke)
                # stroke_width > 1: draw simple extra offsets for a visible thickness
                sw = shape.stroke_width
                if sw > 1:
                    # draw additional parallel lines (simple deterministic thickening)
                    dx = abs(shape.x2 - shape.x1)
                    dy = abs(shape.y2 - shape.y1)
                    for t in range(1, sw):
                        if dx >= dy:
                            _draw_line(buf, w, h, shape.x1, shape.y1 + t, shape.x2, shape.y2 + t, shape.stroke)
                            _draw_line(buf, w, h, shape.x1, shape.y1 - t, shape.x2, shape.y2 - t, shape.stroke)
                        else:
                            _draw_line(buf, w, h, shape.x1 + t, shape.y1, shape.x2 + t, shape.y2, shape.stroke)
                            _draw_line(buf, w, h, shape.x1 - t, shape.y1, shape.x2 - t, shape.y2, shape.stroke)
            else:  # pragma: no cover
                raise _err(f"unsupported shape type: {type(shape).__name__}")

        out = [f"P3\n{w} {h}\n255\n"]
        # rows of pixels
        for y in range(h):
            row: list[str] = []
            for x in range(w):
                i = (y * w + x) * 3
                row.append(f"{buf[i]} {buf[i+1]} {buf[i+2]}")
            out.append(" ".join(row))
            out.append("\n")
        return RenderResult(backend=self.name, content_type="image/x-portable-pixmap", data="".join(out))


class NullBackend:
    """Render a scene to a deterministic draw-command listing.

    Useful as a reference/debug backend and to prove the abstraction can be
    consumed without a pixel or vector encoder.
    """

    name = "null"

    def render(self, scene: Scene) -> RenderResult:
        if not isinstance(scene, Scene):
            raise _err("scene must be a Scene")
        lines = [f"canvas {scene.canvas.width}x{scene.canvas.height} bg={scene.canvas.background.to_dict()}"]
        for i, shape in enumerate(scene.shapes):
            lines.append(f"{i}:{shape.to_dict()}")
        return RenderResult(backend=self.name, content_type="text/plain", data="\n".join(lines) + "\n")


_BACKENDS: dict[str, type] = {
    "svg": SvgBackend,
    "ppm": PpmBackend,
    "null": NullBackend,
}


def list_backends() -> list[str]:
    return sorted(_BACKENDS.keys())


def get_backend(name: str) -> RenderBackend:
    if not isinstance(name, str) or not name:
        raise _err("backend name must be a non-empty string")
    cls = _BACKENDS.get(name)
    if cls is None:
        raise _err(f"unknown graphics backend: {name!r} (available: {list_backends()})")
    return cls()


def render(scene: Scene, backend: str = "svg") -> RenderResult:
    """Render a Scene with the named backend."""
    return get_backend(backend).render(scene)

