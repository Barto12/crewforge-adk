"""Soporte multi-proveedor (Google, OpenAI, Anthropic, OpenRouter, Groq, Custom/Ollama) y routing híbrido."""

from __future__ import annotations

import ipaddress
import os
from typing import Any
from urllib.parse import urlparse

from google.adk.models.google_llm import Gemini
from google.genai import types

from dev_team.config import IS_PRODUCTION

PROVIDERS: dict[str, dict[str, Any]] = {
    "google": {
        "id": "google",
        "label": "Google Gemini (AI Studio)",
        "env_var": "GOOGLE_API_KEY",
        "default_model": "gemini-3.5-flash-lite",
        "suggested_models": ["gemini-3.5-flash-lite", "gemini-2.5-pro"],
        "prefix": "",
        "requires_key": True,
        "supports_base_url": False,
    },
    "openai": {
        "id": "openai",
        "label": "OpenAI",
        "env_var": "OPENAI_API_KEY",
        "default_model": "openai/gpt-4o-mini",
        "suggested_models": ["openai/gpt-4o-mini", "openai/gpt-4o", "openai/o3-mini"],
        "prefix": "openai/",
        "requires_key": True,
        "supports_base_url": False,
    },
    "anthropic": {
        "id": "anthropic",
        "label": "Anthropic Claude",
        "env_var": "ANTHROPIC_API_KEY",
        "default_model": "anthropic/claude-sonnet-4-20250514",
        "suggested_models": ["anthropic/claude-sonnet-4-20250514", "anthropic/claude-3-5-haiku-latest"],
        "prefix": "anthropic/",
        "requires_key": True,
        "supports_base_url": False,
    },
    "openrouter": {
        "id": "openrouter",
        "label": "OpenRouter (+200 modelos)",
        "env_var": "OPENROUTER_API_KEY",
        "default_model": "openrouter/google/gemini-2.5-pro",
        "suggested_models": [
            "openrouter/google/gemini-2.5-pro",
            "openrouter/anthropic/claude-3.5-sonnet",
            "openrouter/deepseek/deepseek-chat",
        ],
        "prefix": "openrouter/",
        "requires_key": True,
        "supports_base_url": False,
    },
    "groq": {
        "id": "groq",
        "label": "Groq",
        "env_var": "GROQ_API_KEY",
        "default_model": "groq/llama-3.3-70b-versatile",
        "suggested_models": ["groq/llama-3.3-70b-versatile", "groq/llama-3.1-8b-instant"],
        "prefix": "groq/",
        "requires_key": True,
        "supports_base_url": False,
    },
    "custom": {
        "id": "custom",
        "label": "Custom (OpenAI-compatible / Ollama / DeepSeek)",
        "env_var": "CUSTOM_LLM_API_KEY",
        "default_model": "openai/llama3.2",
        "suggested_models": ["openai/llama3.2", "openai/deepseek-chat", "openai/grok-2"],
        "prefix": "openai/",
        "requires_key": False,
        "supports_base_url": True,
    },
}

_active_provider: str = os.getenv("ADK_PROVIDER", "google").strip().lower()
if _active_provider not in PROVIDERS:
    _active_provider = "google"

_dev_provider: str = os.getenv("ADK_DEV_PROVIDER", "").strip().lower()
if _dev_provider and _dev_provider not in PROVIDERS:
    _dev_provider = ""

_custom_base_url: str = os.getenv("CUSTOM_LLM_BASE_URL", "http://127.0.0.1:11434/v1").strip()


def get_active_provider() -> str:
    return _active_provider


def set_active_provider(provider_id: str) -> str:
    global _active_provider
    clean = provider_id.strip().lower()
    if clean not in PROVIDERS:
        raise ValueError(f"Proveedor no soportado: '{provider_id}'")
    _active_provider = clean
    return _active_provider


def get_dev_provider() -> str:
    """Devuelve el proveedor para Juniors/QA (si está vacío, hereda el principal)."""
    return _dev_provider or _active_provider


def set_dev_provider(provider_id: str | None) -> str:
    global _dev_provider
    clean = (provider_id or "").strip().lower()
    if not clean or clean == "same":
        _dev_provider = ""
        return get_dev_provider()
    if clean not in PROVIDERS:
        raise ValueError(f"Proveedor dev no soportado: '{provider_id}'")
    _dev_provider = clean
    return _dev_provider


def get_custom_base_url() -> str:
    return _custom_base_url


BLOCKED_METADATA_HOSTS = {
    "169.254.169.254",
    "metadata.google.internal",
    "metadata",
    "169.254.170.2",
}


def validate_custom_base_url(url: str) -> str:
    """Valida custom_base_url contra SSRF (bloquea metadata de GCP/AWS y red interna en producción)."""
    clean = url.strip()
    if not clean:
        raise ValueError("La URL base personalizada no puede estar vacía.")
    parsed = urlparse(clean)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("URL base inválida: debe usar http:// o https:// con un host válido.")

    host = parsed.hostname.lower()
    if host in BLOCKED_METADATA_HOSTS or host.endswith(".internal"):
        raise ValueError(f"Host bloqueado por política anti-SSRF: '{host}'.")

    try:
        ip = ipaddress.ip_address(host)
        if ip.is_link_local or ip.is_multicast or ip.is_reserved:
            raise ValueError(f"Dirección IP bloqueada por política anti-SSRF: '{host}'.")
        if IS_PRODUCTION and (ip.is_private or ip.is_loopback):
            raise ValueError("En producción (Cloud Run) no se permiten direcciones privadas o loopback.")
    except ValueError as exc:
        if "SSRF" in str(exc) or "producción" in str(exc):
            raise
        # Es un hostname DNS
        if IS_PRODUCTION:
            if parsed.scheme != "https":
                raise ValueError("En producción (Cloud Run) custom_base_url debe usar https://.")
            if host in {"localhost", "localhost.localdomain"}:
                raise ValueError("En producción (Cloud Run) no se permite localhost en custom_base_url.")
    return clean


def set_custom_base_url(url: str) -> str:
    global _custom_base_url
    validated = validate_custom_base_url(url)
    _custom_base_url = validated
    return _custom_base_url


def get_provider_info(provider_id: str | None = None) -> dict[str, Any]:
    pid = (provider_id or _active_provider).strip().lower()
    return PROVIDERS.get(pid, PROVIDERS["google"])


def list_providers() -> list[dict[str, Any]]:
    result = []
    for p in PROVIDERS.values():
        env_val = os.getenv(p["env_var"], "").strip()
        configured = (not p["requires_key"]) or (bool(env_val) and not env_val.startswith("tu_api_key"))
        result.append(
            {
                "id": p["id"],
                "label": p["label"],
                "env_var": p["env_var"],
                "default_model": p["default_model"],
                "suggested_models": p["suggested_models"],
                "requires_key": p["requires_key"],
                "supports_base_url": p["supports_base_url"],
                "configured_in_env": configured,
            }
        )
    return result


def normalize_model_for_provider(model_name: str, provider_id: str) -> str:
    info = get_provider_info(provider_id)
    clean = model_name.strip() or info["default_model"]
    prefix = info["prefix"]
    if prefix and not clean.startswith(prefix):
        if provider_id != "custom" and any(
            clean.startswith(other["prefix"]) for other in PROVIDERS.values() if other["prefix"]
        ):
            return info["default_model"]
        if clean.startswith("gemini-") and provider_id != "google":
            return info["default_model"]
        return f"{prefix}{clean}"
    return clean


def build_adk_model(
    model_name: str,
    provider_id: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
) -> Any:
    """Construye el objeto de modelo ADK apropiado (Gemini nativo o LiteLlm)."""
    pid = (provider_id or _active_provider).strip().lower()
    resolved_model = normalize_model_for_provider(model_name, pid)

    if pid == "google":
        return Gemini(
            model=resolved_model,
            retry_options=types.HttpRetryOptions(
                attempts=6,
                initial_delay=8.0,
                max_delay=60.0,
                exp_base=2.0,
                jitter=0.5,
                http_status_codes=[429, 500, 503, 504],
            ),
        )

    from google.adk.models.lite_llm import LiteLlm

    if pid == "custom":
        target_base = validate_custom_base_url((base_url or _custom_base_url).strip())
        target_key = (api_key or os.getenv("CUSTOM_LLM_API_KEY", "")).strip() or "ollama"
        return LiteLlm(model=resolved_model, api_base=target_base, api_key=target_key)

    kwargs: dict[str, Any] = {}
    if api_key and api_key.strip():
        kwargs["api_key"] = api_key.strip()
    return LiteLlm(model=resolved_model, **kwargs)
