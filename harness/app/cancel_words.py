"""The words that take back a question still waiting for a yes (015 R5)."""

_CANCEL = frozenset(
    {
        "no",
        "stop",
        "cancel",
        "cancel it",
        "cancel that",
        "never mind",
        "nevermind",
        "forget it",
        "drop it",
        "नहीं",
        "रहने दो",
        "जाने दो",
        "रद्द करो",
        "नाही",
        "नको",
        "राहू दे",
        "जाऊ दे",
    }
)
_POLITE = frozenset({"please", "thanks", "homie"})


def is_cancel_request(text: str) -> bool:
    """Whether the whole sentence means cancel; "no milk left" does not."""
    words = (part.strip(" ,.!?;:।") for part in text.lower().split())
    return " ".join(word for word in words if word and word not in _POLITE) in _CANCEL
