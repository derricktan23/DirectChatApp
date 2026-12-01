from datetime import datetime
from pydantic import BaseModel, ConfigDict


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender_id: int
    recipient_id: int
    room_id: str
    content: str
    delivered: bool
    created_at: datetime


class ConversationSummary(BaseModel):
    id: int
    username: str
    display_name: str
    last_message: str
    last_message_at: datetime
    unread_count: int
