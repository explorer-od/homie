"""Trusted engine-adapter metadata kept outside shared app settings."""

from collections.abc import Mapping
from types import MappingProxyType

ADAPTER_ENGINE_KINDS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {"adk": ("HOMIE_GOOGLE_PROJECT",)}
)
