"""Loader for the built-in household lists skill manifest."""

import json
from pathlib import Path

from contracts.generated.homie_item_1 import Item

MANIFEST = Path(__file__).resolve().parent / "item.json"


def load_lists_item() -> Item:
    """Load and validate the lists skill manifest."""
    return Item.model_validate(json.loads(MANIFEST.read_text(encoding="utf-8")))
