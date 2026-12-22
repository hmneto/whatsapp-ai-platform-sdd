import time

from app.domain.providers import ChatMessage, InvalidProviderReply, ProviderTimeout, ProviderUnavailable


class FakeProvider:
    def generate(self, messages: list[ChatMessage], timeout: float) -> str:
        latest = messages[-1].content if messages else ""
        if latest.startswith("[fake:delay]"):
            time.sleep(min(timeout / 2, 5.0))
            latest = latest.removeprefix("[fake:delay]").strip() or "mensagem"
        elif latest.startswith("[fake:error]"):
            raise ProviderUnavailable("Provedor de teste indisponível.")
        elif latest.startswith("[fake:timeout]"):
            raise ProviderTimeout("Tempo limite do provedor.")
        elif latest.startswith("[fake:empty]"):
            raise InvalidProviderReply("Resposta vazia do provedor.")
        return f"Resposta simulada: {latest}"
