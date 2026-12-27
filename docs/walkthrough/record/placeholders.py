"""Lets homie's server parts be imported where its four vendor packages are not installed.

The recordings never use the web server, the encrypted database, the AI library or a tool server, so an empty
placeholder stands in for each. pydantic is the real one: homie checks every message with it.
"""

import importlib
import importlib.abc
import importlib.machinery
import sys
from collections.abc import Sequence
from types import ModuleType

VENDORS = ("aiohttp", "sqlcipher3", "google.adk", "google.genai", "mcp")
SUBMODULES = {"web", "types"}


class _Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(
        self, fullname: str, path: Sequence[str] | None, target: ModuleType | None = None
    ) -> importlib.machinery.ModuleSpec | None:
        del path, target
        wanted = any(fullname == v or fullname.startswith(f"{v}.") for v in VENDORS)
        if wanted or fullname == "google":
            return importlib.machinery.ModuleSpec(fullname, self, is_package=True)
        return None

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> None:
        del spec

    def exec_module(self, module: ModuleType) -> None:
        name = module.__name__

        def missing(wanted: str) -> object:
            if wanted.startswith("__"):
                raise AttributeError(wanted)
            if wanted in SUBMODULES:
                return importlib.import_module(f"{name}.{wanted}")
            made = type(wanted, (Exception,), {"__module__": name})
            setattr(module, wanted, made)
            return made

        module.__getattr__ = missing


def install() -> None:
    """Put a placeholder in the place of each package that isn't installed."""
    if not any(isinstance(finder, _Finder) for finder in sys.meta_path):
        sys.meta_path.append(_Finder())
