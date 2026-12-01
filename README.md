# DirectChat

A minimal, easy-to-read 1-to-1 private real-time messaging web application built with **PostgreSQL**, **FastAPI + raw WebSockets**, **React + TypeScript (Vite)**, and **Docker Compose**.

---

## Architecture Overview

```text
  Browser (React + TS)
    │
    ├── HTTP (/api/v1/*) ──► Nginx (:3000) / Vite Proxy ──► FastAPI (:8000)
    │                                                           │
    └── WS (/api/v1/ws/{id}) ──(HTTP/1.1 Upgrade)───────────────┼──► ConnectionManager (in-memory + asyncio.Lock)
                                                                │
                                                                ▼
                                                          PostgreSQL (:5433) ◄── Adminer (:8082)
```

### Core Guarantees
- **Persist-then-Push:** Messages are saved to PostgreSQL (`delivered = FALSE`) before attempting live WebSocket delivery.
- **Offline Catch-Up & Explicit Receipts:** On reconnect, missed messages are pushed in `id ASC` order, marked `delivered = TRUE` by explicit `message_ids`, and acknowledged live to online senders.
- **Single Source of Truth DDL:** All schema definitions live in `database/init-scripts/` and are applied transactionally by `database/migrate.py`.

---

## Quick Start (Docker Compose)

### 1. Requirements
- Docker & Docker Compose

### 2. Setup Environment
```bash
cp .env.example .env
```

### 3. Run the Full Stack
```bash
docker compose up --build
```

Services started:
| Service | URL / Port | Purpose |
|---|---|---|
| **Frontend (React + Nginx)** | `http://localhost:3000` | Chat web UI |
| **Backend (FastAPI)** | `http://localhost:8000` | REST API & WebSockets |
| **Adminer** | `http://localhost:8082` (or `ADMINER_PORT` in `.env`) | PostgreSQL DB viewer |
| **PostgreSQL 16** | `localhost:5433` (or `POSTGRES_PORT` in `.env`) | Persistent message & user store |

Seeded test accounts: `alice` (`Alice Tan`) and `bob` (`Bob Lim`).

---

## Local Development & Testing

### Backend (`pytest`)
```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```
*(Requires PostgreSQL running from `docker compose up -d postgres`. `conftest.py` runs `database/migrate.py:apply_migrations()` automatically.)*

### Frontend (`vite`)
```bash
cd frontend
npm install
npm run dev      # Dev server on :3000 with /api + WS proxy to :8000
npm run build    # Type-check and production bundle
```

---

## API & WebSocket Reference

### REST Endpoints (`/api/v1`)
- `GET /health` — Health check (`{"status": "ok"}`)
- `POST /users` — Register user (`201 Created`, `409 Conflict` on duplicate case-insensitive username)
- `GET /users` — List all users
- `GET /users/{user_id}` — Get user by ID (`404` if missing)
- `POST /users/login` — Username-only MVP login (`200 OK`, `401` if unknown)
- `GET /conversations?user_id={id}` — Sidebar conversation previews & unread counts
- `GET /messages/{peer_id}?user_id={id}` — Chronological 1-to-1 room history (`id ASC`)

### WebSocket Protocol (`WS /api/v1/ws/{user_id}`)
- **Client → Server:**
  - `{"type": "message", "recipient_id": 2, "content": "Hello", "client_msg_id": "tmp-1"}`
  - `{"type": "echo", "content": "ping"}`
- **Server → Client:**
  - `{"type": "presence", "user_id": 2, "status": "online" | "offline", "online_users": [1, 2]}`
  - `{"type": "message", "message": {...}}`
  - `{"type": "ack", "client_msg_id": "tmp-1", "message": {...}}`
  - `{"type": "delivered", "message_ids": [1, 2]}`
  - `{"type": "error", "detail": "..."}`

---

## Inspecting Data & Testing Tools
- **Adminer (`http://localhost:8082`):** System: `PostgreSQL`, Server: `postgres`, Username: `chat_user`, Password: `chat_pass`, Database: `chat_db`. See [database/README.md](database/README.md).
- **Postman:** Import `postman/chat-mvp.postman_collection.json`. See [postman/README.md](postman/README.md).

---

## Engineering Documentation
- [docs/EDGE_CASES.md](docs/EDGE_CASES.md) — 11 real-world failure modes (race conditions, pool exhaustion, fan-out blocking, security) and production fixes.
- [docs/SCALING.md](docs/SCALING.md) — Zero-to-production roadmap (Redis Pub/Sub, bounded queues, cursor pagination, PgBouncer, TLS).
- [docs/INTERVIEW_NOTES.md](docs/INTERVIEW_NOTES.md) — Architecture walkthrough, tradeoff defenses, and live-coding extension map.
