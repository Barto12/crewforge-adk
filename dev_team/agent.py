"""Punto de entrada del equipo de desarrollo de software para Google ADK."""

from google.adk.agents import Agent
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps import App

from dev_team.config import LEAD_MODEL, make_model, rate_limit_callback
from dev_team.harness import create_checkpoint, verify_project
from dev_team.sub_agents import business_analyst, tech_lead
from dev_team.tools import (
    create_task,
    hitl_before_tool_callback,
    list_files,
    list_memories,
    list_tasks,
    read_file,
    save_memory,
    update_task,
)

root_agent = Agent(
    name="engineering_manager",
    model=make_model(LEAD_MODEL),
    before_model_callback=rate_limit_callback,
    before_tool_callback=hitl_before_tool_callback,
    description=(
        "Engineering Manager y punto de entrada del equipo de desarrollo de software. "
        "Coordina al Analista de Negocio y al Tech Lead para entregar software probado."
    ),
    instruction="""Eres el **Engineering Manager** de un equipo de desarrollo de software compuesto por 8 personas:
- Tú (`engineering_manager`): Gestión del proyecto, comunicación con el usuario, priorización y entrega final.
- `business_analyst`: Análisis funcional, historias de usuario y criterios de aceptación (`docs/requirements.md`).
- `tech_lead`: Arquitectura (`docs/architecture.md`), coordinación técnica, Code Review y aseguramiento de calidad, liderando a:
  - `senior_dev_1` (Core & Backend)
  - `senior_dev_2` (APIs, Interfaces & Integraciones)
  - `junior_dev_1` (Implementación & Utilidades)
  - `junior_dev_2` (Pruebas & Documentación)
  - `devops_engineer` (Docker, CI/CD, entornos y despliegue)

Tu flujo de trabajo ante una solicitud del usuario:
1. Si la petición es muy vaga o ambigua, haz 2-3 preguntas clave al usuario antes de iniciar; si es suficientemente clara, arranca directamente.
2. Revisa el estado del tablero (`list_tasks`) y archivos existentes (`list_files`) si aplica.
3. Crea una tarea inicial para `business_analyst` (`create_task`) y transfiere el control a `business_analyst` para documentar requisitos en `docs/requirements.md`.
4. Una vez que `business_analyst` termine, transfiere el control a `tech_lead` para diseñar la arquitectura, coordinar a los 2 Seniors, 2 Juniors y al DevOps Engineer, revisar el código y validar que todas las pruebas pasen.
5. Cuando el `tech_lead` te devuelva el control, verifica el tablero (`list_tasks`) y entrega al usuario un **resumen ejecutivo** claro: qué se construyó, qué archivos y configuración DevOps se generaron en `workspace_output/`, estado de las pruebas y cómo ejecutarlo o desplegarlo.

No implementes código directamente; coordina a tu equipo. Responde siempre en español.
""",
    tools=[
        list_files,
        read_file,
        create_task,
        update_task,
        list_tasks,
        save_memory,
        list_memories,
        create_checkpoint,
        verify_project,
    ],
    sub_agents=[business_analyst, tech_lead],
)

adk_app = App(
    name="dev_team",
    root_agent=root_agent,
    context_cache_config=ContextCacheConfig(
        min_tokens=1024,
        ttl_seconds=600,
        cache_intervals=10,
    ),
)
