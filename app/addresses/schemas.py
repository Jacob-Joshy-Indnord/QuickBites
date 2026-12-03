"""Request and response models for the customer address book API.

Pydantic models that define the OpenAPI contract of ``/addresses``.
``GeoPoint`` is a WGS 84 latitude/longitude pair with range checks.
``AddressCreate`` is the POST body: label (1-50 characters), full text
(1-500), location, optional instructions (up to 300) and an optional
``is_default`` flag. ``AddressUpdate`` is the PATCH body: every field is
optional, at least one must be present, and only instructions may be null;
its validator ``_require_a_real_change`` enforces that. Neither body accepts
unknown fields, so the default flag cannot be changed through PATCH.
``AddressOut`` is the response, built from a domain ``Address`` by
``AddressOut.from_domain``.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.addresses.models import Address

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
FullText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Instructions = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
]


class GeoPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)


class AddressCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: Label
    full_text: FullText
    location: GeoPoint
    instructions: Instructions | None = None
    is_default: bool = False


class AddressUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: Label | None = None
    full_text: FullText | None = None
    location: GeoPoint | None = None
    instructions: Instructions | None = None

    @model_validator(mode="after")
    def _require_a_real_change(self) -> "AddressUpdate":
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        for name in ("label", "full_text", "location"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class AddressOut(BaseModel):
    id: UUID
    label: str
    full_text: str
    location: GeoPoint
    instructions: str | None
    is_default: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, address: Address) -> "AddressOut":
        return cls(
            id=address.id,
            label=address.label,
            full_text=address.full_text,
            location=GeoPoint(latitude=address.latitude, longitude=address.longitude),
            instructions=address.instructions,
            is_default=address.is_default,
            created_at=address.created_at,
            updated_at=address.updated_at,
        )
