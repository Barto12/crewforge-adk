"""ParallelAgent para ejecutar desarrollo core y DevOps/CI en paralelo."""

from __future__ import annotations

from google.adk.agents import Agent, ParallelAgent

from dev_team.config import LEAD_MODEL, make_model, rate_limit_callback
from dev_team.tools import (
    hitl_before_tool_callback,
    list_files,
    read_file,
    replace_in_file,
    write_file,
)

parallel_core_dev = Agent(
    name="parallel_core_dev",
    model=make_model(LEAD_MODEL),
    before_model_callback=rate_limit_callback,
    before_tool_callback=hitl_before_tool_callback,
    description="Implementa módulos core en paralelo siguiendo docs/architecture.md.",
    instruction="""Eres la rama de **Desarrollo Core (Paralelo)**.
Lee `docs/requirements.md` y `docs/architecture.md`, e implementa los módulos principales en `src/` sin tocar archivos de Docker ni `.github/`.
Responde en español con la lista de archivos creados.""",
    tools=[list_files, read_file, write_file, replace_in_file],
)

parallel_devops_eng = Agent(
    name="parallel_devops_eng",
    model=make_model(LEAD_MODEL),
    before_model_callback=rate_limit_callback,
    before_tool_callback=hitl_before_tool_callback,
    description="Genera Dockerfile, docker-compose.yml y CI en paralelo con el desarrollo core.",
    instruction="""Eres la rama **DevOps (Paralelo)**.
Lee `docs/architecture.md` y crea en paralelo `Dockerfile`, `.dockerignore`, `docker-compose.yml` y `.github/workflows/ci.yml` sin tocar los archivos de `src/`.
Responde en español con la lista de artefactos DevOps creados.""",
    tools=[list_files, read_file, write_file, replace_in_file],
)

parallel_delivery_squad = ParallelAgent(
    name="parallel_delivery_squad",
    description=(
        "Ejecuta en paralelo la rama de desarrollo core (src/) y la rama DevOps "
        "(Dockerfile/CI) para acelerar entregas cuando la cuota lo permite."
    ),
    sub_agents=[parallel_core_dev, parallel_devops_eng],
)
