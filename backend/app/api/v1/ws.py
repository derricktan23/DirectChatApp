import json
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session, sessionmaker

from app.core.ws_manager import ConnectionManager
from app.db.session import get_session_factory
from app.repositories.user_repo import SQLAlchemyUserRepository

router = APIRouter(tags=["websocket"])

# Shared in-memory connection manager for active WebSocket clients
manager = ConnectionManager()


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
        while True:
            raw_message = await websocket.receive_text()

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
