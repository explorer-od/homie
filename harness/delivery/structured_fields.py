"""Typed tool input discovery, missing-field prompts, and targeted corrections (016 R4/R5)."""

import hashlib
import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, cast

from harness.records.service import RecordsService

FieldKind = Literal["string", "integer", "number", "boolean", "array", "object"]
_VALID_KINDS: frozenset[str] = frozenset(
    {"string", "integer", "number", "boolean", "array", "object"}
)
_TRUE_WORDS = frozenset({"true", "yes", "on", "1"})
_FALSE_WORDS = frozenset({"false", "no", "off", "0"})
_NAMESPACE = "structured_drafts"


class FieldValidationError(ValueError):
    """Raised when a caller supplies an unknown field or a value violating the field's schema."""


@dataclass(frozen=True)
class FieldSpec:
    """One named, typed input field discovered from a tool schema."""

    name: str
    kind: FieldKind
    required: bool = True
    prompt: str = ""
    options: tuple[str, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    pattern: str = ""


@dataclass(frozen=True)
class ToolInputSchema:
    """Schema of named, typed fields required by one tool ability."""

    tool_id: str
    fields: tuple[FieldSpec, ...]

    def field(self, name: str) -> FieldSpec:
        """Look up a field by exact name or raise FieldValidationError."""
        for spec in self.fields:
            if spec.name == name:
                return spec
        raise FieldValidationError(f"unknown field {name!r}")

    @classmethod
    def from_json_schema(cls, tool_id: str, schema: Mapping[str, object]) -> "ToolInputSchema":
        """Discover typed fields from a JSON Schema object without domain-specific rules."""
        raw_props = schema.get("properties")
        if not isinstance(raw_props, Mapping):
            raise FieldValidationError("schema must define properties")
        raw_req = schema.get("required", ())
        req_items = cast("list[object]", raw_req) if isinstance(raw_req, (list, tuple, set)) else []
        req_set: set[str] = {str(x) for x in req_items}
        specs: list[FieldSpec] = []
        for name, raw_node in cast("Mapping[str, object]", raw_props).items():
            if not isinstance(raw_node, Mapping):
                raise FieldValidationError(f"invalid schema for {name!r}")
            node = cast("Mapping[str, object]", raw_node)
            kind = node.get("type")
            if not isinstance(kind, str) or kind not in _VALID_KINDS:
                raise FieldValidationError(f"unsupported type {kind!r} for {name!r}")
            raw_enum = node.get("enum", ())
            enum_items = (
                cast("list[object]", raw_enum) if isinstance(raw_enum, (list, tuple)) else []
            )
            opts = tuple(str(x) for x in enum_items)
            raw_min = node.get("minimum")
            raw_max = node.get("maximum")
            min_v = float(cast("int | float", raw_min)) if type(raw_min) in (int, float) else None
            max_v = float(cast("int | float", raw_max)) if type(raw_max) in (int, float) else None
            specs.append(
                FieldSpec(
                    name=str(name),
                    kind=cast("FieldKind", kind),
                    required=str(name) in req_set,
                    prompt=str(node.get("description", "")),
                    options=opts,
                    minimum=min_v,
                    maximum=max_v,
                    pattern=str(node.get("pattern", "")),
                )
            )
        return cls(tool_id=tool_id, fields=tuple(specs))


def argument_digest(tool_id: str, arguments: Mapping[str, object]) -> str:
    """Canonical SHA-256 digest of a tool call's arguments for consent binding."""
    encoded = json.dumps({"tool_id": tool_id, "arguments": dict(arguments)}, sort_keys=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _parse_int(raw: object) -> int:
    if type(raw) is bool:
        raise FieldValidationError("boolean is not an integer")
    if type(raw) is int:
        return raw
    if type(raw) is float and raw.is_integer():
        return int(raw)
    if isinstance(raw, str):
        clean = raw.strip()
        if clean and re.fullmatch(r"-?[0-9]+", clean):
            return int(clean)
    raise FieldValidationError("expected integer value")


def _parse_number(raw: object) -> float:
    if type(raw) is bool:
        raise FieldValidationError("boolean is not a number")
    if type(raw) in (int, float):
        num = float(cast("int | float", raw))
    elif isinstance(raw, str):
        try:
            num = float(raw.strip())
        except ValueError:
            raise FieldValidationError("expected numeric value") from None
    else:
        raise FieldValidationError("expected numeric value")
    if not math.isfinite(num):
        raise FieldValidationError("number must be finite")
    return num


def _parse_bool(raw: object) -> bool:
    if type(raw) is bool:
        return raw
    if isinstance(raw, str):
        low = raw.strip().lower()
        if low in _TRUE_WORDS:
            return True
        if low in _FALSE_WORDS:
            return False
    raise FieldValidationError("expected boolean value")


def _validate_bounds(spec: FieldSpec, num: float) -> None:
    if spec.minimum is not None and num < spec.minimum:
        raise FieldValidationError(f"{spec.name} below minimum {spec.minimum}")
    if spec.maximum is not None and num > spec.maximum:
        raise FieldValidationError(f"{spec.name} above maximum {spec.maximum}")


def _validate_string(spec: FieldSpec, raw: object) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise FieldValidationError(f"{spec.name} must be a non-empty string")
    clean = raw.strip()
    if spec.options and clean not in spec.options:
        raise FieldValidationError(f"{spec.name} must be one of {spec.options}")
    if spec.pattern:
        try:
            matched = re.fullmatch(spec.pattern, clean)
        except re.error:
            raise FieldValidationError(f"{spec.name} has invalid schema pattern") from None
        if not matched:
            raise FieldValidationError(f"{spec.name} does not match required format")
    return clean


def coerce_field_value(spec: FieldSpec, raw: object) -> object:
    """Validate and coerce one raw reply/value against its FieldSpec."""
    if spec.kind == "string":
        return _validate_string(spec, raw)
    if spec.kind == "integer":
        val = _parse_int(raw)
        _validate_bounds(spec, float(val))
        if spec.options and val not in {_parse_int(opt) for opt in spec.options}:
            raise FieldValidationError(f"{spec.name} must be one of {spec.options}")
        return val
    if spec.kind == "number":
        num = _parse_number(raw)
        _validate_bounds(spec, num)
        if spec.options and num not in {_parse_number(opt) for opt in spec.options}:
            raise FieldValidationError(f"{spec.name} must be one of {spec.options}")
        return num
    if spec.kind == "boolean":
        return _parse_bool(raw)
    if spec.kind == "array":
        if not isinstance(raw, list):
            raise FieldValidationError(f"{spec.name} must be a list")
        return list(cast("list[object]", raw))
    if not isinstance(raw, dict):
        raise FieldValidationError(f"{spec.name} must be an object")
    return dict(cast("dict[str, object]", raw))


def missing_fields(
    schema: ToolInputSchema, arguments: Mapping[str, object]
) -> tuple[FieldSpec, ...]:
    """Return required fields that are still unset or blank."""
    missing: list[FieldSpec] = []
    for spec in schema.fields:
        if not spec.required:
            continue
        val = arguments.get(spec.name)
        if val is None or (isinstance(val, str) and not val.strip()):
            missing.append(spec)
    return tuple(missing)


def next_question(
    schema: ToolInputSchema, arguments: Mapping[str, object]
) -> tuple[str, str, tuple[str, ...]] | None:
    """Return (field_name, prompt, options) for the next missing required field, or None."""
    unresolved = missing_fields(schema, arguments)
    if not unresolved:
        return None
    first = unresolved[0]
    prompt = first.prompt or f"Please provide {first.name}."
    return first.name, prompt, first.options


def apply_field_value(
    schema: ToolInputSchema,
    arguments: Mapping[str, object],
    field_name: str,
    raw_value: object,
) -> dict[str, object]:
    """Set one named field after strict schema validation, preserving all other fields."""
    spec = schema.field(field_name)
    updated = dict(arguments)
    updated[spec.name] = coerce_field_value(spec, raw_value)
    return updated


def correct_field(
    schema: ToolInputSchema,
    arguments: Mapping[str, object],
    target_field: str,
    new_value: object,
) -> tuple[dict[str, object], bool]:
    """Apply a correction to one field; return (updated_args, consent_invalidated)."""
    before = argument_digest(schema.tool_id, arguments)
    updated = apply_field_value(schema, arguments, target_field, new_value)
    after = argument_digest(schema.tool_id, updated)
    return updated, before != after


@dataclass(frozen=True)
class StructuredDraft:
    """Persisted in-progress structured tool arguments bound to one job and pending field."""

    job_id: str
    tool_id: str
    arguments: dict[str, object]
    pending_field: str


@dataclass(frozen=True)
class StructuredDraftStore:
    """Persists per-home structured clarification drafts across server restarts (016 R5)."""

    records: RecordsService

    def save(self, home_id: str, draft: StructuredDraft) -> None:
        """Persist a draft for one home and job."""
        payload = {
            "job_id": draft.job_id,
            "tool_id": draft.tool_id,
            "arguments": draft.arguments,
            "pending_field": draft.pending_field,
        }
        self.records.put_kv(home_id, _NAMESPACE, draft.job_id, json.dumps(payload))

    def load(self, home_id: str, job_id: str) -> StructuredDraft | None:
        """Load a persisted draft after restart, or None if absent."""
        raw = self.records.get_kv(home_id, _NAMESPACE, job_id)
        if not raw:
            return None
        data = cast("dict[str, Any]", json.loads(raw))
        return StructuredDraft(
            job_id=str(data["job_id"]),
            tool_id=str(data["tool_id"]),
            arguments=dict(cast("dict[str, object]", data["arguments"])),
            pending_field=str(data["pending_field"]),
        )

    def clear(self, home_id: str, job_id: str) -> None:
        """Remove a completed or cancelled draft."""
        self.records.put_kv(home_id, _NAMESPACE, job_id, "")
