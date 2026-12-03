"""
File description: Package marker for the RoomBook (RB-001) backend API.
RoomBook is a small internal service for booking meeting rooms. Facilities
admins manage rooms and staff search and book them. The package is split into
modules: `db` (SQLAlchemy engine, declarative Base and the `get_session`
request dependency), `models` (ORM tables for users, rooms, room equipment
tags and the audit log), `auth` (API-key authentication and role checks),
`audit` (writes audit trail entries), `schemas` (Pydantic request and
response models) and `main` (the FastAPI application factory). HTTP endpoints
live in the `routers` subpackage. This file defines no functions or classes.
Importing it has no side effects, so the test suite can build an isolated app
for each test.
"""
