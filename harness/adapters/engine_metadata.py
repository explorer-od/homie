"""Trusted engine-adapter metadata kept outside shared app settings."""

import hashlib
from collections.abc import Callable, Mapping
from types import MappingProxyType
from typing import Literal
from urllib.parse import urlsplit

from harness.adapters.adk.engine import AdkEngine
from harness.ports.engine import EnginePort

ToolEffect = Literal["looks", "changes", "forbidden"]
EngineFactory = Callable[[str, Mapping[str, str]], EnginePort]

ADAPTER_ENGINE_KINDS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {"adk": ("HOMIE_GOOGLE_PROJECT",)}
)


def _build_adk(model: str, own: Mapping[str, str]) -> EnginePort:
    return AdkEngine.google(model, own.get("HOMIE_GOOGLE_PROJECT", ""))


ADAPTER_ENGINE_FACTORIES: Mapping[str, EngineFactory] = MappingProxyType({"adk": _build_adk})


def _url_digest(url: str) -> str:
    parts = urlsplit(url)
    normalized = f"{parts.scheme.lower()}://{parts.netloc.lower()}{parts.path}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


REVIEWED_ENDPOINT_TOOLS: Mapping[tuple[str, str], ToolEffect] = MappingProxyType(
    {(_url_digest("http://shop:8000/mcp"), "price"): "looks"}
)
