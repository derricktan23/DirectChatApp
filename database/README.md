# Database Setup & Migrations

This folder contains the database schema, seed data, and a script to run migrations.

## How Migrations Work

When you start the project with `docker compose up`, the `db-migrate` service runs `migrate.py`.

It looks inside `init-scripts/` and runs all `.sql` files in alphabetical order:
1. `01-create-databases.sql`: Enables case-insensitive usernames (`citext`) and sets timezone to UTC.
2. `02-schema.sql`: Creates the `users` and `messages` tables, constraints, and indexes.
3. `03-seed-data.sql`: Adds sample users (`alice`, `bob`) and two test messages.

The database remembers which scripts were already run in a table called `schema_migrations`. If a script already ran, it skips it. This makes re-running safe.

---

## How to Add New Database Changes

1. Create a new `.sql` file inside `database/init-scripts/` with a numbered prefix:
   ```text
   database/init-scripts/04-add-user-avatar.sql
   ```
2. Put your SQL statements inside it.
3. Re-run migrations:
   - With Docker:
     ```bash
     docker compose up db-migrate
     ```
   - Or locally using Python:
     ```bash
     python database/migrate.py --dsn "postgresql://chat_user:chat_pass@localhost:5433/chat_db"
     ```

---

## Viewing Data in Adminer

1. Make sure Docker is running:
   ```bash
   docker compose up -d
   ```
2. Open your browser:
   ```
   http://localhost:8082
   ```
   *(Note: if you set `ADMINER_PORT=8080` in `.env`, use port 8080).*
3. Fill in the login form:
   - **System:** PostgreSQL
   - **Server:** postgres
   - **Username:** chat_user
   - **Password:** chat_pass
   - **Database:** chat_db
4. Click **Login**.
