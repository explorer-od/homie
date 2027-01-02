"""Generated model checks (GEN-1)."""

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from contracts.generated.homie_activity_1 import Activity
from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_fact_1 import Fact
from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_patch_settings_1 import PatchSettings
from contracts.generated.homie_picture_1 import Picture
from contracts.generated.homie_preferences_1 import Preferences
from contracts.generated.homie_request_1 import Request
from contracts.generated.homie_sound_1 import Sound
from contracts.generated.homie_talk_1 import Talk

ROOT = Path(__file__).resolve().parent.parent.parent
SCHEMAS = ROOT / "contracts" / "schemas"
GENERATED = ROOT / "contracts" / "generated"
HEADER = '"""Made from a format file by tools/checks/formats.py. Do not edit."""'

CLASSES: dict[str, Any] = {
    "Pair": Pair,
    "Hello": Hello,
    "Request": Request,
    "Answer": Answer,
    "Item": Item,
    "Approval": Approval,
    "Fact": Fact,
    "Grant": Grant,
    "Preferences": Preferences,
    "Activity": Activity,
    "Talk": Talk,
    "Sound": Sound,
    "Picture": Picture,
    "PatchSettings": PatchSettings,
}


def test_gen1_generated_models_match_schemas() -> None:
    schema_files = sorted(SCHEMAS.glob("*.schema.json"))
    assert len(schema_files) == len(CLASSES), "expected one model per schema"
    for schema_path in schema_files:
        schema = json.loads(schema_path.read_text())
        stem = schema_path.name.removesuffix(".schema.json").replace(".", "_")
        generated_path = GENERATED / f"{stem}.py"
        assert generated_path.is_file(), f"missing generated file {generated_path}"
        assert generated_path.read_text().startswith(HEADER), f"{stem}.py was not generated"
        cls = CLASSES[schema["title"]]
        assert isinstance(cls, type)
        assert issubclass(cls, BaseModel)
        assert set(cls.model_fields) == set(schema["properties"])
