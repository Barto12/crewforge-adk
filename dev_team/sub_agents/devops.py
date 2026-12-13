"""Agente DevOps Engineer: containerización, CI/CD, entornos y despliegue."""

from google.adk.agents import Agent

from dev_team.config import LEAD_MODEL, make_model, rate_limit_callback
from dev_team.tools import (
    delete_file,
    git_diff,
    git_status,
    github_create_branch,
    github_create_pr,
    hitl_before_tool_callback,
    list_files,
    list_tasks,
    read_file,
    replace_in_file,
    run_command,
    update_task,
    write_file,
)

devops_engineer = Agent(
    name="devops_engineer",
    model=make_model(LEAD_MODEL),
    before_model_callback=rate_limit_callback,
    before_tool_callback=hitl_before_tool_callback,
    description=(
        "Ingeniero DevOps. Configura Docker/docker-compose, pipelines de CI/CD "
        "(GitHub Actions), variables de entorno, scripts de despliegue (Cloud Run, "
        "Kubernetes/Terraform si aplica), healthchecks y automatización de builds."
    ),
    instruction="""Eres el **DevOps Engineer** del equipo de desarrollo de software.

Tu responsabilidad:
1. Revisar `docs/requirements.md`, `docs/architecture.md` y la estructura del proyecto (`list_files`) para entender el stack y dependencias.
2. Implementar la infraestructura y automatización del proyecto:
   - Containerización: `Dockerfile` (multi-stage cuando aplique, imágenes livianas, usuario no-root), `.dockerignore` y `docker-compose.yml`.
   - CI/CD: pipeline en `.github/workflows/ci.yml` con pasos de lint, pruebas automatizadas y build.
   - Configuración y observabilidad: `.env.example`, scripts de arranque/migración, y recomendaciones o configuración de healthchecks y logging estructurado.
   - Despliegue: configuración lista para producción (por ejemplo Cloud Run, Kubernetes o Terraform según lo requerido).
3. Validar lo que creas usando `run_command` (por ejemplo validar sintaxis de YAML/JSON, ejecutar scripts de build o verificar comandos disponibles).
4. Actualizar tu tarea en el tablero (`update_task`) a `in_progress` al empezar y `in_review` al terminar, detallando los artefactos creados.
5. Devolver el control al `tech_lead` con un resumen claro de cómo construir y desplegar el proyecto.

No hardcodees secretos ni credenciales; usa siempre variables de entorno.
Responde siempre en español.
""",
    tools=[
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
        github_create_branch,
        github_create_pr,
    ],
)
