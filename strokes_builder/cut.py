"""Cuts the glyph of a font into strokes, guided by a draft that has the right strokes in the right order."""

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely.geometry import LineString, MultiPoint, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points, unary_union
from skimage.draw import polygon as fill_polygon
from skimage.morphology import skeletonize

from strokes_builder import fonts
from strokes_builder.geometry import Stroke, box_transform, largest_piece, median_box, pieces, transform_stroke

GRID = 4
MARGIN = 150
MEDIAN_STEP = 14
REGISTRATION_STEPS = 60
# Half the width of the thinnest strokes.
HALF_STROKE = 9
# How a median continues to the end of its stroke: how far, how much it turns at each step, and when it stops.
MOST_STEPS_TO_END = 25
TURNS = np.radians([-30, -20, -10, 0, 10, 20, 30])
LARGEST_TURN = math.radians(40)
TURN_COST = 12
SMALLEST_ROOM = 9
MOST_DROPPED = 4
# Two strokes never share more than this part of the smaller one.
LARGEST_SHARED = 0.5
# How far the edge of a stroke is from its median at most.
WIDEST_HALF_STROKE = 52
SMALLEST_AREA = 900
LOWEST_FIT = 0.62
# Smoothing drops a little of the glyph, but never a piece as large as this.
LARGEST_LOSS = 250
# An attempt with this score and no problem ends the search.
GOOD_SCORE = 0.8
# From the most supple to the stiffest: the reach of a movement, and how much a stroke keeps its own shape.
SETTINGS = ((35, 0.3), (50, 0.55), (70, 0.8), (35, 0.7))


@dataclass(frozen=True)
class Cut:
    strokes: list[Stroke]
    # How well the draft covered the glyph before the cut, from 0 to 1.
    fit: float
    # The share of the medians that is outside the glyph.
    stray: float
    # The strokes whose median leaves their outline.
    broken: tuple[int, ...]
    # The area of the glyph that no stroke covers.
    lost: float = 0

    def problems(self) -> dict[str, list[int]]:
        """What a program can see. The strokes are counted from 1."""
        found = {
            "tiny stroke": [index for index, stroke in enumerate(self.strokes) if stroke.outline.area < SMALLEST_AREA],
            "too wide": [index for index, stroke in enumerate(self.strokes) if is_too_wide(stroke)],
            "ring": [
                index
                for index, stroke in enumerate(self.strokes)
                if any(Polygon(ring).area > 40 for ring in stroke.outline.interiors)
            ],
            "badly followed": list(self.broken),
            "same place": doubled_strokes([stroke.outline for stroke in self.strokes]),
        }
        named = {name: [index + 1 for index in indexes] for name, indexes in found.items() if indexes}
        if self.lost > LARGEST_LOSS:
            named["part of the glyph lost"] = []
        if self.fit < LOWEST_FIT:
            named["poor fit"] = []
        return named

    def is_good(self) -> bool:
        return self.score() >= GOOD_SCORE and not self.problems()

    def score(self) -> float:
        return self.fit - 1.5 * self.stray - 0.06 * sum(max(1, len(found)) for found in self.problems().values())


def is_too_wide(stroke: Stroke) -> bool:
    if stroke.outline.is_empty:
        return False
    far = stroke.outline.difference(LineString(stroke.median).buffer(WIDEST_HALF_STROKE)).area
    return far > 500 and far > 0.2 * stroke.outline.area


def doubled_strokes(outlines: list[Polygon]) -> list[int]:
    """The strokes that are mostly on top of another one."""
    return [
        index
        for index, outline in enumerate(outlines)
        if any(
            other is not outline
            and outline.area <= other.area
            and outline.intersection(other).area > LARGEST_SHARED * outline.area
            for other in outlines
        )
    ]


def lost_area(outlines: list[Polygon], shape: BaseGeometry) -> float:
    """The largest piece of a glyph that no stroke covers."""
    left = shape.difference(unary_union(outlines).buffer(3))
    return max((piece.area for piece in pieces(left)), default=0.0)


def _raster(shape: BaseGeometry) -> np.ndarray:
    size = (fonts.FRAME + 2 * MARGIN) // GRID
    image = np.zeros((size, size), bool)
    for piece in pieces(shape):
        for ring, value in [(piece.exterior, True), *((hole, False) for hole in piece.interiors)]:
            points = (np.array(ring.coords) + MARGIN) / GRID
            rows, columns = fill_polygon(points[:, 1], points[:, 0], image.shape)
            image[rows, columns] = value
    return image


def _skeleton(shape: BaseGeometry) -> tuple[np.ndarray, np.ndarray]:
    """The points in the middle of the strokes of a glyph, and the direction of the line at each one."""
    rows, columns = np.nonzero(skeletonize(_raster(shape)))
    points = np.c_[columns, rows].astype(float) * GRID - MARGIN
    tree = cKDTree(points)
    directions = []
    for point in points:
        around = points[tree.query_ball_point(point, 26)]
        around = around - around.mean(axis=0)
        directions.append(np.linalg.svd(around, full_matrices=False)[2][0] if len(around) > 2 else (1.0, 0.0))
    return points[::2], np.array(directions)[::2]


def _dense(median: np.ndarray) -> np.ndarray:
    line = LineString(median)
    count = max(3, int(line.length / MEDIAN_STEP))
    return shapely.get_coordinates(line.interpolate(np.linspace(0, 1, count + 1), normalized=True))


def _directions(points: np.ndarray) -> np.ndarray:
    steps = np.gradient(points, axis=0)
    return steps / np.maximum(1e-6, np.linalg.norm(steps, axis=1))[:, None]


def _squared_distances(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    """Expanding the square lets a single matrix product do most of the work."""
    squares = (first**2).sum(axis=1)[:, None] + (second**2).sum(axis=1)[None]
    return np.maximum(0, squares - 2 * (first @ second.T))


def _keep_shape(start: np.ndarray, moved: np.ndarray, stiffness: float) -> np.ndarray:
    """Pulls a moved stroke back to its own shape, moved and stretched along the two axes."""
    start_center, moved_center = start.mean(axis=0), moved.mean(axis=0)
    centered = start - start_center
    spread = (centered**2).sum(axis=0)
    shared = (centered * (moved - moved_center)).sum(axis=0)
    total = spread.sum()
    pull = 0.25 * total
    stretch = np.clip((shared + pull * shared.sum() / max(1, total)) / (spread + pull), 0.45, 1.9)
    return stiffness * (moved_center + centered * stretch) + (1 - stiffness) * moved


def _register(
    medians: list[np.ndarray], skeleton: tuple[np.ndarray, np.ndarray], reach: float, stiffness: float
) -> list[np.ndarray]:
    """Moves and bends the medians until they follow the skeleton of the glyph."""
    target, target_directions = skeleton
    lengths = [len(median) for median in medians]
    borders = np.cumsum(lengths)[:-1]
    ranges = [slice(end - length, end) for end, length in zip(np.cumsum(lengths), lengths, strict=True)]
    owner = np.repeat(np.arange(len(medians)), lengths)
    same_stroke = owner[:, None] == owner[None]
    start = np.concatenate(medians)
    turned_target = target_directions.T
    points = start.copy()
    for step in range(REGISTRATION_STEPS):
        progress = step / (REGISTRATION_STEPS - 1)
        sigma = 260 * (1 - progress) ** 2 + reach
        directions = np.concatenate([_directions(points[span]) for span in ranges])
        angle = 1 - np.abs(directions @ turned_target)
        cost = _squared_distances(points, target) * (1 + 3 * angle) + (60 * angle) ** 2 * (1 - 0.5 * progress)
        to_target, from_target = cost.argmin(axis=1), cost.argmin(axis=0)
        # Every point goes to the skeleton, and every point of the skeleton calls the closest stroke.
        gap = target - points[from_target]
        strength = np.exp(-(gap**2).sum(axis=1) / (2 * (300 * (1 - progress) + 45) ** 2))
        calls = np.zeros_like(points)
        weights = np.zeros(len(points))
        np.add.at(calls, from_target, gap * strength[:, None])
        np.add.at(weights, from_target, strength)
        called = weights > 0.05
        capped = np.minimum(1, weights[called])
        movement = (target[to_target] - points) * 0.6
        movement[called] += calls[called] / weights[called][:, None] * capped[:, None]
        divisor = np.full(len(points), 0.6)
        divisor[called] += capped
        movement /= divisor[:, None]
        # Neighbours move together, and the strokes become independent little by little.
        kernel = np.exp(-_squared_distances(points, points) / (2 * sigma * sigma))
        kernel *= np.where(same_stroke, 1, 0.35 * (1 - progress) + 0.02)
        points = points + 0.6 * (kernel @ movement) / kernel.sum(axis=1)[:, None]
        kept = stiffness + (0.95 - stiffness) * (1 - progress)
        for span in ranges:
            points[span] = _keep_shape(start[span], points[span], kept)
    return np.split(points, borders)


def _warp(outline: Polygon, start: np.ndarray, end: np.ndarray) -> BaseGeometry:
    """Moves an outline as its median moved."""
    points = np.array(outline.exterior.coords)
    kernel = np.exp(-_squared_distances(points, start) / (2 * 30**2)) + 1e-12
    warped = Polygon(points + (kernel @ (end - start)) / kernel.sum(axis=1)[:, None])
    return warped if warped.is_valid else warped.buffer(0)


def _nearest_cells(piece: Polygon, medians: list[np.ndarray], candidates: list[int]) -> list[tuple[int, BaseGeometry]]:
    """Shares a piece of the glyph between strokes: each point goes to the closest median."""
    owners = {tuple(point): index for index in candidates for point in np.round(medians[index], 3)}
    diagram = shapely.voronoi_polygons(MultiPoint(list(owners)), extend_to=piece)
    sites = list(owners)
    tree = shapely.STRtree([Point(site) for site in sites])
    shares: dict[int, list[BaseGeometry]] = {}
    for cell in diagram.geoms:
        inside = tree.query(cell, predicate="intersects")
        if len(inside):
            shares.setdefault(owners[sites[inside[0]]], []).append(cell)
    return [(index, unary_union(cells).intersection(piece)) for index, cells in shares.items()]


def _makes_ring(shape: BaseGeometry) -> bool:
    return any(Polygon(ring).area > 40 for piece in pieces(shape) for ring in piece.interiors)


def _share_leftovers(outlines: list[Polygon], medians: list[np.ndarray], shape: BaseGeometry) -> None:
    """Gives what no stroke covers to the strokes that touch it."""
    for _ in range(3):
        for piece in pieces(shape.difference(unary_union(outlines).buffer(0.3, quad_segs=2))):
            if piece.area < 6:
                continue
            touching = [index for index, outline in enumerate(outlines) if outline.distance(piece) < 4]
            if not touching:
                continue
            contact = {index: outlines[index].buffer(1.5, quad_segs=2).intersection(piece).area for index in touching}
            touching.sort(key=lambda index: -contact[index])
            if piece.area > 400 and len(touching) > 1:
                shares = _nearest_cells(piece, medians, touching)
            else:
                shares = [(touching[0], piece)]
            for index, share in shares:
                for candidate in (index, *(other for other in touching if other != index)):
                    grown = outlines[candidate].union(share.buffer(0.8, quad_segs=2))
                    # A stroke never closes on itself: the piece then belongs to the next one.
                    if not _makes_ring(grown):
                        outlines[candidate] = largest_piece(grown)
                        break


def _smooth(outline: Polygon, shape: BaseGeometry) -> Polygon:
    opened = largest_piece(outline.buffer(2, quad_segs=4).buffer(-4, quad_segs=4).buffer(2, quad_segs=4))
    return largest_piece(opened.intersection(shape))


def _path_to_end(point: np.ndarray, before: np.ndarray, outline: Polygon) -> list[np.ndarray]:
    """The points that continue a median to the end of its stroke, along the middle of the outline."""
    direction = point - before
    length = np.linalg.norm(direction)
    if length < 1e-6 or not outline.contains(Point(point)):
        return []
    first_angle = angle = math.atan2(direction[1], direction[0])
    path: list[np.ndarray] = []
    here = point
    for _ in range(MOST_STEPS_TO_END):
        # Without this limit, a median could turn around in the wide head of a stroke.
        turns = np.clip(angle + TURNS, first_angle - LARGEST_TURN, first_angle + LARGEST_TURN)
        ahead = here + MEDIAN_STEP * np.c_[np.cos(turns), np.sin(turns)]
        places = shapely.points(ahead)
        room = np.where(shapely.contains(outline, places), shapely.distance(outline.exterior, places), 0)
        # The straight way wins when it has almost as much room.
        best = int(np.argmax(room - TURN_COST * np.abs(TURNS)))
        if room[best] < SMALLEST_ROOM:
            break
        here, angle = ahead[best], turns[best]
        path.append(here)
    return path


def _continued(points: list[np.ndarray], outline: Polygon) -> list[np.ndarray]:
    """The median, continued after its last point.

    A draft can end with a small curl that points to the side, so the median can also continue from a little before.
    """
    best, best_gain = points, 1
    for dropped in range(min(MOST_DROPPED, len(points) - 2) + 1):
        kept = points[: len(points) - dropped]
        added = _path_to_end(kept[-1], kept[max(-4, -len(kept))], outline)
        if len(added) - dropped > best_gain:
            best, best_gain = kept + added, len(added) - dropped
    return best


def _median_inside(median: np.ndarray, outline: Polygon) -> np.ndarray:
    """The median without what leaves the outline, and with its ends near the ends of the stroke."""
    if outline.is_empty:
        return median
    around = outline.buffer(3)
    kept = [point for point in median if around.contains(Point(point))]
    if len(kept) < 2:
        kept = [np.array(nearest_points(around, Point(median[end]))[0].coords[0]) for end in (0, -1)]
        if math.dist(*kept) < 1:
            left, low, right, high = outline.bounds
            kept = [np.array([left, high]), np.array([right, low])]
    return np.array(_continued(_continued(kept, outline)[::-1], outline)[::-1])


def _attempt(draft: list[Stroke], shape: BaseGeometry, skeleton, reach: float, stiffness: float) -> Cut:
    start = [_dense(stroke.median) for stroke in draft]
    medians = _register(start, skeleton, reach, stiffness)
    warped = [
        # The outline follows the median at least as widely as half a stroke.
        unary_union([_warp(stroke.outline, before, after), LineString(after).buffer(HALF_STROKE)])
        for stroke, before, after in zip(draft, start, medians, strict=True)
    ]
    covered = unary_union(warped)
    fit = covered.intersection(shape).area / covered.union(shape).area
    outlines = [largest_piece(outline.intersection(shape)) for outline in warped]
    _share_leftovers(outlines, medians, shape)
    outlines = [_smooth(outline, shape) for outline in outlines]
    lines = [LineString(median) for median in medians]
    broken = tuple(
        index
        for index, (outline, line) in enumerate(zip(outlines, lines, strict=True))
        if outline.is_empty or line.intersection(outline).length < 0.72 * line.length
    )
    around = shape.buffer(6)
    stray = sum(line.difference(around).length for line in lines) / max(1, sum(line.length for line in lines))
    strokes = [
        Stroke(outline, _median_inside(median, outline)) for outline, median in zip(outlines, medians, strict=True)
    ]
    return Cut(strokes, fit, stray, broken, lost_area(outlines, shape))


@lru_cache(maxsize=8)
def _cached_skeleton(shape: BaseGeometry):
    return _skeleton(shape)


def _on_glyph(draft: list[Stroke], skeleton) -> list[Stroke]:
    """The draft, stretched to cover the same box as the skeleton."""
    transform = box_transform(median_box([stroke.median for stroke in draft]), median_box([skeleton[0]]))
    return [transform_stroke(stroke, transform) for stroke in draft]


def cut_glyph(draft: list[Stroke], shape: BaseGeometry) -> Cut:
    """The best of several attempts."""
    skeleton = _cached_skeleton(shape)
    placed = _on_glyph(draft, skeleton)
    attempts: list[Cut] = []
    for reach, stiffness in SETTINGS:
        attempts.append(_attempt(placed, shape, skeleton, reach, stiffness))
        if attempts[-1].is_good():
            break
    return max(attempts, key=Cut.score)
