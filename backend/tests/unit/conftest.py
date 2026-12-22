import httpx
import pytest


class ScriptedHttpPost:
    def __init__(self):
        self.calls: list[tuple[str, dict]] = []
        self.response: httpx.Response | None = None
        self.error: Exception | None = None

    def __call__(self, url: str, **kwargs):
        self.calls.append((url, kwargs))
        if self.error is not None:
            raise self.error
        if self.response is None:
            raise AssertionError("The test must set a scripted response or exception.")
        return self.response


@pytest.fixture
def scripted_http_post(monkeypatch) -> ScriptedHttpPost:
    scripted = ScriptedHttpPost()
    monkeypatch.setattr(httpx, "post", scripted)
    return scripted


def make_http_response(
    status_code: int,
    json_body: dict,
    url: str = "https://provider.test/request",
) -> httpx.Response:
    request = httpx.Request("POST", url)
    return httpx.Response(status_code, json=json_body, request=request)
