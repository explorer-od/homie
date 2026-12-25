"""Journey smoke test verifying the full contract message sequence (JOU-2)."""

import json
from pathlib import Path

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

EXAMPLES = Path(__file__).resolve().parent.parent.parent / "contracts" / "examples"


def test_jou2_message_envelope_sequence_validates_end_to_end() -> None:
    pair = Pair.model_validate(json.loads((EXAMPLES / "homie.pair.1/valid-basic.json").read_text()))
    hello = Hello.model_validate(
        json.loads((EXAMPLES / "homie.hello.1/valid-basic.json").read_text())
    )
    req = Request.model_validate(
        json.loads((EXAMPLES / "homie.request.1/valid-english.json").read_text())
    )
    ans = Answer.model_validate(
        json.loads((EXAMPLES / "homie.answer.1/valid-done.json").read_text())
    )
    assert pair.parts
    assert hello.working_parts
    assert req.held is True
    assert ans.request_id == req.request_id
