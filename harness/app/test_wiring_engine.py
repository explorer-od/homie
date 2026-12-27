"""The engine is built from the settings, and only when it is on (APP-1)."""

from collections.abc import Mapping

from harness.adapters.adk.engine import AdkEngine
from harness.app import wiring
from harness.app.engine_settings import EngineSettings
from harness.app.wiring import build_links
from harness.ports.engine import EnginePort, FakeEngine


def test_app1_the_engine_is_built_only_when_it_is_on() -> None:
    assert build_links(EngineSettings()).engine is None
    on = EngineSettings(kind="adk", model="a-model", own=(("HOMIE_GOOGLE_PROJECT", "a-project"),))
    assert isinstance(build_links(on).engine, AdkEngine)


def test_app1_second_provider_built_from_registered_factory() -> None:
    seen: list[tuple[str, dict[str, str]]] = []
    fake = FakeEngine()

    def _build_local(model: str, own: Mapping[str, str]) -> EnginePort:
        seen.append((model, dict(own)))
        return fake

    settings = EngineSettings(kind="local", model="local-7b", own=(("HOMIE_LOCAL_KEY", "k1"),))
    links = build_links(settings, engine_factories={"local": _build_local})
    assert links.engine is fake
    assert seen == [("local-7b", {"HOMIE_LOCAL_KEY": "k1"})]
    assert not hasattr(wiring, "AdkEngine")
