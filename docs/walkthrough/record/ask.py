"""Plays one typed conversation on the code of this checkout: `python -m docs.walkthrough.record.ask`.

It reads the request from standard input and writes the recorded last sentence to standard output. Every request
starts with a fresh home and says all its sentences again, so nothing is kept between two of them.
"""

import json
import sys

from docs.walkthrough.asked import HOMES, Asked, read
from docs.walkthrough.record import home as homes
from docs.walkthrough.record.house import request, watch
from docs.walkthrough.record.routes import WAYS


def play(asked: Asked) -> dict:
    """Say the sentences in order and record the last."""
    house, heard = homes.fresh(), []
    *before, (at, text, language) = asked.said
    for number, (where, words, spoken) in enumerate(before, 1):
        heard.append(house.socket(where, request(f"t-{number}", words, spoken)))
    way = next(way for way in WAYS if way.id == asked.home)
    way.prepare(house)
    message = request(f"t-{len(asked.said)}", text, language)
    says = {"at": at, "says": text}
    seen = watch(house, says, lambda: house.socket(at, message))
    note = "" if asked.home == "good" else f"In this home: {HOMES[asked.home]}. {way.note}".strip()
    found = {"id": "typed", "way": asked.home, "title": text, "note": note, **seen}
    return {**found, "heard": [*heard, seen["result"]], "list": house.list_values()}


if __name__ == "__main__":
    sys.stdout.write(json.dumps(play(read(sys.stdin.buffer.read())), ensure_ascii=False))
