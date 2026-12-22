import pytest

from app.domain.providers import ProviderTimeout, ProviderUnavailable
from app.infrastructure.llm.fake import FakeProvider


def test_fake_provider_emits_repeatable_error_and_timeout():
    provider = FakeProvider()
    with pytest.raises(ProviderUnavailable):
        provider.generate([type("M", (), {"content": "[fake:error]", "role": "user"})()], 1)
    with pytest.raises(ProviderTimeout):
        provider.generate([type("M", (), {"content": "[fake:timeout]", "role": "user"})()], 1)
