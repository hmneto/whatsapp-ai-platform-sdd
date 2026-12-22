import logging
from time import monotonic
from uuid import UUID

from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError

from app.application.ports import ConversationRepository, ConversationTurnLock, LLMProvider
from app.domain.conversations import normalize_user_text, validate_assistant_reply
from app.domain.providers import ChatMessage, ConversationBusy, ProviderFailure, TurnSessionLost

logger = logging.getLogger("whatsapp_ai.application.conversations")


class ConversationService:
    def __init__(
        self,
        engine: Engine,
        provider: LLMProvider,
        repository: ConversationRepository,
        turn_lock: ConversationTurnLock,
        timeout: float = 30.0,
    ):
        self.engine = engine
        self.provider = provider
        self.timeout = timeout
        self.repository = repository
        self.turn_lock = turn_lock

    def require_user(self, user_id: UUID | None) -> UUID:
        return self.repository.require_user(user_id)

    def list_demo_users(self) -> list[dict]:
        return self.repository.list_demo_users()

    def create_conversation(self, owner_id: UUID) -> dict:
        return self.repository.create_conversation(owner_id)

    def list_conversations(self, owner_id: UUID) -> list[dict]:
        return self.repository.list_conversations(owner_id)

    def list_messages(self, owner_id: UUID, conversation_id: UUID) -> list[dict]:
        self.repository.lock_key_for_owned_conversation(owner_id, conversation_id)
        with self.engine.connect() as connection:
            return self.repository.read_messages(connection, conversation_id)

    def send_message(self, owner_id: UUID, conversation_id: UUID, raw_content: str) -> dict:
        content = normalize_user_text(raw_content)
        lock_key = self.repository.lock_key_for_owned_conversation(owner_id, conversation_id)
        connection = self.engine.connect()
        acquired = False
        user_message = None
        try:
            acquired = self.turn_lock.acquire(connection, lock_key)
            if not acquired:
                raise ConversationBusy()
            user_message = self.repository.persist_user_message(connection, conversation_id, content)
            history = self.repository.read_messages(connection, conversation_id)
            prompt = [ChatMessage(role=item["role"], content=item["content"]) for item in history]
            # SQLAlchemy autobegins a read transaction for the history query. Commit it
            # before waiting on the provider so the checked-out session holds no open tx.
            connection.commit()
            provider_name = getattr(
                self.provider,
                "provider_name",
                type(self.provider).__name__.removesuffix("Provider").lower(),
            )
            started_at = monotonic()
            try:
                answer = self.provider.generate(prompt, self.timeout)
                reply = validate_assistant_reply(answer)
            except Exception as exc:
                duration_ms = max(0, int((monotonic() - started_at) * 1000))
                code = (
                    exc.code if isinstance(exc, ProviderFailure) else "provider_internal_error"
                )
                logger.warning(
                    "llm_provider_call provider=%s outcome=failure code=%s duration_ms=%d",
                    provider_name,
                    code,
                    duration_ms,
                )
                if isinstance(exc, ProviderFailure):
                    exc.user_message_id = user_message["id"]
                raise
            duration_ms = max(0, int((monotonic() - started_at) * 1000))
            logger.info(
                "llm_provider_call provider=%s outcome=success duration_ms=%d",
                provider_name,
                duration_ms,
            )
            assistant_message = self.repository.persist_assistant_message(connection, conversation_id, reply)
            return {"user_message": user_message, "assistant_message": assistant_message}
        except DBAPIError as exc:
            connection.invalidate(exc)
            if user_message is not None:
                failure = TurnSessionLost()
                failure.user_message_id = user_message["id"]
                raise failure from exc
            raise
        finally:
            if acquired:
                try:
                    if not connection.invalidated and self.turn_lock.release(connection, lock_key):
                        connection.close()
                    else:
                        if not connection.invalidated:
                            connection.invalidate()
                        connection.close()
                except Exception:
                    if not connection.invalidated:
                        connection.invalidate()
                    connection.close()
            elif not connection.closed:
                connection.close()
