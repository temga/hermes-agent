"""A Bifrost gateway set only in config.yaml reaches every Bifrost plugin without touching os.environ.

The LLM provider used to seed ``NEUROSHLYUZ_BASE_URL`` into the process environment at import time, and
the sibling plugins (image gen, web, TTS, STT) read only that variable. The seed broke the import
side-effect invariants (it fired even with no Bifrost configured); each plugin now resolves the URL
itself through its ``_keyresolver``.
"""

from __future__ import annotations

import os

_GATEWAY = "https://eu.router.rove-ai.ru"


def test_config_gateway_reaches_plugins_without_seeding_env(monkeypatch):
    monkeypatch.delenv("NEUROSHLYUZ_BASE_URL", raising=False)
    monkeypatch.delenv("NEUROSHLYUZ_API_KEY", raising=False)
    monkeypatch.setenv("HERMES_CUSTOM_EUGW_API_KEY", "sk-bf-fixture")
    home = os.environ["HERMES_HOME"]
    with open(os.path.join(home, "config.yaml"), "w", encoding="utf-8") as fh:
        fh.write(f"providers:\n  eugw:\n    base_url: {_GATEWAY}/v1\n"
                 "    key_env: HERMES_CUSTOM_EUGW_API_KEY\n")

    from plugins.image_gen.bifrost import BifrostImageGenProvider
    from plugins.web.bifrost.provider import BifrostWebSearchProvider

    assert BifrostImageGenProvider()._resolve_base_url() == _GATEWAY
    assert BifrostWebSearchProvider()._get_client()._base == _GATEWAY
    assert "NEUROSHLYUZ_BASE_URL" not in os.environ


def test_default_mcp_endpoint_is_under_the_litellm_prefix(monkeypatch):
    """The default gateway is LiteLLM behind /litellm/v1; its MCP server lives at /litellm/mcp."""
    from hermes_cli.config import invalidate_env_cache
    from plugins.web.bifrost.provider import BifrostWebSearchProvider

    for name in ("NEUROSHLYUZ_BASE_URL", "BIFROST_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("NEUROSHLYUZ_API_KEY", "sk-test")
    invalidate_env_cache()

    client = BifrostWebSearchProvider()._get_client()
    assert client._url == "https://router.rove-ai.ru/litellm/mcp"


def test_tts_sends_catalog_model_ids_verbatim(tmp_path, monkeypatch):
    """Every listed TTS model id must reach the gateway unchanged (no blind neuraldeep/ prefix)."""
    import io
    import json
    import urllib.request

    from plugins.tts.bifrost import BifrostTTSProvider

    sent_models = []

    def fake_urlopen(req, timeout=None):
        sent_models.append(json.loads(req.data)["model"])
        return io.BytesIO(b"RIFF-audio")

    monkeypatch.setenv("NEUROSHLYUZ_API_KEY", "sk-test")
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    provider = BifrostTTSProvider()
    for entry in provider.list_models():
        provider.synthesize("привет", str(tmp_path / f"{len(sent_models)}.mp3"), model=entry["id"])

    assert sent_models == [entry["id"] for entry in provider.list_models()]
