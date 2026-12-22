import httpx

from app.domain.providers import ChatMessage, ProviderTimeout, ProviderUnavailable


class OpenRouterProvider:
    def __init__(self, base_url: str, model: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def generate(self, messages: list[ChatMessage], timeout: float) -> str:
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model, "messages": [m.__dict__ for m in messages]},
                timeout=timeout,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except httpx.TimeoutException as exc:
            raise ProviderTimeout("Tempo limite do provedor.") from exc
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            raise ProviderUnavailable("Provedor de IA indisponível.") from exc
