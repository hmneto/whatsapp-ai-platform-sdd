import httpx

from app.domain.providers import ChatMessage, ProviderTimeout, ProviderUnavailable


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
            return response.json()["message"]["content"]
        except httpx.TimeoutException as exc:
            raise ProviderTimeout("Tempo limite do provedor.") from exc
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise ProviderUnavailable("Provedor de IA indisponível.") from exc
