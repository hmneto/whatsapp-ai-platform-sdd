from uuid import UUID
import logging

from fastapi import APIRouter, Header, HTTPException, Request, status

from app.application.conversations import ConversationService
from app.domain.providers import ConversationBusy, ConversationNotFound, DemoIdentityInvalid, ProviderFailure, TurnSessionLost
from app.interfaces.api.schemas import (
    ConversationList,
    ConversationResponse,
    DemoUserList,
    MessageList,
    SendMessageRequest,
    SendMessageResponse,
)

router = APIRouter(prefix="/api")
logger = logging.getLogger("whatsapp_ai.api")


def _service(request: Request) -> ConversationService:
    return request.app.state.conversation_service


def _user(service: ConversationService, raw_id: str | None) -> UUID:
    try:
        user_id = UUID(raw_id) if raw_id else None
    except (ValueError, TypeError):
        user_id = None
    try:
        return service.require_user(user_id)
    except DemoIdentityInvalid as exc:
        raise HTTPException(status_code=401, detail={"code": "demo_identity_invalid", "message": "Selecione uma identidade demonstrativa válida."}) from exc


def _raise_failure(exc: Exception, request_id: str | None = None):
    if isinstance(exc, ConversationBusy):
        logger.info("conversation_turn_rejected request_id=%s code=conversation_busy", request_id)
        raise HTTPException(status_code=409, detail={"code": "conversation_busy", "message": "Já existe um turno em andamento.", "user_message_persisted": False}) from exc
    if isinstance(exc, ConversationNotFound):
        raise HTTPException(status_code=404, detail={"code": "conversation_not_found", "message": "Conversa não encontrada."}) from exc
    if isinstance(exc, ProviderFailure):
        persisted = getattr(exc, "user_message_id", None) is not None
        detail = {"code": exc.code, "message": "Não foi possível concluir a resposta. Tente novamente mais tarde.", "user_message_persisted": persisted}
        if persisted:
            detail["user_message_id"] = getattr(exc, "user_message_id", None)
        logger.warning("conversation_turn_failed request_id=%s code=%s", request_id, exc.code)
        raise HTTPException(status_code=exc.status_code, detail=detail) from exc


@router.get("/demo-users", response_model=DemoUserList)
def demo_users(request: Request):
    return {"items": _service(request).list_demo_users()}


@router.get("/conversations", response_model=ConversationList)
def list_conversations(request: Request, x_demo_user_id: str | None = Header(default=None)):
    service = _service(request)
    user_id = _user(service, x_demo_user_id)
    return {"items": service.list_conversations(user_id)}


@router.post("/conversations", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(request: Request, x_demo_user_id: str | None = Header(default=None)):
    service = _service(request)
    user_id = _user(service, x_demo_user_id)
    return service.create_conversation(user_id)


@router.get("/conversations/{conversation_id}/messages", response_model=MessageList)
def list_messages(conversation_id: UUID, request: Request, x_demo_user_id: str | None = Header(default=None)):
    service = _service(request)
    user_id = _user(service, x_demo_user_id)
    try:
        return {"items": service.list_messages(user_id, conversation_id)}
    except ConversationNotFound as exc:
        _raise_failure(exc, getattr(request.state, "request_id", None))


@router.post("/conversations/{conversation_id}/messages", response_model=SendMessageResponse, status_code=status.HTTP_201_CREATED)
def send_message(conversation_id: UUID, body: SendMessageRequest, request: Request, x_demo_user_id: str | None = Header(default=None)):
    service = _service(request)
    user_id = _user(service, x_demo_user_id)
    try:
        return service.send_message(user_id, conversation_id, body.content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_message", "message": str(exc)}) from exc
    except (ConversationBusy, ConversationNotFound, ProviderFailure) as exc:
        _raise_failure(exc, getattr(request.state, "request_id", None))
