from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.repositories.message_repo import SQLAlchemyMessageRepository
from app.services.message_service import make_room_id


def _create_user(client: TestClient, username: str, display_name: str) -> int:
    response = client.post(
        "/api/v1/users",
        json={"username": username, "display_name": display_name},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_online_one_to_one_delivery(ws_client: TestClient, db_session: Session) -> None:
    alice_id = _create_user(ws_client, "alice", "Alice Tan")
    bob_id = _create_user(ws_client, "bob", "Bob Lim")

    with ws_client.websocket_connect(f"/api/v1/ws/{alice_id}") as ws_alice:
        _ = ws_alice.receive_json()  # Alice online presence

        with ws_client.websocket_connect(f"/api/v1/ws/{bob_id}") as ws_bob:
            _ = ws_alice.receive_json()  # Bob online presence
            _ = ws_bob.receive_json()  # Bob online presence

            ws_alice.send_json(
                {
                    "type": "message",
                    "recipient_id": bob_id,
                    "content": "Hi Bob!",
                    "client_msg_id": "tmp-1",
                }
            )

            bob_frame = ws_bob.receive_json()
            assert bob_frame["type"] == "message"
            assert bob_frame["message"]["sender_id"] == alice_id
            assert bob_frame["message"]["recipient_id"] == bob_id
            assert bob_frame["message"]["room_id"] == make_room_id(alice_id, bob_id)
            assert bob_frame["message"]["content"] == "Hi Bob!"

            ack_frame = ws_alice.receive_json()
            assert ack_frame["type"] == "ack"
            assert ack_frame["client_msg_id"] == "tmp-1"
            assert ack_frame["message"]["delivered"] is True

            db_session.expire_all()
            saved = SQLAlchemyMessageRepository(db_session).get_by_id(
                ack_frame["message"]["id"]
            )
            assert saved is not None
            assert saved.delivered is True


def test_offline_recipient_persistence(
    ws_client: TestClient, db_session: Session
) -> None:
    alice_id = _create_user(ws_client, "alice", "Alice Tan")
    bob_id = _create_user(ws_client, "bob", "Bob Lim")

    with ws_client.websocket_connect(f"/api/v1/ws/{alice_id}") as ws_alice:
        _ = ws_alice.receive_json()  # Alice online presence

        ws_alice.send_json(
            {
                "type": "message",
                "recipient_id": bob_id,
                "content": "Are you there?",
                "client_msg_id": "tmp-offline-1",
            }
        )

        ack_frame = ws_alice.receive_json()
        assert ack_frame["type"] == "ack"
        assert ack_frame["client_msg_id"] == "tmp-offline-1"
        assert ack_frame["message"]["delivered"] is False
        assert ack_frame["message"]["content"] == "Are you there?"

        db_session.expire_all()
        saved = SQLAlchemyMessageRepository(db_session).get_by_id(
            ack_frame["message"]["id"]
        )
        assert saved is not None
        assert saved.delivered is False


def test_self_message_rejected(ws_client: TestClient) -> None:
    alice_id = _create_user(ws_client, "alice", "Alice Tan")

    with ws_client.websocket_connect(f"/api/v1/ws/{alice_id}") as ws_alice:
        _ = ws_alice.receive_json()  # Alice online presence

        ws_alice.send_json(
            {
                "type": "message",
                "recipient_id": alice_id,
                "content": "talking to myself",
            }
        )

        err_frame = ws_alice.receive_json()
        assert err_frame["type"] == "error"
        assert "yourself" in err_frame["detail"].lower()


def test_invalid_payload_keeps_socket_open(ws_client: TestClient) -> None:
    alice_id = _create_user(ws_client, "alice", "Alice Tan")
    bob_id = _create_user(ws_client, "bob", "Bob Lim")

    with ws_client.websocket_connect(f"/api/v1/ws/{alice_id}") as ws_alice:
        _ = ws_alice.receive_json()  # Alice online presence

        # Send invalid recipient_id type and empty content
        ws_alice.send_json(
            {"type": "message", "recipient_id": "not-an-int", "content": "hi"}
        )
        err1 = ws_alice.receive_json()
        assert err1["type"] == "error"

        ws_alice.send_json(
            {"type": "message", "recipient_id": bob_id, "content": "   "}
        )
        err2 = ws_alice.receive_json()
        assert err2["type"] == "error"

        # Socket stays open and delivers valid message afterward
        ws_alice.send_json(
            {
                "type": "message",
                "recipient_id": bob_id,
                "content": "Valid message",
                "client_msg_id": "tmp-ok",
            }
        )
        ack = ws_alice.receive_json()
        assert ack["type"] == "ack"
        assert ack["client_msg_id"] == "tmp-ok"
        assert ack["message"]["content"] == "Valid message"


def test_history_ordering_and_room_isolation(ws_client: TestClient) -> None:
    alice_id = _create_user(ws_client, "alice", "Alice Tan")
    bob_id = _create_user(ws_client, "bob", "Bob Lim")
    charlie_id = _create_user(ws_client, "charlie", "Charlie Day")

    with ws_client.websocket_connect(f"/api/v1/ws/{alice_id}") as ws_alice:
        _ = ws_alice.receive_json()  # Alice online presence

        ws_alice.send_json(
            {"type": "message", "recipient_id": bob_id, "content": "First to Bob"}
        )
        _ = ws_alice.receive_json()

        ws_alice.send_json(
            {"type": "message", "recipient_id": charlie_id, "content": "Secret to Charlie"}
        )
        _ = ws_alice.receive_json()

        ws_alice.send_json(
            {"type": "message", "recipient_id": bob_id, "content": "Second to Bob"}
        )
        _ = ws_alice.receive_json()

    res = ws_client.get(f"/api/v1/messages/{bob_id}?user_id={alice_id}")
    assert res.status_code == 200
    messages = res.json()
    assert [m["content"] for m in messages] == ["First to Bob", "Second to Bob"]
    assert messages[0]["id"] < messages[1]["id"]
