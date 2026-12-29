"""How each character is made: the drawn parts, where they go, and what the review said."""

import json
from dataclasses import dataclass, field, replace

import numpy as np

from strokes_builder import sources
from strokes_builder.geometry import (
    Box,
    Stroke,
    as_box,
    box_transform,
    largest_piece,
    path_polygon,
    transform_stroke,
)

RECIPES_PATH = sources.ROOT / "data" / "recipes.jsonl"
REVIEWED = "reviewed"

# A stroke is about 32 units from its middle to its edge at full size, and the outline grows when a part shrinks.
WIDENING = 16

type Transform = list[float]


@dataclass(frozen=True)
class Part:
    """Some strokes of a real character, in writing order, stretched to fill a box."""

    part: str
    source: str
    character: str
    strokes: tuple[int, ...]
    box: Box
    # Whether these strokes are written from the other end.
    backwards: bool = False


@dataclass(frozen=True)
class HongKongPart:
    """Consecutive strokes whose shape comes from Hong Kong's font. Its character is `part`."""

    part: str
    first_stroke: int
    stroke_count: int


@dataclass(frozen=True)
class Recipe:
    character: str
    language: str
    draft: tuple[Part, ...]
    outline: str | None = "tw-kai"
    hong_kong: tuple[HongKongPart, ...] = field(default=())
    stroke_count: int = 0
    status: str = "draft"
    note: str = ""


def source_stroke(source: str, character: str, index: int) -> Stroke:
    drawing = sources.drawings(source)[character]
    return Stroke(path_polygon(drawing["strokes"][index]), np.array(drawing["medians"][index], dtype=float))


def strokes_box(strokes: list[Stroke]) -> Box:
    bounds = np.array([stroke.outline.bounds for stroke in strokes])
    return as_box([*bounds[:, :2].min(axis=0), *bounds[:, 2:].max(axis=0)])


def _widened(stroke: Stroke, transform: Transform) -> Stroke:
    amount = (1 - (transform[0] * transform[3]) ** 0.5) * WIDENING
    if abs(amount) <= 1:
        return stroke
    outline = largest_piece(stroke.outline.buffer(amount, join_style="round"))
    return stroke if outline.is_empty else replace(stroke, outline=outline)


def draft_strokes(parts: tuple[Part, ...]) -> list[Stroke]:
    """The rough strokes of a recipe, in writing order."""
    drawn: list[Stroke] = []
    for part in parts:
        originals = [source_stroke(part.source, part.character, index) for index in part.strokes]
        transform = box_transform(strokes_box(originals), part.box)
        for original in originals:
            stroke = _widened(transform_stroke(original, transform), transform)
            drawn.append(replace(stroke, median=stroke.median[::-1]) if part.backwards else stroke)
    return drawn


def part_from_json(entry: dict) -> Part:
    return Part(**{**entry, "strokes": tuple(entry["strokes"]), "box": as_box(entry["box"])})


def _from_json(entry: dict) -> Recipe:
    parts = tuple(part_from_json(part) for part in entry["draft"])
    hong_kong = tuple(HongKongPart(**part) for part in entry.get("hong_kong", []))
    return Recipe(**{**entry, "draft": parts, "hong_kong": hong_kong})


def read_recipes() -> list[Recipe]:
    """The recipes that a person has reviewed, the most useful characters first."""
    lines = RECIPES_PATH.read_text(encoding="utf-8").splitlines()
    return [recipe for recipe in map(_from_json, map(json.loads, lines)) if recipe.status == REVIEWED]
