"""
File description: Room management endpoints for the RoomBook API
(task-0ASivXUdINU, spec "Room creation API"). `create_room()` handles
POST /rooms and is admin-only through the `require_admin` dependency.
Unauthenticated callers get 401 and staff get 403 before anything is stored.
The function takes a validated `RoomCreate` body, inserts the room and one
`room_equipment_tags` row per normalised tag, and writes a "room.create" audit
entry in the same transaction. It returns 201 with the stored room and a
Location header. If the (floor, name) unique constraint is violated, the
transaction is rolled back and 409 is returned, so neither the room nor its
audit entry is stored. Listing, reading and retiring rooms belong to other
tasks.
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.auth import require_admin
from app.db import get_session
from app.models import Room, RoomEquipmentTag, User
from app.schemas import RoomCreate, RoomRead

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.post(
    "",
    response_model=RoomRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"description": "Missing or invalid API key"},
        403: {"description": "Caller is not an admin"},
        409: {"description": "A room with this name already exists on this floor"},
    },
)
def create_room(
    payload: RoomCreate,
    response: Response,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> Room:
    """Create a room with its equipment tags (admin only)."""
    room = Room(
        name=payload.name,
        floor=payload.floor,
        capacity=payload.capacity,
        equipment_tags=[RoomEquipmentTag(tag=tag) for tag in payload.equipment],
    )
    session.add(room)
    try:
        session.flush()
        record_audit(
            session,
            actor=admin,
            action="room.create",
            entity_type="room",
            entity_id=room.id,
            details=payload.model_dump(),
        )
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A room with this name already exists on this floor",
        ) from None

    session.refresh(room)
    response.headers["Location"] = f"/rooms/{room.id}"
    return room
