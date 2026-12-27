"""Reads what the page asks homie to do, and refuses what it can't be."""

import json
from dataclasses import dataclass

PLACES = {
    "bathroom": "Bathroom",
    "kitchen": "Kitchen",
    "fridge": "Fridge",
    "nightstand": "Nightstand",
    "phone": "The approving phone",
}
LANGUAGES = ("en", "mr", "hi")
MOST_SAID, LONGEST = 20, 1000
HOMES = {
    "good": "Everything works",
    "skill-off": "The lists skill is switched off",
    "skill-changed": "The lists skill's file was changed",
    "two-match": "Two skills know the same sentence",
    "bad-pattern": "Another skill has a phrase that can't be read",
    "needs-yes": "The list belongs to an outside service",
    "private": "The list is one person's private list",
    "note-full": "The disk is full",
    "store-full": "The disk fills up while saving",
    "store-busy": "The store is busy while saving",
    "store-unclear": "The store saves, but doesn't answer",
    "old-decision": "The gate's decision is six seconds old",
    "stopping": "homie is shutting down",
}
"""What can be wrong in the home when the last sentence is said. The names are those of `record/routes.py`."""


@dataclass(frozen=True)
class Asked:
    """Sentences for a fresh home, in order, and the state of that home before the last one."""

    said: list[tuple[str, str, str]]
    home: str = "good"


def _sentence(given: object) -> tuple[str, str, str]:
    if not isinstance(given, dict):
        raise ValueError("a sentence needs a patch, words and a language")
    at, text, language = (given.get(name) for name in ("at", "text", "language"))
    if not isinstance(at, str) or at not in PLACES:
        raise ValueError("that patch isn't in this home")
    if not isinstance(text, str) or len(text) > LONGEST:
        raise ValueError(f"a sentence has at most {LONGEST} letters")
    if not isinstance(language, str) or language not in LANGUAGES:
        raise ValueError("that language isn't one of the three")
    return at, text, language


def read(body: bytes) -> Asked:
    """The request, or a ValueError with a sentence for the page."""
    try:
        given = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise ValueError("the request could not be read") from error
    said = given.get("said") if isinstance(given, dict) else None
    if not isinstance(said, list) or not 0 < len(said) <= MOST_SAID:
        raise ValueError(f"a request holds one to {MOST_SAID} sentences")
    home = given.get("home", "good")
    if not isinstance(home, str) or home not in HOMES:
        raise ValueError("that isn't a state this home can be in")
    return Asked([_sentence(one) for one in said], home)
