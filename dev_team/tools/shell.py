"""Herramienta para ejecutar comandos y pruebas dentro del proyecto activo (local o Docker)."""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from typing import Any

from dev_team.config import IS_PRODUCTION, get_workspace_dir, is_docker_sandbox_enabled

MAX_OUTPUT_CHARS = 12_000

SHELL_META_CHARS = (";", "|", "&", "$", "`", ">", "<", "\n", "\r")
ALLOWED_PROD_PYTHON_MODULES = {"pytest", "unittest", "py_compile"}

BLOCKED_PATTERNS = (
    "rm -rf /",
    "del /f /s /q c:",
    "format ",
    "shutdown",
    "restart-computer",
    "mkfs",
)


def run_command(command: str, timeout_seconds: int = 60) -> dict[str, Any]:
    """Ejecuta un comando de terminal dentro del directorio del proyecto activo.

    Si el modo Docker Sandbox está activo, corre el comando dentro de un contenedor
    aislado sin red (--network=none) montando únicamente el proyecto activo.

    Args:
        command: Comando a ejecutar en la terminal.
        timeout_seconds: Tiempo máximo de espera en segundos (máximo 180).

    Returns:
        Diccionario con exit_code, stdout y stderr.
    """
    lowered = command.lower().strip()
    if any(pattern in lowered for pattern in BLOCKED_PATTERNS):
        return {
            "status": "error",
            "message": "Comando bloqueado por política de seguridad.",
        }

    safe_timeout = max(5, min(timeout_seconds, 180))
    cwd = get_workspace_dir()

    allow_shell_prod = os.getenv("ADK_ALLOW_SHELL_IN_PROD", "false").lower() in {"1", "true", "yes"}
    if IS_PRODUCTION and not allow_shell_prod and not is_docker_sandbox_enabled():
        if any(ch in command for ch in SHELL_META_CHARS):
            return {
                "status": "error",
                "message": "Operadores de shell bloqueados en producción (Cloud Run).",
            }
        try:
            tokens = shlex.split(command)
        except ValueError:
            return {"status": "error", "message": "Sintaxis de comando inválida."}
        if not tokens:
            return {"status": "error", "message": "Comando vacío."}

        cmd_argv: list[str] | None = None
        if tokens[0] == "pytest":
            cmd_argv = [sys.executable, "-m", "pytest", *tokens[1:]]
        elif (
            tokens[0] in {"python", "python3"}
            and len(tokens) >= 3
            and tokens[1] == "-m"
            and tokens[2] in ALLOWED_PROD_PYTHON_MODULES
        ):
            cmd_argv = [sys.executable, "-m", tokens[2], *tokens[3:]]

        if cmd_argv is None:
            return {
                "status": "error",
                "message": (
                    "En producción (Cloud Run) solo se permiten comandos de verificación "
                    "(pytest, python -m pytest, python -m unittest, python -m py_compile)."
                ),
            }

        try:
            scrubbed_env = {
                "PATH": os.environ.get("PATH", ""),
                "HOME": str(cwd),
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": str(cwd),
            }
            if os.name == "nt" and "SYSTEMROOT" in os.environ:
                scrubbed_env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]

            completed = subprocess.run(
                cmd_argv,
                cwd=str(cwd),
                shell=False,
                env=scrubbed_env,
                capture_output=True,
                text=True,
                timeout=min(safe_timeout, 30),
            )
            return {
                "status": "success" if completed.returncode == 0 else "failed",
                "sandbox": "prod-allowlist",
                "exit_code": completed.returncode,
                "stdout": completed.stdout[:MAX_OUTPUT_CHARS],
                "stderr": completed.stderr[:MAX_OUTPUT_CHARS],
            }
        except subprocess.TimeoutExpired:
            return {
                "status": "error",
                "message": f"El comando excedió el tiempo límite de {safe_timeout}s.",
            }
        except Exception as exc:
            return {"status": "error", "message": str(exc)}

    if is_docker_sandbox_enabled():
        docker_cmd = [
            "docker",
            "run",
            "--rm",
            "--network=none",
            "--memory=512m",
            "--cpus=1",
            "-v",
            f"{cwd}:/workspace",
            "-w",
            "/workspace",
            "python:3.12-slim",
            "sh",
            "-c",
            command,
        ]
        try:
            completed = subprocess.run(
                docker_cmd,
                capture_output=True,
                text=True,
                timeout=safe_timeout,
            )
            return {
                "status": "success" if completed.returncode == 0 else "failed",
                "sandbox": "docker",
                "exit_code": completed.returncode,
                "stdout": completed.stdout[:MAX_OUTPUT_CHARS],
                "stderr": completed.stderr[:MAX_OUTPUT_CHARS],
            }
        except FileNotFoundError:
            return {
                "status": "error",
                "sandbox": "docker",
                "message": "Docker Sandbox está activo pero 'docker' no está instalado o no está en PATH.",
            }
        except subprocess.TimeoutExpired:
            return {
                "status": "error",
                "sandbox": "docker",
                "message": f"El comando en Docker excedió el límite de {safe_timeout}s.",
            }
        except Exception as exc:
            return {"status": "error", "sandbox": "docker", "message": str(exc)}

    try:
        completed = subprocess.run(
            command,
            cwd=str(cwd),
            shell=True,
            capture_output=True,
            text=True,
            timeout=safe_timeout,
        )
        return {
            "status": "success" if completed.returncode == 0 else "failed",
            "sandbox": "local",
            "exit_code": completed.returncode,
            "stdout": completed.stdout[:MAX_OUTPUT_CHARS],
            "stderr": completed.stderr[:MAX_OUTPUT_CHARS],
        }
    except subprocess.TimeoutExpired:
        return {
            "status": "error",
            "message": f"El comando excedió el tiempo límite de {safe_timeout}s.",
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}
