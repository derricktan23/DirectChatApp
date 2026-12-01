from collections.abc import Sequence
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError

from app.models.user import User
from app.repositories.user_repo import SQLAlchemyUserRepository
from app.schemas.user import UserCreate


# Business logic layer for user registration and authentication
class UserService:
    def __init__(self, user_repo: SQLAlchemyUserRepository) -> None:
        self.user_repo = user_repo

    def register_user(self, payload: UserCreate) -> User:
        # Strip leading and trailing whitespace
        username = payload.username.strip()
        display_name = payload.display_name.strip()

        if not username:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Username cannot be empty or whitespace only",
            )

        if not display_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Display name cannot be empty or whitespace only",
            )

        # Check if username is already taken before inserting
        existing = self.user_repo.get_by_username(username)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Username '{username}' is already taken",
            )

        # Attempt to insert, catching database unique constraint errors as backup
        try:
            return self.user_repo.create(username=username, display_name=display_name)
        except IntegrityError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Username '{username}' is already taken",
            )

    def login_user(self, username: str) -> User:
        clean_username = username.strip()
        user = self.user_repo.get_by_username(clean_username)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username",
            )
        return user

    def get_user_by_id(self, user_id: int) -> User:
        user = self.user_repo.get_by_id(user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with ID {user_id} not found",
            )
        return user

    def list_users(self) -> Sequence[User]:
        return self.user_repo.list_all()
