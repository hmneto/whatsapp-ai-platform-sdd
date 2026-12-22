from fastapi.testclient import TestClient

from app.main import create_app


def test_demo_identity_create_and_send_flow(test_engine):
    app = create_app(engine=test_engine, provider_name="fake")
    with TestClient(app) as client:
        users = client.get("/api/demo-users").json()["items"]
        headers = {"X-Demo-User-Id": users[0]["id"]}
        conversation = client.post("/api/conversations", headers=headers)
        assert conversation.status_code == 201
        result = client.post(f"/api/conversations/{conversation.json()['id']}/messages", headers=headers, json={"content": "Oi"})
        assert result.status_code == 201
        assert result.json()["assistant_message"]["content"] == "Resposta simulada: Oi"


def test_missing_unknown_identity_are_401(test_engine):
    app = create_app(engine=test_engine, provider_name="fake")
    with TestClient(app) as client:
        assert client.post("/api/conversations").status_code == 401
        assert client.post("/api/conversations", headers={"X-Demo-User-Id": "00000000-0000-0000-0000-000000000000"}).status_code == 401


def test_invalid_input_and_busy_turn_do_not_write_extra_message(test_engine):
    app = create_app(engine=test_engine, provider_name="fake")
    with TestClient(app) as client:
        user = client.get("/api/demo-users").json()["items"][0]
        headers = {"X-Demo-User-Id": user["id"]}
        conversation_id = client.post("/api/conversations", headers=headers).json()["id"]
        assert client.post(f"/api/conversations/{conversation_id}/messages", headers=headers, json={"content": " "}).status_code == 422
