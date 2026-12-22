import logging
from uuid import uuid4

import pytest

from app.application.conversations import ConversationService
from app.domain.providers import ProviderUnavailable


class StubConnection:
    invalidated = False
    closed = False

    def commit(self):
        pass

    def close(self):
        self.closed = True

    def invalidate(self, exception=None):
        self.invalidated = True


class StubEngine:
    def connect(self):
        return StubConnection()


class StubRepository:
    def lock_key_for_owned_conversation(self, owner_id, conversation_id):
        return 17

    def persist_user_message(self, connection, conversation_id, content):
        return {"id": "user-message", "role": "user", "content": content}

    def read_messages(self, connection, conversation_id):
        return [{"role": "user", "content": "mensagem privada"}]

    def persist_assistant_message(self, connection, conversation_id, content):
        return {"id": "assistant-message", "role": "assistant", "content": content}


class StubTurnLock:
    def acquire(self, connection, key):
        return True

    def release(self, connection, key):
        return True


class SuccessfulProvider:
    provider_name = "ollama"

    def generate(self, messages, timeout):
        return "resposta privada"


class FailedProvider:
    provider_name = "openrouter"

    def generate(self, messages, timeout):
        raise ProviderUnavailable("corpo privado sk-test-sentinel-not-a-real-secret")


def _service(provider):
    return ConversationService(
        StubEngine(), provider, StubRepository(), StubTurnLock()
    )


def test_provider_success_logs_deterministic_latency_without_response_content(
    monkeypatch, caplog
):
    timestamps = iter((10.0, 10.125))
    monkeypatch.setattr("app.application.conversations.monotonic", lambda: next(timestamps))
    caplog.set_level(logging.INFO, logger="whatsapp_ai.application.conversations")

    result = _service(SuccessfulProvider()).send_message(uuid4(), uuid4(), "Oi")

    assert result["assistant_message"]["content"] == "resposta privada"
    assert "provider=ollama" in caplog.text
    assert "outcome=success" in caplog.text
    assert "duration_ms=125" in caplog.text
    assert "resposta privada" not in caplog.text
    assert "mensagem privada" not in caplog.text


def test_provider_failure_logs_deterministic_latency_and_safe_code_only(
    monkeypatch, caplog
):
    timestamps = iter((20.0, 20.25))
    monkeypatch.setattr("app.application.conversations.monotonic", lambda: next(timestamps))
    caplog.set_level(logging.INFO, logger="whatsapp_ai.application.conversations")

    with pytest.raises(ProviderUnavailable):
        _service(FailedProvider()).send_message(uuid4(), uuid4(), "Oi")

    assert "provider=openrouter" in caplog.text
    assert "outcome=failure" in caplog.text
    assert "duration_ms=250" in caplog.text
    assert "code=provider_unavailable" in caplog.text
    assert "sk-test-sentinel-not-a-real-secret" not in caplog.text
    assert "corpo privado" not in caplog.text
    assert "mensagem privada" not in caplog.text
