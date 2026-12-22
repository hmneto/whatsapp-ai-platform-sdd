from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.application.ports import ConversationTurnLock

LOCK_NAMESPACE = 874201


class PostgresSessionTurnLock(ConversationTurnLock):
    def acquire(self, connection: Connection, key: int) -> bool:
        try:
            acquired = bool(connection.execute(text("SELECT pg_try_advisory_lock(:namespace, :key)"), {"namespace": LOCK_NAMESPACE, "key": key}).scalar_one())
            connection.commit()
            return acquired
        except Exception as exc:
            # A failed commit can leave lock acquisition outcome uncertain. Never pool
            # this physical PostgreSQL session with possibly active session state.
            if not connection.invalidated:
                connection.invalidate(exc)
            raise

    def release(self, connection: Connection, key: int) -> bool:
        released = bool(connection.execute(text("SELECT pg_advisory_unlock(:namespace, :key)"), {"namespace": LOCK_NAMESPACE, "key": key}).scalar_one())
        connection.commit()
        return released


def try_acquire_turn_lock(connection: Connection, key: int) -> bool:
    return PostgresSessionTurnLock().acquire(connection, key)


def release_turn_lock(connection: Connection, key: int) -> bool:
    return PostgresSessionTurnLock().release(connection, key)
