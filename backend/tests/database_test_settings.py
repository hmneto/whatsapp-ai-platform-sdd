import os
from urllib.parse import urlparse

DEFAULT_TEST_DATABASE_URL = "postgresql+psycopg://app:app@localhost:5432/whatsapp_ai_test"


def get_test_database_url() -> str:
    value = os.getenv("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)
    database_name = urlparse(value).path.lstrip("/")
    if not database_name.endswith("_test"):
        raise RuntimeError(
            "TEST_DATABASE_URL must identify a dedicated database whose name ends in '_test'; "
            f"received database name {database_name!r}."
        )
    return value
