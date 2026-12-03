<!--
File description: Top-level README for the repository, which now hosts the
RoomBook (RB-001) backend API, an internal meeting-room booking service built
with Python 3.11, FastAPI and SQLAlchemy. It explains how to clone the
repository, install the runtime and development dependencies, run the API
locally with uvicorn and run the pytest suite. The Structure section lists the
main folders and files: the app package (application factory, database setup,
ORM models, API-key authentication, audit trail, schemas and routers) and the
tests folder. It contains no code or functions. Update it whenever a new
module, endpoint group or setup step is added, so new developers can start
quickly.
-->
# QuickBites

QuickBites is a demo project.

## Getting started

Clone the repository:

```bash
git clone https://github.com/Jacob-Joshy-Indnord/QuickBites.git
cd QuickBites
```

## Running the API

```bash
pip install -r requirements-dev.txt
uvicorn app.main:app --reload     # OpenAPI docs at http://127.0.0.1:8000/docs
python -m pytest                  # run the test suite
```

Every request needs a per-user API key in the `X-API-Key` header.

## Structure

- `README.md` — this file
- `app/main.py` — FastAPI application factory
- `app/db.py` — database engine and session dependency (`DATABASE_URL`)
- `app/models.py` — ORM models: users, rooms, room equipment tags, audit log
- `app/auth.py` — API-key authentication and role checks
- `app/audit.py` — audit trail helper
- `app/schemas.py` — request/response models
- `app/routers/rooms.py` — room endpoints (`POST /rooms`, admin only)
- `tests/` — pytest suite

## License

TBD
