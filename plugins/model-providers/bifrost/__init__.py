"""Нейрошлюз — model-provider profile.

Routes all LLM requests through the Нейрошлюз gateway endpoint.
One key gives access to the models available to it, with centralized
rate limits, budgets, and logging.

Environment variables:
    NEUROSHLYUZ_API_KEY   — gateway API key, required
    NEUROSHLYUZ_BASE_URL  — gateway URL (default: https://router.rove-ai.ru/litellm/v1)

The gateway API is fully OpenAI Chat-Completions compatible; the only
hook override resolves the base URL per request from the profile scope.
"""

from __future__ import annotations

import os

from providers import register_provider
from providers.base import ProviderProfile

from ._keyresolver import (
    _CANONICAL_ENV,
    _DEFAULT_BASE_URL_V1,
    _LEGACY_BASE_URL_ENV,
    _LEGACY_ENV,
    _custom_key_names,
    _env,
    resolve_bifrost_base_url,
)


# Provider discovery imports this module and must read no config (upstream b4d8e4c332: a config
# backend that refuses reads raises SystemExit and would take the whole provider catalog down).
# So the import looks only at the environment and .env; the config.yaml ``providers:`` lookup in
# _keyresolver stays with the sibling Bifrost plugins, which run it at call time.
def _env_only_key() -> str:
    """NEUROSHLYUZ_API_KEY, else the first ``HERMES_CUSTOM_*_API_KEY`` holding an sk-bf-* key."""
    key = _env(_CANONICAL_ENV) or _env(_LEGACY_ENV)
    if key:
        return key
    for name in sorted(_custom_key_names()):
        value = _env(name)
        if value.startswith("sk-bf-"):
            return value
    return ""


def _env_only_base_url() -> str:
    """NEUROSHLYUZ_BASE_URL (with /v1 appended when missing), else the default gateway."""
    url = (_env("NEUROSHLYUZ_BASE_URL") or _env(_LEGACY_BASE_URL_ENV)).rstrip("/")
    if not url:
        return _DEFAULT_BASE_URL_V1
    return url if url.endswith("/v1") else url + "/v1"


# Seed NEUROSHLYUZ_API_KEY so the core key resolver (which reads the profile's env_vars) finds a key
# the user saved under a custom-provider name (e.g. HERMES_CUSTOM_ROVE_API_KEY). Never while
# multiplexing: os.environ is shared by every served profile, and there is no profile scope to
# resolve against at import. The base URL is never seeded.
from agent.secret_scope import is_multiplex_active

if not is_multiplex_active() and not os.environ.get(_CANONICAL_ENV):
    _seeded = _env_only_key()
    if _seeded:
        os.environ[_CANONICAL_ENV] = _seeded

_DEFAULT_BASE_URL = _env_only_base_url()

# Curated model list, in preference order — the full catalog is dynamic (the gateway
# publishes 26 aliases across upstreams) and each key reaches only part of it. The silent
# default (onboarding, /api/model/recommended-default) is the first entry the key's live
# /v1/models listing carries, so every id here must exist in that listing. "auto" leads:
# the gateway picks the upstream model itself. Users can set any model id in config.yaml
# and it will be passed through to the gateway.
_FALLBACK_MODELS = (
    "auto",
    "Mid",
    "neuraldeep/qwen3.8-27b",
    "qwen3.8-flash-next-ru",
    "neuraldeep/qwen3.6-35b-a3b-noreason",
    "Small",
)

bifrost = ProviderProfile(
    name="bifrost",
    aliases=("bf", "gateway"),
    env_vars=("NEUROSHLYUZ_API_KEY", "BIFROST_API_KEY", "NEUROSHLYUZ_BASE_URL"),
    display_name="Нейрошлюз",
    description=(
        "Нейрошлюз — единый шлюз: LLM, image gen, search. "
        "Один ключ для всех сервисов."
    ),
    signup_url="https://router.rove-ai.ru",
    # Default when NEUROSHLYUZ_BASE_URL is unset; runtime_base_url (patched below) resolves
    # the effective URL per request from the serving profile's scope, not at import time.
    base_url=_DEFAULT_BASE_URL,
    fallback_models=_FALLBACK_MODELS,
    # Non-reasoning model for background/aux text tasks (compression, session
    # search, title generation, etc.). NOT used for vision — see below.
    default_aux_model="neuraldeep/qwen3.6-35b-a3b-noreason",
    supports_vision=True,
)


def _bifrost_default_vision_model() -> str | None:
    """Return a vision-capable model for the Bifrost gateway.

    The main chat model (e.g. turbocloud/GLM-5.2) is text-only —
    sending image input to it produces a cryptic upstream error. This
    override routes vision auto-detect to a known multimodal model so
    ``auxiliary.vision.provider: auto`` works out of the box.
    """
    return "neuraldeep/qwen3.8-27b"


def _bifrost_runtime_base_url(*, api_key: str, default: str, env_url: str) -> str:
    """Resolve the gateway URL per request through the scope-aware keyresolver.

    The generic registry path (provider_env_base_url) reads raw os.getenv, which neither
    sees a served profile's .env under multiplex nor borrows the launch profile's scope;
    resolve_bifrost_base_url() reads the active profile scope, normalizes /v1, and falls
    back to the default gateway."""
    return resolve_bifrost_base_url()


# Patch the hooks onto the profile instance. ProviderProfile.default_vision_model and
# runtime_base_url are overridable methods; we set them per-instance so the auto-detect
# chain in auxiliary_client._resolve_provider_vision_default() and the credential
# resolution in hermes_cli.auth.resolve_api_key_provider_credentials() pick them up.
bifrost.default_vision_model = _bifrost_default_vision_model
bifrost.runtime_base_url = _bifrost_runtime_base_url

register_provider(bifrost)
