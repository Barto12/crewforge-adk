"""Configuración central del equipo de agentes, modelos, proyectos y rate-limit."""

from __future__ import annotations

import asyncio
import contextvars
import os
import re
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Carga .env sin sobreescribir variables inyectadas por Cloud Run / entorno
load_dotenv(PROJECT_ROOT / ".env", override=False)
load_dotenv(Path(__file__).resolve().parent / ".env", override=False)

# Compatibilidad si el usuario definió GEMINI_API_KEY en lugar de GOOGLE_API_KEY
if not os.getenv("GOOGLE_API_KEY") and os.getenv("GEMINI_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]

LEAD_MODEL: str = os.getenv("ADK_LEAD_MODEL", "gemini-3.5-flash-lite")
DEV_MODEL: str = os.getenv("ADK_DEV_MODEL", "gemini-3.5-flash-lite")


def _parse_float_env(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(0.0, float(raw))
    except ValueError:
        return default


# En Free Tier el límite suele ser 15 RPM (~1 petición cada 4s). Pon 0 si usas plan de pago.
MIN_REQUEST_INTERVAL_SEC: float = _parse_float_env("ADK_MIN_REQUEST_INTERVAL_SEC", 4.2)

IS_PRODUCTION: bool = (
    os.getenv("CREWFORGE_ENV", "").strip().lower() == "production"
    or bool(os.getenv("K_SERVICE"))
)
AUTH_TOKEN: str = os.getenv("CREWFORGE_AUTH_TOKEN", "").strip()

_workspace_env = os.getenv("DEV_TEAM_WORKSPACE", "workspace_output")
BASE_WORKSPACE_DIR: Path = (
    Path(_workspace_env)
    if Path(_workspace_env).is_absolute()
    else (PROJECT_ROOT / _workspace_env)
).resolve()
BASE_WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)

# Compatibilidad con código previo
WORKSPACE_DIR: Path = BASE_WORKSPACE_DIR

PROJECTS_DIR: Path = BASE_WORKSPACE_DIR / "projects"
_active_project: str = "default"
_current_user_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "crewforge_user_id", default="local-user"
)
_user_active_projects: dict[str, str] = {}

SESSION_DB_PATH: Path = PROJECT_ROOT / ".adk_sessions.db"
SESSION_DB_URL: str = os.getenv(
    "SESSION_DB_URL",
    f"sqlite+aiosqlite:///{SESSION_DB_PATH.as_posix()}",
)
MEMORY_FILE: Path = PROJECT_ROOT / ".crewforge_memory.json"
_docker_sandbox_enabled: bool = os.getenv("ADK_DOCKER_SANDBOX", "false").lower() in {"1", "true", "yes"}


def is_docker_sandbox_enabled() -> bool:
    return _docker_sandbox_enabled


def set_docker_sandbox_enabled(enabled: bool) -> bool:
    global _docker_sandbox_enabled
    _docker_sandbox_enabled = bool(enabled)
    return _docker_sandbox_enabled

_rate_lock: asyncio.Lock | None = None
_last_request_ts: float = 0.0
_rate_wait_listener: Callable[[float], Awaitable[None]] | None = None


def sanitize_project_name(name: str) -> str:
    """Normaliza el nombre de un proyecto a un slug seguro."""
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip().lower()).strip("-_")
    return cleaned or "default"


def get_current_user() -> str:
    return _current_user_var.get()


def set_current_user(user_id: str) -> contextvars.Token[str]:
    clean = user_id.strip() or "local-user"
    return _current_user_var.set(clean)


def _user_base_dir() -> Path:
    uid = get_current_user()
    if uid == "local-user" and not IS_PRODUCTION:
        return BASE_WORKSPACE_DIR
    safe_uid = sanitize_project_name(uid)[:48]
    target = (BASE_WORKSPACE_DIR / "users" / safe_uid).resolve()
    target.mkdir(parents=True, exist_ok=True)
    return target


def get_memory_file() -> Path:
    uid = get_current_user()
    if uid == "local-user" and not IS_PRODUCTION:
        return MEMORY_FILE
    return _user_base_dir() / ".crewforge_memory.json"


def get_active_project() -> str:
    uid = get_current_user()
    if uid == "local-user" and not IS_PRODUCTION:
        return _active_project
    return _user_active_projects.get(uid, "default")


def set_active_project(name: str) -> str:
    """Cambia el proyecto activo dentro del workspace aislado del usuario."""
    global _active_project
    slug = sanitize_project_name(name)
    uid = get_current_user()
    if uid == "local-user" and not IS_PRODUCTION:
        _active_project = slug
    else:
        _user_active_projects[uid] = slug
    get_workspace_dir().mkdir(parents=True, exist_ok=True)
    return slug


def get_workspace_dir() -> Path:
    """Devuelve la ruta absoluta del proyecto activo (aislado por usuario en producción)."""
    base = _user_base_dir()
    proj = get_active_project()
    if proj == "default":
        base.mkdir(parents=True, exist_ok=True)
        return base
    projects_root = PROJECTS_DIR if base == BASE_WORKSPACE_DIR else (base / "projects")
    target = (projects_root / proj).resolve()
    target.mkdir(parents=True, exist_ok=True)
    return target


def list_projects() -> list[str]:
    """Lista los proyectos disponibles del usuario actual."""
    base = _user_base_dir()
    projects_root = PROJECTS_DIR if base == BASE_WORKSPACE_DIR else (base / "projects")
    projects = ["default"]
    if projects_root.exists():
        for entry in sorted(projects_root.iterdir()):
            if entry.is_dir() and not entry.name.startswith("."):
                projects.append(entry.name)
    return projects


def update_runtime_settings(
    lead_model: str | None = None,
    dev_model: str | None = None,
    min_interval_sec: float | None = None,
) -> dict[str, Any]:
    """Permite ajustar parámetros de ejecución en caliente desde la UI."""
    global LEAD_MODEL, DEV_MODEL, MIN_REQUEST_INTERVAL_SEC
    if lead_model and lead_model.strip():
        LEAD_MODEL = lead_model.strip()
    if dev_model and dev_model.strip():
        DEV_MODEL = dev_model.strip()
    if min_interval_sec is not None:
        MIN_REQUEST_INTERVAL_SEC = max(0.0, float(min_interval_sec))
    return {
        "lead_model": LEAD_MODEL,
        "dev_model": DEV_MODEL,
        "min_request_interval_sec": MIN_REQUEST_INTERVAL_SEC,
    }


def set_rate_wait_listener(listener: Callable[[float], Awaitable[None]] | None) -> None:
    global _rate_wait_listener
    _rate_wait_listener = listener


def make_model(
    model_name: str,
    provider_id: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
) -> Any:
    """Crea el modelo ADK para el proveedor activo (Gemini nativo o LiteLlm)."""
    from dev_team.providers import build_adk_model

    return build_adk_model(
        model_name,
        provider_id=provider_id,
        base_url=base_url,
        api_key=api_key,
    )


async def rate_limit_callback(callback_context: Any, llm_request: Any) -> None:
    """Espacia suavemente las llamadas al modelo para evitar errores 429 en Free Tier."""
    global _rate_lock, _last_request_ts
    if MIN_REQUEST_INTERVAL_SEC <= 0:
        return None

    if _rate_lock is None:
        _rate_lock = asyncio.Lock()

    async with _rate_lock:
        now = time.monotonic()
        elapsed = now - _last_request_ts
        if _last_request_ts > 0 and elapsed < MIN_REQUEST_INTERVAL_SEC:
            wait_sec = round(MIN_REQUEST_INTERVAL_SEC - elapsed, 1)
            if _rate_wait_listener is not None and wait_sec >= 0.3:
                try:
                    await _rate_wait_listener(wait_sec)
                except Exception:
                    pass
            await asyncio.sleep(MIN_REQUEST_INTERVAL_SEC - elapsed)
        _last_request_ts = time.monotonic()
    return None
