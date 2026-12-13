"""Harness estilo Replit: Checkpoints con rollback, Auto-Verify y Live App Preview."""

from __future__ import annotations

import json
import py_compile
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

from dev_team.config import IS_PRODUCTION, get_workspace_dir
from dev_team.tools.git_tools import git_init

PREVIEW_PORT = 8090
_preview_proc: subprocess.Popen[str] | None = None
_preview_cmd: str = ""
_preview_project: str = ""
_preview_logs: deque[str] = deque(maxlen=150)


def _checkpoints_file() -> Path:
    return get_workspace_dir() / ".crewforge_checkpoints.json"


def _load_checkpoints() -> list[dict[str, Any]]:
    cf = _checkpoints_file()
    if not cf.exists():
        return []
    try:
        return json.loads(cf.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def _save_checkpoints(items: list[dict[str, Any]]) -> None:
    cf = _checkpoints_file()
    cf.parent.mkdir(parents=True, exist_ok=True)
    cf.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


def create_checkpoint(label: str) -> dict[str, Any]:
    """Crea un checkpoint (snapshot Git) del proyecto activo para permitir rollback en 1 clic.

    Args:
        label: Descripción breve del hito (ej. 'Requisitos aprobados' o 'API + tests en verde').
    """
    clean_label = label.strip() or "Checkpoint automático"
    cwd = get_workspace_dir()
    if not (cwd / ".git").exists():
        init_res = git_init()
        if init_res["status"] != "success":
            return init_res

    checkpoints = _load_checkpoints()
    cp_id = f"cp-{len(checkpoints) + 1:03d}"

    # Asegura que .crewforge_checkpoints.json esté ignorado por Git para sobrevivir a git reset
    gi = cwd / ".gitignore"
    gi_text = gi.read_text(encoding="utf-8", errors="replace") if gi.exists() else ""
    if ".crewforge_checkpoints.json" not in gi_text:
        gi.write_text(
            (gi_text.rstrip() + "\n.crewforge_checkpoints.json\n").lstrip("\n"),
            encoding="utf-8",
        )

    try:
        add_res = subprocess.run(
            ["git", "add", "-A"],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=20,
        )
        if add_res.returncode != 0:
            return {"status": "error", "message": add_res.stderr or "Error en git add."}

        commit = subprocess.run(
            ["git", "commit", "--allow-empty", "-m", f"[{cp_id}] {clean_label}"],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=20,
        )
        if commit.returncode != 0:
            return {"status": "error", "message": commit.stderr or "No se pudo crear el checkpoint."}

        rev = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"status": "error", "message": f"Error ejecutando Git: {exc}"}
    commit_hash = rev.stdout.strip() or "HEAD"

    entry = {
        "id": cp_id,
        "label": clean_label,
        "commit": commit_hash,
        "timestamp": time.strftime("%H:%M:%S"),
    }
    checkpoints.insert(0, entry)
    _save_checkpoints(checkpoints)
    return {"status": "success", "checkpoint": entry}


def list_checkpoints() -> dict[str, Any]:
    """Lista los checkpoints guardados del proyecto activo."""
    items = _load_checkpoints()
    return {"status": "success", "count": len(items), "checkpoints": items}


def rollback_checkpoint(checkpoint_id: str) -> dict[str, Any]:
    """Restaura el proyecto activo al estado exacto de un checkpoint previo.

    Args:
        checkpoint_id: ID del checkpoint (ej. 'cp-001').
    """
    checkpoints = _load_checkpoints()
    target = next((c for c in checkpoints if c["id"] == checkpoint_id), None)
    if target is None:
        return {"status": "error", "message": f"No se encontró el checkpoint '{checkpoint_id}'."}

    cwd = get_workspace_dir()
    try:
        res = subprocess.run(
            ["git", "reset", "--hard", target["commit"]],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"status": "error", "message": f"Error al hacer rollback: {exc}"}
    if res.returncode != 0:
        return {"status": "error", "message": res.stderr or "Error al hacer rollback."}

    # Asegura que el archivo de checkpoints permanezca intacto tras git reset
    _save_checkpoints(checkpoints)
    return {
        "status": "success",
        "rolled_back_to": target,
        "stdout": res.stdout.strip(),
    }


def verify_project() -> dict[str, Any]:
    """Ejecuta el harness de verificación automática (sintaxis Python + pytest + artefactos).

    Úsalo antes de cerrar una tarea o crear un checkpoint final para detectar errores
    y auto-corregirlos (self-healing).
    """
    cwd = get_workspace_dir()
    checks: list[dict[str, Any]] = []
    overall_ok = True

    # 1. Verificación de sintaxis Python en todos los .py del proyecto
    py_files = [
        p
        for p in cwd.rglob("*.py")
        if not any(part in {".git", ".venv", "__pycache__", "projects"} for part in p.relative_to(cwd).parts)
    ]
    syntax_errors: list[str] = []
    for pf in py_files:
        try:
            py_compile.compile(str(pf), doraise=True)
        except py_compile.PyCompileError as exc:
            syntax_errors.append(f"{pf.relative_to(cwd).as_posix()}: {exc.msg}")

    if py_files:
        if syntax_errors:
            overall_ok = False
            checks.append(
                {
                    "name": f"Sintaxis Python ({len(py_files)} archivos)",
                    "status": "failed",
                    "details": "\n".join(syntax_errors[:10]),
                }
            )
        else:
            checks.append(
                {
                    "name": f"Sintaxis Python ({len(py_files)} archivos)",
                    "status": "passed",
                    "details": "Todos los archivos compilan sin errores de sintaxis.",
                }
            )
    else:
        checks.append(
            {
                "name": "Sintaxis Python",
                "status": "skipped",
                "details": "Sin archivos .py en el proyecto activo.",
            }
        )

    # 2. Pruebas automatizadas con pytest (si hay tests)
    test_files = [
        p
        for p in py_files
        if p.name.startswith("test_") or p.name.endswith("_test.py")
    ]
    if test_files:
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=60,
        )
        ok = completed.returncode == 0
        if not ok:
            overall_ok = False
        checks.append(
            {
                "name": f"Suite pytest ({len(test_files)} archivos)",
                "status": "passed" if ok else "failed",
                "details": (completed.stdout + "\n" + completed.stderr).strip()[:3000],
            }
        )
    else:
        checks.append(
            {
                "name": "Suite pytest",
                "status": "skipped",
                "details": "No se encontraron archivos test_*.py todavía.",
            }
        )

    # 3. Revisión rápida de documentación y DevOps
    has_readme = (cwd / "README.md").is_file()
    has_docker = (cwd / "Dockerfile").is_file()
    checks.append(
        {
            "name": "Documentación & DevOps",
            "status": "passed" if (has_readme or has_docker) else "info",
            "details": f"README.md: {'sí' if has_readme else 'no'} · Dockerfile: {'sí' if has_docker else 'no'}",
        }
    )

    return {
        "status": "passed" if overall_ok else "failed",
        "passed": overall_ok,
        "checks": checks,
    }


def detect_run_command(cwd: Path) -> str | None:
    """Detecta automáticamente cómo arrancar el proyecto generado para Live Preview."""
    # 1. Buscar aplicación FastAPI
    for candidate in ("main.py", "app.py", "src/main.py", "src/app.py", "app/main.py"):
        p = cwd / candidate
        if p.is_file():
            text = p.read_text(encoding="utf-8", errors="replace")
            if "FastAPI(" in text:
                mod = candidate[:-3].replace("/", ".")
                return f"{sys.executable} -m uvicorn {mod}:app --host 127.0.0.1 --port {PREVIEW_PORT}"

    # 2. Sitio web estático (index.html)
    for html_dir in (".", "public", "static", "dist", "src"):
        if (cwd / html_dir / "index.html").is_file():
            if html_dir == ".":
                return f"{sys.executable} -m http.server {PREVIEW_PORT} --bind 127.0.0.1"
            return f"{sys.executable} -m http.server {PREVIEW_PORT} --bind 127.0.0.1 --directory {html_dir}"

    return None


def _drain_preview_logs(proc: subprocess.Popen[str]) -> None:
    if proc.stdout is None:
        return
    try:
        for line in proc.stdout:
            _preview_logs.append(line.rstrip("\r\n"))
    except Exception:
        pass


def start_preview(custom_command: str = "") -> dict[str, Any]:
    """Arranca la aplicación generada en el puerto de Live Preview (8090)."""
    global _preview_proc, _preview_cmd, _preview_project
    if IS_PRODUCTION:
        return {
            "status": "error",
            "message": (
                "Live Preview en puerto 8090 está deshabilitado en producción (Cloud Run solo expone un puerto HTTP)."
            ),
        }
    stop_preview()

    cwd = get_workspace_dir()
    cmd = custom_command.strip() or detect_run_command(cwd)
    if not cmd:
        return {
            "status": "error",
            "message": (
                "No se detectó un servidor web automático (FastAPI o index.html). "
                "Puedes indicar un comando personalizado (ej. 'python -m http.server 8090')."
            ),
        }

    _preview_logs.clear()
    try:
        _preview_proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        _preview_cmd = cmd
        _preview_project = cwd.name
        threading.Thread(target=_drain_preview_logs, args=(_preview_proc,), daemon=True).start()
        time.sleep(0.9)
        if _preview_proc.poll() is not None:
            logs_text = "\n".join(_preview_logs)
            return {
                "status": "error",
                "message": f"El proceso terminó inmediatamente (exit {_preview_proc.returncode}).",
                "logs": logs_text[:4000],
            }
        return {
            "status": "running",
            "url": f"http://127.0.0.1:{PREVIEW_PORT}",
            "command": cmd,
            "pid": _preview_proc.pid,
            "logs": list(_preview_logs),
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def get_preview_logs() -> dict[str, Any]:
    """Devuelve los logs recientes capturados del proceso Live Preview."""
    running = _preview_proc is not None and _preview_proc.poll() is None
    exit_code = None if running else (_preview_proc.returncode if _preview_proc is not None else None)
    return {
        "running": running,
        "exit_code": exit_code,
        "command": _preview_cmd,
        "logs": list(_preview_logs),
    }


def stop_preview() -> dict[str, Any]:
    """Detiene el servidor de Live Preview si está corriendo."""
    global _preview_proc, _preview_cmd
    if _preview_proc is not None:
        try:
            _preview_proc.terminate()
            _preview_proc.wait(timeout=3)
        except Exception:
            try:
                _preview_proc.kill()
            except Exception:
                pass
        _preview_proc = None
        _preview_cmd = ""
    return {"status": "stopped"}


def get_preview_status() -> dict[str, Any]:
    """Devuelve el estado actual del servidor de Live Preview."""
    running = _preview_proc is not None and _preview_proc.poll() is None
    return {
        "running": running,
        "url": f"http://127.0.0.1:{PREVIEW_PORT}" if running else None,
        "command": _preview_cmd if running else "",
        "project": _preview_project if running else "",
        "detected_command": detect_run_command(get_workspace_dir()),
    }
