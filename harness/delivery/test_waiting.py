"""A waiting answer stays marked as waiting whatever patch it is fitted to (DEL-1)."""

from contracts.generated.homie_answer_1 import Answer
from harness.delivery.delivery import DeliveryTarget, deliver


def test_del1_a_waiting_answer_stays_marked_as_waiting() -> None:
    answer = Answer(format="homie.answer/1", request_id="r", status="ask", waiting=True)
    fitted = deliver(answer, DeliveryTarget(working_parts=("screen",))).patch_answer
    assert fitted.waiting
    private = DeliveryTarget(working_parts=("screen",), private_answer=True)
    assert deliver(answer, private).patch_answer.waiting
