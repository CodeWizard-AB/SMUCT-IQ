from sqlmodel import Session, create_engine
from backend.app.core.config import settings
from collections.abc import Generator

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True
)


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
