import httpx

from app.domain.providers import ChatMessage, InvalidProviderReply, ProviderTimeout, ProviderUnavailable


class OllamaProvider:
    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model

    def generate(self, messages: list[ChatMessage], timeout: float) -> str:
        try:
            response = httpx.post(
                f"{self.base_url}/api/chat",
                json={"model": self.model, "messages": [m.__dict__ for m in messages], "stream": False},
                timeout=timeout,
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or payload.get("done") is not True:
                raise ProviderUnavailable("Provedor de IA indisponível.")

            message = payload.get("message")
            if not isinstance(message, dict) or message.get("role") != "assistant":
                raise ProviderUnavailable("Provedor de IA indisponível.")

            if "content" not in message:
                raise ProviderUnavailable("Provedor de IA indisponível.")

            content = message["content"]
            if not isinstance(content, str) or not content.strip():
                raise InvalidProviderReply("O provedor não retornou uma resposta utilizável.")
            return content
        except httpx.TimeoutException as exc:
            raise ProviderTimeout("Tempo limite do provedor.") from exc
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise ProviderUnavailable("Provedor de IA indisponível.") from exc
