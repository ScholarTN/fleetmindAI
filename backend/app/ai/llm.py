"""Thin client for any OpenAI-compatible chat API (Groq, OpenAI, Ollama)."""
from dataclasses import dataclass

from app.core.config import settings


@dataclass(frozen=True)
class Provider:
    name: str
    model: str
    base_url: str | None
    api_key: str


def resolve_provider() -> Provider | None:
    choice = settings.LLM_PROVIDER
    options = {
        "groq": Provider("groq", settings.GROQ_MODEL, "https://api.groq.com/openai/v1", settings.GROQ_API_KEY),
        "openai": Provider("openai", settings.OPENAI_MODEL, None, settings.OPENAI_API_KEY),
        "ollama": Provider("ollama", settings.OLLAMA_MODEL, settings.OLLAMA_BASE_URL.rstrip("/") + "/v1", "ollama"),
    }
    if choice == "offline":
        return None
    if choice in options:
        p = options[choice]
        return p if (p.api_key or p.name == "ollama") else None
    # auto: first provider with credentials (Ollama must be chosen explicitly)
    for name in ("groq", "openai"):
        if options[name].api_key:
            return options[name]
    return None


def get_client(provider: Provider):
    from openai import AsyncOpenAI

    return AsyncOpenAI(api_key=provider.api_key, base_url=provider.base_url,
                       timeout=settings.LLM_TIMEOUT_SECONDS, max_retries=1)
