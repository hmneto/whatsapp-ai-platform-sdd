import os
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from app.infrastructure.models import Base
from tests.database_test_settings import get_test_database_url


@pytest.fixture(scope="session")
def database_url() -> str:
    return get_test_database_url()


@pytest.fixture(scope="session")
def db_engine_factory(database_url):
    engines: list[Engine] = []

    def factory(**pool_kwargs):
        engine = create_engine(database_url, **pool_kwargs)
        engines.append(engine)
        Base.metadata.create_all(engine)
        return engine

    yield factory
    for engine in engines:
        engine.dispose()


@pytest.fixture(scope="session")
def db_engine(db_engine_factory):
    return db_engine_factory(pool_size=5, max_overflow=5)


@pytest.fixture
def test_engine(db_engine):
    with db_engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    return db_engine
