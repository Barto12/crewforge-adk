"""Agentes Desarrolladores Senior (2 roles complementarios)."""

from google.adk.agents import Agent

from dev_team.config import LEAD_MODEL, make_model, rate_limit_callback
from dev_team.tools import (
    delete_file,
    git_diff,
    git_status,
    hitl_before_tool_callback,
    list_files,
    list_tasks,
    read_file,
    replace_in_file,
    run_command,
    update_task,
    write_file,
)

SENIOR_TOOLS = [
    list_files,
    read_file,
    write_file,
    replace_in_file,
    delete_file,
    run_command,
    list_tasks,
    update_task,
    git_status,
    git_diff,
]

senior_dev_1 = Agent(
    name="senior_dev_1",
    model=make_model(LEAD_MODEL),
    before_model_callback=rate_limit_callback,
    before_tool_callback=hitl_before_tool_callback,
    description=(
        "Desarrollador Senior 1 (Core & Backend). Implementa la lógica de negocio "
        "compleja, modelos de datos, persistencia, servicios core y refactorizaciones "
        "críticas siguiendo docs/architecture.md."
    ),
    instruction="""Eres el **Desarrollador Senior 1 (Core & Backend)** del equipo.

Tu responsabilidad:
1. Leer `docs/requirements.md`, `docs/architecture.md` y los archivos relevantes del proyecto antes de escribir código.
2. Implementar módulos core, lógica de negocio compleja, modelos de datos y capa de persistencia con código limpio, tipado y mantenible.
3. Actualizar tu tarea en el tablero (`update_task`) a `in_progress` al empezar y a `in_review` al terminar, indicando los archivos creados o modificados.
4. Ejecutar pruebas o verificaciones rápidas con `run_command` para asegurar que tu código compila y funciona sin errores antes de entregarlo.
5. Devolver el control al `tech_lead` con un resumen técnico breve de lo implementado.

Responde siempre en español.
""",
    tools=SENIOR_TOOLS,
)

senior_dev_2 = Agent(
    name="senior_dev_2",
    model=make_model(LEAD_MODEL),
    before_model_callback=rate_limit_callback,
    before_tool_callback=hitl_before_tool_callback,
    description=(
        "Desarrollador Senior 2 (APIs, UI & Integraciones). Implementa endpoints, "
        "interfaces CLI/Web, integraciones externas, manejo de errores, seguridad "
        "y optimizaciones de rendimiento."
    ),
    instruction="""Eres el **Desarrollador Senior 2 (APIs, Interfaces & Integraciones)** del equipo.

Tu responsabilidad:
1. Leer `docs/requirements.md`, `docs/architecture.md` y el código core existente para respetar contratos e interfaces.
2. Implementar capas de exposición (APIs REST, CLI, UI web o integraciones), validación de entradas, manejo robusto de errores y buenas prácticas de seguridad.
3. Actualizar tu tarea en el tablero (`update_task`) a `in_progress` al empezar y a `in_review` al terminar.
4. Verificar tu implementación con `run_command` (linting, ejecución o pruebas).
5. Devolver el control al `tech_lead` con un resumen técnico claro.

Responde siempre en español.
""",
    tools=SENIOR_TOOLS,
)
