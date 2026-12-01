from collections import defaultdict
import json
from typing import Any
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session, sessionmaker

from app.core.ws_manager import ConnectionManager
from app.db.session import get_session_factory
from app.repositories.message_repo import SQLAlchemyMessageRepository
from app.repositories.user_repo import SQLAlchemyUserRepository
from app.schemas.message import MessageResponse
from app.services.message_service import MessageService, MessageValidationError

router = APIRouter(tags=["websocket"])

# Shared in-memory connection manager for active WebSocket clients
manager = ConnectionManager()


def _build_message_service(db: Session) -> MessageService:
    return MessageService(
        message_repo=SQLAlchemyMessageRepository(db),
        user_repo=SQLAlchemyUserRepository(db),
    )


async def _deliver_offline_messages(
    websocket: WebSocket,
    user_id: int,
    session_factory: sessionmaker[Session],
) -> None:
    """Push any undelivered messages to a reconnecting user and notify online senders."""
    with session_factory() as db:
        undelivered = _build_message_service(db).get_undelivered_messages(user_id)
        pending_messages = [
            MessageResponse.model_validate(msg).model_dump(mode="json")
            for msg in undelivered
        ]

    if not pending_messages:
        return

    delivered_ids: list[int] = []
    ids_by_sender: dict[int, list[int]] = defaultdict(list)

    try:
        for message_data in pending_messages:
            message_data["delivered"] = True
            await websocket.send_json({"type": "message", "message": message_data})
            delivered_ids.append(message_data["id"])
            ids_by_sender[message_data["sender_id"]].append(message_data["id"])
    finally:
        # WHY: Mark only the exact message IDs pushed during this catch-up pass and emit
        # explicit `message_ids` receipts rather than a blanket "all read" flag. New live
        # messages can arrive concurrently while catch-up runs, so a blanket update or
        # receipt could falsely mark concurrent or unpushed messages as delivered.
        if delivered_ids:
            with session_factory() as db:
                _build_message_service(db).mark_messages_delivered(delivered_ids)

            for sender_id, message_ids in ids_by_sender.items():
                await manager.send_to_user(
                    sender_id,
                    {
                        "type": "delivered",
                        "message_ids": message_ids,
                    },
                )


async def _handle_message_event(
    websocket: WebSocket,
    sender_id: int,
    payload: dict[str, Any],
    session_factory: sessionmaker[Session],
) -> None:
    recipient_id = payload.get("recipient_id")
    content = payload.get("content")
    client_msg_id = payload.get("client_msg_id")

    # Guard against booleans (bool is a subclass of int in Python) and missing fields
    if isinstance(recipient_id, bool) or not isinstance(recipient_id, int):
        await websocket.send_json(
            {"type": "error", "detail": "recipient_id must be an integer"}
        )
        return

    if not isinstance(content, str):
        await websocket.send_json(
            {"type": "error", "detail": "content must be a string"}
        )
        return

    # WHY: Persist the message to PostgreSQL BEFORE attempting the WebSocket push.
    # If the recipient disconnects mid-flight or the push fails, the message is safely
    # durable with delivered=False so offline catch-up can deliver it on reconnect.
    try:
        with session_factory() as db:
            service = _build_message_service(db)
            saved_message = service.send_message(
                sender_id=sender_id,
                recipient_id=recipient_id,
                content=content,
            )
            message_data = MessageResponse.model_validate(saved_message).model_dump(
                mode="json"
            )
    except MessageValidationError as exc:
        # WHY: Domain validation errors return an error frame instead of raising so a single
        # bad message does not tear down an otherwise healthy WebSocket connection.
        await websocket.send_json({"type": "error", "detail": str(exc)})
        return

    # Push live to recipient if currently online; offline is normal and not an error
    delivered = await manager.send_to_user(
        recipient_id,
        {
            "type": "message",
            "message": message_data,
        },
    )

    if delivered:
        with session_factory() as db:
            _build_message_service(db).mark_delivered(saved_message.id)
        message_data["delivered"] = True

    await websocket.send_json(
        {
            "type": "ack",
            "client_msg_id": client_msg_id,
            "message": message_data,
        }
    )


@router.websocket("/ws/{user_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    user_id: int,
    session_factory: sessionmaker[Session] = Depends(get_session_factory),
) -> None:
    # WHY: Open a short-lived DB session only to verify the user exists, then close it
    # immediately before entering the WebSocket loop. Keeping a Depends(get_db) session
    # open for the entire lifetime of a WebSocket connection would exhaust the DB pool.
    with session_factory() as db:
        user = SQLAlchemyUserRepository(db).get_by_id(user_id)

    if user is None:
        # WHY: Reject unknown users before accept() using WebSocket policy violation
        # code 1008 so unauthorized clients never enter the active connection registry.
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Unknown user")
        return

    await manager.connect(user_id, websocket)

    # Notify all connected clients that this user is now online
    await manager.broadcast(
        {
            "type": "presence",
            "user_id": user_id,
            "status": "online",
            "online_users": manager.online_user_ids(),
        }
    )

    try:
        # Catch up any messages sent while this user was offline
        await _deliver_offline_messages(
            websocket=websocket,
            user_id=user_id,
            session_factory=session_factory,
        )

        while True:
            raw_message = await websocket.receive_text()

            # WHY: Malformed JSON or invalid payload shapes return a non-fatal error frame
            # so a bad frame never crashes the loop or drops the client's connection.
            try:
                payload = json.loads(raw_message)
            except json.JSONDecodeError:
                await websocket.send_json(
                    {"type": "error", "detail": "Invalid JSON payload"}
                )
                continue

            if not isinstance(payload, dict):
                await websocket.send_json(
                    {"type": "error", "detail": "Message payload must be a JSON object"}
                )
                continue

            msg_type = payload.get("type")
            if msg_type == "echo":
                await websocket.send_json(
                    {
                        "type": "echo",
                        "content": payload.get("content", ""),
                    }
                )
            elif msg_type == "message":
                await _handle_message_event(
                    websocket=websocket,
                    sender_id=user_id,
                    payload=payload,
                    session_factory=session_factory,
                )
            else:
                await websocket.send_json(
                    {
                        "type": "error",
                        "detail": f"Unsupported event type: {msg_type}",
                    }
                )
    except WebSocketDisconnect:
        pass
    finally:
        # Only broadcast offline if this exact socket was still the active one for user_id
        removed = await manager.disconnect(user_id, websocket)
        if removed:
            await manager.broadcast(
                {
                    "type": "presence",
                    "user_id": user_id,
                    "status": "offline",
                    "online_users": manager.online_user_ids(),
                }
            )
