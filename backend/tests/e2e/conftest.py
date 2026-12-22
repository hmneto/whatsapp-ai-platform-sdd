import os
import subprocess
import time
from pathlib import Path

import httpx
import pytest

from tests.database_test_settings import get_test_database_url


@pytest.fixture(scope="module")
def chat_server():
    backend = Path(__file__).resolve().parents[2]
    url = get_test_database_url()
    env = {
        **os.environ,
        "DATABASE_URL": url,
        "LLM_PROVIDER": "fake",
        "DB_POOL_SIZE": "3",
        "DB_MAX_OVERFLOW": "0",
    }
    subprocess.run(["alembic", "upgrade", "head"], cwd=backend, env=env, check=True)
    process = subprocess.Popen(
        ["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8011"],
        cwd=backend,
        env=env,
    )
    try:
        for _ in range(60):
            try:
                if httpx.get("http://127.0.0.1:8011/api/demo-users", timeout=0.5).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.25)
        else:
            pytest.fail("chat server did not start")
        yield "http://127.0.0.1:8011"
    finally:
        process.terminate()
        process.wait(timeout=10)
