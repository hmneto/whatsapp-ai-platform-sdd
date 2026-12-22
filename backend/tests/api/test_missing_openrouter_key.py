import logging

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _configure_openrouter(monkeypatch, api_key: str):
    settings = Settings(
        _env_file=None,
        llm_provider="openrouter",
        openrouter_api_key=api_key,
        openrouter_base_url="https://openrouter.test/api/v1",
        openrouter_model="provider/test-model",
    )
    monkeypatch.setattr("app.main.get_settings", lambda: settings)


def _create_conversation(client: TestClient) -> tuple[dict, dict[str, str]]:
    user = client.get("/api/demo-users").json()["items"][0]
    headers = {"X-Demo-User-Id": user["id"]}
    conversation = client.post("/api/conversations", headers=headers).json()
    return conversation, headers


def test_missing_openrouter_key_allows_startup_and_preserves_user_message(monkeypatch, test_engine):
    _configure_openrouter(monkeypatch, "")

    with TestClient(create_app(engine=test_engine)) as client:
        conversation, headers = _create_conversation(client)
        response = client.post(
            f"/api/conversations/{conversation['id']}/messages",
            headers=headers,
            json={"content": "Teste de chave ausente"},
        )

        assert response.status_code == 503
        assert response.json()["code"] == "provider_unavailable"
        assert response.json()["user_message_persisted"] is True
        history = client.get(
            f"/api/conversations/{conversation['id']}/messages", headers=headers
        ).json()["items"]
        assert [item["role"] for item in history] == ["user"]


def test_rejected_openrouter_key_and_error_body_never_reach_api_or_logs(
    monkeypatch, test_engine, caplog
):
    sentinel = "sk-test-sentinel-not-a-real-secret"
    body_marker = "private-openrouter-error-body-sentinel"
    _configure_openrouter(monkeypatch, sentinel)

    def rejected_request(url, **kwargs):
        assert kwargs["headers"]["Authorization"] == f"Bearer {sentinel}"
        return httpx.Response(
            401,
            json={"error": {"message": f"{body_marker}: {sentinel}"}},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", rejected_request)
    caplog.set_level(logging.DEBUG)

    with TestClient(create_app(engine=test_engine)) as client:
        conversation, headers = _create_conversation(client)
        response = client.post(
            f"/api/conversations/{conversation['id']}/messages",
            headers=headers,
            json={"content": "Teste de credencial rejeitada"},
        )

        assert response.status_code == 503
        assert response.json()["code"] == "provider_unavailable"
        assert response.json()["user_message_persisted"] is True
        history = client.get(
            f"/api/conversations/{conversation['id']}/messages", headers=headers
        ).json()["items"]
        assert [item["role"] for item in history] == ["user"]

    assert sentinel not in response.text
    assert body_marker not in response.text
    assert sentinel not in caplog.text
    assert body_marker not in caplog.text
