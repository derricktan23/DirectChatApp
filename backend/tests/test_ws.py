import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.api.v1.ws import manager as ws_manager


def _create_user(client: TestClient, username: str, display_name: str) -> int:
    response = client.post(
        "/api/v1/users",
        json={"username": username, "display_name": display_name},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_unknown_user_rejected_with_1008(ws_client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with ws_client.websocket_connect("/api/v1/ws/99999"):
            pass

    assert exc_info.value.code == 1008


def test_presence_broadcast_on_join_and_leave(ws_client: TestClient) -> None:
    alice_id = _create_user(ws_client, "alice", "Alice Tan")
    bob_id = _create_user(ws_client, "bob", "Bob Lim")

    with ws_client.websocket_connect(f"/api/v1/ws/{alice_id}") as ws_alice:
        alice_join = ws_alice.receive_json()
        assert alice_join == {
            "type": "presence",
            "user_id": alice_id,
            "status": "online",
            "online_users": [alice_id],
        }

        with ws_client.websocket_connect(f"/api/v1/ws/{bob_id}") as ws_bob:
            alice_sees_bob = ws_alice.receive_json()
            bob_sees_bob = ws_bob.receive_json()

            assert alice_sees_bob == {
                "type": "presence",
                "user_id": bob_id,
                "status": "online",
                "online_users": [alice_id, bob_id],
            }
            assert bob_sees_bob == {
                "type": "presence",
                "user_id": bob_id,
                "status": "online",
                "online_users": [alice_id, bob_id],
            }

        # After Bob disconnects, Alice receives Bob's offline presence update
        alice_sees_bob_leave = ws_alice.receive_json()
        assert alice_sees_bob_leave == {
            "type": "presence",
            "user_id": bob_id,
            "status": "offline",
            "online_users": [alice_id],
        }


def test_echo_and_malformed_json_keeps_connection_open(ws_client: TestClient) -> None:
    alice_id = _create_user(ws_client, "alice", "Alice Tan")

    with ws_client.websocket_connect(f"/api/v1/ws/{alice_id}") as ws:
        # Consume initial presence broadcast
        _ = ws.receive_json()

        # Malformed JSON returns an error frame without dropping the socket
        ws.send_text("{bad json")
        error_msg = ws.receive_json()
        assert error_msg["type"] == "error"

        # Socket still works for subsequent valid echo frames
        ws.send_json({"type": "echo", "content": "hello relay"})
        echo_msg = ws.receive_json()
        assert echo_msg == {"type": "echo", "content": "hello relay"}


def test_stale_connection_replacement(ws_client: TestClient) -> None:
    alice_id = _create_user(ws_client, "alice", "Alice Tan")

    ws1 = ws_client.websocket_connect(f"/api/v1/ws/{alice_id}")
    conn1 = ws1.__enter__()
    _ = conn1.receive_json()  # initial online presence

    # Connect a second socket for the same user (e.g., browser tab refresh)
    with ws_client.websocket_connect(f"/api/v1/ws/{alice_id}") as conn2:
        presence = conn2.receive_json()
        assert presence["type"] == "presence"
        assert presence["status"] == "online"
        assert alice_id in presence["online_users"]

        # Close the old socket cleanly; must NOT remove the new active connection
        ws1.__exit__(None, None, None)

        assert ws_manager.online_user_ids() == [alice_id]

        # Confirm the replacement socket is still active and responsive
        conn2.send_json({"type": "echo", "content": "still connected"})
        assert conn2.receive_json() == {"type": "echo", "content": "still connected"}
