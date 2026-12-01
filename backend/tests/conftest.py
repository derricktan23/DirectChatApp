from collections.abc import AsyncGenerator, Generator
import os
from pathlib import Path
import sys
import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
import psycopg
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

# Add project root and backend dir to sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database.migrate import apply_migrations
from app.api.v1.ws import manager as ws_manager
from app.db.session import get_db, get_session_factory
from app.main import app

# Determine test database URL (default to localhost on port 5433 or 5432)
PORT = os.environ.get("POSTGRES_PORT", "5433")
TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    f"postgresql+psycopg://chat_user:chat_pass@localhost:{PORT}/chat_db",
)
RAW_DSN = TEST_DB_URL.replace("postgresql+psycopg://", "postgresql://")

test_engine = create_engine(TEST_DB_URL, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_db() -> None:
    """Ensure database schema is up to date using real migration scripts."""
    try:
        with psycopg.connect(RAW_DSN) as conn:
            apply_migrations(conn, include_seed=False)
    except Exception as exc:
        pytest.skip(f"Could not connect to PostgreSQL test database: {exc}")


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Provide a database session with tables truncated before each test."""
    session = TestingSessionLocal()
    try:
        session.execute(text("TRUNCATE TABLE messages, users RESTART IDENTITY CASCADE;"))
        session.commit()
    except Exception:
        session.rollback()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
async def client(db_session: Session) -> AsyncGenerator[AsyncClient, None]:
    """Async test client with db session dependency override."""
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
def ws_client(db_session: Session) -> Generator[TestClient, None, None]:
    """Sync TestClient for WebSocket tests using the test Postgres session factory."""
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    ws_manager.active_connections.clear()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_session_factory] = lambda: TestingSessionLocal
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
    ws_manager.active_connections.clear()
