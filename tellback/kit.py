"""Toolkits: one file with colours, corners, drawings, marks and page settings for any project."""

from pathlib import Path

from tellback.data import Data

HERE = Path(__file__).parent
KITS: dict[str, Path] = {}


def using(root: Path) -> tuple[Data, list[str]]:
    """The toolkit that a project chose, and what is wrong in it."""
    raise NotImplementedError


def kits(root: Path) -> list[Data]:
    """Every toolkit that the project can choose, with its look."""
    raise NotImplementedError


def marks(
    rules: list[tuple[str, object]], names: list[str], drawn: set[str]
) -> tuple[Data, list[str]]:
    """The drawing and the tone of each area and part, and what is wrong."""
    raise NotImplementedError
