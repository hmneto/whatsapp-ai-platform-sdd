import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest
from sqlalchemy import event, text

from app.application.conversations import ConversationService
from app.domain.providers import ConversationBusy, TurnSessionLost
from app.infrastructure.llm.fake import FakeProvider
from app.infrastructure.models import Conversation, DemoUser
from app.infrastructure.repositories import SqlConversationRepository
from app.infrastructure.conversation_locks import PostgresSessionTurnLock


class DelayedProvider:
    def __init__(self):
        self.started = Event()
        self.finish = Event()

    def generate(self, messages, timeout):
        self.started.set()
        assert self.finish.wait(timeout=5)
        return "Resposta atrasada"


def _service(engine, provider, timeout=30, turn_lock=None):
    return ConversationService(engine, provider, SqlConversationRepository(engine), turn_lock or PostgresSessionTurnLock(), timeout)


def _conversation(db_engine):
    user_id = uuid4()
    conversation_id = uuid4()
    with db_engine.begin() as conn:
        conn.execute(DemoUser.__table__.insert().values(id=user_id, display_name="A", is_active=True))
        conn.execute(Conversation.__table__.insert().values(id=conversation_id, owner_id=user_id))
        key = conn.execute(text("select turn_lock_key from conversations where id=:id"), {"id": conversation_id}).scalar_one()
    return user_id, conversation_id, key


def test_same_conversation_excluded_and_different_keys_independent(db_engine):
    _, _, key1 = _conversation(db_engine)
    _, _, key2 = _conversation(db_engine)
    first, second, third = db_engine.connect(), db_engine.connect(), db_engine.connect()
    try:
        from app.infrastructure.conversation_locks import try_acquire_turn_lock, release_turn_lock
        assert try_acquire_turn_lock(first, key1)
        assert not try_acquire_turn_lock(second, key1)
        assert try_acquire_turn_lock(third, key2)
    finally:
        release_turn_lock(first, key1)
        release_turn_lock(third, key2)
        second.close()


def test_successful_turn_uses_minimum_one_connection_pool(db_engine_factory):
    engine = db_engine_factory(pool_size=1, max_overflow=0, pool_timeout=1)
    with engine.begin() as conn:
        conn.execute(DemoUser.__table__.insert().values(id=uuid4(), display_name="A", is_active=True))
    with engine.connect() as conn:
        demo_id = conn.execute(text("select id from demo_users where display_name='A' limit 1")).scalar_one()
    with engine.begin() as conn:
        conversation_id = uuid4()
        conn.execute(Conversation.__table__.insert().values(id=conversation_id, owner_id=demo_id))
    result = _service(engine, FakeProvider()).send_message(demo_id, conversation_id, "Oi")
    assert result["assistant_message"]["content"] == "Resposta simulada: Oi"
    engine.dispose()


def test_session_loss_discards_late_reply_and_allows_new_process_lock(db_engine):
    from app.infrastructure.conversation_locks import try_acquire_turn_lock, release_turn_lock

    owner_id, conversation_id, key = _conversation(db_engine)
    provider = DelayedProvider()
    service = _service(db_engine, provider, timeout=5)
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(service.send_message, owner_id, conversation_id, "antes da perda")
        assert provider.started.wait(timeout=3)
        with db_engine.connect() as observer:
            pid = observer.execute(text("""
                select pid from pg_locks
                where locktype='advisory' and granted and classid=:ns and objid=:key
                limit 1
            """), {"ns": 874201, "key": key}).scalar_one()
            terminated = observer.execute(
                text("select pg_terminate_backend(:pid, :timeout_ms)"),
                {"pid": pid, "timeout_ms": 5_000},
            ).scalar_one()
            assert terminated, "PostgreSQL backend did not terminate within 5 seconds"
            observer.commit()
        replacement = db_engine.connect()
        try:
            assert try_acquire_turn_lock(replacement, key)
            release_turn_lock(replacement, key)
        finally:
            replacement.close()
        provider.finish.set()
        with pytest.raises(TurnSessionLost):
            future.result(timeout=5)
    with db_engine.connect() as conn:
        roles = conn.execute(text("select role from messages where conversation_id=:id order by sequence_number"), {"id": conversation_id}).scalars().all()
    assert roles == ["user"]


def test_unlock_failure_invalidates_connection_and_is_not_reused(db_engine):
    owner_id, conversation_id, _ = _conversation(db_engine)
    seen = {"invalidations": []}

    def record_invalidation(dbapi_connection, connection_record, exception):
        seen["invalidations"].append(connection_record)

    class FailingUnlock:
        def acquire(self, connection, key):
            return PostgresSessionTurnLock().acquire(connection, key)
        def release(self, connection, key):
            seen["connection"] = connection
            seen["pid"] = connection.execute(text("select pg_backend_pid()")).scalar_one()
            raise RuntimeError("injected unlock failure")

    event.listen(db_engine, "invalidate", record_invalidation)
    try:
        result = _service(db_engine, FakeProvider(), turn_lock=FailingUnlock()).send_message(owner_id, conversation_id, "Oi")
    finally:
        event.remove(db_engine, "invalidate", record_invalidation)
    assert result["assistant_message"]["content"].startswith("Resposta simulada:")
    assert len(seen["invalidations"]) == 1
    with db_engine.connect() as replacement:
        replacement_pid = replacement.execute(text("select pg_backend_pid()")).scalar_one()
    assert replacement_pid != seen["pid"]


def test_timeout_and_provider_error_release_lock(db_engine):
    from app.domain.providers import ProviderTimeout, ProviderUnavailable
    from app.infrastructure.conversation_locks import try_acquire_turn_lock

    class FailureProvider:
        def __init__(self, exception): self.exception = exception
        def generate(self, messages, timeout): raise self.exception

    for exception in (ProviderTimeout("timeout"), ProviderUnavailable("down")):
        owner_id, conversation_id, key = _conversation(db_engine)
        with pytest.raises(type(exception)):
            _service(db_engine, FailureProvider(exception)).send_message(owner_id, conversation_id, "Oi")
        with db_engine.connect() as conn:
            assert try_acquire_turn_lock(conn, key)
            from app.infrastructure.conversation_locks import release_turn_lock
            release_turn_lock(conn, key)


def test_cancelled_provider_turn_releases_lock(db_engine):
    from app.infrastructure.conversation_locks import try_acquire_turn_lock, release_turn_lock

    class CancelledProvider:
        def generate(self, messages, timeout):
            raise asyncio.CancelledError()

    owner_id, conversation_id, key = _conversation(db_engine)
    with pytest.raises(asyncio.CancelledError):
        _service(db_engine, CancelledProvider()).send_message(owner_id, conversation_id, "cancelar")
    with db_engine.connect() as conn:
        assert try_acquire_turn_lock(conn, key)
        release_turn_lock(conn, key)
