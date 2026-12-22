from uuid import UUID

from sqlalchemy import select
from sqlalchemy.engine import Engine

from app.infrastructure.models import DemoUser

DEMO_USERS = (
    (UUID("11111111-1111-4111-8111-111111111111"), "Microempreendedor A"),
    (UUID("22222222-2222-4222-8222-222222222222"), "Microempreendedor B"),
)


def seed_demo_users(engine: Engine) -> None:
    with engine.begin() as connection:
        existing = set(connection.execute(select(DemoUser.id)).scalars())
        for user_id, name in DEMO_USERS:
            if user_id not in existing:
                connection.execute(DemoUser.__table__.insert().values(id=user_id, display_name=name, is_active=True))
