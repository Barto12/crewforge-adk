"""Herramientas seguras para leer/escribir archivos dentro del proyecto activo."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dev_team.config import get_active_project, get_workspace_dir

MAX_READ_CHARS = 30_000


def _resolve_safe_path(relative_path: str) -> Path:
    """Resuelve una ruta relativa asegurando que permanezca dentro del proyecto activo y fuera de .git/."""
    root = get_workspace_dir().resolve()
    cleaned = relative_path.strip().lstrip("/\\")
    target = (root / cleaned).resolve()
    if target != root and root not in target.parents:
        raise ValueError(
            f"Ruta no permitida fuera del workspace: '{relative_path}'"
        )
    rel_parts = target.relative_to(root).parts if target != root else ()
    if any(part == ".git" for part in rel_parts):
        raise ValueError("Acceso denegado: no se permite modificar ni leer archivos dentro de '.git/'.")
    return target


def list_files(directory: str = ".") -> dict[str, Any]:
    """Lista los archivos y subdirectorios dentro del proyecto activo.

    Args:
        directory: Ruta relativa dentro del workspace (por defecto la raíz '.').

    Returns:
        Diccionario con el estado y la lista de rutas relativas encontradas.
    """
    try:
        root = get_workspace_dir().resolve()
        target = _resolve_safe_path(directory)
        if not target.exists():
            return {"status": "error", "message": f"El directorio '{directory}' no existe."}
        if not target.is_dir():
            return {"status": "error", "message": f"'{directory}' no es un directorio."}

        entries: list[str] = []
        skip_projects = get_active_project() == "default"
        for item in sorted(target.rglob("*")):
            rel_parts = item.relative_to(root).parts
            if any(part in {".git", "__pycache__", ".venv", "node_modules"} for part in rel_parts):
                continue
            if skip_projects and rel_parts and rel_parts[0] == "projects":
                continue
            rel = item.relative_to(root).as_posix()
            if item.is_dir():
                entries.append(f"{rel}/")
            else:
                entries.append(rel)

        return {
            "status": "success",
            "project": get_active_project(),
            "workspace": str(root),
            "count": len(entries),
            "entries": entries[:500],
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def read_file(file_path: str) -> dict[str, Any]:
    """Lee el contenido de un archivo de texto dentro del proyecto activo.

    Args:
        file_path: Ruta relativa del archivo dentro del workspace (ej. 'src/app.py').

    Returns:
        Diccionario con el estado y el contenido del archivo.
    """
    try:
        target = _resolve_safe_path(file_path)
        if not target.exists():
            return {"status": "error", "message": f"El archivo '{file_path}' no existe."}
        if not target.is_file():
            return {"status": "error", "message": f"'{file_path}' no es un archivo."}

        content = target.read_text(encoding="utf-8", errors="replace")
        truncated = len(content) > MAX_READ_CHARS
        return {
            "status": "success",
            "file_path": file_path,
            "truncated": truncated,
            "content": content[:MAX_READ_CHARS],
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def write_file(file_path: str, content: str) -> dict[str, Any]:
    """Crea o sobrescribe un archivo dentro del proyecto activo (crea directorios padre si faltan).

    Args:
        file_path: Ruta relativa del archivo a crear o sobrescribir.
        content: Contenido completo de texto a escribir en el archivo.

    Returns:
        Diccionario confirmando la escritura y el tamaño en bytes.
    """
    try:
        target = _resolve_safe_path(file_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return {
            "status": "success",
            "file_path": file_path,
            "bytes_written": len(content.encode("utf-8")),
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def replace_in_file(file_path: str, old_text: str, new_text: str) -> dict[str, Any]:
    """Reemplaza un bloque exacto de texto en un archivo existente del proyecto activo.

    Args:
        file_path: Ruta relativa del archivo a editar.
        old_text: Texto exacto que debe buscarse y reemplazarse.
        new_text: Texto nuevo que sustituirá al bloque encontrado.

    Returns:
        Diccionario con el resultado y número de reemplazos realizados.
    """
    try:
        target = _resolve_safe_path(file_path)
        if not target.is_file():
            return {"status": "error", "message": f"El archivo '{file_path}' no existe."}

        original = target.read_text(encoding="utf-8")
        occurrences = original.count(old_text)
        if occurrences == 0:
            return {
                "status": "error",
                "message": "No se encontró el bloque exacto 'old_text' en el archivo.",
            }

        updated = original.replace(old_text, new_text, 1)
        target.write_text(updated, encoding="utf-8")
        return {
            "status": "success",
            "file_path": file_path,
            "replacements": 1,
            "remaining_matches": occurrences - 1,
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def delete_file(file_path: str) -> dict[str, Any]:
    """Elimina un archivo dentro del proyecto activo.

    Args:
        file_path: Ruta relativa del archivo a eliminar.

    Returns:
        Diccionario con el estado de la operación.
    """
    try:
        target = _resolve_safe_path(file_path)
        if not target.exists():
            return {"status": "error", "message": f"El archivo '{file_path}' no existe."}
        if not target.is_file():
            return {"status": "error", "message": f"'{file_path}' no es un archivo."}
        target.unlink()
        return {"status": "success", "file_path": file_path}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}
