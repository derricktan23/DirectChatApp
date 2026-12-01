from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.repositories.message_repo import SQLAlchemyMessageRepository


def _create_user(client: TestClient, username: str, display_name: str) -> int:
    response = client.post(
        "/api/v1/users",
        json={"username": username, "display_name": display_name},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_offline_catch_up_and_explicit_delivery_receipt(
    ws_client: TestClient, db_session: Session
) -> None:
    alice_id = _create_user(ws_client, "alice", "Alice Tan")
    bob_id = _create_user(ws_client, "bob", "Bob Lim")

    with ws_client.websocket_connect(f"/api/v1/ws/{alice_id}") as ws_alice:
        _ = ws_alice.receive_json()  # Alice online presence

        # Alice sends two messages while Bob is offline
        ws_alice.send_json(
            {
                "type": "message",
                "recipient_id": bob_id,
                "content": "Missed message 1",
                "client_msg_id": "offline-1",
            }
        )
        ack1 = ws_alice.receive_json()
        assert ack1["type"] == "ack"
        assert ack1["message"]["delivered"] is False

        ws_alice.send_json(
            {
                "type": "message",
                "recipient_id": bob_id,
                "content": "Missed message 2",
                "client_msg_id": "offline-2",
            }
        )
        ack2 = ws_alice.receive_json()
        assert ack2["type"] == "ack"
        assert ack2["message"]["delivered"] is False

        id1 = ack1["message"]["id"]
        id2 = ack2["message"]["id"]

        # Bob reconnects: receives presence, then both missed messages in id ASC order
        with ws_client.websocket_connect(f"/api/v1/ws/{bob_id}") as ws_bob:
            bob_presence = ws_bob.receive_json()
            assert bob_presence["type"] == "presence"
            assert bob_presence["user_id"] == bob_id

            caught_up_1 = ws_bob.receive_json()
            caught_up_2 = ws_bob.receive_json()

            assert caught_up_1["type"] == "message"
            assert caught_up_1["message"]["id"] == id1
            assert caught_up_1["message"]["content"] == "Missed message 1"

            assert caught_up_2["type"] == "message"
            assert caught_up_2["message"]["id"] == id2
            assert caught_up_2["message"]["content"] == "Missed message 2"

            # Alice receives Bob's presence and then explicit delivery receipt with exact IDs
            alice_sees_bob = ws_alice.receive_json()
            assert alice_sees_bob["type"] == "presence"
            assert alice_sees_bob["user_id"] == bob_id

            receipt = ws_alice.receive_json()
            assert receipt == {
                "type": "delivered",
                "message_ids": [id1, id2],
            }

            # Verify both rows are now marked delivered=True in PostgreSQL
            db_session.expire_all()
            repo = SQLAlchemyMessageRepository(db_session)
            msg1 = repo.get_by_id(id1)
            msg2 = repo.get_by_id(id2)
            assert msg1 is not None and msg1.delivered is True
            assert msg2 is not None and msg2.delivered is True

        # Reconnecting Bob a second time should not re-deliver already delivered messages
        _ = ws_alice.receive_json()  # Bob offline presence
        with ws_client.websocket_connect(f"/api/v1/ws/{bob_id}") as ws_bob_again:
            bob_presence_2 = ws_bob_again.receive_json()
            assert bob_presence_2["type"] == "presence"

            ws_bob_again.send_json({"type": "echo", "content": "no-duplicates"})
            echo_reply = ws_bob_again.receive_json()
            assert echo_reply == {"type": "echo", "content": "no-duplicates"}


def test_chat_history_and_sidebar_conversations(ws_client: TestClient) -> None:
    alice_id = _create_user(ws_client, "alice", "Alice Tan")
    bob_id = _create_user(ws_client, "bob", "Bob Lim")
    charlie_id = _create_user(ws_client, "charlie", "Charlie Day")

    # Alice sends 2 messages to Bob, then 1 message to Charlie (both offline)
    with ws_client.websocket_connect(f"/api/v1/ws/{alice_id}") as ws_alice:
        _ = ws_alice.receive_json()  # Alice online presence

        ws_alice.send_json(
            {"type": "message", "recipient_id": bob_id, "content": "Bob msg 1"}
        )
        _ = ws_alice.receive_json()

        ws_alice.send_json(
            {"type": "message", "recipient_id": bob_id, "content": "Bob msg 2"}
        )
        _ = ws_alice.receive_json()

        ws_alice.send_json(
            {"type": "message", "recipient_id": charlie_id, "content": "Charlie msg 1"}
        )
        _ = ws_alice.receive_json()

    # Room history between Alice and Bob is chronological and isolated from Charlie
    hist_res = ws_client.get(f"/api/v1/messages/{bob_id}?user_id={alice_id}")
    assert hist_res.status_code == 200
    history = hist_res.json()
    assert [m["content"] for m in history] == ["Bob msg 1", "Bob msg 2"]
    assert history[0]["id"] < history[1]["id"]

    # Validation checks: same user -> 400, missing user -> 404
    same_res = ws_client.get(f"/api/v1/messages/{alice_id}?user_id={alice_id}")
    assert same_res.status_code == 400

    missing_res = ws_client.get(f"/api/v1/messages/99999?user_id={alice_id}")
    assert missing_res.status_code == 404

    # Alice's sidebar conversations ordered by most recent message DESC (Charlie first, then Bob)
    alice_convos = ws_client.get(f"/api/v1/conversations?user_id={alice_id}")
    assert alice_convos.status_code == 200
    convo_list = alice_convos.json()
    assert [c["username"] for c in convo_list] == ["charlie", "bob"]
    assert convo_list[0]["last_message"] == "Charlie msg 1"
    assert convo_list[0]["unread_count"] == 0

    # Bob's sidebar shows Alice with unread_count == 2
    bob_convos = ws_client.get(f"/api/v1/conversations?user_id={bob_id}")
    assert bob_convos.status_code == 200
    bob_list = bob_convos.json()
    assert len(bob_list) == 1
    assert bob_list[0]["username"] == "alice"
    assert bob_list[0]["last_message"] == "Bob msg 2"
    assert bob_list[0]["unread_count"] == 2
