# Minimal Equipment App

A tiny multi-user learning app:
- register with email and password
- log in and receive a JWT
- add, list, and delete your equipment
- each account can access only its own equipment

**Stack:** Python + uv, FastAPI, SQLAlchemy, SQLite, Pydantic, JWT, Node-RED Dashboard 2.0.  
**No Docker.** The backend is one Python file; the frontend is an importable Node-RED flow.

## Requirements

Install Python 3.11+, uv, Node.js (LTS), and Node-RED.

- uv: https://docs.astral.sh/uv/getting-started/installation/
- Node-RED: https://nodered.org/docs/getting-started/

## 1. Start the backend

In a terminal:

```bash
cd backend
uv sync
uv run uvicorn main:app --reload
```

Keep it running. Open:
- API: http://127.0.0.1:8000
- Interactive API docs: http://127.0.0.1:8000/docs

SQLite creates `backend/app.db` automatically on first startup.

## 2. Start Node-RED

In a second terminal:

```bash
node-red
```

Open http://127.0.0.1:1880.

Install the dashboard:
1. Menu → **Manage palette** → **Install**.
2. Search for `@flowfuse/node-red-dashboard`.
3. Install it.

Import the frontend:
1. Menu → **Import** → **select a file to import**.
2. Select `nodered/flows.json`.
3. Click **Import**, then **Deploy**.

Open the app at http://127.0.0.1:1880/dashboard/.

Keep both backend and Node-RED running.

## 3. Try it

1. Register with an email-shaped address (for example `alice@example.com`) and password of at least 8 characters.
2. Log in.
3. Add equipment, refresh, and delete it.
4. Log out and register a second account.
5. Add different equipment to the second account.
6. Log back into the first account: only its equipment should appear.

## 4. How authorization works

After login, FastAPI returns a signed JWT. Node-RED sends it in this header on protected requests:

```http
Authorization: Bearer YOUR_TOKEN
```

The backend validates the token and identifies the user. Equipment is selected with the authenticated user's ID:

```python
select(Equipment).where(Equipment.owner_id == user.id)
```

The frontend never supplies `owner_id`; the backend assigns it from the verified token. Deletion checks both the equipment ID and owner ID. Hiding another user's records in the interface alone would not be security.

## 5. Boilerplate: what to touch

Open `backend/main.py`. Its sections are labeled:

| Section | Purpose | Edit? |
|---|---|---|
| Configuration | Secret, token lifetime, database URL | Only to change settings |
| Database tables | SQLAlchemy User and Equipment models | Yes, when changing tables |
| Pydantic input/output | Validates request and response data | Yes, when changing API data |
| FastAPI app + helpers | Database sessions, password hashing, JWT validation, current user | Mostly leave alone initially |
| API endpoints | Register, login, list/add/delete equipment | Yes, when adding features |

The reusable setup and helpers are the **boilerplate**. Write them once; endpoints reuse them.

## 6. Do I need __init__.py?

No. This project has a single `main.py` module and starts it using `uvicorn main:app`. An `__init__.py` is not needed. It becomes useful if you later split the code into packages such as `models/`, `routers/`, and `schemas/`.

## 7. Learning-project limitations

This is for local learning, not public deployment:
- Replace the development `SECRET_KEY` with a long random secret stored outside source code.
- Restrict CORS instead of allowing all origins.
- JWTs expire after 60 minutes; log in again when expired.
- Passwords are hashed with Argon2, not stored as plain text.
- No email verification, password reset, rate limiting, or database migrations.
- The dashboard stores the JWT in browser local storage; production token storage needs more care.
- If you change table definitions while experimenting, stop the backend and delete `backend/app.db` to recreate an empty database. This deletes all users and equipment.

## Project structure

```text
test/
├── README.md
├── backend/
│   ├── main.py
│   └── pyproject.toml
└── nodered/
    └── flows.json
```
