import httpx
import pytest

from app.domain.providers import ChatMessage, InvalidProviderReply, ProviderTimeout, ProviderUnavailable
from app.infrastructure.llm.openrouter import OpenRouterProvider
from tests.unit.conftest import make_http_response


def test_openrouter_posts_authorized_ordered_non_streaming_messages(scripted_http_post):
    scripted_http_post.response = make_http_response(
        200,
        {"choices": [{"message": {"role": "assistant", "content": "Resposta OpenRouter."}}]},
    )
    provider = OpenRouterProvider(
        "https://openrouter.test/api/v1/", "provider/test-model", "sk-test-sentinel-not-a-real-secret"
    )
    messages = [ChatMessage("user", "Pergunta inicial"), ChatMessage("assistant", "Resposta anterior")]

    result = provider.generate(messages, timeout=8)

    assert result == "Resposta OpenRouter."
    assert len(scripted_http_post.calls) == 1
    url, kwargs = scripted_http_post.calls[0]
    assert url == "https://openrouter.test/api/v1/chat/completions"
    assert kwargs["headers"]["Authorization"] == "Bearer sk-test-sentinel-not-a-real-secret"
    assert kwargs["timeout"] == 8
    assert kwargs["json"] == {
        "model": "provider/test-model",
        "messages": [
            {"role": "user", "content": "Pergunta inicial"},
            {"role": "assistant", "content": "Resposta anterior"},
        ],
        "stream": False,
    }


@pytest.mark.parametrize(
    "body",
    [
        [],
        {},
        {"choices": []},
        {"choices": [{"message": "bad-shape"}]},
        {"choices": [{"message": {"role": "user", "content": "wrong role"}}]},
        {"choices": [{"message": {"role": "assistant"}}]},
    ],
)
def test_openrouter_rejects_malformed_responses(scripted_http_post, body):
    scripted_http_post.response = make_http_response(200, body)
    provider = OpenRouterProvider("https://openrouter.test/api/v1", "provider/test-model", "test-key")

    with pytest.raises(ProviderUnavailable):
        provider.generate([ChatMessage("user", "Pergunta")], timeout=3)


@pytest.mark.parametrize("content", [None, "", "   ", 17])
def test_openrouter_rejects_empty_or_non_text_replies(scripted_http_post, content):
    scripted_http_post.response = make_http_response(
        200,
        {"choices": [{"message": {"role": "assistant", "content": content}}]},
    )
    provider = OpenRouterProvider("https://openrouter.test/api/v1", "provider/test-model", "test-key")

    with pytest.raises(InvalidProviderReply):
        provider.generate([ChatMessage("user", "Pergunta")], timeout=3)


def test_openrouter_maps_rejected_credential_without_exposing_error_body(scripted_http_post):
    marker = "private-openrouter-error-body"
    scripted_http_post.response = make_http_response(401, {"error": {"message": marker}})
    provider = OpenRouterProvider(
        "https://openrouter.test/api/v1", "provider/test-model", "sk-test-sentinel-not-a-real-secret"
    )

    with pytest.raises(ProviderUnavailable) as caught:
        provider.generate([ChatMessage("user", "Pergunta")], timeout=3)

    assert marker not in str(caught.value)
    assert "sk-test-sentinel-not-a-real-secret" not in str(caught.value)


def test_openrouter_maps_httpx_timeouts_to_provider_timeout(scripted_http_post):
    scripted_http_post.error = httpx.ReadTimeout("provider timeout")
    provider = OpenRouterProvider("https://openrouter.test/api/v1", "provider/test-model", "test-key")

    with pytest.raises(ProviderTimeout):
        provider.generate([ChatMessage("user", "Pergunta")], timeout=3)


def test_openrouter_without_api_key_fails_before_http_request(scripted_http_post):
    provider = OpenRouterProvider("https://openrouter.test/api/v1", "provider/test-model", "")

    with pytest.raises(ProviderUnavailable):
        provider.generate([ChatMessage("user", "Pergunta")], timeout=3)

    assert scripted_http_post.calls == []
