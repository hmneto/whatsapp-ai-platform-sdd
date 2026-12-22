from app.infrastructure.database import engine
from app.infrastructure.seed import seed_demo_users


if __name__ == "__main__":
    seed_demo_users(engine)
