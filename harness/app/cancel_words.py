"""The words that take back a question still waiting for a yes (015 R5)."""


def is_cancel_request(text: str) -> bool:
    """Whether the whole sentence means cancel; "no milk left" does not."""
    raise NotImplementedError(text)
