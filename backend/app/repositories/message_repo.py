from abc import ABC, abstractmethod
from collections.abc import Sequence
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.models.message import Message


class MessageRepository(ABC):
    @abstractmethod
    def create(
        self, sender_id: int, recipient_id: int, room_id: str, content: str
    ) -> Message:
        pass

    @abstractmethod
    def get_by_id(self, message_id: int) -> Message | None:
        pass

    @abstractmethod
    def get_undelivered_for_recipient(self, recipient_id: int) -> Sequence[Message]:
        pass

    @abstractmethod
    def get_room_history(self, room_id: str) -> Sequence[Message]:
        pass

    @abstractmethod
    def get_user_messages(self, user_id: int) -> Sequence[Message]:
        pass

    @abstractmethod
    def mark_delivered(self, message_ids: Sequence[int]) -> None:
        pass


class SQLAlchemyMessageRepository(MessageRepository):
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self, sender_id: int, recipient_id: int, room_id: str, content: str
    ) -> Message:
        message = Message(
            sender_id=sender_id,
            recipient_id=recipient_id,
            room_id=room_id,
            content=content,
            delivered=False,
        )
        self.db.add(message)
        self.db.commit()
        self.db.refresh(message)
        return message

    def get_by_id(self, message_id: int) -> Message | None:
        stmt = select(Message).where(Message.id == message_id)
        return self.db.execute(stmt).scalar_one_or_none()

    def get_undelivered_for_recipient(self, recipient_id: int) -> Sequence[Message]:
        # Uses composite index idx_messages_recipient_delivered (recipient_id, delivered)
        stmt = (
            select(Message)
            .where(Message.recipient_id == recipient_id, Message.delivered.is_(False))
            .order_by(Message.id.asc())
        )
        return self.db.execute(stmt).scalars().all()

    def get_room_history(self, room_id: str) -> Sequence[Message]:
        # Uses composite index idx_messages_room_id (room_id, id)
        stmt = (
            select(Message)
            .where(Message.room_id == room_id)
            .order_by(Message.id.asc())
        )
        return self.db.execute(stmt).scalars().all()

    def get_user_messages(self, user_id: int) -> Sequence[Message]:
        stmt = (
            select(Message)
            .where(or_(Message.sender_id == user_id, Message.recipient_id == user_id))
            .order_by(Message.id.desc())
        )
        return self.db.execute(stmt).scalars().all()

    def mark_delivered(self, message_ids: Sequence[int]) -> None:
        if not message_ids:
            return
        stmt = (
            update(Message)
            .where(Message.id.in_(list(message_ids)))
            .values(delivered=True)
        )
        self.db.execute(stmt)
        self.db.commit()
