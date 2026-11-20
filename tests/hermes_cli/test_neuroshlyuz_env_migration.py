"""Pre-rename BIFROST_* .env entries move to NEUROSHLYUZ_* on update; old names still resolve."""

from __future__ import annotations

from hermes_cli.bifrost_edition import migrate_legacy_env
from hermes_cli.config import load_env


def test_legacy_names_move_and_new_value_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    (tmp_path / ".env").write_text(
        "BIFROST_API_KEY=sk-bf-old\nBIFROST_BASE_URL=https://old.example/v1\n"
        "NEUROSHLYUZ_BASE_URL=https://new.example/v1\nOTHER=1\n",
        encoding="utf-8",
    )

    assert migrate_legacy_env() == ["BIFROST_API_KEY", "BIFROST_BASE_URL"]

    env = load_env()
    assert env["NEUROSHLYUZ_API_KEY"] == "sk-bf-old"
    assert env["NEUROSHLYUZ_BASE_URL"] == "https://new.example/v1"
    assert "BIFROST_API_KEY" not in env and "BIFROST_BASE_URL" not in env
    assert env["OTHER"] == "1"
    assert migrate_legacy_env() == []


def test_resolver_still_reads_the_legacy_key(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.delenv("NEUROSHLYUZ_API_KEY", raising=False)
    monkeypatch.setenv("BIFROST_API_KEY", "sk-bf-legacy")
    from plugins.web.bifrost._keyresolver import resolve_bifrost_key

    assert resolve_bifrost_key() == "sk-bf-legacy"
