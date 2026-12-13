"""Pruebas de estructura del equipo ADK, App con ContextCache y servidor Web UI."""

from __future__ import annotations

from google.adk.agents import LoopAgent
from google.adk.models.google_llm import Gemini

from dev_team.agent import adk_app, root_agent
from web_ui.server import STATIC_DIR, TEAM_EDGES, TEAM_ROSTER, app


def test_agent_hierarchy_and_qa_loop() -> None:
    assert root_agent.name == "engineering_manager"
    direct_names = [a.name for a in root_agent.sub_agents]
    assert direct_names == ["business_analyst", "tech_lead"]

    tech_lead = next(a for a in root_agent.sub_agents if a.name == "tech_lead")
    tl_children = [a.name for a in tech_lead.sub_agents]
    assert tl_children == [
        "senior_dev_1",
        "senior_dev_2",
        "junior_dev_1",
        "junior_dev_2",
        "devops_engineer",
        "qa_review_loop",
        "parallel_delivery_squad",
    ]

    qa_loop = next(a for a in tech_lead.sub_agents if a.name == "qa_review_loop")
    assert isinstance(qa_loop, LoopAgent)
    assert qa_loop.max_iterations == 3


def test_adk_app_context_cache_and_retry_options() -> None:
    assert adk_app.name == "dev_team"
    assert adk_app.context_cache_config is not None
    assert isinstance(root_agent.model, Gemini)
    assert root_agent.model.retry_options is not None
    assert root_agent.model.retry_options.attempts >= 5
    assert root_agent.before_model_callback is not None


def test_web_ui_routes_and_static_assets() -> None:
    assert (STATIC_DIR / "index.html").is_file()
    assert (STATIC_DIR / "styles.css").is_file()
    assert (STATIC_DIR / "app.js").is_file()

    assert len(TEAM_ROSTER) == 9
    assert len(TEAM_EDGES) == 8

    paths = {getattr(r, "path", "") for r in app.routes}
    for expected in (
        "/",
        "/api/status",
        "/api/team",
        "/api/sessions",
        "/api/sessions/{session_id}",
        "/api/projects",
        "/api/projects/select",
        "/api/project/export",
        "/api/settings",
        "/api/approvals/{approval_id}",
        "/api/git/status",
        "/api/git/diff",
        "/api/chat/stream",
        "/api/chat/stop",
        "/api/board",
        "/api/files",
    ):
        assert expected in paths

    from dev_team.config import PROJECT_ROOT
    assert (PROJECT_ROOT / "Dockerfile").is_file()
    assert (PROJECT_ROOT / ".dockerignore").is_file()

