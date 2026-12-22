import httpx

from app.domain.providers import ChatMessage, InvalidProviderReply, ProviderTimeout, ProviderUnavailable


class OpenRouterProvider:
    def __init__(self, base_url: str, model: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def generate(self, messages: list[ChatMessage], timeout: float) -> str:
        if not self.api_key:
            raise ProviderUnavailable("Provedor de IA indisponível.")

        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model, "messages": [m.__dict__ for m in messages], "stream": False},
                timeout=timeout,
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise ProviderUnavailable("Provedor de IA indisponível.")

            choices = payload.get("choices")
            if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
                raise ProviderUnavailable("Provedor de IA indisponível.")

            message = choices[0].get("message")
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
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderUnavailable("Provedor de IA indisponível.") from exc
