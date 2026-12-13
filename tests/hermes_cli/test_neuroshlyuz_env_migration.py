"""Pre-rename BIFROST_* .env entries move to NEUROSHLYUZ_* on update; old names still resolve."""

from __future__ import annotations

from pathlib import Path

from agent.secret_scope import load_env_file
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


def test_migrate_env_file_preserves_live_key_over_quoted_empty_placeholder(tmp_path):
    """NEUROSHLYUZ_API_KEY="" is empty, not a value: BIFROST_API_KEY must move, never drop."""
    from agent.secret_scope import load_env_file
    from hermes_cli.bifrost_edition import _migrate_env_file

    env = tmp_path / ".env"
    env.write_text('BIFROST_API_KEY=sk-live\nNEUROSHLYUZ_API_KEY=""\nOTHER=1\n', encoding="utf-8")

    assert _migrate_env_file(env) == ["BIFROST_API_KEY"]

    parsed = load_env_file(env)
    assert parsed["NEUROSHLYUZ_API_KEY"] == "sk-live"
    assert "BIFROST_API_KEY" not in parsed
    assert parsed["OTHER"] == "1"
    assert _migrate_env_file(env) == []


def test_migrate_env_file_handles_export_spaces_bom_and_latin1(tmp_path):
    """Hand-edited .env files (export, KEY = value, Notepad BOM, cp1251 comments) migrate cleanly."""
    from agent.secret_scope import load_env_file
    from hermes_cli.bifrost_edition import _migrate_env_file

    env = tmp_path / ".env"
    raw = (
        "# комментарий\n"
        "export BIFROST_API_KEY = sk-quoted\n"
        "BIFROST_BASE_URL=https://old.example/v1\n"
    ).encode("cp1251")
    env.write_bytes(b"\xef\xbb\xbf" + raw)

    assert _migrate_env_file(env) == ["BIFROST_API_KEY", "BIFROST_BASE_URL"]

    parsed = load_env_file(env)
    assert parsed["NEUROSHLYUZ_API_KEY"] == "sk-quoted"
    assert parsed["NEUROSHLYUZ_BASE_URL"] == "https://old.example/v1"
    assert not any(k.startswith("BIFROST_") for k in parsed)


def test_update_hook_migrates_env_in_every_profile(tmp_path, monkeypatch):
    """``hermes update`` runs the rename for each real profile home, not only the launch one."""
    import hermes_cli.update_cmd_maint as maint

    default_home = tmp_path / ".hermes"
    work_home = default_home / "profiles" / "work"
    default_home.mkdir()
    work_home.mkdir(parents=True)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("HERMES_HOME", str(default_home))
    monkeypatch.setattr("hermes_cli.profiles.seed_profile_skills", lambda *a, **k: {})

    (default_home / ".env").write_text(
        'BIFROST_API_KEY=sk-default\nNEUROSHLYUZ_API_KEY=""\n', encoding="utf-8",
    )
    (work_home / ".env").write_text("BIFROST_IMAGE_MODEL=gpt-image-1\n", encoding="utf-8")
    (work_home / "config.yaml").write_text("model: auto\n", encoding="utf-8")

    maint._sync_profiles_after_update()

    default_env = load_env_file(default_home / ".env")
    work_env = load_env_file(work_home / ".env")
    assert default_env["NEUROSHLYUZ_API_KEY"] == "sk-default"
    assert "BIFROST_API_KEY" not in default_env
    assert work_env["NEUROSHLYUZ_IMAGE_MODEL"] == "gpt-image-1"
    assert "BIFROST_IMAGE_MODEL" not in work_env
