import httpx
import pytest

from app.domain.providers import ChatMessage, InvalidProviderReply, ProviderTimeout, ProviderUnavailable
from app.infrastructure.llm.ollama import OllamaProvider
from tests.unit.conftest import make_http_response


def test_ollama_posts_ordered_non_streaming_messages_and_reads_completed_reply(scripted_http_post):
    scripted_http_post.response = make_http_response(
        200,
        {
            "done": True,
            "message": {"role": "assistant", "content": "Olá, microempreendedor."},
        },
    )
    provider = OllamaProvider("http://ollama.test:11434/", "test-model")
    messages = [ChatMessage("user", "Primeira pergunta"), ChatMessage("assistant", "Resposta anterior")]

    result = provider.generate(messages, timeout=7.5)

    assert result == "Olá, microempreendedor."
    assert len(scripted_http_post.calls) == 1
    url, kwargs = scripted_http_post.calls[0]
    assert url == "http://ollama.test:11434/api/chat"
    assert kwargs["timeout"] == 7.5
    assert kwargs["json"] == {
        "model": "test-model",
        "messages": [
            {"role": "user", "content": "Primeira pergunta"},
            {"role": "assistant", "content": "Resposta anterior"},
        ],
        "stream": False,
    }


@pytest.mark.parametrize(
    "body",
    [
        [],
        {"done": True, "message": "bad-shape"},
        {"done": False, "message": {"role": "assistant", "content": "incompleta"}},
        {"done": True, "message": {"role": "user", "content": "wrong role"}},
        {"done": True, "message": {"role": "assistant"}},
    ],
)
def test_ollama_rejects_malformed_or_incomplete_responses(scripted_http_post, body):
    scripted_http_post.response = make_http_response(200, body)
    provider = OllamaProvider("http://ollama.test:11434", "test-model")

    with pytest.raises(ProviderUnavailable):
        provider.generate([ChatMessage("user", "Pergunta")], timeout=3)


@pytest.mark.parametrize("content", [None, "", "   ", 17])
def test_ollama_rejects_empty_or_non_text_replies(scripted_http_post, content):
    scripted_http_post.response = make_http_response(
        200,
        {"done": True, "message": {"role": "assistant", "content": content}},
    )
    provider = OllamaProvider("http://ollama.test:11434", "test-model")

    with pytest.raises(InvalidProviderReply):
        provider.generate([ChatMessage("user", "Pergunta")], timeout=3)


def test_ollama_maps_http_failures_without_exposing_provider_body(scripted_http_post):
    marker = "private-provider-error-body"
    scripted_http_post.response = make_http_response(404, {"error": marker})
    provider = OllamaProvider("http://ollama.test:11434", "missing-model")

    with pytest.raises(ProviderUnavailable) as caught:
        provider.generate([ChatMessage("user", "Pergunta")], timeout=3)

    assert marker not in str(caught.value)


def test_ollama_maps_httpx_timeouts_to_provider_timeout(scripted_http_post):
    scripted_http_post.error = httpx.ReadTimeout("provider timeout")
    provider = OllamaProvider("http://ollama.test:11434", "test-model")

    with pytest.raises(ProviderTimeout):
        provider.generate([ChatMessage("user", "Pergunta")], timeout=3)
