import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_user(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/users",
        json={"username": "alice", "display_name": "Alice Tan"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["username"] == "alice"
    assert data["display_name"] == "Alice Tan"
    assert "id" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_create_user_case_insensitive_duplicate(client: AsyncClient) -> None:
    # First create 'alice'
    res1 = await client.post(
        "/api/v1/users",
        json={"username": "alice", "display_name": "Alice Tan"},
    )
    assert res1.status_code == 201

    # Attempt to create 'Alice' (different casing, should trigger 409 Conflict via CITEXT)
    res2 = await client.post(
        "/api/v1/users",
        json={"username": "Alice", "display_name": "Alice Duplicate"},
    )
    assert res2.status_code == 409
    assert "already taken" in res2.json()["detail"].lower()


@pytest.mark.asyncio
async def test_list_users(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/users",
        json={"username": "alice", "display_name": "Alice Tan"},
    )
    await client.post(
        "/api/v1/users",
        json={"username": "bob", "display_name": "Bob Lim"},
    )

    response = await client.get("/api/v1/users")
    assert response.status_code == 200
    users = response.json()
    assert len(users) == 2
    usernames = [u["username"] for u in users]
    assert "alice" in usernames
    assert "bob" in usernames


@pytest.mark.asyncio
async def test_get_user_by_id(client: AsyncClient) -> None:
    create_res = await client.post(
        "/api/v1/users",
        json={"username": "charlie", "display_name": "Charlie Day"},
    )
    user_id = create_res.json()["id"]

    response = await client.get(f"/api/v1/users/{user_id}")
    assert response.status_code == 200
    assert response.json()["username"] == "charlie"

    # Non-existent user
    not_found = await client.get("/api/v1/users/99999")
    assert not_found.status_code == 404


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/users",
        json={"username": "alice", "display_name": "Alice Tan"},
    )

    # Login with exact match
    response = await client.post(
        "/api/v1/users/login",
        json={"username": "alice"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "alice"
    assert data["display_name"] == "Alice Tan"

    # Login with case-insensitive match (CITEXT)
    response_caps = await client.post(
        "/api/v1/users/login",
        json={"username": "ALICE"},
    )
    assert response_caps.status_code == 200
    assert response_caps.json()["username"] == "alice"


@pytest.mark.asyncio
async def test_login_unknown_user(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/users/login",
        json={"username": "unknown_user"},
    )
    assert response.status_code == 401
    assert "invalid username" in response.json()["detail"].lower()
