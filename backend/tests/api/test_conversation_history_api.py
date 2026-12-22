from fastapi.testclient import TestClient

from app.main import create_app


def test_history_and_foreign_conversation_are_isolated(test_engine):
    with TestClient(create_app(engine=test_engine, provider_name="fake")) as client:
        users = client.get("/api/demo-users").json()["items"]
        owner_headers = {"X-Demo-User-Id": users[0]["id"]}
        other_headers = {"X-Demo-User-Id": users[1]["id"]}
        conversation_id = client.post("/api/conversations", headers=owner_headers).json()["id"]
        client.post(f"/api/conversations/{conversation_id}/messages", headers=owner_headers, json={"content": "histórico"})
        history = client.get(f"/api/conversations/{conversation_id}/messages", headers=owner_headers)
        assert history.status_code == 200
        assert [message["sequence_number"] for message in history.json()["items"]] == [1, 2]
        foreign = client.get(f"/api/conversations/{conversation_id}/messages", headers=other_headers)
        assert foreign.status_code == 404
        missing = client.get("/api/conversations/33333333-3333-4333-8333-333333333333/messages", headers=owner_headers)
        assert missing.status_code == foreign.status_code
        assert client.post(f"/api/conversations/{conversation_id}/messages", headers=other_headers, json={"content": "não"}).status_code == 404
