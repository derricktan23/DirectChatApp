from collections.abc import Sequence
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.message_repo import SQLAlchemyMessageRepository
from app.repositories.user_repo import SQLAlchemyUserRepository
from app.schemas.message import ConversationSummary, MessageResponse
from app.services.message_service import (
    MessageService,
    MessageValidationError,
    UserNotFoundError,
)

router = APIRouter(tags=["messages"])


def get_message_service(db: Session = Depends(get_db)) -> MessageService:
    return MessageService(
        message_repo=SQLAlchemyMessageRepository(db),
        user_repo=SQLAlchemyUserRepository(db),
    )


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(
    user_id: int = Query(..., description="Current user ID"),
    service: MessageService = Depends(get_message_service),
) -> list[ConversationSummary]:
    try:
        return service.list_conversations(user_id)
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/messages/{peer_id}", response_model=list[MessageResponse])
def get_room_history(
    peer_id: int,
    user_id: int = Query(..., description="Current user ID"),
    service: MessageService = Depends(get_message_service),
) -> Sequence[MessageResponse]:
    try:
        return service.get_room_history(current_user_id=user_id, peer_id=peer_id)
    except MessageValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
