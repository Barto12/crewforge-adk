"""Memoria persistente a largo plazo entre sesiones y proyectos de CrewForge."""

from __future__ import annotations

import json
import uuid
from typing import Any

from dev_team import config


def _load_memories() -> list[dict[str, Any]]:
    mf = config.get_memory_file()
    if not mf.exists():
        return []
    try:
        return json.loads(mf.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def _save_memories(items: list[dict[str, Any]]) -> None:
    mf = config.get_memory_file()
    mf.parent.mkdir(parents=True, exist_ok=True)
    mf.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


def save_memory(category: str, content: str) -> dict[str, Any]:
    """Guarda una preferencia o aprendizaje a largo plazo para futuros proyectos.

    Args:
        category: Categoría (ej. 'stack', 'estilo', 'arquitectura', 'devops').
        content: Preferencia o regla a recordar (ej. 'Usar siempre FastAPI + pytest + Ruff').
    """
    clean_content = content.strip()
    if not clean_content:
        return {"status": "error", "message": "El contenido de la memoria no puede estar vacío."}
    clean_cat = category.strip().lower() or "general"

    items = _load_memories()
    for existing in items:
        if existing["category"] == clean_cat and existing["content"].lower() == clean_content.lower():
            return {"status": "success", "memory": existing, "deduplicated": True}

    entry = {
        "id": f"mem-{uuid.uuid4().hex[:6]}",
        "category": clean_cat,
        "content": clean_content,
    }
    items.append(entry)
    _save_memories(items)
    return {"status": "success", "memory": entry}


def list_memories(category: str = "") -> dict[str, Any]:
    """Lista las preferencias y aprendizajes guardados en la memoria a largo plazo.

    Args:
        category: Filtro opcional por categoría.
    """
    items = _load_memories()
    if category.strip():
        target = category.strip().lower()
        items = [m for m in items if m["category"] == target]
    return {"status": "success", "count": len(items), "memories": items}


def delete_memory(memory_id: str) -> dict[str, Any]:
    """Elimina una entrada de la memoria a largo plazo por su ID."""
    items = _load_memories()
    filtered = [m for m in items if m["id"] != memory_id]
    if len(filtered) == len(items):
        return {"status": "error", "message": f"No se encontró memoria '{memory_id}'."}
    _save_memories(filtered)
    return {"status": "success", "deleted_id": memory_id}
