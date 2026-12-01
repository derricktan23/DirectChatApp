import asyncio
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    """Tracks active WebSocket connections keyed by user_id."""

    def __init__(self) -> None:
        self.active_connections: dict[int, WebSocket] = {}
        self._lock = asyncio.Lock()

    async def connect(self, user_id: int, websocket: WebSocket) -> None:
        """Accept a WebSocket and register it for user_id, replacing any stale socket."""
        await websocket.accept()
        old_websocket: WebSocket | None = None

        # WHY: An asyncio.Lock serializes updates to active_connections when a user
        # refreshes the browser or reconnects quickly. Pairing this lock with socket
        # identity comparison on disconnect ensures an old socket's cleanup cannot
        # accidentally delete the newly registered connection.
        async with self._lock:
            old_websocket = self.active_connections.get(user_id)
            self.active_connections[user_id] = websocket

        # Close any superseded socket outside the lock so slow close frames do not stall others.
        if old_websocket is not None and old_websocket is not websocket:
            try:
                await old_websocket.close(code=1000, reason="Replaced by new connection")
            except Exception:
                pass

    async def disconnect(self, user_id: int, websocket: WebSocket) -> bool:
        """Remove websocket only if it is still the active socket for user_id."""
        # WHY: Comparing object identity (`is`) prevents a race condition where a stale
        # socket's finally block runs after a new socket has already taken its slot.
        async with self._lock:
            if self.active_connections.get(user_id) is websocket:
                del self.active_connections[user_id]
                return True
            return False

    async def send_to_user(self, user_id: int, payload: dict[str, Any]) -> bool:
        """Send a JSON payload to a single user if they are currently connected."""
        async with self._lock:
            websocket = self.active_connections.get(user_id)

        if websocket is None:
            return False

        try:
            await websocket.send_json(payload)
            return True
        except Exception:
            return False

    async def broadcast(self, payload: dict[str, Any]) -> None:
        """Send a JSON payload to every currently connected user."""
        # WHY: Iterate over a snapshot `list(self.active_connections.items())` rather than
        # the live dictionary. Each `await websocket.send_json()` yields control to the
        # event loop, allowing another coroutine to connect or disconnect and mutate the
        # dict, which would raise `RuntimeError: dictionary changed size during iteration`.
        async with self._lock:
            connections = list(self.active_connections.items())

        for _, websocket in connections:
            try:
                await websocket.send_json(payload)
            except Exception:
                # Disconnected sockets clean up via their own handler's finally block.
                pass

    def online_user_ids(self) -> list[int]:
        """Return sorted list of currently connected user IDs."""
        return sorted(self.active_connections.keys())
