"""Pruebas de seguridad y endurecimiento previo a Google Cloud Run."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from dev_team import config
from dev_team.harness import create_checkpoint, list_checkpoints, rollback_checkpoint
from dev_team.providers import validate_custom_base_url
from dev_team.tools import read_file, write_file
from web_ui.server import _extract_safe_zip, app


def test_env_example_has_no_literal_secret() -> None:
    env_example = (config.PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "AIza" not in env_example
    assert "AQ.Ab8" not in env_example
    assert "GOOGLE_API_KEY=tu_api_key_de_google_ai_studio" in env_example


def test_filesystem_blocks_git_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "BASE_WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(config, "_active_project", "default")

    res = write_file(".git/hooks/pre-commit", "#!/bin/sh\necho pwned\n")
    assert res["status"] == "error"
    assert ".git" in res["message"]


def test_ssrf_blocks_cloud_metadata_and_prod_private_ips(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError):
        validate_custom_base_url("http://169.254.169.254/computeMetadata/v1/")
    with pytest.raises(ValueError):
        validate_custom_base_url("http://metadata.google.internal/computeMetadata/v1/")

    # En producción bloquea localhost y exige HTTPS
    import dev_team.providers as prov

    monkeypatch.setattr(prov, "IS_PRODUCTION", True)
    with pytest.raises(ValueError):
        validate_custom_base_url("http://127.0.0.1:11434/v1")
    with pytest.raises(ValueError):
        validate_custom_base_url("http://api.deepseek.com/v1")
    assert validate_custom_base_url("https://api.deepseek.com/v1") == "https://api.deepseek.com/v1"


def test_safe_zip_blocks_git_hooks_and_path_traversal(tmp_path: Path) -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("ok/hello.py", "print('ok')\n")
        zf.writestr(".git/hooks/post-checkout", "echo evil")
        zf.writestr("../escape.txt", "nope")

    res = _extract_safe_zip(buf.getvalue(), tmp_path)
    assert res["extracted_count"] == 1
    assert res["files"] == ["ok/hello.py"]
    assert not (tmp_path / ".git" / "hooks" / "post-checkout").exists()


def test_rollback_preserves_checkpoints_metadata(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "BASE_WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(config, "_active_project", "default")

    write_file("main.py", "VERSION = 1\n")
    cp1 = create_checkpoint("v1")
    assert cp1["status"] == "success"

    write_file("main.py", "VERSION = 2\n")
    cp2 = create_checkpoint("v2")
    assert cp2["status"] == "success"
    assert list_checkpoints()["count"] == 2

    rb = rollback_checkpoint(cp1["checkpoint"]["id"])
    assert rb["status"] == "success"
    assert "VERSION = 1" in read_file("main.py")["content"]
    # .crewforge_checkpoints.json NO debe borrarse tras rollback
    assert list_checkpoints()["count"] == 2


def test_health_and_readiness_routes_exist() -> None:
    paths = {getattr(r, "path", "") for r in app.routes}
    assert "/healthz" in paths
    assert "/readyz" in paths


def test_prod_shell_allowlist_blocks_arbitrary_commands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import dev_team.tools.shell as shell_mod

    monkeypatch.setattr(config, "BASE_WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(config, "_active_project", "default")
    monkeypatch.setattr(shell_mod, "IS_PRODUCTION", True)

    assert shell_mod.run_command("curl https://evil.example")["status"] == "error"
    assert shell_mod.run_command("pytest; whoami")["status"] == "error"
    assert shell_mod.run_command("python -c 'print(1)'")["status"] == "error"


def test_per_user_workspace_isolation_and_ip_rate_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from web_ui.server import _check_ip_rate_limit, _ip_hits_general, _ip_hits_heavy

    monkeypatch.setattr(config, "BASE_WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(config, "IS_PRODUCTION", True)

    tok_a = config.set_current_user("visitor-alpha")
    try:
        write_file("secret.txt", "solo alpha")
        assert read_file("secret.txt")["content"] == "solo alpha"
    finally:
        config._current_user_var.reset(tok_a)

    tok_b = config.set_current_user("visitor-beta")
    try:
        assert read_file("secret.txt")["status"] == "error"
    finally:
        config._current_user_var.reset(tok_b)

    # Rate limit por IP en endpoints pesados (25 req/min)
    _ip_hits_general.clear()
    _ip_hits_heavy.clear()
    for _ in range(25):
        assert _check_ip_rate_limit("203.0.113.9", "/api/files/upload") is True
    assert _check_ip_rate_limit("203.0.113.9", "/api/files/upload") is False


