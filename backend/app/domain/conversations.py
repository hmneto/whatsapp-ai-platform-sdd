from app.domain.providers import InvalidProviderReply

MAX_USER_MESSAGE_LENGTH = 4000


def normalize_user_text(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("A mensagem deve ser texto.")
    normalized = value.strip()
    if not normalized:
        raise ValueError("A mensagem não pode ficar vazia.")
    if len(normalized) > MAX_USER_MESSAGE_LENGTH:
        raise ValueError("A mensagem deve ter no máximo 4.000 caracteres.")
    return normalized


def validate_assistant_reply(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidProviderReply("O provedor não retornou uma resposta utilizável.")
    return value.strip()
