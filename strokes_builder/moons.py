"""Tells the moon (月) from the meat (⺼), which look the same in many fonts. See docs/standards.md."""

from strokes_builder import fonts
from strokes_builder.geometry import median_box

MOON, MEAT = "月", fonts.MEAT


def _is_moon(medians: list) -> bool:
    """Whether four strokes in a row draw a box open at the bottom with two strokes inside."""
    left, frame = median_box(medians[:1]), median_box(medians[1:2])
    height, width = frame[3] - frame[1], frame[2] - frame[0]
    if height < 60 or width < 20:
        return False
    first, second = medians[0], medians[1]
    first_goes_down = left[3] - left[1] >= 0.4 * height and first[0][1] >= first[-1][1]
    first_is_left = (left[0] + left[2]) / 2 <= frame[0] + 0.35 * width and abs(left[3] - frame[3]) <= 0.35 * height
    second_turns = (
        second[-1][1] <= second[0][1] - 0.4 * height
        and second[0][0] <= frame[0] + 0.3 * width
        and second[0][1] >= frame[3] - 0.35 * height
    )
    if not (first_goes_down and first_is_left and second_turns):
        return False
    for median in medians[2:4]:
        inner = median_box([median])
        middle = (inner[1] + inner[3]) / 2
        inside = left[0] - 0.1 * width <= inner[0] and inner[2] <= frame[2] + 0.12 * width
        if not inside or not frame[1] - 0.05 * height < middle < frame[3] - 0.05 * height:
            return False
        too_small = inner[2] - inner[0] < 0.2 * width or median[-1][0] < median[0][0]
        if too_small or inner[3] - inner[1] > 0.4 * height:
            return False
    upper, lower = median_box(medians[2:3]), median_box(medians[3:4])
    return upper[1] + upper[3] > lower[1] + lower[3]


def _slope(median) -> float:
    return (median[-1][1] - median[0][1]) / max(1, median[-1][0] - median[0][0])


def find_moons(medians: list) -> list[tuple[int, str]]:
    """The first stroke of each 月 or ⺼ in a drawing, and which of the two it is."""
    found = []
    for first in range(len(medians) - 3):
        if _is_moon(medians[first : first + 4]):
            is_meat = _slope(medians[first + 2]) < -0.12 and _slope(medians[first + 3]) > 0.25
            found.append((first, MEAT if is_meat else MOON))
    return found
