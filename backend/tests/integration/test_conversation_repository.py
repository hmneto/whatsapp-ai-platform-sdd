from uuid import uuid4

from app.infrastructure.models import Conversation, DemoUser, Message
from sqlalchemy import select


def test_message_transactions_use_same_connection_and_preserve_sequence(db_engine):
    user_id = uuid4()
    conversation_id = uuid4()
    with db_engine.begin() as conn:
        conn.execute(DemoUser.__table__.insert().values(id=user_id, display_name="A", is_active=True))
        conn.execute(Conversation.__table__.insert().values(id=conversation_id, owner_id=user_id))
    with db_engine.connect() as conn:
        with conn.begin():
            conn.execute(Message.__table__.insert().values(conversation_id=conversation_id, sequence_number=1, role="user", content="oi"))
        with conn.begin():
            conn.execute(Message.__table__.insert().values(conversation_id=conversation_id, sequence_number=2, role="assistant", content="Olá"))
        rows = conn.execute(select(Message.sequence_number).where(Message.conversation_id == conversation_id).order_by(Message.sequence_number)).scalars().all()
    assert rows == [1, 2]
