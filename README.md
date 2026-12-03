<!--
README.md — entry point for the QuickBites repository. It explains what the
project is, how to clone it, how to install the backend and run its tests, how
the repository is laid out, and how the customer address book API behaves: its
five endpoints, the exactly-one-default rule, how address fields are encrypted,
the audit trail and what must be wired in before deployment (token sessions and
the KMS envelope cipher). It also states which checks were and were not run
against PostgreSQL/PostGIS. This is documentation only: it contains no code and
defines no functions; the functions it mentions live under app/ and are
described at the top of each source file.
-->
# QuickBites

QuickBites is a demo project.

## Getting started

Clone the repository:

```bash
git clone https://github.com/Jacob-Joshy-Indnord/QuickBites.git
cd QuickBites
```

## Backend

Python 3.11+, FastAPI, SQLAlchemy 2.x, PostgreSQL 15+ with PostGIS.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
pytest
```

The PostgreSQL repository tests are skipped unless `TEST_DATABASE_URL` points at
a **disposable** database with PostGIS available, for example
`postgresql+psycopg://user:pass@localhost/quickbites_test`. They drop and
recreate the `identity` schema.

### Customer address book (`/addresses`)

All routes require an authenticated customer and only touch that customer's
addresses; another customer's address id answers 404.

| Method | Path | Result |
|---|---|---|
| `POST` | `/addresses` | 201, the saved address |
| `GET` | `/addresses` | 200, default first, then newest first |
| `PATCH` | `/addresses/{id}` | 200, changes label, full text, location or instructions |
| `DELETE` | `/addresses/{id}` | 204 |
| `PUT` | `/addresses/{id}/default` | 200, makes this the only default (idempotent) |

Rules:

- A customer with at least one address has exactly one default. The first
  address becomes the default; setting or creating a new default unsets the
  previous one; deleting the default promotes the newest remaining address.
- Label, full text and instructions are encrypted through the `PiiCipher` port
  before they reach the repository. The geo point is stored as PostGIS geometry
  and is not encrypted, so that serviceability queries can use it.
- Delete is a soft delete. Every create, update, set-default and delete appends
  a row to an audit log (who, which device, when, before and after) in the same
  transaction; the database rejects updates and deletes on that log.
- A customer can hold at most 50 active addresses (configurable in
  `create_app`).

Before this can be deployed, two things owned by other tasks must be wired in:
the token session layer must replace `app.core.auth.get_current_principal`
(it returns 401 until then), and `create_app` must be given the KMS envelope
cipher (it refuses to start without one). Apply
`migrations/0001_create_customer_addresses.sql` to create the tables.

## Structure

- `README.md` — this file
- `pyproject.toml` — dependencies and pytest settings
- `app/main.py` — `create_app` application factory
- `app/core/` — authentication principal and PII cipher ports
- `app/addresses/` — address book: schemas, service, repositories, router
- `migrations/` — SQL migrations
- `tests/` — pytest suite

## License

TBD
