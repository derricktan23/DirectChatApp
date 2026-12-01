from collections.abc import Sequence

from app.models.message import Message
from app.repositories.message_repo import MessageRepository
from app.repositories.user_repo import UserRepository
from app.schemas.message import ConversationSummary

MAX_MESSAGE_LENGTH = 2000


class MessageValidationError(ValueError):
    """Raised when a message request fails domain validation."""


class UserNotFoundError(LookupError):
    """Raised when a referenced user does not exist."""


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

    def get_undelivered_messages(self, recipient_id: int) -> Sequence[Message]:
        return self.message_repo.get_undelivered_for_recipient(recipient_id)

    def mark_delivered(self, message_id: int) -> None:
        self.message_repo.mark_delivered([message_id])

    def mark_messages_delivered(self, message_ids: Sequence[int]) -> None:
        self.message_repo.mark_delivered(message_ids)

    def get_room_history(self, current_user_id: int, peer_id: int) -> Sequence[Message]:
        if current_user_id == peer_id:
            raise MessageValidationError("Cannot fetch chat history with yourself")

        if self.user_repo.get_by_id(current_user_id) is None:
            raise UserNotFoundError(f"User {current_user_id} not found")

        if self.user_repo.get_by_id(peer_id) is None:
            raise UserNotFoundError(f"User {peer_id} not found")

        room_id = make_room_id(current_user_id, peer_id)
        return self.message_repo.get_room_history(room_id)

    def list_conversations(self, current_user_id: int) -> list[ConversationSummary]:
        if self.user_repo.get_by_id(current_user_id) is None:
            raise UserNotFoundError(f"User {current_user_id} not found")

        users_by_id = {u.id: u for u in self.user_repo.list_all()}
        messages = self.message_repo.get_user_messages(current_user_id)

        # Messages arrive ordered by id DESC, so the first message seen per peer is the latest.
        summaries: dict[int, ConversationSummary] = {}
        for msg in messages:
            peer_id = msg.recipient_id if msg.sender_id == current_user_id else msg.sender_id
            peer = users_by_id.get(peer_id)
            if peer is None:
                continue

            is_unread = msg.recipient_id == current_user_id and not msg.delivered
            if peer_id not in summaries:
                summaries[peer_id] = ConversationSummary(
                    id=peer.id,
                    username=peer.username,
                    display_name=peer.display_name,
                    last_message=msg.content,
                    last_message_at=msg.created_at,
                    unread_count=1 if is_unread else 0,
                )
            elif is_unread:
                summaries[peer_id].unread_count += 1

        return list(summaries.values())
