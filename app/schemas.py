"""
File description: Pydantic v2 request and response models for the RoomBook
room endpoints. `RoomCreate` is the body of POST /rooms. It takes `name` (1-100
characters, trimmed), `floor` (an integer), `capacity` (a positive integer) and
`equipment`, a list of free-form tags. Unknown fields such as `retired` are
rejected. `normalise_equipment()` trims each tag, lowercases it, rejects empty
tags and tags over 50 characters, removes duplicates and sorts the rest. The
validator on `RoomCreate` applies it and caps a room at 20 distinct tags, as
the manager confirmed for spec-jpsmFm7_FBM. `RoomRead` is the response body:
the stored room with its id, values, equipment tags and retired flag, read
directly from the ORM object.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.models import EQUIPMENT_TAG_MAX_LENGTH, ROOM_NAME_MAX_LENGTH

MAX_EQUIPMENT_TAGS_PER_ROOM = 20
MAX_ROOM_CAPACITY = 1000

RoomName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=ROOM_NAME_MAX_LENGTH)
]


def normalise_equipment(tags: list[str]) -> list[str]:
    """Trim, lowercase, validate and de-duplicate tags; return them sorted."""
    normalised: set[str] = set()
    for raw_tag in tags:
        tag = raw_tag.strip().lower()
        if not tag:
            raise ValueError("equipment tags must not be empty")
        if len(tag) > EQUIPMENT_TAG_MAX_LENGTH:
            raise ValueError(
                f"equipment tags must be at most {EQUIPMENT_TAG_MAX_LENGTH} characters"
            )
        normalised.add(tag)
    if len(normalised) > MAX_EQUIPMENT_TAGS_PER_ROOM:
        raise ValueError(
            f"a room can have at most {MAX_EQUIPMENT_TAGS_PER_ROOM} distinct equipment tags"
        )
    return sorted(normalised)


class RoomCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=False)

    name: RoomName
    floor: Annotated[int, Field(strict=True)]
    capacity: Annotated[int, Field(strict=True, ge=1, le=MAX_ROOM_CAPACITY)]
    equipment: list[str] = Field(default_factory=list)

    @field_validator("equipment")
    @classmethod
    def _normalise_equipment(cls, tags: list[str]) -> list[str]:
        return normalise_equipment(tags)


class RoomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    floor: int
    capacity: int
    equipment: list[str]
    retired: bool
