"""Loader for the portable household reminders, timers, and notes skill manifest."""

import json
from pathlib import Path

from contracts.generated.homie_item_1 import Item

MANIFEST = Path(__file__).resolve().parent / "item.json"


def load_reminders_item() -> Item:
    """Load and validate the reminders, timers, and notes skill manifest."""
    return Item.model_validate(json.loads(MANIFEST.read_text(encoding="utf-8")))
