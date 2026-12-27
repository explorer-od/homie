"""Startup item confirmation and provider-neutral engine settings tests (R5, R13)."""

import json
import subprocess
import sys
from pathlib import Path

from harness.app.engine_settings import load_engine
from harness.app.owner import switch_on
from harness.app.test_engine_support import HOME, SHOP, Trial

OTHER = "home-other"


def test_reg1_startup_changed_receiver_and_two_homes(tmp_path: Path) -> None:
    """Changed manifests stay disabled on startup; unchanged confirmed homes resume."""
    trial = Trial(tmp_path)
    trial.runtime.registry.install(OTHER, SHOP)
    assert trial.runtime.registry.switch_on(OTHER, SHOP.id)

    unchanged = tmp_path / "unchanged.json"
    unchanged.write_text(json.dumps(SHOP.model_dump()), encoding="utf-8")

    changed_data = SHOP.model_dump()
    changed_data["abilities"][0]["receiver"] = "different receiver"
    changed = tmp_path / "changed.json"
    changed.write_text(json.dumps(changed_data), encoding="utf-8")

    switch_on(trial.runtime.registry, HOME, [changed])
    switch_on(trial.runtime.registry, OTHER, [unchanged])

    assert not trial.runtime.registry.is_enabled(HOME, SHOP.id)
    assert trial.runtime.registry.is_enabled(OTHER, SHOP.id)


def test_reg1_restart_disabled_item_and_unchanged_confirmed_item(tmp_path: Path) -> None:
    """Unattended startup preserves disabled items as off and unchanged confirmed items as on."""
    trial = Trial(tmp_path)
    manifest = tmp_path / "shop.json"
    manifest.write_text(json.dumps(SHOP.model_dump()), encoding="utf-8")

    # Home A explicitly switches SHOP off before restart.
    assert trial.runtime.registry.switch_off(HOME, SHOP.id)
    # Home B has SHOP installed and confirmed enabled.
    trial.runtime.registry.install(OTHER, SHOP)
    assert trial.runtime.registry.switch_on(OTHER, SHOP.id)

    switch_on(trial.runtime.registry, HOME, [manifest])
    switch_on(trial.runtime.registry, OTHER, [manifest])

    assert not trial.runtime.registry.is_enabled(HOME, SHOP.id)
    assert trial.runtime.registry.is_enabled(OTHER, SHOP.id)


def test_app1_second_provider_keeps_its_own_setting() -> None:
    """A registered non-Google provider keeps its own settings with no HOMIE_GOOGLE_PROJECT."""
    env = {
        "HOMIE_ENGINE": "local",
        "HOMIE_ENGINE_MODEL": "local-7b",
        "HOMIE_LOCAL_ENDPOINT": "http://127.0.0.1:11434",
        "HOMIE_ENGINE_PRICE_IN": "1",
        "HOMIE_ENGINE_PRICE_OUT": "2",
    }
    loaded = load_engine(env, kinds={"local": ("HOMIE_LOCAL_ENDPOINT",)})
    assert loaded.kind == "local"
    assert loaded.model == "local-7b"
    assert not hasattr(loaded, "project")
    assert loaded.setting("HOMIE_LOCAL_ENDPOINT") == "http://127.0.0.1:11434"


def test_app1_provider_settings_in_fresh_process() -> None:
    """A second provider loads identically before and after importing app settings."""
    script = (
        "from harness.app.engine_settings import load_engine\n"
        "env = {\n"
        "  'HOMIE_ENGINE': 'local',\n"
        "  'HOMIE_ENGINE_MODEL': 'local-7b',\n"
        "  'HOMIE_LOCAL_KEY': 'k1',\n"
        "  'HOMIE_ENGINE_PRICE_IN': '1',\n"
        "  'HOMIE_ENGINE_PRICE_OUT': '2',\n"
        "}\n"
        "kinds = {'local': ('HOMIE_LOCAL_KEY',)}\n"
        "before = load_engine(env, kinds=kinds)\n"
        "import harness.app.settings\n"
        "after = load_engine(env, kinds=kinds)\n"
        "assert before == after\n"
        "assert before.setting('HOMIE_LOCAL_KEY') == 'k1'\n"
        "assert not hasattr(before, 'project')\n"
        "assert not hasattr(after, 'project')\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=False
    )
    assert res.returncode == 0, res.stderr
