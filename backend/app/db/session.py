from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# Create SQLAlchemy connection engine to PostgreSQL
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)

# Factory for creating new database sessions per request
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# FastAPI dependency: opens a session for the request and closes it when done
def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# FastAPI dependency returning the session factory for short-lived DB checks in WebSockets
def get_session_factory() -> sessionmaker[Session]:
    return SessionLocal
