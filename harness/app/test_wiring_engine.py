"""The engine is built from the settings, and only when it is on (APP-1)."""

from harness.adapters.adk.engine import AdkEngine
from harness.app.engine_settings import EngineSettings
from harness.app.wiring import build_links


def test_app1_the_engine_is_built_only_when_it_is_on() -> None:
    assert build_links(EngineSettings()).engine is None
    on = EngineSettings(kind="adk", model="a-model", own=(("HOMIE_GOOGLE_PROJECT", "a-project"),))
    assert isinstance(build_links(on).engine, AdkEngine)
