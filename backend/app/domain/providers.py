from dataclasses import dataclass


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


class ProviderFailure(Exception):
    code = "provider_error"
    status_code = 503


class ProviderUnavailable(ProviderFailure):
    code = "provider_unavailable"


class ProviderTimeout(ProviderFailure):
    code = "provider_timeout"
    status_code = 504


class InvalidProviderReply(ProviderFailure):
    code = "provider_error"


class TurnSessionLost(ProviderFailure):
    code = "turn_session_lost"


class ConversationBusy(Exception):
    pass


class DemoIdentityInvalid(Exception):
    pass


class ConversationNotFound(Exception):
    pass
