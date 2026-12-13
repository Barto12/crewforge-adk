"""Motor Human-in-the-Loop (HITL) aislado por sesión mediante before_tool_callback."""

from __future__ import annotations

import asyncio
import contextvars
import uuid
from typing import Any, Awaitable, Callable

CRITICAL_TOOLS = {
    "run_command",
    "delete_file",
    "git_commit",
    "github_create_pr",
    "github_clone_repo",
}

_hitl_enabled: bool = False
_session_listener_var: contextvars.ContextVar[
    Callable[[dict[str, Any]], Awaitable[None]] | None
] = contextvars.ContextVar("hitl_listener", default=None)
_session_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "hitl_session_id", default="default"
)
_pending: dict[str, tuple[str, asyncio.Future[dict[str, Any]]]] = {}


def is_hitl_enabled() -> bool:
    return _hitl_enabled


def set_hitl_enabled(enabled: bool) -> bool:
    global _hitl_enabled
    _hitl_enabled = bool(enabled)
    return _hitl_enabled


def set_approval_listener(
    listener: Callable[[dict[str, Any]], Awaitable[None]] | None,
    session_id: str = "default",
) -> None:
    """Asocia el listener HITL únicamente a la corrutina/sesión actual (ContextVar)."""
    _session_listener_var.set(listener)
    _session_id_var.set(session_id)


def resolve_approval(
    approval_id: str,
    approved: bool,
    feedback: str = "",
) -> dict[str, Any]:
    """Resuelve una solicitud de aprobación pendiente desde la API HTTP."""
    entry = _pending.pop(approval_id, None)
    if entry is None:
        return {"status": "not_found", "approval_id": approval_id}
    _, fut = entry
    if fut.done():
        return {"status": "not_found", "approval_id": approval_id}
    fut.set_result({"approved": bool(approved), "feedback": feedback.strip()})
    return {"status": "resolved", "approval_id": approval_id, "approved": bool(approved)}


def cancel_pending_approvals(session_id: str | None = None) -> None:
    """Rechaza aprobaciones pendientes solo para la sesión indicada (o todas si session_id=None)."""
    for approval_id in list(_pending.keys()):
        entry = _pending.get(approval_id)
        if entry is None:
            continue
        owner_sid, fut = entry
        if session_id is not None and owner_sid != session_id:
            continue
        _pending.pop(approval_id, None)
        if not fut.done():
            fut.set_result({"approved": False, "feedback": "Ejecución cancelada."})


async def hitl_before_tool_callback(
    tool: Any,
    args: dict[str, Any],
    tool_context: Any,
) -> dict[str, Any] | None:
    """Pausa acciones críticas esperando aprobación humana cuando HITL está activo (fail-closed)."""
    tool_name = getattr(tool, "name", str(tool))
    if not _hitl_enabled or tool_name not in CRITICAL_TOOLS:
        return None

    listener = _session_listener_var.get()
    if listener is None:
        return {
            "status": "rejected_by_policy",
            "message": f"HITL está activo pero no hay canal de aprobación conectado para '{tool_name}'.",
        }

    approval_id = f"apr-{uuid.uuid4().hex[:8]}"
    sid = _session_id_var.get()
    loop = asyncio.get_running_loop()
    fut: asyncio.Future[dict[str, Any]] = loop.create_future()
    _pending[approval_id] = (sid, fut)

    agent_name = getattr(tool_context, "agent_name", "agent")
    await listener(
        {
            "approval_id": approval_id,
            "agent": agent_name,
            "tool": tool_name,
            "args": args,
        }
    )

    try:
        decision = await asyncio.wait_for(fut, timeout=300.0)
    except asyncio.TimeoutError:
        _pending.pop(approval_id, None)
        return {
            "status": "rejected_by_user",
            "message": "La solicitud de aprobación expiró tras 5 minutos sin respuesta.",
        }

    if decision.get("approved"):
        return None

    feedback = decision.get("feedback") or "Sin comentarios adicionales."
    return {
        "status": "rejected_by_user",
        "message": f"Acción '{tool_name}' rechazada por el usuario. Feedback: {feedback}",
    }
