"""Makes the strokes of each character: cuts the glyph of the font, guided by the recipe."""

import json
import os
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import LineString
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from strokes_builder import fonts, moons, sources
from strokes_builder.adjustments import adjust
from strokes_builder.cut import Cut, cut_glyph
from strokes_builder.geometry import Stroke, box_transform, polygon_path
from strokes_builder.notice import notice
from strokes_builder.recipes import HongKongPart, Part, Recipe, draft_strokes, read_recipes

FILE_NAMES = {"yue": "graphicsYue.jsonl", "nan": "graphicsNan.jsonl"}
WORKERS = max(1, (os.cpu_count() or 2) - 2)


def _cut_hong_kong_part(part: str, guides: list[list[Stroke]], shape: BaseGeometry) -> Cut:
    """The best cut of a part, from Taiwan's strokes or from the draft."""

    def has_right_moon(cut: Cut) -> bool:
        kinds = [kind for _, kind in moons.find_moons([stroke.median for stroke in cut.strokes])]
        return part == moons.MEAT or moons.MEAT not in kinds

    return max((cut_glyph(guide, shape) for guide in guides), key=lambda cut: (has_right_moon(cut), cut.score()))


def _with_hong_kong_parts(cut: Cut, draft: tuple[Part, ...], parts: tuple[HongKongPart, ...]) -> Cut:
    """Cuts the parts that differ again, from Hong Kong's font."""
    drafted = draft_strokes(draft) if parts else []
    strokes = list(cut.strokes)
    broken = list(cut.broken)
    fits = [cut.fit]
    losses = [cut.lost]
    for part in parts:
        span = range(part.first_stroke, part.first_stroke + part.stroke_count)
        place = unary_union([strokes[index].outline for index in span]).bounds
        shape = fonts.hong_kong_part(part.part)
        if shape is None:
            raise ValueError(f"Hong Kong's font lacks {part.part}.")
        transform = box_transform(shape.bounds, place)
        # The strokes of a smaller part keep some of their width.
        smaller = 1 - min(1, (transform[0] * transform[3]) ** 0.5)
        placed = affinity.affine_transform(shape, transform).buffer(9 * smaller)
        inner = _cut_hong_kong_part(
            part.part, [[group[index] for index in span] for group in (strokes, drafted)], placed
        )
        for index, stroke in zip(span, inner.strokes, strict=True):
            strokes[index] = stroke
        broken = [index for index in broken if index not in span] + [span[index] for index in inner.broken]
        fits.append(inner.fit)
        losses.append(inner.lost)
    return Cut(strokes, min(fits), cut.stray, tuple(sorted(broken)), max(losses))


def _cut_draft(character: str, parts: tuple[Part, ...]) -> Cut | None:
    shape = fonts.glyph(fonts.TW_KAI, character)
    return cut_glyph(draft_strokes(parts), shape) if shape is not None else None


def _strokes(recipe: Recipe) -> list[Stroke]:
    if recipe.outline is None:
        return draft_strokes(recipe.draft)
    cut = _cut_draft(recipe.character, recipe.draft)
    if cut is None:
        raise ValueError(f"The font lacks {recipe.character}, so its recipe needs no outline.")
    return adjust(recipe, _with_hong_kong_parts(cut, recipe.draft, recipe.hong_kong).strokes)


def _simple_median(median: np.ndarray) -> list[list[int]]:
    points = np.round(np.array(LineString(median).simplify(1.5).coords)).astype(int).tolist()
    return points if len(points) > 1 and points[0] != points[-1] else [points[0], [points[0][0] + 1, points[0][1]]]


def make(recipe: Recipe) -> dict:
    """A character in Hanzi Writer's format."""
    strokes = _strokes(recipe)
    return {
        "character": recipe.character,
        "strokes": [polygon_path(stroke.outline) for stroke in strokes],
        "medians": [_simple_median(stroke.median) for stroke in strokes],
    }


def _write(path: Path, entries: list[dict]) -> None:
    lines = [json.dumps(entry, ensure_ascii=False, separators=(",", ":")) for entry in entries]
    # The notice gives the date of the last change, so the same strokes keep their file.
    if path.exists() and path.read_text(encoding="utf-8").splitlines()[1:] == lines:
        print(f"{path.name}: {len(lines)} characters, no change")
        return
    first = json.dumps({"notice": notice(date.today())}, ensure_ascii=False, separators=(",", ":"))
    path.write_text("\n".join([first, *lines]) + "\n", encoding="utf-8")
    print(f"{path.name}: {len(lines)} characters")


def build() -> None:
    recipes = read_recipes()
    with ProcessPoolExecutor(WORKERS) as executor:
        entries = list(executor.map(make, recipes))
    for language, name in FILE_NAMES.items():
        found = [entry for recipe, entry in zip(recipes, entries, strict=True) if recipe.language == language]
        _write(sources.ROOT / "data" / name, found)
