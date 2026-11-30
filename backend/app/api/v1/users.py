from collections.abc import Sequence
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.user_repo import SQLAlchemyUserRepository
from app.schemas.user import UserCreate, UserLogin, UserResponse
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"])


# Helper function to inject database session into the user service
def get_user_service(db: Session = Depends(get_db)) -> UserService:
    repo = SQLAlchemyUserRepository(db)
    return UserService(repo)


# POST /api/v1/users: Register a new user
@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(
    payload: UserCreate,
    service: UserService = Depends(get_user_service),
) -> UserResponse:
    return service.register_user(payload)


# GET /api/v1/users: List all registered users
@router.get("", response_model=list[UserResponse])
def list_users(
    service: UserService = Depends(get_user_service),
) -> Sequence[UserResponse]:
    return service.list_users()


# GET /api/v1/users/{user_id}: Retrieve user profile by ID
@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    service: UserService = Depends(get_user_service),
) -> UserResponse:
    return service.get_user_by_id(user_id)


# POST /api/v1/users/login: Authenticate user by username
@router.post("/login", response_model=UserResponse)
def login_user(
    payload: UserLogin,
    service: UserService = Depends(get_user_service),
) -> UserResponse:
    return service.login_user(payload.username)
