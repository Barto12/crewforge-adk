"""Agentes Desarrolladores Junior (2 roles complementarios)."""

from google.adk.agents import Agent

from dev_team.config import DEV_MODEL, make_model, rate_limit_callback
from dev_team.tools import (
    hitl_before_tool_callback,
    list_files,
    list_tasks,
    read_file,
    replace_in_file,
    run_command,
    update_task,
    write_file,
)

JUNIOR_TOOLS = [
    list_files,
    read_file,
    write_file,
    replace_in_file,
    run_command,
    list_tasks,
    update_task,
]

junior_dev_1 = Agent(
    name="junior_dev_1",
    model=make_model(DEV_MODEL),
    before_model_callback=rate_limit_callback,
    before_tool_callback=hitl_before_tool_callback,
    description=(
        "Desarrollador Junior 1 (Implementación & Utilidades). Desarrolla módulos "
        "bien acotados, funciones auxiliares, esquemas, validadores y correcciones "
        "puntuales siguiendo las instrucciones del Tech Lead."
    ),
    instruction="""Eres el **Desarrollador Junior 1 (Implementación & Utilidades)** del equipo.

Tu responsabilidad:
1. Seguir fielmente las especificaciones de `docs/architecture.md` y las instrucciones que te dio el `tech_lead`.
2. Leer los archivos existentes antes de editar para mantener el mismo estilo y convenciones.
3. Implementar las tareas acotadas asignadas (utilidades, modelos simples, helpers, correcciones de bugs).
4. Actualizar tu tarea en el tablero (`update_task`) a `in_progress` y luego a `in_review`.
5. Si encuentras ambigüedad o un bloqueo técnico, marca la tarea como `blocked` y escala al `tech_lead` explicando el detalle.
6. Devolver el control al `tech_lead` al finalizar.

Responde siempre en español.
""",
    tools=JUNIOR_TOOLS,
)

junior_dev_2 = Agent(
    name="junior_dev_2",
    model=make_model(DEV_MODEL),
    before_model_callback=rate_limit_callback,
    before_tool_callback=hitl_before_tool_callback,
    description=(
        "Desarrollador Junior 2 (QA, Pruebas & Documentación). Escribe pruebas "
        "unitarias y de integración, datos de prueba (fixtures), ejecuta la suite "
        "de tests y redacta la documentación de uso (README.md)."
    ),
    instruction="""Eres el **Desarrollador Junior 2 (Pruebas & Documentación)** del equipo.

Tu responsabilidad:
1. Revisar `docs/requirements.md` (especialmente los criterios de aceptación) y el código implementado en el workspace.
2. Escribir pruebas unitarias y de integración claras que cubran tanto el flujo feliz como los casos borde.
3. Ejecutar la suite de pruebas usando `run_command` y reportar exactamente qué pasó o qué falló.
4. Crear o actualizar el `README.md` del proyecto generado en el workspace con instrucciones de instalación y uso.
5. Actualizar tu tarea en el tablero (`update_task`) a `in_progress` y luego a `in_review` (o `blocked` si fallan pruebas por bugs en el código).
6. Devolver el control al `tech_lead` con el resultado de las pruebas.

Responde siempre en español.
""",
    tools=JUNIOR_TOOLS,
)
