from app.models.message import Message
from app.repositories.message_repo import MessageRepository
from app.repositories.user_repo import UserRepository

MAX_MESSAGE_LENGTH = 2000


class MessageValidationError(ValueError):
    """Raised when an outgoing message fails domain validation."""


def make_room_id(user_a: int, user_b: int) -> str:
    """Build a canonical 1-to-1 room identifier for two users."""
    # WHY: Ordering IDs with min/max guarantees Alice->Bob and Bob->Alice both map
    # to the exact same room_id ("1:2") regardless of who initiates the conversation.
    return f"{min(user_a, user_b)}:{max(user_a, user_b)}"


class MessageService:
    def __init__(
        self,
        message_repo: MessageRepository,
        user_repo: UserRepository,
    ) -> None:
        self.message_repo = message_repo
        self.user_repo = user_repo

    def send_message(self, sender_id: int, recipient_id: int, content: str) -> Message:
        if sender_id == recipient_id:
            raise MessageValidationError("Cannot send a message to yourself")

        if self.user_repo.get_by_id(recipient_id) is None:
            raise MessageValidationError(f"Recipient user {recipient_id} does not exist")

        clean_content = content.strip()
        if not clean_content:
            raise MessageValidationError("Message content cannot be empty")

        if len(clean_content) > MAX_MESSAGE_LENGTH:
            raise MessageValidationError(
                f"Message content cannot exceed {MAX_MESSAGE_LENGTH} characters"
            )

        room_id = make_room_id(sender_id, recipient_id)
        return self.message_repo.create(
            sender_id=sender_id,
            recipient_id=recipient_id,
            room_id=room_id,
            content=clean_content,
        )

    def mark_delivered(self, message_id: int) -> None:
        self.message_repo.mark_delivered([message_id])
