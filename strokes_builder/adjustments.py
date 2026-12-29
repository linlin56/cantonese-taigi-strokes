"""Small changes that a review asked for, when the font is right but a drawing looks unbalanced."""

import json
from dataclasses import dataclass
from functools import cache

from strokes_builder import sources
from strokes_builder.geometry import Stroke, box_transform, largest_piece, transform_stroke
from strokes_builder.recipes import Recipe, draft_strokes

ADJUSTMENTS_PATH = sources.ROOT / "data" / "adjustments.jsonl"


@dataclass(frozen=True)
class Adjustment:
    """What happens to some strokes, counted from 1, around the middle of their common box."""

    strokes: tuple[int, ...]
    scale: tuple[float, float] = (1, 1)
    move: tuple[float, float] = (0, 0)
    # How much is added on each side of the strokes.
    thicker: float = 0
    # Whether the shape comes from the draft, because the glyph leaves marks where strokes cross.
    from_draft: bool = False


def _from_json(change: dict) -> Adjustment:
    across, up = change.get("scale", (1, 1))
    right, higher = change.get("move", (0, 0))
    return Adjustment(
        tuple(change["strokes"]),
        (across, up),
        (right, higher),
        change.get("thicker", 0),
        change.get("from_draft", False),
    )


@cache
def adjustments() -> dict[str, tuple[Adjustment, ...]]:
    """The changes of each character, whatever its language."""
    entries = (json.loads(line) for line in ADJUSTMENTS_PATH.read_text(encoding="utf-8").splitlines() if line)
    return {entry["character"]: tuple(_from_json(change) for change in entry["changes"]) for entry in entries}


def _adjusted(strokes: list[Stroke], change: Adjustment) -> list[Stroke]:
    bounds = [stroke.outline.bounds for stroke in strokes]
    middle = [(min(box[axis] for box in bounds) + max(box[axis + 2] for box in bounds)) / 2 for axis in (0, 1)]
    shift = [middle[axis] * (1 - change.scale[axis]) + change.move[axis] for axis in (0, 1)]
    transform = [change.scale[0], 0, 0, change.scale[1], *shift]
    changed = [transform_stroke(stroke, transform) for stroke in strokes]
    return [Stroke(largest_piece(stroke.outline.buffer(change.thicker)), stroke.median) for stroke in changed]


def _drawn_again(stroke: Stroke, drafted: Stroke) -> Stroke:
    """The stroke of the draft, at the place of the one that was cut."""
    return transform_stroke(drafted, box_transform(drafted.outline.bounds, stroke.outline.bounds))


def adjust(recipe: Recipe, strokes: list[Stroke]) -> list[Stroke]:
    """The strokes of a character after its changes, in the same order."""
    result = list(strokes)
    for change in adjustments().get(recipe.character, ()):
        places = [number - 1 for number in change.strokes]
        if change.from_draft:
            drafted = draft_strokes(recipe.draft)
            for place in places:
                result[place] = _drawn_again(result[place], drafted[place])
        for place, stroke in zip(places, _adjusted([result[place] for place in places], change), strict=True):
            result[place] = stroke
    return result
