"""Pruebas unitarias para herramientas de archivos, shell, Kanban y Git."""

from __future__ import annotations

from pathlib import Path

import pytest

from dev_team import config
from dev_team.tools import (
    create_task,
    delete_file,
    git_commit,
    git_init,
    git_status,
    list_files,
    list_tasks,
    read_file,
    replace_in_file,
    run_command,
    update_task,
    write_file,
)


@pytest.fixture
def isolated_workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Aísla el workspace de pruebas en un directorio temporal."""
    monkeypatch.setattr(config, "BASE_WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(config, "_active_project", "default")
    return tmp_path


def test_filesystem_crud_and_path_traversal(isolated_workspace: Path) -> None:
    res = write_file("src/hello.py", "print('hola')\n")
    assert res["status"] == "success"

    read_res = read_file("src/hello.py")
    assert read_res["status"] == "success"
    assert "hola" in read_res["content"]

    rep_res = replace_in_file("src/hello.py", "hola", "mundo")
    assert rep_res["status"] == "success"
    assert "mundo" in read_file("src/hello.py")["content"]

    listed = list_files()
    assert "src/hello.py" in listed["entries"]

    # Bloqueo de path traversal
    escape = write_file("../fuera.txt", "no")
    assert escape["status"] == "error"

    assert delete_file("src/hello.py")["status"] == "success"
    assert read_file("src/hello.py")["status"] == "error"


def test_multi_project_isolation(isolated_workspace: Path) -> None:
    write_file("root_only.txt", "en default")
    config.set_active_project("Proyecto Demo!")
    assert config.get_active_project() == "proyecto-demo"

    write_file("app.py", "x = 1")
    assert "app.py" in list_files()["entries"]
    assert "root_only.txt" not in list_files()["entries"]
    assert "proyecto-demo" in config.list_projects()

    config.set_active_project("default")
    assert "root_only.txt" in list_files()["entries"]
    assert "app.py" not in list_files()["entries"]


def test_kanban_board_crud(isolated_workspace: Path) -> None:
    created = create_task("Diseñar API", "Crear spec", "tech_lead", "high")
    assert created["status"] == "success"
    task_id = created["task"]["id"]
    assert task_id == "TASK-001"

    updated = update_task(task_id, status="in_progress", note="Iniciado")
    assert updated["status"] == "success"
    assert updated["task"]["status"] == "in_progress"
    assert "Iniciado" in updated["task"]["notes"]

    invalid = update_task(task_id, status="estado_falso")
    assert invalid["status"] == "error"

    listed = list_tasks(status_filter="in_progress")
    assert listed["count"] == 1


def test_shell_blocks_dangerous_commands(isolated_workspace: Path) -> None:
    blocked = run_command("rm -rf /")
    assert blocked["status"] == "error"

    ok = run_command("echo adk_ok")
    assert ok["status"] == "success"
    assert "adk_ok" in ok["stdout"]


def test_git_tools_workflow(isolated_workspace: Path) -> None:
    init_res = git_init()
    assert init_res["status"] == "success"

    write_file("README.md", "# Proyecto de prueba\n")
    status_res = git_status()
    assert status_res["status"] == "success"
    assert "README.md" in status_res["stdout"]

    commit_res = git_commit("feat: primer archivo")
    assert commit_res["status"] == "success"


def test_hitl_approval_toggle_and_github_validation(isolated_workspace: Path) -> None:
    from dev_team.tools import (
        github_clone_repo,
        github_create_pr,
        is_hitl_enabled,
        resolve_approval,
        set_hitl_enabled,
    )

    assert is_hitl_enabled() is False
    assert set_hitl_enabled(True) is True
    assert set_hitl_enabled(False) is False

    assert resolve_approval("apr-inexistente", True)["status"] == "not_found"
    assert github_clone_repo("")["status"] == "error"
    assert github_create_pr("", "body")["status"] == "error"

