"""Set replies the runtime says itself, in the speaker's language or else English."""

# Said instead of saving an entry too long to show; English when the language has none.
TOO_LONG = {
    "en": "That is too long to save.",
    "hi": "यह सहेजने के लिए बहुत लंबा है.",
    "mr": "हे जतन करण्यासाठी खूप लांब आहे.",
}
# Said when a repeated add was undone after it first ran, so nothing is saved again.
UNDONE = {
    "en": "That was already undone.",
    "hi": "यह पहले ही वापस ले लिया गया था.",
    "mr": "हे आधीच रद्द केले होते.",
}


def fixed_reply(table: dict[str, str], language: str) -> str:
    """The reply for a language tag such as hi-IN, falling back to English."""
    return table.get(language.split("-", maxsplit=1)[0], table["en"])
