from fastapi.testclient import TestClient

from app.main import create_app


def test_provider_failure_keeps_user_message_and_returns_503(test_engine):
    with TestClient(create_app(engine=test_engine, provider_name="fake")) as client:
        user = client.get("/api/demo-users").json()["items"][0]
        headers = {"X-Demo-User-Id": user["id"]}
        conversation_id = client.post("/api/conversations", headers=headers).json()["id"]
        response = client.post(f"/api/conversations/{conversation_id}/messages", headers=headers, json={"content": "[fake:error]"})
        assert response.status_code == 503
        assert response.json()["code"] == "provider_unavailable"
        assert response.json()["user_message_persisted"] is True
        history = client.get(f"/api/conversations/{conversation_id}/messages", headers=headers).json()["items"]
        assert [message["role"] for message in history] == ["user"]


def test_timeout_returns_504_and_keeps_only_user_message(test_engine):
    with TestClient(create_app(engine=test_engine, provider_name="fake")) as client:
        user = client.get("/api/demo-users").json()["items"][0]
        headers = {"X-Demo-User-Id": user["id"]}
        conversation_id = client.post("/api/conversations", headers=headers).json()["id"]
        response = client.post(f"/api/conversations/{conversation_id}/messages", headers=headers, json={"content": "[fake:timeout]"})
        assert response.status_code == 504
        assert response.json()["code"] == "provider_timeout"
        history = client.get(f"/api/conversations/{conversation_id}/messages", headers=headers).json()["items"]
        assert [message["role"] for message in history] == ["user"]


def test_lost_turn_session_has_safe_503_contract(test_engine):
    from app.domain.providers import TurnSessionLost

    class LostSessionProvider:
        def generate(self, messages, timeout):
            raise TurnSessionLost()

    with TestClient(create_app(engine=test_engine, provider=LostSessionProvider())) as client:
        user = client.get("/api/demo-users").json()["items"][0]
        headers = {"X-Demo-User-Id": user["id"]}
        conversation_id = client.post("/api/conversations", headers=headers).json()["id"]
        response = client.post(f"/api/conversations/{conversation_id}/messages", headers=headers, json={"content": "teste de sessão"})
        assert response.status_code == 503
        assert response.json()["code"] == "turn_session_lost"
        assert response.json()["user_message_persisted"] is True
        assert response.json()["user_message_id"]
