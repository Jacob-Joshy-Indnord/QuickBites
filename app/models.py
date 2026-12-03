"""
File description: SQLAlchemy ORM models for the RoomBook API. `Role` is the
enum of user roles (staff, admin). `User` maps one API-key holder to a role.
Only the SHA-256 hash of the key is stored, and no other personal data is
kept, to support data minimisation. `Room` is a meeting room with name, floor,
capacity and a retired flag. A database unique constraint on (floor, name)
enforces unique room names within a floor. `RoomEquipmentTag` stores one
normalised, free-form equipment tag per row, unique per (room_id, tag), so
availability search can filter rooms by equipment. `AuditLog` is an
append-only, UTC-timestamped record of who created, changed or deleted which
record. `utc_now()` returns the current timezone-aware UTC time used as the
default for timestamps.
"""

import enum
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

ROOM_NAME_MAX_LENGTH = 100
EQUIPMENT_TAG_MAX_LENGTH = 50


def utc_now() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class Role(str, enum.Enum):
    STAFF = "staff"
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role: Mapped[Role] = mapped_column(Enum(Role, name="user_role"), nullable=False)
    api_key_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (UniqueConstraint("floor", "name", name="uq_rooms_floor_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(ROOM_NAME_MAX_LENGTH), nullable=False)
    floor: Mapped[int] = mapped_column(Integer, nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    retired: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    equipment_tags: Mapped[list["RoomEquipmentTag"]] = relationship(
        back_populates="room",
        cascade="all, delete-orphan",
        order_by="RoomEquipmentTag.tag",
    )

    @property
    def equipment(self) -> list[str]:
        return [equipment_tag.tag for equipment_tag in self.equipment_tags]


class RoomEquipmentTag(Base):
    __tablename__ = "room_equipment_tags"
    __table_args__ = (UniqueConstraint("room_id", "tag", name="uq_room_equipment_tags_room_tag"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tag: Mapped[str] = mapped_column(String(EQUIPMENT_TAG_MAX_LENGTH), nullable=False, index=True)

    room: Mapped[Room] = relationship(back_populates="equipment_tags")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
