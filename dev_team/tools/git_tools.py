"""Herramientas seguras de Git local confinadas al proyecto activo."""

from __future__ import annotations

import subprocess
from typing import Any

from dev_team.config import get_workspace_dir

MAX_GIT_OUTPUT = 10_000


def _run_git(args: list[str]) -> dict[str, Any]:
    cwd = get_workspace_dir()
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=30,
        )
        return {
            "status": "success" if completed.returncode == 0 else "failed",
            "exit_code": completed.returncode,
            "stdout": completed.stdout[:MAX_GIT_OUTPUT],
            "stderr": completed.stderr[:MAX_GIT_OUTPUT],
        }
    except FileNotFoundError:
        return {"status": "error", "message": "Git no está instalado o no está en PATH."}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def git_init() -> dict[str, Any]:
    """Inicializa un repositorio Git en el proyecto activo si todavía no existe."""
    cwd = get_workspace_dir()
    if (cwd / ".git").exists():
        return {"status": "success", "message": "El repositorio Git ya estaba inicializado."}
    res = _run_git(["init"])
    if res["status"] == "success":
        _run_git(["config", "user.name", "ADK Dev Team"])
        _run_git(["config", "user.email", "adk-team@local.dev"])
        gi = cwd / ".gitignore"
        if not gi.exists():
            gi.write_text(
                ".crewforge_checkpoints.json\n.env\n__pycache__/\n.venv/\n*.pyc\n",
                encoding="utf-8",
            )
    return res


def git_status() -> dict[str, Any]:
    """Muestra el estado actual del repositorio Git del proyecto activo."""
    return _run_git(["status", "--short", "--branch"])


def git_diff(file_path: str = "") -> dict[str, Any]:
    """Muestra los cambios pendientes (diff) en el repositorio Git del proyecto activo.

    Args:
        file_path: Ruta relativa opcional para limitar el diff a un solo archivo.
    """
    args = ["diff"]
    if file_path.strip():
        args.extend(["--", file_path.strip()])
    return _run_git(args)


def git_commit(message: str) -> dict[str, Any]:
    """Agrega los cambios del proyecto activo y crea un commit local.

    Args:
        message: Mensaje descriptivo del commit (ej. 'feat: agregar pipeline de entrenamiento').
    """
    clean_msg = message.strip()
    if not clean_msg:
        return {"status": "error", "message": "El mensaje de commit no puede estar vacío."}

    cwd = get_workspace_dir()
    if not (cwd / ".git").exists():
        init_res = git_init()
        if init_res["status"] != "success":
            return init_res

    add_res = _run_git(["add", "-A"])
    if add_res["status"] != "success":
        return add_res

    return _run_git(["commit", "-m", clean_msg])
