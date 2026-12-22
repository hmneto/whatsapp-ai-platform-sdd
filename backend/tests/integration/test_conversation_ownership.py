from uuid import uuid4

import pytest

from app.infrastructure.models import Conversation, DemoUser, Message
from app.infrastructure.repositories import SqlConversationRepository
from app.domain.providers import ConversationNotFound


def test_conversations_and_messages_are_owner_scoped(db_engine):
    owner, other, conversation_id = uuid4(), uuid4(), uuid4()
    with db_engine.begin() as conn:
        conn.execute(DemoUser.__table__.insert(), [{"id": owner, "display_name": "Owner", "is_active": True}, {"id": other, "display_name": "Other", "is_active": True}])
        conn.execute(Conversation.__table__.insert().values(id=conversation_id, owner_id=owner))
        conn.execute(Message.__table__.insert().values(conversation_id=conversation_id, sequence_number=1, role="user", content="secret"))
    repository = SqlConversationRepository(db_engine)
    assert [item["id"] for item in repository.list_conversations(owner)] == [str(conversation_id)]
    assert repository.list_conversations(other) == []
    with pytest.raises(ConversationNotFound):
        repository.lock_key_for_owned_conversation(other, conversation_id)
