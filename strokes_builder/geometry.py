"""The shapes shared by every step: strokes, outlines, and Hanzi Writer's paths."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike
from shapely import affinity
from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry

type Points = list[tuple[float, float]]
type Box = tuple[float, float, float, float]

_TOKENS = re.compile(r"[MLQCZ]|-?\d+\.?\d*")


@dataclass(frozen=True)
class Stroke:
    outline: Polygon
    median: np.ndarray


def as_box(values: Iterable[float]) -> Box:
    left, low, right, high = (float(value) for value in values)
    return left, low, right, high


def pieces(shape: BaseGeometry) -> list[Polygon]:
    parts = shape.geoms if hasattr(shape, "geoms") else [shape]
    return [part for part in parts if part.geom_type == "Polygon" and not part.is_empty]


def largest_piece(shape: BaseGeometry) -> Polygon:
    return max(pieces(shape), key=lambda piece: piece.area, default=Polygon())


def quadratic(start, control, end, steps: int) -> Points:
    """The points of a curve after its start."""
    points = []
    for step in range(1, steps + 1):
        after = step / steps
        before = 1 - after
        points.append(
            tuple(
                before * before * start[axis] + 2 * after * before * control[axis] + after * after * end[axis]
                for axis in (0, 1)
            )
        )
    return points


def _cubic(start, first, second, end, steps: int) -> Points:
    points = []
    for step in range(1, steps + 1):
        after = step / steps
        before = 1 - after
        points.append(
            tuple(
                before**3 * start[axis]
                + 3 * before * before * after * first[axis]
                + 3 * before * after * after * second[axis]
                + after**3 * end[axis]
                for axis in (0, 1)
            )
        )
    return points


def path_points(path: str, curve_steps: int = 5) -> Points:
    """The outline of an SVG path as points. Curves become short lines."""
    points: Points = []
    numbers: list[float] = []
    command = ""
    needed = {"M": 2, "L": 2, "Q": 4, "C": 6}
    for token in _TOKENS.findall(path):
        if token.isalpha():
            command = token
            continue
        numbers.append(float(token))
        if len(numbers) < needed[command]:
            continue
        pairs = list(zip(numbers[::2], numbers[1::2], strict=True))
        numbers = []
        if command in "ML":
            points.append(pairs[0])
        elif command == "Q":
            points.extend(quadratic(points[-1], pairs[0], pairs[1], curve_steps))
        else:
            points.extend(_cubic(points[-1], pairs[0], pairs[1], pairs[2], curve_steps))
    return points


def path_polygon(path: str) -> Polygon:
    points = path_points(path)
    if len(points) < 4:
        return Polygon()
    polygon = Polygon(points)
    return polygon if polygon.is_valid else largest_piece(polygon.buffer(0))


def polygon_path(polygon: Polygon) -> str:
    points = list(polygon.simplify(1.2).exterior.coords)[:-1]
    return "M " + " L ".join(f"{horizontal:.0f} {vertical:.0f}" for horizontal, vertical in points) + " Z"


def box_transform(origin: Box, target: Box) -> list[float]:
    """The affine transform, in shapely's order, that moves and stretches a box onto another one."""
    horizontal = (target[2] - target[0]) / max(1.0, origin[2] - origin[0])
    vertical = (target[3] - target[1]) / max(1.0, origin[3] - origin[1])
    return [horizontal, 0, 0, vertical, target[0] - origin[0] * horizontal, target[1] - origin[1] * vertical]


def transform_stroke(stroke: Stroke, transform: list[float]) -> Stroke:
    median = stroke.median * (transform[0], transform[3]) + (transform[4], transform[5])
    return Stroke(affinity.affine_transform(stroke.outline, transform), median)


def median_box(medians: Sequence[ArrayLike]) -> Box:
    points = np.concatenate([np.asarray(median, dtype=float) for median in medians])
    return as_box([*points.min(axis=0), *points.max(axis=0)])
