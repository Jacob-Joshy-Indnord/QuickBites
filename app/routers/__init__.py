"""
File description: Package marker for the RoomBook HTTP routers. Each module
in this package defines one FastAPI `APIRouter` for a group of endpoints that
share a URL prefix and an OpenAPI tag. At present it holds `rooms`, the room
management endpoints (POST /rooms, admin-only room creation). Later stories
are expected to add routers for availability search, bookings, check-in and
reporting here, and `app.main.create_app()` registers each of them on the
application. This file defines no functions, classes or routes and has no
side effects when imported. It only lets `app.routers` be imported as a
package by the app factory and the tests. Business rules belong in the router
modules or in service helpers they call, never in this file.
"""
