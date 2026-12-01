from collections.abc import Sequence
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


# Executes user queries using SQLAlchemy
class SQLAlchemyUserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, username: str, display_name: str) -> User:
        user = User(username=username, display_name=display_name)
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def get_by_id(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(User.username == username)
        return self.db.execute(stmt).scalar_one_or_none()

    def list_all(self) -> Sequence[User]:
        stmt = select(User).order_by(User.id.asc())
        return self.db.execute(stmt).scalars().all()
