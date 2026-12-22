from uuid import UUID, uuid4

from app.application.conversations import ConversationService
from app.domain.providers import ChatMessage
from app.infrastructure.conversation_locks import PostgresSessionTurnLock
from app.infrastructure.llm.fake import FakeProvider
from app.infrastructure.models import DemoUser
from app.infrastructure.repositories import SqlConversationRepository


class RecordingFake(FakeProvider):
    def __init__(self):
        self.calls = []

    def generate(self, messages, timeout):
        self.calls.append(list(messages))
        return super().generate(messages, timeout)


def test_fake_reply_is_nonempty_and_context_is_conversation_and_user_scoped(db_engine):
    owner_id, other_id = uuid4(), uuid4()
    with db_engine.begin() as conn:
        conn.execute(DemoUser.__table__.insert(), [
            {"id": owner_id, "display_name": "Eval A", "is_active": True},
            {"id": other_id, "display_name": "Eval B", "is_active": True},
        ])
    repo = SqlConversationRepository(db_engine)
    first = repo.create_conversation(owner_id)
    second = repo.create_conversation(other_id)
    provider = RecordingFake()
    service = ConversationService(db_engine, provider, repo, PostgresSessionTurnLock())
    service.send_message(owner_id, UUID(first["id"]), "Meu caixa está apertado")
    service.send_message(owner_id, UUID(first["id"]), "E as vendas?")
    service.send_message(other_id, UUID(second["id"]), "Outra identidade")
    assert provider.calls[1] == [
        ChatMessage("user", "Meu caixa está apertado"),
        ChatMessage("assistant", "Resposta simulada: Meu caixa está apertado"),
        ChatMessage("user", "E as vendas?"),
    ]
    assert provider.calls[2] == [ChatMessage("user", "Outra identidade")]
    assert all(call and call[-1].content for call in provider.calls)
