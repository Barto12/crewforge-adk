"""Presets intercambiables de equipo para CrewForge (Software, Data/ML, Seguridad)."""

from __future__ import annotations

from typing import Any

PRESETS: dict[str, dict[str, str]] = {
    "software_dev": {
        "id": "software_dev",
        "label": "Equipo de Software",
        "description": "Desarrollo full-stack/backend, pruebas unitarias, Docker y CI/CD.",
        "directive": (
            "Modo activo: Equipo de Desarrollo de Software. Prioriza código limpio, "
            "arquitectura modular, pruebas automatizadas y empaquetado Docker/CI."
        ),
    },
    "data_ml": {
        "id": "data_ml",
        "label": "Equipo Data & ML",
        "description": "Pipelines de datos, entrenamiento/evaluación de modelos y MLOps.",
        "directive": (
            "Modo activo: Equipo de Data Science & MLOps. Enfoca docs/requirements.md en "
            "métricas de modelo y calidad de datos; Senior 1 en ETL/features, Senior 2 en "
            "entrenamiento/inferencia API, Juniors en validación de datasets/tests y DevOps en MLOps."
        ),
    },
    "security_audit": {
        "id": "security_audit",
        "label": "Auditoría & Seguridad",
        "description": "Revisión OWASP, endurecimiento de código, tests de seguridad y compliance.",
        "directive": (
            "Modo activo: Equipo de Auditoría & Seguridad. Prioriza análisis de vulnerabilidades "
            "(OWASP Top 10), validación estricta de entradas, hardening de Dockerfile/CI, "
            "tests de seguridad y reporte claro de hallazgos en docs/security_report.md."
        ),
    },
}

_active_preset: str = "software_dev"
_PRESET_MARKER = "\n\n[CREWFORGE_PRESET]\n"


def get_active_preset() -> str:
    return _active_preset


def list_presets() -> list[dict[str, str]]:
    return [
        {"id": p["id"], "label": p["label"], "description": p["description"]}
        for p in PRESETS.values()
    ]


def apply_preset(preset_id: str, root_agent: Any) -> dict[str, Any]:
    """Aplica el preset seleccionado al prompt del agente raíz en caliente."""
    global _active_preset
    if preset_id not in PRESETS:
        return {"status": "error", "message": f"Preset desconocido: '{preset_id}'"}

    _active_preset = preset_id
    preset = PRESETS[preset_id]
    base_instruction = str(getattr(root_agent, "instruction", ""))
    if _PRESET_MARKER in base_instruction:
        base_instruction = base_instruction.split(_PRESET_MARKER, 1)[0]
    root_agent.instruction = f"{base_instruction}{_PRESET_MARKER}{preset['directive']}"
    return {
        "status": "success",
        "active": _active_preset,
        "preset": {
            "id": preset["id"],
            "label": preset["label"],
            "description": preset["description"],
        },
    }
