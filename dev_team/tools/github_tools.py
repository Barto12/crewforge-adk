"""Herramientas seguras de integración con GitHub (vía gh CLI) en el proyecto activo."""

from __future__ import annotations

import re
import subprocess
from typing import Any

from dev_team.config import get_workspace_dir

MAX_GH_OUTPUT = 10_000


def _run_gh(args: list[str], cwd_override: str | None = None) -> dict[str, Any]:
    cwd = cwd_override or str(get_workspace_dir())
    try:
        completed = subprocess.run(
            ["gh", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return {
            "status": "success" if completed.returncode == 0 else "failed",
            "exit_code": completed.returncode,
            "stdout": completed.stdout[:MAX_GH_OUTPUT],
            "stderr": completed.stderr[:MAX_GH_OUTPUT],
        }
    except FileNotFoundError:
        return {
            "status": "error",
            "message": (
                "GitHub CLI ('gh') no está instalado o no está en PATH. "
                "Instálalo desde https://cli.github.com/ y ejecuta 'gh auth login'."
            ),
        }
    except subprocess.TimeoutExpired:
        return {"status": "error", "message": "El comando de GitHub excedió 60s."}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def github_clone_repo(repo: str, target_dir: str = "") -> dict[str, Any]:
    """Clona un repositorio de GitHub dentro del proyecto activo.

    Args:
        repo: Repositorio en formato 'owner/name' o URL HTTPS de GitHub.
        target_dir: Subcarpeta opcional dentro del proyecto activo.
    """
    clean_repo = repo.strip()
    if not clean_repo:
        return {"status": "error", "message": "Debes especificar 'owner/repo'."}

    args = ["repo", "clone", clean_repo]
    if target_dir.strip():
        safe_dir = re.sub(r"[^a-zA-Z0-9._-]+", "-", target_dir.strip()).strip(".-")
        if not safe_dir:
            return {"status": "error", "message": "Nombre de subcarpeta inválido."}
        args.append(safe_dir)
    return _run_gh(args)


def github_create_branch(branch_name: str) -> dict[str, Any]:
    """Crea y activa una rama Git dentro del proyecto activo.

    Args:
        branch_name: Nombre de la rama (ej. 'feat/habit-tracker').
    """
    clean = re.sub(r"[^a-zA-Z0-9/_-]+", "-", branch_name.strip()).strip("/")
    if not clean:
        return {"status": "error", "message": "Nombre de rama inválido."}
    cwd = str(get_workspace_dir())
    try:
        completed = subprocess.run(
            ["git", "checkout", "-b", clean],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=20,
        )
        return {
            "status": "success" if completed.returncode == 0 else "failed",
            "branch": clean,
            "stdout": completed.stdout[:MAX_GH_OUTPUT],
            "stderr": completed.stderr[:MAX_GH_OUTPUT],
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def github_list_issues(repo: str, limit: int = 10) -> dict[str, Any]:
    """Lista issues abiertos de un repositorio de GitHub.

    Args:
        repo: Repositorio en formato 'owner/name'.
        limit: Número máximo de issues a listar (1 a 30).
    """
    clean_repo = repo.strip()
    if not clean_repo:
        return {"status": "error", "message": "Debes especificar 'owner/repo'."}
    safe_limit = max(1, min(int(limit), 30))
    return _run_gh(
        [
            "issue",
            "list",
            "--repo",
            clean_repo,
            "--limit",
            str(safe_limit),
            "--json",
            "number,title,state,labels",
        ]
    )


def github_create_pr(title: str, body: str, base: str = "main") -> dict[str, Any]:
    """Crea un Pull Request en GitHub desde la rama actual del proyecto activo.

    Args:
        title: Título del Pull Request.
        body: Descripción detallada de los cambios y pruebas.
        base: Rama destino (por defecto 'main').
    """
    if not title.strip():
        return {"status": "error", "message": "El título del PR no puede estar vacío."}
    return _run_gh(
        [
            "pr",
            "create",
            "--title",
            title.strip(),
            "--body",
            body.strip() or "Cambios generados por CrewForge.",
            "--base",
            base.strip() or "main",
        ]
    )
