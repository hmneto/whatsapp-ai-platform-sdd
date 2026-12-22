from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from app.config import get_settings


def make_engine(database_url: str | None = None, **overrides) -> Engine:
    settings = get_settings()
    options = {
        "pool_size": settings.db_pool_size,
        "max_overflow": settings.db_max_overflow,
        "pool_timeout": settings.db_pool_timeout,
        "pool_pre_ping": True,
    }
    options.update(overrides)
    return create_engine(database_url or settings.database_url, **options)


engine = make_engine()
