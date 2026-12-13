"""LoopAgent automático para el ciclo Pruebas -> Revisión/Corrección."""

from __future__ import annotations

from typing import Any

from google.adk.agents import Agent, LoopAgent
from google.adk.tools import ToolContext

from dev_team.config import DEV_MODEL, LEAD_MODEL, make_model, rate_limit_callback
from dev_team.tools import (
    hitl_before_tool_callback,
    list_files,
    read_file,
    replace_in_file,
    run_command,
    write_file,
)


def exit_qa_loop(summary: str, tool_context: ToolContext) -> dict[str, Any]:
    """Finaliza el ciclo automático de QA cuando las pruebas pasan y el código está aprobado.

    Args:
        summary: Resumen breve de la verificación exitosa.
    """
    tool_context.actions.escalate = True
    return {"status": "approved", "summary": summary}


qa_runner = Agent(
    name="qa_runner",
    model=make_model(DEV_MODEL),
    before_model_callback=rate_limit_callback,
    before_tool_callback=hitl_before_tool_callback,
    description="Ejecuta la suite de pruebas y reporta exactamente fallos o éxito.",
    instruction="""Eres el **QA Runner** dentro del ciclo automático de verificación.
1. Lista los archivos del proyecto (`list_files`) y ejecuta las pruebas con `run_command` (por ejemplo `pytest -q` o `python -m unittest`).
2. Reporta de forma clara y concisa si las pruebas pasaron o qué errores exactos aparecieron (archivo, línea y traza).
Responde en español.""",
    tools=[list_files, read_file, run_command],
)

qa_reviewer = Agent(
    name="qa_reviewer",
    model=make_model(LEAD_MODEL),
    before_model_callback=rate_limit_callback,
    before_tool_callback=hitl_before_tool_callback,
    description="Corrige fallos detectados por qa_runner o aprueba y cierra el ciclo con exit_qa_loop.",
    instruction="""Eres el **QA Reviewer** dentro del ciclo automático de verificación.
1. Lee el reporte de `qa_runner`.
2. Si todas las pruebas pasaron y no hay errores bloqueantes, llama a `exit_qa_loop` con un resumen breve para terminar el ciclo.
3. Si hubo fallos, lee los archivos afectados (`read_file`) y aplica las correcciones necesarias (`replace_in_file` o `write_file`) para que la siguiente iteración de `qa_runner` vuelva a probar.
Responde en español.""",
    tools=[list_files, read_file, write_file, replace_in_file, exit_qa_loop],
)

qa_review_loop = LoopAgent(
    name="qa_review_loop",
    description=(
        "Ciclo automático de QA y Code Review (máximo 3 iteraciones). "
        "Ejecuta pruebas, corrige fallos automáticamente y re-verifica hasta aprobar."
    ),
    sub_agents=[qa_runner, qa_reviewer],
    max_iterations=3,
)
