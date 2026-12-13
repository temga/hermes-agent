"""Chat-time base URL for the bifrost provider honors NEUROSHLYUZ_BASE_URL.

Regression found during the Нейрошлюз migration UI test: the provider profile carried only
the API-key env vars and a static import-time base URL, so
``resolve_api_key_provider_credentials`` fell back to the default gateway even when
NEUROSHLYUZ_BASE_URL was set — onboarding's key probe (which reads the var itself)
passed while every chat request 401'd against the wrong gateway.
"""
from __future__ import annotations

import importlib

from agent.secret_scope import (
    build_profile_secret_scope,
    reset_secret_scope,
    set_secret_scope,
)

importlib.import_module("plugins.model-providers.bifrost")

from hermes_cli.auth import resolve_api_key_provider_credentials
from hermes_cli.config import invalidate_env_cache


def _resolved_base_url() -> str:
    return resolve_api_key_provider_credentials("bifrost")["base_url"]


def test_bifrost_reads_base_url_from_profile_dotenv(tmp_path, monkeypatch):
    """No model.base_url, no os.environ override: the profile's .env decides the URL."""
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    for name in ("NEUROSHLYUZ_BASE_URL", "BIFROST_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / ".env").write_text(
        "NEUROSHLYUZ_API_KEY=sk-test\nNEUROSHLYUZ_BASE_URL=https://gw.example/litellm/v1\n",
        encoding="utf-8",
    )
    invalidate_env_cache()
    assert _resolved_base_url() == "https://gw.example/litellm/v1"


def test_bifrost_normalizes_missing_v1_suffix(monkeypatch):
    monkeypatch.setenv("NEUROSHLYUZ_API_KEY", "sk-test")
    monkeypatch.setenv("NEUROSHLYUZ_BASE_URL", "https://gw.example/litellm")
    assert _resolved_base_url() == "https://gw.example/litellm/v1"


def test_bifrost_base_url_stays_in_served_profile_scope(tmp_path, monkeypatch):
    """Multiplex A→B→A: served profile B gets its own gateway, never launch profile A's."""
    launch = tmp_path / "launch"
    served = tmp_path / "served"
    launch.mkdir()
    served.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(launch))
    monkeypatch.setenv("NEUROSHLYUZ_API_KEY", "sk-test")
    monkeypatch.setenv("NEUROSHLYUZ_BASE_URL", "https://launch-gw.example/v1")
    (served / ".env").write_text(
        "NEUROSHLYUZ_API_KEY=sk-served\nNEUROSHLYUZ_BASE_URL=https://served-gw.example/litellm/v1\n",
        encoding="utf-8",
    )
    invalidate_env_cache()

    assert _resolved_base_url() == "https://launch-gw.example/v1"
    token = set_secret_scope(build_profile_secret_scope(served), profile_home=str(served))
    try:
        assert _resolved_base_url() == "https://served-gw.example/litellm/v1"
    finally:
        reset_secret_scope(token)
    assert _resolved_base_url() == "https://launch-gw.example/v1"
