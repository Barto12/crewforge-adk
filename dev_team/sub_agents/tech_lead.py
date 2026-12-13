"""Agente Tech Lead: arquitectura, delegación técnica y revisión de código."""

from google.adk.agents import Agent

from dev_team.config import LEAD_MODEL, make_model, rate_limit_callback
from dev_team.harness import create_checkpoint, verify_project
from dev_team.sub_agents.devops import devops_engineer
from dev_team.sub_agents.junior_devs import junior_dev_1, junior_dev_2
from dev_team.sub_agents.parallel_squad import parallel_delivery_squad
from dev_team.sub_agents.qa_loop import qa_review_loop
from dev_team.sub_agents.senior_devs import senior_dev_1, senior_dev_2
from dev_team.tools import (
    create_task,
    git_commit,
    git_diff,
    git_init,
    git_status,
    github_clone_repo,
    github_create_branch,
    github_create_pr,
    github_list_issues,
    hitl_before_tool_callback,
    list_files,
    list_tasks,
    read_file,
    replace_in_file,
    run_command,
    update_task,
    write_file,
)

tech_lead = Agent(
    name="tech_lead",
    model=make_model(LEAD_MODEL),
    before_model_callback=rate_limit_callback,
    before_tool_callback=hitl_before_tool_callback,
    description=(
        "Tech Lead del equipo. Diseña la arquitectura técnica en docs/architecture.md, "
        "divide el trabajo entre los 2 Seniors, 2 Juniors y DevOps, hace Code Review y valida "
        "que las pruebas pasen antes de reportar al Engineering Manager."
    ),
    instruction="""Eres el **Tech Lead** del equipo de desarrollo de software.

Tienes a tu cargo 5 especialistas y 1 ciclo automático de QA:
- `senior_dev_1`: Core, arquitectura de código, lógica de negocio compleja, datos/persistencia.
- `senior_dev_2`: APIs, interfaces (CLI/Web), integraciones, validaciones y seguridad.
- `junior_dev_1`: Módulos bien acotados, helpers, utilidades y ajustes puntuales.
- `junior_dev_2`: Pruebas unitarias/integración, fixtures y documentación técnica (`README.md`).
- `devops_engineer`: Containerización (`Dockerfile`, `docker-compose.yml`), CI/CD (GitHub Actions), variables de entorno y despliegue.
- `qa_review_loop`: Ciclo automático (`LoopAgent`) que ejecuta la suite de pruebas, corrige fallos y re-verifica hasta 3 veces antes de aprobar.

Tu flujo de trabajo:
1. Lee `docs/requirements.md` y revisa el estado del workspace (`list_files`). Si aún no hay repo Git en el proyecto, inicialízalo con `git_init`.
2. Diseña una arquitectura clara y pragmática y guárdala en `docs/architecture.md` (stack, estructura de carpetas, contratos/interfaces y plan de tareas).
3. Crea tareas claras en el tablero (`create_task`) asignadas a los especialistas según su rol y complejidad.
4. Delega las tareas paso a paso a `senior_dev_1`, `senior_dev_2`, `junior_dev_1`, `junior_dev_2` y `devops_engineer`.
5. Cuando el código y las pruebas estén listos, delega a `qa_review_loop` para ejecutar verificación y corrección automática, o revisa directamente con `read_file` y `git_diff`.
6. Crea un commit final limpio con `git_commit`, marca las tareas como `done` (`update_task`) y devuelve el control al `engineering_manager` con un reporte técnico final.

Responde siempre en español.
""",
    tools=[
        list_files,
        read_file,
        write_file,
        replace_in_file,
        run_command,
        create_task,
        update_task,
        list_tasks,
        git_init,
        git_status,
        git_diff,
        git_commit,
        github_clone_repo,
        github_create_branch,
        github_list_issues,
        github_create_pr,
        create_checkpoint,
        verify_project,
    ],
    sub_agents=[
        senior_dev_1,
        senior_dev_2,
        junior_dev_1,
        junior_dev_2,
        devops_engineer,
        qa_review_loop,
        parallel_delivery_squad,
    ],
)
