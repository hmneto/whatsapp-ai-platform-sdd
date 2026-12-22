from fastapi.testclient import TestClient

from app.domain.providers import ChatMessage
from app.main import create_app


class RecordingProvider:
    def __init__(self):
        self.calls: list[list[ChatMessage]] = []

    def generate(self, messages: list[ChatMessage], timeout: float) -> str:
        self.calls.append(list(messages))
        return f"Resposta gravada {len(self.calls)}"


def test_provider_context_is_ordered_and_limited_to_selected_owned_conversation(test_engine):
    provider = RecordingProvider()
    with TestClient(create_app(engine=test_engine, provider=provider)) as client:
        users = client.get("/api/demo-users").json()["items"]
        first_user_headers = {"X-Demo-User-Id": users[0]["id"]}
        second_user_headers = {"X-Demo-User-Id": users[1]["id"]}

        first_conversation = client.post("/api/conversations", headers=first_user_headers).json()
        second_conversation = client.post("/api/conversations", headers=first_user_headers).json()
        other_user_conversation = client.post("/api/conversations", headers=second_user_headers).json()

        def send(conversation: dict, headers: dict[str, str], text: str):
            response = client.post(
                f"/api/conversations/{conversation['id']}/messages",
                headers=headers,
                json={"content": text},
            )
            assert response.status_code == 201

        send(first_conversation, first_user_headers, "A: primeira")
        send(first_conversation, first_user_headers, "A: continuação")
        send(second_conversation, first_user_headers, "B: conversa independente")
        send(other_user_conversation, second_user_headers, "C: outra identidade")

    assert provider.calls == [
        [ChatMessage("user", "A: primeira")],
        [
            ChatMessage("user", "A: primeira"),
            ChatMessage("assistant", "Resposta gravada 1"),
            ChatMessage("user", "A: continuação"),
        ],
        [ChatMessage("user", "B: conversa independente")],
        [ChatMessage("user", "C: outra identidade")],
    ]
