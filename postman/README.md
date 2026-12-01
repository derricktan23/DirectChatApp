# Postman Collection & Environment

This folder contains Postman files for testing the Relay API.

## Files
- `chat-mvp.postman_collection.json`: Requests covering Health, Register User, List Users, Get User, and Login.
- `local.postman_environment.json`: Environment variables (`baseUrl: http://localhost:8000`, `aliceId: 1`).

## How to Import & Run
1. Open Postman.
2. Click **Import** in the upper left.
3. Select both `chat-mvp.postman_collection.json` and `local.postman_environment.json`.
4. In the environment dropdown in the top right, select **Relay Local Environment**.
5. Ensure your backend is running (`docker compose up --build`).
6. Run the requests:
   - **Health Check**: `GET /api/v1/health` -> `200 OK`
   - **Register User**: `POST /api/v1/users` -> `201 Created`
   - **List Users**: `GET /api/v1/users` -> `200 OK`
   - **Get User by ID**: `GET /api/v1/users/1` -> `200 OK`
   - **Login User**: `POST /api/v1/users/login` -> `200 OK`
   - **Get Conversation History**: `GET /api/v1/messages/2?user_id=1` -> `200 OK`
   - **Get Sidebar Conversations**: `GET /api/v1/conversations?user_id=1` -> `200 OK`
