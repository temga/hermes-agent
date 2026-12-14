"""Bifrost macOS bundle smoke wrapper: proxy env export and cleanup."""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _stage_wrapper(tmp_path: Path, stub_body: str) -> tuple[Path, dict[str, str]]:
    repo = tmp_path / "repo"
    bifrost = repo / "scripts/bifrost"
    install = repo / "tests/install"
    bifrost.mkdir(parents=True)
    install.mkdir(parents=True)
    for name in ("bundle-smoke-macos.sh", "blackhole_proxy.py"):
        shutil.copy2(ROOT / "scripts/bifrost" / name, bifrost / name)
    (install / "macos-bundle-smoke.sh").write_text(
        f"#!/usr/bin/env bash\nset -euo pipefail\n{stub_body}\n", encoding="utf-8"
    )
    artifact = tmp_path / "fixture.dmg"
    artifact.write_bytes(b"fixture")
    env = {k: v for k, v in os.environ.items() if k not in {"NO_PROXY", "no_proxy"}}
    return bifrost / "bundle-smoke-macos.sh", {**env, "ARTIFACT": str(artifact)}


def _run_wrapper(script: Path, artifact: Path, env: dict[str, str], tmp_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "bash", str(script),
            "--artifact", str(artifact), "--arch", "arm64",
            "--commit", "a" * 40,
            "--work", str(tmp_path / "work"), "--out", str(tmp_path / "out"),
        ],
        env=env, capture_output=True, text=True, timeout=30, check=False,
    )


@pytest.mark.platforms("posix")
def test_wrapper_exports_proxy_env_without_ambient_no_proxy(tmp_path: Path) -> None:
    witness = tmp_path / "proxy-env.txt"
    script, env = _stage_wrapper(
        tmp_path,
        'printf "%s\\n%s\\n%s\\n" "${HTTPS_PROXY:-}" "${NO_PROXY:-}" "${no_proxy:-}" > "$WITNESS"',
    )
    result = _run_wrapper(script, Path(env["ARTIFACT"]), {**env, "WITNESS": str(witness)}, tmp_path)
    assert result.returncode == 0, result.stderr
    https_proxy, no_proxy, no_proxy_lower = witness.read_text(encoding="utf-8-sig").splitlines()
    assert https_proxy.startswith("http://127.0.0.1:")
    assert no_proxy == no_proxy_lower == "127.0.0.1,localhost,::1"

    port = int(https_proxy.rsplit(":", 1)[1])
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))


@pytest.mark.platforms("posix")
def test_wrapper_propagates_inner_smoke_failure(tmp_path: Path) -> None:
    script, env = _stage_wrapper(tmp_path, "exit 7")
    result = _run_wrapper(script, Path(env["ARTIFACT"]), env, tmp_path)
    assert result.returncode == 7, result.stderr
