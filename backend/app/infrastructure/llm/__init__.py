from app.config import Settings
from app.infrastructure.llm.fake import FakeProvider
from app.infrastructure.llm.ollama import OllamaProvider
from app.infrastructure.llm.openrouter import OpenRouterProvider


def build_provider(name: str, settings: Settings):
    if name == "fake":
        return FakeProvider()
    if name == "ollama":
        return OllamaProvider(settings.ollama_base_url, settings.ollama_model)
    if name == "openrouter":
        return OpenRouterProvider(settings.openrouter_base_url, settings.openrouter_model, settings.openrouter_api_key)
    raise ValueError(f"Provedor desconhecido: {name}")
