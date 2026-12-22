import pytest

from app.config import Settings
from app.infrastructure.llm import build_provider
from app.infrastructure.llm.fake import FakeProvider
from app.infrastructure.llm.ollama import OllamaProvider
from app.infrastructure.llm.openrouter import OpenRouterProvider


def test_fake_provider_is_the_default(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    settings = Settings(_env_file=None)

    assert settings.llm_provider == "fake"
    assert isinstance(build_provider(settings.llm_provider, settings), FakeProvider)


def test_provider_factory_selects_ollama_from_server_settings():
    settings = Settings(
        _env_file=None,
        llm_provider="ollama",
        ollama_base_url="http://ollama.test:11434",
        ollama_model="test-model",
    )

    provider = build_provider(settings.llm_provider, settings)

    assert isinstance(provider, OllamaProvider)
    assert provider.base_url == "http://ollama.test:11434"
    assert provider.model == "test-model"


def test_provider_factory_selects_openrouter_from_server_settings():
    settings = Settings(
        _env_file=None,
        llm_provider="openrouter",
        openrouter_api_key="sk-test-sentinel-not-a-real-secret",
        openrouter_base_url="https://openrouter.test/api/v1",
        openrouter_model="provider/test-model",
    )

    provider = build_provider(settings.llm_provider, settings)

    assert isinstance(provider, OpenRouterProvider)
    assert provider.api_key == "sk-test-sentinel-not-a-real-secret"
    assert provider.base_url == "https://openrouter.test/api/v1"
    assert provider.model == "provider/test-model"


def test_provider_factory_rejects_unknown_provider_name():
    with pytest.raises(ValueError, match="Provedor desconhecido"):
        build_provider("unknown", Settings(_env_file=None))
