"""The order and the names of what a page shows: page.toml here, changed by a project's own."""

from pathlib import Path

from tellback.data import Data


def layout(root: Path) -> tuple[Data, list[str]]:
    """What a page shows in which order, and what is wrong in the project's own file."""
    raise NotImplementedError
