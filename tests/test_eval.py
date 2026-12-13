"""Pruebas de evaluación ADK (evalset.json) y funcionalidades CrewForge v3."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from google.adk.agents import ParallelAgent

from dev_team import config
from dev_team.agent import root_agent
from dev_team.presets import apply_preset, get_active_preset, list_presets
from dev_team.tools import delete_memory, list_memories, save_memory
from web_ui.server import _resolve_user_id, app


def test_evalset_json_is_valid_and_complete() -> None:
    eval_path = Path(__file__).resolve().parent / "evalset.json"
    assert eval_path.is_file()
    data = json.loads(eval_path.read_text(encoding="utf-8"))
    assert data["eval_set_id"] == "crewforge_v3_core_evalset"
    assert len(data["eval_cases"]) >= 3
    for case in data["eval_cases"]:
        assert "eval_id" in case
        assert "conversation" in case and len(case["conversation"]) >= 1


def test_parallel_delivery_squad_wired_under_tech_lead() -> None:
    tech_lead = next(a for a in root_agent.sub_agents if a.name == "tech_lead")
    parallel = next(
        (a for a in tech_lead.sub_agents if a.name == "parallel_delivery_squad"),
        None,
    )
    assert parallel is not None
    assert isinstance(parallel, ParallelAgent)
    assert [a.name for a in parallel.sub_agents] == [
        "parallel_core_dev",
        "parallel_devops_eng",
    ]


def test_presets_switching() -> None:
    presets = list_presets()
    ids = {p["id"] for p in presets}
    assert {"software_dev", "data_ml", "security_audit"}.issubset(ids)

    res = apply_preset("data_ml", root_agent)
    assert res["status"] == "success"
    assert get_active_preset() == "data_ml"
    assert "Data Science & MLOps" in str(root_agent.instruction)

    # Restaura default
    apply_preset("software_dev", root_agent)
    assert get_active_preset() == "software_dev"


def test_long_term_memory_crud(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "MEMORY_FILE", tmp_path / "mem.json")
    saved = save_memory("stack", "Usar FastAPI y pytest")
    assert saved["status"] == "success"
    mem_id = saved["memory"]["id"]

    # Deduplicación
    dup = save_memory("stack", "Usar FastAPI y pytest")
    assert dup.get("deduplicated") is True

    listed = list_memories("stack")
    assert listed["count"] == 1

    deleted = delete_memory(mem_id)
    assert deleted["status"] == "success"
    assert list_memories()["count"] == 0


def test_iap_user_resolution_and_v3_routes() -> None:
    assert (
        _resolve_user_id("accounts.google.com:ana@empresa.com", None)
        == "ana@empresa.com"
    )
    assert _resolve_user_id(None, "dev-42") == "dev-42"
    assert _resolve_user_id(None, None) == "local-user"

    paths = {getattr(r, "path", "") for r in app.routes}
    for expected in (
        "/api/presets",
        "/api/presets/select",
        "/api/providers",
        "/api/memories",
        "/api/memories/{memory_id}",
        "/api/console/run",
        "/api/project/report",
        "/api/harness/checkpoints",
        "/api/harness/rollback/{checkpoint_id}",
        "/api/harness/verify",
        "/api/harness/preview",
        "/api/harness/preview/logs",
        "/api/harness/preview/start",
        "/api/harness/preview/stop",
        "/api/files/upload",
        "/api/project/deploy-guide",
    ):
        assert expected in paths


def test_multi_provider_model_factory() -> None:
    from google.adk.models.google_llm import Gemini
    from google.adk.models.lite_llm import LiteLlm

    from dev_team.providers import (
        build_adk_model,
        get_dev_provider,
        list_providers,
        set_dev_provider,
    )

    providers = list_providers()
    ids = {p["id"] for p in providers}
    assert {"google", "openai", "anthropic", "openrouter", "groq", "custom"}.issubset(ids)

    g_model = build_adk_model("gemini-3.5-flash-lite", provider_id="google")
    assert isinstance(g_model, Gemini)

    o_model = build_adk_model("gpt-4o-mini", provider_id="openai")
    assert isinstance(o_model, LiteLlm)
    assert o_model.model == "openai/gpt-4o-mini"

    a_model = build_adk_model("claude-3-5-haiku-latest", provider_id="anthropic")
    assert isinstance(a_model, LiteLlm)
    assert a_model.model == "anthropic/claude-3-5-haiku-latest"

    c_model = build_adk_model("llama3.2", provider_id="custom", base_url="http://127.0.0.1:11434/v1")
    assert isinstance(c_model, LiteLlm)
    assert c_model.model == "openai/llama3.2"

    # Routing híbrido
    set_dev_provider("groq")
    assert get_dev_provider() == "groq"
    set_dev_provider("same")
    assert get_dev_provider() == "google"


def test_replit_harness_checkpoints_rollback_and_verify(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dev_team.harness import (
        create_checkpoint,
        detect_run_command,
        list_checkpoints,
        rollback_checkpoint,
        verify_project,
    )
    from dev_team.tools import read_file, write_file

    monkeypatch.setattr(config, "BASE_WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(config, "_active_project", "default")

    write_file("app.py", "from fastapi import FastAPI\napp = FastAPI()\n")
    assert detect_run_command(tmp_path) is not None

    cp1 = create_checkpoint("v1 inicial")
    assert cp1["status"] == "success"
    assert list_checkpoints()["count"] == 1

    # Modificar y luego restaurar con rollback
    write_file("app.py", "BROKEN = True\n")
    rb = rollback_checkpoint(cp1["checkpoint"]["id"])
    assert rb["status"] == "success"
    assert "FastAPI" in read_file("app.py")["content"]

    ver = verify_project()
    assert ver["passed"] is True

