import os
import socket
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest
from tests.database_test_settings import get_test_database_url
from sqlalchemy import create_engine, text

pytestmark = pytest.mark.e2e
BACKEND = Path(__file__).resolve().parents[2]


def _port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_ready(base_url):
    for _ in range(80):
        try:
            if httpx.get(f"{base_url}/api/demo-users", timeout=0.5).status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.2)
    raise AssertionError(f"API did not start: {base_url}")


def test_two_process_lock_loss_recovery_and_late_reply_discard():
    database_url = get_test_database_url()
    env = {**os.environ, "DATABASE_URL": database_url, "LLM_PROVIDER": "fake", "DB_POOL_SIZE": "3", "DB_MAX_OVERFLOW": "0"}
    subprocess.run(["alembic", "upgrade", "head"], cwd=BACKEND, env=env, check=True)
    ports = [_port(), _port()]
    processes = [
        subprocess.Popen(["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)], cwd=BACKEND, env=env)
        for port in ports
    ]
    urls = [f"http://127.0.0.1:{port}" for port in ports]
    try:
        for url in urls: _wait_ready(url)
        users = httpx.get(f"{urls[0]}/api/demo-users").json()["items"]
        headers = {"X-Demo-User-Id": users[0]["id"]}
        conversation = httpx.post(f"{urls[0]}/api/conversations", headers=headers).json()
        conversation_id = conversation["id"]
        engine = create_engine(database_url, pool_size=1, max_overflow=0)
        try:
            with engine.connect() as connection:
                lock_key = connection.execute(text("select turn_lock_key from conversations where id=:id"), {"id": conversation_id}).scalar_one()
            with ThreadPoolExecutor(max_workers=1) as executor:
                first = executor.submit(httpx.post, f"{urls[0]}/api/conversations/{conversation_id}/messages", headers=headers, json={"content": "[fake:delay] tardia"}, timeout=10)
                deadline = time.monotonic() + 5
                pid = None
                while time.monotonic() < deadline and pid is None:
                    with engine.connect() as observer:
                        pid = observer.execute(text("select pid from pg_locks where locktype='advisory' and granted and classid=874201 and objid=:key limit 1"), {"key": lock_key}).scalar_one_or_none()
                    if pid is None: time.sleep(0.05)
                assert pid is not None
                rejected = httpx.post(f"{urls[1]}/api/conversations/{conversation_id}/messages", headers=headers, json={"content": "concorrente"})
                assert rejected.status_code == 409
                other_conversation = httpx.post(f"{urls[1]}/api/conversations", headers=headers).json()
                independent = httpx.post(f"{urls[1]}/api/conversations/{other_conversation['id']}/messages", headers=headers, json={"content": "outra conversa"})
                assert independent.status_code == 201
                with engine.connect() as observer:
                    observer.execute(text("select pg_terminate_backend(:pid)"), {"pid": pid})
                    observer.commit()
                recovery = httpx.post(f"{urls[1]}/api/conversations/{conversation_id}/messages", headers=headers, json={"content": "nova sessão"}, timeout=10)
                assert recovery.status_code == 201
                late = first.result(timeout=8)
                assert late.status_code == 503
                assert late.json()["code"] == "turn_session_lost"
                history = httpx.get(f"{urls[1]}/api/conversations/{conversation_id}/messages", headers=headers).json()["items"]
                assert [item["content"] for item in history] == ["[fake:delay] tardia", "nova sessão", "Resposta simulada: nova sessão"]
        finally:
            engine.dispose()
    finally:
        for process in processes:
            process.terminate()
        for process in processes:
            process.wait(timeout=10)
