from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.engine import Connection, Engine

from app.domain.providers import ConversationNotFound, DemoIdentityInvalid
from app.infrastructure.models import Conversation, DemoUser, Message
from app.infrastructure.seed import DEMO_USERS


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SqlConversationRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    def require_user(self, user_id: UUID | None) -> UUID:
        if user_id is None:
            raise DemoIdentityInvalid()
        with self.engine.connect() as connection:
            active = connection.execute(select(DemoUser.id).where(DemoUser.id == user_id, DemoUser.is_active.is_(True))).scalar_one_or_none()
        if active is None:
            raise DemoIdentityInvalid()
        return user_id

    def list_demo_users(self) -> list[dict]:
        with self.engine.connect() as connection:
            rows = connection.execute(select(DemoUser.id, DemoUser.display_name).where(DemoUser.is_active.is_(True)).order_by(DemoUser.display_name)).all()
        return [{"id": str(row.id), "display_name": row.display_name} for row in rows]

    def create_conversation(self, owner_id: UUID) -> dict:
        conversation_id = uuid4()
        now = utcnow()
        with self.engine.begin() as connection:
            connection.execute(Conversation.__table__.insert().values(id=conversation_id, owner_id=owner_id, next_sequence=1, created_at=now, updated_at=now))
            key = connection.execute(select(Conversation.turn_lock_key).where(Conversation.id == conversation_id)).scalar_one()
        return {"id": str(conversation_id), "created_at": now, "updated_at": now, "turn_lock_key": key}

    def list_conversations(self, owner_id: UUID) -> list[dict]:
        with self.engine.connect() as connection:
            rows = connection.execute(select(Conversation.id, Conversation.created_at, Conversation.updated_at).where(Conversation.owner_id == owner_id).order_by(Conversation.updated_at.desc())).all()
        return [{"id": str(row.id), "created_at": row.created_at, "updated_at": row.updated_at} for row in rows]

    def lock_key_for_owned_conversation(self, owner_id: UUID, conversation_id: UUID) -> int:
        # Release this temporary checkout before the lock-owning turn connection is acquired.
        with self.engine.connect() as connection:
            key = connection.execute(select(Conversation.turn_lock_key).where(Conversation.id == conversation_id, Conversation.owner_id == owner_id)).scalar_one_or_none()
        if key is None:
            raise ConversationNotFound()
        return key

    def read_messages(self, connection: Connection, conversation_id: UUID) -> list[dict]:
        rows = connection.execute(select(Message.__table__).where(Message.conversation_id == conversation_id).order_by(Message.sequence_number)).mappings().all()
        return [{"id": str(row["id"]), "conversation_id": str(row["conversation_id"]), "sequence_number": row["sequence_number"], "role": row["role"], "content": row["content"], "created_at": row["created_at"]} for row in rows]

    def persist_user_message(self, connection: Connection, conversation_id: UUID, content: str) -> dict:
        return self._persist_message(connection, conversation_id, content, "user")

    def persist_assistant_message(self, connection: Connection, conversation_id: UUID, content: str) -> dict:
        return self._persist_message(connection, conversation_id, content, "assistant")

    def _persist_message(self, connection: Connection, conversation_id: UUID, content: str, role: str) -> dict:
        now = utcnow()
        message_id = uuid4()
        with connection.begin():
            sequence = connection.execute(select(Conversation.next_sequence).where(Conversation.id == conversation_id)).scalar_one()
            connection.execute(update(Conversation).where(Conversation.id == conversation_id).values(next_sequence=sequence + 1, updated_at=now))
            connection.execute(Message.__table__.insert().values(id=message_id, conversation_id=conversation_id, sequence_number=sequence, role=role, content=content, created_at=now))
        return {"id": str(message_id), "conversation_id": str(conversation_id), "sequence_number": sequence, "role": role, "content": content, "created_at": now}
