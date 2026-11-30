# Relay

A 1-to-1 private real-time chat web app.

## Quick Start

### 1. Requirements
- Docker and Docker Compose installed on your computer.

### 2. Setup Environment
Copy the example environment file:
```bash
cp .env.example .env
```

### 3. Run the App
Start all services:
```bash
docker compose up --build
```

This starts:
- **PostgreSQL** database on port `5433` (or port configured in `.env`).
- **Database Migrations** runner which sets up the tables and initial seed data (`alice` and `bob`).
- **Adminer** database viewer on `http://localhost:8082` (or port configured in `.env`).

### 4. Inspect the Database (Adminer)
Open your browser and visit:
```
http://localhost:8082
```

Log in with:
- **System:** PostgreSQL
- **Server:** postgres
- **Username:** chat_user
- **Password:** chat_pass
- **Database:** chat_db

You will see the `users`, `messages`, and `schema_migrations` tables.

### 5. Stop the App
```bash
docker compose down
```
