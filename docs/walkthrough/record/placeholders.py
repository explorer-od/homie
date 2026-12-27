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
WANTED = "--server" not in sys.argv
"""The real packages are used when the runs are played against the real server."""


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
    """Put the placeholders in front of whatever is installed, so that every computer records the same."""
    if WANTED:
        sys.meta_path.insert(0, _Finder())
