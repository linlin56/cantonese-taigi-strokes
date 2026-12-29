"""Reads the outlines of the characters in the official fonts."""

from functools import cache, lru_cache

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from shapely import affinity
from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry

from strokes_builder.geometry import Points, pieces, quadratic
from strokes_builder.sources import source_path

FRAME = 1024
# The fonts sit lower than Make Me a Hanzi in the same frame.
FONT_SHIFT = 105
CURVE_STEPS = 6

TW_KAI = "tw-kai"
FREE_HK_KAI = "free-hk-kai"
MEAT = "⺼"
_FILES = {
    TW_KAI: ("tw-kai.ttf", "tw-kai-ext-b.ttf", "tw-kai-plus.ttf"),
    FREE_HK_KAI: ("free-hk-kai.ttf",),
}


@cache
def _open_font(file_name: str) -> TTFont:
    return TTFont(source_path(file_name))


def _curve(start, arguments) -> Points:
    """A TrueType curve can hold several control points, with an implied point halfway between two of them."""
    controls, end = list(arguments[:-1]), arguments[-1]
    if end is None:
        end = tuple((controls[0][axis] + controls[-1][axis]) / 2 for axis in (0, 1))
    points: Points = []
    for index, control in enumerate(controls):
        is_last = index == len(controls) - 1
        stop = end if is_last else tuple((control[axis] + controls[index + 1][axis]) / 2 for axis in (0, 1))
        points.extend(quadratic(start, control, stop, CURVE_STEPS))
        start = stop
    return points


def _contours(font: TTFont, glyph_name: str) -> list[Points]:
    glyphs = font.getGlyphSet()
    pen = DecomposingRecordingPen(glyphs)
    glyphs[glyph_name].draw(pen)
    contours: list[Points] = []
    for operation, arguments in pen.value:
        if operation == "moveTo":
            contours.append([arguments[0]])
        elif operation == "lineTo":
            contours[-1].append(arguments[0])
        elif operation == "qCurveTo":
            contours[-1].extend(_curve(contours[-1][-1], arguments))
    return contours


@lru_cache(maxsize=64)
def glyph(font_name: str, character: str) -> BaseGeometry | None:
    """The shape of a character in Hanzi Writer's frame, or nothing when the font lacks it."""
    for file_name in _FILES[font_name]:
        font = _open_font(file_name)
        glyph_name = font.getBestCmap().get(ord(character))
        if glyph_name is None:
            continue
        rings = [Polygon(points).buffer(0) for points in _contours(font, glyph_name) if len(points) > 3]
        shape: BaseGeometry = Polygon()
        # A ring inside the shape is a hole, so the large rings come first.
        for ring in sorted((ring for ring in rings if ring.area > 5), key=lambda ring: -ring.area):
            shape = shape.difference(ring) if shape.buffer(1).contains(ring) else shape.union(ring)
        scale = FRAME / font["head"].unitsPerEm
        return affinity.affine_transform(shape, [scale, 0, 0, scale, 0, FONT_SHIFT])
    return None


def hong_kong_part(part: str) -> BaseGeometry | None:
    """The shape of a part in Hong Kong's font."""
    if part != MEAT:
        return glyph(FREE_HK_KAI, part)
    # The font has no ⺼ alone, and it does not touch the other part in this character.
    liver = glyph(FREE_HK_KAI, "肝")
    return min(pieces(liver), key=lambda piece: piece.bounds[0]) if liver is not None else None
