"""Onboarding validates a Bifrost-edition key against the gateway the plugins use.

A key issued by a LiteLLM proxy placed behind ``NEUROSHLYUZ_BASE_URL`` was probed against the
hard-coded default host and rejected, so onboarding refused a working key.
"""
from __future__ import annotations

import asyncio

import httpx
import pytest

import hermes_cli.web_routers.config_env as mod
from hermes_cli.web_models import EnvVarUpdate


def _validate(monkeypatch, status=200):
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(status, json={"data": []})

    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(mod, "_require_token", lambda request: None)
    body = EnvVarUpdate(key="NEUROSHLYUZ_API_KEY", value="sk-test")
    return asyncio.run(mod.validate_provider_credential(body, request=None)), seen  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "base, expected",
    [
        (None, "https://router.rove-ai.ru/litellm/v1/models"),
        ("https://gw.example/litellm/v1", "https://gw.example/litellm/v1/models"),
        ("https://gw.example/litellm/", "https://gw.example/litellm/v1/models"),
    ],
)
def test_probe_follows_bifrost_base_url(base, expected, monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.delenv("NEUROSHLYUZ_BASE_URL", raising=False)
    if base:
        monkeypatch.setenv("NEUROSHLYUZ_BASE_URL", base)
    out, seen = _validate(monkeypatch)
    assert seen == [expected]
    assert out["ok"] is True


def test_rejected_key_still_blocks_on_custom_gateway(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setenv("NEUROSHLYUZ_BASE_URL", "https://gw.example/litellm/v1")
    out, _ = _validate(monkeypatch, status=401)
    assert out["ok"] is False and out["reachable"] is True


def test_probe_reads_base_url_under_multiplexing(monkeypatch, tmp_path):
    """The Desktop backend serves profiles multiplexed; an unscoped env read raised
    UnscopedSecretError there and onboarding got HTTP 500 instead of a verdict."""
    from agent.secret_scope import reset_multiplex_context, set_multiplex_context

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.delenv("NEUROSHLYUZ_BASE_URL", raising=False)
    (tmp_path / ".env").write_text("NEUROSHLYUZ_BASE_URL=https://gw.example/litellm/v1\n", encoding="utf-8")
    token = set_multiplex_context(True)
    try:
        out, seen = _validate(monkeypatch)
    finally:
        reset_multiplex_context(token)
    assert seen == ["https://gw.example/litellm/v1/models"]
    assert out["ok"] is True
