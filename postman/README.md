# Postman API Collection

This folder contains a Postman collection for manually testing the Expense Tracker API.

## Files

- `expense-tracker.postman_collection.json`: end-to-end request flows and assertions.
- `expense-tracker.local.postman_environment.json`: local variables for `http://127.0.0.1:8001`.

## Setup

Apply database migrations before running the collection:

```powershell
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m alembic current
```

Expected Alembic version:

```text
a3e7c1d9b2f4 (head)
```

Make sure Alembic and Uvicorn are using the same database mode in the same terminal.

For the local development database configured by `TEST_DATABASE_URL`:

```powershell
$env:DEV = "True"
$env:TESTING = "False"
```

For the main local database configured by `DB_NAME` / `DATABASE_URL`:

```powershell
$env:DEV = "False"
$env:TESTING = "False"
$env:AUTH_SECRET_KEY = "local-postman-dev-secret-change-me"
```

Then start the backend:

```powershell
uvicorn app.main:app --reload --port 8001
```

Public sign-up is closed, so create the three test users once per database with the operator command, in the same
terminal settings. Enter the environment's `default_password` (`PostmanPass123!`) when asked:

```powershell
uv run python -m app.user_admin create --email owner@expense-tracker.dev --name "Postman Owner"
uv run python -m app.user_admin create --email member@expense-tracker.dev --name "Postman Member"
uv run python -m app.user_admin create --email viewer@expense-tracker.dev --name "Postman Viewer"
```

Then import both JSON files into Postman and select the `Expense Tracker Local` environment.

## How To Run

Run the collection from top to bottom:

1. `00 Health`
2. `01 Users & Auth`
3. `02 Accounts & Categories`
4. `03 Memberships & RBAC`
5. `04 Expenses`
6. `05 Recurring Templates`
7. `06 Financial Profile & Summaries`

The first authenticated owner login stores `access_token`, which the collection uses by default.
Member and viewer requests use their own request-level bearer tokens. At the start of `03 Memberships & RBAC`, the
owner looks up the member and viewer by email in the new account; this stores the ids that later requests need.

## Resetting A Run

The same three users are reused on every run; each run creates a new account named from `run_id`.
To start a clean logical run, clear `run_id` in the selected Postman environment before running again.

## Auth Notes

The collection uses bearer tokens by default.

For local prototype testing only, the API can also accept `X-User-Id` when one of these environment flags is enabled:

- `DEV=True`
- `TESTING=True`
- `ALLOW_X_USER_ID_AUTH=True`

Prefer bearer tokens for manual QA because they exercise the real authentication path.

## Coverage

The collection covers:

- health check
- login and current-user lookup
- owner lookup of a person by email (name only) and user-discovery denial
- account creation, listing, reading, and updating
- default category lookup
- membership creation and update
- viewer read-only checks
- expense create, list, read, search, update, approve, and delete
- member expense creation
- recurring template list, create, update, delete, and viewer denial
- financial profile read/update and viewer denial
- budget summary retrieval
