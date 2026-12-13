"""Tablero Kanban sencillo por proyecto para coordinar tareas entre los agentes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dev_team.config import get_workspace_dir

VALID_STATUSES = {"backlog", "in_progress", "in_review", "done", "blocked"}


def _board_file() -> Path:
    return get_workspace_dir() / ".team_board.json"


def _load_board() -> list[dict[str, Any]]:
    bf = _board_file()
    if not bf.exists():
        return []
    try:
        return json.loads(bf.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def _save_board(tasks: list[dict[str, Any]]) -> None:
    bf = _board_file()
    bf.parent.mkdir(parents=True, exist_ok=True)
    bf.write_text(
        json.dumps(tasks, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def create_task(
    title: str,
    description: str,
    assignee: str,
    priority: str = "medium",
) -> dict[str, Any]:
    """Crea una nueva tarea en el tablero del proyecto activo.

    Args:
        title: Título corto de la tarea.
        description: Detalle y criterios de aceptación de la tarea.
        assignee: Rol asignado (ej. 'business_analyst', 'tech_lead', 'senior_dev_1',
            'senior_dev_2', 'junior_dev_1', 'junior_dev_2', 'devops_engineer').
        priority: Prioridad ('high', 'medium', 'low').

    Returns:
        Diccionario con la tarea creada y su ID.
    """
    tasks = _load_board()
    task_id = f"TASK-{len(tasks) + 1:03d}"
    task = {
        "id": task_id,
        "title": title,
        "description": description,
        "assignee": assignee,
        "priority": priority,
        "status": "backlog",
        "notes": [],
    }
    tasks.append(task)
    _save_board(tasks)
    return {"status": "success", "task": task}


def update_task(
    task_id: str,
    status: str = "",
    assignee: str = "",
    note: str = "",
) -> dict[str, Any]:
    """Actualiza el estado, responsable o agrega una nota a una tarea existente.

    Args:
        task_id: Identificador de la tarea (ej. 'TASK-001').
        status: Nuevo estado ('backlog', 'in_progress', 'in_review', 'done', 'blocked').
            Déjalo vacío para no cambiarlo.
        assignee: Nuevo responsable. Déjalo vacío para no cambiarlo.
        note: Comentario o resultado del avance/revisión a añadir.

    Returns:
        Diccionario con la tarea actualizada o mensaje de error.
    """
    tasks = _load_board()
    for task in tasks:
        if task["id"] == task_id:
            if status:
                if status not in VALID_STATUSES:
                    return {
                        "status": "error",
                        "message": f"Estado inválido '{status}'. Usa uno de: {sorted(VALID_STATUSES)}",
                    }
                task["status"] = status
            if assignee:
                task["assignee"] = assignee
            if note:
                task["notes"].append(note)
            _save_board(tasks)
            return {"status": "success", "task": task}
    return {"status": "error", "message": f"No se encontró la tarea '{task_id}'."}


def list_tasks(status_filter: str = "") -> dict[str, Any]:
    """Lista las tareas actuales del tablero del proyecto activo.

    Args:
        status_filter: Filtra opcionalmente por estado ('backlog', 'in_progress',
            'in_review', 'done', 'blocked'). Déjalo vacío para listar todas.

    Returns:
        Diccionario con el total y la lista de tareas.
    """
    tasks = _load_board()
    if status_filter:
        tasks = [t for t in tasks if t["status"] == status_filter]
    return {"status": "success", "count": len(tasks), "tasks": tasks}
