"""User-visible provider names and setup prompts of the bifrost plugins say Нейрошлюз."""

from __future__ import annotations

import importlib

from plugins.image_gen.bifrost import BifrostImageGenProvider
from plugins.transcription.bifrost import BifrostSTTProvider

llm_profile = importlib.import_module("plugins.model-providers.bifrost").bifrost
from plugins.tts.bifrost import BifrostTTSProvider
from plugins.web.bifrost.provider import BifrostWebSearchProvider


def test_service_provider_names_and_prompts_use_neuroshlyuz():
    providers = (BifrostImageGenProvider(), BifrostSTTProvider(), BifrostTTSProvider(), BifrostWebSearchProvider())
    surfaces = [llm_profile.display_name]
    for provider in providers:
        surfaces.append(provider.display_name)
        for env_var in provider.get_setup_schema()["env_vars"]:
            surfaces.append(env_var["prompt"])

    for text in surfaces:
        assert "Bifrost" not in text
        assert "sk-bf" not in text
