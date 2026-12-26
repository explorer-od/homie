"""A list read fitted to one homie.answer/1: at most 100 lines, spoken within 300 (HAR-3).

A list longer than one answer holds shows its first 99 lines and a last line saying how many
more there are. A patch with a speaker and no screen hears the first entries and the true
count of the rest, since its answer carries no lines.
"""

from collections.abc import Sequence
from dataclasses import dataclass

LINE_MAX = 200  # homie.answer/1 lines item max_length
LINES_MAX = 100  # homie.answer/1 lines max_items
SPOKEN_MAX = 300  # homie.answer/1 spoken max_length
SPOKEN_NAMED = 3


@dataclass(frozen=True)
class _MoreWords:
    joiner: str
    more: str
    many: str


# English when the language has none.
_MORE_WORDS = {
    "en": _MoreWords(joiner="and", more="{n} more", many="{n} items."),
    "hi": _MoreWords(joiner="और", more="{n} अन्य", many="{n} चीज़ें."),
    "mr": _MoreWords(joiner="आणि", more="आणखी {n}", many="{n} गोष्टी."),
}


def shown_line(value: str) -> str:
    """Cut a stored value longer than one list line, so a list from older data still shows."""
    return value if len(value) <= LINE_MAX else value[: LINE_MAX - 1] + "\u2026"


def _spoken(reply: str, lines: list[str], words: _MoreWords) -> str:
    for named in range(SPOKEN_NAMED, 0, -1):
        rest = words.more.format(n=len(lines) - named)
        text = f"{reply} {', '.join(lines[:named])} {words.joiner} {rest}."
        if len(text) <= SPOKEN_MAX:
            return text
    return f"{reply} {words.many.format(n=len(lines))}"


def fit_list(
    reply: str, values: Sequence[str], language: str, parts: tuple[str, ...]
) -> tuple[str, list[str]]:
    """Return the spoken reply and the lines for a list read of these values."""
    lines = [shown_line(value) for value in values]
    if len(lines) <= LINES_MAX:
        return reply, lines
    words = _MORE_WORDS.get(language.split("-", maxsplit=1)[0], _MORE_WORDS["en"])
    if "speaker" in parts and "screen" not in parts:
        return _spoken(reply, lines, words), []
    rest = words.more.format(n=len(lines) - LINES_MAX + 1)
    return reply, [*lines[: LINES_MAX - 1], f"{words.joiner} {rest}"]
