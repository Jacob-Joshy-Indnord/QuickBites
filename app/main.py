"""
File description: FastAPI application factory for the RoomBook (RB-001) API.
`create_app()` builds a new FastAPI instance with the service title, version
and description used in the generated OpenAPI document. It registers every
HTTP router (at present `app.routers.rooms`, room management). The
module-level `app` is the instance that uvicorn serves, for example
`uvicorn app.main:app`. Using a factory lets the tests build a fresh app for
each test and override dependencies such as `get_session` without touching
shared state. Database tables are not created here: Alembic migrations own
the schema in staging and production, and the tests create their own
in-memory SQLite schema. No other functions are defined in this file.
"""

from fastapi import FastAPI

from app.routers import rooms


def create_app() -> FastAPI:
    """Build the RoomBook FastAPI application with all routers registered."""
    application = FastAPI(
        title="RoomBook API",
        version="0.1.0",
        description="Internal meeting-room booking service (RB-001).",
    )
    application.include_router(rooms.router)
    return application


app = create_app()
