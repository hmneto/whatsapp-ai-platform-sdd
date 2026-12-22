from concurrent.futures import ThreadPoolExecutor
from threading import Event

from fastapi.testclient import TestClient

from app.domain.providers import ChatMessage
from app.main import create_app


def test_same_conversation_concurrent_request_is_409_without_history_change(test_engine):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from app.domain.providers import ChatMessage

    class DelayedProvider:
        def __init__(self):
            self.started = Event()
            self.finish = Event()
        def generate(self, messages: list[ChatMessage], timeout: float) -> str:
            self.started.set()
            assert self.finish.wait(timeout=5)
            return "Resposta atrasada"

    provider = DelayedProvider()
    with TestClient(create_app(engine=test_engine, provider=provider)) as client:
        user = client.get("/api/demo-users").json()["items"][0]
        headers = {"X-Demo-User-Id": user["id"]}
        conversation_id = client.post("/api/conversations", headers=headers).json()["id"]
        with ThreadPoolExecutor(max_workers=1) as executor:
            first = executor.submit(client.post, f"/api/conversations/{conversation_id}/messages", headers=headers, json={"content": "primeiro"})
            assert provider.started.wait(timeout=3)
            rejected = client.post(f"/api/conversations/{conversation_id}/messages", headers=headers, json={"content": "segundo"})
            assert rejected.status_code == 409
            assert rejected.json()["user_message_persisted"] is False
            provider.finish.set()
            assert first.result(timeout=5).status_code == 201
        history = client.get(f"/api/conversations/{conversation_id}/messages", headers=headers).json()["items"]
        assert [item["content"] for item in history] == ["primeiro", "Resposta atrasada"]
