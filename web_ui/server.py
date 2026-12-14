"""CrewForge — Servidor FastAPI: SSE, SQLite/Cloud SQL, métricas, HITL, Git y BYOK.

Created by DevNexAI.com · By Nazir Rosas
"""

from __future__ import annotations

import asyncio
import hmac
import io
import json
import os
import time
import uuid
import zipfile
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncGenerator

import uvicorn
from fastapi import FastAPI, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from google.adk.memory import InMemoryMemoryService
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.genai import types
from pydantic import BaseModel

from dev_team import config as team_config
from dev_team.agent import adk_app, root_agent
from dev_team.harness import (
    create_checkpoint,
    get_preview_logs,
    get_preview_status,
    list_checkpoints,
    rollback_checkpoint,
    start_preview,
    stop_preview,
    verify_project,
)
from dev_team.presets import apply_preset, get_active_preset, list_presets
from dev_team.providers import (
    get_active_provider,
    get_custom_base_url,
    get_dev_provider,
    get_provider_info,
    list_providers,
    normalize_model_for_provider,
    set_active_provider,
    set_custom_base_url,
    set_dev_provider,
)
from dev_team.tools import (
    cancel_pending_approvals,
    delete_memory,
    git_diff,
    git_status,
    is_hitl_enabled,
    list_files,
    list_memories,
    list_tasks,
    read_file,
    resolve_approval,
    run_command,
    save_memory,
    set_approval_listener,
    set_hitl_enabled,
    write_file,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"

TEAM_ROSTER = [
    {
        "id": "engineering_manager",
        "label": "Engineering Manager",
        "short": "EM",
        "tier": "Liderazgo",
        "parent": None,
        "specialty": "Gestión, alcance, priorización y entrega final",
        "color": "#6366f1",
    },
    {
        "id": "business_analyst",
        "label": "Business Analyst",
        "short": "BA",
        "tier": "Producto",
        "parent": "engineering_manager",
        "specialty": "Historias de usuario y docs/requirements.md",
        "color": "#ec4899",
    },
    {
        "id": "tech_lead",
        "label": "Tech Lead",
        "short": "TL",
        "tier": "Arquitectura",
        "parent": "engineering_manager",
        "specialty": "docs/architecture.md, delegación, Git/GitHub y Code Review",
        "color": "#8b5cf6",
    },
    {
        "id": "senior_dev_1",
        "label": "Senior Dev 1",
        "short": "SR1",
        "tier": "Ingeniería",
        "parent": "tech_lead",
        "specialty": "Core, lógica de negocio y persistencia",
        "color": "#06b6d4",
    },
    {
        "id": "senior_dev_2",
        "label": "Senior Dev 2",
        "short": "SR2",
        "tier": "Ingeniería",
        "parent": "tech_lead",
        "specialty": "APIs, interfaces (CLI/Web), seguridad",
        "color": "#14b8a6",
    },
    {
        "id": "junior_dev_1",
        "label": "Junior Dev 1",
        "short": "JR1",
        "tier": "Ingeniería",
        "parent": "tech_lead",
        "specialty": "Módulos acotados, helpers y bugfixes",
        "color": "#22c55e",
    },
    {
        "id": "junior_dev_2",
        "label": "Junior Dev 2",
        "short": "JR2",
        "tier": "QA & Docs",
        "parent": "tech_lead",
        "specialty": "Pruebas unitarias/integración y README",
        "color": "#84cc16",
    },
    {
        "id": "devops_engineer",
        "label": "DevOps Engineer",
        "short": "OPS",
        "tier": "Infraestructura",
        "parent": "tech_lead",
        "specialty": "Docker, CI/CD (GitHub Actions), GitHub PRs y despliegue",
        "color": "#f97316",
    },
    {
        "id": "qa_review_loop",
        "label": "QA Loop (Auto)",
        "short": "QA",
        "tier": "Verificación",
        "parent": "tech_lead",
        "specialty": "LoopAgent: ejecuta tests, corrige fallos y re-verifica",
        "color": "#eab308",
    },
]

TEAM_EDGES = [
    {"from": a["parent"], "to": a["id"]}
    for a in TEAM_ROSTER
    if a["parent"] is not None
]

@asynccontextmanager
async def _lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    yield
    stop_preview()
    cancel_pending_approvals()


app = FastAPI(title="CrewForge", lifespan=_lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

_session_service: DatabaseSessionService | None = None
_memory_service = InMemoryMemoryService()
_runner: Runner | None = None
_active_aborts: dict[str, asyncio.Event] = {}
_byok_run_lock = asyncio.Lock()

MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_ZIP_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_PROJECT_STORAGE_BYTES = 50 * 1024 * 1024
MAX_ZIP_FILES = 500

RATE_WINDOW_SEC = 60.0
RATE_LIMIT_GENERAL = 120
RATE_LIMIT_HEAVY = 25
HEAVY_PREFIXES = ("/api/chat/stream", "/api/files/upload", "/api/settings")
_ip_hits_general: dict[str, deque[float]] = defaultdict(deque)
_ip_hits_heavy: dict[str, deque[float]] = defaultdict(deque)


def _check_ip_rate_limit(client_ip: str, path: str) -> bool:
    now = time.monotonic()
    cutoff = now - RATE_WINDOW_SEC
    q = _ip_hits_general[client_ip]
    while q and q[0] < cutoff:
        q.popleft()
    if len(q) >= RATE_LIMIT_GENERAL:
        return False
    q.append(now)

    if any(path.startswith(p) for p in HEAVY_PREFIXES):
        hq = _ip_hits_heavy[client_ip]
        while hq and hq[0] < cutoff:
            hq.popleft()
        if len(hq) >= RATE_LIMIT_HEAVY:
            return False
        hq.append(now)
    return True


def _dir_size_bytes(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    for item in path.rglob("*"):
        if item.is_file():
            try:
                total += item.stat().st_size
            except OSError:
                pass
    return total


@app.middleware("http")
async def security_and_auth_middleware(request: Request, call_next: Any) -> Any:
    path = request.url.path
    if path.startswith("/api/"):
        forwarded = request.headers.get("x-forwarded-for", "")
        client_ip = (
            forwarded.split(",")[0].strip()
            if forwarded
            else (request.client.host if request.client else "unknown")
        )
        if not _check_ip_rate_limit(client_ip, path):
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": "60"},
                content={
                    "status": "error",
                    "message": "Demasiadas solicitudes desde esta IP. Intenta de nuevo en 1 minuto.",
                },
            )

    if team_config.AUTH_TOKEN and path.startswith("/api/"):
        auth_header = request.headers.get("authorization", "")
        token = (
            auth_header[7:].strip()
            if auth_header.lower().startswith("bearer ")
            else request.headers.get("x-crewforge-token", "").strip()
        )
        if not token or not hmac.compare_digest(token, team_config.AUTH_TOKEN):
            return JSONResponse(
                status_code=401,
                content={"status": "error", "message": "No autorizado. Proporciona un token válido."},
            )

    req_uid = _resolve_user_id(
        request.headers.get("x-goog-authenticated-user-email"),
        request.headers.get("x-user-id"),
    )
    user_token = team_config.set_current_user(req_uid)
    try:
        response = await call_next(request)
    finally:
        team_config._current_user_var.reset(user_token)

    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Content-Security-Policy",
        (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'self'"
        ),
    )
    return response


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz() -> dict[str, Any]:
    return {
        "status": "ready",
        "env": "production" if team_config.IS_PRODUCTION else "development",
        "session_storage": "postgresql" if "postgres" in team_config.SESSION_DB_URL.lower() else "sqlite",
    }


def get_session_service() -> DatabaseSessionService:
    global _session_service
    if _session_service is None:
        _session_service = DatabaseSessionService(db_url=team_config.SESSION_DB_URL)
    return _session_service


def get_runner() -> Runner:
    global _runner
    if _runner is None:
        _runner = Runner(
            app=adk_app,
            session_service=get_session_service(),
            memory_service=_memory_service,
            auto_create_session=True,
        )
    return _runner


def _apply_models_to_tree(
    agent: Any,
    lead_model: str,
    dev_model: str,
    provider_id: str | None = None,
    dev_provider_id: str | None = None,
    base_url: str | None = None,
    lead_api_key: str | None = None,
    dev_api_key: str | None = None,
) -> None:
    """Actualiza modelo y proveedor (incluyendo routing híbrido) en todo el árbol."""
    dev_names = {"junior_dev_1", "junior_dev_2", "qa_runner"}
    if hasattr(agent, "model") and agent.model is not None:
        is_dev = agent.name in dev_names
        target_model = dev_model if is_dev else lead_model
        target_prov = (dev_provider_id or provider_id) if is_dev else provider_id
        target_key = dev_api_key if is_dev else lead_api_key
        agent.model = team_config.make_model(
            target_model,
            provider_id=target_prov,
            base_url=base_url,
            api_key=target_key,
        )
    for child in getattr(agent, "sub_agents", []) or []:
        _apply_models_to_tree(
            child,
            lead_model,
            dev_model,
            provider_id=provider_id,
            dev_provider_id=dev_provider_id,
            base_url=base_url,
            lead_api_key=lead_api_key,
            dev_api_key=dev_api_key,
        )


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default-session"
    user_id: str = "local-user"


class StopRequest(BaseModel):
    session_id: str


class ProjectSelectRequest(BaseModel):
    name: str


class SettingsRequest(BaseModel):
    provider: str | None = None
    dev_provider: str | None = None
    custom_base_url: str | None = None
    lead_model: str | None = None
    dev_model: str | None = None
    min_request_interval_sec: float | None = None
    hitl_enabled: bool | None = None
    docker_sandbox_enabled: bool | None = None
    preset: str | None = None


class CheckpointRequest(BaseModel):
    label: str = "Checkpoint manual"


class PreviewStartRequest(BaseModel):
    command: str = ""


class ApprovalDecisionRequest(BaseModel):
    approved: bool
    feedback: str = ""


class FileSaveRequest(BaseModel):
    path: str
    content: str


class ConsoleRunRequest(BaseModel):
    command: str


class MemoryCreateRequest(BaseModel):
    category: str = "general"
    content: str


class PresetSelectRequest(BaseModel):
    preset_id: str


class ReportRequest(BaseModel):
    total_tokens: int = 0
    cached_tokens: int = 0
    handoffs: list[dict[str, Any]] = []


def _resolve_user_id(
    iap_email: str | None = None,
    header_user: str | None = None,
    fallback: str = "local-user",
) -> str:
    """Detecta identidad corporativa desde Google Cloud IAP o cabecera X-User-Id."""
    if iap_email and iap_email.strip():
        return iap_email.strip().replace("accounts.google.com:", "")
    if header_user and header_user.strip():
        return header_user.strip()
    return fallback


def _sse_event(event_type: str, payload: dict[str, Any]) -> str:
    return f"event: {event_type}\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


def _normalize_graph_agent(author: str) -> str:
    if author in {"qa_runner", "qa_reviewer"}:
        return "qa_review_loop"
    if author == "parallel_core_dev":
        return "senior_dev_1"
    if author == "parallel_devops_eng":
        return "devops_engineer"
    return author


def _extract_event_messages(events: list[Any]) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    for ev in events or []:
        content = getattr(ev, "content", None)
        if not content or not getattr(content, "parts", None):
            continue
        texts = [p.text for p in content.parts if getattr(p, "text", None)]
        combined = "".join(texts).strip()
        if not combined:
            continue
        role = getattr(content, "role", "model")
        author = getattr(ev, "author", None) or ("user" if role == "user" else "engineering_manager")
        messages.append(
            {
                "role": "user" if role == "user" or author == "user" else "agent",
                "agent": _normalize_graph_agent(author),
                "text": combined,
            }
        )
    return messages


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/status")
async def get_status(
    x_goog_authenticated_user_email: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> dict[str, Any]:
    active_prov = get_active_provider()
    prov_info = get_provider_info(active_prov)
    env_key = os.getenv(prov_info["env_var"], "").strip()
    configured = (not prov_info["requires_key"]) or (bool(env_key) and not env_key.startswith("tu_api_key"))
    db_backend = "postgresql" if "postgres" in team_config.SESSION_DB_URL.lower() else "sqlite"
    return {
        "api_key_configured": configured,
        "active_provider": active_prov,
        "dev_provider": get_dev_provider(),
        "custom_base_url": get_custom_base_url(),
        "provider_env_var": prov_info["env_var"],
        "lead_model": team_config.LEAD_MODEL,
        "dev_model": team_config.DEV_MODEL,
        "min_request_interval_sec": team_config.MIN_REQUEST_INTERVAL_SEC,
        "hitl_enabled": is_hitl_enabled(),
        "docker_sandbox_enabled": team_config.is_docker_sandbox_enabled(),
        "active_preset": get_active_preset(),
        "active_project": team_config.get_active_project(),
        "workspace": str(team_config.get_workspace_dir()),
        "session_storage": db_backend,
        "user_id": _resolve_user_id(x_goog_authenticated_user_email, x_user_id),
    }


@app.get("/api/providers")
async def get_providers_api() -> dict[str, Any]:
    return {
        "active": get_active_provider(),
        "dev_provider": get_dev_provider(),
        "custom_base_url": get_custom_base_url(),
        "providers": list_providers(),
    }


@app.get("/api/harness/checkpoints")
async def get_checkpoints_api() -> dict[str, Any]:
    return await asyncio.to_thread(list_checkpoints)


@app.post("/api/harness/checkpoints")
async def create_checkpoint_api(req: CheckpointRequest) -> dict[str, Any]:
    return await asyncio.to_thread(create_checkpoint, req.label)


@app.post("/api/harness/rollback/{checkpoint_id}")
async def rollback_checkpoint_api(checkpoint_id: str) -> dict[str, Any]:
    return await asyncio.to_thread(rollback_checkpoint, checkpoint_id)


@app.post("/api/harness/verify")
async def verify_project_api() -> dict[str, Any]:
    return await asyncio.to_thread(verify_project)


@app.get("/api/harness/preview")
async def preview_status_api() -> dict[str, Any]:
    return await asyncio.to_thread(get_preview_status)


@app.get("/api/harness/preview/logs")
async def preview_logs_api() -> dict[str, Any]:
    return await asyncio.to_thread(get_preview_logs)


@app.post("/api/harness/preview/start")
async def preview_start_api(req: PreviewStartRequest) -> dict[str, Any]:
    if team_config.IS_PRODUCTION:
        raise HTTPException(
            status_code=403,
            detail="Live Preview en puerto 8090 está deshabilitado en producción (Cloud Run).",
        )
    return await asyncio.to_thread(start_preview, req.command)


@app.post("/api/harness/preview/stop")
async def preview_stop_api() -> dict[str, Any]:
    return await asyncio.to_thread(stop_preview)


def _extract_safe_zip(data: bytes, root: Path) -> dict[str, Any]:
    extracted: list[str] = []
    total_size = 0
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        infos = [m for m in zf.infolist() if not m.is_dir()]
        if len(infos) > MAX_ZIP_FILES:
            raise HTTPException(status_code=400, detail=f"ZIP supera el límite de {MAX_ZIP_FILES} archivos.")
        for member in infos:
            # Rechaza symlinks Unix en archivos ZIP
            if (member.external_attr >> 16) & 0o170000 == 0o120000:
                continue
            target = (root / member.filename).resolve()
            if root not in target.parents:
                continue
            rel_parts = target.relative_to(root).parts
            if any(part == ".git" for part in rel_parts):
                continue
            total_size += member.file_size
            if total_size > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise HTTPException(status_code=400, detail="ZIP excede el tamaño descomprimido máximo (50 MB).")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(member))
            extracted.append(target.relative_to(root).as_posix())
    return {"extracted_count": len(extracted), "files": extracted[:50]}


@app.post("/api/files/upload")
async def upload_project_file(file: UploadFile = File(...)) -> dict[str, Any]:
    """Sube un archivo de contexto (o extrae un .zip seguro sin symlinks ni .git/) al proyecto activo."""
    raw_name = Path(file.filename or "archivo.txt").name
    safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in raw_name).strip("._") or "archivo.txt"
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="El archivo supera el límite de 15 MB.")

    root = team_config.get_workspace_dir().resolve()
    current_usage = await asyncio.to_thread(_dir_size_bytes, root / "uploads")
    if current_usage + len(data) > MAX_PROJECT_STORAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="El proyecto superó el límite de almacenamiento de archivos subidos (50 MB).",
        )
    if safe_name.lower().endswith(".zip"):
        try:
            res = await asyncio.to_thread(_extract_safe_zip, data, root)
        except zipfile.BadZipFile:
            raise HTTPException(status_code=400, detail="Archivo ZIP corrupto o inválido.")
        return {"status": "success", "kind": "zip", "filename": safe_name, **res}

    dest = (root / "uploads" / safe_name).resolve()
    if root not in dest.parents:
        raise HTTPException(status_code=400, detail="Ruta inválida.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    await asyncio.to_thread(dest.write_bytes, data)
    rel = dest.relative_to(root).as_posix()
    return {"status": "success", "kind": "file", "path": rel, "bytes": len(data)}


@app.get("/api/project/deploy-guide")
async def get_deploy_guide() -> dict[str, Any]:
    """Genera comandos listos para copiar de GitHub Push y Google Cloud Run."""
    project = team_config.get_active_project()
    service_name = f"crewforge-{project}" if project != "default" else "crewforge-app"
    workspace = str(team_config.get_workspace_dir())
    cloud_run_cmd = (
        f'gcloud run deploy {service_name} --source "{workspace}" '
        f"--region us-central1 --allow-unauthenticated --memory 1Gi --timeout 300"
    )
    github_cmd = (
        f'cd "{workspace}"\n'
        f"git init\n"
        f"git add -A\n"
        f'git commit -m "feat: entrega inicial desde CrewForge"\n'
        f"gh repo create {service_name} --private --source=. --push"
    )
    return {
        "status": "success",
        "project": project,
        "service_name": service_name,
        "cloud_run_cmd": cloud_run_cmd,
        "github_cmd": github_cmd,
    }


@app.get("/api/presets")
async def get_presets_api() -> dict[str, Any]:
    return {"active": get_active_preset(), "presets": list_presets()}


@app.post("/api/presets/select")
async def select_preset_api(req: PresetSelectRequest) -> dict[str, Any]:
    return apply_preset(req.preset_id, root_agent)


@app.get("/api/memories")
async def get_memories_api(category: str = "") -> dict[str, Any]:
    return list_memories(category=category)


@app.post("/api/memories")
async def create_memory_api(req: MemoryCreateRequest) -> dict[str, Any]:
    return save_memory(req.category, req.content)


@app.delete("/api/memories/{memory_id}")
async def delete_memory_api(memory_id: str) -> dict[str, Any]:
    return delete_memory(memory_id)


@app.get("/api/team")
async def get_team() -> dict[str, Any]:
    return {"team": TEAM_ROSTER, "edges": TEAM_EDGES}


@app.get("/api/sessions")
async def list_saved_sessions(
    user_id: str | None = None,
    x_goog_authenticated_user_email: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> dict[str, Any]:
    effective_uid = _resolve_user_id(
        x_goog_authenticated_user_email, x_user_id, fallback=user_id or "local-user"
    )
    try:
        svc = get_session_service()
        resp = await svc.list_sessions(app_name="dev_team", user_id=effective_uid)
        sessions_out: list[dict[str, Any]] = []
        for s in sorted(
            resp.sessions,
            key=lambda x: getattr(x, "last_update_time", 0.0) or 0.0,
            reverse=True,
        )[:30]:
            sessions_out.append(
                {
                    "session_id": s.id,
                    "preview": s.id,
                    "last_update_time": getattr(s, "last_update_time", 0.0),
                }
            )
        return {"status": "success", "sessions": sessions_out}
    except Exception as exc:
        return {"status": "error", "sessions": [], "message": str(exc)}


@app.get("/api/sessions/{session_id}")
async def get_saved_session(
    session_id: str,
    user_id: str | None = None,
    x_goog_authenticated_user_email: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> dict[str, Any]:
    effective_uid = _resolve_user_id(
        x_goog_authenticated_user_email, x_user_id, fallback=user_id or "local-user"
    )
    try:
        svc = get_session_service()
        session = await svc.get_session(
            app_name="dev_team", user_id=effective_uid, session_id=session_id
        )
        if session is None:
            return {"status": "not_found", "messages": []}
        return {
            "status": "success",
            "session_id": session_id,
            "messages": _extract_event_messages(getattr(session, "events", [])),
        }
    except Exception as exc:
        return {"status": "error", "messages": [], "message": str(exc)}


@app.delete("/api/sessions/{session_id}")
async def delete_saved_session(
    session_id: str,
    user_id: str | None = None,
    x_goog_authenticated_user_email: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> dict[str, Any]:
    effective_uid = _resolve_user_id(
        x_goog_authenticated_user_email, x_user_id, fallback=user_id or "local-user"
    )
    try:
        svc = get_session_service()
        await svc.delete_session(app_name="dev_team", user_id=effective_uid, session_id=session_id)
        return {"status": "success", "session_id": session_id}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


@app.get("/api/projects")
async def get_projects() -> dict[str, Any]:
    return {
        "active": team_config.get_active_project(),
        "projects": team_config.list_projects(),
    }


@app.post("/api/projects/select")
async def select_project(req: ProjectSelectRequest) -> dict[str, Any]:
    active = team_config.set_active_project(req.name)
    return {
        "status": "success",
        "active": active,
        "projects": team_config.list_projects(),
        "workspace": str(team_config.get_workspace_dir()),
    }


@app.get("/api/project/export")
async def export_project_zip() -> StreamingResponse:
    project_name = team_config.get_active_project()
    root = team_config.get_workspace_dir().resolve()
    skip_projects = project_name == "default"

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in sorted(root.rglob("*")):
            if not item.is_file():
                continue
            rel_parts = item.relative_to(root).parts
            if any(p in {".git", "__pycache__", ".venv", "node_modules"} for p in rel_parts):
                continue
            if skip_projects and rel_parts and rel_parts[0] == "projects":
                continue
            if item.name == ".gitkeep":
                continue
            zf.write(item, arcname=item.relative_to(root).as_posix())

    buffer.seek(0)
    filename = f"{project_name}-workspace.zip"
    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/settings")
async def update_settings(req: SettingsRequest) -> dict[str, Any]:
    if req.provider:
        set_active_provider(req.provider)
    if req.dev_provider is not None:
        set_dev_provider(req.dev_provider)

    active_prov = get_active_provider()
    dev_prov = get_dev_provider()
    if (
        (active_prov == "custom" or dev_prov == "custom")
        and req.custom_base_url is not None
        and req.custom_base_url.strip()
    ):
        try:
            set_custom_base_url(req.custom_base_url)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    lead_norm = normalize_model_for_provider(req.lead_model or team_config.LEAD_MODEL, active_prov)
    dev_norm = normalize_model_for_provider(req.dev_model or team_config.DEV_MODEL, dev_prov)

    updated = team_config.update_runtime_settings(
        lead_model=lead_norm,
        dev_model=dev_norm,
        min_interval_sec=req.min_request_interval_sec,
    )
    if req.hitl_enabled is not None:
        set_hitl_enabled(req.hitl_enabled)
    if req.docker_sandbox_enabled is not None:
        team_config.set_docker_sandbox_enabled(req.docker_sandbox_enabled)
    if req.preset:
        apply_preset(req.preset, root_agent)
    _apply_models_to_tree(
        root_agent,
        updated["lead_model"],
        updated["dev_model"],
        provider_id=active_prov,
        dev_provider_id=dev_prov,
        base_url=get_custom_base_url(),
    )
    return {
        "status": "success",
        "active_provider": active_prov,
        "dev_provider": dev_prov,
        "custom_base_url": get_custom_base_url(),
        "hitl_enabled": is_hitl_enabled(),
        "docker_sandbox_enabled": team_config.is_docker_sandbox_enabled(),
        "active_preset": get_active_preset(),
        **updated,
    }


@app.post("/api/approvals/{approval_id}")
async def submit_approval(approval_id: str, req: ApprovalDecisionRequest) -> dict[str, Any]:
    return resolve_approval(approval_id, approved=req.approved, feedback=req.feedback)


@app.get("/api/git/status")
async def get_git_status_api() -> dict[str, Any]:
    return await asyncio.to_thread(git_status)


@app.get("/api/git/diff")
async def get_git_diff_api(file_path: str = "") -> dict[str, Any]:
    return await asyncio.to_thread(git_diff, file_path)


@app.get("/api/board")
async def get_board() -> dict[str, Any]:
    return list_tasks()


@app.get("/api/files")
async def get_files() -> dict[str, Any]:
    return list_files()


@app.get("/api/file")
async def get_file_content(
    path: str = Query(..., description="Ruta relativa en el proyecto activo"),
) -> dict[str, Any]:
    return read_file(path)


@app.post("/api/file")
async def save_file_content(req: FileSaveRequest) -> dict[str, Any]:
    return write_file(req.path, req.content)


@app.post("/api/console/run")
async def run_console_command(req: ConsoleRunRequest) -> dict[str, Any]:
    allow_prod = os.getenv("ADK_ALLOW_CONSOLE_IN_PROD", "false").lower() in {"1", "true", "yes"}
    if team_config.IS_PRODUCTION and not allow_prod:
        raise HTTPException(
            status_code=403,
            detail="La consola libre está deshabilitada en producción (Cloud Run). Usa ADK_ALLOW_CONSOLE_IN_PROD=true solo detrás de IAP.",
        )
    return await asyncio.to_thread(run_command, req.command)


@app.post("/api/project/report")
async def export_executive_report(req: ReportRequest) -> PlainTextResponse:
    project = team_config.get_active_project()
    files_res = list_files()
    board_res = list_tasks()
    req_doc = read_file("docs/requirements.md")
    arch_doc = read_file("docs/architecture.md")
    cache_pct = (
        round((req.cached_tokens / req.total_tokens) * 100)
        if req.total_tokens > 0
        else 0
    )

    lines = [
        f"# Reporte Ejecutivo — CrewForge ({project})",
        "",
        "## Resumen de Ejecución",
        f"- **Proyecto:** `{project}`",
        f"- **Preset activo:** `{get_active_preset()}`",
        f"- **Modelo:** `{team_config.LEAD_MODEL}`",
        f"- **Tokens totales:** {req.total_tokens:,} (Ahorro caché: {cache_pct}%)",
        f"- **Archivos generados:** {files_res.get('count', 0)}",
        f"- **Tareas en Kanban:** {board_res.get('count', 0)}",
        "",
        "## Tablero Kanban",
    ]
    tasks = board_res.get("tasks", [])
    if tasks:
        for t in tasks:
            lines.append(
                f"- **[{t['status'].upper()}]** `{t['id']}` — {t['title']} _(Asignado: {t['assignee']})_"
            )
    else:
        lines.append("- Sin tareas registradas.")

    lines.append("")
    lines.append("## Archivos del Proyecto")
    for entry in files_res.get("entries", []):
        if entry != ".gitkeep":
            lines.append(f"- `{entry}`")

    if req.handoffs:
        lines.append("")
        lines.append("## Historial de Traspasos (Grafo)")
        for h in req.handoffs[:50]:
            lines.append(f"- `{h.get('time', '')}` — **{h.get('from', '')}** → **{h.get('to', '')}**")

    if req_doc.get("status") == "success":
        lines.extend(["", "## Requisitos (docs/requirements.md)", "", req_doc["content"]])
    if arch_doc.get("status") == "success":
        lines.extend(["", "## Arquitectura (docs/architecture.md)", "", arch_doc["content"]])

    report_md = "\n".join(lines) + "\n"
    return PlainTextResponse(
        content=report_md,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{project}-reporte-ejecutivo.md"'
        },
    )


@app.post("/api/session/new")
async def new_session() -> dict[str, str]:
    return {"session_id": f"session-{uuid.uuid4().hex[:8]}"}


@app.post("/api/chat/stop")
async def stop_chat(req: StopRequest) -> dict[str, Any]:
    ev = _active_aborts.get(req.session_id)
    cancel_pending_approvals(session_id=req.session_id)
    if ev is not None:
        ev.set()
        return {"status": "stopping", "session_id": req.session_id}
    return {"status": "idle", "session_id": req.session_id}


@app.post("/api/chat/stream")
async def chat_stream(
    req: ChatRequest,
    x_gemini_api_key: str | None = Header(default=None),
    x_llm_provider: str | None = Header(default=None),
    x_llm_api_key: str | None = Header(default=None),
    x_llm_base_url: str | None = Header(default=None),
    x_dev_provider: str | None = Header(default=None),
    x_dev_api_key: str | None = Header(default=None),
    x_goog_authenticated_user_email: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> StreamingResponse:
    effective_user_id = _resolve_user_id(
        x_goog_authenticated_user_email, x_user_id, fallback=req.user_id
    )
    async def event_generator() -> AsyncGenerator[str, None]:
        req_provider = (x_llm_provider or get_active_provider()).strip().lower()
        req_dev_provider = (x_dev_provider or get_dev_provider()).strip().lower()
        prov_info = get_provider_info(req_provider)
        env_var = prov_info["env_var"]

        original_env_key = os.environ.get(env_var)
        byok = (x_llm_api_key or x_gemini_api_key or "").strip()
        effective_key = byok or (original_env_key or "").strip()

        if prov_info["requires_key"] and (not effective_key or effective_key.startswith("tu_api_key")):
            yield _sse_event(
                "error",
                {
                    "message": (
                        f"Falta configurar {env_var} para {prov_info['label']} "
                        "en .env o en Ajustes (BYOK)."
                    )
                },
            )
            yield _sse_event("done", {"session_id": req.session_id})
            return

        async with _byok_run_lock:
            if byok:
                os.environ[env_var] = byok
            if x_llm_base_url and x_llm_base_url.strip():
                try:
                    set_custom_base_url(x_llm_base_url.strip())
                except ValueError as exc:
                    yield _sse_event("error", {"message": str(exc)})
                    yield _sse_event("done", {"session_id": req.session_id})
                    return

            if (
                req_provider != get_active_provider()
                or req_dev_provider != get_dev_provider()
                or req_provider == "custom"
                or byok
                or x_dev_api_key
            ):
                set_active_provider(req_provider)
                set_dev_provider(req_dev_provider)
                _apply_models_to_tree(
                    root_agent,
                    team_config.LEAD_MODEL,
                    team_config.DEV_MODEL,
                    provider_id=req_provider,
                    dev_provider_id=req_dev_provider,
                    base_url=get_custom_base_url(),
                    lead_api_key=byok or None,
                    dev_api_key=(x_dev_api_key or byok or None),
                )

            abort_event = asyncio.Event()
            _active_aborts[req.session_id] = abort_event

            queue: asyncio.Queue[tuple[str, dict[str, Any]] | None] = asyncio.Queue()

            async def on_rate_wait(seconds: float) -> None:
                await queue.put(("rate_wait", {"seconds": seconds}))

            async def on_approval_required(payload: dict[str, Any]) -> None:
                await queue.put(("approval_required", payload))

            team_config.set_rate_wait_listener(on_rate_wait)
            set_approval_listener(on_approval_required, session_id=req.session_id)

            content = types.Content(
                role="user",
                parts=[types.Part.from_text(text=req.message)],
            )

            async def produce_adk_events() -> None:
                last_author: str | None = None
                last_cmd_by_agent: dict[str, str] = {}
                try:
                    async for event in get_runner().run_async(
                        user_id=effective_user_id,
                        session_id=req.session_id,
                        new_message=content,
                        abort_signal=abort_event,
                    ):
                        if abort_event.is_set():
                            await queue.put(("aborted", {"message": "Ejecución detenida por el usuario."}))
                            break

                        raw_author = event.author or "engineering_manager"
                        author = _normalize_graph_agent(raw_author)
                        if last_author and last_author != author:
                            await queue.put(("handoff", {"from": last_author, "to": author}))
                        last_author = author
                        await queue.put(("agent_active", {"agent": author, "raw_agent": raw_author}))

                        usage = getattr(event, "usage_metadata", None)
                        if usage is not None:
                            prompt_t = getattr(usage, "prompt_token_count", 0) or 0
                            cand_t = getattr(usage, "candidates_token_count", 0) or 0
                            cached_t = getattr(usage, "cached_content_token_count", 0) or 0
                            if prompt_t or cand_t or cached_t:
                                await queue.put(
                                    (
                                        "usage",
                                        {
                                            "agent": author,
                                            "prompt_tokens": prompt_t,
                                            "output_tokens": cand_t,
                                            "cached_tokens": cached_t,
                                        },
                                    )
                                )

                        if event.content and event.content.parts:
                            text_chunks: list[str] = []
                            for part in event.content.parts:
                                if getattr(part, "function_call", None):
                                    fc = part.function_call
                                    fc_args = dict(fc.args) if fc.args else {}
                                    if fc.name == "run_command":
                                        last_cmd_by_agent[author] = str(fc_args.get("command", ""))
                                    if fc.name == "transfer_to_agent" and fc_args.get("agent_name"):
                                        target = _normalize_graph_agent(str(fc_args["agent_name"]))
                                        await queue.put(("handoff", {"from": author, "to": target}))
                                    await queue.put(
                                        (
                                            "tool_call",
                                            {"agent": author, "name": fc.name, "args": fc_args},
                                        )
                                    )
                                elif getattr(part, "function_response", None):
                                    fr = part.function_response
                                    resp_obj = fr.response if isinstance(fr.response, dict) else {"result": fr.response}
                                    if fr.name == "run_command":
                                        await queue.put(
                                            (
                                                "console_output",
                                                {
                                                    "agent": author,
                                                    "command": last_cmd_by_agent.get(author, "command"),
                                                    "exit_code": resp_obj.get("exit_code", -1),
                                                    "status": resp_obj.get("status", "unknown"),
                                                    "stdout": resp_obj.get("stdout", ""),
                                                    "stderr": resp_obj.get("stderr", resp_obj.get("message", "")),
                                                },
                                            )
                                        )
                                    await queue.put(
                                        (
                                            "tool_result",
                                            {"agent": author, "name": fr.name, "response": resp_obj},
                                        )
                                    )
                                elif getattr(part, "text", None):
                                    text_chunks.append(part.text)

                            combined = "".join(text_chunks).strip()
                            if combined:
                                await queue.put(("message", {"agent": author, "text": combined}))
                except asyncio.CancelledError:
                    await queue.put(("aborted", {"message": "Ejecución cancelada."}))
                except Exception as exc:
                    await queue.put(("error", {"message": f"Error durante la ejecución: {exc}"}))
                finally:
                    if byok:
                        if original_env_key is None:
                            os.environ.pop(env_var, None)
                        else:
                            os.environ[env_var] = original_env_key
                    team_config.set_rate_wait_listener(None)
                    set_approval_listener(None, session_id=req.session_id)
                    cancel_pending_approvals(session_id=req.session_id)
                    _active_aborts.pop(req.session_id, None)
                    await queue.put(("done", {"session_id": req.session_id}))
                    await queue.put(None)

            producer_task = asyncio.create_task(produce_adk_events())
            try:
                while True:
                    try:
                        item = await asyncio.wait_for(queue.get(), timeout=15.0)
                    except asyncio.TimeoutError:
                        yield ": ping\n\n"
                        continue
                    if item is None:
                        break
                    ev_type, payload = item
                    yield _sse_event(ev_type, payload)
            finally:
                if not producer_task.done():
                    abort_event.set()
                    cancel_pending_approvals(session_id=req.session_id)
                    producer_task.cancel()
                await asyncio.gather(producer_task, return_exceptions=True)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def main() -> None:
    port = int(os.getenv("PORT") or os.getenv("DEV_TEAM_UI_PORT") or "8080")
    print(f"Iniciando CrewForge en http://127.0.0.1:{port}", flush=True)
    uvicorn.run("web_ui.server:app", host="127.0.0.1", port=port, reload=False)


if __name__ == "__main__":
    main()
